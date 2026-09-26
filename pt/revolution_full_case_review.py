"""Human-review projection for one accepted full-case study.

This is intentionally separate from ``revolution_full_case_projection``:
that module is the restricted input seam for the ten-case comparative study,
while this module exposes the complete, source-bound within-case determination
record to a reviewer.  It never produces analytical prose; it only carries
typed fields already retained by ``FullCaseStudy/v1`` and labels missing legacy
relationship review fields plainly.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from pt.revolution_case_trace import sha256_json
from pt.revolution_full_case import (
    FullCaseBoundary,
    FullCaseConclusion,
    FullCaseEdge,
    FullCaseEvidenceTest,
    FullCaseNextEvidence,
    FullCaseQuestionAnswer,
    FullCaseRelationshipAppraisal,
    FullCaseRivalAppraisal,
    FullCaseSourceCriticism,
    FullCaseStage,
    FullCaseStudy,
)
from pt.schemas_study import StableId, StrictStudyModel


class FullCaseReviewAuditReceipt(StrictStudyModel):
    """Procedural receipt intentionally separate from analytical findings."""

    status: Literal["accepted"] = "accepted"
    audit_sha256: str = Field(min_length=64, max_length=64)
    producer_trace_id: str = Field(min_length=1)
    audit_trace_id: str = Field(min_length=1)
    detail_availability: Literal["hash_and_trace_only"] = "hash_and_trace_only"


class FullCaseReviewSourceAnchor(StrictStudyModel):
    """Exact source passage resolved from the accepted source packet."""

    anchor_id: StableId
    source_id: StableId
    locator: str = Field(min_length=1)
    exact_text: str = Field(min_length=1)
    exact_text_sha256: str = Field(min_length=64, max_length=64)


class FullCaseReviewView(StrictStudyModel):
    """Versioned no-strengthening view for the professor case-review surface."""

    schema_version: Literal["full-case-review-view/v1"]
    full_case_semantic_sha256: str = Field(min_length=64, max_length=64)
    full_case_file_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    lifecycle: Literal["accepted_complete", "source_limited_complete"]
    research_question: str = Field(min_length=1)
    boundary: FullCaseBoundary
    conclusion: FullCaseConclusion
    question_answers: list[FullCaseQuestionAnswer] = Field(min_length=8, max_length=8)
    rival_appraisals: list[FullCaseRivalAppraisal] = Field(min_length=2)
    relationship_appraisals: list[FullCaseRelationshipAppraisal] = Field(min_length=1)
    evidence_tests: list[FullCaseEvidenceTest] = Field(min_length=3)
    stages: list[FullCaseStage] = Field(min_length=2)
    edges: list[FullCaseEdge] = Field(min_length=1)
    source_criticisms: list[FullCaseSourceCriticism] = Field(min_length=1)
    source_and_context_limits: list[str] = Field(min_length=1)
    next_evidence: list[FullCaseNextEvidence] = Field(min_length=1)
    nonclaims: list[str] = Field(min_length=1)
    relationship_review_gaps: list[StableId] = Field(default_factory=list)
    source_context_status: Literal["resolved", "not_resolved"]
    source_contexts: list[FullCaseReviewSourceAnchor] = Field(default_factory=list)
    audit_receipt: FullCaseReviewAuditReceipt

    @model_validator(mode="after")
    def _complete_source_context(self) -> FullCaseReviewView:
        cited = {
            anchor
            for items in (
                self.question_answers,
                self.rival_appraisals,
                self.relationship_appraisals,
                self.evidence_tests,
                self.stages,
                self.edges,
            )
            for item in items
            for anchor in item.evidence_anchor_ids
        }
        resolved = {item.anchor_id for item in self.source_contexts}
        if len(resolved) != len(self.source_contexts):
            raise ValueError("review source contexts must have unique anchor IDs")
        if self.source_context_status == "resolved" and resolved != cited:
            raise ValueError("resolved review must include every and only cited source anchor")
        if self.source_context_status == "not_resolved" and self.source_contexts:
            raise ValueError("unresolved review cannot include partial source context")
        return self


def build_full_case_review_view(
    full_case: FullCaseStudy,
    *,
    source_contexts: list[FullCaseReviewSourceAnchor] | None = None,
    full_case_file_sha256: str | None = None,
) -> FullCaseReviewView:
    """Project an accepted artifact without inferring evidence or reasoning."""

    proposal = full_case.proposal
    relationship_review_gaps = [
        item.relationship_id
        for item in proposal.relationship_appraisals
        if not item.evidence_anchor_ids
        or item.source_limit is None
        or item.change_condition is None
    ]
    return FullCaseReviewView(
        schema_version="full-case-review-view/v1",
        full_case_semantic_sha256=sha256_json(full_case),
        full_case_file_sha256=full_case_file_sha256,
        case_id=proposal.case_id,
        episode_name=proposal.episode_name,
        lifecycle=full_case.lifecycle,
        research_question=proposal.research_question,
        boundary=proposal.boundary,
        conclusion=proposal.conclusion,
        question_answers=proposal.question_answers,
        rival_appraisals=proposal.rival_appraisals,
        relationship_appraisals=proposal.relationship_appraisals,
        evidence_tests=proposal.evidence_tests,
        stages=proposal.stages,
        edges=proposal.edges,
        source_criticisms=proposal.source_criticisms,
        source_and_context_limits=[
            proposal.source_regime_assessment,
            *proposal.context_and_dependence_limits,
        ],
        next_evidence=proposal.next_evidence,
        nonclaims=proposal.nonclaims,
        relationship_review_gaps=relationship_review_gaps,
        source_context_status=("resolved" if source_contexts is not None else "not_resolved"),
        source_contexts=source_contexts or [],
        audit_receipt=FullCaseReviewAuditReceipt(
            audit_sha256=full_case.audit_sha256,
            producer_trace_id=full_case.producer_trace_id,
            audit_trace_id=full_case.audit_trace_id,
        ),
    )
