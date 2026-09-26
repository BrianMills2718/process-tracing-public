#!/usr/bin/env python3
"""Prepare or execute Plan 038 Slice D comparative-case selection."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pt.data_root import revolution_study_root
from pt.llm import llm_run_config
from pt.revolution_corpus import load_corpus_manifest
from pt.revolution_selection import (
    PROMPT_PATH,
    SelectionContractError,
    bind_catalog_references_in_review_prose,
    build_selection_catalog,
    effective_selection_proposal,
    load_adjudication_proposals,
    load_case_inventory,
    materialize_selected_set,
    proposal_sha256,
    render_selection_prompt,
    run_selection_producer,
    run_selection_reviewer,
    selection_catalog_sha256,
    validate_selection_proposal,
    validate_selection_review,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import (
    ComparativeCaseSelectionProposal,
    ComparativeCaseSelectionReview,
    load_study_design,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DESIGN = REPO_ROOT / "input_text/revolution_study/study_design_v1.json"
DEFAULT_MANIFEST = REPO_ROOT / "input_text/revolution_study/corpus_v1_manifest.json"
DEFAULT_INVENTORY = revolution_study_root() / "reconciliation/plan038_identity_v1/case_inventory.json"
DEFAULT_LEDGER = revolution_study_root() / "adjudication_full/plan038_slice_c_full_v1/effective_ledger.json"
DEFAULT_OUTPUT = revolution_study_root() / "selection/plan038_slice_d_v4"
MODEL = "openrouter/openai/gpt-5.6-luna"
TRACE_ID = "plan038-revolution-comparative-selection-v4"
MAX_BUDGET = 1.0


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _observed_config_sha256(manifest_sha256: str) -> str:
    if len(manifest_sha256) != 64:
        raise ValueError(
            "runtime manifest digest must contain 64 hexadecimal characters"
        )
    try:
        int(manifest_sha256, 16)
    except ValueError as exc:
        raise ValueError(
            "runtime manifest digest must contain 64 hexadecimal characters"
        ) from exc
    return f"sha256:{manifest_sha256}"


def _write(path: Path, value: Any) -> None:
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def _clean_revision() -> str:
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise RuntimeError("selection checkout must be clean before paid dispatch")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _inputs(args: argparse.Namespace) -> tuple[Any, ...]:
    design = load_study_design(args.design.resolve())
    manifest = load_corpus_manifest(args.manifest.resolve())
    cases, dispositions = load_case_inventory(args.inventory.resolve())
    proposals = load_adjudication_proposals(args.ledger.resolve())
    catalog = build_selection_catalog(
        design=design,
        manifest=manifest,
        cases=cases,
        candidate_dispositions=dispositions,
        proposals=proposals,
    )
    catalog_sha256 = selection_catalog_sha256(catalog)
    input_contract = {
        "study_design_sha256": _sha256(args.design.resolve()),
        "corpus_manifest_sha256": _sha256(args.manifest.resolve()),
        "case_inventory_sha256": _sha256(args.inventory.resolve()),
        "effective_ledger_sha256": _sha256(args.ledger.resolve()),
        "selection_catalog_sha256": catalog_sha256,
        "prompt_sha256": _sha256(PROMPT_PATH),
        "model": MODEL,
        "reasoning_effort": "medium",
    }
    input_sha256 = hashlib.sha256(
        json.dumps(input_contract, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    preparation = {
        "schema_version": "revolution-comparative-selection-manifest/v1",
        "lifecycle": "prepared",
        "prepared_at": datetime.now(UTC).isoformat(),
        "input_sha256": input_sha256,
        "case_count": catalog["case_count"],
        "eligible_case_count": catalog["eligible_case_count"],
        "outcome_conflict_case_count": catalog["outcome_conflict_case_count"],
        "declared_overlap_case_count": catalog["declared_overlap_case_count"],
        "model": MODEL,
        "reasoning_effort": "medium",
        "semantic_call_count": 2,
        "max_budget_usd": args.max_budget,
        "input_contract": input_contract,
        "selection_non_claim": (
            "The selected set is a theory-relative research design from a discovery-"
            "level inventory. It is not representative, source-ready, independent by "
            "default, or evidence that the proposed mechanism is true."
        ),
    }
    return design, manifest, cases, catalog, input_sha256, preparation


def _load_producer(
    output_dir: Path,
    *,
    input_sha256: str,
    prompt_sha256: str,
    design: Any,
    catalog: dict[str, Any],
) -> ComparativeCaseSelectionProposal | None:
    output = output_dir / "producer.json"
    checkpoint = output_dir / "producer_checkpoint.json"
    if not output.exists() and not checkpoint.exists():
        return None
    if output.exists() != checkpoint.exists():
        raise SelectionContractError("partial selection producer checkpoint")
    receipt = json.loads(checkpoint.read_text(encoding="utf-8"))
    if receipt != {
        "input_sha256": input_sha256,
        "model": MODEL,
        "output_sha256": _sha256(output),
        "prompt_sha256": prompt_sha256,
    }:
        raise SelectionContractError("selection producer checkpoint mismatch")
    producer = ComparativeCaseSelectionProposal.model_validate_json(
        output.read_text(encoding="utf-8")
    )
    validate_selection_proposal(producer, design=design, catalog=catalog)
    return producer


def _load_review(
    output_dir: Path,
    *,
    input_sha256: str,
    prompt_sha256: str,
    producer: ComparativeCaseSelectionProposal,
    design: Any,
    catalog: dict[str, Any],
) -> ComparativeCaseSelectionReview | None:
    output = output_dir / "review.json"
    checkpoint = output_dir / "review_checkpoint.json"
    if not output.exists() and not checkpoint.exists():
        return None
    if output.exists() != checkpoint.exists():
        raise SelectionContractError("partial selection review checkpoint")
    receipt = json.loads(checkpoint.read_text(encoding="utf-8"))
    if receipt != {
        "input_sha256": input_sha256,
        "model": MODEL,
        "output_sha256": _sha256(output),
        "producer_sha256": proposal_sha256(producer),
        "prompt_sha256": prompt_sha256,
    }:
        raise SelectionContractError("selection review checkpoint mismatch")
    review = ComparativeCaseSelectionReview.model_validate_json(
        output.read_text(encoding="utf-8")
    )
    validate_selection_review(
        review,
        producer=producer,
        design=design,
        catalog=catalog,
    )
    return review


def _rematerialize(
    args: argparse.Namespace,
    *,
    design: Any,
    cases: list[Any],
    catalog: dict[str, Any],
    input_sha256: str,
    preparation: dict[str, Any],
) -> int:
    """Rebind presentation-only references without another semantic call."""

    output_dir = args.output_dir.expanduser().resolve()
    producer_prompt = render_selection_prompt(
        role="producer", design=design, catalog=catalog
    )
    producer = _load_producer(
        output_dir,
        input_sha256=input_sha256,
        prompt_sha256=hashlib.sha256(producer_prompt.encode()).hexdigest(),
        design=design,
        catalog=catalog,
    )
    if producer is None:
        raise SelectionContractError("cannot rematerialize without producer checkpoint")
    review_prompt = render_selection_prompt(
        role="reviewer", design=design, catalog=catalog, producer=producer
    )
    review_prompt_sha256 = hashlib.sha256(review_prompt.encode()).hexdigest()
    review = _load_review(
        output_dir,
        input_sha256=input_sha256,
        prompt_sha256=review_prompt_sha256,
        producer=producer,
        design=design,
        catalog=catalog,
    )
    if review is None:
        raise SelectionContractError("cannot rematerialize without review checkpoint")
    review = bind_catalog_references_in_review_prose(review, catalog=catalog)
    _write(output_dir / "review.json", review)
    _write(
        output_dir / "review_checkpoint.json",
        {
            "input_sha256": input_sha256,
            "model": MODEL,
            "output_sha256": _sha256(output_dir / "review.json"),
            "producer_sha256": proposal_sha256(producer),
            "prompt_sha256": review_prompt_sha256,
        },
    )
    effective = effective_selection_proposal(producer, review)
    selected_set = materialize_selected_set(
        design=design,
        cases=cases,
        proposal=effective,
        study_design_sha256=preparation["input_contract"]["study_design_sha256"],
        case_inventory_sha256=preparation["input_contract"]["case_inventory_sha256"],
        catalog_sha256=preparation["input_contract"]["selection_catalog_sha256"],
        prompt_sha256=preparation["input_contract"]["prompt_sha256"],
        producer_sha256_value=proposal_sha256(producer),
        review_sha256=_sha256(output_dir / "review.json"),
        model=MODEL,
    )
    _write(output_dir / "selected_set.json", selected_set)
    readout_path = output_dir / "readout.json"
    readout = json.loads(readout_path.read_text(encoding="utf-8"))
    readout.update(
        {
            "review_sha256": _sha256(output_dir / "review.json"),
            "selected_set_sha256": _sha256(output_dir / "selected_set.json"),
            "materialization_revision": _clean_revision(),
            "presentation_binding": "selection_refs_to_episode_names",
        }
    )
    _write(readout_path, readout)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def run(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.expanduser().resolve()
    design, _manifest, cases, catalog, input_sha256, preparation = _inputs(args)
    if args.mode == "rematerialize":
        return _rematerialize(
            args,
            design=design,
            cases=cases,
            catalog=catalog,
            input_sha256=input_sha256,
            preparation=preparation,
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    _write(output_dir / "manifest.json", preparation)
    _write(output_dir / "selection_catalog.json", catalog)
    if args.mode == "prepare":
        print(json.dumps(preparation, indent=2, sort_keys=True))
        return 0
    if not args.authorize_paid_dispatch:
        raise ValueError(
            "paid comparative selection requires --authorize-paid-dispatch"
        )
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    producer_prompt = render_selection_prompt(
        role="producer", design=design, catalog=catalog
    )
    producer_prompt_sha256 = hashlib.sha256(producer_prompt.encode()).hexdigest()
    producer = _load_producer(
        output_dir,
        input_sha256=input_sha256,
        prompt_sha256=producer_prompt_sha256,
        design=design,
        catalog=catalog,
    )

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import (  # type: ignore[import-untyped]
        summarize_trace,
    )

    observed_run_id: str | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_comparative_case_selection",
            executable="scripts/select_revolution_cases.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime.actual_revision,
            config_sha256=_observed_config_sha256(runtime.manifest_sha256),
            requested_model=MODEL,
            reasoning_effort="medium",
            max_budget=args.max_budget,
        ) as observed:
            observed_run_id = observed.run_id
            observed.set_phase("comparative_case_selection")
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=args.trace_id,
                reasoning_effort="medium",
                model_justification=(
                    "Luna Medium reviews the complete 1,963-case catalog and retains "
                    "an independent selection audit under the accepted Plan 038 route."
                ),
                llm_timeout=args.llm_timeout,
            ):
                if producer is None:
                    producer, _ = run_selection_producer(
                        design=design,
                        catalog=catalog,
                        trace_id=f"{args.trace_id}/producer",
                        model=MODEL,
                    )
                    _write(output_dir / "producer.json", producer)
                    _write(
                        output_dir / "producer_checkpoint.json",
                        {
                            "input_sha256": input_sha256,
                            "model": MODEL,
                            "output_sha256": _sha256(output_dir / "producer.json"),
                            "prompt_sha256": producer_prompt_sha256,
                        },
                    )
                review_prompt = render_selection_prompt(
                    role="reviewer",
                    design=design,
                    catalog=catalog,
                    producer=producer,
                )
                review_prompt_sha256 = hashlib.sha256(
                    review_prompt.encode()
                ).hexdigest()
                review = _load_review(
                    output_dir,
                    input_sha256=input_sha256,
                    prompt_sha256=review_prompt_sha256,
                    producer=producer,
                    design=design,
                    catalog=catalog,
                )
                if review is None:
                    review, _ = run_selection_reviewer(
                        design=design,
                        catalog=catalog,
                        producer=producer,
                        trace_id=f"{args.trace_id}/review",
                        model=MODEL,
                    )
                    _write(output_dir / "review.json", review)
                    _write(
                        output_dir / "review_checkpoint.json",
                        {
                            "input_sha256": input_sha256,
                            "model": MODEL,
                            "output_sha256": _sha256(output_dir / "review.json"),
                            "producer_sha256": proposal_sha256(producer),
                            "prompt_sha256": review_prompt_sha256,
                        },
                    )
    except (Exception, KeyboardInterrupt) as exc:
        failure = {
            **preparation,
            "lifecycle": "blocked",
            "revision": revision,
            "trace_id": args.trace_id,
            "observed_run_id": observed_run_id,
            "error_type": type(exc).__name__,
            "error": str(exc),
            "resume_instruction": "Rerun the same command; valid checkpoints replay.",
        }
        _write(output_dir / "run_failure.json", failure)
        raise

    assert producer is not None
    assert review is not None
    trace = summarize_trace(args.trace_id)
    if trace is None or observed_run_id is None:
        raise RuntimeError("completed selection lacks trace custody")
    _write(output_dir / "trace_summary.json", trace)
    _write(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    if review.disposition == "rejected":
        readout = {
            **preparation,
            "lifecycle": "blocked",
            "revision": revision,
            "trace_id": args.trace_id,
            "observed_run_id": observed_run_id,
            "producer_sha256": proposal_sha256(producer),
            "review_sha256": _sha256(output_dir / "review.json"),
            "operational_trace": trace,
            "next_action": "revise_comparative_selection_design",
        }
        _write(output_dir / "readout.json", readout)
        print(json.dumps(readout, indent=2, sort_keys=True))
        return 2
    effective = effective_selection_proposal(producer, review)
    selected_set = materialize_selected_set(
        design=design,
        cases=cases,
        proposal=effective,
        study_design_sha256=preparation["input_contract"]["study_design_sha256"],
        case_inventory_sha256=preparation["input_contract"]["case_inventory_sha256"],
        catalog_sha256=preparation["input_contract"]["selection_catalog_sha256"],
        prompt_sha256=preparation["input_contract"]["prompt_sha256"],
        producer_sha256_value=proposal_sha256(producer),
        review_sha256=_sha256(output_dir / "review.json"),
        model=MODEL,
    )
    _write(output_dir / "selected_set.json", selected_set)
    readout = {
        **preparation,
        "lifecycle": "complete",
        "revision": revision,
        "trace_id": args.trace_id,
        "observed_run_id": observed_run_id,
        "review_disposition": review.disposition,
        "producer_sha256": proposal_sha256(producer),
        "review_sha256": _sha256(output_dir / "review.json"),
        "selected_set_sha256": _sha256(output_dir / "selected_set.json"),
        "selected_case_ids": selected_set.selected_case_ids,
        "outcome_distribution": selected_set.outcome_distribution,
        "source_readiness": selected_set.source_readiness,
        "operational_trace": trace,
        "next_action": "acquire_selected_case_source_packets",
    }
    _write(output_dir / "readout.json", readout)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", choices=("prepare", "run", "rematerialize"), default="prepare"
    )
    parser.add_argument("--design", type=Path, default=DEFAULT_DESIGN)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--trace-id", default=TRACE_ID)
    parser.add_argument("--max-budget", type=float, default=MAX_BUDGET)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()
    if args.trace_id != TRACE_ID:
        raise ValueError(f"selection trace is frozen to {TRACE_ID}")
    if args.max_budget != MAX_BUDGET:
        raise ValueError(f"selection cap is frozen to {MAX_BUDGET}")
    if args.llm_timeout <= 0:
        raise ValueError("llm timeout must be positive")
    return args


if __name__ == "__main__":
    raise SystemExit(run(parse_args()))
