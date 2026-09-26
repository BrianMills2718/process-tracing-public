"""Governed, resumable execution for the frozen revolution rebuild DAG.

The engine is deliberately stage-agnostic.  Stage adapters own prompt rendering,
structured validation, and materialization; this module owns dispatch admission,
ordered execution, durable artifacts, and exact resume lineage.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal

from pydantic import Field

from pt.revolution_rebuild_plan import (
    MAX_RENDERED_PROMPT_CHARS,
    RebuildCheckpoint,
    RebuildTask,
    RevolutionRebuildExecutionPlan,
    execution_plan_sha256,
    validate_rebuild_checkpoint,
)
from pt.schemas_study import StrictStudyModel


DispatchMode = Literal["prepare", "execute"]
DispatchKind = Literal["fixture", "paid"]
PromptRenderer = Callable[[RebuildTask, Mapping[str, bytes]], str]
TaskDispatcher = Callable[[RebuildTask, str, str], bytes]
ArtifactValidator = Callable[[RebuildTask, bytes], str]


class RebuildTaskReceipt(StrictStudyModel):
    task_id: str
    status: Literal["ready", "blocked", "resumed", "executed"]
    dependency_task_ids: list[str]
    artifact_semantic_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )


class RebuildRunReceipt(StrictStudyModel):
    schema_version: Literal["plan043-revolution-rebuild-run-receipt/v1"]
    mode: DispatchMode
    execution_plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    root_trace_id: str
    aggregate_admission_cap_usd: float
    paid_dispatch_authorized: bool
    task_receipts: list[RebuildTaskReceipt]


def json_artifact_semantic_sha256(task: RebuildTask, artifact_bytes: bytes) -> str:
    """Validate JSON syntax and return a whitespace-insensitive artifact hash."""

    del task
    try:
        value = json.loads(artifact_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("rebuild task returned invalid JSON") from exc
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(canonical).hexdigest()


def _artifact_paths(root: Path, task: RebuildTask) -> tuple[Path, Path]:
    artifact = root / task.output_path
    checkpoint = root / task.checkpoint_path
    for path in (artifact, checkpoint):
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"rebuild path escapes run root: {path}")
    return artifact, checkpoint


def _dependency_bytes(
    root: Path, task: RebuildTask, tasks_by_id: Mapping[str, RebuildTask]
) -> dict[str, bytes]:
    values: dict[str, bytes] = {}
    for dependency_id in task.depends_on:
        dependency_path, _ = _artifact_paths(root, tasks_by_id[dependency_id])
        if not dependency_path.is_file():
            raise ValueError(
                f"missing dependency artifact: {task.task_id}.{dependency_id}"
            )
        values[dependency_id] = dependency_path.read_bytes()
    return values


def inspect_rebuild_run(
    *, plan: RevolutionRebuildExecutionPlan, run_root: Path
) -> RebuildRunReceipt:
    """Inspect provider-free readiness without rendering prompts or dispatching."""

    tasks_by_id = {item.task_id: item for item in plan.tasks}
    available: set[str] = set()
    receipts: list[RebuildTaskReceipt] = []
    for task in plan.tasks:
        artifact_path, checkpoint_path = _artifact_paths(run_root, task)
        complete = artifact_path.is_file() and checkpoint_path.is_file()
        status: Literal["ready", "blocked", "resumed", "executed"]
        if complete:
            available.add(task.task_id)
            status = "resumed"
        elif set(task.depends_on) <= available:
            status = "ready"
        else:
            status = "blocked"
        receipts.append(
            RebuildTaskReceipt(
                task_id=task.task_id,
                status=status,
                dependency_task_ids=list(task.depends_on),
            )
        )
    return RebuildRunReceipt(
        schema_version="plan043-revolution-rebuild-run-receipt/v1",
        mode="prepare",
        execution_plan_sha256=execution_plan_sha256(plan),
        root_trace_id=plan.trace_id,
        aggregate_admission_cap_usd=plan.aggregate_admission_cap_usd,
        paid_dispatch_authorized=False,
        task_receipts=receipts,
    )


def execute_rebuild_plan(
    *,
    plan: RevolutionRebuildExecutionPlan,
    run_root: Path,
    render_prompt: PromptRenderer,
    dispatch: TaskDispatcher,
    dispatch_kind: DispatchKind,
    authorize_paid_dispatch: bool,
    artifact_validator: ArtifactValidator = json_artifact_semantic_sha256,
) -> RebuildRunReceipt:
    """Execute or resume every task, refusing any unbound or unauthorized call."""

    if dispatch_kind == "paid" and not authorize_paid_dispatch:
        raise PermissionError("paid rebuild dispatch requires explicit authorization")
    if dispatch_kind == "fixture" and authorize_paid_dispatch:
        raise ValueError("fixture dispatch cannot claim paid authorization")
    run_root.mkdir(parents=True, exist_ok=True)
    tasks_by_id = {item.task_id: item for item in plan.tasks}
    plan_sha = execution_plan_sha256(plan)
    receipts: list[RebuildTaskReceipt] = []

    for task in plan.tasks:
        dependencies = _dependency_bytes(run_root, task, tasks_by_id)
        dependency_hashes = {
            key: hashlib.sha256(value).hexdigest() for key, value in dependencies.items()
        }
        prompt = render_prompt(task, dependencies)
        if not prompt.strip():
            raise ValueError(f"rendered prompt is blank: {task.task_id}")
        if len(prompt) > MAX_RENDERED_PROMPT_CHARS:
            raise ValueError(
                f"rendered prompt exceeds bound: {task.task_id} "
                f"({len(prompt)} > {MAX_RENDERED_PROMPT_CHARS})"
            )
        if task.prompt_sha256 is not None and hashlib.sha256(
            prompt.encode()
        ).hexdigest() != task.prompt_sha256:
            raise ValueError(f"frozen prompt drift: {task.task_id}")

        artifact_path, checkpoint_path = _artifact_paths(run_root, task)
        if artifact_path.is_file() != checkpoint_path.is_file():
            raise ValueError(f"partial rebuild checkpoint: {task.task_id}")
        if artifact_path.is_file():
            artifact_bytes = artifact_path.read_bytes()
            semantic_sha = artifact_validator(task, artifact_bytes)
            checkpoint = RebuildCheckpoint.model_validate_json(
                checkpoint_path.read_text()
            )
            validate_rebuild_checkpoint(
                checkpoint,
                plan=plan,
                task=task,
                artifact_bytes=artifact_bytes,
                artifact_semantic_sha256=semantic_sha,
                dependency_artifact_sha256s=dependency_hashes,
                rendered_prompt=prompt,
            )
            status: Literal["resumed", "executed"] = "resumed"
        else:
            logical_call_id = f"{plan.trace_id}:{task.ordinal:02d}:{task.task_id}"
            artifact_bytes = dispatch(task, prompt, logical_call_id)
            semantic_sha = artifact_validator(task, artifact_bytes)
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(artifact_bytes)
            checkpoint = RebuildCheckpoint(
                schema_version="plan043-revolution-rebuild-checkpoint/v1",
                task_id=task.task_id,
                task_ordinal=task.ordinal,
                execution_plan_sha256=plan_sha,
                dependency_artifact_sha256s=dependency_hashes,
                prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                prompt_file_sha256=task.prompt_file_sha256,
                response_schema_sha256=task.response_schema_sha256,
                model=plan.model,
                reasoning_effort=plan.reasoning_effort,
                artifact_file_sha256=hashlib.sha256(artifact_bytes).hexdigest(),
                artifact_semantic_sha256=semantic_sha,
                root_trace_id=plan.trace_id,
                logical_call_id=logical_call_id,
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint.model_dump(mode="json"), indent=2) + "\n"
            )
            status = "executed"
        receipts.append(
            RebuildTaskReceipt(
                task_id=task.task_id,
                status=status,
                dependency_task_ids=list(task.depends_on),
                artifact_semantic_sha256=semantic_sha,
            )
        )

    return RebuildRunReceipt(
        schema_version="plan043-revolution-rebuild-run-receipt/v1",
        mode="execute",
        execution_plan_sha256=plan_sha,
        root_trace_id=plan.trace_id,
        aggregate_admission_cap_usd=plan.aggregate_admission_cap_usd,
        paid_dispatch_authorized=(dispatch_kind == "paid"),
        task_receipts=receipts,
    )
