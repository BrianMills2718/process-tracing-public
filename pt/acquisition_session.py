"""Durable targeted acquisition and newly acquired evidence evaluation.

This module owns the lineage between a frozen process-tracing result, live web
retrieval, source-design review, admission, and evaluation. Retrieval metadata
is never treated as evidence; only explicitly admitted extracted text can enter
the evaluation corpus.
"""

from __future__ import annotations

import hashlib
import json
import threading
from io import BytesIO
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pypdf import PdfReader

from pt.acquisition_report import generate_acquisition_evaluation_report
from pt.llm import llm_run_config
from pt.pass_extract import run_extract
from pt.pass_partition import require_adequate_partition
from pt.pipeline import _run_passes_3_plus
from pt.schemas import (
    AbsenceResult,
    BayesianResult,
    DiagnosticMatrix,
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisSpace,
    MechanismTraceResult,
    MechanismAuditResolution,
    PartitionAudit,
    PriorSpecification,
    ProcessTracingResult,
    SynthesisResult,
    TestingResult,
)
from pt.source_acquisition import (
    AcquisitionPlan,
    Provider,
    available_retrieval_providers,
    build_acquisition_plan,
)
from pt.source_packet import load_source_packet


SessionStatus = Literal[
    "frozen",
    "retrieving",
    "review_ready",
    "sources_admitted",
    "evaluating",
    "evaluated",
    "retrieval_failed",
    "evaluation_failed",
]
AttemptStatus = Literal["running", "complete", "partial", "failed", "no_results"]
AttemptOrigin = Literal["live_retrieval", "direct_fetch", "carried_forward"]
CandidateStatus = Literal[
    "review_ready",
    "extraction_failed",
    "deferred",
    "rejected",
    "admitted",
]
ReviewDecision = Literal["admit", "reject", "defer"]
ProvenanceFit = Literal["direct", "adjacent", "mismatch", "uncertain"]
DuplicationAssessment = Literal["novel", "overlap", "duplicate", "uncertain"]
EvaluationStatusLabel = Literal["targeted_selection_reviewed_evaluation"]


class AcquisitionSessionError(Exception):
    """Raised when acquisition lineage or a state transition is invalid."""


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RetainedSourceExtraction(StrictModel):
    """Deterministic normalized text derived from exact retained source bytes."""

    text: str = Field(min_length=1)
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    extraction_method: str = Field(min_length=1)
    document_type: str = Field(min_length=1)
    page_count: int | None = Field(default=None, ge=1)
    warnings: list[str] = Field(default_factory=list)


def extract_retained_source_text(
    fetched_resource: Any,
    extracted_document: Any | None = None,
) -> RetainedSourceExtraction:
    """Extract admissible text while preserving the canonical fetch boundary.

    ``open_web_retrieval`` owns URL retrieval and raw-byte identity.  Its generic
    fallback deliberately does not interpret PDF bytes, so this repository's
    pinned ``pypdf`` dependency supplies the deterministic PDF text layer.  The
    page markers are extraction locators, not semantic judgments.
    """

    media_type = (getattr(fetched_resource, "content_type", None) or "")
    media_type = media_type.split(";", 1)[0].strip().lower()
    content = getattr(fetched_resource, "content_bytes", b"")
    if media_type == "application/pdf" or content.startswith(b"%PDF-"):
        try:
            reader = PdfReader(BytesIO(content))
            pages = []
            empty_pages: list[int] = []
            for page_number, page in enumerate(reader.pages, start=1):
                page_text = (page.extract_text() or "").replace("\r\n", "\n")
                page_text = page_text.replace("\r", "\n").strip()
                if not page_text:
                    empty_pages.append(page_number)
                    continue
                pages.append(f"[[PAGE {page_number}]]\n{page_text}")
        except Exception as exc:
            raise AcquisitionSessionError(
                f"retained PDF could not be extracted with pypdf: {exc}"
            ) from exc
        text = "\n\n".join(pages).strip()
        if not text:
            raise AcquisitionSessionError("retained PDF contains no extractable text")
        warnings = []
        if empty_pages:
            warnings.append(
                "No extractable text on PDF pages: "
                + ", ".join(str(item) for item in empty_pages)
            )
        return RetainedSourceExtraction(
            text=text,
            text_sha256=_sha256_text(text),
            extraction_method="pypdf_6_13_3",
            document_type="pdf",
            page_count=len(reader.pages),
            warnings=warnings,
        )

    if media_type == "text/plain":
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AcquisitionSessionError(
                "retained text/plain source is not valid UTF-8"
            ) from exc
        text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        if not text:
            raise AcquisitionSessionError("retained text/plain source is empty")
        return RetainedSourceExtraction(
            text=text,
            text_sha256=_sha256_text(text),
            extraction_method="utf8_text_plain",
            document_type="text",
            warnings=[],
        )

    if extracted_document is None:
        raise AcquisitionSessionError(
            "non-PDF retained source requires open_web_retrieval extraction"
        )
    text = str(getattr(extracted_document, "text", "") or "").strip()
    if not text:
        raise AcquisitionSessionError("retained source contains no extracted text")
    if text.startswith("%PDF-"):
        raise AcquisitionSessionError(
            "PDF content reached a non-PDF fallback extractor"
        )
    return RetainedSourceExtraction(
        text=text,
        text_sha256=_sha256_text(text),
        extraction_method=str(extracted_document.extraction_method),
        document_type=str(extracted_document.document_type),
        warnings=list(extracted_document.warnings),
    )


def _serialized_session_mutation(
    method: Callable[..., Any],
) -> Callable[..., Any]:
    """Serialize state-changing operations for one session within this host."""

    @wraps(method)
    def wrapped(
        self: AcquisitionSessionStore,
        session_id: str,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        with self._session_lock(session_id):
            return method(self, session_id, *args, **kwargs)

    return wrapped


class FrozenBaseline(StrictModel):
    """Exact hypothesis state fixed before any retrieval attempt."""

    result_path: str
    result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    frozen_at: str
    inference_mode: str
    hypothesis_space: HypothesisSpace
    hypothesis_space_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    partition_audit: PartitionAudit
    partition_audit_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    baseline_support: dict[str, float]


class RetrievalAttempt(StrictModel):
    attempt_id: str
    action_id: str
    query: str
    providers: list[Provider]
    top_k: int = Field(ge=1, le=50)
    started_at: str
    completed_at: str | None = None
    status: AttemptStatus
    candidate_ids: list[str] = Field(default_factory=list)
    error: str | None = None
    origin: AttemptOrigin = "live_retrieval"
    source_session_id: str | None = None
    source_attempt_id: str | None = None

    @model_validator(mode="after")
    def _validate_origin_lineage(self) -> RetrievalAttempt:
        has_source_lineage = bool(self.source_session_id and self.source_attempt_id)
        if self.origin == "carried_forward" and not has_source_lineage:
            raise ValueError(
                "carried-forward attempt requires source session and attempt ids"
            )
        if self.origin in {"live_retrieval", "direct_fetch"} and (
            self.source_session_id is not None or self.source_attempt_id is not None
        ):
            raise ValueError("live retrieval attempt cannot declare source lineage")
        return self


class RetrievedCandidate(StrictModel):
    """A complete provider record retained before source-design review."""

    candidate_id: str = Field(pattern=r"^candidate_[A-Za-z0-9_-]+$")
    attempt_id: str
    action_id: str
    query: str
    provider: Provider
    provider_rank: int = Field(ge=0)
    title: str | None = None
    requested_url: str
    final_url: str | None = None
    snippet: str | None = None
    publisher: str | None = None
    published_at: str | None = None
    retrieved_at: str
    fetch_status: int | None = None
    content_type: str | None = None
    fetch_method: str | None = None
    content_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    extracted_text: str | None = None
    extracted_text_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    extracted_title: str | None = None
    document_type: str | None = None
    extraction_method: str | None = None
    extraction_warnings: list[str] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    retrieval_error: str | None = None
    status: CandidateStatus
    carried_from_session_id: str | None = None
    carried_from_attempt_id: str | None = None
    carried_from_candidate_id: str | None = None

    @model_validator(mode="after")
    def _validate_carry_lineage_shape(self) -> RetrievedCandidate:
        lineage = [
            self.carried_from_session_id,
            self.carried_from_attempt_id,
            self.carried_from_candidate_id,
        ]
        if any(item is not None for item in lineage) and not all(lineage):
            raise ValueError("candidate carry-forward lineage must be complete")
        return self


class DirectRetrievalRequest(StrictModel):
    """A provenance-bound direct fetch discovered through a recorded search."""

    action_id: str
    discovery_query: str = Field(min_length=3)
    discovery_provider: Provider
    discovery_url: str = Field(min_length=8)
    source_url: str = Field(min_length=8)
    title: str = Field(min_length=2)
    publisher: str | None = Field(default=None, min_length=2)
    max_bytes: int = Field(default=8_000_000, ge=1, le=100_000_000)


class CandidateCarryForwardRequest(StrictModel):
    source_session_id: str
    source_candidate_id: str = Field(pattern=r"^candidate_[A-Za-z0-9_-]+$")


class ReviewCriteria(StrictModel):
    source_class: str = Field(min_length=2)
    author_or_originator: str | None = Field(default=None, min_length=2)
    work_id: str | None = Field(default=None, min_length=2)
    provenance_fit: ProvenanceFit
    authenticity_notes: str = Field(min_length=8)
    duplication_assessment: DuplicationAssessment
    legibility_notes: str = Field(min_length=8)


class EvidenceTextSelection(StrictModel):
    """Exact contiguous source body selected from a retained raw extraction."""

    start_quote: str = Field(
        min_length=12,
        description="Unique first text included in the admitted source body.",
    )
    end_quote: str = Field(
        min_length=12,
        description=(
            "Unique delimiter immediately after the admitted source body; "
            "the delimiter itself is excluded."
        ),
    )
    rationale: str = Field(min_length=12)


class CandidateReviewRequest(StrictModel):
    candidate_id: str = Field(pattern=r"^candidate_[A-Za-z0-9_-]+$")
    decision: ReviewDecision
    criteria: ReviewCriteria
    rationale: str = Field(min_length=12)
    reviewer: str = Field(default="researcher", min_length=2)
    selection_basis_acknowledged: bool
    text_selection: EvidenceTextSelection | None = None


class CandidateReview(StrictModel):
    review_id: str
    candidate_id: str = Field(pattern=r"^candidate_[A-Za-z0-9_-]+$")
    action_id: str
    decision: ReviewDecision
    criteria: ReviewCriteria
    rationale: str
    reviewer: str
    selection_basis_acknowledged: bool
    reviewed_at: str
    admitted_source_id: str | None = None
    text_selection: EvidenceTextSelection | None = None


class AdmittedSource(StrictModel):
    admitted_source_id: str = Field(pattern=r"^source_[A-Za-z0-9_-]+$")
    candidate_id: str = Field(pattern=r"^candidate_[A-Za-z0-9_-]+$")
    action_id: str
    source_class: str
    author_or_originator: str | None = None
    work_id: str | None = None
    title: str
    requested_url: str
    final_url: str
    provider: Provider
    retrieved_at: str
    text_path: str
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    raw_extracted_text_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    text_selection: EvidenceTextSelection | None = None
    admitted_at: str


class SupportComparison(StrictModel):
    hypothesis_id: str
    baseline_support: float | None
    new_evidence_support: float
    delta: float | None


class HeldOutEvaluationResult(StrictModel):
    """Typed result for frozen hypotheses tested on newly admitted text only."""

    evaluation_id: str
    session_id: str
    completed_at: str
    status_label: EvaluationStatusLabel = "targeted_selection_reviewed_evaluation"
    baseline_result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    frozen_hypothesis_space_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    admitted_source_ids: list[str]
    evaluation_corpus_path: str
    evaluation_corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    report_path: str | None = None
    prior_policy: Literal["uniform_reassessment"] = "uniform_reassessment"
    model: str | None = None
    extraction: ExtractionResult
    hypothesis_space: HypothesisSpace
    partition_audit: PartitionAudit
    testing: TestingResult
    mechanism_trace: MechanismTraceResult
    mechanism_audit_resolution: MechanismAuditResolution | None = None
    discriminator_audit_resolution: DiscriminatorAuditResolution
    absence: AbsenceResult
    bayesian: BayesianResult
    synthesis: SynthesisResult
    diagnostic_matrix: DiagnosticMatrix
    support_comparison: list[SupportComparison]
    limitations: list[str]


class EvaluationSummary(StrictModel):
    evaluation_id: str
    status_label: EvaluationStatusLabel
    result_path: str
    report_path: str | None = None
    corpus_path: str
    corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    completed_at: str


class AcquisitionSession(StrictModel):
    session_id: str
    case_name: str
    research_question: str
    created_at: str
    updated_at: str
    status: SessionStatus
    source_packet_path: str
    baseline: FrozenBaseline
    plan: AcquisitionPlan
    attempts: list[RetrievalAttempt] = Field(default_factory=list)
    candidates: list[RetrievedCandidate] = Field(default_factory=list)
    reviews: list[CandidateReview] = Field(default_factory=list)
    admissions: list[AdmittedSource] = Field(default_factory=list)
    retrieval_error: str | None = None
    evaluation: EvaluationSummary | None = None
    evaluation_error: str | None = None

    @model_validator(mode="after")
    def _validate_ledger_lineage(self) -> AcquisitionSession:
        _unique_by_id(self.attempts, "attempt_id", "retrieval attempt")
        candidate_by_id = _unique_by_id(
            self.candidates, "candidate_id", "retrieved candidate"
        )
        _unique_by_id(self.reviews, "review_id", "candidate review")
        admission_by_id = _unique_by_id(
            self.admissions, "admitted_source_id", "admitted source"
        )

        listed_candidate_ids: list[str] = []
        for attempt in self.attempts:
            if len(attempt.candidate_ids) != len(set(attempt.candidate_ids)):
                raise ValueError(
                    f"retrieval attempt {attempt.attempt_id} repeats candidate ids"
                )
            listed_candidate_ids.extend(attempt.candidate_ids)
            for candidate_id in attempt.candidate_ids:
                candidate = candidate_by_id.get(candidate_id)
                if candidate is None:
                    raise ValueError(
                        f"retrieval attempt references unknown candidate: {candidate_id}"
                    )
                if (
                    candidate.attempt_id != attempt.attempt_id
                    or candidate.action_id != attempt.action_id
                ):
                    raise ValueError(
                        f"candidate {candidate_id} conflicts with its retrieval attempt"
                    )
                carried = candidate.carried_from_session_id is not None
                if attempt.origin == "carried_forward":
                    if not carried or (
                        candidate.carried_from_session_id != attempt.source_session_id
                        or candidate.carried_from_attempt_id
                        != attempt.source_attempt_id
                    ):
                        raise ValueError(
                            f"candidate {candidate_id} carry-forward lineage conflicts with its attempt"
                        )
                elif carried:
                    raise ValueError(
                        f"live candidate {candidate_id} cannot declare carry-forward lineage"
                    )
        if len(listed_candidate_ids) != len(set(listed_candidate_ids)):
            raise ValueError("candidate appears in more than one retrieval attempt")
        if set(listed_candidate_ids) != set(candidate_by_id):
            raise ValueError("candidate ledger and retrieval-attempt coverage differ")

        for review in self.reviews:
            candidate = candidate_by_id.get(review.candidate_id)
            if candidate is None or candidate.action_id != review.action_id:
                raise ValueError(
                    f"review {review.review_id} has invalid candidate/action lineage"
                )
            if review.decision == "admit":
                if review.admitted_source_id not in admission_by_id:
                    raise ValueError(
                        f"admission review {review.review_id} lacks its admitted source"
                    )
            elif review.admitted_source_id is not None:
                raise ValueError(
                    f"non-admission review {review.review_id} declares an admitted source"
                )

        admitted_candidate_ids: list[str] = []
        for source in self.admissions:
            candidate = candidate_by_id.get(source.candidate_id)
            if candidate is None or candidate.action_id != source.action_id:
                raise ValueError(
                    f"admitted source {source.admitted_source_id} has invalid candidate/action lineage"
                )
            admitted_candidate_ids.append(source.candidate_id)
        if len(admitted_candidate_ids) != len(set(admitted_candidate_ids)):
            raise ValueError("candidate is represented by more than one admitted source")
        if {
            candidate.candidate_id
            for candidate in self.candidates
            if candidate.status == "admitted"
        } != set(admitted_candidate_ids):
            raise ValueError("admitted candidate statuses and source ledger differ")
        if self.status == "evaluated" and self.evaluation is None:
            raise ValueError("evaluated session requires an evaluation summary")
        return self


class AcquisitionSessionStore:
    """Filesystem-backed state machine for targeted source evaluation."""

    def __init__(
        self,
        repo_root: Path,
        output_root: Path | None = None,
        *,
        allowed_input_roots: list[Path] | None = None,
    ) -> None:
        self.repo_root = repo_root.resolve()
        self.allowed_input_roots = tuple(
            root.expanduser().resolve() for root in (allowed_input_roots or [])
        )
        self.output_root = (
            output_root.resolve()
            if output_root is not None
            else self.repo_root / "output" / "acquisition_sessions"
        )
        self.output_root.mkdir(parents=True, exist_ok=True)
        self._session_locks: dict[str, threading.RLock] = {}
        self._session_locks_guard = threading.Lock()

    def create_session(
        self,
        *,
        result_path: str,
        source_packet_path: str,
        max_targets: int = 8,
    ) -> AcquisitionSession:
        """Freeze a result and its acquisition agenda before retrieval."""

        result_file = self._resolve_repo_path(result_path)
        packet_file = self._resolve_repo_path(source_packet_path)
        result_bytes = result_file.read_bytes()
        result = ProcessTracingResult.model_validate_json(result_bytes)
        if not result.hypothesis_space.hypotheses:
            raise AcquisitionSessionError("baseline result has no hypotheses to freeze")
        if result.partition_audit is None:
            raise AcquisitionSessionError(
                "baseline result has no partition audit; regenerate it before acquisition"
            )
        packet = load_source_packet(packet_file)
        if packet.research_question != result.hypothesis_space.research_question:
            raise AcquisitionSessionError(
                "source packet research question does not match baseline result"
            )
        plan = build_acquisition_plan(
            result,
            source_packet=packet,
            max_targets=max_targets,
        )
        if not plan.targets:
            raise AcquisitionSessionError("acquisition plan contains no targets")

        frozen_at = _utcnow()
        result_sha = _sha256_bytes(result_bytes)
        hypothesis_sha = _model_sha256(result.hypothesis_space)
        partition_sha = _model_sha256(result.partition_audit)
        session_id = (
            f"acq_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
            f"_{result_sha[:8]}_{uuid4().hex[:6]}"
        )
        session = AcquisitionSession(
            session_id=session_id,
            case_name=packet.case_name,
            research_question=packet.research_question,
            created_at=frozen_at,
            updated_at=frozen_at,
            status="frozen",
            source_packet_path=self._relativize(packet_file),
            baseline=FrozenBaseline(
                result_path=self._relativize(result_file),
                result_sha256=result_sha,
                frozen_at=frozen_at,
                inference_mode=(
                    result.inference_design.mode
                    if result.inference_design is not None
                    else result.inference_status
                ),
                hypothesis_space=result.hypothesis_space.model_copy(deep=True),
                hypothesis_space_sha256=hypothesis_sha,
                partition_audit=result.partition_audit.model_copy(deep=True),
                partition_audit_sha256=partition_sha,
                baseline_support={
                    item.hypothesis_id: item.final_posterior
                    for item in result.bayesian.posteriors
                },
            ),
            plan=plan,
        )
        session_dir = self._session_dir(session_id)
        session_dir.mkdir(parents=True, exist_ok=False)
        self._save(session)
        return session

    def get_session(self, session_id: str) -> AcquisitionSession:
        path = self._session_dir(session_id) / "session.json"
        if not path.is_file():
            raise AcquisitionSessionError(
                f"acquisition session not found: {session_id}"
            )
        return AcquisitionSession.model_validate_json(path.read_text(encoding="utf-8"))

    @_serialized_session_mutation
    def carry_forward_candidate(
        self,
        session_id: str,
        *,
        source_session_id: str,
        source_candidate_id: str,
    ) -> AcquisitionSession:
        """Reuse a prior live candidate without representing it as a new retrieval."""

        if source_session_id == session_id:
            raise AcquisitionSessionError("source and target sessions must differ")
        session = self.get_session(session_id)
        if session.status in {"retrieving", "evaluating", "evaluated"}:
            raise AcquisitionSessionError(
                f"cannot carry a candidate forward while session is {session.status}"
            )
        self._require_unchanged_baseline(session)
        source_session = self.get_session(source_session_id)
        self._require_frozen_contract(source_session)
        if (
            source_session.baseline.result_sha256 != session.baseline.result_sha256
            or source_session.baseline.hypothesis_space_sha256
            != session.baseline.hypothesis_space_sha256
        ):
            raise AcquisitionSessionError(
                "carry-forward requires the exact same frozen baseline and hypothesis space"
            )
        source_candidate = next(
            (
                item
                for item in source_session.candidates
                if item.candidate_id == source_candidate_id
            ),
            None,
        )
        if source_candidate is None:
            raise AcquisitionSessionError(
                f"source session has no candidate: {source_candidate_id}"
            )
        source_attempt = next(
            (
                item
                for item in source_session.attempts
                if item.attempt_id == source_candidate.attempt_id
            ),
            None,
        )
        if (
            source_attempt is None
            or source_candidate.candidate_id not in source_attempt.candidate_ids
            or source_attempt.action_id != source_candidate.action_id
        ):
            raise AcquisitionSessionError(
                "source candidate retrieval-attempt lineage is incomplete or inconsistent"
            )
        if source_candidate.status == "extraction_failed":
            raise AcquisitionSessionError("extraction-failed candidate cannot be carried forward")
        if not source_candidate.extracted_text or not source_candidate.extracted_text_sha256:
            raise AcquisitionSessionError("source candidate has no extracted text to carry")
        if source_candidate.extracted_text_sha256 != _sha256_text(
            source_candidate.extracted_text
        ):
            raise AcquisitionSessionError("source candidate extracted-text hash is invalid")
        if source_candidate.action_id not in {
            target.target_id for target in session.plan.targets
        }:
            raise AcquisitionSessionError(
                "source candidate action is not present in the target session agenda"
            )
        duplicate = next(
            (
                item
                for item in session.candidates
                if item.extracted_text_sha256 == source_candidate.extracted_text_sha256
                or (
                    item.final_url is not None
                    and item.final_url == source_candidate.final_url
                )
            ),
            None,
        )
        if duplicate is not None:
            raise AcquisitionSessionError(
                f"candidate already exists in target session: {duplicate.candidate_id}"
            )

        attempt_id = f"carry_{uuid4().hex[:12]}"
        candidate_id = f"candidate_{uuid4().hex[:20]}"
        now = _utcnow()
        session.attempts.append(
            RetrievalAttempt(
                attempt_id=attempt_id,
                action_id=source_candidate.action_id,
                query=source_candidate.query,
                providers=[source_candidate.provider],
                top_k=1,
                started_at=now,
                completed_at=now,
                status="complete",
                candidate_ids=[candidate_id],
                origin="carried_forward",
                source_session_id=source_session_id,
                source_attempt_id=source_attempt.attempt_id,
            )
        )
        session.candidates.append(
            source_candidate.model_copy(
                update={
                    "candidate_id": candidate_id,
                    "attempt_id": attempt_id,
                    "status": "review_ready",
                    "carried_from_session_id": source_session_id,
                    "carried_from_attempt_id": source_attempt.attempt_id,
                    "carried_from_candidate_id": source_candidate.candidate_id,
                },
                deep=True,
            )
        )
        session.status = "review_ready"
        session.updated_at = now
        self._save(session)
        return session

    @_serialized_session_mutation
    def retrieve_direct_url(
        self,
        session_id: str,
        request: DirectRetrievalRequest,
        *,
        timeout_seconds: float = 60.0,
    ) -> AcquisitionSession:
        """Fetch one exact public URL while retaining its search-discovery lineage."""

        from open_web_retrieval.fetch_extract import SourceFetcher
        from open_web_retrieval.models import (
            FetchRequest,
            SearchHit,
            SourceRecord,
        )

        session = self.get_session(session_id)
        if session.status in {"retrieving", "evaluating"}:
            raise AcquisitionSessionError(
                f"cannot start retrieval while session is {session.status}"
            )
        if session.status == "evaluated":
            raise AcquisitionSessionError(
                "cannot add retrieval attempts to an evaluated session; freeze a new session"
            )
        self._require_unchanged_baseline(session)
        if request.action_id not in {
            target.target_id for target in session.plan.targets
        }:
            raise AcquisitionSessionError(
                f"unknown acquisition action: {request.action_id}"
            )

        attempt = RetrievalAttempt(
            attempt_id=f"attempt_{uuid4().hex[:12]}",
            action_id=request.action_id,
            query=request.discovery_query,
            providers=[request.discovery_provider],
            top_k=1,
            started_at=_utcnow(),
            status="running",
            origin="direct_fetch",
        )
        session.attempts.append(attempt)
        session.status = "retrieving"
        session.retrieval_error = None
        session.updated_at = _utcnow()
        self._save(session)

        try:
            with SourceFetcher(timeout_seconds=timeout_seconds) as fetcher:
                fetched = fetcher.fetch(
                    FetchRequest(
                        url=request.source_url,
                        render_mode="never",
                        max_bytes=request.max_bytes,
                    ),
                    trace_id=f"{session_id}-{attempt.attempt_id}",
                    task="process_tracing_direct_source_acquisition",
                )
                extracted = fetcher.extract(
                    fetched,
                    trace_id=f"{session_id}-{attempt.attempt_id}",
                    task="process_tracing_direct_source_acquisition",
                )
            record = SourceRecord(
                query=request.discovery_query,
                search_hit=SearchHit(
                    provider=request.discovery_provider,
                    query=request.discovery_query,
                    title=request.title,
                    url=request.source_url,
                    publisher=request.publisher,
                    rank=1,
                ),
                fetched_resource=fetched,
                extracted_document=extracted,
                provenance={
                    "provider": request.discovery_provider,
                    "provider_query": request.discovery_query,
                    "retrieval_route": "direct_url",
                    "discovery_url": request.discovery_url,
                },
            )
            candidate = self._candidate_from_record(session, attempt, record)
            duplicate = next(
                (
                    item
                    for item in session.candidates
                    if item.final_url == candidate.final_url
                    or (
                        item.extracted_text_sha256 is not None
                        and item.extracted_text_sha256
                        == candidate.extracted_text_sha256
                    )
                ),
                None,
            )
            if duplicate is not None:
                raise AcquisitionSessionError(
                    f"direct retrieval duplicates candidate: {duplicate.candidate_id}"
                )
            session.candidates.append(candidate)
            attempt.candidate_ids.append(candidate.candidate_id)
            attempt.status = (
                "partial" if candidate.retrieval_error else "complete"
            )
            attempt.completed_at = _utcnow()
            session.status = (
                "review_ready"
                if candidate.status == "review_ready"
                else "retrieval_failed"
            )
            if session.admissions:
                session.status = "sources_admitted"
            session.updated_at = _utcnow()
            self._save(session)
            return session
        except Exception as exc:
            attempt.status = "failed"
            attempt.completed_at = _utcnow()
            attempt.error = f"{exc.__class__.__name__}: {exc}"
            session.status = "retrieval_failed"
            session.retrieval_error = attempt.error
            session.updated_at = _utcnow()
            self._save(session)
            raise AcquisitionSessionError(f"direct retrieval failed: {exc}") from exc

    @_serialized_session_mutation
    def retrieve_action(
        self,
        session_id: str,
        *,
        action_id: str,
        providers: list[Provider] | None = None,
        top_k: int = 3,
        queries_per_action: int = 1,
        timeout_seconds: float = 20.0,
    ) -> AcquisitionSession:
        """Retrieve full source records for one frozen acquisition action."""

        from open_web_retrieval.client import OpenWebRetrievalClient
        from open_web_retrieval.models import SearchQuery

        if top_k < 1 or top_k > 50:
            raise AcquisitionSessionError("top_k must be between 1 and 50")
        if queries_per_action < 1:
            raise AcquisitionSessionError("queries_per_action must be >= 1")
        session = self.get_session(session_id)
        if session.status in {"retrieving", "evaluating"}:
            raise AcquisitionSessionError(
                f"cannot start retrieval while session is {session.status}"
            )
        if session.status == "evaluated":
            raise AcquisitionSessionError(
                "cannot add retrieval attempts to an evaluated session; freeze a new session"
            )
        self._require_unchanged_baseline(session)
        action = next(
            (
                target
                for target in session.plan.targets
                if target.target_id == action_id
            ),
            None,
        )
        if action is None:
            raise AcquisitionSessionError(f"unknown acquisition action: {action_id}")
        selected_providers = providers or available_retrieval_providers()
        if not selected_providers:
            raise AcquisitionSessionError("no open-web retrieval providers configured")

        session.status = "retrieving"
        session.retrieval_error = None
        session.updated_at = _utcnow()
        self._save(session)
        try:
            with OpenWebRetrievalClient(
                exa_api_key=_environment("EXA_API_KEY"),
                tavily_api_key=_environment("TAVILY_API_KEY"),
                brave_api_key=_environment("BRAVE_API_KEY"),
                searxng_base_url=_environment("SEARXNG_BASE_URL"),
                cache_dir=str(self.repo_root / "output" / "open_web_cache"),
                timeout_seconds=timeout_seconds,
            ) as client:
                for query_text in action.search_queries[:queries_per_action]:
                    attempt = RetrievalAttempt(
                        attempt_id=f"attempt_{uuid4().hex[:12]}",
                        action_id=action_id,
                        query=query_text,
                        providers=selected_providers,
                        top_k=top_k,
                        started_at=_utcnow(),
                        status="running",
                    )
                    session.attempts.append(attempt)
                    self._save(session)
                    try:
                        batch = client.retrieve(
                            SearchQuery(
                                query=query_text,
                                providers=selected_providers,
                                top_k=top_k,
                                search_depth="advanced",
                                result_detail="summary",
                                retrieval_instruction=action.evidence_need,
                            ),
                            allow_partial=True,
                            trace_id=f"{session_id}-{attempt.attempt_id}",
                            task="process_tracing_targeted_source_acquisition",
                        )
                        for record in batch.records:
                            candidate = self._candidate_from_record(
                                session,
                                attempt,
                                record,
                            )
                            session.candidates.append(candidate)
                            attempt.candidate_ids.append(candidate.candidate_id)
                        attempt.completed_at = _utcnow()
                        if not attempt.candidate_ids:
                            attempt.status = "no_results"
                        elif any(
                            candidate.retrieval_error
                            for candidate in session.candidates
                            if candidate.attempt_id == attempt.attempt_id
                        ):
                            attempt.status = "partial"
                        else:
                            attempt.status = "complete"
                    except Exception as exc:
                        attempt.completed_at = _utcnow()
                        attempt.status = "failed"
                        attempt.error = f"{exc.__class__.__name__}: {exc}"
                        raise
                    finally:
                        session.updated_at = _utcnow()
                        self._save(session)
        except Exception as exc:
            session.status = "retrieval_failed"
            session.retrieval_error = f"{exc.__class__.__name__}: {exc}"
            session.updated_at = _utcnow()
            self._save(session)
            raise AcquisitionSessionError(f"live retrieval failed: {exc}") from exc

        session.status = (
            "review_ready"
            if any(
                candidate.status == "review_ready" for candidate in session.candidates
            )
            else "retrieval_failed"
        )
        if session.admissions:
            session.status = "sources_admitted"
        session.updated_at = _utcnow()
        self._save(session)
        return session

    @_serialized_session_mutation
    def record_background_failure(
        self,
        session_id: str,
        *,
        operation: Literal["retrieval", "evaluation"],
        error: Exception,
    ) -> AcquisitionSession:
        """Persist an unexpected worker failure that occurred outside an active stage."""

        session = self.get_session(session_id)
        message = f"{error.__class__.__name__}: {error}"
        if operation == "retrieval" and session.status not in {
            "retrieval_failed",
            "evaluating",
            "evaluated",
        }:
            for attempt in session.attempts:
                if attempt.status == "running":
                    attempt.status = "failed"
                    attempt.completed_at = _utcnow()
                    attempt.error = message
            session.status = "retrieval_failed"
            session.retrieval_error = message
        elif operation == "evaluation" and session.status not in {
            "evaluation_failed",
            "retrieving",
            "evaluated",
        }:
            session.status = "evaluation_failed"
            session.evaluation_error = message
        session.updated_at = _utcnow()
        self._save(session)
        return session

    @_serialized_session_mutation
    def review_candidate(
        self,
        session_id: str,
        request: CandidateReviewRequest,
    ) -> AcquisitionSession:
        """Append a candidate-bound disposition and optionally admit its text."""

        session = self.get_session(session_id)
        if session.status in {"retrieving", "evaluating"}:
            raise AcquisitionSessionError(
                f"cannot review candidates while session is {session.status}"
            )
        if session.status == "evaluated":
            raise AcquisitionSessionError(
                "cannot change candidate dispositions after evaluation"
            )
        candidate = next(
            (
                item
                for item in session.candidates
                if item.candidate_id == request.candidate_id
            ),
            None,
        )
        if candidate is None:
            raise AcquisitionSessionError(
                f"review references unknown candidate: {request.candidate_id}"
            )
        if candidate.status == "admitted":
            raise AcquisitionSessionError(
                "candidate is already admitted and cannot be re-dispositioned"
            )
        attempt = next(
            (
                item
                for item in session.attempts
                if item.attempt_id == candidate.attempt_id
            ),
            None,
        )
        if (
            attempt is None
            or attempt.action_id != candidate.action_id
            or candidate.candidate_id not in attempt.candidate_ids
        ):
            raise AcquisitionSessionError(
                "candidate retrieval-attempt lineage is incomplete or inconsistent"
            )
        if not request.selection_basis_acknowledged:
            raise AcquisitionSessionError(
                "review must acknowledge that disposition is based on source fit, not favorable content"
            )
        admitted_source_id: str | None = None
        if request.decision == "admit":
            if candidate.status == "extraction_failed":
                raise AcquisitionSessionError(
                    "candidate extraction failed and cannot be admitted"
                )
            if request.criteria.provenance_fit in {"mismatch", "uncertain"}:
                raise AcquisitionSessionError(
                    "admission requires direct or adjacent provenance fit"
                )
            if request.criteria.duplication_assessment != "novel":
                raise AcquisitionSessionError(
                    "admission requires a novel source-lineage assessment"
                )
            if not candidate.extracted_text or not candidate.extracted_text.strip():
                raise AcquisitionSessionError(
                    "candidate has no extracted text to admit"
                )
            if candidate.extracted_text_sha256 != _sha256_text(
                candidate.extracted_text
            ):
                raise AcquisitionSessionError(
                    "candidate extracted-text hash is invalid"
                )
            if candidate.final_url is None:
                raise AcquisitionSessionError("candidate has no final source URL")
            duplicate_source = next(
                (
                    source
                    for source in session.admissions
                    if source.final_url == candidate.final_url
                    or (
                        source.raw_extracted_text_sha256 is not None
                        and source.raw_extracted_text_sha256
                        == candidate.extracted_text_sha256
                    )
                ),
                None,
            )
            if duplicate_source is not None:
                raise AcquisitionSessionError(
                    "candidate duplicates admitted source lineage: "
                    f"{duplicate_source.admitted_source_id}"
                )
            admitted_text = self._admitted_text(candidate, request.text_selection)
            admitted_source_id = (
                f"source_{candidate.candidate_id.removeprefix('candidate_')}"
            )
            text_path = (
                self._session_dir(session_id) / "sources" / f"{admitted_source_id}.txt"
            )
            text_path.parent.mkdir(parents=True, exist_ok=True)
            text_path.write_text(admitted_text, encoding="utf-8")
            session.admissions.append(
                AdmittedSource(
                    admitted_source_id=admitted_source_id,
                    candidate_id=candidate.candidate_id,
                    action_id=candidate.action_id,
                    source_class=request.criteria.source_class,
                    author_or_originator=request.criteria.author_or_originator,
                    work_id=request.criteria.work_id,
                    title=candidate.title
                    or candidate.extracted_title
                    or candidate.final_url,
                    requested_url=candidate.requested_url,
                    final_url=candidate.final_url,
                    provider=candidate.provider,
                    retrieved_at=candidate.retrieved_at,
                    text_path=self._relativize(text_path),
                    text_sha256=_sha256_text(admitted_text),
                    raw_extracted_text_sha256=candidate.extracted_text_sha256,
                    text_selection=request.text_selection,
                    admitted_at=_utcnow(),
                )
            )
            candidate.status = "admitted"
        elif request.decision == "reject":
            candidate.status = "rejected"
        else:
            candidate.status = "deferred"

        session.reviews.append(
            CandidateReview(
                review_id=f"review_{uuid4().hex[:12]}",
                candidate_id=candidate.candidate_id,
                action_id=candidate.action_id,
                decision=request.decision,
                criteria=request.criteria,
                rationale=request.rationale,
                reviewer=request.reviewer,
                selection_basis_acknowledged=request.selection_basis_acknowledged,
                reviewed_at=_utcnow(),
                admitted_source_id=admitted_source_id,
                text_selection=request.text_selection,
            )
        )
        session.status = "sources_admitted" if session.admissions else "review_ready"
        session.updated_at = _utcnow()
        self._save(session)
        return session

    @_serialized_session_mutation
    def evaluate(
        self,
        session_id: str,
        *,
        admitted_source_ids: list[str] | None = None,
        model: str | None = None,
        discriminator_audit_model: str | None = None,
        discriminator_audit_attempts: int = 0,
        max_budget: float | None = None,
    ) -> HeldOutEvaluationResult:
        """Test frozen hypotheses against only newly admitted source text."""

        session = self.get_session(session_id)
        if session.status in {"retrieving", "evaluating"}:
            raise AcquisitionSessionError(
                f"cannot start evaluation while session is {session.status}"
            )
        if session.status == "evaluated":
            raise AcquisitionSessionError("session has already been evaluated")
        self._require_unchanged_baseline(session)
        self._require_frozen_contract(session)
        unreviewed_candidate_ids = [
            candidate.candidate_id
            for candidate in session.candidates
            if candidate.status in {"review_ready", "extraction_failed"}
        ]
        if unreviewed_candidate_ids:
            raise AcquisitionSessionError(
                "evaluation requires an explicit disposition for every retained "
                f"candidate: {sorted(unreviewed_candidate_ids)}"
            )
        selected_ids = admitted_source_ids or [
            source.admitted_source_id for source in session.admissions
        ]
        if not selected_ids:
            raise AcquisitionSessionError(
                "evaluation requires at least one admitted source"
            )
        if len(selected_ids) != len(set(selected_ids)):
            raise AcquisitionSessionError("evaluation source ids must be unique")
        admitted_by_id = {
            source.admitted_source_id: source for source in session.admissions
        }
        unknown = set(selected_ids) - set(admitted_by_id)
        if unknown:
            raise AcquisitionSessionError(
                f"evaluation references unknown admitted sources: {sorted(unknown)}"
            )
        selected = [admitted_by_id[source_id] for source_id in selected_ids]
        corpus = self._assemble_corpus(selected)
        evaluation_id = f"eval_{uuid4().hex[:12]}"
        evaluation_dir = self._session_dir(session_id) / "evaluations" / evaluation_id
        evaluation_dir.mkdir(parents=True, exist_ok=False)
        corpus_path = evaluation_dir / "evaluation_corpus.txt"
        corpus_path.write_text(corpus, encoding="utf-8")
        corpus_sha = _sha256_text(corpus)

        session.status = "evaluating"
        session.evaluation_error = None
        session.updated_at = _utcnow()
        self._save(session)
        try:
            require_adequate_partition(
                session.baseline.hypothesis_space,
                session.baseline.partition_audit,
            )
            frozen_space = session.baseline.hypothesis_space.model_copy(deep=True)
            partition = session.baseline.partition_audit.model_copy(deep=True)
            prior = PriorSpecification.uniform(
                [hypothesis.id for hypothesis in frozen_space.hypotheses]
            )
            source_scope = self._source_scope_context(selected)
            analysis_focus = self._held_out_extraction_focus(session, selected)
            source_ids = [source.admitted_source_id for source in selected]
            source_markers = {
                source_id: [f"[SOURCE {source_id}]"] for source_id in source_ids
            }
            with llm_run_config(max_budget=max_budget):
                extraction = run_extract(
                    corpus,
                    model=model,
                    analysis_focus_context=analysis_focus,
                    source_packet_context=source_scope,
                    source_packet_ids=source_ids,
                    source_packet_markers=source_markers,
                    trace_id=evaluation_id,
                )
                (
                    testing,
                    discriminator_resolution,
                    absence,
                    bayesian,
                    synthesis,
                    diagnostic_matrix,
                    mechanism_trace,
                    mechanism_audit_resolution,
                ) = _run_passes_3_plus(
                    extraction,
                    frozen_space,
                    partition,
                    corpus,
                    model=model,
                    verbose=False,
                    pass_label="[Targeted evaluation]",
                    trace_id=evaluation_id,
                    prior_specification=prior,
                    source_scope_context=source_scope,
                    discriminator_audit_model=discriminator_audit_model or model,
                    discriminator_audit_attempts=discriminator_audit_attempts,
                    output_dir=str(evaluation_dir),
                )
            comparison = self._support_comparison(session, bayesian)
            result = HeldOutEvaluationResult(
                evaluation_id=evaluation_id,
                session_id=session_id,
                completed_at=_utcnow(),
                baseline_result_sha256=session.baseline.result_sha256,
                frozen_hypothesis_space_sha256=(
                    session.baseline.hypothesis_space_sha256
                ),
                admitted_source_ids=selected_ids,
                evaluation_corpus_path=self._relativize(corpus_path),
                evaluation_corpus_sha256=corpus_sha,
                report_path=self._relativize(evaluation_dir / "report.html"),
                model=model,
                extraction=extraction,
                hypothesis_space=frozen_space,
                partition_audit=partition,
                testing=testing,
                mechanism_trace=mechanism_trace,
                mechanism_audit_resolution=mechanism_audit_resolution,
                discriminator_audit_resolution=discriminator_resolution,
                absence=absence,
                bayesian=bayesian,
                synthesis=synthesis,
                diagnostic_matrix=diagnostic_matrix,
                support_comparison=comparison,
                limitations=[
                    "Sources were found through hypothesis-directed search and reviewed after retrieval; this is not random-sample confirmation.",
                    "Comparative support is conditional on the frozen rival set and newly admitted corpus, not a probability of historical truth.",
                    "Admission records source fit and provenance but does not establish corpus completeness or source authenticity independently.",
                ],
            )
            self._write_evaluation_artifacts(
                evaluation_dir,
                result,
                prior,
                session,
                selected,
            )
            result_path = evaluation_dir / "result.json"
            session.evaluation = EvaluationSummary(
                evaluation_id=evaluation_id,
                status_label=result.status_label,
                result_path=self._relativize(result_path),
                report_path=result.report_path,
                corpus_path=self._relativize(corpus_path),
                corpus_sha256=corpus_sha,
                completed_at=result.completed_at,
            )
            session.status = "evaluated"
            session.updated_at = _utcnow()
            self._save(session)
            return result
        except Exception as exc:
            session.status = "evaluation_failed"
            session.evaluation_error = f"{exc.__class__.__name__}: {exc}"
            session.updated_at = _utcnow()
            self._save(session)
            raise

    def _candidate_from_record(
        self,
        session: AcquisitionSession,
        attempt: RetrievalAttempt,
        record: Any,
    ) -> RetrievedCandidate:
        hit = record.search_hit
        fetched = record.fetched_resource
        document = record.extracted_document
        text = document.text if document is not None else None
        text_sha = _sha256_text(text) if text is not None and text.strip() else None
        final_url = (
            document.final_url
            if document is not None
            else fetched.final_url
            if fetched is not None
            else None
        )
        retrieved_at = (
            fetched.retrieved_at_utc.isoformat() if fetched is not None else _utcnow()
        )
        identity = "|".join(
            [
                session.session_id,
                attempt.attempt_id,
                str(hit.provider),
                final_url or hit.url,
                text_sha or "no-text",
            ]
        )
        candidate_id = f"candidate_{_sha256_text(identity)[:20]}"
        if any(item.candidate_id == candidate_id for item in session.candidates):
            raise AcquisitionSessionError(
                f"retrieval produced duplicate candidate identity: {candidate_id}"
            )
        provenance = _json_safe(dict(record.provenance))
        retrieval_error = provenance.get("error")
        extraction_method = document.extraction_method if document is not None else None
        content_type = fetched.content_type if fetched is not None else None
        invalid_pdf_fallback = bool(
            extraction_method
            and extraction_method.startswith("fallback")
            and (
                (content_type or "").split(";", 1)[0].strip().lower()
                == "application/pdf"
                or (text or "").lstrip().startswith("%PDF-")
            )
        )
        if invalid_pdf_fallback and not retrieval_error:
            retrieval_error = (
                "PDF content reached a non-PDF fallback extractor; retained text "
                "is not admissible evidence"
            )
        return RetrievedCandidate(
            candidate_id=candidate_id,
            attempt_id=attempt.attempt_id,
            action_id=attempt.action_id,
            query=attempt.query,
            provider=hit.provider,
            provider_rank=hit.rank,
            title=hit.title,
            requested_url=(fetched.requested_url if fetched is not None else hit.url),
            final_url=final_url,
            snippet=hit.snippet,
            publisher=hit.publisher,
            published_at=(
                hit.published_at.isoformat() if hit.published_at is not None else None
            ),
            retrieved_at=retrieved_at,
            fetch_status=fetched.status if fetched is not None else None,
            content_type=content_type,
            fetch_method=fetched.fetch_method if fetched is not None else None,
            content_sha256=fetched.sha256 if fetched is not None else None,
            extracted_text=text,
            extracted_text_sha256=text_sha,
            extracted_title=document.title if document is not None else None,
            document_type=document.document_type if document is not None else None,
            extraction_method=extraction_method,
            extraction_warnings=(document.warnings if document is not None else []),
            provenance=provenance,
            retrieval_error=str(retrieval_error) if retrieval_error else None,
            status=(
                "review_ready"
                if text_sha and final_url and not invalid_pdf_fallback
                else "extraction_failed"
            ),
        )

    def _require_unchanged_baseline(self, session: AcquisitionSession) -> None:
        result_path = self._resolve_repo_path(session.baseline.result_path)
        if _sha256_bytes(result_path.read_bytes()) != session.baseline.result_sha256:
            raise AcquisitionSessionError(
                "baseline result changed after hypotheses were frozen; create a new session"
            )

    @staticmethod
    def _admitted_text(
        candidate: RetrievedCandidate,
        selection: EvidenceTextSelection | None,
    ) -> str:
        raw = candidate.extracted_text or ""
        if (
            candidate.extraction_method
            and candidate.extraction_method.startswith("fallback")
            and selection is None
        ):
            raise AcquisitionSessionError(
                "fallback extraction requires exact start and end quotes for the usable source body"
            )
        if selection is None:
            return raw
        if raw.count(selection.start_quote) != 1:
            raise AcquisitionSessionError(
                "text-selection start quote must occur exactly once in raw extraction"
            )
        if raw.count(selection.end_quote) != 1:
            raise AcquisitionSessionError(
                "text-selection end quote must occur exactly once in raw extraction"
            )
        start = raw.index(selection.start_quote)
        end = raw.index(selection.end_quote, start + len(selection.start_quote))
        if end <= start:
            raise AcquisitionSessionError(
                "text-selection end quote must occur after the start quote"
            )
        selected = raw[start:end].strip()
        if len(selected) < 200:
            raise AcquisitionSessionError(
                "selected source body must contain at least 200 characters"
            )
        return selected

    def _require_frozen_contract(self, session: AcquisitionSession) -> None:
        if _model_sha256(session.baseline.hypothesis_space) != (
            session.baseline.hypothesis_space_sha256
        ):
            raise AcquisitionSessionError("frozen hypothesis-space hash mismatch")
        if _model_sha256(session.baseline.partition_audit) != (
            session.baseline.partition_audit_sha256
        ):
            raise AcquisitionSessionError("frozen partition-audit hash mismatch")

    def _assemble_corpus(self, sources: list[AdmittedSource]) -> str:
        blocks: list[str] = []
        for source in sources:
            text_path = self._resolve_repo_path(source.text_path)
            text = text_path.read_text(encoding="utf-8")
            if _sha256_text(text) != source.text_sha256:
                raise AcquisitionSessionError(
                    f"admitted source text changed after review: {source.admitted_source_id}"
                )
            blocks.append(
                "\n".join(
                    [
                        f"[SOURCE {source.admitted_source_id}]",
                        "",
                        text,
                    ]
                )
            )
        return "\n\n".join(blocks).strip() + "\n"

    @staticmethod
    def _source_scope_context(sources: list[AdmittedSource]) -> str:
        lines = [
            "This evaluation corpus contains only newly retrieved, explicitly admitted sources.",
            "Search and admission were targeted and selection-reviewed; metadata is not evidence.",
            "Do not emit evidence from source IDs, titles, classes, URLs, or review metadata; only the admitted source text can ground an evidence item.",
        ]
        lines.extend(
            f"- {source.admitted_source_id}: {source.title}; class={source.source_class}; "
            f"author_or_originator={source.author_or_originator or 'unspecified'}; "
            f"work_id={source.work_id or 'unspecified'}; url={source.final_url}"
            for source in sources
        )
        return "\n".join(lines)

    @staticmethod
    def _held_out_extraction_focus(
        session: AcquisitionSession,
        sources: list[AdmittedSource],
    ) -> str:
        action_ids = {source.action_id for source in sources}
        targets = [
            target
            for target in session.plan.targets
            if target.target_id in action_ids
        ]
        payload = {
            "acquisition_targets": [
                {
                    "target_id": target.target_id,
                    "evidence_need": target.evidence_need,
                    "inferential_payoff": target.inferential_payoff,
                    "related_hypotheses": target.related_hypotheses,
                }
                for target in targets
            ],
            "frozen_hypotheses": [
                {
                    "id": hypothesis.id,
                    "description": hypothesis.description,
                    "observable_predictions": [
                        prediction.model_dump(mode="json")
                        for prediction in hypothesis.observable_predictions
                    ],
                }
                for hypothesis in session.baseline.hypothesis_space.hypotheses
            ],
        }
        return json.dumps(payload, indent=2)

    @staticmethod
    def _support_comparison(
        session: AcquisitionSession,
        bayesian: BayesianResult,
    ) -> list[SupportComparison]:
        rows: list[SupportComparison] = []
        for posterior in bayesian.posteriors:
            if posterior.hypothesis_id not in {
                hypothesis.id
                for hypothesis in session.baseline.hypothesis_space.hypotheses
            }:
                continue
            baseline = session.baseline.baseline_support.get(posterior.hypothesis_id)
            rows.append(
                SupportComparison(
                    hypothesis_id=posterior.hypothesis_id,
                    baseline_support=baseline,
                    new_evidence_support=posterior.final_posterior,
                    delta=(
                        round(posterior.final_posterior - baseline, 6)
                        if baseline is not None
                        else None
                    ),
                )
            )
        return rows

    def _write_evaluation_artifacts(
        self,
        directory: Path,
        result: HeldOutEvaluationResult,
        prior: PriorSpecification,
        session: AcquisitionSession,
        sources: list[AdmittedSource],
    ) -> None:
        artifacts = {
            "extraction.json": result.extraction,
            "hypothesis_space.json": result.hypothesis_space,
            "partition.json": result.partition_audit,
            "prior_specification.json": prior,
            "testing.json": result.testing,
            "mechanism_trace.json": result.mechanism_trace,
            "mechanism_audit_resolution.json": result.mechanism_audit_resolution,
            "discriminator_audit_resolution.json": (
                result.discriminator_audit_resolution
            ),
            "absence.json": result.absence,
            "bayesian.json": result.bayesian,
            "synthesis.json": result.synthesis,
            "diagnostic_matrix.json": result.diagnostic_matrix,
            "result.json": result,
        }
        for filename, artifact in artifacts.items():
            if artifact is None:
                continue
            (directory / filename).write_text(
                artifact.model_dump_json(indent=2),
                encoding="utf-8",
            )
        (directory / "report.html").write_text(
            generate_acquisition_evaluation_report(result, session, sources),
            encoding="utf-8",
        )

    def _save(self, session: AcquisitionSession) -> None:
        directory = self._session_dir(session.session_id)
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / "session.json"
        temporary = directory / "session.json.tmp"
        validated = AcquisitionSession.model_validate(session.model_dump(mode="python"))
        temporary.write_text(validated.model_dump_json(indent=2), encoding="utf-8")
        temporary.replace(target)

    def _session_lock(self, session_id: str) -> threading.RLock:
        self._session_dir(session_id)
        with self._session_locks_guard:
            return self._session_locks.setdefault(session_id, threading.RLock())

    def _session_dir(self, session_id: str) -> Path:
        if not session_id or any(
            character
            not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
            for character in session_id
        ):
            raise AcquisitionSessionError("invalid acquisition session id")
        path = (self.output_root / session_id).resolve()
        path.relative_to(self.output_root)
        return path

    def _resolve_repo_path(self, value: str) -> Path:
        path = Path(value).expanduser()
        resolved = (
            path.resolve() if path.is_absolute() else (self.repo_root / path).resolve()
        )
        allowed_roots = (self.repo_root, *self.allowed_input_roots)
        if not any(resolved.is_relative_to(root) for root in allowed_roots):
            raise AcquisitionSessionError(
                f"path escapes allowed input roots: {value}"
            )
        if not resolved.is_file():
            raise AcquisitionSessionError(f"file not found: {value}")
        return resolved

    def _relativize(self, path: Path) -> str:
        resolved = path.resolve()
        try:
            return str(resolved.relative_to(self.repo_root))
        except ValueError:
            return str(resolved)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_text(value: str) -> str:
    return _sha256_bytes(value.encode("utf-8"))


def _model_sha256(model: BaseModel) -> str:
    payload = json.dumps(
        model.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )
    return _sha256_text(payload)


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def _unique_by_id(
    records: list[Any],
    field_name: str,
    label: str,
) -> dict[str, Any]:
    keyed = {getattr(record, field_name): record for record in records}
    if len(keyed) != len(records):
        raise ValueError(f"duplicate {label} ids")
    return keyed


def _environment(name: str) -> str | None:
    import os

    return os.environ.get(name)
