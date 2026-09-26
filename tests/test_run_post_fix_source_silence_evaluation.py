from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "run_post_fix_source_silence_evaluation.py"
)
SPEC = importlib.util.spec_from_file_location("plan037_evaluation", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_preregistration_custody_matches_canonical_merge() -> None:
    root = Path(__file__).resolve().parents[1]
    custody = MODULE.verify_preregistration(root)
    assert custody["commit"] == MODULE.PREREGISTRATION_COMMIT
    assert custody["plan_sha256"] == MODULE.PLAN_SHA256
    assert custody["work_graph_sha256"] == MODULE.GRAPH_SHA256


# The surface digests were re-bound when PR #144 re-preregistered them (see the
# plan's "Semantic Surface Re-Preregistration" section); this is that commit.
SURFACES_REBOUND_COMMIT = "6cff7e5fcbf36edfb6b6a1544c671cfa50c7adc9"


def _preregistered_surfaces(tmp_path: Path) -> Path:
    """Rebuild the frozen semantic surfaces exactly as their digests bind them."""

    for path in MODULE.SEMANTIC_SURFACES:
        committed = subprocess.run(
            ["git", "show", f"{SURFACES_REBOUND_COMMIT}:{path}"],
            check=True,
            capture_output=True,
            timeout=20,
        ).stdout
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(committed)
    return tmp_path


def test_semantic_transport_binds_the_preregistered_surfaces(tmp_path: Path) -> None:
    """Plan 037 is complete; the live tree has since moved on.

    pt/pass_absence.py changed after sign-off (ebf91ba lowered
    ABSENCE_CONTEXT_MAX_CHARS from 3,000,000 to 500,000), so a re-dispatch from
    the current tree is correctly refused. What must keep holding is the guard:
    the preregistered bytes pass, and any edit to a surface is refused.
    """

    root = _preregistered_surfaces(tmp_path)
    observed = MODULE.verify_semantic_transport(root)
    assert observed == {
        str(path): digest for path, digest in MODULE.SEMANTIC_SURFACES.items()
    }
    edited = root / next(iter(MODULE.SEMANTIC_SURFACES))
    edited.write_bytes(edited.read_bytes() + b"\n# edited\n")
    with pytest.raises(ValueError, match="semantic transport changed"):
        MODULE.verify_semantic_transport(root)


def test_frozen_inputs_load_in_preregistered_order() -> None:
    root = Path(__file__).resolve().parents[1]
    manifest, cases = MODULE.validate_frozen_inputs(root)
    assert tuple(case["case_id"] for case in cases) == MODULE.CASE_ORDER
    assert manifest["semantic_model_calls"] == 0
    assert manifest["custody"]["preregistration_commit"] == (
        MODULE.PLAN036_PREREGISTRATION_COMMIT
    )
    assert all(case["design"].mode == "theory_first" for case in cases)


def test_corruption_control_rejects_mutated_manifest() -> None:
    root = Path(__file__).resolve().parents[1]
    result = MODULE.run_corruption_control(root)
    assert result["status"] == "rejected"
    assert "manifest hash mismatch" in result["error"]


def test_frozen_input_validation_rejects_manifest_byte_change(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    source = root / MODULE.PLAN036_MANIFEST
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["semantic_model_calls"] = 1
    changed = tmp_path / "manifest.json"
    changed.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        MODULE.validate_frozen_inputs(root, changed)


def test_parse_args_rejects_existing_output(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        MODULE.parse_args(["--output-dir", str(tmp_path)])


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("--max-budget", "6"),
        ("--llm-timeout", "901"),
        ("--reasoning-effort", "high"),
        ("--model", "openrouter/deepseek/deepseek-v4-flash"),
    ],
)
def test_parse_args_rejects_policy_drift(
    tmp_path: Path, option: str, value: str
) -> None:
    with pytest.raises(SystemExit):
        MODULE.parse_args(["--output-dir", str(tmp_path / "new"), option, value])


def test_runner_reuses_frozen_review_and_decision_implementation() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert "frozen._review_case(" in source
    assert "frozen.determine_provisional_outcome(" in source
    assert "prediction_audit_attempts=0" in source
    assert "mechanism_audit_attempts=1" in source
    assert "refine=False" in source
    assert "critic=False" in source
    assert "central_claim_review=False" in source
