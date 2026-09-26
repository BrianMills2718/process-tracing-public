#!/usr/bin/env python3
"""Inspect or explicitly dispatch the frozen Plan 043 historical rebuild."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

from pt.llm import call_llm, llm_run_config
from pt.revolution_rebuild_adapters import RevolutionRebuildStageAdapters
from pt.revolution_rebuild_runner import execute_rebuild_plan, inspect_rebuild_run


ROOT = Path(__file__).resolve().parents[1]
COMPILER_PATH = ROOT / "scripts" / "compile_plan043_revolution_rebuild.py"


def _compiler_module():
    spec = importlib.util.spec_from_file_location("plan043_rebuild_compiler", COMPILER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load frozen Plan 043 rebuild compiler")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()

    compiler = _compiler_module()
    plan = compiler.compile_plan()
    context = compiler.build_adapter_context(plan, run_root=args.run_root)
    adapters = RevolutionRebuildStageAdapters(context)
    if not args.authorize_paid_dispatch:
        receipt = inspect_rebuild_run(plan=plan, run_root=args.run_root)
        print(json.dumps(receipt.model_dump(mode="json"), indent=2))
        return 0

    def dispatch(task, prompt: str, logical_call_id: str) -> bytes:
        response = call_llm(
            prompt,
            adapters.response_model(task),
            task=f"process_tracing.plan043_rebuild.{task.stage}",
            trace_id=logical_call_id,
            model=plan.model,
            temperature=0.1,
            max_tokens=task.max_output_tokens,
            reasoning_effort=plan.reasoning_effort,
            model_justification=(
                "Frozen Plan 043 historical-stratum rebuild route."
            ),
            system=adapters.system_prompt(task),
        )
        return response.model_dump_json().encode()

    with llm_run_config(
        max_budget=plan.aggregate_admission_cap_usd,
        budget_scope_trace_id=plan.trace_id,
        reasoning_effort=plan.reasoning_effort,
        model_justification="Frozen Plan 043 historical-stratum rebuild route.",
    ):
        receipt = execute_rebuild_plan(
            plan=plan,
            run_root=args.run_root,
            render_prompt=adapters.render_prompt,
            dispatch=dispatch,
            dispatch_kind="paid",
            authorize_paid_dispatch=True,
            artifact_validator=adapters.validate_artifact,
        )
    print(json.dumps(receipt.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
