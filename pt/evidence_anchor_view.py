"""Read-only consumer for the experimental cross-method evidence-anchor fixture.

This module deliberately consumes a normalized, hash-bound fixture. It does not
import qualitative-coding internals, reinterpret either method's evidence, or
promote the candidate contract into shared infrastructure.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVIDENCE_ANCHOR_FIXTURE = (
    REPO_ROOT / "pt" / "fixtures" / "evidence_anchor_compatibility_v0.json"
)
VIEW_SCHEMA_VERSION = "mixed-method-evidence-anchor-view/v0.1"
SOURCE_CONTRACT_REVISION = "22a2d5a60b61e084eb2670a78ec93ab65ac43aa2"
SOURCE_CONTRACT_SHA256 = (
    "a81e1dffb83bdac4edc7b6ff9093a9ef27d7501281273fe31e4c05f0217e44bb"
)


class AnchorViewError(ValueError):
    """Raised when the normalized consumer fixture cannot be trusted."""


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceContractRef(_StrictModel):
    repository_id: Literal["project-meta"]
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decision: Literal["candidate_compatible"]


class ArtifactLineage(_StrictModel):
    role: str = Field(min_length=1)
    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class RecordLineage(_StrictModel):
    repository_id: Literal["qualitative_coding", "process_tracing"]
    inspected_repository_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    producer_revision_status: Literal["recorded", "unrecorded"]
    artifacts: list[ArtifactLineage] = Field(min_length=1)


class EvidenceAnchor(_StrictModel):
    """Method-neutral source identity consumed by the comparison view."""

    anchor_id: str = Field(min_length=1)
    source_resource_id: str = Field(min_length=1)
    source_locator: str = Field(min_length=1)
    source_unit_id: str = Field(min_length=1)
    locator_kind: Literal["character_span", "immutable_span"]
    locator_value: str = Field(min_length=1)
    selection_match: Literal["exact", "whitespace_normalized"]
    selected_text: str = Field(min_length=1)
    selected_text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    context_text: str = Field(min_length=1)
    context_text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_state: Literal["model_generated", "human_reviewed"]
    lineage_ref: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_source_binding(self) -> "EvidenceAnchor":
        if _text_sha256(self.selected_text) != self.selected_text_sha256:
            raise ValueError("selected_text_hash_mismatch")
        if _text_sha256(self.context_text) != self.context_text_sha256:
            raise ValueError("context_hash_mismatch")
        if self.selection_match == "exact":
            if self.selected_text not in self.context_text:
                raise ValueError("selected_text_not_in_context")
        elif _normalize_whitespace(self.selected_text) not in _normalize_whitespace(
            self.context_text
        ):
            raise ValueError("selected_text_not_in_context")
        if self.locator_kind == "character_span":
            match = re.fullmatch(r"(\d+):(\d+)", self.locator_value)
            if match is None or int(match.group(2)) - int(match.group(1)) != len(
                self.selected_text
            ):
                raise ValueError("locator_mismatch")
        elif self.locator_value != self.source_unit_id:
            raise ValueError("locator_mismatch")
        return self


class EvidenceRecord(_StrictModel):
    record_id: str = Field(min_length=1)
    method_id: Literal["grounded_theory", "process_tracing"]
    record_kind: Literal[
        "qualitative_coding.grounded_theory_incident",
        "process_tracing.diagnostic_evidence",
    ]
    title: str = Field(min_length=1)
    analytic_role: str = Field(min_length=1)
    method_payload: dict[str, Any]
    method_specific_fields: list[str] = Field(min_length=1)
    lineage: RecordLineage
    anchors: list[EvidenceAnchor] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_record(self) -> "EvidenceRecord":
        if self.lineage.repository_id == "qualitative_coding":
            if self.method_id != "grounded_theory":
                raise ValueError("method_lineage_mismatch")
        elif self.method_id != "process_tracing":
            raise ValueError("method_lineage_mismatch")
        if any(anchor.lineage_ref != self.record_id for anchor in self.anchors):
            raise ValueError("anchor_lineage_mismatch")
        return self


class EvidenceAnchorView(_StrictModel):
    schema_version: Literal["mixed-method-evidence-anchor-view/v0.1"]
    status: Literal["experimental_consumer"]
    capability_ref: Literal["evidence.anchor"]
    source_contract: SourceContractRef
    records: list[EvidenceRecord] = Field(min_length=2, max_length=2)
    shared_fields: list[str] = Field(min_length=1)
    interpretation_boundary: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_comparison(self) -> "EvidenceAnchorView":
        if self.source_contract.revision != SOURCE_CONTRACT_REVISION:
            raise ValueError("source_contract_revision_mismatch")
        if self.source_contract.sha256 != SOURCE_CONTRACT_SHA256:
            raise ValueError("source_contract_hash_mismatch")
        if {record.method_id for record in self.records} != {
            "grounded_theory",
            "process_tracing",
        }:
            raise ValueError("comparison_requires_both_methods")
        record_ids = [record.record_id for record in self.records]
        if len(record_ids) != len(set(record_ids)):
            raise ValueError("duplicate_record_id")
        anchor_ids = [
            anchor.anchor_id for record in self.records for anchor in record.anchors
        ]
        if len(anchor_ids) != len(set(anchor_ids)):
            raise ValueError("duplicate_anchor_id")
        if set(self.shared_fields) != set(EvidenceAnchor.model_fields):
            raise ValueError("shared_fields_mismatch")
        return self


def _text_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalize_whitespace(value: str) -> str:
    return " ".join(value.split())


def load_evidence_anchor_view(
    path: Path = DEFAULT_EVIDENCE_ANCHOR_FIXTURE,
) -> EvidenceAnchorView:
    """Load and validate the committed consumer fixture without inference."""

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AnchorViewError(f"unable to load evidence-anchor fixture: {exc}") from exc
    try:
        return EvidenceAnchorView.model_validate(raw)
    except ValueError as exc:
        raise AnchorViewError(f"invalid evidence-anchor fixture: {exc}") from exc
