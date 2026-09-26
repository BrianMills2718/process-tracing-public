#!/usr/bin/env python3
"""Compile the exact provider-free twenty-finalist selector packet for Plan 044."""

from __future__ import annotations

import argparse
from pathlib import Path

from pt.data_root import revolution_study_root
from pt.revolution_corpus import load_corpus_manifest
from pt.revolution_ncase_selection import (
    PreOutcomeFinalistPacket,
    assert_preoutcome_payload_shape,
    build_preoutcome_finalist_packet,
    load_ten_case_finalists,
    load_ten_case_selection_design,
    packet_json,
    preoutcome_selector_payload,
    sha256_path,
)
from pt.revolution_selection import load_case_inventory


ROOT = Path(__file__).resolve().parents[1]
DESIGN_PATH = ROOT / "input_text/revolution_study/ten_case_selection_design_v2.json"
FINALISTS_PATH = ROOT / "input_text/revolution_study/ten_case_finalists_v2.json"
CORPUS_MANIFEST_PATH = ROOT / "input_text/revolution_study/corpus_v1_manifest.json"
DEFAULT_CASE_INVENTORY_PATH = revolution_study_root() / "reconciliation/plan038_identity_v1/case_inventory.json"


def compile_packet(
    *, case_inventory_path: Path = DEFAULT_CASE_INVENTORY_PATH
) -> PreOutcomeFinalistPacket:
    design = load_ten_case_selection_design(DESIGN_PATH)
    finalists = load_ten_case_finalists(FINALISTS_PATH)
    cases, _ = load_case_inventory(case_inventory_path)
    corpus_manifest = load_corpus_manifest(CORPUS_MANIFEST_PATH)
    packet = build_preoutcome_finalist_packet(
        design=design,
        finalists=finalists,
        cases=cases,
        corpus_manifest=corpus_manifest,
        design_sha256=sha256_path(DESIGN_PATH),
        finalist_manifest_sha256=sha256_path(FINALISTS_PATH),
        case_inventory_sha256=sha256_path(case_inventory_path),
        corpus_manifest_sha256=sha256_path(CORPUS_MANIFEST_PATH),
    )
    assert_preoutcome_payload_shape(
        preoutcome_selector_payload(design=design, packet=packet, cases=cases)
    )
    return packet


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--case-inventory", type=Path, default=DEFAULT_CASE_INVENTORY_PATH
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = packet_json(compile_packet(case_inventory_path=args.case_inventory))
    if args.output:
        if args.output.exists() and args.output.read_text(encoding="utf-8") != payload:
            raise ValueError("refusing to overwrite a different finalist packet")
        if not args.output.exists():
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
