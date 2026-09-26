"""Contract tests for independently audited source-silence likelihoods."""

import pytest
from unittest.mock import patch

from pt.bayesian import run_bayesian_update
from pt.pass_absence_audit import (
    apply_accepted_source_silence,
    accepted_source_silence_likelihoods,
    require_source_silence_audit_integrity,
    run_source_silence_audit,
    source_silence_audit_context_sha256,
    source_silence_candidate_sha256,
    source_silence_source_scope_sha256,
    source_silence_testing_sha256,
)
from pt.schemas import (
    AbsenceResult,
    Evidence,
    ExtractionResult,
    SilenceHypothesisLikelihood,
    SourceSilenceAuditJudgment,
    SourceSilenceAuditResponse,
    SourceSilenceAuditResolution,
    SourceSilenceLikelihood,
    SourceSilenceOpportunity,
    TestingResult,
)

_EXTRACTION_SHA256 = "a" * 64
_SOURCE_SCOPE_CONTEXT = "Admitted source_a formal minutes observability contract."
_SOURCE_SCOPE_SHA256 = source_silence_source_scope_sha256(_SOURCE_SCOPE_CONTEXT)


def _candidate(*, state="source_silence", partial=None, opportunities=True):
    return SourceSilenceLikelihood(
        finding_id="absence_p1",
        hypothesis_id="h1",
        prediction_id="p1",
        missingness_state=state,
        query_evidence_ids_checked=["e1", "e2"],
        partial_observation_evidence_ids=partial or [],
        source_opportunities=(
            [
                SourceSilenceOpportunity(
                    source_id="source_a",
                    trace_if_true_observability=0.9,
                    false_assertion_probability=0.05,
                    reasoning="The admitted minutes systematically record formal votes.",
                )
            ]
            if opportunities
            else []
        ),
        hypothesis_likelihoods=[
            SilenceHypothesisLikelihood(
                hypothesis_id="h1",
                source_silence_probability=0.15,
                reasoning="The trace is strongly expected if h1 generated the outcome.",
            ),
            SilenceHypothesisLikelihood(
                hypothesis_id="h2",
                source_silence_probability=0.75,
                reasoning="The rival does not strongly predict this recorded trace.",
            ),
        ],
        dependence_group="formal-vote-trace:source_a",
    )


def _testing():
    return TestingResult(evidence_likelihoods=[], dependence_clusters=[])


def _extraction():
    return ExtractionResult(
        summary="Two extracted records checked for the predicted formal trace.",
        evidence=[
            Evidence(
                id=evidence_id,
                description=f"Observed record {evidence_id}",
                source_text=f"Source A observed record {evidence_id}.",
                source_id="source_a",
            )
            for evidence_id in ("e1", "e2")
        ],
    )


def _resolution(absence, *, accepted=True, state="source_silence"):
    testing = _testing()
    return SourceSilenceAuditResolution(
        candidate_sha256=source_silence_candidate_sha256(absence),
        testing_sha256=source_silence_testing_sha256(testing),
        extraction_sha256=_EXTRACTION_SHA256,
        source_scope_sha256=_SOURCE_SCOPE_SHA256,
        audit_context_sha256=source_silence_audit_context_sha256(
            absence,
            testing=testing,
            extraction_sha256=_EXTRACTION_SHA256,
            source_scope_sha256=_SOURCE_SCOPE_SHA256,
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=["e1", "e2"],
            source_ids=["source_a"],
        ),
        inference_mode="theory_first",
        hypothesis_ids=["h1", "h2"],
        evidence_ids=["e1", "e2"],
        admitted_source_ids=["source_a"],
        reviewer_model="independent-model",
        judgments=[
            SourceSilenceAuditJudgment(
                finding_id="absence_p1",
                accepted=accepted,
                missingness_state=state,
                query_complete=True,
                source_opportunity_supported=True,
                vector_direction_supported=True,
                vector_magnitude_supported=True,
                reasoning="The source opportunity and full rival vector are supported.",
            )
        ],
    )


def _require(absence, resolution):
    require_source_silence_audit_integrity(
        absence,
        resolution,
        testing=_testing(),
        extraction_sha256=_EXTRACTION_SHA256,
        source_scope_context=_SOURCE_SCOPE_CONTEXT,
        inference_mode="theory_first",
        hypothesis_ids=["h1", "h2"],
        evidence_ids=["e1", "e2"],
        source_ids=["source_a"],
    )


def test_accepted_source_silence_becomes_one_coherent_update_vector():
    absence = AbsenceResult(source_silence_likelihoods=[_candidate()])
    resolution = _resolution(absence)

    _require(absence, resolution)
    likelihoods = accepted_source_silence_likelihoods(absence, resolution)

    assert len(likelihoods) == 1
    assert likelihoods[0].evidence_id == "source_silence:absence_p1"
    assert {
        item.hypothesis_id: item.relative_likelihood
        for item in likelihoods[0].hypothesis_likelihoods
    } == {"h1": 0.15, "h2": 0.75}

    baseline = run_bayesian_update(
        TestingResult(evidence_likelihoods=[], dependence_clusters=[]),
        hypothesis_ids=["h1", "h2"],
    )
    with_silence = run_bayesian_update(
        TestingResult(evidence_likelihoods=likelihoods, dependence_clusters=[]),
        hypothesis_ids=["h1", "h2"],
    )
    baseline_h1 = next(
        item.final_posterior for item in baseline.posteriors if item.hypothesis_id == "h1"
    )
    silence_h1 = next(
        item.final_posterior for item in with_silence.posteriors if item.hypothesis_id == "h1"
    )
    assert baseline_h1 == pytest.approx(0.5)
    assert silence_h1 == pytest.approx(1 / 6, abs=1e-6)


def test_accepted_source_silence_joins_grounded_source_dependence_group():
    absence = AbsenceResult(source_silence_likelihoods=[_candidate()])
    resolution = _resolution(absence)

    adjusted = apply_accepted_source_silence(
        _testing(),
        _extraction(),
        absence,
        resolution,
    )

    assert adjusted.dependence_model is not None
    source_group = next(
        group
        for group in adjusted.dependence_model.groups
        if group.group_id == "source_source_a"
    )
    assert source_group.evidence_ids == [
        "e1",
        "e2",
        "source_silence:absence_p1",
    ]


@pytest.mark.parametrize(
    ("candidate", "state"),
    [
        (_candidate(state="absent_from_query"), "absent_from_query"),
        (_candidate(partial=["e1"]), "source_silence"),
        (_candidate(opportunities=False), "source_silence"),
    ],
)
def test_query_failure_partial_trace_and_missing_opportunity_cannot_update(
    candidate, state
):
    absence = AbsenceResult(source_silence_likelihoods=[candidate])
    with pytest.raises(ValueError, match="cannot be accepted"):
        _require(absence, _resolution(absence, state=state))


def test_stale_audit_cannot_authorize_a_changed_vector():
    absence = AbsenceResult(source_silence_likelihoods=[_candidate()])
    resolution = _resolution(absence)
    changed = absence.model_copy(deep=True)
    changed.source_silence_likelihoods[0].hypothesis_likelihoods[
        0
    ].source_silence_probability = 0.4

    with pytest.raises(ValueError, match="stale"):
        _require(changed, resolution)


def test_audit_cannot_authorize_changed_testing_or_inference_design():
    absence = AbsenceResult(source_silence_likelihoods=[_candidate()])
    resolution = _resolution(absence)
    changed_testing = _testing().model_copy(
        update={"semantic_audit_complete": True},
        deep=True,
    )

    with pytest.raises(ValueError, match="testing artifact"):
        require_source_silence_audit_integrity(
            absence,
            resolution,
            testing=changed_testing,
            extraction_sha256=_EXTRACTION_SHA256,
            source_scope_context=_SOURCE_SCOPE_CONTEXT,
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=["e1", "e2"],
            source_ids=["source_a"],
        )
    with pytest.raises(ValueError, match="audit context"):
        require_source_silence_audit_integrity(
            absence,
            resolution,
            testing=_testing(),
            extraction_sha256=_EXTRACTION_SHA256,
            source_scope_context=_SOURCE_SCOPE_CONTEXT,
            inference_mode="exploratory_full_corpus",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=["e1", "e2"],
            source_ids=["source_a"],
        )
    with pytest.raises(ValueError, match="corpus or source scope"):
        require_source_silence_audit_integrity(
            absence,
            resolution,
            testing=_testing(),
            extraction_sha256="b" * 64,
            source_scope_context=_SOURCE_SCOPE_CONTEXT,
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=["e1", "e2"],
            source_ids=["source_a"],
        )
    with pytest.raises(ValueError, match="corpus or source scope"):
        require_source_silence_audit_integrity(
            absence,
            resolution,
            testing=_testing(),
            extraction_sha256=_EXTRACTION_SHA256,
            source_scope_context="Changed source observability contract.",
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=["e1", "e2"],
            source_ids=["source_a"],
        )


def test_vector_must_cover_every_rival_exactly_once():
    candidate = _candidate()
    candidate.hypothesis_likelihoods.pop()
    absence = AbsenceResult(source_silence_likelihoods=[candidate])
    with pytest.raises(ValueError, match="complete rival"):
        _require(absence, _resolution(absence))


def test_accepted_silences_cannot_double_count_one_observation_channel():
    first = _candidate()
    second = _candidate().model_copy(
        update={"finding_id": "absence_p2", "prediction_id": "p2"},
        deep=True,
    )
    absence = AbsenceResult(source_silence_likelihoods=[first, second])
    resolution = SourceSilenceAuditResolution(
        candidate_sha256=source_silence_candidate_sha256(absence),
        testing_sha256=source_silence_testing_sha256(_testing()),
        extraction_sha256=_EXTRACTION_SHA256,
        source_scope_sha256=_SOURCE_SCOPE_SHA256,
        audit_context_sha256=source_silence_audit_context_sha256(
            absence,
            testing=_testing(),
            extraction_sha256=_EXTRACTION_SHA256,
            source_scope_sha256=_SOURCE_SCOPE_SHA256,
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=["e1", "e2"],
            source_ids=["source_a"],
        ),
        inference_mode="theory_first",
        hypothesis_ids=["h1", "h2"],
        evidence_ids=["e1", "e2"],
        admitted_source_ids=["source_a"],
        reviewer_model="independent-model",
        judgments=[
            SourceSilenceAuditJudgment(
                finding_id=candidate.finding_id,
                accepted=True,
                missingness_state="source_silence",
                query_complete=True,
                source_opportunity_supported=True,
                vector_direction_supported=True,
                vector_magnitude_supported=True,
                reasoning="The candidate is individually supported by the admitted source.",
            )
            for candidate in (first, second)
        ],
    )

    with pytest.raises(ValueError, match="joint source-silence likelihood"):
        _require(absence, resolution)


def test_audit_runtime_owns_hash_and_reviewer_lineage():
    absence = AbsenceResult(source_silence_likelihoods=[_candidate()])
    response = SourceSilenceAuditResponse(
        judgments=_resolution(absence).judgments
    )
    with patch("pt.pass_absence_audit.call_llm", return_value=response) as call:
        result = run_source_silence_audit(
            absence,
            testing=_testing(),
            extraction=_extraction(),
            source_scope_context=_SOURCE_SCOPE_CONTEXT,
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            source_ids=["source_a"],
            model="reviewer-route",
            trace_id="run/absence-audit",
        )

    assert result.candidate_sha256 == source_silence_candidate_sha256(absence)
    assert result.reviewer_model == "reviewer-route"
    rendered_prompt = call.call_args.args[0]
    assert _SOURCE_SCOPE_CONTEXT in rendered_prompt
    assert '"id": "e1"' in rendered_prompt
    assert "theory_first" in rendered_prompt
