"""Regression tests for machine-readable plan discovery."""

from pathlib import Path

from scripts.meta.parse_plan import find_plan_file


def test_find_plan_file_supports_three_digit_plan_numbers(
    tmp_path: Path,
    monkeypatch,
) -> None:
    plans_dir = tmp_path / "docs" / "plans"
    plans_dir.mkdir(parents=True)
    plan = plans_dir / "038_revolution_discovery_corpus.md"
    plan.write_text("# Plan #038\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert find_plan_file(38) == plan
