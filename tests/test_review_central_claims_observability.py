"""Executable-level observability tests for frozen central-claim review."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = PROJECT_ROOT / "scripts" / "runtime" / "llm_client_runtime.py"
RUNTIME_REVISION = json.loads(
    (PROJECT_ROOT / "config" / "llm_client_runtime.json").read_text(encoding="utf-8")
)["revision"]


def _run_review(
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
        "scripts.review_central_claims",
        "--result",
        str(result_path),
        "--output-dir",
        str(tmp_path / "output"),
        "--trace-id",
        trace_id,
        "--model",
        "gpt-5.6-luna",
        "--max-budget",
        max_budget,
        "--reasoning-effort",
        "medium",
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


def test_missing_result_is_durable_before_call_failure(tmp_path: Path) -> None:
    trace_id = "pt-plan237-missing-result"
    completed, db_path = _run_review(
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
        "gpt-5.6-luna",
        "medium",
    )


def test_nonfinite_budget_is_durable_before_call_failure(tmp_path: Path) -> None:
    trace_id = "pt-plan237-nonfinite-budget"
    result_path = tmp_path / "result.json"
    result_path.write_text("{}", encoding="utf-8")
    completed, db_path = _run_review(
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
