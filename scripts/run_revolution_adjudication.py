#!/usr/bin/env python3
"""Run or resume Plan 038 revolution-candidate adjudication."""

from __future__ import annotations

import argparse
import contextvars
import hashlib
import json
import os
import subprocess
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from decimal import Decimal
from datetime import UTC, datetime
from pathlib import Path
from threading import Event, Lock
from typing import Any, Callable, TypeVar

from pt.llm import DEFAULT_MODEL, llm_run_config
from pt.revolution_adjudication import (
    PROMPT_PATH,
    AdjudicationContractError,
    AdjudicationBatchSpec,
    LocalCustodyError,
    TransportPolicy,
    build_candidate_packets,
    build_canary_packets,
    canary_quality,
    cost_projection,
    effective_proposals,
    full_corpus_batch_specs,
    full_corpus_partition,
    global_candidate_linkage_graph,
    render_adjudication_prompt,
    run_producer,
    run_reviewer,
    selections_for_batch,
    select_canary_candidates,
    sha256_json,
    validate_producer_batch,
    validate_review_batch,
)
from pt.revolution_corpus import load_corpus_manifest
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import (
    CandidateAdjudicationBatch,
    CandidateReviewBatch,
    RevolutionCorpusManifest,
    RevolutionStudyDesign,
    load_study_design,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DESIGN = REPO_ROOT / "input_text/revolution_study/study_design_v1.json"
DEFAULT_MANIFEST = REPO_ROOT / "input_text/revolution_study/corpus_v1_manifest.json"
FULL_LINEAGE_BUDGET_TEXT = "8.36304534375"
FULL_MAX_BUDGET_TEXT = "11.00"
FULL_MAX_BUDGET_USD = float(FULL_MAX_BUDGET_TEXT)
FULL_TRACE_ID = "plan038-revolution-adjudication-full-v1"
FULL_MODEL = "openrouter/openai/gpt-5.6-luna"
FULL_DESIGN_SHA256 = "bcf5a90aaad7edff1ccb99bdc1b59602f4a49ba10f0c5af5f57110f3184e7b27"
FULL_MANIFEST_SHA256 = "784c2a0aa08847bda0cc5d04212bd0541f10ef0bd5e1ff4de97eede9a1e9acd2"
FULL_PROMPT_SHA256 = "26c0b80cd680dca0ea5605e205a5e09f2f8fafec55a3893dc31f4a201840176f"
FULL_DEFAULT_WORKERS = 4
FULL_CALL_RESERVATION_TEXT = "0.0317383125"
FULL_CALL_RESERVATION_USD = float(FULL_CALL_RESERVATION_TEXT)

BatchResult = TypeVar("BatchResult")


@dataclass(frozen=True)
class _FullBatchResult:
    """One batch's replayed or newly checkpointed semantic result."""

    producer: CandidateAdjudicationBatch
    review: CandidateReviewBatch
    packet_limitations: Counter[str]


def default_data_root() -> Path:
    root = Path(
        os.environ.get(
            "PT_DATA_ROOT",
            str(Path.home() / "projects/data/process_tracing"),
        )
    )
    return root.expanduser().resolve() / "revolution_study/v1"


def default_output_dir() -> Path:
    return default_data_root() / "adjudication_canary/plan038_slice_c_v1"


def default_full_output_dir() -> Path:
    return default_data_root() / "adjudication_full/plan038_slice_c_full_v1"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def _load_checkpointed_producer(
    *,
    output_dir: Path,
    input_sha256: str,
    prompt_sha256: str,
    selections: Any,
    packets: Any,
    model: str,
    permit_batch_overlaps: bool = True,
) -> CandidateAdjudicationBatch | None:
    output_path = output_dir / "producer.json"
    checkpoint_path = output_dir / "producer_checkpoint.json"
    if not output_path.exists() and not checkpoint_path.exists():
        return None
    if output_path.exists() != checkpoint_path.exists():
        raise LocalCustodyError("partial producer checkpoint; refusing repair")
    try:
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LocalCustodyError("cannot replay producer checkpoint metadata") from exc
    expected = {
        "input_sha256": input_sha256,
        "prompt_sha256": prompt_sha256,
        "model": model,
    }
    if any(checkpoint.get(key) != value for key, value in expected.items()):
        raise LocalCustodyError("producer checkpoint contract mismatch")
    if checkpoint.get("output_sha256") != _sha256(output_path):
        raise LocalCustodyError("producer checkpoint output hash mismatch")
    try:
        result = CandidateAdjudicationBatch.model_validate_json(
            output_path.read_text(encoding="utf-8")
        )
        validate_producer_batch(
            result,
            selections=selections,
            packets=packets,
            permit_batch_overlaps=permit_batch_overlaps,
        )
    except (OSError, ValueError) as exc:
        raise LocalCustodyError("stored producer checkpoint is not replayable") from exc
    return result


def _load_checkpointed_review(
    *,
    output_dir: Path,
    input_sha256: str,
    prompt_sha256: str,
    producer: CandidateAdjudicationBatch,
    selections: Any,
    packets: Any,
    model: str,
    permit_batch_overlaps: bool = True,
) -> CandidateReviewBatch | None:
    output_path = output_dir / "review.json"
    checkpoint_path = output_dir / "review_checkpoint.json"
    if not output_path.exists() and not checkpoint_path.exists():
        return None
    if output_path.exists() != checkpoint_path.exists():
        raise LocalCustodyError("partial reviewer checkpoint; refusing repair")
    try:
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LocalCustodyError("cannot replay review checkpoint metadata") from exc
    expected = {
        "input_sha256": input_sha256,
        "prompt_sha256": prompt_sha256,
        "producer_sha256": sha256_json(producer),
        "model": model,
    }
    if any(checkpoint.get(key) != value for key, value in expected.items()):
        raise LocalCustodyError("review checkpoint contract mismatch")
    if checkpoint.get("output_sha256") != _sha256(output_path):
        raise LocalCustodyError("review checkpoint output hash mismatch")
    try:
        result = CandidateReviewBatch.model_validate_json(
            output_path.read_text(encoding="utf-8")
        )
        validate_review_batch(
            result,
            producer=producer,
            selections=selections,
            packets=packets,
            permit_batch_overlaps=permit_batch_overlaps,
        )
    except (OSError, ValueError) as exc:
        raise LocalCustodyError("stored review checkpoint is not replayable") from exc
    return result


def _require_clean_checkout() -> str:
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise RuntimeError("adjudication checkout must be clean before paid dispatch")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _failure_category(exc: BaseException) -> str:
    """Classify the deepest observed failure without hiding an unknown class."""

    chain: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and current not in chain:
        chain.append(current)
        current = current.__cause__ or current.__context__
    names = {item.__class__.__name__ for item in chain}
    if any(isinstance(item, LocalCustodyError) for item in chain):
        return "local_custody"
    if names & {
        "LLMBudgetExceededError",
        "LLMBudgetReservationOverrunError",
        "LLMQuotaExhaustedError",
    }:
        return "quota"
    if names & {
        "LLMModelNotFoundError",
        "DeprecatedModelError",
        "LLMCapabilityError",
        "LLMNoCompatibleRouteError",
        "LLMConfigurationError",
    }:
        return "route"
    if names & {
        "ValidationError",
        "SchemaError",
        "StructuredRawArtifactError",
        "InstructorRetryException",
        "JSONDecodeError",
    }:
        return "schema"
    if names & {
        "LLMEmptyResponseError",
        "LLMContentFilterError",
        "TruncatedOutputError",
        "LengthFinishReasonError",
    }:
        return "payload"
    if names & {
        "TimeoutError",
        "ConnectionError",
        "ConnectError",
        "ReadTimeout",
        "RemoteProtocolError",
        "APIConnectionError",
        "APITimeoutError",
        "LLMLogicalDeadlineError",
    }:
        return "transport"
    if names & {
        "LLMAuthError",
        "LLMRateLimitError",
        "LLMTransientError",
        "InternalServerError",
        "BadGatewayError",
        "ServiceUnavailableError",
    }:
        return "provider"
    if any(isinstance(item, AdjudicationContractError) for item in chain):
        return "semantic_contract"
    return "unclassified"


def _progress_payload(
    *,
    input_sha256: str,
    specs: list[AdjudicationBatchSpec],
    producer_completed: set[str],
    review_completed: set[str],
    lifecycle: str,
    active_batch_id: str | None = None,
    active_stage: str | None = None,
    active_batches: dict[str, str] | None = None,
) -> dict[str, Any]:
    if active_batches is None:
        normalized_active = (
            {active_batch_id: active_stage}
            if active_batch_id is not None and active_stage is not None
            else {}
        )
    else:
        normalized_active = dict(active_batches)
    if len(normalized_active) == 1:
        legacy_batch_id, legacy_stage = next(iter(normalized_active.items()))
    else:
        legacy_batch_id = None
        legacy_stage = None
    next_batch_id: str | None = None
    next_stage: str | None = None
    for spec in specs:
        if spec.batch_id not in producer_completed:
            next_batch_id, next_stage = spec.batch_id, "producer"
            break
        if spec.batch_id not in review_completed:
            next_batch_id, next_stage = spec.batch_id, "independent_review"
            break
    reviewed_candidates = sum(
        len(spec.candidate_ids)
        for spec in specs
        if spec.batch_id in review_completed
    )
    return {
        "schema_version": "revolution-adjudication-progress/v2",
        "lifecycle": lifecycle,
        "updated_at": datetime.now(UTC).isoformat(),
        "input_sha256": input_sha256,
        "total_batches": len(specs),
        "total_candidates": sum(len(item.candidate_ids) for item in specs),
        "producer_batches_completed": len(producer_completed),
        "review_batches_completed": len(review_completed),
        "reviewed_candidates_completed": reviewed_candidates,
        "remaining_candidates": sum(len(item.candidate_ids) for item in specs)
        - reviewed_candidates,
        "active_batch_id": legacy_batch_id,
        "active_stage": legacy_stage,
        "active_batches": [
            {"batch_id": batch_id, "stage": stage}
            for batch_id, stage in sorted(normalized_active.items())
        ],
        "next_batch_id": next_batch_id,
        "next_stage": next_stage,
    }


def _run_bounded_batches(
    specs: list[AdjudicationBatchSpec],
    *,
    workers: int,
    execute: Callable[[AdjudicationBatchSpec], BatchResult],
) -> dict[str, BatchResult]:
    """Run a sliding window without submitting more work after a failure."""

    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise ValueError("workers must be a positive integer")
    if not specs:
        return {}
    if workers == 1:
        return {spec.batch_id: execute(spec) for spec in specs}

    results: dict[str, BatchResult] = {}
    spec_iterator = iter(specs)
    futures: dict[Future[BatchResult], AdjudicationBatchSpec] = {}
    failure_observed = Event()

    def guarded_execute(spec: AdjudicationBatchSpec) -> BatchResult:
        try:
            return execute(spec)
        except BaseException:
            failure_observed.set()
            raise

    def submit_one(executor: ThreadPoolExecutor) -> bool:
        if failure_observed.is_set():
            return False
        try:
            spec = next(spec_iterator)
        except StopIteration:
            return False
        context = contextvars.copy_context()
        future = executor.submit(context.run, guarded_execute, spec)
        futures[future] = spec
        return True

    with ThreadPoolExecutor(
        max_workers=min(workers, len(specs)),
        thread_name_prefix="revolution-adjudication",
    ) as executor:
        for _ in range(min(workers, len(specs))):
            submit_one(executor)
        while futures:
            done, _ = wait(tuple(futures), return_when=FIRST_COMPLETED)
            failures = sorted(
                (
                    (futures[future], future.exception())
                    for future in done
                    if future.exception() is not None
                ),
                key=lambda item: item[0].batch_index,
            )
            if failures:
                for future in futures:
                    if future not in done:
                        future.cancel()
                error = failures[0][1]
                assert error is not None
                raise error
            completed = sorted(done, key=lambda future: futures[future].batch_index)
            for future in completed:
                spec = futures.pop(future)
                results[spec.batch_id] = future.result()
            for _ in completed:
                submit_one(executor)

    return {spec.batch_id: results[spec.batch_id] for spec in specs}


def _execute_full_batch(
    spec: AdjudicationBatchSpec,
    *,
    design: RevolutionStudyDesign,
    corpus: RevolutionCorpusManifest,
    data_root: Path,
    policy: TransportPolicy,
    output_dir: Path,
    input_sha256: str,
    trace_id: str,
    model: str,
    stage_callback: Callable[
        [str, str | None, CandidateAdjudicationBatch | None, CandidateReviewBatch | None],
        None,
    ],
) -> _FullBatchResult:
    """Execute one producer/reviewer pair with exclusive batch checkpoint custody."""

    stage_callback(spec.batch_id, "producer", None, None)
    selections = selections_for_batch(spec, manifest=corpus)
    packets = build_candidate_packets(
        selections,
        manifest=corpus,
        data_root=data_root,
        policy=policy,
    )
    limitations: Counter[str] = Counter()
    for packet in packets:
        if packet["omitted_linked_source_ids"]:
            limitations["candidates_with_omitted_sources"] += 1
        if any(item["truncated"] for item in packet["source_material"]):
            limitations["candidates_with_truncated_sources"] += 1
    _, batch_input_sha256 = _batch_input_contract(
        run_input_sha256=input_sha256,
        spec=spec,
        packets=packets,
    )
    batch_dir = output_dir / "batches" / spec.batch_id
    producer_prompt = render_adjudication_prompt(
        role="producer",
        design=design,
        packets=packets,
        permit_batch_overlaps=False,
    )
    producer_prompt_sha256 = hashlib.sha256(
        producer_prompt.encode("utf-8")
    ).hexdigest()
    producer = _load_checkpointed_producer(
        output_dir=batch_dir,
        input_sha256=batch_input_sha256,
        prompt_sha256=producer_prompt_sha256,
        selections=selections,
        packets=packets,
        model=model,
        permit_batch_overlaps=False,
    )
    if producer is None:
        producer, _ = run_producer(
            design=design,
            packets=packets,
            selections=selections,
            trace_id=f"{trace_id}/{spec.batch_id}/producer",
            model=model,
            permit_batch_overlaps=False,
        )
        _write(batch_dir / "producer.json", producer)
        _write(
            batch_dir / "producer_checkpoint.json",
            {
                "input_sha256": batch_input_sha256,
                "prompt_sha256": producer_prompt_sha256,
                "output_sha256": _sha256(batch_dir / "producer.json"),
                "model": model,
                "trace_id": f"{trace_id}/{spec.batch_id}/producer",
            },
        )
    stage_callback(spec.batch_id, "independent_review", producer, None)

    review_prompt = render_adjudication_prompt(
        role="reviewer",
        design=design,
        packets=packets,
        producer=producer,
        permit_batch_overlaps=False,
    )
    review_prompt_sha256 = hashlib.sha256(
        review_prompt.encode("utf-8")
    ).hexdigest()
    review = _load_checkpointed_review(
        output_dir=batch_dir,
        input_sha256=batch_input_sha256,
        prompt_sha256=review_prompt_sha256,
        producer=producer,
        selections=selections,
        packets=packets,
        model=model,
        permit_batch_overlaps=False,
    )
    if review is None:
        review, _ = run_reviewer(
            design=design,
            packets=packets,
            selections=selections,
            producer=producer,
            trace_id=f"{trace_id}/{spec.batch_id}/independent-review",
            model=model,
            permit_batch_overlaps=False,
        )
        _write(batch_dir / "review.json", review)
        _write(
            batch_dir / "review_checkpoint.json",
            {
                "input_sha256": batch_input_sha256,
                "prompt_sha256": review_prompt_sha256,
                "producer_sha256": sha256_json(producer),
                "output_sha256": _sha256(batch_dir / "review.json"),
                "model": model,
                "trace_id": f"{trace_id}/{spec.batch_id}/independent-review",
            },
        )
    stage_callback(spec.batch_id, None, producer, review)
    return _FullBatchResult(
        producer=producer,
        review=review,
        packet_limitations=limitations,
    )


def _batch_input_contract(
    *,
    run_input_sha256: str,
    spec: AdjudicationBatchSpec,
    packets: list[dict[str, Any]],
) -> tuple[dict[str, Any], str]:
    contract = {
        "run_input_sha256": run_input_sha256,
        "batch_spec": spec.to_dict(),
        "packets_sha256": sha256_json(packets),
    }
    return contract, sha256_json(contract)


def _validate_full_resume_manifest(
    *,
    output_dir: Path,
    input_sha256: str,
    trace_id: str,
) -> dict[str, Any]:
    manifest_path = output_dir / "manifest.json"
    if not manifest_path.is_file():
        raise LocalCustodyError("resume directory lacks its full-run manifest")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LocalCustodyError("cannot replay full-run manifest") from exc
    if manifest.get("input_sha256") != input_sha256:
        raise LocalCustodyError("full-run resume input contract mismatch")
    if manifest.get("trace_id") != trace_id:
        raise LocalCustodyError("full-run resume trace mismatch")
    if manifest.get("lifecycle") == "complete":
        raise LocalCustodyError("full run is already complete and cannot be resumed")
    return manifest


def _aggregate_full_results(
    *,
    output_dir: Path,
    input_sha256: str,
    specs: list[AdjudicationBatchSpec],
    producers: dict[str, CandidateAdjudicationBatch],
    reviews: dict[str, CandidateReviewBatch],
    linkage_sha256: str,
    trace: dict[str, Any],
    route: dict[str, Any],
    packet_limitations: Counter[str],
) -> dict[str, Any]:
    expected_order = [
        candidate_id for spec in specs for candidate_id in spec.candidate_ids
    ]
    proposals_by_id = {
        item.candidate_id: item
        for spec in specs
        for item in producers[spec.batch_id].proposals
    }
    judgments_by_id = {
        item.candidate_id: item
        for spec in specs
        for item in reviews[spec.batch_id].judgments
    }
    if set(proposals_by_id) != set(expected_order):
        raise AdjudicationContractError("aggregate producer coverage mismatch")
    if set(judgments_by_id) != set(expected_order):
        raise AdjudicationContractError("aggregate review coverage mismatch")
    producer_ledger = CandidateAdjudicationBatch(
        proposals=[proposals_by_id[item] for item in expected_order]
    )
    review_ledger = CandidateReviewBatch(
        judgments=[judgments_by_id[item] for item in expected_order]
    )
    effective = effective_proposals(producer_ledger, review_ledger)
    effective_by_id = {item.candidate_id: item for item in effective}
    effective_ordered = [
        effective_by_id[item] for item in expected_order if item in effective_by_id
    ]
    _write(output_dir / "producer_ledger.json", producer_ledger)
    _write(output_dir / "review_ledger.json", review_ledger)
    _write(
        output_dir / "effective_ledger.json",
        {
            "schema_version": "revolution-effective-adjudication-ledger/v1",
            "proposals": [item.model_dump(mode="json") for item in effective_ordered],
            "rejected_candidate_ids": [
                item for item in expected_order if item not in effective_by_id
            ],
        },
    )
    eligibility = Counter(item.eligibility for item in effective_ordered)
    outcomes = Counter(
        item.proposed_outcome
        for item in effective_ordered
        if item.proposed_outcome is not None
    )
    dispositions = Counter(item.disposition for item in review_ledger.judgments)
    readout = {
        "schema_version": "revolution-adjudication-full-readout/v1",
        "lifecycle": "complete",
        "input_sha256": input_sha256,
        "candidate_count": len(expected_order),
        "producer_batch_count": len(producers),
        "review_batch_count": len(reviews),
        "producer_ledger_sha256": sha256_json(producer_ledger),
        "review_ledger_sha256": sha256_json(review_ledger),
        "effective_ledger_sha256": _sha256(output_dir / "effective_ledger.json"),
        "eligibility_distribution": dict(sorted(eligibility.items())),
        "outcome_distribution": dict(sorted(outcomes.items())),
        "review_disposition_distribution": dict(sorted(dispositions.items())),
        "source_transport_limitations": dict(sorted(packet_limitations.items())),
        "candidate_linkage_graph_sha256": linkage_sha256,
        "semantic_non_claim": (
            "This output is candidate triage plus a structural reconciliation "
            "agenda. It is not a final CaseDefinition inventory and does not merge, "
            "split, include, or select comparative cases."
        ),
        "route": route,
        "operational_trace": trace,
        "next_action": "source_bound_cross_cluster_semantic_reconciliation",
    }
    _write(output_dir / "readout.json", readout)
    return readout


def _run_full(args: argparse.Namespace) -> int:
    design_path = args.design.resolve()
    manifest_path = args.manifest.resolve()
    data_root = args.data_root.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    if args.model != FULL_MODEL or args.reasoning_effort.lower() != "medium":
        raise ValueError("Plan 038 full triage is frozen to Luna at Medium")
    if args.trace_id != FULL_TRACE_ID:
        raise ValueError(f"full triage trace is frozen to {FULL_TRACE_ID}")
    if Decimal(str(args.max_budget)) != Decimal(FULL_MAX_BUDGET_TEXT):
        raise ValueError(
            f"full triage admission cap is frozen to {FULL_MAX_BUDGET_TEXT} USD"
        )
    if args.llm_timeout <= 0:
        raise ValueError("timeout must be positive")
    if args.workers != FULL_DEFAULT_WORKERS:
        raise ValueError(
            f"full triage workers are frozen to {FULL_DEFAULT_WORKERS}"
        )
    if args.max_batches_this_run is not None and args.max_batches_this_run <= 0:
        raise ValueError("max_batches_this_run must be positive")
    if not args.prepare_only and not args.authorize_paid_dispatch:
        raise ValueError(
            "full triage requires --authorize-paid-dispatch after explicit approval"
        )
    if args.resume and not output_dir.exists():
        raise LocalCustodyError("resume requested but full-run directory does not exist")
    if output_dir.exists() and not (args.resume or args.prepare_only):
        raise ValueError("output directory already exists; pass --resume to continue")

    design = load_study_design(design_path)
    corpus = load_corpus_manifest(manifest_path)
    design_sha256 = _sha256(design_path)
    manifest_sha256 = _sha256(manifest_path)
    prompt_sha256 = _sha256(PROMPT_PATH)
    if design_sha256 != FULL_DESIGN_SHA256:
        raise LocalCustodyError("frozen full-run study design digest drift")
    if manifest_sha256 != FULL_MANIFEST_SHA256:
        raise LocalCustodyError("frozen full-run corpus manifest digest drift")
    if prompt_sha256 != FULL_PROMPT_SHA256:
        raise LocalCustodyError("frozen full-run prompt digest drift")
    if design_sha256 != corpus.study_design_sha256:
        raise LocalCustodyError("corpus/design hash mismatch")
    policy = TransportPolicy()
    specs = full_corpus_batch_specs(corpus, policy=policy)
    partition = full_corpus_partition(corpus, policy=policy)
    if partition["partition_sha256"] != (
        "a309e5889334d2cd9d7a6405f61f2426218fc4085efd57765e56ac7e03903a3e"
    ):
        raise LocalCustodyError("accepted full partition digest drift")
    batch_specs_sha256 = sha256_json([item.to_dict() for item in specs])
    linkage = global_candidate_linkage_graph(
        corpus,
        batches=specs,
        partition_sha256=partition["partition_sha256"],
    )
    linkage_sha256 = sha256_json(linkage)
    input_contract = {
        "manifest_sha256": manifest_sha256,
        "manifest_aggregate_sha256": corpus.aggregate_sha256,
        "study_design_sha256": corpus.study_design_sha256,
        "prompt_sha256": prompt_sha256,
        "transport_policy": policy.__dict__,
        "partition_sha256": partition["partition_sha256"],
        "batch_specs_sha256": batch_specs_sha256,
        "candidate_linkage_graph_sha256": linkage_sha256,
        "model": args.model,
        "reasoning_effort": "medium",
        # Retained in the frozen lineage identity so already accepted checkpoints
        # survive a monotonic operational-cap increase. New designs should keep
        # admission policy outside semantic/checkpoint identity from the outset.
        "max_budget_usd": FULL_LINEAGE_BUDGET_TEXT,
        "parallel_execution": {
            "workers": args.workers,
            "budget_scope_mode": "reserved_concurrent",
            "per_call_reservation_usd": FULL_CALL_RESERVATION_TEXT,
        },
    }
    input_sha256 = sha256_json(input_contract)
    preparation = {
        "schema_version": "revolution-adjudication-full/v1",
        "lifecycle": "draft",
        "prepared_at": datetime.now(UTC).isoformat(),
        "input_contract": input_contract,
        "input_sha256": input_sha256,
        "trace_id": args.trace_id,
        "llm_timeout_seconds": args.llm_timeout,
        "admission_cap_usd": str(Decimal(str(args.max_budget))),
        "max_batches_this_run": args.max_batches_this_run,
        "full_corpus_partition": partition,
        "batch_specs": [item.to_dict() for item in specs],
        "candidate_linkage_summary": {
            "graph_sha256": linkage_sha256,
            "cluster_count": len(linkage.clusters),
            "cross_batch_cluster_count": linkage.cross_batch_cluster_count,
            "linked_candidate_count": linkage.linked_candidate_count,
            "semantic_non_claim": linkage.semantic_non_claim,
        },
        "authorization": "prepare_only_does_not_dispatch",
    }
    if args.prepare_only:
        print(json.dumps(preparation, indent=2, sort_keys=True))
        return 0

    prior_manifest: dict[str, Any] | None = None
    if args.resume:
        prior_manifest = _validate_full_resume_manifest(
            output_dir=output_dir,
            input_sha256=input_sha256,
            trace_id=args.trace_id,
        )
        prior_cap = Decimal(
            str(
                prior_manifest.get("admission_cap_usd")
                or prior_manifest.get("input_contract", {}).get("max_budget_usd")
            )
        )
        if Decimal(str(args.max_budget)) < prior_cap:
            raise LocalCustodyError("full-run admission cap cannot decrease on resume")

    admission_history = (
        list(prior_manifest.get("admission_history_usd", []))
        if prior_manifest is not None
        else []
    )
    if prior_manifest is not None and not admission_history:
        admission_history.append(
            str(
                prior_manifest.get("admission_cap_usd")
                or prior_manifest.get("input_contract", {}).get("max_budget_usd")
            )
        )
    current_cap_text = str(Decimal(str(args.max_budget)))
    if not admission_history or admission_history[-1] != current_cap_text:
        admission_history.append(current_cap_text)
    preparation["admission_history_usd"] = admission_history

    repo_commit = _require_clean_checkout()
    binding = validate_llm_client_runtime()
    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    if runtime_revision != binding.actual_revision:
        raise RuntimeError("launcher runtime revision does not match validated import")
    if config_sha256 != f"sha256:{binding.manifest_sha256}":
        raise RuntimeError("launcher config digest does not match validated manifest")
    preparation.update(
        {
            "repo_commit": repo_commit,
            "runtime_binding": binding.model_dump(mode="json"),
            "authorization": "frozen_full_admission_contract",
        }
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    _write(output_dir / "manifest.json", preparation)
    _write(output_dir / "candidate_linkage_graph.json", linkage)

    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    from llm_client import ObservedRun, get_observed_run
    from llm_client.observability import raise_budget_scope_max_budget
    from llm_client.observability.query import summarize_trace

    budget_scope_raise: dict[str, Any] | None = None
    if args.resume and Decimal(str(args.max_budget)) > Decimal(
        FULL_LINEAGE_BUDGET_TEXT
    ):
        snapshot = raise_budget_scope_max_budget(
            scope_trace_id=args.trace_id,
            expected_max_budget=float(FULL_LINEAGE_BUDGET_TEXT),
            new_max_budget=args.max_budget,
        )
        budget_scope_raise = {
            "expected_previous_max_budget_usd": FULL_LINEAGE_BUDGET_TEXT,
            "new_max_budget_usd": str(Decimal(str(args.max_budget))),
            "settled_microusd": snapshot.settled_microusd,
            "active_reserved_microusd": snapshot.active_reserved_microusd,
            "available_microusd": snapshot.available_microusd,
        }
        preparation["budget_scope_raise"] = budget_scope_raise
        _write(output_dir / "manifest.json", preparation)

    observed_run_id: str | None = None
    producers: dict[str, CandidateAdjudicationBatch] = {}
    reviews: dict[str, CandidateReviewBatch] = {}
    producer_completed: set[str] = set()
    review_completed: set[str] = set()
    packet_limitations: Counter[str] = Counter()
    active_batches: dict[str, str] = {}
    state_lock = Lock()

    def record_stage(
        batch_id: str,
        stage: str | None,
        producer: CandidateAdjudicationBatch | None,
        review: CandidateReviewBatch | None,
    ) -> None:
        """Serialize shared progress while batch workers own distinct checkpoints."""

        with state_lock:
            if producer is not None:
                producers[batch_id] = producer
                producer_completed.add(batch_id)
            if review is not None:
                reviews[batch_id] = review
                review_completed.add(batch_id)
            if stage is None:
                active_batches.pop(batch_id, None)
            else:
                active_batches[batch_id] = stage
            _write(
                output_dir / "progress.json",
                _progress_payload(
                    input_sha256=input_sha256,
                    specs=specs,
                    producer_completed=producer_completed,
                    review_completed=review_completed,
                    lifecycle="running",
                    active_batches=active_batches,
                ),
            )

    scheduled_specs = (
        specs[: args.max_batches_this_run]
        if args.max_batches_this_run is not None
        else specs
    )
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_adjudication_full",
            executable="scripts/run_revolution_adjudication.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime_revision,
            config_sha256=config_sha256,
            requested_model=args.model,
            reasoning_effort="medium",
            max_budget=args.max_budget,
        ) as observed:
            observed_run_id = observed.run_id
            preparation["observed_run_id"] = observed_run_id
            _write(output_dir / "manifest.json", preparation)
            observed.set_phase("parallel_batch_adjudication")
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=args.trace_id,
                budget_scope_mode="reserved_concurrent",
                budget_reservation=FULL_CALL_RESERVATION_USD,
                reasoning_effort="medium",
                model_justification=(
                    "Luna Medium is the accepted Plan 038 route for source-bounded "
                    "candidate triage and independent review."
                ),
                llm_timeout=args.llm_timeout,
            ):
                batch_results = _run_bounded_batches(
                    scheduled_specs,
                    workers=args.workers,
                    execute=lambda spec: _execute_full_batch(
                        spec,
                        design=design,
                        corpus=corpus,
                        data_root=data_root,
                        policy=policy,
                        output_dir=output_dir,
                        input_sha256=input_sha256,
                        trace_id=args.trace_id,
                        model=args.model,
                        stage_callback=record_stage,
                    ),
                )
                for result in batch_results.values():
                    packet_limitations.update(result.packet_limitations)
    except (Exception, KeyboardInterrupt) as exc:
        category = _failure_category(exc)
        lifecycle = "budget_stopped" if category == "quota" else "failed"
        progress = _progress_payload(
            input_sha256=input_sha256,
            specs=specs,
            producer_completed=producer_completed,
            review_completed=review_completed,
            lifecycle=lifecycle,
            active_batches=active_batches,
        )
        _write(output_dir / "progress.json", progress)
        failure: dict[str, Any] = {
            **progress,
            "observed_run_id": observed_run_id,
            "failure_category": category,
            "error_type": exc.__class__.__name__,
            "root_error_type": (
                exc.__cause__.__class__.__name__ if exc.__cause__ else None
            ),
            "error": str(exc),
            "resume_instruction": (
                "Rerun with --mode full --resume using the same trace, route, and "
                "frozen cap after resolving the recorded failure. Accepted "
                "checkpoints will be replayed, not overwritten."
            ),
        }
        if observed_run_id:
            try:
                _write(output_dir / "observed_run.json", get_observed_run(observed_run_id))
                trace = summarize_trace(args.trace_id)
                if trace is not None:
                    _write(output_dir / "trace_summary.json", trace)
                    failure["operational_trace"] = trace
            except Exception as diagnostic_exc:
                failure["diagnostic_capture_error"] = str(diagnostic_exc)
        _write(output_dir / "run_failure.json", failure)
        if category == "quota":
            print(json.dumps(failure, indent=2, sort_keys=True))
            return 3
        raise

    if observed_run_id is None:
        raise RuntimeError("full triage completed without observed-run custody")
    trace = summarize_trace(args.trace_id)
    if trace is None:
        raise RuntimeError("completed full triage has no trace summary")
    _write(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    _write(output_dir / "trace_summary.json", trace)
    route = {
        "requested_model": args.model,
        "reasoning_effort": "medium",
        "trace_id": args.trace_id,
        "observed_run_id": observed_run_id,
        "max_budget_usd": str(Decimal(str(args.max_budget))),
        "workers": args.workers,
        "budget_scope_mode": "reserved_concurrent",
        "per_call_reservation_usd": FULL_CALL_RESERVATION_TEXT,
        "budget_scope_raise": budget_scope_raise,
    }
    if len(review_completed) < len(specs):
        progress = _progress_payload(
            input_sha256=input_sha256,
            specs=specs,
            producer_completed=producer_completed,
            review_completed=review_completed,
            lifecycle="paused",
        )
        partial_readout = {
            "schema_version": "revolution-adjudication-partial-readout/v1",
            "lifecycle": "paused",
            "input_sha256": input_sha256,
            "progress": progress,
            "route": route,
            "operational_trace": trace,
            "resume_instruction": (
                "Rerun with --mode full --resume using the same trace, route, "
                "frozen cap, and worker width. Accepted checkpoints will be replayed."
            ),
        }
        _write(output_dir / "progress.json", progress)
        _write(output_dir / "partial_readout.json", partial_readout)
        preparation["lifecycle"] = "paused"
        preparation["paused_at"] = datetime.now(UTC).isoformat()
        preparation["partial_readout_sha256"] = _sha256(
            output_dir / "partial_readout.json"
        )
        _write(output_dir / "manifest.json", preparation)
        print(json.dumps(partial_readout, indent=2, sort_keys=True))
        return 0
    readout = _aggregate_full_results(
        output_dir=output_dir,
        input_sha256=input_sha256,
        specs=specs,
        producers=producers,
        reviews=reviews,
        linkage_sha256=linkage_sha256,
        trace=trace,
        route=route,
        packet_limitations=packet_limitations,
    )
    _write(
        output_dir / "progress.json",
        _progress_payload(
            input_sha256=input_sha256,
            specs=specs,
            producer_completed=producer_completed,
            review_completed=review_completed,
            lifecycle="complete",
        ),
    )
    preparation["lifecycle"] = "complete"
    preparation["completed_at"] = datetime.now(UTC).isoformat()
    preparation["readout_sha256"] = _sha256(output_dir / "readout.json")
    _write(output_dir / "manifest.json", preparation)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("canary", "full"), default="canary")
    parser.add_argument("--design", type=Path, default=DEFAULT_DESIGN)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--data-root", type=Path, default=default_data_root())
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--trace-id")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--max-budget", type=float)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument(
        "--workers",
        type=int,
        help=(
            "Full-mode worker width. The accepted Plan 038 execution is frozen "
            f"to {FULL_DEFAULT_WORKERS}; canary mode uses one worker."
        ),
    )
    parser.add_argument(
        "--max-batches-this-run",
        type=int,
        help=(
            "Full mode only: checkpoint at most this many batch pairs, publish a "
            "paused partial readout, and resume later with the same frozen contract."
        ),
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--authorize-paid-dispatch",
        action="store_true",
        help=(
            "Required for non-prepare full mode; confirms explicit approval of the "
            "frozen aggregate admission ceiling."
        ),
    )
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="Validate and print the canary/partition plan without an LLM call.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.workers is None:
        args.workers = FULL_DEFAULT_WORKERS if args.mode == "full" else 1
    if args.output_dir is None:
        args.output_dir = (
            default_full_output_dir() if args.mode == "full" else default_output_dir()
        )
    if args.trace_id is None:
        args.trace_id = (
            FULL_TRACE_ID
            if args.mode == "full"
            else "plan038-revolution-adjudication-canary-v1"
        )
    if args.max_budget is None:
        args.max_budget = FULL_MAX_BUDGET_USD if args.mode == "full" else 1.0
    if args.mode == "full":
        return _run_full(args)
    design_path = args.design.resolve()
    manifest_path = args.manifest.resolve()
    data_root = args.data_root.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    if args.model != DEFAULT_MODEL or args.reasoning_effort.lower() != "medium":
        raise ValueError("Plan 038 canary is frozen to default Luna at Medium reasoning")
    if args.workers != 1 or args.max_batches_this_run is not None:
        raise ValueError(
            "canary mode uses one worker and does not accept max_batches_this_run"
        )
    if args.max_budget <= 0 or args.llm_timeout <= 0:
        raise ValueError("budget and timeout must be positive")
    if output_dir.exists() and not (args.resume or args.prepare_only):
        raise ValueError("output directory already exists; pass --resume to continue")

    design = load_study_design(design_path)
    corpus = load_corpus_manifest(manifest_path)
    if _sha256(design_path) != corpus.study_design_sha256:
        raise AdjudicationContractError("corpus/design hash mismatch")
    policy = TransportPolicy()
    selections = select_canary_candidates(corpus)
    packets = build_canary_packets(
        selections,
        manifest=corpus,
        data_root=data_root,
        policy=policy,
    )
    partition = full_corpus_partition(corpus, policy=policy)
    input_contract = {
        "manifest_sha256": _sha256(manifest_path),
        "manifest_aggregate_sha256": corpus.aggregate_sha256,
        "study_design_sha256": corpus.study_design_sha256,
        "prompt_sha256": _sha256(PROMPT_PATH),
        "transport_policy": policy.__dict__,
        "selected": [
            {
                "candidate_id": item.candidate.candidate_id,
                "strata": list(item.strata),
            }
            for item in selections
        ],
        "packets_sha256": sha256_json(packets),
    }
    input_sha256 = sha256_json(input_contract)
    producer_prompt = render_adjudication_prompt(
        role="producer", design=design, packets=packets
    )
    producer_prompt_sha256 = hashlib.sha256(
        producer_prompt.encode("utf-8")
    ).hexdigest()
    preparation = {
        "schema_version": "revolution-adjudication-canary/v1",
        "lifecycle": "draft",
        "prepared_at": datetime.now(UTC).isoformat(),
        "input_contract": input_contract,
        "input_sha256": input_sha256,
        "model": args.model,
        "reasoning_effort": "medium",
        "max_budget_usd": args.max_budget,
        "llm_timeout_seconds": args.llm_timeout,
        "trace_id": args.trace_id,
        "canary_candidate_count": len(selections),
        "producer_prompt_chars": len(producer_prompt),
        "full_corpus_partition": partition,
    }
    if args.prepare_only:
        print(json.dumps(preparation, indent=2, sort_keys=True))
        return 0

    repo_commit = _require_clean_checkout()
    binding = validate_llm_client_runtime()
    runtime_revision = os.getenv("PT_LLM_CLIENT_RUNTIME_REVISION")
    config_sha256 = os.getenv("PT_LLM_CLIENT_CONFIG_SHA256")
    if runtime_revision != binding.actual_revision:
        raise RuntimeError("launcher runtime revision does not match validated import")
    if config_sha256 != f"sha256:{binding.manifest_sha256}":
        raise RuntimeError("launcher config digest does not match validated manifest")
    preparation["repo_commit"] = repo_commit
    preparation["runtime_binding"] = binding.model_dump(mode="json")
    output_dir.mkdir(parents=True, exist_ok=True)
    _write(output_dir / "manifest.json", preparation)

    os.environ["LLM_CLIENT_REQUIRE_OBSERVED_RUN"] = "1"
    from llm_client import ObservedRun, get_observed_run
    from llm_client.observability.query import summarize_trace

    observed_run_id: str | None = None
    producer: CandidateAdjudicationBatch | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_adjudication_canary",
            executable="scripts/run_revolution_adjudication.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime_revision,
            config_sha256=config_sha256,
            requested_model=args.model,
            reasoning_effort="medium",
            max_budget=args.max_budget,
        ) as observed:
            observed_run_id = observed.run_id
            preparation["observed_run_id"] = observed_run_id
            _write(output_dir / "manifest.json", preparation)
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=args.trace_id,
                reasoning_effort="medium",
                model_justification=(
                    "Luna Medium is the frozen Plan 038 route for source-bounded "
                    "candidate adjudication and independent review."
                ),
                llm_timeout=args.llm_timeout,
            ):
                producer = _load_checkpointed_producer(
                    output_dir=output_dir,
                    input_sha256=input_sha256,
                    prompt_sha256=producer_prompt_sha256,
                    selections=selections,
                    packets=packets,
                    model=args.model,
                )
                if producer is None:
                    observed.set_phase("producer")
                    producer, _ = run_producer(
                        design=design,
                        packets=packets,
                        selections=selections,
                        trace_id=f"{args.trace_id}/producer",
                        model=args.model,
                    )
                    _write(output_dir / "producer.json", producer)
                    _write(
                        output_dir / "producer_checkpoint.json",
                        {
                            "input_sha256": input_sha256,
                            "prompt_sha256": producer_prompt_sha256,
                            "output_sha256": _sha256(output_dir / "producer.json"),
                            "model": args.model,
                            "trace_id": f"{args.trace_id}/producer",
                        },
                    )

                review_prompt = render_adjudication_prompt(
                    role="reviewer",
                    design=design,
                    packets=packets,
                    producer=producer,
                )
                review_prompt_sha256 = hashlib.sha256(
                    review_prompt.encode("utf-8")
                ).hexdigest()
                review = _load_checkpointed_review(
                    output_dir=output_dir,
                    input_sha256=input_sha256,
                    prompt_sha256=review_prompt_sha256,
                    producer=producer,
                    selections=selections,
                    packets=packets,
                    model=args.model,
                )
                if review is None:
                    observed.set_phase("independent_review")
                    review, _ = run_reviewer(
                        design=design,
                        packets=packets,
                        selections=selections,
                        producer=producer,
                        trace_id=f"{args.trace_id}/independent-review",
                        model=args.model,
                    )
                    _write(output_dir / "review.json", review)
                    _write(
                        output_dir / "review_checkpoint.json",
                        {
                            "input_sha256": input_sha256,
                            "prompt_sha256": review_prompt_sha256,
                            "producer_sha256": sha256_json(producer),
                            "output_sha256": _sha256(output_dir / "review.json"),
                            "model": args.model,
                            "trace_id": f"{args.trace_id}/independent-review",
                        },
                    )
    except (Exception, KeyboardInterrupt) as exc:
        failure: dict[str, Any] = {
            "observed_run_id": observed_run_id,
            "producer_checkpointed": producer is not None,
            "error_type": exc.__class__.__name__,
            "error": str(exc),
        }
        if observed_run_id:
            try:
                _write(
                    output_dir / "observed_run.json",
                    get_observed_run(observed_run_id),
                )
                trace = summarize_trace(args.trace_id)
                if trace is not None:
                    _write(output_dir / "trace_summary.json", trace)
            except Exception as diagnostic_exc:
                failure["diagnostic_capture_error"] = str(diagnostic_exc)
        _write(output_dir / "run_failure.json", failure)
        raise

    if observed_run_id is None or producer is None:
        raise RuntimeError("canary completed without run or producer custody")
    review = CandidateReviewBatch.model_validate_json(
        (output_dir / "review.json").read_text(encoding="utf-8")
    )
    trace = summarize_trace(args.trace_id)
    if trace is None:
        raise RuntimeError("completed canary has no trace summary")
    observed_record = get_observed_run(observed_run_id)
    _write(output_dir / "observed_run.json", observed_record)
    _write(output_dir / "trace_summary.json", trace)
    quality = canary_quality(
        selections=selections,
        producer=producer,
        review=review,
    )
    projection = cost_projection(
        trace_summary=trace,
        canary_candidate_count=len(selections),
        partition=partition,
        policy=policy,
    )
    readout = {
        "schema_version": "revolution-adjudication-canary-readout/v1",
        "lifecycle": quality["status"],
        "input_sha256": input_sha256,
        "producer_sha256": sha256_json(producer),
        "review_sha256": sha256_json(review),
        "quality": quality,
        "full_corpus_partition": partition,
        "cost_projection": projection,
        "route": {
            "requested_model": args.model,
            "reasoning_effort": "medium",
            "trace_id": args.trace_id,
            "observed_run_id": observed_run_id,
        },
        "operational_trace": trace,
        "next_action": (
            "review_canary_before_full_corpus_admission"
            if quality["status"] == "accepted"
            else "declare_and_run_a_new_structural_canary_slice"
        ),
    }
    _write(output_dir / "readout.json", readout)
    preparation["lifecycle"] = quality["status"]
    preparation["completed_at"] = datetime.now(UTC).isoformat()
    preparation["readout_sha256"] = _sha256(output_dir / "readout.json")
    _write(output_dir / "manifest.json", preparation)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0 if quality["status"] == "accepted" else 2


if __name__ == "__main__":
    raise SystemExit(main())
