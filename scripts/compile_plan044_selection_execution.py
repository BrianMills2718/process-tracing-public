#!/usr/bin/env python3
"""Compile the provider-free three-stage semantic selection plan for Plan 044."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pt.revolution_ncase_selection import (
    TenCaseSelectionExecutionPlan,
    compile_selection_execution_plan,
    load_ten_case_selection_design,
)
from pt.revolution_selection import load_case_inventory
from scripts.compile_plan044_ten_case_selection import (
    DEFAULT_CASE_INVENTORY_PATH,
    DESIGN_PATH,
    compile_packet,
)


def compile_plan(
    *, case_inventory_path: Path = DEFAULT_CASE_INVENTORY_PATH
) -> TenCaseSelectionExecutionPlan:
    design = load_ten_case_selection_design(DESIGN_PATH)
    packet = compile_packet(case_inventory_path=case_inventory_path)
    cases, _ = load_case_inventory(case_inventory_path)
    return compile_selection_execution_plan(
        design=design,
        packet=packet,
        cases=cases,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--case-inventory", type=Path, default=DEFAULT_CASE_INVENTORY_PATH
    )
    args = parser.parse_args()
    plan = compile_plan(case_inventory_path=args.case_inventory)
    print(json.dumps(plan.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
