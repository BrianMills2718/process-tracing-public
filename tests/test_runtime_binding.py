"""Corruption-first tests for exact shared-runtime provenance."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from pt.runtime_binding import RuntimeBindingError, validate_llm_client_runtime


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _runtime_repo(tmp_path: Path) -> tuple[Path, Path, str]:
    repo = tmp_path / "llm-client-fixture"
    package = repo / "llm_client"
    package.mkdir(parents=True)
    imported_file = package / "__init__.py"
    imported_file.write_text('"""fixture"""\n', encoding="utf-8")
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "add", "llm_client/__init__.py")
    _git(repo, "commit", "-m", "fixture")
    return repo, imported_file, _git(repo, "rev-parse", "HEAD")


def _write_manifest(path: Path, revision: str) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "package": "llm_client",
                "revision": revision,
                "require_clean_worktree": True,
            }
        ),
        encoding="utf-8",
    )


def test_accepts_exact_clean_import_and_records_provenance(tmp_path, monkeypatch):
    repo, imported_file, revision = _runtime_repo(tmp_path)
    manifest = tmp_path / "runtime.json"
    _write_manifest(manifest, revision)
    monkeypatch.setattr("pt.runtime_binding.inspect.getfile", lambda _: str(imported_file))

    binding = validate_llm_client_runtime(manifest)

    assert binding.actual_revision == revision
    assert binding.expected_revision == revision
    assert binding.imported_file == str(imported_file)
    assert binding.git_root == str(repo)
    assert binding.tracked_worktree_clean is True
    assert len(binding.manifest_sha256) == 64


def test_rejects_wrong_imported_revision(tmp_path, monkeypatch):
    _, imported_file, _ = _runtime_repo(tmp_path)
    manifest = tmp_path / "runtime.json"
    _write_manifest(manifest, "0" * 40)
    monkeypatch.setattr("pt.runtime_binding.inspect.getfile", lambda _: str(imported_file))

    with pytest.raises(RuntimeBindingError, match="revision mismatch"):
        validate_llm_client_runtime(manifest)


def test_rejects_tracked_dirty_import(tmp_path, monkeypatch):
    repo, imported_file, revision = _runtime_repo(tmp_path)
    manifest = tmp_path / "runtime.json"
    _write_manifest(manifest, revision)
    imported_file.write_text('"""changed"""\n', encoding="utf-8")
    monkeypatch.setattr("pt.runtime_binding.inspect.getfile", lambda _: str(imported_file))

    with pytest.raises(RuntimeBindingError, match="tracked worktree is dirty"):
        validate_llm_client_runtime(manifest)
