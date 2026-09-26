"""Tests for the durable manifest-bound llm_client launcher."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import scripts.runtime.llm_client_runtime as launcher
from scripts.runtime.llm_client_runtime import (
    RuntimeLauncherError,
    bound_environment,
    provision_runtime,
    validate_runtime,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _make_dry_run(*args: str) -> str:
    result = subprocess.run(
        ["make", "-n", *args],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def test_make_run_defaults_to_approved_pipeline_model_and_durable_output() -> None:
    output = _make_dry_run("run", "INPUT=input_text/revolutions/french_revolution.txt")
    assert '--model "openrouter/openai/gpt-5.6-luna"' in output
    assert '--reasoning-effort "medium"' in output
    assert f'--output-dir "{Path.home()}/projects/data/process_tracing/runs/default"' in output


def test_make_assistant_keeps_agent_backend_default() -> None:
    output = _make_dry_run("source-packet-draft")
    assert '--model "codex"' in output


def test_make_legacy_model_override_remains_explicit() -> None:
    output = _make_dry_run(
        "run",
        "INPUT=input_text/revolutions/french_revolution.txt",
        "MODEL=reviewed-experimental-route",
    )
    assert '--model "reviewed-experimental-route"' in output


def _source_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "source"
    package = repo / "llm_client"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text('"""fixture"""\n', encoding="utf-8")
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "fixture")
    return repo, _git(repo, "rev-parse", "HEAD")


def _manifest(tmp_path: Path, revision: str) -> Path:
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"revision": revision}), encoding="utf-8")
    return path


def test_provision_is_exact_idempotent_and_does_not_move_source(tmp_path):
    source, revision = _source_repo(tmp_path)
    manifest = _manifest(tmp_path, revision)
    branch_before = _git(source, "branch", "--show-current")
    target = provision_runtime(
        manifest_path=manifest,
        source_repo=source,
        runtime_root=tmp_path / "runtime",
    )

    assert provision_runtime(
        manifest_path=manifest,
        source_repo=source,
        runtime_root=tmp_path / "runtime",
    ) == target
    assert _git(source, "branch", "--show-current") == branch_before
    assert _git(source, "status", "--porcelain") == ""
    assert _git(target, "rev-parse", "HEAD") == revision


def test_validate_rejects_wrong_revision(tmp_path):
    source, revision = _source_repo(tmp_path)
    target = provision_runtime(
        manifest_path=_manifest(tmp_path, revision),
        source_repo=source,
        runtime_root=tmp_path / "runtime",
    )
    with pytest.raises(RuntimeLauncherError, match="revision mismatch"):
        validate_runtime(target, "0" * 40)


def test_validate_rejects_tracked_changes(tmp_path):
    source, revision = _source_repo(tmp_path)
    target = provision_runtime(
        manifest_path=_manifest(tmp_path, revision),
        source_repo=source,
        runtime_root=tmp_path / "runtime",
    )
    (target / "llm_client" / "__init__.py").write_text("changed\n", encoding="utf-8")
    with pytest.raises(RuntimeLauncherError, match="tracked changes"):
        validate_runtime(target, revision)


def test_bound_environment_puts_runtime_and_repo_first(tmp_path):
    runtime = tmp_path / "runtime"
    repo = tmp_path / "repo"
    manifest = tmp_path / "manifest.json"
    revision = "a" * 40
    manifest.write_text(json.dumps({"revision": revision}), encoding="utf-8")
    env = bound_environment(runtime, repo_root=repo, manifest_path=manifest)
    entries = env["PYTHONPATH"].split(":")
    assert entries[:2] == [str(runtime), str(repo)]
    assert env["PT_LLM_CLIENT_RUNTIME_REVISION"] == revision
    assert env["PT_LLM_CLIENT_CONFIG_SHA256"].startswith("sha256:")
    assert len(env["PT_LLM_CLIENT_CONFIG_SHA256"]) == 71


def test_validate_rejects_missing_runtime(tmp_path):
    with pytest.raises(RuntimeLauncherError, match="not provisioned"):
        validate_runtime(tmp_path / "absent", "a" * 40)


def test_run_fails_before_exec_when_runtime_missing(tmp_path, monkeypatch, capsys):
    """A missing runtime must stop the launcher before any PT process starts."""

    def _exec_must_not_run(*_args, **_kwargs):
        raise AssertionError("os.execvpe reached despite a missing runtime")

    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_ROOT", str(tmp_path / "empty-root"))
    monkeypatch.setattr(launcher.os, "execvpe", _exec_must_not_run)
    assert launcher.main(["run", "pt", "--help"]) == 1
    assert "not provisioned" in capsys.readouterr().err
