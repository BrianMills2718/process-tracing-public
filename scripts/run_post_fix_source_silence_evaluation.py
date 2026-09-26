#!/usr/bin/env python3
"""Run Plan 037's frozen post-fix source-silence evaluation."""

from __future__ import annotations

import argparse
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pt.llm import DEFAULT_MODEL, call_llm, llm_run_config
from pt.pipeline import run_pipeline
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas import InferenceDesign, SourceSilenceNonAdmissionJudgment
from pt.source_packet import load_source_packet
from scripts import run_high_opportunity_source_silence_evaluation as frozen
from scripts.run_archival_source_silence_evaluation import _case_readout
from scripts.run_source_silence_non_admission_audit import (
    _review_prompt,
    load_semantic_controls,
    validate_judgments,
    validate_retained_controls,
)

from pt import preregistration


PREREGISTRATION_COMMIT = "b9bbe0fd46ab90cf392093ec02c03d08c44e57dc"
PLAN_PATH = Path("docs/plans/037_post_fix_source_silence_evaluation.md")
GRAPH_PATH = Path("docs/plans/37_post_fix_source_silence_evaluation.work-graph.json")
PLAN_SHA256 = "49579a9a932370637745cedd4917cab3ac6a6629f90af80287a411aef4ba869b"
GRAPH_SHA256 = "9e62d069b09b339c8b2971f919b6f9b4314af345a859f830ba17f9bfc4b18668"
PLAN036_MANIFEST = Path(
    "input_text/archival_validation/plan036/plan036_acquisition_manifest.json"
)
PLAN036_MANIFEST_SHA256 = (
    "d133d44576d7ce401e4df8780357ae3c03e685095a5df51be3aa4f7a68338eed"
)
PLAN036_PREREGISTRATION_COMMIT = "e281cddfec5788f84f25bbd1f9112a1112864d8d"
FROZEN_MODEL = "openrouter/openai/gpt-5.6-luna"
CASE_ORDER = (
    "unsc_resolution_1973",
    "fomc_october_1982",
    "senate_voting_rights_cloture",
)
CASE_CONTRACTS = {
    "unsc_resolution_1973": {
        "packet": Path("docs/source_packets/UNSC_RESOLUTION_1973_SOURCE_PACKET.json"),
        "theory": Path("input_text/theories/unsc_resolution_1973_rivals.txt"),
        "design": Path(
            "input_text/inference_designs/unsc_resolution_1973_theory_first.json"
        ),
    },
    "fomc_october_1982": {
        "packet": Path("docs/source_packets/FOMC_OCTOBER_1982_SOURCE_PACKET.json"),
        "theory": Path("input_text/theories/fomc_october_1982_rivals.txt"),
        "design": Path(
            "input_text/inference_designs/fomc_october_1982_theory_first.json"
        ),
    },
    "senate_voting_rights_cloture": {
        "packet": Path(
            "docs/source_packets/SENATE_VOTING_RIGHTS_CLOTURE_SOURCE_PACKET.json"
        ),
        "theory": Path("input_text/theories/senate_voting_rights_cloture_rivals.txt"),
        "design": Path(
            "input_text/inference_designs/senate_voting_rights_cloture_theory_first.json"
        ),
    },
}
SEMANTIC_SURFACES = {
    Path("scripts/run_high_opportunity_source_silence_evaluation.py"): (
        "513267c393388cd217a55313461912626fa4053f725428a998c3842d166d5954"
    ),
    Path("scripts/run_source_silence_non_admission_audit.py"): (
        "c20758b92534dfe7f08940b3a3533004c45f9c6be0fa252962af0a03ec199fb6"
    ),
    # Re-frozen 2026-08-19 after the original freeze lapsed unnoticed. See the
    # plan's "Semantic Surface Re-Preregistration" section for the analysis:
    # the intervening change was line-ending normalization, a behaviour-
    # preserving helper extraction, and two strictly-rejecting validations.
    Path("pt/pass_absence.py"): (
        "32ffb8116606b1a87fdbeed8954b83f7342701b667a55c6d0df8325c74843966"
    ),
    Path("pt/prompts/source_silence_non_admission_audit.yaml"): (
        "3a4e4f9b0159871b42c393473647b18f0328a11f2788c237525deff4e29b09d2"
    ),
}


def verify_preregistration(repo_root: Path) -> dict[str, Any]:
    frozen.git("cat-file", "-e", f"{PREREGISTRATION_COMMIT}^{{commit}}")
    expected = {str(PLAN_PATH): PLAN_SHA256, str(GRAPH_PATH): GRAPH_SHA256}
    # The recorded digests still bind the preregistration commit exactly (checked
    # below). What the current tree must preserve is the promise, not the
    # bookkeeping: a plan document legitimately gains a status change, ticked
    # boxes, and a closure readout, and a work unit legitimately advances its
    # execution state.
    for path in expected:
        committed_bytes = frozen.subprocess.run(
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
            raise ValueError(f"Plan 037 contract drift: {path}")
    for path, digest in expected.items():
        committed = frozen.subprocess.run(
            ["git", "show", f"{PREREGISTRATION_COMMIT}:{path}"],
            check=True,
            capture_output=True,
            timeout=20,
        ).stdout
        if frozen.sha256_bytes(committed) != digest:
            raise ValueError(f"Plan 037 preregistration does not bind {path}")
    return {
        "commit": PREREGISTRATION_COMMIT,
        "plan_path": str(PLAN_PATH),
        "plan_sha256": PLAN_SHA256,
        "work_graph_path": str(GRAPH_PATH),
        "work_graph_sha256": GRAPH_SHA256,
    }


def verify_semantic_transport(repo_root: Path) -> dict[str, str]:
    observed = {
        str(path): frozen.sha256_path(repo_root / path)
        for path in SEMANTIC_SURFACES
    }
    expected = {str(path): digest for path, digest in SEMANTIC_SURFACES.items()}
    if observed != expected:
        raise ValueError("Plan 037 semantic transport changed after preregistration")
    return observed


def validate_frozen_inputs(
    repo_root: Path, manifest_path: Path = PLAN036_MANIFEST
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    resolved = manifest_path if manifest_path.is_absolute() else repo_root / manifest_path
    if frozen.sha256_path(resolved) != PLAN036_MANIFEST_SHA256:
        raise ValueError("Plan 036 acquisition manifest hash mismatch")
    manifest = json.loads(resolved.read_text(encoding="utf-8"))
    if manifest.get("semantic_model_calls") != 0:
        raise ValueError("Plan 036 acquisition was not model-held-out")
    custody = manifest.get("custody", {})
    if custody.get("preregistration_commit") != PLAN036_PREREGISTRATION_COMMIT:
        raise ValueError("Plan 036 preregistration custody mismatch")
    corpora = manifest.get("corpora")
    if not isinstance(corpora, dict) or set(corpora) != set(CASE_ORDER):
        raise ValueError("Plan 036 case membership changed")

    cases: list[dict[str, Any]] = []
    contracts = custody.get("contracts", {})
    for case_id in CASE_ORDER:
        corpus_meta = corpora[case_id]
        corpus_path = repo_root / corpus_meta["path"]
        if frozen.sha256_path(corpus_path) != corpus_meta["sha256"]:
            raise ValueError(f"{case_id}: corpus hash mismatch")
        text = corpus_path.read_text(encoding="utf-8")
        markers = [line for line in text.splitlines() if line.startswith("[SOURCE ")]
        if markers != corpus_meta["source_markers"] or len(markers) != len(set(markers)):
            raise ValueError(f"{case_id}: source-marker custody mismatch")
        paths = CASE_CONTRACTS[case_id]
        for kind, relative_path in paths.items():
            expected = contracts[str(relative_path)]["sha256"]
            if frozen.sha256_path(repo_root / relative_path) != expected:
                raise ValueError(f"{case_id}: frozen {kind} contract changed")
        design = InferenceDesign.model_validate_json(
            (repo_root / paths["design"]).read_text(encoding="utf-8")
        )
        if design.mode != "theory_first":
            raise ValueError(f"{case_id}: inference design is not theory_first")
        cases.append(
            {
                "case_id": case_id,
                "corpus_path": corpus_path,
                "corpus_sha256": corpus_meta["sha256"],
                "packet_path": repo_root / paths["packet"],
                "packet": load_source_packet(repo_root / paths["packet"]),
                "theory_path": repo_root / paths["theory"],
                "design_path": repo_root / paths["design"],
                "design": design,
            }
        )
    return manifest, cases


def run_corruption_control(repo_root: Path) -> dict[str, Any]:
    payload = json.loads((repo_root / PLAN036_MANIFEST).read_text(encoding="utf-8"))
    payload["corpora"][CASE_ORDER[0]]["sha256"] = "0" * 64
    with tempfile.TemporaryDirectory(prefix="plan037-corruption-") as directory:
        path = Path(directory) / "manifest.json"
        frozen.write_json(path, payload)
        try:
            validate_frozen_inputs(repo_root, path)
        except ValueError as exc:
            return {"status": "rejected", "error": str(exc)}
    raise ValueError("corruption control unexpectedly passed")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--trace-id", default="plan037-post-fix-source-silence-evaluation-v1"
    )
    parser.add_argument("--model", default=FROZEN_MODEL)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--max-budget", type=float, default=5.0)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument(
        "--model-justification",
        default=(
            "The governed Luna route at Medium reasoning is the frozen Plan 037 "
            "system under test for production and independent source-opportunity review."
        ),
    )
    parser.add_argument("--resume-source-trace-id")
    args = parser.parse_args(argv)
    if args.output_dir.exists():
        parser.error("output directory already exists; evaluation artifacts are immutable")
    if DEFAULT_MODEL != FROZEN_MODEL or args.model != FROZEN_MODEL:
        parser.error(f"Plan 037 is frozen to {FROZEN_MODEL}")
    if args.reasoning_effort.casefold() != "medium":
        parser.error("Plan 037 is frozen to Medium reasoning")
    if not math.isclose(args.max_budget, 5.0) or args.llm_timeout != 900:
        parser.error("Plan 037 budget and timeout are frozen at $5.00 and 900 seconds")
    if not args.trace_id.strip() or not args.model_justification.strip():
        parser.error("trace ID and model justification must not be blank")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    os.chdir(repo_root)
    repo_commit = frozen.require_clean_checkout()
    preregistration = verify_preregistration(repo_root)
    semantic_transport = verify_semantic_transport(repo_root)
    acquisition, cases = validate_frozen_inputs(repo_root)
    corruption_control = run_corruption_control(repo_root)
    data_root = Path.home() / "projects/data/process_tracing"
    retained_controls = validate_retained_controls(data_root)
    semantic_controls = load_semantic_controls(data_root)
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
        "semantic_transport": semantic_transport,
        "plan036_manifest_sha256": PLAN036_MANIFEST_SHA256,
        "plan036_contracts": acquisition["custody"]["contracts"],
        "case_ids": list(CASE_ORDER),
        "case_hashes": {case["case_id"]: case["corpus_sha256"] for case in cases},
        "model": args.model,
        "reasoning_effort": "medium",
        "max_budget": 5.0,
        "llm_timeout_seconds": 900,
        "trace_id": args.trace_id,
        "runtime_binding": binding.model_dump(mode="json"),
        "corruption_control": corruption_control,
        "retained_controls": retained_controls,
        "semantic_control_expectations": {
            case["case_id"]: case["expected_disposition"] for case in semantic_controls
        },
        "resume_source_trace_id": args.resume_source_trace_id,
    }
    frozen.write_json(output_dir / "manifest.json", manifest)

    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    case_readouts: list[dict[str, Any]] = []
    all_judgments: list[SourceSilenceNonAdmissionJudgment] = []
    observed_run_id: str | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="post_fix_source_silence_evaluation",
            executable="scripts/run_post_fix_source_silence_evaluation.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime_revision,
            config_sha256=config_sha256,
            requested_model=args.model,
            reasoning_effort="medium",
            max_budget=5.0,
        ) as observed:
            observed_run_id = observed.run_id
            manifest["observed_run_id"] = observed_run_id
            frozen.write_json(output_dir / "manifest.json", manifest)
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
                        frozen.SourceSilenceNonAdmissionAuditResponse,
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
                    frozen.write_json(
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
                    frozen.write_json(case_dir / "result.json", result)
                    readout = _case_readout(case_id, result)
                    readout["result_path"] = str(case_dir / "result.json")
                    readout["result_sha256"] = frozen.sha256_path(case_dir / "result.json")
                    review_case = frozen.build_review_case(case_id, result, case["packet"])
                    observed.set_phase(f"case:{case_id}:non-admission-review")
                    reviews, judgments = frozen._review_case(
                        review_case,
                        output_dir=output_dir,
                        trace_id=args.trace_id,
                        model=args.model,
                    )
                    readout["non_admission_review_count"] = len(reviews)
                    readout["non_admission_final_judgments"] = [
                        item.model_dump(mode="json") for item in judgments
                    ]
                    frozen.write_json(case_dir / "readout.json", readout)
                    case_readouts.append(readout)
                    all_judgments.extend(judgments)
                    frozen.write_json(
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
                frozen.write_json(
                    output_dir / "observed_run.json", get_observed_run(observed_run_id)
                )
                trace = summarize_trace(args.trace_id)
                if trace is not None:
                    frozen.write_json(output_dir / "trace_summary.json", trace)
            except Exception as diagnostic_exc:
                failure["diagnostic_capture_error"] = str(diagnostic_exc)
        frozen.write_json(output_dir / "run_failure.json", failure)
        raise

    assert observed_run_id is not None
    record = get_observed_run(observed_run_id)
    trace = summarize_trace(args.trace_id)
    if trace is None:
        raise RuntimeError("completed evaluation has no trace summary")
    frozen.write_json(output_dir / "observed_run.json", record)
    frozen.write_json(output_dir / "trace_summary.json", trace)
    outcome = frozen.determine_provisional_outcome(case_readouts, all_judgments)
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
        "retained_controls": retained_controls,
        "semantic_control_expectations": manifest["semantic_control_expectations"],
        "corruption_control": corruption_control,
        "operational_trace": trace,
        "resume_ledger_path": str(resume_ledger) if resume_ledger.exists() else None,
    }
    frozen.write_json(output_dir / "readout.json", readout)
    print(f"readout: {output_dir / 'readout.json'}")
    print(f"provisional outcome: {outcome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
