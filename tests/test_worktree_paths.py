"""Canonical repo-root resolution for claimed and harness-created worktrees."""

from __future__ import annotations

from pathlib import Path

from enforced_planning.worktree_paths import resolve_canonical_repo_root


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "process_tracing"
    (repo / ".git").mkdir(parents=True)
    return repo


def test_claude_harness_worktree_resolves_to_owning_repo(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    worktree = repo / ".claude" / "worktrees" / "agent-abc123"
    worktree.mkdir(parents=True)
    assert resolve_canonical_repo_root(worktree) == repo.resolve()


def test_claimed_worktree_with_slash_branch_still_resolves(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    worktree = repo / "worktrees" / "feat" / "name"
    worktree.mkdir(parents=True)
    assert resolve_canonical_repo_root(worktree) == repo.resolve()


def test_unrelated_directory_resolves_to_itself(tmp_path: Path) -> None:
    other = tmp_path / "elsewhere" / "worktrees" / "x"
    other.mkdir(parents=True)
    assert resolve_canonical_repo_root(other) == other.resolve()
