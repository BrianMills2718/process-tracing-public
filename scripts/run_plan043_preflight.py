#!/usr/bin/env python3
"""Run the provider-free Plan 043 build-adequacy preflight.

This command uses a deterministic oracle adapter. It cannot make a claim about
LLM quality and deliberately has no paid/model execution option.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from pt.validity_benchmark import (
    DEFAULT_SEED,
    canonical_bytes,
    generate_bundle,
    preflight_readout,
    verify_written_bundle,
    write_bundle,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    bundle = generate_bundle(seed=args.seed)
    write_bundle(bundle, args.output_dir)
    verify_written_bundle(args.output_dir)
    manifest_bytes = (args.output_dir / "case_manifest.json").read_bytes()
    readout = preflight_readout(bundle, hashlib.sha256(manifest_bytes).hexdigest())
    (args.output_dir / "preflight_readout.json").write_bytes(canonical_bytes(readout) + b"\n")
    if not readout.build_adequacy_passed:
        raise RuntimeError("Plan 043 build-adequacy preflight failed")
    print(
        f"Plan 043 provider-free preflight passed: {readout.held_out_cases} held-out cases, "
        f"{len(readout.metrics)} metrics, {len(readout.controls)} corruption/control checks. "
        "No empirical model claim is licensed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
