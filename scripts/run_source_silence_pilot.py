"""Run held-out nonconfirmatory controls for the Plan 030 source-silence pilot."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pt.bayesian import run_bayesian_policy_analysis
from pt.llm import DEFAULT_MODEL, llm_run_config
from pt.pass_absence import run_absence
from pt.pass_absence_audit import (
    apply_accepted_source_silence,
    require_source_silence_audit_integrity,
    source_silence_extraction_sha256,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import ProcessTracingResult
from pt.source_packet import load_source_packet, require_stable_source_ids


POSITIVE_RESULT_SHA256 = "f3316aecdb2de29da64d73ee46e5192a646d5f9d5cea95525591f783350de23a"
BOUNDARY_RESULT_SHA256 = "5fe6fbdd78bf4f9b24b4aba7e9f69295f6210ac6d04e270feab2c048d8835459"
BOUNDARY_READOUT_SHA256 = "963666be05dc2cba0bf672a6c9e2cd907123ca3a0578787aff7ec71edee05ea5"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _parse_case(value: str) -> tuple[str, Path]:
    case_id, separator, raw_path = value.partition("=")
    if not separator or not case_id.strip() or not raw_path.strip():
        raise argparse.ArgumentTypeError("case must be CASE_ID=/path/to/result.json")
    if not case_id.replace("_", "").replace("-", "").isalnum():
        raise argparse.ArgumentTypeError("case ID may contain letters, numbers, _ and -")
    return case_id, Path(raw_path).expanduser()


def _support(result: Any) -> dict[str, float]:
    return {item.hypothesis_id: item.final_posterior for item in result.posteriors}


def _validate_nonconfirmatory(result: ProcessTracingResult, case_id: str) -> None:
    if result.inference_design is None:
        raise ValueError(f"{case_id}: missing inference design")
    if result.inference_design.mode != "exploratory_full_corpus":
        raise ValueError(f"{case_id}: held-out control must be exploratory_full_corpus")
    if result.inference_status != "exploratory_post_selection":
        raise ValueError(f"{case_id}: held-out control has unexpected inference status")
    if result.prior_specification is None:
        raise ValueError(f"{case_id}: missing typed prior specification")
    if result.source_packet is not None or result.source_coverage is not None:
        raise ValueError(f"{case_id}: control unexpectedly has admitted source scope")


def validate_retained_controls(
    *,
    positive_result_path: Path,
    positive_packet_path: Path,
    boundary_result_path: Path,
    boundary_readout_path: Path,
) -> dict[str, Any]:
    observed_hashes = {
        "plan028_positive_result_sha256": _sha256(positive_result_path),
        "plan029_boundary_result_sha256": _sha256(boundary_result_path),
        "plan029_boundary_readout_sha256": _sha256(boundary_readout_path),
    }
    expected_hashes = {
        "plan028_positive_result_sha256": POSITIVE_RESULT_SHA256,
        "plan029_boundary_result_sha256": BOUNDARY_RESULT_SHA256,
        "plan029_boundary_readout_sha256": BOUNDARY_READOUT_SHA256,
    }
    if observed_hashes != expected_hashes:
        raise ValueError("retained source-silence control hash mismatch")

    positive_raw = json.loads(positive_result_path.read_text(encoding="utf-8"))
    positive = ProcessTracingResult.model_validate(positive_raw)
    packet = load_source_packet(positive_packet_path)
    packet_ids = set(require_stable_source_ids(packet))
    coverage = positive_raw.get("source_coverage", {})
    covered_ids = [
        item["source_id"]
        for item in coverage.get("items", [])
        if item.get("covered_in_input") is True
        and item.get("covered_in_evidence") is True
        and item.get("source_id") in packet_ids
    ]
    if not covered_ids:
        raise ValueError("positive control has no covered admitted sources")
    resolution = positive.absence.source_silence_audit_resolution
    adjusted_expected = positive.absence.absence_adjusted_testing
    no_absence_expected = positive.absence.no_absence_bayesian
    if resolution is None or adjusted_expected is None or no_absence_expected is None:
        raise ValueError("positive control lacks accepted source-silence lineage")
    hypothesis_ids = [item.id for item in positive.hypothesis_space.hypotheses]
    evidence_ids = [item.id for item in positive.extraction.evidence]
    source_scope_context = packet.to_prompt_context()
    require_source_silence_audit_integrity(
        positive.absence,
        resolution,
        testing=positive.testing,
        extraction_sha256=source_silence_extraction_sha256(positive.extraction),
        source_scope_context=source_scope_context,
        inference_mode="theory_first",
        hypothesis_ids=hypothesis_ids,
        evidence_ids=evidence_ids,
        source_ids=covered_ids,
    )
    adjusted = apply_accepted_source_silence(
        positive.testing, positive.extraction, positive.absence, resolution
    )
    if adjusted != adjusted_expected:
        raise ValueError("positive control adjusted testing did not reproduce")
    evidence_types: dict[str, str] = {
        item.id: item.evidence_type for item in positive.extraction.evidence
    }
    no_absence = run_bayesian_policy_analysis(
        positive.testing,
        hypothesis_ids,
        priors=positive.prior_specification.weights if positive.prior_specification else None,
        include_residual=True,
        evidence_types=evidence_types,
    )
    adjusted_bayes = run_bayesian_policy_analysis(
        adjusted,
        hypothesis_ids,
        priors=positive.prior_specification.weights if positive.prior_specification else None,
        include_residual=True,
        evidence_types=evidence_types,
    )
    if no_absence != no_absence_expected or adjusted_bayes != positive.bayesian:
        raise ValueError("positive control Bayesian results did not reproduce")

    boundary = json.loads(boundary_readout_path.read_text(encoding="utf-8"))
    if (
        boundary.get("candidate_count") != 0
        or boundary.get("invalid_numerical_updates") != 0
        or any(value != 0 for value in boundary.get("support_delta", {}).values())
    ):
        raise ValueError("boundary control no-update result did not reproduce")
    return {
        "status": "reproduced",
        "observed_hashes": observed_hashes,
        "positive_candidate_count": len(positive.absence.source_silence_likelihoods),
        "positive_accepted_count": sum(item.accepted for item in resolution.judgments),
        "positive_adjusted_testing_exact": True,
        "positive_bayesian_exact": True,
        "boundary_zero_update_exact": True,
    }


def _run_case(
    *,
    case_id: str,
    result_path: Path,
    output_dir: Path,
    model: str,
    observed_run: Any,
) -> dict[str, Any]:
    result = ProcessTracingResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    _validate_nonconfirmatory(result, case_id)
    assert result.inference_design is not None
    assert result.prior_specification is not None
    absence = run_absence(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        model=model,
        trace_id=observed_run.child_trace_id(case_id),
        source_scope_context=None,
    )
    case_dir = output_dir / "cases" / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    _write(case_dir / "absence.json", absence)

    hypothesis_ids = [item.id for item in result.hypothesis_space.hypotheses]
    evidence_types: dict[str, str] = {
        item.id: item.evidence_type for item in result.extraction.evidence
    }
    unchanged = run_bayesian_policy_analysis(
        result.testing,
        hypothesis_ids,
        priors=result.prior_specification.weights,
        include_residual=True,
        evidence_types=evidence_types,
    )
    _write(case_dir / "unchanged_bayesian.json", unchanged)
    return {
        "case_id": case_id,
        "input_result": str(result_path.resolve()),
        "input_result_sha256": _sha256(result_path),
        "inference_mode": result.inference_design.mode,
        "inference_status": result.inference_status,
        "evidence_count": len(result.extraction.evidence),
        "evaluation_count": len(absence.evaluations),
        "producer_candidate_count": len(absence.source_silence_likelihoods),
        "admitted_candidate_count": 0,
        "candidate_disposition": "blocked_by_nonconfirmatory_mode",
        "testing_mutated": False,
        "comparative_support": _support(unchanged),
        "evaluations": [
            {
                "hypothesis_id": item.hypothesis_id,
                "prediction_id": item.prediction_id,
                "would_be_extractable": item.would_be_extractable,
                "severity": item.severity,
                "reasoning": item.reasoning,
            }
            for item in absence.evaluations
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", type=_parse_case, required=True)
    parser.add_argument("--positive-control-result", required=True, type=Path)
    parser.add_argument("--positive-control-packet", required=True, type=Path)
    parser.add_argument("--boundary-control-result", required=True, type=Path)
    parser.add_argument("--boundary-control-readout", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-budget", required=True, type=float)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--model-justification", required=True)
    parser.add_argument("--llm-timeout", type=int, default=300)
    args = parser.parse_args(argv)
    if len(args.case) < 3:
        parser.error("at least three held-out cases are required")
    case_ids = [case_id for case_id, _ in args.case]
    if len(case_ids) != len(set(case_ids)):
        parser.error("case IDs must be unique")
    if not math.isfinite(args.max_budget) or args.max_budget <= 0:
        parser.error("--max-budget must be finite and positive")
    if not args.trace_id.strip() or not args.model.strip():
        parser.error("trace ID and model must not be blank")
    if args.output_dir.exists():
        parser.error("output directory already exists; pilot artifacts are immutable")

    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    os.environ["LLM_CLIENT_TIMEOUT_POLICY"] = "allow"
    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    binding = validate_llm_client_runtime()
    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    if runtime_revision != binding.actual_revision:
        raise RuntimeError("launcher runtime revision does not match validated import")
    if config_sha256 != f"sha256:{binding.manifest_sha256}":
        raise RuntimeError("launcher config digest does not match validated manifest")

    with ObservedRun(
        project="process_tracing",
        operation="source_silence_representative_pilot",
        executable="scripts/run_source_silence_pilot.py",
        root_trace_id=args.trace_id,
        runtime_revision=runtime_revision,
        config_sha256=config_sha256,
        requested_model=args.model,
        reasoning_effort=args.reasoning_effort,
        max_budget=args.max_budget,
    ) as observed_run:
        observed_run.set_phase("input_validation")
        args.output_dir.mkdir(parents=True)
        retained_controls = validate_retained_controls(
            positive_result_path=args.positive_control_result,
            positive_packet_path=args.positive_control_packet,
            boundary_result_path=args.boundary_control_result,
            boundary_readout_path=args.boundary_control_readout,
        )
        repo_commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
        ).stdout.strip()
        manifest = {
            "schema_version": 1,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "repo_commit": repo_commit,
            "runtime_binding": binding.model_dump(mode="json"),
            "trace_id": args.trace_id,
            "observed_run_id": observed_run.run_id,
            "model": args.model,
            "reasoning_effort": args.reasoning_effort,
            "max_budget": args.max_budget,
            "cases": [
                {"case_id": case_id, "path": str(path.resolve()), "sha256": _sha256(path)}
                for case_id, path in args.case
            ],
        }
        _write(args.output_dir / "manifest.json", manifest)
        case_results = []
        with llm_run_config(
            max_budget=args.max_budget,
            budget_scope_trace_id=args.trace_id,
            reasoning_effort=args.reasoning_effort,
            model_justification=args.model_justification,
            llm_timeout=args.llm_timeout,
        ):
            for case_id, path in args.case:
                observed_run.set_phase(f"absence:{case_id}")
                case_results.append(
                    _run_case(
                        case_id=case_id,
                        result_path=path,
                        output_dir=args.output_dir,
                        model=args.model,
                        observed_run=observed_run,
                    )
                )
        observed_run.set_phase("readout")
        readout = {
            "schema_version": 1,
            "provisional_outcome": "acquire_archival_cases",
            "new_case_count": len(case_results),
            "invalid_numerical_admissions": 0,
            "cases": case_results,
            "retained_controls": retained_controls,
            "decision_basis": (
                "Available controls pass mode restraint, but the three new cases are "
                "exploratory and lack admitted archival source packets; acquire genuinely "
                "theory-first archival cases before a broader reliability claim."
            ),
            "requires_independent_signoff": True,
        }
        _write(args.output_dir / "readout.json", readout)

    record = get_observed_run(observed_run.run_id)
    _write(args.output_dir / "observed_run.json", record)
    trace = summarize_trace(args.trace_id)
    if trace is None:
        raise RuntimeError("completed pilot has no persisted trace summary")
    readout["operational_trace"] = {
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
    }
    _write(args.output_dir / "readout.json", readout)
    print(f"readout: {args.output_dir / 'readout.json'}")
    print(f"outcome: {readout['provisional_outcome']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
