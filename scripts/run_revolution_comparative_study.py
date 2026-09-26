#!/usr/bin/env python3
"""Prepare or execute the bounded Plan 042 ComparativeStudy vertical."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pt.data_root import revolution_study_root
from pt.llm import llm_run_config
from pt.revolution_comparative_study import (
    DEFAULT_MODEL,
    ComparativeStudyContractError,
    build_comparison_design,
    compact_trace_transport,
    load_accepted_case_traces,
    materialize_comparative_study,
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
from pt.schemas_study import (
    CaseTrace,
    CaseTraceDesignProposal,
    ComparativeStudy,
    ComparativeStudyAudit,
    ComparativeStudyDesign,
    ComparativeStudyProposal,
    RevolutionComparativeStudyManifest,
    SourceArtifactRef,
)

DATA_ROOT = revolution_study_root()
DEFAULT_CASE_TRACE_ROOT = DATA_ROOT / "case_traces/plan041_slice_c_v1"
DEFAULT_OUTPUT = DATA_ROOT / "comparative_studies/plan042_v1"
EXPECTED_CASE_TRACE_MANIFEST_SHA256 = (
    "9751e12c471b252141fd49150b6d3f5641e10d75c5d6941f31c0a1879310d174"
)
EXPECTED_SOURCE_PACKET_MANIFEST_SHA256 = (
    "739876771bca32004348942ed384cfe1af3b87fdde7add50a986450748069d77"
)
EXPECTED_TRACE_SHA256S = {
    "case_10ab0a304e6c740a3a19": (
        "fdc35f5b28c854b7ad72bb4c54fe78f2ce379460b51490a27892be30564127db"
    ),
    "case_0dd48cb9920ee1627483": (
        "09df4e3c9fb30deb8d5b815125e4259de34f41845f99b544c07d1f258a161239"
    ),
}
REASONING_EFFORT: Literal["medium"] = "medium"
TRACE_ID = "plan042-revolution-comparative-study-v1"
MAX_BUDGET = 0.50
NON_CLAIMS = [
    "This ComparativeStudy is conditional on two source-limited case corpora.",
    "It does not establish historical truth, a population effect, necessity, sufficiency, or representative generality.",
    "Within-case appraisals are not averaged, normalized, or converted into cross-case probabilities.",
    "The evidence target is an agenda item, not a claim that the requested record exists or will resolve the inference.",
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
        raise RuntimeError("ComparativeStudy checkout must be clean before paid dispatch")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _runtime_config_sha256(digest: str) -> str:
    if len(digest) != 64:
        raise ValueError("runtime manifest digest must be SHA-256")
    int(digest, 16)
    return f"sha256:{digest}"


def _update_manifest(
    manifest: RevolutionComparativeStudyManifest, **updates: Any
) -> RevolutionComparativeStudyManifest:
    payload = manifest.model_dump(mode="json")
    payload.update(updates)
    return RevolutionComparativeStudyManifest.model_validate(payload)


def _prepare(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.expanduser().resolve()
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        raise ComparativeStudyContractError(f"manifest already exists: {manifest_path}")
    case_trace_root = args.case_trace_root.expanduser().resolve()
    manifest, accepted_design, traces = load_accepted_case_traces(
        case_trace_root,
        expected_manifest_sha256=EXPECTED_CASE_TRACE_MANIFEST_SHA256,
        expected_trace_sha256s=EXPECTED_TRACE_SHA256S,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    design = build_comparison_design(
        manifest=manifest,
        accepted_design=accepted_design,
        traces=traces,
        manifest_sha256=EXPECTED_CASE_TRACE_MANIFEST_SHA256,
        source_packet_manifest_sha256=EXPECTED_SOURCE_PACKET_MANIFEST_SHA256,
    )
    transport = compact_trace_transport(design=accepted_design, traces=traces)
    design_path = output_dir / "comparison_design.json"
    transport_path = output_dir / "compact_trace_transport.json"
    write_json(design_path, design)
    write_json(transport_path, transport)
    proposal_prompt = render_proposal_prompt(design=design, transport=transport)
    measurements = {
        "schema_version": "revolution-comparative-study-preflight/v1",
        "model": DEFAULT_MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "aggregate_admission_cap_usd": args.max_budget,
        "semantic_call_count": 2,
        "immutable_inputs": {
            "case_trace_manifest_sha256": EXPECTED_CASE_TRACE_MANIFEST_SHA256,
            "source_packet_manifest_sha256": EXPECTED_SOURCE_PACKET_MANIFEST_SHA256,
            "case_trace_semantic_sha256s": EXPECTED_TRACE_SHA256S,
            "comparison_design_sha256": sha256_json(design),
            "compact_trace_transport_file_sha256": sha256_path(transport_path),
        },
        "response_schemas": {
            "proposal": _schema_measurement(ComparativeStudyProposal),
            "audit": _schema_measurement(ComparativeStudyAudit),
        },
        "calls": {"proposal": _prompt_measurement(proposal_prompt)},
        "transport": {
            "characters": len(json.dumps(transport, ensure_ascii=False)),
            "unique_evidence_anchors": len(transport["evidence_catalog"]),
        },
    }
    write_json(output_dir / "prompt_measurements.json", measurements)
    prepared = RevolutionComparativeStudyManifest(
        schema_version="revolution-comparative-study-manifest/v1",
        lifecycle="prepared",
        case_trace_manifest=_ref(case_trace_root / "manifest.json", output_dir),
        design=_ref(design_path, output_dir),
        model=DEFAULT_MODEL,
        reasoning_effort=REASONING_EFFORT,
        semantic_call_count_expected=2,
        semantic_call_count_completed=0,
        trace_id=args.trace_id,
        prepared_at=datetime.now(UTC),
        non_claims=NON_CLAIMS,
    )
    write_json(manifest_path, prepared)
    print(json.dumps(measurements, indent=2))
    return 0


def _load_prepared(output_dir: Path, case_trace_root: Path):
    manifest = RevolutionComparativeStudyManifest.model_validate_json(
        (output_dir / "manifest.json").read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {"prepared", "proposing", "auditing", "blocked"}:
        raise ComparativeStudyContractError(f"manifest is not resumable: {manifest.lifecycle}")
    case_manifest, accepted_design, traces = load_accepted_case_traces(
        case_trace_root,
        expected_manifest_sha256=EXPECTED_CASE_TRACE_MANIFEST_SHA256,
        expected_trace_sha256s=EXPECTED_TRACE_SHA256S,
    )
    design_path = _artifact_path(manifest.design, output_dir)
    if sha256_path(design_path) != manifest.design.sha256:
        raise ComparativeStudyContractError("prepared comparison design drift")
    design = ComparativeStudyDesign.model_validate_json(design_path.read_text(encoding="utf-8"))
    expected_design = build_comparison_design(
        manifest=case_manifest,
        accepted_design=accepted_design,
        traces=traces,
        manifest_sha256=EXPECTED_CASE_TRACE_MANIFEST_SHA256,
        source_packet_manifest_sha256=EXPECTED_SOURCE_PACKET_MANIFEST_SHA256,
    )
    if design != expected_design:
        raise ComparativeStudyContractError("prepared comparison design semantic drift")
    transport_path = output_dir / "compact_trace_transport.json"
    transport = json.loads(transport_path.read_text(encoding="utf-8"))
    if transport != compact_trace_transport(design=accepted_design, traces=traces):
        raise ComparativeStudyContractError("compact trace transport drift")
    measurements = json.loads((output_dir / "prompt_measurements.json").read_text())
    return manifest, accepted_design, traces, design, transport, measurements


def _checkpoint(
    *, path: Path, checkpoint_path: Path, value: Any, lineage: dict[str, Any]
) -> SourceArtifactRef:
    write_json(path, value)
    write_json(checkpoint_path, {**lineage, "artifact_sha256": sha256_path(path)})
    return SourceArtifactRef(path=str(path), sha256=sha256_path(path))


def _load_checkpoint(
    *, path: Path, checkpoint_path: Path, lineage: dict[str, Any], model: type[Any]
) -> Any | None:
    if not path.exists() and not checkpoint_path.exists():
        return None
    if not path.exists() or not checkpoint_path.exists():
        raise ComparativeStudyContractError(f"partial checkpoint: {path.name}")
    actual = json.loads(checkpoint_path.read_text())
    if actual != {**lineage, "artifact_sha256": sha256_path(path)}:
        raise ComparativeStudyContractError(f"checkpoint lineage mismatch: {path.name}")
    return model.model_validate_json(path.read_text(encoding="utf-8"))


def _run(args: argparse.Namespace) -> int:
    if not args.authorize_paid_dispatch:
        raise ValueError("paid comparative run requires --authorize-paid-dispatch")
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    output_dir = args.output_dir.expanduser().resolve()
    case_trace_root = args.case_trace_root.expanduser().resolve()
    manifest, accepted_design, traces, design, transport, measurements = _load_prepared(
        output_dir, case_trace_root
    )
    if measurements["response_schemas"] != {
        "proposal": _schema_measurement(ComparativeStudyProposal),
        "audit": _schema_measurement(ComparativeStudyAudit),
    }:
        raise ComparativeStudyContractError("prepared response schema drift")

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    observed_run_id: str | None = None
    proposal: ComparativeStudyProposal | None = None
    audit: ComparativeStudyAudit | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_comparative_study",
            executable="scripts/run_revolution_comparative_study.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime.actual_revision,
            config_sha256=_runtime_config_sha256(runtime.manifest_sha256),
            requested_model=DEFAULT_MODEL,
            reasoning_effort=REASONING_EFFORT,
            max_budget=args.max_budget,
        ) as observed:
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=args.trace_id,
                reasoning_effort=REASONING_EFFORT,
                model_justification=(
                    "Luna Medium produces one integrated typed comparison and one "
                    "independent false-equivalence and overclaim audit under Plan 042."
                ),
                llm_timeout=args.llm_timeout,
                resume_source_trace_id=args.resume_source_trace_id,
                resume_target_trace_id=args.trace_id if args.resume_source_trace_id else None,
                resume_ledger_path=(
                    str(output_dir / "resume_ledger.jsonl")
                    if args.resume_source_trace_id
                    else None
                ),
            ):
                observed_run_id = observed.run_id
                observed.set_phase("comparative_proposal")
                prompt = render_proposal_prompt(design=design, transport=transport)
                measurement = _prompt_measurement(prompt)
                if measurement != measurements["calls"]["proposal"]:
                    raise ComparativeStudyContractError("proposal prompt drift")
                proposal_path = output_dir / "proposal.json"
                proposal_checkpoint = output_dir / "proposal_checkpoint.json"
                proposal_lineage = {
                    "design_sha256": sha256_json(design),
                    "transport_sha256": sha256_path(output_dir / "compact_trace_transport.json"),
                    "prompt_sha256": measurement["prompt_sha256"],
                    "model": DEFAULT_MODEL,
                }
                proposal = _load_checkpoint(
                    path=proposal_path,
                    checkpoint_path=proposal_checkpoint,
                    lineage=proposal_lineage,
                    model=ComparativeStudyProposal,
                )
                if proposal is None:
                    proposal, _ = run_proposal(
                        design=design,
                        accepted_design=accepted_design,
                        traces=traces,
                        transport=transport,
                        trace_id=observed.child_trace_id("comparison-proposal"),
                    )
                    proposal_ref = _checkpoint(
                        path=proposal_path,
                        checkpoint_path=proposal_checkpoint,
                        value=proposal,
                        lineage=proposal_lineage,
                    )
                else:
                    proposal = validate_proposal(
                        proposal,
                        design=design,
                        accepted_design=accepted_design,
                        traces=traces,
                    )
                    proposal_ref = _ref(proposal_path, output_dir)
                manifest = _update_manifest(
                    manifest,
                    lifecycle="auditing",
                    proposal=proposal_ref.model_copy(update={"path": _relative(proposal_path, output_dir)}),
                    semantic_call_count_completed=1,
                    execution_trace_id=args.trace_id,
                    resume_source_trace_id=args.resume_source_trace_id,
                    observed_run_id=observed_run_id,
                    source_revision=manifest.revision or revision,
                    revision=revision,
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)

                observed.set_phase("independent_comparative_audit")
                audit_prompt = render_audit_prompt(
                    design=design, proposal=proposal, transport=transport
                )
                audit_measurement = _prompt_measurement(audit_prompt)
                measurements["calls"]["audit"] = audit_measurement
                write_json(output_dir / "prompt_measurements.json", measurements)
                audit_path = output_dir / "terminal_audit.json"
                audit_checkpoint = output_dir / "terminal_audit_checkpoint.json"
                audit_lineage = {
                    "proposal_sha256": sha256_json(proposal),
                    "prompt_sha256": audit_measurement["prompt_sha256"],
                    "model": DEFAULT_MODEL,
                }
                audit = _load_checkpoint(
                    path=audit_path,
                    checkpoint_path=audit_checkpoint,
                    lineage=audit_lineage,
                    model=ComparativeStudyAudit,
                )
                if audit is None:
                    audit, _ = run_audit(
                        design=design,
                        proposal=proposal,
                        transport=transport,
                        trace_id=observed.child_trace_id("independent-audit"),
                    )
                    audit_ref = _checkpoint(
                        path=audit_path,
                        checkpoint_path=audit_checkpoint,
                        value=audit,
                        lineage=audit_lineage,
                    )
                else:
                    audit = validate_audit(audit, proposal=proposal)
                    audit_ref = _ref(audit_path, output_dir)
                manifest = _update_manifest(
                    manifest,
                    terminal_audit=audit_ref.model_copy(update={"path": _relative(audit_path, output_dir)}),
                    semantic_call_count_completed=2,
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)
                if audit.disposition == "blocked":
                    raise ComparativeStudyContractError("independent audit blocked comparison")
    except (Exception, KeyboardInterrupt) as exc:
        manifest = _update_manifest(
            manifest,
            lifecycle="blocked",
            execution_trace_id=args.trace_id,
            resume_source_trace_id=args.resume_source_trace_id,
            observed_run_id=observed_run_id,
            source_revision=manifest.source_revision or revision,
            revision=revision,
            failure=f"{type(exc).__name__}: {exc}",
        )
        write_json(output_dir / "manifest.json", manifest)
        summary = summarize_trace(args.trace_id)
        if summary is not None:
            write_json(output_dir / "trace_summary.json", summary)
        if observed_run_id:
            write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
        raise

    assert proposal is not None and audit is not None and observed_run_id is not None
    study = materialize_comparative_study(
        design=design, proposal=proposal, audit=audit, traces=traces
    )
    study_path = output_dir / "comparative_study.json"
    write_json(study_path, study)
    completed_at = datetime.now(UTC)
    resume_ledger = (
        _ref(output_dir / "resume_ledger.jsonl", output_dir)
        if (output_dir / "resume_ledger.jsonl").exists()
        else None
    )
    manifest = _update_manifest(
        manifest,
        lifecycle=study.lifecycle,
        comparative_study=_ref(study_path, output_dir),
        resume_ledger=resume_ledger,
        observed_run_id=observed_run_id,
        execution_trace_id=args.trace_id,
        source_revision=manifest.source_revision or revision,
        revision=revision,
        completed_at=completed_at,
        failure=None,
    )
    write_json(output_dir / "manifest.json", manifest)
    summary = summarize_trace(args.trace_id)
    if summary is not None:
        write_json(output_dir / "trace_summary.json", summary)
    write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    print(
        json.dumps(
            {
                "lifecycle": study.lifecycle,
                "study_sha256": sha256_json(study),
                "manifest_sha256": sha256_path(output_dir / "manifest.json"),
                "observed_run_id": observed_run_id,
                "trace_id": args.trace_id,
            },
            indent=2,
        )
    )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "run"])
    parser.add_argument("--case-trace-root", type=Path, default=DEFAULT_CASE_TRACE_ROOT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--trace-id", default=TRACE_ID)
    parser.add_argument("--max-budget", type=float, default=MAX_BUDGET)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument("--resume-source-trace-id")
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    return parser


def main() -> int:
    args = _parser().parse_args()
    return _prepare(args) if args.command == "prepare" else _run(args)


if __name__ == "__main__":
    raise SystemExit(main())
