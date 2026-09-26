#!/usr/bin/env python3
"""Prepare or execute the governed Plan 044 ten-case semantic selection."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypeVar

from pt.data_root import revolution_study_root
from pt.llm import llm_run_config
from pt.revolution_ncase_selection import (
    AGGREGATE_ADMISSION_CAP_USD,
    MODEL,
    AcceptedTenCaseSelectedSet,
    PreOutcomeSelectionMatrix,
    TenCaseSelectionContractError,
    TenCaseSelectionProposal,
    TenCaseSelectionReview,
    artifact_sha256,
    compile_outcome_relative_slots,
    compile_selected_dependence_graph,
    compile_selection_execution_plan,
    effective_ten_case_selection,
    load_ten_case_selection_design,
    materialize_ten_case_selected_set,
    outcome_join_payload,
    render_preoutcome_matrix_prompt,
    render_ten_case_selection_repair_prompt,
    render_ten_case_selection_prompt,
    run_preoutcome_matrix,
    run_ten_case_selection,
    run_ten_case_selection_repair,
    run_ten_case_selection_review,
    sha256_path,
    validate_preoutcome_matrix,
    validate_ten_case_selection,
    validate_ten_case_selection_review,
)
from pt.revolution_selection import load_case_inventory
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import StrictStudyModel
from scripts.compile_plan044_ten_case_selection import (
    DEFAULT_CASE_INVENTORY_PATH,
    DESIGN_PATH,
    compile_packet,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = revolution_study_root() / "selection/plan044_ten_case_v6"
TRACE_ID = "plan044-revolution-ten-case-selection-v6"
LLM_TIMEOUT = 900
T = TypeVar("T", bound=StrictStudyModel)


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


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
        raise RuntimeError("Plan 044 selection checkout must be clean before dispatch")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _config_sha256(runtime_manifest_sha256: str) -> str:
    return f"sha256:{runtime_manifest_sha256}"


def _checkpoint(
    output_dir: Path,
    *,
    task_id: str,
    input_sha256: str,
    prompt: str,
    artifact: StrictStudyModel,
) -> None:
    output_path = output_dir / f"{task_id}.json"
    _write(output_path, artifact)
    _write(
        output_dir / f"{task_id}_checkpoint.json",
        {
            "task_id": task_id,
            "input_sha256": input_sha256,
            "prompt_sha256": _sha256_bytes(prompt.encode("utf-8")),
            "artifact_file_sha256": sha256_path(output_path),
            "artifact_semantic_sha256": artifact_sha256(artifact),
            "model": MODEL,
        },
    )


def _load_checkpoint(
    output_dir: Path,
    *,
    task_id: str,
    input_sha256: str,
    prompt: str,
    response_model: type[T],
) -> T | None:
    output_path = output_dir / f"{task_id}.json"
    checkpoint_path = output_dir / f"{task_id}_checkpoint.json"
    if not output_path.exists() and not checkpoint_path.exists():
        return None
    if output_path.exists() != checkpoint_path.exists():
        raise TenCaseSelectionContractError(f"partial checkpoint for {task_id}")
    artifact = response_model.model_validate_json(
        output_path.read_text(encoding="utf-8")
    )
    expected = {
        "task_id": task_id,
        "input_sha256": input_sha256,
        "prompt_sha256": _sha256_bytes(prompt.encode("utf-8")),
        "artifact_file_sha256": sha256_path(output_path),
        "artifact_semantic_sha256": artifact_sha256(artifact),
        "model": MODEL,
    }
    observed = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    if observed != expected:
        raise TenCaseSelectionContractError(f"checkpoint mismatch for {task_id}")
    return artifact


def _import_matrix_checkpoint(
    source_dir: Path,
    target_dir: Path,
    *,
    input_sha256: str,
    prompt: str,
) -> PreOutcomeSelectionMatrix:
    """Import only an exact prompt/hash-valid matrix from an earlier lineage."""

    source_dir = source_dir.expanduser().resolve()
    matrix_path = source_dir / "preoutcome_matrix.json"
    checkpoint_path = source_dir / "preoutcome_matrix_checkpoint.json"
    prompt_path = source_dir / "preoutcome_matrix_prompt.txt"
    if not all(path.exists() for path in (matrix_path, checkpoint_path, prompt_path)):
        raise TenCaseSelectionContractError("resume matrix source is incomplete")
    source_prompt = prompt_path.read_text(encoding="utf-8")
    if source_prompt != prompt:
        raise TenCaseSelectionContractError("resume matrix prompt differs from current")
    matrix = PreOutcomeSelectionMatrix.model_validate_json(
        matrix_path.read_text(encoding="utf-8")
    )
    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    expected_subset = {
        "task_id": "preoutcome_matrix",
        "prompt_sha256": _sha256_bytes(prompt.encode("utf-8")),
        "artifact_file_sha256": sha256_path(matrix_path),
        "artifact_semantic_sha256": artifact_sha256(matrix),
        "model": MODEL,
    }
    if any(checkpoint.get(key) != value for key, value in expected_subset.items()):
        raise TenCaseSelectionContractError("resume matrix checkpoint mismatch")
    _checkpoint(
        target_dir,
        task_id="preoutcome_matrix",
        input_sha256=input_sha256,
        prompt=prompt,
        artifact=matrix,
    )
    _write(
        target_dir / "preoutcome_matrix_resume.json",
        {
            "source_dir": str(source_dir),
            "source_input_sha256": checkpoint.get("input_sha256"),
            "source_artifact_file_sha256": sha256_path(matrix_path),
            "source_artifact_semantic_sha256": artifact_sha256(matrix),
            "target_input_sha256": input_sha256,
            "reuse_basis": "exact_prompt_and_artifact_checkpoint_match",
        },
    )
    return matrix


def _import_candidate_checkpoint(
    source_dir: Path,
    target_dir: Path,
    *,
    input_sha256: str,
    prompt: str,
) -> TenCaseSelectionProposal:
    """Import an exact prompt/hash-valid semantic candidate without replay."""

    source_dir = source_dir.expanduser().resolve()
    artifact_path = source_dir / "ten_case_selection_candidate.json"
    checkpoint_path = source_dir / "ten_case_selection_candidate_checkpoint.json"
    prompt_path = source_dir / "ten_case_selection_prompt.txt"
    if not all(path.exists() for path in (artifact_path, checkpoint_path, prompt_path)):
        raise TenCaseSelectionContractError("resume candidate source is incomplete")
    if prompt_path.read_text(encoding="utf-8") != prompt:
        raise TenCaseSelectionContractError(
            "resume candidate prompt differs from current"
        )
    candidate = TenCaseSelectionProposal.model_validate_json(
        artifact_path.read_text(encoding="utf-8")
    )
    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    expected_subset = {
        "task_id": "ten_case_selection_candidate",
        "prompt_sha256": _sha256_bytes(prompt.encode("utf-8")),
        "artifact_file_sha256": sha256_path(artifact_path),
        "artifact_semantic_sha256": artifact_sha256(candidate),
        "model": MODEL,
    }
    if any(checkpoint.get(key) != value for key, value in expected_subset.items()):
        raise TenCaseSelectionContractError("resume candidate checkpoint mismatch")
    _checkpoint(
        target_dir,
        task_id="ten_case_selection_candidate",
        input_sha256=input_sha256,
        prompt=prompt,
        artifact=candidate,
    )
    _write(
        target_dir / "ten_case_selection_candidate_resume.json",
        {
            "source_dir": str(source_dir),
            "source_artifact_file_sha256": sha256_path(artifact_path),
            "source_artifact_semantic_sha256": artifact_sha256(candidate),
            "reuse_basis": "exact_prompt_and_artifact_checkpoint_match",
        },
    )
    return candidate


def _import_repair_from_observability(
    database_path: Path,
    *,
    trace_id: str,
    prompt: str,
    matrix: PreOutcomeSelectionMatrix,
) -> TenCaseSelectionProposal:
    """Recover one exact, prompt-bound structured response from a read-only trace."""

    database_path = database_path.expanduser().resolve()
    with sqlite3.connect(f"file:{database_path}?mode=ro", uri=True) as database:
        rows = database.execute(
            "SELECT task, model, messages, response, error FROM llm_calls "
            "WHERE trace_id = ? ORDER BY id",
            (trace_id,),
        ).fetchall()
    if len(rows) != 1:
        raise TenCaseSelectionContractError(
            "repair recovery requires exactly one observed response"
        )
    task, model, messages_json, response_json, error = rows[0]
    if task != "process_tracing.revolution_ten_case_selection_repair":
        raise TenCaseSelectionContractError("observed response task mismatch")
    if model != MODEL or error is not None:
        raise TenCaseSelectionContractError("observed repair model or error mismatch")
    messages = json.loads(messages_json)
    if (
        not isinstance(messages, list)
        or len(messages) != 2
        or messages[1].get("role") != "user"
        or messages[1].get("content") != prompt
    ):
        raise TenCaseSelectionContractError("observed repair prompt mismatch")
    repaired = TenCaseSelectionProposal.model_validate_json(response_json).model_copy(
        update={"preoutcome_matrix_sha256": artifact_sha256(matrix)}
    )
    return repaired


def _inputs(inventory_path: Path) -> tuple[Any, ...]:
    design = load_ten_case_selection_design(DESIGN_PATH)
    packet = compile_packet(case_inventory_path=inventory_path)
    cases, _ = load_case_inventory(inventory_path)
    outcomes = outcome_join_payload(packet=packet, cases=cases)
    execution_plan = compile_selection_execution_plan(
        design=design, packet=packet, cases=cases
    )
    input_contract = {
        "design_sha256": sha256_path(DESIGN_PATH),
        "finalist_packet_sha256": artifact_sha256(packet),
        "case_inventory_sha256": sha256_path(inventory_path),
        "execution_plan_sha256": artifact_sha256(execution_plan),
        "model": MODEL,
        "reasoning_effort": "medium",
        "trace_id": TRACE_ID,
    }
    input_sha256 = artifact_sha256(input_contract)
    preparation = {
        "schema_version": "plan044-ten-case-selection-run-manifest/v1",
        "lifecycle": "prepared",
        "prepared_at": datetime.now(UTC).isoformat(),
        "input_sha256": input_sha256,
        "input_contract": input_contract,
        "maximum_semantic_call_count": 4,
        "conditional_semantic_call": "selection_repair",
        "aggregate_admission_cap_usd": AGGREGATE_ADMISSION_CAP_USD,
        "paid_exposure_authorized": False,
        "selection_non_claim": (
            "The result is a purposive research design requiring source development. "
            "It is not representative, independent by default, or causal evidence."
        ),
    }
    return design, packet, cases, outcomes, execution_plan, input_sha256, preparation


def run(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.expanduser().resolve()
    values = _inputs(args.case_inventory.resolve())
    design, packet, cases, outcomes, plan, input_sha256, preparation = values
    output_dir.mkdir(parents=True, exist_ok=True)
    _write(output_dir / "manifest.json", preparation)
    _write(output_dir / "finalist_packet.json", packet)
    _write(output_dir / "execution_plan.json", plan)
    matrix_prompt = render_preoutcome_matrix_prompt(
        design=design, packet=packet, cases=cases
    )
    (output_dir / "preoutcome_matrix_prompt.txt").write_text(
        matrix_prompt, encoding="utf-8"
    )
    if args.mode == "prepare":
        print(json.dumps(preparation, indent=2, sort_keys=True))
        return 0
    if not args.authorize_paid_dispatch:
        raise ValueError("authentic selection requires --authorize-paid-dispatch")
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    preparation = {
        **preparation,
        "lifecycle": "authorized_running",
        "authorized_at": datetime.now(UTC).isoformat(),
        "paid_exposure_authorized": True,
        "revision": revision,
    }
    _write(output_dir / "manifest.json", preparation)

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import (  # type: ignore[import-untyped]
        summarize_trace,
    )

    observed_run_id: str | None = None
    matrix: PreOutcomeSelectionMatrix | None = None
    proposal: TenCaseSelectionProposal | None = None
    review: TenCaseSelectionReview | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_ten_case_selection",
            executable="scripts/run_plan044_ten_case_selection.py",
            root_trace_id=TRACE_ID,
            runtime_revision=runtime.actual_revision,
            config_sha256=_config_sha256(runtime.manifest_sha256),
            requested_model=MODEL,
            reasoning_effort="medium",
            max_budget=AGGREGATE_ADMISSION_CAP_USD,
        ) as observed:
            observed_run_id = observed.run_id
            observed.set_phase("ten_case_selection")
            with llm_run_config(
                max_budget=AGGREGATE_ADMISSION_CAP_USD,
                budget_scope_trace_id=TRACE_ID,
                reasoning_effort="medium",
                model_justification=(
                    "Luna Medium performs one design-stage matrix, one purposive "
                    "ten-case proposal, at most one deterministic-violation-guided "
                    "semantic correction, and one separate methodological audit."
                ),
                llm_timeout=LLM_TIMEOUT,
            ):
                matrix = _load_checkpoint(
                    output_dir,
                    task_id="preoutcome_matrix",
                    input_sha256=input_sha256,
                    prompt=matrix_prompt,
                    response_model=PreOutcomeSelectionMatrix,
                )
                if matrix is None and args.resume_matrix_from is not None:
                    matrix = _import_matrix_checkpoint(
                        args.resume_matrix_from,
                        output_dir,
                        input_sha256=input_sha256,
                        prompt=matrix_prompt,
                    )
                if matrix is None:
                    matrix, _ = run_preoutcome_matrix(
                        design=design,
                        packet=packet,
                        cases=cases,
                        trace_id=f"{TRACE_ID}/preoutcome_matrix",
                    )
                    _checkpoint(
                        output_dir,
                        task_id="preoutcome_matrix",
                        input_sha256=input_sha256,
                        prompt=matrix_prompt,
                        artifact=matrix,
                    )
                validate_preoutcome_matrix(matrix, design=design, packet=packet)
                selection_prompt = render_ten_case_selection_prompt(
                    design=design,
                    packet=packet,
                    matrix=matrix,
                    outcomes=outcomes,
                )
                (output_dir / "ten_case_selection_prompt.txt").write_text(
                    selection_prompt, encoding="utf-8"
                )
                candidate = _load_checkpoint(
                    output_dir,
                    task_id="ten_case_selection_candidate",
                    input_sha256=input_sha256,
                    prompt=selection_prompt,
                    response_model=TenCaseSelectionProposal,
                )
                if candidate is None and args.resume_candidate_from is not None:
                    candidate = _import_candidate_checkpoint(
                        args.resume_candidate_from,
                        output_dir,
                        input_sha256=input_sha256,
                        prompt=selection_prompt,
                    )
                if candidate is None:
                    candidate, _ = run_ten_case_selection(
                        design=design,
                        packet=packet,
                        matrix=matrix,
                        outcomes=outcomes,
                        trace_id=f"{TRACE_ID}/selection",
                    )
                    _checkpoint(
                        output_dir,
                        task_id="ten_case_selection_candidate",
                        input_sha256=input_sha256,
                        prompt=selection_prompt,
                        artifact=candidate,
                    )
                try:
                    validate_ten_case_selection(
                        candidate,
                        design=design,
                        packet=packet,
                        matrix=matrix,
                        outcomes=outcomes,
                    )
                    proposal = candidate
                except TenCaseSelectionContractError as exc:
                    violation = str(exc)
                    _write(
                        output_dir / "selection_candidate_rejection.json",
                        {
                            "candidate_sha256": artifact_sha256(candidate),
                            "deterministic_violation": violation,
                            "repair_attempt_limit": 1,
                        },
                    )
                    repair_prompt = render_ten_case_selection_repair_prompt(
                        design=design,
                        packet=packet,
                        matrix=matrix,
                        outcomes=outcomes,
                        candidate=candidate,
                        violation=violation,
                    )
                    (output_dir / "ten_case_selection_repair_prompt.txt").write_text(
                        repair_prompt, encoding="utf-8"
                    )
                    semantic_repair = _load_checkpoint(
                        output_dir,
                        task_id="selection_repair_raw",
                        input_sha256=input_sha256,
                        prompt=repair_prompt,
                        response_model=TenCaseSelectionProposal,
                    )
                    if (
                        semantic_repair is None
                        and args.resume_repair_trace_id is not None
                    ):
                        if args.observability_db is None:
                            raise ValueError(
                                "--resume-repair-trace-id requires --observability-db"
                            )
                        semantic_repair = _import_repair_from_observability(
                            args.observability_db,
                            trace_id=args.resume_repair_trace_id,
                            prompt=repair_prompt,
                            matrix=matrix,
                        )
                        _checkpoint(
                            output_dir,
                            task_id="selection_repair_raw",
                            input_sha256=input_sha256,
                            prompt=repair_prompt,
                            artifact=semantic_repair,
                        )
                        _write(
                            output_dir / "selection_repair_observability_resume.json",
                            {
                                "database_path": str(
                                    args.observability_db.expanduser().resolve()
                                ),
                                "source_trace_id": args.resume_repair_trace_id,
                                "prompt_sha256": _sha256_bytes(
                                    repair_prompt.encode("utf-8")
                                ),
                                "semantic_proposal_sha256": artifact_sha256(
                                    semantic_repair
                                ),
                                "reuse_basis": "exact_task_model_and_prompt_match",
                            },
                        )
                    if semantic_repair is None:
                        semantic_repair, _ = run_ten_case_selection_repair(
                            design=design,
                            packet=packet,
                            matrix=matrix,
                            outcomes=outcomes,
                            candidate=candidate,
                            violation=violation,
                            trace_id=f"{TRACE_ID}/selection_repair",
                        )
                        _checkpoint(
                            output_dir,
                            task_id="selection_repair_raw",
                            input_sha256=input_sha256,
                            prompt=repair_prompt,
                            artifact=semantic_repair,
                        )
                    proposal, dependence_receipt = compile_selected_dependence_graph(
                        semantic_repair,
                        matrix=matrix,
                    )
                    _write(
                        output_dir / "selection_dependence_closure.json",
                        dependence_receipt,
                    )
                    proposal, slot_receipt = compile_outcome_relative_slots(
                        proposal,
                        outcomes=outcomes,
                    )
                    _write(
                        output_dir / "selection_outcome_role_closure.json",
                        slot_receipt,
                    )
                    _write(output_dir / "selection_repair.json", proposal)
                validate_ten_case_selection(
                    proposal,
                    design=design,
                    packet=packet,
                    matrix=matrix,
                    outcomes=outcomes,
                )
                review_prompt = render_ten_case_selection_prompt(
                    design=design,
                    packet=packet,
                    matrix=matrix,
                    outcomes=outcomes,
                    reviewer=True,
                    proposal=proposal,
                )
                (output_dir / "selection_review_prompt.txt").write_text(
                    review_prompt, encoding="utf-8"
                )
                review = _load_checkpoint(
                    output_dir,
                    task_id="selection_review",
                    input_sha256=input_sha256,
                    prompt=review_prompt,
                    response_model=TenCaseSelectionReview,
                )
                if review is None:
                    review, _ = run_ten_case_selection_review(
                        design=design,
                        packet=packet,
                        matrix=matrix,
                        outcomes=outcomes,
                        proposal=proposal,
                        trace_id=f"{TRACE_ID}/review",
                    )
                    _checkpoint(
                        output_dir,
                        task_id="selection_review",
                        input_sha256=input_sha256,
                        prompt=review_prompt,
                        artifact=review,
                    )
                validate_ten_case_selection_review(
                    review,
                    proposal=proposal,
                    design=design,
                    packet=packet,
                    matrix=matrix,
                    outcomes=outcomes,
                )
    except (Exception, KeyboardInterrupt) as exc:
        _write(
            output_dir / "run_failure.json",
            {
                **preparation,
                "lifecycle": "blocked",
                "revision": revision,
                "observed_run_id": observed_run_id,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "resume_instruction": (
                    "Rerun the same command; valid checkpoints replay."
                ),
            },
        )
        raise

    assert matrix is not None and proposal is not None and review is not None
    trace = summarize_trace(TRACE_ID)
    if trace is None or observed_run_id is None:
        raise RuntimeError("completed Plan 044 selection lacks trace custody")
    _write(output_dir / "trace_summary.json", trace)
    _write(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    if review.disposition == "rejected":
        readout = {
            **preparation,
            "lifecycle": "rejected",
            "revision": revision,
            "observed_run_id": observed_run_id,
            "matrix_sha256": artifact_sha256(matrix),
            "proposal_sha256": artifact_sha256(proposal),
            "review_sha256": artifact_sha256(review),
            "next_action": "revise_selection_design_without_source_development",
        }
        _write(output_dir / "readout.json", readout)
        print(json.dumps(readout, indent=2, sort_keys=True))
        return 2
    effective_ten_case_selection(proposal, review)
    selected_set: AcceptedTenCaseSelectedSet = materialize_ten_case_selected_set(
        design=design,
        packet=packet,
        cases=cases,
        matrix=matrix,
        producer=proposal,
        review=review,
        design_sha256=sha256_path(DESIGN_PATH),
    )
    _write(output_dir / "selected_set.json", selected_set)
    readout = {
        **preparation,
        "lifecycle": "complete",
        "revision": revision,
        "observed_run_id": observed_run_id,
        "review_disposition": review.disposition,
        "matrix_sha256": artifact_sha256(matrix),
        "producer_proposal_sha256": artifact_sha256(proposal),
        "review_sha256": artifact_sha256(review),
        "selected_set_sha256": artifact_sha256(selected_set),
        "selected_case_ids": [item.case_id for item in selected_set.selected],
        "selected_case_names": [item.episode_name for item in selected_set.selected],
        "source_readiness": selected_set.source_readiness,
        "next_action": "develop_sources_for_first_new_case_cohort",
    }
    _write(output_dir / "readout.json", readout)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("prepare", "run"), default="prepare")
    parser.add_argument(
        "--case-inventory", type=Path, default=DEFAULT_CASE_INVENTORY_PATH
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--resume-matrix-from", type=Path)
    parser.add_argument("--resume-candidate-from", type=Path)
    parser.add_argument("--resume-repair-trace-id")
    parser.add_argument("--observability-db", type=Path)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()
    return args


if __name__ == "__main__":
    raise SystemExit(run(parse_args()))
