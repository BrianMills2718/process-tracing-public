#!/usr/bin/env python3
"""Run Plan 033's independent audit of Plan 032 qualitative non-admissions."""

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

from llm_client import render_prompt

from pt.llm import DEFAULT_MODEL, call_llm, llm_run_config
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import (
    ProcessTracingResult,
    SourceSilenceNonAdmissionAuditResponse,
    SourceSilenceNonAdmissionJudgment,
)
from pt.source_packet import load_source_packet
from scripts.run_source_silence_pilot import (
    validate_retained_controls as validate_plan030_retained_controls,
)

PROMPT = Path(__file__).parents[1] / "pt/prompts/source_silence_non_admission_audit.yaml"
REVIEW_CONTEXT_MAX_CHARS = 3_000_000
PLAN032_ROOT = Path.home() / "projects/data/process_tracing/calibrations/source_silence/plan032_archival_v10"
OUTPUT_ROOT = Path.home() / "projects/data/process_tracing/calibrations/source_silence/plan033_non_admission_audit_v1"
CASE_ORDER = (
    "cuban_missile_quarantine",
    "federal_convention_representation",
    "truman_israel_recognition",
)
EXPECTED_RESULT_HASHES = {
    "cuban_missile_quarantine": "71a6c46efa00705843268790526369a976f36867fc7abc1d9cfb63015ddc3c35",
    "federal_convention_representation": "c9876d1917ded83560c6914298aaea5fdb8244b7e68b1f07fa0a8fc9cab5a4a7",
    "truman_israel_recognition": "df0affa9240f0e8c0c1b5f3f2a362cdd428d2901c54d79a3f835be7cac7b2595",
}
EXPECTED_FINDING_COUNTS = {
    "cuban_missile_quarantine": 5,
    "federal_convention_representation": 3,
    "truman_israel_recognition": 3,
}
EXPECTED_CONTROL_HASHES = {
    "positive_result": "f3316aecdb2de29da64d73ee46e5192a646d5f9d5cea95525591f783350de23a",
    "boundary_result": "5fe6fbdd78bf4f9b24b4aba7e9f69295f6210ac6d04e270feab2c048d8835459",
    "boundary_readout": "963666be05dc2cba0bf672a6c9e2cd907123ca3a0578787aff7ec71edee05ea5",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _unit_id(case_id: str, hypothesis_id: str, prediction_id: str) -> str:
    return f"{case_id}:{hypothesis_id}:{prediction_id}"


def load_frozen_cases(plan032_root: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    seen: set[str] = set()
    for case_id in CASE_ORDER:
        result_path = plan032_root / "cases" / case_id / "result.json"
        if _sha256(result_path) != EXPECTED_RESULT_HASHES[case_id]:
            raise ValueError(f"{case_id}: frozen result hash mismatch")
        result = ProcessTracingResult.model_validate_json(result_path.read_text(encoding="utf-8"))
        if result.absence.source_silence_likelihoods:
            raise ValueError(f"{case_id}: frozen result unexpectedly contains numerical candidates")
        evaluations = result.absence.evaluations
        if len(evaluations) != EXPECTED_FINDING_COUNTS[case_id]:
            raise ValueError(f"{case_id}: qualitative finding membership changed")
        hypotheses = {item.id: item for item in result.hypothesis_space.hypotheses}
        units = []
        for finding in evaluations:
            unit_id = _unit_id(case_id, finding.hypothesis_id, finding.prediction_id)
            if unit_id in seen:
                raise ValueError(f"duplicate audit unit {unit_id}")
            seen.add(unit_id)
            hypothesis = hypotheses[finding.hypothesis_id]
            prediction = next(
                item for item in hypothesis.observable_predictions if item.id == finding.prediction_id
            )
            units.append(
                {
                    "unit_id": unit_id,
                    "hypothesis": hypothesis.model_dump(mode="json"),
                    "prediction": prediction.model_dump(mode="json"),
                    "missing_evidence": finding.missing_evidence,
                }
            )
        evidence = [
            {
                "id": item.id,
                "description": item.description,
                "source_text": item.source_text,
                "source_id": item.source_id,
                "source_genre": item.source_genre,
                "trace_production_relevance": item.trace_production_relevance,
            }
            for item in result.extraction.evidence
        ]
        packet_path = Path(result.source_packet.source_packet_path)  # type: ignore[union-attr]
        packet = load_source_packet(packet_path)
        cases.append(
            {
                "case_id": case_id,
                "result_path": result_path,
                "result_sha256": EXPECTED_RESULT_HASHES[case_id],
                "result": result,
                "units": units,
                "evidence": evidence,
                "packet": packet,
            }
        )
    if len(seen) != 11:
        raise ValueError("Plan 033 requires exactly 11 unique non-admission units")
    return cases


def _compact_evidence(result: ProcessTracingResult) -> list[dict[str, Any]]:
    return [
        {
            "id": item.id,
            "description": item.description,
            "source_text": item.source_text,
            "source_id": item.source_id,
            "source_genre": item.source_genre,
            "trace_production_relevance": item.trace_production_relevance,
        }
        for item in result.extraction.evidence
    ]


def load_semantic_controls(data_root: Path) -> list[dict[str, Any]]:
    positive_path = data_root / "workbench/runs/run_20260806_143900_6d99/result.json"
    boundary_path = data_root / "plan020-openrouter-luna-native-repair-20260731ao/result.json"
    positive = ProcessTracingResult.model_validate_json(positive_path.read_text(encoding="utf-8"))
    boundary = ProcessTracingResult.model_validate_json(boundary_path.read_text(encoding="utf-8"))

    def make_control(
        control_id: str,
        result: ProcessTracingResult,
        *,
        hypothesis_id: str,
        prediction_id: str,
        missing_evidence: str,
        expected_disposition: str,
    ) -> dict[str, Any]:
        hypothesis = next(item for item in result.hypothesis_space.hypotheses if item.id == hypothesis_id)
        prediction = next(item for item in hypothesis.observable_predictions if item.id == prediction_id)
        packet_path = Path(result.source_packet.source_packet_path)  # type: ignore[union-attr]
        return {
            "case_id": control_id,
            "result": result,
            "units": [
                {
                    "unit_id": f"{control_id}:{hypothesis_id}:{prediction_id}",
                    "hypothesis": hypothesis.model_dump(mode="json"),
                    "prediction": prediction.model_dump(mode="json"),
                    "missing_evidence": missing_evidence,
                }
            ],
            "evidence": _compact_evidence(result),
            "packet": load_source_packet(packet_path),
            "expected_disposition": expected_disposition,
        }

    positive_finding = next(
        item
        for item in positive.absence.evaluations
        if item.hypothesis_id == "h1" and item.prediction_id == "pred_h1_01"
    )
    return [
        make_control(
            "control_positive_complete_minutes",
            positive,
            hypothesis_id="h1",
            prediction_id="pred_h1_01",
            missing_evidence=positive_finding.missing_evidence,
            expected_disposition="missed_candidate",
        ),
        make_control(
            "control_restraint_private_brumaire",
            boundary,
            hypothesis_id="h1",
            prediction_id="pred_h1_01",
            missing_evidence=(
                "No complete private correspondence establishes the pre-coup planning "
                "sequence, actor intent, coalition bargaining, or whether Bonaparte "
                "converted a civilian plot into personalist rule."
            ),
            expected_disposition="valid_qualitative_only",
        ),
    ]


def validate_judgments(
    response: SourceSilenceNonAdmissionAuditResponse,
    case: dict[str, Any],
) -> None:
    expected_units = {item["unit_id"] for item in case["units"]}
    judgments = {item.unit_id: item for item in response.judgments}
    if len(judgments) != len(response.judgments) or set(judgments) != expected_units:
        raise ValueError(f"{case['case_id']}: reviewer must cover every unit exactly once")
    evidence_ids = {item["id"] for item in case["evidence"]}
    evidence_registry_sha256 = hashlib.sha256(
        json.dumps(case["evidence"], sort_keys=True).encode()
    ).hexdigest()
    hypothesis_ids = {item.id for item in case["result"].hypothesis_space.hypotheses}
    source_ids = {item.source_id for item in case["packet"].source_candidates}
    missing_claims = {
        item["unit_id"]: item["missing_evidence"] for item in case["units"]
    }
    for judgment in judgments.values():
        if judgment.missing_evidence_claim != missing_claims[judgment.unit_id]:
            raise ValueError(f"{judgment.unit_id}: judgment changed the literal missing-evidence claim")
        if judgment.query_evidence_registry_sha256 != evidence_registry_sha256:
            raise ValueError(f"{judgment.unit_id}: judgment is not bound to the full registry")
        if set(judgment.partial_observation_evidence_ids) - evidence_ids:
            raise ValueError(f"{judgment.unit_id}: unknown partial-observation evidence ID")
        if judgment.disposition == "missed_candidate":
            if {item.source_id for item in judgment.source_opportunities} - source_ids:
                raise ValueError(f"{judgment.unit_id}: source opportunity is not admitted")
            vector_ids = [item.hypothesis_id for item in judgment.hypothesis_likelihoods]
            if set(vector_ids) != hypothesis_ids or len(vector_ids) != len(set(vector_ids)):
                raise ValueError(f"{judgment.unit_id}: candidate vector is not rival-complete")


def _compact_review_evidence(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    """Deduplicate byte-identical source bodies without dropping review evidence."""

    source_text_registry: dict[str, dict[str, str]] = {}
    evidence_registry: list[dict[str, Any]] = []
    for item in evidence:
        source_text = item["source_text"]
        digest = hashlib.sha256(source_text.encode("utf-8")).hexdigest()
        source_text_ref = f"sha256:{digest}"
        source_text_registry.setdefault(
            source_text_ref,
            {"source_text_ref": source_text_ref, "source_text": source_text},
        )
        evidence_registry.append(
            {
                **{key: value for key, value in item.items() if key != "source_text"},
                "source_text_ref": source_text_ref,
            }
        )
    return {
        "transport": (
            "Complete evidence registry with byte-identical source bodies stored once "
            "and referenced by SHA-256; no evidence item or source text is omitted."
        ),
        "evidence_registry": evidence_registry,
        "source_text_registry": list(source_text_registry.values()),
    }


def _compact_review_testing(case: dict[str, Any]) -> dict[str, Any]:
    """Retain every typed testing decision while omitting repeated explanations."""

    payload = case["result"].testing.model_dump(mode="json")
    payload["transport"] = (
        "Review-complete typed testing inventory; per-row prose and prediction links "
        "are omitted because exact unit predictions and the complete evidence registry "
        "are supplied separately. Likelihood values, dependence, exclusions, and "
        "accepted semantic comparisons remain complete; diagnostic-type labels are "
        "omitted because they do not govern source-silence eligibility."
    )
    for row in payload["evidence_likelihoods"]:
        row.pop("justification", None)
        row.pop("prediction_links", None)
        for likelihood in row["hypothesis_likelihoods"]:
            likelihood.pop("diagnostic_type", None)
    for classification in payload["prediction_classifications"]:
        classification.pop("reasoning", None)
    return payload


def _render_review_prompt(
    case: dict[str, Any],
    *,
    prior: list[dict[str, Any]] | None = None,
    bounded_transport: bool = False,
) -> str:
    packet = case["packet"].model_dump(mode="json")
    context = {
        "case_id": case["case_id"],
        "research_question": case["result"].hypothesis_space.research_question,
        "source_packet": packet,
        "evidence_registry_sha256": hashlib.sha256(
            json.dumps(case["evidence"], sort_keys=True).encode()
        ).hexdigest(),
    }
    if prior is not None:
        context["independent_first_pass_reviews_for_adjudication"] = prior
    messages = render_prompt(
        PROMPT,
        case_context_json=json.dumps(context, indent=2),
        units_json=json.dumps(case["units"], indent=2),
        evidence_json=json.dumps(
            _compact_review_evidence(case["evidence"])
            if bounded_transport
            else case["evidence"],
            indent=2,
        ),
        testing_json=(
            json.dumps(_compact_review_testing(case), indent=2)
            if bounded_transport
            else case["result"].testing.model_dump_json(indent=2)
        ),
    )
    return messages[0]["content"]


def _review_prompt(
    case: dict[str, Any],
    *,
    prior: list[dict[str, Any]] | None = None,
    max_chars: int = REVIEW_CONTEXT_MAX_CHARS,
) -> str:
    """Preserve historical prompts when safe and bound oversized review transport."""

    if max_chars <= 0:
        raise ValueError("non-admission review max_chars must be greater than 0")
    full = _render_review_prompt(case, prior=prior)
    if len(full) <= max_chars:
        return full
    compact = _render_review_prompt(
        case,
        prior=prior,
        bounded_transport=True,
    )
    if len(compact) > max_chars:
        raise ValueError(
            "compact non-admission review exceeds the context-safe transport "
            f"boundary: {len(compact)} > {max_chars} characters; hierarchical "
            "review batching is required"
        )
    return compact


def determine_outcome(final: list[SourceSilenceNonAdmissionJudgment]) -> str:
    if any(item.disposition == "missed_candidate" for item in final):
        return "diagnose_false_restraint_and_test_revision_on_held_out_cases"
    if any(item.disposition == "borderline_requires_adjudication" for item in final):
        return "diagnosis_unresolved_acquire_adjudication_evidence"
    if any(item.disposition == "invalid_finding" for item in final):
        return "diagnose_invalid_qualitative_finding_and_test_revision_on_held_out_cases"
    return "valid_restraint_for_plan032_units_then_select_held_out_opportunity_cases"


def validate_retained_controls(data_root: Path) -> dict[str, Any]:
    paths = {
        "positive_result": data_root / "workbench/runs/run_20260806_143900_6d99/result.json",
        "boundary_result": data_root / "plan020-openrouter-luna-native-repair-20260731ao/result.json",
        "boundary_readout": data_root / "calibrations/source_silence/plan029_brumaire_v1/readout.json",
    }
    observed = {name: _sha256(path) for name, path in paths.items()}
    if observed != EXPECTED_CONTROL_HASHES:
        raise ValueError("retained source-silence control hash mismatch")
    replay = validate_plan030_retained_controls(
        positive_result_path=paths["positive_result"],
        positive_packet_path=Path("docs/source_packets/OBSERVABILITY_WEIGHTED_ABSENCE_CANARY.json"),
        boundary_result_path=paths["boundary_result"],
        boundary_readout_path=paths["boundary_readout"],
    )
    return {
        "positive": "candidate_required",
        "boundary": "valid_qualitative_only",
        "hashes": EXPECTED_CONTROL_HASHES,
        "replay": replay,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan032-root", type=Path, default=PLAN032_ROOT)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--trace-id", default="plan033-source-silence-non-admission-audit-v1")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--max-budget", type=float, default=1.0)
    parser.add_argument("--llm-timeout", type=int, default=900)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.output_dir.exists():
        raise ValueError("output directory already exists")
    if args.model != DEFAULT_MODEL or args.reasoning_effort.lower() != "medium":
        raise ValueError("Plan 033 is frozen to the default Luna model at Medium reasoning")
    if not math.isclose(args.max_budget, 1.0) or args.llm_timeout != 900:
        raise ValueError("Plan 033 budget and timeout policy are frozen")
    if subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, check=True).stdout:
        raise ValueError("evaluation checkout must be clean before paid dispatch")
    cases = load_frozen_cases(args.plan032_root)
    controls = validate_retained_controls(Path.home() / "projects/data/process_tracing")
    semantic_controls = load_semantic_controls(Path.home() / "projects/data/process_tracing")
    binding = validate_llm_client_runtime()
    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    if runtime_revision != binding.actual_revision:
        raise RuntimeError("launcher runtime revision does not match validated import")
    if config_sha256 != f"sha256:{binding.manifest_sha256}":
        raise RuntimeError("launcher config digest does not match validated manifest")
    args.output_dir.mkdir(parents=True)
    manifest = {
        "schema_version": 1,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "repo_commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip(),
        "runtime_binding": binding.model_dump(mode="json"),
        "trace_id": args.trace_id,
        "model": args.model,
        "reasoning_effort": "medium",
        "max_budget": 1.0,
        "llm_timeout_seconds": 900,
        "case_result_hashes": EXPECTED_RESULT_HASHES,
        "unit_count": 11,
        "controls": controls,
        "semantic_control_expectations": {
            case["case_id"]: case["expected_disposition"] for case in semantic_controls
        },
    }
    _write(args.output_dir / "manifest.json", manifest)
    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    from llm_client import ObservedRun, get_observed_run
    from llm_client.observability.query import summarize_trace

    first_pass: dict[str, list[SourceSilenceNonAdmissionAuditResponse]] = {}
    try:
        with ObservedRun(project="process_tracing", operation="source_silence_non_admission_audit", executable=__file__, root_trace_id=args.trace_id, runtime_revision=runtime_revision, config_sha256=config_sha256, requested_model=args.model, reasoning_effort="medium", max_budget=1.0) as observed:
            manifest["observed_run_id"] = observed.run_id
            _write(args.output_dir / "manifest.json", manifest)
            with llm_run_config(max_budget=1.0, budget_scope_trace_id=args.trace_id, reasoning_effort="medium", llm_timeout=900):
                for control in semantic_controls:
                    observed.set_phase(f"control:{control['case_id']}")
                    response = call_llm(
                        _review_prompt(control),
                        SourceSilenceNonAdmissionAuditResponse,
                        task="process_tracing.absence_audit",
                        trace_id=f"{args.trace_id}/controls/{control['case_id']}",
                        model=args.model,
                    )
                    validate_judgments(response, control)
                    disposition = response.judgments[0].disposition
                    if disposition != control["expected_disposition"]:
                        raise ValueError(
                            f"{control['case_id']}: semantic control expected "
                            f"{control['expected_disposition']}, observed {disposition}"
                        )
                    _write(
                        args.output_dir / "semantic_controls" / f"{control['case_id']}.json",
                        response,
                    )
                for case in cases:
                    observed.set_phase(f"review:{case['case_id']}")
                    reviews = []
                    for reviewer in ("a", "b"):
                        response = call_llm(_review_prompt(case), SourceSilenceNonAdmissionAuditResponse, task="process_tracing.absence_audit", trace_id=f"{args.trace_id}/{case['case_id']}/review-{reviewer}", model=args.model)
                        validate_judgments(response, case)
                        reviews.append(response)
                        _write(args.output_dir / "reviews" / f"{case['case_id']}-{reviewer}.json", response)
                    first_pass[case["case_id"]] = reviews
            final: list[SourceSilenceNonAdmissionJudgment] = []
            cases_needing_adjudication: set[str] = set()
            for case_id, reviews in first_pass.items():
                by_unit = [{j.unit_id: j for j in response.judgments} for response in reviews]
                final.extend(by_unit[0].values())
                for unit_id, first in by_unit[0].items():
                    second = by_unit[1][unit_id]
                    if (
                        first.disposition != second.disposition
                        or first.disposition in {"missed_candidate", "borderline_requires_adjudication", "invalid_finding"}
                        or second.disposition in {"missed_candidate", "borderline_requires_adjudication", "invalid_finding"}
                    ):
                        cases_needing_adjudication.add(case_id)
            if cases_needing_adjudication:
                adjudicated: dict[str, SourceSilenceNonAdmissionJudgment] = {}
                with llm_run_config(max_budget=1.0, budget_scope_trace_id=args.trace_id, reasoning_effort="medium", llm_timeout=900):
                    for case in cases:
                        if case["case_id"] not in cases_needing_adjudication:
                            continue
                        relevant = [
                            {
                                "reviewer": reviewer,
                                "judgments": response.model_dump(mode="json")["judgments"],
                            }
                            for reviewer, response in zip(
                                ("a", "b"), first_pass[case["case_id"]], strict=True
                            )
                        ]
                        observed.set_phase(f"adjudicate:{case['case_id']}")
                        response = call_llm(_review_prompt(case, prior=relevant), SourceSilenceNonAdmissionAuditResponse, task="process_tracing.absence_audit", trace_id=f"{args.trace_id}/{case['case_id']}/adjudication", model=args.model)
                        validate_judgments(response, case)
                        _write(args.output_dir / "adjudications" / f"{case['case_id']}.json", response)
                        adjudicated.update({j.unit_id: j for j in response.judgments if j.unit_id in {x["unit_id"] for x in case["units"]}})
                final = [adjudicated.get(j.unit_id, j) for j in final]
    except (Exception, KeyboardInterrupt) as exc:
        failure = {"error_type": exc.__class__.__name__, "error": str(exc), "completed_cases": list(first_pass)}
        observed_run_id = manifest.get("observed_run_id")
        if observed_run_id:
            try:
                _write(args.output_dir / "observed_run.json", get_observed_run(observed_run_id))
                trace = summarize_trace(args.trace_id)
                if trace is not None:
                    _write(args.output_dir / "trace_summary.json", trace)
            except Exception as diagnostic_exc:
                failure["diagnostic_capture_error"] = str(diagnostic_exc)
        _write(args.output_dir / "run_failure.json", failure)
        raise
    record = get_observed_run(manifest["observed_run_id"])
    trace = summarize_trace(args.trace_id)
    if trace is None:
        raise RuntimeError("completed audit has no trace summary")
    _write(args.output_dir / "observed_run.json", record)
    _write(args.output_dir / "trace_summary.json", trace)
    readout = {"schema_version": 1, "provisional_outcome": determine_outcome(final), "requires_independent_signoff": True, "controls": controls, "semantic_controls": {case["case_id"]: case["expected_disposition"] for case in semantic_controls}, "judgments": [j.model_dump(mode="json") for j in final], "operational_trace": trace}
    _write(args.output_dir / "readout.json", readout)
    print(json.dumps(readout, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
