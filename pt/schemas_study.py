"""Strict study-level contracts for the revolution discovery corpus.

These contracts keep three decisions separate: which discovery surfaces define
the candidate universe, what happened in a bounded episode, and why an episode
is useful for comparison.  Retrieval and identity checks are deterministic;
semantic episode and outcome judgments require anchored review.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Literal, cast

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

_ID_PATTERN = r"^[a-z][a-z0-9_]*$"
_SHA256_PATTERN = r"^[0-9a-f]{64}$"

StableId = Annotated[str, Field(pattern=_ID_PATTERN)]
OutcomeStatus = Literal[
    "revolutionary_transformation",
    "non_transformation",
    "indeterminate",
]
CandidateEligibility = Literal[
    "likely_episode",
    "not_episode",
    "ambiguous",
]
SelectionRole = Literal[
    "positive_case",
    "negative_case",
    "failed_attempt",
    "near_miss",
    "deviant",
    "most_likely",
    "least_likely",
    "typical",
    "exploratory",
]
ReviewDisposition = Literal[
    "pending",
    "accepted",
    "accepted_with_corrections",
    "rejected",
]
SelectionSourceClass = Literal[
    "contemporaneous_official_record",
    "contemporaneous_challenger_record",
    "security_apparatus_record",
    "diplomatic_or_external_observer",
    "scholarly_case_study",
    "event_chronology",
    "retrospective_interview_or_memoir",
    "quantitative_event_data",
]
SourceRole = Literal[
    "incumbent_official",
    "challenger_participant",
    "external_observer",
    "scholarly_historiography",
]
SourceNeedDisposition = Literal["source_ready", "source_limited"]
FinalistExclusionReason = Literal[
    "indeterminate_outcome",
    "outcome_conflict",
    "declared_overlap",
    "weaker_comparability",
    "scope_mismatch",
    "source_regime_mismatch",
    "redundant_case",
    "other",
]
CandidateDisposition = Literal[
    "pending",
    "included",
    "excluded",
    "duplicate",
    "overlap",
    "ongoing",
    "unavailable",
]


class StudyContractError(ValueError):
    """Raised when a cross-record study invariant is violated."""


class StrictStudyModel(BaseModel):
    """Base model for public study artifacts that reject schema drift."""

    model_config = ConfigDict(extra="forbid")


class OutcomeOntology(StrictStudyModel):
    """Frozen rules for classifying the bounded episode outcome."""

    revolutionary_transformation: str = Field(min_length=1)
    non_transformation: str = Field(min_length=1)
    indeterminate: str = Field(min_length=1)
    ongoing_episode: str = Field(min_length=1)
    assessment_criteria: list[str] = Field(min_length=1)
    exclusions: list[str] = Field(min_length=1)
    fixed_duration_threshold: None = Field(
        default=None,
        description=(
            "Always null: durability is assessed contextually rather than with an "
            "arbitrary fixed-day or fixed-year cutoff."
        ),
    )


class StudyQuestion(StrictStudyModel):
    """Question and claim boundary that govern discovery and later comparison."""

    study_id: StableId = Field(pattern=_ID_PATTERN)
    title: str = Field(min_length=1)
    research_question: str = Field(min_length=1)
    unit_of_analysis: str = Field(min_length=1)
    population_scope: str = Field(min_length=1)
    geographic_scope: str = Field(min_length=1)
    temporal_scope: str = Field(min_length=1)
    outcome_ontology: OutcomeOntology
    intended_comparison: str = Field(min_length=1)
    later_estimand: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)


class DiscoverySurface(StrictStudyModel):
    """One declared page used to enumerate candidates, never to code outcomes."""

    surface_id: StableId = Field(pattern=_ID_PATTERN)
    label: str = Field(min_length=1)
    kind: Literal["candidate_enumeration", "comparison_frame"]
    url: str = Field(pattern=r"^https://en\.wikipedia\.org/wiki/[A-Za-z0-9_%()'.,-]+$")
    language: Literal["en"] = "en"
    purpose: str = Field(min_length=1)
    candidate_contribution: str = Field(min_length=1)
    outcome_coding_prohibited: Literal[True] = True


class CaseSelectionDesign(StrictStudyModel):
    """Frozen discovery, inclusion, boundary, and later selection rules."""

    design_id: StableId = Field(pattern=_ID_PATTERN)
    study_id: StableId = Field(pattern=_ID_PATTERN)
    revision: Literal[1]
    status: Literal["frozen"]
    frozen_at: AwareDatetime
    frozen_before_acquisition: Literal[True]
    discovery_language_scope: Literal["English Wikipedia"]
    discovery_surfaces: list[DiscoverySurface] = Field(min_length=1)
    inclusion_rules: list[str] = Field(min_length=1)
    exclusion_rules: list[str] = Field(min_length=1)
    episode_boundary_rule: str = Field(min_length=1)
    duplicate_episode_rule: str = Field(min_length=1)
    split_merge_rule: str = Field(min_length=1)
    redirect_rule: str = Field(min_length=1)
    cross_article_overlap_rule: str = Field(min_length=1)
    indeterminate_case_rule: str = Field(min_length=1)
    ongoing_episode_rule: str = Field(min_length=1)
    outcome_variation_requirement: str = Field(min_length=1)
    eligible_selection_roles: list[SelectionRole] = Field(min_length=1)
    selection_role_rule: str = Field(min_length=1)
    selection_limitations: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_design_members(self) -> CaseSelectionDesign:
        _require_unique(
            [surface.surface_id for surface in self.discovery_surfaces],
            "discovery surface IDs",
        )
        _require_unique(self.eligible_selection_roles, "eligible selection roles")
        return self


class RevolutionStudyDesign(StrictStudyModel):
    """Complete frozen Slice A design artifact."""

    schema_version: Literal["revolution-study-design/v1"]
    question: StudyQuestion
    selection_design: CaseSelectionDesign

    @model_validator(mode="after")
    def _coherent_study(self) -> RevolutionStudyDesign:
        if self.question.study_id != self.selection_design.study_id:
            raise ValueError("question and selection design must use the same study_id")
        return self


class CaseDefinition(StrictStudyModel):
    """Reviewed identity, boundary, outcome, and selection use for one episode."""

    case_id: StableId = Field(pattern=_ID_PATTERN)
    episode_name: str = Field(min_length=1)
    temporal_start: str = Field(min_length=1)
    temporal_end: str = Field(min_length=1)
    boundary_rationale: str = Field(min_length=1)
    provisional_outcome: OutcomeStatus
    outcome_rationale: str = Field(min_length=1)
    outcome_uncertainty: str = Field(min_length=1)
    selection_roles: list[SelectionRole] = Field(default_factory=list)
    source_ids: list[StableId] = Field(min_length=1)
    inclusion_rationale: str = Field(min_length=1)
    overlaps_case_ids: list[StableId] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_case_members(self) -> CaseDefinition:
        _require_unique(self.selection_roles, f"selection roles for {self.case_id}")
        _require_unique(self.source_ids, f"source IDs for {self.case_id}")
        _require_unique(self.overlaps_case_ids, f"overlap IDs for {self.case_id}")
        if self.case_id in self.overlaps_case_ids:
            raise ValueError(f"case {self.case_id} cannot overlap itself")
        return self


class CandidateRecord(StrictStudyModel):
    """Disposition of every entry exposed by a declared discovery surface."""

    candidate_id: StableId = Field(pattern=_ID_PATTERN)
    discovery_surface_id: StableId = Field(pattern=_ID_PATTERN)
    candidate_kind: Literal["table_row", "list_item", "direct_link"]
    source_locator: str = Field(min_length=1)
    exact_source_text: str = Field(min_length=1)
    encountered_label: str = Field(min_length=1)
    encountered_url: str | None = None
    linked_titles: list[str] = Field(default_factory=list)
    source_ids: list[StableId] = Field(min_length=1)
    disposition: CandidateDisposition
    disposition_rationale: str = Field(min_length=1)
    case_ids: list[StableId] = Field(default_factory=list)

    @model_validator(mode="after")
    def _valid_disposition(self) -> CandidateRecord:
        _require_unique(self.case_ids, f"case IDs for candidate {self.candidate_id}")
        _require_unique(self.linked_titles, f"linked titles for {self.candidate_id}")
        _require_unique(self.source_ids, f"source IDs for {self.candidate_id}")
        if self.disposition == "included" and not self.case_ids:
            raise ValueError("included candidate must resolve to at least one case")
        if self.disposition in {"excluded", "unavailable"} and self.case_ids:
            raise ValueError(
                f"{self.disposition} candidate cannot resolve to an admitted case"
            )
        return self


class CorpusSource(StrictStudyModel):
    """Immutable Wikipedia revision and local content custody."""

    source_id: StableId = Field(pattern=_ID_PATTERN)
    case_ids: list[StableId] = Field(default_factory=list)
    canonical_title: str = Field(min_length=1)
    canonical_url: str = Field(pattern=r"^https://en\.wikipedia\.org/wiki/")
    page_id: int = Field(gt=0)
    revision_id: int = Field(gt=0)
    revision_timestamp: AwareDatetime
    redirect_lineage: list[str] = Field(default_factory=list)
    mediawiki_sha1: str = Field(min_length=1)
    content_bytes: int = Field(ge=0)
    license_name: Literal["CC BY-SA 4.0"]
    attribution: str = Field(min_length=1)
    retrieved_at: AwareDatetime
    retrieval_method: Literal["mediawiki_action_api"]
    retrieval_request_url: str = Field(min_length=1)
    raw_path: str = Field(min_length=1)
    raw_sha256: str = Field(pattern=_SHA256_PATTERN)
    normalized_path: str = Field(min_length=1)
    normalized_sha256: str = Field(pattern=_SHA256_PATTERN)
    lifecycle: Literal["acquired", "replayed"]

    @model_validator(mode="after")
    def _unique_case_refs(self) -> CorpusSource:
        _require_unique(self.case_ids, f"case IDs for source {self.source_id}")
        return self


class DiscoverySurfaceReceipt(StrictStudyModel):
    """Coverage receipt for one exact frozen discovery-surface revision."""

    surface_id: StableId
    source_id: StableId
    candidate_ids: list[StableId] = Field(min_length=1)
    structural_candidate_count: int = Field(ge=0)
    link_only_candidate_count: int = Field(ge=0)
    direct_link_count: int = Field(ge=0)
    unavailable_link_titles: list[str] = Field(default_factory=list)
    candidate_inventory_sha256: str = Field(pattern=_SHA256_PATTERN)

    @model_validator(mode="after")
    def _unique_receipt_members(self) -> DiscoverySurfaceReceipt:
        _require_unique(self.candidate_ids, f"candidate IDs for {self.surface_id}")
        _require_unique(
            self.unavailable_link_titles,
            f"unavailable link titles for {self.surface_id}",
        )
        if len(self.candidate_ids) != (
            self.structural_candidate_count + self.link_only_candidate_count
        ):
            raise ValueError(
                f"surface {self.surface_id} candidate counts do not reconcile"
            )
        return self


class LegacyInputRecord(StrictStudyModel):
    """Hash-bound disposition of one pre-existing convenience text."""

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=_SHA256_PATTERN)
    inferred_title: str = Field(min_length=1)
    matched_source_ids: list[StableId] = Field(default_factory=list)
    disposition: Literal["reconciled_exact", "legacy_unpinned"]
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _valid_legacy_record(self) -> LegacyInputRecord:
        _require_unique(
            self.matched_source_ids, f"source IDs for legacy input {self.path}"
        )
        if self.disposition == "reconciled_exact" and not self.matched_source_ids:
            raise ValueError("reconciled_exact legacy input requires a matched source")
        return self


class SourceAnchor(StrictStudyModel):
    """Exact source passage supporting a semantic judgment."""

    source_id: StableId = Field(pattern=_ID_PATTERN)
    exact_quote: str = Field(min_length=1)
    locator: str = Field(min_length=1)


class CandidateAdjudicationProposal(StrictStudyModel):
    """Source-anchored semantic proposal for one discovery candidate.

    Selection roles are deliberately absent. They belong to the later
    theory-relative selection stage, not candidate triage.
    """

    candidate_id: StableId = Field(pattern=_ID_PATTERN)
    eligibility: CandidateEligibility
    episode_name: str | None = Field(default=None, min_length=1)
    temporal_start: str | None = Field(default=None, min_length=1)
    temporal_end: str | None = Field(default=None, min_length=1)
    boundary_rationale: str | None = Field(default=None, min_length=1)
    proposed_outcome: OutcomeStatus | None = None
    outcome_rationale: str | None = Field(default=None, min_length=1)
    uncertainty: str = Field(min_length=1)
    anchors: list[SourceAnchor] = Field(min_length=1)
    overlaps_candidate_ids: list[StableId] = Field(default_factory=list)

    @model_validator(mode="after")
    def _valid_semantic_proposal(self) -> CandidateAdjudicationProposal:
        _require_unique(
            self.overlaps_candidate_ids,
            f"overlap candidate IDs for {self.candidate_id}",
        )
        if self.candidate_id in self.overlaps_candidate_ids:
            raise ValueError("candidate cannot overlap itself")
        boundary_values = (
            self.episode_name,
            self.temporal_start,
            self.temporal_end,
            self.boundary_rationale,
        )
        if self.eligibility == "likely_episode":
            if any(value is None for value in boundary_values):
                raise ValueError(
                    "likely_episode requires episode name, temporal bounds, and "
                    "boundary rationale"
                )
            if self.proposed_outcome is None or self.outcome_rationale is None:
                raise ValueError(
                    "likely_episode requires a provisional outcome and rationale"
                )
        elif self.eligibility == "not_episode":
            if any(value is not None for value in boundary_values):
                raise ValueError("not_episode cannot propose an episode boundary")
            if self.proposed_outcome is not None or self.outcome_rationale is not None:
                raise ValueError("not_episode cannot propose an episode outcome")
            if self.overlaps_candidate_ids:
                raise ValueError("not_episode cannot propose episode overlap")
        elif self.proposed_outcome not in {None, "indeterminate"}:
            raise ValueError(
                "ambiguous eligibility may omit outcome or use indeterminate only"
            )
        return self


class CandidateAdjudicationBatch(StrictStudyModel):
    """Complete producer output for one declared candidate batch."""

    proposals: list[CandidateAdjudicationProposal] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_candidates(self) -> CandidateAdjudicationBatch:
        _require_unique(
            [item.candidate_id for item in self.proposals],
            "candidate adjudication proposal IDs",
        )
        return self


class CandidateReviewJudgment(StrictStudyModel):
    """Independent review that preserves and hash-binds the producer proposal."""

    candidate_id: StableId = Field(pattern=_ID_PATTERN)
    proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    disposition: Literal["accepted", "accepted_with_corrections", "rejected"]
    review_rationale: str = Field(min_length=1)
    corrected_proposal: CandidateAdjudicationProposal | None = None

    @model_validator(mode="after")
    def _valid_review_disposition(self) -> CandidateReviewJudgment:
        if self.disposition == "accepted_with_corrections":
            if self.corrected_proposal is None:
                raise ValueError(
                    "accepted_with_corrections requires a complete corrected proposal"
                )
            if self.corrected_proposal.candidate_id != self.candidate_id:
                raise ValueError("corrected proposal candidate ID must be preserved")
        elif self.corrected_proposal is not None:
            raise ValueError(
                "only accepted_with_corrections may include a corrected proposal"
            )
        return self


class CandidateReviewBatch(StrictStudyModel):
    """Complete independent review output for one producer batch."""

    judgments: list[CandidateReviewJudgment] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_candidates(self) -> CandidateReviewBatch:
        _require_unique(
            [item.candidate_id for item in self.judgments],
            "candidate review judgment IDs",
        )
        return self


class CandidateLinkageCluster(StrictStudyModel):
    """One structural identity shared by two or more frozen candidates.

    This is an agenda item for later semantic reconciliation, not a duplicate,
    merge, split, or overlap disposition.
    """

    cluster_id: StableId = Field(pattern=_ID_PATTERN)
    identity_type: Literal["shared_pinned_source", "exact_linked_title"]
    identity_value: str = Field(min_length=1)
    candidate_ids: list[StableId] = Field(min_length=2)
    batch_ids: list[StableId] = Field(min_length=1)
    crosses_batch_boundary: bool

    @model_validator(mode="after")
    def _valid_cluster(self) -> CandidateLinkageCluster:
        _require_unique(self.candidate_ids, f"candidate IDs for {self.cluster_id}")
        _require_unique(self.batch_ids, f"batch IDs for {self.cluster_id}")
        if self.crosses_batch_boundary != (len(self.batch_ids) > 1):
            raise ValueError("cross-batch flag must agree with batch membership")
        return self


class CandidateLinkageGraph(StrictStudyModel):
    """Deterministic structural reconciliation agenda for the frozen corpus."""

    schema_version: Literal["revolution-candidate-linkage/v1"]
    candidate_count: int = Field(gt=0)
    partition_sha256: str = Field(pattern=_SHA256_PATTERN)
    clusters: list[CandidateLinkageCluster]
    linked_candidate_count: int = Field(ge=0)
    cross_batch_cluster_count: int = Field(ge=0)
    semantic_non_claim: str = Field(min_length=1)

    @model_validator(mode="after")
    def _valid_graph_counts(self) -> CandidateLinkageGraph:
        _require_unique(
            [item.cluster_id for item in self.clusters],
            "candidate linkage cluster IDs",
        )
        observed_candidates = {
            candidate_id
            for cluster in self.clusters
            for candidate_id in cluster.candidate_ids
        }
        observed_cross_batch = sum(
            item.crosses_batch_boundary for item in self.clusters
        )
        if self.linked_candidate_count != len(observed_candidates):
            raise ValueError("linked candidate count does not reconcile")
        if self.cross_batch_cluster_count != observed_cross_batch:
            raise ValueError("cross-batch cluster count does not reconcile")
        if self.linked_candidate_count > self.candidate_count:
            raise ValueError("linked candidate count exceeds graph candidate count")
        return self


class CandidateIdentityNeighborhood(StrictStudyModel):
    """Source-anchored candidates requiring one cross-batch identity decision."""

    neighborhood_id: StableId = Field(pattern=_ID_PATTERN)
    candidate_ids: list[StableId] = Field(min_length=2)
    identity_evidence: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_neighborhood_members(self) -> CandidateIdentityNeighborhood:
        _require_unique(
            self.candidate_ids,
            f"candidate IDs for {self.neighborhood_id}",
        )
        _require_unique(
            self.identity_evidence,
            f"identity evidence for {self.neighborhood_id}",
        )
        return self


class ReconciledCaseGroup(StrictStudyModel):
    """One proposed episode identity within a structural neighborhood."""

    group_id: str = Field(pattern=r"^group_[1-9][0-9]*$")
    candidate_ids: list[StableId] = Field(min_length=1)
    canonical_candidate_id: StableId = Field(pattern=_ID_PATTERN)
    overlaps_group_ids: list[str] = Field(default_factory=list)
    identity_rationale: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)

    @model_validator(mode="after")
    def _valid_group(self) -> ReconciledCaseGroup:
        _require_unique(self.candidate_ids, f"candidate IDs for {self.group_id}")
        _require_unique(
            self.overlaps_group_ids,
            f"overlap group IDs for {self.group_id}",
        )
        if self.canonical_candidate_id not in self.candidate_ids:
            raise ValueError("canonical candidate must belong to its case group")
        if self.group_id in self.overlaps_group_ids:
            raise ValueError("case group cannot overlap itself")
        return self


class CandidateIdentityResolution(StrictStudyModel):
    """Complete merge/split/overlap proposal for one identity neighborhood."""

    neighborhood_id: StableId = Field(pattern=_ID_PATTERN)
    groups: list[ReconciledCaseGroup] = Field(min_length=1)
    resolution_rationale: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)

    @model_validator(mode="after")
    def _valid_resolution(self) -> CandidateIdentityResolution:
        group_ids = [group.group_id for group in self.groups]
        _require_unique(group_ids, f"group IDs for {self.neighborhood_id}")
        member_ids = [
            candidate_id
            for group in self.groups
            for candidate_id in group.candidate_ids
        ]
        _require_unique(
            member_ids,
            f"grouped candidate IDs for {self.neighborhood_id}",
        )
        known_groups = set(group_ids)
        for group in self.groups:
            _require_subset(
                group.overlaps_group_ids,
                known_groups,
                f"overlaps for {group.group_id}",
            )
        return self


class CandidateIdentityResolutionBatch(StrictStudyModel):
    """Complete producer output for one reconciliation transport batch."""

    resolutions: list[CandidateIdentityResolution] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_resolutions(self) -> CandidateIdentityResolutionBatch:
        _require_unique(
            [item.neighborhood_id for item in self.resolutions],
            "candidate identity neighborhood IDs",
        )
        return self


class CandidateIdentityReviewJudgment(StrictStudyModel):
    """Hash-bound independent review of one identity resolution."""

    neighborhood_id: StableId = Field(pattern=_ID_PATTERN)
    resolution_sha256: str = Field(pattern=_SHA256_PATTERN)
    disposition: Literal["accepted", "accepted_with_corrections", "rejected"]
    review_rationale: str = Field(min_length=1)
    corrected_resolution: CandidateIdentityResolution | None = None

    @model_validator(mode="after")
    def _valid_disposition(self) -> CandidateIdentityReviewJudgment:
        if self.disposition == "accepted_with_corrections":
            if self.corrected_resolution is None:
                raise ValueError(
                    "accepted_with_corrections requires a corrected resolution"
                )
            if self.corrected_resolution.neighborhood_id != self.neighborhood_id:
                raise ValueError("corrected resolution must preserve neighborhood ID")
        elif self.corrected_resolution is not None:
            raise ValueError(
                "only accepted_with_corrections may contain a corrected resolution"
            )
        return self


class CandidateIdentityReviewBatch(StrictStudyModel):
    """Complete independent review for one reconciliation transport batch."""

    judgments: list[CandidateIdentityReviewJudgment] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_judgments(self) -> CandidateIdentityReviewBatch:
        _require_unique(
            [item.neighborhood_id for item in self.judgments],
            "candidate identity review neighborhood IDs",
        )
        return self


class CaseOutcomeReview(StrictStudyModel):
    """Producer judgment and independent disposition for one case outcome."""

    case_id: StableId = Field(pattern=_ID_PATTERN)
    proposed_outcome: OutcomeStatus
    proposed_selection_roles: list[SelectionRole] = Field(default_factory=list)
    anchors: list[SourceAnchor] = Field(min_length=1)
    rationale: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    producer_model: str = Field(min_length=1)
    producer_trace_id: str = Field(min_length=1)
    disposition: ReviewDisposition
    reviewer_model: str | None = None
    reviewer_trace_id: str | None = None
    review_rationale: str | None = None
    corrected_outcome: OutcomeStatus | None = None
    corrected_selection_roles: list[SelectionRole] | None = None

    @model_validator(mode="after")
    def _valid_review(self) -> CaseOutcomeReview:
        _require_unique(
            self.proposed_selection_roles,
            f"proposed selection roles for {self.case_id}",
        )
        if self.corrected_selection_roles is not None:
            _require_unique(
                self.corrected_selection_roles,
                f"corrected selection roles for {self.case_id}",
            )
        if self.disposition == "pending":
            if any(
                value is not None
                for value in (
                    self.reviewer_model,
                    self.reviewer_trace_id,
                    self.review_rationale,
                    self.corrected_outcome,
                    self.corrected_selection_roles,
                )
            ):
                raise ValueError(
                    "pending review cannot contain reviewer disposition fields"
                )
            return self
        if (
            not self.reviewer_model
            or not self.reviewer_trace_id
            or not self.review_rationale
        ):
            raise ValueError(
                "completed review requires reviewer model, trace, and rationale"
            )
        if self.disposition == "accepted_with_corrections":
            if (
                self.corrected_outcome is None
                and self.corrected_selection_roles is None
            ):
                raise ValueError("accepted_with_corrections requires a corrected value")
        elif (
            self.corrected_outcome is not None
            or self.corrected_selection_roles is not None
        ):
            raise ValueError(
                "only accepted_with_corrections may contain corrected values"
            )
        return self


class ComparativeExpectation(StrictStudyModel):
    """Pre-inference expectation that makes later case roles meaningful."""

    expectation_id: StableId = Field(pattern=_ID_PATTERN)
    proposition: str = Field(min_length=1)
    mechanism_candidates: list[str] = Field(min_length=1)
    rival_expectations: list[str] = Field(min_length=1)
    scope_conditions: list[str] = Field(min_length=1)
    observable_contrast: str = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_expectation_members(self) -> ComparativeExpectation:
        _require_unique(self.mechanism_candidates, "mechanism candidates")
        _require_unique(self.rival_expectations, "rival expectations")
        _require_unique(self.scope_conditions, "expectation scope conditions")
        return self


class SourceDevelopmentNeed(StrictStudyModel):
    """One source-acquisition target; this is an agenda, not admitted evidence."""

    need_id: StableId = Field(pattern=_ID_PATTERN)
    case_id: StableId = Field(pattern=_ID_PATTERN)
    priority: Literal["high", "medium", "low"]
    source_class: SelectionSourceClass
    inferential_question: str = Field(min_length=1)
    diagnostic_value: str = Field(min_length=1)
    source_risks: list[str] = Field(min_length=1)
    stop_when: str = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_source_risks(self) -> SourceDevelopmentNeed:
        _require_unique(self.source_risks, f"source risks for {self.need_id}")
        return self


class SelectedCaseAssignment(StrictStudyModel):
    """Theory-relative use and source readiness for one proposed case."""

    case_id: StableId = Field(pattern=_ID_PATTERN)
    selection_roles: list[SelectionRole] = Field(min_length=1)
    comparison_rationale: str = Field(min_length=1)
    expectation_fit: str = Field(min_length=1)
    comparability_strengths: list[str] = Field(min_length=1)
    comparability_limits: list[str] = Field(min_length=1)
    source_readiness: Literal["requires_source_development"]
    source_agenda: list[SourceDevelopmentNeed] = Field(min_length=2)

    @model_validator(mode="after")
    def _coherent_assignment(self) -> SelectedCaseAssignment:
        _require_unique(self.selection_roles, f"selection roles for {self.case_id}")
        _require_unique(
            self.comparability_strengths,
            f"comparability strengths for {self.case_id}",
        )
        _require_unique(
            self.comparability_limits,
            f"comparability limits for {self.case_id}",
        )
        _require_unique(
            [item.need_id for item in self.source_agenda],
            f"source need IDs for {self.case_id}",
        )
        if any(item.case_id != self.case_id for item in self.source_agenda):
            raise ValueError("source agenda must retain its selected case ID")
        return self


class SelectedCasePairAssessment(StrictStudyModel):
    """Pairwise comparability without claiming unobserved independence."""

    left_case_id: StableId = Field(pattern=_ID_PATTERN)
    right_case_id: StableId = Field(pattern=_ID_PATTERN)
    relationship_status: Literal["no_declared_overlap_pending_source_review"]
    comparability_rationale: str = Field(min_length=1)
    dependence_risks: list[str] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _canonical_pair_order(cls, value: object) -> object:
        """Treat pair direction as presentation and persist one canonical order."""

        if isinstance(value, dict):
            left = value.get("left_case_id")
            right = value.get("right_case_id")
            if isinstance(left, str) and isinstance(right, str) and left > right:
                value = {**value, "left_case_id": right, "right_case_id": left}
        return value

    @model_validator(mode="after")
    def _valid_pair(self) -> SelectedCasePairAssessment:
        if self.left_case_id == self.right_case_id:
            raise ValueError("selected case pair must reference two distinct cases")
        _require_unique(
            self.dependence_risks,
            f"dependence risks for {self.left_case_id}/{self.right_case_id}",
        )
        return self


class SelectionFinalistExclusion(StrictStudyModel):
    """One serious alternative retained to expose the selection decision."""

    case_id: StableId = Field(pattern=_ID_PATTERN)
    reason: FinalistExclusionReason
    rationale: str = Field(min_length=1)


class ComparativeCaseSelectionProposal(StrictStudyModel):
    """Complete producer proposal for one bounded comparative set."""

    proposal_id: StableId = Field(pattern=_ID_PATTERN)
    selection_question: str = Field(min_length=1)
    expectation: ComparativeExpectation
    selected_cases: list[SelectedCaseAssignment] = Field(min_length=2, max_length=6)
    pair_assessments: list[SelectedCasePairAssessment] = Field(min_length=1)
    finalist_exclusions: list[SelectionFinalistExclusion] = Field(min_length=2)
    set_rationale: str = Field(min_length=1)
    selection_limitations: list[str] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_case_set(self) -> ComparativeCaseSelectionProposal:
        case_ids = [item.case_id for item in self.selected_cases]
        _require_unique(case_ids, "selected case IDs")
        _require_unique(
            [item.case_id for item in self.finalist_exclusions],
            "finalist exclusion case IDs",
        )
        if set(case_ids) & {item.case_id for item in self.finalist_exclusions}:
            raise ValueError("selected cases cannot also be finalist exclusions")
        observed_pairs = {
            (item.left_case_id, item.right_case_id) for item in self.pair_assessments
        }
        expected_pairs = {
            (left, right)
            for index, left in enumerate(sorted(case_ids))
            for right in sorted(case_ids)[index + 1 :]
        }
        if observed_pairs != expected_pairs or len(observed_pairs) != len(
            self.pair_assessments
        ):
            raise ValueError(
                "pair assessments must cover every selected pair exactly once"
            )
        _require_unique(self.selection_limitations, "selection limitations")
        _require_unique(self.non_claims, "selection non-claims")
        need_ids = [
            need.need_id
            for assignment in self.selected_cases
            for need in assignment.source_agenda
        ]
        _require_unique(need_ids, "source need IDs across selected cases")
        return self


class ComparativeCaseSelectionReview(StrictStudyModel):
    """Independent review bound to exact producer proposal bytes."""

    proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    disposition: Literal["accepted", "accepted_with_corrections", "rejected"]
    review_rationale: str = Field(min_length=1)
    challenge_findings: list[str] = Field(min_length=1)
    corrected_proposal: ComparativeCaseSelectionProposal | None = None

    @model_validator(mode="after")
    def _valid_selection_review(self) -> ComparativeCaseSelectionReview:
        _require_unique(self.challenge_findings, "selection review findings")
        if self.disposition == "accepted_with_corrections":
            if self.corrected_proposal is None:
                raise ValueError(
                    "accepted_with_corrections requires a corrected proposal"
                )
        elif self.corrected_proposal is not None:
            raise ValueError("only accepted_with_corrections may contain a correction")
        return self


class ComparativeSelectedSet(StrictStudyModel):
    """Accepted Slice D artifact with exact lineage and unresolved source needs."""

    schema_version: Literal["revolution-comparative-selected-set/v1"]
    study_id: StableId = Field(pattern=_ID_PATTERN)
    selection_design_id: StableId = Field(pattern=_ID_PATTERN)
    study_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_inventory_sha256: str = Field(pattern=_SHA256_PATTERN)
    selection_catalog_sha256: str = Field(pattern=_SHA256_PATTERN)
    prompt_sha256: str = Field(pattern=_SHA256_PATTERN)
    producer_sha256: str = Field(pattern=_SHA256_PATTERN)
    review_sha256: str = Field(pattern=_SHA256_PATTERN)
    model: str = Field(min_length=1)
    reasoning_effort: Literal["medium"]
    selected_case_ids: list[StableId] = Field(min_length=2, max_length=6)
    selected_cases: list[CaseDefinition] = Field(min_length=2, max_length=6)
    selection: ComparativeCaseSelectionProposal
    outcome_distribution: dict[OutcomeStatus, int]
    source_readiness: Literal["requires_source_development"]
    lifecycle: Literal["selected"]

    @model_validator(mode="after")
    def _coherent_selected_set(self) -> ComparativeSelectedSet:
        _require_unique(self.selected_case_ids, "selected set case IDs")
        selected_by_id = {item.case_id: item for item in self.selected_cases}
        if set(self.selected_case_ids) != set(selected_by_id):
            raise ValueError("selected case IDs must match selected case definitions")
        assignments = {item.case_id: item for item in self.selection.selected_cases}
        if set(self.selected_case_ids) != set(assignments):
            raise ValueError("selected case IDs must match selection assignments")
        for case_id, case in selected_by_id.items():
            if set(case.selection_roles) != set(assignments[case_id].selection_roles):
                raise ValueError(f"selected case roles differ for {case_id}")
        observed_distribution = {
            status: sum(
                item.provisional_outcome == status for item in self.selected_cases
            )
            for status in (
                "revolutionary_transformation",
                "non_transformation",
                "indeterminate",
            )
        }
        if self.outcome_distribution != observed_distribution:
            raise ValueError("selected outcome distribution does not reconcile")
        validate_selected_case_variation(self.selected_cases, self.selected_case_ids)
        return self


class SourceDesignCase(StrictStudyModel):
    """One immutable selected-case boundary inherited by source development."""

    case_id: StableId
    episode_name: str = Field(min_length=1)
    temporal_start: str = Field(min_length=1)
    temporal_end: str = Field(min_length=1)
    provisional_outcome: OutcomeStatus


class ComparativeSourceDesign(StrictStudyModel):
    """Shared questions and criticism rules frozen before source retrieval."""

    schema_version: Literal["revolution-comparative-source-design/v1"]
    design_id: StableId
    selected_set_sha256: str = Field(pattern=_SHA256_PATTERN)
    selected_cases: list[SourceDesignCase] = Field(min_length=2, max_length=6)
    expectation: ComparativeExpectation
    shared_constructs: list[str] = Field(min_length=1)
    shared_questions: list[str] = Field(min_length=1)
    admissible_source_roles: list[SourceRole] = Field(min_length=4, max_length=4)
    criticism_dimensions: list[
        Literal[
            "authenticity",
            "standpoint",
            "incentives",
            "access",
            "retrospective_bias",
            "strategic_silence",
            "survival_selection",
            "translation",
            "dependence",
            "need_fit",
        ]
    ] = Field(min_length=10, max_length=10)
    asymmetry_policy: str = Field(min_length=1)
    stopping_policy: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)
    status: Literal["frozen"]
    frozen_at: AwareDatetime

    @model_validator(mode="after")
    def _complete_source_design(self) -> ComparativeSourceDesign:
        _require_unique(
            [item.case_id for item in self.selected_cases], "source-design case IDs"
        )
        _require_unique(self.shared_constructs, "shared source constructs")
        _require_unique(self.shared_questions, "shared source questions")
        _require_unique(self.admissible_source_roles, "admissible source roles")
        _require_unique(self.criticism_dimensions, "source criticism dimensions")
        _require_unique(self.non_claims, "source-design non-claims")
        if set(self.admissible_source_roles) != {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }:
            raise ValueError("source design must disposition all four source roles")
        if set(self.criticism_dimensions) != {
            "authenticity",
            "standpoint",
            "incentives",
            "access",
            "retrospective_bias",
            "strategic_silence",
            "survival_selection",
            "translation",
            "dependence",
            "need_fit",
        }:
            raise ValueError("source design must retain every criticism dimension")
        return self


class SourceCandidateSpec(StrictStudyModel):
    """Reviewed direct locator frozen in a case plan before acquisition."""

    source_id: StableId
    case_id: StableId
    need_id: StableId
    work_id: StableId
    title: str = Field(min_length=1)
    author_or_originator: str = Field(min_length=1)
    publisher: str = Field(min_length=1)
    publication_date: str = Field(min_length=1)
    language: str = Field(min_length=1)
    source_role: SourceRole
    source_genre: str = Field(min_length=1)
    source_use: Literal["case_evidence_candidate", "discovery_orientation"]
    requested_url: str = Field(pattern=r"^https://")
    discovery_method: Literal["analyst_reviewed_direct_locator"]
    discovery_query: str = Field(min_length=1)
    discovery_result_url: str = Field(pattern=r"^https://")
    access_and_license: str = Field(min_length=1)
    translation_lineage: str = Field(min_length=1)
    expected_trace_production: str = Field(min_length=1)
    known_pre_acquisition_limits: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_candidate_limits(self) -> SourceCandidateSpec:
        _require_unique(
            self.known_pre_acquisition_limits,
            f"pre-acquisition limits for {self.source_id}",
        )
        return self


class SourceRoleDisposition(StrictStudyModel):
    """Visible treatment of one analytical perspective in one case plan."""

    source_role: SourceRole
    disposition: Literal[
        "candidate_supplied", "unavailable_in_slice", "deferred_to_later_need"
    ]
    source_ids: list[StableId] = Field(default_factory=list)
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_role_disposition(self) -> SourceRoleDisposition:
        _require_unique(self.source_ids, f"source IDs for role {self.source_role}")
        if self.disposition == "candidate_supplied" and not self.source_ids:
            raise ValueError("candidate_supplied source role requires source IDs")
        if self.disposition != "candidate_supplied" and self.source_ids:
            raise ValueError("unsupplied source role cannot reference source IDs")
        return self


class CaseSourcePlan(StrictStudyModel):
    """One selected case's source-development plan frozen before retrieval."""

    schema_version: Literal["revolution-case-source-plan/v1"]
    plan_id: StableId
    comparative_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    selected_set_sha256: str = Field(pattern=_SHA256_PATTERN)
    case: CaseDefinition
    focal_need: SourceDevelopmentNeed
    expected_trace_production: list[str] = Field(min_length=1)
    inclusion_rules: list[str] = Field(min_length=1)
    exclusion_rules: list[str] = Field(min_length=1)
    candidate_sources: list[SourceCandidateSpec] = Field(min_length=1)
    source_role_dispositions: list[SourceRoleDisposition] = Field(
        min_length=4, max_length=4
    )
    lifecycle: Literal["frozen"]

    @model_validator(mode="after")
    def _coherent_case_source_plan(self) -> CaseSourcePlan:
        if self.focal_need.case_id != self.case.case_id:
            raise ValueError("focal source need must belong to the planned case")
        source_ids = [item.source_id for item in self.candidate_sources]
        _require_unique(source_ids, f"candidate source IDs for {self.plan_id}")
        if any(
            item.case_id != self.case.case_id
            or item.need_id != self.focal_need.need_id
            for item in self.candidate_sources
        ):
            raise ValueError("candidate sources must retain case and focal-need IDs")
        roles = [item.source_role for item in self.source_role_dispositions]
        _require_unique(roles, f"source-role dispositions for {self.plan_id}")
        if set(roles) != {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }:
            raise ValueError("case source plan must disposition all four source roles")
        disposition_ids = {
            source_id
            for item in self.source_role_dispositions
            for source_id in item.source_ids
        }
        if disposition_ids != set(source_ids):
            raise ValueError("source-role dispositions must cover every candidate source")
        return self


class AcquiredSource(StrictStudyModel):
    """Exact raw and normalized custody for one reviewed locator."""

    schema_version: Literal["revolution-acquired-source/v1"]
    source_id: StableId
    case_id: StableId
    need_id: StableId
    work_id: StableId
    title: str = Field(min_length=1)
    author_or_originator: str = Field(min_length=1)
    publisher: str = Field(min_length=1)
    publication_date: str = Field(min_length=1)
    language: str = Field(min_length=1)
    source_role: SourceRole
    source_genre: str = Field(min_length=1)
    source_use: Literal["case_evidence_candidate", "discovery_orientation"]
    requested_url: str = Field(pattern=r"^https://")
    final_url: str = Field(pattern=r"^https://")
    discovery_method: Literal["analyst_reviewed_direct_locator"]
    discovery_query: str = Field(min_length=1)
    discovery_result_url: str = Field(pattern=r"^https://")
    retrieved_at: AwareDatetime
    retrieval_method: str = Field(min_length=1)
    fetch_status: int = Field(ge=200, lt=400)
    content_type: str = Field(min_length=1)
    raw_path: str = Field(min_length=1)
    raw_sha256: str = Field(pattern=_SHA256_PATTERN)
    raw_bytes: int = Field(gt=0)
    normalized_path: str = Field(min_length=1)
    normalized_sha256: str = Field(pattern=_SHA256_PATTERN)
    normalized_chars: int = Field(gt=0)
    extraction_method: str = Field(min_length=1)
    extraction_warnings: list[str] = Field(default_factory=list)
    page_count: int | None = Field(default=None, ge=1)
    access_and_license: str = Field(min_length=1)
    translation_lineage: str = Field(min_length=1)
    lifecycle: Literal["acquired"]


class SourcePassageAnchor(StrictStudyModel):
    """Deterministic passage offered to semantic assessment by stable ID."""

    anchor_id: StableId
    source_id: StableId
    locator: str = Field(min_length=1)
    exact_text: str = Field(min_length=1)
    exact_text_sha256: str = Field(pattern=_SHA256_PATTERN)
    normalized_start: int = Field(ge=0)
    normalized_end: int = Field(gt=0)

    @model_validator(mode="after")
    def _valid_anchor_offsets(self) -> SourcePassageAnchor:
        if self.normalized_end <= self.normalized_start:
            raise ValueError("source passage anchor requires an increasing span")
        return self


class SourceJudgment(StrictStudyModel):
    """Complete source criticism for one source; generated without mutable text."""

    source_id: StableId
    source_role: SourceRole
    work_id: StableId
    audience: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None
    )
    purpose: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None
    )
    competence: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None
    )
    preservation: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None
    )
    temporal_proximity: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None
    )
    need_fit: Literal["direct", "adjacent", "not_fit", "unresolved"]
    relevant_anchor_ids: list[StableId] = Field(default_factory=list)
    authenticity_limit: str = Field(min_length=1)
    standpoint: str = Field(min_length=1)
    incentives: str = Field(min_length=1)
    access_limits: str = Field(min_length=1)
    retrospective_bias: str = Field(min_length=1)
    strategic_silence: str = Field(min_length=1)
    survival_selection: str = Field(min_length=1)
    translation_limit: str = Field(min_length=1)
    dependence_assessment: str = Field(min_length=1)
    contribution: str = Field(min_length=1)
    decision: Literal["admit", "reject", "defer"]
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _valid_source_judgment(self) -> SourceJudgment:
        _require_unique(
            self.relevant_anchor_ids, f"relevant anchors for {self.source_id}"
        )
        if self.decision == "admit":
            if self.need_fit not in {"direct", "adjacent"}:
                raise ValueError("admitted source must have direct or adjacent need fit")
            if not self.relevant_anchor_ids:
                raise ValueError("admitted source requires a relevant exact anchor")
        return self


class CaseNeedJudgment(StrictStudyModel):
    """Bounded answer or explicit limitation for the focal source need."""

    disposition: SourceNeedDisposition
    bounded_finding: str = Field(min_length=1)
    timing_assessment: str = Field(min_length=1)
    conflicts: list[str]
    unresolved_gaps: list[str]
    claim_limits: list[str] = Field(min_length=1)
    stop_reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_need_judgment_lists(self) -> CaseNeedJudgment:
        _require_unique(self.conflicts, "source conflicts")
        _require_unique(self.unresolved_gaps, "unresolved source gaps")
        _require_unique(self.claim_limits, "source claim limits")
        return self


class SourceAssessmentProposal(StrictStudyModel):
    """Source-bounded semantic assessment returned by one case-level call."""

    schema_version: Literal["revolution-source-assessment-proposal/v1"]
    assessment_id: StableId
    comparative_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_plan_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_id: StableId
    need_id: StableId
    source_judgments: list[SourceJudgment] = Field(min_length=1)
    need_judgment: CaseNeedJudgment

    @model_validator(mode="after")
    def _unique_assessed_sources(self) -> SourceAssessmentProposal:
        _require_unique(
            [item.source_id for item in self.source_judgments],
            f"assessment sources for {self.case_id}",
        )
        return self


class RelevantSourceSpan(StrictStudyModel):
    """Exact retained text materialized from a model-selected anchor ID."""

    source_id: StableId
    anchor_id: StableId
    locator: str = Field(min_length=1)
    exact_text: str = Field(min_length=1)
    exact_text_sha256: str = Field(pattern=_SHA256_PATTERN)


class EffectiveSourceAssessment(StrictStudyModel):
    """Validated proposal with deterministic exact-text bindings."""

    schema_version: Literal["revolution-effective-source-assessment/v1"]
    proposal: SourceAssessmentProposal
    relevant_spans: list[RelevantSourceSpan]
    admitted_source_ids: list[StableId]

    @model_validator(mode="after")
    def _coherent_effective_assessment(self) -> EffectiveSourceAssessment:
        _require_unique(
            [item.anchor_id for item in self.relevant_spans],
            "materialized relevant span IDs",
        )
        _require_unique(self.admitted_source_ids, "admitted source IDs")
        expected = {
            item.source_id
            for item in self.proposal.source_judgments
            if item.decision == "admit"
        }
        if set(self.admitted_source_ids) != expected:
            raise ValueError("admitted source IDs must match semantic decisions")
        if not expected and self.proposal.need_judgment.disposition != "source_limited":
            raise ValueError("source-ready assessment requires an admitted source")
        return self


class CaseSourcePacket(StrictStudyModel):
    """Hash-bound case source packet for the first focal source need."""

    schema_version: Literal["revolution-case-source-packet/v1"]
    comparative_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_plan_sha256: str = Field(pattern=_SHA256_PATTERN)
    selected_set_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_id: StableId
    need_id: StableId
    acquired_sources: list[AcquiredSource] = Field(min_length=1)
    assessment: EffectiveSourceAssessment
    unresolved_source_roles: list[SourceRole]
    pair_review_sha256: str = Field(pattern=_SHA256_PATTERN)
    review_disposition: Literal["accepted", "downgrade_to_source_limited"]
    effective_bounded_finding: str = Field(min_length=1)
    effective_claim_limits: list[str] = Field(min_length=1)
    lifecycle: SourceNeedDisposition

    @model_validator(mode="after")
    def _coherent_case_packet(self) -> CaseSourcePacket:
        source_ids = [item.source_id for item in self.acquired_sources]
        _require_unique(source_ids, f"packet sources for {self.case_id}")
        _require_unique(
            self.unresolved_source_roles, f"unresolved source roles for {self.case_id}"
        )
        if (
            self.assessment.proposal.case_id != self.case_id
            or self.assessment.proposal.need_id != self.need_id
        ):
            raise ValueError("packet assessment must retain case and source need")
        if self.lifecycle != self.assessment.proposal.need_judgment.disposition:
            if self.review_disposition != "downgrade_to_source_limited":
                raise ValueError("packet lifecycle differs without a reviewer downgrade")
            if self.lifecycle != "source_limited":
                raise ValueError("reviewer may only downgrade packet lifecycle")
        _require_unique(
            self.effective_claim_limits, f"effective claim limits for {self.case_id}"
        )
        return self


class CaseAssessmentReview(StrictStudyModel):
    """Independent pair reviewer disposition for one exact case assessment."""

    case_id: StableId
    assessment_sha256: str = Field(pattern=_SHA256_PATTERN)
    construct_equivalence: Literal["adequate", "limited", "not_equivalent"]
    source_regime_assessment: str = Field(min_length=1)
    missing_counter_perspectives: list[str]
    unsupported_symmetry_risks: list[str]
    disposition: Literal["accepted", "downgrade_to_source_limited", "rejected"]
    rationale: str = Field(min_length=1)
    corrected_bounded_finding: str | None = Field(default=None, min_length=1)
    additional_claim_limits: list[str]

    @model_validator(mode="after")
    def _valid_case_assessment_review(self) -> CaseAssessmentReview:
        _require_unique(
            self.missing_counter_perspectives,
            f"missing perspectives for {self.case_id}",
        )
        _require_unique(
            self.unsupported_symmetry_risks,
            f"symmetry risks for {self.case_id}",
        )
        _require_unique(
            self.additional_claim_limits,
            f"review claim limits for {self.case_id}",
        )
        corrected = self.corrected_bounded_finding is not None
        if self.disposition == "accepted" and corrected:
            raise ValueError("accepted assessment cannot replace its bounded finding")
        if self.disposition == "downgrade_to_source_limited" and not corrected:
            raise ValueError("assessment downgrade requires a corrected bounded finding")
        return self


class PairedSourceReview(StrictStudyModel):
    """Independent review of two exact case assessments and their asymmetry."""

    schema_version: Literal["revolution-paired-source-review/v1"]
    review_id: StableId
    comparative_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_reviews: list[CaseAssessmentReview] = Field(min_length=2, max_length=6)
    pair_disposition: Literal["accepted", "accepted_with_limits", "rejected"]
    comparative_questions_preserved: str = Field(min_length=1)
    asymmetry_summary: str = Field(min_length=1)
    comparison_limits: list[str] = Field(min_length=1)
    next_actions: list[str] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_pair_review(self) -> PairedSourceReview:
        _require_unique(
            [item.case_id for item in self.case_reviews], "pair-review case IDs"
        )
        _require_unique(self.comparison_limits, "pair-review comparison limits")
        _require_unique(self.next_actions, "pair-review next actions")
        _require_unique(self.non_claims, "pair-review non-claims")
        return self


class SourceArtifactRef(StrictStudyModel):
    """Path and digest for one persisted source-development artifact."""

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=_SHA256_PATTERN)


class CaseSourceManifestItem(StrictStudyModel):
    """One case's exact plan, custody, assessment, and packet references."""

    case_id: StableId
    need_id: StableId
    case_plan: SourceArtifactRef
    acquired_sources: list[SourceArtifactRef] = Field(min_length=1)
    anchor_catalog: SourceArtifactRef
    assessment: SourceArtifactRef | None = None
    packet: SourceArtifactRef | None = None
    lifecycle: Literal["acquired", "assessed", "source_ready", "source_limited"]


class RevolutionCaseSourceManifest(StrictStudyModel):
    """Resumable pair-level lineage for Plan 041 Slice A."""

    schema_version: Literal["revolution-case-source-manifest/v1"]
    lifecycle: Literal[
        "prepared", "assessing", "reviewing", "accepted", "source_limited", "blocked"
    ]
    selected_set: SourceArtifactRef
    source_specification: SourceArtifactRef
    comparative_design: SourceArtifactRef
    cases: list[CaseSourceManifestItem] = Field(min_length=2, max_length=6)
    pair_review: SourceArtifactRef | None = None
    model: str = Field(min_length=1)
    reasoning_effort: Literal["medium"]
    semantic_call_count_expected: Literal[3]
    semantic_call_count_completed: int = Field(ge=0, le=3)
    trace_id: str = Field(min_length=1)
    observed_run_id: str | None = None
    revision: str | None = None
    prepared_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    non_claims: list[str] = Field(min_length=1)
    failure: str | None = None

    @model_validator(mode="after")
    def _coherent_source_manifest(self) -> RevolutionCaseSourceManifest:
        _require_unique([item.case_id for item in self.cases], "source-manifest case IDs")
        if self.lifecycle in {"accepted", "source_limited"}:
            if self.pair_review is None or self.semantic_call_count_completed != 3:
                raise ValueError("completed source manifest requires all calls and review")
            if self.completed_at is None:
                raise ValueError("completed source manifest requires completion time")
        if self.lifecycle == "blocked" and not self.failure:
            raise ValueError("blocked source manifest requires a failure")
        return self


class SourceNeedReview(StrictStudyModel):
    """Independent disposition of one exact source-need record."""

    need_id: StableId
    source_record_sha256: str = Field(pattern=_SHA256_PATTERN)
    record_kind: Literal["accepted_slice_a_packet", "slice_b_assessment"]
    disposition: Literal["accepted", "downgrade_to_source_limited", "rejected"]
    rationale: str = Field(min_length=1)
    corrected_bounded_finding: str | None = Field(default=None, min_length=1)
    additional_claim_limits: list[str]

    @model_validator(mode="after")
    def _valid_need_review(self) -> SourceNeedReview:
        _require_unique(
            self.additional_claim_limits,
            f"review claim limits for {self.need_id}",
        )
        corrected = self.corrected_bounded_finding is not None
        if self.disposition == "accepted" and corrected:
            raise ValueError("accepted need review cannot replace its bounded finding")
        if self.disposition == "downgrade_to_source_limited" and not corrected:
            raise ValueError("need downgrade requires a corrected bounded finding")
        return self


class CompletedSourceRoleDisposition(StrictStudyModel):
    """Final case-level coverage judgment for one required source perspective."""

    source_role: SourceRole
    disposition: Literal["covered", "source_limited", "unavailable"]
    source_ids: list[StableId]
    work_ids: list[StableId]
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _valid_completed_role(self) -> CompletedSourceRoleDisposition:
        _require_unique(self.source_ids, f"completed sources for {self.source_role}")
        _require_unique(self.work_ids, f"completed works for {self.source_role}")
        if self.disposition == "covered" and (not self.source_ids or not self.work_ids):
            raise ValueError("covered source role requires source and work identities")
        if self.disposition == "unavailable" and (self.source_ids or self.work_ids):
            raise ValueError("unavailable source role cannot cite retained sources")
        return self


class CasePacketCompletenessReview(StrictStudyModel):
    """Independent review of all inherited needs and source roles for one case."""

    case_id: StableId
    need_reviews: list[SourceNeedReview] = Field(min_length=3, max_length=3)
    source_role_dispositions: list[CompletedSourceRoleDisposition] = Field(
        min_length=4, max_length=4
    )
    trace_readiness: Literal["trace_ready", "source_limited", "blocked"]
    source_regime_assessment: str = Field(min_length=1)
    source_opportunity_assessment: str = Field(min_length=1)
    dependence_risks: list[str]
    missing_counter_perspectives: list[str]
    case_claim_limits: list[str] = Field(min_length=1)
    next_evidence: list[str] = Field(min_length=1)
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_case_packet_review(self) -> CasePacketCompletenessReview:
        _require_unique(
            [item.need_id for item in self.need_reviews],
            f"reviewed needs for {self.case_id}",
        )
        roles = [item.source_role for item in self.source_role_dispositions]
        _require_unique(roles, f"reviewed source roles for {self.case_id}")
        if set(roles) != {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }:
            raise ValueError("packet review must disposition all four source roles")
        _require_unique(self.dependence_risks, f"dependence risks for {self.case_id}")
        _require_unique(
            self.missing_counter_perspectives,
            f"missing counter-perspectives for {self.case_id}",
        )
        _require_unique(self.case_claim_limits, f"case limits for {self.case_id}")
        _require_unique(self.next_evidence, f"next evidence for {self.case_id}")
        return self


class SourcePacketCompletenessReview(StrictStudyModel):
    """Independent terminal review of two complete, asymmetric source packets."""

    schema_version: Literal["revolution-source-packet-completeness-review/v1"]
    review_id: StableId
    comparative_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    selected_set_sha256: str = Field(pattern=_SHA256_PATTERN)
    slice_a_manifest_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_reviews: list[CasePacketCompletenessReview] = Field(min_length=2, max_length=2)
    pair_disposition: Literal["accepted", "accepted_with_limits", "blocked"]
    comparative_questions_preserved: str = Field(min_length=1)
    asymmetry_summary: str = Field(min_length=1)
    comparison_limits: list[str] = Field(min_length=1)
    next_actions: list[str] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_packet_review(self) -> SourcePacketCompletenessReview:
        _require_unique(
            [item.case_id for item in self.case_reviews],
            "packet-completeness review case IDs",
        )
        _require_unique(self.comparison_limits, "packet-review comparison limits")
        _require_unique(self.next_actions, "packet-review next actions")
        _require_unique(self.non_claims, "packet-review non-claims")
        if self.pair_disposition != "blocked" and any(
            item.trace_readiness == "blocked" for item in self.case_reviews
        ):
            raise ValueError("non-blocked packet review cannot contain a blocked case")
        return self


class CompleteCaseSourcePacket(StrictStudyModel):
    """All three inherited needs and four source-role dispositions for one case."""

    schema_version: Literal["revolution-complete-case-source-packet/v1"]
    comparative_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    selected_set_sha256: str = Field(pattern=_SHA256_PATTERN)
    slice_a_manifest_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_id: StableId
    need_packets: list[CaseSourcePacket] = Field(min_length=3, max_length=3)
    need_reviews: list[SourceNeedReview] = Field(min_length=3, max_length=3)
    source_role_dispositions: list[CompletedSourceRoleDisposition] = Field(
        min_length=4, max_length=4
    )
    completeness_review_sha256: str = Field(pattern=_SHA256_PATTERN)
    trace_readiness: Literal["trace_ready", "source_limited"]
    source_regime_assessment: str = Field(min_length=1)
    effective_claim_limits: list[str] = Field(min_length=1)
    next_evidence: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_complete_case_packet(self) -> CompleteCaseSourcePacket:
        if any(item.case_id != self.case_id for item in self.need_packets):
            raise ValueError("complete packet cannot mix case identities")
        _require_unique(
            [item.need_id for item in self.need_packets],
            f"complete packet needs for {self.case_id}",
        )
        if {item.need_id for item in self.need_reviews} != {
            item.need_id for item in self.need_packets
        }:
            raise ValueError("complete packet reviews must cover all three need packets")
        roles = [item.source_role for item in self.source_role_dispositions]
        _require_unique(roles, f"complete packet roles for {self.case_id}")
        if set(roles) != {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }:
            raise ValueError("complete packet must disposition all four source roles")
        _require_unique(
            self.effective_claim_limits,
            f"complete packet claim limits for {self.case_id}",
        )
        _require_unique(self.next_evidence, f"complete packet next evidence for {self.case_id}")
        return self


class SourcePacketManifestItem(StrictStudyModel):
    """One Slice B need's exact plan, custody, assessment, and packet refs."""

    case_id: StableId
    need_id: StableId
    case_plan: SourceArtifactRef
    acquired_sources: list[SourceArtifactRef] = Field(min_length=1)
    anchor_catalog: SourceArtifactRef
    assessment: SourceArtifactRef | None = None
    packet: SourceArtifactRef | None = None
    lifecycle: Literal["acquired", "assessed", "source_ready", "source_limited"]


class UpstreamCaseSourcePacketRef(StrictStudyModel):
    """Exact accepted Slice A packet composed into Slice B without mutation."""

    case_id: StableId
    need_id: StableId
    packet: SourceArtifactRef


class RevolutionSourcePacketManifest(StrictStudyModel):
    """Resumable lineage for Plan 041 Slice B complete case-source packets."""

    schema_version: Literal["revolution-source-packet-manifest/v1"]
    lifecycle: Literal[
        "prepared", "assessing", "reviewing", "accepted", "source_limited", "blocked"
    ]
    selected_set: SourceArtifactRef
    slice_a_manifest: SourceArtifactRef
    slice_a_packets: list[UpstreamCaseSourcePacketRef] = Field(min_length=2, max_length=2)
    source_specification: SourceArtifactRef
    source_correction: SourceArtifactRef | None = None
    comparative_design: SourceArtifactRef
    needs: list[SourcePacketManifestItem] = Field(min_length=4, max_length=4)
    complete_case_packets: list[SourceArtifactRef] = Field(default_factory=list)
    packet_review: SourceArtifactRef | None = None
    model: str = Field(min_length=1)
    reasoning_effort: Literal["medium"]
    semantic_call_count_expected: Literal[5]
    semantic_call_count_completed: int = Field(ge=0, le=5)
    trace_id: str = Field(min_length=1)
    execution_trace_id: str | None = None
    resume_source_trace_id: str | None = None
    corrected_source_trace_id: str | None = None
    recovery_mode: Literal["exact_resume", "corrected_prompt_contract"] | None = None
    resume_ledger: SourceArtifactRef | None = None
    observed_run_id: str | None = None
    source_revision: str | None = None
    revision: str | None = None
    prepared_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    non_claims: list[str] = Field(min_length=1)
    failure: str | None = None

    @model_validator(mode="after")
    def _coherent_packet_manifest(self) -> RevolutionSourcePacketManifest:
        _require_unique([item.need_id for item in self.needs], "Slice B manifest need IDs")
        _require_unique(
            [item.case_id for item in self.slice_a_packets],
            "Slice A packet case IDs",
        )
        if self.lifecycle in {"accepted", "source_limited"}:
            if (
                self.packet_review is None
                or len(self.complete_case_packets) != 2
                or self.semantic_call_count_completed != 5
                or self.completed_at is None
                or self.observed_run_id is None
                or self.execution_trace_id is None
                or self.source_revision is None
                or self.revision is None
            ):
                raise ValueError(
                    "completed packet manifest requires review, both packets, and run lineage"
                )
            if (self.resume_source_trace_id is None) != (self.resume_ledger is None):
                raise ValueError(
                    "completed packet manifest must retain both resume source and ledger"
                )
        if self.resume_source_trace_id and self.corrected_source_trace_id:
            raise ValueError("source-packet recovery cannot be exact and corrected")
        if self.recovery_mode == "exact_resume" and not self.resume_source_trace_id:
            raise ValueError("exact packet recovery requires a resume source trace")
        if (
            self.recovery_mode == "corrected_prompt_contract"
            and not self.corrected_source_trace_id
        ):
            raise ValueError("corrected packet recovery requires a failed source trace")
        if self.lifecycle == "blocked" and not self.failure:
            raise ValueError("blocked packet manifest requires a failure")
        return self


RivalRelationshipType = Literal[
    "mutually_exclusive",
    "compatible",
    "complementary",
    "conjunctural",
    "sequential",
    "nested",
    "equifinal",
]
CaseTraceAppraisalStatus = Literal[
    "observed_consistent",
    "observed_inconsistent",
    "shared_trace",
    "contested",
    "unresolved",
    "not_observable_in_packet",
]
CaseTraceStageStatus = Literal["observed", "contested", "unresolved"]
CaseTraceEdgeStatus = Literal[
    "observed_sequence",
    "supported_causal_link",
    "contested_causal_link",
    "unresolved_link",
]


class CaseApplicability(StrictStudyModel):
    """Pre-evidence applicability judgment for one rival or implication."""

    case_id: StableId
    applicability: Literal["applies", "does_not_apply", "uncertain"]
    rationale: str = Field(min_length=1)


class CaseTraceRival(StrictStudyModel):
    """One frozen causal component or rival explanation."""

    rival_id: StableId
    label: str = Field(min_length=1)
    causal_claim: str = Field(min_length=1)
    scope_condition: str = Field(min_length=1)
    case_applicability: list[CaseApplicability] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def _unique_case_applicability(self) -> CaseTraceRival:
        _require_unique(
            [item.case_id for item in self.case_applicability],
            f"rival applicability for {self.rival_id}",
        )
        return self


class RivalPairRelationship(StrictStudyModel):
    """Complete typed relationship for one unordered pair of rivals."""

    relationship_id: StableId
    left_rival_id: StableId
    right_rival_id: StableId
    relationship_types: list[RivalRelationshipType] = Field(min_length=1)
    directional_order: list[StableId] | None = Field(default=None, min_length=2, max_length=2)
    rationale: str = Field(min_length=1)
    inferential_consequence: str = Field(min_length=1)

    @model_validator(mode="after")
    def _valid_relationship(self) -> RivalPairRelationship:
        if self.left_rival_id == self.right_rival_id:
            raise ValueError("rival relationship requires two distinct rivals")
        _require_unique(self.relationship_types, f"relationship types for {self.relationship_id}")
        directional = bool({"sequential", "nested"} & set(self.relationship_types))
        if directional:
            if self.directional_order is None or set(self.directional_order) != {
                self.left_rival_id,
                self.right_rival_id,
            }:
                raise ValueError("sequential or nested relationship requires exact two-rival order")
        elif self.directional_order is not None:
            raise ValueError("symmetric relationship cannot declare directional order")
        return self


class ObservableImplication(StrictStudyModel):
    """Frozen trace expectation authored before case evidence appraisal."""

    implication_id: StableId
    rival_ids: list[StableId] = Field(min_length=1)
    description: str = Field(min_length=1)
    expected_trace: str = Field(min_length=1)
    trace_production_process: str = Field(min_length=1)
    counterfactual_observation: str = Field(min_length=1)
    timing: str = Field(min_length=1)
    source_roles: list[SourceRole] = Field(min_length=1)
    diagnostic_use: Literal["shared", "contrast", "scope", "mechanism_link"]
    case_applicability: list[CaseApplicability] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def _unique_implication_refs(self) -> ObservableImplication:
        _require_unique(self.rival_ids, f"implication rivals for {self.implication_id}")
        _require_unique(self.source_roles, f"implication source roles for {self.implication_id}")
        _require_unique(
            [item.case_id for item in self.case_applicability],
            f"implication applicability for {self.implication_id}",
        )
        return self


class CaseTraceDesignProposal(StrictStudyModel):
    """Shared non-simplex design frozen before either case packet is exposed."""

    schema_version: Literal["revolution-case-trace-design/v1"]
    design_id: StableId
    selected_set_sha256: str = Field(pattern=_SHA256_PATTERN)
    slice_b_manifest_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_packet_sha256s: list[str] = Field(min_length=2, max_length=2)
    case_ids: list[StableId] = Field(min_length=2, max_length=2)
    research_mode: Literal["mechanism_focused_explaining_outcome"]
    appraisal_mode: Literal["qualitative_non_simplex"]
    research_question: str = Field(min_length=1)
    design_rationale: str = Field(min_length=1)
    rivals: list[CaseTraceRival] = Field(min_length=3, max_length=8)
    relationships: list[RivalPairRelationship] = Field(min_length=3)
    observable_implications: list[ObservableImplication] = Field(min_length=3)
    numerical_appraisal_eligibility: Literal["not_eligible_nonexclusive"]
    numerical_appraisal_rationale: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_pre_evidence_design(self) -> CaseTraceDesignProposal:
        _require_unique(self.source_packet_sha256s, "design source-packet hashes")
        _require_unique(self.case_ids, "design case IDs")
        rival_ids = [item.rival_id for item in self.rivals]
        _require_unique(rival_ids, "case-trace rivals")
        expected_cases = set(self.case_ids)
        if any({item.case_id for item in rival.case_applicability} != expected_cases for rival in self.rivals):
            raise ValueError("every rival must disposition both selected cases")
        _require_unique(
            [item.relationship_id for item in self.relationships],
            "rival relationship IDs",
        )
        actual_pairs: list[tuple[str, str]] = []
        for relationship in self.relationships:
            pair = cast(
                tuple[str, str],
                tuple(sorted((relationship.left_rival_id, relationship.right_rival_id))),
            )
            if not set(pair) <= set(rival_ids):
                raise ValueError("relationship references unknown rival")
            actual_pairs.append(pair)
        _require_unique(actual_pairs, "unordered rival relationship pairs")
        expected_pairs = {
            tuple(sorted((left, right)))
            for index, left in enumerate(rival_ids)
            for right in rival_ids[index + 1 :]
        }
        if set(actual_pairs) != expected_pairs:
            raise ValueError("rival relationships must cover every unordered pair exactly once")
        _require_unique(
            [item.implication_id for item in self.observable_implications],
            "observable implication IDs",
        )
        covered_rivals: set[str] = set()
        for implication in self.observable_implications:
            if not set(implication.rival_ids) <= set(rival_ids):
                raise ValueError("observable implication references unknown rival")
            if {item.case_id for item in implication.case_applicability} != expected_cases:
                raise ValueError("every implication must disposition both selected cases")
            covered_rivals.update(implication.rival_ids)
        if covered_rivals != set(rival_ids):
            raise ValueError("every rival requires at least one observable implication")
        _require_unique(self.non_claims, "case-trace design non-claims")
        return self


class CaseTraceDesignAudit(StrictStudyModel):
    """Independent pre-evidence audit and accepted effective design."""

    schema_version: Literal["revolution-case-trace-design-audit/v1"]
    audit_id: StableId
    proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    disposition: Literal["accepted", "accepted_with_corrections", "blocked"]
    rival_omission_audit: str = Field(min_length=1)
    rival_absorption_audit: str = Field(min_length=1)
    relationship_coverage_audit: str = Field(min_length=1)
    implication_coverage_audit: str = Field(min_length=1)
    case_applicability_audit: str = Field(min_length=1)
    effective_design: CaseTraceDesignProposal
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_design_audit(self) -> CaseTraceDesignAudit:
        if self.disposition == "accepted_with_corrections":
            if self.proposal_sha256 == "0" * 64:
                raise ValueError("corrected design audit requires proposal lineage")
        return self


class CaseTraceAnchorSelection(StrictStudyModel):
    """Model-selected exact evidence anchor; code owns all remaining lineage."""

    anchor_id: StableId
    selected_quote: str | None = Field(
        default=None,
        min_length=1,
        max_length=600,
        exclude_if=lambda value: value is None,
    )
    relevance: str = Field(min_length=1)


class CaseTraceCandidateDisposition(StrictStudyModel):
    """One model judgment for every exact anchor offered to a fresh trace."""

    anchor_id: StableId
    source_id: StableId
    disposition: Literal["admitted", "rejected", "nondiagnostic"]
    proposition: str = Field(min_length=1)
    disposition_reason: str = Field(min_length=1)
    rival_ids: list[StableId]
    implication_ids: list[StableId]

    @model_validator(mode="after")
    def _unique_candidate_links(self) -> "CaseTraceCandidateDisposition":
        _require_unique(self.rival_ids, f"candidate rivals for {self.anchor_id}")
        _require_unique(
            self.implication_ids, f"candidate implications for {self.anchor_id}"
        )
        if self.disposition == "admitted" and not self.implication_ids:
            raise ValueError("admitted candidate requires a frozen implication")
        return self


class CaseTraceCandidateRecord(StrictStudyModel):
    """Materialized candidate disposition with immutable text and source lineage."""

    anchor_id: StableId
    source_id: StableId
    work_id: StableId
    locator: str = Field(min_length=1)
    exact_text: str = Field(min_length=1)
    exact_text_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_assessment_sha256: str = Field(pattern=_SHA256_PATTERN)
    disposition: Literal["admitted", "rejected", "nondiagnostic"]
    proposition: str = Field(min_length=1)
    disposition_reason: str = Field(min_length=1)
    rival_ids: list[StableId]
    implication_ids: list[StableId]


class CaseTraceEvidenceRef(StrictStudyModel):
    """Materialized exact source and source-criticism lineage."""

    need_id: StableId
    source_id: StableId
    work_id: StableId
    anchor_id: StableId
    locator: str = Field(min_length=1)
    exact_text: str = Field(min_length=1)
    exact_text_sha256: str = Field(pattern=_SHA256_PATTERN)
    selected_quote: str | None = Field(
        default=None,
        min_length=1,
        max_length=600,
        exclude_if=lambda value: value is None,
    )
    selected_quote_sha256: str | None = Field(
        default=None,
        pattern=_SHA256_PATTERN,
        exclude_if=lambda value: value is None,
    )
    source_assessment_sha256: str = Field(pattern=_SHA256_PATTERN)
    relevance: str = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_compact_quote(self) -> "CaseTraceEvidenceRef":
        if (self.selected_quote is None) != (self.selected_quote_sha256 is None):
            raise ValueError("compact quote and hash must appear together")
        if self.selected_quote is not None:
            if self.selected_quote not in self.exact_text:
                raise ValueError("compact quote must occur inside contextual anchor")
            if hashlib.sha256(self.selected_quote.encode()).hexdigest() != self.selected_quote_sha256:
                raise ValueError("compact quote hash drift")
        return self


class CaseEvidenceAppraisalProposal(StrictStudyModel):
    """One qualitative appraisal against one frozen implication."""

    appraisal_id: StableId
    implication_id: StableId
    status: CaseTraceAppraisalStatus
    anchor_selections: list[CaseTraceAnchorSelection]
    interpretation: str = Field(min_length=1)
    rival_relative_implication: str = Field(min_length=1)
    source_limit: str = Field(min_length=1)

    @model_validator(mode="after")
    def _ground_observed_appraisal(self) -> CaseEvidenceAppraisalProposal:
        _require_unique(
            [item.anchor_id for item in self.anchor_selections],
            f"appraisal anchors for {self.appraisal_id}",
        )
        if self.status in {
            "observed_consistent",
            "observed_inconsistent",
            "shared_trace",
            "contested",
        } and not self.anchor_selections:
            raise ValueError("observed or contested appraisal requires exact anchors")
        return self


class CaseEvidenceAppraisal(StrictStudyModel):
    """Accepted appraisal with exact materialized evidence references."""

    appraisal_id: StableId
    implication_id: StableId
    status: CaseTraceAppraisalStatus
    evidence_refs: list[CaseTraceEvidenceRef]
    interpretation: str = Field(min_length=1)
    rival_relative_implication: str = Field(min_length=1)
    source_limit: str = Field(min_length=1)


class CaseTraceStageProposal(StrictStudyModel):
    """Candidate temporal stage selected within the bounded case."""

    stage_id: StableId
    sequence: int = Field(ge=1)
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)
    timing: str = Field(min_length=1)
    status: CaseTraceStageStatus
    rival_ids: list[StableId] = Field(min_length=1)
    implication_ids: list[StableId] = Field(min_length=1)
    anchor_selections: list[CaseTraceAnchorSelection]
    source_limit: str = Field(min_length=1)

    @model_validator(mode="after")
    def _ground_observed_stage(self) -> CaseTraceStageProposal:
        _require_unique(self.rival_ids, f"stage rivals for {self.stage_id}")
        _require_unique(self.implication_ids, f"stage implications for {self.stage_id}")
        _require_unique(
            [item.anchor_id for item in self.anchor_selections],
            f"stage anchors for {self.stage_id}",
        )
        if self.status == "observed" and not self.anchor_selections:
            raise ValueError("observed stage requires exact anchors")
        return self


class CaseTraceStage(StrictStudyModel):
    """Accepted temporal stage with exact evidence lineage."""

    stage_id: StableId
    sequence: int = Field(ge=1)
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)
    timing: str = Field(min_length=1)
    status: CaseTraceStageStatus
    rival_ids: list[StableId] = Field(min_length=1)
    implication_ids: list[StableId] = Field(min_length=1)
    evidence_refs: list[CaseTraceEvidenceRef]
    source_limit: str = Field(min_length=1)


class CaseTraceEdgeProposal(StrictStudyModel):
    """Candidate forward link between two proposed stages."""

    edge_id: StableId
    from_stage_id: StableId
    to_stage_id: StableId
    status: CaseTraceEdgeStatus
    description: str = Field(min_length=1)
    rival_ids: list[StableId] = Field(min_length=1)
    implication_ids: list[StableId] = Field(min_length=1)
    anchor_selections: list[CaseTraceAnchorSelection]
    missing_test: str = Field(min_length=1)

    @model_validator(mode="after")
    def _ground_supported_edge(self) -> CaseTraceEdgeProposal:
        _require_unique(self.rival_ids, f"edge rivals for {self.edge_id}")
        _require_unique(self.implication_ids, f"edge implications for {self.edge_id}")
        _require_unique(
            [item.anchor_id for item in self.anchor_selections],
            f"edge anchors for {self.edge_id}",
        )
        if self.status in {"observed_sequence", "supported_causal_link", "contested_causal_link"} and not self.anchor_selections:
            raise ValueError("observed, supported, or contested edge requires exact anchors")
        return self


class CaseTraceEdge(StrictStudyModel):
    """Accepted forward mechanism link with exact evidence lineage."""

    edge_id: StableId
    from_stage_id: StableId
    to_stage_id: StableId
    status: CaseTraceEdgeStatus
    description: str = Field(min_length=1)
    rival_ids: list[StableId] = Field(min_length=1)
    implication_ids: list[StableId] = Field(min_length=1)
    evidence_refs: list[CaseTraceEvidenceRef]
    missing_test: str = Field(min_length=1)


class CaseTraceProposal(StrictStudyModel):
    """One case-isolated qualitative trace proposed from one accepted packet."""

    schema_version: Literal["revolution-case-trace-proposal/v1"]
    proposal_id: StableId
    case_id: StableId
    accepted_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_packet_sha256: str = Field(pattern=_SHA256_PATTERN)
    research_mode: Literal["mechanism_focused_explaining_outcome"]
    appraisal_mode: Literal["qualitative_non_simplex"]
    candidate_dispositions: list[CaseTraceCandidateDisposition] = Field(
        default_factory=list, exclude_if=lambda value: not value
    )
    evidence_appraisals: list[CaseEvidenceAppraisalProposal] = Field(min_length=3)
    stages: list[CaseTraceStageProposal] = Field(min_length=2)
    edges: list[CaseTraceEdgeProposal] = Field(min_length=1)
    outcome_summary: str = Field(min_length=1)
    claim_limits: list[str] = Field(min_length=1)
    evidence_agenda: list[str] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_candidate_trace(self) -> CaseTraceProposal:
        _require_unique([item.appraisal_id for item in self.evidence_appraisals], "appraisal IDs")
        _require_unique([item.implication_id for item in self.evidence_appraisals], "appraised implication IDs")
        stage_ids = [item.stage_id for item in self.stages]
        _require_unique(stage_ids, "case-trace stage IDs")
        _require_unique([item.sequence for item in self.stages], "case-trace stage sequence")
        sequence = {item.stage_id: item.sequence for item in self.stages}
        _require_unique([item.edge_id for item in self.edges], "case-trace edge IDs")
        for edge in self.edges:
            if edge.from_stage_id not in sequence or edge.to_stage_id not in sequence:
                raise ValueError("case-trace edge references unknown stage")
            if sequence[edge.from_stage_id] >= sequence[edge.to_stage_id]:
                raise ValueError("case-trace edges must point forward in time")
        _require_unique(self.claim_limits, "case-trace claim limits")
        _require_unique(self.evidence_agenda, "case-trace evidence agenda")
        _require_unique(self.non_claims, "case-trace non-claims")
        return self


class CaseTraceItemAudit(StrictStudyModel):
    """Conservative audit decision for one candidate surface."""

    target_id: StableId
    disposition: Literal["retain", "weaken", "remove"]
    weakened_status: str | None = Field(default=None, min_length=1)
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _valid_weakened_status(self) -> CaseTraceItemAudit:
        if (self.disposition == "weaken") != (self.weakened_status is not None):
            raise ValueError("only a weaken disposition supplies weakened_status")
        return self


class CaseTraceCaseAudit(StrictStudyModel):
    """Exhaustive terminal audit of one exact candidate trace."""

    case_id: StableId
    proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    appraisal_audits: list[CaseTraceItemAudit] = Field(min_length=3)
    stage_audits: list[CaseTraceItemAudit] = Field(min_length=2)
    edge_audits: list[CaseTraceItemAudit] = Field(min_length=1)
    disposition: Literal["accepted", "accepted_with_corrections", "blocked"]
    source_regime_assessment: str = Field(min_length=1)
    case_limit_review: str = Field(min_length=1)
    rationale: str = Field(min_length=1)


class CaseTraceTerminalAudit(StrictStudyModel):
    """Independent paired audit that makes no cross-case causal inference."""

    schema_version: Literal["revolution-case-trace-terminal-audit/v1"]
    audit_id: StableId
    accepted_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_audits: list[CaseTraceCaseAudit] = Field(min_length=2, max_length=2)
    pair_disposition: Literal["accepted", "accepted_with_corrections", "blocked"]
    source_asymmetry_summary: str = Field(min_length=1)
    comparison_limits: list[str] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_terminal_cases(self) -> CaseTraceTerminalAudit:
        _require_unique([item.case_id for item in self.case_audits], "terminal-audit cases")
        _require_unique(self.comparison_limits, "terminal-audit comparison limits")
        _require_unique(self.non_claims, "terminal-audit non-claims")
        return self


class CaseTrace(StrictStudyModel):
    """Immutable accepted or honestly source-limited within-case trace."""

    schema_version: Literal["revolution-case-trace/v1"]
    case_id: StableId
    accepted_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_packet_sha256: str = Field(pattern=_SHA256_PATTERN)
    candidate_proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    terminal_audit_sha256: str = Field(pattern=_SHA256_PATTERN)
    research_mode: Literal["mechanism_focused_explaining_outcome"]
    appraisal_mode: Literal["qualitative_non_simplex"]
    candidate_universe: list[CaseTraceCandidateRecord] = Field(
        default_factory=list, exclude_if=lambda value: not value
    )
    evidence_appraisals: list[CaseEvidenceAppraisal] = Field(min_length=3)
    stages: list[CaseTraceStage] = Field(min_length=2)
    edges: list[CaseTraceEdge] = Field(min_length=1)
    outcome_summary: str = Field(min_length=1)
    source_regime_assessment: str = Field(min_length=1)
    claim_limits: list[str] = Field(min_length=1)
    evidence_agenda: list[str] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)
    lifecycle: Literal["accepted", "source_limited"]


class CaseTraceManifestItem(StrictStudyModel):
    """Exact artifact lineage for one selected case."""

    case_id: StableId
    source_packet: SourceArtifactRef
    proposal: SourceArtifactRef | None = None
    case_trace: SourceArtifactRef | None = None
    lifecycle: Literal["prepared", "proposed", "accepted", "source_limited", "blocked"]


class RevolutionCaseTraceManifest(StrictStudyModel):
    """Resumable five-call lineage for Plan 041 Slice C."""

    schema_version: Literal["revolution-case-trace-manifest/v1"]
    lifecycle: Literal[
        "prepared", "designing", "tracing", "auditing", "accepted", "source_limited", "blocked"
    ]
    selected_set: SourceArtifactRef
    slice_b_manifest: SourceArtifactRef
    source_design: SourceArtifactRef
    design_proposal: SourceArtifactRef | None = None
    design_audit: SourceArtifactRef | None = None
    accepted_design: SourceArtifactRef | None = None
    cases: list[CaseTraceManifestItem] = Field(min_length=2, max_length=2)
    terminal_audit: SourceArtifactRef | None = None
    model: str = Field(min_length=1)
    reasoning_effort: Literal["medium"]
    semantic_call_count_expected: Literal[5]
    semantic_call_count_completed: int = Field(ge=0, le=5)
    trace_id: str = Field(min_length=1)
    execution_trace_id: str | None = None
    resume_source_trace_id: str | None = None
    corrected_source_trace_id: str | None = None
    recovery_mode: Literal["exact_resume", "corrected_missing_boundary"] | None = None
    resume_ledger: SourceArtifactRef | None = None
    observed_run_id: str | None = None
    source_revision: str | None = None
    revision: str | None = None
    prepared_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    non_claims: list[str] = Field(min_length=1)
    failure: str | None = None

    @model_validator(mode="after")
    def _coherent_case_trace_manifest(self) -> RevolutionCaseTraceManifest:
        _require_unique([item.case_id for item in self.cases], "case-trace manifest cases")
        if self.lifecycle in {"accepted", "source_limited"}:
            if (
                self.design_proposal is None
                or self.design_audit is None
                or self.accepted_design is None
                or self.terminal_audit is None
                or any(item.case_trace is None for item in self.cases)
                or self.semantic_call_count_completed != 5
                or self.completed_at is None
                or self.observed_run_id is None
                or self.execution_trace_id is None
                or self.source_revision is None
                or self.revision is None
            ):
                raise ValueError("completed CaseTrace manifest requires full five-call lineage")
        if self.lifecycle == "blocked" and not self.failure:
            raise ValueError("blocked CaseTrace manifest requires a failure")
        if self.resume_source_trace_id and self.corrected_source_trace_id:
            raise ValueError("CaseTrace recovery cannot be exact and corrected")
        if self.recovery_mode == "exact_resume" and not self.resume_source_trace_id:
            raise ValueError("exact recovery requires a resume source trace")
        if self.recovery_mode == "corrected_missing_boundary" and not self.corrected_source_trace_id:
            raise ValueError("corrected recovery requires a failed source trace")
        return self


ComparabilityDisposition = Literal[
    "equivalent", "partially_comparable", "not_comparable"
]
ComparativeClaimConfidence = Literal["bounded_supported", "tentative", "unresolved"]
ComparativeSurfaceKind = Literal["appraisal", "stage", "edge"]


class ComparativeConstruct(StrictStudyModel):
    """One construct selected by the adopted comparison design."""

    construct_id: StableId
    comparison_question: str = Field(min_length=1)
    required_case_ids: list[StableId] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def _two_unique_cases(self) -> ComparativeConstruct:
        _require_unique(self.required_case_ids, f"construct cases for {self.construct_id}")
        return self


class ComparativeStudyDesign(StrictStudyModel):
    """Code-bound two-case design consumed by one comparative proposal."""

    schema_version: Literal["revolution-comparative-study-design/v1"]
    design_id: StableId
    selected_set_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_packet_manifest_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_trace_manifest_sha256: str = Field(pattern=_SHA256_PATTERN)
    accepted_case_trace_sha256s: dict[StableId, str]
    case_ids: list[StableId] = Field(min_length=2, max_length=2)
    comparison_question: str = Field(min_length=1)
    constructs: list[ComparativeConstruct] = Field(min_length=3)
    permitted_claim_kinds: list[
        Literal[
            "descriptive_contrast",
            "configuration_implication",
            "sequence_implication",
            "evidence_limitation",
        ]
    ] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_comparison_design(self) -> ComparativeStudyDesign:
        _require_unique(self.case_ids, "comparative design cases")
        if set(self.accepted_case_trace_sha256s) != set(self.case_ids):
            raise ValueError("comparative design trace hashes must cover both cases")
        if any(not re.fullmatch(_SHA256_PATTERN, value) for value in self.accepted_case_trace_sha256s.values()):
            raise ValueError("comparative design trace hashes must be SHA-256")
        _require_unique([item.construct_id for item in self.constructs], "comparative constructs")
        if any(set(item.required_case_ids) != set(self.case_ids) for item in self.constructs):
            raise ValueError("every comparative construct must cover both cases")
        _require_unique(self.permitted_claim_kinds, "permitted comparative claim kinds")
        _require_unique(self.non_claims, "comparative design non-claims")
        return self


class CaseTraceSurfaceRef(StrictStudyModel):
    """Step-down reference from a comparative object into one accepted trace."""

    case_id: StableId
    surface_kind: ComparativeSurfaceKind
    surface_id: StableId
    evidence_anchor_ids: list[StableId] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_anchors(self) -> CaseTraceSurfaceRef:
        _require_unique(self.evidence_anchor_ids, f"surface anchors for {self.surface_id}")
        return self


class CaseLocalConstructView(StrictStudyModel):
    """A case-local meaning that must survive cross-case harmonization."""

    case_id: StableId
    local_definition: str = Field(min_length=1)
    temporal_boundary: str = Field(min_length=1)
    source_opportunity: str = Field(min_length=1)
    surface_refs: list[CaseTraceSurfaceRef] = Field(min_length=1)


class ConstructHarmonization(StrictStudyModel):
    """Explicit equivalence judgment for one selected construct."""

    harmonization_id: StableId
    construct_id: StableId
    case_views: list[CaseLocalConstructView] = Field(min_length=2, max_length=2)
    disposition: ComparabilityDisposition
    rationale: str = Field(min_length=1)
    retained_differences: list[str] = Field(min_length=1)
    allowed_comparative_use: str = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_case_views(self) -> ConstructHarmonization:
        _require_unique([item.case_id for item in self.case_views], f"case views for {self.construct_id}")
        _require_unique(self.retained_differences, f"retained differences for {self.construct_id}")
        return self


class ComparativeObservation(StrictStudyModel):
    """One exact two-case descriptive, configuration, or sequence observation."""

    observation_id: StableId
    construct_ids: list[StableId] = Field(min_length=1)
    observation_kind: Literal["similarity", "difference", "configuration", "sequence", "source_asymmetry"]
    case_trace_refs: list[CaseTraceSurfaceRef] = Field(min_length=2)
    observation: str = Field(min_length=1)
    rival_implication: str = Field(min_length=1)
    source_limit: str = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_observation_refs(self) -> ComparativeObservation:
        _require_unique(self.construct_ids, f"constructs for {self.observation_id}")
        _require_unique(
            [(item.case_id, item.surface_kind, item.surface_id) for item in self.case_trace_refs],
            f"trace refs for {self.observation_id}",
        )
        return self


class ConfigurationComparison(StrictStudyModel):
    """Bounded comparison of causal components and their ordering."""

    comparison_id: StableId
    observation_ids: list[StableId] = Field(min_length=1)
    similarities: list[str] = Field(min_length=1)
    differences: list[str] = Field(min_length=1)
    sequence_comparison: str = Field(min_length=1)
    component_relationship_comparison: str = Field(min_length=1)
    alternative_interpretations: list[str] = Field(min_length=1)
    causal_language_limit: str = Field(min_length=1)


class ComparativeClaim(StrictStudyModel):
    """One source-regime-qualified claim rendered from the typed comparison."""

    claim_id: StableId
    claim_kind: Literal[
        "descriptive_contrast",
        "configuration_implication",
        "sequence_implication",
        "evidence_limitation",
    ]
    claim: str = Field(min_length=1)
    observation_ids: list[StableId] = Field(min_length=1)
    confidence: ComparativeClaimConfidence
    scope: str = Field(min_length=1)
    limiting_conditions: list[str] = Field(min_length=1)


class ComparativeEvidenceTarget(StrictStudyModel):
    """One unresolved trace whose acquisition could change a named decision."""

    target_id: StableId
    case_id: StableId
    target_kind: Literal["implication", "edge"]
    target_trace_id: StableId
    requested_source_role: SourceRole
    evidence_needed: str = Field(min_length=1)
    expected_inferential_value: str = Field(min_length=1)
    decision_it_could_change: str = Field(min_length=1)
    availability_nonclaim: str = Field(min_length=1)


class ComparativeStudyProposal(StrictStudyModel):
    """Integrated semantic proposal from the two immutable case traces."""

    schema_version: Literal["revolution-comparative-study-proposal/v1"]
    proposal_id: StableId
    design_sha256: str = Field(pattern=_SHA256_PATTERN)
    harmonizations: list[ConstructHarmonization] = Field(min_length=3)
    observations: list[ComparativeObservation] = Field(min_length=1)
    configuration_comparison: ConfigurationComparison
    claims: list[ComparativeClaim] = Field(min_length=1)
    source_asymmetry_summary: str = Field(min_length=1)
    comparative_summary: str = Field(min_length=1)
    evidence_target: ComparativeEvidenceTarget
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_comparative_surfaces(self) -> ComparativeStudyProposal:
        _require_unique([item.harmonization_id for item in self.harmonizations], "harmonization IDs")
        _require_unique([item.construct_id for item in self.harmonizations], "harmonized constructs")
        observation_ids = [item.observation_id for item in self.observations]
        _require_unique(observation_ids, "comparative observation IDs")
        _require_unique([item.claim_id for item in self.claims], "comparative claim IDs")
        if not set(self.configuration_comparison.observation_ids) <= set(observation_ids):
            raise ValueError("configuration comparison references unknown observation")
        if any(not set(item.observation_ids) <= set(observation_ids) for item in self.claims):
            raise ValueError("comparative claim references unknown observation")
        _require_unique(self.non_claims, "comparative proposal non-claims")
        return self


class HarmonizationAuditItem(StrictStudyModel):
    """Conservative audit decision for one construct harmonization."""

    target_id: StableId
    disposition: Literal["retain", "weaken"]
    weakened_disposition: ComparabilityDisposition | None = None
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_harmonization_audit(self) -> HarmonizationAuditItem:
        if (self.disposition == "weaken") != (self.weakened_disposition is not None):
            raise ValueError("only weakened harmonization supplies a disposition")
        return self


class ObservationAuditItem(StrictStudyModel):
    """Conservative retain/remove decision for one comparative observation."""

    target_id: StableId
    disposition: Literal["retain", "remove"]
    rationale: str = Field(min_length=1)


class ComparativeClaimAuditItem(StrictStudyModel):
    """Conservative audit decision for one comparative claim."""

    target_id: StableId
    disposition: Literal["retain", "weaken", "remove"]
    weakened_confidence: ComparativeClaimConfidence | None = None
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_claim_audit(self) -> ComparativeClaimAuditItem:
        if (self.disposition == "weaken") != (self.weakened_confidence is not None):
            raise ValueError("only weakened claim supplies confidence")
        return self


class ComparativeStudyAudit(StrictStudyModel):
    """Independent exhaustive false-equivalence and overclaim audit."""

    schema_version: Literal["revolution-comparative-study-audit/v1"]
    audit_id: StableId
    proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    harmonization_audits: list[HarmonizationAuditItem] = Field(min_length=3)
    observation_audits: list[ObservationAuditItem] = Field(min_length=1)
    claim_audits: list[ComparativeClaimAuditItem] = Field(min_length=1)
    configuration_audit: str = Field(min_length=1)
    source_asymmetry_audit: str = Field(min_length=1)
    evidence_target_audit: str = Field(min_length=1)
    disposition: Literal["accepted", "accepted_with_corrections", "blocked"]
    rationale: str = Field(min_length=1)


class ComparativeStudy(StrictStudyModel):
    """Immutable audited result of the bounded two-case comparison."""

    schema_version: Literal["revolution-comparative-study/v1"]
    design: ComparativeStudyDesign
    proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    terminal_audit_sha256: str = Field(pattern=_SHA256_PATTERN)
    harmonizations: list[ConstructHarmonization] = Field(min_length=3)
    observations: list[ComparativeObservation] = Field(min_length=1)
    configuration_comparison: ConfigurationComparison
    claims: list[ComparativeClaim]
    source_asymmetry_summary: str = Field(min_length=1)
    comparative_summary: str = Field(min_length=1)
    evidence_target: ComparativeEvidenceTarget
    non_claims: list[str] = Field(min_length=1)
    lifecycle: Literal["accepted", "source_limited"]


class RevolutionComparativeStudyManifest(StrictStudyModel):
    """Resumable two-call lineage for Plan 042."""

    schema_version: Literal["revolution-comparative-study-manifest/v1"]
    lifecycle: Literal["prepared", "proposing", "auditing", "accepted", "source_limited", "blocked"]
    case_trace_manifest: SourceArtifactRef
    design: SourceArtifactRef
    proposal: SourceArtifactRef | None = None
    terminal_audit: SourceArtifactRef | None = None
    comparative_study: SourceArtifactRef | None = None
    model: str = Field(min_length=1)
    reasoning_effort: Literal["medium"]
    semantic_call_count_expected: Literal[2]
    semantic_call_count_completed: int = Field(ge=0, le=2)
    trace_id: str = Field(min_length=1)
    execution_trace_id: str | None = None
    resume_source_trace_id: str | None = None
    resume_ledger: SourceArtifactRef | None = None
    observed_run_id: str | None = None
    source_revision: str | None = None
    revision: str | None = None
    prepared_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    non_claims: list[str] = Field(min_length=1)
    failure: str | None = None

    @model_validator(mode="after")
    def _coherent_comparative_manifest(self) -> RevolutionComparativeStudyManifest:
        if self.lifecycle in {"accepted", "source_limited"} and (
            self.proposal is None
            or self.terminal_audit is None
            or self.comparative_study is None
            or self.semantic_call_count_completed != 2
            or self.observed_run_id is None
            or self.execution_trace_id is None
            or self.source_revision is None
            or self.revision is None
            or self.completed_at is None
        ):
            raise ValueError("completed comparative manifest requires full two-call lineage")
        if self.lifecycle == "blocked" and not self.failure:
            raise ValueError("blocked comparative manifest requires a failure")
        return self


class RevolutionCorpusManifest(StrictStudyModel):
    """Complete corpus custody and semantic-review inventory."""

    schema_version: Literal["revolution-corpus-manifest/v1"]
    study_id: StableId = Field(pattern=_ID_PATTERN)
    selection_design_id: StableId = Field(pattern=_ID_PATTERN)
    study_design_sha256: str = Field(pattern=_SHA256_PATTERN)
    built_at: AwareDatetime
    build_revision: str = Field(min_length=1)
    data_root: str = Field(min_length=1)
    lifecycle: Literal[
        "acquired",
        "classified",
        "reviewed",
        "selected",
        "blocked",
    ]
    candidates: list[CandidateRecord] = Field(min_length=1)
    cases: list[CaseDefinition]
    sources: list[CorpusSource]
    surface_receipts: list[DiscoverySurfaceReceipt] = Field(default_factory=list)
    legacy_inputs: list[LegacyInputRecord] = Field(default_factory=list)
    outcome_reviews: list[CaseOutcomeReview]
    selected_case_ids: list[StableId] = Field(default_factory=list)
    selected_set_sha256: str | None = Field(default=None, pattern=_SHA256_PATTERN)
    omissions: list[str] = Field(default_factory=list)
    source_bytes: int = Field(default=0, ge=0)
    semantic_call_count: int = Field(default=0, ge=0)
    aggregate_sha256: str = Field(pattern=_SHA256_PATTERN)
    validation_status: Literal["valid", "blocked"]

    @model_validator(mode="after")
    def _valid_references(self) -> RevolutionCorpusManifest:
        candidate_ids = [candidate.candidate_id for candidate in self.candidates]
        case_ids = [case.case_id for case in self.cases]
        source_ids = [source.source_id for source in self.sources]
        surface_ids = [receipt.surface_id for receipt in self.surface_receipts]
        legacy_paths = [record.path for record in self.legacy_inputs]
        review_case_ids = [review.case_id for review in self.outcome_reviews]
        _require_unique(candidate_ids, "candidate IDs")
        _require_unique(case_ids, "case IDs")
        _require_unique(source_ids, "source IDs")
        _require_unique(surface_ids, "surface receipt IDs")
        _require_unique(legacy_paths, "legacy input paths")
        _require_unique(review_case_ids, "outcome review case IDs")
        _require_unique(self.selected_case_ids, "selected case IDs")
        known_cases = set(case_ids)
        known_sources = set(source_ids)
        for candidate in self.candidates:
            _require_subset(
                candidate.case_ids,
                known_cases,
                f"candidate {candidate.candidate_id} cases",
            )
            _require_subset(
                candidate.source_ids,
                known_sources,
                f"candidate {candidate.candidate_id} sources",
            )
        receipt_candidate_ids: list[str] = []
        for receipt in self.surface_receipts:
            if receipt.source_id not in known_sources:
                raise ValueError(
                    f"surface {receipt.surface_id} references unknown source: "
                    f"{receipt.source_id}"
                )
            receipt_candidate_ids.extend(receipt.candidate_ids)
        if self.surface_receipts:
            _require_unique(receipt_candidate_ids, "surface receipt candidate IDs")
            if set(receipt_candidate_ids) != set(candidate_ids):
                raise ValueError(
                    "surface receipts must account for every manifest candidate exactly"
                )
            unknown_surfaces = sorted(
                {candidate.discovery_surface_id for candidate in self.candidates}
                - set(surface_ids)
            )
            if unknown_surfaces:
                raise ValueError(
                    f"candidates reference unknown discovery surfaces: {unknown_surfaces}"
                )
        for legacy in self.legacy_inputs:
            _require_subset(
                legacy.matched_source_ids,
                known_sources,
                f"legacy input {legacy.path} sources",
            )
        for case in self.cases:
            _require_subset(
                case.source_ids, known_sources, f"case {case.case_id} sources"
            )
            _require_subset(
                case.overlaps_case_ids,
                known_cases,
                f"case {case.case_id} overlaps",
            )
            for source_id in case.source_ids:
                source = next(
                    item for item in self.sources if item.source_id == source_id
                )
                if case.case_id not in source.case_ids:
                    raise ValueError(
                        f"case {case.case_id} and source {source_id} must reference each other"
                    )
        for source in self.sources:
            _require_subset(
                source.case_ids,
                known_cases,
                f"source {source.source_id} cases",
            )
            for case_id in source.case_ids:
                case = next(item for item in self.cases if item.case_id == case_id)
                if source.source_id not in case.source_ids:
                    raise ValueError(
                        f"source {source.source_id} and case {case_id} must reference each other"
                    )
        for review in self.outcome_reviews:
            if review.case_id not in known_cases:
                raise ValueError(
                    f"outcome review references unknown case: {review.case_id}"
                )
            reviewed_case = next(
                item for item in self.cases if item.case_id == review.case_id
            )
            for anchor in review.anchors:
                if anchor.source_id not in known_sources:
                    raise ValueError(
                        f"outcome review for {review.case_id} references unknown source: "
                        f"{anchor.source_id}"
                    )
                if anchor.source_id not in reviewed_case.source_ids:
                    raise ValueError(
                        f"outcome review for {review.case_id} uses source "
                        f"{anchor.source_id} not assigned to that case"
                    )
            effective_outcome = review.corrected_outcome or review.proposed_outcome
            effective_roles = (
                review.corrected_selection_roles or review.proposed_selection_roles
            )
            if review.disposition in {"accepted", "accepted_with_corrections"}:
                if reviewed_case.provisional_outcome != effective_outcome:
                    raise ValueError(
                        f"case {review.case_id} outcome differs from its accepted review"
                    )
                if set(reviewed_case.selection_roles) != set(effective_roles):
                    raise ValueError(
                        f"case {review.case_id} roles differ from its accepted review"
                    )
        if self.lifecycle in {"classified", "reviewed", "selected"}:
            missing_reviews = sorted(known_cases - set(review_case_ids))
            if missing_reviews:
                raise ValueError(
                    f"{self.lifecycle} manifest lacks outcome reviews for cases: "
                    f"{missing_reviews}"
                )
        if self.lifecycle == "acquired":
            if not self.surface_receipts:
                raise ValueError(
                    "acquired manifest requires discovery surface receipts"
                )
            if self.cases or self.outcome_reviews:
                raise ValueError(
                    "acquired manifest cannot contain semantic cases or outcome reviews"
                )
            if self.semantic_call_count != 0:
                raise ValueError("acquired manifest must record zero semantic calls")
        expected_source_bytes = sum(source.content_bytes for source in self.sources)
        if self.source_bytes != expected_source_bytes:
            raise ValueError(
                "manifest source_bytes does not equal acquired source content: "
                f"{self.source_bytes} != {expected_source_bytes}"
            )
        if self.lifecycle in {"reviewed", "selected"}:
            unresolved_reviews = sorted(
                review.case_id
                for review in self.outcome_reviews
                if review.disposition not in {"accepted", "accepted_with_corrections"}
            )
            if unresolved_reviews:
                raise ValueError(
                    f"{self.lifecycle} manifest has unresolved reviews for cases: "
                    f"{unresolved_reviews}"
                )
        _require_subset(self.selected_case_ids, known_cases, "selected cases")
        if self.lifecycle == "selected":
            if self.selected_set_sha256 is None:
                raise ValueError("selected manifest requires selected_set_sha256")
            validate_selected_case_variation(self.cases, self.selected_case_ids)
            unassigned_roles = sorted(
                case_id
                for case_id in self.selected_case_ids
                if not next(
                    case for case in self.cases if case.case_id == case_id
                ).selection_roles
            )
            if unassigned_roles:
                raise ValueError(
                    "selected cases require justified selection roles: "
                    f"{unassigned_roles}"
                )
        elif self.selected_case_ids or self.selected_set_sha256 is not None:
            raise ValueError(
                "selected cases and digest are allowed only in selected lifecycle"
            )
        if self.validation_status == "valid" and self.lifecycle == "blocked":
            raise ValueError("blocked manifest cannot have valid validation_status")
        return self


def validate_selected_case_variation(
    cases: list[CaseDefinition], selected_case_ids: list[str]
) -> None:
    """Require observed transformation/non-transformation variation.

    This is a design validity check, not a case-count quota. Indeterminate cases
    may remain in the corpus but cannot supply either side of the comparison.
    """

    _require_unique(selected_case_ids, "selected case IDs")
    _require_unique([case.case_id for case in cases], "case IDs")
    by_id = {case.case_id: case for case in cases}
    _require_subset(selected_case_ids, set(by_id), "selected cases")
    statuses = {by_id[case_id].provisional_outcome for case_id in selected_case_ids}
    required: set[OutcomeStatus] = {
        "revolutionary_transformation",
        "non_transformation",
    }
    missing = sorted(required - statuses)
    if missing:
        raise StudyContractError(
            "selected cases lack required outcome variation; missing statuses: "
            f"{missing}"
        )


def load_study_design(path: str | Path) -> RevolutionStudyDesign:
    """Load and strictly validate a frozen study-design JSON artifact."""

    design_path = Path(path)
    try:
        payload = json.loads(design_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StudyContractError(
            f"cannot load study design {design_path}: {exc}"
        ) from exc
    return RevolutionStudyDesign.model_validate(payload)


def _require_unique(values: Sequence[object], label: str) -> None:
    duplicates = sorted(
        {value for value in values if values.count(value) > 1}  # type: ignore[type-var]
    )  # all real callers pass comparable str/tuple[str, str] values
    if duplicates:
        raise ValueError(f"duplicate {label}: {duplicates}")


def _require_subset(values: Sequence[str], allowed: set[str], label: str) -> None:
    unknown = sorted(set(values) - allowed)
    if unknown:
        raise ValueError(f"{label} reference unknown IDs: {unknown}")
