"""Public inference-readout claim ceilings are centralized and mode honest."""

import pytest

from pt.inference_readout import (
    inference_readout_for_design,
    inference_readout_for_status,
)
from pt.schemas import InferenceDesign, InferenceReadoutPolicy


@pytest.mark.parametrize(
    "status",
    [
        "confirmatory_eligible_theory_first",
        "confirmatory_eligible_discovery_evaluation_split",
    ],
)
def test_confirmatory_status_exposes_comparative_support(status):
    readout = inference_readout_for_status(status)

    assert readout.kind == "confirmatory_comparative_support"
    assert readout.normalized_comparative_support_available is True
    assert readout.hypothesis_verdicts_available is True


def test_exploratory_design_exposes_appraisal_but_not_ranking_or_verdicts():
    readout = inference_readout_for_design(
        InferenceDesign(mode="exploratory_full_corpus")
    )

    assert readout.kind == "exploratory_appraisal"
    assert readout.normalized_comparative_support_available is False
    assert readout.hypothesis_verdicts_available is False
    assert "neutralized update" in readout.explanation


def test_same_case_theory_reuse_blocks_confirmatory_readout():
    readout = inference_readout_for_design(
        InferenceDesign(
            mode="theory_first",
            theory_evidence_relationship="same_case_reuse",
        )
    )

    assert readout.kind == "exploratory_appraisal"
    assert readout.normalized_comparative_support_available is False
    assert readout.hypothesis_verdicts_available is False
    assert "overlaps this corpus" in readout.explanation


def test_readout_cannot_publish_verdicts_without_support():
    with pytest.raises(ValueError, match="must move together"):
        InferenceReadoutPolicy(
            kind="exploratory_appraisal",
            label="invalid",
            normalized_comparative_support_available=False,
            hypothesis_verdicts_available=True,
            explanation="invalid",
            next_step="invalid",
        )
