from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "docs/evaluations/plan043_historical_stratum_design.json"
SCRIPT = ROOT / "scripts/validate_plan043_historical_design.py"
SPEC = importlib.util.spec_from_file_location("plan043_historical_design", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def design() -> dict:
    return json.loads(DESIGN.read_text(encoding="utf-8"))


def test_frozen_historical_case_frame_is_valid_but_not_exposure_ready() -> None:
    readout = MODULE.validate_design(design(), repo_root=ROOT)
    assert readout["case_count"] == 12
    assert readout["metric_count"] == 11
    assert readout["topic_count"] >= 6
    assert readout["outcome_type_count"] >= 6
    assert len(readout["non_english_review_pools"]) >= 2
    assert readout["exposure_ready"] is False
    assert readout["packet_eligibility_complete"] is False
    assert readout["packet_eligibility_attempt_verified"] is True
    assert readout["empirical_claim_licensed"] is False


def test_historical_artifacts_remain_hash_bound() -> None:
    raw_root = os.environ.get("PT_DATA_ROOT")
    if not raw_root:
        pytest.skip("PT_DATA_ROOT is not configured for external artifact verification")
    readout = MODULE.validate_design(
        design(), data_root=Path(raw_root)
    )
    assert readout["artifact_hashes_verified"] is True


def test_design_rejects_silent_case_or_metric_shrinkage() -> None:
    payload = design()
    payload["case_frame"]["cases"].pop()
    with pytest.raises(ValueError, match="exactly twelve"):
        MODULE.validate_design(payload)

    payload = design()
    payload["metrics"].pop()
    with pytest.raises(ValueError, match="metric coverage drift"):
        MODULE.validate_design(payload)


def test_design_cannot_claim_ready_without_roster_route_controls_and_signoff() -> None:
    payload = design()
    payload["exposure_readiness"] = True
    with pytest.raises(ValueError, match="readiness is not derived"):
        MODULE.validate_design(payload)


def test_artifact_hash_drift_fails_closed(tmp_path: Path) -> None:
    payload = design()
    case = payload["case_frame"]["cases"][0]
    case["artifact_uri"] = "${PT_DATA_ROOT}/case.json"
    (tmp_path / "case.json").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="artifact hash drift"):
        MODULE.validate_design(payload, data_root=tmp_path)


def test_packet_eligibility_attempt_hash_drift_fails_closed() -> None:
    payload = design()
    payload["packet_eligibility_attempt"]["report_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="attempt hash drift"):
        MODULE.validate_design(payload, repo_root=ROOT)
