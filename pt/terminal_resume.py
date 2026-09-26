"""Provider-free preflight for resuming only the terminal claim review."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from pt.llm import llm_run_config, validate_reasoning_routes
from pt.pass_central_claim_review import (
    inspect_central_claim_review_resume,
    require_central_claim_review_integrity,
    run_central_claim_review,
)
from pt.schemas import ProcessTracingResult


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate a retained ProcessTracingResult and its hash-bound terminal "
            "review checkpoints without reading source text or calling an LLM."
        )
    )
    parser.add_argument("result", type=Path, help="Retained result_base.json")
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Pipeline output directory (defaults to the result file's directory)",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Run only the missing terminal-review calls after a valid preflight",
    )
    parser.add_argument("--target-id", help="Run one target as a bounded canary")
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-budget", type=float, default=0.10)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument(
        "--model-justification",
        default="Complete the hash-bound terminal claim review without rerunning upstream analysis.",
    )
    parser.add_argument("--llm-timeout", type=int, default=300)
    parser.add_argument("--trace-id")
    parser.add_argument(
        "--result-output",
        type=Path,
        help="Completed result path (defaults to result_terminal.json beside the base)",
    )
    return parser


def _load_result(path: Path) -> ProcessTracingResult:
    try:
        return ProcessTracingResult.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read retained process-tracing result: {path}") from exc
    except ValidationError as exc:
        raise ValueError(f"invalid retained process-tracing result: {path}") from exc


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = _load_result(args.result)
        if result.central_claim_review is not None:
            raise ValueError(
                "retained result already contains a terminal central-claim review"
            )
        if result.mechanism_trace is None:
            raise ValueError("retained result has no mechanism trace to review")
        plan = inspect_central_claim_review_resume(
            result.extraction,
            result.mechanism_trace,
            result.synthesis,
            output_dir=args.output_dir or args.result.parent,
            hypothesis_space=result.hypothesis_space,
            absence=result.absence,
            testing=result.audited_testing,
            bayesian=result.bayesian,
            diagnostic_matrix=result.diagnostic_matrix,
            discriminator_audit_resolution=result.discriminator_audit_resolution,
        )
    except ValueError as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, indent=2))
        return 2

    payload = plan.model_dump(mode="json")
    payload["status"] = "ready" if plan.ready_to_run else "blocked"
    payload["remaining_calls"] = len(plan.calls)
    payload["remaining_prompt_bytes"] = sum(call.prompt_bytes for call in plan.calls)
    if not args.execute or not plan.ready_to_run:
        print(json.dumps(payload, indent=2))
        return 0 if plan.ready_to_run else 2

    if args.max_budget <= 0 or args.max_budget > 1:
        print(
            json.dumps(
                {
                    "status": "blocked",
                    "error": "--max-budget must be greater than 0 and no more than $1",
                },
                indent=2,
            )
        )
        return 2
    if args.llm_timeout <= 0:
        print(
            json.dumps(
                {"status": "blocked", "error": "--llm-timeout must be positive"},
                indent=2,
            )
        )
        return 2

    trace_id = args.trace_id or f"terminal-{uuid4().hex[:12]}"
    model = args.model or "openrouter/openai/gpt-5.6-luna"
    validate_reasoning_routes([model], reasoning_effort=args.reasoning_effort)
    with llm_run_config(
        max_budget=args.max_budget,
        budget_scope_trace_id=trace_id,
        budget_scope_mode="sequential",
        reasoning_effort=args.reasoning_effort,
        model_justification=args.model_justification,
        llm_timeout=args.llm_timeout,
    ):
        review = run_central_claim_review(
            result.extraction,
            result.mechanism_trace,
            result.synthesis,
            output_dir=args.output_dir or args.result.parent,
            hypothesis_space=result.hypothesis_space,
            absence=result.absence,
            testing=result.audited_testing,
            bayesian=result.bayesian,
            diagnostic_matrix=result.diagnostic_matrix,
            discriminator_audit_resolution=result.discriminator_audit_resolution,
            model=model,
            trace_id=trace_id,
            target_ids={args.target_id} if args.target_id else None,
            num_retries=0,
            workers=1,
            validation_repair_attempts=0,
        )

    if args.target_id:
        refreshed = inspect_central_claim_review_resume(
            result.extraction,
            result.mechanism_trace,
            result.synthesis,
            output_dir=args.output_dir or args.result.parent,
            hypothesis_space=result.hypothesis_space,
            absence=result.absence,
            testing=result.audited_testing,
            bayesian=result.bayesian,
            diagnostic_matrix=result.diagnostic_matrix,
            discriminator_audit_resolution=result.discriminator_audit_resolution,
        )
        print(
            json.dumps(
                {
                    "status": "canary_complete",
                    "trace_id": trace_id,
                    "target_id": args.target_id,
                    "remaining_calls": len(refreshed.calls),
                    "invalid_checkpoints": refreshed.invalid_checkpoints,
                },
                indent=2,
            )
        )
        return 0

    require_central_claim_review_integrity(
        review,
        result.extraction,
        result.mechanism_trace,
        result.synthesis,
        hypothesis_space=result.hypothesis_space,
        absence=result.absence,
        testing=result.audited_testing,
        bayesian=result.bayesian,
        diagnostic_matrix=result.diagnostic_matrix,
        discriminator_audit_resolution=result.discriminator_audit_resolution,
    )
    completed = result.model_copy(update={"central_claim_review": review})
    result_output = args.result_output or args.result.with_name("result_terminal.json")
    temporary_output = result_output.with_suffix(result_output.suffix + ".tmp")
    temporary_output.write_text(
        completed.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_output.replace(result_output)
    print(
        json.dumps(
            {
                "status": "complete",
                "trace_id": trace_id,
                "result": str(result_output),
                "claims": len(review.claims),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
