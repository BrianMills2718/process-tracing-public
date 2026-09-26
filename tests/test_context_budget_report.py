"""The end-of-run report for prompt context budget breaches.

llm_client warns per breaching render. That is correct at the breach and
insufficient alone: a full pipeline run emits the warning among thousands of
other lines. On a real central_claim_review run, `analysis_artifacts_json` was
over its declared ceiling on 45 of 74 large calls and the drift was found weeks
later by querying stored prompts, not by anyone reading a log.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from llm_client.prompt_context_contract import (
    contract_path_for,
    enforce_contract,
    reset_contract_breach_tally,
)

from pt.pipeline import _report_context_budget_breaches


@pytest.fixture(autouse=True)
def _clean_tally():
    """The tally is process-global; keep tests independent."""
    reset_contract_breach_tally()
    yield
    reset_contract_breach_tally()


def _governed_template(tmp_path: Path, ceiling: int = 1_000_000) -> Path:
    template = tmp_path / "pass_central_claim_review.yaml"
    template.write_text(
        "messages:\n  - role: user\n    content: hi\n", encoding="utf-8"
    )
    contract_path_for(template).write_text(
        'schema_version: "1.0"\n'
        "variables:\n"
        "  analysis_artifacts_json:\n"
        f"    max_bytes: {ceiling}\n",
        encoding="utf-8",
    )
    return template


def test_report_names_the_ratio_not_just_the_breach(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """45-of-74 is the finding. A bare count cannot tell one pathological input
    from a payload that drifted for the whole run."""
    template = _governed_template(tmp_path)
    for index in range(74):
        size = 1_727_276 if index < 45 else 800_000
        enforce_contract(
            template, {"analysis_artifacts_json": "x" * size}, strict=False
        )

    _report_context_budget_breaches(verbose=True)

    out = capsys.readouterr().out
    assert "45 of 74 renders over budget" in out
    assert "analysis_artifacts_json" in out
    assert "1,727,276" in out


def test_clean_run_stays_quiet(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A report that prints on every clean run is one people stop reading."""
    template = _governed_template(tmp_path)
    enforce_contract(
        template, {"analysis_artifacts_json": "x" * 10}, strict=False
    )

    _report_context_budget_breaches(verbose=True)

    assert capsys.readouterr().out == ""


def test_quiet_run_prints_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The report follows the pipeline's own verbosity, like every other line."""
    template = _governed_template(tmp_path)
    enforce_contract(
        template, {"analysis_artifacts_json": "x" * 2_000_000}, strict=False
    )

    _report_context_budget_breaches(verbose=False)

    assert capsys.readouterr().out == ""
