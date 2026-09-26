"""Local interactive trace-execution host state and stage runner.

The host is a thin orchestration layer over the existing pipeline passes. It
creates a run record, executes one stage at a time, persists typed artifacts,
and keeps the run state readable over JSON APIs and the workbench UI.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, ContextManager, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from pt.apply_refinement import apply_refinement
from pt.bayesian import run_bayesian_policy_analysis
from pt.frozen_terminal_repair import (
    build_terminal_repair_plan,
    load_frozen_terminal_baseline,
    run_frozen_terminal_repair,
)
from pt.llm import DEFAULT_MODEL, llm_run_config
from pt.pass_absence import run_absence
from pt.pass_absence_audit import (
    apply_accepted_source_silence,
    run_source_silence_audit,
)
from pt.pass_central_claim_review import run_central_claim_review
from pt.pass_diagnostic import compute_diagnostic_matrix
from pt.pass_discriminator_audit import require_discriminator_audit_integrity
from pt.pass_extract import run_extract
from pt.pass_hypothesize import (
    refinement_evidence_delta,
    require_generation_view_integrity,
    require_hypothesis_exposure_integrity,
    run_hypothesize,
    validate_hypothesis_provenance,
)
from pt.pass_mechanism import run_mechanism_trace
from pt.pass_mechanism_audit import require_mechanism_audit_integrity
from pt.pass_partition import require_adequate_partition
from pt.pass_refine import run_refine
from pt.pass_synthesize import run_synthesize
from pt.pass_test import require_evidence_exclusion_integrity, run_test
from pt.mechanism_repair import resolve_mechanism_audit
from pt.pipeline import (
    _bind_inference_design,
    _combine_discriminator_audit_resolutions,
    _combine_partition_resolutions,
    _initial_inference_status,
    _resolve_discriminator_audit,
    _resolve_partition,
    _resolve_prior_specification,
    _source_text_sha256,
    _validate_inference_design,
    _write_discriminator_audit_artifacts,
)
from pt.report import generate_report, require_publishable_result
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import (
    AbsenceResult,
    BayesianResult,
    CentralClaimEntailmentReview,
    DiagnosticMatrix,
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisGenerationView,
    HypothesisSpace,
    InferenceDesign,
    LLMClientRuntimeBinding,
    MechanismAuditResolution,
    MechanismTraceResult,
    PartitionAudit,
    PartitionResolution,
    PriorSpecification,
    ProcessTracingResult,
    RefinementResult,
    RefinementStatus,
    SynthesisResult,
    TerminalRepairDirective,
    TerminalRepairPlan,
    TestingResult,
)
from pt.source_coverage import build_source_coverage
from pt.source_packet import (
    SourcePacket,
    load_source_packet,
    require_stable_source_ids,
)

StageId = Literal[
    "setup",
    "extract",
    "hypothesize",
    "partition",
    "test",
    "discriminator_audit",
    "absence",
    "update",
    "mechanism",
    "mechanism_audit",
    "synthesize",
    "refine",
    "central_claim_review",
]
RunStatus = Literal["ready", "running", "complete", "failed"]
RunOrigin = Literal["user", "example", "test"]
StageStatus = Literal["ready", "blocked", "running", "complete", "failed", "skipped"]

STAGE_ORDER: list[StageId] = [
    "setup",
    "extract",
    "hypothesize",
    "partition",
    "test",
    "discriminator_audit",
    "absence",
    "update",
    "mechanism",
    "mechanism_audit",
    "synthesize",
    "refine",
    "central_claim_review",
]

STAGE_GUIDES: dict[StageId, dict[str, Any]] = {
    "setup": {
        "purpose": "Validate inputs and record the run configuration.",
        "consumes": [
            "input_path",
            "source_packet_path",
            "theories_path",
            "research_question",
            "InferenceDesign",
            "PriorSpecification",
            "model and repair controls",
            "budget and refinement controls",
        ],
        "produces": ["run_config.json"],
        "audit_questions": [
            "Are the corpus, source packet, and theories wired to the same case?",
        ],
        "tooltip": "Setup pins the run configuration; it is not evidence.",
    },
    "extract": {
        "purpose": "Turn the input text into typed causal objects.",
        "consumes": ["source text", "source packet context"],
        "produces": ["ExtractionResult"],
        "audit_questions": [
            "Are extracted evidence items traceable to the input text?",
        ],
        "tooltip": "Extraction should reflect the text, not the packet metadata.",
    },
    "hypothesize": {
        "purpose": "Build rival explanations from the system-limited formulation view.",
        "consumes": [
            "HypothesisGenerationView",
            "theories",
            "research question",
        ],
        "produces": ["HypothesisSpace", "immutable exposure provenance"],
        "audit_questions": [
            "Are rival mechanisms distinct and tied to the same question?",
            "Does the recorded formulation view match the declared inference design?",
        ],
        "tooltip": (
            "The orchestrator records what was visible; the model cannot self-certify "
            "its exposure."
        ),
    },
    "partition": {
        "purpose": "Audit and gate hypothesis partition quality before diagnostic testing.",
        "consumes": ["HypothesisSpace"],
        "produces": ["PartitionAudit"],
        "audit_questions": [
            "Do any rival pairs predict the same evidence (overlap)?",
            "Could rivals be simultaneously true (complementary)?",
            "Could the leading hypothesis absorb all rivals as sub-factors?",
        ],
        "tooltip": "A blocked partition cannot advance to numerical testing.",
    },
    "test": {
        "purpose": "Assign coherent likelihood vectors while neutralizing evidence already used upstream.",
        "consumes": ["ExtractionResult", "HypothesisSpace", "PriorSpecification"],
        "produces": ["TestingResult"],
        "audit_questions": [
            "Does every evidence item cover every hypothesis?",
            "Are hypothesis-generation and prior inputs visible but excluded from updating?",
        ],
        "tooltip": "The matrix is the core diagnostic readout.",
    },
    "discriminator_audit": {
        "purpose": "Independently review every non-equal rival comparison for genuine semantic discrimination.",
        "consumes": [
            "ExtractionResult",
            "HypothesisSpace",
            "PartitionAudit",
            "TestingResult",
        ],
        "produces": ["DiscriminatorAuditResolution", "final TestingResult"],
        "audit_questions": [
            "Does the exact quote distinguish these rivals rather than merely fit both?",
            "Is actual actor use being mistaken for necessity or non-substitutability?",
            "Does the trace test the disputed causal stage and timing?",
        ],
        "tooltip": "Raw judgments remain intact; only semantically accepted comparisons enter the effective update.",
    },
    "absence": {
        "purpose": "Record missing traces that matter for the current claims.",
        "consumes": ["ExtractionResult", "HypothesisSpace", "TestingResult"],
        "produces": ["AbsenceResult"],
        "audit_questions": [
            "Is the absence actually informative for the claim scope?",
        ],
        "tooltip": "Absence should cap claims only when the missing trace matters.",
    },
    "update": {
        "purpose": "Convert the test matrix into Bayesian support and derive realized rival-pair discrimination.",
        "consumes": [
            "ExtractionResult",
            "HypothesisSpace",
            "TestingResult",
            "PriorSpecification",
        ],
        "produces": ["BayesianResult", "DiagnosticMatrix"],
        "audit_questions": [
            "Are the posterior shifts traceable to the evidence matrix?",
        ],
        "tooltip": "Support is comparative, not a truth probability.",
    },
    "mechanism": {
        "purpose": "Build a source-bounded temporal DAG and assess each transition.",
        "consumes": [
            "ExtractionResult",
            "HypothesisSpace",
            "TestingResult",
            "DiscriminatorAuditResolution",
        ],
        "produces": ["MechanismTraceResult"],
        "audit_questions": [
            "Which stages are directly observed, partially observed, or unresolved?",
            "Which arrows establish only sequence rather than causal leverage?",
            "What exact missing trace would resolve each open transition?",
        ],
        "tooltip": "Temporal order constrains the DAG; edge status carries the causal claim.",
    },
    "mechanism_audit": {
        "purpose": "Independently audit every mechanism stage and transition against the accepted corpus.",
        "consumes": [
            "MechanismTraceResult candidate",
            "ExtractionResult",
            "HypothesisSpace",
            "DiscriminatorAuditResolution",
        ],
        "produces": ["final MechanismTraceResult", "MechanismAuditResolution"],
        "audit_questions": [
            "Does each causal arrow show production rather than endpoint compatibility?",
            "Is a rival-discriminating stage or transition materially omitted?",
            "Were all corrections conservative and bound to the final hash?",
        ],
        "tooltip": "The independent critic may weaken causal claims but cannot strengthen them.",
    },
    "synthesize": {
        "purpose": "Write the analytical narrative and caveats.",
        "consumes": [
            "ExtractionResult",
            "HypothesisSpace",
            "TestingResult",
            "BayesianResult",
            "DiagnosticMatrix",
            "AbsenceResult",
            "MechanismTraceResult",
        ],
        "produces": ["SynthesisResult", "pre_review_result.json"],
        "audit_questions": [
            "Does the narrative match the typed evidence trail?",
        ],
        "tooltip": "Synthesis should explain the result, not invent it. Publication waits for terminal claim review.",
    },
    "refine": {
        "purpose": "Re-read the text and apply a bounded refinement delta.",
        "consumes": ["pre_review_result.json", "source text"],
        "produces": ["RefinementResult", "updated pre_review_result.json"],
        "audit_questions": [
            "Does the second reading change inference only when rerun?",
        ],
        "tooltip": (
            "Any material same-corpus change is re-tested and labeled exploratory "
            "post-selection."
        ),
    },
    "central_claim_review": {
        "purpose": "Inventory and independently review every final mechanism and synthesis claim before publication.",
        "consumes": [
            "pre_review_result.json",
            "ExtractionResult",
            "MechanismTraceResult",
            "SynthesisResult",
        ],
        "produces": [
            "CentralClaimEntailmentReview",
            "ProcessTracingResult",
            "report.html",
        ],
        "audit_questions": [
            "Does every final-prose span enter the claim inventory?",
            "Does each historical claim cite accepted evidence from this run?",
            "Do computational claims cite an upstream artifact rather than the final prose itself?",
        ],
        "tooltip": "Only an accepted terminal review publishes the final result and report.",
    },
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class TraceRunRequest(BaseModel):
    """Request payload for creating a host run."""

    model_config = ConfigDict(extra="forbid")

    input_path: str = Field(description="Path to the input text for the run.")
    analysis_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Stable identity shared by multiple execution attempts.",
    )
    analysis_title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="User-facing title shared by the analysis and its runs.",
    )
    run_origin: RunOrigin = Field(
        default="user",
        description="Product origin used to keep tests and examples out of user history.",
    )
    source_packet_path: str | None = Field(
        default=None, description="Optional source packet JSON."
    )
    corpus_receipt_path: str | None = Field(
        default=None,
        description="Optional immutable CorpusReceipt/v1 bound to the run inputs.",
    )
    research_question: str | None = Field(
        default=None, description="Optional pinned research question."
    )
    theories_path: str | None = Field(
        default=None, description="Optional theories text file."
    )
    prior_specification_path: str | None = Field(
        default=None,
        description="Optional typed prior-specification JSON.",
    )
    inference_design: InferenceDesign = Field(
        default_factory=InferenceDesign,
        description="Corpus-exposure design applied to hypothesis formulation.",
    )
    model: str | None = Field(
        default=None, description="Optional model override for LLM-backed stages."
    )
    prediction_audit_model: str | None = Field(
        default=None,
        description="Optional independent model for exact-quote discriminator review.",
    )
    prediction_audit_attempts: int = Field(
        default=0,
        ge=0,
        description=(
            "Optional full Pass 3 re-elicitations after semantic rejection; "
            "default zero uses conservative independent-audit enforcement."
        ),
    )
    mechanism_audit_model: str | None = Field(
        default=None,
        description="Optional independent model for mechanism stage/edge review.",
    )
    mechanism_audit_attempts: int = Field(
        default=1,
        ge=0,
        description="Maximum full-DAG replacements after a material omission.",
    )
    terminal_repair_attempts: int = Field(
        default=1,
        ge=0,
        le=3,
        description=(
            "Maximum preserved terminal mechanism-and-synthesis repair rounds "
            "after blocked publication reviews."
        ),
    )
    partition_repair_model: str | None = Field(
        default=None,
        description="Optional model used for bounded partition repair.",
    )
    partition_repair_attempts: int = Field(
        default=2,
        ge=0,
        description="Maximum bounded partition repair attempts.",
    )
    grounding_repair_model: str | None = Field(
        default=None,
        description=(
            "Optional model used to repair exact source anchors in refinement; "
            "extraction never repairs anchors."
        ),
    )
    refine: bool = Field(
        default=True, description="Whether the run should include the refine stage."
    )
    max_budget: float | None = Field(
        default=None,
        gt=0,
        description="Aggregate LLM spending admission cap shared by every call in the run.",
    )
    reasoning_effort: str | None = Field(
        default=None,
        min_length=1,
        description="Explicit llm_client reasoning effort applied to stages without an override.",
    )
    mechanism_reasoning_effort: str | None = Field(
        default=None,
        min_length=1,
        description=(
            "Optional llm_client reasoning override for independent mechanism "
            "audits. Mechanism production and bounded replacement use the base effort."
        ),
    )
    model_justification: str | None = Field(
        default=None,
        min_length=1,
        description="Durable rationale for the selected model route or routes.",
    )
    llm_timeout: int = Field(
        default=300,
        gt=0,
        description="Shared-client hard deadline per structured call in seconds.",
    )


class StageGuide(BaseModel):
    """Human-readable guide for one stage."""

    stage_id: StageId
    purpose: str
    consumes: list[str]
    produces: list[str]
    audit_questions: list[str]
    tooltip: str


class StageArtifact(BaseModel):
    """Persisted typed artifact for a stage."""

    artifact_id: str
    stage_id: StageId
    schema_name: str
    path: str
    summary: str
    provenance: dict[str, Any] = Field(default_factory=dict)


class StageExecution(BaseModel):
    """Status and outputs for one stage execution."""

    stage_id: StageId
    status: StageStatus
    started_at: str | None = None
    completed_at: str | None = None
    input_refs: list[str] = Field(default_factory=list)
    output_refs: list[str] = Field(default_factory=list)
    summary: str | None = None
    error: str | None = None
    artifacts: list[StageArtifact] = Field(default_factory=list)


class TraceRun(BaseModel):
    """Durable state for one interactive host run."""

    run_id: str
    analysis_id: str | None = None
    analysis_title: str | None = None
    run_origin: RunOrigin = "user"
    case_name: str
    input_path: str
    source_packet_path: str | None = None
    corpus_receipt_path: str | None = None
    theories_path: str | None = None
    prior_specification_path: str | None = None
    inference_design: InferenceDesign = Field(default_factory=InferenceDesign)
    research_question: str | None = None
    model: str | None = None
    prediction_audit_model: str | None = None
    prediction_audit_attempts: int = Field(default=0, ge=0)
    mechanism_audit_model: str | None = None
    mechanism_audit_attempts: int = Field(default=1, ge=0)
    terminal_repair_attempts: int = Field(default=1, ge=0, le=3)
    partition_repair_model: str | None = None
    partition_repair_attempts: int = Field(default=2, ge=0)
    grounding_repair_model: str | None = None
    refine: bool = True
    max_budget: float | None = None
    reasoning_effort: str | None = None
    mechanism_reasoning_effort: str | None = None
    model_justification: str | None = None
    llm_client_runtime: LLMClientRuntimeBinding | None = None
    llm_timeout: int = Field(default=300, gt=0)
    output_dir: str
    status: RunStatus = "ready"
    current_stage: str = "extract"
    created_at: str = Field(default_factory=_utcnow)
    updated_at: str = Field(default_factory=_utcnow)
    stages: list[StageExecution] = Field(default_factory=list)
    guides: dict[str, StageGuide] = Field(default_factory=dict)
    result_path: str | None = None
    report_path: str | None = None
    source_packet_summary: dict[str, Any] | None = None


class TraceHostError(Exception):
    """Raised when a run or stage cannot be created or advanced."""


class StageOrderError(TraceHostError):
    """Raised when a stage is requested before its prerequisites are ready."""


def build_stage_guides() -> dict[str, StageGuide]:
    """Return typed guides for every supported stage."""

    return {
        stage_id: StageGuide(stage_id=stage_id, **payload)
        for stage_id, payload in STAGE_GUIDES.items()
    }


class TraceHostStore:
    """Filesystem-backed run store and stage runner."""

    def __init__(
        self,
        repo_root: Path,
        output_root: Path | None = None,
        *,
        enforce_runtime_binding: bool = False,
    ) -> None:
        self.repo_root = repo_root
        self.output_root = output_root or (repo_root / "output" / "workbench_runs")
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.enforce_runtime_binding = enforce_runtime_binding
        self.llm_client_runtime = (
            validate_llm_client_runtime() if enforce_runtime_binding else None
        )

    def create_run(self, request: TraceRunRequest) -> TraceRun:
        """Create a new run and persist the setup state."""

        if self.enforce_runtime_binding:
            if request.reasoning_effort is None or not request.reasoning_effort.strip():
                raise TraceHostError("reasoning_effort is required for governed runs")
            if (
                request.model_justification is None
                or not request.model_justification.strip()
            ):
                raise TraceHostError(
                    "model_justification is required for governed runs"
                )
            if request.max_budget is None:
                raise TraceHostError(
                    "an aggregate max_budget is required for governed runs"
                )
        input_path = self._resolve_repo_path(request.input_path)
        if not input_path.is_file():
            raise TraceHostError(f"input file not found: {request.input_path}")
        source_packet = self._load_packet(request.source_packet_path)
        if source_packet is not None:
            try:
                require_stable_source_ids(source_packet)
            except ValueError as exc:
                raise TraceHostError(str(exc)) from exc
        corpus_receipt_path = (
            self._resolve_repo_path(request.corpus_receipt_path)
            if request.corpus_receipt_path
            else None
        )
        if corpus_receipt_path is not None and not corpus_receipt_path.is_file():
            raise TraceHostError(
                f"corpus receipt file not found: {request.corpus_receipt_path}"
            )
        if corpus_receipt_path is not None:
            try:
                receipt = json.loads(corpus_receipt_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise TraceHostError("corpus receipt is not valid JSON") from exc
            if receipt.get("schema_version") != "CorpusReceipt/v1":
                raise TraceHostError("corpus receipt must use CorpusReceipt/v1")
        theories_path = (
            self._resolve_repo_path(request.theories_path)
            if request.theories_path
            else None
        )
        if theories_path is not None and not theories_path.is_file():
            raise TraceHostError(f"theories file not found: {request.theories_path}")
        theories = (
            theories_path.read_text(encoding="utf-8").strip()
            if theories_path is not None
            else None
        )
        if theories_path is not None and not theories:
            raise TraceHostError(f"theories file is empty: {request.theories_path}")
        inference_design = _bind_inference_design(request.inference_design, theories)
        if inference_design.mode == "theory_first" and not theories:
            raise TraceHostError(
                "theory_first inference requires a non-empty theories file"
            )
        if (
            inference_design.mode == "discovery_evaluation_split"
            and source_packet is None
        ):
            raise TraceHostError("discovery_evaluation_split requires a source packet")
        prior_path = (
            self._resolve_repo_path(request.prior_specification_path)
            if request.prior_specification_path
            else None
        )
        if prior_path is not None:
            self._load_json_model(prior_path, PriorSpecification)
        research_question = (
            request.research_question.strip() if request.research_question else None
        )
        if source_packet is not None:
            packet_question = source_packet.research_question.strip()
            if research_question and research_question != packet_question:
                raise TraceHostError(
                    "research question conflicts with the accepted source packet"
                )
            research_question = packet_question
        run_id = self._make_run_id()
        output_dir = self.output_root / run_id
        output_dir.mkdir(parents=True, exist_ok=False)
        case_name = (
            source_packet.case_name if source_packet is not None else input_path.stem
        )
        analysis_id = request.analysis_id or f"analysis_{uuid4().hex}"
        analysis_title = (
            request.analysis_title.strip()
            if request.analysis_title is not None
            else case_name
        )
        run = TraceRun(
            run_id=run_id,
            analysis_id=analysis_id,
            analysis_title=analysis_title,
            run_origin=request.run_origin,
            case_name=case_name,
            input_path=self._relativize(input_path),
            source_packet_path=self._relativize(
                self._resolve_repo_path(request.source_packet_path)
            )
            if request.source_packet_path
            else None,
            corpus_receipt_path=self._relativize(corpus_receipt_path)
            if corpus_receipt_path is not None
            else None,
            theories_path=self._relativize(theories_path)
            if theories_path is not None
            else None,
            prior_specification_path=(
                self._relativize(prior_path) if prior_path is not None else None
            ),
            inference_design=inference_design,
            research_question=research_question,
            model=request.model or DEFAULT_MODEL,
            prediction_audit_model=request.prediction_audit_model,
            prediction_audit_attempts=request.prediction_audit_attempts,
            mechanism_audit_model=request.mechanism_audit_model,
            mechanism_audit_attempts=request.mechanism_audit_attempts,
            terminal_repair_attempts=request.terminal_repair_attempts,
            partition_repair_model=request.partition_repair_model,
            partition_repair_attempts=request.partition_repair_attempts,
            grounding_repair_model=request.grounding_repair_model,
            refine=request.refine,
            max_budget=request.max_budget,
            reasoning_effort=(
                request.reasoning_effort.strip()
                if request.reasoning_effort is not None
                else None
            ),
            mechanism_reasoning_effort=(
                request.mechanism_reasoning_effort.strip()
                if request.mechanism_reasoning_effort is not None
                else None
            ),
            model_justification=(
                request.model_justification.strip()
                if request.model_justification is not None
                else None
            ),
            llm_client_runtime=self.llm_client_runtime,
            llm_timeout=request.llm_timeout,
            output_dir=self._relativize(output_dir),
            status="ready",
            current_stage="extract",
            guides=build_stage_guides(),
            source_packet_summary=(
                source_packet.to_summary(request.source_packet_path).model_dump()
                if source_packet is not None
                else None
            ),
            stages=self._initial_stages(request.refine),
        )
        self._write_json(
            output_dir / "run_config.json",
            {
                **request.model_dump(),
                "research_question": research_question,
                "inference_design": inference_design.model_dump(),
            },
        )
        self._write_json(output_dir / "run.json", run.model_dump())
        if source_packet is not None and request.source_packet_path is not None:
            self._write_json(
                output_dir / "source_packet.json", source_packet.model_dump()
            )
        if corpus_receipt_path is not None:
            self._write_text(
                output_dir / "corpus_receipt.json",
                corpus_receipt_path.read_text(encoding="utf-8"),
            )
        if theories_path is not None:
            self._write_text(output_dir / "theories.txt", theories or "")
        self._write_text(
            output_dir / "input_text.txt", input_path.read_text(encoding="utf-8")
        )
        return run

    def get_run(self, run_id: str) -> TraceRun:
        """Load a run from disk."""

        path = self._run_dir(run_id) / "run.json"
        if not path.is_file():
            raise TraceHostError(f"run not found: {run_id}")
        return TraceRun.model_validate(json.loads(path.read_text(encoding="utf-8")))

    def list_runs(self, *, limit: int = 20) -> list[TraceRun]:
        """Load the most recently updated durable runs."""

        if limit < 1 or limit > 10_000:
            raise TraceHostError("run list limit must be between 1 and 10000")
        runs: list[TraceRun] = []
        for path in self.output_root.glob("run_*/run.json"):
            try:
                runs.append(
                    TraceRun.model_validate(
                        json.loads(path.read_text(encoding="utf-8"))
                    )
                )
            except (OSError, json.JSONDecodeError, ValueError) as exc:
                raise TraceHostError(f"invalid durable run record: {path}") from exc
        runs.sort(key=lambda run: run.updated_at, reverse=True)
        return runs[:limit]

    @staticmethod
    def _phase_llm_config(
        run: TraceRun,
        phase: str,
    ) -> ContextManager[None]:
        """Apply the audit override only to independent mechanism review calls."""

        effort = (
            run.mechanism_reasoning_effort
            if phase == "mechanism_audit" and run.mechanism_reasoning_effort is not None
            else run.reasoning_effort
        )
        return llm_run_config(
            max_budget=run.max_budget,
            budget_scope_trace_id=run.run_id,
            reasoning_effort=effort,
            model_justification=run.model_justification,
            llm_timeout=run.llm_timeout,
        )

    def run_stage(
        self, run_id: str, stage_id: StageId, *, force: bool = False
    ) -> dict[str, Any]:
        """Execute one stage and persist the typed artifact."""

        run = self.get_run(run_id)
        self._validate_stage_order(run, stage_id)
        stage = self._get_stage(run, stage_id)
        if stage.status == "complete" and not force:
            return {
                "ok": True,
                "run": self._serialize_run(run),
                "stage": stage.model_dump(),
                "artifacts": [artifact.model_dump() for artifact in stage.artifacts],
            }
        if stage_id == "setup":
            raise StageOrderError("setup is completed when the run is created")
        stage.started_at = _utcnow()
        stage.status = "running"
        stage.error = None
        run.status = "running"
        run.current_stage = stage_id
        run.updated_at = _utcnow()
        self._save_run(run)
        try:
            with llm_run_config(
                max_budget=run.max_budget,
                budget_scope_trace_id=run.run_id,
                reasoning_effort=run.reasoning_effort,
                model_justification=run.model_justification,
                llm_timeout=run.llm_timeout,
            ):
                artifact = self._execute_stage(run, stage_id)
            stage.completed_at = _utcnow()
            stage.status = "complete"
            stage.artifacts = [artifact]
            stage.summary = artifact.summary
            stage.output_refs = [Path(artifact.path).name]
            if not stage.input_refs:
                stage.input_refs = self._default_inputs_for_stage(run, stage_id)
            self._advance_run_state(run, stage_id)
            self._save_run(run)
            return {
                "ok": True,
                "run": self._serialize_run(run),
                "stage": stage.model_dump(),
                "artifacts": [artifact.model_dump()],
            }
        except Exception as exc:
            stage.completed_at = _utcnow()
            stage.status = "failed"
            stage.error = f"{exc.__class__.__name__}: {exc}"
            run.status = "failed"
            run.current_stage = stage_id
            run.updated_at = _utcnow()
            self._save_run(run)
            raise

    def _execute_stage(self, run: TraceRun, stage_id: StageId) -> StageArtifact:
        output_dir = self._run_dir(run.run_id)
        stage_trace_id = f"{run.run_id}/{stage_id}"
        text = self._read_text(self._resolve_repo_path(run.input_path))
        packet = self._load_packet(run.source_packet_path)
        source_context = packet.to_prompt_context() if packet is not None else None
        source_packet_ids = (
            require_stable_source_ids(packet) if packet is not None else []
        )
        source_packet_markers = (
            {
                source.source_id.strip(): list(source.text_markers)
                for source in packet.source_candidates
                if source.source_id is not None
            }
            if packet is not None
            else None
        )
        theories = (
            self._read_text(self._resolve_repo_path(run.theories_path)).strip()
            if run.theories_path
            else None
        )
        if stage_id == "extract":
            extraction = run_extract(
                text,
                model=run.model,
                source_packet_context=source_context,
                source_packet_ids=source_packet_ids,
                source_packet_markers=source_packet_markers,
                trace_id=stage_trace_id,
            )
            self._write_json(output_dir / "extraction.json", extraction.model_dump())
            return self._artifact(
                stage_id,
                "ExtractionResult",
                output_dir / "extraction.json",
                f"{len(extraction.events)} events, {len(extraction.evidence)} evidence items, {len(extraction.mechanisms)} mechanisms",
                trace_id=stage_trace_id,
            )
        if stage_id == "hypothesize":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            generation_view = _validate_inference_design(
                run.inference_design,
                extraction,
                packet,
                theories,
            )
            hypothesis_space = run_hypothesize(
                extraction,
                model=run.model,
                theories=theories,
                research_question=run.research_question,
                source_packet_context=(
                    source_context
                    if run.inference_design.mode == "exploratory_full_corpus"
                    else None
                ),
                generation_view=generation_view,
                trace_id=stage_trace_id,
            )
            self._write_json(
                output_dir / "hypothesis_generation_view.json",
                generation_view.model_dump(),
            )
            self._write_json(
                output_dir / "hypothesis_space.json", hypothesis_space.model_dump()
            )
            return self._artifact(
                stage_id,
                "HypothesisSpace",
                output_dir / "hypothesis_space.json",
                f"{len(hypothesis_space.hypotheses)} hypotheses",
                trace_id=stage_trace_id,
            )
        if stage_id == "partition":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            generation_view = self._load_json_model(
                output_dir / "hypothesis_generation_view.json",
                HypothesisGenerationView,
            )
            hypothesis_space, partition_audit, resolution = _resolve_partition(
                extraction,
                hypothesis_space,
                generation_view=generation_view,
                model=run.model,
                repair_model=run.partition_repair_model,
                trace_id=stage_trace_id,
                output_dir=str(output_dir),
                verbose=False,
                repair_attempts=run.partition_repair_attempts,
                initial_action="interactive_stage_audit",
            )
            self._write_json(
                output_dir / "partition.json", partition_audit.model_dump()
            )
            self._write_json(
                output_dir / "partition_resolution.json",
                resolution.model_dump(),
            )
            self._write_json(
                output_dir / "hypothesis_space.json",
                hypothesis_space.model_dump(),
            )
            n_pairs = len(partition_audit.rival_pairs)
            warning_count = len(partition_audit.decision_warnings)
            quality = partition_audit.overall_quality
            summary = f"{n_pairs} rival pairs, quality={quality}"
            if warning_count:
                summary += f", {warning_count} advisory warning(s)"
            return self._artifact(
                stage_id,
                "PartitionAudit",
                output_dir / "partition.json",
                summary,
                trace_id=stage_trace_id,
            )
        if stage_id == "test":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            partition_audit = self._load_json_model(
                output_dir / "partition.json",
                PartitionAudit,
            )
            require_adequate_partition(hypothesis_space, partition_audit)
            generation_view = self._load_json_model(
                output_dir / "hypothesis_generation_view.json",
                HypothesisGenerationView,
            )
            validate_hypothesis_provenance(
                extraction,
                hypothesis_space,
                generation_view,
            )
            require_hypothesis_exposure_integrity(
                extraction,
                hypothesis_space,
                generation_view,
            )
            supplied_prior = (
                self._load_json_model(
                    self._resolve_repo_path(run.prior_specification_path),
                    PriorSpecification,
                )
                if run.prior_specification_path
                else None
            )
            prior_specification = _resolve_prior_specification(
                extraction,
                hypothesis_space,
                supplied_prior,
            )
            self._write_json(
                output_dir / "prior_specification.json",
                prior_specification.model_dump(),
            )
            testing = run_test(
                extraction,
                hypothesis_space,
                partition_audit,
                model=run.model,
                trace_id=stage_trace_id,
                prior_evidence_ids=prior_specification.evidence_ids,
                source_scope_context=source_context,
            )
            self._write_json(output_dir / "testing.json", testing.model_dump())
            return self._artifact(
                stage_id,
                "TestingResult",
                output_dir / "testing.json",
                f"{len(testing.evidence_likelihoods)} likelihood vectors",
                trace_id=stage_trace_id,
            )
        if stage_id == "discriminator_audit":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            partition_audit = self._load_json_model(
                output_dir / "partition.json", PartitionAudit
            )
            testing = self._load_json_model(output_dir / "testing.json", TestingResult)
            prior_specification = self._load_json_model(
                output_dir / "prior_specification.json", PriorSpecification
            )
            testing, discriminator_resolution = _resolve_discriminator_audit(
                extraction,
                hypothesis_space,
                partition_audit,
                testing,
                analyst_model=run.model,
                audit_model=(
                    run.prediction_audit_model
                    or run.partition_repair_model
                    or run.model
                ),
                trace_id=stage_trace_id,
                prior_evidence_ids=prior_specification.evidence_ids,
                repair_attempts=run.prediction_audit_attempts,
                output_dir=str(output_dir),
                verbose=False,
                pass_label="[Interactive]",
            )
            self._write_json(output_dir / "testing.json", testing.model_dump())
            self._write_json(
                output_dir / "discriminator_audit_resolution.json",
                discriminator_resolution.model_dump(),
            )
            audit = discriminator_resolution.final_audit
            return self._artifact(
                stage_id,
                "DiscriminatorAuditResolution",
                output_dir / "discriminator_audit_resolution.json",
                (
                    f"{audit.accepted_count}/{len(audit.candidates)} candidates accepted "
                    f"after {len(discriminator_resolution.attempts)} audit attempt(s)"
                ),
                trace_id=stage_trace_id,
            )
        if stage_id == "absence":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            testing = self._load_json_model(output_dir / "testing.json", TestingResult)
            partition_audit = self._load_json_model(
                output_dir / "partition.json", PartitionAudit
            )
            discriminator_resolution = self._load_json_model(
                output_dir / "discriminator_audit_resolution.json",
                DiscriminatorAuditResolution,
            )
            require_discriminator_audit_integrity(
                discriminator_resolution,
                extraction,
                hypothesis_space,
                partition_audit,
                testing,
            )
            absence = run_absence(
                extraction,
                hypothesis_space,
                testing,
                model=run.model,
                trace_id=stage_trace_id,
                source_scope_context=source_context,
            )
            self._write_json(output_dir / "absence.json", absence.model_dump())
            damaging = sum(
                1 for item in absence.evaluations if item.severity == "damaging"
            )
            return self._artifact(
                stage_id,
                "AbsenceResult",
                output_dir / "absence.json",
                f"{len(absence.evaluations)} absence findings, {damaging} damaging",
                trace_id=stage_trace_id,
            )
        if stage_id == "update":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            testing = self._load_json_model(output_dir / "testing.json", TestingResult)
            partition_audit = self._load_json_model(
                output_dir / "partition.json",
                PartitionAudit,
            )
            discriminator_resolution = self._load_json_model(
                output_dir / "discriminator_audit_resolution.json",
                DiscriminatorAuditResolution,
            )
            require_discriminator_audit_integrity(
                discriminator_resolution,
                extraction,
                hypothesis_space,
                partition_audit,
                testing,
            )
            prior_specification = self._load_json_model(
                output_dir / "prior_specification.json",
                PriorSpecification,
            )
            absence = self._load_json_model(output_dir / "absence.json", AbsenceResult)
            source_coverage = (
                build_source_coverage(packet, text, extraction)
                if packet is not None
                else None
            )
            source_opportunity_ids = (
                [
                    item.source_id
                    for item in source_coverage.items
                    if item.covered_in_input
                ]
                if source_coverage is not None
                else []
            )
            bayesian_testing = testing
            confirmatory_absence = (
                run.inference_design.mode
                in {"theory_first", "discovery_evaluation_split"}
                and bool(source_opportunity_ids)
                and bool(absence.source_silence_likelihoods)
            )
            evidence_types = {
                evidence.id: evidence.evidence_type for evidence in extraction.evidence
            }
            if confirmatory_absence:
                absence_audit = run_source_silence_audit(
                    absence,
                    testing=testing,
                    extraction=extraction,
                    source_scope_context=source_context or "",
                    inference_mode=run.inference_design.mode,
                    hypothesis_ids=[
                        hypothesis.id for hypothesis in hypothesis_space.hypotheses
                    ],
                    source_ids=source_opportunity_ids,
                    model=(
                        run.prediction_audit_model
                        or run.partition_repair_model
                        or run.model
                    ),
                    trace_id=f"{stage_trace_id}/absence-audit",
                )
                bayesian_testing = apply_accepted_source_silence(
                    testing,
                    extraction,
                    absence,
                    absence_audit,
                )
                no_absence_bayesian = run_bayesian_policy_analysis(
                    testing,
                    [hypothesis.id for hypothesis in hypothesis_space.hypotheses],
                    priors=prior_specification.weights,
                    include_residual=True,
                    evidence_types=evidence_types,
                )
                absence = absence.model_copy(
                    update={
                        "source_silence_audit_resolution": absence_audit,
                        "absence_adjusted_testing": bayesian_testing,
                        "no_absence_bayesian": no_absence_bayesian,
                    },
                    deep=True,
                )
                self._write_json(
                    output_dir / "absence_audit_resolution.json",
                    absence_audit.model_dump(),
                )
                self._write_json(
                    output_dir / "absence_adjusted_testing.json",
                    bayesian_testing.model_dump(),
                )
                self._write_json(output_dir / "absence.json", absence.model_dump())
            bayesian = run_bayesian_policy_analysis(
                bayesian_testing,
                [hypothesis.id for hypothesis in hypothesis_space.hypotheses],
                priors=prior_specification.weights,
                include_residual=True,
                evidence_types=evidence_types,
            )
            diagnostic_matrix = compute_diagnostic_matrix(
                testing,
                hypothesis_space,
                partition_audit,
                {
                    evidence.id
                    for evidence in extraction.evidence
                    if evidence.evidence_type == "interpretive"
                },
            )
            self._write_json(output_dir / "bayesian.json", bayesian.model_dump())
            self._write_json(
                output_dir / "diagnostic_matrix.json",
                diagnostic_matrix.model_dump(),
            )
            capped = len(diagnostic_matrix.pairs_without_discriminators)
            return self._artifact(
                stage_id,
                "BayesianResult",
                output_dir / "bayesian.json",
                (
                    f"Top support {bayesian.posteriors[0].final_posterior:.3f}; "
                    f"{capped} rival pair(s) without realized discriminators"
                    if bayesian.posteriors
                    else "No posteriors"
                ),
                trace_id=stage_trace_id,
            )
        if stage_id == "mechanism":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            testing = self._load_json_model(output_dir / "testing.json", TestingResult)
            partition_audit = self._load_json_model(
                output_dir / "partition.json",
                PartitionAudit,
            )
            discriminator_resolution = self._load_json_model(
                output_dir / "discriminator_audit_resolution.json",
                DiscriminatorAuditResolution,
            )
            mechanism_trace = run_mechanism_trace(
                extraction,
                hypothesis_space,
                partition_audit,
                testing,
                discriminator_resolution,
                model=run.model,
                trace_id=stage_trace_id,
                source_scope_context=source_context,
            )
            self._write_json(
                output_dir / "mechanism_trace_candidate.json",
                mechanism_trace.model_dump(),
            )
            supported = sum(
                edge.status == "supported_causal_link" for edge in mechanism_trace.edges
            )
            unresolved = sum(
                edge.status == "unresolved_link" for edge in mechanism_trace.edges
            )
            return self._artifact(
                stage_id,
                "MechanismTraceResult",
                output_dir / "mechanism_trace_candidate.json",
                f"{len(mechanism_trace.stages)} candidate stages; {supported} supported and {unresolved} unresolved links",
                trace_id=stage_trace_id,
            )
        if stage_id == "mechanism_audit":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            testing = self._load_json_model(output_dir / "testing.json", TestingResult)
            partition_audit = self._load_json_model(
                output_dir / "partition.json", PartitionAudit
            )
            discriminator_resolution = self._load_json_model(
                output_dir / "discriminator_audit_resolution.json",
                DiscriminatorAuditResolution,
            )
            candidate = self._load_json_model(
                output_dir / "mechanism_trace_candidate.json",
                MechanismTraceResult,
            )
            mechanism_trace, mechanism_resolution = resolve_mechanism_audit(
                candidate,
                extraction,
                hypothesis_space,
                partition_audit,
                testing,
                discriminator_resolution,
                analyst_model=run.model,
                audit_model=run.mechanism_audit_model or run.model,
                trace_id=stage_trace_id,
                repair_attempts=run.mechanism_audit_attempts,
                output_dir=str(output_dir),
                verbose=True,
                source_scope_context=source_context,
                phase_context_factory=lambda phase: self._phase_llm_config(run, phase),
            )
            return self._artifact(
                stage_id,
                "MechanismAuditResolution",
                output_dir / "mechanism_audit_resolution.json",
                (
                    f"Accepted after {len(mechanism_resolution.attempts)} audit(s); "
                    f"{len(mechanism_resolution.corrections)} conservative correction(s), "
                    f"{len(mechanism_trace.edges)} final edges"
                ),
                trace_id=stage_trace_id,
            )
        if stage_id == "synthesize":
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            testing = self._load_json_model(output_dir / "testing.json", TestingResult)
            absence = self._load_json_model(output_dir / "absence.json", AbsenceResult)
            bayesian = self._load_json_model(
                output_dir / "bayesian.json", BayesianResult
            )
            diagnostic_matrix = self._load_json_model(
                output_dir / "diagnostic_matrix.json",
                DiagnosticMatrix,
            )
            partition_audit = self._load_json_model(
                output_dir / "partition.json",
                PartitionAudit,
            )
            mechanism_trace = self._load_json_model(
                output_dir / "mechanism_trace.json",
                MechanismTraceResult,
            )
            mechanism_audit_resolution = self._load_json_model(
                output_dir / "mechanism_audit_resolution.json",
                MechanismAuditResolution,
            )
            require_mechanism_audit_integrity(
                mechanism_audit_resolution,
                mechanism_trace,
                extraction,
                hypothesis_space,
            )
            synthesis = run_synthesize(
                extraction,
                hypothesis_space,
                testing,
                bayesian,
                absence,
                diagnostic_matrix,
                partition_audit,
                mechanism_trace,
                model=run.model,
                trace_id=stage_trace_id,
                source_scope_context=source_context,
            )
            self._write_json(output_dir / "synthesis.json", synthesis.model_dump())
            result = self._build_result(
                run,
                extraction,
                hypothesis_space,
                testing,
                mechanism_trace,
                mechanism_audit_resolution,
                absence,
                bayesian,
                synthesis,
                packet,
            )
            self._write_json(output_dir / "pre_review_result.json", result.model_dump())
            return self._artifact(
                stage_id,
                "ProcessTracingResult",
                output_dir / "pre_review_result.json",
                f"{len(synthesis.verdicts)} verdicts; terminal claim review required",
                trace_id=stage_trace_id,
            )
        if stage_id == "refine":
            if not run.refine:
                raise TraceHostError("refine stage is disabled for this run")
            extraction = self._load_json_model(
                output_dir / "extraction.json", ExtractionResult
            )
            hypothesis_space = self._load_json_model(
                output_dir / "hypothesis_space.json", HypothesisSpace
            )
            testing = self._load_json_model(output_dir / "testing.json", TestingResult)
            absence = self._load_json_model(output_dir / "absence.json", AbsenceResult)
            bayesian = self._load_json_model(
                output_dir / "bayesian.json", BayesianResult
            )
            mechanism_trace = self._load_json_model(
                output_dir / "mechanism_trace.json",
                MechanismTraceResult,
            )
            mechanism_audit_resolution = self._load_json_model(
                output_dir / "mechanism_audit_resolution.json",
                MechanismAuditResolution,
            )
            synthesis = self._load_json_model(
                output_dir / "synthesis.json", SynthesisResult
            )
            prior_specification = self._load_json_model(
                output_dir / "prior_specification.json",
                PriorSpecification,
            )
            partition_audit = self._load_json_model(
                output_dir / "partition.json",
                PartitionAudit,
            )
            discriminator_audit_resolution = self._load_json_model(
                output_dir / "discriminator_audit_resolution.json",
                DiscriminatorAuditResolution,
            )
            # Preserve pre-refinement state for the delta board visual audit.
            pre_refine_dir = output_dir / "pre_refine"
            pre_refine_dir.mkdir(exist_ok=True)
            for name in (
                "extraction.json",
                "hypothesis_space.json",
                "prior_specification.json",
                "testing.json",
                "discriminator_audit.json",
                "discriminator_audit_resolution.json",
                "absence.json",
                "bayesian.json",
                "diagnostic_matrix.json",
                "mechanism_trace.json",
                "mechanism_audit_resolution.json",
                "synthesis.json",
            ):
                src = output_dir / name
                if src.is_file():
                    (pre_refine_dir / name).write_bytes(src.read_bytes())
            refinement = run_refine(
                text,
                extraction,
                hypothesis_space,
                bayesian,
                absence,
                synthesis,
                model=run.model,
                repair_model=run.grounding_repair_model,
                source_packet_ids=source_packet_ids,
                trace_id=stage_trace_id,
            )
            self._write_json(output_dir / "refinement.json", refinement.model_dump())
            refinement_status: RefinementStatus = "no_changes"
            post_selection_evidence_ids: list[str] = []
            if refinement.has_material_changes():
                refinement_status = "applied"
                generation_view = self._load_json_model(
                    output_dir / "hypothesis_generation_view.json",
                    HypothesisGenerationView,
                )
                extraction, hypothesis_space = apply_refinement(
                    extraction,
                    hypothesis_space,
                    refinement,
                    verbose=False,
                )
                validate_hypothesis_provenance(
                    extraction,
                    hypothesis_space,
                    generation_view,
                )
                added_ids, removed_ids = refinement_evidence_delta(refinement)
                require_generation_view_integrity(
                    extraction,
                    run.inference_design,
                    generation_view,
                    added_evidence_ids=added_ids,
                    removed_evidence_ids=removed_ids,
                )
                post_selection_evidence_ids = [item.id for item in extraction.evidence]
                hypotheses_changed = any(
                    item.refinement_type != "merge_suggestion"
                    for item in refinement.hypothesis_refinements
                )
                if hypotheses_changed:
                    previous_resolution = self._load_json_model(
                        output_dir / "partition_resolution.json",
                        PartitionResolution,
                    )
                    hypothesis_space, partition_audit, later_resolution = (
                        _resolve_partition(
                            extraction,
                            hypothesis_space,
                            generation_view=generation_view,
                            model=run.model,
                            repair_model=run.partition_repair_model,
                            trace_id=f"{stage_trace_id}/partition",
                            output_dir=str(output_dir),
                            verbose=False,
                            repair_attempts=run.partition_repair_attempts,
                            initial_action="refinement_reaudit",
                        )
                    )
                    combined_resolution = _combine_partition_resolutions(
                        previous_resolution,
                        later_resolution,
                    )
                    self._write_json(
                        output_dir / "partition_resolution.json",
                        combined_resolution.model_dump(),
                    )
                prior_specification = _resolve_prior_specification(
                    extraction,
                    hypothesis_space,
                    prior_specification,
                )
                testing = run_test(
                    extraction,
                    hypothesis_space,
                    partition_audit,
                    model=run.model,
                    trace_id=stage_trace_id,
                    prior_evidence_ids=prior_specification.evidence_ids,
                    post_selection_evidence_ids=post_selection_evidence_ids,
                )
                testing, refined_discriminator_resolution = (
                    _resolve_discriminator_audit(
                        extraction,
                        hypothesis_space,
                        partition_audit,
                        testing,
                        analyst_model=run.model,
                        audit_model=(
                            run.prediction_audit_model
                            or run.partition_repair_model
                            or run.model
                        ),
                        trace_id=f"{stage_trace_id}/testing",
                        prior_evidence_ids=prior_specification.evidence_ids,
                        post_selection_evidence_ids=post_selection_evidence_ids,
                        repair_attempts=run.prediction_audit_attempts,
                        output_dir=str(output_dir),
                        verbose=False,
                        pass_label="[Interactive refined]",
                    )
                )
                discriminator_audit_resolution = (
                    _combine_discriminator_audit_resolutions(
                        discriminator_audit_resolution,
                        refined_discriminator_resolution,
                    )
                )
                _write_discriminator_audit_artifacts(
                    str(output_dir),
                    discriminator_audit_resolution,
                )
                absence = run_absence(
                    extraction,
                    hypothesis_space,
                    testing,
                    model=run.model,
                    trace_id=stage_trace_id,
                    source_scope_context=source_context,
                )
                bayesian = run_bayesian_policy_analysis(
                    testing,
                    [hypothesis.id for hypothesis in hypothesis_space.hypotheses],
                    priors=prior_specification.weights,
                    include_residual=True,
                    evidence_types={
                        evidence.id: evidence.evidence_type
                        for evidence in extraction.evidence
                    },
                )
                diagnostic_matrix = compute_diagnostic_matrix(
                    testing,
                    hypothesis_space,
                    partition_audit,
                    {
                        evidence.id
                        for evidence in extraction.evidence
                        if evidence.evidence_type == "interpretive"
                    },
                )
                mechanism_trace = run_mechanism_trace(
                    extraction,
                    hypothesis_space,
                    partition_audit,
                    testing,
                    discriminator_audit_resolution,
                    model=run.model,
                    trace_id=stage_trace_id,
                    source_scope_context=source_context,
                )
                mechanism_trace, mechanism_audit_resolution = resolve_mechanism_audit(
                    mechanism_trace,
                    extraction,
                    hypothesis_space,
                    partition_audit,
                    testing,
                    discriminator_audit_resolution,
                    analyst_model=run.model,
                    audit_model=run.mechanism_audit_model or run.model,
                    trace_id=f"{stage_trace_id}/mechanism",
                    repair_attempts=run.mechanism_audit_attempts,
                    output_dir=str(output_dir),
                    verbose=False,
                    pass_label="[Interactive refined]",
                    source_scope_context=source_context,
                    phase_context_factory=lambda phase: self._phase_llm_config(
                        run, phase
                    ),
                )
                synthesis = run_synthesize(
                    extraction,
                    hypothesis_space,
                    testing,
                    bayesian,
                    absence,
                    diagnostic_matrix,
                    partition_audit,
                    mechanism_trace,
                    model=run.model,
                    trace_id=stage_trace_id,
                    source_scope_context=source_context,
                )
                self._write_json(
                    output_dir / "extraction.json", extraction.model_dump()
                )
                self._write_json(
                    output_dir / "hypothesis_space.json", hypothesis_space.model_dump()
                )
                self._write_json(
                    output_dir / "prior_specification.json",
                    prior_specification.model_dump(),
                )
                self._write_json(output_dir / "testing.json", testing.model_dump())
                self._write_json(output_dir / "absence.json", absence.model_dump())
                self._write_json(output_dir / "bayesian.json", bayesian.model_dump())
                self._write_json(
                    output_dir / "diagnostic_matrix.json",
                    diagnostic_matrix.model_dump(),
                )
                self._write_json(
                    output_dir / "mechanism_trace.json",
                    mechanism_trace.model_dump(),
                )
                self._write_json(output_dir / "synthesis.json", synthesis.model_dump())
            result = self._build_result(
                run,
                extraction,
                hypothesis_space,
                testing,
                mechanism_trace,
                mechanism_audit_resolution,
                absence,
                bayesian,
                synthesis,
                packet,
                refinement,
                refinement_status=refinement_status,
                post_selection_evidence_ids=post_selection_evidence_ids,
            )
            self._write_json(output_dir / "pre_review_result.json", result.model_dump())
            return self._artifact(
                stage_id,
                "RefinementResult",
                output_dir / "refinement.json",
                f"{len(refinement.new_evidence)} new evidence, {len(refinement.hypothesis_refinements)} hypothesis refinements",
                trace_id=stage_trace_id,
            )
        if stage_id == "central_claim_review":
            result = self._load_json_model(
                output_dir / "pre_review_result.json",
                ProcessTracingResult,
            )
            if result.mechanism_trace is None:
                raise TraceHostError("terminal claim review requires a mechanism trace")
            review: CentralClaimEntailmentReview | None = None
            completed_repair_rounds = 0
            cumulative_directives: list[TerminalRepairDirective] = []
            cumulative_directive_identities: set[tuple[str, str, str]] = set()
            for repair_round in range(1, run.terminal_repair_attempts + 1):
                prior_repair_dir = output_dir / (
                    "terminal_repair"
                    if repair_round == 1
                    else f"terminal_repair_{repair_round}"
                )
                prior_review_path = prior_repair_dir / "central_claim_review.json"
                prior_trace_path = prior_repair_dir / "mechanism_trace.json"
                prior_audit_path = prior_repair_dir / "mechanism_audit_resolution.json"
                prior_synthesis_path = prior_repair_dir / "synthesis.json"
                if not all(
                    path.is_file()
                    for path in (
                        prior_review_path,
                        prior_trace_path,
                        prior_audit_path,
                        prior_synthesis_path,
                    )
                ):
                    break
                prior_audit = self._load_json_model(
                    prior_audit_path, MechanismAuditResolution
                )
                if prior_audit.status != "accepted":
                    break
                review = self._load_json_model(
                    prior_review_path, CentralClaimEntailmentReview
                )
                result = result.model_copy(
                    update={
                        "mechanism_trace": self._load_json_model(
                            prior_trace_path, MechanismTraceResult
                        ),
                        "mechanism_audit_resolution": prior_audit,
                        "synthesis": self._load_json_model(
                            prior_synthesis_path, SynthesisResult
                        ),
                        "central_claim_review": review,
                    },
                    deep=True,
                )
                prior_plan_path = prior_repair_dir / "terminal_repair_plan.json"
                if repair_round == 1 and not prior_plan_path.is_file():
                    prior_plan_path = output_dir / "terminal_repair_plan.json"
                if prior_plan_path.is_file():
                    prior_plan = self._load_json_model(
                        prior_plan_path, TerminalRepairPlan
                    )
                    for directive in prior_plan.directives:
                        identity = (
                            directive.target_kind,
                            directive.target_id,
                            directive.forbidden_statement.casefold(),
                        )
                        if identity not in cumulative_directive_identities:
                            cumulative_directives.append(
                                directive.model_copy(deep=True)
                            )
                            cumulative_directive_identities.add(identity)
                completed_repair_rounds = repair_round
                if review.status == "accepted":
                    break

            if review is None:
                review = run_central_claim_review(
                    result.extraction,
                    result.mechanism_trace,
                    result.synthesis,
                    hypothesis_space=result.hypothesis_space,
                    absence=result.absence,
                    model=run.model,
                    trace_id=stage_trace_id,
                    output_dir=output_dir,
                    testing=result.testing,
                    bayesian=result.bayesian,
                    diagnostic_matrix=result.diagnostic_matrix,
                    discriminator_audit_resolution=(
                        result.discriminator_audit_resolution
                    ),
                )
            if review.status != "accepted":
                if completed_repair_rounds == 0:
                    self._write_json(
                        output_dir / "central_claim_review_initial.json",
                        review.model_dump(),
                    )
                if run.terminal_repair_attempts == 0:
                    raise TraceHostError(
                        "central claim review blocked publication and terminal "
                        "repair is disabled"
                    )
                if completed_repair_rounds >= run.terminal_repair_attempts:
                    raise TraceHostError(
                        "terminal claim review blocked publication after all "
                        f"{run.terminal_repair_attempts} configured repair round(s); "
                        "every completed round remains persisted"
                    )
                latest_repair_plan = build_terminal_repair_plan(review)
                for directive in latest_repair_plan.directives:
                    identity = (
                        directive.target_kind,
                        directive.target_id,
                        directive.forbidden_statement.casefold(),
                    )
                    if identity not in cumulative_directive_identities:
                        cumulative_directives.append(directive.model_copy(deep=True))
                        cumulative_directive_identities.add(identity)
                synthesis_only_round = all(
                    directive.target_kind == "synthesis"
                    for directive in latest_repair_plan.directives
                )
                repair_plan = (
                    latest_repair_plan
                    if synthesis_only_round
                    else TerminalRepairPlan(directives=cumulative_directives)
                )
                next_repair_round = completed_repair_rounds + 1
                repair_dir = output_dir / (
                    "terminal_repair"
                    if next_repair_round == 1
                    else f"terminal_repair_{next_repair_round}"
                )
                repair_dir.mkdir(parents=True, exist_ok=True)
                self._write_json(
                    repair_dir / "terminal_repair_plan.json",
                    repair_plan.model_dump(),
                )
                if next_repair_round == 1:
                    self._write_json(
                        output_dir / "terminal_repair_plan.json",
                        repair_plan.model_dump(),
                    )
                baseline_path = repair_dir / "baseline_result.json"
                if not baseline_path.is_file():
                    self._write_json(baseline_path, result.model_dump())
                audit_path = repair_dir / "mechanism_audit_resolution.json"
                candidate_path = (
                    repair_dir / "mechanism_trace.json"
                    if audit_path.is_file()
                    else repair_dir / "mechanism_candidate.json"
                )
                synthesis_path = repair_dir / "synthesis.json"
                mechanism_candidate = (
                    self._load_json_model(candidate_path, MechanismTraceResult)
                    if candidate_path.is_file()
                    else None
                )
                repair_audit = (
                    self._load_json_model(audit_path, MechanismAuditResolution)
                    if audit_path.is_file()
                    else None
                )
                if repair_audit is not None and repair_audit.status != "accepted":
                    archive_index = 1
                    while (
                        repair_dir
                        / f"mechanism_audit_resolution_blocked_{archive_index}.json"
                    ).exists():
                        archive_index += 1
                    blocked_audit_path = (
                        repair_dir
                        / f"mechanism_audit_resolution_blocked_{archive_index}.json"
                    )
                    blocked_audit_path.write_bytes(audit_path.read_bytes())
                    repair_audit = None
                repair_synthesis = (
                    self._load_json_model(synthesis_path, SynthesisResult)
                    if synthesis_path.is_file()
                    else None
                )

                try:
                    outcome = run_frozen_terminal_repair(
                        load_frozen_terminal_baseline(baseline_path),
                        repair_plan,
                        model=run.model,
                        trace_id=(
                            f"{stage_trace_id}/terminal-repair-{next_repair_round}"
                        ),
                        output_dir=repair_dir,
                        terminal_num_retries=3,
                        terminal_mechanism_repair_attempts=0,
                        mechanism_candidate=mechanism_candidate,
                        mechanism_audit_resolution=repair_audit,
                        synthesis=repair_synthesis,
                        initial_review=review,
                        surgical_synthesis_repair=synthesis_only_round,
                        phase_context_factory=lambda phase: self._phase_llm_config(
                            run, phase
                        ),
                    )
                except ValueError as exc:
                    raise TraceHostError(
                        f"bounded terminal repair did not clear publication: {exc}"
                    ) from exc
                result = outcome.result
                repaired_review = result.central_claim_review
                if repaired_review is None:
                    raise TraceHostError(
                        "bounded terminal repair returned no final claim review"
                    )
                review = repaired_review
                self._write_json(
                    output_dir / "mechanism_trace.json",
                    result.mechanism_trace.model_dump()
                    if result.mechanism_trace is not None
                    else None,
                )
                self._write_json(
                    output_dir / "mechanism_audit_resolution.json",
                    result.mechanism_audit_resolution.model_dump()
                    if result.mechanism_audit_resolution is not None
                    else None,
                )
                self._write_json(
                    output_dir / "synthesis.json", result.synthesis.model_dump()
                )
            else:
                result.central_claim_review = review
            self._write_json(
                output_dir / "central_claim_review.json", review.model_dump()
            )
            require_publishable_result(result)
            self._write_json(output_dir / "result.json", result.model_dump())
            self._write_text(output_dir / "report.html", generate_report(result))
            run.result_path = self._relativize(output_dir / "result.json")
            run.report_path = self._relativize(output_dir / "report.html")
            return self._artifact(
                stage_id,
                "CentralClaimEntailmentReview",
                output_dir / "central_claim_review.json",
                f"{len(review.claims)} reviewed claims; final report published",
                trace_id=stage_trace_id,
            )
        raise TraceHostError(f"unsupported stage: {stage_id}")

    def _build_result(
        self,
        run: TraceRun,
        extraction: ExtractionResult,
        hypothesis_space: HypothesisSpace,
        testing: TestingResult,
        mechanism_trace: MechanismTraceResult,
        mechanism_audit_resolution: MechanismAuditResolution,
        absence: AbsenceResult,
        bayesian: BayesianResult,
        synthesis: SynthesisResult,
        packet: SourcePacket | None,
        refinement: RefinementResult | None = None,
        refinement_status: RefinementStatus = "not_requested",
        post_selection_evidence_ids: list[str] | None = None,
    ) -> ProcessTracingResult:
        output_dir = self._run_dir(run.run_id)
        source_summary = (
            packet.to_summary(run.source_packet_path) if packet is not None else None
        )
        text = self._read_text(self._resolve_repo_path(run.input_path))
        source_coverage = (
            build_source_coverage(packet, text, extraction)
            if packet is not None
            else None
        )
        partition_path = output_dir / "partition.json"
        partition_audit = (
            self._load_json_model(partition_path, PartitionAudit)
            if partition_path.is_file()
            else None
        )
        if partition_audit is None:
            raise TraceHostError(
                "accepted partition audit is required to build a result"
            )
        partition_resolution_path = output_dir / "partition_resolution.json"
        partition_resolution = (
            self._load_json_model(partition_resolution_path, PartitionResolution)
            if partition_resolution_path.is_file()
            else None
        )
        discriminator_resolution_path = (
            output_dir / "discriminator_audit_resolution.json"
        )
        discriminator_audit_resolution = (
            self._load_json_model(
                discriminator_resolution_path,
                DiscriminatorAuditResolution,
            )
            if discriminator_resolution_path.is_file()
            else None
        )
        require_discriminator_audit_integrity(
            discriminator_audit_resolution,
            extraction,
            hypothesis_space,
            partition_audit,
            testing,
        )
        require_mechanism_audit_integrity(
            mechanism_audit_resolution,
            mechanism_trace,
            extraction,
            hypothesis_space,
        )
        prior_specification = self._load_json_model(
            output_dir / "prior_specification.json",
            PriorSpecification,
        )
        generation_view = self._load_json_model(
            output_dir / "hypothesis_generation_view.json",
            HypothesisGenerationView,
        )
        added_ids, removed_ids = refinement_evidence_delta(refinement)
        require_generation_view_integrity(
            extraction,
            run.inference_design,
            generation_view,
            added_evidence_ids=added_ids,
            removed_evidence_ids=removed_ids,
        )
        post_selection_ids = list(post_selection_evidence_ids or [])
        require_evidence_exclusion_integrity(
            testing,
            hypothesis_space,
            prior_specification.evidence_ids,
            post_selection_ids,
            {item.id for item in extraction.evidence},
        )
        diagnostic_matrix = compute_diagnostic_matrix(
            testing,
            hypothesis_space,
            partition_audit,
            {
                evidence.id
                for evidence in extraction.evidence
                if evidence.evidence_type == "interpretive"
            },
        )
        return ProcessTracingResult(
            llm_client_runtime=run.llm_client_runtime,
            llm_timeout_seconds=run.llm_timeout,
            source_text_sha256=_source_text_sha256(text),
            extraction=extraction,
            hypothesis_space=hypothesis_space,
            inference_design=run.inference_design,
            hypothesis_generation_view=generation_view,
            inference_status=(
                "exploratory_post_selection"
                if post_selection_ids
                else _initial_inference_status(run.inference_design)
            ),
            post_selection_evidence_ids=post_selection_ids,
            prior_specification=prior_specification,
            partition_audit=partition_audit,
            partition_resolution=partition_resolution,
            discriminator_audit_resolution=discriminator_audit_resolution,
            diagnostic_matrix=diagnostic_matrix,
            testing=testing,
            mechanism_trace=mechanism_trace,
            mechanism_audit_resolution=mechanism_audit_resolution,
            absence=absence,
            bayesian=bayesian,
            synthesis=synthesis,
            source_packet=source_summary,
            source_coverage=source_coverage,
            refinement=refinement,
            is_refined=refinement_status == "applied",
            refinement_status=refinement_status,
        )

    def _artifact(
        self,
        stage_id: StageId,
        schema_name: str,
        path: Path,
        summary: str,
        *,
        trace_id: str,
    ) -> StageArtifact:
        return StageArtifact(
            artifact_id=f"artifact_{stage_id}_{uuid4().hex[:6]}",
            stage_id=stage_id,
            schema_name=schema_name,
            path=self._relativize(path),
            summary=summary,
            provenance={"trace_id": trace_id},
        )

    def _validate_stage_order(self, run: TraceRun, stage_id: StageId) -> None:
        if stage_id == "setup":
            return
        required = STAGE_ORDER[: STAGE_ORDER.index(stage_id)]
        if stage_id == "central_claim_review" and not run.refine:
            required = [item for item in required if item != "refine"]
        done = {stage.stage_id for stage in run.stages if stage.status == "complete"}
        missing = [item for item in required if item != "setup" and item not in done]
        if missing:
            raise StageOrderError(
                f"stage '{stage_id}' requires completed {missing[-1]} stage"
            )

    def _advance_run_state(self, run: TraceRun, completed_stage: StageId) -> None:
        run.updated_at = _utcnow()
        next_stage = self._next_stage(completed_stage, run.refine)
        run.current_stage = next_stage or "complete"
        run.status = "complete" if next_stage is None else "ready"
        self._refresh_stage_statuses(run)

    def _refresh_stage_statuses(self, run: TraceRun) -> None:
        completed = {
            stage.stage_id for stage in run.stages if stage.status == "complete"
        }
        running = {stage.stage_id for stage in run.stages if stage.status == "running"}
        for stage in run.stages:
            if stage.stage_id == "setup":
                continue
            if stage.stage_id in running:
                continue
            if stage.stage_id in completed:
                continue
            if stage.stage_id == "refine" and not run.refine:
                stage.status = "skipped"
                continue
            prev = self._previous_stage(stage.stage_id, run.refine)
            stage.status = "ready" if prev in completed else "blocked"

    def _default_inputs_for_stage(self, run: TraceRun, stage_id: StageId) -> list[str]:
        mapping = {
            "extract": [run.input_path, run.source_packet_path or "source_packet:none"],
            "hypothesize": ["extraction.json", run.theories_path or "theories:none"],
            "partition": ["hypothesis_space.json"],
            "test": ["extraction.json", "hypothesis_space.json", "partition.json"],
            "discriminator_audit": [
                "extraction.json",
                "hypothesis_space.json",
                "partition.json",
                "testing.json",
            ],
            "absence": [
                "extraction.json",
                "hypothesis_space.json",
                "testing.json",
                "discriminator_audit_resolution.json",
            ],
            "update": [
                "extraction.json",
                "hypothesis_space.json",
                "testing.json",
                "absence.json",
                "prior_specification.json",
                "partition.json",
                "discriminator_audit_resolution.json",
            ],
            "mechanism": [
                "extraction.json",
                "hypothesis_space.json",
                "testing.json",
                "discriminator_audit_resolution.json",
            ],
            "mechanism_audit": [
                "mechanism_trace_candidate.json",
                "extraction.json",
                "hypothesis_space.json",
                "testing.json",
                "partition.json",
                "discriminator_audit_resolution.json",
            ],
            "synthesize": [
                "extraction.json",
                "hypothesis_space.json",
                "testing.json",
                "absence.json",
                "bayesian.json",
                "diagnostic_matrix.json",
                "mechanism_trace.json",
                "mechanism_audit_resolution.json",
                "partition.json",
                "discriminator_audit_resolution.json",
            ],
            "refine": ["pre_review_result.json", run.input_path],
            "central_claim_review": ["pre_review_result.json"],
        }
        return mapping.get(stage_id, [])

    def _initial_stages(self, refine: bool) -> list[StageExecution]:
        stages: list[StageExecution] = []
        stages.append(
            StageExecution(
                stage_id="setup",
                status="complete",
                completed_at=_utcnow(),
                input_refs=[],
                output_refs=["run_config.json"],
                summary="Run configuration recorded.",
                artifacts=[],
            )
        )
        for stage_id in STAGE_ORDER[1:]:
            stages.append(
                StageExecution(
                    stage_id=stage_id,
                    status="blocked" if stage_id != "extract" else "ready",
                    input_refs=[],
                    output_refs=[],
                    summary=None,
                )
            )
        if not refine:
            for stage in stages:
                if stage.stage_id == "refine":
                    stage.status = "skipped"
        return stages

    def _next_stage(self, stage_id: StageId, refine: bool) -> StageId | None:
        index = STAGE_ORDER.index(stage_id)
        for candidate in STAGE_ORDER[index + 1 :]:
            if candidate == "refine" and not refine:
                continue
            return candidate
        return None

    def _previous_stage(self, stage_id: StageId, refine: bool) -> StageId | None:
        index = STAGE_ORDER.index(stage_id)
        for candidate in reversed(STAGE_ORDER[:index]):
            if candidate == "refine" and not refine:
                continue
            return candidate
        return None

    def _run_dir(self, run_id: str) -> Path:
        return self.output_root / run_id

    def _save_run(self, run: TraceRun) -> None:
        path = self._run_dir(run.run_id) / "run.json"
        run.updated_at = _utcnow()
        self._write_json(path, run.model_dump())

    def _serialize_run(self, run: TraceRun) -> dict[str, Any]:
        return json.loads(run.model_dump_json())

    def _get_stage(self, run: TraceRun, stage_id: StageId) -> StageExecution:
        stage = next((item for item in run.stages if item.stage_id == stage_id), None)
        if stage is None:
            raise TraceHostError(f"unknown stage: {stage_id}")
        return stage

    def _load_packet(self, source_packet_path: str | None) -> SourcePacket | None:
        if source_packet_path is None:
            return None
        path = self._resolve_repo_path(source_packet_path)
        return load_source_packet(path)

    def _load_json_model(self, path: Path, model: type[BaseModel]) -> Any:
        return model.model_validate(json.loads(path.read_text(encoding="utf-8")))

    def _resolve_repo_path(self, path: str | Path | None) -> Path:
        if path is None:
            raise TraceHostError("path is required")
        candidate = Path(path).expanduser()
        if not candidate.is_absolute():
            candidate = self.repo_root / candidate
        return candidate.resolve()

    def _relativize(self, path: Path | None) -> str:
        if path is None:
            raise TraceHostError("path is required")
        try:
            return str(path.resolve().relative_to(self.repo_root))
        except ValueError:
            return str(path.resolve())

    def _read_text(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def _write_json(self, path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        content = (
            payload if isinstance(payload, str) else json.dumps(payload, indent=2, default=str)
        )
        temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        try:
            temporary.write_text(content, encoding="utf-8")
            temporary.replace(path)
        finally:
            if temporary.exists():
                temporary.unlink()

    def _write_text(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _make_run_id(self) -> str:
        return f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:4]}"
