"""Executable-level observability tests for frozen terminal repair."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from scripts.repair_frozen_terminal import require_durable_output_dir


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = PROJECT_ROOT / "scripts" / "runtime" / "llm_client_runtime.py"
RUNTIME_REVISION = json.loads(
    (PROJECT_ROOT / "config" / "llm_client_runtime.json").read_text(encoding="utf-8")
)["revision"]


def test_terminal_promotion_rejects_repository_output() -> None:
    with pytest.raises(ValueError, match="outside the repository checkout"):
        require_durable_output_dir(PROJECT_ROOT / "output" / "promotion")


def test_terminal_promotion_accepts_preserved_output(tmp_path: Path) -> None:
    assert require_durable_output_dir(tmp_path / "promotion") == (
        tmp_path / "promotion"
    ).resolve()


def _run_repair(
    tmp_path: Path,
    *,
    trace_id: str,
    result_path: Path,
    max_budget: str,
) -> tuple[subprocess.CompletedProcess[str], Path]:
    db_path = tmp_path / "observability.db"
    env = os.environ.copy()
    env["LLM_CLIENT_DB_PATH"] = str(db_path)
    env["LLM_CLIENT_PROJECT"] = "process_tracing_test"
    command = [
        sys.executable,
        str(LAUNCHER),
        "run",
        "scripts.repair_frozen_terminal",
        "--result",
        str(result_path),
        "--constraint",
        str(PROJECT_ROOT / "docs/plans/021_council_terminal_repair_constraint.json"),
        "--output-dir",
        str(tmp_path / "output"),
        "--trace-id",
        trace_id,
        "--model",
        "openrouter/deepseek/deepseek-v4-flash",
        "--max-budget",
        max_budget,
        "--reasoning-effort",
        "high",
        "--model-justification",
        "Exercise the pre-call observed-run failure path.",
    ]

    return subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    ), db_path


def test_missing_result_is_durable_before_terminal_call(tmp_path: Path) -> None:
    trace_id = "pt-plan020-missing-terminal-result"
    completed, db_path = _run_repair(
        tmp_path,
        trace_id=trace_id,
        result_path=tmp_path / "missing.json",
        max_budget="0.10",
    )

    assert completed.returncode == 2
    with sqlite3.connect(db_path) as db:
        row = db.execute(
            """
            SELECT root_trace_id, status, error_phase, linked_call_count,
                   runtime_revision, requested_model, reasoning_effort
              FROM observed_runs
             WHERE root_trace_id = ?
            """,
            (trace_id,),
        ).fetchone()
    assert row == (
        trace_id,
        "failed_before_call_start",
        "input_validation",
        0,
        RUNTIME_REVISION,
        "openrouter/deepseek/deepseek-v4-flash",
        "high",
    )


def test_nonfinite_budget_is_durable_before_terminal_call(tmp_path: Path) -> None:
    trace_id = "pt-plan020-nonfinite-terminal-budget"
    result_path = tmp_path / "result.json"
    result_path.write_text("{}", encoding="utf-8")
    completed, db_path = _run_repair(
        tmp_path,
        trace_id=trace_id,
        result_path=result_path,
        max_budget="nan",
    )

    assert completed.returncode == 2
    with sqlite3.connect(db_path) as db:
        row = db.execute(
            """
            SELECT status, error_phase, linked_call_count, max_budget
              FROM observed_runs
             WHERE root_trace_id = ?
            """,
            (trace_id,),
        ).fetchone()
    assert row == ("failed_before_call_start", "input_validation", 0, None)
