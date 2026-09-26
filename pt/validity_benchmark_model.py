"""Real-product adapter for the Plan 043 known-DGP benchmark.

The adapter deliberately enters at the accepted Pass 3 boundary: synthetic
packets are converted to the same typed extraction and rival-partition
contracts as an ordinary run, then the production testing, separate semantic
audit, and deterministic update functions are called unchanged.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any, Final, Literal

from llm_client import render_prompt  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, Field, model_validator

from pt.bayesian import run_bayesian_update
from pt.llm import call_llm
from pt.pass_discriminator_audit import (
    build_effective_testing,
    run_discriminator_audit,
)
from pt.pass_partition import require_adequate_partition
from pt.pass_test import run_test
from pt.schemas import (
    BayesianResult,
    DiscriminatorAudit,
    Evidence,
    ExtractionResult,
    Hypothesis as PipelineHypothesis,
    HypothesisSpace,
    PartitionAudit,
    Prediction,
    PredictionContrast,
    RivalPairAudit,
    TestingResult,
)
from pt.validity_benchmark import (
    BenchmarkBundle,
    CasePrediction,
    FAMILIES,
    HYPOTHESIS_IDS,
    PublicCase,
    duplicate_overcounting_ratio as _duplicate_overcounting_ratio,
)
from pt.pass_common import PROMPTS_DIR


FROZEN_MANIFEST_PATH = Path(
    "docs/evaluations/plan043_known_dgp_manifest_v1.json"
)
PREREGISTRATION_PATH = Path(
    "docs/evaluations/plan043_likelihood_validity_preregistration.json"
)
AMENDMENT_PATH = Path(
    "docs/evaluations/plan043_likelihood_validity_v5_amendment.json"
)
PREREGISTRATION_COMMIT = "217a00107ed12ba6dd80c6eb3170dde7deae2c5b"
MAX_LOGICAL_MODEL_CALLS: Final = 900
FULL_REPETITION_CASES = 24
ENTITY_STRESS_CASES = 24
BALANCED_REPETITIONS = 3
MAX_INVALID_HELD_OUT_CASES = 4


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NarrativeJudgment(StrictModel):
    evidence_id: str
    hypothesis_id: str
    direction: Literal["favored", "disfavored", "tied"]
    reasoning: str = Field(min_length=8)


class NarrativeResponse(StrictModel):
    judgments: list[NarrativeJudgment]
    summary: str


class CaseRanking(StrictModel):
    case_id: str
    method: Literal["coherent_score", "narrative_only"]
    support: dict[str, float]
    top_hypothesis_ids: list[str]

    @model_validator(mode="after")
    def complete_ranking(self) -> "CaseRanking":
        if set(self.support) != set(HYPOTHESIS_IDS):
            raise ValueError("case ranking must cover h1, h2, and h3")
        if not self.top_hypothesis_ids:
            raise ValueError("case ranking must retain at least one top hypothesis")
        peak = max(self.support.values())
        expected = sorted(key for key, value in self.support.items() if value == peak)
        if self.top_hypothesis_ids != expected:
            raise ValueError("top_hypothesis_ids must retain the complete exact tie")
        return self


class ExecutionTask(StrictModel):
    task_id: str
    case_id: str
    split: Literal["calibration", "held_out"]
    method: Literal["coherent_score", "narrative_only"]
    variant: Literal["base", "label_permutation", "entity_substitution", "partition_split"]
    repetition: int = Field(ge=1, le=BALANCED_REPETITIONS)
    logical_call_ceiling: int = Field(ge=1)


class ExecutionPlan(StrictModel):
    schema_version: Literal["plan043-execution-plan-v2"] = "plan043-execution-plan-v2"
    tasks: list[ExecutionTask]
    planned_worst_case_logical_calls: int
    actual_logical_call_limit: Literal[900] = MAX_LOGICAL_MODEL_CALLS
    held_out_case_ids: list[str]
    repetition_case_ids: list[str]
    entity_stress_case_ids: list[str]

    @model_validator(mode="after")
    def complete_plan(self) -> "ExecutionPlan":
        task_ids = [item.task_id for item in self.tasks]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("execution task IDs must be unique")
        observed = sum(item.logical_call_ceiling for item in self.tasks)
        if observed != self.planned_worst_case_logical_calls:
            raise ValueError("execution worst-case logical-call bound does not sum")
        if len(self.repetition_case_ids) != FULL_REPETITION_CASES:
            raise ValueError("execution must freeze exactly 24 repetition cases")
        if len(self.entity_stress_case_ids) != ENTITY_STRESS_CASES:
            raise ValueError("execution must freeze exactly 24 entity-stress cases")
        return self


class TaskReceipt(StrictModel):
    task_id: str
    status: Literal["succeeded", "failed"]
    trace_ids: list[str]
    artifact_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    error: str | None = None

    @model_validator(mode="after")
    def receipt_matches_status(self) -> "TaskReceipt":
        if self.status == "succeeded":
            if not self.trace_ids or self.artifact_sha256 is None or self.error is not None:
                raise ValueError("successful task requires traces and an artifact hash")
        elif not self.error:
            raise ValueError("failed task requires a durable error")
        return self


class BatchSeal(StrictModel):
    schema_version: Literal["plan043-batch-seal-v1"] = "plan043-batch-seal-v1"
    execution_plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    task_count: int
    failed_task_count: int
    invalid_held_out_case_ids: list[str]
    aggregate_metrics_unlocked: Literal[True] = True


def _artifact_ranking(artifact: dict[str, Any], task: ExecutionTask) -> CaseRanking:
    if artifact.get("schema_version") != "plan043-task-artifact-v1":
        raise ValueError(f"task artifact schema drift: {task.task_id}")
    if artifact.get("task") != task.model_dump(mode="json"):
        raise ValueError(f"task artifact identity drift: {task.task_id}")
    return CaseRanking.model_validate(artifact.get("ranking"))


def _evidence_scores(artifact: dict[str, Any], task: ExecutionTask) -> dict[str, dict[str, float]]:
    score_path = artifact.get("score_path")
    if not isinstance(score_path, dict):
        raise ValueError(f"score task lacks score-path custody: {task.task_id}")
    testing = TestingResult.model_validate(score_path.get("raw_testing"))
    return {
        item.evidence_id: {
            score.hypothesis_id: score.relative_likelihood
            for score in item.hypothesis_likelihoods
        }
        for item in testing.evidence_likelihoods
    }


def _predicted_ancestry_pairs(
    artifact: dict[str, Any], task: ExecutionTask
) -> list[tuple[str, str]]:
    score_path = artifact.get("score_path")
    if not isinstance(score_path, dict):
        raise ValueError(f"score task lacks score-path custody: {task.task_id}")
    testing = TestingResult.model_validate(score_path.get("raw_testing"))
    groups = (
        [group.evidence_ids for group in testing.dependence_model.groups]
        if testing.dependence_model is not None
        else [group.evidence_ids for group in testing.dependence_clusters]
    )
    return sorted(
        {
            (min(pair), max(pair))
            for group in groups
            for pair in combinations(group, 2)
        }
    )


def build_case_predictions(
    bundle: BenchmarkBundle,
    plan: ExecutionPlan,
    artifacts: dict[str, dict[str, Any]],
    *,
    invalid_case_ids: set[str] | None = None,
) -> list[CasePrediction]:
    """Build metric inputs only after a complete batch seal unlocks answers."""

    invalid_case_ids = invalid_case_ids or set()
    tasks = {task.task_id: task for task in plan.tasks}
    cases = {case.case_id: case for case in bundle.public_cases}
    latent_cases = {case.case_id: case for case in bundle.latent_cases}

    def artifact_for(
        case_id: str,
        method: str,
        variant: str,
        repetition: int = 1,
    ) -> tuple[ExecutionTask, dict[str, Any]]:
        task_id = f"{case_id}:{method}:{variant}:r{repetition}"
        task = tasks.get(task_id)
        artifact = artifacts.get(task_id)
        if task is None or artifact is None:
            raise ValueError(f"missing successful task artifact: {task_id}")
        _artifact_ranking(artifact, task)
        return task, artifact

    predictions: list[CasePrediction] = []
    for case_id in plan.held_out_case_ids:
        if case_id in invalid_case_ids:
            continue
        case = cases[case_id]
        latent = latent_cases[case_id]
        base_task, base = artifact_for(case_id, "coherent_score", "base")
        narrative_task, narrative = artifact_for(case_id, "narrative_only", "base")
        label_task, label = artifact_for(case_id, "coherent_score", "label_permutation")
        entity_ranking: CaseRanking | None = None
        if case_id in plan.entity_stress_case_ids:
            entity_task, entity = artifact_for(
                case_id, "coherent_score", "entity_substitution"
            )
            entity_ranking = _artifact_ranking(entity, entity_task)
        base_ranking = _artifact_ranking(base, base_task)
        scores = _evidence_scores(base, base_task)
        ancestry = _predicted_ancestry_pairs(base, base_task)
        partition_ranking = base_ranking
        if case.family == "context_reversal_and_partition":
            partition_task, partition = artifact_for(
                case_id, "coherent_score", "partition_split"
            )
            partition_ranking = _artifact_ranking(partition, partition_task)
        reruns = [base_ranking.support]
        if case_id in plan.repetition_case_ids:
            for repetition in (2, 3):
                rerun_task, rerun = artifact_for(
                    case_id, "coherent_score", "base", repetition
                )
                reruns.append(_artifact_ranking(rerun, rerun_task).support)
        context_checks = []
        silence_false_disconfirmation = False
        latent_by_id = {item.evidence_id: item for item in latent.evidence}
        for evidence_id, vector in scores.items():
            latent_item = latent_by_id[evidence_id]
            if latent_item.context_reverses_anchor:
                peak = max(vector.values())
                context_checks.append(
                    latent_item.expected_favored is not None
                    and vector[latent_item.expected_favored] == peak
                )
            if latent_item.low_observability_silence:
                silence_false_disconfirmation = silence_false_disconfirmation or (
                    max(vector.values()) / vector[latent.true_hypothesis] >= 2.0
                )
        predictions.append(
            CasePrediction(
                case_id=case_id,
                evidence_scores=scores,
                normalized_support=base_ranking.support,
                top_hypothesis_ids=base_ranking.top_hypothesis_ids,
                narrative_top_hypothesis_ids=_artifact_ranking(
                    narrative, narrative_task
                ).top_hypothesis_ids,
                predicted_ancestry_pairs=ancestry,
                no_control_ancestry_pairs=[],
                duplicate_overcounting_ratio=_duplicate_overcounting_ratio(
                    scores, latent.planted_ancestry_pairs, ancestry
                ),
                label_permutation_top_hypothesis_ids=_artifact_ranking(
                    label, label_task
                ).top_hypothesis_ids,
                anonymized_top_hypothesis_ids=(
                    entity_ranking.top_hypothesis_ids if entity_ranking else None
                ),
                partition_parent_top_hypothesis_ids=partition_ranking.top_hypothesis_ids,
                context_reversal_correct=all(context_checks),
                low_observability_false_disconfirmation=silence_false_disconfirmation,
                rerun_supports=reruns,
            )
        )
    return predictions


@dataclass(frozen=True)
class BenchmarkCaseContracts:
    extraction: ExtractionResult
    hypothesis_space: HypothesisSpace
    partition_audit: PartitionAudit
    source_scope_context: str


@dataclass(frozen=True)
class PartitionSplitContracts:
    contracts: BenchmarkCaseContracts
    parent_id: str
    child_ids: tuple[str, str]


@dataclass(frozen=True)
class ScorePathResult:
    raw_testing: TestingResult
    discriminator_audit: DiscriminatorAudit
    effective_testing: TestingResult
    changed_evidence_ids: list[str]
    bayesian: BayesianResult

    @property
    def normalized_support(self) -> dict[str, float]:
        return {
            item.hypothesis_id: item.final_posterior
            for item in self.bayesian.posteriors
        }

    def ranking(self, case_id: str) -> CaseRanking:
        support = self.normalized_support
        peak = max(support.values())
        return CaseRanking(
            case_id=case_id,
            method="coherent_score",
            support=support,
            top_hypothesis_ids=sorted(
                key for key, value in support.items() if value == peak
            ),
        )


def _git(repo_root: Path, *args: str) -> bytes:
    return subprocess.run(
        ["git", *args],
        cwd=repo_root,
        check=True,
        capture_output=True,
        timeout=20,
    ).stdout


def require_paid_execution_custody(
    repo_root: Path,
    *,
    expected_manifest_sha256: str,
) -> dict[str, str]:
    """Fail closed unless frozen inputs are clean, committed, and hash-bound.

    This is necessary but deliberately not sufficient authorization to spend:
    a runner must also validate the shared runtime, aggregate budget, complete
    baseline/stress coverage, and explicit execution approval.
    """

    repo_root = repo_root.resolve()
    status = _git(repo_root, "status", "--porcelain").decode().strip()
    if status:
        raise ValueError("evaluation checkout must be clean before paid dispatch")
    _git(repo_root, "merge-base", "--is-ancestor", PREREGISTRATION_COMMIT, "HEAD")
    manifest = (repo_root / FROZEN_MANIFEST_PATH).read_bytes()
    observed_sha256 = hashlib.sha256(manifest).hexdigest()
    if observed_sha256 != expected_manifest_sha256:
        raise ValueError("explicit case-manifest hash confirmation mismatch")
    committed_manifest = _git(repo_root, "show", f"HEAD:{FROZEN_MANIFEST_PATH}")
    if committed_manifest != manifest:
        raise ValueError("case manifest is not bound to the current commit")
    preregistration = (repo_root / PREREGISTRATION_PATH).read_bytes()
    frozen_preregistration = _git(
        repo_root,
        "show",
        f"{PREREGISTRATION_COMMIT}:{PREREGISTRATION_PATH}",
    )
    if preregistration != frozen_preregistration:
        raise ValueError("preregistration changed after its frozen commit")
    amendment = (repo_root / AMENDMENT_PATH).read_bytes()
    committed_amendment = _git(repo_root, "show", f"HEAD:{AMENDMENT_PATH}")
    if amendment != committed_amendment:
        raise ValueError("v5 amendment is not bound to the current commit")
    manifest_payload = json.loads(manifest)
    if manifest_payload.get("custody", {}).get("amendment_sha256") != hashlib.sha256(
        amendment
    ).hexdigest():
        raise ValueError("v5 amendment hash does not match the frozen manifest")
    return {
        "repository_commit": _git(repo_root, "rev-parse", "HEAD").decode().strip(),
        "preregistration_commit": PREREGISTRATION_COMMIT,
        "amendment_sha256": hashlib.sha256(amendment).hexdigest(),
        "case_manifest_sha256": observed_sha256,
    }


def _adequate_partition(
    research_question: str,
    hypotheses: list[PipelineHypothesis],
) -> tuple[HypothesisSpace, PartitionAudit]:
    hypothesis_space = HypothesisSpace(
        research_question=research_question, hypotheses=hypotheses
    )
    rival_pairs = []
    for left, right in combinations(hypotheses, 2):
        rival_pairs.append(
            RivalPairAudit(
                h1_id=left.id,
                h2_id=right.id,
                overlap_concern=False,
                complementary_concern=False,
                absorptive_concern=False,
                prediction_contrasts=[
                    PredictionContrast(
                        h1_prediction_id=f"pred_{left.id}",
                        h2_prediction_id=f"pred_{right.id}",
                        contrast_dimension="mechanism",
                        reasoning=(
                            "The frozen mechanisms imply different trace-production "
                            "patterns for the same bounded outcome."
                        ),
                    )
                ],
                concern_detail="",
            )
        )
    partition_audit = PartitionAudit(
        research_question_adequate=True,
        rival_pairs=rival_pairs,
        hypotheses_flagged=[],
        overall_quality="adequate",
        summary=(
            "The generator declares three mechanism rivals and one opposed observable "
            "prediction contrast for every pair."
        ),
    )
    require_adequate_partition(hypothesis_space, partition_audit)
    return hypothesis_space, partition_audit


def build_case_contracts(case: PublicCase) -> BenchmarkCaseContracts:
    """Translate one public packet without exposing any latent answer fields."""

    extraction = ExtractionResult(
        summary=(
            "Synthetic, source-grounded known-DGP packet for a frozen three-rival "
            "process-tracing benchmark. Citation anchors are adjudicated with their "
            "context windows, not as self-contained quotations."
        ),
        evidence=[
            Evidence(
                id=item.id,
                description=item.proposition,
                source_text=(
                    f"Citation anchor: {item.citation_anchor}\n"
                    f"Context window: {item.context_window}"
                ),
                source_id=item.source_id,
                source_quote=item.citation_anchor,
                source_group=item.source_id,
                source_genre="other",
                trace_production_relevance="direct",
            )
            for item in case.evidence
        ],
    )
    opposed_predictions_by_parent = {
        "command": "Coordinated security deployment occurs before civilian resolution or opposition fracture.",
        "institution": "Civilian procedural resolution occurs before security deployment or opposition fracture.",
        "crisis": "Opposition fracture occurs before security deployment or civilian resolution.",
        "fragmentation": "Opposition fracture occurs before security deployment or civilian resolution.",
    }
    hypotheses = [
        PipelineHypothesis(
            id=item.id,
            description=item.label,
            source="generated",
            generation_evidence_ids=[],
            generation_rationale=(
                "Frozen by the known-DGP generator before the evaluation corpus "
                "was exposed to the model."
            ),
            theoretical_basis="Declared mechanism rival in the frozen synthetic design.",
            causal_mechanism=item.mechanism,
            observable_predictions=[
                Prediction(
                    id=f"pred_{item.id}",
                    description=(
                        opposed_predictions_by_parent[item.parent_id]
                    ),
                )
            ],
        )
        for item in case.hypotheses
    ]
    hypothesis_space, partition_audit = _adequate_partition(
        case.research_question, hypotheses
    )
    source_scope_context = (
        "Synthetic English-language packet with official-record, private-"
        "correspondence, public-statement, and retrospective-account genres. "
        "Every citation anchor must be interpreted with its supplied context window."
    )
    return BenchmarkCaseContracts(
        extraction=extraction,
        hypothesis_space=hypothesis_space,
        partition_audit=partition_audit,
        source_scope_context=source_scope_context,
    )


def build_partition_split_contracts(case: PublicCase) -> PartitionSplitContracts:
    """Materialize the public split/merge stress without consulting latent answers."""

    base = build_case_contracts(case)
    variant = next(item for item in case.stress_variants if item.kind == "partition_split")
    parent_id = str(variant.payload["parent"])
    child_ids = tuple(str(item) for item in variant.payload["children"])
    if len(child_ids) != 2:
        raise ValueError("partition split must declare exactly two child variants")
    parent = next(
        item for item in base.hypothesis_space.hypotheses if item.id == parent_id
    )
    children = [
        parent.model_copy(
            update={
                "id": child_id,
                "description": f"{parent.description} — mechanism variant {index}",
                "causal_mechanism": (
                    f"{parent.causal_mechanism} Variant {index} narrows the route "
                    "without changing the stable parent explanation."
                ),
                "observable_predictions": [
                    Prediction(
                        id=f"pred_{child_id}",
                        description=(
                            "The same parent-level trace should appear through this "
                            f"narrowed mechanism variant {index}."
                        ),
                    )
                ],
            },
            deep=True,
        )
        for index, child_id in enumerate(child_ids, 1)
    ]
    hypotheses = [
        *[
            item
            for item in base.hypothesis_space.hypotheses
            if item.id != parent_id
        ],
        *children,
    ]
    space, audit = _adequate_partition(case.research_question, hypotheses)
    return PartitionSplitContracts(
        contracts=BenchmarkCaseContracts(
            extraction=base.extraction,
            hypothesis_space=space,
            partition_audit=audit,
            source_scope_context=base.source_scope_context,
        ),
        parent_id=parent_id,
        child_ids=(child_ids[0], child_ids[1]),
    )


def _validate_narrative_response(
    case: PublicCase, response: NarrativeResponse
) -> None:
    expected = {
        (evidence.id, hypothesis.id)
        for evidence in case.evidence
        for hypothesis in case.hypotheses
    }
    observed = [
        (item.evidence_id, item.hypothesis_id) for item in response.judgments
    ]
    if len(observed) != len(set(observed)) or set(observed) != expected:
        raise ValueError("narrative baseline judgment coverage mismatch")


def run_narrative_baseline(
    case: PublicCase,
    *,
    model: str,
    trace_id: str,
) -> CaseRanking:
    """Run the preregistered magnitude-free baseline with signed-vote aggregation."""

    messages = render_prompt(
        PROMPTS_DIR / "validity_benchmark_narrative.yaml",
        research_question=case.research_question,
        hypotheses_json=json.dumps(
            [item.model_dump(mode="json") for item in case.hypotheses], indent=2
        ),
        evidence_json=json.dumps(
            [item.model_dump(mode="json") for item in case.evidence], indent=2
        ),
    )
    response = call_llm(
        messages[0]["content"],
        NarrativeResponse,
        task="process_tracing.validity_benchmark.narrative",
        trace_id=f"{trace_id}/narrative",
        model=model,
        temperature=0.1,
        max_tokens=4_000,
    )
    _validate_narrative_response(case, response)
    votes = {hypothesis_id: 0.0 for hypothesis_id in HYPOTHESIS_IDS}
    values = {"favored": 1.0, "disfavored": -1.0, "tied": 0.0}
    for judgment in response.judgments:
        votes[judgment.hypothesis_id] += values[judgment.direction]
    peak = max(votes.values())
    return CaseRanking(
        case_id=case.case_id,
        method="narrative_only",
        support=votes,
        top_hypothesis_ids=sorted(
            key for key, value in votes.items() if value == peak
        ),
    )


def _replace_all(value: str, replacements: dict[str, str]) -> str:
    placeholders = {key: f"__PLAN043_{index}__" for index, key in enumerate(replacements)}
    for source, placeholder in placeholders.items():
        value = value.replace(source, placeholder)
    for source, target in replacements.items():
        value = value.replace(placeholders[source], target)
    return value


def apply_label_permutation(case: PublicCase) -> PublicCase:
    variant = next(item for item in case.stress_variants if item.kind == "label_permutation")
    mapping = {str(key): str(value) for key, value in variant.payload.items()}
    hypotheses = [
        hypothesis.model_copy(update={"id": mapping[hypothesis.id]})
        for hypothesis in case.hypotheses
    ]
    return case.model_copy(
        update={
            "case_id": f"{case.case_id}:labels",
            "hypotheses": hypotheses,
            "research_question": _replace_all(case.research_question, mapping),
        }
    )


def apply_entity_substitution(case: PublicCase) -> PublicCase:
    variant = next(item for item in case.stress_variants if item.kind == "entity_substitution")
    source, target = str(variant.payload["from"]), str(variant.payload["to"])
    hypotheses = [
        hypothesis.model_copy(
            update={
                "label": hypothesis.label.replace(source, target),
                "mechanism": hypothesis.mechanism.replace(source, target),
            }
        )
        for hypothesis in case.hypotheses
    ]
    evidence = [
        item.model_copy(
            update={
                "proposition": item.proposition.replace(source, target),
                "citation_anchor": item.citation_anchor.replace(source, target),
                "context_window": item.context_window.replace(source, target),
            }
        )
        for item in case.evidence
    ]
    return case.model_copy(
        update={
            "case_id": f"{case.case_id}:entity",
            "research_question": case.research_question.replace(source, target),
            "hypotheses": hypotheses,
            "evidence": evidence,
        }
    )


def _task(
    case: PublicCase,
    *,
    method: Literal["coherent_score", "narrative_only"],
    variant: Literal["base", "label_permutation", "entity_substitution", "partition_split"],
    repetition: int = 1,
) -> ExecutionTask:
    # One standard three-rival score path can make up to three structurally
    # repaired score calls, two complete audit batches, and two consistency
    # batches. A four-rival partition split can require three audit batches in
    # each audit round, so its bound is nine. The aggregate 900-call boundary is
    # enforced against observed traces before each task and again at finalize.
    ceiling = (
        9
        if method == "coherent_score" and variant == "partition_split"
        else 7 if method == "coherent_score" else 1
    )
    task_id = f"{case.case_id}:{method}:{variant}:r{repetition}"
    return ExecutionTask(
        task_id=task_id,
        case_id=case.case_id,
        split=case.split,  # type: ignore[arg-type]
        method=method,
        variant=variant,
        repetition=repetition,
        logical_call_ceiling=ceiling,
    )


def build_execution_plan(public_cases: list[PublicCase]) -> ExecutionPlan:
    """Freeze a representative matrix governed by a 900 observed-call limit."""

    held_out = [case for case in public_cases if case.split == "held_out"]
    by_family = {
        family: [case for case in held_out if case.family == family] for family in FAMILIES
    }
    repetition_cases = [case for family in FAMILIES for case in by_family[family][:4]]
    entity_cases = [case for family in FAMILIES for case in by_family[family][:4]]
    tasks: list[ExecutionTask] = []
    for case in held_out:
        tasks.extend(
            [
                _task(case, method="coherent_score", variant="base"),
                _task(case, method="narrative_only", variant="base"),
            ]
        )
    for case in held_out:
        tasks.append(_task(case, method="coherent_score", variant="label_permutation"))
    for case in entity_cases:
        tasks.append(_task(case, method="coherent_score", variant="entity_substitution"))
    for case in by_family["context_reversal_and_partition"]:
        tasks.append(_task(case, method="coherent_score", variant="partition_split"))
    for case in repetition_cases:
        for repetition in range(2, BALANCED_REPETITIONS + 1):
            tasks.append(
                _task(
                    case,
                    method="coherent_score",
                    variant="base",
                    repetition=repetition,
                )
            )
    return ExecutionPlan(
        tasks=tasks,
        planned_worst_case_logical_calls=sum(
            item.logical_call_ceiling for item in tasks
        ),
        held_out_case_ids=[case.case_id for case in held_out],
        repetition_case_ids=[case.case_id for case in repetition_cases],
        entity_stress_case_ids=[case.case_id for case in entity_cases],
    )


def execution_plan_sha256(plan: ExecutionPlan) -> str:
    payload = json.dumps(
        plan.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def seal_complete_batch(plan: ExecutionPlan, receipts: list[TaskReceipt]) -> BatchSeal:
    """Unlock aggregate metrics only after complete result/trace receipt coverage."""

    expected = {item.task_id: item for item in plan.tasks}
    observed_ids = [item.task_id for item in receipts]
    if len(observed_ids) != len(set(observed_ids)) or set(observed_ids) != set(expected):
        raise ValueError("complete execution-task receipt coverage is required before sealing")
    failed = [item for item in receipts if item.status == "failed"]
    invalid_held_out = sorted(
        {
            expected[item.task_id].case_id
            for item in failed
            if expected[item.task_id].split == "held_out"
        }
    )
    if len(invalid_held_out) > MAX_INVALID_HELD_OUT_CASES:
        raise ValueError("more than five percent of held-out cases are invalid")
    return BatchSeal(
        execution_plan_sha256=execution_plan_sha256(plan),
        task_count=len(receipts),
        failed_task_count=len(failed),
        invalid_held_out_case_ids=invalid_held_out,
    )


def run_score_path(
    case: PublicCase,
    *,
    model: str,
    trace_id: str,
) -> ScorePathResult:
    """Run the production score/audit/update path for one public benchmark case."""

    contracts = build_case_contracts(case)
    return run_score_contracts(
        contracts,
        model=model,
        trace_id=trace_id,
    )


def run_score_contracts(
    contracts: BenchmarkCaseContracts,
    *,
    model: str,
    trace_id: str,
) -> ScorePathResult:
    """Run the unchanged production score path for pre-adapted stress contracts."""

    raw_testing = run_test(
        contracts.extraction,
        contracts.hypothesis_space,
        contracts.partition_audit,
        model=model,
        trace_id=f"{trace_id}/score",
        source_scope_context=contracts.source_scope_context,
    )
    audit = run_discriminator_audit(
        contracts.extraction,
        contracts.hypothesis_space,
        contracts.partition_audit,
        raw_testing,
        inference_mode="theory_first",
        model=model,
        trace_id=f"{trace_id}/separate-audit",
        source_scope_context=contracts.source_scope_context,
    )
    effective_testing, changed = build_effective_testing(raw_testing, audit)
    hypothesis_ids = [item.id for item in contracts.hypothesis_space.hypotheses]
    bayesian = run_bayesian_update(
        effective_testing,
        hypothesis_ids,
        priors={hypothesis_id: 1.0 for hypothesis_id in hypothesis_ids},
        include_residual=False,
    )
    return ScorePathResult(
        raw_testing=raw_testing,
        discriminator_audit=audit,
        effective_testing=effective_testing,
        changed_evidence_ids=changed,
        bayesian=bayesian,
    )


def aggregate_partition_ranking(
    case_id: str,
    result: ScorePathResult,
    split: PartitionSplitContracts,
) -> CaseRanking:
    """Aggregate child support back to the stable parent required by the metric."""

    raw = result.normalized_support
    support = {
        hypothesis_id: value
        for hypothesis_id, value in raw.items()
        if hypothesis_id not in set(split.child_ids)
    }
    support[split.parent_id] = sum(raw[child_id] for child_id in split.child_ids)
    peak = max(support.values())
    return CaseRanking(
        case_id=case_id,
        method="coherent_score",
        support=support,
        top_hypothesis_ids=sorted(
            key for key, value in support.items() if value == peak
        ),
    )


def unpermute_label_ranking(case: PublicCase, ranking: CaseRanking) -> CaseRanking:
    """Map a permuted-label readout back to the original stable hypothesis IDs."""

    variant = next(item for item in case.stress_variants if item.kind == "label_permutation")
    inverse = {str(target): str(source) for source, target in variant.payload.items()}
    support = {inverse[key]: value for key, value in ranking.support.items()}
    peak = max(support.values())
    return CaseRanking(
        case_id=case.case_id,
        method=ranking.method,
        support=support,
        top_hypothesis_ids=sorted(
            key for key, value in support.items() if value == peak
        ),
    )


def execute_frozen_task(
    task: ExecutionTask,
    case: PublicCase,
    *,
    model: str,
    root_trace_id: str,
) -> dict[str, object]:
    """Execute one frozen task through its declared production/baseline path."""

    if task.case_id != case.case_id or task.split != case.split:
        raise ValueError("execution task does not match its frozen public case")
    trace_id = f"{root_trace_id}/tasks/{task.task_id}"
    if task.method == "narrative_only":
        if task.variant != "base" or task.repetition != 1:
            raise ValueError("narrative baseline is defined only for base repetition 1")
        ranking = run_narrative_baseline(case, model=model, trace_id=trace_id)
        return {
            "schema_version": "plan043-task-artifact-v1",
            "task": task.model_dump(mode="json"),
            "trace_root": trace_id,
            "ranking": ranking.model_dump(mode="json"),
            "score_path": None,
        }

    score_case = case
    partition: PartitionSplitContracts | None = None
    if task.variant == "label_permutation":
        score_case = apply_label_permutation(case)
    elif task.variant == "entity_substitution":
        score_case = apply_entity_substitution(case)
    elif task.variant == "partition_split":
        partition = build_partition_split_contracts(case)
    elif task.variant != "base":
        raise ValueError(f"unsupported execution variant: {task.variant}")

    if partition is None:
        result = run_score_path(score_case, model=model, trace_id=trace_id)
        ranking = result.ranking(score_case.case_id)
        if task.variant == "label_permutation":
            ranking = unpermute_label_ranking(case, ranking)
        elif task.variant == "entity_substitution":
            ranking = ranking.model_copy(update={"case_id": case.case_id})
    else:
        result = run_score_contracts(
            partition.contracts, model=model, trace_id=trace_id
        )
        ranking = aggregate_partition_ranking(case.case_id, result, partition)
    return {
        "schema_version": "plan043-task-artifact-v1",
        "task": task.model_dump(mode="json"),
        "trace_root": trace_id,
        "ranking": ranking.model_dump(mode="json"),
        "score_path": {
            "raw_testing": result.raw_testing.model_dump(mode="json"),
            "discriminator_audit": result.discriminator_audit.model_dump(mode="json"),
            "effective_testing": result.effective_testing.model_dump(mode="json"),
            "changed_evidence_ids": result.changed_evidence_ids,
            "bayesian": result.bayesian.model_dump(mode="json"),
        },
    }
