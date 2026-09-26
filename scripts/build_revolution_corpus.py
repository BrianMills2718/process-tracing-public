#!/usr/bin/env python3
"""Build or replay the Plan 038 version-pinned revolution discovery corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from pt.revolution_corpus import build_revolution_corpus, replay_revolution_corpus


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DESIGN = REPO_ROOT / "input_text/revolution_study/study_design_v1.json"
DEFAULT_MANIFEST = REPO_ROOT / "input_text/revolution_study/corpus_v1_manifest.json"
DEFAULT_LEGACY_ROOT = REPO_ROOT / "input_text/revolutions"


def default_data_root() -> Path:
    """Return the same durable data-root convention as the workbench."""

    root = Path(
        os.environ.get(
            "PT_DATA_ROOT",
            str(Path.home() / "projects" / "data" / "process_tracing"),
        )
    )
    return root.expanduser().resolve() / "revolution_study/v1"


def implementation_revision() -> str:
    """Hash the exact implementation and frozen design used for acquisition."""

    digest = hashlib.sha256()
    for relative_path in (
        "input_text/revolution_study/study_design_v1.json",
        "pt/revolution_corpus.py",
        "pt/schemas_study.py",
        "scripts/build_revolution_corpus.py",
    ):
        path = REPO_ROOT / relative_path
        digest.update(relative_path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return f"sha256:{digest.hexdigest()}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        choices=("build", "replay"),
        default="build",
    )
    parser.add_argument("--design", type=Path, default=DEFAULT_DESIGN)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--data-root", type=Path, default=default_data_root())
    parser.add_argument("--legacy-root", type=Path, default=DEFAULT_LEGACY_ROOT)
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Replay local bytes and hashes without querying immutable revisions.",
    )
    parser.add_argument(
        "--restore-missing",
        action="store_true",
        help="Rehydrate wholly missing local source pairs from pinned revisions.",
    )
    args = parser.parse_args()

    if args.command == "build":
        manifest = build_revolution_corpus(
            design_path=args.design.resolve(),
            manifest_path=args.manifest.resolve(),
            data_root=args.data_root.expanduser().resolve(),
            legacy_root=args.legacy_root.resolve(),
            build_revision=implementation_revision(),
        )
        summary = {
            "action": "built",
            "manifest": str(args.manifest.resolve()),
            "data_root": str(args.data_root.expanduser().resolve()),
            "aggregate_sha256": manifest.aggregate_sha256,
            "candidate_count": len(manifest.candidates),
            "source_count": len(manifest.sources),
            "source_bytes": manifest.source_bytes,
            "omission_count": len(manifest.omissions),
            "legacy_input_count": len(manifest.legacy_inputs),
            "legacy_unpinned_count": sum(
                item.disposition == "legacy_unpinned"
                for item in manifest.legacy_inputs
            ),
            "semantic_call_count": manifest.semantic_call_count,
        }
    else:
        receipt = replay_revolution_corpus(
            manifest_path=args.manifest.resolve(),
            data_root=args.data_root.expanduser().resolve(),
            verify_remote=not args.local_only,
            restore_missing=args.restore_missing,
        )
        summary = {"action": "replayed", **receipt.as_dict()}
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
