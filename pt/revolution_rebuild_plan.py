"""Frozen execution-plan compiler for the fresh Romania–Myanmar rebuild."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from pt.revolution_candidate_screening import (
    CandidateScreeningChunkResponse,
    build_screening_chunks,
    render_screening_prompt,
)
from pt.revolution_bounded_source_assessment import SourceAnchorReviewChunkResponse
from pt.revolution_case_trace import (
    render_case_trace_prompt,
    render_design_audit_prompt,
    render_design_prompt,
    render_terminal_audit_prompt,
)
from pt.revolution_review_dependence import (
    ReviewDependencePlanResponse,
    render_review_dependence_prompt,
)
from pt.revolution_source_development import sha256_json, sha256_path
from pt.schemas_study import (
    CaseTraceDesignAudit,
    CaseTraceDesignProposal,
    CaseTraceProposal,
    CaseTraceTerminalAudit,
    CompleteCaseSourcePacket,
    PairedSourceReview,
    SourceAssessmentProposal,
    SourcePacketCompletenessReview,
    StrictStudyModel,
)


Sha256 = str
MODEL = "openrouter/openai/gpt-5.6-luna"
REASONING_EFFORT = "medium"
EXPECTED_TASK_COUNT = 51
MAX_RENDERED_PROMPT_CHARS = 180_000
INPUT_COST_PER_TOKEN_USD = 0.0000002
OUTPUT_COST_PER_TOKEN_USD = 0.0000012
COST_CONTINGENCY_MULTIPLIER = 1.75
AGGREGATE_ADMISSION_CAP_USD = 3.50
STAGE_MAX_OUTPUT_TOKENS: dict[str, int] = {
    "source_anchor_review": 12_000,
    "source_assessment_reconciliation": 12_000,
    "source_pair_review": 10_000,
    "source_packet_review": 14_000,
    "design_proposal": 16_000,
    "design_audit": 18_000,
    "candidate_screening": 10_000,
    "case_trace": 24_000,
    "terminal_audit": 24_000,
    "dependence_plan": 10_000,
}
RebuildStage = Literal[
    "source_anchor_review",
    "source_assessment_reconciliation",
    "source_pair_review",
    "source_packet_review",
    "design_proposal",
    "design_audit",
    "candidate_screening",
    "case_trace",
    "terminal_audit",
    "dependence_plan",
]


class RetainedNeedInput(StrictStudyModel):
    case_id: str
    need_id: str
    plan_path: str
    plan_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    acquired_paths: list[str] = Field(min_length=1)
    acquired_sha256s: list[Sha256] = Field(min_length=1)
    anchor_catalog_path: str
    anchor_catalog_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")


class RebuildTask(StrictStudyModel):
    task_id: str = Field(pattern=r"^[a-z0-9_]+$")
    ordinal: int = Field(ge=1)
    stage: RebuildStage
    case_id: str | None = None
    need_id: str | None = None
    chunk_index: int | None = Field(default=None, ge=1)
    depends_on: list[str]
    output_path: str
    checkpoint_path: str
    response_schema: str
    response_schema_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_path: str
    prompt_file_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_sha256: Sha256 | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    prompt_characters: int | None = Field(default=None, gt=0)
    prompt_measurement_uses_semantic_placeholders: bool
    adaptive_prompt: bool
    max_output_tokens: int = Field(gt=0)


class RevolutionRebuildExecutionPlan(StrictStudyModel):
    schema_version: Literal["plan043-revolution-rebuild-execution-plan/v1"]
    trace_id: str
    model: str
    reasoning_effort: str
    aggregate_admission_cap_usd: float
    budget_status: Literal["frozen_unexposed"]
    pricing_contract_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    input_cost_per_token_usd: float
    output_cost_per_token_usd: float
    conservative_input_token_bound: int
    maximum_output_token_bound: int
    base_cost_bound_usd: float
    contingency_multiplier: float
    paid_exposure_authorized: Literal[False]
    retained_source_custody: list[RetainedNeedInput] = Field(min_length=6, max_length=6)
    retained_anchor_counts: dict[str, int]
    checkpoint_required_fields: list[str]
    tasks: list[RebuildTask] = Field(min_length=EXPECTED_TASK_COUNT, max_length=EXPECTED_TASK_COUNT)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_dag(self) -> "RevolutionRebuildExecutionPlan":
        ids = [item.task_id for item in self.tasks]
        if len(ids) != len(set(ids)) or [item.ordinal for item in self.tasks] != list(
            range(1, EXPECTED_TASK_COUNT + 1)
        ):
            raise ValueError("rebuild tasks require unique IDs and contiguous order")
        seen: set[str] = set()
        for task in self.tasks:
            if not set(task.depends_on) <= seen:
                raise ValueError(f"task has unknown or forward dependency: {task.task_id}")
            seen.add(task.task_id)
        if self.aggregate_admission_cap_usd != AGGREGATE_ADMISSION_CAP_USD:
            raise ValueError("rebuild plan changed frozen aggregate budget")
        if self.base_cost_bound_usd * self.contingency_multiplier > self.aggregate_admission_cap_usd:
            raise ValueError("aggregate budget does not cover conservative cost bound")
        return self


class RebuildCheckpoint(StrictStudyModel):
    schema_version: Literal["plan043-revolution-rebuild-checkpoint/v1"]
    task_id: str
    task_ordinal: int = Field(ge=1)
    execution_plan_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    dependency_artifact_sha256s: dict[str, Sha256]
    prompt_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_file_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    response_schema_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    model: str
    reasoning_effort: str
    artifact_file_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    artifact_semantic_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    root_trace_id: str
    logical_call_id: str


def execution_plan_sha256(plan: RevolutionRebuildExecutionPlan) -> str:
    return sha256_json(plan)


def validate_rebuild_checkpoint(
    checkpoint: RebuildCheckpoint,
    *,
    plan: RevolutionRebuildExecutionPlan,
    task: RebuildTask,
    artifact_bytes: bytes,
    artifact_semantic_sha256: str,
    dependency_artifact_sha256s: dict[str, str],
    rendered_prompt: str,
) -> RebuildCheckpoint:
    """Accept a resume checkpoint only when every executable input still matches."""

    expected = {
        "task_id": task.task_id,
        "task_ordinal": task.ordinal,
        "execution_plan_sha256": execution_plan_sha256(plan),
        "dependency_artifact_sha256s": dependency_artifact_sha256s,
        "prompt_sha256": hashlib.sha256(rendered_prompt.encode()).hexdigest(),
        "prompt_file_sha256": task.prompt_file_sha256,
        "response_schema_sha256": task.response_schema_sha256,
        "model": plan.model,
        "reasoning_effort": plan.reasoning_effort,
        "artifact_file_sha256": hashlib.sha256(artifact_bytes).hexdigest(),
        "artifact_semantic_sha256": artifact_semantic_sha256,
        "root_trace_id": plan.trace_id,
    }
    observed = checkpoint.model_dump(mode="json")
    for key, value in expected.items():
        if observed[key] != value:
            raise ValueError(f"rebuild checkpoint lineage drift: {task.task_id}.{key}")
    if set(dependency_artifact_sha256s) != set(task.depends_on):
        raise ValueError(f"rebuild checkpoint dependency coverage drift: {task.task_id}")
    return checkpoint


def _schema_sha(model: type[StrictStudyModel]) -> str:
    payload = json.dumps(
        model.model_json_schema(), sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def _task(
    *,
    ordinal: int,
    task_id: str,
    stage: RebuildStage,
    depends_on: list[str],
    output_path: str,
    response_model: type[StrictStudyModel],
    prompt_path: Path,
    prompt: str | None = None,
    prompt_is_exact: bool = False,
    case_id: str | None = None,
    need_id: str | None = None,
    chunk_index: int | None = None,
) -> RebuildTask:
    return RebuildTask(
        task_id=task_id,
        ordinal=ordinal,
        stage=stage,
        case_id=case_id,
        need_id=need_id,
        chunk_index=chunk_index,
        depends_on=depends_on,
        output_path=output_path,
        checkpoint_path=output_path.removesuffix(".json") + "_checkpoint.json",
        response_schema=response_model.__name__,
        response_schema_sha256=_schema_sha(response_model),
        prompt_path=str(prompt_path),
        prompt_file_sha256=sha256_path(prompt_path),
        prompt_sha256=(
            hashlib.sha256(prompt.encode()).hexdigest()
            if prompt and prompt_is_exact
            else None
        ),
        prompt_characters=len(prompt) if prompt else None,
        prompt_measurement_uses_semantic_placeholders=bool(
            prompt and not prompt_is_exact
        ),
        adaptive_prompt=not prompt_is_exact,
        max_output_tokens=STAGE_MAX_OUTPUT_TOKENS[stage],
    )


def compile_revolution_rebuild_plan(
    *,
    trace_id: str,
    retained_needs: list[RetainedNeedInput],
    design_brief: dict,
    accepted_design: CaseTraceDesignProposal,
    packets: list[CompleteCaseSourcePacket],
    anchors_by_case: dict[str, list],
    source_anchor_review_prompts_by_need: dict[str, list[str]],
) -> RevolutionRebuildExecutionPlan:
    """Compile the exact DAG; semantic-dependent prompts remain explicitly adaptive."""

    from pt.revolution_candidate_screening import PROMPT_PATH as SCREEN_PROMPT
    from pt.revolution_case_trace import (
        CASE_TRACE_PROMPT_PATH,
        DESIGN_AUDIT_PROMPT_PATH,
        DESIGN_PROMPT_PATH,
        TERMINAL_AUDIT_PROMPT_PATH,
    )
    from pt.revolution_review_dependence import PROMPT_PATH as DEPENDENCE_PROMPT
    from pt.revolution_source_development import (
        PACKET_REVIEW_PROMPT_PATH,
        PAIR_REVIEW_PROMPT_PATH,
    )
    from pt.revolution_bounded_source_assessment import (
        CHUNK_PROMPT_PATH,
        RECONCILIATION_PROMPT_PATH,
    )

    if len(retained_needs) != 6 or len(packets) != 2:
        raise ValueError("fresh rebuild plan requires six needs and two case packets")
    if set(source_anchor_review_prompts_by_need) != {
        item.need_id for item in retained_needs
    }:
        raise ValueError("source anchor-review prompts must cover all six needs")
    case_ids = [item.case_id for item in packets]
    if set(anchors_by_case) != set(case_ids):
        raise ValueError("anchor catalogs must cover both cases")
    tasks: list[RebuildTask] = []

    def add(**kwargs) -> str:
        task = _task(ordinal=len(tasks) + 1, **kwargs)
        tasks.append(task)
        return task.task_id

    assessment_ids = []
    for need in retained_needs:
        chunk_ids = []
        for index, prompt in enumerate(
            source_anchor_review_prompts_by_need[need.need_id], start=1
        ):
            chunk_ids.append(
                add(
                    task_id=f"source_review_{need.need_id}_{index:02d}",
                    stage="source_anchor_review",
                    depends_on=[],
                    output_path=f"source_assessments/{need.need_id}/chunk_{index:02d}.json",
                    response_model=SourceAnchorReviewChunkResponse,
                    prompt_path=CHUNK_PROMPT_PATH,
                    prompt=prompt,
                    prompt_is_exact=True,
                    case_id=need.case_id,
                    need_id=need.need_id,
                    chunk_index=index,
                )
            )
        assessment_ids.append(
            add(
                task_id=f"reconcile_{need.need_id}",
                stage="source_assessment_reconciliation",
                depends_on=chunk_ids,
                output_path=f"source_assessments/{need.need_id}.json",
                response_model=SourceAssessmentProposal,
                prompt_path=RECONCILIATION_PROMPT_PATH,
                case_id=need.case_id,
                need_id=need.need_id,
            )
        )
    pair_review = add(
        task_id="source_pair_review",
        stage="source_pair_review",
        depends_on=assessment_ids[:2],
        output_path="source_reviews/pair_review.json",
        response_model=PairedSourceReview,
        prompt_path=PAIR_REVIEW_PROMPT_PATH,
    )
    packet_review = add(
        task_id="source_packet_review",
        stage="source_packet_review",
        depends_on=[*assessment_ids, pair_review],
        output_path="source_reviews/packet_review.json",
        response_model=SourcePacketCompletenessReview,
        prompt_path=PACKET_REVIEW_PROMPT_PATH,
    )
    design_prompt = render_design_prompt(design_brief)
    design_task = add(
        task_id="design_proposal",
        stage="design_proposal",
        depends_on=[packet_review],
        output_path="case_traces/design_proposal.json",
        response_model=CaseTraceDesignProposal,
        prompt_path=DESIGN_PROMPT_PATH,
        prompt=design_prompt,
    )
    design_audit = add(
        task_id="design_audit",
        stage="design_audit",
        depends_on=[design_task],
        output_path="case_traces/design_audit.json",
        response_model=CaseTraceDesignAudit,
        prompt_path=DESIGN_AUDIT_PROMPT_PATH,
    )
    screening_by_case: dict[str, list[str]] = {}
    for packet in packets:
        screening_by_case[packet.case_id] = []
        chunks = build_screening_chunks(
            packet=packet, anchors=anchors_by_case[packet.case_id]
        )
        for index, chunk in enumerate(chunks, start=1):
            prompt, _ = render_screening_prompt(
                design=accepted_design,
                packet=packet,
                chunk=chunk,
                chunk_index=index,
            )
            screening_by_case[packet.case_id].append(
                add(
                    task_id=f"screen_{packet.case_id}_{index:02d}",
                    stage="candidate_screening",
                    depends_on=[design_audit],
                    output_path=f"screening/{packet.case_id}/chunk_{index:02d}.json",
                    response_model=CandidateScreeningChunkResponse,
                    prompt_path=SCREEN_PROMPT,
                    prompt=prompt,
                    case_id=packet.case_id,
                    chunk_index=index,
                )
            )
    trace_tasks = []
    for packet in packets:
        trace_tasks.append(
            add(
                task_id=f"trace_{packet.case_id}",
                stage="case_trace",
                depends_on=screening_by_case[packet.case_id],
                output_path=f"case_traces/{packet.case_id}/proposal.json",
                response_model=CaseTraceProposal,
                prompt_path=CASE_TRACE_PROMPT_PATH,
                case_id=packet.case_id,
            )
        )
    terminal = add(
        task_id="terminal_audit",
        stage="terminal_audit",
        depends_on=trace_tasks,
        output_path="case_traces/terminal_audit.json",
        response_model=CaseTraceTerminalAudit,
        prompt_path=TERMINAL_AUDIT_PROMPT_PATH,
    )
    for packet in packets:
        add(
            task_id=f"dependence_{packet.case_id}",
            stage="dependence_plan",
            depends_on=[terminal],
            output_path=f"review_packets/{packet.case_id}/dependence.json",
            response_model=ReviewDependencePlanResponse,
            prompt_path=DEPENDENCE_PROMPT,
            case_id=packet.case_id,
        )
    if len(tasks) != EXPECTED_TASK_COUNT:
        raise AssertionError(f"expected {EXPECTED_TASK_COUNT} tasks, got {len(tasks)}")
    return RevolutionRebuildExecutionPlan(
        schema_version="plan043-revolution-rebuild-execution-plan/v1",
        trace_id=trace_id,
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
        aggregate_admission_cap_usd=AGGREGATE_ADMISSION_CAP_USD,
        budget_status="frozen_unexposed",
        pricing_contract_sha256=sha256_json(
            {
                "model": MODEL,
                "source": "litellm.model_cost[gpt-5.6-luna]",
                "input_cost_per_token_usd": INPUT_COST_PER_TOKEN_USD,
                "output_cost_per_token_usd": OUTPUT_COST_PER_TOKEN_USD,
            }
        ),
        input_cost_per_token_usd=INPUT_COST_PER_TOKEN_USD,
        output_cost_per_token_usd=OUTPUT_COST_PER_TOKEN_USD,
        conservative_input_token_bound=sum(
            item.prompt_characters or MAX_RENDERED_PROMPT_CHARS for item in tasks
        ),
        maximum_output_token_bound=sum(item.max_output_tokens for item in tasks),
        base_cost_bound_usd=(
            sum(item.prompt_characters or MAX_RENDERED_PROMPT_CHARS for item in tasks)
            * INPUT_COST_PER_TOKEN_USD
            + sum(item.max_output_tokens for item in tasks)
            * OUTPUT_COST_PER_TOKEN_USD
        ),
        contingency_multiplier=COST_CONTINGENCY_MULTIPLIER,
        paid_exposure_authorized=False,
        retained_source_custody=retained_needs,
        retained_anchor_counts={key: len(value) for key, value in anchors_by_case.items()},
        checkpoint_required_fields=[
            "task_id",
            "task_ordinal",
            "execution_plan_sha256",
            "dependency_artifact_sha256s",
            "prompt_sha256",
            "prompt_file_sha256",
            "response_schema_sha256",
            "model",
            "reasoning_effort",
            "artifact_file_sha256",
            "artifact_semantic_sha256",
            "root_trace_id",
            "logical_call_id",
        ],
        tasks=tasks,
        non_claims=[
            "Compilation and provider-free replay do not establish semantic validity.",
            "The frozen aggregate ceiling does not authorize dispatch or expert exposure.",
            "Retained acquisition custody is fixed; no source is silently re-fetched.",
        ],
    )
