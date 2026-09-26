"""Pipeline integration test — mocks LLM, verifies orchestration and Bayesian math.

mock-ok: This test verifies pipeline orchestration logic and Bayesian math
with deterministic data. Real LLM calls would be non-deterministic and expensive.
"""

from __future__ import annotations

import hashlib
from unittest.mock import patch

import pytest

from pt.bayesian import run_bayesian_update
from pt.pass_discriminator_audit import (
    build_discriminator_candidates,
    testing_sha256 as _testing_sha256,
)
from pt.pass_absence_audit import (
    source_silence_audit_context_sha256,
    source_silence_candidate_sha256,
    source_silence_extraction_sha256,
    source_silence_source_scope_sha256,
    source_silence_testing_sha256,
)
from pt.pass_mechanism_audit import mechanism_trace_sha256
from pt.pass_diagnostic import compute_diagnostic_matrix
from pt.pass_synthesize import (
    _bounded_synthesis_messages,
    _compact_bayesian_context,
    _expected_rank_stability,
    _render_synthesis_messages,
)
from pt.pass_test import _apply_evidence_exclusions
from pt.llm import DEEPSEEK_V4_FLASH_MODEL
from pt.pipeline import _source_text_sha256, run_pipeline
from pt.report import (
    _build_vis_data,
    _diagnostic_strength_summary,
    _dom_id,
    _layout_temporal_position,
    _normalized_temporal_text,
    _reviewed_mechanism_vis_data,
    _temporal_bounds,
    _temporal_position,
    generate_report,
)
from pt.source_coverage import build_source_coverage
from pt.schemas import (
    AbsenceEvaluation,
    AbsenceResult,
    SilenceHypothesisLikelihood,
    SourceSilenceAuditJudgment,
    SourceSilenceAuditResolution,
    SourceSilenceLikelihood,
    SourceSilenceOpportunity,
    Actor,
    CausalEdge,
    CentralClaimEntailmentReview,
    CentralClaimReviewManifest,
    CentralClaimReviewTargetManifest,
    CriticFinding,
    CriticResult,
    AcceptedDiscriminatorJudgment,
    DiscriminatorAudit,
    DiscriminatorAuditAttempt,
    DiscriminatorAuditResolution,
    Evidence,
    EvidenceCluster,
    EvidenceLikelihood,
    EvidencePredictionLink,
    Event,
    ExtractionResult,
    Hypothesis,
    HypothesisLikelihood,
    HypothesisSpace,
    HypothesisVerdict,
    Mechanism,
    MechanismEdgeAssessment,
    MechanismEdgeJudgment,
    MechanismStage,
    MechanismStageJudgment,
    MechanismCritique,
    MechanismAuditAttempt,
    MechanismAuditResolution,
    MechanismTraceResult,
    InferenceDesign,
    Prediction,
    PredictionClassification,
    PartitionAttempt,
    PartitionResolution,
    PriorSpecification,
    ProcessTracingResult,
    RefinementResult,
    ReinterpretedEvidence,
    SpuriousExtraction,
    SynthesisResult,
    SourceSpan,
    TestingResult,
    TextHypothesis,
    TraceDependenceGroup,
    TraceDependenceModel,
)
from pt.source_design import build_source_design_state
from pt.source_packet import SourceCandidate, SourceGap, SourceGapDisposition, SourcePacket
from pt.temporal import focal_year, temporal_bucket


# ── Deterministic fixtures ─────────────────────────────────────────


def _make_extraction() -> ExtractionResult:
    return ExtractionResult(
        summary="Test text about a political crisis caused by fiscal collapse and elite maneuvering.",
        actors=[
            Actor(id="actor_king", name="The King", description="Head of state"),
            Actor(id="actor_assembly", name="Assembly", description="Legislative body"),
        ],
        events=[
            Event(id="evt_crisis", description="Fiscal crisis erupts", date="1789"),
            Event(id="evt_coup", description="Military coup occurs", date="1799"),
        ],
        mechanisms=[
            Mechanism(id="mech_fiscal", description="Fiscal collapse undermines state legitimacy"),
        ],
        evidence=[
            Evidence(
                id="evi_debt",
                description="National debt doubled in a decade",
                source_text="The national debt had doubled between 1780 and 1789.",
                evidence_type="empirical",
                approximate_date="1789",
            ),
            Evidence(
                id="evi_tax_revolt",
                description="Tax revolt in provinces",
                source_text="Provinces refused to collect new taxes.",
                evidence_type="empirical",
                approximate_date="1789",
            ),
            Evidence(
                id="evi_elite_plot",
                description="Elite conspirators met secretly",
                source_text="Key leaders met in secret to plan the overthrow.",
                evidence_type="empirical",
                approximate_date="1799",
            ),
            Evidence(
                id="evi_historian_claim",
                description="Historian argues fiscal collapse was the primary driver",
                source_text="The historian argues that fiscal collapse was the key factor.",
                evidence_type="interpretive",
            ),
        ],
        hypotheses_in_text=[
            TextHypothesis(
                id="th1",
                description="Fiscal crisis caused the revolution",
                source_text="The fiscal crisis was the primary cause.",
            ),
        ],
        causal_edges=[
            CausalEdge(
                source_id="evt_crisis",
                target_id="evt_coup",
                relationship="led to",
                support_evidence_ids=["evi_debt"],
            ),
        ],
    )


def _with_source_span_catalog(extraction: ExtractionResult) -> ExtractionResult:
    """Upgrade a legacy fixture to the fresh-run anchoring contract."""

    upgraded = extraction.model_copy(deep=True)
    spans: list[SourceSpan] = []
    for index, item in enumerate(
        [*upgraded.evidence, *upgraded.hypotheses_in_text],
        start=1,
    ):
        span_id = f"span_fixture_{index:03d}"
        item.source_span_id = span_id
        item.source_quote = item.source_text
        spans.append(
            SourceSpan(
                id=span_id,
                source_text=item.source_text,
                source_text_sha256=hashlib.sha256(
                    item.source_text.encode("utf-8")
                ).hexdigest(),
                attribution="unpacketized",
            )
        )
    upgraded.source_spans = spans
    return ExtractionResult.model_validate(upgraded.model_dump())


def _make_hypothesis_space() -> HypothesisSpace:
    return HypothesisSpace(
        research_question="Why did the political crisis resolve via military coup rather than reform?",
        hypotheses=[
            Hypothesis(
                id="h1",
                description="Fiscal collapse made the state ungovernable",
                source="text",
                generation_evidence_ids=["evi_historian_claim"],
                generation_rationale="The corpus directly formulates a fiscal-collapse explanation.",
                theoretical_basis="Fiscal-military state theory",
                causal_mechanism="Debt → inability to fund military/bureaucracy → state collapse → power vacuum",
                observable_predictions=[
                    Prediction(id="pred_h1_01", description="We should see evidence of debt crisis"),
                    Prediction(id="pred_h1_02", description="We should see state inability to function"),
                ],
            ),
            Hypothesis(
                id="h2",
                description="Elite conspiracy orchestrated the coup",
                source="generated",
                generation_rationale="Elite theory supplies a distinguishable rival causal process.",
                theoretical_basis="Elite theory of revolution",
                causal_mechanism="Small group of elites planned and executed power seizure",
                observable_predictions=[
                    Prediction(id="pred_h2_01", description="Evidence of secret meetings"),
                    Prediction(id="pred_h2_02", description="Named conspirators with specific plan"),
                ],
            ),
        ],
    )


def _ev_like(evidence_id: str, h1: float, h2: float, relevance: float, dtype: str = "straw_in_the_wind") -> EvidenceLikelihood:
    """One evidence item's likelihood vector across {h1, h2}."""
    prediction_links = []
    if max(h1, h2) / min(h1, h2) >= 2.0 and relevance >= 0.4:
        favored = "h1" if h1 > h2 else "h2"
        prediction_links = [
            EvidencePredictionLink(
                hypothesis_id=favored,
                prediction_id=f"pred_{favored}_01",
                assessment="observed",
                directness="direct",
                reasoning="The deterministic fixture directly bears on this prediction.",
            )
        ]
    return EvidenceLikelihood(
        evidence_id=evidence_id,
        hypothesis_likelihoods=[
            HypothesisLikelihood(hypothesis_id="h1", relative_likelihood=h1, diagnostic_type=dtype),
            HypothesisLikelihood(hypothesis_id="h2", relative_likelihood=h2, diagnostic_type=dtype),
        ],
        relevance=relevance,
        justification="deterministic test vector",
        prediction_links=prediction_links,
    )


def _make_testing() -> TestingResult:
    """Deterministic likelihood vectors. Relative likelihood = P(E|H) per hypothesis;
    derived per-hypothesis LR is the value over the vector's geometric mean."""
    return TestingResult(
        evidence_likelihoods=[
            # evi_debt: favors h1 (fiscal)
            _ev_like("evi_debt", h1=0.9, h2=0.3, relevance=0.9, dtype="smoking_gun"),
            # evi_tax_revolt: favors h1
            _ev_like("evi_tax_revolt", h1=0.8, h2=0.4, relevance=0.85, dtype="straw_in_the_wind"),
            # evi_elite_plot: favors h2 (conspiracy)
            _ev_like("evi_elite_plot", h1=0.3, h2=0.9, relevance=0.9, dtype="smoking_gun"),
            # evi_historian_claim: interpretive, low relevance, uninformative
            _ev_like("evi_historian_claim", h1=0.5, h2=0.5, relevance=0.3, dtype="straw_in_the_wind"),
        ],
        prediction_classifications=[
            PredictionClassification(
                prediction_id=prediction.id,
                hypothesis_id=hypothesis.id,
                diagnostic_type="straw_in_the_wind",
                necessity_reasoning="The fixture treats this prediction as non-necessary.",
                sufficiency_reasoning="The fixture treats this prediction as non-sufficient.",
            )
            for hypothesis in _make_hypothesis_space().hypotheses
            for prediction in hypothesis.observable_predictions
        ],
    )


def _make_absence() -> AbsenceResult:
    return AbsenceResult(
        evaluations=[
            AbsenceEvaluation(
                hypothesis_id="h2",
                prediction_id="pred_h2_02",
                missing_evidence="No specific names of conspirators or details of their plan",
                reasoning="A conspiracy hypothesis requires named agents with specific actions",
                severity="notable",
                would_be_extractable=True,
            ),
        ],
    )


def _make_mechanism_trace() -> MechanismTraceResult:
    return MechanismTraceResult(
        stages=[
            MechanismStage(
                stage_id="stage_crisis",
                sequence_index=1,
                label="Fiscal crisis",
                description="The fiscal crisis is observed in the fixture.",
                approximate_date="1789",
                stage_type="precondition",
                status="observed",
                evidence_ids=["evi_debt", "evi_tax_revolt"],
                prediction_ids=["pred_h1_01"],
                hypothesis_ids=["h1", "h2"],
            ),
            MechanismStage(
                stage_id="stage_plot",
                sequence_index=2,
                label="Elite plotting",
                description="An elite plot is reported in the fixture.",
                approximate_date="1799",
                stage_type="initiation",
                status="observed",
                evidence_ids=["evi_elite_plot"],
                prediction_ids=["pred_h2_01"],
                hypothesis_ids=["h1", "h2"],
            ),
            MechanismStage(
                stage_id="stage_coup",
                sequence_index=3,
                label="Coup outcome",
                description=(
                    "The reported plot is observed while its outcome pathway "
                    "remains unresolved."
                ),
                approximate_date="1799",
                stage_type="outcome",
                status="unresolved",
                evidence_ids=["evi_elite_plot"],
                prediction_ids=["pred_h1_02", "pred_h2_02"],
                hypothesis_ids=["h1", "h2"],
            ),
        ],
        edges=[
            MechanismEdgeAssessment(
                edge_id="edge_crisis_plot",
                source_stage_id="stage_crisis",
                target_stage_id="stage_plot",
                relationship="Crisis preceded the reported plot.",
                status="observed_sequence",
                evidence_ids=["evi_debt", "evi_elite_plot"],
                hypothesis_ids=["h1", "h2"],
                reasoning="The fixture establishes sequence but not unique causation.",
            ),
            MechanismEdgeAssessment(
                edge_id="edge_plot_coup",
                source_stage_id="stage_plot",
                target_stage_id="stage_coup",
                relationship="The plot may have produced the coup outcome.",
                status="unresolved_link",
                evidence_ids=["evi_elite_plot"],
                hypothesis_ids=["h1", "h2"],
                reasoning="The fixture lacks the action trace connecting plot to outcome.",
                missing_test="Obtain named operational records connecting the plot to the coup.",
            ),
        ],
        established_summary="The fixture observes fiscal crisis before elite plotting.",
        unresolved_summary="The transition from elite plotting to the coup remains unresolved.",
    )


def _make_mechanism_audit_resolution(
    trace: MechanismTraceResult | None = None,
) -> MechanismAuditResolution:
    trace = trace or _make_mechanism_trace()
    critique = MechanismCritique(
        mechanism_trace_sha256=mechanism_trace_sha256(trace),
        stage_judgments=[
            MechanismStageJudgment(
                stage_id=stage.stage_id,
                disposition="accepted",
                reasoning="The fixture stage is bounded to evidence or a frozen test.",
                recommendation="Retain the stage as proposed.",
            )
            for stage in trace.stages
        ],
        edge_judgments=[
            MechanismEdgeJudgment(
                edge_id=edge.edge_id,
                disposition="accepted",
                recommended_status=edge.status,
                evidence_assessment=(
                    "temporal_order_only"
                    if edge.status == "observed_sequence"
                    else "absent"
                    if edge.status == "unresolved_link"
                    else "direct_transition"
                ),
                reasoning="The fixture edge status does not exceed its evidence.",
                missing_test=edge.missing_test,
            )
            for edge in trace.edges
        ],
        recommended_established_summary=trace.established_summary,
        recommended_unresolved_summary=trace.unresolved_summary,
        overall_assessment="The fixture mechanism is adequate given the supplied corpus.",
    )
    return MechanismAuditResolution(
        status="accepted",
        attempts=[
            MechanismAuditAttempt(
                attempt=1,
                action="initial_audit",
                reviewer_model="fixture-auditor",
                candidate_mechanism_trace=trace.model_copy(deep=True),
                candidate_mechanism_trace_sha256=critique.mechanism_trace_sha256,
                critique=critique,
            )
        ],
        corrections=[],
        final_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        final_critique=critique,
    )


def _make_synthesis() -> SynthesisResult:
    return SynthesisResult(
        verdicts=[
            HypothesisVerdict(
                hypothesis_id="h1",
                status="supported",
                key_evidence_for=["evi_debt", "evi_tax_revolt"],
                key_evidence_against=["evi_elite_plot"],
                reasoning="Fiscal evidence is strong and direct.",
                steelman="The fiscal crisis was catastrophic and undeniable.",
                posterior_robustness="moderate",
            ),
            HypothesisVerdict(
                hypothesis_id="h2",
                status="weakened",
                key_evidence_for=["evi_elite_plot"],
                key_evidence_against=["evi_debt"],
                reasoning="Only one piece of strong evidence.",
                steelman="The elite plot evidence is a smoking gun.",
                posterior_robustness="fragile",
            ),
        ],
        comparative_analysis="H1 has broader evidentiary support while H2 relies on a single item.",
        analytical_narrative="The fiscal hypothesis emerges stronger from the analysis.",
        limitations=["Small evidence base", "Only one text analyzed"],
        suggested_further_tests=["Archival records of conspirators' correspondence"],
    )


def _make_process_result(source_text_sha256: str | None = None) -> ProcessTracingResult:
    mechanism_trace = _make_mechanism_trace()
    return ProcessTracingResult(
        source_text_sha256=source_text_sha256,
        extraction=_make_extraction(),
        hypothesis_space=_make_hypothesis_space(),
        testing=_make_testing(),
        mechanism_trace=mechanism_trace,
        mechanism_audit_resolution=_make_mechanism_audit_resolution(
            mechanism_trace
        ),
        absence=_make_absence(),
        bayesian=run_bayesian_update(_make_testing(), ["h1", "h2"]),
        synthesis=_make_synthesis(),
        inference_status="confirmatory_eligible_theory_first",
    )


def _synthesis_transport_inputs():
    result = _make_process_result()
    partition = _make_adequate_partition()
    matrix = compute_diagnostic_matrix(
        result.testing,
        result.hypothesis_space,
        partition,
    )
    eligibility = {
        hypothesis.id: {"eligible": True, "blockers": []}
        for hypothesis in result.hypothesis_space.hypotheses
    }
    return result, matrix, eligibility


def test_synthesis_transport_preserves_historical_prompt_when_safe():
    result, matrix, eligibility = _synthesis_transport_inputs()
    expected = _render_synthesis_messages(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        result.bayesian,
        result.absence,
        matrix,
        result.mechanism_trace,
        expected_rank_stability=_expected_rank_stability(result.bayesian),
        supported_support_eligibility=eligibility,
        strong_support_eligibility=eligibility,
        source_scope_context=None,
        terminal_repair_context=None,
    )

    observed, compacted = _bounded_synthesis_messages(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        result.bayesian,
        result.absence,
        matrix,
        result.mechanism_trace,
        expected_rank_stability=_expected_rank_stability(result.bayesian),
        supported_support_eligibility=eligibility,
        strong_support_eligibility=eligibility,
        source_scope_context=None,
        terminal_repair_context=None,
    )

    assert compacted is False
    assert observed == expected


def test_synthesis_transport_bounds_repeated_quote_and_justification_prose():
    result, matrix, eligibility = _synthesis_transport_inputs()
    for index, item in enumerate(result.extraction.evidence, start=1):
        item.source_span_id = f"span_{index}"
        item.source_quote = f"UNIQUE_SYNTHESIS_QUOTE_{index}_" + ("Q" * 5_000)
    for item in result.testing.evidence_likelihoods:
        item.justification = "UNIQUE_SYNTHESIS_JUSTIFICATION_" + ("J" * 5_000)
    compact = _render_synthesis_messages(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        result.bayesian,
        result.absence,
        matrix,
        result.mechanism_trace,
        expected_rank_stability=_expected_rank_stability(result.bayesian),
        supported_support_eligibility=eligibility,
        strong_support_eligibility=eligibility,
        source_scope_context=None,
        terminal_repair_context=None,
        bounded_transport=True,
    )

    observed, compacted = _bounded_synthesis_messages(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        result.bayesian,
        result.absence,
        matrix,
        result.mechanism_trace,
        expected_rank_stability=_expected_rank_stability(result.bayesian),
        supported_support_eligibility=eligibility,
        strong_support_eligibility=eligibility,
        source_scope_context=None,
        terminal_repair_context=None,
        max_chars=len(compact[0]["content"]),
    )

    assert compacted is True
    prompt = observed[0]["content"]
    assert all(item.id in prompt for item in result.extraction.evidence)
    assert all(item.source_span_id in prompt for item in result.extraction.evidence)
    assert "UNIQUE_SYNTHESIS_QUOTE_" not in prompt
    assert "UNIQUE_SYNTHESIS_JUSTIFICATION_" not in prompt
    assert "Complete typed testing inventory" in prompt
    assert "Complete deterministic discriminator inventory" in prompt
    assert "Conclusion-complete Bayesian summary" in prompt


def test_compact_synthesis_bayesian_context_retains_decision_outputs():
    result, _, _ = _synthesis_transport_inputs()

    compact = _compact_bayesian_context(result.bayesian)

    assert compact["ranking"] == result.bayesian.ranking
    assert compact["sensitivity"] == [
        item.model_dump(mode="json") for item in result.bayesian.sensitivity
    ]
    assert compact["dependence_summary"] == [
        item.model_dump(mode="json") for item in result.bayesian.dependence_summary
    ]
    assert [item["final_posterior"] for item in compact["posteriors"]] == [
        item.final_posterior for item in result.bayesian.posteriors
    ]
    assert all("updates" not in item for item in compact["posteriors"])
    assert "likelihood_lineage" not in compact


def test_synthesis_transport_fails_locally_if_compact_is_still_oversized():
    result, matrix, eligibility = _synthesis_transport_inputs()

    with pytest.raises(ValueError, match="hierarchical synthesis batching is required"):
        _bounded_synthesis_messages(
            result.extraction,
            result.hypothesis_space,
            result.testing,
            result.bayesian,
            result.absence,
            matrix,
            result.mechanism_trace,
            expected_rank_stability=_expected_rank_stability(result.bayesian),
            supported_support_eligibility=eligibility,
            strong_support_eligibility=eligibility,
            source_scope_context=None,
            terminal_repair_context=None,
            max_chars=20,
        )


def _make_source_packet() -> SourcePacket:
    return SourcePacket(
        case_name="18 Brumaire",
        research_question="Why did Brumaire produce the Consulate rather than a restored Directory?",
        focal_window="1799-10 to 1799-11",
        outcome="Creation of the Consulate",
        source_candidates=[
            SourceCandidate(
                source_id="source_a",
                title="Official proclamation",
                text_markers=["Source A"],
                source_group="official public justification",
                source_kind="primary proclamation",
                date_coverage="1799-11",
                locator="https://example.test/proclamation",
                provenance_note="Official post-coup source.",
                reliability_note="Justificatory and public-facing.",
                expected_observability="Public legitimacy claims, not private planning.",
                relevance_to_question="Tests whether order claims were post-hoc legitimation.",
            ),
            SourceCandidate(
                source_id="source_b",
                title="Council proceedings",
                text_markers=["Source B"],
                source_group="legislative record",
                source_kind="primary legislative record",
                date_coverage="1799-11",
                locator="archive://council",
                provenance_note="Proceedings from the contested legislative moment.",
                reliability_note="Institutional record with procedural blind spots.",
                expected_observability="Procedural disruption and formal resistance.",
                relevance_to_question="Tests whether legality collapsed before military coercion.",
            ),
            SourceCandidate(
                source_id="source_c",
                title="Critical historiography",
                text_markers=["Source C"],
                source_group="rival secondary account",
                source_kind="historiography",
                date_coverage="1799",
                locator=None,
                provenance_note="Scholarly rival interpretation.",
                reliability_note="Interpretive synthesis, not direct trace evidence.",
                expected_observability="Alternative mechanism claims and source disputes.",
                relevance_to_question="Preserves rival mechanisms for discrimination.",
            ),
        ],
        known_gaps=[
            SourceGap(
                missing_source_class="Private correspondence among conspirators",
                why_it_matters="Could reveal planning sequence and agency.",
                expected_location="Correspondence collections",
                priority="high",
            )
        ],
        source_gap_dispositions=[
            SourceGapDisposition(
                missing_source_class="Private correspondence among conspirators",
                status="partially_mitigated",
                relevant_source_ids=["source_c"],
                expected_trace="Private planning sequence.",
                claim_implications="Memoir evidence partially mitigates but does not clear the gap.",
                search_actions=["Checked public memoir source."],
                disposition_reason="Adjacent evidence exists; direct correspondence remains missing.",
            )
        ],
        limitations=[],
    )


def _make_audit_stress_result() -> ProcessTracingResult:
    """A deterministic result that should trigger every output-quality caveat."""
    extraction = _make_extraction()
    extraction.summary = (
        "The crisis culminated in a military coup in 1799 after a decade of legitimacy loss."
    )
    evidence: list[Evidence] = []
    vectors: list[EvidenceLikelihood] = []
    for idx in range(12):
        eid = f"evi_background_{idx:02d}"
        evidence.append(
            Evidence(
                id=eid,
                description=f"Background legitimacy erosion item {idx}",
                source_text=f"Background legitimacy erosion was visible in 1789 item {idx}.",
                evidence_type="empirical",
                approximate_date="1789",
            )
        )
        vectors.append(_ev_like(eid, h1=2.0, h2=1.0, relevance=0.9))
    for idx in range(2):
        eid = f"evi_proximate_{idx:02d}"
        evidence.append(
            Evidence(
                id=eid,
                description=f"Proximate coup maneuver item {idx}",
                source_text=f"Proximate coup maneuver occurred in 1799 item {idx}.",
                evidence_type="empirical",
                approximate_date="1799",
            )
        )
        vectors.append(_ev_like(eid, h1=1.4, h2=1.0, relevance=0.8))
    evidence.append(
        Evidence(
            id="evi_generation_claim",
            description="An interpretive source formulates the legitimacy-vacuum explanation",
            source_text="The account attributes the coup to a broad legitimacy vacuum.",
            evidence_type="interpretive",
            approximate_date="1799",
        )
    )
    vectors.append(_ev_like("evi_generation_claim", h1=1.0, h2=1.0, relevance=0.0))
    extraction.evidence = evidence

    hypothesis_space = _make_hypothesis_space()
    hypothesis_space.research_question = "Why did the crisis culminate in the 1799 coup rather than reform?"
    hypothesis_space.hypotheses[0].description = (
        "A legitimacy vacuum across multiple institutions enabled the coup"
    )
    hypothesis_space.hypotheses[0].causal_mechanism = (
        "A power vacuum across institutions made a decisive coup coalition feasible"
    )
    hypothesis_space.hypotheses[0].generation_evidence_ids = ["evi_generation_claim"]

    testing = TestingResult(
        evidence_likelihoods=vectors,
        dependence_clusters=[
            EvidenceCluster(
                evidence_ids=["evi_background_00", "evi_background_01", "evi_background_02"],
                reason="Same background legitimacy-loss sub-narrative",
                lineage_type="same_mechanism",
                dependence_strength=0.8,
            )
        ],
    )
    testing = _apply_evidence_exclusions(testing, hypothesis_space, [])
    bayesian = run_bayesian_update(testing, ["h1", "h2"])
    absence = AbsenceResult(
        evaluations=[
            AbsenceEvaluation(
                hypothesis_id="h2",
                prediction_id="pred_h2_02",
                missing_evidence="No named conspirators with a concrete operational plan",
                reasoning="A direct conspiracy account should name agents and planning details",
                severity="damaging",
                would_be_extractable=True,
            )
        ]
    )
    synthesis = SynthesisResult(
        verdicts=[
            HypothesisVerdict(
                hypothesis_id="h1",
                status="strongly_supported",
                key_evidence_for=["evi_background_00"],
                key_evidence_against=[],
                reasoning="Many weak items favor the broad legitimacy-vacuum account.",
                steelman="The political order had lost legitimacy before the coup.",
                posterior_robustness="fragile",
            ),
            HypothesisVerdict(
                hypothesis_id="h2",
                status="supported",
                key_evidence_for=["evi_proximate_00"],
                key_evidence_against=["evi_background_00"],
                reasoning="Some coup maneuvering evidence exists, but support is low.",
                steelman="A coup requires agency and planning.",
                posterior_robustness="fragile",
            ),
        ],
        comparative_analysis="H1 dominates H2, but the winning frame is broad.",
        analytical_narrative="The result is useful only if caveated as broad, fragile comparative support.",
        limitations=["Single source", "Background-heavy evidence"],
        suggested_further_tests=["Find named conspirator correspondence"],
        rank_stability="stable",
    )
    partition_audit = _make_adequate_partition()
    partition_audit.hypotheses_flagged = ["h1"]
    partition_audit.summary = (
        "The critic flags h1 as broad enough to absorb parts of h2."
    )
    return ProcessTracingResult(
        extraction=extraction,
        hypothesis_space=hypothesis_space,
        prior_specification=PriorSpecification.uniform(["h1", "h2"]),
        partition_audit=partition_audit,
        partition_resolution=PartitionResolution(
            status="accepted",
            attempts=[
                PartitionAttempt(
                    attempt=1,
                    action="fixture_audit",
                    hypothesis_space=hypothesis_space,
                    audit=partition_audit,
                )
            ],
            final_audit=partition_audit,
        ),
        testing=testing,
        absence=absence,
        bayesian=bayesian,
        synthesis=synthesis,
        inference_status="confirmatory_eligible_theory_first",
    )


# ── Mock dispatcher ────────────────────────────────────────────────


def _make_adequate_partition():
    from pt.schemas import PartitionAudit, PredictionContrast, RivalPairAudit
    return PartitionAudit(
        research_question_adequate=True,
        rival_pairs=[
            RivalPairAudit(
                h1_id="h1", h2_id="h2",
                overlap_concern=False, complementary_concern=False, absorptive_concern=False,
                prediction_contrasts=[
                    PredictionContrast(
                        h1_prediction_id="pred_h1_01",
                        h2_prediction_id="pred_h2_01",
                        contrast_dimension="mechanism",
                        reasoning="Debt-crisis traces and covert-planning traces are opposed.",
                    )
                ],
                discriminator_count=3, concern_detail="",
            )
        ],
        hypotheses_flagged=[],
        overall_quality="adequate",
        summary="Hypotheses make opposite predictions; no partition concerns.",
    )


def _mock_accepted_discriminator_audit(
    extraction,
    hypothesis_space,
    partition_audit,
    testing,
    *,
    inference_mode="exploratory_full_corpus",
    model=None,
    trace_id=None,
    source_scope_context=None,
):
    """Return complete accepted judgments over the actual deterministic candidates."""

    candidates = build_discriminator_candidates(
        extraction,
        hypothesis_space,
        partition_audit,
        testing,
    )
    return DiscriminatorAudit(
        testing_sha256=_testing_sha256(testing),
        inference_mode=inference_mode,
        candidates=candidates,
        judgments=[
            AcceptedDiscriminatorJudgment(
                disposition="accepted",
                candidate_id=candidate.candidate_id,
                evidence_id=candidate.evidence_id,
                h1_id=candidate.h1_id,
                h2_id=candidate.h2_id,
                basis="predeclared_prediction",
                reasoning="The deterministic fixture directly tests the opposed trace.",
            )
            for candidate in candidates
        ],
        reviewer_model=model or "mock-independent-auditor",
        summary="Every deterministic fixture candidate directly tests its accepted contrast.",
    )


def _make_accepted_discriminator_resolution(
    extraction,
    hypothesis_space,
    testing,
    partition_audit=None,
    inference_mode="exploratory_full_corpus",
):
    audit = _mock_accepted_discriminator_audit(
        extraction,
        hypothesis_space,
        partition_audit or _make_adequate_partition(),
        testing,
        inference_mode=inference_mode,
    )
    return DiscriminatorAuditResolution(
        status="accepted",
        attempts=[
            DiscriminatorAuditAttempt(
                attempt=1,
                action="mock_semantic_audit",
                testing_sha256=audit.testing_sha256,
                audit=audit,
            )
        ],
        final_audit=audit,
    )


@pytest.fixture(autouse=True)
def _mock_pipeline_discriminator_auditor():
    """Prevent mocked orchestration tests from crossing the live LLM boundary."""

    with patch(
        "pt.pipeline.run_discriminator_audit",
        side_effect=_mock_accepted_discriminator_audit,
    ), patch(
        "pt.pass_mechanism.call_llm",
        side_effect=_mock_call_llm,
    ), patch(
        "pt.pass_mechanism_audit.call_llm",
        side_effect=_mock_call_llm,
    ):
        yield


def _mock_call_llm(prompt: str, response_model: type, *, task: str = "", trace_id: str = "", **kwargs):
    """Return deterministic data based on the response model type.

    mock-ok: LLM boundaries are mocked to keep the suite deterministic and fast.
    """
    model_name = response_model.__name__

    if model_name in ("ExtractionResult", "ExtractionResponse"):
        return _make_extraction()
    elif model_name == "ExtractionInventoryResponse":
        extraction = _make_extraction()
        first_span_id = sorted(response_model.admissible_source_span_ids)[0]
        source_quote = response_model.source_span_texts[first_span_id][:80]
        payload = extraction.model_dump(
            exclude={"source_spans", "source_anchor_exclusions"}
        )
        payload["causal_edges"] = []
        payload["evidence"] = []
        for evidence in extraction.evidence:
            values = evidence.model_dump(
                exclude={"source_text", "source_span_id", "source_quote"}
            )
            values.pop("source_id", None)
            values.update(source_span_id=first_span_id, source_quote=source_quote)
            payload["evidence"].append(values)
        payload["hypotheses_in_text"] = []
        for hypothesis in extraction.hypotheses_in_text:
            values = hypothesis.model_dump(
                exclude={"source_text", "source_span_id", "source_quote"}
            )
            values.pop("source_id", None)
            values.update(source_span_id=first_span_id, source_quote=source_quote)
            payload["hypotheses_in_text"].append(values)
        return response_model.model_validate(payload)
    elif model_name == "CausalEdgesResponse":
        return response_model.model_validate(
            {
                "causal_edges": [
                    {
                        "source_id": "evt_crisis",
                        "target_id": "evt_coup",
                        "relationship": "led to",
                        "support_evidence_ids": ["evi_debt"],
                    }
                ]
            }
        )
    elif model_name in ("HypothesisSpace", "HypothesisSpaceResponse"):
        return _make_hypothesis_space()
    elif model_name in ("TestingResult", "TestingResponse"):
        return _make_testing()
    elif model_name in ("AbsenceResponse", "AbsenceResult"):
        return _make_absence()
    elif model_name == "MechanismTraceResponse":
        return response_model.model_validate(_make_mechanism_trace().model_dump())
    elif issubclass(response_model, MechanismCritique):
        trace = _make_mechanism_trace()
        critique = _make_mechanism_audit_resolution(trace).final_critique.model_copy(
            deep=True
        )
        edge_by_id = {edge.edge_id: edge for edge in trace.edges}
        for judgment in critique.edge_judgments:
            judgment.replacement_reasoning = edge_by_id[judgment.edge_id].reasoning
        return critique
    elif model_name in ("SynthesisResult", "SynthesisResponse"):
        synthesis = _make_synthesis()
        if model_name == "SynthesisResponse":
            from typing import get_args

            expected = get_args(response_model.model_fields["rank_stability"].annotation)[0]
            synthesis.rank_stability = expected
        return synthesis
    elif model_name == "PartitionAudit":
        return _make_adequate_partition()
    else:
        raise ValueError(f"Unexpected response_model in mock: {model_name}")


# ── Tests ──────────────────────────────────────────────────────────


class TestInputValidation:
    def test_rejects_short_text(self):
        with pytest.raises(ValueError, match="too short"):
            run_pipeline("This is too short.", verbose=False)

    def test_rejects_empty_text(self):
        with pytest.raises(ValueError, match="too short"):
            run_pipeline("", verbose=False)

    def test_accepts_300_word_text(self):
        """300 words should pass validation (LLM is mocked)."""
        text = " ".join(["word"] * 300)
        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm):
            result = run_pipeline(text, verbose=False)
            assert result.extraction.summary is not None


class TestPipelineOrchestration:
    """Verify the pipeline calls passes in correct order with correct data flow."""

    @pytest.fixture()
    def pipeline_result(self):
        text = " ".join(["substantive"] * 400)
        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm):
            return run_pipeline(text, verbose=False)

    def test_extraction_populated(self, pipeline_result):
        assert len(pipeline_result.extraction.evidence) == 4
        assert len(pipeline_result.extraction.actors) == 2

    def test_hypotheses_populated(self, pipeline_result):
        assert len(pipeline_result.hypothesis_space.hypotheses) == 2
        assert pipeline_result.hypothesis_space.research_question

    def test_testing_populated(self, pipeline_result):
        assert len(pipeline_result.testing.evidence_likelihoods) == 4
        for item in pipeline_result.testing.evidence_likelihoods:
            assert len(item.hypothesis_likelihoods) == 2

    def test_prior_and_generation_evidence_provenance_are_retained(self, pipeline_result):
        assert pipeline_result.prior_specification.method == "uniform"
        assert pipeline_result.prior_specification.evidence_ids == []
        exclusions = {
            item.evidence_id: item for item in pipeline_result.testing.evidence_exclusions
        }
        expected_ids = [item.id for item in pipeline_result.extraction.evidence]
        assert set(exclusions) == set(expected_ids)
        assert all(
            item.reasons == ["hypothesis_generation"]
            for item in exclusions.values()
        )
        assert pipeline_result.hypothesis_generation_view.visible_evidence_ids == expected_ids
        assert all(
            hypothesis.generation_evidence_ids == expected_ids
            for hypothesis in pipeline_result.hypothesis_space.hypotheses
        )
        assert pipeline_result.inference_status == "exploratory_post_selection"

    def test_theory_first_records_zero_corpus_exposure(self):
        text = "Source A. " + " ".join(["substantive"] * 400)
        design = InferenceDesign(
            mode="theory_first",
            rationale="Rivals were pre-specified from theory.",
        )
        captured: dict[str, str] = {}
        call_order: list[str] = []

        def capture_hypothesis_prompt(
            prompt: str,
            response_model: type,
            *,
            task: str = "",
            trace_id: str = "",
            **kwargs,
        ):
            call_order.append(task)
            captured["prompt"] = prompt
            captured["hypothesis_model"] = kwargs.get("model", "")
            return _mock_call_llm(
                prompt,
                response_model,
                task=task,
                trace_id=trace_id,
                **kwargs,
            )

        def capture_extraction_prompt(
            prompt: str,
            response_model: type,
            *,
            task: str = "",
            trace_id: str = "",
            **kwargs,
        ):
            call_order.append(task)
            if task == "process_tracing.extract_inventory":
                captured["extraction_prompt"] = prompt
                captured["extraction_model"] = kwargs.get("model", "")
            return _mock_call_llm(
                prompt,
                response_model,
                task=task,
                trace_id=trace_id,
                **kwargs,
            )

        with patch(
                 "pt.pass_extract.call_llm",
                 side_effect=capture_extraction_prompt,
             ), \
             patch(
                 "pt.pass_hypothesize.call_llm",
                 side_effect=capture_hypothesis_prompt,
             ), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm):
            result = run_pipeline(
                text,
                model="openrouter/openai/gpt-5.6-luna",
                extraction_model="openrouter/deepseek/deepseek-v4-flash",
                verbose=False,
                theories="A pre-specified causal theory.",
                inference_design=design,
                source_packet=_make_source_packet(),
            )

        assert result.hypothesis_generation_view.visible_evidence == []
        assert result.testing.evidence_exclusions == []
        assert result.inference_status == "confirmatory_eligible_theory_first"
        assert result.inference_design.theory_material_sha256 == hashlib.sha256(
            b"A pre-specified causal theory."
        ).hexdigest()
        assert all(
            hypothesis.generation_evidence_ids == []
            for hypothesis in result.hypothesis_space.hypotheses
        )
        assert "Source-packet contract" not in captured["prompt"]
        assert "Rival interpretations to preserve" not in captured["prompt"]
        assert call_order[0] == "process_tracing.hypothesize"
        assert call_order[1] == "process_tracing.extract_inventory"
        assert captured["hypothesis_model"] == "openrouter/openai/gpt-5.6-luna"
        assert captured["extraction_model"] == "openrouter/deepseek/deepseek-v4-flash"
        assert "Accepted analytical focus" in captured["extraction_prompt"]
        assert "observable_predictions" in captured["extraction_prompt"]
        assert "Do not inventory unrelated routine proceedings" in captured["extraction_prompt"]

    def test_frozen_same_case_hypotheses_skip_generation_and_neutralize_corpus(self):
        text = " ".join(["substantive"] * 400)
        frozen = _make_hypothesis_space().model_copy(deep=True)
        for hypothesis in frozen.hypotheses:
            hypothesis.source = "generated"
            hypothesis.generation_evidence_ids = []
            hypothesis.generation_rationale = (
                "Imported from a frozen, source-independent hypothesis artifact."
            )
        design = InferenceDesign(
            mode="theory_first",
            theory_evidence_relationship="same_case_reuse",
            rationale=(
                "The frozen rivals originated in earlier analysis of this case, so "
                "the reused corpus cannot independently confirm them."
            ),
        )

        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch(
                 "pt.pass_hypothesize.call_llm",
                 side_effect=AssertionError("frozen hypotheses must not be regenerated"),
             ), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm):
            result = run_pipeline(
                text,
                verbose=False,
                frozen_hypothesis_space=frozen,
                theories="A hash-bound frozen theory artifact.",
                research_question=frozen.research_question,
                inference_design=design,
                partition_repair_attempts=0,
            )

        evidence_ids = {item.id for item in result.extraction.evidence}
        exclusions = {
            item.evidence_id: item for item in result.testing.evidence_exclusions
        }
        assert result.hypothesis_space == frozen
        assert result.hypothesis_generation_view.visible_evidence == []
        assert result.inference_status == "exploratory_post_selection"
        assert set(result.post_selection_evidence_ids) == evidence_ids
        assert set(exclusions) == evidence_ids
        assert all(
            item.reasons == ["same_case_theory_reuse"]
            for item in exclusions.values()
        )
        assert all(item.relevance == 0.0 for item in result.testing.evidence_likelihoods)
        assert all(
            cell.relative_likelihood == 1.0
            for item in result.testing.evidence_likelihoods
            for cell in item.hypothesis_likelihoods
        )

    def test_blocked_terminal_review_is_persisted_before_pipeline_fails(
        self,
        tmp_path,
    ):
        blocked_review = CentralClaimEntailmentReview.model_validate(
            {
                "status": "blocked",
                "claims": [
                    {
                        "claim_id": "claim_overstated",
                        "target_id": "stage_s1",
                        "claim_text": "The source establishes a stronger sequence.",
                        "source_field": "mechanism_established",
                        "disposition": "overstated",
                        "support_basis": "source_evidence",
                        "reasoning": "The accepted passage supports occurrence, not sequence.",
                    }
                ],
                "overall_assessment": "One mechanism claim exceeds the source.",
            }
        )
        text = " ".join(["substantive"] * 400)

        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm), \
             patch(
                 "pt.pipeline.run_central_claim_review",
                 return_value=blocked_review,
             ) as terminal_review, \
             pytest.raises(ValueError, match="central claim review blocked"):
            run_pipeline(
                text,
                verbose=False,
                output_dir=str(tmp_path),
                central_claim_review=True,
                central_claim_review_workers=4,
                terminal_repair_attempts=0,
            )

        assert terminal_review.call_args.kwargs["workers"] == 4
        persisted = CentralClaimEntailmentReview.model_validate_json(
            (tmp_path / "central_claim_review.json").read_text(encoding="utf-8")
        )
        assert persisted == blocked_review
        blocked_result = ProcessTracingResult.model_validate_json(
            (tmp_path / "result_blocked_prepublication.json").read_text(
                encoding="utf-8"
            )
        )
        assert blocked_result.central_claim_review == blocked_review
        assert blocked_result.extraction.evidence

    @staticmethod
    def _terminal_review(status: str) -> CentralClaimEntailmentReview:
        disposition = "overstated" if status == "blocked" else "entailed"
        return CentralClaimEntailmentReview.model_validate(
            {
                "status": status,
                "claims": [
                    {
                        "claim_id": "claim_stage",
                        "target_id": "stage_s1",
                        "claim_text": "The source establishes a stronger sequence.",
                        "source_field": "mechanism_established",
                        "disposition": disposition,
                        "support_basis": "source_evidence",
                        "evidence_ids": ["e1"] if status != "blocked" else [],
                        "reasoning": "The accepted passage supports occurrence, not sequence.",
                    }
                ],
                "overall_assessment": f"Terminal review {status} the final prose.",
            }
        )

    def _run_with_terminal_repair(self, tmp_path, repair_outcome, mutate_trace=None):
        from pt.frozen_terminal_repair import BoundedTerminalClaimRepairOutcome

        blocked_review = self._terminal_review("blocked")
        text = " ".join(["substantive"] * 400)
        seen: dict[str, object] = {}

        def fake_repair(result, review, **kwargs):
            seen.update(kwargs, review=review)
            final_review = repair_outcome(blocked_review)
            update: dict[str, object] = {"central_claim_review": final_review}
            if mutate_trace is not None:
                update["mechanism_trace"] = mutate_trace(result.mechanism_trace)
            return BoundedTerminalClaimRepairOutcome(
                result=result.model_copy(update=update),
                review=final_review,
                rounds_run=kwargs["attempts"],
            )

        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm), \
             patch(
                 "pt.pipeline.run_central_claim_review",
                 return_value=blocked_review,
             ), \
             patch(
                 "pt.pipeline.run_bounded_terminal_claim_repair",
                 side_effect=fake_repair,
             ):
            try:
                result = run_pipeline(
                    text,
                    verbose=False,
                    output_dir=str(tmp_path),
                    central_claim_review=True,
                    terminal_repair_attempts=2,
                )
            except ValueError as exc:
                return None, exc, seen, blocked_review
        return result, None, seen, blocked_review

    def test_blocked_terminal_review_runs_bounded_repair_and_publishes(
        self,
        tmp_path,
    ):
        result, error, seen, blocked_review = self._run_with_terminal_repair(
            tmp_path, lambda _blocked: self._terminal_review("accepted")
        )

        assert error is None
        assert seen["attempts"] == 2
        assert seen["review"] == blocked_review
        assert result.central_claim_review.status == "accepted"
        assert not (tmp_path / "result_blocked_prepublication.json").exists()
        initial = CentralClaimEntailmentReview.model_validate_json(
            (tmp_path / "central_claim_review_initial.json").read_text(
                encoding="utf-8"
            )
        )
        assert initial == blocked_review
        final = CentralClaimEntailmentReview.model_validate_json(
            (tmp_path / "central_claim_review.json").read_text(encoding="utf-8")
        )
        assert final.status == "accepted"

    def test_terminal_repair_that_changes_audited_mechanism_prose_fails_loud(
        self,
        tmp_path,
    ):
        """PT-CONTRACT-005: never publish a trace the accepted audit does not bind."""

        def rewrite_first_edge(trace):
            edges = list(trace.edges)
            edges[0] = edges[0].model_copy(
                update={"relationship": edges[0].relationship + " Rewritten after audit."}
            )
            return trace.model_copy(update={"edges": edges})

        result, error, _seen, _blocked = self._run_with_terminal_repair(
            tmp_path,
            lambda _blocked: self._terminal_review("accepted"),
            mutate_trace=rewrite_first_edge,
        )

        assert result is None
        assert error is not None
        assert "no mechanism audit judgment is bound to the final content of: edge:" in str(
            error
        )

    def test_blocked_terminal_review_still_blocked_after_repair_keeps_blocked_exit(
        self,
        tmp_path,
    ):
        _result, error, _seen, blocked_review = self._run_with_terminal_repair(
            tmp_path, lambda blocked: blocked
        )

        assert error is not None
        assert str(error).startswith("central claim review blocked publication: ")
        blocked_result = ProcessTracingResult.model_validate_json(
            (tmp_path / "result_blocked_prepublication.json").read_text(
                encoding="utf-8"
            )
        )
        assert blocked_result.central_claim_review == blocked_review

    def test_concurrent_terminal_review_rejects_sequential_shared_budget_scope(self):
        with pytest.raises(
            ValueError,
            match="cannot use a sequential shared budget scope",
        ):
            run_pipeline(
                "substantive text",
                verbose=False,
                central_claim_review=True,
                central_claim_review_workers=2,
                budget_scope_trace_id="shared-budget",
            )

    def test_rejects_unsupported_reasoning_policy_before_any_pipeline_call(self):
        with pytest.raises(
            ValueError,
            match="reasoning_effort.*unsupported.*deepseek-v4-flash",
        ):
            run_pipeline(
                "substantive text",
                model=DEEPSEEK_V4_FLASH_MODEL,
                reasoning_effort="medium",
                verbose=False,
            )

    def test_theory_first_persists_accepted_source_silence_update(self):
        text = "Source A. " + " ".join(["substantive"] * 400)
        design = InferenceDesign(
            mode="theory_first",
            rationale="Rivals and the expected trace were pre-specified.",
        )
        extraction = _make_extraction()
        candidate = SourceSilenceLikelihood(
            finding_id="absence_named_plotters",
            hypothesis_id="h2",
            prediction_id="pred_h2_02",
            missingness_state="source_silence",
            query_evidence_ids_checked=[item.id for item in extraction.evidence],
            source_opportunities=[
                SourceSilenceOpportunity(
                    source_id="source_a",
                    trace_if_true_observability=0.9,
                    false_assertion_probability=0.05,
                    reasoning="The admitted record systematically names formal participants.",
                )
            ],
            hypothesis_likelihoods=[
                SilenceHypothesisLikelihood(
                    hypothesis_id="h1",
                    source_silence_probability=0.8,
                    reasoning="The fiscal rival does not require named conspirators.",
                ),
                SilenceHypothesisLikelihood(
                    hypothesis_id="h2",
                    source_silence_probability=0.2,
                    reasoning="The conspiracy rival strongly predicts named conspirators.",
                ),
            ],
            dependence_group="named-plotters:source_a",
        )
        absence = _make_absence().model_copy(
            update={"source_silence_likelihoods": [candidate]}, deep=True
        )
        audit_testing = _make_testing()
        source_scope_context = _make_source_packet().to_prompt_context()
        extraction_sha256 = source_silence_extraction_sha256(extraction)
        source_scope_sha256 = source_silence_source_scope_sha256(
            source_scope_context
        )
        resolution = SourceSilenceAuditResolution(
            candidate_sha256=source_silence_candidate_sha256(absence),
            testing_sha256=source_silence_testing_sha256(audit_testing),
            extraction_sha256=extraction_sha256,
            source_scope_sha256=source_scope_sha256,
            audit_context_sha256=source_silence_audit_context_sha256(
                absence,
                testing=audit_testing,
                extraction_sha256=extraction_sha256,
                source_scope_sha256=source_scope_sha256,
                inference_mode="theory_first",
                hypothesis_ids=["h1", "h2"],
                evidence_ids=[item.id for item in extraction.evidence],
                source_ids=["source_a"],
            ),
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=[item.id for item in extraction.evidence],
            admitted_source_ids=["source_a"],
            reviewer_model="independent-reviewer",
            judgments=[
                SourceSilenceAuditJudgment(
                    finding_id=candidate.finding_id,
                    accepted=True,
                    missingness_state="source_silence",
                    query_complete=True,
                    source_opportunity_supported=True,
                    vector_direction_supported=True,
                    vector_magnitude_supported=True,
                    reasoning="The query, admitted opportunity, and complete vector are supported.",
                )
            ],
        )

        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pipeline.run_absence", return_value=absence), \
             patch("pt.pipeline.run_source_silence_audit", return_value=resolution) as audit, \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm):
            result = run_pipeline(
                text,
                verbose=False,
                theories="A pre-specified causal theory.",
                inference_design=design,
                source_packet=_make_source_packet(),
            )

        audit.assert_called_once()
        assert result.absence.source_silence_audit_resolution == resolution
        adjusted = result.absence.absence_adjusted_testing
        assert adjusted is not None
        assert result.absence.no_absence_bayesian is not None
        assert adjusted.evidence_likelihoods[:-1] == result.effective_testing.evidence_likelihoods
        assert adjusted.evidence_likelihoods[-1].evidence_id == (
            "source_silence:absence_named_plotters"
        )
        h2 = next(
            item for item in result.bayesian.posteriors if item.hypothesis_id == "h2"
        )
        assert adjusted.dependence_model is not None
        source_group = next(
            group
            for group in adjusted.dependence_model.groups
            if group.group_id == "source_source_a"
        )
        assert "source_silence:absence_named_plotters" in source_group.evidence_ids
        # Hierarchical pooling records the grounded source representative in the
        # update trail; the exact synthetic row remains in the adjusted testing
        # artifact and source group above.
        assert {update.evidence_id for update in h2.updates} & set(
            source_group.evidence_ids
        )
        baseline_h2 = next(
            item
            for item in result.absence.no_absence_bayesian.posteriors
            if item.hypothesis_id == "h2"
        )
        # Dependence pooling is joint: adding a correlated row can also dilute a
        # stronger row from the same source, so only a nonzero sensitivity shift
        # is invariant—not a unilateral target-hypothesis penalty.
        assert h2.final_posterior != baseline_h2.final_posterior
        report = generate_report(result, allow_unreviewed_draft=True)
        assert "Audited source-silence inference" in report
        assert "that an event was absent from the world" in report
        assert "Without source silence" in report
        assert "Source-silence sensitivity applied" in report
        assert 'href="#source-silence"' in report
        assert "Assumptions and independent audit" in report
        assert "trace-if-true observability" in report
        assert "0.900" in report
        assert "false-assertion probability" in report
        assert "0.050" in report
        assert "named-plotters:source_a" in report
        assert "independent-reviewer" in report
        assert resolution.candidate_sha256 in report
        assert resolution.audit_context_sha256 in report
        assert "separate from the ordinary positive-evidence" in report

    def test_material_same_corpus_refinement_neutralizes_exposed_evidence(self):
        text = " ".join(["substantive"] * 400)
        design = InferenceDesign(
            mode="theory_first",
            rationale="Rivals were pre-specified from theory.",
        )
        refinement = RefinementResult(
            reinterpreted_evidence=[
                ReinterpretedEvidence(
                    evidence_id="evi_debt",
                    original_type="empirical",
                    new_type="interpretive",
                    reinterpretation="The item is an analyst interpretation.",
                )
            ],
            analyst_notes="The second reading changed an evidence classification.",
        )
        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pipeline.run_refine", return_value=refinement):
            result = run_pipeline(
                text,
                verbose=False,
                theories="A pre-specified causal theory.",
                inference_design=design,
                refine=True,
            )

        expected_ids = {item.id for item in result.extraction.evidence}
        exclusions = {
            item.evidence_id: item for item in result.testing.evidence_exclusions
        }
        assert result.inference_status == "exploratory_post_selection"
        assert result.refinement_status == "applied"
        assert set(result.post_selection_evidence_ids) == expected_ids
        assert set(exclusions) == expected_ids
        assert all(
            "post_selection_refinement" in item.reasons
            for item in exclusions.values()
        )

    def test_refinement_can_remove_generation_exposed_evidence_without_losing_lineage(self):
        text = " ".join(["substantive"] * 400)
        removed_id = "evi_historian_claim"
        refinement = RefinementResult(
            spurious_extractions=[
                SpuriousExtraction(
                    item_id=removed_id,
                    item_type="evidence",
                    reason="The second reading found this extraction unsupported.",
                )
            ],
            analyst_notes="Remove one unsupported generation-visible item.",
        )

        def testing_for_current_extraction(extraction, hypothesis_space, _audit, **kwargs):
            testing = _make_testing()
            retained_ids = {item.id for item in extraction.evidence}
            testing.evidence_likelihoods = [
                item
                for item in testing.evidence_likelihoods
                if item.evidence_id in retained_ids
            ]
            return _apply_evidence_exclusions(
                testing,
                hypothesis_space,
                kwargs.get("prior_evidence_ids") or [],
                kwargs.get("post_selection_evidence_ids") or [],
            )

        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pipeline.run_test", side_effect=testing_for_current_extraction), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pipeline.run_refine", return_value=refinement):
            result = run_pipeline(text, verbose=False, refine=True)

        retained_ids = {item.id for item in result.extraction.evidence}
        excluded_ids = {
            item.evidence_id for item in result.testing.evidence_exclusions
        }
        assert removed_id not in retained_ids
        assert removed_id in result.hypothesis_generation_view.visible_evidence_ids
        assert all(
            removed_id in hypothesis.generation_evidence_ids
            for hypothesis in result.hypothesis_space.hypotheses
        )
        assert excluded_ids == retained_ids
        assert removed_id not in excluded_ids

    def test_split_mode_exposes_only_discovery_sources(self):
        text = " ".join(["Source A Source B Source C substantive"] * 100)
        extraction = _make_extraction()
        source_roles = ["source_a", "source_a", "source_b", "source_c"]
        for evidence, source_id in zip(extraction.evidence, source_roles, strict=True):
            evidence.source_id = source_id
        evaluation_descriptions = {
            evidence.description
            for evidence in extraction.evidence
            if evidence.source_id in {"source_b", "source_c"}
        }
        captured: dict[str, str] = {}

        def fake_hypothesize(prompt: str, response_model: type, **kwargs):
            captured["prompt"] = prompt
            return _mock_call_llm(prompt, response_model, **kwargs)

        design = InferenceDesign(
            mode="discovery_evaluation_split",
            discovery_source_ids=["source_a"],
            evaluation_source_ids=["source_b", "source_c"],
            rationale="Source roles were fixed before hypothesis generation.",
        )
        with patch("pt.pipeline.run_extract", return_value=extraction), \
             patch("pt.pass_hypothesize.call_llm", side_effect=fake_hypothesize), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm):
            result = run_pipeline(
                text,
                verbose=False,
                source_packet=_make_source_packet(),
                inference_design=design,
            )

        discovery_ids = {
            evidence.id
            for evidence in extraction.evidence
            if evidence.source_id == "source_a"
        }
        assert result.inference_status == (
            "confirmatory_eligible_discovery_evaluation_split"
        )
        assert set(result.hypothesis_generation_view.visible_evidence_ids) == discovery_ids
        assert {
            item.evidence_id for item in result.testing.evidence_exclusions
        } == discovery_ids
        assert all(
            description not in captured["prompt"]
            for description in evaluation_descriptions
        )

    def test_absence_populated(self, pipeline_result):
        assert len(pipeline_result.absence.evaluations) == 1

    def test_bayesian_posteriors_sum_to_one(self, pipeline_result):
        total = sum(p.final_posterior for p in pipeline_result.bayesian.posteriors)
        assert total == pytest.approx(1.0, abs=0.01)

    def test_bayesian_ranking(self, pipeline_result):
        # With our test data, h1 should rank higher (more supporting evidence)
        assert pipeline_result.bayesian.ranking[0] == "h1"

    def test_synthesis_has_verdicts(self, pipeline_result):
        assert len(pipeline_result.synthesis.verdicts) == 2

    def test_not_refined_by_default(self, pipeline_result):
        assert pipeline_result.is_refined is False
        assert pipeline_result.refinement is None
        assert pipeline_result.refinement_status == "not_requested"

    def test_empty_refinement_does_not_rerun_stochastic_passes(self):
        text = " ".join(["substantive"] * 400)
        no_changes = RefinementResult(
            analyst_notes="Second reading found no material state change."
        )
        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm) as test_call, \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm) as absence_call, \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm) as synthesis_call, \
             patch("pt.pipeline.run_refine", return_value=no_changes):
            result = run_pipeline(text, verbose=False, refine=True)

        assert test_call.call_count == 1
        assert absence_call.call_count == 1
        assert synthesis_call.call_count == 1
        assert result.refinement_status == "no_changes"
        assert result.is_refined is False

    def test_from_result_empty_refinement_reuses_inference(self, pipeline_result):
        text = " ".join(["substantive"] * 400)
        no_changes = RefinementResult(
            analyst_notes="Second reading found no material state change."
        )
        with patch("pt.pipeline._run_passes_3_plus") as rerun, \
             patch("pt.pipeline.run_refine", return_value=no_changes):
            result = run_pipeline(
                text,
                verbose=False,
                from_result=pipeline_result,
            )

        rerun.assert_not_called()
        assert result.testing == pipeline_result.testing
        assert result.bayesian == pipeline_result.bayesian
        assert result.synthesis == pipeline_result.synthesis
        assert result.refinement_status == "no_changes"
        assert result.is_refined is False

    def test_from_result_rejects_missing_independent_discriminator_audit(
        self, pipeline_result
    ):
        text = " ".join(["substantive"] * 400)
        prior = pipeline_result.model_copy(deep=True)
        prior.discriminator_audit_resolution = None

        with pytest.raises(ValueError, match="no independent discriminator audit"):
            run_pipeline(text, verbose=False, from_result=prior)

    def test_from_result_rejects_missing_independent_mechanism_audit(
        self, pipeline_result
    ):
        text = " ".join(["substantive"] * 400)
        prior = pipeline_result.model_copy(deep=True)
        prior.mechanism_audit_resolution = None

        with pytest.raises(ValueError, match="mechanism audit resolution is required"):
            run_pipeline(text, verbose=False, from_result=prior)

    def test_from_result_reconstructs_packet_ids_for_refinement(self, pipeline_result):
        text = " ".join(["substantive"] * 400)
        prior = pipeline_result.model_copy(deep=True)
        packet = _make_source_packet()
        packet_ids = [source.source_id for source in packet.source_candidates]
        for evidence in prior.extraction.evidence:
            evidence.source_id = packet_ids[0]
        prior.hypothesis_generation_view.extraction_source_assignments = {
            evidence.id: evidence.source_id for evidence in prior.extraction.evidence
        }
        prior.hypothesis_generation_view.visible_source_ids = [packet_ids[0]]
        for evidence in prior.hypothesis_generation_view.visible_evidence:
            evidence.source_id = packet_ids[0]
        for hypothesis in prior.extraction.hypotheses_in_text:
            hypothesis.source_id = packet_ids[0]
        for span in prior.extraction.source_spans:
            span.allowed_source_ids = [packet_ids[0]]
            span.attribution = "explicit_marker"
        prior.source_packet = packet.to_summary("packet.json")
        prior.source_coverage = build_source_coverage(packet, text, prior.extraction)
        prior.discriminator_audit_resolution = _make_accepted_discriminator_resolution(
            prior.extraction,
            prior.hypothesis_space,
            prior.testing,
            prior.partition_audit,
        )
        captured: dict[str, object] = {}

        def fake_refine(*args, **kwargs):
            captured.update(kwargs)
            return RefinementResult(analyst_notes="No changes.")

        with patch("pt.pipeline.run_refine", side_effect=fake_refine):
            run_pipeline(text, verbose=False, from_result=prior)

        assert captured["source_packet_ids"] == packet_ids

    def test_from_result_rejects_incomplete_packet_evidence_lineage(self, pipeline_result):
        text = " ".join(["substantive"] * 400)
        prior = pipeline_result.model_copy(deep=True)
        packet = _make_source_packet()
        prior.source_packet = packet.to_summary("packet.json")
        prior.source_coverage = build_source_coverage(packet, text, prior.extraction)

        with pytest.raises(ValueError, match="source-packet evidence lineage is incomplete"):
            run_pipeline(text, verbose=False, from_result=prior)

    @pytest.mark.plans(3)
    def test_source_packet_pins_question_and_reaches_hypothesis_prompt(self):
        text = "Source A. " + " ".join(["substantive"] * 400)
        packet = _make_source_packet()
        captured: dict[str, str] = {}

        def fake_hypothesize(prompt: str, response_model: type, *, task: str = "", trace_id: str = "", **kwargs):
            captured["prompt"] = prompt
            return _mock_call_llm(prompt, response_model, task=task, trace_id=trace_id, **kwargs)

        def fake_synthesize(prompt: str, response_model: type, *, task: str = "", trace_id: str = "", **kwargs):
            captured["synthesis_prompt"] = prompt
            return _mock_call_llm(prompt, response_model, task=task, trace_id=trace_id, **kwargs)

        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=fake_hypothesize), \
             patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=fake_synthesize):
            result = run_pipeline(
                text,
                verbose=False,
                source_packet=packet,
                source_packet_path="packet.json",
            )

        assert result.hypothesis_space.research_question == packet.research_question
        assert result.source_packet is not None
        assert result.source_packet.source_count == 3
        assert result.source_packet.high_priority_gap_count == 1
        assert result.source_packet.source_packet_path == "packet.json"
        assert result.source_coverage is not None
        assert result.source_coverage.source_count == 3
        assert "Source-packet contract" in captured["prompt"]
        assert "Private correspondence among conspirators" in captured["prompt"]
        assert "Do NOT treat the packet metadata as evidence" in captured["prompt"]
        assert "Non-evidentiary source-scope context" in captured["synthesis_prompt"]
        assert "Private correspondence among conspirators" in captured["synthesis_prompt"]
        assert "must not create an evidence item or likelihood split" in captured["synthesis_prompt"]
        assert any(
            limitation.startswith(
                "Source-scope constraint:"
            )
            and "metadata is non-evidentiary" in limitation
            for limitation in result.synthesis.limitations
        )

    @pytest.mark.plans(3)
    def test_source_packet_rejects_conflicting_research_question(self):
        with pytest.raises(ValueError, match="conflicts"):
            run_pipeline(
                " ".join(["substantive"] * 400),
                verbose=False,
                source_packet=_make_source_packet(),
                research_question="Why did a different outcome occur?",
            )


class TestBayesianMathDeterministic:
    """Verify Bayesian math produces expected posteriors from fixed test data."""

    def test_posteriors_from_fixed_testing(self):
        testing = _make_testing()
        result = run_bayesian_update(testing, ["h1", "h2"])

        h1 = next(p for p in result.posteriors if p.hypothesis_id == "h1")
        h2 = next(p for p in result.posteriors if p.hypothesis_id == "h2")

        # Two items favor h1 (debt, tax revolt), one favors h2 (elite plot), one
        # is uninformative — net, h1 comes out ahead.
        assert h1.final_posterior > h2.final_posterior
        assert h1.final_posterior + h2.final_posterior == pytest.approx(1.0, abs=0.01)

        # One update per evidence item, per hypothesis.
        assert len(h1.updates) == 4
        assert len(h2.updates) == 4

        assert result.ranking == ["h1", "h2"]


class TestReportConsistency:
    """Report display should match Bayesian updater semantics."""

    def test_dom_id_sanitizes_model_provided_ids(self):
        dom_id = _dom_id("detail", "h 1/evil#id")
        assert dom_id.startswith("detail-h-1-evil-id-")
        assert " " not in dom_id
        assert "/" not in dom_id
        assert "#" not in dom_id

    def test_report_strips_control_characters_from_model_text(self):
        result = _make_process_result()
        result.synthesis.analytical_narrative = "Narrative with bad\x00control text."
        result.extraction.evidence[0].description = "Evidence with bad\x01control text."
        result.extraction.evidence[0].source_text = "Quote with bad\x02control text."

        html = generate_report(result)

        assert "\x00" not in html
        assert "\x01" not in html
        assert "\x02" not in html
        assert "badcontrol text" in html

    def test_blocked_draft_report_opens_with_truthful_review_banner(self):
        result = _make_process_result()
        result.central_claim_review = CentralClaimEntailmentReview.model_validate(
            {
                "status": "blocked",
                "claims": [
                    {
                        "claim_id": "claim_1",
                        "target_id": "stage_1",
                        "claim_text": "The report overstates the observed transition.",
                        "source_field": "mechanism_established",
                        "disposition": "overstated",
                        "support_basis": "source_evidence",
                        "reasoning": "The accepted evidence supports sequence but not causation.",
                    }
                ],
                "overall_assessment": (
                    "The terminal review blocks publication until the claim is repaired."
                ),
            }
        )

        html = generate_report(result, allow_unreviewed_draft=True)

        banner_position = html.index("Review candidate — not accepted.")
        summary_position = html.index("Executive Summary")
        assert banner_position < summary_position
        assert "1 of 1" in html[banner_position:summary_position]
        assert "inspection and repair only" in html[banner_position:summary_position]
        assert 'id="terminal-review"' in html
        assert "Read the reviewer assessment" in html

    def test_unreviewed_draft_does_not_claim_review_was_never_attempted(self):
        result = _make_process_result()
        result.central_claim_review = None

        html = generate_report(result, allow_unreviewed_draft=True)

        assert "no accepted terminal review is attached" in html
        assert "pending or did not clear publication" in html
        assert "central-claim review is absent" not in html

    def test_terminal_review_panel_discloses_lineage_and_deduplicates_assessment(self):
        result = _make_process_result()
        review = CentralClaimEntailmentReview.model_validate(
            {
                "status": "accepted",
                "claims": [
                    {
                        "claim_id": "claim_1",
                        "target_id": "stage_1",
                        "claim_text": "The accepted source records the observed event.",
                        "source_field": "mechanism_established",
                        "disposition": "entailed",
                        "support_basis": "source_evidence",
                        "evidence_ids": ["evi_debt"],
                        "reasoning": "The accepted evidence directly records the event.",
                    }
                ],
                "overall_assessment": (
                    "Accepted target judgment carried from the hash-bound prior review. "
                    "Accepted target judgment carried from the hash-bound prior review. "
                    "The fresh target is entailed."
                ),
            }
        )
        review.manifest = CentralClaimReviewManifest.model_construct(
            contract_version="v6",
            targets=[
                CentralClaimReviewTargetManifest.model_construct(
                    target_id="stage_1",
                    judgment_origin="fresh",
                ),
                CentralClaimReviewTargetManifest.model_construct(
                    target_id="stage_2",
                    judgment_origin="carried_forward",
                ),
            ],
        )
        result.central_claim_review = review

        html = generate_report(result, allow_unreviewed_draft=True)

        assert "1</strong> targets received fresh judgments" in html
        assert "1</strong> accepted target judgments were carried forward" in html
        assert html.count(
            "Accepted target judgment carried from the hash-bound prior review."
        ) == 1

    def test_report_foregrounds_rank_and_exposes_inference_provenance(self):
        result = _make_process_result()
        result.prior_specification = PriorSpecification.uniform(["h1", "h2"])
        result.testing = _apply_evidence_exclusions(
            result.testing,
            result.hypothesis_space,
            [],
        )
        result.bayesian = run_bayesian_update(result.testing, ["h1", "h2"])

        html = generate_report(result)

        assert 'data-numerical-headline="withheld"' in html
        assert "Numerical conclusion withheld from the MVP headline" in html
        assert "Rank 1 · comparative support" not in html
        assert "Inference Provenance" in html
        assert "evi_historian_claim" in html
        assert "neutral 1:1 vector; relevance 0" in html
        assert "Support: 0." not in html.split("Hypothesis Comparison", 1)[0]

    def test_positive_low_relevance_evidence_is_discounted_not_hidden(self):
        extraction = _make_extraction()
        hypothesis_space = _make_hypothesis_space()
        # Positive relevance continuously discounts an extreme vector without erasing it.
        testing = TestingResult(
            evidence_likelihoods=[
                _ev_like("evi_debt", h1=1.0, h2=0.001, relevance=0.39, dtype="smoking_gun"),
            ],
        )
        bayesian = run_bayesian_update(testing, ["h1", "h2"])
        result = ProcessTracingResult(
            extraction=extraction,
            hypothesis_space=hypothesis_space,
            testing=testing,
            absence=AbsenceResult(evaluations=[]),
            bayesian=bayesian,
            synthesis=_make_synthesis(),
        )

        html = generate_report(result)

        assert bayesian.posteriors[0].updates[0].likelihood_ratio > 1.0
        # Report counts evaluations per (hypothesis, evidence): 2 hyps × 1 item = 2 total.
        assert "2 informative / 2 total evaluations shown" in html
        assert "LR=1000.00" not in html

    def test_sensitivity_populated(self):
        testing = _make_testing()
        result = run_bayesian_update(testing, ["h1", "h2"])
        assert len(result.sensitivity) == 2
        for s in result.sensitivity:
            assert s.posterior_low <= s.baseline_posterior <= s.posterior_high

    def test_robustness_populated(self):
        testing = _make_testing()
        result = run_bayesian_update(testing, ["h1", "h2"])
        for p in result.posteriors:
            assert p.robustness in ("robust", "fragile", "moderate", "unknown")

    def test_diagnostic_summary_uses_pairwise_spread_after_caps(self):
        from scripts.audit_result_quality import _diagnostic_strength_stats

        extraction = _make_extraction()
        extraction.evidence = [
            Evidence(
                id="evi_decisive",
                description="A direct discriminator",
                source_text="A direct discriminator appeared.",
                evidence_type="empirical",
                approximate_date="1799",
            )
        ]
        testing = TestingResult(
            evidence_likelihoods=[
                _ev_like(
                    "evi_decisive",
                    h1=16.0,
                    h2=1.0,
                    relevance=1.0,
                    dtype="smoking_gun",
                )
            ]
        )
        result = ProcessTracingResult(
            extraction=extraction,
            hypothesis_space=_make_hypothesis_space(),
            partition_audit=_make_adequate_partition(),
            testing=testing,
            absence=AbsenceResult(evaluations=[]),
            bayesian=run_bayesian_update(testing, ["h1", "h2"]),
            synthesis=_make_synthesis(),
        )

        assert _diagnostic_strength_summary(result)["decisive"] == 1
        assert _diagnostic_strength_stats(result)["decisive_items"] == 1

    def test_network_uses_temporal_dag_layout(self):
        result = _make_process_result()
        nodes, edges = _build_vis_data(result)
        by_id = {node["id"]: node for node in nodes}

        assert by_id["evt_crisis"]["level"] < by_id["evt_coup"]["level"]
        assert by_id["evi_debt"]["level"] < by_id["evi_elite_plot"]["level"]
        assert by_id["h1"]["level"] > by_id["evi_elite_plot"]["level"]
        assert by_id["evt_crisis"]["x"] < by_id["evt_coup"]["x"] < by_id["h1"]["x"]
        assert by_id["h1"]["fixed"] == {"x": True, "y": True}
        causal_edges = [edge for edge in edges if edge.get("group") == "causal"]
        top_driver_edges = [edge for edge in edges if edge.get("group") == "top_driver_link"]
        background_driver_edges = [edge for edge in edges if edge.get("group") == "background_driver_link"]
        additional_evidence_edges = [edge for edge in edges if edge.get("group") == "evidence_link"]
        assert causal_edges
        assert top_driver_edges
        assert all(edge.get("hidden") is True for edge in top_driver_edges)
        assert all(edge.get("hidden") is True for edge in background_driver_edges)
        assert all(edge.get("hidden") is True for edge in additional_evidence_edges)
        assert all(by_id[edge["from"]]["level"] <= by_id[edge["to"]]["level"] for edge in causal_edges)

        html = generate_report(result)
        assert "randomSeed: 42" in html
        assert "physics: {\n      enabled: false" in html
        assert 'id="toggle-top_driver_link">' in html
        assert 'id="toggle-background_driver_link"' in html
        assert 'id="toggle-temporal_conflict"' in html
        assert 'data-network-mode="process"' in html
        assert 'data-network-mode="inference"' in html
        assert 'data-network-mode="reviewed"' in html
        assert "applyNetworkMode('reviewed')" in html
        assert "Causal Account and Audit Views" in html
        assert '<div class="collapse show" id="networkBody">' in html
        assert "Reviewed Mechanism Detail and Audit" in html
        assert 'id="mechanismAuditBody"' in html
        assert '<nav class="card card-body mb-4 py-3" aria-label="Report sections">' in html
        assert 'role="img" tabindex="0" aria-label="Interactive reviewed temporal mechanism graph"' in html
        assert html.index('id="network"') < html.index("Graph interpretation guide")
        assert 'id="mechanism-network"' in html
        assert "window.ptMechanismNetwork = network" in html
        assert "Fit entire DAG" in html
        assert "registerReportTooltips(document)" in html
        assert "trigger: 'hover focus'" in html
        assert "bootstrap.Tooltip.getInstance(other)?.hide()" in html
        assert "Hide nodes with no currently visible edge" in html
        assert "button.setAttribute('title', 'Show or hide ' + heading + '.')" in html
        assert "Show or hide diagnostic evidence evaluations for" in html
        assert "no items are deleted" in html
        assert "observed sequence" in html
        assert "The transition from elite plotting to the coup remains unresolved." in html
        assert "Provenance boundary:" in html
        assert "Independently reviewed stage" in html
        assert "Independently reviewed transition" in html
        assert "Established within the accepted corpus" in html
        assert "Secondary whole-story comparison" in html
        assert "Numerical conclusion withheld from the MVP headline" in html
        assert html.index("Established within the accepted corpus") < html.index(
            "Numerical conclusion withheld from the MVP headline"
        )
        assert "function focusNetwork()" in html
        assert "function applyInferencePositions()" in html
        assert "var showCausal = currentNetworkMode === 'process' || currentNetworkMode === 'audit';" in html
        assert "var networkInitialized = false;" in html
        assert "networkPanel.addEventListener('shown.bs.collapse', initializeNetworkGraph)" in html
        assert "https://cdn.jsdelivr.net/npm/vis-network@10.1.0/" in html
        assert html.index("Causal Account and Audit Views") < html.index(
            "Reviewed Mechanism Detail and Audit"
        )
        assert html.index("Reviewed Mechanism Detail and Audit") < html.index(
            "https://cdn.jsdelivr.net/npm/vis-network@10.1.0/"
        )
        assert "maximal acyclic" not in html
        assert "Temporal/order conflicts" in html
        assert "How to Read This Network" in html
        assert "mixed-methods research ontology" in html
        assert "within-case causal inference" in html
        assert "connect to quantitative designs" in html
        assert "Evidence is not itself the same as a cause" in html
        assert "outside the neutral LR band [0.67, 1.50]" in html
        assert "not as a claim that" in html

    def test_reviewed_mechanism_is_namespaced_shared_graph_overlay(self):
        result = _make_process_result()

        nodes, edges = _reviewed_mechanism_vis_data(result)

        assert len(nodes) == len(result.mechanism_trace.stages)
        assert len(edges) == len(result.mechanism_trace.edges)
        assert all(node["review_group"] == "reviewed_stage" for node in nodes)
        assert all("group" not in node for node in nodes)
        assert all(node["hidden"] is True for node in nodes)
        assert all(str(node["id"]).startswith("reviewed:") for node in nodes)
        assert all(node["widthConstraint"] == {"minimum": 150, "maximum": 190} for node in nodes)
        assert all(node["font"]["strokeWidth"] == 0 for node in nodes)
        assert all(edge["group"] == "reviewed_transition" for edge in edges)
        assert all(edge["hidden"] is True for edge in edges)
        assert all(str(edge["from"]).startswith("reviewed:") for edge in edges)
        assert all(str(edge["to"]).startswith("reviewed:") for edge in edges)
        assert {str(edge["id"]) for edge in edges} == {
            f"reviewed:{edge.edge_id}" for edge in result.mechanism_trace.edges
        }

    def test_network_preserves_backward_edges_as_temporal_conflicts(self):
        payload = _make_process_result().model_dump()
        payload["extraction"]["causal_edges"].append({
            "source_id": "evt_coup",
            "target_id": "evt_crisis",
            "relationship": "impossible backward relation",
        })
        result = ProcessTracingResult.model_validate(payload)
        nodes, edges = _build_vis_data(result)
        by_id = {node["id"]: node for node in nodes}

        conflict_edges = [edge for edge in edges if edge.get("group") == "temporal_conflict"]

        assert conflict_edges
        assert conflict_edges[0]["from"] == "evt_coup"
        assert conflict_edges[0]["to"] == "evt_crisis"
        assert conflict_edges[0]["hidden"] is True
        assert conflict_edges[0]["dashes"] is True
        assert all(
            by_id[edge["from"]]["level"] <= by_id[edge["to"]]["level"]
            for edge in edges
            if edge.get("group") == "causal"
        )

    def test_temporal_position_parses_brumaire_dates(self):
        assert _temporal_position(
            "17 Brumaire Year VIII (8 November 1799)"
        ) < _temporal_position("18 Brumaire Year VIII (9 November 1799)")
        assert _temporal_position(
            "18 Brumaire Year VIII (9 November 1799)"
        ) < _temporal_position("19 Brumaire Year VIII (10 November 1799)")
        assert _layout_temporal_position(
            "1799-11",
            "Weeks before 18 Brumaire: conspirators met to plan the coup.",
        ) < _temporal_position("1799-11-09")

    def test_normalized_year_orders_non_gregorian_source_dates(self):
        result = _make_process_result()
        evidence = result.extraction.evidence[0]
        evidence.approximate_date = "19 Brumaire, Year VIII"
        evidence.normalized_year = 1799
        event = result.extraction.events[0]
        event.date = "19 Brumaire, Year VIII"
        event.normalized_year = 1799

        assert _temporal_position(
            _normalized_temporal_text(
                evidence.approximate_date,
                evidence.normalized_year,
            )
        ) == _temporal_position("1799")
        assert _temporal_position(
            _normalized_temporal_text(event.date, event.normalized_year)
        ) == _temporal_position("1799")

        from scripts.audit_result_quality import _temporal_stats

        temporal = _temporal_stats(result, focal_year=1799)
        assert temporal["proximate"] >= 1
        assert temporal["unknown"] < temporal["total"]

    def test_source_packet_anchors_exhaustive_temporal_buckets(self):
        result = _make_process_result()
        result.source_packet = _make_source_packet().to_summary("packet.json")

        assert focal_year(result) == 1799
        assert [
            temporal_bucket(year, focal_year(result))
            for year in (1790, 1795, 1798, 1800, None)
        ] == [
            "background",
            "intermediate",
            "proximate",
            "downstream",
            "unknown",
        ]

    def test_temporal_bounds_preserve_ranges_and_dag_cycle_warnings(self):
        assert _temporal_bounds("1799-11") == (17991101, 17991130)
        assert _temporal_bounds("1800-1801") == (18000101, 18011231)

        payload = _make_process_result().model_dump()
        payload["extraction"]["events"][0]["date"] = "1800-1801"
        payload["extraction"]["events"][1]["date"] = "1801"
        payload["extraction"]["causal_edges"].append({
            "source_id": "evt_coup",
            "target_id": "evt_crisis",
            "relationship": "range-overlap relation",
        })
        result = ProcessTracingResult.model_validate(payload)
        _, edges = _build_vis_data(result)

        overlap_edge = next(
            edge
            for edge in edges
            if edge["from"] == "evt_coup" and edge["to"] == "evt_crisis"
        )
        assert overlap_edge["group"] == "temporal_conflict"
        assert overlap_edge["hidden"] is True
        assert "directed cycle" in overlap_edge["title"]

    def test_script_terminator_in_graph_data_is_escaped(self):
        result = _make_process_result()
        payload = "</script><script>x</script>"
        result.extraction.events[0].description = payload

        html = generate_report(result)

        assert payload not in html
        assert "&lt;/script&gt;&lt;script&gt;x&lt;/script&gt;" in html

    def test_output_quality_audit_surfaces_adversarial_caveats(self):
        from scripts.audit_result_quality import audit_result

        result = _make_audit_stress_result()
        html = generate_report(result)
        normalized = " ".join(html.lower().split())

        for phrase in [
            "output quality audit",
            "high support, fragile",
            "temporal evidence mix",
            "temporal causal timeline",
            "background top-driver",
            "effective evidence",
            "raw counts",
            "network coverage",
            "not discarded",
            "corpus-conditional methodology review",
            "source material available to review",
            "recommendations by pipeline output",
            "corpus-conditional critique",
            "claim-scope caveat",
            "recommendations by pipeline output",
            "automated contract check",
            "evidence triage",
            "recommended next steps",
            "verdict calibration",
            "secondary mechanism",
            "source-scope absence",
            "top driver edge",
        ]:
            assert phrase in normalized
        assert "audit source quality" not in normalized
        assert "audit exact anchoring, temporal proximity, dependence" in normalized

        audit = audit_result(result, html, focal_year_override=1799)
        assert audit["grade"] == "F"
        assert audit["score"] == 59
        assert audit["base_score"] >= 85
        assert audit["academic_cap"] == 59
        assert audit["academic_caps"]
        assert any(
            "source span catalog is missing" in issue
            for issue in audit["categories"]["methodology_integrity"]["issues"]
        )
        assert audit["priority_recommendations"]
        assert audit["optimality"]["status"] == "not_optimal"
        assert audit["optimality"]["next_iteration_mode"] == "design_stronger_conditional_tests"
        assert audit["optimality"]["blocked_by_external_evidence"] is True
        assert audit["optimality"]["acceptance_criteria"]
        assert audit["categories"]["report_usability_and_safety"]["top_graph_connected"] is True

    def test_isolated_evidence_requires_visible_item_level_triage(self):
        from pt.report import _evidence_triage_summary
        from scripts.audit_result_quality import audit_result

        result = _make_audit_stress_result()
        html = generate_report(result)
        first_audit = audit_result(result, html, focal_year_override=1799)
        report_safety = first_audit["categories"]["report_usability_and_safety"]
        isolated_id = report_safety["isolated_evidence_ids"][0]
        disposition = _evidence_triage_summary(result)["dispositions"][isolated_id]

        assert report_safety["untriaged_isolated_evidence_ids"] == []

        row_marker = f'<tr id="ev-{isolated_id}" data-evidence-triage="{disposition}">'
        tampered_html = html.replace(row_marker, f'<tr id="ev-{isolated_id}">', 1)
        tampered_audit = audit_result(result, tampered_html, focal_year_override=1799)

        assert isolated_id in tampered_audit["categories"]["report_usability_and_safety"][
            "untriaged_isolated_evidence_ids"
        ]
        assert tampered_audit["conditional_cap"] <= 82

    def test_auditor_uses_fresh_hierarchical_dependence_model(self):
        from scripts.audit_result_quality import audit_result

        result = _make_process_result()
        result.testing.dependence_clusters = []
        result.testing.dependence_model = TraceDependenceModel(
            groups=[
                TraceDependenceGroup(
                    group_id="source_fixture",
                    level="source",
                    evidence_ids=[
                        item.evidence_id
                        for item in result.testing.evidence_likelihoods
                    ],
                    reason="All fixture observations share one source lineage.",
                    dependence_strength=0.8,
                )
            ]
        )
        result.bayesian = run_bayesian_update(
            result.testing,
            [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses],
        )

        audit = audit_result(result, generate_report(result), focal_year_override=1799)

        dependence = audit["categories"]["evidence_weighting_and_dependence"]
        assert dependence["clusters"] == 1
        assert dependence["clustered_items"] == 4
        assert dependence["dependence_visible"] is True
        assert audit["categories"]["methodology_integrity"][
            "dependence_lineage"
        ] is True

    @pytest.mark.plans(3)
    def test_source_packet_is_visible_in_report_and_audit(self):
        from scripts.audit_result_quality import audit_result

        result = _make_process_result()
        packet = _make_source_packet()
        result.source_packet = packet.to_summary("packet.json")
        result.extraction.evidence[0].source_text = "Source A says the fiscal crisis mattered."
        result.extraction.evidence[1].source_text = "Source B says proceedings were contested."
        result.source_coverage = build_source_coverage(
            packet,
            "Source A says one thing. Source B says another thing. Source C says a third thing.",
            result.extraction,
        )

        html = generate_report(result)
        normalized = " ".join(html.lower().split())
        audit = audit_result(result, html, focal_year_override=1799)

        assert "source material available to review" in normalized
        assert "packet source coverage" in normalized
        assert "packet metadata is not itself evidence" in normalized
        assert "recommendations by pipeline output" in normalized
        assert "claim-scope caveat" in normalized
        assert "not themselves criticisms of whether the analysis is coherent given the supplied sources" in normalized
        assert "input corpus and source base" not in normalized
        assert "private correspondence among conspirators" in normalized
        assert "source gap dispositions" in normalized
        assert "partially_mitigated" in normalized
        assert audit["categories"]["source_scope_and_absence"]["source_packet_present"] is True
        assert audit["source_material_context"]["has_source_packet"] is True
        assert audit["source_material_context"]["source_count"] == 3
        assert audit["source_material_context"]["unresolved_high_priority_gap_count"] == 1
        assert audit["source_material_context"]["source_gap_dispositions"][0]["status"] == "partially_mitigated"
        assert audit["source_material_context"]["accepted_sources"]
        assert audit["conditional_grade"]
        assert audit["claim_scope_grade"]
        assert any(
            "packet-source coverage is incomplete" in cap["reason"].lower()
            for cap in audit["conditional_caps"]
        )
        assert audit["claim_scope_caps"]
        assert audit["categories"]["source_scope_and_absence"]["source_coverage_present"] is True
        assert audit["categories"]["source_scope_and_absence"]["source_count"] == 3
        assert audit["categories"]["source_scope_and_absence"]["sources_with_evidence"] == 2
        assert audit["categories"]["source_scope_and_absence"]["high_priority_gap_count"] == 1
        assert audit["categories"]["source_scope_and_absence"]["unresolved_high_priority_gap_count"] == 1
        assert any(
            "conditional on accepted sources" in cap["reason"].lower()
            for cap in audit["claim_scope_caps"]
        )

    @pytest.mark.plans(3)
    def test_source_packet_context_reaches_extraction_pass(self):
        captured_contexts: list[str | None] = []
        extraction = _make_extraction()
        extraction.evidence[0].source_text = "Source A says the fiscal crisis mattered."
        extraction.evidence[1].source_text = (
            "Source C says institutional design constrained outcomes."
        )
        hypothesis_space = _make_hypothesis_space()
        for hypothesis in hypothesis_space.hypotheses:
            hypothesis.generation_evidence_ids = [
                item.id for item in extraction.evidence
            ]
        partition_audit = _make_adequate_partition()
        testing = _make_testing()
        discriminator_resolution = _make_accepted_discriminator_resolution(
            extraction,
            hypothesis_space,
            testing,
            partition_audit,
        )

        def _capture_extract(text, **kwargs):
            captured_contexts.append(kwargs.get("source_packet_context"))
            return extraction

        text = " ".join(["Source A records one trace. Source C records another trace."] * 80)

        with (
            patch("pt.pipeline.run_extract", side_effect=_capture_extract),
            patch("pt.pipeline.run_hypothesize", return_value=hypothesis_space),
            patch("pt.pipeline.run_partition", return_value=partition_audit),
            patch(
                "pt.pipeline._run_passes_3_plus",
                return_value=(
                    testing,
                    testing,
                    discriminator_resolution,
                    _make_absence(),
                    run_bayesian_update(testing, ["h1", "h2"]),
                    _make_synthesis(),
                    None,  # diagnostic_matrix (optional)
                    (mechanism_trace := _make_mechanism_trace()),
                    _make_mechanism_audit_resolution(mechanism_trace),
                ),
            ),
        ):
            result = run_pipeline(
                text,
                source_packet=_make_source_packet(),
                verbose=False,
                trace_id="source-packet-extraction-wiring",
            )

        assert captured_contexts
        assert captured_contexts[0] is not None
        assert "Source C" in captured_contexts[0]
        assert "Critical historiography" in captured_contexts[0]
        assert result.source_coverage is not None
        assert result.source_coverage.sources_with_evidence == 2

    @pytest.mark.plans(3)
    def test_pipeline_result_can_refresh_source_design_state(self):
        packet = _make_source_packet()
        result = _make_process_result()
        result.source_packet = packet.to_summary("packet.json")
        state = build_source_design_state(result, source_packet=packet, iteration=1)

        refreshed = state.refresh_from_result(result)

        assert refreshed.iteration == 2
        assert refreshed.limitations == result.source_packet.limitations
        assert refreshed.source_gap_dispositions[0].status == "partially_mitigated"
        assert refreshed.proposed_next_steps == result.synthesis.suggested_further_tests

    def test_network_keeps_weak_top_driver_edges_visible(self):
        result = _make_audit_stress_result()
        top_id = result.bayesian.ranking[0]
        top = next(p for p in result.bayesian.posteriors if p.hypothesis_id == top_id)

        nodes, edges = _build_vis_data(result)
        node_ids = {node["id"] for node in nodes}
        top_driver_edges = [
            edge for edge in edges
            if edge.get("to") == top_id and edge.get("from") in set(top.top_drivers)
        ]

        assert top_id in node_ids
        assert top_driver_edges
        assert any("top driver edge" in edge.get("title", "") for edge in top_driver_edges)

    @pytest.mark.plans(3)
    def test_critic_section_renders_confirmed_links_separately(self):
        """confirmed_link findings appear in Structural Anchors subsection, not defect table."""
        result = _make_process_result()
        result.critic = CriticResult(
            findings=[
                CriticFinding(
                    finding_type="confirmed_link",
                    target="evi_debt->evi_tax_revolt",
                    target_type="causal_edge",
                    severity="low",
                    reasoning="Both items converge on the same fiscal mechanism.",
                    recommendation="No action needed; this link is well-supported.",
                ),
                CriticFinding(
                    finding_type="void_link",
                    target="evi_elite_plot->evi_debt",
                    target_type="causal_edge",
                    severity="medium",
                    reasoning="No evidence item's justification mentions this mechanism.",
                    recommendation="Collect evidence of the causal pathway from elite action to debt.",
                ),
            ],
            summary="One well-supported link; one void link. No re-elicitation needed.",
        )
        html = generate_report(result)
        assert "Structural Anchors" in html, (
            "confirmed_link findings must appear in a separate Structural Anchors section"
        )
        # void_link defect must appear in the main critic table
        assert "void_link" in html or "void link" in html.lower(), (
            "void_link finding must appear in the main critic defects table"
        )

    @pytest.mark.plans(3)
    def test_absence_table_renders_acquire_from_column(self):
        """Absence table includes Acquire from column when expected_source_genre is set."""
        result = _make_process_result()
        result.absence = AbsenceResult(
            evaluations=[
                AbsenceEvaluation(
                    hypothesis_id="h1",
                    prediction_id="pred_h1_01",
                    missing_evidence="Correspondence showing fiscal negotiations",
                    reasoning="Private correspondence would document negotiating positions.",
                    severity="damaging",
                    would_be_extractable=True,
                    expected_source_genre="primary_document",
                    expected_source_location="Archives nationales, Série AF III (Executive papers)",
                ),
            ]
        )
        html = generate_report(result)
        assert "Acquire from" in html, (
            "Absence table must include Acquire from column when expected_source_genre is set"
        )
        assert "primary_document" in html or "primary document" in html.lower(), (
            "Absence table must display the expected_source_genre value"
        )


class TestFromResultProvenance:
    def test_from_result_rejects_missing_source_hash(self):
        with pytest.raises(ValueError, match="no source_text_sha256"):
            run_pipeline(
                "new text",
                from_result=_make_process_result(),
                verbose=False,
            )

    def test_from_result_rejects_mismatched_source_hash(self):
        with pytest.raises(ValueError, match="does not match"):
            run_pipeline(
                "new text",
                from_result=_make_process_result(_source_text_sha256("old text")),
                verbose=False,
            )

    @pytest.mark.plans(3)
    def test_from_result_rejects_fresh_source_packet(self):
        text = " ".join(["substantive"] * 400)
        with pytest.raises(ValueError, match="cannot be combined"):
            run_pipeline(
                text,
                from_result=_make_process_result(_source_text_sha256(text)),
                source_packet=_make_source_packet(),
                verbose=False,
            )

    def test_from_result_rejects_frozen_hypotheses(self):
        text = " ".join(["substantive"] * 400)
        with pytest.raises(ValueError, match="frozen hypotheses cannot be combined"):
            run_pipeline(
                text,
                from_result=_make_process_result(_source_text_sha256(text)),
                frozen_hypothesis_space=_make_hypothesis_space(),
                verbose=False,
            )


class TestVectorCompleteness:
    """run_test must fail loud on incomplete / malformed likelihood matrices."""

    def _run_with(self, testing):
        from pt import pass_test
        with patch.object(pass_test, "call_llm", side_effect=lambda *a, **k: testing):
            return pass_test.run_test(
                _make_extraction(),
                _make_hypothesis_space(),
                _make_adequate_partition(),
            )

    def test_matrix_batch_size_is_bounded_by_likelihood_cells(self):
        from pt import pass_test

        with (
            patch.object(pass_test, "TEST_MATRIX_CHUNK_SIZE", 30),
            patch.object(pass_test, "TEST_MATRIX_MAX_CELLS", 60),
        ):
            assert pass_test._matrix_batch_size(2) == 30
            assert pass_test._matrix_batch_size(3) == 20
            assert pass_test._matrix_batch_size(4) == 15

    def test_rejects_missing_hypothesis_in_vector(self):
        # One item's vector covers only h1, not {h1, h2}.
        good = _make_testing()
        good.evidence_likelihoods[0].hypothesis_likelihoods = [
            HypothesisLikelihood(hypothesis_id="h1", relative_likelihood=1.0, diagnostic_type="hoop")
        ]
        with pytest.raises(ValueError, match="expected exactly"):
            self._run_with(good)

    def test_rejects_missing_evidence_item(self):
        good = _make_testing()
        good.evidence_likelihoods = good.evidence_likelihoods[:3]  # drop one of 4
        with pytest.raises(ValueError, match="coverage mismatch"):
            self._run_with(good)

    def test_rejects_missing_prediction_classification(self):
        incomplete = _make_testing()
        incomplete.prediction_classifications.pop()
        with pytest.raises(ValueError, match="prediction classification coverage mismatch"):
            self._run_with(incomplete)

    def test_accepts_complete_matrix(self):
        result = self._run_with(_make_testing())
        assert len(result.evidence_likelihoods) == 4

    def test_llm_schema_enumerates_exact_evidence_and_hypothesis_ids(self):
        from pt import pass_test
        captured = {}

        def fake_call_llm(prompt, response_model, **kwargs):
            captured["schema"] = response_model.model_json_schema()
            return _make_testing()

        with patch.object(pass_test, "call_llm", side_effect=fake_call_llm):
            pass_test.run_test(
                _make_extraction(),
                _make_hypothesis_space(),
                _make_adequate_partition(),
            )

        schema_json = str(captured["schema"])
        assert "'enum': ['evi_debt', 'evi_tax_revolt', 'evi_elite_plot', 'evi_historian_claim']" in schema_json
        assert "'enum': ['h1', 'h2']" in schema_json

    def test_large_matrix_is_batched_and_recomposed_with_corpus_lineage(self):
        from pt import pass_test

        complete = _make_testing()
        calls: list[tuple[str, str]] = []

        def fake_call_llm(prompt, response_model, **kwargs):
            task = kwargs["task"]
            trace_id = kwargs["trace_id"]
            calls.append((task, trace_id))
            if task == "process_tracing.test.matrix":
                batch_index = len(
                    [call for call in calls if call[0] == "process_tracing.test.matrix"]
                )
                rows = (
                    complete.evidence_likelihoods[:2]
                    if batch_index == 1
                    else complete.evidence_likelihoods[2:]
                )
                return response_model.model_validate(
                    {"evidence_likelihoods": [row.model_dump() for row in rows]}
                )
            assert task == "process_tracing.test.lineage"
            return response_model.model_validate(
                {
                    "dependence_groups": [],
                    "prediction_classifications": [
                        item.model_dump()
                        for item in complete.prediction_classifications
                    ],
                }
            )

        with (
            patch.object(pass_test, "TEST_MATRIX_CHUNK_SIZE", 2),
            patch.object(pass_test, "call_llm", side_effect=fake_call_llm),
        ):
            result = pass_test.run_test(
                _make_extraction(),
                _make_hypothesis_space(),
                _make_adequate_partition(),
                trace_id="chunk-fixture",
            )

        assert [item.evidence_id for item in result.evidence_likelihoods] == [
            "evi_debt",
            "evi_tax_revolt",
            "evi_elite_plot",
            "evi_historian_claim",
        ]
        assert len(result.prediction_classifications) == 4
        assert calls == [
            ("process_tracing.test.matrix", "chunk-fixture-matrix01"),
            ("process_tracing.test.matrix", "chunk-fixture-matrix02"),
            ("process_tracing.test.lineage", "chunk-fixture-lineage"),
        ]

    def test_chunked_lineage_drops_groups_when_all_evidence_is_excluded(self):
        from pt import pass_test

        extraction = _make_extraction()
        hypothesis_space = _make_hypothesis_space()
        all_evidence_ids = [item.id for item in extraction.evidence]
        for hypothesis in hypothesis_space.hypotheses:
            hypothesis.generation_evidence_ids = all_evidence_ids
        complete = _make_testing()
        calls: list[str] = []

        def fake_call_llm(prompt, response_model, **kwargs):
            task = kwargs["task"]
            calls.append(task)
            if task == "process_tracing.test.matrix":
                matrix_call = calls.count("process_tracing.test.matrix")
                rows = (
                    complete.evidence_likelihoods[:2]
                    if matrix_call == 1
                    else complete.evidence_likelihoods[2:]
                )
                return response_model.model_validate(
                    {"evidence_likelihoods": [row.model_dump() for row in rows]}
                )
            return response_model.model_validate(
                {
                    "dependence_groups": [
                        {
                            "group_id": "event_all_excluded",
                            "level": "event",
                            "evidence_ids": all_evidence_ids,
                            "reason": "The items narrate one bounded event sequence.",
                            "dependence_strength": 0.8,
                        }
                    ],
                    "prediction_classifications": [
                        item.model_dump()
                        for item in complete.prediction_classifications
                    ],
                }
            )

        with (
            patch.object(pass_test, "TEST_MATRIX_CHUNK_SIZE", 2),
            patch.object(pass_test, "call_llm", side_effect=fake_call_llm),
        ):
            result = pass_test.run_test(
                extraction,
                hypothesis_space,
                _make_adequate_partition(),
                trace_id="all-excluded-chunk-fixture",
            )

        assert calls == [
            "process_tracing.test.matrix",
            "process_tracing.test.matrix",
            "process_tracing.test.lineage",
        ]
        assert result.dependence_model is not None
        assert result.dependence_model.groups == []
        assert {item.evidence_id for item in result.evidence_exclusions} == set(
            all_evidence_ids
        )

    def test_unlinked_discrimination_is_preserved_for_semantic_audit(self):
        from pt.pass_test import require_prediction_lineage_integrity

        testing = _make_testing()
        row = testing.evidence_likelihoods[0]
        row.prediction_links = []
        before = [cell.relative_likelihood for cell in row.hypothesis_likelihoods]

        validated = require_prediction_lineage_integrity(
            testing,
            _make_hypothesis_space(),
            _make_adequate_partition(),
        )

        after = [cell.relative_likelihood for cell in row.hypothesis_likelihoods]
        assert validated is testing
        assert after == before
        assert max(after) / min(after) >= 2.0

    def test_rejects_cluster_with_unknown_evidence(self):
        from pt.schemas import EvidenceCluster
        t = _make_testing()
        t.dependence_clusters = [EvidenceCluster(evidence_ids=["evi_debt", "evi_ghost"], reason="x")]
        with pytest.raises(ValueError, match="unknown evidence"):
            self._run_with(t)

    def test_rejects_cluster_with_one_member(self):
        from pt.schemas import EvidenceCluster
        t = _make_testing()
        t.dependence_clusters = [EvidenceCluster(evidence_ids=["evi_debt", "evi_debt"], reason="x")]
        with pytest.raises(ValueError, match=">=2 distinct"):
            self._run_with(t)

    def test_rejects_overlapping_clusters(self):
        from pt.schemas import EvidenceCluster
        t = _make_testing()
        t.dependence_clusters = [
            EvidenceCluster(evidence_ids=["evi_debt", "evi_tax_revolt"], reason="x"),
            EvidenceCluster(evidence_ids=["evi_tax_revolt", "evi_elite_plot"], reason="y"),
        ]
        with pytest.raises(ValueError, match="multiple dependence clusters"):
            self._run_with(t)

    def test_repairs_overlapping_clusters_once_with_validation_feedback(self):
        from pt import pass_test
        from pt.schemas import EvidenceCluster

        bad = _make_testing()
        bad.dependence_clusters = [
            EvidenceCluster(evidence_ids=["evi_debt", "evi_tax_revolt"], reason="x"),
            EvidenceCluster(evidence_ids=["evi_tax_revolt", "evi_elite_plot"], reason="y"),
        ]
        repaired = _make_testing()
        repaired.dependence_clusters = [
            EvidenceCluster(evidence_ids=["evi_debt", "evi_tax_revolt"], reason="x"),
            EvidenceCluster(evidence_ids=["evi_elite_plot", "evi_historian_claim"], reason="y"),
        ]
        prompts: list[str] = []

        def fake_call_llm(prompt, response_model, **kwargs):
            prompts.append(prompt)
            return bad if len(prompts) == 1 else repaired

        with patch.object(pass_test, "call_llm", side_effect=fake_call_llm):
            result = pass_test.run_test(
                _make_extraction(),
                _make_hypothesis_space(),
                _make_adequate_partition(),
            )

        assert len(prompts) == 2
        assert "Validation repair required" in prompts[1]
        assert "evidence in multiple dependence clusters" in prompts[1]
        assert len(result.dependence_clusters) == 1
        assert result.evidence_exclusions[0].evidence_id == "evi_historian_claim"

    def test_deterministically_removes_excluded_hierarchy_members(self):
        from pt import pass_test

        base = _make_testing()
        prompts: list[str] = []

        def fake_call_llm(prompt, response_model, **kwargs):
            prompts.append(prompt)
            groups = [
                {
                    "group_id": "claim_excluded",
                    "level": "claim",
                    "evidence_ids": ["evi_historian_claim", "evi_debt"],
                    "reason": "The historian repeats the fiscal claim.",
                    "dependence_strength": 0.9,
                }
            ]
            return response_model.model_validate(
                {
                    "evidence_likelihoods": [
                        item.model_dump() for item in base.evidence_likelihoods
                    ],
                    "dependence_clusters": [],
                    "dependence_groups": groups,
                    "prediction_classifications": [
                        item.model_dump() for item in base.prediction_classifications
                    ],
                }
            )

        with patch.object(pass_test, "call_llm", side_effect=fake_call_llm):
            result = pass_test.run_test(
                _make_extraction(),
                _make_hypothesis_space(),
                _make_adequate_partition(),
            )

        assert len(prompts) == 1
        assert result.dependence_model is not None
        assert result.dependence_model.groups == []
        assert result.evidence_exclusions[0].evidence_id == "evi_historian_claim"

    def test_cached_hierarchy_cannot_reintroduce_excluded_evidence(self):
        from pt.pass_test import require_evidence_exclusion_integrity

        hypothesis_space = _make_hypothesis_space()
        testing = _apply_evidence_exclusions(
            _make_testing(),
            hypothesis_space,
            [],
        )
        testing.dependence_model = TraceDependenceModel(
            groups=[
                TraceDependenceGroup(
                    group_id="claim_invalid",
                    level="claim",
                    evidence_ids=["evi_historian_claim", "evi_debt"],
                    reason="The cached group improperly restores excluded evidence.",
                    dependence_strength=0.9,
                )
            ]
        )

        with pytest.raises(
            ValueError,
            match="excluded evidence remains in dependence structures",
        ):
            require_evidence_exclusion_integrity(
                testing,
                hypothesis_space,
                [],
            )

    def test_accepts_valid_cluster(self):
        from pt.schemas import EvidenceCluster
        t = _make_testing()
        t.dependence_clusters = [EvidenceCluster(evidence_ids=["evi_debt", "evi_tax_revolt"], reason="x")]
        result = self._run_with(t)
        assert len(result.dependence_clusters) == 1


class TestCorpusConditionalGrading:
    def _integrity_valid_indeterminate_result(self) -> ProcessTracingResult:
        from pt.pass_hypothesize import build_hypothesis_generation_view

        extraction = _with_source_span_catalog(_make_extraction())
        hypothesis_space = _make_hypothesis_space()
        for hypothesis in hypothesis_space.hypotheses:
            hypothesis.source = "generated"
            hypothesis.generation_evidence_ids = []
        inference_design = InferenceDesign(
            mode="theory_first",
            theory_material_sha256=hashlib.sha256(
                b"Pre-specified rival theories for the fixture."
            ).hexdigest(),
            rationale="Rivals were pre-specified for this fixture.",
        )
        generation_view = build_hypothesis_generation_view(
            extraction,
            inference_design,
        )
        testing = _make_testing()
        for item in testing.evidence_likelihoods:
            for cell in item.hypothesis_likelihoods:
                cell.relative_likelihood = 1.0
                cell.diagnostic_type = "straw_in_the_wind"
        testing = _apply_evidence_exclusions(testing, hypothesis_space, [])
        bayesian = run_bayesian_update(testing, ["h1", "h2"])
        synthesis = _make_synthesis()
        for verdict in synthesis.verdicts:
            verdict.status = "indeterminate"
            verdict.reasoning = "The accepted corpus does not discriminate this rival decisively."
            verdict.posterior_robustness = next(
                posterior.robustness
                for posterior in bayesian.posteriors
                if posterior.hypothesis_id == verdict.hypothesis_id
            )
        synthesis.comparative_analysis = "The accepted corpus leaves the rival comparison indeterminate."
        synthesis.analytical_narrative = (
            "Given the accepted corpus, neither rival has diagnostic support over the other."
        )
        synthesis.rank_stability = "not_assessed"
        partition_audit = _make_adequate_partition()
        discriminator_resolution = _make_accepted_discriminator_resolution(
            extraction,
            hypothesis_space,
            testing,
            partition_audit,
        )
        return ProcessTracingResult(
            extraction=extraction,
            hypothesis_space=hypothesis_space,
            inference_design=inference_design,
            hypothesis_generation_view=generation_view,
            inference_status="confirmatory_eligible_theory_first",
            prior_specification=PriorSpecification.uniform(["h1", "h2"]),
            partition_audit=partition_audit,
            partition_resolution=PartitionResolution(
                status="accepted",
                attempts=[
                    PartitionAttempt(
                        attempt=1,
                        action="fixture_audit",
                        hypothesis_space=hypothesis_space,
                        audit=partition_audit,
                    )
                ],
                final_audit=partition_audit,
            ),
            discriminator_audit_resolution=discriminator_resolution,
            testing=testing,
            absence=AbsenceResult(evaluations=[]),
            bayesian=bayesian,
            synthesis=synthesis,
        )

    def test_missing_integrity_metadata_hard_caps_given_corpus_grade(self):
        from scripts.audit_result_quality import audit_result

        result = _make_process_result()
        audit = audit_result(result, generate_report(result))

        methodology = audit["categories"]["methodology_integrity"]
        assert methodology["core_ok"] is False
        assert audit["conditional_cap"] == 59
        assert audit["conditional_grade"] == "F"

    def test_honest_indeterminate_result_can_clear_automated_readiness(self):
        from scripts.audit_result_quality import audit_result

        result = self._integrity_valid_indeterminate_result()
        audit = audit_result(result, generate_report(result), focal_year_override=1799)

        assert audit["categories"]["methodology_integrity"]["core_ok"] is True
        assert audit["categories"]["methodology_integrity"]["points"] == 15
        assert audit["categories"]["methodology_integrity"]["max"] == 15
        assert audit["analysis_readiness_score"] == 100
        assert "experimental layer has no unique leading hypothesis" in generate_report(result).lower()
        assert audit["categories"]["report_usability_and_safety"][
            "support_edges_expected"
        ] is False
        assert audit["independent_academic_argument_grade"] == "not_assessed"
        assert audit["historical_truth"] == "not_assessed"
        assert audit["conditional_caps"] == []
        assert audit["evidence_development_recommendations"]

    def test_weak_ordinal_leader_cannot_be_labeled_supported(self):
        from scripts.audit_result_quality import audit_result

        result = self._integrity_valid_indeterminate_result()
        leader = result.bayesian.ranking[0]
        verdict = next(
            item for item in result.synthesis.verdicts if item.hypothesis_id == leader
        )
        verdict.status = "supported"

        audit = audit_result(result, generate_report(result), focal_year_override=1799)

        assert audit["categories"]["methodology_integrity"]["synthesis_calibration"] is False
        assert any(
            "deterministic calibration requires indeterminate" in issue
            for issue in audit["categories"]["methodology_integrity"]["issues"]
        )
        assert audit["conditional_grade"] == "F"


class TestExecutiveSummary:
    """Slice 4 + truth-in-labeling: the headline surfaces a support interval and
    stability flags, framed as comparative support (not absolute probability)."""

    def _result(self):
        testing = _make_testing()
        return ProcessTracingResult(
            extraction=_make_extraction(),
            hypothesis_space=_make_hypothesis_space(),
            testing=testing,
            absence=AbsenceResult(evaluations=[]),
            bayesian=run_bayesian_update(testing, ["h1", "h2"]),
            synthesis=_make_synthesis(),
            inference_status="confirmatory_eligible_theory_first",
        )

    def test_no_absolute_probability_overclaim(self):
        html = generate_report(self._result())
        assert "Posterior probability after Bayesian updating" not in html
        assert "comparative support" in html.lower()

    def test_comparative_support_caveat(self):
        html = " ".join(generate_report(self._result()).split()).lower()
        assert "comparative support" in html
        assert "not absolute probabilities of truth" in html

    def test_equal_support_is_rendered_as_indeterminate_without_a_winner(self):
        result = self._result()
        result.testing = TestingResult(evidence_likelihoods=[])
        result.bayesian = run_bayesian_update(
            TestingResult(evidence_likelihoods=[]), ["h1", "h2"]
        )
        result.synthesis.rank_stability = "not_assessed"

        html = generate_report(result)

        assert "Numerical conclusion withheld from the MVP headline" in html
        assert "experimental layer has no unique leading hypothesis" in html
        assert "Secondary rank-1 hypothesis" not in html
        assert "advanced diagnostics remain inspectable below" in html
        assert "leader-specific sensitivity not assessed because the lead is tied" in html

    def test_support_interval_and_stability_surfaced(self):
        html = generate_report(self._result())
        assert "range " in html  # support interval badge
        assert ("robust to prior" in html) or ("prior-sensitive" in html)

    def test_overconfidence_banner_on_degenerate_fragile_posterior(self):
        # Many weakly-pro-h1 items -> near-1.0 support, fragile -> warning banner.
        items = [_ev_like(f"e{i}", h1=2.0, h2=1.0, relevance=0.9) for i in range(20)]
        testing = TestingResult(evidence_likelihoods=items)
        result = ProcessTracingResult(
            extraction=_make_extraction(),
            hypothesis_space=_make_hypothesis_space(),
            testing=testing,
            absence=AbsenceResult(evaluations=[]),
            bayesian=run_bayesian_update(testing, ["h1", "h2"]),
            synthesis=_make_synthesis(),
            inference_status="confirmatory_eligible_theory_first",
        )
        assert result.bayesian.posteriors[0].final_posterior > 0.99
        assert "Likely overconfident" in generate_report(result)

    def test_no_overconfidence_banner_on_normal_result(self):
        assert "Likely overconfident" not in generate_report(self._result())

    def test_reviewed_mechanism_supersedes_preliminary_extraction_summary(self):
        result = self._result()
        result.extraction.summary = "Unsupported loaded account from early extraction."
        result.mechanism_trace = _make_mechanism_trace()

        html = generate_report(result)

        assert "Unsupported loaded account from early extraction." not in html
        assert "reviewed temporal account above is the authoritative summary" in html

    def test_exploratory_report_publishes_appraisal_without_comparative_readout(self):
        result = self._result()
        result.inference_status = "exploratory_post_selection"

        html = generate_report(result)

        assert "Exploratory appraisal" in html
        assert "Candidate Explanations" in html
        assert "without a rank, normalized support percentage, or verdict" in html
        assert "Hypothesis Comparison" not in html
        assert "Robustness &amp; Sensitivity Analysis" not in html
        assert "Bayesian Update Summary" not in html
        assert "Inference unavailable" in html


class TestAuditSynthesisCalibration:
    """Verdict contracts and contextual narrative-review boundaries."""

    def _fragile_result(self, narrative: str) -> ProcessTracingResult:
        """Build a result where h1 wins but robustness=fragile (many weak items)."""
        items = [_ev_like(f"e{i}", h1=2.0, h2=1.0, relevance=0.9) for i in range(12)]
        testing = TestingResult(evidence_likelihoods=items)
        bayesian = run_bayesian_update(testing, ["h1", "h2"])
        synthesis = SynthesisResult(
            verdicts=[
                HypothesisVerdict(
                    hypothesis_id="h1", status="supported",
                    key_evidence_for=["e0"], key_evidence_against=[],
                    reasoning="Many weak items favor h1.",
                    steelman="Pattern is clear despite fragility.",
                    posterior_robustness="fragile",
                ),
                HypothesisVerdict(
                    hypothesis_id="h2", status="weakened",
                    key_evidence_for=[], key_evidence_against=["e0"],
                    reasoning="H2 is outweighed.", steelman="Has some merit.",
                    posterior_robustness="fragile",
                ),
            ],
            comparative_analysis="H1 leads via many weak items.",
            analytical_narrative=narrative,
            limitations=["Fragile result"], suggested_further_tests=[],
        )
        return ProcessTracingResult(
            extraction=_make_extraction(), hypothesis_space=_make_hypothesis_space(),
            testing=testing, absence=AbsenceResult(evaluations=[]),
            bayesian=bayesian, synthesis=synthesis,
        )

    def test_negated_certainty_word_is_not_keyword_scored(self):
        from scripts.audit_result_quality import audit_result

        result = self._fragile_result(
            "The failed prediction weakens the expectation that a conspiracy proves civilian control."
        )
        category = audit_result(result, generate_report(result))[
            "categories"
        ]["comparative_support_discipline"]

        assert category["overclaim_issues"] == []
        assert category["narrative_semantic_review"] == (
            "contextual trace review; not keyword-scored"
        )

    def test_verdict_calibration_flags_strongly_supported_below_strong_floor(self):
        from scripts.audit_result_quality import _verdict_calibration_issues
        # Two items weakly favoring h2 → h1 posterior ~0.30 (above 0.10, below 0.50 threshold).
        testing = TestingResult(
            evidence_likelihoods=[
                _ev_like("e0", h1=0.3, h2=0.7, relevance=0.9),
                _ev_like("e1", h1=0.3, h2=0.7, relevance=0.9),
            ]
        )
        bayesian = run_bayesian_update(testing, ["h1", "h2"])
        h1_post = next(p.final_posterior for p in bayesian.posteriors if p.hypothesis_id == "h1")
        assert 0.10 <= h1_post < 0.50, f"Expected h1 posterior in (0.10, 0.50), got {h1_post:.3f}"
        synthesis = SynthesisResult(
            verdicts=[
                HypothesisVerdict(
                    hypothesis_id="h1", status="strongly_supported",  # overclaim
                    key_evidence_for=[], key_evidence_against=["e0"],
                    reasoning="Overclaiming verdict.", steelman="Has some merit.",
                    posterior_robustness="fragile",
                ),
                HypothesisVerdict(
                    hypothesis_id="h2", status="supported",
                    key_evidence_for=["e0"], key_evidence_against=[],
                    reasoning="Supported.", steelman="Clear.", posterior_robustness="fragile",
                ),
            ],
            comparative_analysis="H2 leads.", analytical_narrative="H1 is strongly supported.",
            limitations=[], suggested_further_tests=[],
        )
        result = ProcessTracingResult(
            extraction=_make_extraction(), hypothesis_space=_make_hypothesis_space(),
            testing=testing, absence=AbsenceResult(evaluations=[]),
            bayesian=bayesian, synthesis=synthesis,
        )
        issues = _verdict_calibration_issues(result)
        assert any("strongly_supported" in issue for issue in issues), (
            f"Expected strongly_supported calibration issue for h1 with posterior {h1_post:.3f}; got: {issues}"
        )

    def test_audit_deducts_for_structurally_miscalibrated_verdict(self):
        from scripts.audit_result_quality import audit_result

        result = self._fragile_result("The leading rival has comparative support.")
        result.synthesis.verdicts[0].status = "strongly_supported"
        html = generate_report(result)
        audit = audit_result(result, html)
        cs = audit["categories"]["comparative_support_discipline"]
        assert cs["verdict_issues"]
        assert cs["points"] < cs["max"]
        assert cs["recommendations"]


class TestPartitionAuditReport:
    """Partition audit section visibility in HTML report and audit score effects."""

    def _needs_review_partition(self):
        from pt.schemas import PartitionAudit, RivalPairAudit
        return PartitionAudit(
            research_question_adequate=True,
            rival_pairs=[
                RivalPairAudit(
                    h1_id="h1", h2_id="h2",
                    overlap_concern=True, complementary_concern=False, absorptive_concern=False,
                    discriminator_count=0,
                    concern_detail="Both hypotheses predict the same evidence patterns.",
                )
            ],
            hypotheses_flagged=["h2"],
            overall_quality="needs_review",
            summary="H1 and H2 are not genuine rivals.",
        )

    def _result_with_partition(self, audit):
        result = _make_process_result()
        result.partition_audit = audit
        return result

    def test_partition_section_present_when_audit_exists(self):
        """Report contains partition audit card when partition_audit is set."""
        result = self._result_with_partition(_make_adequate_partition())
        html = generate_report(result)
        assert "hypothesis partition audit" in html.lower()

    def test_partition_section_absent_when_no_audit(self):
        """Report does not contain partition card when partition_audit is None."""
        result = _make_process_result()
        assert result.partition_audit is None
        html = generate_report(result)
        # Card heading is absent; '#partitionBody' appears in expand-all JS list regardless
        assert "hypothesis partition audit" not in html.lower()

    def test_partition_adequate_shows_success_badge(self):
        """Adequate partition shows green badge, no alert."""
        result = self._result_with_partition(_make_adequate_partition())
        html = generate_report(result)
        assert "Adequate" in html
        assert "Partition concerns detected" not in html

    def test_report_exposes_prediction_contract_and_discriminator_lineage(self):
        from pt.pass_diagnostic import compute_diagnostic_matrix

        audit = _make_adequate_partition()
        result = self._result_with_partition(audit)
        result.diagnostic_matrix = compute_diagnostic_matrix(
            result.testing,
            result.hypothesis_space,
            audit,
        )

        html = generate_report(result)

        assert "Accepted prediction lineage" in html
        assert "pred_h1_01" in html
        assert "pred_h2_01" in html
        assert "Prediction lineage:" in html

    def test_report_exposes_independent_exact_quote_audit_and_attempt_lineage(self):
        partition = _make_adequate_partition()
        result = self._result_with_partition(partition)
        result.discriminator_audit_resolution = _make_accepted_discriminator_resolution(
            result.extraction,
            result.hypothesis_space,
            result.testing,
            partition,
        )

        html = generate_report(result)
        first_candidate = (
            result.discriminator_audit_resolution.final_audit.candidates[0]
        )

        assert "Independent Discriminator Audit" in html
        assert "Exact corpus quote" in html
        assert first_candidate.evidence_source_text in html
        assert (first_candidate.source_span_id or "legacy span") in html
        assert "mock-independent-auditor" in html
        assert "Audit and Re-elicitation Lineage" in html
        assert first_candidate.candidate_id in html
        assert (
            result.discriminator_audit_resolution.final_audit.testing_sha256[:12]
            in html
        )

    def test_report_distinguishes_final_empty_candidates_from_prior_rejections(self):
        partition = _make_adequate_partition()
        result = self._result_with_partition(partition)
        initial = _make_accepted_discriminator_resolution(
            result.extraction,
            result.hypothesis_space,
            result.testing,
            partition,
        )
        final_audit = DiscriminatorAudit(
            testing_sha256="f" * 64,
            candidates=[],
            judgments=[],
            reviewer_model="mock-independent-auditor",
            summary="No final candidates.",
        )
        result.discriminator_audit_resolution = DiscriminatorAuditResolution(
            status="accepted",
            attempts=[
                *initial.attempts,
                DiscriminatorAuditAttempt(
                    attempt=2,
                    action="pass3_reelicitation_1",
                    testing_sha256=final_audit.testing_sha256,
                    audit=final_audit,
                ),
            ],
            final_audit=final_audit,
        )

        html = generate_report(result)

        assert "Earlier candidate judgments are preserved in the lineage below" in html
        assert "no candidate-level semantic judgment" not in html

    def test_partition_needs_review_shows_danger_badge(self):
        """needs_review partition shows danger badge and alert text."""
        result = self._result_with_partition(self._needs_review_partition())
        html = generate_report(result)
        normalized = " ".join(html.lower().split())
        assert "needs review" in normalized
        assert "partition concerns detected" in normalized
        assert "--partition-review" in html

    def test_pair_table_renders_concern_badges(self):
        """Overlap concern renders an Overlap badge in the pair table."""
        result = self._result_with_partition(self._needs_review_partition())
        html = generate_report(result)
        assert "Overlap" in html

    def test_audit_score_deducts_for_needs_review_not_visible(self):
        """Audit deducts from hypothesis_discrimination when partition needs_review and not in report."""
        from scripts.audit_result_quality import audit_result

        # Build a result with needs_review partition but NO report — simulate no partition section
        result = self._result_with_partition(self._needs_review_partition())
        # Generate report normally — partition section IS in report
        html_with_partition = generate_report(result)
        audit_with = audit_result(result, html_with_partition)

        # Also test with empty HTML (partition not visible)
        audit_without = audit_result(result, "<html>no partition here</html>")

        disc_with = audit_with["categories"]["hypothesis_discrimination"]
        disc_without = audit_without["categories"]["hypothesis_discrimination"]

        assert disc_with["partition_needs_review"] is True
        assert disc_without["partition_needs_review"] is True
        assert disc_with["partition_visible"] is True, "Report has partition section — should be visible"
        assert disc_without["partition_visible"] is False, "Empty HTML — partition not visible"
        assert disc_without["points"] < disc_with["points"], (
            "Deduction should apply when partition needs_review but not visible in report"
        )

    def test_audit_score_no_deduction_for_adequate_partition(self):
        """Audit does not deduct when partition quality is adequate."""
        from scripts.audit_result_quality import audit_result

        result = self._result_with_partition(_make_adequate_partition())
        html = generate_report(result)
        audit = audit_result(result, html)

        disc = audit["categories"]["hypothesis_discrimination"]
        assert disc["partition_needs_review"] is False
        assert disc["recommendations"] == [] or not any(
            "partition" in r.lower() for r in disc["recommendations"]
        )


class TestPartitionReviewCheckpoint:
    """Verify pipeline partition_review flag triggers review_fn at the right time.

    mock-ok: LLM boundaries are mocked; only the partition review callback logic is tested.
    """

    def _run_with_partition_audit(self, partition_audit, partition_review: bool, review_fn=None):
        """Run the pipeline with a mocked partition audit and optional review fn."""
        text = " ".join(["substantive"] * 400)
        with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_partition.call_llm", return_value=partition_audit), \
             patch("pt.pass_test.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
             patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm):
            return run_pipeline(
                text,
                verbose=False,
                partition_review=partition_review,
                partition_review_fn=review_fn,
                partition_repair_attempts=0,
            )

    def test_review_fn_called_when_needs_review_and_flag_set(self):
        """partition_review_fn is invoked when quality=needs_review and partition_review=True."""
        from pt.schemas import PartitionAudit, RivalPairAudit
        audit = PartitionAudit(
            research_question_adequate=True,
            rival_pairs=[
                RivalPairAudit(
                    h1_id="h1", h2_id="h2",
                    overlap_concern=True, complementary_concern=False, absorptive_concern=False,
                    discriminator_count=0, concern_detail="Overlap.",
                )
            ],
            hypotheses_flagged=["h2"],
            overall_quality="needs_review",
            summary="Overlap found.",
        )

        called_with = {}

        def fake_review(hypothesis_space, partition_audit, output_dir):
            called_with["called"] = True
            called_with["quality"] = partition_audit.overall_quality
            return hypothesis_space  # pass through unchanged

        with pytest.raises(ValueError, match="partition blocked"):
            self._run_with_partition_audit(audit, partition_review=True, review_fn=fake_review)

        assert called_with.get("called"), "partition_review_fn must be called when quality=needs_review"
        assert called_with["quality"] == "needs_review"

    def test_review_fn_not_called_when_adequate(self):
        """partition_review_fn is NOT called when quality=adequate, even with flag set."""
        called = []

        def fake_review(hypothesis_space, partition_audit, output_dir):
            called.append(True)
            return hypothesis_space

        self._run_with_partition_audit(
            _make_adequate_partition(), partition_review=True, review_fn=fake_review
        )

        assert called == [], "partition_review_fn must NOT be called when quality=adequate"

    def test_review_fn_not_called_when_flag_false(self):
        """partition_review_fn is NOT called when partition_review=False, even if needs_review."""
        from pt.schemas import PartitionAudit, RivalPairAudit
        audit = PartitionAudit(
            research_question_adequate=True,
            rival_pairs=[
                RivalPairAudit(
                    h1_id="h1", h2_id="h2",
                    overlap_concern=True, complementary_concern=False, absorptive_concern=False,
                    discriminator_count=0, concern_detail="Overlap.",
                )
            ],
            hypotheses_flagged=["h2"],
            overall_quality="needs_review",
            summary="Overlap found.",
        )
        called = []

        def fake_review(hypothesis_space, partition_audit, output_dir):
            called.append(True)
            return hypothesis_space

        with pytest.raises(ValueError, match="partition blocked"):
            self._run_with_partition_audit(audit, partition_review=False, review_fn=fake_review)

        assert called == [], "partition_review_fn must NOT be called when partition_review=False"


def test_reelicited_result_carries_the_raw_testing_its_final_audit_reviewed():
    """Regression (2026-09-25 live segmented E2E): after one Pass 3 re-elicitation
    the result stored the *initial* raw testing while the accepted audit was bound
    to the re-elicited one, so the persisted artifact failed its own integrity replay.
    """
    from pt.pass_discriminator_audit import require_discriminator_audit_integrity
    from pt.schemas import RejectedDiscriminatorJudgment

    initial = _make_testing()
    reelicited = _make_testing()
    reelicited.evidence_likelihoods[0].hypothesis_likelihoods[0].relative_likelihood = 0.5
    assert _testing_sha256(initial) != _testing_sha256(reelicited)
    audit_calls: list[str] = []

    # mock-ok: the independent auditor is an LLM boundary; the first review
    # rejects one candidate so the pipeline must re-elicit Pass 3 once.
    def audit(extraction, hypothesis_space, partition_audit, testing, **kwargs):
        audit_calls.append(_testing_sha256(testing))
        accepted = _mock_accepted_discriminator_audit(
            extraction, hypothesis_space, partition_audit, testing, **kwargs
        )
        if len(audit_calls) > 1:
            return accepted
        candidate = accepted.candidates[0]
        return accepted.model_copy(
            update={
                "judgments": [
                    RejectedDiscriminatorJudgment(
                        disposition="rejected",
                        candidate_id=candidate.candidate_id,
                        evidence_id=candidate.evidence_id,
                        h1_id=candidate.h1_id,
                        h2_id=candidate.h2_id,
                        basis="unsupported_assertion",
                        failure_class="counterfactual_not_identified",
                        reasoning="The quote does not identify the counterfactual.",
                        repair_instruction="Flatten this pair below 2x.",
                    ),
                    *accepted.judgments[1:],
                ]
            }
        )

    text = " ".join(["substantive"] * 400)
    with patch("pt.pass_extract.call_llm", side_effect=_mock_call_llm), \
         patch("pt.pass_hypothesize.call_llm", side_effect=_mock_call_llm), \
         patch("pt.pass_partition.call_llm", side_effect=_mock_call_llm), \
         patch("pt.pass_absence.call_llm", side_effect=_mock_call_llm), \
         patch("pt.pass_synthesize.call_llm", side_effect=_mock_call_llm), \
         patch("pt.pipeline.run_test", side_effect=[initial, reelicited]), \
         patch("pt.pipeline.run_discriminator_audit", side_effect=audit):
        result = run_pipeline(text, verbose=False, prediction_audit_attempts=1)

    resolution = result.discriminator_audit_resolution
    assert audit_calls == [_testing_sha256(initial), _testing_sha256(reelicited)]
    assert [attempt.testing_sha256 for attempt in resolution.attempts] == audit_calls
    assert _testing_sha256(result.testing) == resolution.final_audit.testing_sha256
    require_discriminator_audit_integrity(
        resolution,
        result.extraction,
        result.hypothesis_space,
        result.partition_audit,
        result.testing,
        inference_mode=result.inference_design.mode,
    )
