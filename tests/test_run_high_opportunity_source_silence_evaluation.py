from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "run_high_opportunity_source_silence_evaluation.py"
)
SPEC = importlib.util.spec_from_file_location("plan035_evaluation", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def judgment(unit_id: str, disposition: str) -> SimpleNamespace:
    return SimpleNamespace(unit_id=unit_id, disposition=disposition)


def response(*items: SimpleNamespace) -> SimpleNamespace:
    return SimpleNamespace(judgments=list(items))


def test_preregistration_custody_matches_canonical_commit() -> None:
    root = Path(__file__).resolve().parents[1]
    custody = MODULE.verify_preregistration(root)
    assert custody["commit"] == MODULE.PREREGISTRATION_COMMIT
    assert custody["plan_sha256"] == MODULE.PLAN_SHA256
    assert custody["work_graph_sha256"] == MODULE.GRAPH_SHA256


def test_frozen_inputs_load_in_preregistered_order() -> None:
    root = Path(__file__).resolve().parents[1]
    manifest, cases = MODULE.validate_frozen_inputs(root)
    assert tuple(case["case_id"] for case in cases) == MODULE.CASE_ORDER
    assert manifest["semantic_model_calls"] == 0
    assert all(case["design"].mode == "theory_first" for case in cases)


def test_corruption_control_rejects_mutated_manifest() -> None:
    root = Path(__file__).resolve().parents[1]
    result = MODULE.run_corruption_control(root)
    assert result["status"] == "rejected"
    assert "manifest hash mismatch" in result["error"]


def test_frozen_input_validation_rejects_manifest_byte_change(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    source = root / MODULE.PLAN034_MANIFEST
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["semantic_model_calls"] = 1
    changed = tmp_path / "manifest.json"
    changed.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        MODULE.validate_frozen_inputs(root, changed)


def test_adjudication_required_for_disagreement_or_directional_disposition() -> None:
    valid_a = response(judgment("u1", "valid_qualitative_only"))
    valid_b = response(judgment("u1", "valid_qualitative_only"))
    missed = response(judgment("u1", "missed_candidate"))
    assert MODULE.needs_adjudication(valid_a, valid_b) is False
    assert MODULE.needs_adjudication(valid_a, missed) is True
    assert MODULE.needs_adjudication(missed, missed) is True


def test_adjudication_rejects_different_unit_coverage() -> None:
    with pytest.raises(ValueError, match="different units"):
        MODULE.needs_adjudication(
            response(judgment("u1", "valid_qualitative_only")),
            response(judgment("u2", "valid_qualitative_only")),
        )


@pytest.mark.parametrize(
    ("dispositions", "accepted", "expected"),
    [
        (["missed_candidate"], 0, "diagnose_false_restraint"),
        (["invalid_finding"], 0, "diagnose_invalid_qualitative_finding"),
        (["borderline_requires_adjudication"], 0, "diagnosis_unresolved"),
        (["valid_qualitative_only"], 1, "continue_to_representative_calibration"),
        (["valid_qualitative_only"], 0, "high_opportunity_non_admission"),
    ],
)
def test_decision_branches(
    dispositions: list[str], accepted: int, expected: str
) -> None:
    judgments = [judgment(f"u{index}", value) for index, value in enumerate(dispositions)]
    case_readouts = [{"audit_accepted_count": accepted}]
    assert MODULE.determine_provisional_outcome(case_readouts, judgments) == expected


def test_parse_args_rejects_existing_output(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        MODULE.parse_args(["--output-dir", str(tmp_path)])


def test_parse_args_rejects_policy_drift(tmp_path: Path) -> None:
    output = tmp_path / "new"
    with pytest.raises(SystemExit):
        MODULE.parse_args(["--output-dir", str(output), "--max-budget", "6"])
    with pytest.raises(SystemExit):
        MODULE.parse_args(["--output-dir", str(output), "--reasoning-effort", "high"])
