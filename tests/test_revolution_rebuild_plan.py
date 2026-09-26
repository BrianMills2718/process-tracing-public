from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from pt.revolution_rebuild_plan import (
    RebuildCheckpoint,
    execution_plan_sha256,
    validate_rebuild_checkpoint,
)
from pt.revolution_source_development import sha256_json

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
    "compile_rebuild", ROOT / "scripts/compile_plan043_revolution_rebuild.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.mark.plans(43)
def test_authentic_retained_custody_compiles_bounded_51_task_dag() -> None:
    plan = MODULE.compile_plan()
    assert len(plan.retained_source_custody) == 6
    assert len(plan.tasks) == 51
    assert plan.retained_anchor_counts == {
        "case_10ab0a304e6c740a3a19": 168,
        "case_0dd48cb9920ee1627483": 213,
    }
    counts = {}
    for task in plan.tasks:
        counts[task.stage] = counts.get(task.stage, 0) + 1
    assert counts == {
        "source_anchor_review": 20,
        "source_assessment_reconciliation": 6,
        "source_pair_review": 1,
        "source_packet_review": 1,
        "design_proposal": 1,
        "design_audit": 1,
        "candidate_screening": 16,
        "case_trace": 2,
        "terminal_audit": 1,
        "dependence_plan": 2,
    }
    assert plan.aggregate_admission_cap_usd == 3.5
    assert plan.budget_status == "frozen_unexposed"
    assert plan.base_cost_bound_usd * plan.contingency_multiplier < 3.5
    assert plan.conservative_input_token_bound == 6_092_302
    assert plan.maximum_output_token_bound == 622_000
    assert plan.paid_exposure_authorized is False
    screening = [item for item in plan.tasks if item.stage == "candidate_screening"]
    assessments = [item for item in plan.tasks if item.stage == "source_anchor_review"]
    assert all(item.prompt_sha256 and not item.adaptive_prompt for item in assessments)
    assert all(item.prompt_sha256 is None and item.prompt_characters for item in screening)
    assert all(item.prompt_characters < 180_000 for item in screening)
    assert all(item.prompt_measurement_uses_semantic_placeholders for item in screening)
    assert all(item.prompt_file_sha256 for item in plan.tasks)
    assert all(item.response_schema_sha256 for item in plan.tasks)
    assert "execution_plan_sha256" in plan.checkpoint_required_fields
    assert "dependency_artifact_sha256s" in plan.checkpoint_required_fields


def test_plan_rejects_forward_dependency() -> None:
    plan = MODULE.compile_plan()
    payload = plan.model_dump(mode="json")
    payload["tasks"][0]["depends_on"] = [payload["tasks"][-1]["task_id"]]
    with pytest.raises(ValueError, match="forward dependency"):
        type(plan).model_validate(payload)


def test_checkpoint_replay_binds_plan_prompt_schema_dependencies_and_artifact() -> None:
    plan = MODULE.compile_plan()
    task = plan.tasks[0]
    prompt = "exact retained assessment prompt"
    artifact = b'{"answer":"bounded"}\n'
    semantic_sha = sha256_json({"answer": "bounded"})
    checkpoint = RebuildCheckpoint(
        schema_version="plan043-revolution-rebuild-checkpoint/v1",
        task_id=task.task_id,
        task_ordinal=task.ordinal,
        execution_plan_sha256=execution_plan_sha256(plan),
        dependency_artifact_sha256s={},
        prompt_sha256=__import__("hashlib").sha256(prompt.encode()).hexdigest(),
        prompt_file_sha256=task.prompt_file_sha256,
        response_schema_sha256=task.response_schema_sha256,
        model=plan.model,
        reasoning_effort=plan.reasoning_effort,
        artifact_file_sha256=__import__("hashlib").sha256(artifact).hexdigest(),
        artifact_semantic_sha256=semantic_sha,
        root_trace_id=plan.trace_id,
        logical_call_id="assessment-ro-security-cohesion",
    )
    validate_rebuild_checkpoint(
        checkpoint,
        plan=plan,
        task=task,
        artifact_bytes=artifact,
        artifact_semantic_sha256=semantic_sha,
        dependency_artifact_sha256s={},
        rendered_prompt=prompt,
    )
    with pytest.raises(ValueError, match="artifact_file_sha256"):
        validate_rebuild_checkpoint(
            checkpoint,
            plan=plan,
            task=task,
            artifact_bytes=artifact + b" ",
            artifact_semantic_sha256=semantic_sha,
            dependency_artifact_sha256s={},
            rendered_prompt=prompt,
        )
