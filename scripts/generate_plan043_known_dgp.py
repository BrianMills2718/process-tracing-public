#!/usr/bin/env python3
"""Generate the frozen-shape Plan 043 known-DGP benchmark suite."""

from __future__ import annotations

import argparse
from pathlib import Path

from pt.validity_benchmark import DEFAULT_SEED, generate_bundle, write_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    bundle = generate_bundle(seed=args.seed)
    result = write_bundle(bundle, args.output_dir)
    manifest = result["manifest"]
    print(
        f"Generated {manifest['case_count']} cases "
        f"({manifest['held_out_case_count']} held out) at {args.output_dir}; "
        f"manifest receipt {result['receipt']['manifest_sha256']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
