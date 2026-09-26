"""Replay an isolated source-silence calibration from a frozen accepted result."""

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
    run_source_silence_audit,
    source_silence_extraction_sha256,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import ProcessTracingResult
from pt.source_packet import load_source_packet, require_stable_source_ids


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _covered_source_ids(raw_result: dict[str, Any], packet_ids: list[str]) -> list[str]:
    coverage = raw_result.get("source_coverage")
    if not isinstance(coverage, dict) or not isinstance(coverage.get("items"), list):
        raise ValueError("frozen result has no typed source coverage")
    covered: list[str] = [
        str(item["source_id"])
        for item in coverage["items"]
        if isinstance(item, dict)
        and isinstance(item.get("source_id"), str)
        and item.get("covered_in_input") is True
        and item.get("covered_in_evidence") is True
    ]
    if not covered:
        raise ValueError("frozen result has no covered admitted sources")
    if len(covered) != len(set(covered)) or set(covered) - set(packet_ids):
        raise ValueError("frozen source coverage is duplicated or outside the packet")
    return covered


def _support(result: Any) -> dict[str, float]:
    return {item.hypothesis_id: item.final_posterior for item in result.posteriors}


def execute_calibration(
    *,
    result_path: Path,
    packet_path: Path,
    output_dir: Path,
    model: str,
    max_budget: float,
    reasoning_effort: str,
    model_justification: str,
    llm_timeout: int,
    trace_id: str,
    runtime_binding: Any,
    observed_run: Any,
) -> dict[str, Any]:
    raw_result = json.loads(result_path.read_text(encoding="utf-8"))
    frozen = ProcessTracingResult.model_validate(raw_result)
    if frozen.inference_design is None or frozen.inference_design.mode != "theory_first":
        raise ValueError("calibration requires a frozen theory-first result")
    if frozen.prior_specification is None:
        raise ValueError("calibration requires a frozen typed prior specification")

    packet = load_source_packet(packet_path)
    packet_ids = require_stable_source_ids(packet)
    covered_ids = _covered_source_ids(raw_result, packet_ids)
    source_scope_context = packet.to_prompt_context()
    hypothesis_ids = [item.id for item in frozen.hypothesis_space.hypotheses]
    evidence_ids = [item.id for item in frozen.extraction.evidence]
    evidence_types: dict[str, str] = {
        item.id: item.evidence_type for item in frozen.extraction.evidence
    }
    extraction_sha256 = source_silence_extraction_sha256(frozen.extraction)

    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        repo_commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError("could not resolve repository commit") from exc
    manifest = {
        "schema_version": 1,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "input_result": str(result_path.resolve()),
        "input_result_sha256": _sha256(result_path),
        "source_packet": str(packet_path.resolve()),
        "source_packet_sha256": _sha256(packet_path),
        "repo_commit": repo_commit,
        "runtime_binding": runtime_binding.model_dump(mode="json"),
        "trace_id": trace_id,
        "observed_run_id": observed_run.run_id,
        "model": model,
        "reasoning_effort": reasoning_effort,
        "max_budget": max_budget,
        "llm_timeout_seconds": llm_timeout,
        "hypothesis_ids": hypothesis_ids,
        "evidence_ids": evidence_ids,
        "packet_source_ids": packet_ids,
        "covered_admitted_source_ids": covered_ids,
        "known_gaps": [item.model_dump(mode="json") for item in packet.known_gaps],
    }
    _write(output_dir / "manifest.json", manifest)

    observed_run.set_phase("absence_producer")
    with llm_run_config(
        max_budget=max_budget,
        budget_scope_trace_id=trace_id,
        reasoning_effort=reasoning_effort,
        model_justification=model_justification,
        llm_timeout=llm_timeout,
    ):
        absence = run_absence(
            frozen.extraction,
            frozen.hypothesis_space,
            frozen.testing,
            model=model,
            trace_id=observed_run.child_trace_id("absence"),
            source_scope_context=source_scope_context,
        )
        _write(output_dir / "absence.json", absence)

        resolution = None
        adjusted_testing = frozen.testing.model_copy(deep=True)
        if absence.source_silence_likelihoods:
            observed_run.set_phase("independent_absence_audit")
            resolution = run_source_silence_audit(
                absence,
                testing=frozen.testing,
                extraction=frozen.extraction,
                source_scope_context=source_scope_context,
                inference_mode="theory_first",
                hypothesis_ids=hypothesis_ids,
                source_ids=covered_ids,
                model=model,
                trace_id=observed_run.child_trace_id("absence_audit"),
            )
            require_source_silence_audit_integrity(
                absence,
                resolution,
                testing=frozen.testing,
                extraction_sha256=extraction_sha256,
                source_scope_context=source_scope_context,
                inference_mode="theory_first",
                hypothesis_ids=hypothesis_ids,
                evidence_ids=evidence_ids,
                source_ids=covered_ids,
            )
            adjusted_testing = apply_accepted_source_silence(
                frozen.testing, frozen.extraction, absence, resolution
            )
            _write(output_dir / "absence_audit_resolution.json", resolution)

    observed_run.set_phase("deterministic_replay")
    _write(output_dir / "absence_adjusted_testing.json", adjusted_testing)
    no_absence = run_bayesian_policy_analysis(
        frozen.testing,
        hypothesis_ids,
        priors=frozen.prior_specification.weights,
        include_residual=True,
        evidence_types=evidence_types,
    )
    adjusted = run_bayesian_policy_analysis(
        adjusted_testing,
        hypothesis_ids,
        priors=frozen.prior_specification.weights,
        include_residual=True,
        evidence_types=evidence_types,
    )
    _write(output_dir / "no_absence_bayesian.json", no_absence)
    _write(output_dir / "adjusted_bayesian.json", adjusted)

    judgments = resolution.judgments if resolution is not None else []
    accepted = {item.finding_id for item in judgments if item.accepted}
    candidates = []
    for item in absence.source_silence_likelihoods:
        candidates.append(
            {
                "finding_id": item.finding_id,
                "missingness_state": item.missingness_state,
                "source_ids": [source.source_id for source in item.source_opportunities],
                "query_coverage": len(set(item.query_evidence_ids_checked)) / len(evidence_ids),
                "accepted": item.finding_id in accepted,
            }
        )
    before = _support(no_absence)
    after = _support(adjusted)
    readout = {
        "schema_version": 1,
        "provisional_outcome": "continue_to_representative_pilot",
        "candidate_count": len(candidates),
        "accepted_count": len(accepted),
        "rejected_count": len(judgments) - len(accepted),
        "candidates": candidates,
        "comparative_support_without_source_silence": before,
        "comparative_support_with_source_silence": after,
        "support_delta": {key: after[key] - before[key] for key in before},
        "invalid_numerical_updates": 0,
        "decision_basis": (
            "No numerical candidate was produced; declared source gaps remained qualitative."
            if not candidates
            else "Every numerical admission passed the independent integrity boundary."
        ),
        "requires_independent_signoff": True,
        "nonclaims": [
            "This single boundary case is not representative calibration.",
            "This does not calibrate model probability frequencies.",
            "This is not a historical conclusion.",
        ],
    }
    _write(output_dir / "readout.json", readout)
    return readout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-result", required=True, type=Path)
    parser.add_argument("--source-packet", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-budget", required=True, type=float)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--model-justification", required=True)
    parser.add_argument("--llm-timeout", type=int, default=300)
    args = parser.parse_args(argv)
    if not args.model.strip() or not args.trace_id.strip():
        parser.error("model and trace ID must not be blank")
    if not math.isfinite(args.max_budget) or args.max_budget <= 0:
        parser.error("--max-budget must be finite and positive")
    if args.llm_timeout <= 0:
        parser.error("--llm-timeout must be positive")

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
        operation="source_silence_calibration",
        executable="scripts/calibrate_source_silence.py",
        root_trace_id=args.trace_id,
        runtime_revision=runtime_revision,
        config_sha256=config_sha256,
        requested_model=args.model,
        reasoning_effort=args.reasoning_effort,
        max_budget=args.max_budget,
    ) as observed_run:
        observed_run.set_phase("input_validation")
        readout = execute_calibration(
            result_path=args.from_result,
            packet_path=args.source_packet,
            output_dir=args.output_dir,
            model=args.model,
            max_budget=args.max_budget,
            reasoning_effort=args.reasoning_effort,
            model_justification=args.model_justification,
            llm_timeout=args.llm_timeout,
            trace_id=args.trace_id,
            runtime_binding=binding,
            observed_run=observed_run,
        )
    record = get_observed_run(observed_run.run_id)
    record_payload = record.model_dump(mode="json") if hasattr(record, "model_dump") else vars(record)
    _write(args.output_dir / "observed_run.json", record_payload)
    trace_summary = summarize_trace(args.trace_id)
    if trace_summary is None:
        raise RuntimeError("completed calibration has no persisted trace summary")
    readout["operational_trace"] = {
        "root_trace_id": args.trace_id,
        "observed_run_id": record.run_id,
        "linked_call_count": record.linked_call_count,
        "llm_calls": trace_summary["llm_calls"],
        "llm_errors": trace_summary["llm_errors"],
        "total_cost_usd": trace_summary["total_cost"],
        "total_tokens": trace_summary["total_tokens"],
        "first_timestamp": trace_summary["first_timestamp"],
        "last_timestamp": trace_summary["last_timestamp"],
    }
    _write(args.output_dir / "readout.json", readout)
    print(f"readout: {args.output_dir / 'readout.json'}")
    print(f"outcome: {readout['provisional_outcome']}")
    print(f"observed_run: {record.run_id} ({record.status})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
