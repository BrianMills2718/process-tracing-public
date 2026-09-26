#!/usr/bin/env python3
"""Prepare or execute one immutable two-case CaseTrace cohort."""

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
from pt.revolution_case_trace import (
    CaseTraceContractError,
    pre_evidence_design_brief,
    render_case_trace_prompt,
    render_design_audit_prompt,
    render_design_prompt,
    render_terminal_audit_prompt,
    run_case_trace_proposal,
    run_design_audit,
    run_design_proposal,
    run_terminal_audit,
    materialize_case_traces,
    validate_case_trace_proposal,
    validate_design_audit,
    validate_terminal_audit,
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
    CaseTraceDesignAudit,
    CaseTraceDesignProposal,
    CaseTraceManifestItem,
    CaseTraceProposal,
    CaseTraceTerminalAudit,
    ComparativeSourceDesign,
    CompleteCaseSourcePacket,
    RevolutionCaseTraceManifest,
    RevolutionSourcePacketManifest,
    SourceArtifactRef,
)

DATA_ROOT = revolution_study_root()
DEFAULT_SLICE_B_ROOT = DATA_ROOT / "source_development/plan041_slice_b_v1"
DEFAULT_OUTPUT = DATA_ROOT / "case_traces/plan041_slice_c_v1"
MODEL = "openrouter/openai/gpt-5.6-luna"
REASONING_EFFORT: Literal["medium"] = "medium"
TRACE_ID = "plan041-revolution-case-traces-v1"
MAX_BUDGET = 0.50
NON_CLAIMS = [
    "These CaseTrace artifacts are corpus-conditional and do not establish historical truth.",
    "Qualitative appraisals of compatible components are not probability shares or a normalized ranking.",
    "The paired terminal audit exposes source asymmetry but makes no cross-case causal conclusion.",
    "A source-limited trace is not evidence that an unobserved event was absent from the world.",
]


def _relative(path: Path, root: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(root.resolve()))
    except ValueError:
        return str(resolved)


def _ref(path: Path, root: Path) -> SourceArtifactRef:
    return SourceArtifactRef(path=_relative(path, root), sha256=sha256_path(path))


def _artifact_path(ref: SourceArtifactRef, root: Path) -> Path:
    path = Path(ref.path)
    return path if path.is_absolute() else root / path


def _load_object(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CaseTraceContractError(f"cannot load artifact {path}") from exc
    if not isinstance(payload, dict):
        raise CaseTraceContractError(f"artifact must be an object: {path}")
    return payload


def _clean_revision() -> str:
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise RuntimeError("CaseTrace checkout must be clean before paid dispatch")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _observed_config_sha256(manifest_sha256: str) -> str:
    if len(manifest_sha256) != 64:
        raise ValueError("runtime manifest digest must be SHA-256")
    int(manifest_sha256, 16)
    return f"sha256:{manifest_sha256}"


def _manifest_update(
    manifest: RevolutionCaseTraceManifest, **updates: Any
) -> RevolutionCaseTraceManifest:
    payload = manifest.model_dump(mode="json")
    payload.update(updates)
    return RevolutionCaseTraceManifest.model_validate(payload)


def _measure_prompt(prompt: str) -> dict[str, Any]:
    return {
        **prompt_measurement(prompt),
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
    }


def _schema_measurement(model: type[Any]) -> dict[str, Any]:
    payload = json.dumps(
        model.model_json_schema(), sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return {
        "schema": model.__name__,
        "characters": len(payload),
        "estimated_tokens_at_four_chars": (len(payload) + 3) // 4,
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def _load_upstream(
    slice_b_root: Path,
    *,
    expected_manifest_sha256: str | None = None,
) -> tuple[
    RevolutionSourcePacketManifest,
    ComparativeSourceDesign,
    list[CompleteCaseSourcePacket],
    str,
]:
    manifest_path = slice_b_root / "manifest.json"
    manifest_sha256 = sha256_path(manifest_path)
    if (
        expected_manifest_sha256 is not None
        and manifest_sha256 != expected_manifest_sha256
    ):
        raise CaseTraceContractError("accepted source-packet manifest digest drift")
    manifest = RevolutionSourcePacketManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {"accepted", "source_limited"}:
        raise CaseTraceContractError("source-packet manifest is not terminal and accepted")
    design_path = _artifact_path(manifest.comparative_design, slice_b_root)
    if sha256_path(design_path) != manifest.comparative_design.sha256:
        raise CaseTraceContractError("accepted comparative source design drift")
    design = ComparativeSourceDesign.model_validate_json(
        design_path.read_text(encoding="utf-8")
    )
    packets: list[CompleteCaseSourcePacket] = []
    for packet_ref in manifest.complete_case_packets:
        path = _artifact_path(packet_ref, slice_b_root)
        if sha256_path(path) != packet_ref.sha256:
            raise CaseTraceContractError(f"accepted source packet drift: {packet_ref.path}")
        packet = CompleteCaseSourcePacket.model_validate_json(
            path.read_text(encoding="utf-8")
        )
        if sha256_json(packet) == "0" * 64:
            raise CaseTraceContractError("invalid source packet semantic digest")
        packets.append(packet)
    if len(packets) != 2 or {item.case_id for item in packets} != {
        item.case_id for item in design.selected_cases
    }:
        raise CaseTraceContractError("source packets do not cover the selected cases")
    return manifest, design, packets, manifest_sha256


def _prepare(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.expanduser().resolve()
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        raise CaseTraceContractError(
            f"prepared Slice C manifest already exists: {manifest_path}"
        )
    slice_b_root = args.slice_b_root.expanduser().resolve()
    upstream, source_design, packets, upstream_manifest_sha256 = _load_upstream(
        slice_b_root
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=[item.sha256 for item in upstream.complete_case_packets],
        slice_b_manifest_sha256=upstream_manifest_sha256,
    )
    brief_path = output_dir / "pre_evidence_design_brief.json"
    write_json(brief_path, brief)
    design_prompt = render_design_prompt(brief)
    measurements = {
        "schema_version": "revolution-case-trace-preflight/v1",
        "model": MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "aggregate_admission_cap_usd": args.max_budget,
        "semantic_call_count": 5,
        "adaptive_prompt_policy": (
            "All immutable inputs and response schemas are measured before dispatch. "
            "Each exact adaptive prompt is rendered, measured, and persisted immediately "
            "before its own call because it depends on accepted upstream model output."
        ),
        "immutable_inputs": {
            "slice_b_manifest_sha256": upstream_manifest_sha256,
            "source_design_sha256": upstream.comparative_design.sha256,
            "source_packet_file_sha256s": [
                item.sha256 for item in upstream.complete_case_packets
            ],
            "source_packet_semantic_sha256s": [sha256_json(item) for item in packets],
            "pre_evidence_design_brief_sha256": sha256_path(brief_path),
        },
        "response_schemas": {
            "design_proposal": _schema_measurement(CaseTraceDesignProposal),
            "design_audit": _schema_measurement(CaseTraceDesignAudit),
            "case_trace": _schema_measurement(CaseTraceProposal),
            "terminal_audit": _schema_measurement(CaseTraceTerminalAudit),
        },
        "calls": {"design_proposal": _measure_prompt(design_prompt)},
        "case_packet_transport": {
            packet.case_id: {
                "source_packet_semantic_sha256": sha256_json(packet),
                "complete_packet_characters": len(
                    json.dumps(packet.model_dump(mode="json"), ensure_ascii=False)
                ),
            }
            for packet in packets
        },
    }
    measurements_path = output_dir / "prompt_measurements.json"
    write_json(measurements_path, measurements)
    source_design_path = _artifact_path(upstream.comparative_design, slice_b_root)
    packet_ref_by_case = {
        packet.case_id: packet_ref
        for packet, packet_ref in zip(packets, upstream.complete_case_packets, strict=True)
    }
    manifest = RevolutionCaseTraceManifest(
        schema_version="revolution-case-trace-manifest/v1",
        lifecycle="prepared",
        selected_set=_ref(_artifact_path(upstream.selected_set, slice_b_root), output_dir),
        slice_b_manifest=_ref(slice_b_root / "manifest.json", output_dir),
        source_design=_ref(source_design_path, output_dir),
        cases=[
            CaseTraceManifestItem(
                case_id=packet.case_id,
                source_packet=_ref(
                    _artifact_path(packet_ref_by_case[packet.case_id], slice_b_root),
                    output_dir,
                ),
                lifecycle="prepared",
            )
            for packet in packets
        ],
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
        semantic_call_count_expected=5,
        semantic_call_count_completed=0,
        trace_id=args.trace_id,
        prepared_at=datetime.now(UTC),
        non_claims=NON_CLAIMS,
    )
    write_json(manifest_path, manifest)
    readout = {
        "lifecycle": manifest.lifecycle,
        "manifest": str(manifest_path),
        "slice_b_manifest_sha256": manifest.slice_b_manifest.sha256,
        "case_ids": [item.case_id for item in manifest.cases],
        "preflight": measurements,
    }
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def _load_prepared(
    *, output_dir: Path, slice_b_root: Path
) -> tuple[
    RevolutionCaseTraceManifest,
    dict[str, Any],
    ComparativeSourceDesign,
    list[CompleteCaseSourcePacket],
    dict[str, Any],
]:
    manifest_path = output_dir / "manifest.json"
    manifest = RevolutionCaseTraceManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {
        "prepared",
        "designing",
        "tracing",
        "auditing",
        "blocked",
    }:
        raise CaseTraceContractError(f"Slice C is already terminal: {manifest.lifecycle}")
    upstream, source_design, packets, upstream_manifest_sha256 = _load_upstream(
        slice_b_root,
        expected_manifest_sha256=manifest.slice_b_manifest.sha256,
    )
    if sha256_path(_artifact_path(manifest.slice_b_manifest, output_dir)) != manifest.slice_b_manifest.sha256:
        raise CaseTraceContractError("prepared Slice C upstream manifest drift")
    if sha256_path(_artifact_path(manifest.source_design, output_dir)) != manifest.source_design.sha256:
        raise CaseTraceContractError("prepared Slice C source-design drift")
    packet_by_case = {item.case_id: item for item in packets}
    for item in manifest.cases:
        path = _artifact_path(item.source_packet, output_dir)
        if sha256_path(path) != item.source_packet.sha256:
            raise CaseTraceContractError(f"prepared source packet drift: {item.case_id}")
        loaded = CompleteCaseSourcePacket.model_validate_json(path.read_text("utf-8"))
        if loaded != packet_by_case.get(item.case_id):
            raise CaseTraceContractError(f"prepared source packet substitution: {item.case_id}")
    brief = _load_object(output_dir / "pre_evidence_design_brief.json")
    expected_brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=[item.sha256 for item in upstream.complete_case_packets],
        slice_b_manifest_sha256=upstream_manifest_sha256,
    )
    if brief != expected_brief:
        raise CaseTraceContractError("pre-evidence design brief drift")
    measurements = _load_object(output_dir / "prompt_measurements.json")
    return manifest, brief, source_design, packets, measurements


def _record_prompt(
    *,
    output_dir: Path,
    measurements: dict[str, Any],
    call_id: str,
    prompt: str,
    allow_uncheckpointed_repair: bool = False,
) -> dict[str, Any]:
    measurement = _measure_prompt(prompt)
    calls = measurements.setdefault("calls", {})
    prior = calls.get(call_id)
    if prior is not None and prior != measurement:
        if not allow_uncheckpointed_repair:
            raise CaseTraceContractError(f"adaptive prompt drift for {call_id}")
        superseded = measurements.setdefault("superseded_failed_call_measurements", {})
        if call_id in superseded and superseded[call_id] != prior:
            raise CaseTraceContractError(f"multiple prompt repairs attempted for {call_id}")
        superseded[call_id] = prior
    calls[call_id] = measurement
    measurements["measured_call_count"] = len(calls)
    measurements["measured_prompt_characters"] = sum(
        item["characters"] for item in calls.values()
    )
    measurements["measured_estimated_tokens_at_four_chars"] = sum(
        item["estimated_tokens_at_four_chars"] for item in calls.values()
    )
    write_json(output_dir / "prompt_measurements.json", measurements)
    return measurement


def _load_checkpoint(
    *,
    artifact_path: Path,
    checkpoint_path: Path,
    expected: dict[str, Any],
    model: type[Any],
) -> Any | None:
    if not artifact_path.exists() and not checkpoint_path.exists():
        return None
    if not artifact_path.exists() or not checkpoint_path.exists():
        raise CaseTraceContractError(f"partial checkpoint: {artifact_path.name}")
    checkpoint = _load_object(checkpoint_path)
    actual = {**expected, "artifact_sha256": sha256_path(artifact_path)}
    if checkpoint != actual:
        raise CaseTraceContractError(f"checkpoint lineage mismatch: {artifact_path.name}")
    return model.model_validate_json(artifact_path.read_text(encoding="utf-8"))


def _write_checkpoint(
    *, artifact_path: Path, checkpoint_path: Path, value: Any, lineage: dict[str, Any]
) -> SourceArtifactRef:
    write_json(artifact_path, value)
    write_json(
        checkpoint_path,
        {**lineage, "artifact_sha256": sha256_path(artifact_path)},
    )
    return SourceArtifactRef(path=str(artifact_path), sha256=sha256_path(artifact_path))


def _execution_trace_lineage(
    *,
    output_dir: Path,
    manifest: RevolutionCaseTraceManifest,
    source_trace_id: str | None,
    target_trace_id: str,
) -> list[str]:
    path = output_dir / "trace_lineage.json"
    if path.exists():
        payload = _load_object(path)
        prior = payload.get("trace_ids")
        if not isinstance(prior, list) or not all(
            isinstance(item, str) and item for item in prior
        ):
            raise CaseTraceContractError("invalid CaseTrace execution lineage")
    elif source_trace_id is None:
        prior = []
    elif (
        manifest.execution_trace_id
        and manifest.execution_trace_id != manifest.trace_id
        and manifest.corrected_source_trace_id
    ):
        prior = [manifest.corrected_source_trace_id, manifest.execution_trace_id]
    else:
        prior = [source_trace_id]
    if source_trace_id is not None and (not prior or prior[-1] != source_trace_id):
        raise CaseTraceContractError(
            "recovery source trace is not the latest retained execution"
        )
    lineage = list(dict.fromkeys([*prior, target_trace_id]))
    write_json(
        path,
        {
            "schema_version": "revolution-case-trace-execution-lineage/v1",
            "trace_ids": lineage,
        },
    )
    return lineage


def _summarize_trace_lineage(
    *, output_dir: Path, trace_ids: list[str], summarize_trace: Any
) -> list[dict[str, Any]]:
    summaries: list[dict[str, Any]] = []
    for trace_id in trace_ids:
        summary = summarize_trace(trace_id)
        if summary is None:
            raise RuntimeError(f"CaseTrace execution lacks trace custody: {trace_id}")
        summaries.append(summary)
    write_json(
        output_dir / "trace_summaries.json",
        {
            "schema_version": "revolution-case-trace-summaries/v1",
            "trace_ids": trace_ids,
            "summaries": summaries,
        },
    )
    return summaries


def _run(args: argparse.Namespace) -> int:
    if not args.authorize_paid_dispatch:
        raise ValueError("paid CaseTrace run requires --authorize-paid-dispatch")
    output_dir = args.output_dir.expanduser().resolve()
    slice_b_root = args.slice_b_root.expanduser().resolve()
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    manifest, brief, _source_design, packets, measurements = _load_prepared(
        output_dir=output_dir, slice_b_root=slice_b_root
    )
    lineage_source_trace_id = (
        args.resume_source_trace_id or args.corrected_source_trace_id
    )
    expected_source_trace_id = manifest.execution_trace_id or manifest.trace_id
    if lineage_source_trace_id is None and manifest.trace_id != args.trace_id:
        raise CaseTraceContractError(
            "requested trace does not match the prepared CaseTrace manifest"
        )
    if (
        lineage_source_trace_id is not None
        and lineage_source_trace_id != expected_source_trace_id
    ):
        raise CaseTraceContractError(
            "recovery source trace does not match the latest CaseTrace execution"
        )
    trace_lineage = _execution_trace_lineage(
        output_dir=output_dir,
        manifest=manifest,
        source_trace_id=lineage_source_trace_id,
        target_trace_id=args.trace_id,
    )
    current_case_schema = _schema_measurement(CaseTraceProposal)
    prepared_case_schema = measurements["response_schemas"]["case_trace"]
    if prepared_case_schema != current_case_schema:
        has_case_checkpoint = any(
            (output_dir / "cases" / item.case_id / "case_trace_proposal.json").exists()
            for item in manifest.cases
        )
        if not (args.resume_source_trace_id or args.corrected_source_trace_id) or has_case_checkpoint:
            raise CaseTraceContractError("CaseTrace response schema drift")
        if "superseded_failed_case_trace_schema" in measurements:
            raise CaseTraceContractError("multiple CaseTrace schema repairs attempted")
        measurements["superseded_failed_case_trace_schema"] = prepared_case_schema
        measurements["response_schemas"]["case_trace"] = current_case_schema
        measurements["recovery_mode"] = (
            "corrected missing boundary; validated checkpoints are reused, but the "
            "failed CaseTrace selector contract is not claimed as an exact replay"
        )
        write_json(output_dir / "prompt_measurements.json", measurements)
    manifest_cases = {item.case_id: item for item in manifest.cases}
    recovery_mode = (
        "exact_resume"
        if args.resume_source_trace_id
        else "corrected_missing_boundary"
        if args.corrected_source_trace_id
        else None
    )

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    observed_run_id: str | None = None
    source_observed_run_id = manifest.observed_run_id if lineage_source_trace_id else None
    source_revision = manifest.source_revision or (
        manifest.revision if lineage_source_trace_id else revision
    )
    proposal: CaseTraceDesignProposal | None = None
    design_audit: CaseTraceDesignAudit | None = None
    accepted_design: CaseTraceDesignProposal | None = None
    case_proposals: list[CaseTraceProposal] = []
    terminal_audit: CaseTraceTerminalAudit | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_case_traces",
            executable="scripts/run_revolution_case_traces.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime.actual_revision,
            config_sha256=_observed_config_sha256(runtime.manifest_sha256),
            requested_model=MODEL,
            reasoning_effort=REASONING_EFFORT,
            max_budget=args.max_budget,
        ) as observed:
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=args.trace_id,
                reasoning_effort=REASONING_EFFORT,
                model_justification=(
                    "Luna Medium performs one pre-evidence design, one independent "
                    "design audit, two isolated source-bounded CaseTrace proposals, "
                    "and one independent conservative terminal audit for the frozen "
                    "two-case execution cohort."
                ),
                llm_timeout=args.llm_timeout,
                resume_source_trace_id=args.resume_source_trace_id,
                resume_target_trace_id=(args.trace_id if args.resume_source_trace_id else None),
                resume_ledger_path=(
                    str(output_dir / "resume_ledger.jsonl")
                    if args.resume_source_trace_id
                    else None
                ),
            ):
                observed_run_id = observed.run_id
                observed.set_phase("pre_evidence_design")
                design_prompt = render_design_prompt(brief)
                design_measurement = _record_prompt(
                    output_dir=output_dir,
                    measurements=measurements,
                    call_id="design_proposal",
                    prompt=design_prompt,
                )
                design_path = output_dir / "design_proposal.json"
                design_checkpoint = output_dir / "design_proposal_checkpoint.json"
                design_lineage = {
                    "brief_sha256": sha256_path(output_dir / "pre_evidence_design_brief.json"),
                    "model": MODEL,
                    "prompt_sha256": design_measurement["prompt_sha256"],
                }
                proposal = _load_checkpoint(
                    artifact_path=design_path,
                    checkpoint_path=design_checkpoint,
                    expected=design_lineage,
                    model=CaseTraceDesignProposal,
                )
                if proposal is None:
                    proposal, _ = run_design_proposal(
                        brief=brief,
                        trace_id=observed.child_trace_id("design-proposal"),
                        model=MODEL,
                    )
                    proposal_ref = _write_checkpoint(
                        artifact_path=design_path,
                        checkpoint_path=design_checkpoint,
                        value=proposal,
                        lineage=design_lineage,
                    )
                else:
                    proposal_ref = _ref(design_path, output_dir)
                manifest = _manifest_update(
                    manifest,
                    lifecycle="designing",
                    design_proposal=proposal_ref.model_copy(update={"path": _relative(design_path, output_dir)}),
                    semantic_call_count_completed=max(manifest.semantic_call_count_completed, 1),
                    observed_run_id=observed_run_id,
                    execution_trace_id=args.trace_id,
                    resume_source_trace_id=args.resume_source_trace_id,
                    corrected_source_trace_id=args.corrected_source_trace_id,
                    recovery_mode=recovery_mode,
                    source_revision=source_revision,
                    revision=revision,
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)

                observed.set_phase("independent_pre_evidence_design_audit")
                audit_prompt = render_design_audit_prompt(brief=brief, proposal=proposal)
                audit_measurement = _record_prompt(
                    output_dir=output_dir,
                    measurements=measurements,
                    call_id="design_audit",
                    prompt=audit_prompt,
                )
                audit_path = output_dir / "design_audit.json"
                audit_checkpoint = output_dir / "design_audit_checkpoint.json"
                audit_lineage = {
                    "proposal_sha256": sha256_json(proposal),
                    "model": MODEL,
                    "prompt_sha256": audit_measurement["prompt_sha256"],
                }
                design_audit = _load_checkpoint(
                    artifact_path=audit_path,
                    checkpoint_path=audit_checkpoint,
                    expected=audit_lineage,
                    model=CaseTraceDesignAudit,
                )
                if design_audit is None:
                    design_audit, _ = run_design_audit(
                        brief=brief,
                        proposal=proposal,
                        trace_id=observed.child_trace_id("independent-design-audit"),
                        model=MODEL,
                    )
                    audit_ref = _write_checkpoint(
                        artifact_path=audit_path,
                        checkpoint_path=audit_checkpoint,
                        value=design_audit,
                        lineage=audit_lineage,
                    )
                else:
                    design_audit = validate_design_audit(
                        design_audit, brief=brief, proposal=proposal
                    )
                    audit_ref = _ref(audit_path, output_dir)
                if design_audit.disposition == "blocked":
                    raise CaseTraceContractError("independent design audit blocked tracing")
                accepted_design = design_audit.effective_design
                accepted_design_path = output_dir / "accepted_design.json"
                write_json(accepted_design_path, accepted_design)
                manifest = _manifest_update(
                    manifest,
                    lifecycle="tracing",
                    design_audit=audit_ref.model_copy(update={"path": _relative(audit_path, output_dir)}),
                    accepted_design=_ref(accepted_design_path, output_dir),
                    semantic_call_count_completed=max(manifest.semantic_call_count_completed, 2),
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)

                observed.set_phase("case_isolated_trace_proposals")
                for index, packet in enumerate(packets, start=1):
                    case_id = packet.case_id
                    case_dir = output_dir / "cases" / case_id
                    proposal_path = case_dir / "case_trace_proposal.json"
                    checkpoint_path = case_dir / "case_trace_proposal_checkpoint.json"
                    case_prompt = render_case_trace_prompt(
                        design=accepted_design, packet=packet
                    )
                    case_measurement = _record_prompt(
                        output_dir=output_dir,
                        measurements=measurements,
                        call_id=f"case_trace_{case_id}",
                        prompt=case_prompt,
                        allow_uncheckpointed_repair=bool(
                            lineage_source_trace_id and not proposal_path.exists()
                        ),
                    )
                    case_lineage = {
                        "accepted_design_sha256": sha256_json(accepted_design),
                        "source_packet_sha256": sha256_json(packet),
                        "model": MODEL,
                        "prompt_sha256": case_measurement["prompt_sha256"],
                    }
                    case_proposal = _load_checkpoint(
                        artifact_path=proposal_path,
                        checkpoint_path=checkpoint_path,
                        expected=case_lineage,
                        model=CaseTraceProposal,
                    )
                    if case_proposal is None:
                        case_proposal, _ = run_case_trace_proposal(
                            design=accepted_design,
                            packet=packet,
                            trace_id=observed.child_trace_id(f"case-trace-{case_id}"),
                            model=MODEL,
                        )
                        proposal_case_ref = _write_checkpoint(
                            artifact_path=proposal_path,
                            checkpoint_path=checkpoint_path,
                            value=case_proposal,
                            lineage=case_lineage,
                        )
                    else:
                        case_proposal = validate_case_trace_proposal(
                            case_proposal, design=accepted_design, packet=packet
                        )
                        proposal_case_ref = _ref(proposal_path, output_dir)
                    case_proposals.append(case_proposal)
                    manifest_cases[case_id] = manifest_cases[case_id].model_copy(
                        update={
                            "proposal": proposal_case_ref.model_copy(
                                update={"path": _relative(proposal_path, output_dir)}
                            ),
                            "lifecycle": "proposed",
                        }
                    )
                    manifest = _manifest_update(
                        manifest,
                        lifecycle="tracing",
                        cases=[manifest_cases[item.case_id] for item in manifest.cases],
                        semantic_call_count_completed=max(
                            manifest.semantic_call_count_completed, 2 + index
                        ),
                        failure=None,
                    )
                    write_json(output_dir / "manifest.json", manifest)

                observed.set_phase("independent_paired_terminal_audit")
                terminal_prompt = render_terminal_audit_prompt(
                    design=accepted_design,
                    packets=packets,
                    proposals=case_proposals,
                )
                terminal_measurement = _record_prompt(
                    output_dir=output_dir,
                    measurements=measurements,
                    call_id="paired_terminal_audit",
                    prompt=terminal_prompt,
                )
                terminal_path = output_dir / "terminal_audit.json"
                terminal_checkpoint = output_dir / "terminal_audit_checkpoint.json"
                terminal_lineage = {
                    "accepted_design_sha256": sha256_json(accepted_design),
                    "proposal_sha256s": sorted(sha256_json(item) for item in case_proposals),
                    "source_packet_sha256s": sorted(sha256_json(item) for item in packets),
                    "model": MODEL,
                    "prompt_sha256": terminal_measurement["prompt_sha256"],
                }
                terminal_audit = _load_checkpoint(
                    artifact_path=terminal_path,
                    checkpoint_path=terminal_checkpoint,
                    expected=terminal_lineage,
                    model=CaseTraceTerminalAudit,
                )
                if terminal_audit is None:
                    terminal_audit, _ = run_terminal_audit(
                        design=accepted_design,
                        packets=packets,
                        proposals=case_proposals,
                        trace_id=observed.child_trace_id("paired-terminal-audit"),
                        model=MODEL,
                    )
                    terminal_ref = _write_checkpoint(
                        artifact_path=terminal_path,
                        checkpoint_path=terminal_checkpoint,
                        value=terminal_audit,
                        lineage=terminal_lineage,
                    )
                else:
                    terminal_audit = validate_terminal_audit(
                        terminal_audit,
                        design=accepted_design,
                        packets=packets,
                        proposals=case_proposals,
                    )
                    terminal_ref = _ref(terminal_path, output_dir)
                manifest = _manifest_update(
                    manifest,
                    lifecycle="auditing",
                    terminal_audit=terminal_ref.model_copy(update={"path": _relative(terminal_path, output_dir)}),
                    semantic_call_count_completed=5,
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)
                if terminal_audit.pair_disposition == "blocked":
                    raise CaseTraceContractError("paired terminal audit blocked CaseTrace acceptance")
    except (Exception, KeyboardInterrupt) as exc:
        manifest = _manifest_update(
            manifest,
            lifecycle="blocked",
            cases=[manifest_cases[item.case_id] for item in manifest.cases],
            observed_run_id=observed_run_id,
            execution_trace_id=args.trace_id,
            resume_source_trace_id=args.resume_source_trace_id,
            corrected_source_trace_id=args.corrected_source_trace_id,
            recovery_mode=recovery_mode,
            source_revision=source_revision,
            revision=revision,
            failure=f"{type(exc).__name__}: {exc}",
        )
        write_json(output_dir / "manifest.json", manifest)
        trace = summarize_trace(args.trace_id)
        if trace is not None:
            write_json(output_dir / "trace_summary.json", trace)
        available_trace_ids = [
            trace_id for trace_id in trace_lineage if summarize_trace(trace_id) is not None
        ]
        if available_trace_ids:
            _summarize_trace_lineage(
                output_dir=output_dir,
                trace_ids=available_trace_ids,
                summarize_trace=summarize_trace,
            )
        if lineage_source_trace_id:
            source_trace = summarize_trace(lineage_source_trace_id)
            if source_trace is not None:
                write_json(output_dir / "source_trace_summary.json", source_trace)
        if observed_run_id is not None:
            write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
        raise

    assert observed_run_id is not None
    assert accepted_design is not None and terminal_audit is not None
    traces = materialize_case_traces(
        design=accepted_design,
        packets=packets,
        proposals=case_proposals,
        audit=terminal_audit,
    )
    trace_by_case: dict[str, CaseTrace] = {item.case_id: item for item in traces}
    for case_id, trace_artifact in trace_by_case.items():
        path = output_dir / "cases" / case_id / "case_trace.json"
        write_json(path, trace_artifact)
        manifest_cases[case_id] = manifest_cases[case_id].model_copy(
            update={
                "case_trace": _ref(path, output_dir),
                "lifecycle": trace_artifact.lifecycle,
            }
        )
    resume_ledger_ref = None
    resume_ledger_path = output_dir / "resume_ledger.jsonl"
    if resume_ledger_path.exists():
        resume_ledger_ref = _ref(resume_ledger_path, output_dir)
    lifecycle = (
        "source_limited"
        if any(item.lifecycle == "source_limited" for item in traces)
        else "accepted"
    )
    completed = _manifest_update(
        manifest,
        lifecycle=lifecycle,
        cases=[manifest_cases[item.case_id] for item in manifest.cases],
        semantic_call_count_completed=5,
        observed_run_id=observed_run_id,
        execution_trace_id=args.trace_id,
        resume_source_trace_id=args.resume_source_trace_id,
        corrected_source_trace_id=args.corrected_source_trace_id,
        recovery_mode=recovery_mode,
        resume_ledger=resume_ledger_ref,
        source_revision=source_revision,
        revision=revision,
        completed_at=datetime.now(UTC),
        failure=None,
    )
    write_json(output_dir / "manifest.json", completed)
    trace_summary = summarize_trace(args.trace_id)
    if trace_summary is None:
        raise RuntimeError("completed CaseTrace run lacks trace custody")
    write_json(output_dir / "trace_summary.json", trace_summary)
    trace_summaries = _summarize_trace_lineage(
        output_dir=output_dir,
        trace_ids=trace_lineage,
        summarize_trace=summarize_trace,
    )
    source_trace_summary = None
    if lineage_source_trace_id:
        source_trace_summary = summarize_trace(lineage_source_trace_id)
        if source_trace_summary is None:
            raise RuntimeError("completed CaseTrace recovery lacks source-trace custody")
        write_json(output_dir / "source_trace_summary.json", source_trace_summary)
    if source_observed_run_id and source_observed_run_id != observed_run_id:
        write_json(
            output_dir / "resume_source_observed_run.json",
            get_observed_run(source_observed_run_id),
        )
    write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    readout = {
        "schema_version": "revolution-case-trace-readout/v1",
        "lifecycle": lifecycle,
        "manifest_sha256": sha256_path(output_dir / "manifest.json"),
        "accepted_design_sha256": sha256_json(accepted_design),
        "terminal_audit_sha256": sha256_json(terminal_audit),
        "terminal_disposition": terminal_audit.pair_disposition,
        "semantic_call_count": 5,
        "provider_call_count_total": sum(item["llm_calls"] for item in trace_summaries),
        "evidence_trace_ids": trace_lineage,
        "execution_trace_id": args.trace_id,
        "source_revision": source_revision,
        "finalization_revision": revision,
        "total_tokens": sum(item["total_tokens"] for item in trace_summaries),
        "total_cost_usd": sum(item["total_cost"] for item in trace_summaries),
        "cases": [
            {
                "case_id": item.case_id,
                "lifecycle": item.lifecycle,
                "case_trace_sha256": sha256_json(item),
                "appraisal_count": len(item.evidence_appraisals),
                "stage_count": len(item.stages),
                "edge_count": len(item.edges),
                "claim_limits": item.claim_limits,
            }
            for item in traces
        ],
        "non_claims": completed.non_claims,
    }
    write_json(output_dir / "readout.json", readout)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("prepare", "run"), default="prepare")
    parser.add_argument("--slice-b-root", type=Path, default=DEFAULT_SLICE_B_ROOT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--trace-id", default=TRACE_ID)
    parser.add_argument("--resume-source-trace-id")
    parser.add_argument("--corrected-source-trace-id")
    parser.add_argument("--max-budget", type=float, default=MAX_BUDGET)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()
    if args.resume_source_trace_id and args.corrected_source_trace_id:
        raise ValueError("choose exact resume or corrected continuation, not both")
    if not args.trace_id.strip():
        raise ValueError("CaseTrace trace ID must be nonempty")
    lineage_source_trace_id = (
        args.resume_source_trace_id or args.corrected_source_trace_id
    )
    if lineage_source_trace_id is not None and lineage_source_trace_id == args.trace_id:
        raise ValueError("CaseTrace recovery requires a distinct target trace ID")
    if args.max_budget != MAX_BUDGET:
        raise ValueError(f"CaseTrace budget cap is frozen to {MAX_BUDGET}")
    if args.llm_timeout <= 0:
        raise ValueError("LLM timeout must be positive")
    return args


def main() -> int:
    args = parse_args()
    return _prepare(args) if args.mode == "prepare" else _run(args)


if __name__ == "__main__":
    raise SystemExit(main())
