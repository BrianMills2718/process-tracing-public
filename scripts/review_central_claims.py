"""Run resumable atomic source-span review against one frozen PT result."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

from pt.llm import DEFAULT_MODEL, llm_run_config
from pt.pass_central_claim_review import run_central_claim_review
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import ProcessTracingResult


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", required=True, type=Path, help="Frozen result.json to review")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for resumable target artifacts and aggregate result",
    )
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--target-id", action="append", dest="target_ids")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-budget", required=True, type=float)
    parser.add_argument("--reasoning-effort", required=True)
    parser.add_argument("--model-justification", required=True)
    parser.add_argument("--llm-timeout", type=int, default=300)
    parser.add_argument(
        "--num-retries",
        type=int,
        default=None,
        help="Override structured-call retries for this review; default keeps the pipeline policy.",
    )
    args = parser.parse_args(argv)

    # This executable has completed its entrypoint inventory. Require outer-run
    # custody before any public LLM call can reserve budget or dispatch.
    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    os.environ["LLM_CLIENT_TIMEOUT_POLICY"] = "allow"

    from llm_client import ObservedRun, get_observed_run

    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    with ObservedRun(
        project="process_tracing",
        operation="central_claim_review",
        executable="scripts/review_central_claims.py",
        root_trace_id=args.trace_id,
        runtime_revision=runtime_revision,
        config_sha256=config_sha256,
        requested_model=args.model.strip() or None,
        reasoning_effort=args.reasoning_effort.strip() or None,
        max_budget=args.max_budget if math.isfinite(args.max_budget) and args.max_budget > 0 else None,
    ) as observed_run:
        observed_run.set_phase("input_validation")
        if not args.result.is_file():
            parser.error(f"result not found: {args.result}")
        if not args.model.strip():
            parser.error("--model must not be blank")
        if not math.isfinite(args.max_budget) or args.max_budget <= 0:
            parser.error("--max-budget must be finite and positive")
        if not args.reasoning_effort.strip():
            parser.error("--reasoning-effort must not be blank")
        if not args.model_justification.strip():
            parser.error("--model-justification must not be blank")
        if args.llm_timeout <= 0:
            parser.error("--llm-timeout must be positive")
        if args.num_retries is not None and args.num_retries < 0:
            parser.error("--num-retries must be non-negative")

        observed_run.set_phase("runtime_validation")
        runtime_binding = validate_llm_client_runtime()
        if runtime_revision != runtime_binding.actual_revision:
            raise RuntimeError(
                "launcher runtime revision does not match validated import: "
                f"launcher={runtime_revision!r}, validated={runtime_binding.actual_revision!r}"
            )
        expected_config_sha256 = f"sha256:{runtime_binding.manifest_sha256}"
        if config_sha256 != expected_config_sha256:
            raise RuntimeError(
                "launcher config digest does not match validated manifest: "
                f"launcher={config_sha256!r}, validated={expected_config_sha256!r}"
            )

        observed_run.set_phase("result_loading")
        result = ProcessTracingResult.model_validate_json(
            args.result.read_text(encoding="utf-8")
        )
        if result.mechanism_trace is None:
            raise ValueError("frozen result has no mechanism trace")

        observed_run.set_phase("provenance")
        args.output_dir.mkdir(parents=True, exist_ok=True)
        provenance = {
            "input_result": str(args.result),
            "input_result_sha256": _sha256(args.result),
            "trace_id": args.trace_id,
            "observed_run_id": observed_run.run_id,
            "root_trace_id": observed_run.root_trace_id,
            "runtime_binding": runtime_binding.model_dump(mode="json"),
            "model": args.model,
            "max_budget": args.max_budget,
            "reasoning_effort": args.reasoning_effort,
            "model_justification": args.model_justification,
            "llm_timeout_seconds": args.llm_timeout,
            "num_retries": args.num_retries,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        (args.output_dir / f"review_provenance.{args.trace_id}.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
        )

        observed_run.set_phase("central_claim_review")
        with llm_run_config(
            max_budget=args.max_budget,
            reasoning_effort=args.reasoning_effort,
            model_justification=args.model_justification,
            llm_timeout=args.llm_timeout,
        ):
            review = run_central_claim_review(
                result.extraction,
                result.mechanism_trace,
                result.synthesis,
                hypothesis_space=result.hypothesis_space,
                absence=result.absence,
                model=args.model,
                trace_id=observed_run.child_trace_id("central_claim_review"),
                output_dir=args.output_dir,
                target_ids=set(args.target_ids) if args.target_ids else None,
                num_retries=args.num_retries,
                testing=result.testing,
                bayesian=result.bayesian,
                diagnostic_matrix=result.diagnostic_matrix,
                discriminator_audit_resolution=result.discriminator_audit_resolution,
            )

        observed_run.set_phase("result_write")
        (args.output_dir / "central_claim_review.json").write_text(
            json.dumps(review.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )

    run_record = get_observed_run(observed_run.run_id)
    print(f"review: {args.output_dir / 'central_claim_review.json'}")
    print(f"status: {review.status}")
    print(f"observed_run: {run_record.run_id} ({run_record.status})")
    return 0 if review.status == "accepted" else 2


if __name__ == "__main__":
    raise SystemExit(main())
