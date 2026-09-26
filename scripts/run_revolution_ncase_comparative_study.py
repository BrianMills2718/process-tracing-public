#!/usr/bin/env python3
"""Prepare or execute the bounded ten-case revolution comparison."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pt.llm import llm_run_config
from pt.revolution_ncase_comparative_study import (
    DEFAULT_MODEL,
    NCaseComparativeAudit,
    NCaseComparativeContractError,
    NCaseComparativeManifest,
    NCaseComparativeProposal,
    NCaseComparativeStudy,
    NCaseComparisonDesign,
    build_design,
    compact_trace_transport,
    load_ncase_inputs,
    materialize_study,
    render_audit_prompt,
    render_proposal_prompt,
    run_audit,
    run_proposal,
    validate_audit,
    validate_proposal,
)
from pt.revolution_source_development import (
    prompt_measurement,
    sha256_json,
    sha256_path,
    write_json,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import SourceArtifactRef


DATA_ROOT = Path(
    os.environ.get(
        "PT_DATA_ROOT", str(Path.home() / "projects/data/process_tracing")
    )
).expanduser()
DEFAULT_STUDY = (
    DATA_ROOT
    / "revolution_study/v1/ncase_studies/plan044_adoption_v8/study.json"
)
DEFAULT_OUTPUT = (
    DATA_ROOT
    / "revolution_study/v1/comparative_studies/plan044_ten_case_v2"
)
EXPECTED_STUDY_SHA256 = (
    "31dedc1a82477db4f03d938ed1862ec042f67e92d4f9f88d9e1415e59b6f5144"
)
REASONING_EFFORT: Literal["medium"] = "medium"
TRACE_ID = "plan044-ten-case-comparative-study-v2"
MAX_BUDGET = 0.50
NON_CLAIMS = [
    "The ten cases are a purposive mechanism-oriented design, not a representative sample.",
    "The comparison does not estimate effects, prevalence, necessity, or sufficiency.",
    "Within-case appraisals are not averaged, normalized, or converted into cross-case probabilities.",
    "May 1968 is a construct-boundary audit, not a substantive negative case.",
    "Automated numerical calibration remains post-MVP.",
]


def _relative(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def _ref(path: Path, root: Path) -> SourceArtifactRef:
    return SourceArtifactRef(path=_relative(path, root), sha256=sha256_path(path))


def _artifact_path(ref: SourceArtifactRef, root: Path) -> Path:
    path = Path(ref.path)
    return path if path.is_absolute() else root / path


def _schema_measurement(model: type[Any]) -> dict[str, Any]:
    payload = json.dumps(
        model.model_json_schema(), sort_keys=True, separators=(",", ":")
    ).encode()
    return {
        "schema": model.__name__,
        "characters": len(payload),
        "estimated_tokens_at_four_chars": (len(payload) + 3) // 4,
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def _prompt_measurement(prompt: str) -> dict[str, Any]:
    return {
        **prompt_measurement(prompt),
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
    }


def _clean_revision() -> str:
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise RuntimeError("N-case comparative checkout must be clean before paid dispatch")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _update_manifest(
    manifest: NCaseComparativeManifest, **updates: Any
) -> NCaseComparativeManifest:
    payload = manifest.model_dump(mode="json")
    payload.update(updates)
    return NCaseComparativeManifest.model_validate(payload)


def _prepare(args: argparse.Namespace) -> int:
    study_path = args.study.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        raise NCaseComparativeContractError(f"manifest already exists: {manifest_path}")
    study, traces = load_ncase_inputs(
        study_path=study_path,
        expected_study_sha256=EXPECTED_STUDY_SHA256,
        data_root=DATA_ROOT,
    )
    design = build_design(
        study=study,
        traces=traces,
        study_file_sha256=EXPECTED_STUDY_SHA256,
    )
    transport = compact_trace_transport(study=study, traces=traces)
    output_dir.mkdir(parents=True, exist_ok=True)
    design_path = output_dir / "comparison_design.json"
    transport_path = output_dir / "compact_trace_transport.json"
    write_json(design_path, design)
    write_json(transport_path, transport)
    prompt = render_proposal_prompt(design=design, transport=transport)
    measurements = {
        "schema_version": "revolution-ncase-comparative-preflight/v1",
        "model": DEFAULT_MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "aggregate_admission_cap_usd": args.max_budget,
        "semantic_call_count": 2,
        "immutable_inputs": {
            "ncase_study_file_sha256": EXPECTED_STUDY_SHA256,
            "ncase_study_semantic_sha256": sha256_json(study),
            "case_trace_semantic_sha256s": design.case_trace_semantic_sha256s,
            "comparison_design_sha256": sha256_json(design),
            "compact_trace_transport_file_sha256": sha256_path(transport_path),
        },
        "response_schemas": {
            "proposal": _schema_measurement(NCaseComparativeProposal),
            "audit": _schema_measurement(NCaseComparativeAudit),
        },
        "calls": {"proposal": _prompt_measurement(prompt)},
        "transport": {
            "characters": len(json.dumps(transport, ensure_ascii=False)),
            "unique_evidence_anchors": len(transport["evidence_catalog"]),
        },
    }
    write_json(output_dir / "prompt_measurements.json", measurements)
    manifest = NCaseComparativeManifest(
        schema_version="revolution-ncase-comparative-manifest/v1",
        lifecycle="prepared",
        ncase_study=_ref(study_path, output_dir),
        design=_ref(design_path, output_dir),
        compact_trace_transport=_ref(transport_path, output_dir),
        model=DEFAULT_MODEL,
        reasoning_effort=REASONING_EFFORT,
        semantic_call_count_expected=2,
        semantic_call_count_completed=0,
        trace_id=args.trace_id,
        prepared_at=datetime.now(UTC),
        non_claims=NON_CLAIMS,
    )
    write_json(manifest_path, manifest)
    print(json.dumps(measurements, indent=2))
    return 0


def _load_prepared(args: argparse.Namespace):
    output_dir = args.output_dir.expanduser().resolve()
    study_path = args.study.expanduser().resolve()
    manifest = NCaseComparativeManifest.model_validate_json(
        (output_dir / "manifest.json").read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {"prepared", "proposing", "auditing", "blocked"}:
        raise NCaseComparativeContractError(f"manifest is not resumable: {manifest.lifecycle}")
    study, traces = load_ncase_inputs(
        study_path=study_path,
        expected_study_sha256=EXPECTED_STUDY_SHA256,
        data_root=DATA_ROOT,
    )
    design_path = _artifact_path(manifest.design, output_dir)
    transport_path = _artifact_path(manifest.compact_trace_transport, output_dir)
    if sha256_path(design_path) != manifest.design.sha256:
        raise NCaseComparativeContractError("prepared design drift")
    if sha256_path(transport_path) != manifest.compact_trace_transport.sha256:
        raise NCaseComparativeContractError("prepared transport drift")
    design = NCaseComparisonDesign.model_validate_json(
        design_path.read_text(encoding="utf-8")
    )
    expected_design = build_design(
        study=study,
        traces=traces,
        study_file_sha256=EXPECTED_STUDY_SHA256,
    )
    if design != expected_design:
        raise NCaseComparativeContractError("prepared design semantic drift")
    transport = json.loads(transport_path.read_text(encoding="utf-8"))
    if transport != compact_trace_transport(study=study, traces=traces):
        raise NCaseComparativeContractError("prepared transport semantic drift")
    measurements = json.loads(
        (output_dir / "prompt_measurements.json").read_text(encoding="utf-8")
    )
    return output_dir, manifest, traces, design, transport, measurements


def _run(args: argparse.Namespace) -> int:
    if not args.authorize_paid_dispatch:
        raise ValueError("paid N-case comparison requires --authorize-paid-dispatch")
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    output_dir, manifest, traces, design, transport, measurements = _load_prepared(args)
    if measurements["response_schemas"] != {
        "proposal": _schema_measurement(NCaseComparativeProposal),
        "audit": _schema_measurement(NCaseComparativeAudit),
    }:
        raise NCaseComparativeContractError("prepared response schema drift")

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    observed_run_id: str | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_ncase_comparative_study",
            executable="scripts/run_revolution_ncase_comparative_study.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime.actual_revision,
            config_sha256=f"sha256:{runtime.manifest_sha256}",
            requested_model=DEFAULT_MODEL,
            reasoning_effort=REASONING_EFFORT,
            max_budget=args.max_budget,
        ) as observed:
            observed_run_id = observed.run_id
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=args.trace_id,
                reasoning_effort=REASONING_EFFORT,
                model_justification=(
                    "Luna Medium produces one typed five-block synthesis and one "
                    "separate overclaim, dependence, and construct-boundary audit."
                ),
                llm_timeout=args.llm_timeout,
            ):
                observed.set_phase("ncase_comparative_proposal")
                prompt = render_proposal_prompt(design=design, transport=transport)
                if _prompt_measurement(prompt) != measurements["calls"]["proposal"]:
                    raise NCaseComparativeContractError("proposal prompt drift")
                proposal_path = output_dir / "proposal.json"
                if proposal_path.exists():
                    proposal = validate_proposal(
                        NCaseComparativeProposal.model_validate_json(
                            proposal_path.read_text(encoding="utf-8")
                        ),
                        design=design,
                        traces=traces,
                    )
                else:
                    proposal, _ = run_proposal(
                        design=design,
                        traces=traces,
                        transport=transport,
                        trace_id=observed.child_trace_id("comparison-proposal"),
                    )
                    write_json(proposal_path, proposal)
                manifest = _update_manifest(
                    manifest,
                    lifecycle="auditing",
                    proposal=_ref(proposal_path, output_dir),
                    semantic_call_count_completed=1,
                    observed_run_id=observed_run_id,
                    source_revision=manifest.revision or revision,
                    revision=revision,
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)

                observed.set_phase("ncase_comparative_audit")
                audit_prompt = render_audit_prompt(
                    design=design, proposal=proposal, transport=transport
                )
                measurements["calls"]["audit"] = _prompt_measurement(audit_prompt)
                write_json(output_dir / "prompt_measurements.json", measurements)
                audit_path = output_dir / "terminal_audit.json"
                if audit_path.exists():
                    audit = validate_audit(
                        NCaseComparativeAudit.model_validate_json(
                            audit_path.read_text(encoding="utf-8")
                        ),
                        proposal=proposal,
                    )
                else:
                    audit, _ = run_audit(
                        design=design,
                        proposal=proposal,
                        transport=transport,
                        trace_id=observed.child_trace_id("separate-audit"),
                    )
                    write_json(audit_path, audit)
                study = materialize_study(
                    design=design, proposal=proposal, audit=audit
                )
                study_path = output_dir / "comparative_study.json"
                write_json(study_path, study)
                manifest = _update_manifest(
                    manifest,
                    lifecycle=study.lifecycle,
                    terminal_audit=_ref(audit_path, output_dir),
                    comparative_study=_ref(study_path, output_dir),
                    semantic_call_count_completed=2,
                    completed_at=datetime.now(UTC),
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)
    except (Exception, KeyboardInterrupt) as exc:
        manifest = _update_manifest(
            manifest,
            lifecycle="blocked",
            observed_run_id=observed_run_id,
            source_revision=manifest.source_revision or revision,
            revision=revision,
            failure=f"{type(exc).__name__}: {exc}",
        )
        write_json(output_dir / "manifest.json", manifest)
        raise

    assert observed_run_id is not None
    trace_summary = summarize_trace(args.trace_id)
    if trace_summary is not None:
        write_json(output_dir / "trace_summary.json", trace_summary)
    observed_run = get_observed_run(observed_run_id)
    write_json(output_dir / "observed_run.json", observed_run)
    final_study = NCaseComparativeStudy.model_validate_json(
        (output_dir / "comparative_study.json").read_text(encoding="utf-8")
    )
    readout = {
        "lifecycle": final_study.lifecycle,
        "study_semantic_sha256": sha256_json(final_study),
        "study_file_sha256": sha256_path(output_dir / "comparative_study.json"),
        "manifest_file_sha256": sha256_path(output_dir / "manifest.json"),
        "block_count": len(final_study.blocks),
        "claim_count": len(final_study.claims),
        "evidence_target_count": len(final_study.evidence_targets),
        "audit_disposition": NCaseComparativeAudit.model_validate_json(
            (output_dir / "terminal_audit.json").read_text(encoding="utf-8")
        ).disposition,
        "observed_run_id": observed_run_id,
        "trace_id": args.trace_id,
    }
    write_json(output_dir / "readout.json", readout)
    print(json.dumps(readout, indent=2))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "run"])
    parser.add_argument("--study", type=Path, default=DEFAULT_STUDY)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--trace-id", default=TRACE_ID)
    parser.add_argument("--max-budget", type=float, default=MAX_BUDGET)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    return parser


def main() -> int:
    args = _parser().parse_args()
    return _prepare(args) if args.command == "prepare" else _run(args)


if __name__ == "__main__":
    raise SystemExit(main())
