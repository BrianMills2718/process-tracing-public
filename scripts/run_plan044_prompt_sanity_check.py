#!/usr/bin/env python3
"""Prepare the frozen Plan 044 prompt sanity check without model dispatch."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

from pt.llm import LUNA_MODEL, llm_run_config
from pt.prompt_sanity_check import (
    MAX_LOGICAL_CALLS,
    MAX_SETTLED_COST_USD,
    PREREGISTRATION_PATH,
    TRACE_ID,
    build_execution_plan,
    build_task_cases,
    canonical_sha256,
    provider_free_preflight,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.validity_benchmark_model import build_case_contracts, run_score_contracts


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _git(repo_root: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo_root, check=True, capture_output=True, timeout=20).stdout


def prepare(output_dir: Path, *, repo_root: Path) -> dict[str, Any]:
    if output_dir.exists():
        raise ValueError("output directory already exists")
    if _git(repo_root, "status", "--porcelain").decode().strip():
        raise ValueError("sanity-check preparation requires a clean checkout")
    preregistration = (repo_root / PREREGISTRATION_PATH).read_bytes()
    if _git(repo_root, "show", f"HEAD:{PREREGISTRATION_PATH}") != preregistration:
        raise ValueError("sanity-check preregistration is not committed at HEAD")
    runtime = validate_llm_client_runtime()
    preflight = provider_free_preflight()
    task_cases = build_task_cases()
    plan = build_execution_plan()
    public_payload = {
        "schema_version": "plan044-prompt-sanity-public-packets/v1",
        "cases": [case.model_dump(mode="json") for case in task_cases.values()],
    }
    plan_payload = plan.model_dump(mode="json")
    output_dir.mkdir(parents=True, exist_ok=False)
    _write_json(output_dir / "public_packets.json", public_payload)
    _write_json(output_dir / "execution_plan.json", plan_payload)
    manifest = {
        "schema_version": "plan044-prompt-sanity-run-manifest/v1",
        "lifecycle": "prepared_unexposed",
        "model_calls": 0,
        "paid_dispatch_authorized": False,
        "trace_id": TRACE_ID,
        "model": LUNA_MODEL,
        "reasoning_effort": "medium",
        "max_settled_cost_usd": MAX_SETTLED_COST_USD,
        "actual_logical_call_limit": MAX_LOGICAL_CALLS,
        "repository_commit": _git(repo_root, "rev-parse", "HEAD").decode().strip(),
        "preregistration_sha256": hashlib.sha256(preregistration).hexdigest(),
        "public_packets_sha256": canonical_sha256(public_payload),
        "execution_plan_sha256": canonical_sha256(plan_payload),
        "runtime_binding": runtime.model_dump(mode="json"),
        "preflight": preflight,
        "next_action": "obtain_explicit_paid_authorization_before_running_execute_mode",
    }
    _write_json(output_dir / "run_manifest.json", manifest)
    return manifest


def _load_prepared(output_dir: Path, *, repo_root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = json.loads((output_dir / "run_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("lifecycle") != "prepared_unexposed":
        raise ValueError("sanity execution requires an unexposed prepared manifest")
    if manifest.get("repository_commit") != _git(repo_root, "rev-parse", "HEAD").decode().strip():
        raise ValueError("prepared manifest revision differs from current checkout")
    if manifest.get("public_packets_sha256") != canonical_sha256(json.loads((output_dir / "public_packets.json").read_text(encoding="utf-8"))):
        raise ValueError("public packet digest drift")
    plan = json.loads((output_dir / "execution_plan.json").read_text(encoding="utf-8"))
    if manifest.get("execution_plan_sha256") != canonical_sha256(plan):
        raise ValueError("execution plan digest drift")
    return manifest, plan


def execute(output_dir: Path, *, repo_root: Path, authorize_paid_dispatch: bool) -> dict[str, Any]:
    """Run the frozen production score/audit path once per prepared task."""
    if not authorize_paid_dispatch:
        raise ValueError("paid execution requires --authorize-paid-dispatch")
    if _git(repo_root, "status", "--porcelain").decode().strip():
        raise ValueError("sanity execution requires a clean checkout")
    manifest, plan = _load_prepared(output_dir, repo_root=repo_root)
    runtime = validate_llm_client_runtime()
    if runtime.model_dump(mode="json") != manifest["runtime_binding"]:
        raise ValueError("runtime binding differs from prepared manifest")
    cases = build_task_cases()
    tasks = plan["tasks"]
    if {task["task_id"] for task in tasks} != set(cases):
        raise ValueError("prepared tasks do not cover exact public packets")
    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]

    results: list[dict[str, Any]] = []
    execution_trace_id = f"{TRACE_ID}:execution:{uuid4().hex}"
    _write_json(
        output_dir / "execution_progress.json",
        {"status": "starting", "completed_task_ids": [], "current_task_id": None},
    )
    with ObservedRun(
        project="process_tracing",
        operation="plan044_prompt_sanity_check",
        executable="scripts/run_plan044_prompt_sanity_check.py",
        root_trace_id=execution_trace_id,
        runtime_revision=runtime.actual_revision,
        config_sha256=f"sha256:{runtime.manifest_sha256}",
        requested_model=LUNA_MODEL,
        reasoning_effort="medium",
        max_budget=MAX_SETTLED_COST_USD,
    ) as observed:
        with llm_run_config(
            max_budget=MAX_SETTLED_COST_USD,
            budget_scope_trace_id=execution_trace_id,
            reasoning_effort="medium",
            model_justification="Frozen Plan 044 MVP prompt-behavior smoke.",
            llm_timeout=900,
        ):
            for task in tasks:
                task_id = task["task_id"]
                _write_json(output_dir / "execution_progress.json", {"status": "running", "completed_task_ids": [item["task_id"] for item in results], "current_task_id": task_id})
                path = output_dir / "tasks" / f"{task_id}.json"
                if path.exists():
                    results.append(json.loads(path.read_text(encoding="utf-8")))
                    continue
                try:
                    result = run_score_contracts(
                        build_case_contracts(cases[task_id]),
                        model=LUNA_MODEL,
                        trace_id=f"{execution_trace_id}/tasks/{task_id}",
                    )
                    payload = {"task_id": task_id, "status": "succeeded", "score_path": {"raw_testing": result.raw_testing.model_dump(mode="json"), "discriminator_audit": result.discriminator_audit.model_dump(mode="json"), "effective_testing": result.effective_testing.model_dump(mode="json"), "changed_evidence_ids": result.changed_evidence_ids, "bayesian": result.bayesian.model_dump(mode="json")}}
                except Exception as exc:
                    payload = {"task_id": task_id, "status": "failed", "error": f"{exc.__class__.__name__}: {exc}"}
                _write_json(path, payload)
                results.append(payload)
                _write_json(output_dir / "execution_progress.json", {"status": "running", "completed_task_ids": [item["task_id"] for item in results], "current_task_id": None})
    if len(results) != len(tasks):
        raise ValueError("incomplete task receipt coverage")
    observed_record = get_observed_run(observed.run_id)
    readout = {
        "schema_version": "plan044-prompt-sanity-readout/v1",
        "observed_run_id": observed.run_id,
        "execution_trace_id": execution_trace_id,
        "model_calls": observed_record.linked_call_count,
        "task_count": len(results),
        "failed_task_count": sum(item["status"] == "failed" for item in results),
        "results": results,
    }
    _write_json(output_dir / "readout.json", readout)
    _write_json(output_dir / "execution_progress.json", {"status": "complete", "completed_task_ids": [item["task_id"] for item in results], "current_task_id": None})
    manifest.update(
        {
            "lifecycle": "executed",
            "paid_dispatch_authorized": True,
            "observed_run_id": observed.run_id,
            "execution_trace_id": execution_trace_id,
            "model_calls": observed_record.linked_call_count,
            "next_action": "development reviewer inspects every frozen scenario readout",
        }
    )
    _write_json(output_dir / "run_manifest.json", manifest)
    return readout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("preflight", "prepare", "execute"), default="preflight")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()
    if args.mode == "preflight":
        result = provider_free_preflight()
    elif args.mode == "prepare":
        if args.output_dir is None:
            raise ValueError("--output-dir is required for prepare")
        result = prepare(args.output_dir.resolve(), repo_root=Path(__file__).resolve().parents[1])
    else:
        if args.output_dir is None:
            raise ValueError("--output-dir is required for execute")
        result = execute(args.output_dir.resolve(), repo_root=Path(__file__).resolve().parents[1], authorize_paid_dispatch=args.authorize_paid_dispatch)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
