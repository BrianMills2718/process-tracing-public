#!/usr/bin/env python3
"""Prepare or execute the fresh targeted Plan 044 label-invariance retest."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

from pt.llm import LUNA_MODEL, llm_run_config
from pt.prompt_sanity_check import (
    PREREGISTRATION_PATH,
    build_fresh_label_invariance_cases,
    canonical_sha256,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.validity_benchmark import PublicCase
from pt.validity_benchmark_model import build_case_contracts, run_score_contracts


TRACE_ID = "plan044-label-invariance-retest-v1"
MAX_SETTLED_COST_USD = 0.10
MAX_LOGICAL_CALLS = 14


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def _git(repo_root: Path, *args: str) -> bytes:
    return subprocess.run(
        ["git", *args],
        cwd=repo_root,
        check=True,
        capture_output=True,
        timeout=20,
    ).stdout


def _require_clean(repo_root: Path) -> None:
    if _git(repo_root, "status", "--porcelain").decode().strip():
        raise ValueError("label-invariance retest requires a clean checkout")


def prepare(output_dir: Path, *, repo_root: Path) -> dict[str, Any]:
    if output_dir.exists():
        raise ValueError("output directory already exists")
    _require_clean(repo_root)
    preregistration = (repo_root / PREREGISTRATION_PATH).read_bytes()
    if _git(repo_root, "show", f"HEAD:{PREREGISTRATION_PATH}") != preregistration:
        raise ValueError("Plan 044 preregistration is not committed at HEAD")
    runtime = validate_llm_client_runtime()
    cases = build_fresh_label_invariance_cases()
    for case in cases.values():
        build_case_contracts(case)
    public_payload = {
        "schema_version": "plan044-label-invariance-public-packets/v1",
        "cases": [case.model_dump(mode="json") for case in cases.values()],
    }
    expectation = {
        "expected_parent_leader": "command",
        "required_invariance": "same parent-level leader after rival-ID/order permutation",
        "non_claim": "This targeted retest does not establish calibration or historical validity.",
    }
    manifest = {
        "schema_version": "plan044-label-invariance-run-manifest/v1",
        "lifecycle": "prepared_unexposed",
        "paid_dispatch_authorized": False,
        "model_calls": 0,
        "trace_id": TRACE_ID,
        "model": LUNA_MODEL,
        "reasoning_effort": "medium",
        "max_settled_cost_usd": MAX_SETTLED_COST_USD,
        "max_logical_calls": MAX_LOGICAL_CALLS,
        "repository_commit": _git(repo_root, "rev-parse", "HEAD").decode().strip(),
        "preregistration_sha256": hashlib.sha256(preregistration).hexdigest(),
        "public_packets_sha256": canonical_sha256(public_payload),
        "expectation_sha256": canonical_sha256(expectation),
        "runtime_binding": runtime.model_dump(mode="json"),
    }
    output_dir.mkdir(parents=True, exist_ok=False)
    _write_json(output_dir / "public_packets.json", public_payload)
    _write_json(output_dir / "frozen_expectation.json", expectation)
    _write_json(output_dir / "run_manifest.json", manifest)
    return manifest


def _load_prepared(
    output_dir: Path, *, repo_root: Path
) -> tuple[dict[str, Any], list[PublicCase], dict[str, Any]]:
    manifest = json.loads((output_dir / "run_manifest.json").read_text())
    if manifest.get("lifecycle") != "prepared_unexposed":
        raise ValueError("retest execution requires an unexposed prepared manifest")
    if manifest.get("repository_commit") != _git(
        repo_root, "rev-parse", "HEAD"
    ).decode().strip():
        raise ValueError("prepared revision differs from the current checkout")
    public_payload = json.loads((output_dir / "public_packets.json").read_text())
    if manifest.get("public_packets_sha256") != canonical_sha256(public_payload):
        raise ValueError("public packet digest drift")
    expectation = json.loads((output_dir / "frozen_expectation.json").read_text())
    if manifest.get("expectation_sha256") != canonical_sha256(expectation):
        raise ValueError("frozen expectation digest drift")
    cases = [PublicCase.model_validate(item) for item in public_payload["cases"]]
    return manifest, cases, expectation


def _parent_leader_set(case: PublicCase, score_path: dict[str, Any]) -> list[str]:
    by_id = {item.id: item.parent_id for item in case.hypotheses}
    posteriors = score_path["bayesian"]["posteriors"]
    peak = max(item["final_posterior"] for item in posteriors)
    return sorted(
        {
            by_id[item["hypothesis_id"]]
            for item in posteriors
            if math.isclose(item["final_posterior"], peak, abs_tol=1e-9)
        }
    )


def execute(
    output_dir: Path, *, repo_root: Path, authorize_paid_dispatch: bool
) -> dict[str, Any]:
    if not authorize_paid_dispatch:
        raise ValueError("paid execution requires --authorize-paid-dispatch")
    _require_clean(repo_root)
    manifest, cases, expectation = _load_prepared(output_dir, repo_root=repo_root)
    runtime = validate_llm_client_runtime()
    if runtime.model_dump(mode="json") != manifest["runtime_binding"]:
        raise ValueError("runtime binding differs from prepared manifest")

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]

    execution_trace_id = f"{TRACE_ID}:execution:{uuid4().hex}"
    results: list[dict[str, Any]] = []
    with ObservedRun(
        project="process_tracing",
        operation="plan044_label_invariance_retest",
        executable="scripts/run_plan044_label_invariance_retest.py",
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
            model_justification="Fresh targeted Plan 044 label-invariance retest.",
            llm_timeout=900,
        ):
            for case in cases:
                result = run_score_contracts(
                    build_case_contracts(case),
                    model=LUNA_MODEL,
                    trace_id=f"{execution_trace_id}/tasks/{case.case_id}",
                )
                score_path = {
                    "raw_testing": result.raw_testing.model_dump(mode="json"),
                    "discriminator_audit": result.discriminator_audit.model_dump(
                        mode="json"
                    ),
                    "effective_testing": result.effective_testing.model_dump(
                        mode="json"
                    ),
                    "changed_evidence_ids": result.changed_evidence_ids,
                    "bayesian": result.bayesian.model_dump(mode="json"),
                }
                results.append(
                    {
                        "case_id": case.case_id,
                        "parent_leader_set": _parent_leader_set(case, score_path),
                        "score_path": score_path,
                    }
                )
    observed_record = get_observed_run(observed.run_id)
    leader_sets = [item["parent_leader_set"] for item in results]
    expected = [expectation["expected_parent_leader"]]
    passed = len(leader_sets) == 2 and all(item == expected for item in leader_sets)
    readout = {
        "schema_version": "plan044-label-invariance-readout/v1",
        "observed_run_id": observed.run_id,
        "execution_trace_id": execution_trace_id,
        "model_calls": observed_record.linked_call_count,
        "parent_leader_sets": leader_sets,
        "passed": passed,
        "results": results,
    }
    _write_json(output_dir / "readout.json", readout)
    manifest.update(
        {
            "lifecycle": "executed",
            "paid_dispatch_authorized": True,
            "observed_run_id": observed.run_id,
            "execution_trace_id": execution_trace_id,
            "model_calls": observed_record.linked_call_count,
            "passed": passed,
        }
    )
    _write_json(output_dir / "run_manifest.json", manifest)
    return readout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("prepare", "execute"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    if args.mode == "prepare":
        result = prepare(args.output_dir.resolve(), repo_root=repo_root)
    else:
        result = execute(
            args.output_dir.resolve(),
            repo_root=repo_root,
            authorize_paid_dispatch=args.authorize_paid_dispatch,
        )
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
