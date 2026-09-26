"""Fail-closed provenance binding for the shared ``llm_client`` runtime."""

from __future__ import annotations

import hashlib
import inspect
import json
import subprocess
from pathlib import Path

import llm_client
from pydantic import BaseModel, ConfigDict, Field

from pt.schemas import LLMClientRuntimeBinding


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST_PATH = REPO_ROOT / "config" / "llm_client_runtime.json"


class RuntimeBindingError(RuntimeError):
    """Raised when the imported LLM runtime does not match project policy."""


class LLMClientRuntimeManifest(BaseModel):
    """Canonical dependency revision required for governed live execution."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(pattern=r"^1\.0$")
    package: str = Field(pattern=r"^llm_client$")
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    require_clean_worktree: bool = True


def _git(git_root: Path, *args: str) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(git_root), *args],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeBindingError(
            f"cannot inspect llm_client Git provenance at {git_root}: {exc}"
        ) from exc
    return completed.stdout.strip()


def validate_llm_client_runtime(
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> LLMClientRuntimeBinding:
    """Validate the imported package against the exact clean revision manifest."""

    resolved_manifest = manifest_path.expanduser().resolve()
    try:
        manifest_bytes = resolved_manifest.read_bytes()
        manifest = LLMClientRuntimeManifest.model_validate_json(manifest_bytes)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise RuntimeBindingError(
            f"invalid llm_client runtime manifest {resolved_manifest}: {exc}"
        ) from exc

    imported_file = Path(inspect.getfile(llm_client)).resolve()
    git_root_text = _git(imported_file.parent, "rev-parse", "--show-toplevel")
    git_root = Path(git_root_text).resolve()
    actual_revision = _git(git_root, "rev-parse", "HEAD")
    tracked_status = _git(git_root, "status", "--porcelain", "--untracked-files=no")
    tracked_clean = not tracked_status

    if actual_revision != manifest.revision:
        raise RuntimeBindingError(
            "llm_client revision mismatch: "
            f"expected {manifest.revision}, imported {actual_revision} from {imported_file}"
        )
    if manifest.require_clean_worktree and not tracked_clean:
        raise RuntimeBindingError(
            f"llm_client tracked worktree is dirty at {git_root}; governed runs require "
            "the exact clean manifest revision"
        )

    return LLMClientRuntimeBinding(
        package=manifest.package,
        expected_revision=manifest.revision,
        actual_revision=actual_revision,
        imported_file=str(imported_file),
        git_root=str(git_root),
        tracked_worktree_clean=tracked_clean,
        manifest_path=str(resolved_manifest),
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
    )
