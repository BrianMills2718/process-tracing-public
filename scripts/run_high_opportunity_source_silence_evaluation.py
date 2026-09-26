#!/usr/bin/env python3
"""Run Plan 035's frozen high-opportunity source-silence evaluation."""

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

from pt import preregistration
from pt.llm import DEFAULT_MODEL, call_llm, llm_run_config
from pt.pipeline import run_pipeline
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import (
    InferenceDesign,
    ProcessTracingResult,
    SourceSilenceNonAdmissionAuditResponse,
    SourceSilenceNonAdmissionJudgment,
)
from pt.source_packet import load_source_packet
from scripts.run_archival_source_silence_evaluation import _case_readout
from scripts.run_source_silence_non_admission_audit import (
    _review_prompt,
    load_semantic_controls,
    validate_judgments,
    validate_retained_controls,
)


PREREGISTRATION_COMMIT = "8f5f5daa13be2045df76f3f63ae8605780d4ddaf"
PLAN_PATH = Path("docs/plans/035_high_opportunity_source_silence_evaluation.md")
GRAPH_PATH = Path("docs/plans/35_high_opportunity_source_silence_evaluation.work-graph.json")
PLAN_SHA256 = "939284013807995a4f197277c1b492fbfc524868ba16277854afd8ef964e47c8"
GRAPH_SHA256 = "e47c4477442d5d09fc2e5829fd9f592aba1c5be2abed2fd84fd9502d0e64a285"
PLAN034_MANIFEST = Path(
    "input_text/archival_validation/plan034/plan034_acquisition_manifest.json"
)
PLAN034_MANIFEST_SHA256 = "76ba7d5bc830f605107595a5bdb1759ca7ddc67a704b3e424f12a2b5b46552c7"
CASE_ORDER = (
    "fomc_october_1979",
    "unsc_resolution_678",
    "senate_civil_rights_cloture",
)
CASE_CONTRACTS = {
    "fomc_october_1979": {
        "packet": Path("docs/source_packets/FOMC_OCTOBER_1979_SOURCE_PACKET.json"),
        "theory": Path("input_text/theories/fomc_october_1979_rivals.txt"),
        "design": Path("input_text/inference_designs/fomc_october_1979_theory_first.json"),
    },
    "unsc_resolution_678": {
        "packet": Path("docs/source_packets/UNSC_RESOLUTION_678_SOURCE_PACKET.json"),
        "theory": Path("input_text/theories/unsc_resolution_678_rivals.txt"),
        "design": Path("input_text/inference_designs/unsc_resolution_678_theory_first.json"),
    },
    "senate_civil_rights_cloture": {
        "packet": Path("docs/source_packets/SENATE_CIVIL_RIGHTS_CLOTURE_SOURCE_PACKET.json"),
        "theory": Path("input_text/theories/senate_civil_rights_cloture_rivals.txt"),
        "design": Path("input_text/inference_designs/senate_civil_rights_cloture_theory_first.json"),
    },
}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_path(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True, timeout=20
    ).stdout.strip()


def require_clean_checkout() -> str:
    if git("status", "--porcelain"):
        raise ValueError("evaluation checkout must be clean before paid dispatch")
    return git("rev-parse", "HEAD")


def verify_preregistration(repo_root: Path) -> dict[str, Any]:
    try:
        git("cat-file", "-e", f"{PREREGISTRATION_COMMIT}^{{commit}}")
    except subprocess.CalledProcessError as exc:
        raise ValueError("Plan 035 preregistration commit is unavailable") from exc
    expected = {str(PLAN_PATH): PLAN_SHA256, str(GRAPH_PATH): GRAPH_SHA256}
    # As in Plan 037: the recorded digests bind the preregistration commit
    # exactly (checked below); the current tree must preserve the promise, not
    # the bookkeeping (status lines, ticked boxes, dependency metadata, unit
    # lifecycle state).
    for path in expected:
        committed_bytes = subprocess.run(
            ["git", "show", f"{PREREGISTRATION_COMMIT}:{path}"],
            check=True,
            capture_output=True,
            timeout=20,
        ).stdout
        current_bytes = (repo_root / path).read_bytes()
        if preregistration.is_plan_document(path):
            preregistration.assert_plan_document_preregistered(
                committed_bytes.decode("utf-8"),
                current_bytes.decode("utf-8"),
                relative_path=path,
            )
        elif preregistration.is_work_graph(path):
            preregistration.assert_work_graph_preregistered(
                committed_bytes, current_bytes, relative_path=path
            )
        elif current_bytes != committed_bytes:
            raise ValueError(f"Plan 035 contract drift: {path}")
    for path, digest in expected.items():
        committed = subprocess.run(
            ["git", "show", f"{PREREGISTRATION_COMMIT}:{path}"],
            check=True,
            capture_output=True,
            timeout=20,
        ).stdout
        if sha256_bytes(committed) != digest:
            raise ValueError(f"preregistration commit does not bind {path}")
    return {
        "commit": PREREGISTRATION_COMMIT,
        "plan_path": str(PLAN_PATH),
        "plan_sha256": PLAN_SHA256,
        "work_graph_path": str(GRAPH_PATH),
        "work_graph_sha256": GRAPH_SHA256,
    }


def validate_frozen_inputs(
    repo_root: Path, manifest_path: Path = PLAN034_MANIFEST
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    resolved_manifest = manifest_path if manifest_path.is_absolute() else repo_root / manifest_path
    if sha256_path(resolved_manifest) != PLAN034_MANIFEST_SHA256:
        raise ValueError("Plan 034 acquisition manifest hash mismatch")
    manifest = json.loads(resolved_manifest.read_text(encoding="utf-8"))
    if manifest.get("semantic_model_calls") != 0:
        raise ValueError("Plan 034 acquisition was not model-held-out")
    if manifest.get("custody", {}).get("preregistration_commit") != (
        "ce08189f8f9bc47c52b353efe1acca537d0c806c"
    ):
        raise ValueError("Plan 034 preregistration custody mismatch")
    corpora = manifest.get("corpora")
    if not isinstance(corpora, dict) or set(corpora) != set(CASE_ORDER):
        raise ValueError("Plan 034 case membership changed")
    cases: list[dict[str, Any]] = []
    custody_contracts = manifest["custody"]["contracts"]
    for case_id in CASE_ORDER:
        corpus_meta = corpora[case_id]
        corpus_path = repo_root / corpus_meta["path"]
        if sha256_path(corpus_path) != corpus_meta["sha256"]:
            raise ValueError(f"{case_id}: corpus hash mismatch")
        text = corpus_path.read_text(encoding="utf-8")
        markers = [line for line in text.splitlines() if line.startswith("[SOURCE ")]
        if markers != corpus_meta["source_markers"] or len(markers) != len(set(markers)):
            raise ValueError(f"{case_id}: source-marker custody mismatch")
        contract_paths = CASE_CONTRACTS[case_id]
        for kind, relative_path in contract_paths.items():
            expected = custody_contracts[str(relative_path)]["preregistration_sha256"]
            if sha256_path(repo_root / relative_path) != expected:
                raise ValueError(f"{case_id}: frozen {kind} contract changed")
        design = InferenceDesign.model_validate_json(
            (repo_root / contract_paths["design"]).read_text(encoding="utf-8")
        )
        if design.mode != "theory_first":
            raise ValueError(f"{case_id}: inference design is not theory_first")
        cases.append(
            {
                "case_id": case_id,
                "corpus_path": corpus_path,
                "corpus_sha256": corpus_meta["sha256"],
                "packet_path": repo_root / contract_paths["packet"],
                "packet": load_source_packet(repo_root / contract_paths["packet"]),
                "theory_path": repo_root / contract_paths["theory"],
                "design_path": repo_root / contract_paths["design"],
                "design": design,
            }
        )
    return manifest, cases


def run_corruption_control(repo_root: Path) -> dict[str, Any]:
    payload = json.loads((repo_root / PLAN034_MANIFEST).read_text(encoding="utf-8"))
    payload["corpora"][CASE_ORDER[0]]["sha256"] = "0" * 64
    with tempfile.TemporaryDirectory(prefix="plan035-corruption-") as directory:
        path = Path(directory) / "manifest.json"
        write_json(path, payload)
        try:
            validate_frozen_inputs(repo_root, path)
        except ValueError as exc:
            return {"status": "rejected", "error": str(exc)}
    raise ValueError("corruption control unexpectedly passed")


def build_review_case(
    case_id: str, result: ProcessTracingResult, packet: Any
) -> dict[str, Any]:
    hypotheses = {item.id: item for item in result.hypothesis_space.hypotheses}
    candidate_units = {
        (item.hypothesis_id, item.prediction_id)
        for item in result.absence.source_silence_likelihoods
    }
    units: list[dict[str, Any]] = []
    seen: set[str] = set()
    for finding in result.absence.evaluations:
        if (finding.hypothesis_id, finding.prediction_id) in candidate_units:
            continue
        unit_id = f"{case_id}:{finding.hypothesis_id}:{finding.prediction_id}"
        if unit_id in seen:
            raise ValueError(f"{case_id}: duplicate non-admission unit {unit_id}")
        seen.add(unit_id)
        hypothesis = hypotheses[finding.hypothesis_id]
        prediction = next(
            item
            for item in hypothesis.observable_predictions
            if item.id == finding.prediction_id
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
    return {
        "case_id": case_id,
        "result": result,
        "units": units,
        "evidence": evidence,
        "packet": packet,
    }


def needs_adjudication(
    first: SourceSilenceNonAdmissionAuditResponse,
    second: SourceSilenceNonAdmissionAuditResponse,
) -> bool:
    first_by_id = {item.unit_id: item for item in first.judgments}
    second_by_id = {item.unit_id: item for item in second.judgments}
    if set(first_by_id) != set(second_by_id):
        raise ValueError("blinded reviews cover different units")
    directional = {
        "missed_candidate",
        "borderline_requires_adjudication",
        "invalid_finding",
    }
    return any(
        first_by_id[unit_id].disposition != second_by_id[unit_id].disposition
        or first_by_id[unit_id].disposition in directional
        or second_by_id[unit_id].disposition in directional
        for unit_id in first_by_id
    )


def determine_provisional_outcome(
    case_readouts: list[dict[str, Any]],
    final_judgments: list[SourceSilenceNonAdmissionJudgment],
) -> str:
    dispositions = {item.disposition for item in final_judgments}
    if "missed_candidate" in dispositions:
        return "diagnose_false_restraint"
    if "invalid_finding" in dispositions:
        return "diagnose_invalid_qualitative_finding"
    if "borderline_requires_adjudication" in dispositions:
        return "diagnosis_unresolved"
    if sum(item["audit_accepted_count"] for item in case_readouts) > 0:
        return "continue_to_representative_calibration"
    return "high_opportunity_non_admission"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
    )
    parser.add_argument(
        "--trace-id", default="plan035-high-opportunity-source-silence-evaluation-v1"
    )
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--max-budget", type=float, default=5.0)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument(
        "--model-justification",
        default=(
            "The governed Luna route is the frozen default for expert process-tracing "
            "production and independent source-opportunity audit in Plan 035."
        ),
    )
    parser.add_argument("--resume-source-trace-id")
    args = parser.parse_args(argv)
    if args.output_dir.exists():
        parser.error("output directory already exists; evaluation artifacts are immutable")
    if args.model != DEFAULT_MODEL:
        parser.error(f"Plan 035 is frozen to {DEFAULT_MODEL}")
    if args.reasoning_effort.casefold() != "medium":
        parser.error("Plan 035 is frozen to Medium reasoning")
    if not math.isclose(args.max_budget, 5.0) or args.llm_timeout != 900:
        parser.error("Plan 035 budget and timeout are frozen at $5.00 and 900 seconds")
    if not args.trace_id.strip() or not args.model_justification.strip():
        parser.error("trace ID and model justification must not be blank")
    return args


def _review_case(
    case: dict[str, Any],
    *,
    output_dir: Path,
    trace_id: str,
    model: str,
) -> tuple[list[SourceSilenceNonAdmissionAuditResponse], list[SourceSilenceNonAdmissionJudgment]]:
    if not case["units"]:
        return [], []
    reviews: list[SourceSilenceNonAdmissionAuditResponse] = []
    for reviewer in ("a", "b"):
        response = call_llm(
            _review_prompt(case),
            SourceSilenceNonAdmissionAuditResponse,
            task="process_tracing.absence_audit",
            trace_id=f"{trace_id}/{case['case_id']}/non-admission-review-{reviewer}",
            model=model,
        )
        validate_judgments(response, case)
        reviews.append(response)
        write_json(output_dir / "reviews" / f"{case['case_id']}-{reviewer}.json", response)
    if not needs_adjudication(reviews[0], reviews[1]):
        return reviews, list(reviews[0].judgments)
    prior = [
        {"reviewer": reviewer, "judgments": response.model_dump(mode="json")["judgments"]}
        for reviewer, response in zip(("a", "b"), reviews, strict=True)
    ]
    adjudication = call_llm(
        _review_prompt(case, prior=prior),
        SourceSilenceNonAdmissionAuditResponse,
        task="process_tracing.absence_audit",
        trace_id=f"{trace_id}/{case['case_id']}/non-admission-adjudication",
        model=model,
    )
    validate_judgments(adjudication, case)
    write_json(output_dir / "adjudications" / f"{case['case_id']}.json", adjudication)
    return reviews, list(adjudication.judgments)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    os.chdir(repo_root)
    repo_commit = require_clean_checkout()
    preregistration = verify_preregistration(repo_root)
    frozen_manifest, cases = validate_frozen_inputs(repo_root)
    corruption_control = run_corruption_control(repo_root)
    controls = validate_retained_controls(Path.home() / "projects/data/process_tracing")
    semantic_controls = load_semantic_controls(Path.home() / "projects/data/process_tracing")
    binding = validate_llm_client_runtime()
    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    if runtime_revision != binding.actual_revision:
        raise RuntimeError("launcher runtime revision does not match validated import")
    if config_sha256 != f"sha256:{binding.manifest_sha256}":
        raise RuntimeError("launcher config digest does not match validated manifest")

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True)
    resume_ledger = output_dir / "resume_ledger.jsonl"
    manifest = {
        "schema_version": 1,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "repo_commit": repo_commit,
        "preregistration": preregistration,
        "plan034_manifest_sha256": PLAN034_MANIFEST_SHA256,
        "plan034_contracts": frozen_manifest["custody"]["contracts"],
        "case_ids": list(CASE_ORDER),
        "case_hashes": {
            case["case_id"]: case["corpus_sha256"] for case in cases
        },
        "model": args.model,
        "reasoning_effort": "medium",
        "max_budget": 5.0,
        "llm_timeout_seconds": 900,
        "trace_id": args.trace_id,
        "runtime_binding": binding.model_dump(mode="json"),
        "corruption_control": corruption_control,
        "retained_controls": controls,
        "semantic_control_expectations": {
            case["case_id"]: case["expected_disposition"] for case in semantic_controls
        },
        "resume_source_trace_id": args.resume_source_trace_id,
    }
    write_json(output_dir / "manifest.json", manifest)

    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    case_readouts: list[dict[str, Any]] = []
    all_judgments: list[SourceSilenceNonAdmissionJudgment] = []
    observed_run_id: str | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="high_opportunity_source_silence_evaluation",
            executable="scripts/run_high_opportunity_source_silence_evaluation.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime_revision,
            config_sha256=config_sha256,
            requested_model=args.model,
            reasoning_effort="medium",
            max_budget=5.0,
        ) as observed:
            observed_run_id = observed.run_id
            manifest["observed_run_id"] = observed_run_id
            write_json(output_dir / "manifest.json", manifest)
            with llm_run_config(
                max_budget=5.0,
                budget_scope_trace_id=args.trace_id,
                reasoning_effort="medium",
                model_justification=args.model_justification,
                llm_timeout=900,
                resume_source_trace_id=args.resume_source_trace_id,
                resume_target_trace_id=(args.trace_id if args.resume_source_trace_id else None),
                resume_ledger_path=(str(resume_ledger) if args.resume_source_trace_id else None),
            ):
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
                            f"{control['case_id']}: expected {control['expected_disposition']}, "
                            f"observed {disposition}"
                        )
                    write_json(
                        output_dir / "semantic_controls" / f"{control['case_id']}.json",
                        response,
                    )

                for case in cases:
                    case_id = case["case_id"]
                    observed.set_phase(f"case:{case_id}:pipeline")
                    case_dir = output_dir / "cases" / case_id
                    case_dir.mkdir(parents=True)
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
                        max_budget=5.0,
                        budget_scope_trace_id=args.trace_id,
                        reasoning_effort="medium",
                        model_justification=args.model_justification,
                        llm_client_runtime=binding,
                        llm_timeout=900,
                        refine=False,
                        critic=False,
                        central_claim_review=False,
                        resume_source_trace_id=args.resume_source_trace_id,
                        resume_target_trace_id=(args.trace_id if args.resume_source_trace_id else None),
                        resume_ledger_path=(str(resume_ledger) if args.resume_source_trace_id else None),
                    )
                    write_json(case_dir / "result.json", result)
                    readout = _case_readout(case_id, result)
                    readout["result_path"] = str(case_dir / "result.json")
                    readout["result_sha256"] = sha256_path(case_dir / "result.json")
                    review_case = build_review_case(case_id, result, case["packet"])
                    observed.set_phase(f"case:{case_id}:non-admission-review")
                    reviews, judgments = _review_case(
                        review_case,
                        output_dir=output_dir,
                        trace_id=args.trace_id,
                        model=args.model,
                    )
                    readout["non_admission_review_count"] = len(reviews)
                    readout["non_admission_final_judgments"] = [
                        item.model_dump(mode="json") for item in judgments
                    ]
                    write_json(case_dir / "readout.json", readout)
                    case_readouts.append(readout)
                    all_judgments.extend(judgments)
                    write_json(
                        output_dir / "partial_readout.json",
                        {
                            "cases": case_readouts,
                            "completed_case_ids": [item["case_id"] for item in case_readouts],
                        },
                    )
    except (Exception, KeyboardInterrupt) as exc:
        failure: dict[str, Any] = {
            "observed_run_id": observed_run_id,
            "completed_case_ids": [item["case_id"] for item in case_readouts],
            "error_type": exc.__class__.__name__,
            "error": str(exc),
        }
        if observed_run_id:
            try:
                write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
                trace = summarize_trace(args.trace_id)
                if trace is not None:
                    write_json(output_dir / "trace_summary.json", trace)
            except Exception as diagnostic_exc:
                failure["diagnostic_capture_error"] = str(diagnostic_exc)
        write_json(output_dir / "run_failure.json", failure)
        raise

    assert observed_run_id is not None
    record = get_observed_run(observed_run_id)
    trace = summarize_trace(args.trace_id)
    if trace is None:
        raise RuntimeError("completed evaluation has no trace summary")
    write_json(output_dir / "observed_run.json", record)
    write_json(output_dir / "trace_summary.json", trace)
    outcome = determine_provisional_outcome(case_readouts, all_judgments)
    readout = {
        "schema_version": 1,
        "provisional_outcome": outcome,
        "requires_independent_signoff": True,
        "invalid_numerical_admissions": None,
        "invalid_admissions_note": (
            "Validity of every accepted numerical admission remains pending fresh "
            "execution-based sign-off."
        ),
        "cases": case_readouts,
        "final_non_admission_judgments": [
            item.model_dump(mode="json") for item in all_judgments
        ],
        "retained_controls": controls,
        "semantic_control_expectations": manifest["semantic_control_expectations"],
        "corruption_control": corruption_control,
        "operational_trace": trace,
        "resume_ledger_path": str(resume_ledger) if resume_ledger.exists() else None,
    }
    write_json(output_dir / "readout.json", readout)
    print(f"readout: {output_dir / 'readout.json'}")
    print(f"provisional outcome: {outcome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
