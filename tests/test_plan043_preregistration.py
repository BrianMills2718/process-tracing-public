"""Contract and corruption checks for the Plan 043 preregistration."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from scripts.validate_plan043_preregistration import DEFAULT_CONTRACT, Preregistration, load_contract


def _raw() -> dict:
    return json.loads(DEFAULT_CONTRACT.read_text(encoding="utf-8"))


def test_frozen_preregistration_validates() -> None:
    contract = load_contract()
    assert contract.status == "frozen_before_execution"
    assert contract.case_set.splits.held_out.cases == 96
    assert len(contract.metrics) == 14
    assert contract.signoff.required_skill == "eval-decision-signoff"


def test_family_count_drift_fails() -> None:
    raw = copy.deepcopy(_raw())
    raw["case_set"]["held_out_families"][0]["cases"] -= 1
    with pytest.raises(ValidationError, match="family counts"):
        Preregistration.model_validate(raw)


def test_threshold_weakening_fails() -> None:
    raw = copy.deepcopy(_raw())
    metric = next(item for item in raw["metrics"] if item["id"] == "held_out_top_rank_accuracy")
    metric["pass"]["value"] = 0.7
    with pytest.raises(ValidationError, match="top-rank gate"):
        Preregistration.model_validate(raw)


def test_removing_stop_rule_fails() -> None:
    raw = copy.deepcopy(_raw())
    del raw["decision_rules"]["stop_default_numerical_support"]
    with pytest.raises(ValidationError, match="stop rule"):
        Preregistration.model_validate(raw)


def test_cli_contract_path_is_repository_owned() -> None:
    assert DEFAULT_CONTRACT == Path(__file__).resolve().parents[1] / (
        "docs/evaluations/plan043_likelihood_validity_preregistration.json"
    )
