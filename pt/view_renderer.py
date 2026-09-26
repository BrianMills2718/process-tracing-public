"""Project raw stage artifacts into view-layer payloads for the workbench UI.

Each `build_*_payload` function reads the persisted JSON artifacts from a run
directory and returns the corresponding ViewPayload. Called by the GET
/api/runs/{run_id}/stages/{stage_id}/artifact endpoint.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Optional

from pydantic import TypeAdapter

from pt.bayesian import replay_bayesian_policy_analysis
from pt.comparative_conclusion import (
    MVP_NUMERICAL_HEADLINE_ELIGIBLE,
    MVP_NUMERICAL_HEADLINE_REASON,
)
from pt.inference_readout import (
    inference_readout_for_design,
    inference_readout_for_status,
)

from pt.schemas import (
    BayesianResult,
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisSpace,
    InferenceDesign,
    InferenceReadoutPolicy,
    InferenceStatus,
    ProcessTracingResult,
    RefinementResult,
    TestingResult,
)
from pt.schemas_view import (
    ClusterOverlay,
    DeltaViewPayload,
    DiscriminatorAttemptSummary,
    DiscriminatorAuditViewPayload,
    DiscriminatorJudgmentRow,
    EvidenceAnchorRow,
    EvidenceViewPayload,
    MatrixRow,
    MatrixViewPayload,
    PosteriorShift,
    LikelihoodPolicySummary,
    PolicySensitivityScenarioSummary,
    PolicySensitivitySummary,
    ProvenanceRow,
    ProvenanceViewPayload,
    SupportBar,
    SupportViewPayload,
    ViewPayload,
)


_INFERENCE_STATUS_ADAPTER: TypeAdapter[InferenceStatus] = TypeAdapter(
    InferenceStatus
)


def _read_inference_readout(run_dir: Path) -> InferenceReadoutPolicy:
    """Read the persisted result/run design and derive its public readout."""

    result_path = run_dir / "result.json"
    if result_path.is_file():
        result_payload = json.loads(result_path.read_bytes())
        status = _INFERENCE_STATUS_ADAPTER.validate_python(
            result_payload.get("inference_status", "legacy_unclassified")
        )
        return inference_readout_for_status(status)
    run_path = run_dir / "run.json"
    if run_path.is_file():
        run_payload = json.loads(run_path.read_bytes())
        design_payload = run_payload.get("inference_design")
        if design_payload is not None:
            return inference_readout_for_design(
                InferenceDesign.model_validate(design_payload)
            )
    return inference_readout_for_status("legacy_unclassified")


def build_view_payload(run_dir: Path, stage_id: str) -> Optional[ViewPayload]:
    """Route stage_id to the appropriate view builder. Returns None for unmapped stages."""
    if stage_id == "extract":
        return build_evidence_payload(run_dir)
    if stage_id == "test":
        return build_matrix_payload(run_dir)
    if stage_id == "discriminator_audit":
        return build_discriminator_audit_payload(run_dir)
    if stage_id == "update":
        return build_support_payload(run_dir)
    if stage_id == "synthesize":
        return build_provenance_payload(run_dir)
    if stage_id == "refine":
        return build_delta_payload(run_dir)
    return None


def build_evidence_payload(run_dir: Path) -> EvidenceViewPayload:
    """Project exact evidence anchors without exposing server-local paths."""

    extraction = ExtractionResult.model_validate(
        json.loads((run_dir / "extraction.json").read_bytes())
    )
    receipt_path = run_dir / "corpus_receipt.json"
    source_filenames: dict[str, str] = {}
    if receipt_path.is_file():
        receipt = json.loads(receipt_path.read_bytes())
        source_filenames = {
            item["source_id"]: item["filename"]
            for item in receipt.get("documents", [])
            if item.get("source_id") and item.get("filename")
        }
    rows = [
        EvidenceAnchorRow(
            evidence_id=item.id,
            description=item.description,
            source_quote=item.source_quote or item.source_text,
            source_context=item.source_text,
            source_filename=source_filenames.get(item.source_id or ""),
            source_id=item.source_id,
            source_span_id=item.source_span_id,
            source_locator=_source_locator(item.source_text, item.source_span_id),
            source_group=item.source_group,
            source_genre=item.source_genre,
        )
        for item in extraction.evidence
    ]
    return EvidenceViewPayload(
        summary=extraction.summary,
        rows=rows,
        evidence_count=len(rows),
        source_count=len(
            {item.source_id for item in extraction.evidence if item.source_id}
        ),
        event_count=len(extraction.events),
        mechanism_count=len(extraction.mechanisms),
    )


def _source_locator(source_context: str, source_span_id: str | None) -> str:
    """Render a human locator without claiming unavailable pagination."""

    page_markers = re.findall(r"\[\[PAGE\s+(\d+)\]\]", source_context)
    if page_markers:
        pages = sorted({int(page) for page in page_markers})
        if len(pages) == 1:
            return f"page {pages[0]}"
        return f"pages {pages[0]}–{pages[-1]}"
    if source_span_id:
        return f"stable contextual span {source_span_id}"
    return "document-level context; no page or section supplied"


def build_discriminator_audit_payload(
    run_dir: Path,
) -> DiscriminatorAuditViewPayload:
    """Project exact-quote judgments and bounded repair history for visual review."""

    resolution = DiscriminatorAuditResolution.model_validate(
        json.loads(
            (run_dir / "discriminator_audit_resolution.json").read_bytes()
        )
    )
    audit = resolution.final_audit
    candidates = {candidate.candidate_id: candidate for candidate in audit.candidates}
    rows = []
    for judgment in audit.judgments:
        candidate = candidates[judgment.candidate_id]
        rows.append(
            DiscriminatorJudgmentRow(
                candidate_id=candidate.candidate_id,
                evidence_id=candidate.evidence_id,
                source_quote=candidate.evidence_source_text,
                source_id=candidate.source_id,
                source_span_id=candidate.source_span_id,
                h1_id=candidate.h1_id,
                h2_id=candidate.h2_id,
                favored_hypothesis_id=candidate.favored_hypothesis_id,
                raw_likelihood_ratio=candidate.raw_likelihood_ratio,
                contrast_labels=[
                    (
                        f"{contrast.h1_prediction_id} vs "
                        f"{contrast.h2_prediction_id} ({contrast.contrast_dimension})"
                    )
                    for contrast in candidate.accepted_prediction_contrasts
                ],
                disposition=judgment.disposition,
                failure_class=(
                    judgment.failure_class
                    if judgment.disposition == "rejected"
                    else None
                ),
                reasoning=judgment.reasoning,
                repair_instruction=(
                    judgment.repair_instruction
                    if judgment.disposition == "rejected"
                    else None
                ),
            )
        )
    attempts = [
        DiscriminatorAttemptSummary(
            attempt=attempt.attempt,
            action=attempt.action,
            testing_sha256=attempt.testing_sha256,
            reviewer_model=attempt.audit.reviewer_model,
            candidate_count=len(attempt.audit.candidates),
            accepted_count=attempt.audit.accepted_count,
            rejected_count=attempt.audit.rejected_count,
            summary=attempt.audit.summary,
        )
        for attempt in resolution.attempts
    ]
    return DiscriminatorAuditViewPayload(
        status=resolution.status,
        rows=rows,
        attempts=attempts,
        accepted_count=audit.accepted_count,
        rejected_count=audit.rejected_count,
        testing_sha256=audit.testing_sha256,
    )


def build_matrix_payload(run_dir: Path) -> MatrixViewPayload:
    """Project TestingResult + HypothesisSpace + ExtractionResult → MatrixViewPayload."""
    testing = TestingResult.model_validate(
        json.loads((run_dir / "testing.json").read_bytes())
    )
    hs = HypothesisSpace.model_validate(
        json.loads((run_dir / "hypothesis_space.json").read_bytes())
    )
    extraction = ExtractionResult.model_validate(
        json.loads((run_dir / "extraction.json").read_bytes())
    )

    hyp_ids = [h.id for h in hs.hypotheses]
    evidence_lookup = {e.id: e for e in extraction.evidence}

    # Build cluster membership map: evidence_id → cluster_N label
    cluster_for: dict[str, str] = {}
    for i, cluster in enumerate(testing.dependence_clusters):
        cid = f"cluster_{i}"
        for eid in cluster.evidence_ids:
            cluster_for[eid] = cid

    rows: list[MatrixRow] = []
    for el in testing.evidence_likelihoods:
        lr_vec = {
            hl.hypothesis_id: hl.relative_likelihood
            for hl in el.hypothesis_likelihoods
        }
        below = el.relevance <= 0.0
        max_log_lr = max(
            (abs(math.log(max(v, 1e-9))) for v in lr_vec.values()), default=0.0
        )
        if max_log_lr > math.log(9):
            diag = "doubly_decisive"
        elif max_log_lr > math.log(3):
            diag = "smoking_gun"
        elif max_log_lr > math.log(1.5):
            diag = "hoop"
        else:
            diag = "straw_in_the_wind"

        ev = evidence_lookup.get(el.evidence_id)
        rows.append(
            MatrixRow(
                evidence_id=el.evidence_id,
                lr_vector=lr_vec,
                relevance=el.relevance,
                below_threshold=below,
                diagnostic_type=diag,
                justification_snippet=el.justification[:140],
                cluster_id=cluster_for.get(el.evidence_id),
                source_quote_snippet=(
                    (ev.source_quote or ev.source_text)[:120] if ev else None
                ),
            )
        )

    # Sort most-discriminating first (largest max |log LR| across the vector)
    rows.sort(
        key=lambda r: max(
            (abs(math.log(max(v, 1e-9))) for v in r.lr_vector.values()), default=0.0
        ),
        reverse=True,
    )

    cluster_overlays = [
        ClusterOverlay(
            cluster_id=f"cluster_{i}",
            evidence_ids=c.evidence_ids,
            strength=c.dependence_strength,
            reason_snippet=c.reason[:120],
        )
        for i, c in enumerate(testing.dependence_clusters)
    ]

    below_count = sum(1 for r in rows if r.below_threshold)
    return MatrixViewPayload(
        hypotheses=hyp_ids,
        rows=rows,
        cluster_overlays=cluster_overlays,
        below_threshold_count=below_count,
        total_count=len(rows),
    )


def build_support_payload(run_dir: Path) -> SupportViewPayload:
    """Project BayesianResult + HypothesisSpace → SupportViewPayload."""
    readout = _read_inference_readout(run_dir)
    bayesian = BayesianResult.model_validate(
        json.loads((run_dir / "bayesian.json").read_bytes())
    )
    result_path = run_dir / "result.json"
    if result_path.is_file() and readout.normalized_comparative_support_available:
        result = ProcessTracingResult.model_validate_json(
            result_path.read_text(encoding="utf-8")
        )
        bayesian = replay_bayesian_policy_analysis(result)
    hs = HypothesisSpace.model_validate(
        json.loads((run_dir / "hypothesis_space.json").read_bytes())
    )

    label_for = {h.id: h.description[:60] for h in hs.hypotheses}
    sens_for = {s.hypothesis_id: s for s in bayesian.sensitivity}

    bars: list[SupportBar] = []
    if readout.normalized_comparative_support_available:
        for hp in sorted(
            bayesian.posteriors,
            key=lambda p: p.final_posterior,
            reverse=True,
        ):
            s = sens_for.get(hp.hypothesis_id)
            bars.append(
                SupportBar(
                    hypothesis_id=hp.hypothesis_id,
                    label=label_for.get(hp.hypothesis_id, hp.hypothesis_id),
                    posterior=hp.final_posterior,
                    posterior_low=s.posterior_low if s else hp.final_posterior,
                    posterior_high=s.posterior_high if s else hp.final_posterior,
                    robustness=hp.robustness,
                    rank_stable=s.rank_stable if s else True,
                    top_driver_ids=hp.top_drivers,
                )
            )

    fragile_warning = any(b.posterior > 0.5 and b.robustness == "fragile" for b in bars)
    rank_instability_warning = any(not b.rank_stable for b in bars)
    ps = bayesian.prior_sensitivity
    policy = bayesian.likelihood_policy
    policy_sensitivity = bayesian.policy_sensitivity
    return SupportViewPayload(
        readout=readout,
        public_headline_eligible=MVP_NUMERICAL_HEADLINE_ELIGIBLE,
        public_headline_reason=MVP_NUMERICAL_HEADLINE_REASON,
        bars=bars,
        prior_sensitivity_stable=ps.stable_under_prior_perturbation if ps else True,
        perturbation_factor=ps.perturbation_factor if ps else 2.0,
        fragile_warning=fragile_warning,
        rank_instability_warning=rank_instability_warning,
        likelihood_policy=(
            LikelihoodPolicySummary(
                policy_id=policy.policy_id,
                label=policy.label,
                relevance_treatment=policy.relevance_treatment,
                relevance_floor=policy.relevance_floor,
                rationale=policy.rationale,
            )
            if policy is not None
            else None
        ),
        policy_sensitivity=(
            PolicySensitivitySummary(
                scenarios=[
                    PolicySensitivityScenarioSummary(
                        policy_id=scenario.policy_id,
                        label=scenario.label,
                        ranking=scenario.ranking,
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
            if policy_sensitivity is not None
            else None
        ),
    )


def build_provenance_payload(run_dir: Path) -> ProvenanceViewPayload:
    """Project TestingResult + ExtractionResult (+ optional source_coverage) → ProvenanceViewPayload."""
    testing = TestingResult.model_validate(
        json.loads((run_dir / "testing.json").read_bytes())
    )
    extraction = ExtractionResult.model_validate(
        json.loads((run_dir / "extraction.json").read_bytes())
    )

    # Optional: map evidence_id → packet source marker from result.json source_coverage
    marker_for: dict[str, str] = {}
    result_path = run_dir / "result.json"
    if result_path.exists():
        sc = json.loads(result_path.read_bytes()).get("source_coverage") or {}
        for item in sc.get("items", []):
            markers = item.get("text_markers") or [item.get("source_id", "")]
            label = markers[0] if markers else None
            if label:
                for eid in item.get("evidence_ids", []):
                    marker_for[eid] = label

    evidence_lookup = {e.id: e for e in extraction.evidence}

    rows: list[ProvenanceRow] = []
    for el in testing.evidence_likelihoods:
        lr_vals = {hl.hypothesis_id: hl.relative_likelihood for hl in el.hypothesis_likelihoods}
        if lr_vals:
            favored = max(lr_vals, key=lambda k: lr_vals[k])
            peak_lr = lr_vals[favored]
        else:
            favored = ""
            peak_lr = 1.0
        ev = evidence_lookup.get(el.evidence_id)
        rows.append(
            ProvenanceRow(
                evidence_id=el.evidence_id,
                source_quote_snippet=(
                    (ev.source_quote or ev.source_text)[:120]
                    if ev
                    else el.evidence_id
                ),
                source_marker=marker_for.get(el.evidence_id),
                favored_hypothesis_id=favored,
                peak_lr=peak_lr,
            )
        )

    rows.sort(
        key=lambda r: abs(math.log(max(r.peak_lr, 1e-9))),
        reverse=True,
    )
    return ProvenanceViewPayload(
        rows=rows,
        items_with_marker=sum(1 for r in rows if r.source_marker is not None),
        items_total=len(rows),
    )


def build_delta_payload(run_dir: Path) -> DeltaViewPayload:
    """Project RefinementResult + optional pre_refine/bayesian.json → DeltaViewPayload."""
    refinement = RefinementResult.model_validate(
        json.loads((run_dir / "refinement.json").read_bytes())
    )

    pre_refine_dir = run_dir / "pre_refine"
    pre_refine_available = (pre_refine_dir / "bayesian.json").exists()
    posterior_shifts: list[PosteriorShift] = []

    if pre_refine_available:
        pre_bay = BayesianResult.model_validate(
            json.loads((pre_refine_dir / "bayesian.json").read_bytes())
        )
        post_bay = BayesianResult.model_validate(
            json.loads((run_dir / "bayesian.json").read_bytes())
        )
        pre_map = {p.hypothesis_id: p.final_posterior for p in pre_bay.posteriors}
        post_map = {p.hypothesis_id: p.final_posterior for p in post_bay.posteriors}
        for hid, before in pre_map.items():
            after = post_map.get(hid, before)
            posterior_shifts.append(
                PosteriorShift(hypothesis_id=hid, before=before, after=after, delta=after - before)
            )
        posterior_shifts.sort(key=lambda s: abs(s.delta), reverse=True)

    hyp_refined_ids = {r.hypothesis_id for r in refinement.hypothesis_refinements}
    return DeltaViewPayload(
        new_evidence_count=len(refinement.new_evidence),
        reinterpreted_count=len(refinement.reinterpreted_evidence),
        spurious_count=len(refinement.spurious_extractions),
        hypothesis_refined_count=len(hyp_refined_ids),
        posterior_shifts=posterior_shifts,
        pre_refine_available=pre_refine_available,
    )
