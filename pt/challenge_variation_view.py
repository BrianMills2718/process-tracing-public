"""Read-only consumer for the experimental cross-method challenge fixture.

The shared object says only which analytic target is challenged, how, and by
which exact evidence. Grounded-theory revision and process-tracing comparison
remain in separate method payloads.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pt.evidence_anchor_view import EvidenceAnchor, RecordLineage, SourceContractRef


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHALLENGE_FIXTURE = (
    REPO_ROOT / "pt" / "fixtures" / "challenge_variation_compatibility_v0.json"
)
SOURCE_CONTRACT_REVISION = "6f40a68a8c9e3cc4e559f952c8c12bd7fa7fd241"
SOURCE_CONTRACT_SHA256 = (
    "36bc9990bf85b6f50dd11615d3750d89e8a3b8f76a8a0b564a531bee0529b394"
)


class ChallengeViewError(ValueError):
    """Raised when the hash-bound comparison fixture cannot be trusted."""


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AnalyticChallenge(_StrictModel):
    """The deliberately narrow shared challenge object."""

    challenge_id: str = Field(min_length=1)
    method_id: Literal["grounded_theory", "process_tracing"]
    target_ref: str = Field(min_length=1)
    target_kind: Literal["analytic_category", "proposition", "causal_hypothesis"]
    target_wording: str = Field(min_length=1)
    challenge_kind: Literal[
        "negative_or_deviant_case", "rival_discriminating_evidence"
    ]
    disposition: Literal["qualifies", "challenges", "contradicts"]
    rationale: str = Field(min_length=1)
    evidence_anchor_ids: list[str] = Field(min_length=1)
    review_state: Literal["model_generated", "human_reviewed"]
    lineage_ref: str = Field(min_length=1)


class ChallengeRecord(_StrictModel):
    """One shared challenge beside its method-owned analytic consequence."""

    title: str = Field(min_length=1)
    challenge: AnalyticChallenge
    lineage: RecordLineage
    anchors: list[EvidenceAnchor] = Field(min_length=1)
    method_payload: dict[str, Any]
    method_specific_fields: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_record(self) -> "ChallengeRecord":
        if self.lineage.repository_id == "qualitative_coding":
            if self.challenge.method_id != "grounded_theory":
                raise ValueError("method_lineage_mismatch")
        elif self.challenge.method_id != "process_tracing":
            raise ValueError("method_lineage_mismatch")
        if self.challenge.lineage_ref != self.challenge.challenge_id:
            raise ValueError("challenge_lineage_mismatch")
        if self.challenge.evidence_anchor_ids != [
            anchor.anchor_id for anchor in self.anchors
        ]:
            raise ValueError("challenge_anchor_mismatch")
        target_artifact = self.challenge.target_ref.split("#", 1)[0]
        analytic_paths = {
            artifact.path
            for artifact in self.lineage.artifacts
            if artifact.role == "analytic_record"
        }
        if not any(path.endswith(target_artifact) for path in analytic_paths):
            raise ValueError("target_binding_mismatch")
        expected = {
            "grounded_theory": (
                "analytic_category",
                "negative_or_deviant_case",
                "qualifies",
            ),
            "process_tracing": (
                "causal_hypothesis",
                "rival_discriminating_evidence",
                "challenges",
            ),
        }[self.challenge.method_id]
        observed = (
            self.challenge.target_kind,
            self.challenge.challenge_kind,
            self.challenge.disposition,
        )
        if observed != expected:
            raise ValueError("method_semantics_mismatch")
        return self


class ChallengeVariationView(_StrictModel):
    """Hash-bound two-method comparison consumed by the workbench."""

    schema_version: Literal["mixed-method-challenge-variation-view/v0.1"]
    status: Literal["experimental_consumer"]
    capability_ref: Literal["challenge.variation"]
    source_contract: SourceContractRef
    records: list[ChallengeRecord] = Field(min_length=2, max_length=2)
    shared_fields: list[str] = Field(min_length=1)
    interpretation_boundary: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_comparison(self) -> "ChallengeVariationView":
        if self.source_contract.revision != SOURCE_CONTRACT_REVISION:
            raise ValueError("source_contract_revision_mismatch")
        if self.source_contract.sha256 != SOURCE_CONTRACT_SHA256:
            raise ValueError("source_contract_hash_mismatch")
        if {record.challenge.method_id for record in self.records} != {
            "grounded_theory",
            "process_tracing",
        }:
            raise ValueError("comparison_requires_both_methods")
        challenge_ids = [record.challenge.challenge_id for record in self.records]
        if len(challenge_ids) != len(set(challenge_ids)):
            raise ValueError("duplicate_challenge_id")
        if set(self.shared_fields) != set(AnalyticChallenge.model_fields):
            raise ValueError("shared_fields_mismatch")
        common_fields = set(AnalyticChallenge.model_fields)
        if any(
            common_fields.intersection(record.method_specific_fields)
            for record in self.records
        ):
            raise ValueError("method_payload_leaks_into_common_challenge")
        return self


def load_challenge_variation_view(
    path: Path = DEFAULT_CHALLENGE_FIXTURE,
) -> ChallengeVariationView:
    """Load and validate the committed consumer fixture without inference."""

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ChallengeViewError(f"unable to load challenge fixture: {exc}") from exc
    try:
        return ChallengeVariationView.model_validate(raw)
    except ValueError as exc:
        raise ChallengeViewError(f"invalid challenge fixture: {exc}") from exc
