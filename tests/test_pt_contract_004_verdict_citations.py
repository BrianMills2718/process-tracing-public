"""PT-CONTRACT-004: a verdict may cite only evidence IDs the run contains.

The fixture replays the observed case (provenance inside the JSON): in the
``plan037_post_fix_v6`` senate_voting_rights_cloture calibration the h2
"supported" verdict cites ``c80_evi_not_conclusive``, which is absent from all
1,297 evidence items (the real ID is ``c80_evi_miller_not_conclusive``). The h1
verdict of the same run cites only real IDs and is the control.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from pt.pass_synthesize import run_synthesize
from pt.schemas import ExtractionResult, HypothesisVerdict, SynthesisResult
from pt.verdict_calibration import require_verdict_evidence_citations

FIXTURE = Path(__file__).parent / "fixtures" / "pt_contract_004_senate_verdict_citations.json"


def _fixture() -> tuple[SynthesisResult, ExtractionResult]:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return (
        SynthesisResult.model_validate(payload["synthesis"]),
        ExtractionResult.model_validate(payload["extraction"]),
    )


def test_observed_h2_verdict_with_corrupted_citation_is_rejected() -> None:
    synthesis, extraction = _fixture()
    h2 = synthesis.model_copy(
        update={"verdicts": [v for v in synthesis.verdicts if v.hypothesis_id == "h2"]}
    )
    assert h2.verdicts[0].key_evidence_for[0] == "c80_evi_not_conclusive"
    assert "c80_evi_miller_not_conclusive" in {item.id for item in extraction.evidence}

    with pytest.raises(
        ValueError,
        match=r"absent from the run's \d+ extracted evidence items: "
        r"h2\.key_evidence_for=c80_evi_not_conclusive$",
    ):
        require_verdict_evidence_citations(h2, extraction)


def test_observed_h1_verdict_with_valid_citations_passes() -> None:
    synthesis, extraction = _fixture()
    h1 = synthesis.model_copy(
        update={"verdicts": [v for v in synthesis.verdicts if v.hypothesis_id == "h1"]}
    )
    assert len(h1.verdicts[0].key_evidence_for) == 15
    require_verdict_evidence_citations(h1, extraction)


def _synthesis_inputs():
    from test_pass_critic import _adequate_partition_fixture
    from test_pipeline_integration import (
        _make_absence,
        _make_extraction,
        _make_hypothesis_space,
        _make_testing,
    )

    from pt.bayesian import run_bayesian_update
    from pt.pass_diagnostic import compute_diagnostic_matrix

    testing = _make_testing()
    hypothesis_space = _make_hypothesis_space()
    partition = _adequate_partition_fixture()
    return (
        _make_extraction(),
        hypothesis_space,
        testing,
        run_bayesian_update(testing, ["h1", "h2"]),
        _make_absence(),
        compute_diagnostic_matrix(testing, hypothesis_space, partition),
        partition,
    )


def _run_with_verdict_citations(key_evidence_for: list[str]) -> SynthesisResult:
    from test_pipeline_integration import _mock_call_llm

    def fake_call_llm(prompt, response_model, **kwargs):
        response = _mock_call_llm(prompt, response_model, **kwargs)
        first = response.verdicts[0]
        response.verdicts[0] = HypothesisVerdict.model_validate(
            {**first.model_dump(), "key_evidence_for": key_evidence_for}
        )
        return response

    with patch("pt.pass_synthesize.call_llm", side_effect=fake_call_llm):
        return run_synthesize(*_synthesis_inputs(), model=None, trace_id="pt-contract-004")


def test_synthesis_pass_fails_loud_on_unknown_citation() -> None:
    with pytest.raises(ValueError, match=r"h1\.key_evidence_for=evi_not_in_run"):
        _run_with_verdict_citations(["evi_debt", "evi_not_in_run"])


def test_synthesis_pass_accepts_known_citations() -> None:
    synthesis = _run_with_verdict_citations(["evi_debt", "evi_tax_revolt"])
    assert synthesis.verdicts[0].hypothesis_id == "h1"
