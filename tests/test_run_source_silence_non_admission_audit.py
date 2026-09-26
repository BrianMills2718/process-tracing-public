"""Focused deterministic checks for Plan 033."""

import copy
import importlib.util
from pathlib import Path

import pytest
from pydantic import ValidationError

from pt.schemas import (
    SourceSilenceNonAdmissionAuditResponse,
    SourceSilenceNonAdmissionJudgment,
)

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.
pytestmark = requires_data_root


_SCRIPT = Path(__file__).parents[1] / "scripts/run_source_silence_non_admission_audit.py"
_SPEC = importlib.util.spec_from_file_location("plan033", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
audit = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(audit)


def test_loads_exact_frozen_population():
    cases = audit.load_frozen_cases(audit.PLAN032_ROOT)
    assert [case["case_id"] for case in cases] == list(audit.CASE_ORDER)
    assert sum(len(case["units"]) for case in cases) == 11
    assert all("would_be_extractable" not in unit for case in cases for unit in case["units"])


def test_review_transport_preserves_historical_prompt_when_safe():
    case = audit.load_frozen_cases(audit.PLAN032_ROOT)[0]
    expected = audit._render_review_prompt(case)

    observed = audit._review_prompt(case)

    assert observed == expected


def test_review_transport_deduplicates_exact_source_bodies_when_oversized():
    case = copy.deepcopy(audit.load_frozen_cases(audit.PLAN032_ROOT)[0])
    shared_text = "COMPLETE_SHARED_SOURCE_BODY " + ("Q" * 8_000)
    for item in case["evidence"]:
        item["source_text"] = shared_text
    compact = audit._render_review_prompt(case, bounded_transport=True)

    observed = audit._review_prompt(case, max_chars=len(compact))

    assert observed == compact
    assert observed.count(shared_text) == 1
    assert all(item["id"] in observed for item in case["evidence"])
    assert "Review-complete typed testing inventory" in observed
    assert "source_text_ref" in observed


def test_review_transport_fails_locally_if_compact_is_still_oversized():
    case = audit.load_frozen_cases(audit.PLAN032_ROOT)[0]

    with pytest.raises(ValueError, match="hierarchical review batching is required"):
        audit._review_prompt(case, max_chars=20)


def test_frozen_result_hash_drift_fails_before_review(tmp_path):
    with pytest.raises((FileNotFoundError, ValueError), match="hash mismatch|No such file"):
        audit.load_frozen_cases(tmp_path)


def test_missed_candidate_requires_complete_numerical_structure():
    with pytest.raises(ValidationError, match="numerical-candidate disposition"):
        SourceSilenceNonAdmissionJudgment(
            unit_id="case:h1:p1",
            missing_evidence_claim="No exact trace appears in the admitted record.",
            disposition="missed_candidate",
            qualitative_missing_trace_supported=True,
            target_trace_direct_and_observable=True,
            query_complete=True,
            query_evidence_registry_sha256="0" * 64,
            reasoning="This otherwise looks eligible but lacks the required source-bound vector.",
        )


def test_control_only_candidate_required_label_is_rejected_for_real_units():
    with pytest.raises(ValidationError, match="Input should be"):
        SourceSilenceNonAdmissionJudgment(
            unit_id="case:h1:p1",
            missing_evidence_claim="No exact trace appears in the admitted record.",
            disposition="candidate_required",
            qualitative_missing_trace_supported=True,
            target_trace_direct_and_observable=True,
            query_complete=True,
            query_evidence_registry_sha256="0" * 64,
            reasoning="A retained control label must never enter a real-case decision readout.",
        )


def test_real_case_judgment_validation_uses_packet_source_catalog():
    case = audit.load_frozen_cases(audit.PLAN032_ROOT)[0]
    registry_hash = audit.hashlib.sha256(
        audit.json.dumps(case["evidence"], sort_keys=True).encode()
    ).hexdigest()
    response = SourceSilenceNonAdmissionAuditResponse(
        judgments=[
            SourceSilenceNonAdmissionJudgment(
                unit_id=unit["unit_id"],
                missing_evidence_claim=unit["missing_evidence"],
                disposition="valid_qualitative_only",
                qualitative_missing_trace_supported=True,
                target_trace_direct_and_observable=False,
                query_complete=True,
                query_evidence_registry_sha256=registry_hash,
                reasoning="The exact admitted source scope does not support numerical source silence.",
            )
            for unit in case["units"]
        ]
    )
    audit.validate_judgments(response, case)


def test_missed_candidate_registry_hash_must_match_exact_case():
    case = audit.load_frozen_cases(audit.PLAN032_ROOT)[0]
    unit = case["units"][0]
    source_id = case["packet"].source_candidates[0].source_id
    hypothesis_ids = [item.id for item in case["result"].hypothesis_space.hypotheses]
    judgment = SourceSilenceNonAdmissionJudgment(
        unit_id=unit["unit_id"],
        missing_evidence_claim=unit["missing_evidence"],
        disposition="missed_candidate",
        qualitative_missing_trace_supported=True,
        target_trace_direct_and_observable=True,
        query_complete=True,
        query_evidence_registry_sha256="0" * 64,
        source_opportunities=[
            {
                "source_id": source_id,
                "trace_if_true_observability": 0.5,
                "false_assertion_probability": 0.1,
                "reasoning": "The admitted record was positioned to carry this exact trace.",
            }
        ],
        hypothesis_likelihoods=[
            {
                "hypothesis_id": hypothesis_id,
                "source_silence_probability": 0.5,
                "reasoning": "The source-production opportunity supports this bounded value.",
            }
            for hypothesis_id in hypothesis_ids
        ],
        dependence_group="exact_source_channel",
        reasoning="This complete candidate is deliberately bound to the wrong evidence registry.",
    )
    response = SourceSilenceNonAdmissionAuditResponse(
        judgments=[
            judgment,
            *[
                SourceSilenceNonAdmissionJudgment(
                    unit_id=item["unit_id"],
                    missing_evidence_claim=item["missing_evidence"],
                    disposition="valid_qualitative_only",
                    qualitative_missing_trace_supported=True,
                    target_trace_direct_and_observable=False,
                    query_complete=True,
                    query_evidence_registry_sha256="0" * 64,
                    reasoning="The admitted record does not support numerical source silence.",
                )
                for item in case["units"][1:]
            ],
        ]
    )
    with pytest.raises(ValueError, match="not bound to the full registry"):
        audit.validate_judgments(response, case)


def test_decision_rule_uses_final_dispositions():
    def judgment(disposition: str) -> SourceSilenceNonAdmissionJudgment:
        return SourceSilenceNonAdmissionJudgment(
            unit_id=f"case:h1:{disposition}",
            missing_evidence_claim="No exact trace appears in the admitted record.",
            disposition=disposition,
            qualitative_missing_trace_supported=True,
            target_trace_direct_and_observable=False,
            query_complete=True,
            query_evidence_registry_sha256="0" * 64,
            reasoning="The frozen source-production record supports this qualitative disposition.",
        )

    assert "valid_restraint" in audit.determine_outcome([judgment("valid_qualitative_only")])
    assert "unresolved" in audit.determine_outcome([judgment("borderline_requires_adjudication")])


def test_disposition_must_match_qualitative_missing_trace_support():
    with pytest.raises(ValidationError, match="requires a supported"):
        SourceSilenceNonAdmissionJudgment(
            unit_id="case:h1:p1",
            missing_evidence_claim="No exact trace appears in the admitted record.",
            disposition="valid_qualitative_only",
            qualitative_missing_trace_supported=False,
            target_trace_direct_and_observable=True,
            query_complete=True,
            query_evidence_registry_sha256="0" * 64,
            reasoning="The exact trace is positively observed, so the missing-trace claim is unsupported.",
        )
    invalid = SourceSilenceNonAdmissionJudgment(
        unit_id="case:h1:p1",
        missing_evidence_claim="No exact trace appears in the admitted record.",
        disposition="invalid_finding",
        qualitative_missing_trace_supported=False,
        target_trace_direct_and_observable=True,
        query_complete=True,
        query_evidence_registry_sha256="0" * 64,
        reasoning="The exact trace is positively observed, so the missing-trace claim is unsupported.",
    )
    assert "invalid_qualitative" in audit.determine_outcome([invalid])


def test_judgment_must_preserve_literal_missing_evidence_claim():
    case = audit.load_frozen_cases(audit.PLAN032_ROOT)[0]
    registry_hash = audit.hashlib.sha256(
        audit.json.dumps(case["evidence"], sort_keys=True).encode()
    ).hexdigest()
    response = SourceSilenceNonAdmissionAuditResponse(
        judgments=[
            SourceSilenceNonAdmissionJudgment(
                unit_id=unit["unit_id"],
                missing_evidence_claim=(
                    "A broader substitute claim." if index == 0 else unit["missing_evidence"]
                ),
                disposition="valid_qualitative_only",
                qualitative_missing_trace_supported=True,
                target_trace_direct_and_observable=False,
                query_complete=True,
                query_evidence_registry_sha256=registry_hash,
                reasoning="The literal missing-evidence proposition remains supported but non-numerical.",
            )
            for index, unit in enumerate(case["units"])
        ]
    )
    with pytest.raises(ValueError, match="changed the literal"):
        audit.validate_judgments(response, case)


def test_every_judgment_requires_complete_hash_bound_query():
    with pytest.raises(ValidationError, match="Input should be True"):
        SourceSilenceNonAdmissionJudgment(
            unit_id="case:h1:p1",
            missing_evidence_claim="No exact trace appears in the admitted record.",
            disposition="valid_qualitative_only",
            qualitative_missing_trace_supported=True,
            target_trace_direct_and_observable=False,
            query_complete=False,
            query_evidence_registry_sha256="0" * 64,
            reasoning="An incomplete query cannot support even a qualitative validity judgment.",
        )


def test_retained_controls_reproduce():
    controls = audit.validate_retained_controls(Path.home() / "projects/data/process_tracing")
    assert controls["positive"] == "candidate_required"
    assert controls["boundary"] == "valid_qualitative_only"


def test_semantic_controls_are_blinded_and_cover_sensitivity_and_restraint():
    controls = audit.load_semantic_controls(Path.home() / "projects/data/process_tracing")
    assert [item["expected_disposition"] for item in controls] == [
        "missed_candidate",
        "valid_qualitative_only",
    ]
    for control in controls:
        assert len(control["units"]) == 1
        assert "would_be_extractable" not in control["units"][0]
        assert "source_silence_likelihoods" not in control["units"][0]


def test_prompt_allows_expert_likelihood_elicitation_without_frequency_calibration():
    prompt = " ".join(audit.PROMPT.read_text(encoding="utf-8").split())
    assert "do not require pre-existing frequency calibration" in prompt
    assert "does not license numbers for an uncovered channel" in prompt
