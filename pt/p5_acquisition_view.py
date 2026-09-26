"""Bounded pre-run evidence-acquisition view for QC proposition P5.

The committed fixture is a deterministic projection of the pinned QC artifact.
It is an acquisition agenda, not a source packet, retrieval request, or
process-tracing result.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE = REPO_ROOT / "pt" / "fixtures" / "p5_prerun_acquisition_v0.json"
QC_REVISION = "562660a4885f4087de0a511576a08d9663ea1095"
ARCHITECTURE_TRIGGER = (
    "If this vertical proves useful and a second method needs the same "
    "orchestration surface, establish the dedicated mixed_methods_workbench "
    "before adding that second integration."
)


class P5AcquisitionViewError(ValueError):
    """Raised when the committed P5 projection cannot be trusted."""


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ArtifactRef(_StrictModel):
    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class QCSourceRef(_StrictModel):
    repository: Literal["qualitative_coding"]
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    artifacts: list[ArtifactRef] = Field(min_length=3, max_length=3)


class PropositionSnapshot(_StrictModel):
    proposition_id: Literal["P5"]
    proposition_version_id: Literal["p5-v1"]
    authoritative_wording: str = Field(min_length=1)
    question: str = Field(min_length=1)
    current_evidence_role: str = Field(min_length=1)
    prohibited_claim: str = Field(min_length=1)


class EvidencePassage(_StrictModel):
    source_unit_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_name: str = Field(min_length=1)
    speaker: str = Field(min_length=1)
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)
    text: str = Field(min_length=1)
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_passage(self) -> "EvidencePassage":
        if self.end_char - self.start_char != len(self.text):
            raise ValueError("passage_locator_mismatch")
        if hashlib.sha256(self.text.encode()).hexdigest() != self.text_sha256:
            raise ValueError("passage_hash_mismatch")
        return self


class CaseNarrative(_StrictModel):
    case_id: str = Field(min_length=1)
    participant_id: Literal["A18", "A23", "A21"]
    label: str = Field(min_length=1)
    comparison_role: Literal["partial_pathway_instance", "contrasting_outcome"]
    condition_or_context: str = Field(min_length=1)
    reported_process: str = Field(min_length=1)
    reported_outcome: str = Field(min_length=1)
    permitted_use: str = Field(min_length=1)
    evidence: list[EvidencePassage] = Field(min_length=1)
    missing_for_process_tracing: list[str] = Field(min_length=1)


class AcquisitionNeed(_StrictModel):
    priority: int = Field(ge=1, le=5)
    title: str = Field(min_length=1)
    requirement: str = Field(min_length=1)
    source_opportunities: list[str] = Field(min_length=1)
    analytic_purpose: str = Field(min_length=1)


class AnalystGate(_StrictModel):
    status: Literal["analyst_case_selection_required"]
    required_inputs: list[Literal["named_research_project", "decision_time_window"]]
    retrieval_allowed: Literal[False]
    process_tracing_inference_allowed: Literal[False]
    next_state: Literal["reviewed_case_specific_acquisition_request"]


class P5AcquisitionView(_StrictModel):
    schema_version: Literal["p5-prerun-acquisition-view/v0.1"]
    status: Literal["experimental_prerun_agenda"]
    source: QCSourceRef
    proposition: PropositionSnapshot
    source_fitness: Literal["exploratory_appraisal_supported"]
    independent_test_supported: Literal[False]
    process_tracing_execution_supported: Literal[False]
    rationale: str = Field(min_length=1)
    cases: list[CaseNarrative] = Field(min_length=3, max_length=3)
    acquisition_agenda: list[AcquisitionNeed] = Field(min_length=5, max_length=5)
    rival_explanations: list[str] = Field(min_length=3)
    analyst_gate: AnalystGate
    ownership: dict[str, str]
    architecture_trigger: str

    @model_validator(mode="after")
    def validate_vertical(self) -> "P5AcquisitionView":
        if self.source.revision != QC_REVISION:
            raise ValueError("qc_revision_mismatch")
        if self.architecture_trigger != ARCHITECTURE_TRIGGER:
            raise ValueError("architecture_trigger_mismatch")
        case_ids = [case.case_id for case in self.cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("duplicate_case_id")
        if {case.participant_id for case in self.cases} != {"A18", "A23", "A21"}:
            raise ValueError("required_case_missing")
        source_ids = [
            passage.source_unit_id for case in self.cases for passage in case.evidence
        ]
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("duplicate_source_unit_id")
        if sorted(item.priority for item in self.acquisition_agenda) != [1, 2, 3, 4, 5]:
            raise ValueError("agenda_priority_mismatch")
        if set(self.analyst_gate.required_inputs) != {
            "named_research_project",
            "decision_time_window",
        }:
            raise ValueError("analyst_gate_inputs_mismatch")
        expected_owners = {"qualitative_coding", "process_tracing", "retrieval", "workbench"}
        if set(self.ownership) != expected_owners:
            raise ValueError("ownership_boundary_mismatch")
        return self


def load_p5_acquisition_view(path: Path = DEFAULT_FIXTURE) -> P5AcquisitionView:
    """Load and validate the hash-bound P5 pre-run acquisition projection."""

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return P5AcquisitionView.model_validate(raw)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise P5AcquisitionViewError(f"invalid P5 acquisition fixture: {exc}") from exc
