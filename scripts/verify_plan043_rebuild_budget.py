#!/usr/bin/env python3
"""Verify the frozen Plan 043 budget against the installed shared runtime."""

from __future__ import annotations

import json

import litellm

from pt.revolution_rebuild_plan import (
    AGGREGATE_ADMISSION_CAP_USD,
    INPUT_COST_PER_TOKEN_USD,
    OUTPUT_COST_PER_TOKEN_USD,
    execution_plan_sha256,
)
from scripts.compile_plan043_revolution_rebuild import compile_plan


def verify_budget() -> dict:
    pricing = litellm.model_cost.get("gpt-5.6-luna")
    if not pricing:
        raise ValueError("installed runtime lacks Luna pricing")
    observed = {
        "input": pricing.get("input_cost_per_token"),
        "output": pricing.get("output_cost_per_token"),
    }
    expected = {
        "input": INPUT_COST_PER_TOKEN_USD,
        "output": OUTPUT_COST_PER_TOKEN_USD,
    }
    if observed != expected:
        raise ValueError(f"Luna pricing drift: expected {expected}, observed {observed}")
    plan = compile_plan()
    covered = plan.base_cost_bound_usd * plan.contingency_multiplier
    if covered > AGGREGATE_ADMISSION_CAP_USD:
        raise ValueError("frozen cap no longer covers conservative task bounds")
    return {
        "schema_version": "plan043-rebuild-budget-verification/v1",
        "execution_plan_sha256": execution_plan_sha256(plan),
        "task_count": len(plan.tasks),
        "conservative_input_token_bound": plan.conservative_input_token_bound,
        "maximum_output_token_bound": plan.maximum_output_token_bound,
        "base_cost_bound_usd": plan.base_cost_bound_usd,
        "contingency_multiplier": plan.contingency_multiplier,
        "covered_cost_usd": covered,
        "aggregate_admission_cap_usd": plan.aggregate_admission_cap_usd,
        "paid_exposure_authorized": plan.paid_exposure_authorized,
    }


if __name__ == "__main__":
    print(json.dumps(verify_budget(), indent=2, sort_keys=True))
