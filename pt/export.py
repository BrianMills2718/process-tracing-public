"""Build the stable Process Tracing export consumed by external workbenches.

The internal ``ProcessTracingResult`` is intentionally free to evolve.  This
module owns the smaller method-aware projection that downstream applications
may consume without importing internal pipeline schemas.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal, cast

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from pt.bayesian import RESIDUAL_ID, replay_bayesian_policy_analysis
from pt.comparative_conclusion import (
    MVP_NUMERICAL_HEADLINE_ELIGIBLE,
    MVP_NUMERICAL_HEADLINE_REASON,
    comparative_conclusion,
)
from pt.inference_readout import (
    inference_readout_for_result,
    inference_readout_for_status,
)
from pt.pass_hypothesize import (
    refinement_evidence_delta,
    require_generation_view_integrity,
    require_hypothesis_exposure_integrity,
    validate_hypothesis_provenance,
)
from pt.pass_discriminator_audit import (
    require_discriminator_audit_integrity,
    testing_sha256,
)
from pt.pass_mechanism_audit import require_mechanism_audit_integrity
from pt.pass_partition import partition_blockers
from pt.pass_test import (
    post_selection_reason_for_design,
    require_evidence_exclusion_integrity,
    require_prediction_lineage_integrity,
)
from pt.schemas import PartitionAudit, ProcessTracingResult
from pt.verdict_calibration import calibrate_synthesis_verdicts


class ExportModel(BaseModel):
    """Strict base for every public ``pt_export_v1`` record."""

    model_config = ConfigDict(extra="forbid")


class ProducerMetadataV1(ExportModel):
    """Identify the producer revision and invocation that created an export."""

    repository: Literal["process_tracing"] = "process_tracing"
    git_commit: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{40}$",
        description="Exact producer commit, or null when the checkout is not Git-backed.",
    )
    export_command: str = Field(description="Shell-readable export invocation.")
    created_at: AwareDatetime = Field(description="UTC export creation time.")


class ArtifactProvenanceV1(ExportModel):
    """Bind the export to the exact internal result and optional report bytes."""

    result_json_path: str
    result_json_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    report_html_path: str | None = None
    report_html_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_packet_path: str | None = None


class SourcePacketSummaryV1(ExportModel):
    """Expose only stable source-scope fields needed by a reviewer."""

    case_name: str
    focal_window: str
    outcome: str
    source_count: int
    source_groups: list[str]
    source_kinds: list[str]
    date_coverage: list[str]
    known_gap_count: int
    high_priority_gaps: list[str]
    unresolved_high_priority_gap_count: int
    limitations: list[str]


class SourceCoverageItemV1(ExportModel):
    """Summarize whether one declared source reached the input and evidence."""

    source_id: str
    title: str
    source_group: str | None
    source_kind: str
    status: Literal["covered", "input_only", "evidence_only", "missing", "unconfigured"]
    evidence_ids: list[str]


class SourceCoverageSummaryV1(ExportModel):
    """Expose deterministic source-packet coverage without pipeline internals."""

    source_count: int
    sources_with_input_markers: int
    sources_with_evidence: int
    evidence_count: int
    assigned_evidence_count: int
    unassigned_evidence_ids: list[str]
    missing_source_ids: list[str]
    input_only_source_ids: list[str]
    unconfigured_source_ids: list[str]
    items: list[SourceCoverageItemV1]


class SourceScopeV1(ExportModel):
    """Carry the declared corpus, observed coverage, and resulting claim limits."""

    packet: SourcePacketSummaryV1 | None
    coverage: SourceCoverageSummaryV1 | None
    declared_high_priority_gaps: list[str]
    limitations: list[str]
    claim_limits: list[str]


class PredictionV1(ExportModel):
    """Expose one pre-specified observable prediction."""

    prediction_id: str
    description: str


class HypothesisV1(ExportModel):
    """Expose one rival causal explanation without internal test state."""

    hypothesis_id: str
    is_residual: bool = False
    description: str
    source: Literal["text", "generated", "residual"]
    generation_evidence_ids: list[str]
    generation_rationale: str
    theoretical_basis: str
    causal_mechanism: str
    observable_predictions: list[PredictionV1]


class HypothesisSpaceSnapshotV1(ExportModel):
    """Freeze the exact rival set evaluated by one partition audit."""

    research_question: str
    hypotheses: list[HypothesisV1]


class ComparativeSupportV1(ExportModel):
    """Expose comparative within-case support, never truth probability."""

    hypothesis_id: str
    rank: int = Field(ge=1)
    comparative_support_weight: float = Field(ge=0.0, le=1.0)
    robustness: str
    sensitivity_low: float | None = Field(default=None, ge=0.0, le=1.0)
    sensitivity_high: float | None = Field(default=None, ge=0.0, le=1.0)
    rank_stable: bool | None = None
    top_driver_evidence_ids: list[str]


class EvidenceV1(ExportModel):
    """Expose source-grounded evidence used by the causal analysis."""

    evidence_id: str
    description: str
    source_text: str
    source_id: str | None
    source_span_id: str | None
    source_quote: str | None
    evidence_type: Literal["empirical", "interpretive"]
    approximate_date: str | None
    source_group: str | None
    source_genre: str | None
    trace_production_relevance: str | None
    prediction_links: list["EvidencePredictionLinkV1"]


class EvidencePredictionLinkV1(ExportModel):
    """Expose why one evidence item can test an exact observable prediction."""

    hypothesis_id: str
    prediction_id: str
    assessment: Literal["observed", "contradicted"]
    directness: Literal["direct", "indirect"]
    reasoning: str


class AbsenceFindingV1(ExportModel):
    """Expose a qualitative missing-prediction finding outside Bayesian support."""

    hypothesis_id: str
    prediction_id: str
    missing_evidence: str
    severity: Literal["damaging", "notable", "minor"]
    would_be_extractable: bool
    expected_source_genre: str | None
    expected_source_location: str | None
    reasoning: str


class VerdictV1(ExportModel):
    """Expose the calibrated narrative disposition for one hypothesis."""

    hypothesis_id: str
    status: Literal[
        "strongly_supported", "supported", "weakened", "eliminated", "indeterminate"
    ]
    key_evidence_for: list[str]
    key_evidence_against: list[str]
    steelman: str
    reasoning: str
    posterior_robustness: str


class DiagnosticCaveatsV1(ExportModel):
    """Summarize partition, discriminator, source, and critic constraints."""

    partition_quality: Literal["adequate", "needs_review", "unknown"]
    partition_cap_applied: bool
    hypotheses_flagged: list[str]
    diagnostic_grade_cap_applied: bool
    pairs_without_discriminators: list[list[str]]
    unresolved_high_priority_gap_count: int = Field(ge=0)
    declared_high_priority_gaps: list[str]
    source_coverage_gaps: list[str]
    critic_findings: list[str]
    synthesis_rank_stability: Literal["stable", "unstable", "not_assessed"]


class RivalPairAuditV1(ExportModel):
    """Expose the semantic judgment for one complete rival pair."""

    h1_id: str
    h2_id: str
    overlap_concern: bool
    complementary_concern: bool
    absorptive_concern: bool
    prediction_contrasts: list["PredictionContrastV1"]
    discriminator_count: int = Field(ge=0)
    concern_detail: str


class PredictionContrastV1(ExportModel):
    """Expose one accepted opposed prediction pair."""

    h1_prediction_id: str
    h2_prediction_id: str
    contrast_dimension: Literal[
        "timing",
        "sequence",
        "necessity",
        "sufficiency",
        "control",
        "mechanism",
        "actor_substitutability",
        "outcome",
        "other",
    ]
    reasoning: str


class PartitionAuditV1(ExportModel):
    """Expose one partition audit after deterministic blocker derivation."""

    research_question_adequate: bool
    rival_pairs: list[RivalPairAuditV1]
    hypotheses_flagged: list[str]
    overall_quality: Literal["adequate", "needs_review"]
    cap_applied: bool
    decision_blockers: list[str]
    decision_warnings: list[str]
    summary: str


class PartitionAttemptV1(ExportModel):
    """Expose one initial or repair audit in order."""

    attempt: int = Field(ge=1)
    action: str
    hypothesis_space: HypothesisSpaceSnapshotV1 | None
    audit: PartitionAuditV1


class PartitionResolutionV1(ExportModel):
    """Expose the complete partition gate history and accepted final audit."""

    status: Literal["repairing", "accepted", "blocked"]
    attempts: list[PartitionAttemptV1]
    final_audit: PartitionAuditV1


class DiscriminatorContrastContextV1(ExportModel):
    """Expose the exact accepted opposed predictions reviewed for one candidate."""

    h1_prediction_id: str
    h1_prediction_description: str
    h2_prediction_id: str
    h2_prediction_description: str
    contrast_dimension: str
    reasoning: str


class DiscriminatorCandidateV1(ExportModel):
    """Expose one non-equal comparison and its exact corpus quote."""

    candidate_id: str
    evidence_id: str
    evidence_description: str
    evidence_source_text: str
    source_id: str | None
    source_span_id: str | None
    approximate_date: str | None
    h1_id: str
    h1_description: str
    h1_causal_mechanism: str
    h2_id: str
    h2_description: str
    h2_causal_mechanism: str
    favored_hypothesis_id: str
    h1_relative_likelihood: float = Field(gt=0)
    h2_relative_likelihood: float = Field(gt=0)
    raw_likelihood_ratio: float = Field(ge=1.0)
    aligned_prediction_ids: list[str]
    proposed_prediction_links: list[EvidencePredictionLinkV1]
    accepted_prediction_contrasts: list[DiscriminatorContrastContextV1]
    pass3_justification: str


class AcceptedDiscriminatorJudgmentV1(ExportModel):
    disposition: Literal["accepted"]
    candidate_id: str
    evidence_id: str
    h1_id: str
    h2_id: str
    basis: str
    reasoning: str


class RejectedDiscriminatorJudgmentV1(ExportModel):
    disposition: Literal["rejected"]
    candidate_id: str
    evidence_id: str
    h1_id: str
    h2_id: str
    basis: str
    failure_class: Literal[
        "shared_prediction",
        "compatible_with_both",
        "indirect_only",
        "counterfactual_not_identified",
        "wrong_causal_stage",
        "temporal_mismatch",
        "source_quote_mismatch",
        "trace_production_confound",
        "other",
    ]
    reasoning: str
    repair_instruction: str


DiscriminatorJudgmentV1 = Annotated[
    AcceptedDiscriminatorJudgmentV1 | RejectedDiscriminatorJudgmentV1,
    Field(discriminator="disposition"),
]


class DiscriminatorAuditV1(ExportModel):
    testing_sha256: str
    inference_mode: str
    candidates: list[DiscriminatorCandidateV1]
    judgments: list[DiscriminatorJudgmentV1]
    reviewer_model: str
    decision_blockers: list[str]
    accepted_count: int = Field(ge=0)
    rejected_count: int = Field(ge=0)
    summary: str


class DiscriminatorAuditAttemptV1(ExportModel):
    attempt: int = Field(ge=1)
    action: str
    testing_sha256: str
    audit: DiscriminatorAuditV1


class DiscriminatorAuditResolutionV1(ExportModel):
    status: Literal["repairing", "accepted", "blocked"]
    attempts: list[DiscriminatorAuditAttemptV1]
    final_audit: DiscriminatorAuditV1
    effective_testing_sha256: str | None = None


class PriorSpecificationV1(ExportModel):
    """Expose prior weights and every declared input that informed them."""

    method: Literal["uniform", "researcher"]
    weights: dict[str, float]
    rationale: str
    evidence_ids: list[str]
    external_source_refs: list[str]


class EvidenceExclusionV1(ExportModel):
    """Expose one item neutralized to prevent inferential double use."""

    evidence_id: str
    reasons: list[Literal["hypothesis_generation", "prior_input"]]
    related_hypothesis_ids: list[str]
    explanation: str


class DependenceClusterV1(ExportModel):
    """Expose declared evidence lineage without exposing likelihood values."""

    evidence_ids: list[str]
    reason: str
    lineage_type: Literal[
        "duplicate", "shared_source", "same_event", "same_mechanism", "other"
    ] | None
    dependence_strength: float = Field(ge=0.0, le=1.0)


class SourceSpanV1(ExportModel):
    """Expose a content-addressed span without duplicating its full passage."""

    source_span_id: str
    source_text_sha256: str
    allowed_source_ids: list[str]
    attribution: Literal[
        "explicit_marker",
        "carried_marker_context",
        "unassigned",
        "unpacketized",
    ]


class MethodologyIntegrityV1(ExportModel):
    """Carry the controls needed to audit one corpus-conditional inference."""

    status: Literal["verified", "legacy_incomplete"]
    incomplete_reasons: list[str]
    partition_resolution: PartitionResolutionV1 | None
    discriminator_audit_resolution: DiscriminatorAuditResolutionV1 | None
    prior_specification: PriorSpecificationV1 | None
    evidence_exclusions: list[EvidenceExclusionV1]
    dependence_clusters: list[DependenceClusterV1]
    source_spans: list[SourceSpanV1]
    refinement_status: Literal["not_requested", "no_changes", "applied"]
    is_refined: bool


class EvidenceExclusionV2(ExportModel):
    """V2 exclusion record including post-selection refinement exposure."""

    evidence_id: str
    reasons: list[
        Literal[
            "hypothesis_generation",
            "prior_input",
            "post_selection_refinement",
            "same_case_theory_reuse",
        ]
    ]
    related_hypothesis_ids: list[str]
    explanation: str


class MethodologyIntegrityV2(ExportModel):
    """V2 methodology controls with the expanded exclusion vocabulary."""

    status: Literal["verified", "legacy_incomplete"]
    incomplete_reasons: list[str]
    partition_resolution: PartitionResolutionV1 | None
    discriminator_audit_resolution: DiscriminatorAuditResolutionV1 | None
    prior_specification: PriorSpecificationV1 | None
    evidence_exclusions: list[EvidenceExclusionV2]
    dependence_clusters: list[DependenceClusterV1]
    source_spans: list[SourceSpanV1]
    refinement_status: Literal["not_requested", "no_changes", "applied"]
    is_refined: bool


class InferenceProvenanceV2(ExportModel):
    """Expose actual hypothesis-generation and post-selection evidence exposure."""

    mode: Literal[
        "theory_first",
        "discovery_evaluation_split",
        "exploratory_full_corpus",
    ]
    status: Literal[
        "confirmatory_eligible_theory_first",
        "confirmatory_eligible_discovery_evaluation_split",
        "exploratory_post_selection",
    ]
    rationale: str
    theory_material_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    visible_source_ids: list[str]
    visible_evidence_ids: list[str]
    post_selection_evidence_ids: list[str]


class ProcessTracingExportV1(ExportModel):
    """Stable public projection of one internal process-tracing result."""

    schema_version: Literal["pt_export_v1"] = "pt_export_v1"
    producer: ProducerMetadataV1
    artifact_provenance: ArtifactProvenanceV1
    research_question: str
    source_scope: SourceScopeV1
    hypotheses: list[HypothesisV1]
    comparative_support: list[ComparativeSupportV1]
    evidence: list[EvidenceV1]
    absence_findings: list[AbsenceFindingV1]
    verdicts: list[VerdictV1]
    diagnostic_caveats: DiagnosticCaveatsV1
    methodology_integrity: MethodologyIntegrityV1
    limitations: list[str]


class LikelihoodPolicyV2(ExportModel):
    """Named policy that produced the public comparative-support headline."""

    policy_id: str
    label: str
    relevance_treatment: str
    relevance_floor: float
    general_pairwise_cap: float | None
    interpretive_pairwise_cap: float | None
    binding_headline: bool
    rationale: str


class LikelihoodPolicyScenarioV2(ExportModel):
    """Conclusion-level sensitivity under one historical cap policy."""

    policy_id: str
    label: str
    ranking: list[str]
    comparative_support: dict[str, float]
    conclusion_status: Literal["unique_leader", "indeterminate_tie", "not_available"]
    leading_hypothesis_ids: list[str]
    rank_changed_from_primary: bool
    max_absolute_support_shift: float
    narrative_reassessment_required: bool


class LikelihoodPolicySensitivityV2(ExportModel):
    """Public summary of dependence on historical deterministic cap policies."""

    primary_policy_id: str
    scenarios: list[LikelihoodPolicyScenarioV2]
    any_rank_change: bool
    max_absolute_support_shift: float


class ComparativeConclusionV2(ExportModel):
    """Explicitly distinguish a unique lead from an equal-support tie."""

    status: Literal["unique_leader", "indeterminate_tie", "not_available"]
    leading_hypothesis_ids: list[str]
    maximum_comparative_support: float | None = Field(default=None, ge=0.0, le=1.0)
    public_headline_eligible: bool
    public_headline_reason: str


class SourceSilenceFindingV2(ExportModel):
    finding_id: str
    hypothesis_id: str
    prediction_id: str
    source_ids: list[str]
    source_silence_probabilities: dict[str, float]


class SourceSilenceSensitivityV2(ExportModel):
    findings: list[SourceSilenceFindingV2]
    no_absence_comparative_support: dict[str, float]
    with_absence_comparative_support: dict[str, float]
    max_absolute_support_shift: float


class ProcessTracingExportV2(ExportModel):
    """Current workbench projection with actual formulation-exposure provenance."""

    schema_version: Literal["pt_export_v2"] = "pt_export_v2"
    producer: ProducerMetadataV1
    artifact_provenance: ArtifactProvenanceV1
    research_question: str
    source_scope: SourceScopeV1
    hypotheses: list[HypothesisV1]
    comparative_support: list[ComparativeSupportV1]
    comparative_conclusion: ComparativeConclusionV2
    evidence: list[EvidenceV1]
    absence_findings: list[AbsenceFindingV1]
    verdicts: list[VerdictV1]
    diagnostic_caveats: DiagnosticCaveatsV1
    inference_provenance: InferenceProvenanceV2
    methodology_integrity: MethodologyIntegrityV2
    likelihood_policy: LikelihoodPolicyV2 | None = None
    policy_sensitivity: LikelihoodPolicySensitivityV2 | None = None
    source_silence_sensitivity: SourceSilenceSensitivityV2 | None = None
    limitations: list[str]


def _sha256_file(path: Path) -> str:
    """Return the SHA-256 digest of one exact file without loading it whole."""

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_commit() -> str | None:
    """Return the exact producer commit when this module lives in a Git checkout."""

    repo_root = Path(__file__).resolve().parents[1]
    completed = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    )
    candidate = completed.stdout.strip()
    if completed.returncode != 0 or len(candidate) != 40:
        return None
    return candidate


def _unique(values: list[str]) -> list[str]:
    """Preserve first occurrence order while removing duplicate caveats."""

    return list(dict.fromkeys(value for value in values if value))


def _source_scope(result: ProcessTracingResult) -> SourceScopeV1:
    """Project source metadata and deterministically derive explicit claim caps."""

    packet = None
    declared_high_priority_gaps: list[str] = []
    packet_limits: list[str] = []
    if result.source_packet is not None:
        source_packet = result.source_packet
        declared_high_priority_gaps = list(source_packet.high_priority_gaps)
        packet_limits = list(source_packet.limitations)
        packet = SourcePacketSummaryV1(
            case_name=source_packet.case_name,
            focal_window=source_packet.focal_window,
            outcome=source_packet.outcome,
            source_count=source_packet.source_count,
            source_groups=source_packet.source_groups,
            source_kinds=source_packet.source_kinds,
            date_coverage=source_packet.date_coverage,
            known_gap_count=source_packet.known_gap_count,
            high_priority_gaps=source_packet.high_priority_gaps,
            unresolved_high_priority_gap_count=source_packet.unresolved_high_priority_gap_count,
            limitations=source_packet.limitations,
        )

    coverage = None
    coverage_limits: list[str] = []
    if result.source_coverage is not None:
        report = result.source_coverage
        coverage = SourceCoverageSummaryV1(
            source_count=report.source_count,
            sources_with_input_markers=report.sources_with_input_markers,
            sources_with_evidence=report.sources_with_evidence,
            evidence_count=report.evidence_count,
            assigned_evidence_count=report.assigned_evidence_count,
            unassigned_evidence_ids=report.unassigned_evidence_ids,
            missing_source_ids=report.missing_source_ids,
            input_only_source_ids=report.input_only_source_ids,
            unconfigured_source_ids=report.unconfigured_source_ids,
            items=[
                SourceCoverageItemV1(
                    source_id=item.source_id,
                    title=item.title,
                    source_group=item.source_group,
                    source_kind=item.source_kind,
                    status=item.status,
                    evidence_ids=item.evidence_ids,
                )
                for item in report.items
            ],
        )
        if report.missing_source_ids:
            coverage_limits.append(
                "Missing declared sources: " + ", ".join(report.missing_source_ids)
            )
        if report.input_only_source_ids:
            coverage_limits.append(
                "Sources present in the input but absent from extracted evidence: "
                + ", ".join(report.input_only_source_ids)
            )
        if report.unconfigured_source_ids:
            coverage_limits.append(
                "Sources lack explicit coverage markers: "
                + ", ".join(report.unconfigured_source_ids)
            )

    claim_limits: list[str] = []
    if result.source_packet is None:
        claim_limits.append(
            "No source packet governs corpus scope; causal claims are limited to the supplied text."
        )
    elif result.source_packet.unresolved_high_priority_gap_count:
        claim_limits.append(
            f"{result.source_packet.unresolved_high_priority_gap_count} high-priority "
            "source gap(s) remain unresolved; declared high-priority gaps: "
            + ", ".join(result.source_packet.high_priority_gaps)
        )
    if result.source_coverage is None:
        claim_limits.append(
            "Source coverage was not computed; packet-to-evidence completeness is unknown."
        )
    claim_limits.extend(coverage_limits)
    if result.partition_audit is None:
        claim_limits.append("Hypothesis partition quality was not audited.")
    elif result.partition_audit.cap_applied:
        claim_limits.append("Hypothesis partition audit applied a claim cap.")
    if result.diagnostic_matrix is None:
        claim_limits.append("Pairwise diagnostic coverage was not computed.")
    elif result.diagnostic_matrix.grade_cap_applied:
        claim_limits.append("At least one rival pair lacks discriminating evidence.")

    return SourceScopeV1(
        packet=packet,
        coverage=coverage,
        declared_high_priority_gaps=declared_high_priority_gaps,
        limitations=_unique(packet_limits + coverage_limits),
        claim_limits=_unique(claim_limits),
    )


def _export_partition_audit(audit: PartitionAudit) -> PartitionAuditV1:
    """Project a deterministic partition decision without importing internal schemas."""

    return PartitionAuditV1(
        research_question_adequate=audit.research_question_adequate,
        rival_pairs=[
            RivalPairAuditV1(
                h1_id=pair.h1_id,
                h2_id=pair.h2_id,
                overlap_concern=pair.overlap_concern,
                complementary_concern=pair.complementary_concern,
                absorptive_concern=pair.absorptive_concern,
                prediction_contrasts=[
                    PredictionContrastV1(
                        h1_prediction_id=contrast.h1_prediction_id,
                        h2_prediction_id=contrast.h2_prediction_id,
                        contrast_dimension=contrast.contrast_dimension,
                        reasoning=contrast.reasoning,
                    )
                    for contrast in pair.prediction_contrasts
                ],
                discriminator_count=pair.discriminator_count,
                concern_detail=pair.concern_detail,
            )
            for pair in audit.rival_pairs
        ],
        hypotheses_flagged=audit.hypotheses_flagged,
        overall_quality=audit.overall_quality,
        cap_applied=audit.cap_applied,
        decision_blockers=audit.decision_blockers,
        decision_warnings=audit.decision_warnings,
        summary=audit.summary,
    )


def _export_hypothesis_space(space) -> HypothesisSpaceSnapshotV1:
    """Project one exact candidate partition without Bayesian state."""

    return HypothesisSpaceSnapshotV1(
        research_question=space.research_question,
        hypotheses=[
            HypothesisV1(
                hypothesis_id=hypothesis.id,
                description=hypothesis.description,
                source=hypothesis.source,
                generation_evidence_ids=hypothesis.generation_evidence_ids,
                generation_rationale=hypothesis.generation_rationale,
                theoretical_basis=hypothesis.theoretical_basis,
                causal_mechanism=hypothesis.causal_mechanism,
                observable_predictions=[
                    PredictionV1(
                        prediction_id=prediction.id,
                        description=prediction.description,
                    )
                    for prediction in hypothesis.observable_predictions
                ],
            )
            for hypothesis in space.hypotheses
        ],
    )


def _export_discriminator_audit(audit) -> DiscriminatorAuditV1:
    """Project one exact-quote semantic audit without changing its judgments."""

    candidates = [
        DiscriminatorCandidateV1(
            candidate_id=candidate.candidate_id,
            evidence_id=candidate.evidence_id,
            evidence_description=candidate.evidence_description,
            evidence_source_text=candidate.evidence_source_text,
            source_id=candidate.source_id,
            source_span_id=candidate.source_span_id,
            approximate_date=candidate.approximate_date,
            h1_id=candidate.h1_id,
            h1_description=candidate.h1_description,
            h1_causal_mechanism=candidate.h1_causal_mechanism,
            h2_id=candidate.h2_id,
            h2_description=candidate.h2_description,
            h2_causal_mechanism=candidate.h2_causal_mechanism,
            favored_hypothesis_id=candidate.favored_hypothesis_id,
            h1_relative_likelihood=candidate.h1_relative_likelihood,
            h2_relative_likelihood=candidate.h2_relative_likelihood,
            raw_likelihood_ratio=candidate.raw_likelihood_ratio,
            aligned_prediction_ids=candidate.aligned_prediction_ids,
            proposed_prediction_links=[
                EvidencePredictionLinkV1(
                    hypothesis_id=link.hypothesis_id,
                    prediction_id=link.prediction_id,
                    assessment=link.assessment,
                    directness=link.directness,
                    reasoning=link.reasoning,
                )
                for link in candidate.proposed_prediction_links
            ],
            accepted_prediction_contrasts=[
                DiscriminatorContrastContextV1(**contrast.model_dump())
                for contrast in candidate.accepted_prediction_contrasts
            ],
            pass3_justification=candidate.pass3_justification,
        )
        for candidate in audit.candidates
    ]
    judgments: list[DiscriminatorJudgmentV1] = []
    for judgment in audit.judgments:
        values = judgment.model_dump()
        if judgment.disposition == "accepted":
            judgments.append(AcceptedDiscriminatorJudgmentV1(**values))
        else:
            judgments.append(RejectedDiscriminatorJudgmentV1(**values))
    return DiscriminatorAuditV1(
        testing_sha256=audit.testing_sha256,
        inference_mode=audit.inference_mode,
        candidates=candidates,
        judgments=judgments,
        reviewer_model=audit.reviewer_model,
        decision_blockers=audit.decision_blockers,
        accepted_count=audit.accepted_count,
        rejected_count=audit.rejected_count,
        summary=audit.summary,
    )


def _methodology_integrity(
    result: ProcessTracingResult,
    *,
    export_version: Literal["v1", "v2"] = "v1",
) -> MethodologyIntegrityV1 | MethodologyIntegrityV2:
    """Validate and export controls without turning legacy artifacts into false proof."""

    incomplete: list[str] = []
    try:
        validate_hypothesis_provenance(
            result.extraction,
            result.hypothesis_space,
            result.hypothesis_generation_view,
        )
    except ValueError as exc:
        incomplete.append(f"hypothesis provenance: {exc}")

    if (
        result.inference_design is None
        or result.hypothesis_generation_view is None
        or result.inference_status == "legacy_unclassified"
    ):
        incomplete.append("inference design or hypothesis-generation exposure is missing")
    else:
        try:
            added_ids, removed_ids = refinement_evidence_delta(result.refinement)
            require_generation_view_integrity(
                result.extraction,
                result.inference_design,
                result.hypothesis_generation_view,
                added_evidence_ids=added_ids,
                removed_evidence_ids=removed_ids,
            )
            require_hypothesis_exposure_integrity(
                result.extraction,
                result.hypothesis_space,
                result.hypothesis_generation_view,
            )
            if (
                result.inference_design.mode == "theory_first"
                and result.inference_design.theory_material_sha256 is None
            ):
                raise ValueError(
                    "theory-first result lacks a system-bound theory-material hash"
                )
        except ValueError as exc:
            incomplete.append(f"inference exposure: {exc}")

    resolution = result.partition_resolution
    if resolution is None:
        incomplete.append("partition resolution is missing")
    else:
        if resolution.status != "accepted":
            incomplete.append(f"partition resolution status is {resolution.status}")
        if not resolution.attempts:
            incomplete.append("partition resolution has no audit attempts")
        elif resolution.attempts[-1].audit != resolution.final_audit:
            incomplete.append("partition final audit does not match the last recorded attempt")
        if any(attempt.hypothesis_space is None for attempt in resolution.attempts):
            incomplete.append("one or more partition attempts lack a candidate snapshot")
        elif (
            resolution.attempts
            and resolution.attempts[-1].hypothesis_space != result.hypothesis_space
        ):
            incomplete.append("final partition snapshot does not match the published hypothesis space")
        blockers = partition_blockers(result.hypothesis_space, resolution.final_audit)
        if blockers:
            incomplete.append("partition has deterministic blockers: " + "; ".join(blockers))
        if result.partition_audit != resolution.final_audit:
            incomplete.append("published partition audit does not match the final resolution")

    prior = result.prior_specification
    if prior is None:
        incomplete.append("prior specification is missing")
    else:
        try:
            prior.validate_for(
                [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses],
                [evidence.id for evidence in result.extraction.evidence],
            )
        except ValueError as exc:
            incomplete.append(f"prior specification: {exc}")

    try:
        require_evidence_exclusion_integrity(
            result.audited_testing,
            result.hypothesis_space,
            prior.evidence_ids if prior is not None else [],
            result.post_selection_evidence_ids,
            {item.id for item in result.extraction.evidence},
            post_selection_reason_for_design(result.inference_design),
        )
    except ValueError as exc:
        incomplete.append(f"evidence exclusions: {exc}")

    if result.partition_audit is None:
        incomplete.append("prediction lineage cannot be verified without a partition audit")
    else:
        try:
            require_prediction_lineage_integrity(
                result.audited_testing,
                result.hypothesis_space,
                result.partition_audit,
                excluded_evidence_ids={
                    exclusion.evidence_id
                    for exclusion in result.audited_testing.evidence_exclusions
                },
            )
        except ValueError as exc:
            incomplete.append(f"prediction lineage: {exc}")

    if result.partition_audit is None:
        incomplete.append(
            "independent discriminator audit cannot be verified without a partition audit"
        )
    else:
        try:
            require_discriminator_audit_integrity(
                result.discriminator_audit_resolution,
                result.extraction,
                result.hypothesis_space,
                result.partition_audit,
                result.testing,
                inference_mode=(
                    result.inference_design.mode
                    if result.inference_design is not None
                    else None
                ),
            )
        except ValueError as exc:
            incomplete.append(f"independent discriminator audit: {exc}")

    if result.mechanism_trace is None:
        incomplete.append("temporal mechanism trace is missing")
    else:
        try:
            require_mechanism_audit_integrity(
                result.mechanism_audit_resolution,
                result.mechanism_trace,
                result.extraction,
                result.hypothesis_space,
            )
        except ValueError as exc:
            incomplete.append(f"independent mechanism audit: {exc}")

    if any(cluster.lineage_type is None for cluster in result.audited_testing.dependence_clusters):
        incomplete.append("one or more dependence clusters lack typed lineage")

    from pt.source_lineage import source_span_lineage_issues

    span_issues = source_span_lineage_issues(
        result.extraction,
        result.refinement,
        require_catalog=True,
        require_packet_attribution=result.source_packet is not None,
    )
    if span_issues:
        incomplete.append("source span lineage: " + "; ".join(span_issues))

    if result.source_packet is not None:
        coverage_ids = {
            item.source_id for item in result.source_coverage.items
        } if result.source_coverage is not None else set()
        evidence_without_source = [
            evidence.id for evidence in result.extraction.evidence if not evidence.source_id
        ]
        evidence_with_unknown_source = {
            evidence.id: evidence.source_id
            for evidence in result.extraction.evidence
            if evidence.source_id and evidence.source_id not in coverage_ids
        }
        if evidence_without_source:
            incomplete.append(
                "source-packet evidence lacks source_id: "
                + ", ".join(sorted(evidence_without_source))
            )
        if evidence_with_unknown_source:
            incomplete.append(
                "evidence references unknown source ids: "
                + ", ".join(
                    f"{evidence_id}={source_id}"
                    for evidence_id, source_id in sorted(evidence_with_unknown_source.items())
                )
            )
        if result.source_coverage is None:
            incomplete.append("source-packet run lacks source coverage")
        elif result.source_coverage.unassigned_evidence_ids:
            incomplete.append(
                "source coverage leaves evidence unassigned: "
                + ", ".join(result.source_coverage.unassigned_evidence_ids)
            )

    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else None
    )
    top_sensitivity = next(
        (
            item
            for item in result.bayesian.sensitivity
            if item.hypothesis_id == top_id
        ),
        None,
    )
    expected_rank_stability = (
        "not_assessed"
        if top_sensitivity is None
        else "stable"
        if top_sensitivity.rank_stable
        else "unstable"
    )
    if result.synthesis.rank_stability != expected_rank_stability:
        incomplete.append(
            "synthesis rank stability conflicts with deterministic sensitivity: "
            f"expected {expected_rank_stability}, got {result.synthesis.rank_stability}"
        )
    calibrated_synthesis = calibrate_synthesis_verdicts(
        result.synthesis,
        result.bayesian,
        result.audited_testing,
        result.extraction,
        result.partition_audit,
    )
    calibrated_by_id = {
        verdict.hypothesis_id: verdict
        for verdict in calibrated_synthesis.verdicts
    }
    for verdict in result.synthesis.verdicts:
        calibrated = calibrated_by_id[verdict.hypothesis_id]
        if verdict.status != calibrated.status:
            incomplete.append(
                f"verdict {verdict.hypothesis_id} status {verdict.status} "
                f"requires calibration to {calibrated.status}"
            )
        if verdict.posterior_robustness != calibrated.posterior_robustness:
            incomplete.append(
                f"verdict {verdict.hypothesis_id} robustness "
                f"{verdict.posterior_robustness} conflicts with "
                f"{calibrated.posterior_robustness}"
            )

    expected_refined = result.refinement_status == "applied"
    if result.is_refined != expected_refined:
        incomplete.append("is_refined conflicts with refinement_status")
    if result.refinement_status == "not_requested" and result.refinement is not None:
        incomplete.append("refinement artifact exists although refinement was not requested")
    if result.refinement_status != "not_requested" and result.refinement is None:
        incomplete.append("refinement status lacks a refinement artifact")
    if result.refinement_status == "applied" and result.refinement is not None:
        refined_attempt = next(
            (
                attempt
                for attempt in (resolution.attempts if resolution is not None else [])
                if attempt.action == "refinement_reaudit"
            ),
            None,
        )
        changed_hypothesis_ids = {
            item.hypothesis_id
            for item in result.refinement.hypothesis_refinements
            if item.refinement_type != "merge_suggestion"
        }
        if changed_hypothesis_ids:
            if refined_attempt is None or refined_attempt.hypothesis_space is None:
                incomplete.append("refinement hypothesis transition lacks a candidate snapshot")
            else:
                refined_ids = {
                    hypothesis.id
                    for hypothesis in refined_attempt.hypothesis_space.hypotheses
                }
                unknown_refinement_ids = changed_hypothesis_ids - refined_ids
                if unknown_refinement_ids:
                    incomplete.append(
                        "refinement targets absent from its re-audited snapshot: "
                        + ", ".join(sorted(unknown_refinement_ids))
                    )

    exported_resolution = None
    if resolution is not None:
        exported_resolution = PartitionResolutionV1(
            status=resolution.status,
            attempts=[
                PartitionAttemptV1(
                    attempt=attempt.attempt,
                    action=attempt.action,
                    hypothesis_space=(
                        _export_hypothesis_space(attempt.hypothesis_space)
                        if attempt.hypothesis_space is not None
                        else None
                    ),
                    audit=_export_partition_audit(attempt.audit),
                )
                for attempt in resolution.attempts
            ],
            final_audit=_export_partition_audit(resolution.final_audit),
        )

    exported_prior = None
    if prior is not None:
        exported_prior = PriorSpecificationV1(
            method=prior.method,
            weights=prior.weights,
            rationale=prior.rationale,
            evidence_ids=prior.evidence_ids,
            external_source_refs=prior.external_source_refs,
        )

    exported_discriminator_resolution = None
    if result.discriminator_audit_resolution is not None:
        discriminator_resolution = result.discriminator_audit_resolution
        exported_discriminator_resolution = DiscriminatorAuditResolutionV1(
            status=discriminator_resolution.status,
            attempts=[
                DiscriminatorAuditAttemptV1(
                    attempt=attempt.attempt,
                    action=attempt.action,
                    testing_sha256=attempt.testing_sha256,
                    audit=_export_discriminator_audit(attempt.audit),
                )
                for attempt in discriminator_resolution.attempts
            ],
            final_audit=_export_discriminator_audit(
                discriminator_resolution.final_audit
            ),
            effective_testing_sha256=(
                testing_sha256(discriminator_resolution.effective_testing)
                if discriminator_resolution.effective_testing is not None
                else None
            ),
        )

    common = dict(
        status="legacy_incomplete" if incomplete else "verified",
        incomplete_reasons=_unique(incomplete),
        partition_resolution=exported_resolution,
        discriminator_audit_resolution=exported_discriminator_resolution,
        prior_specification=exported_prior,
        dependence_clusters=[
            DependenceClusterV1(
                evidence_ids=cluster.evidence_ids,
                reason=cluster.reason,
                lineage_type=cluster.lineage_type,
                dependence_strength=cluster.dependence_strength,
            )
            for cluster in result.audited_testing.dependence_clusters
        ],
        source_spans=[
            SourceSpanV1(
                source_span_id=span.id,
                source_text_sha256=span.source_text_sha256,
                allowed_source_ids=span.allowed_source_ids,
                attribution=span.attribution,
            )
            for span in result.extraction.source_spans
        ],
        refinement_status=result.refinement_status,
        is_refined=result.is_refined,
    )
    if export_version == "v2":
        return MethodologyIntegrityV2.model_validate({
            **common,
            "evidence_exclusions": [
                EvidenceExclusionV2(
                    evidence_id=exclusion.evidence_id,
                    reasons=exclusion.reasons,
                    related_hypothesis_ids=exclusion.related_hypothesis_ids,
                    explanation=exclusion.explanation,
                )
                for exclusion in result.audited_testing.evidence_exclusions
            ],
        })
    unsupported = [
        exclusion.evidence_id
        for exclusion in result.audited_testing.evidence_exclusions
        if {
            "post_selection_refinement",
            "same_case_theory_reuse",
        }
        & set(exclusion.reasons)
    ]
    if unsupported:
        raise ValueError(
            "pt_export_v1 cannot represent post-selection evidence exclusions; "
            "build pt_export_v2 instead"
        )
    return MethodologyIntegrityV1.model_validate({
        **common,
        "evidence_exclusions": [
                EvidenceExclusionV1(
                    evidence_id=exclusion.evidence_id,
                    reasons=cast(
                        list[Literal["hypothesis_generation", "prior_input"]],
                        [
                            reason
                            for reason in exclusion.reasons
                            if reason
                            in {"hypothesis_generation", "prior_input"}
                        ],
                    ),
                related_hypothesis_ids=exclusion.related_hypothesis_ids,
                explanation=exclusion.explanation,
            )
            for exclusion in result.audited_testing.evidence_exclusions
        ],
    })


def _build_export(
    result: ProcessTracingResult,
    *,
    export_version: Literal["v1", "v2"],
    result_path: Path,
    report_path: Path | None = None,
    created_at: datetime | None = None,
    export_command: str = "python -m pt.export",
    producer_commit: str | None = None,
) -> ProcessTracingExportV1 | ProcessTracingExportV2:
    """Build one strict public export from an exact internal result artifact."""

    if result.source_text_sha256 is None:
        raise ValueError("result.source_text_sha256 is required for export provenance")
    if not result_path.is_file():
        raise FileNotFoundError(f"result artifact not found: {result_path}")
    if report_path is not None and not report_path.is_file():
        raise FileNotFoundError(f"report artifact not found: {report_path}")
    artifact_result = ProcessTracingResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )
    if artifact_result != result:
        raise ValueError("result does not match the exact result_path artifact")

    readout = inference_readout_for_result(result)
    if export_version == "v1" and result.inference_status == "legacy_unclassified":
        # V1 is the frozen compatibility seam. Preserve its historical projection
        # for legacy artifacts while V2 and all explicitly classified results use
        # the mode-aware public claim ceiling.
        readout = inference_readout_for_status(
            "confirmatory_eligible_theory_first"
        )

    bayesian = result.bayesian
    if export_version == "v2" and readout.normalized_comparative_support_available:
        # V2 is the evolving public seam. Deterministically replay legacy result
        # artifacts under the current named headline policy without mutating the
        # source artifact or changing the frozen V1 compatibility projection.
        bayesian = replay_bayesian_policy_analysis(result)
    policy_replay_changed = (
        bayesian.ranking != result.bayesian.ranking
        or {
            item.hypothesis_id: item.final_posterior
            for item in bayesian.posteriors
        }
        != {
            item.hypothesis_id: item.final_posterior
            for item in result.bayesian.posteriors
        }
    )

    source_scope = _source_scope(result)
    posterior_by_id = {item.hypothesis_id: item for item in bayesian.posteriors}
    sensitivity_by_id = {item.hypothesis_id: item for item in bayesian.sensitivity}

    exported_hypotheses = [
        HypothesisV1(
            hypothesis_id=hypothesis.id,
            description=hypothesis.description,
            source=hypothesis.source,
            generation_evidence_ids=hypothesis.generation_evidence_ids,
            generation_rationale=hypothesis.generation_rationale,
            theoretical_basis=hypothesis.theoretical_basis,
            causal_mechanism=hypothesis.causal_mechanism,
            observable_predictions=[
                PredictionV1(prediction_id=prediction.id, description=prediction.description)
                for prediction in hypothesis.observable_predictions
            ],
        )
        for hypothesis in result.hypothesis_space.hypotheses
    ]
    exported_hypothesis_ids = {item.hypothesis_id for item in exported_hypotheses}
    ranked_ids = set(bayesian.ranking)
    if RESIDUAL_ID in ranked_ids and RESIDUAL_ID not in exported_hypothesis_ids:
        exported_hypotheses.append(
            HypothesisV1(
                hypothesis_id=RESIDUAL_ID,
                is_residual=True,
                description=(
                    "None of the listed explanations (other cause, or a genuinely "
                    "conjunctural combination)"
                ),
                source="residual",
                generation_evidence_ids=[],
                generation_rationale=(
                    "Deterministically added after hypothesis testing to reserve support "
                    "for unlisted or conjunctural explanations."
                ),
                theoretical_basis=(
                    "Exhaustiveness: reserve mass so the listed set need not contain the truth."
                ),
                causal_mechanism="Residual; no specific mechanism.",
                observable_predictions=[],
            )
        )
        exported_hypothesis_ids.add(RESIDUAL_ID)
    unknown_ranked_ids = ranked_ids - exported_hypothesis_ids
    if unknown_ranked_ids:
        raise ValueError(
            "ranking references hypotheses absent from the declared or residual hypothesis set: "
            + ", ".join(sorted(unknown_ranked_ids))
        )
    unranked_hypothesis_ids = exported_hypothesis_ids - ranked_ids
    if unranked_hypothesis_ids:
        raise ValueError(
            "declared hypotheses are absent from the comparative-support ranking: "
            + ", ".join(sorted(unranked_hypothesis_ids))
        )

    support: list[ComparativeSupportV1] = []
    if readout.normalized_comparative_support_available:
        for rank, hypothesis_id in enumerate(bayesian.ranking, start=1):
            if hypothesis_id not in posterior_by_id:
                raise ValueError(f"ranking references unknown posterior: {hypothesis_id}")
            posterior = posterior_by_id[hypothesis_id]
            sensitivity = sensitivity_by_id.get(hypothesis_id)
            support.append(
                ComparativeSupportV1(
                    hypothesis_id=hypothesis_id,
                    rank=rank,
                    comparative_support_weight=posterior.final_posterior,
                    robustness=posterior.robustness,
                    sensitivity_low=(
                        sensitivity.posterior_low if sensitivity else None
                    ),
                    sensitivity_high=(
                        sensitivity.posterior_high if sensitivity else None
                    ),
                    rank_stable=(sensitivity.rank_stable if sensitivity else None),
                    top_driver_evidence_ids=posterior.top_drivers,
                )
            )

    partition = result.partition_audit
    diagnostic = result.diagnostic_matrix
    coverage_gaps: list[str] = []
    if result.source_coverage is not None:
        coverage_gaps = _unique(
            result.source_coverage.missing_source_ids
            + result.source_coverage.input_only_source_ids
            + result.source_coverage.unconfigured_source_ids
        )
    critic_findings = []
    if result.critic is not None:
        critic_findings = [
            f"{finding.severity}:{finding.finding_type}:{finding.target}"
            for finding in result.critic.findings
        ]

    caveats = DiagnosticCaveatsV1(
        partition_quality=(partition.overall_quality if partition else "unknown"),
        partition_cap_applied=(partition.cap_applied if partition else False),
        hypotheses_flagged=(partition.hypotheses_flagged if partition else []),
        diagnostic_grade_cap_applied=(diagnostic.grade_cap_applied if diagnostic else False),
        pairs_without_discriminators=(
            diagnostic.pairs_without_discriminators if diagnostic else []
        ),
        unresolved_high_priority_gap_count=(
            result.source_packet.unresolved_high_priority_gap_count
            if result.source_packet
            else 0
        ),
        declared_high_priority_gaps=(
            result.source_packet.high_priority_gaps if result.source_packet else []
        ),
        source_coverage_gaps=coverage_gaps,
        critic_findings=critic_findings,
        synthesis_rank_stability=(
            result.synthesis.rank_stability
            if readout.normalized_comparative_support_available
            else "not_assessed"
        ),
    )

    report_digest = _sha256_file(report_path) if report_path else None
    packet_path = result.source_packet.source_packet_path if result.source_packet else None
    created = created_at or datetime.now(UTC)
    limitations = _unique(
        list(result.synthesis.limitations)
        + source_scope.limitations
        + source_scope.claim_limits
        + (
            [readout.explanation, readout.next_step]
            if not readout.normalized_comparative_support_available
            else []
        )
        + (
            [
                "Persisted hypothesis-verdict prose was withheld because the current "
                "likelihood policy changed comparative support; fresh synthesis and "
                "terminal review are required before publishing revised verdict prose."
            ]
            if policy_replay_changed
            else []
        )
    )

    common = dict(
        producer=ProducerMetadataV1(
            git_commit=producer_commit if producer_commit is not None else _git_commit(),
            export_command=export_command,
            created_at=created,
        ),
        artifact_provenance=ArtifactProvenanceV1(
            result_json_path=str(result_path),
            result_json_sha256=_sha256_file(result_path),
            report_html_path=(str(report_path) if report_path else None),
            report_html_sha256=report_digest,
            source_text_sha256=result.source_text_sha256,
            source_packet_path=packet_path,
        ),
        research_question=result.hypothesis_space.research_question,
        source_scope=source_scope,
        hypotheses=exported_hypotheses,
        comparative_support=support,
        evidence=[
            EvidenceV1(
                evidence_id=evidence.id,
                description=evidence.description,
                source_text=evidence.source_text,
                source_id=evidence.source_id,
                source_span_id=evidence.source_span_id,
                source_quote=evidence.source_quote,
                evidence_type=evidence.evidence_type,
                approximate_date=evidence.approximate_date,
                source_group=evidence.source_group,
                source_genre=evidence.source_genre,
                trace_production_relevance=evidence.trace_production_relevance,
                prediction_links=[
                    EvidencePredictionLinkV1(
                        hypothesis_id=link.hypothesis_id,
                        prediction_id=link.prediction_id,
                        assessment=link.assessment,
                        directness=link.directness,
                        reasoning=link.reasoning,
                    )
                    for likelihood in result.audited_testing.evidence_likelihoods
                    if likelihood.evidence_id == evidence.id
                    for link in likelihood.prediction_links
                ],
            )
            for evidence in result.extraction.evidence
        ],
        absence_findings=[
            AbsenceFindingV1(
                hypothesis_id=finding.hypothesis_id,
                prediction_id=finding.prediction_id,
                missing_evidence=finding.missing_evidence,
                severity=finding.severity,
                would_be_extractable=finding.would_be_extractable,
                expected_source_genre=finding.expected_source_genre,
                expected_source_location=finding.expected_source_location,
                reasoning=finding.reasoning,
            )
            for finding in result.absence.evaluations
        ],
        verdicts=(
            [
                VerdictV1(
                    hypothesis_id=verdict.hypothesis_id,
                    status=verdict.status,
                    key_evidence_for=verdict.key_evidence_for,
                    key_evidence_against=verdict.key_evidence_against,
                    steelman=verdict.steelman,
                    reasoning=verdict.reasoning,
                    posterior_robustness=verdict.posterior_robustness,
                )
                for verdict in result.synthesis.verdicts
            ]
            if readout.hypothesis_verdicts_available and not policy_replay_changed
            else []
        ),
        diagnostic_caveats=caveats,
        limitations=limitations,
    )
    methodology_integrity = _methodology_integrity(
        result,
        export_version=export_version,
    )
    if export_version == "v1":
        return ProcessTracingExportV1.model_validate(
            {**common, "methodology_integrity": methodology_integrity}
        )
    if (
        result.inference_design is None
        or result.hypothesis_generation_view is None
        or result.inference_status == "legacy_unclassified"
    ):
        raise ValueError(
            "pt_export_v2 requires a valid inference design and recorded "
            "hypothesis-generation view"
        )
    if not isinstance(methodology_integrity, MethodologyIntegrityV2):
        raise AssertionError("v2 export requires v2 methodology integrity")
    exported_policy = None
    if bayesian.likelihood_policy is not None:
        policy = bayesian.likelihood_policy
        exported_policy = LikelihoodPolicyV2(
            policy_id=policy.policy_id,
            label=policy.label,
            relevance_treatment=policy.relevance_treatment,
            relevance_floor=policy.relevance_floor,
            general_pairwise_cap=policy.general_pairwise_cap,
            interpretive_pairwise_cap=policy.interpretive_pairwise_cap,
            binding_headline=policy.binding_headline,
            rationale=policy.rationale,
        )
    exported_sensitivity = None
    if bayesian.policy_sensitivity is not None:
        policy_sensitivity = bayesian.policy_sensitivity
        exported_sensitivity = LikelihoodPolicySensitivityV2(
            primary_policy_id=policy_sensitivity.primary_policy_id,
            scenarios=[
                LikelihoodPolicyScenarioV2(
                    policy_id=scenario.policy_id,
                    label=scenario.label,
                    ranking=scenario.ranking,
                    comparative_support=scenario.comparative_support,
                    conclusion_status=(
                        "unique_leader"
                        if scenario.top_hypothesis_id is not None
                        else "indeterminate_tie"
                        if scenario.ranking
                        else "not_available"
                    ),
                    leading_hypothesis_ids=(
                        [scenario.top_hypothesis_id]
                        if scenario.top_hypothesis_id is not None
                        else [
                            hypothesis_id
                            for hypothesis_id in scenario.ranking
                            if abs(
                                scenario.comparative_support[hypothesis_id]
                                - max(scenario.comparative_support.values(), default=-1.0)
                            )
                            <= 1e-9
                        ]
                    ),
                    rank_changed_from_primary=scenario.rank_changed_from_primary,
                    max_absolute_support_shift=scenario.max_absolute_support_shift,
                    narrative_reassessment_required=(
                        scenario.narrative_reassessment_required
                    ),
                )
                for scenario in policy_sensitivity.scenarios
            ],
            any_rank_change=policy_sensitivity.any_rank_change,
            max_absolute_support_shift=policy_sensitivity.max_absolute_support_shift,
        )
    exported_source_silence = None
    absence_audit = result.absence.source_silence_audit_resolution
    no_absence = result.absence.no_absence_bayesian
    if (
        readout.normalized_comparative_support_available
        and absence_audit is not None
        and no_absence is not None
    ):
        accepted_ids = {
            judgment.finding_id
            for judgment in absence_audit.judgments
            if judgment.accepted
        }
        findings = [
            SourceSilenceFindingV2(
                finding_id=finding.finding_id,
                hypothesis_id=finding.hypothesis_id,
                prediction_id=finding.prediction_id,
                source_ids=[item.source_id for item in finding.source_opportunities],
                source_silence_probabilities={
                    item.hypothesis_id: item.source_silence_probability
                    for item in finding.hypothesis_likelihoods
                },
            )
            for finding in result.absence.source_silence_likelihoods
            if finding.finding_id in accepted_ids
        ]
        if findings:
            baseline_support = {
                item.hypothesis_id: item.final_posterior
                for item in no_absence.posteriors
            }
            current_support = {
                item.hypothesis_id: item.final_posterior
                for item in result.bayesian.posteriors
            }
            exported_source_silence = SourceSilenceSensitivityV2(
                findings=findings,
                no_absence_comparative_support=baseline_support,
                with_absence_comparative_support=current_support,
                max_absolute_support_shift=max(
                    (
                        abs(current_support[hypothesis_id] - baseline_support[hypothesis_id])
                        for hypothesis_id in baseline_support.keys() & current_support.keys()
                    ),
                    default=0.0,
                ),
            )
    return ProcessTracingExportV2.model_validate({
        **common,
        "comparative_conclusion": (
            ComparativeConclusionV2(
                **comparative_conclusion(bayesian).model_dump(),
                public_headline_eligible=MVP_NUMERICAL_HEADLINE_ELIGIBLE,
                public_headline_reason=MVP_NUMERICAL_HEADLINE_REASON,
            )
            if readout.normalized_comparative_support_available
            else ComparativeConclusionV2(
                status="not_available",
                leading_hypothesis_ids=[],
                maximum_comparative_support=None,
                public_headline_eligible=False,
                public_headline_reason=(
                    "The inference design does not license normalized comparative "
                    "support as a public readout."
                ),
            )
        ),
        "inference_provenance": InferenceProvenanceV2(
            mode=result.inference_design.mode,
            status=result.inference_status,
            rationale=result.inference_design.rationale,
            theory_material_sha256=result.inference_design.theory_material_sha256,
            visible_source_ids=result.hypothesis_generation_view.visible_source_ids,
            visible_evidence_ids=result.hypothesis_generation_view.visible_evidence_ids,
            post_selection_evidence_ids=result.post_selection_evidence_ids,
        ),
        "methodology_integrity": methodology_integrity,
        "likelihood_policy": exported_policy,
        "policy_sensitivity": exported_sensitivity,
        "source_silence_sensitivity": exported_source_silence,
    })


def build_export_v1(
    result: ProcessTracingResult,
    *,
    result_path: Path,
    report_path: Path | None = None,
    created_at: datetime | None = None,
    export_command: str = "python -m pt.export --schema-version v1",
    producer_commit: str | None = None,
) -> ProcessTracingExportV1:
    """Build the frozen v1 projection for legacy consumers."""

    export = _build_export(
        result,
        export_version="v1",
        result_path=result_path,
        report_path=report_path,
        created_at=created_at,
        export_command=export_command,
        producer_commit=producer_commit,
    )
    if not isinstance(export, ProcessTracingExportV1):
        raise TypeError("internal error: v1 builder returned the wrong export type")
    return export


def build_export_v2(
    result: ProcessTracingResult,
    *,
    result_path: Path,
    report_path: Path | None = None,
    created_at: datetime | None = None,
    export_command: str = "python -m pt.export --schema-version v2",
    producer_commit: str | None = None,
) -> ProcessTracingExportV2:
    """Build the current projection with actual inference-exposure provenance."""

    export = _build_export(
        result,
        export_version="v2",
        result_path=result_path,
        report_path=report_path,
        created_at=created_at,
        export_command=export_command,
        producer_commit=producer_commit,
    )
    if not isinstance(export, ProcessTracingExportV2):
        raise TypeError("internal error: v2 builder returned the wrong export type")
    return export


def _write_export(
    export: ExportModel,
    output_path: Path,
    *,
    overwrite: bool = False,
) -> None:
    """Write deterministic UTF-8 JSON, refusing implicit artifact replacement."""

    if output_path.exists() and not overwrite:
        raise FileExistsError(
            f"export already exists: {output_path}; pass overwrite=True or CLI --force"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(export.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def write_export_v1(
    export: ProcessTracingExportV1,
    output_path: Path,
    *,
    overwrite: bool = False,
) -> None:
    """Write a deterministic frozen-v1 export."""

    _write_export(export, output_path, overwrite=overwrite)


def write_export_v2(
    export: ProcessTracingExportV2,
    output_path: Path,
    *,
    overwrite: bool = False,
) -> None:
    """Write deterministic v2 JSON with the same overwrite protection as v1."""

    _write_export(export, output_path, overwrite=overwrite)


def main() -> None:
    """Validate an internal result and write its stable workbench export."""

    parser = argparse.ArgumentParser(description="Build a versioned PT export from result.json")
    parser.add_argument("result", type=Path, help="Internal ProcessTracingResult JSON")
    parser.add_argument("--output", type=Path, required=True, help="Output export JSON")
    parser.add_argument(
        "--schema-version",
        choices=("v1", "v2"),
        default="v2",
        help="Export contract version. Default: v2 with inference-exposure provenance.",
    )
    parser.add_argument("--report", type=Path, default=None, help="Optional report.html to bind")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace an existing output artifact instead of failing.",
    )
    args = parser.parse_args()

    result = ProcessTracingResult.model_validate_json(args.result.read_text(encoding="utf-8"))
    command = shlex.join([sys.executable, "-m", "pt.export", *sys.argv[1:]])
    if args.schema_version == "v1":
        export_v1 = build_export_v1(
            result,
            result_path=args.result,
            report_path=args.report,
            export_command=command,
        )
        write_export_v1(export_v1, args.output, overwrite=args.force)
    else:
        export_v2 = build_export_v2(
            result,
            result_path=args.result,
            report_path=args.report,
            export_command=command,
        )
        write_export_v2(export_v2, args.output, overwrite=args.force)
    print(f"Export: {args.output}")
    print(f"SHA-256: {_sha256_file(args.output)}")


if __name__ == "__main__":
    main()
