"""Producer-owned topology record for the bounded workbench method prototype.

This module describes the current single-case Process Tracing engine.  It is a
reviewed prototype fixture, not a universal method ontology and not an execution
plan.  The workbench may project it, but must not infer that implementation
status establishes methodological validity.
"""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TopologyModel(BaseModel):
    """Fail closed on fields outside the bounded producer contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ConnectionKind(StrEnum):
    """Meaning of a connection between analytical moves or outcomes."""

    ARTIFACT_FLOW = "artifact_flow"
    RETAINED_CONTEXT = "retained_context"
    CONTROL_GATE = "control_gate"
    FEEDBACK = "feedback"
    PROHIBITED_TRANSITION = "prohibited_transition"


class ImplementationStatus(StrEnum):
    """Observed implementation state without implying method validity."""

    IMPLEMENTED = "implemented"
    CONDITIONAL = "implemented_conditionally"
    HUMAN_REVIEW = "human_review_available"


class ReuseDisposition(StrEnum):
    """Current reuse hypothesis; candidates are not adopted capabilities."""

    METHOD_OWNED = "method_owned"
    SHARED_SHELL_CANDIDATE = "shared_shell_candidate"
    SHARED_MECHANIC_CANDIDATE = "shared_mechanic_candidate"


class MethodPhase(TopologyModel):
    """Human-readable region of the method workflow."""

    phase_id: str
    label: str
    purpose: str
    order: int = Field(ge=1)


class AnalyticalMove(TopologyModel):
    """Meaning-bearing operation that changes what the analysis may conclude."""

    move_id: str
    phase_id: str
    label: str
    purpose: str
    inputs: tuple[str, ...]
    output: str
    method_owned_rule: str
    permitted_conclusion: str
    refusal_or_qualification: str
    performer: str
    judgment_owner: str
    implementation_status: ImplementationStatus
    reuse_disposition: ReuseDisposition
    implementation_refs: tuple[str, ...]


class ExecutionAction(TopologyModel):
    """Current software or human realization of an analytical move."""

    action_id: str
    parent_move_id: str
    label: str
    performer: str
    implementation_ref: str


class TerminalOutcome(TopologyModel):
    """Visible method result, including bounded refusal states."""

    outcome_id: str
    label: str
    meaning: str
    outcome_kind: Literal["bounded_result", "qualified_result", "refusal", "acquisition_agenda"]


class TopologyConnection(TopologyModel):
    """Typed relationship that preserves non-linear workflow meaning."""

    connection_id: str
    source_ref: str
    target_ref: str
    connection_kind: ConnectionKind
    label: str
    condition: str
    creates_successor_version: bool = False


class ProcessTracingMethodTopology(TopologyModel):
    """Versioned producer record for one implemented Process Tracing variant."""

    schema_version: Literal["pt.method_topology.v0.1"]
    record_version: Literal["0.1.0"]
    status: Literal["reviewed_prototype_fixture"]
    method_id: Literal["process_tracing.single_case_rival_explanations"]
    label: str
    variant: str
    summary: str
    source_authority_refs: tuple[str, ...]
    claim_limits: tuple[str, ...]
    phases: tuple[MethodPhase, ...]
    moves: tuple[AnalyticalMove, ...]
    execution_actions: tuple[ExecutionAction, ...]
    terminal_outcomes: tuple[TerminalOutcome, ...]
    connections: tuple[TopologyConnection, ...]

    @model_validator(mode="after")
    def validate_topology(self) -> ProcessTracingMethodTopology:
        """Reject dangling references and topology stripped back to a line."""
        phase_ids = [phase.phase_id for phase in self.phases]
        move_ids = [move.move_id for move in self.moves]
        action_ids = [action.action_id for action in self.execution_actions]
        outcome_ids = [outcome.outcome_id for outcome in self.terminal_outcomes]
        connection_ids = [connection.connection_id for connection in self.connections]
        for label, identifiers in (
            ("phase", phase_ids),
            ("move", move_ids),
            ("action", action_ids),
            ("outcome", outcome_ids),
            ("connection", connection_ids),
        ):
            if len(identifiers) != len(set(identifiers)):
                raise ValueError(f"{label} identifiers must be unique")
        if any(move.phase_id not in phase_ids for move in self.moves):
            raise ValueError("every move must reference a declared phase")
        if any(action.parent_move_id not in move_ids for action in self.execution_actions):
            raise ValueError("every execution action must reference a declared move")
        node_ids = set(move_ids) | set(outcome_ids)
        for connection in self.connections:
            if connection.source_ref not in node_ids or connection.target_ref not in node_ids:
                raise ValueError("every connection endpoint must reference a move or terminal outcome")
            if connection.source_ref == connection.target_ref:
                raise ValueError("self-connections are not permitted")
        kinds = {connection.connection_kind for connection in self.connections}
        required = {
            ConnectionKind.ARTIFACT_FLOW,
            ConnectionKind.CONTROL_GATE,
            ConnectionKind.FEEDBACK,
            ConnectionKind.PROHIBITED_TRANSITION,
        }
        if not required.issubset(kinds):
            raise ValueError("the record must preserve flow, gates, feedback, and prohibited transitions")
        return self


def _move(
    move_id: str,
    phase_id: str,
    label: str,
    purpose: str,
    inputs: tuple[str, ...],
    output: str,
    method_owned_rule: str,
    permitted_conclusion: str,
    refusal_or_qualification: str,
    performer: str,
    judgment_owner: str,
    implementation_status: ImplementationStatus,
    reuse_disposition: ReuseDisposition,
    *implementation_refs: str,
) -> AnalyticalMove:
    """Keep the reviewed record legible without weakening its typed fields."""
    return AnalyticalMove(
        move_id=move_id,
        phase_id=phase_id,
        label=label,
        purpose=purpose,
        inputs=inputs,
        output=output,
        method_owned_rule=method_owned_rule,
        permitted_conclusion=permitted_conclusion,
        refusal_or_qualification=refusal_or_qualification,
        performer=performer,
        judgment_owner=judgment_owner,
        implementation_status=implementation_status,
        reuse_disposition=reuse_disposition,
        implementation_refs=implementation_refs,
    )


def _edge(
    connection_id: str,
    source_ref: str,
    target_ref: str,
    connection_kind: ConnectionKind,
    label: str,
    condition: str,
    *,
    creates_successor_version: bool = False,
) -> TopologyConnection:
    """Construct one explicit workflow relationship."""
    return TopologyConnection(
        connection_id=connection_id,
        source_ref=source_ref,
        target_ref=target_ref,
        connection_kind=connection_kind,
        label=label,
        condition=condition,
        creates_successor_version=creates_successor_version,
    )


def _action(
    action_id: str,
    parent_move_id: str,
    label: str,
    performer: str,
    implementation_ref: str,
) -> ExecutionAction:
    """Construct one implementation action without positional model arguments."""
    return ExecutionAction(
        action_id=action_id,
        parent_move_id=parent_move_id,
        label=label,
        performer=performer,
        implementation_ref=implementation_ref,
    )


def process_tracing_method_topology() -> ProcessTracingMethodTopology:
    """Return the reviewed topology of the current single-case engine."""
    phases = (
        MethodPhase(
            phase_id="pt.phase.design",
            label="Bound the inquiry",
            purpose="Define the case, outcome, inference mode, admitted sources, and claim limits.",
            order=1,
        ),
        MethodPhase(
            phase_id="pt.phase.rivals",
            label="Build rival explanations",
            purpose="Extract causal traces and construct an auditable set of rival explanations and predictions.",
            order=2,
        ),
        MethodPhase(
            phase_id="pt.phase.test",
            label="Test diagnostic evidence",
            purpose="Appraise evidence against every rival and update comparative support only after independent checks.",
            order=3,
        ),
        MethodPhase(
            phase_id="pt.phase.trace",
            label="Trace and bound the explanation",
            purpose="Represent the temporal mechanism, audit it independently, and return a bounded result or evidence need.",
            order=4,
        ),
    )
    moves = (
        _move(
            "pt.move.scope",
            "pt.phase.design",
            "Define the case and inference design",
            "Pin the outcome, source scope, inference mode, and exposure rules before appraisal.",
            ("research_question", "case_boundary", "inference_design"),
            "frozen_case_and_inference_design",
            "Discovery, theory-first, and held-out designs do not receive the same inferential interpretation.",
            "The run has a declared case, outcome, mode, and claim boundary.",
            "Refuse numerical updating when the design or exposure boundary is invalid.",
            "researcher_with_validated_contract",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.METHOD_OWNED,
            "pt/schemas.py:InferenceDesign",
            "pt/main.py",
        ),
        _move(
            "pt.move.coverage",
            "pt.phase.design",
            "Review source packet and coverage",
            "Establish which admitted sources could observe the proposed traces and what the packet cannot support.",
            ("frozen_case_and_inference_design", "source_packet"),
            "source_coverage_and_claim_limits",
            "Source silence is not world absence, and low coverage constrains the result.",
            "The source packet is adequate for bounded analysis or has named acquisition gaps.",
            "Return an acquisition agenda when source opportunity or coverage is inadequate.",
            "source_packet_tools_and_researcher",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.SHARED_SHELL_CANDIDATE,
            "pt/source_packet.py",
            "pt/source_acquisition.py",
        ),
        _move(
            "pt.move.extract",
            "pt.phase.rivals",
            "Extract evidence and causal traces",
            "Identify source-grounded evidence, actors, events, mechanisms, and candidate causal edges.",
            ("source_coverage_and_claim_limits", "admitted_source_text"),
            "source_grounded_trace_inventory",
            "Every analytical item remains anchored to the admitted corpus and source identity.",
            "The corpus contains a reviewable inventory for causal analysis.",
            "Qualify or stop when required grounding cannot be repaired.",
            "llm_pipeline_with_deterministic_validation",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.METHOD_OWNED,
            "pt/pass_extract.py",
        ),
        _move(
            "pt.move.rivals",
            "pt.phase.rivals",
            "Generate rivals and observable predictions",
            "Construct competing causal configurations and the evidence expected under each.",
            ("source_grounded_trace_inventory", "frozen_case_and_inference_design"),
            "candidate_rivals_and_predictions",
            "Rivals retain formulation provenance and may not be treated as independently confirmed by exposed evidence.",
            "The candidate rival set is explicit enough to audit.",
            "Return for repair when rival relationships or opposed predictions are incomplete.",
            "llm_pipeline",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.METHOD_OWNED,
            "pt/pass_hypothesize.py",
        ),
        _move(
            "pt.move.partition_audit",
            "pt.phase.rivals",
            "Audit the rival partition",
            "Independently review rival coverage and prediction contrasts before confirmatory updating.",
            ("candidate_rivals_and_predictions",),
            "accepted_partition_or_repair_request",
            "The current confirmatory engine requires complete pair coverage; exploratory relationships remain explicitly bounded.",
            "Testing may proceed, the rivals must be repaired, or confirmatory updating is blocked.",
            "Block after the bounded repair budget is exhausted.",
            "independent_llm_auditor_and_validator",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.SHARED_SHELL_CANDIDATE,
            "pt/pass_partition_audit.py",
            "pt/partition.py",
        ),
        _move(
            "pt.move.appraise",
            "pt.phase.test",
            "Appraise evidence across every rival",
            "Build one coherent evidence-by-hypothesis likelihood vector for each admitted evidence item.",
            ("accepted_partition_or_repair_request", "source_grounded_trace_inventory"),
            "candidate_evidence_likelihood_matrix",
            "Every row addresses the complete rival set and exposed hypothesis-generating evidence is neutralized.",
            "The candidate matrix states relative diagnostic implications without claiming truth probabilities.",
            "Fail when vectors are incomplete, incoherent, or cannot preserve exposure lineage.",
            "llm_pipeline_with_deterministic_matrix_checks",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.METHOD_OWNED,
            "pt/pass_test.py",
        ),
        _move(
            "pt.move.discriminator_audit",
            "pt.phase.test",
            "Audit claimed diagnostic contrasts",
            "Check each material split against the exact quote, source identity, and accepted rival predictions.",
            ("candidate_evidence_likelihood_matrix", "candidate_rivals_and_predictions"),
            "audited_diagnostic_matrix",
            "The estimator cannot certify its own discriminators; rejected splits are weakened, repaired, or block updating.",
            "Only independently accepted diagnostic contrasts may affect comparative support.",
            "Return for re-appraisal or block when the audit cannot be satisfied.",
            "independent_llm_auditor_and_validator",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.SHARED_SHELL_CANDIDATE,
            "pt/pass_discriminator_audit.py",
        ),
        _move(
            "pt.move.absence",
            "pt.phase.test",
            "Evaluate meaningful source silence",
            "Assess missing predicted traces only when an admitted source was positioned to reveal them.",
            ("audited_diagnostic_matrix", "source_coverage_and_claim_limits"),
            "audited_absence_findings",
            "Absence is source-relative and mode-gated; it is never proof that an event did not occur in the world.",
            "Eligible source silence may enter the comparative update with explicit limits.",
            "Retain the absence qualitatively when observability, coverage, or mode requirements fail.",
            "llm_proposer_independent_auditor_and_validator",
            "process_tracing_method_owner",
            ImplementationStatus.CONDITIONAL,
            ReuseDisposition.METHOD_OWNED,
            "pt/pass_absence.py",
        ),
        _move(
            "pt.move.update",
            "pt.phase.test",
            "Update comparative support",
            "Combine accepted diagnostic information with typed priors, dependence pooling, and sensitivity checks.",
            ("audited_diagnostic_matrix", "audited_absence_findings", "typed_priors"),
            "comparative_support_with_sensitivity",
            "The result is a within-case comparative ranking, not a probability of truth or population effect.",
            "Rival ranking, robustness, and sensitivity are available for bounded interpretation.",
            "Return an indeterminate result when evidence is uninformative or ranking is fragile.",
            "deterministic_engine",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.METHOD_OWNED,
            "pt/bayesian.py",
            "pt/pass_diagnostic.py",
        ),
        _move(
            "pt.move.mechanism",
            "pt.phase.trace",
            "Build the temporal mechanism graph",
            "Order source-grounded stages and distinguish sequence, supported causation, contestation, and unresolved links.",
            ("comparative_support_with_sensitivity", "source_grounded_trace_inventory"),
            "candidate_temporal_mechanism_graph",
            "Temporal order alone cannot certify a causal edge, and every unresolved edge names a missing test.",
            "A candidate mechanism trace is available for independent review.",
            "Leave unsupported edges contested or unresolved rather than strengthening them.",
            "llm_pipeline_with_graph_validation",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.METHOD_OWNED,
            "pt/pass_mechanism.py",
        ),
        _move(
            "pt.move.mechanism_audit",
            "pt.phase.trace",
            "Audit the mechanism graph",
            "Independently review every stage and edge against the accepted corpus and frozen predictions.",
            ("candidate_temporal_mechanism_graph", "candidate_rivals_and_predictions"),
            "accepted_or_repaired_mechanism_graph",
            "The mechanism producer cannot certify its own graph, and correction may weaken but never strengthen an edge.",
            "The graph is accepted, conservatively repaired, replaced and re-audited, or blocked.",
            "Block synthesis when material audit constraints remain unsatisfied.",
            "independent_llm_auditor_and_validator",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.SHARED_SHELL_CANDIDATE,
            "pt/pass_mechanism_audit.py",
        ),
        _move(
            "pt.move.synthesize",
            "pt.phase.trace",
            "Synthesize the bounded explanation",
            "Integrate rival verdicts, comparative support, source limits, absences, and the audited mechanism trace.",
            ("accepted_or_repaired_mechanism_graph", "comparative_support_with_sensitivity"),
            "bounded_process_tracing_result",
            "The report must preserve source limits, unresolved rivals, and missing mechanism links.",
            "Return a bounded conclusion, a qualified result, a refusal, or an evidence-acquisition agenda.",
            "Withhold a determinate verdict when the admitted evidence cannot discriminate or complete the trace.",
            "llm_pipeline_with_typed_export",
            "process_tracing_method_owner",
            ImplementationStatus.IMPLEMENTED,
            ReuseDisposition.METHOD_OWNED,
            "pt/pass_synthesize.py",
            "pt/export.py",
        ),
        _move(
            "pt.move.refine",
            "pt.phase.trace",
            "Refine or preserve the analysis",
            "Re-read source context and either preserve the existing result or create an explicit material successor state.",
            ("bounded_process_tracing_result", "admitted_source_text"),
            "refinement_delta",
            "Advisory or no-op refinement preserves prior inference; material change re-runs affected passes with lineage.",
            "The result is preserved or a successor analysis is required.",
            "Never rewrite the prior run or silently migrate its evidence and verdicts.",
            "llm_pipeline_with_deterministic_transition_checks",
            "process_tracing_method_owner",
            ImplementationStatus.CONDITIONAL,
            ReuseDisposition.SHARED_MECHANIC_CANDIDATE,
            "pt/pass_refine.py",
        ),
        _move(
            "pt.move.acquire",
            "pt.phase.design",
            "Acquire and admit additional evidence",
            "Turn named source gaps into candidate retrieval, human review, and a successor source packet.",
            ("evidence_acquisition_agenda",),
            "successor_source_packet",
            "Retrieval does not admit evidence; human review and source-packet validation control admission.",
            "A reviewed successor packet may begin a new bounded run.",
            "Preserve the acquisition agenda without inference when no source is admitted.",
            "retrieval_tools_human_reviewer_and_validator",
            "process_tracing_method_owner",
            ImplementationStatus.HUMAN_REVIEW,
            ReuseDisposition.SHARED_SHELL_CANDIDATE,
            "pt/source_acquisition.py",
            "pt/source_packet.py",
        ),
    )
    outcomes = (
        TerminalOutcome(
            outcome_id="pt.outcome.bounded",
            label="Bounded explanation",
            meaning="One or more rivals receive a source-bounded verdict with mechanism and sensitivity limits.",
            outcome_kind="bounded_result",
        ),
        TerminalOutcome(
            outcome_id="pt.outcome.qualified",
            label="Qualified or indeterminate result",
            meaning="The method preserves what was learned while withholding a stronger verdict.",
            outcome_kind="qualified_result",
        ),
        TerminalOutcome(
            outcome_id="pt.outcome.blocked",
            label="Method gate blocks the run",
            meaning="A required rival, evidence, or mechanism audit remains unsatisfied.",
            outcome_kind="refusal",
        ),
        TerminalOutcome(
            outcome_id="pt.outcome.acquire",
            label="Evidence-acquisition agenda",
            meaning="Named source or mechanism gaps become a reviewed request for additional case evidence.",
            outcome_kind="acquisition_agenda",
        ),
    )
    edges = (
        _edge("pt.c01", "pt.move.scope", "pt.move.coverage", ConnectionKind.ARTIFACT_FLOW, "declared inquiry", "valid design"),
        _edge("pt.c02", "pt.move.coverage", "pt.move.extract", ConnectionKind.CONTROL_GATE, "coverage adequate", "bounded analysis may proceed"),
        _edge("pt.c03", "pt.move.coverage", "pt.outcome.acquire", ConnectionKind.CONTROL_GATE, "coverage gap", "additional sources are required"),
        _edge("pt.c04", "pt.outcome.acquire", "pt.move.acquire", ConnectionKind.ARTIFACT_FLOW, "acquisition agenda", "analyst chooses to continue"),
        _edge("pt.c05", "pt.move.acquire", "pt.move.coverage", ConnectionKind.FEEDBACK, "review successor packet", "new evidence admitted", creates_successor_version=True),
        _edge("pt.c06", "pt.move.extract", "pt.move.rivals", ConnectionKind.ARTIFACT_FLOW, "grounded traces", "trace inventory valid"),
        _edge("pt.c07", "pt.move.rivals", "pt.move.partition_audit", ConnectionKind.ARTIFACT_FLOW, "candidate rivals", "rivals and predictions proposed"),
        _edge("pt.c08", "pt.move.partition_audit", "pt.move.rivals", ConnectionKind.FEEDBACK, "repair rivals", "audit rejects and repair budget remains", creates_successor_version=True),
        _edge("pt.c09", "pt.move.partition_audit", "pt.move.appraise", ConnectionKind.CONTROL_GATE, "partition accepted", "audit passes"),
        _edge("pt.c10", "pt.move.partition_audit", "pt.outcome.blocked", ConnectionKind.CONTROL_GATE, "partition blocked", "repair budget exhausted"),
        _edge("pt.c11", "pt.move.appraise", "pt.move.discriminator_audit", ConnectionKind.ARTIFACT_FLOW, "candidate matrix", "matrix structurally valid"),
        _edge("pt.c12", "pt.move.discriminator_audit", "pt.move.appraise", ConnectionKind.FEEDBACK, "re-appraise evidence", "material contrast rejected and repair permitted", creates_successor_version=True),
        _edge("pt.c13", "pt.move.discriminator_audit", "pt.move.absence", ConnectionKind.CONTROL_GATE, "audit accepted", "absence appraisal is eligible"),
        _edge("pt.c14", "pt.move.discriminator_audit", "pt.move.update", ConnectionKind.CONTROL_GATE, "audit accepted", "absence appraisal is ineligible or unnecessary"),
        _edge("pt.c15", "pt.move.discriminator_audit", "pt.outcome.blocked", ConnectionKind.CONTROL_GATE, "diagnostic audit blocked", "required contrasts remain invalid"),
        _edge("pt.c16", "pt.move.absence", "pt.move.update", ConnectionKind.ARTIFACT_FLOW, "audited source silence", "eligible absence review complete"),
        _edge("pt.c17", "pt.move.update", "pt.move.mechanism", ConnectionKind.ARTIFACT_FLOW, "comparative support", "update complete or honestly uninformative"),
        _edge("pt.c18", "pt.move.mechanism", "pt.move.mechanism_audit", ConnectionKind.ARTIFACT_FLOW, "candidate mechanism", "candidate graph complete"),
        _edge("pt.c19", "pt.move.mechanism_audit", "pt.move.mechanism", ConnectionKind.FEEDBACK, "repair mechanism", "audit requires bounded repair or replacement", creates_successor_version=True),
        _edge("pt.c20", "pt.move.mechanism_audit", "pt.move.synthesize", ConnectionKind.CONTROL_GATE, "mechanism accepted", "audit constraints satisfied"),
        _edge("pt.c21", "pt.move.mechanism_audit", "pt.outcome.blocked", ConnectionKind.CONTROL_GATE, "mechanism blocked", "material constraints remain unsatisfied"),
        _edge("pt.c22", "pt.move.synthesize", "pt.outcome.bounded", ConnectionKind.CONTROL_GATE, "bounded verdict", "evidence discriminates within declared limits"),
        _edge("pt.c23", "pt.move.synthesize", "pt.outcome.qualified", ConnectionKind.CONTROL_GATE, "qualify or remain indeterminate", "stronger verdict unwarranted"),
        _edge("pt.c24", "pt.move.synthesize", "pt.outcome.acquire", ConnectionKind.CONTROL_GATE, "request more evidence", "named source or mechanism gap remains"),
        _edge("pt.c25", "pt.move.synthesize", "pt.move.refine", ConnectionKind.ARTIFACT_FLOW, "optional second reading", "refinement requested"),
        _edge("pt.c26", "pt.move.refine", "pt.move.appraise", ConnectionKind.FEEDBACK, "material successor analysis", "refinement changes rivals, evidence, or mechanisms", creates_successor_version=True),
        _edge("pt.c27", "pt.move.refine", "pt.outcome.bounded", ConnectionKind.CONTROL_GATE, "preserve result", "refinement is advisory or no-op"),
        _edge("pt.c28", "pt.move.rivals", "pt.move.update", ConnectionKind.PROHIBITED_TRANSITION, "do not bypass appraisal", "hypotheses or exposed evidence cannot directly update support"),
        _edge("pt.c29", "pt.move.mechanism", "pt.move.synthesize", ConnectionKind.PROHIBITED_TRANSITION, "producer cannot self-certify", "mechanism audit cannot be bypassed"),
        _edge("pt.c30", "pt.move.coverage", "pt.move.update", ConnectionKind.RETAINED_CONTEXT, "claim limits retained", "support interpretation preserves source coverage"),
    )
    actions = (
        _action("pt.action.validate_design", "pt.move.scope", "Validate typed inference design", "deterministic_engine", "pt/schemas.py"),
        _action("pt.action.extract", "pt.move.extract", "Run structured extraction", "llm_pipeline", "pt/pass_extract.py"),
        _action("pt.action.hypothesize", "pt.move.rivals", "Generate structured rivals", "llm_pipeline", "pt/pass_hypothesize.py"),
        _action("pt.action.audit_partition", "pt.move.partition_audit", "Audit and gate rival partition", "independent_llm_auditor", "pt/pass_partition_audit.py"),
        _action("pt.action.matrix", "pt.move.appraise", "Elicit complete likelihood vectors", "llm_pipeline", "pt/pass_test.py"),
        _action("pt.action.audit_discriminators", "pt.move.discriminator_audit", "Audit exact-quote contrasts", "independent_llm_auditor", "pt/pass_discriminator_audit.py"),
        _action("pt.action.update", "pt.move.update", "Compute coherent comparative update", "deterministic_engine", "pt/bayesian.py"),
        _action("pt.action.build_mechanism", "pt.move.mechanism", "Produce temporal mechanism graph", "llm_pipeline", "pt/pass_mechanism.py"),
        _action("pt.action.audit_mechanism", "pt.move.mechanism_audit", "Audit every stage and edge", "independent_llm_auditor", "pt/pass_mechanism_audit.py"),
        _action("pt.action.export", "pt.move.synthesize", "Produce the versioned workbench export", "deterministic_engine", "pt/export.py"),
    )
    return ProcessTracingMethodTopology(
        schema_version="pt.method_topology.v0.1",
        record_version="0.1.0",
        status="reviewed_prototype_fixture",
        method_id="process_tracing.single_case_rival_explanations",
        label="Single-case Process Tracing engine",
        variant="current rival-explanation pipeline with independent diagnostic and mechanism audits",
        summary="Compare rival causal explanations for one bounded outcome and expose where the evidence, source design, or mechanism trace remains insufficient.",
        source_authority_refs=("CLAUDE.md#project-overview", "docs/PROJECT_THEORY_AND_GOALS.md"),
        claim_limits=(
            "This record describes the current engine workflow; it does not certify methodological validity.",
            "Comparative support is an intra-case ranking, not a probability of truth or population effect.",
            "Candidate reuse dispositions are hypotheses, not adopted shared capabilities.",
        ),
        phases=phases,
        moves=moves,
        execution_actions=actions,
        terminal_outcomes=outcomes,
        connections=edges,
    )


def main() -> None:
    """Print deterministic JSON for a pinned downstream prototype fixture."""
    payload = process_tracing_method_topology().model_dump(mode="json")
    print(json.dumps(payload, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
