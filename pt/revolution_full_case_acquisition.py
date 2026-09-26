"""Reviewed source-acquisition seam for completed revolution full cases.

The full-case analysis decides what missing evidence could change an inference.
This module translates that accepted agenda into open-web search targets without
interpreting search results or admitting them as evidence.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from pt.revolution_full_case import (
    FullCaseStudy,
    full_case_study_legacy_compatible_sha256,
)
from pt.revolution_full_case_projection import FullCaseComparativeProjection
from pt.revolution_source_development import sha256_json
from pt.schemas_study import StrictStudyModel
from pt.source_acquisition import AcquisitionPlan, AcquisitionTarget


class FullCaseAcquisitionContractError(ValueError):
    """Raised when acquisition inputs drift from accepted analytical artifacts."""


class FullCaseAcquisitionAgenda(StrictStudyModel):
    """Frozen, source-auditable bridge from analysis gaps to search targets."""

    schema_version: Literal["revolution-full-case-acquisition-agenda/v1"]
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    full_case_semantic_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    projection_semantic_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_packet_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    plan: AcquisitionPlan
    lifecycle: Literal["frozen_for_candidate_retrieval"]
    evidence_admission: Literal["forbidden_without_review"]
    nonclaims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_agenda(self) -> FullCaseAcquisitionAgenda:
        if self.plan.case_name != self.episode_name:
            raise ValueError("acquisition plan case identity drift")
        if not self.plan.targets:
            raise ValueError("acquisition agenda requires at least one target")
        return self


class AcquisitionCandidateHit(StrictStudyModel):
    provider: str = Field(min_length=1)
    rank: int = Field(ge=1)
    title: str = Field(min_length=1)
    url: str = Field(min_length=1)
    snippet: str
    publisher: str | None = None
    published_at: str | None = None
    fetched: bool
    extracted: bool
    extracted_title: str | None = None
    text_char_count: int = Field(ge=0)
    error: str | None = None


class AcquisitionCandidateQuery(StrictStudyModel):
    target_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    providers: list[str] = Field(min_length=1)
    hits: list[AcquisitionCandidateHit]
    query_error: str | None = None


class FullCaseAcquisitionCandidateReceipt(StrictStudyModel):
    """Search output that is explicitly barred from evidence use before review."""

    schema_version: Literal["revolution-full-case-acquisition-candidates/v1"]
    agenda_semantic_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    lifecycle: Literal["review_required"]
    evidence_admission: Literal["none"]
    admitted_source_ids: list[str] = Field(max_length=0)
    queries: list[AcquisitionCandidateQuery]
    review_requirements: list[str] = Field(min_length=1)


def build_full_case_acquisition_agenda(
    *,
    full_case: FullCaseStudy,
    projection: FullCaseComparativeProjection,
) -> FullCaseAcquisitionAgenda:
    """Compile accepted next-evidence judgments into deterministic search targets."""

    proposal = full_case.proposal
    if full_case.lifecycle not in {"accepted_complete", "source_limited_complete"}:
        raise FullCaseAcquisitionContractError("full case is not complete")
    if projection.projection_status != "accepted":
        raise FullCaseAcquisitionContractError("comparative projection is not accepted")
    if (
        projection.case_id != proposal.case_id
        or projection.episode_name != proposal.episode_name
    ):
        raise FullCaseAcquisitionContractError("full-case/projection identity drift")
    full_case_sha256 = sha256_json(full_case)
    legacy_full_case_sha256 = full_case_study_legacy_compatible_sha256(full_case)
    if projection.full_case_semantic_sha256 not in {
        full_case_sha256, legacy_full_case_sha256
    }:
        raise FullCaseAcquisitionContractError("projection full-case semantic digest drift")
    if projection.source_packet_sha256 != proposal.source_packet_sha256:
        raise FullCaseAcquisitionContractError("projection source-packet digest drift")

    projected = {item.target_id: item for item in projection.next_evidence}
    full_target_ids = {item.target_id for item in proposal.next_evidence}
    if set(projected) != full_target_ids:
        raise FullCaseAcquisitionContractError(
            "accepted projection next-evidence coverage differs from the full case"
        )
    rival_ids = [item.rival_id for item in proposal.rival_appraisals]
    targets: list[AcquisitionTarget] = []
    for item in proposal.next_evidence:
        comparative = projected[item.target_id]
        payoff = item.decision_it_could_change
        if comparative.decision_it_could_change != payoff:
            payoff = (
                f"Within-case: {payoff} Cross-case projection: "
                f"{comparative.decision_it_could_change}"
            )
        targets.append(
            AcquisitionTarget(
                target_id=item.target_id,
                kind="source_gap",
                priority_score=100,
                evidence_need=item.evidence_needed,
                inferential_payoff=payoff,
                target_source_class=item.source_role,
                related_hypotheses=rival_ids,
                related_evidence_ids=[],
                search_queries=_search_queries(
                    episode_name=proposal.episode_name,
                    target_id=item.target_id,
                    evidence_needed=item.evidence_needed,
                ),
                stop_rule=(
                    "Stop after locating a direct candidate with inspectable provenance, "
                    "or after documenting searched repositories and nonavailability. "
                    f"Availability boundary: {item.availability_nonclaim}"
                ),
            )
        )
    plan = AcquisitionPlan(
        case_name=proposal.episode_name,
        rationale=(
            "Every target is inherited from the separately audited full case and accepted "
            "comparative projection. Equal numeric priority avoids inventing a new semantic "
            "ranking; target order follows the accepted full-case artifact."
        ),
        targets=targets,
    )
    return FullCaseAcquisitionAgenda(
        schema_version="revolution-full-case-acquisition-agenda/v1",
        case_id=proposal.case_id,
        episode_name=proposal.episode_name,
        full_case_semantic_sha256=full_case_sha256,
        projection_semantic_sha256=sha256_json(projection),
        source_packet_sha256=proposal.source_packet_sha256,
        plan=plan,
        lifecycle="frozen_for_candidate_retrieval",
        evidence_admission="forbidden_without_review",
        nonclaims=[
            "Search queries are retrieval aids, not historical claims.",
            "Search rank, snippets, fetched text, and extraction success are not "
            "evidence admission.",
            "Any candidate requires source criticism, custody, relevance review, "
            "and explicit admission before rerunning the case.",
        ],
    )


def materialize_candidate_receipt(
    *,
    agenda: FullCaseAcquisitionAgenda,
    retrieval_records: list[dict[str, Any]],
) -> FullCaseAcquisitionCandidateReceipt:
    """Bind retrieval output to an agenda while preserving non-admission."""

    target_ids = {item.target_id for item in agenda.plan.targets}
    queries = [
        AcquisitionCandidateQuery.model_validate(item) for item in retrieval_records
    ]
    unknown = {item.target_id for item in queries} - target_ids
    if unknown:
        raise FullCaseAcquisitionContractError(
            f"retrieval receipt references unknown acquisition targets: {sorted(unknown)}"
        )
    return FullCaseAcquisitionCandidateReceipt(
        schema_version="revolution-full-case-acquisition-candidates/v1",
        agenda_semantic_sha256=sha256_json(agenda),
        case_id=agenda.case_id,
        lifecycle="review_required",
        evidence_admission="none",
        admitted_source_ids=[],
        queries=queries,
        review_requirements=[
            "Inspect the complete extracted document rather than relying on the search snippet.",
            "Verify authorship, audience, purpose, date, custody, translation, and incentives to misrepresent.",
            "Record an explicit reject or admit decision against the relevant source need.",
            "Version the source packet and rerun the full case before any analytical claim changes.",
        ],
    )


def _search_queries(
    *, episode_name: str, target_id: str, evidence_needed: str
) -> list[str]:
    def compact(value: str) -> str:
        return " ".join(value.split())

    return [
        compact(f'{episode_name} {target_id.replace("_", " ")} archive documents'),
        compact(f'{episode_name} {evidence_needed}'),
    ]
