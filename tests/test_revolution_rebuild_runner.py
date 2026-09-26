from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from pt.revolution_rebuild_runner import execute_rebuild_plan, inspect_rebuild_run

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.
pytestmark = requires_data_root



ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "compile_rebuild_runner", ROOT / "scripts/compile_plan043_revolution_rebuild.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _adaptive_plan():
    plan = MODULE.compile_plan()
    return plan.model_copy(
        update={
            "tasks": [
                task.model_copy(
                    update={
                        "prompt_sha256": None,
                        "adaptive_prompt": True,
                        "prompt_measurement_uses_semantic_placeholders": True,
                    }
                )
                for task in plan.tasks
            ]
        }
    )


def _prompt(task, dependencies) -> str:
    return json.dumps(
        {"task_id": task.task_id, "dependencies": sorted(dependencies)},
        sort_keys=True,
    )


@pytest.mark.plans(43)
def test_provider_free_inspection_reports_only_dag_roots_ready(tmp_path: Path) -> None:
    plan = _adaptive_plan()
    receipt = inspect_rebuild_run(plan=plan, run_root=tmp_path)
    expected_ready = {task.task_id for task in plan.tasks if not task.depends_on}
    observed_ready = {
        item.task_id for item in receipt.task_receipts if item.status == "ready"
    }
    assert observed_ready == expected_ready
    assert receipt.paid_dispatch_authorized is False


@pytest.mark.plans(43)
def test_executor_requires_explicit_paid_dispatch_authorization(tmp_path: Path) -> None:
    with pytest.raises(PermissionError, match="explicit authorization"):
        execute_rebuild_plan(
            plan=_adaptive_plan(),
            run_root=tmp_path,
            render_prompt=_prompt,
            dispatch=lambda task, prompt, call_id: b"{}",
            dispatch_kind="paid",
            authorize_paid_dispatch=False,
        )


@pytest.mark.plans(43)
def test_fixture_dispatch_executes_then_resumes_all_51_tasks(tmp_path: Path) -> None:
    plan = _adaptive_plan()
    calls: list[str] = []

    def dispatch(task, prompt, logical_call_id) -> bytes:
        calls.append(task.task_id)
        return json.dumps(
            {
                "task_id": task.task_id,
                "logical_call_id": logical_call_id,
                "prompt": prompt,
            },
            sort_keys=True,
        ).encode()

    first = execute_rebuild_plan(
        plan=plan,
        run_root=tmp_path,
        render_prompt=_prompt,
        dispatch=dispatch,
        dispatch_kind="fixture",
        authorize_paid_dispatch=False,
    )
    assert len(calls) == 51
    assert {item.status for item in first.task_receipts} == {"executed"}

    calls.clear()
    second = execute_rebuild_plan(
        plan=plan,
        run_root=tmp_path,
        render_prompt=_prompt,
        dispatch=dispatch,
        dispatch_kind="fixture",
        authorize_paid_dispatch=False,
    )
    assert calls == []
    assert {item.status for item in second.task_receipts} == {"resumed"}


@pytest.mark.plans(43)
def test_resume_rejects_tampered_dependency_artifact(tmp_path: Path) -> None:
    plan = _adaptive_plan()
    execute_rebuild_plan(
        plan=plan,
        run_root=tmp_path,
        render_prompt=_prompt,
        dispatch=lambda task, prompt, call_id: json.dumps(
            {"task_id": task.task_id}
        ).encode(),
        dispatch_kind="fixture",
        authorize_paid_dispatch=False,
    )
    root = next(task for task in plan.tasks if not task.depends_on)
    (tmp_path / root.output_path).write_text('{"tampered":true}')
    with pytest.raises(ValueError, match="artifact_file_sha256"):
        execute_rebuild_plan(
            plan=plan,
            run_root=tmp_path,
            render_prompt=_prompt,
            dispatch=lambda task, prompt, call_id: b"{}",
            dispatch_kind="fixture",
            authorize_paid_dispatch=False,
        )
