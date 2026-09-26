"""Graduated severity for central-claim review.

These pin the behaviour the binary judge could not express: a middle band that
does not block, a shared tier vocabulary, and a claim resting on more than one
kind of support.
"""

from __future__ import annotations

from typing import get_args

import pytest
from pydantic import ValidationError

from pt.schemas import (
    ArtifactLocator,
    CentralClaimEntailment,
    CentralClaimEntailmentReview,
    CentralClaimSupport,
    ClaimSeverity,
    DERIVED_CLAIM_SEVERITIES,
    JudgedClaimSeverity,
    CentralClaimEntailmentForMechanism,
    CentralClaimEntailmentForSynthesis,
    NON_BLOCKING_CLAIM_SEVERITIES,
)

LEGACY_CLAIM = {
    "claim_id": "verdict_h1_c1",
    "target_id": "verdict_h1",
    "claim_text": "The civilian-revision account has favorable planning traces.",
    "source_field": "verdict_reasoning",
    "disposition": "entailed",
    "support_basis": "source_evidence",
    "evidence_ids": ["c01_evi_sieyes_stronger_executive_goal"],
    "reasoning": "The cited observations support the stated traces.",
}


def _claim(severity: str, supports=None, claim_id: str = "c1") -> CentralClaimEntailment:
    return CentralClaimEntailment(
        claim_id=claim_id,
        target_id="verdict_h1",
        claim_text="a claim of sufficient length",
        source_field="verdict_reasoning",
        severity=severity,
        supports=supports
        if supports is not None
        else [
            CentralClaimSupport(
                basis="source_evidence", covers="the whole claim", evidence_ids=["e1"]
            )
        ],
        reasoning="reasoning of sufficient length",
    )


# ---------------------------------------------------------------------------
# Shared vocabulary
# ---------------------------------------------------------------------------


def _pinned_severity_rubric() -> dict:
    """Read the severity rubric from the exact llm_client revision this repo pins.

    Reading the provisioned runtime rather than whatever `llm_client` happens to
    be importable is the point: it proves the tiers pt declares match the
    revision pt actually runs, so bumping the pin cannot silently desynchronise
    the two vocabularies.
    """
    import yaml

    from scripts.runtime.llm_client_runtime import provision_runtime

    runtime = provision_runtime()
    rubric_path = runtime / "rubrics" / "claim_verification_severity.yaml"
    if not rubric_path.is_file():
        pytest.skip(f"pinned llm_client revision has no severity rubric: {rubric_path}")
    return yaml.safe_load(rubric_path.read_text())


def test_tier_vocabulary_matches_the_pinned_llm_client_rubric():
    """pt declares the tiers locally; they must not drift from the shared rubric.

    `pt.schemas` cannot import the registry at definition time without pulling
    rubric IO into schema import, so the vocabulary is duplicated deliberately
    and reconciled here instead.
    """
    rubric = _pinned_severity_rubric()
    dimension = next(
        d for d in rubric["dimensions"] if d["name"] == "claim_severity"
    )
    assert [c["name"] for c in dimension["categories"]] == list(get_args(ClaimSeverity))


def test_non_blocking_band_matches_the_shared_rubric_scores():
    """pt's blocking split must agree with the shared rubric's severity scores.

    The shared primitive treats a tier scoring below 0.4 as blocking and
    everything at or above it as acceptable or merely repairable.
    """
    rubric = _pinned_severity_rubric()
    dimension = next(
        d for d in rubric["dimensions"] if d["name"] == "claim_severity"
    )
    for category in dimension["categories"]:
        shared_blocks = category["score"] < 0.4
        pt_blocks = category["name"] not in NON_BLOCKING_CLAIM_SEVERITIES
        assert pt_blocks == shared_blocks, category["name"]


# ---------------------------------------------------------------------------
# Gating
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "severity,blocks",
    [
        ("grounded", False),
        ("stylistic_gloss", False),
        ("unattributed_computed_claim", False),
        ("composite_claim", False),
        ("substantive_overstatement", True),
        ("fabricated", True),
    ],
)
def test_which_tiers_block_acceptance(severity, blocks):
    assert _claim(severity).blocks_acceptance is blocks


def test_stylistic_gloss_no_longer_blocks_a_review():
    """The regression this migration exists to fix.

    Under the binary judge, wording absent from the source — "substantial",
    "hostile" for a source reading "poorly received" — was `overstated` and
    blocked the whole terminal review.
    """
    review = CentralClaimEntailmentReview(
        status="accepted",
        claims=[_claim("grounded", claim_id="c1"), _claim("stylistic_gloss", claim_id="c2")],
        overall_assessment="Wording differs from the source without changing it.",
    )
    assert review.status == "accepted"


def test_a_substantive_overstatement_still_blocks():
    with pytest.raises(ValidationError):
        CentralClaimEntailmentReview(
            status="accepted",
            claims=[_claim("substantive_overstatement")],
            overall_assessment="This claim asserts more than the evidence shows.",
        )


def test_legacy_disposition_view_is_preserved_for_untouched_readers():
    assert _claim("stylistic_gloss").disposition == "entailed"
    assert _claim("substantive_overstatement").disposition == "overstated"
    assert _claim("fabricated", supports=[]).disposition == "unsupported"


# ---------------------------------------------------------------------------
# Multi-support provenance
# ---------------------------------------------------------------------------


def test_a_claim_may_rest_on_both_observation_and_computation():
    """The root cause of the observed verdict flip.

    A verdict sentence fusing an observed premise with a computed comparison had
    to declare one `support_basis`, leaving the other half looking unsupported.
    Whichever half the judge picked was defensible, so the verdict was unstable
    across otherwise identical runs.
    """
    claim = _claim(
        "grounded",
        supports=[
            CentralClaimSupport(
                basis="source_evidence",
                covers="has favorable planning and institutional-design traces",
                evidence_ids=["c01_evi_sieyes_stronger_executive_goal"],
            ),
            CentralClaimSupport(
                basis="pipeline_artifact",
                covers="comparative support is below its prior",
                artifact_refs=["bayesian"],
                artifact_locators=[
                    ArtifactLocator(
                        artifact_ref="bayesian",
                        json_pointer="/posteriors/0/final_posterior",
                    )
                ],
            ),
        ],
    )
    assert claim.support_bases == {"source_evidence", "pipeline_artifact"}
    assert claim.artifact_refs == ["bayesian"]
    assert claim.evidence_ids == ["c01_evi_sieyes_stronger_executive_goal"]


def test_supports_may_not_cover_the_same_span_twice():
    with pytest.raises(ValidationError):
        _claim(
            "grounded",
            supports=[
                CentralClaimSupport(basis="source_evidence", covers="same", evidence_ids=["e1"]),
                CentralClaimSupport(basis="source_evidence", covers="same", evidence_ids=["e2"]),
            ],
        )


def test_source_evidence_support_cannot_smuggle_an_artifact():
    with pytest.raises(ValidationError):
        CentralClaimSupport(
            basis="source_evidence",
            covers="x",
            evidence_ids=["e1"],
            artifact_refs=["bayesian"],
        )


def test_pipeline_artifact_support_requires_a_locator():
    with pytest.raises(ValidationError):
        CentralClaimSupport(basis="pipeline_artifact", covers="x", artifact_refs=["bayesian"])


def test_an_accepted_claim_must_show_what_it_rests_on():
    with pytest.raises(ValidationError):
        _claim("grounded", supports=[])


def test_a_blocking_claim_need_not_cite_anything():
    """A rejected claim routinely cites nothing; that absence is the finding."""
    assert _claim("substantive_overstatement", supports=[]).blocks_acceptance


# ---------------------------------------------------------------------------
# Legacy artifacts on disk
# ---------------------------------------------------------------------------


def test_recorded_binary_reviews_still_load():
    """Historical runs are the reference data this pass is verified against."""
    claim = CentralClaimEntailment.model_validate(LEGACY_CLAIM)
    assert claim.severity == "grounded"
    assert claim.disposition == "entailed"
    assert claim.support_bases == {"source_evidence"}
    assert claim.evidence_ids == ["c01_evi_sieyes_stronger_executive_goal"]


@pytest.mark.parametrize(
    "disposition,severity",
    [
        ("entailed", "grounded"),
        ("overstated", "substantive_overstatement"),
        ("unsupported", "fabricated"),
    ],
)
def test_legacy_dispositions_round_trip_through_severity(disposition, severity):
    payload = {**LEGACY_CLAIM, "disposition": disposition}
    if disposition != "entailed":
        payload["evidence_ids"] = []
    claim = CentralClaimEntailment.model_validate(payload)
    assert claim.severity == severity
    assert claim.disposition == disposition


def test_a_payload_cannot_mix_the_legacy_and_graduated_shapes():
    with pytest.raises(ValidationError, match="mixes the legacy flat shape"):
        CentralClaimEntailment.model_validate({**LEGACY_CLAIM, "severity": "grounded"})


# ---------------------------------------------------------------------------
# Derived vs judged tiers
# ---------------------------------------------------------------------------


def test_judged_and_derived_tiers_partition_the_vocabulary():
    judged = set(get_args(JudgedClaimSeverity))
    assert judged | DERIVED_CLAIM_SEVERITIES == set(get_args(ClaimSeverity))
    assert judged & DERIVED_CLAIM_SEVERITIES == set()


def test_the_reviewer_cannot_return_a_derived_tier():
    """The instability this removes: the reviewer picked this tier for six
    claims that all carried resolving locators, so by its own definition none
    qualified."""
    for model in (
        CentralClaimEntailmentForSynthesis,
        CentralClaimEntailmentForMechanism,
    ):
        allowed = set(get_args(model.model_fields["severity"].annotation))
        assert allowed == set(get_args(JudgedClaimSeverity)), model.__name__
        assert not (allowed & DERIVED_CLAIM_SEVERITIES), model.__name__


def test_the_base_claim_still_accepts_a_derived_tier():
    """Code assigns it after review, and recorded reviews may already carry it."""
    claim = _claim("unattributed_computed_claim")
    assert claim.severity == "unattributed_computed_claim"
    assert not claim.blocks_acceptance


def test_pt_judged_tiers_match_the_pinned_llm_client_judged_tiers():
    """Both sides must withhold the same tiers from their judge."""
    rubric = _pinned_severity_rubric()
    dimension = next(d for d in rubric["dimensions"] if d["name"] == "claim_severity")
    shared_all = [c["name"] for c in dimension["categories"]]
    derived_marker = "derived, not judged"
    shared_derived = {
        c["name"]
        for c in dimension["categories"]
        if derived_marker in c["description"].lower()
    }
    if not shared_derived:
        pytest.skip("pinned llm_client revision does not mark any tier as derived")
    assert shared_derived == DERIVED_CLAIM_SEVERITIES
    assert [t for t in shared_all if t not in shared_derived] == list(
        get_args(JudgedClaimSeverity)
    )
