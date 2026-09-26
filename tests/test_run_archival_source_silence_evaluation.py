from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.run_archival_source_silence_evaluation import (
    CASE_ORDER,
    _resume_lineage,
    determine_provisional_outcome,
    parse_args,
    run_corruption_control,
    validate_frozen_inputs,
)


MANIFEST = Path("input_text/archival_validation/plan031_acquisition_manifest.json")


def test_frozen_inputs_match_three_theory_first_cases() -> None:
    manifest, cases = validate_frozen_inputs(MANIFEST)
    assert tuple(case["case_id"] for case in cases) == CASE_ORDER
    assert all(case["design"].mode == "theory_first" for case in cases)
    assert [len(case["packet"].source_candidates) for case in cases] == [6, 6, 5]
    assert manifest["preregistration_commit"].startswith("4d132dcc")


def test_corruption_control_rejects_changed_corpus_hash() -> None:
    result = run_corruption_control(MANIFEST)
    assert result["status"] == "rejected"
    assert "hash mismatch" in result["error"]


def test_provisional_outcome_requires_one_real_accepted_admission() -> None:
    empty = [{"audit_accepted_count": 0} for _ in range(3)]
    assert determine_provisional_outcome(empty) == "acquire_higher_opportunity_archival_case"
    empty[1]["audit_accepted_count"] = 1
    assert determine_provisional_outcome(empty) == "continue_to_broader_archival_validation"


def test_parse_args_rejects_existing_output(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        parse_args(
            [
                "--output-dir",
                str(tmp_path),
                "--trace-id",
                "plan032-test",
                "--model-justification",
                "Frozen test route.",
            ]
        )


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--reasoning-effort", "high"], "Medium reasoning"),
        (["--llm-timeout", "300"], "900-second timeout"),
        (["--max-budget", "nan"], "finite and positive"),
    ],
)
def test_parse_args_rejects_nonregistered_policy(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], extra: list[str], message: str
) -> None:
    output = tmp_path / "new-output"
    with pytest.raises(SystemExit):
        parse_args(
            [
                "--output-dir",
                str(output),
                "--trace-id",
                "plan032-test",
                "--model-justification",
                "Frozen test route.",
                *extra,
            ]
        )
    assert message in capsys.readouterr().err


def test_manifest_hash_change_fails_before_dispatch(tmp_path: Path) -> None:
    changed = tmp_path / "manifest.json"
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    payload["plan"] = 999
    changed.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        validate_frozen_inputs(changed)


def _write_resume_source(
    tmp_path: Path,
    completed_case_ids: list[str],
    *,
    observed_status: str = "failed_after_call_start",
) -> Path:
    source = tmp_path / "source"
    source.mkdir()
    manifest = {
        "trace_id": "plan032-source",
        "model": "openrouter/openai/gpt-5.6-luna",
        "reasoning_effort": "medium",
        "max_budget": 5.0,
        "llm_timeout_seconds": 900,
        "repo_commit": "abc123",
    }
    (source / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (source / "run_failure.json").write_text(
        json.dumps({"completed_case_ids": completed_case_ids}), encoding="utf-8"
    )
    (source / "observed_run.json").write_text(
        json.dumps(
            {
                "status": observed_status,
                "root_trace_id": "plan032-source",
                "run_id": "run-1",
            }
        ),
        encoding="utf-8",
    )
    (source / "trace_summary.json").write_text(
        json.dumps(
            {
                "trace_id": "plan032-source",
                "llm_calls": 1,
                "llm_errors": 1,
                "total_cost": 0.1,
                "total_tokens": 100,
            }
        ),
        encoding="utf-8",
    )
    for case_id in completed_case_ids:
        case_dir = source / "cases" / case_id
        case_dir.mkdir(parents=True)
        result_path = case_dir / "result.json"
        result_path.write_text("{}\n", encoding="utf-8")
        result_sha256 = hashlib.sha256(result_path.read_bytes()).hexdigest()
        (case_dir / "readout.json").write_text(
            json.dumps(
                {
                    "case_id": case_id,
                    "result_sha256": result_sha256,
                }
            ),
            encoding="utf-8",
        )
    return source


def test_resume_lineage_accepts_persisted_completed_case_prefix(tmp_path: Path) -> None:
    source = _write_resume_source(tmp_path, [CASE_ORDER[0]])

    lineage = _resume_lineage(source, target_trace_id="plan032-target")

    assert lineage["source_completed_case_ids"] == [CASE_ORDER[0]]


def test_resume_lineage_accepts_cancelled_hung_provider_run(tmp_path: Path) -> None:
    source = _write_resume_source(
        tmp_path,
        [CASE_ORDER[0]],
        observed_status="cancelled",
    )

    lineage = _resume_lineage(source, target_trace_id="plan032-target")

    assert lineage["source_observed_run_status"] == "cancelled"


def test_resume_lineage_rejects_nonprefix_completed_cases(tmp_path: Path) -> None:
    source = _write_resume_source(tmp_path, [CASE_ORDER[1]])

    with pytest.raises(ValueError, match="ordered Plan 032 prefix"):
        _resume_lineage(source, target_trace_id="plan032-target")
