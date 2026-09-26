#!/usr/bin/env python3
"""Prepare the governed Plan 043 model benchmark without dispatching a model.

This command creates a hash-bound public packet, separately sealed latent
answers, complete execution plan, runtime receipt, and resumable run manifest.
Paid dispatch is intentionally not exposed by this checkpoint.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from pt.llm import LUNA_MODEL, llm_run_config
from pt.runtime_binding import validate_llm_client_runtime
from pt.validity_benchmark import BenchmarkBundle, empirical_readout, generate_bundle
from pt.validity_benchmark_model import (
    ExecutionPlan,
    TaskReceipt,
    build_case_predictions,
    build_execution_plan,
    execute_frozen_task,
    execution_plan_sha256,
    require_paid_execution_custody,
    seal_complete_batch,
)


TRACE_ID = "plan043-likelihood-validity-v2"
MAX_SETTLED_COST_USD = 40.0
CANARY_MAX_SETTLED_COST_USD = 1.0
REASONING_EFFORT = "medium"
EXPECTED_MANIFEST_SHA256 = (
    "e466f753835e3a209d58d2ef90e6cba4637b230952c94b538df594539e82a521"
)
MAX_EXECUTION_SECONDS = 8 * 60 * 60


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def validate_launcher_binding(binding: Any) -> dict[str, str]:
    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    if runtime_revision != binding.actual_revision:
        raise RuntimeError("launcher runtime revision does not match validated import")
    if config_sha256 != f"sha256:{binding.manifest_sha256}":
        raise RuntimeError("launcher config digest does not match validated manifest")
    assert runtime_revision is not None
    assert config_sha256 is not None
    return {
        "runtime_revision": runtime_revision,
        "config_sha256": config_sha256,
    }


def validate_resume_directory(output_dir: Path) -> dict[str, Any]:
    """Reject partial, corrupted, exposed, or policy-drifted preparation state."""

    manifest_path = output_dir / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    lifecycle = manifest.get("lifecycle")
    if lifecycle not in {
        "prepared_unexposed",
        "execution_in_progress",
        "execution_complete",
        "finalized_pending_signoff",
    }:
        raise ValueError("run manifest has an invalid benchmark lifecycle")
    exposure_status = manifest.get(
        "decision_matrix_exposure_status",
        "unexposed" if lifecycle == "prepared_unexposed" else None,
    )
    if lifecycle == "prepared_unexposed":
        if manifest.get("model_calls") != 0 or exposure_status != "unexposed":
            raise ValueError("prepared run manifest records model exposure")
    elif manifest.get("model_calls") is not None or exposure_status == "unexposed":
        raise ValueError("exposed run manifest understates model-call custody")
    if manifest.get("trace_id") != TRACE_ID:
        raise ValueError("prepared run trace ID drift")
    if manifest.get("max_settled_cost_usd") != MAX_SETTLED_COST_USD:
        raise ValueError("prepared run budget drift")
    for relative, key in (
        (Path("public_packets.json"), "public_packets_sha256"),
        (Path("sealed/sealed_answers.json"), "sealed_answers_sha256"),
        (Path("execution_plan.json"), "execution_plan_file_sha256"),
    ):
        observed = sha256_bytes((output_dir / relative).read_bytes())
        if observed != manifest.get(key):
            raise ValueError(f"prepared run artifact hash drift: {relative}")
    plan = json.loads((output_dir / "execution_plan.json").read_text(encoding="utf-8"))
    canonical_plan_hash = sha256_bytes(
        json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()
    )
    if canonical_plan_hash != manifest.get("execution_plan_sha256"):
        raise ValueError("prepared execution plan semantic hash drift")
    plan_model = ExecutionPlan.model_validate(plan)
    attempted = manifest.get("decision_matrix_attempted_task_ids", [])
    terminal = manifest.get("decision_matrix_terminal_task_ids", [])
    plan_ids = {item.task_id for item in plan_model.tasks}
    if (
        not isinstance(attempted, list)
        or len(attempted) != len(set(attempted))
        or not set(attempted) <= plan_ids
    ):
        raise ValueError("decision-matrix attempted-task custody drift")
    if (
        not isinstance(terminal, list)
        or len(terminal) != len(set(terminal))
        or not set(terminal) <= set(attempted)
    ):
        raise ValueError("decision-matrix terminal-task custody drift")
    task_by_id = {item.task_id: item for item in plan_model.tasks}
    expected_bound = sum(task_by_id[item].logical_call_ceiling for item in attempted)
    if manifest.get("attempted_worst_case_call_bound", 0) != expected_bound:
        raise ValueError("decision-matrix attempted-call bound drift")
    receipt_ids = set(completed_receipts(output_dir))
    if set(terminal) != receipt_ids:
        raise ValueError("decision-matrix manifest/receipt custody drift")
    if lifecycle in {"execution_complete", "finalized_pending_signoff"} and set(terminal) != plan_ids:
        raise ValueError("complete lifecycle lacks terminal task coverage")
    execution_receipt_sha256 = manifest.get("execution_receipt_sha256")
    if execution_receipt_sha256 is not None:
        execution_receipt_path = output_dir / "execution_receipt.json"
        if (
            not execution_receipt_path.is_file()
            or sha256_bytes(execution_receipt_path.read_bytes())
            != execution_receipt_sha256
        ):
            raise ValueError("execution receipt hash drift")
    return manifest


def validate_execution_checkout(
    output_dir: Path, *, repo_root: Path
) -> dict[str, str]:
    """Bind paid dispatch and finalization to the prepared executable revision."""

    manifest = validate_resume_directory(output_dir)
    observed = require_paid_execution_custody(
        repo_root,
        expected_manifest_sha256=manifest["case_manifest_sha256"],
    )
    if manifest.get("custody") != observed:
        raise ValueError(
            "prepared benchmark executable revision drift; prepare a fresh "
            "unexposed run from the accepted clean revision"
        )
    return observed


def update_execution_custody(
    output_dir: Path,
    *,
    plan: ExecutionPlan,
    attempted_task_id: str | None = None,
) -> dict[str, Any]:
    """Durably mark attempted exposure before dispatch and terminal custody after."""

    manifest_path = output_dir / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    receipts = completed_receipts(output_dir)
    attempted = list(manifest.get("decision_matrix_attempted_task_ids", []))
    if attempted_task_id is not None and attempted_task_id not in attempted:
        attempted.append(attempted_task_id)
    terminal = [task.task_id for task in plan.tasks if task.task_id in receipts]
    attempted_set = set(attempted)
    attempted.extend(item for item in terminal if item not in attempted_set)
    task_by_id = {task.task_id: task for task in plan.tasks}
    manifest.update(
        {
            "lifecycle": (
                "execution_complete"
                if len(terminal) == len(plan.tasks)
                else "execution_in_progress"
            ),
            # Exact call counts belong to shared-client traces. A ceiling is
            # retained here instead of preserving the false prepared value 0.
            "model_calls": None,
            "decision_matrix_exposure_status": (
                "complete" if len(terminal) == len(plan.tasks) else "in_progress"
            ),
            "decision_matrix_attempted_task_ids": attempted,
            "decision_matrix_terminal_task_ids": terminal,
            "attempted_worst_case_call_bound": sum(
                task_by_id[item].logical_call_ceiling for item in attempted
            ),
        }
    )
    write_json(manifest_path, manifest)
    return manifest


def safe_task_filename(task_id: str) -> str:
    return hashlib.sha256(task_id.encode()).hexdigest() + ".json"


def load_public_cases(output_dir: Path) -> dict[str, Any]:
    payload = json.loads((output_dir / "public_packets.json").read_text(encoding="utf-8"))
    bundle = generate_bundle()
    cases = [item.model_validate(value) for item, value in zip(bundle.public_cases, payload["cases"], strict=True)]
    return {item.case_id: item for item in cases}


def load_execution_plan(output_dir: Path) -> ExecutionPlan:
    return ExecutionPlan.model_validate_json(
        (output_dir / "execution_plan.json").read_text(encoding="utf-8")
    )


def completed_receipts(output_dir: Path) -> dict[str, TaskReceipt]:
    receipt_dir = output_dir / "task_receipts"
    if not receipt_dir.exists():
        return {}
    receipts: dict[str, TaskReceipt] = {}
    for path in sorted(receipt_dir.glob("*.json")):
        receipt = TaskReceipt.model_validate_json(path.read_text(encoding="utf-8"))
        if receipt.task_id in receipts:
            raise ValueError(f"duplicate task receipt: {receipt.task_id}")
        artifact = output_dir / "task_artifacts" / safe_task_filename(receipt.task_id)
        if receipt.status == "succeeded":
            if not artifact.is_file() or sha256_bytes(artifact.read_bytes()) != receipt.artifact_sha256:
                raise ValueError(f"task artifact custody drift: {receipt.task_id}")
            payload = json.loads(artifact.read_text(encoding="utf-8"))
            if receipt.trace_ids != [payload.get("trace_root")]:
                raise ValueError(f"task trace receipt drift: {receipt.task_id}")
        receipts[receipt.task_id] = receipt
    return receipts


def decision_trace_summary() -> dict[str, Any] | None:
    """Read the actual decision-run calls, including repairs and re-reviews."""

    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    return summarize_trace(f"{TRACE_ID}/tasks")


def register_observed_run(output_dir: Path, run_id: str) -> None:
    """Bind every resumable execution invocation to its durable outer run."""

    manifest_path = output_dir / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    run_ids = list(manifest.get("observed_run_ids", []))
    if run_id not in run_ids:
        run_ids.append(run_id)
    manifest["observed_run_ids"] = run_ids
    write_json(manifest_path, manifest)


def _task_roots_from_summary(summary: dict[str, Any]) -> set[str]:
    prefix = f"{TRACE_ID}/tasks/"
    roots: set[str] = set()
    for trace_id in summary.get("matched_trace_ids", []):
        if isinstance(trace_id, str) and trace_id.startswith(prefix):
            roots.add(trace_id[len(prefix) :].split("/", 1)[0])
    return roots


def build_execution_receipt(
    output_dir: Path,
    *,
    summary: dict[str, Any],
    observed_runs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build the compact, hashable execution receipt used by finalization."""

    manifest = validate_resume_directory(output_dir)
    plan = load_execution_plan(output_dir)
    receipts = completed_receipts(output_dir)
    first = datetime.fromisoformat(str(summary["first_timestamp"]))
    last = datetime.fromisoformat(str(summary["last_timestamp"]))
    elapsed_seconds = (last - first).total_seconds()
    timeline = summary.get("timeline", [])
    observed_models = sorted(
        {
            str(item["model"])
            for item in timeline
            if isinstance(item, dict) and item.get("kind") == "llm_call" and item.get("model")
        }
    )
    task_roots = _task_roots_from_summary(summary)
    successful_ids = {
        task_id for task_id, receipt in receipts.items() if receipt.status == "succeeded"
    }
    run_ids = list(manifest.get("observed_run_ids", []))
    records_by_id = {str(item.get("run_id")): item for item in observed_runs}
    run_records_complete = bool(run_ids) and set(run_ids) == set(records_by_id)
    run_bindings_valid = run_records_complete and all(
        record.get("root_trace_id") == TRACE_ID
        and record.get("project") == "process_tracing"
        and record.get("operation") == "plan043_likelihood_validity_benchmark"
        and record.get("runtime_revision")
        == manifest["launcher_binding"]["runtime_revision"]
        and record.get("config_sha256") == manifest["launcher_binding"]["config_sha256"]
        and record.get("requested_model") == manifest["model"]
        and record.get("reasoning_effort") == manifest["reasoning_effort"]
        for record in records_by_id.values()
    )
    actual_calls = int(summary["llm_calls"])
    total_cost = float(summary["total_cost"])
    return {
        "schema_version": "plan043-execution-receipt-v1",
        "trace_prefix": f"{TRACE_ID}/tasks",
        "execution_plan_sha256": execution_plan_sha256(plan),
        "case_manifest_sha256": manifest["case_manifest_sha256"],
        "runtime_binding": manifest["launcher_binding"],
        "observed_run_ids": run_ids,
        "observed_runs": [records_by_id[run_id] for run_id in run_ids if run_id in records_by_id],
        "actual_logical_calls": actual_calls,
        "actual_call_limit": plan.actual_logical_call_limit,
        "actual_call_limit_passed": actual_calls <= plan.actual_logical_call_limit,
        "total_cost_usd": total_cost,
        "cost_limit_usd": manifest["max_settled_cost_usd"],
        "cost_limit_passed": total_cost <= manifest["max_settled_cost_usd"],
        "started_at": summary["first_timestamp"],
        "ended_at": summary["last_timestamp"],
        "elapsed_seconds": elapsed_seconds,
        "duration_limit_seconds": MAX_EXECUTION_SECONDS,
        "duration_limit_passed": elapsed_seconds <= MAX_EXECUTION_SECONDS,
        "total_tokens": int(summary["total_tokens"]),
        "llm_errors": int(summary["llm_errors"]),
        "observed_models": observed_models,
        "model_binding_passed": observed_models == [manifest["model"]],
        "observed_task_root_count": len(task_roots),
        "successful_task_root_coverage_passed": successful_ids <= task_roots,
        "observed_run_bindings_passed": run_bindings_valid,
    }


def persist_execution_receipt(output_dir: Path) -> dict[str, Any]:
    """Persist actual trace/run custody after each paid execution invocation."""

    from llm_client import get_observed_run  # type: ignore[import-untyped]

    manifest = validate_resume_directory(output_dir)
    summary = decision_trace_summary()
    if summary is None:
        raise RuntimeError("decision execution has no observed trace summary")
    observed_runs = [
        get_observed_run(run_id).model_dump(mode="json")
        for run_id in manifest.get("observed_run_ids", [])
    ]
    receipt = build_execution_receipt(
        output_dir, summary=summary, observed_runs=observed_runs
    )
    receipt_path = output_dir / "execution_receipt.json"
    write_json(receipt_path, receipt)
    manifest_path = output_dir / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.update(
        {
            "execution_receipt_sha256": sha256_bytes(receipt_path.read_bytes()),
            "actual_logical_calls": receipt["actual_logical_calls"],
            "actual_settled_cost_usd": receipt["total_cost_usd"],
            "execution_started_at": receipt["started_at"],
            "execution_ended_at": receipt["ended_at"],
        }
    )
    write_json(manifest_path, manifest)
    return receipt


def validate_execution_receipt(output_dir: Path) -> dict[str, Any]:
    """Fail closed before latent-answer access when observed custody is invalid."""

    manifest = validate_resume_directory(output_dir)
    receipt_path = output_dir / "execution_receipt.json"
    if not receipt_path.is_file():
        raise ValueError("complete execution receipt is required before finalization")
    observed_hash = sha256_bytes(receipt_path.read_bytes())
    if observed_hash != manifest.get("execution_receipt_sha256"):
        raise ValueError("execution receipt hash drift")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    plan = load_execution_plan(output_dir)
    if receipt.get("execution_plan_sha256") != execution_plan_sha256(plan):
        raise ValueError("execution receipt plan binding drift")
    required_gates = (
        "actual_call_limit_passed",
        "cost_limit_passed",
        "duration_limit_passed",
        "model_binding_passed",
        "successful_task_root_coverage_passed",
        "observed_run_bindings_passed",
    )
    failed = [gate for gate in required_gates if receipt.get(gate) is not True]
    if failed:
        raise ValueError("execution receipt failed gates: " + ", ".join(failed))
    if receipt.get("actual_logical_calls", plan.actual_logical_call_limit + 1) > plan.actual_logical_call_limit:
        raise ValueError("actual logical-call limit exceeded")
    return receipt


def execute_pending_tasks(
    output_dir: Path,
    *,
    authorize_paid_dispatch: bool,
    max_tasks: int | None = None,
    observed_call_count: Callable[[], int] | None = None,
) -> dict[str, Any]:
    """Resume incomplete tasks; never read sealed answers or compute metrics."""

    if not authorize_paid_dispatch:
        raise ValueError("paid execution requires --authorize-paid-dispatch")
    manifest = validate_resume_directory(output_dir)
    if max_tasks is not None and max_tasks <= 0:
        raise ValueError("max_tasks must be positive when supplied")
    plan = load_execution_plan(output_dir)
    cases = load_public_cases(output_dir)
    receipts = completed_receipts(output_dir)
    pending = [task for task in plan.tasks if task.task_id not in receipts]
    if max_tasks is not None:
        pending = pending[:max_tasks]
    for task in pending:
        if observed_call_count is not None:
            observed = observed_call_count()
            if observed + task.logical_call_ceiling > plan.actual_logical_call_limit:
                raise RuntimeError(
                    "next task could breach the frozen actual logical-call limit: "
                    f"observed={observed}, reserved={task.logical_call_ceiling}, "
                    f"limit={plan.actual_logical_call_limit}"
                )
        update_execution_custody(
            output_dir, plan=plan, attempted_task_id=task.task_id
        )
        trace_root = f"{manifest['trace_id']}/tasks/{task.task_id}"
        try:
            artifact = execute_frozen_task(
                task,
                cases[task.case_id],
                model=manifest["model"],
                root_trace_id=manifest["trace_id"],
            )
        except Exception as exc:
            write_json(
                output_dir / "task_receipts" / safe_task_filename(task.task_id),
                TaskReceipt(
                    task_id=task.task_id,
                    status="failed",
                    trace_ids=[trace_root],
                    error=f"{type(exc).__name__}: {exc}",
                ).model_dump(mode="json"),
            )
            update_execution_custody(output_dir, plan=plan)
            raise
        artifact_path = output_dir / "task_artifacts" / safe_task_filename(task.task_id)
        write_json(artifact_path, artifact)
        digest = sha256_bytes(artifact_path.read_bytes())
        trace_root = str(artifact["trace_root"])
        receipt = TaskReceipt(
            task_id=task.task_id,
            status="succeeded",
            trace_ids=[trace_root],
            artifact_sha256=digest,
        )
        write_json(
            output_dir / "task_receipts" / safe_task_filename(task.task_id),
            receipt.model_dump(mode="json"),
        )
        receipts[task.task_id] = receipt
        update_execution_custody(output_dir, plan=plan)
    remaining = len(plan.tasks) - len(receipts)
    return {
        "executed_this_invocation": len(pending),
        "completed_task_count": len(receipts),
        "remaining_task_count": remaining,
        "aggregate_metrics_locked": True,
        "sealed_answers_read": False,
    }


def execute_development_canary(output_dir: Path) -> dict[str, Any]:
    """Execute exactly one development score task without touching decision splits."""

    manifest = validate_resume_directory(output_dir)
    cases = load_public_cases(output_dir)
    case = next(item for item in cases.values() if item.split == "development")
    from pt.validity_benchmark_model import ExecutionTask

    task = ExecutionTask(
        task_id=f"{case.case_id}:coherent_score:base:r1:development-canary",
        case_id=case.case_id,
        split="calibration",
        method="coherent_score",
        variant="base",
        repetition=1,
        logical_call_ceiling=7,
    )
    # ExecutionTask's persisted split vocabulary excludes development because the
    # decision matrix begins at calibration. Keep the canary outside that matrix.
    canary_trace_root = (
        f"{TRACE_ID}/development-canary/"
        f"manifest-{manifest['case_manifest_sha256'][:12]}"
    )
    artifact = execute_frozen_task(
        task.model_copy(update={"split": case.split}),  # type: ignore[arg-type]
        case,
        model=LUNA_MODEL,
        root_trace_id=canary_trace_root,
    )
    path = output_dir / "canary/development_score.json"
    write_json(path, artifact)
    return {
        "case_id": case.case_id,
        "split": "development",
        "artifact_sha256": sha256_bytes(path.read_bytes()),
        "trace_root": artifact["trace_root"],
        "development_canary_model_call_bound": task.logical_call_ceiling,
        "decision_matrix_model_calls": 0,
        "calibration_cases_exposed": 0,
        "held_out_cases_exposed": 0,
    }


def finalize_run(output_dir: Path) -> dict[str, Any]:
    """Seal complete receipts before reading latent answers and computing metrics."""

    manifest = validate_resume_directory(output_dir)
    plan = load_execution_plan(output_dir)
    receipts = completed_receipts(output_dir)
    # This must precede the first latent-answer read. Partial execution cannot
    # reveal aggregate decision metrics or even construct the latent bundle.
    seal = seal_complete_batch(plan, list(receipts.values()))
    execution_receipt = validate_execution_receipt(output_dir)
    write_json(output_dir / "batch_seal.json", seal.model_dump(mode="json"))

    public_payload = json.loads(
        (output_dir / "public_packets.json").read_text(encoding="utf-8")
    )
    sealed_payload = json.loads(
        (output_dir / "sealed/sealed_answers.json").read_text(encoding="utf-8")
    )
    if public_payload.get("generator_version") != sealed_payload.get("generator_version"):
        raise ValueError("public and sealed generator versions diverge")
    if public_payload.get("seed") != sealed_payload.get("seed"):
        raise ValueError("public and sealed generator seeds diverge")
    bundle = BenchmarkBundle.model_validate(
        {
            "generator_version": public_payload["generator_version"],
            "seed": public_payload["seed"],
            "public_cases": public_payload["cases"],
            "latent_cases": sealed_payload["cases"],
        }
    )
    invalid_ids = set(seal.invalid_held_out_case_ids)
    artifacts: dict[str, dict[str, Any]] = {}
    for task in plan.tasks:
        if task.case_id in invalid_ids:
            continue
        receipt = receipts[task.task_id]
        if receipt.status != "succeeded":
            raise ValueError(f"non-invalid task failed: {task.task_id}")
        artifact_path = output_dir / "task_artifacts" / safe_task_filename(task.task_id)
        artifacts[task.task_id] = json.loads(artifact_path.read_text(encoding="utf-8"))
    predictions = build_case_predictions(
        bundle, plan, artifacts, invalid_case_ids=invalid_ids
    )
    readout = empirical_readout(
        bundle,
        predictions,
        manifest["case_manifest_sha256"],
        invalid_case_ids=invalid_ids,
    )
    write_json(
        output_dir / "scores.json",
        {
            "schema_version": "plan043-case-predictions-v1",
            "case_manifest_sha256": manifest["case_manifest_sha256"],
            "predictions": [item.model_dump(mode="json") for item in predictions],
        },
    )
    write_json(output_dir / "readout.json", readout.model_dump(mode="json"))
    manifest_path = output_dir / "run_manifest.json"
    finalized_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    finalized_manifest.update(
        {
            "lifecycle": "finalized_pending_signoff",
            "model_calls": execution_receipt["actual_logical_calls"],
            "decision_matrix_exposure_status": "finalized",
            "aggregate_metrics_locked": False,
            "readout_sha256": sha256_bytes(
                (output_dir / "readout.json").read_bytes()
            ),
            "batch_seal_sha256": sha256_bytes(
                (output_dir / "batch_seal.json").read_bytes()
            ),
            "scores_sha256": sha256_bytes(
                (output_dir / "scores.json").read_bytes()
            ),
            "next_action": "obtain_independent_execution_based_signoff",
        }
    )
    write_json(manifest_path, finalized_manifest)
    return {
        "batch_seal": seal.model_dump(mode="json"),
        "readout": readout.model_dump(mode="json"),
        "sealed_answers_read": True,
        "independent_signoff_required": True,
    }


def prepare_run(output_dir: Path, *, repo_root: Path) -> dict[str, Any]:
    if output_dir.exists():
        raise ValueError("output directory already exists; use resume validation")
    custody = require_paid_execution_custody(
        repo_root, expected_manifest_sha256=EXPECTED_MANIFEST_SHA256
    )
    runtime = validate_llm_client_runtime()
    launcher = validate_launcher_binding(runtime)
    bundle = generate_bundle()
    plan = build_execution_plan(bundle.public_cases)

    public_payload = {
        "generator_version": bundle.generator_version,
        "seed": bundle.seed,
        "cases": [item.model_dump(mode="json") for item in bundle.public_cases],
    }
    sealed_payload = {
        "generator_version": bundle.generator_version,
        "seed": bundle.seed,
        "cases": [item.model_dump(mode="json") for item in bundle.latent_cases],
    }
    plan_payload = plan.model_dump(mode="json")
    output_dir.mkdir(parents=True, exist_ok=False)
    write_json(output_dir / "public_packets.json", public_payload)
    write_json(output_dir / "sealed/sealed_answers.json", sealed_payload)
    (output_dir / "sealed/sealed_answers.json").chmod(0o600)
    write_json(output_dir / "execution_plan.json", plan_payload)

    public_bytes = (output_dir / "public_packets.json").read_bytes()
    sealed_bytes = (output_dir / "sealed/sealed_answers.json").read_bytes()
    plan_bytes = (output_dir / "execution_plan.json").read_bytes()
    manifest = {
        "schema_version": "plan043-run-manifest-v2",
        "lifecycle": "prepared_unexposed",
        "model_calls": 0,
        "decision_matrix_exposure_status": "unexposed",
        "decision_matrix_attempted_task_ids": [],
        "decision_matrix_terminal_task_ids": [],
        "attempted_worst_case_call_bound": 0,
        "trace_id": TRACE_ID,
        "model": LUNA_MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "max_settled_cost_usd": MAX_SETTLED_COST_USD,
        "custody": custody,
        "runtime_binding": runtime.model_dump(mode="json"),
        "launcher_binding": launcher,
        "generator_version": bundle.generator_version,
        "case_manifest_sha256": EXPECTED_MANIFEST_SHA256,
        "public_packets_sha256": sha256_bytes(public_bytes),
        "sealed_answers_sha256": sha256_bytes(sealed_bytes),
        "execution_plan_sha256": execution_plan_sha256(plan),
        "execution_plan_file_sha256": sha256_bytes(plan_bytes),
        "task_count": len(plan.tasks),
        "planned_worst_case_logical_calls": plan.planned_worst_case_logical_calls,
        "actual_logical_call_limit": plan.actual_logical_call_limit,
        "observed_run_ids": [],
        "aggregate_metrics_locked": True,
        "next_action": "obtain_explicit_paid_authorization_and_execute_frozen_matrix",
    }
    write_json(output_dir / "run_manifest.json", manifest)
    validate_resume_directory(output_dir)
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=(
            "prepare",
            "verify-resume",
            "verify-execution",
            "canary",
            "execute",
            "finalize",
        ),
        default="prepare",
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--trace-id", default=TRACE_ID)
    parser.add_argument("--max-settled-cost", type=float, default=MAX_SETTLED_COST_USD)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    parser.add_argument("--max-tasks", type=int)
    args = parser.parse_args(argv)
    if args.trace_id != TRACE_ID:
        raise ValueError(f"trace ID is frozen to {TRACE_ID}")
    if args.max_settled_cost != MAX_SETTLED_COST_USD:
        raise ValueError(
            f"maximum settled cost is frozen to ${MAX_SETTLED_COST_USD:.2f}"
        )
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.mode in {"canary", "execute"}:
        if not args.authorize_paid_dispatch:
            raise ValueError("paid execution requires --authorize-paid-dispatch")
        binding = validate_llm_client_runtime()
        launcher = validate_launcher_binding(binding)
        if args.mode == "execute":
            validate_execution_checkout(
                args.output_dir.resolve(),
                repo_root=Path(__file__).resolve().parents[1],
            )
        os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
        from llm_client import ObservedRun  # type: ignore[import-untyped]

        execution_registered = False
        try:
            with ObservedRun(
                project="process_tracing",
                operation="plan043_likelihood_validity_benchmark",
                executable="scripts/run_plan043_model_benchmark.py",
                root_trace_id=TRACE_ID,
                runtime_revision=launcher["runtime_revision"],
                config_sha256=launcher["config_sha256"],
                requested_model=LUNA_MODEL,
                reasoning_effort=REASONING_EFFORT,
                max_budget=(CANARY_MAX_SETTLED_COST_USD if args.mode == "canary" else MAX_SETTLED_COST_USD),
            ) as observed:
                if args.mode == "execute":
                    register_observed_run(args.output_dir.resolve(), observed.run_id)
                    execution_registered = True
                with llm_run_config(
                    max_budget=(CANARY_MAX_SETTLED_COST_USD if args.mode == "canary" else MAX_SETTLED_COST_USD),
                    budget_scope_trace_id=TRACE_ID,
                    reasoning_effort=REASONING_EFFORT,
                    model_justification=(
                        "Preregistered Plan 043 known-DGP validity benchmark."
                    ),
                    llm_timeout=900,
                ):
                    if args.mode == "canary":
                        manifest = execute_development_canary(args.output_dir.resolve())
                    else:
                        manifest = execute_pending_tasks(
                            args.output_dir.resolve(),
                            authorize_paid_dispatch=args.authorize_paid_dispatch,
                            max_tasks=args.max_tasks,
                            observed_call_count=lambda: int(
                                (decision_trace_summary() or {}).get("llm_calls", 0)
                            ),
                        )
        finally:
            if execution_registered:
                persist_execution_receipt(args.output_dir.resolve())
    elif args.mode == "verify-resume":
        manifest = validate_resume_directory(args.output_dir.resolve())
    elif args.mode == "verify-execution":
        validate_execution_checkout(
            args.output_dir.resolve(),
            repo_root=Path(__file__).resolve().parents[1],
        )
        manifest = validate_resume_directory(args.output_dir.resolve())
    elif args.mode == "finalize":
        validate_execution_checkout(
            args.output_dir.resolve(),
            repo_root=Path(__file__).resolve().parents[1],
        )
        manifest = finalize_run(args.output_dir.resolve())
    else:
        manifest = prepare_run(
            args.output_dir.resolve(), repo_root=Path(__file__).resolve().parents[1]
        )
    print(json.dumps(manifest, indent=2, sort_keys=True))
    if args.mode == "canary":
        print(
            "Development canary exposed one development case; calibration and "
            "held-out cases remain unexposed and aggregate metrics are locked."
        )
    elif args.mode == "execute":
        print(
            "Frozen decision-matrix tasks executed or resumed; sealed answers "
            "remain unread and aggregate metrics are locked."
        )
    elif args.mode in {"prepare", "verify-resume", "verify-execution"}:
        lifecycle = manifest.get("lifecycle")
        if lifecycle == "prepared_unexposed":
            print(
                "Plan 043 remains unexposed: model_calls=0 and aggregate metrics "
                "are locked."
            )
        else:
            print(
                "Plan 043 execution custody verified: exposure and aggregate-lock "
                "state are reported in the manifest above."
            )
    else:
        print(
            "Complete receipts sealed; latent answers were read and aggregate metrics "
            "were computed. Independent execution-based signoff remains required."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
