"""Run one governed terminal-only repair from a frozen process-tracing result."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import cast

from pt.frozen_terminal_repair import (
    TerminalRepairConstraint,
    TerminalRepairPlan,
    load_frozen_terminal_baseline,
    run_frozen_terminal_repair,
)
from pt.llm import DEFAULT_MODEL, LLMError, llm_run_config
from pt.pass_central_claim_review import _review_targets
from pt.report import generate_report, require_publishable_result
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import (
    CentralClaimEntailmentReview,
    MechanismAuditResolution,
    MechanismTraceResult,
    SynthesisResult,
)

# A full central-claim review makes roughly 2 LLM calls per target (an
# inventory extraction call plus a review call); a 2026-08-18 incident where
# 13 back-to-back repair rounds each paid full price for a ~70-80-claim
# review burned ~$42 in a single hour. Above this many targets, a run with
# no --initial-review (so nothing can be carried forward - see
# pt.pass_central_claim_review's carry_forward mechanism) requires an
# explicit --acknowledge-full-review-cost to proceed.
FULL_REVIEW_TARGET_WARNING_THRESHOLD = 10


REPO_ROOT = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def _failure_message(exc: Exception) -> str:
    """Keep semantic failures useful without serving raw provider responses."""

    if isinstance(exc, LLMError):
        return (
            "Terminal LLM call failed; inspect the durable llm_client lifecycle "
            "using trace_id and observed_run_id."
        )
    return str(exc)


def full_review_cost_guard_message(
    review_target_count: int,
    *,
    has_initial_review: bool,
    acknowledged: bool,
) -> str | None:
    """Return a blocking error message, or None if the run may proceed.

    Fires only when a run would review every target from scratch (no
    --initial-review, so nothing can be carried forward) above the warning
    threshold, and the operator has not explicitly acknowledged that cost.
    """

    if has_initial_review or acknowledged:
        return None
    if review_target_count <= FULL_REVIEW_TARGET_WARNING_THRESHOLD:
        return None
    return (
        f"this result has {review_target_count} central-claim review "
        f"targets (over the {FULL_REVIEW_TARGET_WARNING_THRESHOLD}-target "
        "warning threshold) and no --initial-review was given, so every "
        "target will be reviewed from scratch at full cost (roughly 2 LLM "
        "calls per target). Pass --initial-review <path to a prior "
        "central_claim_review.json> if one exists so unchanged claims are "
        "carried forward for free, or pass --acknowledge-full-review-cost "
        "to proceed anyway (e.g. for a genuine first full review)."
    )


def require_durable_output_dir(path: Path) -> Path:
    """Reject promotion artifacts stored inside a disposable repository checkout."""

    resolved = path.expanduser().resolve()
    try:
        resolved.relative_to(REPO_ROOT)
    except ValueError:
        return resolved
    raise ValueError(
        "--output-dir for a terminal promotion run must be outside the repository "
        "checkout; use ~/projects/data/process_tracing or another preserved data root"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--constraint", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-budget", required=True, type=float)
    parser.add_argument("--reasoning-effort", required=True)
    parser.add_argument("--model-justification", required=True)
    parser.add_argument("--llm-timeout", type=int, default=300)
    parser.add_argument("--terminal-num-retries", type=int, default=0)
    parser.add_argument("--terminal-mechanism-repair-attempts", type=int, default=0)
    parser.add_argument("--mechanism-candidate", type=Path)
    parser.add_argument("--expected-mechanism-candidate-sha256")
    parser.add_argument("--mechanism-audit-resolution", type=Path)
    parser.add_argument("--expected-mechanism-audit-resolution-sha256")
    parser.add_argument("--synthesis", type=Path)
    parser.add_argument("--expected-synthesis-sha256")
    parser.add_argument(
        "--initial-review",
        type=Path,
        help=(
            "Path to a prior CentralClaimEntailmentReview JSON. When set, "
            "the central-claim review carries forward any target whose "
            "exact review dependencies (evidence, artifacts, prose) are "
            "unchanged since that review, skipping its LLM calls entirely, "
            "instead of reviewing the full claim set from scratch."
        ),
    )
    parser.add_argument(
        "--acknowledge-full-review-cost",
        action="store_true",
        help=(
            "Required to proceed when --initial-review is omitted and the "
            f"result has more than {FULL_REVIEW_TARGET_WARNING_THRESHOLD} "
            "review targets - such a run pays full price for every claim. "
            "Pass --initial-review instead whenever a prior review exists."
        ),
    )
    parser.add_argument(
        "--surgical-synthesis-repair",
        action="store_true",
        help=(
            "Patch only the rejected synthesis prose instead of regenerating "
            "the whole synthesis pass. Requires a synthesis-only constraint."
        ),
    )
    parser.add_argument(
        "--surgical-mechanism-repair",
        action="store_true",
        help=(
            "Reuse the accepted mechanism trace unchanged and let the "
            "independent mechanism audit's own per-edge/stage correction "
            "apply directly, instead of regenerating the whole DAG. Requires "
            "a stage or transition constraint."
        ),
    )
    args = parser.parse_args(argv)

    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    os.environ["LLM_CLIENT_TIMEOUT_POLICY"] = "allow"

    from llm_client import ObservedRun, get_observed_run

    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    with ObservedRun(
        project="process_tracing",
        operation="frozen_terminal_repair",
        executable="scripts/repair_frozen_terminal.py",
        root_trace_id=args.trace_id,
        runtime_revision=runtime_revision,
        config_sha256=config_sha256,
        requested_model=args.model.strip() or None,
        reasoning_effort=args.reasoning_effort.strip() or None,
        max_budget=(
            args.max_budget
            if math.isfinite(args.max_budget) and args.max_budget > 0
            else None
        ),
    ) as observed_run:
        observed_run.set_phase("input_validation")
        if not args.result.is_file():
            parser.error(f"result not found: {args.result}")
        if not args.constraint.is_file():
            parser.error(f"constraint not found: {args.constraint}")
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
        if args.terminal_num_retries < 0:
            parser.error("--terminal-num-retries must be non-negative")
        if args.terminal_mechanism_repair_attempts < 0:
            parser.error("--terminal-mechanism-repair-attempts must be non-negative")
        args.output_dir = require_durable_output_dir(args.output_dir)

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

        observed_run.set_phase("baseline_loading")
        constraint_payload = json.loads(args.constraint.read_text(encoding="utf-8"))
        constraint = (
            TerminalRepairPlan.model_validate(constraint_payload)
            if "directives" in constraint_payload
            else TerminalRepairConstraint.model_validate(constraint_payload)
        )
        baseline = load_frozen_terminal_baseline(args.result)

        def load_resume(
            path: Path | None,
            expected_sha256: str | None,
            *,
            label: str,
            model_type: type[MechanismTraceResult]
            | type[MechanismAuditResolution]
            | type[SynthesisResult],
        ) -> MechanismTraceResult | MechanismAuditResolution | SynthesisResult | None:
            if (path is None) != (expected_sha256 is None):
                parser.error(f"{label} resume requires both path and expected SHA-256")
            if path is None:
                return None
            if not path.is_file():
                parser.error(f"{label} not found: {path}")
            if _sha256(path) != expected_sha256:
                parser.error(f"{label} does not match expected SHA-256")
            return model_type.model_validate_json(path.read_text(encoding="utf-8"))

        mechanism_candidate = load_resume(
            args.mechanism_candidate,
            args.expected_mechanism_candidate_sha256,
            label="mechanism candidate",
            model_type=MechanismTraceResult,
        )
        mechanism_candidate = cast(MechanismTraceResult | None, mechanism_candidate)
        mechanism_audit_resolution = load_resume(
            args.mechanism_audit_resolution,
            args.expected_mechanism_audit_resolution_sha256,
            label="mechanism audit resolution",
            model_type=MechanismAuditResolution,
        )
        mechanism_audit_resolution = cast(
            MechanismAuditResolution | None,
            mechanism_audit_resolution,
        )
        synthesis = load_resume(
            args.synthesis,
            args.expected_synthesis_sha256,
            label="synthesis",
            model_type=SynthesisResult,
        )
        synthesis = cast(SynthesisResult | None, synthesis)
        if mechanism_audit_resolution is not None and mechanism_candidate is None:
            parser.error("mechanism audit resume requires --mechanism-candidate")
        if synthesis is not None and mechanism_audit_resolution is None:
            parser.error("synthesis resume requires --mechanism-audit-resolution")

        initial_review: CentralClaimEntailmentReview | None = None
        if args.initial_review is not None:
            if not args.initial_review.is_file():
                parser.error(f"initial review not found: {args.initial_review}")
            initial_review = CentralClaimEntailmentReview.model_validate_json(
                args.initial_review.read_text(encoding="utf-8")
            )

        observed_run.set_phase("cost_guard")
        if baseline.result.mechanism_trace is None or baseline.result.synthesis is None:
            parser.error("frozen terminal result lacks a mechanism trace or synthesis")
        review_target_count = len(
            _review_targets(baseline.result.mechanism_trace, baseline.result.synthesis)
        )
        guard_message = full_review_cost_guard_message(
            review_target_count,
            has_initial_review=initial_review is not None,
            acknowledged=args.acknowledge_full_review_cost,
        )
        if guard_message is not None:
            parser.error(guard_message)

        observed_run.set_phase("provenance")
        args.output_dir.mkdir(parents=True, exist_ok=True)
        provenance = {
            "input_result": str(args.result),
            "input_result_sha256": _sha256(args.result),
            "constraint": str(args.constraint),
            "constraint_sha256": _sha256(args.constraint),
            "constraint_payload": constraint.model_dump(mode="json"),
            "immutable_field_sha256": baseline.immutable_field_sha256,
            "trace_id": args.trace_id,
            "observed_run_id": observed_run.run_id,
            "root_trace_id": observed_run.root_trace_id,
            "model": args.model,
            "max_budget": args.max_budget,
            "reasoning_effort": args.reasoning_effort,
            "model_justification": args.model_justification,
            "llm_timeout_seconds": args.llm_timeout,
            "terminal_num_retries": args.terminal_num_retries,
            "terminal_mechanism_repair_attempts": (
                args.terminal_mechanism_repair_attempts
            ),
            "surgical_synthesis_repair": args.surgical_synthesis_repair,
            "surgical_mechanism_repair": args.surgical_mechanism_repair,
            "initial_review": str(args.initial_review) if args.initial_review else None,
            "review_target_count": review_target_count,
            "resume_artifacts": {
                "mechanism_candidate": (
                    {
                        "path": str(args.mechanism_candidate),
                        "sha256": args.expected_mechanism_candidate_sha256,
                    }
                    if args.mechanism_candidate
                    else None
                ),
                "mechanism_audit_resolution": (
                    {
                        "path": str(args.mechanism_audit_resolution),
                        "sha256": args.expected_mechanism_audit_resolution_sha256,
                    }
                    if args.mechanism_audit_resolution
                    else None
                ),
                "synthesis": (
                    {
                        "path": str(args.synthesis),
                        "sha256": args.expected_synthesis_sha256,
                    }
                    if args.synthesis
                    else None
                ),
            },
            "runtime_binding": runtime_binding.model_dump(mode="json"),
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        _write_json(args.output_dir / "terminal_repair_provenance.json", provenance)

        try:
            observed_run.set_phase("terminal_repair")
            with llm_run_config(
                max_budget=args.max_budget,
                reasoning_effort=args.reasoning_effort,
                model_justification=args.model_justification,
                llm_timeout=args.llm_timeout,
            ):
                outcome = run_frozen_terminal_repair(
                    baseline,
                    constraint,
                    model=args.model,
                    trace_id=observed_run.child_trace_id("terminal_repair"),
                    output_dir=args.output_dir,
                    terminal_num_retries=args.terminal_num_retries,
                    terminal_mechanism_repair_attempts=(
                        args.terminal_mechanism_repair_attempts
                    ),
                    mechanism_candidate=mechanism_candidate,
                    mechanism_audit_resolution=mechanism_audit_resolution,
                    synthesis=synthesis,
                    initial_review=initial_review,
                    surgical_synthesis_repair=args.surgical_synthesis_repair,
                    surgical_mechanism_repair=args.surgical_mechanism_repair,
                )
            observed_run.set_phase("result_validation")
            result = outcome.result.model_copy(
                update={
                    "llm_client_runtime": runtime_binding,
                    "llm_timeout_seconds": args.llm_timeout,
                }
            )
            require_publishable_result(result)
            result_path = args.output_dir / "result.json"
            result_path.write_text(
                result.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
            (args.output_dir / "report.html").write_text(
                generate_report(result), encoding="utf-8"
            )
            (args.output_dir / "terminal_repair_failure.json").unlink(
                missing_ok=True
            )
        except Exception as exc:
            _write_json(
                args.output_dir / "terminal_repair_failure.json",
                {
                    "trace_id": args.trace_id,
                    "observed_run_id": observed_run.run_id,
                    "failed_at": datetime.now(timezone.utc).isoformat(),
                    "error_type": type(exc).__name__,
                    "error": _failure_message(exc),
                },
            )
            raise

        observed_run.set_phase("completion")
        _write_json(
            args.output_dir / "terminal_repair_completion.json",
            {
                "trace_id": args.trace_id,
                "observed_run_id": observed_run.run_id,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "result_sha256": _sha256(result_path),
                "immutable_field_sha256": baseline.immutable_field_sha256,
            },
        )

    run_record = get_observed_run(observed_run.run_id)
    print(f"result: {result_path}")
    print(f"report: {args.output_dir / 'report.html'}")
    print(f"observed_run: {run_record.run_id} ({run_record.status})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
