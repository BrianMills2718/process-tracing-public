#!/usr/bin/env python3
"""Build two blinded Plan 043 review packets from exact fresh artifacts."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from pt.revolution_review_packet_build import build_historical_review_packets


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--specification", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    receipt = build_historical_review_packets(
        specification_path=args.specification,
        output_dir=args.output_dir,
    )
    payload = json.dumps(receipt.model_dump(mode="json"), indent=2) + "\n"
    if args.receipt.exists() and args.receipt.read_text("utf-8") != payload:
        raise ValueError("refusing to overwrite a different build receipt")
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    if not args.receipt.exists():
        temporary = args.receipt.with_suffix(args.receipt.suffix + ".tmp")
        temporary.write_text(payload, encoding="utf-8")
        os.replace(temporary, args.receipt)
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
