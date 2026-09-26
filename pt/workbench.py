"""Local process-tracing workbench server.

The workbench is a deliberately small HTTP surface over the existing pipeline
artifacts. It gives humans a button-driven loop while keeping every action
available through JSON endpoints for agents and tests.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import threading
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from pt.acquisition_session import (
    AcquisitionSessionStore,
    CandidateCarryForwardRequest,
    CandidateReviewRequest,
)
from pt.corpus_intake import (
    CorpusArtifacts,
    CorpusIntakeRequest,
    load_corpus_artifacts,
    persist_corpus,
)
from pt.llm import DEFAULT_MODEL
from pt.challenge_variation_view import load_challenge_variation_view
from pt.evidence_anchor_view import load_evidence_anchor_view
from pt.p5_acquisition_view import load_p5_acquisition_view
from pt.revolution_corpus import load_corpus_manifest
from pt.revolution_source_development import sha256_json
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_full_case_projection import (
    TerminalProjectionSet,
    load_terminal_projection_registry,
)
from pt.revolution_terminal_comparative_study import (
    TerminalComparativeAudit,
    TerminalComparativeManifest,
    TerminalComparativeProposal,
    TerminalComparativeStudy,
    TerminalComparisonDesign,
    materialize_terminal_study,
    validate_terminal_audit,
    validate_terminal_proposal,
)
from pt.revolution_full_case import FullCaseStudy
from pt.revolution_full_case_review import (
    FullCaseReviewSourceAnchor,
    build_full_case_review_view,
)
from pt.revolution_comparative_study import (
    materialize_comparative_study,
    validate_audit as validate_comparative_audit,
    validate_proposal as validate_comparative_proposal,
)
from pt.revolution_selection import load_case_inventory, selection_catalog_sha256
from pt.schemas_study import (
    AcquiredSource,
    CaseTrace,
    CaseTraceDesignProposal,
    CaseTraceProposal,
    CaseTraceTerminalAudit,
    CaseDefinition,
    CaseSourcePacket,
    CaseSourcePlan,
    CompleteCaseSourcePacket,
    CompletedSourceRoleDisposition,
    ComparativeExpectation,
    ComparativeStudy,
    ComparativeStudyAudit,
    ComparativeStudyDesign,
    ComparativeStudyProposal,
    ComparativeSelectedSet,
    ComparativeSourceDesign,
    CorpusSource,
    EffectiveSourceAssessment,
    RelevantSourceSpan,
    RevolutionCorpusManifest,
    RevolutionCaseSourceManifest,
    RevolutionCaseTraceManifest,
    RevolutionComparativeStudyManifest,
    RevolutionSourcePacketManifest,
    RevolutionStudyDesign,
    SelectedCaseAssignment,
    SelectedCasePairAssessment,
    SourceArtifactRef,
    SourceJudgment,
    SourceNeedReview,
    SourcePacketCompletenessReview,
    StudyQuestion,
    load_study_design,
)
from pt.source_acquisition import (
    available_retrieval_providers,
    build_acquisition_plan,
    load_packet_for_result,
    load_process_result,
    retrieve_for_plan,
)
from pt.source_design import build_source_design_state
from pt.schemas import InferenceDesign
from pt.trace_host import (
    TraceHostStore,
    TraceRun,
    TraceRunRequest,
    build_stage_guides,
)
from pt.view_renderer import build_view_payload

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = (
    Path(
        os.environ.get(
            "PT_DATA_ROOT",
            str(Path.home() / "projects" / "data" / "process_tracing"),
        )
    )
    .expanduser()
    .resolve()
)
DEMO_ROOT = DATA_ROOT / "plan020-openrouter-luna-native-repair-20260731ao"
DEFAULT_RESULT = str(DEMO_ROOT / "result.json")
DEFAULT_REPORT = str(DEMO_ROOT / "report_plan027_slice_b.html")
BRUMAIRE_EXPORT = DEMO_ROOT / "pt_export_v2_plan027_slice_b.json"
FRENCH_REVOLUTION_CASE_ID = "case_829e1f5a806ecf64cd5d"
RUSSIAN_DEMO_ROOT = (
    DATA_ROOT
    / "generalization"
    / "russian_luna_medium_20260805"
    / "workbench"
    / "runs"
    / "run_20260805_040721_e035"
)
DEFAULT_SOURCE_PACKET = "docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json"
DEFAULT_OUTPUT = str(DATA_ROOT / "workbench" / "source_acquisition" / "latest.json")
UPLOAD_ROOT = DATA_ROOT / "workbench" / "uploads"
RUN_ROOT = DATA_ROOT / "workbench" / "runs"
ACQUISITION_ROOT = DATA_ROOT / "workbench" / "acquisition_sessions"
SOURCE_ACQUISITION_ROOT = DATA_ROOT / "workbench" / "source_acquisition"
RESEARCHER_FEEDBACK_ROOT = DATA_ROOT / "workbench" / "researcher_feedback"
RETRIEVAL_CACHE_ROOT = DATA_ROOT / "workbench" / "open_web_cache"
HOSTED_DEFAULT_MODEL = os.getenv("PT_HOSTED_DEFAULT_MODEL", DEFAULT_MODEL).strip()
if not HOSTED_DEFAULT_MODEL:
    raise ValueError("PT_HOSTED_DEFAULT_MODEL must be non-empty when configured")
REVOLUTION_STUDY_DESIGN = (
    REPO_ROOT / "input_text" / "revolution_study" / "study_design_v1.json"
)
REVOLUTION_CORPUS_MANIFEST = (
    REPO_ROOT / "input_text" / "revolution_study" / "corpus_v1_manifest.json"
)
REVOLUTION_STUDY_ROOT = DATA_ROOT / "revolution_study" / "v1"
REVOLUTION_CASE_INVENTORY = (
    REVOLUTION_STUDY_ROOT
    / "reconciliation"
    / "plan038_identity_v1"
    / "case_inventory.json"
)
REVOLUTION_SELECTED_SET = (
    REVOLUTION_STUDY_ROOT / "selection" / "plan038_slice_d_v4" / "selected_set.json"
)
REVOLUTION_SELECTION_CATALOG = (
    REVOLUTION_STUDY_ROOT
    / "selection"
    / "plan038_slice_d_v4"
    / "selection_catalog.json"
)
REVOLUTION_SOURCE_CANARY_ROOT = (
    REVOLUTION_STUDY_ROOT
    / "source_development"
    / "plan041_slice_a_v1"
)
REVOLUTION_SOURCE_DEVELOPMENT_ROOT = (
    REVOLUTION_STUDY_ROOT
    / "source_development"
    / "plan041_slice_b_v1"
)
REVOLUTION_CASE_TRACE_ROOT = (
    REVOLUTION_STUDY_ROOT / "case_traces" / "plan041_slice_c_v1"
)
REVOLUTION_COMPARATIVE_STUDY_ROOT = (
    REVOLUTION_STUDY_ROOT / "comparative_studies" / "plan042_v1"
)
REVOLUTION_NCASE_STUDY = (
    REVOLUTION_STUDY_ROOT / "ncase_studies" / "plan044_adoption_v8" / "study.json"
)
EXPECTED_REVOLUTION_SELECTED_SET_SHA256 = (
    "7ce411a4cb647d26308c56a3c096f535df52c018e1bdcd97420fada90bcccd10"
)
EXPECTED_REVOLUTION_CASE_TRACE_MANIFEST_SHA256 = (
    "9751e12c471b252141fd49150b6d3f5641e10d75c5d6941f31c0a1879310d174"
)
EXPECTED_REVOLUTION_CASE_TRACE_SHA256S = {
    "case_10ab0a304e6c740a3a19": (
        "fdc35f5b28c854b7ad72bb4c54fe78f2ce379460b51490a27892be30564127db"
    ),
    "case_0dd48cb9920ee1627483": (
        "09df4e3c9fb30deb8d5b815125e4259de34f41845f99b544c07d1f258a161239"
    ),
}
EXPECTED_REVOLUTION_COMPARATIVE_MANIFEST_SHA256 = (
    "89b273ad3ea8a02bd3db2206bf91444fd304cbf16388253fd07e6da7028ca6bb"
)
EXPECTED_REVOLUTION_NCASE_STUDY_SHA256 = (
    "31dedc1a82477db4f03d938ed1862ec042f67e92d4f9f88d9e1415e59b6f5144"
)
REVOLUTION_NCASE_COMPARATIVE_ROOT = (
    REVOLUTION_STUDY_ROOT
    / "comparative_studies"
    / "plan044_terminal_projection_v3"
)
REVOLUTION_TERMINAL_PROJECTION_REGISTRY = (
    REPO_ROOT
    / "input_text"
    / "revolution_study"
    / "plan044_terminal_projection_inputs_v1.json"
)
REVOLUTION_FULL_CASE_CATALOG = (
    REPO_ROOT / "input_text" / "revolution_study" / "full_case_study_catalog_v1.json"
)
EXPECTED_REVOLUTION_NCASE_COMPARATIVE_MANIFEST_SHA256 = (
    "79a8972d403e0fdf5718543f4edc3fbe3e714fa620316968091d7dcdbc0cbba0"
)
EXPECTED_REVOLUTION_NCASE_COMPARATIVE_STUDY_SHA256 = (
    "c664993e959cb4a510c4f93368449f2e143dba8d15460d2c51e70260198d5b95"
)
MAX_UPLOAD_CHARACTERS = 5_000_000
ALLOWED_UPLOAD_SUFFIXES = {".txt", ".md", ".text"}
HOSTED_MAX_RUN_BUDGET = float(os.environ.get("PT_HOSTED_MAX_RUN_BUDGET", "1.00"))


def _utcnow() -> str:
    """Return one stable UTC timestamp for persisted workbench records."""

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class DocumentUploadRequest(BaseModel):
    """Typed browser-to-workbench document upload."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=MAX_UPLOAD_CHARACTERS)

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        """Accept a plain text filename without path components."""

        if Path(value).name != value or value in {".", ".."}:
            raise ValueError("filename must not contain path components")
        suffix = Path(value).suffix.lower()
        if suffix not in ALLOWED_UPLOAD_SUFFIXES:
            allowed = ", ".join(sorted(ALLOWED_UPLOAD_SUFFIXES))
            raise ValueError(f"document must use one of: {allowed}")
        return value

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        """Reject binary or whitespace-only content."""

        if "\x00" in value:
            raise ValueError("document contains binary null bytes")
        if not value.strip():
            raise ValueError("document must contain non-whitespace text")
        return value


class DocumentUploadResponse(BaseModel):
    """Persisted upload metadata returned to browser and agent clients."""

    model_config = ConfigDict(extra="forbid")

    path: str
    filename: str
    characters: int
    sha256: str


class CorpusRunRequest(BaseModel):
    """Path-free professor request that binds a persisted corpus to a run."""

    model_config = ConfigDict(extra="forbid")

    corpus_id: str = Field(min_length=1, max_length=80)
    analysis_id: str | None = Field(default=None, min_length=1, max_length=120)
    analysis_title: str = Field(min_length=1, max_length=200)
    model: str | None = None
    prediction_audit_model: str | None = None
    prediction_audit_attempts: int = Field(default=0, ge=0)
    mechanism_audit_model: str | None = None
    mechanism_audit_attempts: int = Field(default=1, ge=0)
    terminal_repair_attempts: int = Field(default=1, ge=0, le=3)
    partition_repair_model: str | None = None
    partition_repair_attempts: int = Field(default=2, ge=0)
    grounding_repair_model: str | None = None
    refine: bool = False
    max_budget: float = Field(default=0.30, gt=0)
    reasoning_effort: str = Field(default="medium", min_length=1)
    mechanism_reasoning_effort: str | None = Field(default="high", min_length=1)
    model_justification: str = Field(
        default=(
            "Governed default routes are used for source-grounded process-tracing "
            "inference and separate audit."
        ),
        min_length=1,
    )
    llm_timeout: int = Field(default=300, gt=0)

    def to_trace_request(self, corpus: CorpusArtifacts) -> TraceRunRequest:
        """Resolve the opaque corpus identity into the existing run contract."""

        receipt = corpus.receipt
        return TraceRunRequest(
            input_path=str(corpus.input_path),
            analysis_id=self.analysis_id,
            analysis_title=self.analysis_title,
            run_origin="user",
            source_packet_path=str(corpus.source_packet_path),
            corpus_receipt_path=str(corpus.receipt_path),
            research_question=receipt.research_question,
            theories_path=str(corpus.theories_path) if corpus.theories_path else None,
            inference_design=InferenceDesign(
                mode=receipt.inference_mode,
                discovery_source_ids=[],
                evaluation_source_ids=[],
                rationale=(
                    "Rivals were specified before corpus exposure."
                    if receipt.inference_mode == "theory_first"
                    else "No pre-analysis separation was supplied; treat the run as exploratory."
                ),
            ),
            model=self.model or HOSTED_DEFAULT_MODEL,
            prediction_audit_model=self.prediction_audit_model,
            prediction_audit_attempts=self.prediction_audit_attempts,
            mechanism_audit_model=self.mechanism_audit_model,
            mechanism_audit_attempts=self.mechanism_audit_attempts,
            terminal_repair_attempts=self.terminal_repair_attempts,
            partition_repair_model=self.partition_repair_model,
            partition_repair_attempts=self.partition_repair_attempts,
            grounding_repair_model=self.grounding_repair_model,
            refine=self.refine,
            max_budget=self.max_budget,
            reasoning_effort=self.reasoning_effort,
            mechanism_reasoning_effort=self.mechanism_reasoning_effort,
            model_justification=self.model_justification,
            llm_timeout=self.llm_timeout,
        )


class ResearcherFeedbackRequest(BaseModel):
    """Structured, non-identifying feedback on one inspectable research target."""

    model_config = ConfigDict(extra="forbid")

    target_type: Literal["ten_case_study", "single_case_run"]
    run_id: str | None = Field(default=None, max_length=40)
    overall_assessment: Literal[
        "not_yet_useful", "promising_with_revisions", "useful_for_research"
    ]
    strongest_part: str = Field(min_length=1, max_length=4_000)
    primary_objection: str = Field(min_length=1, max_length=8_000)
    challenged_claim_or_source: str = Field(default="", max_length=8_000)
    requested_change: str = Field(min_length=1, max_length=8_000)

    @model_validator(mode="after")
    def validate_target_identity(self) -> "ResearcherFeedbackRequest":
        if self.target_type == "single_case_run":
            if not self.run_id or not re.fullmatch(
                r"run_\d{8}_\d{6}_[a-f0-9]{4}", self.run_id
            ):
                raise ValueError("single-case feedback requires a valid run id")
        elif self.run_id is not None:
            raise ValueError("ten-case feedback must not include a run id")
        return self


class ResearcherFeedbackRecord(BaseModel):
    """Immutable identity and target binding for one feedback submission."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["ResearcherFeedback/v1"] = "ResearcherFeedback/v1"
    review_id: str
    created_at: str
    target_snapshot_sha256: str
    feedback: ResearcherFeedbackRequest


class ResearchReviewBundle(BaseModel):
    """Self-contained feedback, target snapshot, and reproducibility record."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["ResearchReviewBundle/v1"] = "ResearchReviewBundle/v1"
    review: ResearcherFeedbackRecord
    target_snapshot: dict[str, Any]
    reproducibility: dict[str, Any]


class CompletedDemoDescriptor(BaseModel):
    """Availability and immutable identity of the completed local demo."""

    model_config = ConfigDict(extra="forbid")

    available: bool
    title: str
    description: str
    result_path: str
    report_path: str
    result_sha256: str | None = None
    report_sha256: str | None = None


class AcceptedAnalysisWalkthroughStep(BaseModel):
    """One plain-language step in an immutable reference analysis."""

    model_config = ConfigDict(extra="forbid")

    label: str
    title: str
    summary: str


class AcceptedAnalysisWalkthrough(BaseModel):
    """Researcher-oriented path through a completed reference analysis."""

    model_config = ConfigDict(extra="forbid")

    heading: str
    introduction: str
    steps: list[AcceptedAnalysisWalkthroughStep] = Field(min_length=5)
    report_action: str


class AcceptedAnalysisDescriptor(CompletedDemoDescriptor):
    """One immutable reference analysis intentionally exposed by the workbench."""

    analysis_id: str
    example_status: Literal["accepted_confirmatory", "diagnostic_exploratory"]
    walkthrough: AcceptedAnalysisWalkthrough | None = None


class RecentRunDescriptor(BaseModel):
    """Minimal durable-run metadata used by the landing-page library."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    case_name: str
    status: str
    current_stage: str
    created_at: str
    updated_at: str
    result_path: str | None = None
    report_path: str | None = None


class AnalysisRunDescriptor(BaseModel):
    """One execution attempt nested beneath a user-facing analysis."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    status: str
    current_stage: str
    created_at: str
    updated_at: str
    result_path: str | None = None
    report_path: str | None = None
    is_corpus_run: bool = False


class AnalysisDescriptor(BaseModel):
    """User-facing analysis with its durable execution history."""

    model_config = ConfigDict(extra="forbid")

    analysis_id: str
    title: str
    research_question: str | None = None
    status: str
    current_stage: str
    created_at: str
    updated_at: str
    latest_run_id: str
    result_path: str | None = None
    report_path: str | None = None
    run_count: int
    is_corpus_analysis: bool = False
    runs: list[AnalysisRunDescriptor]


class CandidateDispositionView(BaseModel):
    """One compact deterministic disposition from the accepted case inventory."""

    model_config = ConfigDict(extra="forbid")

    candidate_id: str
    disposition: Literal["pending", "included", "excluded", "duplicate"]
    disposition_rationale: str
    case_ids: list[str]


class RevolutionCaseInventoryView(BaseModel):
    """Strict projection of the accepted Slice C identity artifact."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["revolution-reconciled-case-inventory/v1"]
    candidate_count: int
    effective_proposal_count: int
    case_count: int
    cases: list[CaseDefinition]
    candidate_dispositions: list[CandidateDispositionView]
    semantic_non_claim: str


class RevolutionStudyCounts(BaseModel):
    """Reconciled corpus counts shown in the professor-facing study overview."""

    model_config = ConfigDict(extra="forbid")

    frozen_sources: int
    candidates: int
    provisional_cases: int
    included_candidates: int
    duplicate_candidates: int
    excluded_candidates: int
    pending_candidates: int
    revolutionary_transformations: int
    non_transformations: int
    indeterminate_cases: int
    selected_cases: int
    selected_source_revisions: int
    source_development_needs: int
    selection_eligible_cases: int
    outcome_conflict_cases: int
    declared_overlap_cases: int


class RevolutionSelectionCatalogCaseView(BaseModel):
    """One compact case card from the accepted selection catalog."""

    model_config = ConfigDict(extra="forbid")

    selection_ref: str
    case_id: str
    episode_name: str
    temporal_start: str
    temporal_end: str
    provisional_outcome: str
    boundary_rationale: str
    outcome_rationale: str
    outcome_uncertainty: str
    source_ids: list[str]
    source_titles: list[str]
    overlaps_case_ids: list[str]
    selection_eligible: bool
    selection_exclusion_reasons: list[str]


class RevolutionSelectionCatalogView(BaseModel):
    """Strict projection of eligibility, conflicts, and declared overlap."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["revolution-selection-catalog/v1"]
    study_id: str
    selection_design_id: str
    case_count: int
    eligible_case_count: int
    outcome_conflict_case_count: int
    declared_overlap_case_count: int
    semantic_non_claim: str
    cases: list[RevolutionSelectionCatalogCaseView]


class RevolutionStudyArtifactReceipt(BaseModel):
    """Exact accepted artifact identity plus a stable read-only JSON action."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: Literal[
        "study_design",
        "corpus_manifest",
        "case_inventory",
        "selection_catalog",
        "selected_set",
    ]
    label: str
    path: str
    sha256: str
    api_path: str


class RevolutionStudySourceView(BaseModel):
    """One immutable discovery source revision used to orient a selected case."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    canonical_title: str
    canonical_url: str
    revision_url: str
    page_id: int
    revision_id: int
    revision_timestamp: str
    attribution: str
    normalized_sha256: str
    raw_sha256: str
    discovery_only: Literal[True] = True


class RevolutionSelectedCaseView(BaseModel):
    """Joined case, theory-relative assignment, and exact discovery sources."""

    model_config = ConfigDict(extra="forbid")

    case: CaseDefinition
    assignment: SelectedCaseAssignment
    discovery_sources: list[RevolutionStudySourceView]


class RevolutionFinalistView(BaseModel):
    """Serious non-selected alternative with its retained selection rationale."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    episode_name: str
    provisional_outcome: str
    reason: str
    rationale: str


class RevolutionSourceArtifactReceipt(BaseModel):
    """Exact accepted source-development artifact and read-only API action."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: str
    label: str
    path: str
    sha256: str
    api_path: str


class RevolutionSourceView(BaseModel):
    """One acquired work, its criticism, and exact admitted passages."""

    model_config = ConfigDict(extra="forbid")

    source: AcquiredSource
    judgment: SourceJudgment
    relevant_spans: list[RelevantSourceSpan]


class RevolutionNeedSourceDevelopmentView(BaseModel):
    """Professor-facing projection of one reviewed inherited source need."""

    model_config = ConfigDict(extra="forbid")

    need_id: str
    inferential_question: str
    lifecycle: Literal["source_ready", "source_limited"]
    bounded_finding: str
    timing_assessment: str
    conflicts: list[str]
    unresolved_gaps: list[str]
    claim_limits: list[str]
    unresolved_source_roles: list[str]
    sources: list[RevolutionSourceView]
    review: SourceNeedReview
    packet_sha256: str


class RevolutionCaseSourceDevelopmentView(BaseModel):
    """One complete three-need case packet and its source-regime assessment."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    episode_name: str
    trace_readiness: Literal["trace_ready", "source_limited"]
    source_regime_assessment: str
    source_opportunity_assessment: str
    dependence_risks: list[str]
    missing_counter_perspectives: list[str]
    claim_limits: list[str]
    next_evidence: list[str]
    source_role_dispositions: list[CompletedSourceRoleDisposition]
    needs: list[RevolutionNeedSourceDevelopmentView]
    packet_sha256: str
    packet_api_path: str


class RevolutionSourceRunReceipt(BaseModel):
    """Compact authentic-run receipt checked against the source manifest."""

    model_config = ConfigDict(extra="forbid")

    observed_run_id: str
    observed_run_status: Literal["completed"]
    source_observed_run_id: str
    source_observed_run_status: Literal["completed", "failed_after_call_start"]
    trace_id: str
    execution_trace_id: str
    source_revision: str
    revision: str
    model: str
    reasoning_effort: Literal["medium"]
    semantic_call_count: Literal[5]
    reused_call_count: Literal[0, 1]
    total_tokens: int = Field(gt=0)
    total_cost_usd: float = Field(ge=0)
    llm_errors: Literal[0]


class RevolutionSourceDevelopmentView(BaseModel):
    """Validated source-canary result shown by both the UI and JSON API."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["revolution-source-development-workbench-view/v2"]
    status: Literal[
        "not_available",
        "prepared",
        "in_progress",
        "blocked",
        "accepted",
        "source_limited",
    ]
    status_label: str
    failure: str | None = None
    shared_constructs: list[str] = Field(default_factory=list)
    shared_questions: list[str] = Field(default_factory=list)
    pair_disposition: Literal["accepted", "accepted_with_limits", "rejected"] | None = (
        None
    )
    comparative_questions_preserved: str | None = None
    asymmetry_summary: str | None = None
    comparison_limits: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    non_claims: list[str] = Field(default_factory=list)
    cases: list[RevolutionCaseSourceDevelopmentView] = Field(default_factory=list)
    artifacts: list[RevolutionSourceArtifactReceipt] = Field(default_factory=list)
    run_receipt: RevolutionSourceRunReceipt | None = None
    completed_at: str | None = None


class RevolutionCaseTraceArtifactReceipt(BaseModel):
    """Exact accepted CaseTrace artifact plus its read-only JSON action."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: Literal["manifest", "accepted_design", "terminal_audit"]
    label: str
    path: str
    sha256: str
    api_path: str


class RevolutionCaseTraceRunReceipt(BaseModel):
    """Human-readable custody for the accepted five-decision trace topology."""

    model_config = ConfigDict(extra="forbid")

    model: str
    reasoning_effort: Literal["medium"]
    semantic_call_count: Literal[5]
    provider_call_count_total: int = Field(ge=5)
    evidence_trace_ids: list[str] = Field(min_length=1)
    source_revision: str
    finalization_revision: str
    total_tokens: int = Field(gt=0)
    total_cost_usd: float = Field(ge=0)
    recovery_mode: Literal["exact_resume", "corrected_missing_boundary"] | None
    completed_at: str


class RevolutionCaseTraceCaseView(BaseModel):
    """One immutable source-grounded within-case trace for professor review."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    episode_name: str
    trace: CaseTrace
    trace_sha256: str
    trace_api_path: str


class NCaseTraceSourceCriticismView(BaseModel):
    """Source-critical context for one exact N-case evidence reference."""

    model_config = ConfigDict(extra="forbid")

    need_id: str
    source_id: str
    work_id: str
    source_role: str
    audience: str
    purpose: str
    competence: str
    authenticity_limit: str
    temporal_proximity: str
    translation_limit: str
    incentives: str
    preservation: str
    dependence_assessment: str
    access_limits: str
    strategic_silence: str
    survival_selection: str
    source_assessment_sha256: str


class RevolutionCaseDepthReferenceView(BaseModel):
    """A target-depth analysis related to, but not completing, a selected case."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["revolution-case-depth-reference-view/v1"]
    case_id: str
    episode_name: str
    analysis_id: str
    lifecycle: Literal["target_depth_reference"]
    study_focus: str
    research_question: str
    scope_note: str
    hypothesis_count: int = Field(gt=0)
    observable_prediction_count: int = Field(gt=0)
    evidence_record_count: int = Field(gt=0)
    source_group_count: int = Field(gt=0)
    mechanism_stage_count: int = Field(gt=0)
    mechanism_edge_count: int = Field(gt=0)
    central_limitation: str
    result_path: str
    report_path: str
    result_sha256: str
    report_sha256: str
    export_path: str
    export_sha256: str


class RevolutionFullCaseStudyView(BaseModel):
    """One completed selected full case, retained independently of the trace."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    episode_name: str
    lifecycle: Literal["accepted_complete", "source_limited_complete"]
    research_question: str
    conclusion: str
    full_case_path: str
    full_case_sha256: str
    api_path: str


class RevolutionCaseTraceView(BaseModel):
    """Hash-bound Slice C result shared by the study UI and read-only API."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["revolution-case-trace-workbench-view/v1"]
    status: Literal["not_available", "blocked", "accepted", "source_limited"]
    status_label: str
    failure: str | None = None
    design: CaseTraceDesignProposal | None = None
    pair_disposition: Literal["accepted", "accepted_with_corrections", "blocked"] | None = None
    source_asymmetry_summary: str | None = None
    comparison_limits: list[str] = Field(default_factory=list)
    non_claims: list[str] = Field(default_factory=list)
    cases: list[RevolutionCaseTraceCaseView] = Field(default_factory=list)
    artifacts: list[RevolutionCaseTraceArtifactReceipt] = Field(default_factory=list)
    run_receipt: RevolutionCaseTraceRunReceipt | None = None


class RevolutionComparativeArtifactReceipt(BaseModel):
    """Exact Plan 042 artifact plus its read-only API action."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: Literal[
        "manifest",
        "comparison_design",
        "proposal",
        "terminal_audit",
        "comparative_study",
    ]
    label: str
    path: str
    sha256: str
    api_path: str


class RevolutionComparativeRunReceipt(BaseModel):
    """Authentic two-call comparison receipt checked against runtime telemetry."""

    model_config = ConfigDict(extra="forbid")

    observed_run_id: str
    observed_run_status: Literal["completed"]
    trace_id: str
    model: str
    reasoning_effort: Literal["medium"]
    semantic_call_count: Literal[2]
    total_tokens: int = Field(gt=0)
    total_cost_usd: float = Field(ge=0)
    total_latency_s: float = Field(gt=0)
    llm_errors: Literal[0]
    source_revision: str
    revision: str
    completed_at: str


class RevolutionComparativeStudyView(BaseModel):
    """Hash-bound accepted comparison shared by browser and agent clients."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["revolution-comparative-study-workbench-view/v1"]
    status: Literal[
        "not_available", "blocked", "accepted", "source_limited"
    ]
    status_label: str
    failure: str | None = None
    study: ComparativeStudy | None = None
    audit: ComparativeStudyAudit | None = None
    artifacts: list[RevolutionComparativeArtifactReceipt] = Field(default_factory=list)
    run_receipt: RevolutionComparativeRunReceipt | None = None


class RevolutionStudyView(BaseModel):
    """Read-only, hash-bound view of the accepted Plan 038 study foundation."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["revolution-study-workbench-view/v2"]
    status: Literal[
        "selected_discovery_foundation",
        "source_packets_complete",
        "case_traces_complete",
        "comparative_study_complete",
    ]
    status_label: str
    question: StudyQuestion
    counts: RevolutionStudyCounts
    expectation: ComparativeExpectation
    set_rationale: str
    pair_assessments: list[SelectedCasePairAssessment]
    selected_cases: list[RevolutionSelectedCaseView]
    finalists: list[RevolutionFinalistView]
    selection_limitations: list[str]
    non_claims: list[str]
    artifacts: list[RevolutionStudyArtifactReceipt]
    selected_set_sha256: str
    built_at: str
    model_receipt: str
    reasoning_effort: Literal["medium"]
    source_development: RevolutionSourceDevelopmentView
    case_traces: RevolutionCaseTraceView
    comparative_study: RevolutionComparativeStudyView


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require_digest(path: Path, expected: str, *, label: str) -> None:
    """Fail visibly when a configured immutable study artifact has drifted."""

    observed = _sha256(path)
    if observed != expected:
        raise ValueError(
            f"{label} SHA-256 mismatch: expected {expected}, observed {observed}"
        )


def load_revolution_ncase_study() -> RevolutionNCaseStudy:
    """Load the exact ten-case aggregate with complete source-limited traces."""

    _require_digest(
        REVOLUTION_NCASE_STUDY,
        EXPECTED_REVOLUTION_NCASE_STUDY_SHA256,
        label="accepted ten-case revolution study",
    )
    return RevolutionNCaseStudy.model_validate_json(
        REVOLUTION_NCASE_STUDY.read_text(encoding="utf-8")
    )


def load_revolution_ncase_comparative_study() -> TerminalComparativeStudy:
    """Replay the accepted comparison over all ten full-case projections."""

    manifest_path = REVOLUTION_NCASE_COMPARATIVE_ROOT / "manifest.json"
    _require_digest(
        manifest_path,
        EXPECTED_REVOLUTION_NCASE_COMPARATIVE_MANIFEST_SHA256,
        label="accepted ten-case comparative manifest",
    )
    manifest = TerminalComparativeManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if manifest.lifecycle != "source_limited":
        raise ValueError("ten-case comparative study is not accepted")
    proposal_ref = manifest.proposal
    audit_ref = manifest.terminal_audit
    study_ref = manifest.comparative_study
    if proposal_ref is None or audit_ref is None or study_ref is None:
        raise ValueError("accepted ten-case comparative study is incomplete")
    proposal_path = REVOLUTION_NCASE_COMPARATIVE_ROOT / proposal_ref.path
    audit_path = REVOLUTION_NCASE_COMPARATIVE_ROOT / audit_ref.path
    study_path = REVOLUTION_NCASE_COMPARATIVE_ROOT / study_ref.path
    _require_digest(proposal_path, proposal_ref.sha256, label="ten-case proposal")
    _require_digest(audit_path, audit_ref.sha256, label="ten-case audit")
    _require_digest(
        study_path,
        EXPECTED_REVOLUTION_NCASE_COMPARATIVE_STUDY_SHA256,
        label="accepted ten-case comparative study",
    )
    _require_digest(
        REVOLUTION_TERMINAL_PROJECTION_REGISTRY,
        manifest.input_registry.sha256,
        label="terminal projection input registry",
    )
    _, ncase, _, terminal = load_terminal_projection_registry(
        registry_path=REVOLUTION_TERMINAL_PROJECTION_REGISTRY,
        data_root=DATA_ROOT,
    )
    terminal_path = REVOLUTION_NCASE_COMPARATIVE_ROOT / manifest.terminal_projection_set.path
    _require_digest(
        terminal_path,
        manifest.terminal_projection_set.sha256,
        label="terminal projection set",
    )
    recorded_terminal = TerminalProjectionSet.model_validate_json(
        terminal_path.read_text(encoding="utf-8")
    )
    if terminal != recorded_terminal:
        raise ValueError("accepted terminal projection set does not replay")
    design_path = REVOLUTION_NCASE_COMPARATIVE_ROOT / manifest.design.path
    _require_digest(design_path, manifest.design.sha256, label="terminal design")
    design = TerminalComparisonDesign.model_validate_json(
        design_path.read_text(encoding="utf-8")
    )
    if design.ncase_study_semantic_sha256 != sha256_json(ncase):
        raise ValueError("terminal comparison design does not bind the ten-case study")
    proposal = TerminalComparativeProposal.model_validate_json(
        proposal_path.read_text(encoding="utf-8")
    )
    proposal = validate_terminal_proposal(
        proposal,
        design=design,
        terminal=terminal,
    )
    audit = validate_terminal_audit(
        TerminalComparativeAudit.model_validate_json(
            audit_path.read_text(encoding="utf-8")
        ),
        proposal=proposal,
    )
    accepted = TerminalComparativeStudy.model_validate_json(
        study_path.read_text(encoding="utf-8")
    )
    if materialize_terminal_study(
        design=design, proposal=proposal, audit=audit
    ) != accepted:
        raise ValueError("accepted ten-case comparative study does not replay")
    return accepted


def _ncase_data_path(data_uri: str) -> Path:
    relative = data_uri.removeprefix("data://")
    candidate = (DATA_ROOT / relative).resolve()
    if candidate != DATA_ROOT and DATA_ROOT not in candidate.parents:
        raise ValueError("N-case artifact escapes the configured data root")
    return candidate


def load_revolution_ncase_trace(
    case_id: str,
) -> tuple[str, CaseTrace, str, CaseTraceDesignProposal]:
    """Return one adopted trace and its own frozen design without rebinding lineage."""

    study = load_revolution_ncase_study()
    case = next((item for item in study.cases if item.case_id == case_id), None)
    if case is None:
        raise KeyError(f"unknown ten-case revolution case: {case_id}")
    binding = case.inherited_trace or case.developed_trace
    if binding is None:
        raise KeyError(f"case trace is not yet source-developed: {case_id}")
    trace_path = _ncase_data_path(binding.data_uri)
    _require_digest(trace_path, binding.file_sha256, label=f"adopted CaseTrace {case_id}")
    trace = CaseTrace.model_validate_json(trace_path.read_text(encoding="utf-8"))
    if trace.case_id != case_id or sha256_json(trace) != binding.semantic_sha256:
        raise ValueError(f"adopted CaseTrace semantic identity drift: {case_id}")
    trace_root = trace_path.parents[2]
    manifest = RevolutionCaseTraceManifest.model_validate_json(
        (trace_root / "manifest.json").read_text(encoding="utf-8")
    )
    if manifest.accepted_design is None:
        raise ValueError(f"adopted CaseTrace design is unavailable: {case_id}")
    design_path = trace_root / manifest.accepted_design.path
    _require_digest(
        design_path,
        manifest.accepted_design.sha256,
        label=f"adopted CaseTrace design {case_id}",
    )
    design = CaseTraceDesignProposal.model_validate_json(
        design_path.read_text(encoding="utf-8")
    )
    if trace.accepted_design_sha256 != sha256_json(design):
        raise ValueError(f"adopted CaseTrace design lineage drift: {case_id}")
    return case.episode_name, trace, binding.semantic_sha256, design


def _load_ncase_source_packet(case_id: str) -> CompleteCaseSourcePacket:
    """Load the exact source packet bound to one adopted case trace."""
    study = load_revolution_ncase_study()
    case = next((item for item in study.cases if item.case_id == case_id), None)
    if case is None:
        raise KeyError(f"unknown ten-case revolution case: {case_id}")
    binding = case.inherited_trace or case.developed_trace
    if binding is None:
        raise KeyError(f"case trace is not yet source-developed: {case_id}")
    trace_path = _ncase_data_path(binding.data_uri)
    trace_root = trace_path.parents[2]
    manifest = RevolutionCaseTraceManifest.model_validate_json(
        (trace_root / "manifest.json").read_text(encoding="utf-8")
    )
    case_manifest = next((item for item in manifest.cases if item.case_id == case_id), None)
    if case_manifest is None:
        raise ValueError(f"trace manifest lacks source packet for {case_id}")
    source_packet_path = Path(case_manifest.source_packet.path).resolve()
    if DATA_ROOT not in source_packet_path.parents:
        raise ValueError(f"source packet escapes the configured data root: {case_id}")
    _require_digest(
        source_packet_path,
        case_manifest.source_packet.sha256,
        label=f"accepted source packet {case_id}",
    )
    source_packet = CompleteCaseSourcePacket.model_validate_json(
        source_packet_path.read_text(encoding="utf-8")
    )
    if source_packet.case_id != case_id:
        raise ValueError(f"source packet identity drift: {case_id}")
    return source_packet


def _ncase_trace_source_criticism(
    *, case_id: str, trace: CaseTrace
) -> list[NCaseTraceSourceCriticismView]:
    """Resolve accepted source criticism for every exact reference in one trace."""

    def recorded_text(value: str | None) -> str:
        return value or "Not recorded in the accepted source assessment."

    source_packet = _load_ncase_source_packet(case_id)
    judgments = {
        (need_packet.need_id, judgment.source_id): (judgment, sha256_json(need_packet.assessment))
        for need_packet in source_packet.need_packets
        for judgment in need_packet.assessment.proposal.source_judgments
    }
    refs = [
        ref
        for appraisal in trace.evidence_appraisals
        for ref in appraisal.evidence_refs
    ]
    refs.extend(ref for stage in trace.stages for ref in stage.evidence_refs)
    refs.extend(ref for edge in trace.edges for ref in edge.evidence_refs)
    result: dict[tuple[str, str], NCaseTraceSourceCriticismView] = {}
    for ref in refs:
        key = (ref.need_id, ref.source_id)
        judgment_record = judgments.get(key)
        if judgment_record is None:
            raise ValueError(
                f"trace reference lacks source criticism: {ref.need_id}/{ref.source_id}"
            )
        judgment, assessment_sha256 = judgment_record
        if assessment_sha256 != ref.source_assessment_sha256:
            raise ValueError(
                f"source criticism digest drift: {ref.need_id}/{ref.source_id}"
            )
        result[key] = NCaseTraceSourceCriticismView(
            need_id=ref.need_id,
            source_id=judgment.source_id,
            work_id=judgment.work_id,
            source_role=judgment.source_role,
            audience=recorded_text(judgment.audience),
            purpose=recorded_text(judgment.purpose),
            competence=recorded_text(judgment.competence),
            authenticity_limit=judgment.authenticity_limit,
            temporal_proximity=recorded_text(judgment.temporal_proximity),
            translation_limit=judgment.translation_limit,
            incentives=judgment.incentives,
            preservation=recorded_text(judgment.preservation),
            dependence_assessment=judgment.dependence_assessment,
            access_limits=judgment.access_limits,
            strategic_silence=judgment.strategic_silence,
            survival_selection=judgment.survival_selection,
            source_assessment_sha256=ref.source_assessment_sha256,
        )
    return list(result.values())


def _full_case_review_source_contexts(
    *, case_id: str, full_case: FullCaseStudy
) -> list[FullCaseReviewSourceAnchor]:
    """Resolve every full-case citation against its immutable source packet."""

    packet = _load_ncase_source_packet(case_id)
    if sha256_json(packet) != full_case.proposal.source_packet_sha256:
        raise ValueError(f"full-case source packet lineage drift: {case_id}")
    spans = {
        span.anchor_id: span
        for need_packet in packet.need_packets
        for span in need_packet.assessment.relevant_spans
    }
    cited = {
        anchor
        for items in (
            full_case.proposal.question_answers,
            full_case.proposal.rival_appraisals,
            full_case.proposal.relationship_appraisals,
            full_case.proposal.evidence_tests,
            full_case.proposal.stages,
            full_case.proposal.edges,
        )
        for item in items
        for anchor in item.evidence_anchor_ids
    }
    missing = cited - spans.keys()
    if missing:
        raise ValueError(
            f"full-case anchors are absent from the accepted packet: {sorted(missing)}"
        )
    return [
        FullCaseReviewSourceAnchor.model_validate(spans[anchor].model_dump(mode="json"))
        for anchor in sorted(cited)
    ]


def _source_development_path(relative_path: str) -> Path:
    """Resolve only manifest-declared artifacts inside the complete-packet root."""

    candidate = (REVOLUTION_SOURCE_DEVELOPMENT_ROOT / relative_path).resolve()
    root = REVOLUTION_SOURCE_DEVELOPMENT_ROOT.resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("source-development artifact escapes its accepted root")
    return candidate


def _load_source_development_ref(
    *, relative_path: str, expected_sha256: str, label: str
) -> tuple[Path, dict[str, Any]]:
    path = _source_development_path(relative_path)
    _require_digest(path, expected_sha256, label=label)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{label} must contain one JSON object")
    return path, payload


def _source_development_status_label(status: str) -> str:
    labels = {
        "not_available": "Source development has not been installed",
        "prepared": "Source development prepared; semantic assessment not started",
        "in_progress": "Source development is in progress",
        "blocked": "Source development stopped with a recorded failure",
        "accepted": "Complete source packets accepted",
        "source_limited": "Complete source packets ready with explicit source limits",
    }
    return labels[status]


def load_revolution_source_development_view() -> RevolutionSourceDevelopmentView:
    """Load both complete case-source packets with exact Slice A lineage."""

    manifest_path = REVOLUTION_SOURCE_DEVELOPMENT_ROOT / "manifest.json"
    if not manifest_path.is_file():
        return RevolutionSourceDevelopmentView(
            schema_version="revolution-source-development-workbench-view/v2",
            status="not_available",
            status_label=_source_development_status_label("not_available"),
        )

    manifest = RevolutionSourcePacketManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if Path(manifest.selected_set.path).resolve() != REVOLUTION_SELECTED_SET.resolve():
        raise ValueError("source packets point to an unexpected selected-set path")
    if manifest.selected_set.sha256 != EXPECTED_REVOLUTION_SELECTED_SET_SHA256:
        raise ValueError("source-packet selected-set identity differs from acceptance")
    _require_digest(
        REVOLUTION_SELECTED_SET,
        manifest.selected_set.sha256,
        label="source-packet selected set",
    )

    _, design_payload = _load_source_development_ref(
        relative_path=manifest.comparative_design.path,
        expected_sha256=manifest.comparative_design.sha256,
        label="comparative source design",
    )
    design = ComparativeSourceDesign.model_validate(design_payload)
    if design.selected_set_sha256 != manifest.selected_set.sha256:
        raise ValueError("comparative source design is not bound to the selected set")
    _load_source_development_ref(
        relative_path=manifest.source_specification.path,
        expected_sha256=manifest.source_specification.sha256,
        label="source-packet specification",
    )

    manifest_status = manifest.lifecycle
    if manifest_status in {"prepared", "assessing", "reviewing", "blocked"}:
        status: Literal["prepared", "in_progress", "blocked"] = (
            "in_progress"
            if manifest_status in {"assessing", "reviewing"}
            else cast(Literal["prepared", "blocked"], manifest_status)
        )
        return RevolutionSourceDevelopmentView(
            schema_version="revolution-source-development-workbench-view/v2",
            status=status,
            status_label=_source_development_status_label(status),
            failure=manifest.failure,
            shared_constructs=design.shared_constructs,
            shared_questions=design.shared_questions,
            non_claims=manifest.non_claims,
        )

    slice_a_manifest_path = Path(manifest.slice_a_manifest.path).resolve()
    expected_slice_a_manifest_path = (
        REVOLUTION_SOURCE_CANARY_ROOT / "manifest.json"
    ).resolve()
    if slice_a_manifest_path != expected_slice_a_manifest_path:
        raise ValueError("source packets point to an unexpected Slice A manifest")
    _require_digest(
        slice_a_manifest_path,
        manifest.slice_a_manifest.sha256,
        label="accepted Slice A manifest",
    )
    slice_a_manifest = RevolutionCaseSourceManifest.model_validate_json(
        slice_a_manifest_path.read_text(encoding="utf-8")
    )

    if manifest.packet_review is None:
        raise ValueError("completed source packets lack their completeness review")
    _, review_payload = _load_source_development_ref(
        relative_path=manifest.packet_review.path,
        expected_sha256=manifest.packet_review.sha256,
        label="source-packet completeness review",
    )
    packet_review = SourcePacketCompletenessReview.model_validate(review_payload)
    design_semantic_sha256 = sha256_json(design)
    review_semantic_sha256 = sha256_json(packet_review)
    if packet_review.comparative_design_sha256 != design_semantic_sha256:
        raise ValueError("packet review is not bound to the comparative source design")
    if (
        packet_review.selected_set_sha256 != manifest.selected_set.sha256
        or packet_review.slice_a_manifest_sha256 != manifest.slice_a_manifest.sha256
    ):
        raise ValueError("packet review upstream lineage drift")
    review_by_case = {item.case_id: item for item in packet_review.case_reviews}
    design_case_by_id = {item.case_id: item for item in design.selected_cases}
    selected = _load_revolution_selected_set()
    need_question_by_id = {
        need.need_id: need.inferential_question
        for assignment in selected.selection.selected_cases
        for need in assignment.source_agenda
    }

    slice_a_ref_by_case = {item.case_id: item for item in manifest.slice_a_packets}
    slice_a_case_by_case = {item.case_id: item for item in slice_a_manifest.cases}
    slice_b_item_by_need = {item.need_id: item for item in manifest.needs}

    def source_views(
        packet: CaseSourcePacket,
        *,
        artifact_root: Path,
        source_refs: list[SourceArtifactRef],
    ) -> list[RevolutionSourceView]:
        acquired_by_id = {item.source_id: item for item in packet.acquired_sources}
        if len(acquired_by_id) != len(source_refs):
            raise ValueError(f"source-count drift for {packet.need_id}")
        for source_ref in source_refs:
            source_path = Path(source_ref.path)
            if not source_path.is_absolute():
                source_path = artifact_root / source_path
            source_path = source_path.resolve()
            if artifact_root.resolve() not in source_path.parents:
                raise ValueError(f"source receipt escapes its root for {packet.need_id}")
            _require_digest(
                source_path,
                source_ref.sha256,
                label=f"acquired source for {packet.need_id}",
            )
            source = AcquiredSource.model_validate_json(
                source_path.read_text(encoding="utf-8")
            )
            if acquired_by_id.get(source.source_id) != source:
                raise ValueError(f"acquired source drift for {source.source_id}")
            for retained_path, retained_sha, label in (
                (source.raw_path, source.raw_sha256, "raw source"),
                (source.normalized_path, source.normalized_sha256, "normalized source"),
            ):
                path = (artifact_root / retained_path).resolve()
                if artifact_root.resolve() not in path.parents:
                    raise ValueError(f"{label} escapes its root for {source.source_id}")
                _require_digest(path, retained_sha, label=f"{label} {source.source_id}")

        judgments = {
            item.source_id: item for item in packet.assessment.proposal.source_judgments
        }
        spans_by_source: dict[str, list[RelevantSourceSpan]] = {
            source_id: [] for source_id in acquired_by_id
        }
        for span in packet.assessment.relevant_spans:
            if span.source_id not in spans_by_source:
                raise ValueError(f"relevant span references unknown source {span.source_id}")
            if hashlib.sha256(span.exact_text.encode()).hexdigest() != span.exact_text_sha256:
                raise ValueError(f"relevant span text drift for {span.anchor_id}")
            spans_by_source[span.source_id].append(span)
        result = []
        for source in packet.acquired_sources:
            judgment = judgments.get(source.source_id)
            if judgment is None:
                raise ValueError(f"source {source.source_id} lacks criticism")
            result.append(
                RevolutionSourceView(
                    source=source,
                    judgment=judgment,
                    relevant_spans=spans_by_source[source.source_id],
                )
            )
        return result

    case_views: list[RevolutionCaseSourceDevelopmentView] = []
    for packet_ref in manifest.complete_case_packets:
        packet_path, packet_payload = _load_source_development_ref(
            relative_path=packet_ref.path,
            expected_sha256=packet_ref.sha256,
            label="complete case-source packet",
        )
        complete_packet = CompleteCaseSourcePacket.model_validate(packet_payload)
        case_id = complete_packet.case_id
        case_review = review_by_case.get(case_id)
        if case_review is None:
            raise ValueError(f"complete packet lacks review for {case_id}")
        if (
            complete_packet.comparative_design_sha256 != design_semantic_sha256
            or complete_packet.selected_set_sha256 != manifest.selected_set.sha256
            or complete_packet.slice_a_manifest_sha256 != manifest.slice_a_manifest.sha256
            or complete_packet.completeness_review_sha256 != review_semantic_sha256
            or complete_packet.need_reviews != case_review.need_reviews
            or complete_packet.source_role_dispositions
            != case_review.source_role_dispositions
        ):
            raise ValueError(f"complete packet lineage drift for {case_id}")
        upstream_ref = slice_a_ref_by_case.get(case_id)
        upstream_item = slice_a_case_by_case.get(case_id)
        if upstream_ref is None or upstream_item is None or upstream_item.packet is None:
            raise ValueError(f"complete packet lacks accepted Slice A input for {case_id}")
        upstream_path = Path(upstream_ref.packet.path).resolve()
        expected_upstream_path = (
            REVOLUTION_SOURCE_CANARY_ROOT / upstream_item.packet.path
        ).resolve()
        if upstream_path != expected_upstream_path:
            raise ValueError(f"Slice A packet path drift for {case_id}")
        _require_digest(upstream_path, upstream_ref.packet.sha256, label=f"Slice A packet {case_id}")
        upstream_packet = CaseSourcePacket.model_validate_json(
            upstream_path.read_text(encoding="utf-8")
        )

        need_review_by_id = {item.need_id: item for item in case_review.need_reviews}
        need_views = []
        for need_packet in complete_packet.need_packets:
            need_review = need_review_by_id[need_packet.need_id]
            if need_packet.need_id == upstream_ref.need_id:
                if need_packet != upstream_packet:
                    raise ValueError(f"accepted Slice A packet changed for {case_id}")
                source_refs = upstream_item.acquired_sources
                artifact_root = REVOLUTION_SOURCE_CANARY_ROOT
            else:
                item = slice_b_item_by_need.get(need_packet.need_id)
                if item is None or item.packet is None or item.assessment is None:
                    raise ValueError(f"completed need lacks Slice B artifacts: {need_packet.need_id}")
                _, plan_payload = _load_source_development_ref(
                    relative_path=item.case_plan.path,
                    expected_sha256=item.case_plan.sha256,
                    label=f"case plan {need_packet.need_id}",
                )
                plan = CaseSourcePlan.model_validate(plan_payload)
                if plan.focal_need.need_id != need_packet.need_id or plan.case.case_id != case_id:
                    raise ValueError(f"case-plan identity drift for {need_packet.need_id}")
                _, assessment_payload = _load_source_development_ref(
                    relative_path=item.assessment.path,
                    expected_sha256=item.assessment.sha256,
                    label=f"assessment {need_packet.need_id}",
                )
                assessment = EffectiveSourceAssessment.model_validate(assessment_payload)
                _, need_packet_payload = _load_source_development_ref(
                    relative_path=item.packet.path,
                    expected_sha256=item.packet.sha256,
                    label=f"need packet {need_packet.need_id}",
                )
                if need_packet != CaseSourcePacket.model_validate(need_packet_payload):
                    raise ValueError(f"need packet drift for {need_packet.need_id}")
                if need_packet.assessment != assessment:
                    raise ValueError(f"assessment drift for {need_packet.need_id}")
                _require_digest(
                    _source_development_path(item.anchor_catalog.path),
                    item.anchor_catalog.sha256,
                    label=f"anchor catalog {need_packet.need_id}",
                )
                source_refs = item.acquired_sources
                artifact_root = REVOLUTION_SOURCE_DEVELOPMENT_ROOT

            effective_limits = list(need_packet.effective_claim_limits)
            for limit in need_review.additional_claim_limits:
                if limit not in effective_limits:
                    effective_limits.append(limit)
            need_views.append(
                RevolutionNeedSourceDevelopmentView(
                    need_id=need_packet.need_id,
                    inferential_question=need_question_by_id[need_packet.need_id],
                    lifecycle=(
                        "source_limited"
                        if need_review.disposition == "downgrade_to_source_limited"
                        else need_packet.lifecycle
                    ),
                    bounded_finding=(
                        need_review.corrected_bounded_finding
                        or need_packet.effective_bounded_finding
                    ),
                    timing_assessment=need_packet.assessment.proposal.need_judgment.timing_assessment,
                    conflicts=need_packet.assessment.proposal.need_judgment.conflicts,
                    unresolved_gaps=need_packet.assessment.proposal.need_judgment.unresolved_gaps,
                    claim_limits=effective_limits,
                    unresolved_source_roles=[
                        str(role) for role in need_packet.unresolved_source_roles
                    ],
                    sources=source_views(
                        need_packet,
                        artifact_root=artifact_root,
                        source_refs=source_refs,
                    ),
                    review=need_review,
                    packet_sha256=sha256_json(need_packet),
                )
            )

        design_case = design_case_by_id.get(case_id)
        if design_case is None:
            raise ValueError(f"source case {case_id} is outside the design")
        case_views.append(
            RevolutionCaseSourceDevelopmentView(
                case_id=case_id,
                episode_name=design_case.episode_name,
                trace_readiness=complete_packet.trace_readiness,
                source_regime_assessment=complete_packet.source_regime_assessment,
                source_opportunity_assessment=case_review.source_opportunity_assessment,
                dependence_risks=case_review.dependence_risks,
                missing_counter_perspectives=case_review.missing_counter_perspectives,
                claim_limits=complete_packet.effective_claim_limits,
                next_evidence=complete_packet.next_evidence,
                source_role_dispositions=complete_packet.source_role_dispositions,
                needs=need_views,
                packet_sha256=_sha256(packet_path),
                packet_api_path=(
                    "/api/revolution-study/source-development/cases/"
                    f"{case_id}/packet"
                ),
            )
        )

    trace_path = REVOLUTION_SOURCE_DEVELOPMENT_ROOT / "trace_summary.json"
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    if (
        trace.get("trace_id") != manifest.trace_id
        or trace.get("llm_calls") != manifest.semantic_call_count_completed
        or trace.get("llm_errors") != 0
        or len(trace.get("timeline", [])) != 5
        or any(
            item.get("model") != manifest.model for item in trace.get("timeline", [])
        )
    ):
        raise ValueError("authentic source-packet trace does not reconcile")
    if (
        not manifest.observed_run_id
        or not manifest.execution_trace_id
        or not manifest.source_revision
        or not manifest.revision
    ):
        raise ValueError("completed source packets lack their run lineage")
    observed_run = json.loads(
        (REVOLUTION_SOURCE_DEVELOPMENT_ROOT / "observed_run.json").read_text(
            encoding="utf-8"
        )
    )
    if (
        observed_run.get("run_id") != manifest.observed_run_id
        or observed_run.get("root_trace_id") != manifest.execution_trace_id
        or observed_run.get("status") != "completed"
    ):
        raise ValueError("completed source-packet observed run does not reconcile")
    source_run = observed_run
    source_trace_id = manifest.trace_id
    reused_call_count: Literal[0, 1] = 0
    if manifest.resume_source_trace_id is not None:
        if manifest.resume_ledger is None:
            raise ValueError("source-packet recovery lacks its exact resume ledger")
        resume_ledger_path = _source_development_path(manifest.resume_ledger.path)
        _require_digest(
            resume_ledger_path,
            manifest.resume_ledger.sha256,
            label="source-packet resume ledger",
        )
        resume_entries = [
            json.loads(line)
            for line in resume_ledger_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if len(resume_entries) != 1 or resume_entries[0].get("status") != "reused":
            raise ValueError("source-packet resume ledger does not prove one exact reuse")
        source_run = json.loads(
            (
                REVOLUTION_SOURCE_DEVELOPMENT_ROOT
                / "resume_source_observed_run.json"
            ).read_text(encoding="utf-8")
        )
        source_trace_id = manifest.resume_source_trace_id
        reused_call_count = 1
    if (
        source_run.get("root_trace_id") != source_trace_id
        or source_run.get("status") not in {"completed", "failed_after_call_start"}
    ):
        raise ValueError("source observed-run trace does not reconcile")
    run_receipt = RevolutionSourceRunReceipt(
        observed_run_id=manifest.observed_run_id,
        observed_run_status=observed_run["status"],
        source_observed_run_id=source_run["run_id"],
        source_observed_run_status=source_run["status"],
        trace_id=source_trace_id,
        execution_trace_id=manifest.execution_trace_id,
        source_revision=manifest.source_revision,
        revision=manifest.revision,
        model=manifest.model,
        reasoning_effort=manifest.reasoning_effort,
        semantic_call_count=5,
        reused_call_count=reused_call_count,
        total_tokens=trace["total_tokens"],
        total_cost_usd=trace["total_cost"],
        llm_errors=trace["llm_errors"],
    )
    artifacts = [
        RevolutionSourceArtifactReceipt(
            artifact_id="manifest",
            label="Complete source-packet manifest",
            path="data://revolution_study/v1/source_development/plan041_slice_b_v1/manifest.json",
            sha256=_sha256(manifest_path),
            api_path="/api/revolution-study/source-development/artifacts/manifest",
        ),
        RevolutionSourceArtifactReceipt(
            artifact_id="comparative_source_design",
            label="Frozen comparative source design",
            path=f"data://revolution_study/v1/source_development/plan041_slice_b_v1/{manifest.comparative_design.path}",
            sha256=manifest.comparative_design.sha256,
            api_path=(
                "/api/revolution-study/source-development/artifacts/"
                "comparative_source_design"
            ),
        ),
        RevolutionSourceArtifactReceipt(
            artifact_id="packet_review",
            label="Independent packet-completeness review",
            path=f"data://revolution_study/v1/source_development/plan041_slice_b_v1/{manifest.packet_review.path}",
            sha256=manifest.packet_review.sha256,
            api_path="/api/revolution-study/source-development/artifacts/packet_review",
        ),
    ]
    if packet_review.pair_disposition == "blocked":
        raise ValueError("completed source packets cannot retain a blocked review")
    completed_status: Literal["accepted", "source_limited"] = (
        "accepted" if manifest.lifecycle == "accepted" else "source_limited"
    )
    return RevolutionSourceDevelopmentView(
        schema_version="revolution-source-development-workbench-view/v2",
        status=completed_status,
        status_label=_source_development_status_label(completed_status),
        shared_constructs=design.shared_constructs,
        shared_questions=design.shared_questions,
        pair_disposition=packet_review.pair_disposition,
        comparative_questions_preserved=packet_review.comparative_questions_preserved,
        asymmetry_summary=packet_review.asymmetry_summary,
        comparison_limits=packet_review.comparison_limits,
        next_actions=packet_review.next_actions,
        non_claims=packet_review.non_claims,
        cases=case_views,
        artifacts=artifacts,
        run_receipt=run_receipt,
        completed_at=manifest.completed_at.isoformat() if manifest.completed_at else None,
    )


def _load_case_trace_ref(
    *, relative_path: str, expected_sha256: str, label: str
) -> tuple[Path, dict[str, Any]]:
    path = (REVOLUTION_CASE_TRACE_ROOT / relative_path).resolve()
    if REVOLUTION_CASE_TRACE_ROOT.resolve() not in path.parents:
        raise ValueError(f"{label} escapes the accepted CaseTrace root")
    _require_digest(path, expected_sha256, label=label)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{label} must be a JSON object")
    return path, payload


def _case_trace_status_label(status: str) -> str:
    labels = {
        "not_available": "Within-case traces have not been installed",
        "blocked": "Within-case tracing stopped with a recorded failure",
        "accepted": "Two source-grounded within-case traces accepted",
        "source_limited": "Two within-case traces accepted with explicit source limits",
    }
    return labels[status]


def load_revolution_case_trace_view() -> RevolutionCaseTraceView:
    """Load and replay the exact accepted Plan 041 Slice C artifacts."""

    manifest_path = REVOLUTION_CASE_TRACE_ROOT / "manifest.json"
    if not manifest_path.is_file():
        return RevolutionCaseTraceView(
            schema_version="revolution-case-trace-workbench-view/v1",
            status="not_available",
            status_label=_case_trace_status_label("not_available"),
        )
    _require_digest(
        manifest_path,
        EXPECTED_REVOLUTION_CASE_TRACE_MANIFEST_SHA256,
        label="accepted CaseTrace manifest",
    )
    manifest = RevolutionCaseTraceManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if manifest.selected_set.sha256 != EXPECTED_REVOLUTION_SELECTED_SET_SHA256:
        raise ValueError("CaseTrace manifest selected-set identity drift")
    _require_digest(
        REVOLUTION_SELECTED_SET,
        manifest.selected_set.sha256,
        label="CaseTrace selected set",
    )
    source_manifest_path = REVOLUTION_SOURCE_DEVELOPMENT_ROOT / "manifest.json"
    if Path(manifest.slice_b_manifest.path).resolve() != source_manifest_path.resolve():
        raise ValueError("CaseTrace manifest points to an unexpected source packet set")
    _require_digest(
        source_manifest_path,
        manifest.slice_b_manifest.sha256,
        label="CaseTrace source-packet manifest",
    )
    if manifest.lifecycle == "blocked":
        return RevolutionCaseTraceView(
            schema_version="revolution-case-trace-workbench-view/v1",
            status="blocked",
            status_label=_case_trace_status_label("blocked"),
            failure=manifest.failure,
            non_claims=manifest.non_claims,
        )
    if manifest.lifecycle not in {"accepted", "source_limited"}:
        raise ValueError(f"CaseTrace manifest is not terminal: {manifest.lifecycle}")
    if (
        manifest.accepted_design is None
        or manifest.terminal_audit is None
        or manifest.completed_at is None
    ):
        raise ValueError("completed CaseTrace manifest lacks terminal artifacts")

    design_path, design_payload = _load_case_trace_ref(
        relative_path=manifest.accepted_design.path,
        expected_sha256=manifest.accepted_design.sha256,
        label="accepted CaseTrace design",
    )
    design = CaseTraceDesignProposal.model_validate(design_payload)
    design_sha256 = sha256_json(design)
    audit_path, audit_payload = _load_case_trace_ref(
        relative_path=manifest.terminal_audit.path,
        expected_sha256=manifest.terminal_audit.sha256,
        label="CaseTrace terminal audit",
    )
    audit = CaseTraceTerminalAudit.model_validate(audit_payload)
    audit_sha256 = sha256_json(audit)
    if audit.accepted_design_sha256 != design_sha256:
        raise ValueError("CaseTrace terminal audit design lineage drift")

    episode_by_case = {
        item.case_id: item.episode_name
        for item in load_revolution_source_development_view().cases
    }
    audit_by_case = {item.case_id: item for item in audit.case_audits}
    cases: list[RevolutionCaseTraceCaseView] = []
    for item in manifest.cases:
        if item.case_trace is None or item.proposal is None:
            raise ValueError(f"completed CaseTrace is missing for {item.case_id}")
        _, proposal_payload = _load_case_trace_ref(
            relative_path=item.proposal.path,
            expected_sha256=item.proposal.sha256,
            label=f"CaseTrace proposal {item.case_id}",
        )
        proposal = CaseTraceProposal.model_validate(proposal_payload)
        _, trace_payload = _load_case_trace_ref(
            relative_path=item.case_trace.path,
            expected_sha256=item.case_trace.sha256,
            label=f"accepted CaseTrace {item.case_id}",
        )
        trace = CaseTrace.model_validate(trace_payload)
        expected_semantic_sha256 = EXPECTED_REVOLUTION_CASE_TRACE_SHA256S.get(
            item.case_id
        )
        if (
            expected_semantic_sha256 is None
            or sha256_json(trace) != expected_semantic_sha256
        ):
            raise ValueError(f"accepted CaseTrace semantic identity drift: {item.case_id}")
        proposal_sha256 = sha256_json(proposal)
        case_audit = audit_by_case.get(item.case_id)
        if (
            trace.case_id != item.case_id
            or trace.accepted_design_sha256 != design_sha256
            or trace.candidate_proposal_sha256 != proposal_sha256
            or trace.terminal_audit_sha256 != audit_sha256
            or case_audit is None
            or case_audit.proposal_sha256 != proposal_sha256
        ):
            raise ValueError(f"CaseTrace lineage drift for {item.case_id}")
        evidence_ref_groups = [
            surface.evidence_refs for surface in trace.evidence_appraisals
        ]
        evidence_ref_groups.extend(surface.evidence_refs for surface in trace.stages)
        evidence_ref_groups.extend(surface.evidence_refs for surface in trace.edges)
        for evidence_refs in evidence_ref_groups:
            for ref in evidence_refs:
                if (
                    hashlib.sha256(ref.exact_text.encode()).hexdigest()
                    != ref.exact_text_sha256
                ):
                    raise ValueError(f"CaseTrace exact evidence drift: {ref.anchor_id}")
        episode_name = episode_by_case.get(item.case_id)
        if episode_name is None:
            raise ValueError(f"CaseTrace lacks a selected case label: {item.case_id}")
        cases.append(
            RevolutionCaseTraceCaseView(
                case_id=item.case_id,
                episode_name=episode_name,
                trace=trace,
                trace_sha256=expected_semantic_sha256,
                trace_api_path=(
                    f"/api/revolution-study/case-traces/cases/{item.case_id}"
                ),
            )
        )

    readout = json.loads(
        (REVOLUTION_CASE_TRACE_ROOT / "readout.json").read_text(encoding="utf-8")
    )
    if (
        readout.get("accepted_design_sha256") != design_sha256
        or readout.get("terminal_audit_sha256") != audit_sha256
        or readout.get("semantic_call_count") != 5
    ):
        raise ValueError("CaseTrace readout lineage drift")
    run_receipt = RevolutionCaseTraceRunReceipt(
        model=manifest.model,
        reasoning_effort=manifest.reasoning_effort,
        semantic_call_count=readout["semantic_call_count"],
        provider_call_count_total=readout["provider_call_count_total"],
        evidence_trace_ids=readout["evidence_trace_ids"],
        source_revision=readout["source_revision"],
        finalization_revision=readout["finalization_revision"],
        total_tokens=readout["total_tokens"],
        total_cost_usd=readout["total_cost_usd"],
        recovery_mode=manifest.recovery_mode,
        completed_at=manifest.completed_at.isoformat(),
    )
    artifact_specs: list[
        tuple[
            Literal["manifest", "accepted_design", "terminal_audit"],
            str,
            Path,
        ]
    ] = [
        ("manifest", "CaseTrace manifest", manifest_path),
        ("accepted_design", "Accepted pre-evidence design", design_path),
        ("terminal_audit", "Independent paired terminal audit", audit_path),
    ]
    artifacts = [
        RevolutionCaseTraceArtifactReceipt(
            artifact_id=artifact_id,
            label=label,
            path=(
                "data://revolution_study/v1/case_traces/plan041_slice_c_v1/"
                f"{path.name}"
            ),
            sha256=_sha256(path),
            api_path=(
                "/api/revolution-study/case-traces/artifacts/" f"{artifact_id}"
            ),
        )
        for artifact_id, label, path in artifact_specs
    ]
    return RevolutionCaseTraceView(
        schema_version="revolution-case-trace-workbench-view/v1",
        status=manifest.lifecycle,
        status_label=_case_trace_status_label(manifest.lifecycle),
        design=design,
        pair_disposition=audit.pair_disposition,
        source_asymmetry_summary=audit.source_asymmetry_summary,
        comparison_limits=audit.comparison_limits,
        non_claims=audit.non_claims,
        cases=cases,
        artifacts=artifacts,
        run_receipt=run_receipt,
    )


def _load_revolution_case_inventory() -> RevolutionCaseInventoryView:
    """Load and strictly validate the accepted case inventory projection."""

    payload = json.loads(REVOLUTION_CASE_INVENTORY.read_text(encoding="utf-8"))
    inventory = RevolutionCaseInventoryView.model_validate(payload)
    cases, dispositions = load_case_inventory(REVOLUTION_CASE_INVENTORY)
    if cases != inventory.cases or dispositions != [
        item.model_dump() for item in inventory.candidate_dispositions
    ]:
        raise ValueError("case inventory projection differs from selection loader")
    if inventory.candidate_count != len(inventory.candidate_dispositions):
        raise ValueError("case inventory candidate count does not reconcile")
    if inventory.case_count != len(inventory.cases):
        raise ValueError("case inventory case count does not reconcile")
    return inventory


def _load_revolution_selected_set() -> ComparativeSelectedSet:
    """Load only the exact independently reviewed comparative selection."""

    _require_digest(
        REVOLUTION_SELECTED_SET,
        EXPECTED_REVOLUTION_SELECTED_SET_SHA256,
        label="accepted revolution selected set",
    )
    return ComparativeSelectedSet.model_validate_json(
        REVOLUTION_SELECTED_SET.read_text(encoding="utf-8")
    )


def _load_revolution_selection_catalog(
    selected: ComparativeSelectedSet | None = None,
) -> RevolutionSelectionCatalogView:
    """Load the exact catalog and verify its canonical digest binding."""

    catalog = RevolutionSelectionCatalogView.model_validate_json(
        REVOLUTION_SELECTION_CATALOG.read_text(encoding="utf-8")
    )
    accepted = selected or _load_revolution_selected_set()
    observed = selection_catalog_sha256(catalog.model_dump(mode="json"))
    if observed != accepted.selection_catalog_sha256:
        raise ValueError(
            "selection catalog canonical SHA-256 mismatch: "
            f"expected {accepted.selection_catalog_sha256}, observed {observed}"
        )
    if catalog.case_count != len(catalog.cases):
        raise ValueError("selection catalog case count does not reconcile")
    return catalog


def _revision_view(source: CorpusSource) -> RevolutionStudySourceView:
    return RevolutionStudySourceView(
        source_id=source.source_id,
        canonical_title=source.canonical_title,
        canonical_url=source.canonical_url,
        revision_url=(
            "https://en.wikipedia.org/w/index.php?"
            f"curid={source.page_id}&oldid={source.revision_id}"
        ),
        page_id=source.page_id,
        revision_id=source.revision_id,
        revision_timestamp=source.revision_timestamp.isoformat(),
        attribution=source.attribution,
        normalized_sha256=source.normalized_sha256,
        raw_sha256=source.raw_sha256,
    )


def load_revolution_study_view() -> RevolutionStudyView:
    """Join the exact accepted study artifacts into a human/agent parity view."""

    design = load_study_design(REVOLUTION_STUDY_DESIGN)
    manifest = load_corpus_manifest(REVOLUTION_CORPUS_MANIFEST)
    inventory = _load_revolution_case_inventory()
    selected = _load_revolution_selected_set()
    catalog = _load_revolution_selection_catalog(selected)

    design_sha256 = _sha256(REVOLUTION_STUDY_DESIGN)
    inventory_sha256 = _sha256(REVOLUTION_CASE_INVENTORY)
    if manifest.study_design_sha256 != design_sha256:
        raise ValueError("corpus manifest is not bound to the displayed study design")
    if selected.study_design_sha256 != design_sha256:
        raise ValueError("selected set is not bound to the displayed study design")
    if selected.case_inventory_sha256 != inventory_sha256:
        raise ValueError("selected set is not bound to the displayed case inventory")
    if (
        design.question.study_id != manifest.study_id
        or selected.study_id != manifest.study_id
    ):
        raise ValueError("revolution study IDs do not reconcile")
    if design.selection_design.design_id != selected.selection_design_id:
        raise ValueError("revolution selection design IDs do not reconcile")

    inventory_by_id = {item.case_id: item for item in inventory.cases}
    source_by_id = {item.source_id: item for item in manifest.sources}
    assignment_by_id = {
        item.case_id: item for item in selected.selection.selected_cases
    }
    selected_views: list[RevolutionSelectedCaseView] = []
    selected_source_ids: set[str] = set()
    for case in selected.selected_cases:
        inventory_case = inventory_by_id.get(case.case_id)
        if inventory_case != case.model_copy(update={"selection_roles": []}):
            raise ValueError(f"selected case {case.case_id} differs from inventory")
        missing_sources = [
            source_id for source_id in case.source_ids if source_id not in source_by_id
        ]
        if missing_sources:
            raise ValueError(
                f"selected case {case.case_id} lacks sources {missing_sources}"
            )
        selected_source_ids.update(case.source_ids)
        selected_views.append(
            RevolutionSelectedCaseView(
                case=case,
                assignment=assignment_by_id[case.case_id],
                discovery_sources=[
                    _revision_view(source_by_id[source_id])
                    for source_id in case.source_ids
                ],
            )
        )

    finalist_by_id = {
        item.case_id: item for item in selected.selection.finalist_exclusions
    }
    finalists = [
        RevolutionFinalistView(
            case_id=case_id,
            episode_name=inventory_by_id[case_id].episode_name,
            provisional_outcome=inventory_by_id[case_id].provisional_outcome,
            reason=item.reason,
            rationale=item.rationale,
        )
        for case_id, item in finalist_by_id.items()
    ]
    disposition_counts = {
        disposition: sum(
            item.disposition == disposition for item in inventory.candidate_dispositions
        )
        for disposition in ("included", "duplicate", "excluded", "pending")
    }
    outcome_counts = {
        outcome: sum(item.provisional_outcome == outcome for item in inventory.cases)
        for outcome in (
            "revolutionary_transformation",
            "non_transformation",
            "indeterminate",
        )
    }
    artifact_specs: tuple[
        tuple[
            Literal[
                "study_design",
                "corpus_manifest",
                "case_inventory",
                "selection_catalog",
                "selected_set",
            ],
            str,
            Path,
            str,
        ],
        ...,
    ] = (
        (
            "study_design",
            "Frozen study design",
            REVOLUTION_STUDY_DESIGN,
            "input_text/revolution_study/study_design_v1.json",
        ),
        (
            "corpus_manifest",
            "Immutable source manifest",
            REVOLUTION_CORPUS_MANIFEST,
            "input_text/revolution_study/corpus_v1_manifest.json",
        ),
        (
            "case_inventory",
            "Reconciled case inventory",
            REVOLUTION_CASE_INVENTORY,
            "data://revolution_study/v1/reconciliation/plan038_identity_v1/case_inventory.json",
        ),
        (
            "selection_catalog",
            "Eligibility and conflict catalog",
            REVOLUTION_SELECTION_CATALOG,
            "data://revolution_study/v1/selection/plan038_slice_d_v4/selection_catalog.json",
        ),
        (
            "selected_set",
            "Accepted comparative selection",
            REVOLUTION_SELECTED_SET,
            "data://revolution_study/v1/selection/plan038_slice_d_v4/selected_set.json",
        ),
    )
    artifacts = [
        RevolutionStudyArtifactReceipt(
            artifact_id=artifact_id,
            label=label,
            path=display_path,
            sha256=_sha256(path),
            api_path=f"/api/revolution-study/artifacts/{artifact_id}",
        )
        for artifact_id, label, path, display_path in artifact_specs
    ]
    source_development = load_revolution_source_development_view()
    case_traces = load_revolution_case_trace_view()
    comparative_study = load_revolution_comparative_study_view()
    source_packets_complete = source_development.status in {
        "accepted",
        "source_limited",
    }
    case_traces_complete = case_traces.status in {"accepted", "source_limited"}
    comparative_study_complete = comparative_study.status in {
        "accepted",
        "source_limited",
    }
    return RevolutionStudyView(
        schema_version="revolution-study-workbench-view/v2",
        status=(
            "comparative_study_complete"
            if comparative_study_complete
            else "case_traces_complete"
            if case_traces_complete
            else "source_packets_complete"
            if source_packets_complete
            else "selected_discovery_foundation"
        ),
        status_label=(
            comparative_study.status_label
            if comparative_study_complete
            else case_traces.status_label
            if case_traces_complete
            else source_development.status_label
            if source_packets_complete
            else "Cases selected; source development required before causal testing"
        ),
        question=design.question,
        counts=RevolutionStudyCounts(
            frozen_sources=len(manifest.sources),
            candidates=inventory.candidate_count,
            provisional_cases=inventory.case_count,
            included_candidates=disposition_counts["included"],
            duplicate_candidates=disposition_counts["duplicate"],
            excluded_candidates=disposition_counts["excluded"],
            pending_candidates=disposition_counts["pending"],
            revolutionary_transformations=outcome_counts[
                "revolutionary_transformation"
            ],
            non_transformations=outcome_counts["non_transformation"],
            indeterminate_cases=outcome_counts["indeterminate"],
            selected_cases=len(selected.selected_cases),
            selected_source_revisions=len(selected_source_ids),
            source_development_needs=sum(
                len(item.assignment.source_agenda) for item in selected_views
            ),
            selection_eligible_cases=catalog.eligible_case_count,
            outcome_conflict_cases=catalog.outcome_conflict_case_count,
            declared_overlap_cases=catalog.declared_overlap_case_count,
        ),
        expectation=selected.selection.expectation,
        set_rationale=selected.selection.set_rationale,
        pair_assessments=selected.selection.pair_assessments,
        selected_cases=selected_views,
        finalists=finalists,
        selection_limitations=selected.selection.selection_limitations,
        non_claims=selected.selection.non_claims,
        artifacts=artifacts,
        selected_set_sha256=EXPECTED_REVOLUTION_SELECTED_SET_SHA256,
        built_at=manifest.built_at.isoformat(),
        model_receipt=selected.model,
        reasoning_effort=selected.reasoning_effort,
        source_development=source_development,
        case_traces=case_traces,
        comparative_study=comparative_study,
    )


def load_revolution_study_artifact(
    artifact_id: str,
) -> (
    RevolutionStudyDesign
    | RevolutionCorpusManifest
    | RevolutionCaseInventoryView
    | RevolutionSelectionCatalogView
    | ComparativeSelectedSet
):
    """Return one strictly validated artifact from the read-only study API."""

    if artifact_id == "study_design":
        return load_study_design(REVOLUTION_STUDY_DESIGN)
    if artifact_id == "corpus_manifest":
        return load_corpus_manifest(REVOLUTION_CORPUS_MANIFEST)
    if artifact_id == "case_inventory":
        return _load_revolution_case_inventory()
    if artifact_id == "selection_catalog":
        return _load_revolution_selection_catalog()
    if artifact_id == "selected_set":
        return _load_revolution_selected_set()
    raise KeyError(f"unknown revolution study artifact: {artifact_id}")


def load_revolution_source_development_artifact(
    artifact_id: str,
) -> (
    RevolutionSourcePacketManifest
    | ComparativeSourceDesign
    | SourcePacketCompletenessReview
):
    """Return one exact artifact after validating complete source-packet lineage."""

    load_revolution_source_development_view()
    manifest_path = REVOLUTION_SOURCE_DEVELOPMENT_ROOT / "manifest.json"
    manifest = RevolutionSourcePacketManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if artifact_id == "manifest":
        return manifest
    if artifact_id == "comparative_source_design":
        return ComparativeSourceDesign.model_validate_json(
            _source_development_path(manifest.comparative_design.path).read_text(
                encoding="utf-8"
            )
        )
    if artifact_id == "packet_review" and manifest.packet_review is not None:
        return SourcePacketCompletenessReview.model_validate_json(
            _source_development_path(manifest.packet_review.path).read_text(
                encoding="utf-8"
            )
        )
    raise KeyError(f"unknown revolution source-development artifact: {artifact_id}")


def load_revolution_case_source_packet(case_id: str) -> CompleteCaseSourcePacket:
    """Return one complete case packet after validating pair-level lineage."""

    view = load_revolution_source_development_view()
    if case_id not in {item.case_id for item in view.cases}:
        raise KeyError(f"unknown revolution source-development case: {case_id}")
    manifest = RevolutionSourcePacketManifest.model_validate_json(
        (REVOLUTION_SOURCE_DEVELOPMENT_ROOT / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    for packet_ref in manifest.complete_case_packets:
        packet = CompleteCaseSourcePacket.model_validate_json(
            _source_development_path(packet_ref.path).read_text(encoding="utf-8")
        )
        if packet.case_id == case_id:
            return packet
    raise KeyError(f"complete case source packet is not available: {case_id}")


def load_revolution_case_trace_artifact(
    artifact_id: str,
) -> RevolutionCaseTraceManifest | CaseTraceDesignProposal | CaseTraceTerminalAudit:
    """Return one exact Slice C artifact after validating the full trace view."""

    load_revolution_case_trace_view()
    manifest = RevolutionCaseTraceManifest.model_validate_json(
        (REVOLUTION_CASE_TRACE_ROOT / "manifest.json").read_text(encoding="utf-8")
    )
    if artifact_id == "manifest":
        return manifest
    if artifact_id == "accepted_design" and manifest.accepted_design is not None:
        return CaseTraceDesignProposal.model_validate_json(
            (REVOLUTION_CASE_TRACE_ROOT / manifest.accepted_design.path).read_text(
                encoding="utf-8"
            )
        )
    if artifact_id == "terminal_audit" and manifest.terminal_audit is not None:
        return CaseTraceTerminalAudit.model_validate_json(
            (REVOLUTION_CASE_TRACE_ROOT / manifest.terminal_audit.path).read_text(
                encoding="utf-8"
            )
        )
    raise KeyError(f"unknown revolution CaseTrace artifact: {artifact_id}")


def load_revolution_case_trace(case_id: str) -> CaseTrace:
    """Return one exact immutable CaseTrace after validating paired lineage."""

    view = load_revolution_case_trace_view()
    for item in view.cases:
        if item.case_id == case_id:
            return item.trace
    raise KeyError(f"accepted revolution CaseTrace is not available: {case_id}")


def _comparative_study_path(relative_path: str) -> Path:
    """Resolve only artifacts retained inside the accepted Plan 042 root."""

    candidate = (REVOLUTION_COMPARATIVE_STUDY_ROOT / relative_path).resolve()
    root = REVOLUTION_COMPARATIVE_STUDY_ROOT.resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("comparative-study artifact escapes its accepted root")
    return candidate


def _load_comparative_ref(
    *, relative_path: str, expected_sha256: str, label: str
) -> tuple[Path, str]:
    path = _comparative_study_path(relative_path)
    _require_digest(path, expected_sha256, label=label)
    return path, path.read_text(encoding="utf-8")


def _comparative_status_label(status: str) -> str:
    return {
        "not_available": "Cross-case comparison has not been installed",
        "blocked": "Cross-case comparison stopped with a recorded failure",
        "accepted": "Audited two-case comparison accepted",
        "source_limited": "Audited comparison accepted within unequal source limits",
    }[status]


def load_revolution_comparative_study_view() -> RevolutionComparativeStudyView:
    """Replay the exact accepted Plan 042 comparison and its two-call custody."""

    manifest_path = REVOLUTION_COMPARATIVE_STUDY_ROOT / "manifest.json"
    if not manifest_path.is_file():
        return RevolutionComparativeStudyView(
            schema_version="revolution-comparative-study-workbench-view/v1",
            status="not_available",
            status_label=_comparative_status_label("not_available"),
        )
    _require_digest(
        manifest_path,
        EXPECTED_REVOLUTION_COMPARATIVE_MANIFEST_SHA256,
        label="accepted comparative-study manifest",
    )
    manifest = RevolutionComparativeStudyManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if Path(manifest.case_trace_manifest.path).resolve() != (
        REVOLUTION_CASE_TRACE_ROOT / "manifest.json"
    ).resolve():
        raise ValueError("comparative study points to an unexpected CaseTrace set")
    if manifest.case_trace_manifest.sha256 != EXPECTED_REVOLUTION_CASE_TRACE_MANIFEST_SHA256:
        raise ValueError("comparative study CaseTrace identity drift")
    _require_digest(
        REVOLUTION_CASE_TRACE_ROOT / "manifest.json",
        manifest.case_trace_manifest.sha256,
        label="comparative-study CaseTrace manifest",
    )
    if manifest.lifecycle == "blocked":
        return RevolutionComparativeStudyView(
            schema_version="revolution-comparative-study-workbench-view/v1",
            status="blocked",
            status_label=_comparative_status_label("blocked"),
            failure=manifest.failure,
        )
    if manifest.lifecycle not in {"accepted", "source_limited"}:
        raise ValueError(f"comparative-study manifest is not terminal: {manifest.lifecycle}")
    if (
        manifest.proposal is None
        or manifest.terminal_audit is None
        or manifest.comparative_study is None
        or manifest.completed_at is None
    ):
        raise ValueError("completed comparative study lacks terminal artifacts")
    assert manifest.observed_run_id is not None
    assert manifest.source_revision is not None
    assert manifest.revision is not None

    design_path, design_json = _load_comparative_ref(
        relative_path=manifest.design.path,
        expected_sha256=manifest.design.sha256,
        label="comparative-study design",
    )
    proposal_path, proposal_json = _load_comparative_ref(
        relative_path=manifest.proposal.path,
        expected_sha256=manifest.proposal.sha256,
        label="comparative-study proposal",
    )
    audit_path, audit_json = _load_comparative_ref(
        relative_path=manifest.terminal_audit.path,
        expected_sha256=manifest.terminal_audit.sha256,
        label="comparative-study terminal audit",
    )
    study_path, study_json = _load_comparative_ref(
        relative_path=manifest.comparative_study.path,
        expected_sha256=manifest.comparative_study.sha256,
        label="accepted comparative study",
    )
    design = ComparativeStudyDesign.model_validate_json(design_json)
    proposal = ComparativeStudyProposal.model_validate_json(proposal_json)
    audit = ComparativeStudyAudit.model_validate_json(audit_json)
    study = ComparativeStudy.model_validate_json(study_json)

    case_trace_view = load_revolution_case_trace_view()
    if case_trace_view.design is None or len(case_trace_view.cases) != 2:
        raise ValueError("comparative study lacks two replayed CaseTrace inputs")
    traces = [item.trace for item in case_trace_view.cases]
    proposal = validate_comparative_proposal(
        proposal,
        design=design,
        accepted_design=case_trace_view.design,
        traces=traces,
    )
    audit = validate_comparative_audit(audit, proposal=proposal)
    replayed_study = materialize_comparative_study(
        design=design,
        proposal=proposal,
        audit=audit,
        traces=traces,
    )
    if study != replayed_study or study.lifecycle != manifest.lifecycle:
        raise ValueError("accepted comparative study does not replay from proposal and audit")

    trace_summary_path = REVOLUTION_COMPARATIVE_STUDY_ROOT / "trace_summary.json"
    observed_run_path = REVOLUTION_COMPARATIVE_STUDY_ROOT / "observed_run.json"
    trace_summary = json.loads(trace_summary_path.read_text(encoding="utf-8"))
    observed_run = json.loads(observed_run_path.read_text(encoding="utf-8"))
    timeline = trace_summary.get("timeline")
    if (
        trace_summary.get("trace_id") != manifest.trace_id
        or trace_summary.get("llm_calls") != 2
        or trace_summary.get("llm_errors") != 0
        or not isinstance(timeline, list)
        or len(timeline) != 2
        or any(item.get("error") is not None for item in timeline)
    ):
        raise ValueError("comparative-study trace summary is incomplete")
    if (
        observed_run.get("run_id") != manifest.observed_run_id
        or observed_run.get("root_trace_id") != manifest.trace_id
        or observed_run.get("status") != "completed"
        or observed_run.get("linked_call_count") != 2
        or observed_run.get("requested_model") != manifest.model
        or observed_run.get("reasoning_effort") != manifest.reasoning_effort
    ):
        raise ValueError("comparative-study observed-run receipt drift")

    artifact_specs: list[
        tuple[
            Literal[
                "manifest",
                "comparison_design",
                "proposal",
                "terminal_audit",
                "comparative_study",
            ],
            str,
            Path,
        ]
    ] = [
        ("manifest", "Comparison manifest", manifest_path),
        ("comparison_design", "Bound comparison design", design_path),
        ("proposal", "Integrated comparison proposal", proposal_path),
        ("terminal_audit", "Independent terminal audit", audit_path),
        ("comparative_study", "Accepted comparative study", study_path),
    ]
    artifacts = [
        RevolutionComparativeArtifactReceipt(
            artifact_id=artifact_id,
            label=label,
            path=(
                "data://revolution_study/v1/comparative_studies/plan042_v1/"
                f"{path.name}"
            ),
            sha256=_sha256(path),
            api_path=f"/api/revolution-study/comparative-study/artifacts/{artifact_id}",
        )
        for artifact_id, label, path in artifact_specs
    ]
    receipt = RevolutionComparativeRunReceipt(
        observed_run_id=manifest.observed_run_id,
        observed_run_status=observed_run["status"],
        trace_id=manifest.trace_id,
        model=manifest.model,
        reasoning_effort=manifest.reasoning_effort,
        semantic_call_count=2,
        total_tokens=trace_summary["total_tokens"],
        total_cost_usd=trace_summary["total_cost"],
        total_latency_s=sum(item["latency_s"] for item in timeline),
        llm_errors=trace_summary["llm_errors"],
        source_revision=manifest.source_revision,
        revision=manifest.revision,
        completed_at=manifest.completed_at.isoformat(),
    )
    return RevolutionComparativeStudyView(
        schema_version="revolution-comparative-study-workbench-view/v1",
        status=manifest.lifecycle,
        status_label=_comparative_status_label(manifest.lifecycle),
        study=study,
        audit=audit,
        artifacts=artifacts,
        run_receipt=receipt,
    )


def load_revolution_comparative_artifact(
    artifact_id: str,
) -> (
    RevolutionComparativeStudyManifest
    | ComparativeStudyDesign
    | ComparativeStudyProposal
    | ComparativeStudyAudit
    | ComparativeStudy
):
    """Return one exact Plan 042 artifact after validating the full comparison."""

    load_revolution_comparative_study_view()
    manifest = RevolutionComparativeStudyManifest.model_validate_json(
        (REVOLUTION_COMPARATIVE_STUDY_ROOT / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    if artifact_id == "manifest":
        return manifest
    if artifact_id == "comparison_design":
        return ComparativeStudyDesign.model_validate_json(
            _comparative_study_path(manifest.design.path).read_text(encoding="utf-8")
        )
    if artifact_id == "proposal" and manifest.proposal is not None:
        return ComparativeStudyProposal.model_validate_json(
            _comparative_study_path(manifest.proposal.path).read_text(encoding="utf-8")
        )
    if artifact_id == "terminal_audit" and manifest.terminal_audit is not None:
        return ComparativeStudyAudit.model_validate_json(
            _comparative_study_path(manifest.terminal_audit.path).read_text(
                encoding="utf-8"
            )
        )
    if artifact_id == "comparative_study" and manifest.comparative_study is not None:
        return ComparativeStudy.model_validate_json(
            _comparative_study_path(manifest.comparative_study.path).read_text(
                encoding="utf-8"
            )
        )
    raise KeyError(f"unknown revolution comparative-study artifact: {artifact_id}")


def completed_demo_descriptor() -> CompletedDemoDescriptor:
    """Describe the accepted French Revolution demo without changing it."""

    result_path = _resolve_repo_path(DEFAULT_RESULT)
    report_path = _resolve_repo_path(DEFAULT_REPORT)
    available = result_path.is_file() and report_path.is_file()
    return CompletedDemoDescriptor(
        available=available,
        title="What best explains Napoleon's 18 Brumaire coup?",
        description=(
            "Three rival explanations were frozen before 82 evidence records from "
            "seven source groups were evaluated. The personalist-military account "
            "ranks first, but only as a fragile comparative lead; most causal "
            "transitions remain contested or unresolved."
        ),
        result_path=DEFAULT_RESULT,
        report_path=DEFAULT_REPORT,
        result_sha256=_sha256(result_path) if available else None,
        report_sha256=_sha256(report_path) if available else None,
    )


def load_revolution_case_depth_references(
    study: RevolutionNCaseStudy | None = None,
) -> list[RevolutionCaseDepthReferenceView]:
    """Expose depth exemplars without treating them as completed selected cases."""

    ncase = study or load_revolution_ncase_study()
    selected_case = next(
        (item for item in ncase.cases if item.case_id == FRENCH_REVOLUTION_CASE_ID),
        None,
    )
    if selected_case is None or selected_case.episode_name != "French Revolution":
        raise ValueError("accepted French Revolution case binding is unavailable")

    demo = completed_demo_descriptor()
    if not demo.available or demo.result_sha256 is None or demo.report_sha256 is None:
        raise ValueError("accepted 18 Brumaire full case study is unavailable")
    if not BRUMAIRE_EXPORT.is_file():
        raise ValueError("accepted Brumaire workbench export is unavailable")
    export = json.loads(BRUMAIRE_EXPORT.read_text(encoding="utf-8"))
    if export.get("schema_version") != "pt_export_v2":
        raise ValueError("Brumaire workbench export is not pt_export_v2")
    provenance = export.get("artifact_provenance", {})
    if provenance.get("result_json_sha256") != demo.result_sha256:
        raise ValueError("Brumaire result/export identity drift")
    if provenance.get("report_html_sha256") != demo.report_sha256:
        raise ValueError("Brumaire report/export identity drift")

    hypotheses = [
        item for item in export.get("hypotheses", []) if not item.get("is_residual")
    ]
    prediction_count = sum(
        len(item.get("observable_predictions", [])) for item in hypotheses
    )
    evidence_count = len(export.get("evidence", []))
    source_count = export.get("source_scope", {}).get("coverage", {}).get(
        "source_count"
    )
    if (len(hypotheses), prediction_count, evidence_count, source_count) != (
        3,
        9,
        82,
        7,
    ):
        raise ValueError("Brumaire target-depth reference counts drifted")

    return [
        RevolutionCaseDepthReferenceView(
            schema_version="revolution-case-depth-reference-view/v1",
            case_id=selected_case.case_id,
            episode_name=selected_case.episode_name,
            analysis_id="french-revolution-18-brumaire",
            lifecycle="target_depth_reference",
            study_focus="French Revolution culmination and the 18 Brumaire endpoint",
            research_question=export["research_question"],
            scope_note=(
                "This theory-first study explains the 18 Brumaire coup endpoint. "
                "It demonstrates the required analytical depth but does not answer "
                "the shared ten-case question for the 1789–1799 French Revolution. "
                "The selected French Revolution case now has its own completed, "
                "source-limited full study."
            ),
            hypothesis_count=len(hypotheses),
            observable_prediction_count=prediction_count,
            evidence_record_count=evidence_count,
            source_group_count=source_count,
            mechanism_stage_count=18,
            mechanism_edge_count=18,
            central_limitation=(
                "The military-personalist account has a fragile comparative lead. "
                "Nine mechanism links remain contested or unresolved, and the "
                "leading rank changes under some prior assumptions."
            ),
            result_path=demo.result_path,
            report_path=demo.report_path,
            result_sha256=demo.result_sha256,
            report_sha256=demo.report_sha256,
            export_path=str(BRUMAIRE_EXPORT),
            export_sha256=_sha256(BRUMAIRE_EXPORT),
        )
    ]


def load_revolution_full_case_studies(
    study: RevolutionNCaseStudy | None = None,
) -> list[RevolutionFullCaseStudyView]:
    """Load only catalogued, hash-bound selected full studies for the research UI."""

    payload = json.loads(REVOLUTION_FULL_CASE_CATALOG.read_text(encoding="utf-8"))
    if payload.get("schema_version") != "revolution-full-case-study-catalog/v1":
        raise ValueError("invalid full-case study catalog")
    ncase = study or load_revolution_ncase_study()
    cases = {item.case_id: item for item in ncase.cases}
    result: list[RevolutionFullCaseStudyView] = []
    for item in payload.get("studies", []):
        case_id = item["case_id"]
        case = cases.get(case_id)
        if case is None:
            raise ValueError(f"full-case catalog references unknown case: {case_id}")
        path = _ncase_data_path(item["data_uri"])
        _require_digest(path, item["file_sha256"], label=f"full case {case_id}")
        full_case = FullCaseStudy.model_validate_json(path.read_text(encoding="utf-8"))
        if full_case.proposal.case_id != case_id:
            raise ValueError(f"full-case catalog identity drift: {case_id}")
        result.append(
            RevolutionFullCaseStudyView(
                case_id=case_id,
                episode_name=case.episode_name,
                lifecycle=full_case.lifecycle,
                research_question=full_case.proposal.research_question,
                conclusion=full_case.proposal.conclusion.answer,
                full_case_path=item["data_uri"],
                full_case_sha256=item["file_sha256"],
                api_path=f"/api/revolution-study/ncase/full-cases/{case_id}",
            )
        )
    if len(result) != 10 or len({item.case_id for item in result}) != len(result):
        raise ValueError("full-case catalog must retain exactly ten distinct completed studies")
    return result


def accepted_analysis_descriptors() -> list[AcceptedAnalysisDescriptor]:
    """Describe immutable reference analyses explicitly exposed to the UI."""

    french = completed_demo_descriptor()
    russian_result = (RUSSIAN_DEMO_ROOT / "result.json").resolve()
    russian_report = (RUSSIAN_DEMO_ROOT / "report_plan027.html").resolve()
    russian_available = russian_result.is_file() and russian_report.is_file()
    return [
        AcceptedAnalysisDescriptor(
            analysis_id="french-revolution-18-brumaire",
            example_status="accepted_confirmatory",
            walkthrough=AcceptedAnalysisWalkthrough(
                heading="From question to a qualified conclusion",
                introduction=(
                    "This is the strongest complete example currently available: "
                    "a theory-first analysis in which rival explanations were fixed "
                    "before the case evidence was evaluated."
                ),
                steps=[
                    AcceptedAnalysisWalkthroughStep(
                        label="1 · Question",
                        title="What best explains the success of the coup?",
                        summary=(
                            "The analysis compares civilian constitutional revision, "
                            "Napoleon's conversion of military command into personal "
                            "rule, and crisis-driven closure of republican alternatives."
                        ),
                    ),
                    AcceptedAnalysisWalkthroughStep(
                        label="2 · Design",
                        title="The rivals came before the evidence",
                        summary=(
                            "All three explanations and their observable predictions "
                            "were frozen from declared theory material before the 82 "
                            "case-evidence records were exposed."
                        ),
                    ),
                    AcceptedAnalysisWalkthroughStep(
                        label="3 · Evidence",
                        title="Seven source groups were compared",
                        summary=(
                            "The source packet spans historiography, memoir, legal and "
                            "constitutional texts, proclamations, narrative sources, and "
                            "transcribed archival material. Dependence and source gaps "
                            "remain visible rather than being counted away."
                        ),
                    ),
                    AcceptedAnalysisWalkthroughStep(
                        label="4 · Finding",
                        title="The military-personalist account leads, but weakly",
                        summary=(
                            "Armed preparation, expulsion of representatives, and the "
                            "later concentration of executive authority put that account "
                            "first. The formal verdict remains indeterminate and fragile, "
                            "not a probability or proof of historical truth."
                        ),
                    ),
                    AcceptedAnalysisWalkthroughStep(
                        label="5 · Uncertainty",
                        title="The causal chain is not settled",
                        summary=(
                            "Nine of 18 mechanism links are contested or unresolved; the "
                            "other nine record observed sequence rather than identified "
                            "causation. The leading rank also changes under some prior "
                            "assumptions."
                        ),
                    ),
                    AcceptedAnalysisWalkthroughStep(
                        label="6 · Next evidence",
                        title="The result produces a concrete research agenda",
                        summary=(
                            "Private correspondence, military orders, Council records, "
                            "and constitutional drafts are the highest-value next sources "
                            "for distinguishing personalist conversion from civilian "
                            "planning and institutional path closure."
                        ),
                    ),
                ],
                report_action="Open the full source-steppable report",
            ),
            **french.model_dump(),
        ),
        AcceptedAnalysisDescriptor(
            analysis_id="russian-revolution-february-1917",
            example_status="diagnostic_exploratory",
            available=russian_available,
            title="Why did the Russian monarchy collapse in February 1917?",
            description=(
                "Diagnostic exploratory supplied-text analysis with a reviewed "
                "8-stage temporal mechanism, source limits, and 81 reviewed claims. "
                "Its neutralized update does not provide confirmatory comparative support."
            ),
            result_path=str(russian_result),
            report_path=str(russian_report),
            result_sha256=_sha256(russian_result) if russian_available else None,
            report_sha256=_sha256(russian_report) if russian_available else None,
        ),
    ]


def recent_run_descriptors(
    store: TraceHostStore, *, limit: int = 20
) -> list[RecentRunDescriptor]:
    """Return compact typed summaries for the most recently updated runs."""

    if limit < 1 or limit > 100:
        raise ValueError("recent run list limit must be between 1 and 100")
    return [
        RecentRunDescriptor.model_validate(
            run.model_dump(
                include={
                    "run_id",
                    "case_name",
                    "status",
                    "current_stage",
                    "created_at",
                    "updated_at",
                    "result_path",
                    "report_path",
                }
            )
        )
        for run in store.list_runs(limit=limit)
    ]


def _is_test_run(run: TraceRun) -> bool:
    """Identify explicit or legacy pytest records without deleting artifacts."""

    if run.run_origin == "test":
        return True
    parts = Path(run.input_path).parts
    return any(part.startswith("pytest-") for part in parts) or "benchmark" in parts


def _analysis_title(run: TraceRun) -> str:
    """Return an explicit title or humanize a legacy case identifier."""

    if run.analysis_title:
        return run.analysis_title
    return run.case_name.replace("_", " ").replace("-", " ").title()


def _legacy_analysis_id(run: TraceRun) -> str:
    """Group legacy runs by their frozen source and question identity."""

    identity = json.dumps(
        {
            "input_path": run.input_path,
            "source_packet_path": run.source_packet_path,
            "research_question": run.research_question,
        },
        sort_keys=True,
    )
    return (
        f"analysis_legacy_{hashlib.sha256(identity.encode('utf-8')).hexdigest()[:16]}"
    )


def analysis_descriptors(
    store: TraceHostStore, *, limit: int = 12
) -> list[AnalysisDescriptor]:
    """Group user runs into outcome-first analyses with nested run history."""

    if limit < 1 or limit > 50:
        raise ValueError("analysis list limit must be between 1 and 50")
    grouped: dict[str, list[TraceRun]] = {}
    for run in store.list_runs(limit=10_000):
        if _is_test_run(run) or run.run_origin == "example":
            continue
        analysis_id = run.analysis_id or _legacy_analysis_id(run)
        grouped.setdefault(analysis_id, []).append(run)

    analyses: list[AnalysisDescriptor] = []
    for analysis_id, runs in grouped.items():
        runs.sort(key=lambda run: run.updated_at, reverse=True)
        latest = runs[0]
        status = {
            "complete": "report_ready",
            "failed": (
                "research_blocked"
                if _is_semantic_research_block(latest)
                else "needs_attention"
            ),
        }.get(latest.status, "in_progress")
        analyses.append(
            AnalysisDescriptor(
                analysis_id=analysis_id,
                title=_analysis_title(latest),
                research_question=latest.research_question,
                status=status,
                current_stage=latest.current_stage,
                created_at=min(run.created_at for run in runs),
                updated_at=latest.updated_at,
                latest_run_id=latest.run_id,
                result_path=latest.result_path,
                report_path=latest.report_path,
                run_count=len(runs),
                is_corpus_analysis=latest.corpus_receipt_path is not None,
                runs=[
                    AnalysisRunDescriptor.model_validate(
                        run.model_dump(
                            include={
                                "run_id",
                                "status",
                                "current_stage",
                                "created_at",
                                "updated_at",
                                "result_path",
                                "report_path",
                            }
                        )
                        | {"is_corpus_run": run.corpus_receipt_path is not None}
                    )
                    for run in runs
                ],
            )
        )
    analyses.sort(key=lambda analysis: analysis.updated_at, reverse=True)
    return analyses[:limit]


def persist_uploaded_document(request: DocumentUploadRequest) -> DocumentUploadResponse:
    """Persist one validated text upload under a unique durable-data path."""

    upload_root = Path(UPLOAD_ROOT).expanduser().resolve()
    upload_root.mkdir(parents=True, exist_ok=True)
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(request.filename).stem).strip(
        "._"
    )
    safe_stem = safe_stem[:80] or "document"
    suffix = Path(request.filename).suffix.lower()
    destination = upload_root / f"{safe_stem}_{uuid4().hex[:12]}{suffix}"
    destination.write_text(request.content, encoding="utf-8")
    return DocumentUploadResponse(
        path=str(destination),
        filename=request.filename,
        characters=len(request.content),
        sha256=_sha256(destination),
    )


def browser_run_payload(
    run: TraceRun, *, deletion_allowed: bool = True
) -> dict[str, Any]:
    """Hide server-local custody paths from browser-created corpus runs."""

    if run.corpus_receipt_path is None:
        return run.model_dump()
    payload = run.model_dump(
        exclude={
            "input_path",
            "source_packet_path",
            "corpus_receipt_path",
            "theories_path",
            "prior_specification_path",
            "output_dir",
        }
    )
    semantic_block = _is_semantic_research_block(run)
    payload["research_status"] = {
        "complete": "accepted",
        "failed": "blocked" if semantic_block else "needs_attention",
    }.get(run.status, "draft")
    payload["semantic_block"] = semantic_block
    payload["deletion_allowed"] = deletion_allowed
    return payload


def _hosted_model_execution_available(
    *,
    invite_token: str,
    model: str | None = None,
    override: bool | None = None,
) -> bool:
    """Require an explicit hosted switch and the selected route's credential."""

    if override is not None:
        return override
    if not invite_token:
        return True
    raw_enabled = os.getenv("PT_HOSTED_MODEL_EXECUTION_ENABLED", "").strip().lower()
    if raw_enabled not in {"", "0", "1", "false", "true"}:
        raise ValueError(
            "PT_HOSTED_MODEL_EXECUTION_ENABLED must be one of 0, 1, false, or true"
        )
    explicitly_enabled = raw_enabled in {"1", "true"}
    selected_model = (model or HOSTED_DEFAULT_MODEL).strip().lower()
    if selected_model.startswith("openrouter/"):
        key_names: tuple[str, ...] = (
            "OPENROUTER_API_KEY",
            "OPENROUTER_API_KEY_2",
            "OPENROUTER_API_KEYS",
        )
    elif selected_model.startswith("gemini/"):
        key_names = (
            "GEMINI_API_KEY",
            "GEMINI_API_KEY_2",
            "GOOGLE_AI_STUDIO_KEY",
            "GOOGLE_API_KEY",
        )
    elif selected_model.startswith("gpt-") or selected_model.startswith("openai/"):
        key_names = ("OPENAI_API_KEY",)
    elif selected_model.startswith("deepseek/"):
        key_names = ("DEEPSEEK_API_KEY",)
    elif selected_model.startswith("xai/"):
        key_names = ("XAI_API_KEY",)
    else:
        key_names = ()
    provider_key_present = any(os.getenv(name, "").strip() for name in key_names)
    return explicitly_enabled and provider_key_present


def _review_target_snapshot(
    request: ResearcherFeedbackRequest,
    *,
    store: TraceHostStore,
    protected_run_ids: set[str],
) -> dict[str, Any]:
    """Freeze the exact inspectable target reviewed by the researcher."""

    if request.target_type == "ten_case_study":
        return {
            "target_type": request.target_type,
            "study": load_revolution_ncase_study().model_dump(mode="json"),
            "comparison": load_revolution_ncase_comparative_study().model_dump(
                mode="json"
            ),
            "full_case_studies": [
                item.model_dump(mode="json")
                for item in load_revolution_full_case_studies()
            ],
        }

    run = store.get_run(request.run_id or "")
    run_dir = Path(run.output_dir).expanduser().resolve()
    views: dict[str, Any] = {}
    for stage_id in (
        "extract",
        "test",
        "discriminator_audit",
        "update",
        "synthesize",
        "refine",
    ):
        stage = next((item for item in run.stages if item.stage_id == stage_id), None)
        if stage is None or stage.status != "complete":
            continue
        payload = build_view_payload(run_dir, stage_id)
        if payload is None:
            raise ValueError(f"completed review stage has no view payload: {stage_id}")
        views[stage_id] = payload.model_dump(mode="json")
    corpus = None
    if run.corpus_receipt_path is not None:
        receipt = json.loads(Path(run.corpus_receipt_path).read_bytes())
        corpus_id = str(receipt.get("corpus_id") or "")
        corpus = load_corpus_artifacts(
            corpus_id, corpus_root=UPLOAD_ROOT / "corpora"
        ).public_response().model_dump(mode="json")
    report_sha256 = None
    if run.report_path and Path(run.report_path).is_file():
        report_sha256 = _sha256(Path(run.report_path))
    return {
        "target_type": request.target_type,
        "run": browser_run_payload(
            run, deletion_allowed=run.run_id not in protected_run_ids
        ),
        "corpus": corpus,
        "stage_views": views,
        "report_sha256": report_sha256,
    }


def persist_research_review(
    request: ResearcherFeedbackRequest,
    *,
    store: TraceHostStore,
    feedback_root: Path,
    protected_run_ids: set[str],
) -> ResearchReviewBundle:
    """Persist one immutable review and a self-contained target snapshot."""

    target_snapshot = _review_target_snapshot(
        request, store=store, protected_run_ids=protected_run_ids
    )
    target_sha256 = hashlib.sha256(
        json.dumps(
            target_snapshot,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        ).encode("utf-8")
    ).hexdigest()
    review_id = f"review_{uuid4().hex[:24]}"
    review = ResearcherFeedbackRecord(
        review_id=review_id,
        created_at=_utcnow(),
        target_snapshot_sha256=target_sha256,
        feedback=request,
    )
    bundle = ResearchReviewBundle(
        review=review,
        target_snapshot=target_snapshot,
        reproducibility={
            "workbench_template_sha256": _sha256(
                REPO_ROOT / "pt" / "templates" / "workbench.html"
            ),
            "target_snapshot_sha256": target_sha256,
            "generated_at": review.created_at,
            "non_claims": [
                "This packet records one review; it does not establish historical truth.",
                "A researcher assessment is feedback, not calibration of model scores.",
            ],
        },
    )
    root = feedback_root.expanduser().resolve()
    review_dir = root / review_id
    review_dir.mkdir(parents=True, exist_ok=False)
    try:
        (review_dir / "review.json").write_text(
            review.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        (review_dir / "review_bundle.json").write_text(
            bundle.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
    except Exception:
        shutil.rmtree(review_dir)
        raise
    return bundle


def load_research_review_bundle(
    review_id: str, *, feedback_root: Path
) -> ResearchReviewBundle:
    """Load one exact review bundle by opaque identifier."""

    if not re.fullmatch(r"review_[a-f0-9]{24}", review_id):
        raise ValueError("invalid review id")
    path = feedback_root.expanduser().resolve() / review_id / "review_bundle.json"
    if not path.is_file():
        raise ValueError(f"review bundle not found: {review_id}")
    return ResearchReviewBundle.model_validate_json(path.read_text(encoding="utf-8"))


def _is_semantic_research_block(run: TraceRun) -> bool:
    """Distinguish a conservative audit stop from a technical run failure."""

    failed_stage = next(
        (stage for stage in run.stages if stage.status == "failed"), None
    )
    return bool(
        failed_stage
        and failed_stage.error
        and failed_stage.error.startswith("MechanismAuditBlockedError:")
    )


def build_app_payload(
    *,
    result_path: str,
    source_packet_path: str | None,
    max_targets: int,
    retrieve: bool,
    top_k: int = 3,
    queries_per_target: int = 1,
    output_path: str | None = None,
) -> dict[str, Any]:
    """Build the acquisition payload, optionally with live retrieval hits."""

    result = load_process_result(_resolve_repo_path(result_path))
    packet = load_packet_for_result(
        _resolve_repo_path(source_packet_path) if source_packet_path else None,
        result,
        repo_root=REPO_ROOT,
    )
    plan = build_acquisition_plan(result, source_packet=packet, max_targets=max_targets)
    payload: dict[str, Any] = {"plan": plan.model_dump()}
    if packet is not None:
        payload["design_state"] = build_source_design_state(
            result,
            source_packet=packet,
            max_targets=max_targets,
        ).model_dump()
    if retrieve:
        payload["retrieval"] = retrieve_for_plan(
            plan,
            providers=available_retrieval_providers(),
            top_k=top_k,
            queries_per_target=queries_per_target,
            cache_dir=RETRIEVAL_CACHE_ROOT,
        )
    if output_path:
        resolved_output = _resolve_repo_path(output_path)
        resolved_output.parent.mkdir(parents=True, exist_ok=True)
        resolved_output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        payload["output_path"] = str(resolved_output.relative_to(REPO_ROOT))
    return payload


def make_handler(
    *,
    enforce_runtime_binding: bool = False,
    run_root: Path | None = None,
    hosted_invite_token: str | None = None,
    protected_run_ids: set[str] | None = None,
    model_execution_available: bool | None = None,
    feedback_root: Path | None = None,
) -> type[BaseHTTPRequestHandler]:
    """Create a request handler bound to the current repository root."""

    effective_run_root = (run_root or RUN_ROOT).expanduser().resolve()
    effective_corpus_root = (UPLOAD_ROOT / "corpora").expanduser().resolve()
    invite_token = (
        hosted_invite_token
        if hosted_invite_token is not None
        else os.getenv("PT_HOSTED_INVITE_TOKEN", "")
    )
    effective_protected_run_ids = set(
        protected_run_ids
        if protected_run_ids is not None
        else filter(
            None,
            (
                item.strip()
                for item in os.getenv("PT_HOSTED_PROTECTED_RUN_IDS", "").split(",")
            ),
        )
    )
    invalid_protected_run_ids = sorted(
        run_id
        for run_id in effective_protected_run_ids
        if not re.fullmatch(r"run_\d{8}_\d{6}_[a-f0-9]{4}", run_id)
    )
    if invalid_protected_run_ids:
        raise ValueError(
            "invalid protected hosted run id(s): "
            + ", ".join(invalid_protected_run_ids)
        )
    effective_model_execution_available = _hosted_model_execution_available(
        invite_token=invite_token, override=model_execution_available
    )
    effective_feedback_root = (
        feedback_root or RESEARCHER_FEEDBACK_ROOT
    ).expanduser().resolve()
    store = TraceHostStore(
        REPO_ROOT,
        output_root=effective_run_root,
        enforce_runtime_binding=enforce_runtime_binding,
    )
    acquisition_store = AcquisitionSessionStore(
        REPO_ROOT,
        output_root=ACQUISITION_ROOT,
        allowed_input_roots=[DEMO_ROOT, effective_run_root, ACQUISITION_ROOT],
    )
    stage_guides = build_stage_guides()
    acquisition_jobs: dict[str, str] = {}
    acquisition_jobs_lock = threading.Lock()
    trace_jobs: set[str] = set()
    trace_jobs_lock = threading.Lock()

    def public_run_payload(run: TraceRun) -> dict[str, Any]:
        return browser_run_payload(
            run, deletion_allowed=run.run_id not in effective_protected_run_ids
        )

    def require_idle_session(session_id: str) -> None:
        with acquisition_jobs_lock:
            active_job = acquisition_jobs.get(session_id)
            if active_job is not None:
                raise ValueError(f"{active_job} is already running for this session")

    def require_model_execution(*models: str | None) -> None:
        selected_models = tuple(model for model in models if model) or (
            HOSTED_DEFAULT_MODEL,
        )
        if not all(
            _hosted_model_execution_available(
                invite_token=invite_token,
                model=model,
                override=model_execution_available,
            )
            for model in selected_models
        ):
            raise ValueError(
                "hosted model execution is temporarily unavailable for the "
                "selected route; completed studies and retained evidence remain "
                "available for inspection"
            )

    def run_retrieval_job(session_id: str, kwargs: dict[str, Any]) -> None:
        try:
            acquisition_store.retrieve_action(session_id, **kwargs)
        except Exception as exc:
            acquisition_store.record_background_failure(
                session_id, operation="retrieval", error=exc
            )
        finally:
            with acquisition_jobs_lock:
                if acquisition_jobs.get(session_id) == "retrieval":
                    acquisition_jobs.pop(session_id)

    def run_evaluation_job(session_id: str, kwargs: dict[str, Any]) -> None:
        try:
            acquisition_store.evaluate(session_id, **kwargs)
        except Exception as exc:
            acquisition_store.record_background_failure(
                session_id, operation="evaluation", error=exc
            )
        finally:
            with acquisition_jobs_lock:
                if acquisition_jobs.get(session_id) == "evaluation":
                    acquisition_jobs.pop(session_id)

    def run_corpus_trace_job(run_id: str) -> None:
        """Advance one hosted corpus run through its durable stages.

        Each completed stage is checkpointed by ``run_stage``. A failure is
        persisted there too, and this worker stops rather than retrying a
        potentially paid model call.
        """

        try:
            while True:
                run = store.get_run(run_id)
                if run.status == "complete":
                    return
                if run.status not in {"ready", "failed"}:
                    return
                stage_id = run.current_stage
                if stage_id not in stage_guides:
                    return
                store.run_stage(
                    run_id,
                    stage_id,  # type: ignore[arg-type]  # stage_guides already validated stage_id above
                    force=run.status == "failed",
                )
        finally:
            with trace_jobs_lock:
                trace_jobs.discard(run_id)

    class WorkbenchHandler(BaseHTTPRequestHandler):
        server_version = "ProcessTracingWorkbench/0.1"

        def do_HEAD(self) -> None:
            """Return the same headers as GET without emitting a response body."""

            self._head_only = True
            try:
                self.do_GET()
            finally:
                self._head_only = False

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if (
                parsed.path in {"/api/runs", "/api/analyses"}
                or parsed.path.startswith("/api/runs/")
                or parsed.path.startswith("/api/researcher-feedback/")
            ):
                if not self._require_invite():
                    return
            if parsed.path == "/favicon.ico":
                self.send_response(HTTPStatus.NO_CONTENT)
                self.end_headers()
                return
            if parsed.path in {"/", "/index.html"}:
                template = REPO_ROOT / "pt" / "templates" / "workbench.html"
                self._send_bytes(
                    template.read_bytes(), content_type="text/html; charset=utf-8"
                )
                return
            if parsed.path.startswith("/fixtures/"):
                fixture_name = parsed.path.removeprefix("/fixtures/")
                if ".." in fixture_name or "/" in fixture_name:
                    self.send_error(HTTPStatus.BAD_REQUEST)
                    return
                fixture_path = REPO_ROOT / "pt" / "fixtures" / fixture_name
                if not fixture_path.is_file():
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                self._send_bytes(
                    fixture_path.read_bytes(),
                    content_type="application/json; charset=utf-8",
                )
                return
            if parsed.path == "/artifact":
                query = parse_qs(parsed.query)
                try:
                    artifact_path = _resolve_artifact_path(
                        query.get("path", [""])[0], run_root=effective_run_root
                    )
                except Exception:
                    self.send_error(HTTPStatus.BAD_REQUEST)
                    return
                if not artifact_path.is_file():
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                if _artifact_requires_invite(
                    artifact_path, run_root=effective_run_root
                ):
                    if not self._require_invite():
                        return
                content_type = (
                    "text/html; charset=utf-8"
                    if artifact_path.suffix == ".html"
                    else "text/plain; charset=utf-8"
                )
                self._send_bytes(artifact_path.read_bytes(), content_type=content_type)
                return
            if parsed.path == "/api/health":
                self._send_json(
                    {
                        "ok": True,
                        "hosted_max_run_budget": HOSTED_MAX_RUN_BUDGET,
                        "model_execution_available": effective_model_execution_available,
                        "hosted_default_model": HOSTED_DEFAULT_MODEL,
                    }
                )
                return
            if parsed.path == "/api/demo":
                self._send_json(
                    {"ok": True, "demo": completed_demo_descriptor().model_dump()}
                )
                return
            if parsed.path == "/api/accepted-analyses":
                self._send_json(
                    {
                        "ok": True,
                        "analyses": [
                            item.model_dump()
                            for item in accepted_analysis_descriptors()
                        ],
                    }
                )
                return
            if parsed.path == "/api/revolution-study":
                try:
                    study = load_revolution_study_view()
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json({"ok": True, "study": study.model_dump(mode="json")})
                return
            if parsed.path == "/api/revolution-study/ncase":
                try:
                    ncase_study = load_revolution_ncase_study()
                    ncase_comparison = load_revolution_ncase_comparative_study()
                    depth_references = load_revolution_case_depth_references(ncase_study)
                    full_case_studies = load_revolution_full_case_studies(ncase_study)
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {
                        "ok": True,
                        "study": ncase_study.model_dump(mode="json"),
                        "comparison": ncase_comparison.model_dump(mode="json"),
                        "depth_references": [
                            item.model_dump(mode="json")
                            for item in depth_references
                        ],
                        "full_case_studies": [
                            item.model_dump(mode="json") for item in full_case_studies
                        ],
                    }
                )
                return
            if parsed.path == "/api/revolution-study/source-development":
                try:
                    source_development = load_revolution_source_development_view()
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {
                        "ok": True,
                        "source_development": source_development.model_dump(
                            mode="json"
                        ),
                    }
                )
                return
            if parsed.path == "/api/revolution-study/case-traces":
                try:
                    case_traces = load_revolution_case_trace_view()
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {
                        "ok": True,
                        "case_traces": case_traces.model_dump(mode="json"),
                    }
                )
                return
            if parsed.path == "/api/revolution-study/comparative-study":
                try:
                    comparative_study = load_revolution_comparative_study_view()
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {
                        "ok": True,
                        "comparative_study": comparative_study.model_dump(mode="json"),
                    }
                )
                return
            source_parts = [part for part in parsed.path.split("/") if part]
            if len(source_parts) == 5 and source_parts[:4] == [
                "api",
                "revolution-study",
                "ncase",
                "full-cases",
            ]:
                try:
                    full_case_study = next(
                        item
                        for item in load_revolution_full_case_studies()
                        if item.case_id == source_parts[4]
                    )
                    full_case_path = _ncase_data_path(full_case_study.full_case_path)
                    full_case_payload = json.loads(full_case_path.read_text(encoding="utf-8"))
                    full_case = FullCaseStudy.model_validate(full_case_payload)
                    self._send_json(
                        {
                            "ok": True,
                            "study": full_case_study.model_dump(mode="json"),
                            "review": build_full_case_review_view(
                                full_case,
                                source_contexts=_full_case_review_source_contexts(
                                    case_id=source_parts[4], full_case=full_case
                                ),
                                full_case_file_sha256=full_case_study.full_case_sha256,
                            ).model_dump(mode="json"),
                            "full_case": full_case_payload,
                        }
                    )
                except StopIteration:
                    self._send_json(
                        {
                            "ok": False,
                            "error": f"unknown full case: {source_parts[4]}",
                            "error_type": "KeyError",
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                return
            if len(source_parts) == 5 and source_parts[:4] == [
                "api",
                "revolution-study",
                "ncase",
                "cases",
            ]:
                try:
                    episode_name, trace, trace_sha256, design = (
                        load_revolution_ncase_trace(source_parts[4])
                    )
                    source_criticism = _ncase_trace_source_criticism(
                        case_id=source_parts[4], trace=trace
                    )
                    depth_reference = next(
                        (
                            item
                            for item in load_revolution_case_depth_references()
                            if item.case_id == source_parts[4]
                        ),
                        None,
                    )
                    full_case_study_optional = next(
                        (
                            item
                            for item in load_revolution_full_case_studies()
                            if item.case_id == source_parts[4]
                        ),
                        None,
                    )
                except KeyError as exc:
                    self._send_json(
                        {"ok": False, "error": str(exc), "error_type": "KeyError"},
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {
                        "ok": True,
                        "case": {
                            "case_id": source_parts[4],
                            "episode_name": episode_name,
                            "trace": trace.model_dump(mode="json"),
                            "trace_sha256": trace_sha256,
                            "trace_api_path": parsed.path,
                            "source_criticism": [
                                item.model_dump(mode="json")
                                for item in source_criticism
                            ],
                            "depth_reference": (
                                depth_reference.model_dump(mode="json")
                                if depth_reference is not None
                                else None
                            ),
                            "full_case_study": (
                                full_case_study_optional.model_dump(mode="json")
                                if full_case_study_optional is not None
                                else None
                            ),
                        },
                        "design": design.model_dump(mode="json"),
                    }
                )
                return
            if len(source_parts) == 5 and source_parts[:4] == [
                "api",
                "revolution-study",
                "comparative-study",
                "artifacts",
            ]:
                try:
                    comparative_artifact = load_revolution_comparative_artifact(
                        source_parts[4]
                    )
                except KeyError as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {
                        "ok": True,
                        "artifact": comparative_artifact.model_dump(mode="json"),
                    }
                )
                return
            if len(source_parts) == 5 and source_parts[:4] == [
                "api",
                "revolution-study",
                "source-development",
                "artifacts",
            ]:
                try:
                    source_artifact = load_revolution_source_development_artifact(
                        source_parts[4]
                    )
                except KeyError as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {"ok": True, "artifact": source_artifact.model_dump(mode="json")}
                )
                return
            if (
                len(source_parts) == 6
                and source_parts[:4]
                == ["api", "revolution-study", "source-development", "cases"]
                and source_parts[5] == "packet"
            ):
                try:
                    packet = load_revolution_case_source_packet(source_parts[4])
                except KeyError as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {"ok": True, "artifact": packet.model_dump(mode="json")}
                )
                return
            if len(source_parts) == 5 and source_parts[:4] == [
                "api",
                "revolution-study",
                "case-traces",
                "artifacts",
            ]:
                try:
                    trace_artifact = load_revolution_case_trace_artifact(
                        source_parts[4]
                    )
                except KeyError as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {"ok": True, "artifact": trace_artifact.model_dump(mode="json")}
                )
                return
            if len(source_parts) == 5 and source_parts[:4] == [
                "api",
                "revolution-study",
                "case-traces",
                "cases",
            ]:
                try:
                    case_trace = load_revolution_case_trace(source_parts[4])
                except KeyError as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {"ok": True, "artifact": case_trace.model_dump(mode="json")}
                )
                return
            if parsed.path == "/api/evidence-anchors":
                try:
                    comparison = load_evidence_anchor_view()
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {"ok": True, "comparison": comparison.model_dump(mode="json")}
                )
                return
            if parsed.path == "/api/analytic-challenges":
                try:
                    challenge_comparison = load_challenge_variation_view()
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {
                        "ok": True,
                        "comparison": challenge_comparison.model_dump(mode="json"),
                    }
                )
                return
            if parsed.path == "/api/p5-acquisition-intake":
                try:
                    intake = load_p5_acquisition_view()
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json({"ok": True, "intake": intake.model_dump(mode="json")})
                return
            if parsed.path == "/api/runs":
                query = parse_qs(parsed.query)
                try:
                    limit = int(query.get("limit", ["20"])[0])
                    runs = recent_run_descriptors(store, limit=limit)
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                self._send_json(
                    {"ok": True, "runs": [run.model_dump() for run in runs]}
                )
                return
            if parsed.path == "/api/analyses":
                query = parse_qs(parsed.query)
                try:
                    limit = int(query.get("limit", ["12"])[0])
                    analyses = analysis_descriptors(store, limit=limit)
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                self._send_json(
                    {
                        "ok": True,
                        "analyses": [analysis.model_dump() for analysis in analyses],
                    }
                )
                return
            if parsed.path.startswith("/api/researcher-feedback/"):
                review_parts = [part for part in parsed.path.split("/") if part]
                if (
                    len(review_parts) != 4
                    or review_parts[:2] != ["api", "researcher-feedback"]
                    or review_parts[3] != "bundle"
                ):
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                try:
                    bundle = load_research_review_bundle(
                        review_parts[2], feedback_root=effective_feedback_root
                    )
                except Exception as exc:
                    self._send_json(
                        {"ok": False, "error": str(exc)},
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                self._send_json(
                    {"ok": True, "bundle": bundle.model_dump(mode="json")}
                )
                return
            parts = [part for part in parsed.path.split("/") if part]
            if len(parts) == 4 and parts[:3] == [
                "api",
                "revolution-study",
                "artifacts",
            ]:
                try:
                    study_artifact = load_revolution_study_artifact(parts[3])
                except KeyError as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                self._send_json(
                    {"ok": True, "artifact": study_artifact.model_dump(mode="json")}
                )
                return
            if len(parts) == 3 and parts[:2] == ["api", "acquisition-sessions"]:
                try:
                    session = acquisition_store.get_session(parts[2])
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                self._send_json({"ok": True, "session": session.model_dump()})
                return
            if len(parts) == 3 and parts[:2] == ["api", "runs"]:
                try:
                    run = store.get_run(parts[2])
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                self._send_json({"ok": True, "run": public_run_payload(run)})
                return
            if (
                len(parts) == 6
                and parts[:2] == ["api", "runs"]
                and parts[3] == "stages"
                and parts[5] == "artifact"
            ):
                run_id, stage_id = parts[2], parts[4]
                try:
                    run = store.get_run(run_id)
                except Exception as exc:
                    self._send_json(
                        {"ok": False, "error": str(exc)}, status=HTTPStatus.NOT_FOUND
                    )
                    return
                run_dir = Path(run.output_dir).expanduser()
                if not run_dir.is_absolute():
                    run_dir = REPO_ROOT / run_dir
                try:
                    payload = build_view_payload(run_dir, stage_id)
                except Exception as exc:
                    self._send_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "error_type": exc.__class__.__name__,
                        },
                        status=HTTPStatus.INTERNAL_SERVER_ERROR,
                    )
                    return
                if payload is None:
                    self._send_json(
                        {
                            "ok": False,
                            "error": f"no view renderer for stage: {stage_id}",
                        },
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                self._send_json(
                    {"ok": True, "stage_id": stage_id, "payload": payload.model_dump()}
                )
                return
            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if self.path.startswith("/api/") and not self._require_invite():
                return
            try:
                request = self._read_json()
                if self.path == "/api/runs":
                    request.setdefault("model", HOSTED_DEFAULT_MODEL)
                    require_model_execution(
                        request.get("model"),
                        request.get("prediction_audit_model"),
                        request.get("mechanism_audit_model"),
                        request.get("partition_repair_model"),
                        request.get("grounding_repair_model"),
                    )
                    payload = {
                        "ok": True,
                        "run": store.create_run(
                            TraceRunRequest.model_validate(request)
                        ).model_dump(),
                    }
                elif self.path == "/api/corpora":
                    corpus = persist_corpus(
                        CorpusIntakeRequest.model_validate(request),
                        corpus_root=UPLOAD_ROOT / "corpora",
                    )
                    payload = {
                        "ok": True,
                        "corpus": corpus.public_response().model_dump(),
                    }
                elif self.path == "/api/corpus-runs":
                    request.setdefault("model", HOSTED_DEFAULT_MODEL)
                    require_model_execution(
                        request.get("model"),
                        request.get("prediction_audit_model"),
                        request.get("mechanism_audit_model"),
                        request.get("partition_repair_model"),
                        request.get("grounding_repair_model"),
                    )
                    corpus_run = CorpusRunRequest.model_validate(request)
                    if corpus_run.max_budget > HOSTED_MAX_RUN_BUDGET:
                        raise ValueError(
                            "requested budget exceeds the hosted run cap of "
                            f"${HOSTED_MAX_RUN_BUDGET:.2f}"
                        )
                    corpus = load_corpus_artifacts(
                        corpus_run.corpus_id,
                        corpus_root=UPLOAD_ROOT / "corpora",
                    )
                    run = store.create_run(corpus_run.to_trace_request(corpus))
                    payload = {
                        "ok": True,
                        "run": public_run_payload(run),
                        "corpus": corpus.public_response().model_dump(),
                    }
                elif self.path == "/api/uploads":
                    upload = persist_uploaded_document(
                        DocumentUploadRequest.model_validate(request)
                    )
                    payload = {"ok": True, "upload": upload.model_dump()}
                elif self.path == "/api/acquisition-sessions":
                    session = acquisition_store.create_session(
                        result_path=str(request.get("result_path") or DEFAULT_RESULT),
                        source_packet_path=str(
                            request.get("source_packet_path") or DEFAULT_SOURCE_PACKET
                        ),
                        max_targets=int(request.get("max_targets") or 8),
                    )
                    payload = {"ok": True, "session": session.model_dump()}
                elif self.path in {"/api/acquisition-plan", "/api/enrich"}:
                    if self.path == "/api/enrich":
                        require_model_execution()
                    payload = {
                        "ok": True,
                        **build_app_payload(
                            result_path=str(
                                request.get("result_path") or DEFAULT_RESULT
                            ),
                            source_packet_path=str(
                                request.get("source_packet_path")
                                or DEFAULT_SOURCE_PACKET
                            ),
                            max_targets=int(request.get("max_targets") or 8),
                            retrieve=self.path == "/api/enrich",
                            top_k=int(request.get("top_k") or 3),
                            queries_per_target=int(
                                request.get("queries_per_target") or 1
                            ),
                            output_path=str(
                                request.get("output_path") or DEFAULT_OUTPUT
                            )
                            if self.path == "/api/enrich"
                            else None,
                        ),
                    }
                else:
                    parts = [part for part in self.path.split("/") if part]
                    if (
                        len(parts) == 4
                        and parts[:2] == ["api", "acquisition-sessions"]
                        and parts[3] == "retrieve"
                    ):
                        session_id = parts[2]
                        require_model_execution()
                        session = acquisition_store.get_session(session_id)
                        action_id = str(request.get("action_id") or "")
                        if action_id not in {
                            target.target_id for target in session.plan.targets
                        }:
                            raise ValueError(f"unknown acquisition action: {action_id}")
                        top_k = int(request.get("top_k") or 3)
                        queries_per_action = int(request.get("queries_per_action") or 1)
                        if top_k < 1 or top_k > 50:
                            raise ValueError("top_k must be between 1 and 50")
                        if queries_per_action < 1:
                            raise ValueError("queries_per_action must be >= 1")
                        with acquisition_jobs_lock:
                            active_job = acquisition_jobs.get(session_id)
                            if active_job is not None:
                                raise ValueError(
                                    f"{active_job} is already running for this session"
                                )
                            if session.status == "retrieving":
                                raise ValueError(
                                    "retrieval is already running for this session"
                                )
                            if session.status in {"evaluating", "evaluated"}:
                                raise ValueError(
                                    f"cannot start retrieval while session is {session.status}"
                                )
                            acquisition_jobs[session_id] = "retrieval"
                        kwargs = {
                            "action_id": action_id,
                            "providers": request.get("providers"),
                            "top_k": top_k,
                            "queries_per_action": queries_per_action,
                            "timeout_seconds": float(
                                request.get("timeout_seconds") or 20.0
                            ),
                        }
                        thread = threading.Thread(
                            target=run_retrieval_job,
                            args=(session_id, kwargs),
                            daemon=True,
                            name=f"pt-retrieval-{session_id}",
                        )
                        try:
                            thread.start()
                        except Exception:
                            with acquisition_jobs_lock:
                                acquisition_jobs.pop(session_id, None)
                            raise
                        payload = {
                            "ok": True,
                            "session_id": session_id,
                            "status": "queued",
                        }
                    elif (
                        len(parts) == 5
                        and parts[:2] == ["api", "acquisition-sessions"]
                        and parts[3:] == ["candidates", "carry-forward"]
                    ):
                        carry_request = CandidateCarryForwardRequest.model_validate(
                            request
                        )
                        require_idle_session(parts[2])
                        session = acquisition_store.carry_forward_candidate(
                            parts[2],
                            source_session_id=carry_request.source_session_id,
                            source_candidate_id=carry_request.source_candidate_id,
                        )
                        payload = {"ok": True, "session": session.model_dump()}
                    elif (
                        len(parts) == 4
                        and parts[:2] == ["api", "acquisition-sessions"]
                        and parts[3] == "reviews"
                    ):
                        require_idle_session(parts[2])
                        session = acquisition_store.review_candidate(
                            parts[2],
                            CandidateReviewRequest.model_validate(request),
                        )
                        payload = {"ok": True, "session": session.model_dump()}
                    elif (
                        len(parts) == 4
                        and parts[:2] == ["api", "acquisition-sessions"]
                        and parts[3] == "evaluate"
                    ):
                        session_id = parts[2]
                        require_model_execution()
                        session = acquisition_store.get_session(session_id)
                        if not session.admissions:
                            raise ValueError(
                                "evaluation requires at least one admitted source"
                            )
                        raw_audit_attempts = request.get("discriminator_audit_attempts")
                        audit_attempts = int(
                            raw_audit_attempts if raw_audit_attempts is not None else 0
                        )
                        if audit_attempts < 0:
                            raise ValueError(
                                "discriminator_audit_attempts must be >= 0"
                            )
                        max_budget = (
                            float(request["max_budget"])
                            if request.get("max_budget") is not None
                            else None
                        )
                        with acquisition_jobs_lock:
                            active_job = acquisition_jobs.get(session_id)
                            if active_job is not None:
                                raise ValueError(
                                    f"{active_job} is already running for this session"
                                )
                            if session.status == "evaluating":
                                raise ValueError(
                                    "evaluation is already running for this session"
                                )
                            if session.status == "evaluated":
                                raise ValueError(
                                    "session has already been evaluated; freeze a new session"
                                )
                            acquisition_jobs[session_id] = "evaluation"
                        kwargs = {
                            "admitted_source_ids": request.get("admitted_source_ids"),
                            "model": request.get("model"),
                            "discriminator_audit_model": request.get(
                                "discriminator_audit_model"
                            ),
                            "discriminator_audit_attempts": audit_attempts,
                            "max_budget": max_budget,
                        }
                        thread = threading.Thread(
                            target=run_evaluation_job,
                            args=(session_id, kwargs),
                            daemon=True,
                            name=f"pt-evaluation-{session_id}",
                        )
                        try:
                            thread.start()
                        except Exception:
                            with acquisition_jobs_lock:
                                acquisition_jobs.pop(session_id, None)
                            raise
                        payload = {
                            "ok": True,
                            "session_id": session_id,
                            "status": "queued",
                        }
                    elif (
                        len(parts) == 6
                        and parts[:2] == ["api", "runs"]
                        and parts[3] == "stages"
                        and parts[5] == "run"
                    ):
                        stage_id = parts[4]
                        require_model_execution()
                        if stage_id not in stage_guides:
                            raise ValueError(f"unknown stage: {stage_id}")
                        if parts[2] in effective_protected_run_ids:
                            raise ValueError(
                                "installed demonstration runs are read-only and cannot be rerun"
                            )
                        stage_run = store.get_run(parts[2])
                        if _is_semantic_research_block(stage_run):
                            raise ValueError(
                                "this research result is semantically blocked; inspect "
                                "the retained evidence instead of retrying the rejected "
                                "stage"
                            )
                        payload = store.run_stage(
                            parts[2],
                            stage_id,  # type: ignore[arg-type]
                            force=bool(request.get("force") or False),
                        )
                    elif (
                        len(parts) == 4
                        and parts[:2] == ["api", "runs"]
                        and parts[3] == "background"
                    ):
                        run_id = parts[2]
                        require_model_execution()
                        run = store.get_run(run_id)
                        if run_id in effective_protected_run_ids:
                            raise ValueError(
                                "installed demonstration runs are read-only and cannot be rerun"
                            )
                        if run.corpus_receipt_path is None:
                            raise ValueError(
                                "background execution is reserved for hosted corpus runs"
                            )
                        if run.status == "complete":
                            payload = {
                                "ok": True,
                                "run": public_run_payload(run),
                                "status": "complete",
                            }
                        elif run.status == "failed" and _is_semantic_research_block(
                            run
                        ):
                            raise ValueError(
                                "this research result is semantically blocked; inspect "
                                "the retained evidence instead of retrying the rejected "
                                "stage"
                            )
                        elif run.status not in {"ready", "failed"}:
                            raise ValueError(
                                "run is not ready to start; reopen it to inspect its "
                                f"persisted {run.status} state"
                            )
                        else:
                            with trace_jobs_lock:
                                if run_id in trace_jobs:
                                    raise ValueError(
                                        "a background analysis is already running for this corpus"
                                    )
                                trace_jobs.add(run_id)
                            thread = threading.Thread(
                                target=run_corpus_trace_job,
                                args=(run_id,),
                                daemon=True,
                                name=f"pt-corpus-run-{run_id}",
                            )
                            try:
                                thread.start()
                            except Exception:
                                with trace_jobs_lock:
                                    trace_jobs.discard(run_id)
                                raise
                            payload = {
                                "ok": True,
                                "run": public_run_payload(run),
                                "status": "queued",
                            }
                    elif self.path == "/api/researcher-feedback":
                        bundle = persist_research_review(
                            ResearcherFeedbackRequest.model_validate(request),
                            store=store,
                            feedback_root=effective_feedback_root,
                            protected_run_ids=effective_protected_run_ids,
                        )
                        payload = {
                            "ok": True,
                            "review": bundle.review.model_dump(mode="json"),
                            "bundle_api_path": (
                                f"/api/researcher-feedback/"
                                f"{bundle.review.review_id}/bundle"
                            ),
                        }
                    else:
                        self.send_error(HTTPStatus.NOT_FOUND)
                        return
            except Exception as exc:
                self._send_json(
                    {
                        "ok": False,
                        "error": str(exc),
                        "error_type": exc.__class__.__name__,
                    },
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            self._send_json(payload)

        def do_DELETE(self) -> None:
            if not self._require_invite():
                return
            parsed = urlparse(self.path)
            parts = [part for part in parsed.path.split("/") if part]
            if len(parts) != 3 or parts[:2] != ["api", "runs"]:
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            run_id = parts[2]
            if not re.fullmatch(r"run_\d{8}_\d{6}_[a-f0-9]{4}", run_id):
                self._send_json(
                    {"ok": False, "error": "invalid run id"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                with trace_jobs_lock:
                    if run_id in trace_jobs:
                        raise ValueError("cannot delete an analysis while it is running")
                    run = store.get_run(run_id)
                    if run_id in effective_protected_run_ids:
                        raise ValueError(
                            "installed demonstration runs are read-only and cannot be deleted"
                        )
                    run_dir = (effective_run_root / run_id).resolve()
                    if Path(run.output_dir).expanduser().resolve() != run_dir:
                        raise ValueError("run output custody does not match the run id")
                    receipt_path = run_dir / "corpus_receipt.json"
                    corpus_id = None
                    if receipt_path.is_file():
                        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                        corpus_id = receipt.get("corpus_id")
                    shared_corpus = False
                    if corpus_id:
                        for other in store.list_runs(limit=10_000):
                            if other.run_id == run_id:
                                continue
                            other_receipt = (
                                effective_run_root / other.run_id / "corpus_receipt.json"
                            )
                            if other_receipt.is_file():
                                other_payload = json.loads(
                                    other_receipt.read_text(encoding="utf-8")
                                )
                                if other_payload.get("corpus_id") == corpus_id:
                                    shared_corpus = True
                                    break
                    corpus_dir = None
                    if corpus_id and not shared_corpus:
                        corpus_dir = (effective_corpus_root / corpus_id).resolve()
                        if corpus_dir.parent != effective_corpus_root:
                            raise ValueError("corpus deletion target is outside custody")
                    shutil.rmtree(run_dir)
                    corpus_deleted = False
                    if corpus_dir is not None:
                        if corpus_dir.is_dir():
                            shutil.rmtree(corpus_dir)
                            corpus_deleted = True
                self._send_json(
                    {
                        "ok": True,
                        "run_id": run_id,
                        "run_deleted": True,
                        "corpus_id": corpus_id,
                        "corpus_deleted": corpus_deleted,
                        "corpus_retained_for_other_runs": shared_corpus,
                    }
                )
            except Exception as exc:
                self._send_json(
                    {"ok": False, "error": str(exc)},
                    status=HTTPStatus.BAD_REQUEST,
                )

        def _require_invite(self) -> bool:
            if not invite_token:
                return True
            supplied = self.headers.get("X-PT-Invite-Token", "")
            if secrets.compare_digest(supplied, invite_token):
                return True
            self._send_json(
                {"ok": False, "error": "an invited reviewer token is required"},
                status=HTTPStatus.UNAUTHORIZED,
            )
            return False

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length == 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("request body must be a JSON object")
            return data

        def _send_json(
            self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK
        ) -> None:
            body = json.dumps(payload, default=str).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if not getattr(self, "_head_only", False):
                self.wfile.write(body)

        def _send_html(self, body: str) -> None:
            encoded = body.encode("utf-8")
            self._send_bytes(encoded, content_type="text/html; charset=utf-8")

        def _send_bytes(self, body: bytes, *, content_type: str) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if not getattr(self, "_head_only", False):
                self.wfile.write(body)

    return WorkbenchHandler


def run_server(host: str, port: int) -> ThreadingHTTPServer:
    """Start the workbench server and block forever."""

    os.environ["LLM_CLIENT_TIMEOUT_POLICY"] = "allow"
    server = ThreadingHTTPServer(
        (host, port),
        make_handler(enforce_runtime_binding=True),
    )
    bound_host, bound_port = server.server_address[:2]
    if isinstance(bound_host, bytes):
        bound_host = bound_host.decode("utf-8")
    print(f"http://{bound_host}:{bound_port}", flush=True)
    server.serve_forever()
    return server


def _resolve_repo_path(path: str | Path | None) -> Path:
    if path is None:
        raise ValueError("path is required")
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = REPO_ROOT / candidate
    return candidate.resolve()


def _resolve_artifact_path(
    path: str | Path | None, *, run_root: Path | None = None
) -> Path:
    """Resolve only declared public or invite-restricted artifact custody."""

    candidate = _resolve_repo_path(path)
    effective_run_root = (run_root or RUN_ROOT).expanduser().resolve()
    allowed_roots = (
        DEMO_ROOT.resolve(),
        RUSSIAN_DEMO_ROOT.resolve(),
        effective_run_root,
        ACQUISITION_ROOT.resolve(),
        SOURCE_ACQUISITION_ROOT.resolve(),
        REVOLUTION_STUDY_ROOT.resolve(),
    )
    if not any(candidate.is_relative_to(root) for root in allowed_roots):
        raise ValueError(f"artifact path is outside allowed roots: {path}")
    return candidate


def _artifact_requires_invite(
    artifact_path: Path, *, run_root: Path | None = None
) -> bool:
    """Keep researcher-created run and acquisition artifacts invite-restricted."""

    effective_run_root = (run_root or RUN_ROOT).expanduser().resolve()
    private_roots = (
        effective_run_root,
        ACQUISITION_ROOT.resolve(),
        SOURCE_ACQUISITION_ROOT.resolve(),
    )
    return any(artifact_path.is_relative_to(root) for root in private_roots)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8501)
    args = parser.parse_args()
    run_server(args.host, args.port)


if __name__ == "__main__":
    main()
