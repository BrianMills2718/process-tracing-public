#!/usr/bin/env python3
"""Prepare or execute the terminal comparison over ten accepted projections."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pt.llm import llm_run_config
from pt.revolution_full_case_projection import (
    TerminalProjectionSet,
    load_terminal_projection_registry,
)
from pt.revolution_source_development import (
    prompt_measurement,
    sha256_json,
    sha256_path,
    write_json,
)
from pt.revolution_terminal_comparative_study import (
    DEFAULT_MODEL,
    TerminalComparativeAudit,
    TerminalComparativeManifest,
    TerminalComparativeProposal,
    TerminalComparativeStudy,
    TerminalComparisonDesign,
    TerminalComparativeContractError,
    build_terminal_design,
    compact_projection_transport,
    materialize_terminal_study,
    render_terminal_audit_prompt,
    render_terminal_proposal_prompt,
    run_terminal_audit_candidate,
    run_terminal_proposal_candidate,
    validate_terminal_audit,
    validate_terminal_proposal,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import SourceArtifactRef


DEFAULT_DATA_ROOT = Path(
    os.environ.get(
        "PT_DATA_ROOT", str(Path.home() / "projects/data/process_tracing")
    )
).expanduser()
DEFAULT_REGISTRY = (
    REPO_ROOT
    / "input_text/revolution_study/plan044_terminal_projection_inputs_v1.json"
)
DEFAULT_OUTPUT = (
    DEFAULT_DATA_ROOT
    / "revolution_study/v1/comparative_studies/plan044_terminal_projection_v3"
)
MAX_BUDGET_USD = 0.50
REASONING_EFFORT = "medium"
NONCLAIMS = [
    "The ten cases are a purposive mechanism-oriented design, not a representative sample.",
    "The comparison does not estimate effects, prevalence, necessity, or sufficiency.",
    "Within-case appraisals are not averaged, normalized, or converted into probabilities.",
    "May 1968 is a construct-boundary audit, not a substantive negative case.",
    "Automated numerical calibration remains post-MVP.",
]


def _clean_revision() -> str:
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise RuntimeError("terminal comparative checkout must be clean")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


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


def _validated_artifact(ref: SourceArtifactRef, root: Path) -> Path:
    path = _artifact_path(ref, root)
    if sha256_path(path) != ref.sha256:
        raise TerminalComparativeContractError(f"prepared artifact drift: {path}")
    return path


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


def _update_manifest(
    manifest: TerminalComparativeManifest, **updates: Any
) -> TerminalComparativeManifest:
    payload = manifest.model_dump(mode="json")
    payload.update(updates)
    return TerminalComparativeManifest.model_validate(payload)


def prepare(args: argparse.Namespace) -> dict[str, Any]:
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    output_dir = args.output_dir.expanduser().resolve()
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        raise TerminalComparativeContractError(
            f"terminal manifest already exists: {manifest_path}"
        )
    registry_path = args.registry.expanduser().resolve()
    data_root = args.data_root.expanduser().resolve()
    _, study, _, terminal = load_terminal_projection_registry(
        registry_path=registry_path,
        data_root=data_root,
    )
    design = build_terminal_design(study=study, terminal=terminal)
    transport = compact_projection_transport(terminal)
    output_dir.mkdir(parents=True, exist_ok=False)
    terminal_path = output_dir / "terminal_projection_set.json"
    design_path = output_dir / "comparison_design.json"
    transport_path = output_dir / "projection_transport.json"
    write_json(terminal_path, terminal)
    write_json(design_path, design)
    write_json(transport_path, transport)
    prompt = render_terminal_proposal_prompt(design=design, transport=transport)
    preflight = {
        "schema_version": "revolution-terminal-comparative-preflight/v2",
        "repository_revision": revision,
        "runtime_revision": runtime.actual_revision,
        "model": DEFAULT_MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "aggregate_admission_cap_usd": args.max_budget,
        "semantic_call_count": 2,
        "terminal_projection_set_sha256": sha256_json(terminal),
        "projection_count": len(terminal.projections),
        "response_schemas": {
            "proposal": _schema_measurement(TerminalComparativeProposal),
            "audit": _schema_measurement(TerminalComparativeAudit),
        },
        "calls": {"proposal": _prompt_measurement(prompt)},
        "transport": {
            "characters": len(json.dumps(transport, ensure_ascii=False)),
            "allowed_surfaces": len(transport["allowed_surface_catalog"]),
        },
    }
    preflight_path = output_dir / "preflight.json"
    write_json(preflight_path, preflight)
    manifest = TerminalComparativeManifest(
        schema_version="revolution-terminal-comparative-manifest/v2",
        lifecycle="prepared",
        input_registry=_ref(registry_path, output_dir),
        terminal_projection_set=_ref(terminal_path, output_dir),
        design=_ref(design_path, output_dir),
        projection_transport=_ref(transport_path, output_dir),
        model=DEFAULT_MODEL,
        reasoning_effort=REASONING_EFFORT,
        max_budget_usd=args.max_budget,
        semantic_call_count_expected=2,
        semantic_call_count_completed=0,
        budget_scope_trace_id=f"plan044-terminal-comparison-budget:{uuid.uuid4().hex}",
        revision=revision,
        prepared_at=datetime.now(UTC),
        nonclaims=NONCLAIMS,
    )
    write_json(manifest_path, manifest)
    return preflight


def _load_prepared(args: argparse.Namespace):
    output_dir = args.output_dir.expanduser().resolve()
    manifest_path = output_dir / "manifest.json"
    manifest = TerminalComparativeManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {
        "prepared",
        "proposing",
        "auditing",
        "blocked",
    }:
        raise TerminalComparativeContractError(
            f"terminal manifest is not resumable: {manifest.lifecycle}"
        )
    if manifest.revision != _clean_revision():
        raise TerminalComparativeContractError(
            "prepared terminal comparison revision drift"
        )
    terminal = TerminalProjectionSet.model_validate_json(
        _validated_artifact(manifest.terminal_projection_set, output_dir).read_text(
            encoding="utf-8"
        )
    )
    design = TerminalComparisonDesign.model_validate_json(
        _validated_artifact(manifest.design, output_dir).read_text(encoding="utf-8")
    )
    transport = json.loads(
        _validated_artifact(manifest.projection_transport, output_dir).read_text(
            encoding="utf-8"
        )
    )
    if design.terminal_projection_set_sha256 != sha256_json(terminal):
        raise TerminalComparativeContractError("prepared terminal set semantic drift")
    if transport != compact_projection_transport(terminal):
        raise TerminalComparativeContractError("prepared projection transport drift")
    return output_dir, manifest, terminal, design, transport


def execute(args: argparse.Namespace) -> dict[str, Any]:
    if not args.authorize_paid_dispatch:
        raise ValueError("terminal comparison requires --authorize-paid-dispatch")
    runtime = validate_llm_client_runtime()
    output_dir, manifest, terminal, design, transport = _load_prepared(args)

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    observed_run_id: str | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_terminal_comparative_study",
            executable="scripts/run_plan044_terminal_comparative_study.py",
            root_trace_id=manifest.budget_scope_trace_id,
            runtime_revision=runtime.actual_revision,
            requested_model=DEFAULT_MODEL,
            reasoning_effort=REASONING_EFFORT,
            max_budget=manifest.max_budget_usd,
        ) as observed:
            observed_run_id = observed.run_id
            with llm_run_config(
                max_budget=manifest.max_budget_usd,
                budget_scope_trace_id=manifest.budget_scope_trace_id,
                reasoning_effort=REASONING_EFFORT,
                model_justification=(
                    "Luna Medium produces one typed five-block synthesis over ten "
                    "accepted full-case projections and one separate audit."
                ),
                llm_timeout=args.llm_timeout,
            ):
                observed.set_phase("terminal_comparative_proposal")
                candidate_path = output_dir / "proposal_candidate.json"
                if candidate_path.exists():
                    proposal_candidate = TerminalComparativeProposal.model_validate_json(
                        candidate_path.read_text(encoding="utf-8")
                    )
                else:
                    proposal_candidate, prompt = run_terminal_proposal_candidate(
                        design=design,
                        transport=transport,
                        trace_id=observed.child_trace_id("comparison-proposal"),
                    )
                    (output_dir / "proposal_prompt.txt").write_text(
                        prompt, encoding="utf-8"
                    )
                    write_json(candidate_path, proposal_candidate)
                proposal = validate_terminal_proposal(
                    proposal_candidate,
                    design=design,
                    terminal=terminal,
                )
                proposal_path = output_dir / "proposal.json"
                write_json(proposal_path, proposal)
                manifest = _update_manifest(
                    manifest,
                    lifecycle="auditing",
                    proposal_candidate=_ref(candidate_path, output_dir),
                    proposal=_ref(proposal_path, output_dir),
                    semantic_call_count_completed=1,
                    observed_run_id=observed_run_id,
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)

                observed.set_phase("terminal_comparative_audit")
                audit_candidate_path = output_dir / "audit_candidate.json"
                if audit_candidate_path.exists():
                    audit_candidate = TerminalComparativeAudit.model_validate_json(
                        audit_candidate_path.read_text(encoding="utf-8")
                    )
                else:
                    audit_candidate, prompt = run_terminal_audit_candidate(
                        design=design,
                        proposal=proposal,
                        transport=transport,
                        trace_id=observed.child_trace_id("separate-audit"),
                    )
                    (output_dir / "audit_prompt.txt").write_text(
                        prompt, encoding="utf-8"
                    )
                    write_json(audit_candidate_path, audit_candidate)
                audit = validate_terminal_audit(
                    audit_candidate, proposal=proposal
                )
                audit_path = output_dir / "terminal_audit.json"
                write_json(audit_path, audit)
                study = materialize_terminal_study(
                    design=design,
                    proposal=proposal,
                    audit=audit,
                )
                study_path = output_dir / "comparative_study.json"
                write_json(study_path, study)
                manifest = _update_manifest(
                    manifest,
                    lifecycle=study.lifecycle,
                    audit_candidate=_ref(audit_candidate_path, output_dir),
                    terminal_audit=_ref(audit_path, output_dir),
                    comparative_study=_ref(study_path, output_dir),
                    semantic_call_count_completed=2,
                    observed_run_id=observed_run_id,
                    completed_at=datetime.now(UTC),
                    failure=None,
                )
                write_json(output_dir / "manifest.json", manifest)
    except (Exception, KeyboardInterrupt) as exc:
        manifest = _update_manifest(
            manifest,
            lifecycle="blocked",
            observed_run_id=observed_run_id,
            failure=f"{type(exc).__name__}: {exc}",
        )
        write_json(output_dir / "manifest.json", manifest)
        raise

    assert observed_run_id is not None
    trace_summary = summarize_trace(manifest.budget_scope_trace_id, rooted=True)
    if trace_summary is not None:
        write_json(output_dir / "trace_summary.json", trace_summary)
    write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    final_study = TerminalComparativeStudy.model_validate_json(
        (output_dir / "comparative_study.json").read_text(encoding="utf-8")
    )
    readout = {
        "schema_version": "revolution-terminal-comparative-readout/v2",
        "lifecycle": final_study.lifecycle,
        "terminal_projection_set_sha256": design.terminal_projection_set_sha256,
        "study_semantic_sha256": sha256_json(final_study),
        "study_file_sha256": sha256_path(output_dir / "comparative_study.json"),
        "manifest_file_sha256": sha256_path(output_dir / "manifest.json"),
        "block_count": len(final_study.blocks),
        "claim_count": len(final_study.claims),
        "evidence_target_count": len(final_study.evidence_targets),
        "audit_disposition": TerminalComparativeAudit.model_validate_json(
            (output_dir / "terminal_audit.json").read_text(encoding="utf-8")
        ).disposition,
        "observed_run_id": observed_run_id,
        "budget_scope_trace_id": manifest.budget_scope_trace_id,
        "trace_summary": trace_summary,
    }
    write_json(output_dir / "readout.json", readout)
    return readout


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "execute"])
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-budget", type=float, default=MAX_BUDGET_USD)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    return parser


def main() -> int:
    args = _parser().parse_args()
    result = prepare(args) if args.command == "prepare" else execute(args)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
