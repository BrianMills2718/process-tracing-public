#!/usr/bin/env python3
"""Provision and execute against the manifest-bound llm_client worktree."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "config" / "llm_client_runtime.json"


class RuntimeLauncherError(RuntimeError):
    """Raised when the durable runtime cannot be proven exact and clean."""


def _manifest_revision(manifest_path: Path = MANIFEST_PATH) -> str:
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeLauncherError(f"cannot read runtime manifest: {exc}") from exc
    revision = payload.get("revision")
    if not isinstance(revision, str) or len(revision) != 40:
        raise RuntimeLauncherError("runtime manifest revision must be 40 hexadecimal characters")
    try:
        int(revision, 16)
    except ValueError as exc:
        raise RuntimeLauncherError("runtime manifest revision must be hexadecimal") from exc
    return revision


def runtime_path(
    revision: str,
    *,
    runtime_root: Path | None = None,
) -> Path:
    root = runtime_root or Path(
        os.getenv(
            "PT_LLM_CLIENT_RUNTIME_ROOT",
            str(Path.home() / ".local" / "share" / "process_tracing" / "llm_client"),
        )
    )
    return root.expanduser().resolve() / revision


def _git(repo: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeLauncherError(f"Git command failed at {repo}: {exc}") from exc
    return result.stdout.strip()


def validate_runtime(path: Path, revision: str) -> Path:
    resolved = path.expanduser().resolve()
    if not resolved.is_dir():
        raise RuntimeLauncherError(
            f"bound llm_client runtime is not provisioned at {resolved}"
        )
    root = Path(_git(resolved, "rev-parse", "--show-toplevel")).resolve()
    if root != resolved:
        raise RuntimeLauncherError(
            f"bound runtime Git root mismatch: expected {resolved}, observed {root}"
        )
    actual = _git(resolved, "rev-parse", "HEAD")
    if actual != revision:
        raise RuntimeLauncherError(
            f"bound runtime revision mismatch: expected {revision}, observed {actual}"
        )
    status = _git(resolved, "status", "--porcelain", "--untracked-files=no")
    if status:
        raise RuntimeLauncherError(f"bound runtime has tracked changes at {resolved}")
    package = resolved / "llm_client" / "__init__.py"
    if not package.is_file():
        raise RuntimeLauncherError(f"llm_client package is missing from {resolved}")
    return resolved


def provision_runtime(
    *,
    manifest_path: Path = MANIFEST_PATH,
    source_repo: Path | None = None,
    runtime_root: Path | None = None,
) -> Path:
    revision = _manifest_revision(manifest_path)
    target = runtime_path(revision, runtime_root=runtime_root)
    if target.exists():
        return validate_runtime(target, revision)

    source = (
        source_repo
        or Path(os.getenv("LLM_CLIENT_SOURCE_REPO", str(Path.home() / "projects" / "llm_client")))
    ).expanduser().resolve()
    if not source.is_dir():
        raise RuntimeLauncherError(f"llm_client source repository not found: {source}")
    _git(source, "cat-file", "-e", f"{revision}^{{commit}}")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            ["git", "-C", str(source), "worktree", "add", "--detach", str(target), revision],
            check=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeLauncherError(f"failed to provision {target}: {exc}") from exc
    return validate_runtime(target, revision)


def bound_environment(
    path: Path,
    *,
    repo_root: Path = REPO_ROOT,
    manifest_path: Path = MANIFEST_PATH,
) -> dict[str, str]:
    env = os.environ.copy()
    current = env.get("PYTHONPATH")
    entries = [str(path), str(repo_root)]
    if current:
        entries.append(current)
    env["PYTHONPATH"] = os.pathsep.join(entries)
    env["PT_LLM_CLIENT_RUNTIME_REVISION"] = _manifest_revision(manifest_path)
    try:
        manifest_digest = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    except OSError as exc:
        raise RuntimeLauncherError(f"cannot hash runtime manifest: {exc}") from exc
    env["PT_LLM_CLIENT_CONFIG_SHA256"] = f"sha256:{manifest_digest}"
    return env


def run_bound(module: str, args: list[str]) -> None:
    revision = _manifest_revision()
    path = validate_runtime(runtime_path(revision), revision)
    env = bound_environment(path)
    os.execvpe(
        sys.executable,
        [sys.executable, "-m", module, *args],
        env,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("provision")
    subparsers.add_parser("check")
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("module")
    run_parser.add_argument("args", nargs=argparse.REMAINDER)
    parsed = parser.parse_args(argv)

    try:
        revision = _manifest_revision()
        if parsed.command == "provision":
            path = provision_runtime()
            print(path)
            return 0
        if parsed.command == "check":
            print(validate_runtime(runtime_path(revision), revision))
            return 0
        if parsed.command == "run":
            run_bound(parsed.module, parsed.args)
            raise AssertionError("os.execvpe returned unexpectedly")
    except RuntimeLauncherError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    raise AssertionError(f"unhandled command: {parsed.command}")


if __name__ == "__main__":
    raise SystemExit(main())
