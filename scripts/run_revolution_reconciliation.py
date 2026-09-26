#!/usr/bin/env python3
"""Prepare, run, or resume Plan 038 cross-batch identity reconciliation."""

from __future__ import annotations

import argparse
import contextvars
import hashlib
import json
import os
import subprocess
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Event
from typing import Any, TypeVar

from pt.data_root import revolution_study_root
from pt.llm import llm_run_config
from pt.revolution_corpus import load_corpus_manifest
from pt.revolution_reconciliation import (
    PROMPT_PATH,
    ReconciliationBatchSpec,
    ReconciliationContractError,
    build_identity_neighborhoods,
    candidate_identity_cards,
    effective_resolutions,
    load_effective_ledger,
    materialize_case_inventory,
    neighborhood_packets,
    reconciliation_batch_specs,
    render_reconciliation_prompt,
    run_producer,
    run_reviewer,
    sha256_json,
    validate_resolution_batch,
    validate_review_batch,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import (
    CandidateIdentityNeighborhood,
    CandidateIdentityResolutionBatch,
    CandidateIdentityReviewBatch,
    RevolutionStudyDesign,
    load_study_design,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DESIGN = REPO_ROOT / "input_text/revolution_study/study_design_v1.json"
DEFAULT_MANIFEST = REPO_ROOT / "input_text/revolution_study/corpus_v1_manifest.json"
DEFAULT_LEDGER = revolution_study_root() / "adjudication_full/plan038_slice_c_full_v1/effective_ledger.json"
DEFAULT_OUTPUT = revolution_study_root() / "reconciliation/plan038_identity_v1"
MODEL = "openrouter/openai/gpt-5.6-luna"
TRACE_ID = "plan038-revolution-identity-reconciliation-v1"
MAX_BUDGET = 2.0
CALL_RESERVATION = 0.04
WORKERS = 4
BatchResult = TypeVar("BatchResult")


@dataclass(frozen=True)
class _BatchResult:
    producer: CandidateIdentityResolutionBatch
    review: CandidateIdentityReviewBatch


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _observed_config_sha256(manifest_sha256: str) -> str:
    """Render the runtime-manifest digest for the ObservedRun contract."""

    if len(manifest_sha256) != 64:
        raise ValueError("runtime manifest digest must contain 64 hexadecimal characters")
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
        raise RuntimeError("reconciliation checkout must be clean before paid dispatch")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _selected_inputs(
    *,
    design_path: Path,
    manifest_path: Path,
    ledger_path: Path,
) -> tuple[
    RevolutionStudyDesign,
    Any,
    list[Any],
    list[str],
    list[CandidateIdentityNeighborhood],
    list[dict[str, Any]],
    list[ReconciliationBatchSpec],
]:
    design = load_study_design(design_path)
    manifest = load_corpus_manifest(manifest_path)
    proposals, rejected = load_effective_ledger(ledger_path)
    neighborhoods = build_identity_neighborhoods(manifest, proposals)
    cards = candidate_identity_cards(manifest, proposals)
    packets = neighborhood_packets(neighborhoods, cards=cards)
    specs = reconciliation_batch_specs(packets)
    return design, manifest, proposals, rejected, neighborhoods, packets, specs


def _canary_neighborhoods(
    neighborhoods: list[CandidateIdentityNeighborhood],
    packets: list[dict[str, Any]],
) -> tuple[list[CandidateIdentityNeighborhood], list[dict[str, Any]]]:
    packet_by_id = {
        item["neighborhood"]["neighborhood_id"]: item for item in packets
    }
    cross_surface = []
    multi_name = []
    for neighborhood in neighborhoods:
        packet = packet_by_id[neighborhood.neighborhood_id]
        surfaces = {
            item["discovery_surface_id"] for item in packet["candidate_cards"]
        }
        names = {
            item["reviewed_episode_name"] for item in packet["candidate_cards"]
        }
        if len(surfaces) > 1 and len(names) == 1:
            cross_surface.append(neighborhood)
        if len(names) > 1:
            multi_name.append(neighborhood)
    selected = [
        min(cross_surface, key=lambda item: item.neighborhood_id),
        min(
            multi_name,
            key=lambda item: (-len(item.candidate_ids), item.neighborhood_id),
        ),
    ]
    return selected, [packet_by_id[item.neighborhood_id] for item in selected]


def _batch_inputs(
    spec: ReconciliationBatchSpec,
    *,
    neighborhoods: list[CandidateIdentityNeighborhood],
    packets: list[dict[str, Any]],
) -> tuple[list[CandidateIdentityNeighborhood], list[dict[str, Any]]]:
    wanted = set(spec.neighborhood_ids)
    selected_neighborhoods = [
        item for item in neighborhoods if item.neighborhood_id in wanted
    ]
    selected_packets = [
        item
        for item in packets
        if item["neighborhood"]["neighborhood_id"] in wanted
    ]
    if len(selected_neighborhoods) != len(wanted) or len(selected_packets) != len(wanted):
        raise ReconciliationContractError("batch neighborhood resolution mismatch")
    return selected_neighborhoods, selected_packets


def _load_producer(
    batch_dir: Path,
    *,
    input_sha256: str,
    prompt_sha256: str,
    neighborhoods: list[CandidateIdentityNeighborhood],
) -> CandidateIdentityResolutionBatch | None:
    output = batch_dir / "producer.json"
    checkpoint = batch_dir / "producer_checkpoint.json"
    if not output.exists() and not checkpoint.exists():
        return None
    if output.exists() != checkpoint.exists():
        raise ReconciliationContractError("partial producer checkpoint")
    receipt = json.loads(checkpoint.read_text(encoding="utf-8"))
    if receipt != {
        "input_sha256": input_sha256,
        "model": MODEL,
        "output_sha256": _sha256(output),
        "prompt_sha256": prompt_sha256,
    }:
        raise ReconciliationContractError("producer checkpoint contract mismatch")
    result = CandidateIdentityResolutionBatch.model_validate_json(
        output.read_text(encoding="utf-8")
    )
    validate_resolution_batch(result, neighborhoods=neighborhoods)
    return result


def _load_review(
    batch_dir: Path,
    *,
    input_sha256: str,
    prompt_sha256: str,
    producer: CandidateIdentityResolutionBatch,
    neighborhoods: list[CandidateIdentityNeighborhood],
) -> CandidateIdentityReviewBatch | None:
    output = batch_dir / "review.json"
    checkpoint = batch_dir / "review_checkpoint.json"
    if not output.exists() and not checkpoint.exists():
        return None
    if output.exists() != checkpoint.exists():
        raise ReconciliationContractError("partial review checkpoint")
    receipt = json.loads(checkpoint.read_text(encoding="utf-8"))
    if receipt != {
        "input_sha256": input_sha256,
        "model": MODEL,
        "output_sha256": _sha256(output),
        "producer_sha256": sha256_json(producer),
        "prompt_sha256": prompt_sha256,
    }:
        raise ReconciliationContractError("review checkpoint contract mismatch")
    result = CandidateIdentityReviewBatch.model_validate_json(
        output.read_text(encoding="utf-8")
    )
    validate_review_batch(result, producer=producer, neighborhoods=neighborhoods)
    return result


def _execute_batch(
    spec: ReconciliationBatchSpec,
    *,
    design: RevolutionStudyDesign,
    neighborhoods: list[CandidateIdentityNeighborhood],
    packets: list[dict[str, Any]],
    output_dir: Path,
    input_sha256: str,
    trace_id: str,
) -> _BatchResult:
    selected_neighborhoods, selected_packets = _batch_inputs(
        spec, neighborhoods=neighborhoods, packets=packets
    )
    batch_dir = output_dir / "batches" / spec.batch_id
    producer_prompt = render_reconciliation_prompt(
        role="producer", design=design, packets=selected_packets
    )
    producer_prompt_sha256 = hashlib.sha256(producer_prompt.encode()).hexdigest()
    producer = _load_producer(
        batch_dir,
        input_sha256=input_sha256,
        prompt_sha256=producer_prompt_sha256,
        neighborhoods=selected_neighborhoods,
    )
    if producer is None:
        producer, _ = run_producer(
            design=design,
            packets=selected_packets,
            neighborhoods=selected_neighborhoods,
            trace_id=f"{trace_id}/{spec.batch_id}/producer",
            model=MODEL,
        )
        _write(batch_dir / "producer.json", producer)
        _write(
            batch_dir / "producer_checkpoint.json",
            {
                "input_sha256": input_sha256,
                "model": MODEL,
                "output_sha256": _sha256(batch_dir / "producer.json"),
                "prompt_sha256": producer_prompt_sha256,
            },
        )
    review_prompt = render_reconciliation_prompt(
        role="reviewer",
        design=design,
        packets=selected_packets,
        producer=producer,
    )
    review_prompt_sha256 = hashlib.sha256(review_prompt.encode()).hexdigest()
    review = _load_review(
        batch_dir,
        input_sha256=input_sha256,
        prompt_sha256=review_prompt_sha256,
        producer=producer,
        neighborhoods=selected_neighborhoods,
    )
    if review is None:
        review, _ = run_reviewer(
            design=design,
            packets=selected_packets,
            neighborhoods=selected_neighborhoods,
            producer=producer,
            trace_id=f"{trace_id}/{spec.batch_id}/review",
            model=MODEL,
        )
        _write(batch_dir / "review.json", review)
        _write(
            batch_dir / "review_checkpoint.json",
            {
                "input_sha256": input_sha256,
                "model": MODEL,
                "output_sha256": _sha256(batch_dir / "review.json"),
                "producer_sha256": sha256_json(producer),
                "prompt_sha256": review_prompt_sha256,
            },
        )
    return _BatchResult(producer=producer, review=review)


def _run_bounded_batches(
    specs: list[ReconciliationBatchSpec],
    *,
    workers: int,
    execute: Callable[[ReconciliationBatchSpec], BatchResult],
) -> dict[str, BatchResult]:
    if workers < 1:
        raise ValueError("workers must be positive")
    if workers == 1:
        return {item.batch_id: execute(item) for item in specs}
    results: dict[str, BatchResult] = {}
    iterator = iter(specs)
    futures: dict[Future[BatchResult], ReconciliationBatchSpec] = {}
    failed = Event()

    def guarded(spec: ReconciliationBatchSpec) -> BatchResult:
        try:
            return execute(spec)
        except BaseException:
            failed.set()
            raise

    def submit(executor: ThreadPoolExecutor) -> bool:
        if failed.is_set():
            return False
        try:
            spec = next(iterator)
        except StopIteration:
            return False
        futures[executor.submit(contextvars.copy_context().run, guarded, spec)] = spec
        return True

    with ThreadPoolExecutor(max_workers=min(workers, len(specs))) as executor:
        for _ in range(min(workers, len(specs))):
            submit(executor)
        while futures:
            done, _ = wait(tuple(futures), return_when=FIRST_COMPLETED)
            errors = [future.exception() for future in done if future.exception()]
            if errors:
                for future in futures:
                    future.cancel()
                raise errors[0]  # type: ignore[misc]
            for future in sorted(done, key=lambda item: futures[item].batch_index):
                spec = futures.pop(future)
                results[spec.batch_id] = future.result()
                submit(executor)
    return {item.batch_id: results[item.batch_id] for item in specs}


def _preparation(args: argparse.Namespace) -> tuple[Any, ...]:
    values = _selected_inputs(
        design_path=args.design.resolve(),
        manifest_path=args.manifest.resolve(),
        ledger_path=args.ledger.resolve(),
    )
    _design, manifest, proposals, rejected, neighborhoods, _packets, specs = values
    input_contract = {
        "design_sha256": _sha256(args.design.resolve()),
        "manifest_sha256": _sha256(args.manifest.resolve()),
        "effective_ledger_sha256": _sha256(args.ledger.resolve()),
        "prompt_sha256": _sha256(PROMPT_PATH),
        "neighborhoods": [item.model_dump(mode="json") for item in neighborhoods],
        "batch_specs": [item.to_dict() for item in specs],
    }
    input_sha256 = sha256_json(input_contract)
    preparation = {
        "schema_version": "revolution-identity-reconciliation-manifest/v1",
        "lifecycle": "prepared",
        "prepared_at": datetime.now(UTC).isoformat(),
        "input_sha256": input_sha256,
        "candidate_count": len(manifest.candidates),
        "effective_proposal_count": len(proposals),
        "rejected_candidate_count": len(rejected),
        "likely_episode_count": sum(item.eligibility == "likely_episode" for item in proposals),
        "identity_neighborhood_count": len(neighborhoods),
        "neighborhood_candidate_count": sum(len(item.candidate_ids) for item in neighborhoods),
        "singleton_likely_episode_count": sum(item.eligibility == "likely_episode" for item in proposals)
        - sum(len(item.candidate_ids) for item in neighborhoods),
        "semantic_batch_count": len(specs),
        "semantic_call_count": 2 * len(specs),
        "maximum_neighborhood_size": max(len(item.candidate_ids) for item in neighborhoods),
        "maximum_batch_candidates": max(item.candidate_count for item in specs),
        "maximum_batch_estimated_chars": max(item.estimated_chars for item in specs),
        "model": MODEL,
        "reasoning_effort": "medium",
        "max_budget_usd": args.max_budget,
        "per_call_reservation_usd": CALL_RESERVATION,
        "workers": args.workers,
        "semantic_non_claim": (
            "Exact reviewed names and shared non-discovery anchors create review "
            "neighborhoods only. Discovery-list co-occurrence never creates identity."
        ),
        "input_contract": input_contract,
    }
    return (*values, input_sha256, preparation)


def run(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.expanduser().resolve()
    (
        design,
        manifest,
        proposals,
        _rejected,
        neighborhoods,
        packets,
        specs,
        input_sha256,
        preparation,
    ) = _preparation(args)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write(output_dir / "manifest.json", preparation)
    _write(
        output_dir / "identity_neighborhoods.json",
        {
            "schema_version": "revolution-identity-neighborhoods/v1",
            "neighborhoods": [item.model_dump(mode="json") for item in neighborhoods],
        },
    )
    if args.mode == "prepare":
        print(json.dumps(preparation, indent=2, sort_keys=True))
        return 0
    if not args.authorize_paid_dispatch:
        raise ValueError("paid reconciliation requires --authorize-paid-dispatch")
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    if args.mode == "canary":
        selected_neighborhoods, selected_packets = _canary_neighborhoods(
            neighborhoods, packets
        )
        specs = [
            ReconciliationBatchSpec(
                batch_index=1,
                batch_id="identity_batch_0001",
                neighborhood_ids=tuple(item.neighborhood_id for item in selected_neighborhoods),
                candidate_count=sum(len(item.candidate_ids) for item in selected_neighborhoods),
                estimated_chars=sum(
                    len(json.dumps(item, ensure_ascii=False)) for item in selected_packets
                ),
            )
        ]
        neighborhoods = selected_neighborhoods
        packets = selected_packets
        trace_id = args.trace_id + "-canary"
        output_dir = output_dir / "canary"
    else:
        trace_id = args.trace_id

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import (
        summarize_trace,  # type: ignore[import-untyped]
    )

    observed_run_id: str | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_identity_reconciliation",
            executable="scripts/run_revolution_reconciliation.py",
            root_trace_id=trace_id,
            runtime_revision=runtime.actual_revision,
            config_sha256=_observed_config_sha256(runtime.manifest_sha256),
            requested_model=MODEL,
            reasoning_effort="medium",
            max_budget=args.max_budget,
        ) as observed:
            observed_run_id = observed.run_id
            observed.set_phase("cross_batch_identity_reconciliation")
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=trace_id,
                budget_scope_mode="reserved_concurrent",
                budget_reservation=CALL_RESERVATION,
                reasoning_effort="medium",
                model_justification=(
                    "Luna Medium preserves the accepted Plan 038 semantic route while "
                    "independently reconciling cross-batch episode identity."
                ),
                llm_timeout=args.llm_timeout,
            ):
                results = _run_bounded_batches(
                    specs,
                    workers=args.workers if args.mode == "full" else 1,
                    execute=lambda spec: _execute_batch(
                        spec,
                        design=design,
                        neighborhoods=neighborhoods,
                        packets=packets,
                        output_dir=output_dir,
                        input_sha256=input_sha256,
                        trace_id=trace_id,
                    ),
                )
    except (Exception, KeyboardInterrupt) as exc:
        failure = {
            **preparation,
            "lifecycle": "blocked",
            "revision": revision,
            "trace_id": trace_id,
            "observed_run_id": observed_run_id,
            "error_type": type(exc).__name__,
            "error": str(exc),
            "resume_instruction": "Rerun the same mode and trace; valid batch checkpoints replay.",
        }
        _write(output_dir / "run_failure.json", failure)
        raise

    producer = CandidateIdentityResolutionBatch(
        resolutions=[
            resolution
            for spec in specs
            for resolution in results[spec.batch_id].producer.resolutions
        ]
    )
    review = CandidateIdentityReviewBatch(
        judgments=[
            judgment
            for spec in specs
            for judgment in results[spec.batch_id].review.judgments
        ]
    )
    validate_resolution_batch(producer, neighborhoods=neighborhoods)
    validate_review_batch(review, producer=producer, neighborhoods=neighborhoods)
    effective = effective_resolutions(producer, review)
    rejected = [
        item.neighborhood_id
        for item in review.judgments
        if item.disposition == "rejected"
    ]
    _write(output_dir / "producer_ledger.json", producer)
    _write(output_dir / "review_ledger.json", review)
    _write(
        output_dir / "effective_resolutions.json",
        {
            "schema_version": "revolution-effective-identity-resolutions/v1",
            "resolutions": [item.model_dump(mode="json") for item in effective],
            "rejected_neighborhood_ids": rejected,
        },
    )
    trace = summarize_trace(trace_id)
    if trace is None or observed_run_id is None:
        raise RuntimeError("completed reconciliation lacks trace custody")
    _write(output_dir / "trace_summary.json", trace)
    _write(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    if rejected:
        readout = {
            **preparation,
            "lifecycle": "blocked",
            "trace_id": trace_id,
            "observed_run_id": observed_run_id,
            "rejected_neighborhood_ids": rejected,
            "operational_trace": trace,
            "next_action": "repair_only_rejected_identity_neighborhoods",
        }
        _write(output_dir / "readout.json", readout)
        print(json.dumps(readout, indent=2, sort_keys=True))
        return 2
    if args.mode == "full":
        inventory = materialize_case_inventory(manifest, proposals, effective)
        _write(output_dir / "case_inventory.json", inventory)
    readout = {
        **preparation,
        "lifecycle": "complete",
        "revision": revision,
        "trace_id": trace_id,
        "observed_run_id": observed_run_id,
        "review_dispositions": {
            value: sum(item.disposition == value for item in review.judgments)
            for value in ("accepted", "accepted_with_corrections", "rejected")
        },
        "producer_resolution_sha256": sha256_json(producer),
        "review_sha256": sha256_json(review),
        "effective_resolution_sha256": _sha256(output_dir / "effective_resolutions.json"),
        "case_inventory_sha256": (
            _sha256(output_dir / "case_inventory.json")
            if (output_dir / "case_inventory.json").exists()
            else None
        ),
        "operational_trace": trace,
        "next_action": (
            "select_outcome_varying_comparative_cases"
            if args.mode == "full"
            else "run_full_identity_reconciliation"
        ),
    }
    _write(output_dir / "readout.json", readout)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("prepare", "canary", "full"), default="prepare")
    parser.add_argument("--design", type=Path, default=DEFAULT_DESIGN)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--trace-id", default=TRACE_ID)
    parser.add_argument("--max-budget", type=float, default=MAX_BUDGET)
    parser.add_argument("--workers", type=int, default=WORKERS)
    parser.add_argument("--llm-timeout", type=int, default=300)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()
    if args.max_budget != MAX_BUDGET:
        raise ValueError(f"reconciliation cap is frozen to {MAX_BUDGET}")
    if args.workers != WORKERS:
        raise ValueError(f"reconciliation width is frozen to {WORKERS}")
    if args.trace_id != TRACE_ID:
        raise ValueError(f"reconciliation trace is frozen to {TRACE_ID}")
    if args.llm_timeout <= 0:
        raise ValueError("llm timeout must be positive")
    return args


if __name__ == "__main__":
    raise SystemExit(run(parse_args()))
