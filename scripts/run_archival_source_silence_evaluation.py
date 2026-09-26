#!/usr/bin/env python3
"""Run Plan 032's frozen three-case archival source-silence evaluation."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pt.llm import DEFAULT_MODEL
from pt.pipeline import run_pipeline
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import InferenceDesign, ProcessTracingResult
from pt.source_packet import load_source_packet
from scripts.acquire_archival_validation_cases import verify_manifest
from scripts.run_source_silence_pilot import validate_retained_controls


PLAN031_MANIFEST_SHA256 = "66e18608f80b58634a5c4209bfe0a459da4f6bc1126d6d5cc96bc58c37277a37"
CASE_ORDER = (
    "cuban_missile_quarantine",
    "federal_convention_representation",
    "truman_israel_recognition",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _resume_lineage(path: Path, *, target_trace_id: str) -> dict[str, Any]:
    manifest_path = path / "manifest.json"
    failure_path = path / "run_failure.json"
    observed_run_path = path / "observed_run.json"
    trace_summary_path = path / "trace_summary.json"
    for required in (manifest_path, failure_path, observed_run_path, trace_summary_path):
        if not required.is_file():
            raise ValueError(f"resume source is missing {required.name}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    failure = json.loads(failure_path.read_text(encoding="utf-8"))
    observed_run = json.loads(observed_run_path.read_text(encoding="utf-8"))
    trace_summary = json.loads(trace_summary_path.read_text(encoding="utf-8"))
    completed_case_ids = failure.get("completed_case_ids", [])
    if not isinstance(completed_case_ids, list) or not all(
        isinstance(case_id, str) for case_id in completed_case_ids
    ):
        raise ValueError("resume source completed-case lineage is malformed")
    expected_prefix = list(CASE_ORDER[: len(completed_case_ids)])
    if completed_case_ids != expected_prefix:
        raise ValueError("resume source completed cases are not an ordered Plan 032 prefix")
    for case_id in completed_case_ids:
        case_dir = path / "cases" / case_id
        result_path = case_dir / "result.json"
        readout_path = case_dir / "readout.json"
        if not result_path.is_file() or not readout_path.is_file():
            raise ValueError(f"resume source completed case {case_id} is missing artifacts")
        readout = json.loads(readout_path.read_text(encoding="utf-8"))
        if readout.get("case_id") != case_id:
            raise ValueError(f"resume source completed case {case_id} has mismatched identity")
        if readout.get("result_sha256") != _sha256(result_path):
            raise ValueError(f"resume source completed case {case_id} has a result hash mismatch")
    observed_status = observed_run.get("status")
    if observed_status not in {"failed_after_call_start", "cancelled"}:
        raise ValueError("Plan 032 resume source is not a failed or cancelled observed run")
    if manifest.get("trace_id") != observed_run.get("root_trace_id"):
        raise ValueError("resume source trace identity mismatch")
    if trace_summary.get("trace_id") != manifest.get("trace_id"):
        raise ValueError("resume source trace summary mismatch")
    if manifest.get("model") != DEFAULT_MODEL or manifest.get("reasoning_effort") != "medium":
        raise ValueError("resume source model policy mismatch")
    if manifest.get("max_budget") != 5.0 or manifest.get("llm_timeout_seconds") != 900:
        raise ValueError("resume source execution policy mismatch")
    return {
        "source_output_dir": str(path),
        "source_manifest_sha256": _sha256(manifest_path),
        "source_failure_sha256": _sha256(failure_path),
        "source_observed_run_sha256": _sha256(observed_run_path),
        "source_trace_summary_sha256": _sha256(trace_summary_path),
        "source_trace_id": manifest["trace_id"],
        "source_observed_run_id": observed_run["run_id"],
        "source_observed_run_status": observed_status,
        "source_repo_commit": manifest["repo_commit"],
        "source_llm_calls": trace_summary["llm_calls"],
        "source_llm_errors": trace_summary["llm_errors"],
        "source_cost_usd": trace_summary["total_cost"],
        "source_total_tokens": trace_summary["total_tokens"],
        "source_completed_case_ids": completed_case_ids,
        "target_trace_id": target_trace_id,
    }


def _support(bayesian: Any) -> dict[str, float]:
    return {item.hypothesis_id: item.final_posterior for item in bayesian.posteriors}


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True, timeout=15
    ).stdout.strip()


def _require_clean_execution_checkout() -> str:
    status = _git("status", "--porcelain")
    if status:
        raise ValueError("evaluation checkout must be clean before paid dispatch")
    return _git("rev-parse", "HEAD")


def validate_frozen_inputs(manifest_path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if _sha256(manifest_path) != PLAN031_MANIFEST_SHA256:
        raise ValueError("Plan 031 acquisition manifest hash mismatch")
    manifest = verify_manifest(manifest_path)
    corpora_by_case = {Path(item["path"]).stem: item for item in manifest["corpora"]}
    if tuple(corpora_by_case) != CASE_ORDER:
        raise ValueError("Plan 031 corpus order or membership changed")
    cases: list[dict[str, Any]] = []
    for case_id in CASE_ORDER:
        corpus = corpora_by_case[case_id]
        contract = manifest["contracts"][case_id]
        design = InferenceDesign.model_validate_json(
            Path(contract["inference_design"]["path"]).read_text(encoding="utf-8")
        )
        if design.mode != "theory_first":
            raise ValueError(f"{case_id}: inference design is not theory_first")
        packet = load_source_packet(contract["packet"]["path"])
        cases.append(
            {
                "case_id": case_id,
                "corpus_path": Path(corpus["path"]),
                "corpus_sha256": corpus["sha256"],
                "packet_path": Path(contract["packet"]["path"]),
                "packet": packet,
                "theory_path": Path(contract["theory"]["path"]),
                "design_path": Path(contract["inference_design"]["path"]),
                "design": design,
            }
        )
    return manifest, cases


def run_corruption_control(manifest_path: Path) -> dict[str, Any]:
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["corpora"][0]["sha256"] = "0" * 64
    with tempfile.TemporaryDirectory(prefix="plan032-corruption-") as directory:
        corrupt_path = Path(directory) / "manifest.json"
        _write(corrupt_path, payload)
        try:
            verify_manifest(corrupt_path)
        except ValueError as exc:
            return {"status": "rejected", "error": str(exc)}
    raise ValueError("corruption control unexpectedly passed")


def _case_readout(case_id: str, result: ProcessTracingResult) -> dict[str, Any]:
    if result.inference_design is None or result.inference_design.mode != "theory_first":
        raise ValueError(f"{case_id}: completed result lost theory-first mode")
    generation_view = result.hypothesis_generation_view
    if generation_view is None or generation_view.visible_evidence_ids:
        raise ValueError(f"{case_id}: corpus evidence leaked into hypothesis formulation")
    if result.source_coverage is None:
        raise ValueError(f"{case_id}: completed result has no source coverage")
    if result.source_coverage.sources_with_input_markers != result.source_coverage.source_count:
        raise ValueError(f"{case_id}: not every admitted source is present in the corpus")

    absence = result.absence
    candidates = absence.source_silence_likelihoods
    resolution = absence.source_silence_audit_resolution
    if candidates and resolution is None:
        raise ValueError(f"{case_id}: numerical candidates have no independent audit")
    judgments = resolution.judgments if resolution is not None else []
    if len(judgments) != len(candidates):
        raise ValueError(f"{case_id}: source-silence audit coverage mismatch")
    accepted_ids = {item.finding_id for item in judgments if item.accepted}
    no_silence = absence.no_absence_bayesian or result.bayesian
    support_without = _support(no_silence)
    support_with = _support(result.bayesian)
    all_ids = sorted(set(support_without) | set(support_with))
    support_delta = {
        hypothesis_id: round(
            support_with.get(hypothesis_id, 0.0)
            - support_without.get(hypothesis_id, 0.0),
            12,
        )
        for hypothesis_id in all_ids
    }
    if not accepted_ids and any(value != 0 for value in support_delta.values()):
        raise ValueError(f"{case_id}: support changed without an accepted candidate")

    judgment_by_id = {item.finding_id: item for item in judgments}
    return {
        "case_id": case_id,
        "inference_mode": result.inference_design.mode,
        "inference_status": result.inference_status,
        "hypothesis_count": len(result.hypothesis_space.hypotheses),
        "evidence_count": len(result.extraction.evidence),
        "packet_source_count": result.source_coverage.source_count,
        "sources_with_input_markers": result.source_coverage.sources_with_input_markers,
        "sources_with_evidence": result.source_coverage.sources_with_evidence,
        "qualitative_finding_count": len(absence.evaluations),
        "producer_candidate_count": len(candidates),
        "audit_accepted_count": len(accepted_ids),
        "audit_rejected_count": len(judgments) - len(accepted_ids),
        "support_without_source_silence": support_without,
        "support_with_source_silence": support_with,
        "support_delta": support_delta,
        "candidates": [
            {
                "finding": candidate.model_dump(mode="json"),
                "audit": judgment_by_id[candidate.finding_id].model_dump(mode="json"),
                "system_disposition": (
                    "admitted_after_independent_audit"
                    if candidate.finding_id in accepted_ids
                    else "rejected_by_independent_audit"
                ),
                "requires_signoff_opportunity_review": True,
            }
            for candidate in candidates
        ],
        "qualitative_findings": [item.model_dump(mode="json") for item in absence.evaluations],
    }


def determine_provisional_outcome(case_results: list[dict[str, Any]]) -> str:
    accepted = sum(item["audit_accepted_count"] for item in case_results)
    if accepted:
        return "continue_to_broader_archival_validation"
    return "acquire_higher_opportunity_archival_case"


def _default_control_paths() -> dict[str, Path]:
    data_root = Path.home() / "projects/data/process_tracing"
    return {
        "positive_result": data_root / "workbench/runs/run_20260806_143900_6d99/result.json",
        "positive_packet": Path("docs/source_packets/OBSERVABILITY_WEIGHTED_ABSENCE_CANARY.json"),
        "boundary_result": data_root / "plan020-openrouter-luna-native-repair-20260731ao/result.json",
        "boundary_readout": data_root / "calibrations/source_silence/plan029_brumaire_v1/readout.json",
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    defaults = _default_control_paths()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("input_text/archival_validation/plan031_acquisition_manifest.json"),
    )
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-budget", type=float, default=5.0)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--model-justification", required=True)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument("--positive-control-result", type=Path, default=defaults["positive_result"])
    parser.add_argument("--positive-control-packet", type=Path, default=defaults["positive_packet"])
    parser.add_argument("--boundary-control-result", type=Path, default=defaults["boundary_result"])
    parser.add_argument("--boundary-control-readout", type=Path, default=defaults["boundary_readout"])
    parser.add_argument("--resume-from-output", type=Path, action="append")
    args = parser.parse_args(argv)
    if args.output_dir.exists():
        parser.error("output directory already exists; evaluation artifacts are immutable")
    if not args.trace_id.strip() or not args.model.strip():
        parser.error("trace ID and model must not be blank")
    if not math.isfinite(args.max_budget) or args.max_budget <= 0:
        parser.error("--max-budget must be finite and positive")
    if args.reasoning_effort.lower() != "medium":
        parser.error("Plan 032 is pre-registered for Medium reasoning")
    if args.llm_timeout != 900:
        parser.error("Plan 032 is pre-registered for a 900-second timeout")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_budget != 5.0:
        raise ValueError("Plan 032 aggregate admission cap is frozen at $5.00")
    if args.model != DEFAULT_MODEL:
        raise ValueError(f"Plan 032 model is frozen at {DEFAULT_MODEL}")

    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    os.environ["LLM_CLIENT_TIMEOUT_POLICY"] = "allow"
    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    repo_commit = _require_clean_execution_checkout()
    binding = validate_llm_client_runtime()
    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    if runtime_revision != binding.actual_revision:
        raise RuntimeError("launcher runtime revision does not match validated import")
    if config_sha256 != f"sha256:{binding.manifest_sha256}":
        raise RuntimeError("launcher config digest does not match validated manifest")

    frozen_manifest, cases = validate_frozen_inputs(args.manifest)
    corruption_control = run_corruption_control(args.manifest)
    retained_controls = validate_retained_controls(
        positive_result_path=args.positive_control_result,
        positive_packet_path=args.positive_control_packet,
        boundary_result_path=args.boundary_control_result,
        boundary_readout_path=args.boundary_control_readout,
    )
    resume_lineages = [
        _resume_lineage(path, target_trace_id=args.trace_id)
        for path in (args.resume_from_output or [])
    ]
    for source_path in args.resume_from_output or []:
        source_manifest = json.loads(
            (source_path / "manifest.json").read_text(encoding="utf-8")
        )
        if source_manifest.get("plan031_manifest_sha256") != _sha256(args.manifest):
            raise ValueError("resume source frozen-input manifest mismatch")
        if source_manifest.get("runtime_binding") != binding.model_dump(mode="json"):
            raise ValueError("resume source runtime binding mismatch")

    args.output_dir.mkdir(parents=True)
    resume_ledger_path = args.output_dir / "resume_ledger.jsonl"
    execution_manifest = {
        "schema_version": 1,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "repo_commit": repo_commit,
        "runtime_binding": binding.model_dump(mode="json"),
        "trace_id": args.trace_id,
        "model": args.model,
        "reasoning_effort": args.reasoning_effort,
        "max_budget": args.max_budget,
        "llm_timeout_seconds": args.llm_timeout,
        "plan031_manifest_sha256": _sha256(args.manifest),
        "case_ids": list(CASE_ORDER),
        "contracts": frozen_manifest["contracts"],
        "corruption_control": corruption_control,
        "retained_controls": retained_controls,
        "resume_lineage": resume_lineages,
    }
    _write(args.output_dir / "manifest.json", execution_manifest)

    case_readouts: list[dict[str, Any]] = []
    observed_run_id: str | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="archival_source_silence_evaluation",
            executable="scripts/run_archival_source_silence_evaluation.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime_revision,
            config_sha256=config_sha256,
            requested_model=args.model,
            reasoning_effort=args.reasoning_effort,
            max_budget=args.max_budget,
        ) as observed_run:
            observed_run_id = observed_run.run_id
            execution_manifest["observed_run_id"] = observed_run_id
            _write(args.output_dir / "manifest.json", execution_manifest)
            for case in cases:
                case_id = case["case_id"]
                observed_run.set_phase(f"case:{case_id}")
                case_dir = args.output_dir / "cases" / case_id
                case_dir.mkdir(parents=True)
                try:
                    result = run_pipeline(
                        case["corpus_path"].read_text(encoding="utf-8"),
                        model=args.model,
                        verbose=True,
                        partition_repair_attempts=2,
                        prediction_audit_model=args.model,
                        prediction_audit_attempts=0,
                        mechanism_audit_model=args.model,
                        mechanism_audit_attempts=1,
                        output_dir=str(case_dir),
                        theories=case["theory_path"].read_text(encoding="utf-8"),
                        source_packet=case["packet"],
                        source_packet_path=str(case["packet_path"]),
                        inference_design=case["design"],
                        trace_id=f"{args.trace_id}/{case_id}",
                        max_budget=args.max_budget,
                        budget_scope_trace_id=args.trace_id,
                        reasoning_effort=args.reasoning_effort,
                        model_justification=args.model_justification,
                        llm_client_runtime=binding,
                        llm_timeout=args.llm_timeout,
                        refine=False,
                        critic=False,
                        central_claim_review=False,
                        resume_source_trace_id=(
                            ",".join(
                                item["source_trace_id"] for item in resume_lineages
                            )
                            if resume_lineages
                            else None
                        ),
                        resume_target_trace_id=(
                            args.trace_id if resume_lineages else None
                        ),
                        resume_ledger_path=(
                            str(resume_ledger_path) if resume_lineages else None
                        ),
                    )
                except Exception as exc:
                    _write(
                        case_dir / "failure.json",
                        {"error_type": exc.__class__.__name__, "error": str(exc)},
                    )
                    raise
                _write(case_dir / "result.json", result)
                case_readout = _case_readout(case_id, result)
                case_readout.update(
                    {
                        "result_path": str(case_dir / "result.json"),
                        "result_sha256": _sha256(case_dir / "result.json"),
                    }
                )
                _write(case_dir / "readout.json", case_readout)
                case_readouts.append(case_readout)
                _write(args.output_dir / "partial_readout.json", {"cases": case_readouts})
    except (Exception, KeyboardInterrupt) as exc:
        failure: dict[str, Any] = {
            "observed_run_id": observed_run_id,
            "completed_case_ids": [item["case_id"] for item in case_readouts],
            "error_type": exc.__class__.__name__,
            "error": str(exc),
        }
        if observed_run_id is not None:
            try:
                _write(
                    args.output_dir / "observed_run.json",
                    get_observed_run(observed_run_id),
                )
                trace = summarize_trace(args.trace_id)
                if trace is None:
                    raise RuntimeError("failed evaluation has no persisted trace summary")
                _write(args.output_dir / "trace_summary.json", trace)
            except Exception as diagnostic_exc:
                failure["diagnostic_capture_error"] = {
                    "error_type": diagnostic_exc.__class__.__name__,
                    "error": str(diagnostic_exc),
                }
        _write(
            args.output_dir / "run_failure.json",
            failure,
        )
        raise

    assert observed_run_id is not None
    record = get_observed_run(observed_run_id)
    trace = summarize_trace(args.trace_id)
    if trace is None:
        raise RuntimeError("completed evaluation has no persisted trace summary")
    _write(args.output_dir / "observed_run.json", record)
    outcome = determine_provisional_outcome(case_readouts)
    readout = {
        "schema_version": 1,
        "provisional_outcome": outcome,
        "requires_independent_signoff": True,
        "invalid_numerical_admissions": None,
        "invalid_admissions_note": "Semantic validity is pending independent source-opportunity sign-off.",
        "cases": case_readouts,
        "retained_controls": retained_controls,
        "corruption_control": corruption_control,
        "operational_trace": {
            "observed_run_id": record.run_id,
            "linked_call_count": record.linked_call_count,
            "llm_calls": trace["llm_calls"],
            "llm_errors": trace["llm_errors"],
            "total_cost_usd": trace["total_cost"],
            "total_tokens": trace["total_tokens"],
            "first_timestamp": trace["first_timestamp"],
            "last_timestamp": trace["last_timestamp"],
            "calls": [
                {
                    "trace_id": item["trace_id"],
                    "model": item["model"],
                    "task": item["task"],
                    "latency_seconds": item["latency_s"],
                    "cost_usd": item["cost"],
                    "total_tokens": item["total_tokens"],
                    "error": item["error"],
                }
                for item in trace["timeline"]
                if item["kind"] == "llm_call"
            ],
        },
        "resume_lineage": {
            "sources": resume_lineages,
            "reused_call_count": (
                sum(
                    json.loads(line).get("status") == "reused"
                    for line in resume_ledger_path.read_text(encoding="utf-8").splitlines()
                )
                if resume_lineages
                else 0
            ),
            "rejected_resume_count": (
                sum(
                    json.loads(line).get("status") == "rejected_response_validation"
                    for line in resume_ledger_path.read_text(encoding="utf-8").splitlines()
                )
                if resume_lineages
                else 0
            ),
            "resume_ledger_path": (
                str(resume_ledger_path) if resume_lineages else None
            ),
            "composite_observed_cost_usd": (
                sum(item["source_cost_usd"] for item in resume_lineages)
                + trace["total_cost"]
                if resume_lineages
                else trace["total_cost"]
            ),
            "composite_total_tokens": (
                sum(item["source_total_tokens"] for item in resume_lineages)
                + trace["total_tokens"]
                if resume_lineages
                else trace["total_tokens"]
            ),
        }
        if resume_lineages
        else None,
    }
    _write(args.output_dir / "readout.json", readout)
    print(f"readout: {args.output_dir / 'readout.json'}")
    print(f"provisional outcome: {outcome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
