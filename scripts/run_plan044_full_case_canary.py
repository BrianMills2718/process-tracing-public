#!/usr/bin/env python3
"""Prepare or execute a frozen two-case full-case and projection cohort."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Literal, cast
from uuid import uuid4

from pydantic import Field, model_validator

from pt.llm import llm_run_config
from pt.revolution_full_case import (
    MAX_FULL_CASE_AUDIT_PROMPT_CHARS,
    MAX_FULL_CASE_REPAIR_PROMPT_CHARS,
    FullCaseStudy,
    FullCaseStudyAudit,
    FullCaseStudyProposal,
    FullCaseStudyRepair,
    apply_full_case_repair,
    bind_full_case_lineage,
    build_comparative_source_catalog,
    conservatively_bind_full_case_to_packet,
    inherit_missing_source_criticisms,
    full_case_study_legacy_compatible_sha256,
    materialize_full_case_study,
    render_full_case_audit_prompt,
    render_full_case_prompt,
    run_full_case_audit,
    run_full_case_candidate,
    run_full_case_repair,
    validate_full_case_audit,
    validate_full_case_proposal,
)
from pt.revolution_full_case_projection import (
    ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    FullCaseComparativeProjection,
    FullCaseComparativeProjectionAudit,
    FullCaseComparativeProjectionRepair,
    FullCaseComparativeSourceCatalog,
    apply_projection_repair,
    bind_projection_audit_target_ids,
    conservatively_bind_projection_to_source,
    conservatively_complete_projection_audit,
    materialize_accepted_projection,
    validate_projection_against_source,
    validate_projection_against_study,
    validate_projection_audit,
    validate_projection_repair,
)
from pt.revolution_full_case_projection_producer import (
    MAX_PROJECTION_AUDIT_PROMPT_CHARS,
    MAX_PROJECTION_PROMPT_CHARS,
    MAX_PROJECTION_REPAIR_AUDIT_PROMPT_CHARS,
    MAX_PROJECTION_REPAIR_PROMPT_CHARS,
    render_projection_audit_prompt,
    run_projection_candidate,
    run_projection_audit_candidate,
    run_projection_repair,
    run_projection_reaudit,
)
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import sha256_json, sha256_path, write_json
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import CaseTrace, CaseTraceDesignProposal, CompleteCaseSourcePacket, StrictStudyModel


ROMANIA_CASE_ID = "case_10ab0a304e6c740a3a19"
MYANMAR_CASE_ID = "case_0dd48cb9920ee1627483"
FRANCE_CASE_ID = "case_829e1f5a806ecf64cd5d"
HUNGARY_CASE_ID = "case_df5e5dd293f3bf14155c"
RUSSIA_1905_CASE_ID = "case_79dc55f30d6425331536"
FEBRUARY_1917_CASE_ID = "case_6102c81eae146d4f1bf2"
EAST_GERMANY_1953_CASE_ID = "case_0924a7811344e3cedeeb"
VELVET_CASE_ID = "case_414625cdf018aed83266"
IRAN_CASE_ID = "case_c9a372ce5364d2c9f184"
MAY_1968_CASE_ID = "case_00adb6a1581564863393"
CASE_IDS = (ROMANIA_CASE_ID, MYANMAR_CASE_ID)
type CohortId = Literal[
    "romania_myanmar",
    "france_hungary",
    "russia_1905_february_1917",
    "east_germany_velvet",
    "iran_may1968_boundary",
]
COHORTS = {
    "romania_myanmar": {
        "case_ids": CASE_IDS,
        "trace_dir": "case_traces/plan041_slice_c_v1",
        "packet_dir": "source_development/plan041_slice_b_v1/cases",
    },
    "france_hungary": {
        "case_ids": (FRANCE_CASE_ID, HUNGARY_CASE_ID),
        "trace_dir": "case_traces/plan044_france_hungary_v1",
        "packet_dir": "source_development/plan044_france_hungary_complete_v2/cases",
    },
    "russia_1905_february_1917": {
        "case_ids": (RUSSIA_1905_CASE_ID, FEBRUARY_1917_CASE_ID),
        "trace_dir": "case_traces/plan044_russia_v1",
        "packet_dir": "source_development/plan044_russia_complete_v1/cases",
    },
    "east_germany_velvet": {
        "case_ids": (EAST_GERMANY_1953_CASE_ID, VELVET_CASE_ID),
        "trace_dir": "case_traces/plan044_east_germany_velvet_v1",
        "packet_dir": "source_development/plan044_east_germany_velvet_complete_v1/cases",
    },
    "iran_may1968_boundary": {
        "case_ids": (IRAN_CASE_ID, MAY_1968_CASE_ID),
        "trace_dir": "case_traces/plan044_iran_may1968_v1",
        "packet_dir": "source_development/plan044_iran_may1968_complete_v2/cases",
    },
}
MODEL: Literal["openrouter/openai/gpt-5.6-luna"] = "openrouter/openai/gpt-5.6-luna"
REASONING_EFFORT: Literal["medium"] = "medium"
PLANNED_LOGICAL_CALLS: Literal[8] = 8
MAX_LOGICAL_CALLS: Literal[20] = 20
# The original user authorization was $1.50. The complete two-round repair
# envelope fits below that ceiling; actual accepted/blocked cohort attempts are
# still aggregated explicitly in the final readout.
MAX_SETTLED_COST_USD = 1.50
INPUT_COST_PER_MILLION_USD = 0.50
OUTPUT_COST_PER_MILLION_USD = 3.00
FULL_CASE_MAX_OUTPUT_TOKENS = 24_000
FULL_CASE_AUDIT_MAX_OUTPUT_TOKENS = 20_000
PROJECTION_MAX_OUTPUT_TOKENS = 18_000
PROJECTION_AUDIT_MAX_OUTPUT_TOKENS = 16_000
FULL_CASE_REPAIR_MAX_OUTPUT_TOKENS = 12_000
PROJECTION_REPAIR_MAX_OUTPUT_TOKENS = 12_000


class CanaryCasePlan(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    provisional_outcome: Literal[
        "revolutionary_transformation", "non_transformation", "indeterminate"
    ]
    design_path: str
    design_sha256: str
    preliminary_trace_path: str
    preliminary_trace_sha256: str
    source_packet_path: str
    source_packet_sha256: str
    producer_prompt_chars: int = Field(gt=0)
    producer_prompt_estimated_tokens_at_four_chars: int = Field(gt=0)
    producer_prompt_sha256: str


class FullCaseCanaryPlan(StrictStudyModel):
    schema_version: Literal["plan044-full-case-canary-plan/v1"]
    repository_revision: str = Field(min_length=40, max_length=40)
    model: Literal["openrouter/openai/gpt-5.6-luna"]
    reasoning_effort: Literal["medium"]
    protocol_sha256: str
    study_path: str
    study_sha256: str
    cohort_id: CohortId = "romania_myanmar"
    cases: list[CanaryCasePlan] = Field(min_length=2, max_length=2)
    stage_order: list[str] = Field(min_length=4, max_length=4)
    planned_logical_calls: Literal[8]
    maximum_logical_calls: Literal[20]
    exact_producer_input_tokens_at_four_chars: int = Field(gt=0)
    deferred_prompt_input_token_ceiling: int = Field(gt=0)
    structured_schema_input_tokens_at_four_chars: int = Field(gt=0)
    total_input_token_envelope: int = Field(gt=0)
    total_output_token_envelope: int = Field(gt=0)
    single_attempt_cost_envelope_usd: float = Field(gt=0)
    expected_cost_estimate_usd: float = Field(gt=0)
    max_settled_cost_usd: float = Field(ge=1.50, le=1.50)
    paid_dispatch_authorized: Literal[False]

    @model_validator(mode="after")
    def _coherent_plan(self) -> FullCaseCanaryPlan:
        expected_case_ids = set(COHORTS[self.cohort_id]["case_ids"])
        if {item.case_id for item in self.cases} != expected_case_ids:
            raise ValueError(f"canary plan requires exact {self.cohort_id} cases")
        if {item.provisional_outcome for item in self.cases} != {
            "revolutionary_transformation",
            "non_transformation",
        }:
            raise ValueError("canary plan requires opposite frozen outcomes")
        if self.planned_logical_calls != len(self.cases) * len(self.stage_order):
            raise ValueError("canary logical-call count does not match cases and stages")
        if self.maximum_logical_calls != self.planned_logical_calls + 6 * len(self.cases):
            raise ValueError(
                "canary maximum must allow two full-case and one projection repair/re-audit rounds"
            )
        if self.single_attempt_cost_envelope_usd >= self.max_settled_cost_usd:
            raise ValueError("canary hard budget must retain retry and estimation contingency")
        return self


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _write_json(path: Path, value: Any) -> None:
    write_json(path, value)


def _write_progress(
    output_dir: Path,
    *,
    status: Literal["running", "complete"],
    completed: list[dict[str, str]],
) -> None:
    _write_json(
        output_dir / "progress.json",
        {"status": status, "completed": completed},
    )


def _git(repo_root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    ).stdout.strip()


def execution_trace_for_budget_scope(scope: str, *, attempt_id: str) -> str:
    """Build the slash-delimited descendant required by the shared budget contract."""

    if not scope or "/" in attempt_id or not attempt_id:
        raise ValueError("budget scope and single-segment attempt ID are required")
    return f"{scope}/attempts/{attempt_id}"


def _paths(
    data_root: Path, *, cohort_id: CohortId = "romania_myanmar"
) -> dict[str, Path]:
    root = data_root / "revolution_study/v1"
    cohort = COHORTS[cohort_id]
    case_ids = cohort["case_ids"]
    pair = root / str(cohort["trace_dir"])
    packets = root / str(cohort["packet_dir"])
    return {
        "study": root / "ncase_studies/plan044_adoption_v8/study.json",
        "design": pair / "accepted_design.json",
        **{
            f"trace:{case_id}": pair / "cases" / case_id / "case_trace.json"
            for case_id in case_ids
        },
        **{
            f"packet:{case_id}": packets / case_id / "complete_source_packet.json"
            for case_id in case_ids
        },
    }


def _load_inputs(data_root: Path, *, cohort_id: CohortId = "romania_myanmar"):
    paths = _paths(data_root, cohort_id=cohort_id)
    case_ids = COHORTS[cohort_id]["case_ids"]
    study = RevolutionNCaseStudy.model_validate_json(paths["study"].read_text(encoding="utf-8"))
    design = CaseTraceDesignProposal.model_validate_json(
        paths["design"].read_text(encoding="utf-8")
    )
    traces = {
        case_id: CaseTrace.model_validate_json(
            paths[f"trace:{case_id}"].read_text(encoding="utf-8")
        )
        for case_id in case_ids
    }
    packets = {
        case_id: CompleteCaseSourcePacket.model_validate_json(
            paths[f"packet:{case_id}"].read_text(encoding="utf-8")
        )
        for case_id in case_ids
    }
    return paths, study, design, traces, packets


def build_canary_plan(
    *,
    data_root: Path,
    repository_revision: str,
    cohort_id: CohortId = "romania_myanmar",
) -> FullCaseCanaryPlan:
    paths, study, design, traces, packets = _load_inputs(
        data_root, cohort_id=cohort_id
    )
    case_ids = cast(tuple[str, str], COHORTS[cohort_id]["case_ids"])
    case_by_id = {item.case_id: item for item in study.cases}
    cases: list[CanaryCasePlan] = []
    exact_input_tokens = 0
    for case_id in case_ids:
        prompt = render_full_case_prompt(
            study=study,
            design=design,
            preliminary_trace=traces[case_id],
            packet=packets[case_id],
            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
        )
        estimated_tokens = (len(prompt) + 3) // 4
        exact_input_tokens += estimated_tokens
        case = case_by_id[case_id]
        cases.append(
            CanaryCasePlan(
                case_id=case_id,
                episode_name=case.episode_name,
                provisional_outcome=case.provisional_outcome,
                design_path=str(paths["design"]),
                design_sha256=sha256_json(design),
                preliminary_trace_path=str(paths[f"trace:{case_id}"]),
                preliminary_trace_sha256=sha256_json(traces[case_id]),
                source_packet_path=str(paths[f"packet:{case_id}"]),
                source_packet_sha256=sha256_json(packets[case_id]),
                producer_prompt_chars=len(prompt),
                producer_prompt_estimated_tokens_at_four_chars=estimated_tokens,
                producer_prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
            )
        )
    deferred_tokens = (
        len(case_ids)
        * (
            3 * MAX_FULL_CASE_AUDIT_PROMPT_CHARS
            + 2 * MAX_FULL_CASE_REPAIR_PROMPT_CHARS
            + MAX_PROJECTION_PROMPT_CHARS
            + MAX_PROJECTION_AUDIT_PROMPT_CHARS
            + MAX_PROJECTION_REPAIR_PROMPT_CHARS
            + MAX_PROJECTION_REPAIR_AUDIT_PROMPT_CHARS
        )
        + 3
    ) // 4
    schema_chars = len(json.dumps(FullCaseStudyProposal.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseStudyAudit.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseStudyRepair.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseStudyAudit.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseStudyRepair.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseStudyAudit.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseComparativeProjection.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseComparativeProjectionAudit.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseComparativeProjectionRepair.model_json_schema())) * 2
    schema_chars += len(json.dumps(FullCaseComparativeProjectionAudit.model_json_schema())) * 2
    schema_tokens = (schema_chars + 3) // 4
    total_input = exact_input_tokens + deferred_tokens + schema_tokens
    total_output = len(case_ids) * (
        FULL_CASE_MAX_OUTPUT_TOKENS
        + 3 * FULL_CASE_AUDIT_MAX_OUTPUT_TOKENS
        + 2 * FULL_CASE_REPAIR_MAX_OUTPUT_TOKENS
        + PROJECTION_MAX_OUTPUT_TOKENS
        + 2 * PROJECTION_AUDIT_MAX_OUTPUT_TOKENS
        + PROJECTION_REPAIR_MAX_OUTPUT_TOKENS
    )
    input_envelope_cost = total_input * INPUT_COST_PER_MILLION_USD / 1_000_000
    output_envelope_cost = total_output * OUTPUT_COST_PER_MILLION_USD / 1_000_000
    single_attempt_cost = input_envelope_cost + output_envelope_cost
    expected_cost = input_envelope_cost + 0.4 * output_envelope_cost
    return FullCaseCanaryPlan(
        schema_version="plan044-full-case-canary-plan/v1",
        repository_revision=repository_revision,
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
        study_path=str(paths["study"]),
        study_sha256=sha256_json(study),
        cohort_id=cohort_id,
        cases=cases,
        stage_order=[
            "full_case_producer",
            "full_case_separate_audit",
            "projection_producer",
            "projection_separate_audit",
        ],
        planned_logical_calls=PLANNED_LOGICAL_CALLS,
        maximum_logical_calls=MAX_LOGICAL_CALLS,
        exact_producer_input_tokens_at_four_chars=exact_input_tokens,
        deferred_prompt_input_token_ceiling=deferred_tokens,
        structured_schema_input_tokens_at_four_chars=schema_tokens,
        total_input_token_envelope=total_input,
        total_output_token_envelope=total_output,
        single_attempt_cost_envelope_usd=round(single_attempt_cost, 6),
        expected_cost_estimate_usd=round(expected_cost, 6),
        max_settled_cost_usd=MAX_SETTLED_COST_USD,
        paid_dispatch_authorized=False,
    )


def _load_proposal_checkpoint_imports(
    *,
    predecessor_dir: Path | None,
    study: RevolutionNCaseStudy,
    design: CaseTraceDesignProposal,
    traces: dict[str, CaseTrace],
    packets: dict[str, CompleteCaseSourcePacket],
    case_ids: tuple[str, str],
) -> tuple[dict[str, FullCaseStudyProposal], list[dict[str, str]]]:
    """Validate and bind provider-produced proposal checkpoints from one predecessor."""

    if predecessor_dir is None:
        return {}, []
    predecessor_manifest_path = predecessor_dir / "manifest.json"
    predecessor_manifest = json.loads(
        predecessor_manifest_path.read_text(encoding="utf-8")
    )
    attempts = predecessor_manifest.get("execution_attempts", [])
    if len(attempts) != 1:
        raise ValueError(
            "checkpoint import requires one unambiguous predecessor execution attempt"
        )
    execution_trace_id = attempts[0].get("execution_trace_id")
    if not isinstance(execution_trace_id, str) or not execution_trace_id:
        raise ValueError("checkpoint predecessor lacks an execution trace")

    proposals: dict[str, FullCaseStudyProposal] = {}
    imports: list[dict[str, str]] = []
    for case_id in case_ids:
        source_path = predecessor_dir / "cases" / case_id / "full_case_proposal.json"
        if not source_path.exists():
            continue
        proposal = FullCaseStudyProposal.model_validate_json(
            source_path.read_text(encoding="utf-8")
        )
        validate_full_case_proposal(
            proposal,
            study=study,
            design=design,
            preliminary_trace=traces[case_id],
            packet=packets[case_id],
            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
        )
        predecessor_import = next(
            (
                item
                for item in predecessor_manifest.get("checkpoint_imports", [])
                if item.get("case_id") == case_id
            ),
            None,
        )
        producer_trace_id = (
            predecessor_import["producer_trace_id"]
            if predecessor_import is not None
            and isinstance(predecessor_import.get("producer_trace_id"), str)
            else f"{execution_trace_id}/{case_id}/full-case"
        )
        proposals[case_id] = proposal
        imported: dict[str, str] = {
            "case_id": case_id,
            "artifact_kind": "full_case_proposal",
            "source_path": str(source_path),
            "source_sha256": sha256_path(source_path),
            "semantic_sha256": sha256_json(proposal),
            "producer_trace_id": producer_trace_id,
            "predecessor_manifest_path": str(predecessor_manifest_path),
            "predecessor_manifest_sha256": sha256_path(predecessor_manifest_path),
        }
        audit_path = predecessor_dir / "cases" / case_id / "full_case_audit_initial.json"
        audit: FullCaseStudyAudit | None = None
        if audit_path.exists():
            audit = FullCaseStudyAudit.model_validate_json(
                audit_path.read_text(encoding="utf-8")
            )
            validate_full_case_audit(audit, proposal=proposal)
            initial_audit_trace_id = (
                predecessor_import["initial_audit_trace_id"]
                if predecessor_import is not None
                and isinstance(
                    predecessor_import.get("initial_audit_trace_id"), str
                )
                else f"{execution_trace_id}/{case_id}/full-case-audit"
            )
            imported.update(
                {
                    "initial_audit_source_path": str(audit_path),
                    "initial_audit_source_sha256": sha256_path(audit_path),
                    "initial_audit_semantic_sha256": sha256_json(audit),
                    "initial_audit_trace_id": initial_audit_trace_id,
                }
            )
        predecessor_case_dir = predecessor_dir / "cases" / case_id
        effective_proposal = proposal
        effective_audit = audit
        effective_producer_trace_id = producer_trace_id
        effective_audit_trace_id = imported.get("initial_audit_trace_id")
        full_case_repair_path = predecessor_case_dir / "full_case_repair.json"
        revised_full_case_path = (
            predecessor_case_dir / "full_case_proposal_revised.json"
        )
        final_full_case_audit_path = predecessor_case_dir / "full_case_audit.json"
        has_full_case_repair_checkpoint = (
            full_case_repair_path.exists() or revised_full_case_path.exists()
        )
        if has_full_case_repair_checkpoint:
            if not all(
                path.exists()
                for path in (
                    full_case_repair_path,
                    revised_full_case_path,
                    final_full_case_audit_path,
                )
            ) or audit is None:
                raise ValueError("full-case repair checkpoint is incomplete")
            full_case_repair = FullCaseStudyRepair.model_validate_json(
                full_case_repair_path.read_text(encoding="utf-8")
            )
            revised_full_case = FullCaseStudyProposal.model_validate_json(
                revised_full_case_path.read_text(encoding="utf-8")
            )
            expected_revised_full_case = apply_full_case_repair(
                full_case_repair,
                proposal=proposal,
                audit=audit,
            )
            if sha256_json(revised_full_case) != sha256_json(
                expected_revised_full_case
            ):
                raise ValueError("full-case repair checkpoint drift")
            validate_full_case_proposal(
                revised_full_case,
                study=study,
                design=design,
                preliminary_trace=traces[case_id],
                packet=packets[case_id],
                protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
            )
            final_full_case_audit = FullCaseStudyAudit.model_validate_json(
                final_full_case_audit_path.read_text(encoding="utf-8")
            )
            validate_full_case_audit(
                final_full_case_audit,
                proposal=revised_full_case,
            )
            full_case_repair_trace_id = (
                predecessor_import["full_case_repair_trace_id"]
                if predecessor_import is not None
                and isinstance(
                    predecessor_import.get("full_case_repair_trace_id"), str
                )
                else f"{execution_trace_id}/{case_id}/full-case-repair"
            )
            final_full_case_audit_trace_id = (
                predecessor_import["final_full_case_audit_trace_id"]
                if predecessor_import is not None
                and isinstance(
                    predecessor_import.get("final_full_case_audit_trace_id"), str
                )
                else f"{execution_trace_id}/{case_id}/full-case-reaudit"
            )
            imported.update(
                {
                    "full_case_repair_source_path": str(full_case_repair_path),
                    "full_case_repair_semantic_sha256": sha256_json(
                        full_case_repair
                    ),
                    "full_case_repair_trace_id": full_case_repair_trace_id,
                    "revised_full_case_source_path": str(revised_full_case_path),
                    "revised_full_case_semantic_sha256": sha256_json(revised_full_case),
                    "final_full_case_audit_source_path": str(
                        final_full_case_audit_path
                    ),
                    "final_full_case_audit_semantic_sha256": sha256_json(
                        final_full_case_audit
                    ),
                    "final_full_case_audit_trace_id": (
                        final_full_case_audit_trace_id
                    ),
                }
            )
            effective_proposal = revised_full_case
            effective_audit = final_full_case_audit
            effective_producer_trace_id = full_case_repair_trace_id
            effective_audit_trace_id = final_full_case_audit_trace_id
        elif final_full_case_audit_path.exists():
            if audit is None:
                raise ValueError(
                    "terminal full-case audit requires an initial audit checkpoint"
                )
            terminal_audit = FullCaseStudyAudit.model_validate_json(
                final_full_case_audit_path.read_text(encoding="utf-8")
            )
            validate_full_case_audit(terminal_audit, proposal=proposal)
            if sha256_json(terminal_audit) != sha256_json(audit):
                raise ValueError(
                    "terminal full-case audit without repair differs from initial audit"
                )
        second_repair_path = predecessor_case_dir / "full_case_repair_round_2.json"
        second_revised_path = (
            predecessor_case_dir / "full_case_proposal_revised_round_2.json"
        )
        second_audit_path = predecessor_case_dir / "full_case_audit_round_2.json"
        if any(
            path.exists()
            for path in (second_repair_path, second_revised_path, second_audit_path)
        ):
            if not all(
                path.exists()
                for path in (second_repair_path, second_revised_path, second_audit_path)
            ) or effective_audit is None:
                raise ValueError("second full-case repair checkpoint is incomplete")
            second_repair = FullCaseStudyRepair.model_validate_json(
                second_repair_path.read_text(encoding="utf-8")
            )
            second_revised = FullCaseStudyProposal.model_validate_json(
                second_revised_path.read_text(encoding="utf-8")
            )
            expected_second_revised = apply_full_case_repair(
                second_repair,
                proposal=effective_proposal,
                audit=effective_audit,
            )
            if sha256_json(second_revised) != sha256_json(expected_second_revised):
                raise ValueError("second full-case repair checkpoint drift")
            second_audit = FullCaseStudyAudit.model_validate_json(
                second_audit_path.read_text(encoding="utf-8")
            )
            validate_full_case_audit(second_audit, proposal=second_revised)
            second_repair_trace_id = (
                predecessor_import["second_full_case_repair_trace_id"]
                if predecessor_import is not None
                and isinstance(
                    predecessor_import.get("second_full_case_repair_trace_id"), str
                )
                else f"{execution_trace_id}/{case_id}/full-case-repair-round-2"
            )
            second_audit_trace_id = (
                predecessor_import["second_full_case_audit_trace_id"]
                if predecessor_import is not None
                and isinstance(
                    predecessor_import.get("second_full_case_audit_trace_id"), str
                )
                else f"{execution_trace_id}/{case_id}/full-case-reaudit-round-2"
            )
            imported.update(
                {
                    "second_full_case_repair_source_path": str(second_repair_path),
                    "second_full_case_repair_trace_id": second_repair_trace_id,
                    "second_revised_full_case_source_path": str(second_revised_path),
                    "second_full_case_audit_source_path": str(second_audit_path),
                    "second_full_case_audit_trace_id": second_audit_trace_id,
                }
            )
            effective_proposal = second_revised
            effective_audit = second_audit
            effective_producer_trace_id = second_repair_trace_id
            effective_audit_trace_id = second_audit_trace_id
        projection_repair_path = predecessor_case_dir / "projection_repair.json"
        revised_projection_path = (
            predecessor_case_dir / "projection_proposal_revised.json"
        )
        has_repair_checkpoint = (
            projection_repair_path.exists() and revised_projection_path.exists()
        )
        projection_path = (
            predecessor_case_dir / "projection_proposal.json"
            if has_repair_checkpoint
            else revised_projection_path
            if revised_projection_path.exists()
            else predecessor_case_dir / "projection_proposal.json"
        )
        if projection_path.exists():
            if effective_audit is None or effective_audit.disposition != "accepted":
                raise ValueError("projection checkpoint import requires an accepted case audit")
            full_case = materialize_full_case_study(
                proposal=effective_proposal,
                audit=effective_audit,
                preliminary_trace=traces[case_id],
                producer_trace_id=effective_producer_trace_id,
                audit_trace_id=str(effective_audit_trace_id),
            )
            catalog = build_comparative_source_catalog(full_case=full_case, study=study)
            projection = FullCaseComparativeProjection.model_validate_json(
                projection_path.read_text(encoding="utf-8")
            )
            legacy_full_case_sha256 = full_case_study_legacy_compatible_sha256(
                full_case
            )
            if (
                projection.full_case_semantic_sha256 == legacy_full_case_sha256
                and catalog.full_case_semantic_sha256 != legacy_full_case_sha256
            ):
                catalog = FullCaseComparativeSourceCatalog.model_validate(
                    catalog.model_copy(
                        update={
                            "full_case_semantic_sha256": legacy_full_case_sha256
                        }
                    ).model_dump(mode="json")
                )
            validate_projection_against_source(projection, source=catalog)
            validate_projection_against_study(projection, study=study)
            if projection_path == revised_projection_path:
                projection_trace_id = (
                    f"{execution_trace_id}/{case_id}/projection-repair"
                )
                projection_checkpoint_stage = "projection_proposal_revised"
            else:
                predecessor_projection_import = (
                    predecessor_import
                    if predecessor_import is not None
                    and isinstance(
                        predecessor_import.get("projection_trace_id"), str
                    )
                    else None
                )
                projection_trace_id = (
                    predecessor_projection_import["projection_trace_id"]
                    if predecessor_projection_import is not None
                    else f"{execution_trace_id}/{case_id}/projection"
                )
                projection_checkpoint_stage = "projection_proposal"
            imported.update(
                {
                    "projection_source_path": str(projection_path),
                    "projection_source_sha256": sha256_path(projection_path),
                    "projection_semantic_sha256": sha256_json(projection),
                    "projection_trace_id": projection_trace_id,
                    "projection_checkpoint_stage": projection_checkpoint_stage,
                }
            )
            final_projection_audit_path = (
                predecessor_case_dir / "projection_audit.json"
            )
            projection_audit_path = (
                predecessor_case_dir / "projection_audit_initial.json"
                if has_repair_checkpoint
                else final_projection_audit_path
                if final_projection_audit_path.exists()
                else predecessor_case_dir / "projection_audit_initial.json"
            )
            if has_repair_checkpoint and not projection_audit_path.exists():
                raise ValueError(
                    "projection repair checkpoint requires its initial audit"
                )
            if projection_audit_path.exists():
                projection_audit = (
                    FullCaseComparativeProjectionAudit.model_validate_json(
                        projection_audit_path.read_text(encoding="utf-8")
                    )
                )
                validate_projection_audit(projection_audit, proposal=projection)
                if projection_audit_path == final_projection_audit_path:
                    projection_audit_trace_id = (
                        f"{execution_trace_id}/{case_id}/projection-reaudit"
                    )
                    projection_audit_checkpoint_stage = "projection_audit"
                else:
                    projection_audit_trace_id = (
                        predecessor_import["projection_audit_trace_id"]
                        if predecessor_import is not None
                        and isinstance(
                            predecessor_import.get("projection_audit_trace_id"), str
                        )
                        else f"{execution_trace_id}/{case_id}/projection-audit"
                    )
                    projection_audit_checkpoint_stage = "projection_audit_initial"
                imported.update(
                    {
                        "projection_audit_source_path": str(projection_audit_path),
                        "projection_audit_source_sha256": sha256_path(
                            projection_audit_path
                        ),
                        "projection_audit_semantic_sha256": sha256_json(
                            projection_audit
                        ),
                        "projection_audit_trace_id": projection_audit_trace_id,
                        "projection_audit_checkpoint_stage": (
                            projection_audit_checkpoint_stage
                        ),
                    }
                )
            if has_repair_checkpoint:
                projection_repair = (
                    FullCaseComparativeProjectionRepair.model_validate_json(
                        projection_repair_path.read_text(encoding="utf-8")
                    )
                )
                validate_projection_repair(
                    projection_repair,
                    proposal=projection,
                    audit=projection_audit,
                )
                revised_projection = (
                    FullCaseComparativeProjection.model_validate_json(
                        revised_projection_path.read_text(encoding="utf-8")
                    )
                )
                expected_revised_projection = conservatively_bind_projection_to_source(
                    apply_projection_repair(
                        projection_repair,
                        proposal=projection,
                        audit=projection_audit,
                    ),
                    source=catalog,
                )
                normalized_revised_projection = (
                    conservatively_bind_projection_to_source(
                        revised_projection,
                        source=catalog,
                    )
                )
                if sha256_json(normalized_revised_projection) != sha256_json(
                    expected_revised_projection
                ):
                    raise ValueError("projection repair checkpoint drift")
                validate_projection_against_source(
                    revised_projection,
                    source=catalog,
                )
                validate_projection_against_study(
                    revised_projection,
                    study=study,
                )
                imported.update(
                    {
                        "projection_repair_source_path": str(projection_repair_path),
                        "projection_repair_source_sha256": sha256_path(
                            projection_repair_path
                        ),
                        "projection_repair_semantic_sha256": sha256_json(
                            projection_repair
                        ),
                        "projection_repair_trace_id": (
                            predecessor_import["projection_repair_trace_id"]
                            if predecessor_import is not None
                            and isinstance(
                                predecessor_import.get("projection_repair_trace_id"),
                                str,
                            )
                            else f"{execution_trace_id}/{case_id}/projection-repair"
                        ),
                        "revised_projection_source_path": str(
                            revised_projection_path
                        ),
                        "revised_projection_source_sha256": sha256_path(
                            revised_projection_path
                        ),
                        "revised_projection_semantic_sha256": sha256_json(
                            revised_projection
                        ),
                    }
                )
                repair_aware_audit_path = (
                    predecessor_case_dir / "projection_audit_repair_aware.json"
                )
                accepted_projection_path = predecessor_case_dir / "projection.json"
                if repair_aware_audit_path.exists() != accepted_projection_path.exists():
                    raise ValueError(
                        "accepted projection checkpoint requires both audit and projection"
                    )
                if repair_aware_audit_path.exists():
                    repair_aware_audit = (
                        FullCaseComparativeProjectionAudit.model_validate_json(
                            repair_aware_audit_path.read_text(encoding="utf-8")
                        )
                    )
                    validate_projection_audit(
                        repair_aware_audit,
                        proposal=revised_projection,
                    )
                    accepted_projection = (
                        FullCaseComparativeProjection.model_validate_json(
                            accepted_projection_path.read_text(encoding="utf-8")
                        )
                    )
                    validate_projection_against_source(
                        accepted_projection,
                        source=catalog,
                    )
                    validate_projection_against_study(
                        accepted_projection,
                        study=study,
                    )
                    if accepted_projection.projection_audit_sha256 != sha256_json(
                        repair_aware_audit
                    ):
                        raise ValueError("accepted projection audit checkpoint drift")
                    imported.update(
                        {
                            "repair_aware_audit_source_path": str(
                                repair_aware_audit_path
                            ),
                            "repair_aware_audit_semantic_sha256": sha256_json(
                                repair_aware_audit
                            ),
                            "repair_aware_audit_trace_id": (
                                accepted_projection.audit_trace_id
                            ),
                            "accepted_projection_source_path": str(
                                accepted_projection_path
                            ),
                            "accepted_projection_semantic_sha256": sha256_json(
                                accepted_projection
                            ),
                        }
                    )
        imports.append(imported)
    if not proposals:
        raise ValueError("checkpoint predecessor contains no valid full-case proposal")
    return proposals, imports


def prepare(
    *,
    data_root: Path,
    output_dir: Path,
    repo_root: Path,
    cohort_id: CohortId = "romania_myanmar",
    import_checkpoints_from: Path | None = None,
) -> dict[str, Any]:
    if output_dir.exists():
        raise ValueError("canary output directory already exists")
    if _git(repo_root, "status", "--porcelain"):
        raise ValueError("canary preparation requires a clean checkout")
    revision = _git(repo_root, "rev-parse", "HEAD")
    runtime = validate_llm_client_runtime()
    plan = build_canary_plan(
        data_root=data_root,
        repository_revision=revision,
        cohort_id=cohort_id,
    )
    case_ids = cast(tuple[str, str], COHORTS[cohort_id]["case_ids"])
    paths, study, design, traces, packets = _load_inputs(
        data_root, cohort_id=cohort_id
    )
    imported_proposals, checkpoint_imports = _load_proposal_checkpoint_imports(
        predecessor_dir=import_checkpoints_from,
        study=study,
        design=design,
        traces=traces,
        packets=packets,
        case_ids=case_ids,
    )
    output_dir.mkdir(parents=True, exist_ok=False)
    for case_id in case_ids:
        prompt = render_full_case_prompt(
            study=study,
            design=design,
            preliminary_trace=traces[case_id],
            packet=packets[case_id],
            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
        )
        (output_dir / "cases" / case_id).mkdir(parents=True, exist_ok=True)
        (output_dir / "cases" / case_id / "full_case_prompt.txt").write_text(
            prompt, encoding="utf-8"
        )
        if case_id in imported_proposals:
            _write_stage(
                output_dir / "cases" / case_id,
                "full_case_proposal",
                imported_proposals[case_id],
            )
            imported = next(
                item for item in checkpoint_imports if item["case_id"] == case_id
            )
            audit_source = imported.get("initial_audit_source_path")
            if audit_source is not None:
                audit = FullCaseStudyAudit.model_validate_json(
                    Path(audit_source).read_text(encoding="utf-8")
                )
                _write_stage(
                    output_dir / "cases" / case_id,
                    "full_case_audit_initial",
                    audit,
                )
                imported_audit_prompt = render_full_case_audit_prompt(
                    proposal=imported_proposals[case_id],
                    packet=packets[case_id],
                )
                (
                    output_dir
                    / "cases"
                    / case_id
                    / "full_case_audit_initial_prompt.txt"
                ).write_text(imported_audit_prompt, encoding="utf-8")
            for source_key, stage_name, model_type in (
                (
                    "full_case_repair_source_path",
                    "full_case_repair",
                    FullCaseStudyRepair,
                ),
                (
                    "revised_full_case_source_path",
                    "full_case_proposal_revised",
                    FullCaseStudyProposal,
                ),
                (
                    "final_full_case_audit_source_path",
                    "full_case_audit",
                    FullCaseStudyAudit,
                ),
                (
                    "second_full_case_repair_source_path",
                    "full_case_repair_round_2",
                    FullCaseStudyRepair,
                ),
                (
                    "second_revised_full_case_source_path",
                    "full_case_proposal_revised_round_2",
                    FullCaseStudyProposal,
                ),
                (
                    "second_full_case_audit_source_path",
                    "full_case_audit_round_2",
                    FullCaseStudyAudit,
                ),
            ):
                source_path = imported.get(source_key)
                if source_path is not None:
                    value = model_type.model_validate_json(
                        Path(source_path).read_text(encoding="utf-8")
                    )
                    _write_stage(
                        output_dir / "cases" / case_id,
                        stage_name,
                        value,
                    )
            projection_source = imported.get("projection_source_path")
            if projection_source is not None:
                effective_audit_source = imported.get(
                    "second_full_case_audit_source_path",
                    imported.get("final_full_case_audit_source_path", audit_source),
                )
                if effective_audit_source is None:
                    raise ValueError(
                        "projection checkpoint import requires a full-case audit"
                    )
                audit = FullCaseStudyAudit.model_validate_json(
                    Path(effective_audit_source).read_text(encoding="utf-8")
                )
                effective_proposal_source = imported.get(
                    "second_revised_full_case_source_path",
                    imported.get("revised_full_case_source_path"),
                )
                effective_proposal = (
                    FullCaseStudyProposal.model_validate_json(
                        Path(effective_proposal_source).read_text(encoding="utf-8")
                    )
                    if effective_proposal_source is not None
                    else imported_proposals[case_id]
                )
                effective_producer_trace_id = imported.get(
                    "second_full_case_repair_trace_id",
                    imported.get(
                        "full_case_repair_trace_id", imported["producer_trace_id"]
                    ),
                )
                effective_audit_trace_id = imported.get(
                    "second_full_case_audit_trace_id",
                    imported.get(
                        "final_full_case_audit_trace_id",
                        imported["initial_audit_trace_id"],
                    ),
                )
                projection = FullCaseComparativeProjection.model_validate_json(
                    Path(projection_source).read_text(encoding="utf-8")
                )
                _write_stage(
                    output_dir / "cases" / case_id,
                    "projection_proposal",
                    projection,
                )
                projection_audit_source = imported.get(
                    "projection_audit_source_path"
                )
                if projection_audit_source is not None:
                    projection_audit = (
                        FullCaseComparativeProjectionAudit.model_validate_json(
                            Path(projection_audit_source).read_text(encoding="utf-8")
                        )
                    )
                    _write_stage(
                        output_dir / "cases" / case_id,
                        "projection_audit_initial",
                        projection_audit,
                    )
                    projection_audit_prompt = render_projection_audit_prompt(
                        proposal=projection,
                        source=build_comparative_source_catalog(
                            full_case=materialize_full_case_study(
                                proposal=effective_proposal,
                                audit=audit,
                                preliminary_trace=traces[case_id],
                                producer_trace_id=effective_producer_trace_id,
                                audit_trace_id=effective_audit_trace_id,
                            ),
                            study=study,
                        ),
                        study=study,
                    )
                    (
                        output_dir
                        / "cases"
                        / case_id
                        / "projection_audit_initial_prompt.txt"
                    ).write_text(projection_audit_prompt, encoding="utf-8")
                projection_repair_source = imported.get(
                    "projection_repair_source_path"
                )
                revised_projection_source = imported.get(
                    "revised_projection_source_path"
                )
                if (
                    projection_repair_source is not None
                    and revised_projection_source is not None
                ):
                    projection_repair = (
                        FullCaseComparativeProjectionRepair.model_validate_json(
                            Path(projection_repair_source).read_text(encoding="utf-8")
                        )
                    )
                    revised_projection = (
                        FullCaseComparativeProjection.model_validate_json(
                            Path(revised_projection_source).read_text(encoding="utf-8")
                        )
                    )
                    _write_stage(
                        output_dir / "cases" / case_id,
                        "projection_repair",
                        projection_repair,
                    )
                    _write_stage(
                        output_dir / "cases" / case_id,
                        "projection_proposal_revised",
                        revised_projection,
                    )
                    repair_aware_audit_source = imported.get(
                        "repair_aware_audit_source_path"
                    )
                    accepted_projection_source = imported.get(
                        "accepted_projection_source_path"
                    )
                    if (
                        repair_aware_audit_source is not None
                        and accepted_projection_source is not None
                    ):
                        repair_aware_audit = (
                            FullCaseComparativeProjectionAudit.model_validate_json(
                                Path(repair_aware_audit_source).read_text(
                                    encoding="utf-8"
                                )
                            )
                        )
                        accepted_projection = (
                            FullCaseComparativeProjection.model_validate_json(
                                Path(accepted_projection_source).read_text(
                                    encoding="utf-8"
                                )
                            )
                        )
                        _write_stage(
                            output_dir / "cases" / case_id,
                            "projection_audit_repair_aware",
                            repair_aware_audit,
                        )
                        _write_stage(
                            output_dir / "cases" / case_id,
                            "projection",
                            accepted_projection,
                        )
    _write_json(output_dir / "execution_plan.json", plan.model_dump(mode="json"))
    manifest = {
        "schema_version": "plan044-full-case-canary-manifest/v1",
        "lifecycle": "prepared_unexposed",
        "repository_revision": revision,
        "cohort_id": cohort_id,
        "execution_plan_sha256": sha256_path(output_dir / "execution_plan.json"),
        "runtime_binding": runtime.model_dump(mode="json"),
        "paid_dispatch_authorized": False,
        "model_calls": 0,
        "max_settled_cost_usd": MAX_SETTLED_COST_USD,
        "budget_scope_trace_id": f"plan044-full-case-canary-budget:{uuid4().hex}",
        "next_action": "obtain_explicit_paid_authorization_before_execute_mode",
        "checkpoint_imports": checkpoint_imports,
    }
    _write_json(output_dir / "manifest.json", manifest)
    return manifest


def _write_stage(case_dir: Path, name: str, value: Any) -> None:
    _write_json(case_dir / f"{name}.json", value.model_dump(mode="json"))


def execute(
    *,
    data_root: Path,
    output_dir: Path,
    repo_root: Path,
    authorize_paid_dispatch: bool,
) -> dict[str, Any]:
    if not authorize_paid_dispatch:
        raise ValueError("paid canary execution requires --authorize-paid-dispatch")
    if _git(repo_root, "status", "--porcelain"):
        raise ValueError("paid canary execution requires a clean checkout")
    manifest_path = output_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan = FullCaseCanaryPlan.model_validate_json(
        (output_dir / "execution_plan.json").read_text(encoding="utf-8")
    )
    if manifest["lifecycle"] not in {"prepared_unexposed", "blocked"}:
        raise ValueError("canary manifest is not prepared or technically resumable")
    if manifest["repository_revision"] != _git(repo_root, "rev-parse", "HEAD"):
        raise ValueError("prepared canary revision differs from the current checkout")
    if manifest["execution_plan_sha256"] != sha256_path(output_dir / "execution_plan.json"):
        raise ValueError("prepared canary execution plan drift")
    if manifest["max_settled_cost_usd"] != plan.max_settled_cost_usd:
        raise ValueError("prepared canary budget drift")
    runtime = validate_llm_client_runtime()
    if runtime.model_dump(mode="json") != manifest["runtime_binding"]:
        raise ValueError("prepared canary runtime binding drift")
    cohort_id = plan.cohort_id
    case_ids = COHORTS[cohort_id]["case_ids"]
    if manifest.get("cohort_id", cohort_id) != cohort_id:
        raise ValueError("prepared canary cohort drift")
    _, study, design, traces, packets = _load_inputs(
        data_root, cohort_id=cohort_id
    )

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    budget_scope_trace_id = manifest["budget_scope_trace_id"]
    execution_trace_id = execution_trace_for_budget_scope(
        budget_scope_trace_id, attempt_id=uuid4().hex
    )
    completed: list[dict[str, str]] = []
    attempts = list(manifest.get("execution_attempts", []))
    prior_trace_id = attempts[-1]["execution_trace_id"] if attempts else None
    checkpoint_imports = {
        item["case_id"]: item for item in manifest.get("checkpoint_imports", [])
    }
    manifest.update(
        {
            "lifecycle": "running",
            "paid_dispatch_authorized": True,
            "execution_trace_id": execution_trace_id,
            "failure": None,
        }
    )
    _write_json(manifest_path, manifest)
    try:
        with ObservedRun(
            project="process_tracing",
            operation="plan044_full_case_canary",
            executable="scripts/run_plan044_full_case_canary.py",
            root_trace_id=budget_scope_trace_id,
            runtime_revision=runtime.actual_revision,
            config_sha256=f"sha256:{runtime.manifest_sha256}",
            requested_model=MODEL,
            reasoning_effort=REASONING_EFFORT,
            max_budget=MAX_SETTLED_COST_USD,
        ) as observed:
            with llm_run_config(
                max_budget=MAX_SETTLED_COST_USD,
                budget_scope_trace_id=budget_scope_trace_id,
                reasoning_effort=REASONING_EFFORT,
                model_justification=(
                    "Approved two-case MVP canary for full within-case analysis and projection."
                ),
                llm_timeout=900,
            ):
                for case_id in case_ids:
                    case_dir = output_dir / "cases" / case_id
                    proposal_path = case_dir / "full_case_proposal.json"
                    checkpoint_import = checkpoint_imports.get(case_id)
                    if proposal_path.exists() and checkpoint_import is not None:
                        producer_trace = checkpoint_import["producer_trace_id"]
                    elif proposal_path.exists() and prior_trace_id:
                        producer_trace = f"{prior_trace_id}/{case_id}/full-case"
                    else:
                        producer_trace = f"{execution_trace_id}/{case_id}/full-case"
                    if proposal_path.exists():
                        proposal = FullCaseStudyProposal.model_validate_json(
                            proposal_path.read_text(encoding="utf-8")
                        )
                        if checkpoint_import is not None and sha256_json(
                            proposal
                        ) != checkpoint_import.get("semantic_sha256"):
                            raise ValueError("imported full-case proposal checkpoint drift")
                    else:
                        proposal, _ = run_full_case_candidate(
                            study=study,
                            design=design,
                            preliminary_trace=traces[case_id],
                            packet=packets[case_id],
                            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
                            trace_id=producer_trace,
                            model=MODEL,
                        )
                        _write_stage(case_dir, "full_case_candidate", proposal)
                        proposal = bind_full_case_lineage(
                            proposal,
                            design=design,
                            preliminary_trace=traces[case_id],
                            packet=packets[case_id],
                            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
                        )
                        proposal = inherit_missing_source_criticisms(
                            proposal, packet=packets[case_id]
                        )
                        proposal = conservatively_bind_full_case_to_packet(
                            proposal, packet=packets[case_id]
                        )
                        _write_stage(case_dir, "full_case_candidate_bound", proposal)
                        _write_stage(case_dir, "full_case_proposal", proposal)
                    validate_full_case_proposal(
                        proposal,
                        study=study,
                        design=design,
                        preliminary_trace=traces[case_id],
                        packet=packets[case_id],
                        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
                    )

                    initial_proposal = proposal
                    initial_audit_path = case_dir / "full_case_audit_initial.json"
                    initial_audit_trace = (
                        checkpoint_import["initial_audit_trace_id"]
                        if initial_audit_path.exists()
                        and checkpoint_import is not None
                        and "initial_audit_trace_id" in checkpoint_import
                        else (
                            f"{prior_trace_id}/{case_id}/full-case-audit"
                            if initial_audit_path.exists() and prior_trace_id
                            else f"{execution_trace_id}/{case_id}/full-case-audit"
                        )
                    )
                    if initial_audit_path.exists():
                        initial_audit = FullCaseStudyAudit.model_validate_json(
                            initial_audit_path.read_text(encoding="utf-8")
                        )
                        if checkpoint_import is not None and checkpoint_import.get(
                            "initial_audit_semantic_sha256"
                        ) not in {None, sha256_json(initial_audit)}:
                            raise ValueError("imported initial full-case audit drift")
                    else:
                        initial_audit, audit_prompt = run_full_case_audit(
                            proposal=initial_proposal,
                            packet=packets[case_id],
                            trace_id=initial_audit_trace,
                            model=MODEL,
                        )
                        (case_dir / "full_case_audit_initial_prompt.txt").write_text(
                            audit_prompt, encoding="utf-8"
                        )
                        _write_stage(case_dir, "full_case_audit_initial", initial_audit)
                    validate_full_case_audit(initial_audit, proposal=initial_proposal)

                    if initial_audit.disposition == "accepted":
                        audit = initial_audit
                        audit_trace = initial_audit_trace
                        _write_stage(case_dir, "full_case_audit", audit)
                    else:
                        repair_path = case_dir / "full_case_repair.json"
                        repair_trace = (
                            checkpoint_import["full_case_repair_trace_id"]
                            if repair_path.exists()
                            and checkpoint_import is not None
                            and "full_case_repair_trace_id" in checkpoint_import
                            else f"{prior_trace_id}/{case_id}/full-case-repair"
                            if repair_path.exists() and prior_trace_id
                            else f"{execution_trace_id}/{case_id}/full-case-repair"
                        )
                        if repair_path.exists():
                            repair = FullCaseStudyRepair.model_validate_json(
                                repair_path.read_text(encoding="utf-8")
                            )
                        else:
                            repair, repair_prompt = run_full_case_repair(
                                proposal=initial_proposal,
                                audit=initial_audit,
                                packet=packets[case_id],
                                trace_id=repair_trace,
                                model=MODEL,
                            )
                            (case_dir / "full_case_repair_prompt.txt").write_text(
                                repair_prompt, encoding="utf-8"
                            )
                            _write_stage(case_dir, "full_case_repair", repair)
                        revised_path = case_dir / "full_case_proposal_revised.json"
                        revised = apply_full_case_repair(
                            repair,
                            proposal=initial_proposal,
                            audit=initial_audit,
                        )
                        if revised_path.exists():
                            checkpointed_revised = FullCaseStudyProposal.model_validate_json(
                                revised_path.read_text(encoding="utf-8")
                            )
                            if sha256_json(checkpointed_revised) != sha256_json(revised):
                                raise ValueError("checkpointed full-case repair drift")
                        else:
                            _write_stage(case_dir, "full_case_proposal_revised", revised)
                        validate_full_case_proposal(
                            revised,
                            study=study,
                            design=design,
                            preliminary_trace=traces[case_id],
                            packet=packets[case_id],
                            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
                        )
                        proposal = revised
                        producer_trace = repair_trace
                        audit_path = case_dir / "full_case_audit.json"
                        audit_trace = (
                            checkpoint_import["final_full_case_audit_trace_id"]
                            if audit_path.exists()
                            and checkpoint_import is not None
                            and "final_full_case_audit_trace_id" in checkpoint_import
                            else f"{prior_trace_id}/{case_id}/full-case-reaudit"
                            if audit_path.exists() and prior_trace_id
                            else f"{execution_trace_id}/{case_id}/full-case-reaudit"
                        )
                        if audit_path.exists():
                            audit = FullCaseStudyAudit.model_validate_json(
                                audit_path.read_text(encoding="utf-8")
                            )
                        else:
                            audit, reaudit_prompt = run_full_case_audit(
                                proposal=proposal,
                                packet=packets[case_id],
                                trace_id=audit_trace,
                                model=MODEL,
                            )
                            (case_dir / "full_case_audit_prompt.txt").write_text(
                                reaudit_prompt, encoding="utf-8"
                            )
                            _write_stage(case_dir, "full_case_audit", audit)
                    validate_full_case_audit(audit, proposal=proposal)
                    if audit.disposition != "accepted":
                        second_repair_path = case_dir / "full_case_repair_round_2.json"
                        second_repair_trace = (
                            checkpoint_import["second_full_case_repair_trace_id"]
                            if second_repair_path.exists()
                            and checkpoint_import is not None
                            and "second_full_case_repair_trace_id" in checkpoint_import
                            else f"{execution_trace_id}/{case_id}/full-case-repair-round-2"
                        )
                        if second_repair_path.exists():
                            second_repair = FullCaseStudyRepair.model_validate_json(
                                second_repair_path.read_text(encoding="utf-8")
                            )
                        else:
                            second_repair, second_repair_prompt = run_full_case_repair(
                                proposal=proposal,
                                audit=audit,
                                packet=packets[case_id],
                                trace_id=second_repair_trace,
                                model=MODEL,
                            )
                            (
                                case_dir / "full_case_repair_round_2_prompt.txt"
                            ).write_text(second_repair_prompt, encoding="utf-8")
                            _write_stage(
                                case_dir,
                                "full_case_repair_round_2",
                                second_repair,
                            )
                        proposal = apply_full_case_repair(
                            second_repair,
                            proposal=proposal,
                            audit=audit,
                        )
                        validate_full_case_proposal(
                            proposal,
                            study=study,
                            design=design,
                            preliminary_trace=traces[case_id],
                            packet=packets[case_id],
                            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
                        )
                        producer_trace = second_repair_trace
                        _write_stage(
                            case_dir,
                            "full_case_proposal_revised_round_2",
                            proposal,
                        )
                        audit_trace = (
                            checkpoint_import["second_full_case_audit_trace_id"]
                            if checkpoint_import is not None
                            and "second_full_case_audit_trace_id" in checkpoint_import
                            else f"{execution_trace_id}/{case_id}/full-case-reaudit-round-2"
                        )
                        second_audit_path = case_dir / "full_case_audit_round_2.json"
                        if second_audit_path.exists():
                            audit = FullCaseStudyAudit.model_validate_json(
                                second_audit_path.read_text(encoding="utf-8")
                            )
                        else:
                            audit, second_reaudit_prompt = run_full_case_audit(
                                proposal=proposal,
                                packet=packets[case_id],
                                trace_id=audit_trace,
                                model=MODEL,
                            )
                            (
                                case_dir / "full_case_audit_round_2_prompt.txt"
                            ).write_text(second_reaudit_prompt, encoding="utf-8")
                            _write_stage(case_dir, "full_case_audit_round_2", audit)
                        validate_full_case_audit(audit, proposal=proposal)

                    full_case_path = case_dir / "full_case.json"
                    if full_case_path.exists():
                        full_case = FullCaseStudy.model_validate_json(
                            full_case_path.read_text(encoding="utf-8")
                        )
                        if sha256_json(full_case.proposal) != sha256_json(proposal):
                            raise ValueError("checkpointed full case proposal drift")
                        if full_case.audit_sha256 != sha256_json(audit):
                            raise ValueError("checkpointed full case audit drift")
                    else:
                        full_case = materialize_full_case_study(
                            proposal=proposal,
                            audit=audit,
                            preliminary_trace=traces[case_id],
                            producer_trace_id=producer_trace,
                            audit_trace_id=audit_trace,
                        )
                        _write_stage(case_dir, "full_case", full_case)

                    catalog_path = case_dir / "comparative_source_catalog.json"
                    if catalog_path.exists():
                        catalog = FullCaseComparativeSourceCatalog.model_validate_json(
                            catalog_path.read_text(encoding="utf-8")
                        )
                    else:
                        catalog = build_comparative_source_catalog(full_case=full_case, study=study)
                        _write_stage(case_dir, "comparative_source_catalog", catalog)
                    expected_catalog = build_comparative_source_catalog(
                        full_case=full_case, study=study
                    )
                    if sha256_json(catalog) != sha256_json(expected_catalog):
                        raise ValueError("checkpointed comparative source catalog drift")

                    accepted_projection_path = case_dir / "projection.json"
                    if accepted_projection_path.exists():
                        accepted_projection = (
                            FullCaseComparativeProjection.model_validate_json(
                                accepted_projection_path.read_text(encoding="utf-8")
                            )
                        )
                        validate_projection_against_source(
                            accepted_projection, source=catalog
                        )
                        validate_projection_against_study(
                            accepted_projection, study=study
                        )
                        if checkpoint_import is not None and checkpoint_import.get(
                            "accepted_projection_semantic_sha256"
                        ) not in {None, sha256_json(accepted_projection)}:
                            raise ValueError("imported accepted projection drift")
                        completed.append(
                            {
                                "case_id": case_id,
                                "full_case_sha256": sha256_json(full_case),
                                "projection_sha256": sha256_json(
                                    accepted_projection
                                ),
                            }
                        )
                        _write_progress(
                            output_dir, status="running", completed=completed
                        )
                        continue

                    projection_path = case_dir / "projection_proposal.json"
                    if (
                        projection_path.exists()
                        and checkpoint_import is not None
                        and "projection_trace_id" in checkpoint_import
                    ):
                        projection_trace = checkpoint_import["projection_trace_id"]
                    elif projection_path.exists() and prior_trace_id:
                        projection_trace = f"{prior_trace_id}/{case_id}/projection"
                    else:
                        projection_trace = f"{execution_trace_id}/{case_id}/projection"
                    if projection_path.exists():
                        projection = FullCaseComparativeProjection.model_validate_json(
                            projection_path.read_text(encoding="utf-8")
                        )
                        if checkpoint_import is not None and checkpoint_import.get(
                            "projection_semantic_sha256"
                        ) not in {None, sha256_json(projection)}:
                            raise ValueError("imported projection proposal drift")
                    else:
                        candidate, projection_prompt = run_projection_candidate(
                            full_case=full_case,
                            source=catalog,
                            study=study,
                            trace_id=projection_trace,
                            model=MODEL,
                        )
                        (case_dir / "projection_prompt.txt").write_text(
                            projection_prompt, encoding="utf-8"
                        )
                        _write_stage(case_dir, "projection_candidate", candidate)
                        projection = conservatively_bind_projection_to_source(
                            candidate, source=catalog
                        )
                        _write_stage(case_dir, "projection_candidate_bound", projection)
                        validate_projection_against_source(projection, source=catalog)
                        validate_projection_against_study(projection, study=study)
                        _write_stage(case_dir, "projection_proposal", projection)
                    validate_projection_against_source(projection, source=catalog)
                    validate_projection_against_study(projection, study=study)

                    initial_projection = projection
                    initial_projection_audit_path = (
                        case_dir / "projection_audit_initial.json"
                    )
                    initial_projection_audit_trace = (
                        checkpoint_import["projection_audit_trace_id"]
                        if initial_projection_audit_path.exists()
                        and checkpoint_import is not None
                        and "projection_audit_trace_id" in checkpoint_import
                        else (
                            f"{prior_trace_id}/{case_id}/projection-audit"
                            if initial_projection_audit_path.exists() and prior_trace_id
                            else f"{execution_trace_id}/{case_id}/projection-audit"
                        )
                    )
                    if initial_projection_audit_path.exists():
                        initial_projection_audit = (
                            FullCaseComparativeProjectionAudit.model_validate_json(
                                initial_projection_audit_path.read_text(encoding="utf-8")
                            )
                        )
                        if checkpoint_import is not None and checkpoint_import.get(
                            "projection_audit_semantic_sha256"
                        ) not in {None, sha256_json(initial_projection_audit)}:
                            raise ValueError("imported initial projection audit drift")
                    else:
                        initial_projection_audit, projection_audit_prompt = (
                            run_projection_audit_candidate(
                                proposal=initial_projection,
                                source=catalog,
                                study=study,
                                trace_id=initial_projection_audit_trace,
                                model=MODEL,
                            )
                        )
                        (case_dir / "projection_audit_initial_prompt.txt").write_text(
                            projection_audit_prompt, encoding="utf-8"
                        )
                        _write_stage(
                            case_dir,
                            "projection_audit_candidate",
                            initial_projection_audit,
                        )
                        initial_projection_audit = bind_projection_audit_target_ids(
                            initial_projection_audit,
                            proposal=initial_projection,
                        )
                        initial_projection_audit = (
                            conservatively_complete_projection_audit(
                                initial_projection_audit,
                                proposal=initial_projection,
                            )
                        )
                        _write_stage(
                            case_dir,
                            "projection_audit_initial",
                            initial_projection_audit,
                        )
                    validate_projection_audit(
                        initial_projection_audit,
                        proposal=initial_projection,
                    )

                    if initial_projection_audit.disposition == "accepted":
                        projection_audit = initial_projection_audit
                        projection_audit_trace = initial_projection_audit_trace
                        _write_stage(case_dir, "projection_audit", projection_audit)
                    else:
                        projection_repair_path = case_dir / "projection_repair.json"
                        projection_repair_trace = (
                            checkpoint_import["projection_repair_trace_id"]
                            if projection_repair_path.exists()
                            and checkpoint_import is not None
                            and "projection_repair_trace_id" in checkpoint_import
                            else f"{prior_trace_id}/{case_id}/projection-repair"
                            if projection_repair_path.exists() and prior_trace_id
                            else f"{execution_trace_id}/{case_id}/projection-repair"
                        )
                        if projection_repair_path.exists():
                            projection_repair = (
                                FullCaseComparativeProjectionRepair.model_validate_json(
                                    projection_repair_path.read_text(encoding="utf-8")
                                )
                            )
                            if checkpoint_import is not None and checkpoint_import.get(
                                "projection_repair_semantic_sha256"
                            ) not in {None, sha256_json(projection_repair)}:
                                raise ValueError("imported projection repair drift")
                        else:
                            projection_repair, projection_repair_prompt = (
                                run_projection_repair(
                                    proposal=initial_projection,
                                    audit=initial_projection_audit,
                                    source=catalog,
                                    study=study,
                                    trace_id=projection_repair_trace,
                                    model=MODEL,
                                )
                            )
                            (case_dir / "projection_repair_prompt.txt").write_text(
                                projection_repair_prompt, encoding="utf-8"
                            )
                            _write_stage(
                                case_dir,
                                "projection_repair",
                                projection_repair,
                            )
                        projection = apply_projection_repair(
                            projection_repair,
                            proposal=initial_projection,
                            audit=initial_projection_audit,
                        )
                        projection = conservatively_bind_projection_to_source(
                            projection,
                            source=catalog,
                        )
                        validate_projection_against_source(projection, source=catalog)
                        validate_projection_against_study(projection, study=study)
                        revised_projection_path = (
                            case_dir / "projection_proposal_revised.json"
                        )
                        if revised_projection_path.exists():
                            checkpointed_projection = (
                                FullCaseComparativeProjection.model_validate_json(
                                    revised_projection_path.read_text(encoding="utf-8")
                                )
                            )
                            if sha256_json(checkpointed_projection) != sha256_json(
                                projection
                            ):
                                raise ValueError("checkpointed projection repair drift")
                        else:
                            _write_stage(
                                case_dir,
                                "projection_proposal_revised",
                                projection,
                            )
                        projection_trace = projection_repair_trace
                        projection_audit_path = (
                            case_dir / "projection_audit_repair_aware.json"
                        )
                        projection_audit_trace = (
                            checkpoint_import["repair_aware_audit_trace_id"]
                            if projection_audit_path.exists()
                            and checkpoint_import is not None
                            and "repair_aware_audit_trace_id" in checkpoint_import
                            else f"{prior_trace_id}/{case_id}/projection-repair-audit"
                            if projection_audit_path.exists() and prior_trace_id
                            else f"{execution_trace_id}/{case_id}/projection-repair-audit"
                        )
                        if projection_audit_path.exists():
                            projection_audit = (
                                FullCaseComparativeProjectionAudit.model_validate_json(
                                    projection_audit_path.read_text(encoding="utf-8")
                                )
                            )
                        else:
                            (
                                projection_audit,
                                projection_repair_audit,
                                projection_reaudit_prompt,
                            ) = run_projection_reaudit(
                                    prior_proposal=initial_projection,
                                    revised_proposal=projection,
                                    prior_audit=initial_projection_audit,
                                    repair=projection_repair,
                                    source=catalog,
                                    study=study,
                                    trace_id=projection_audit_trace,
                                    model=MODEL,
                                )
                            (case_dir / "projection_reaudit_prompt.txt").write_text(
                                projection_reaudit_prompt, encoding="utf-8"
                            )
                            _write_stage(
                                case_dir,
                                "projection_repair_audit",
                                projection_repair_audit,
                            )
                            _write_stage(
                                case_dir,
                                "projection_audit_repair_aware",
                                projection_audit,
                            )
                    validate_projection_audit(projection_audit, proposal=projection)

                    accepted_projection = materialize_accepted_projection(
                        proposal=projection,
                        audit=projection_audit,
                        source=catalog,
                        study=study,
                        producer_trace_id=projection_trace,
                        audit_trace_id=projection_audit_trace,
                    )
                    _write_stage(case_dir, "projection", accepted_projection)
                    completed.append(
                        {
                            "case_id": case_id,
                            "full_case_sha256": sha256_json(full_case),
                            "projection_sha256": sha256_json(accepted_projection),
                        }
                    )
                    _write_progress(
                        output_dir, status="running", completed=completed
                    )
    except (Exception, KeyboardInterrupt) as exc:
        observed_run_id = getattr(locals().get("observed"), "run_id", None)
        attempt_summary = summarize_trace(execution_trace_id, rooted=True)
        budget_summary = summarize_trace(budget_scope_trace_id, rooted=True)
        observed_calls = int(attempt_summary["llm_calls"]) if attempt_summary else 0
        observed_cost = float(attempt_summary["total_cost"]) if attempt_summary else 0.0
        attempts.append(
            {
                "execution_trace_id": execution_trace_id,
                "observed_run_id": observed_run_id,
                "status": "blocked",
                "failure": f"{type(exc).__name__}: {exc}",
                "model_calls": observed_calls,
                "settled_cost_usd": observed_cost,
            }
        )
        manifest.update(
            {
                "lifecycle": "blocked",
                "next_action": "resolve_reported_failure_before_any_new_dispatch",
                "execution_attempts": attempts,
                "failure": f"{type(exc).__name__}: {exc}",
                "model_calls": int(budget_summary["llm_calls"]) if budget_summary else 0,
                "settled_cost_usd": (
                    float(budget_summary["total_cost"]) if budget_summary else 0.0
                ),
            }
        )
        _write_json(manifest_path, manifest)
        raise
    observed_record = get_observed_run(observed.run_id)
    attempts.append(
        {
            "execution_trace_id": execution_trace_id,
            "observed_run_id": observed.run_id,
            "status": "complete",
            "model_calls": observed_record.linked_call_count,
        }
    )
    readout = {
        "schema_version": "plan044-full-case-canary-readout/v1",
        "status": "complete",
        "execution_trace_id": execution_trace_id,
        "observed_run_id": observed.run_id,
        "model_calls": observed_record.linked_call_count,
        "max_logical_calls": plan.maximum_logical_calls,
        "completed": completed,
        "trace_summary": summarize_trace(execution_trace_id, rooted=True),
    }
    _write_progress(output_dir, status="complete", completed=completed)
    _write_json(output_dir / "readout.json", readout)
    manifest.update(
        {
            "lifecycle": "complete",
            "next_action": "review_completed_canary_artifacts",
            "paid_dispatch_authorized": True,
            "model_calls": observed_record.linked_call_count,
            "observed_run_id": observed.run_id,
            "execution_trace_id": execution_trace_id,
            "execution_attempts": attempts,
            "failure": None,
        }
    )
    _write_json(manifest_path, manifest)
    return readout


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "execute"))
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).parents[1])
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    parser.add_argument("--import-checkpoints-from", type=Path)
    parser.add_argument(
        "--cohort",
        choices=tuple(COHORTS),
        default="romania_myanmar",
        help="Frozen two-case source/trace cohort to analyze.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.mode == "prepare":
        result = prepare(
            data_root=args.data_root,
            output_dir=args.output_dir,
            repo_root=args.repo_root,
            cohort_id=cast(CohortId, args.cohort),
            import_checkpoints_from=args.import_checkpoints_from,
        )
    else:
        result = execute(
            data_root=args.data_root,
            output_dir=args.output_dir,
            repo_root=args.repo_root,
            authorize_paid_dispatch=args.authorize_paid_dispatch,
        )
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
