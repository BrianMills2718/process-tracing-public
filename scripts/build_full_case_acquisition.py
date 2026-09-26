#!/usr/bin/env python3
"""Build a full-case evidence-gap agenda and optionally retrieve candidates."""

from __future__ import annotations

import argparse
from pathlib import Path

from pt.revolution_full_case import FullCaseStudy
from pt.revolution_full_case_acquisition import (
    build_full_case_acquisition_agenda,
    materialize_candidate_receipt,
)
from pt.revolution_full_case_projection import FullCaseComparativeProjection
from pt.revolution_source_development import write_json
from pt.source_acquisition import available_retrieval_providers, retrieve_for_plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-case", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--retrieve", action="store_true")
    parser.add_argument("--provider", action="append", dest="providers")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--queries-per-target", type=int, default=2)
    parser.add_argument("--cache-dir", type=Path)
    args = parser.parse_args()

    full_case = FullCaseStudy.model_validate_json(
        args.full_case.read_text(encoding="utf-8")
    )
    projection = FullCaseComparativeProjection.model_validate_json(
        args.projection.read_text(encoding="utf-8")
    )
    agenda = build_full_case_acquisition_agenda(
        full_case=full_case, projection=projection
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    agenda_path = args.output_dir / "acquisition_agenda.json"
    write_json(agenda_path, agenda)
    print(f"agenda: {agenda_path}")

    if args.retrieve:
        providers = available_retrieval_providers(args.providers)
        records = retrieve_for_plan(
            agenda.plan,
            providers=providers,
            top_k=args.top_k,
            queries_per_target=args.queries_per_target,
            cache_dir=args.cache_dir or args.output_dir / "retrieval-cache",
        )
        receipt = materialize_candidate_receipt(
            agenda=agenda, retrieval_records=records
        )
        receipt_path = args.output_dir / "candidate_receipt.json"
        write_json(receipt_path, receipt)
        print(f"candidates requiring review: {receipt_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
