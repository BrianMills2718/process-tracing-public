"""Completion-enforcer regression tests."""

from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import pytest

from scripts.meta.complete_plan import (
    complete_plan,
    find_plan_file,
    plan_is_documentation_only,
    run_e2e_tests,
    run_real_e2e_tests,
    update_plan_index,
    verification_label,
)


def test_find_plan_file_supports_three_digit_plan_numbers(tmp_path) -> None:
    plan = tmp_path / "016_mechanism_ontology.md"
    plan.write_text("# Plan 016\n", encoding="utf-8")

    assert find_plan_file(16, tmp_path) == plan


def test_update_plan_index_accepts_already_complete_row(tmp_path) -> None:
    index = tmp_path / "AGENTS.md"
    index.write_text(
        "| 16 | Mechanism Ontology | Critical | \u2705 Complete | Successor |\\n",
        encoding="utf-8",
    )

    assert update_plan_index(16, tmp_path)
    assert "\u2705 Complete" in index.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("relative_path", "runner", "expected_summary"),
    [
        ("tests/e2e", run_e2e_tests, "missing tests/e2e/test_smoke.py"),
        ("tests/e2e", run_real_e2e_tests, "missing tests/e2e/test_real_e2e.py"),
    ],
)
def test_missing_e2e_test_file_fails_gate(
    tmp_path: Path,
    relative_path: str,
    runner,
    expected_summary: str,
) -> None:
    (tmp_path / relative_path).mkdir(parents=True)

    assert runner(tmp_path, verbose=False) == (False, expected_summary)


@pytest.mark.parametrize("runner", [run_e2e_tests, run_real_e2e_tests])
def test_missing_e2e_directory_fails_gate(tmp_path: Path, runner) -> None:
    passed, summary = runner(tmp_path, verbose=False)

    assert not passed
    assert summary == "missing tests/e2e directory"


def test_e2e_runner_uses_completion_script_interpreter(tmp_path: Path) -> None:
    e2e_dir = tmp_path / "tests" / "e2e"
    e2e_dir.mkdir(parents=True)
    (e2e_dir / "test_smoke.py").write_text(
        "def test_smoke(): pass\n",
        encoding="utf-8",
    )
    completed = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout="= 1 passed in 0.01s =",
        stderr="",
    )

    with patch(
        "scripts.meta.complete_plan.subprocess.run",
        return_value=completed,
    ) as run:
        assert run_e2e_tests(tmp_path, verbose=False)[0]

    assert run.call_args.args[0][:3] == [sys.executable, "-m", "pytest"]


def test_skip_is_not_rendered_as_pass() -> None:
    assert verification_label(True, "skipped (--skip-real-e2e)") == "SKIP"
    assert verification_label(True, "PASSED (1.0s)") == "PASS"
    assert verification_label(False, "missing tests/e2e directory") == "FAIL"


def test_documentation_only_type_is_explicit(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("**Type:** documentation\n", encoding="utf-8")
    assert plan_is_documentation_only(plan)

    plan.write_text(
        "**Type:** documentation and implementation\n",
        encoding="utf-8",
    )
    assert not plan_is_documentation_only(plan)


@pytest.mark.parametrize("skip_flag", ["skip_e2e", "skip_real_e2e"])
def test_implementation_plan_cannot_waive_e2e(
    tmp_path: Path,
    skip_flag: str,
) -> None:
    plans_dir = tmp_path / "docs" / "plans"
    plans_dir.mkdir(parents=True)
    (plans_dir / "016_gate.md").write_text(
        "# Plan\n\n**Status:** In Progress\n**Type:** implementation\n",
        encoding="utf-8",
    )
    kwargs = {skip_flag: True}

    with patch(
        "scripts.meta.complete_plan.run_unit_tests"
    ) as run_unit_tests:
        assert not complete_plan(16, tmp_path, verbose=False, **kwargs)

    run_unit_tests.assert_not_called()
