from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.run_plan044_full_case_canary import (
    MAX_LOGICAL_CALLS,
    MAX_SETTLED_COST_USD,
    FRANCE_CASE_ID,
    FEBRUARY_1917_CASE_ID,
    HUNGARY_CASE_ID,
    EAST_GERMANY_1953_CASE_ID,
    IRAN_CASE_ID,
    MAY_1968_CASE_ID,
    MYANMAR_CASE_ID,
    PLANNED_LOGICAL_CALLS,
    ROMANIA_CASE_ID,
    RUSSIA_1905_CASE_ID,
    VELVET_CASE_ID,
    _write_progress,
    _load_inputs,
    _load_proposal_checkpoint_imports,
    build_canary_plan,
    execution_trace_for_budget_scope,
    execute,
)
from pt.revolution_full_case import MAX_FULL_CASE_PROMPT_CHARS

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.



DATA_ROOT = Path.home() / "projects/data/process_tracing"
pytestmark = [pytest.mark.plans(44), requires_data_root]


def test_provider_free_canary_plan_binds_real_opposite_outcome_pair() -> None:
    plan = build_canary_plan(data_root=DATA_ROOT, repository_revision="a" * 40)

    assert {item.case_id for item in plan.cases} == {
        ROMANIA_CASE_ID,
        MYANMAR_CASE_ID,
    }
    assert {item.provisional_outcome for item in plan.cases} == {
        "revolutionary_transformation",
        "non_transformation",
    }
    assert plan.planned_logical_calls == PLANNED_LOGICAL_CALLS
    assert plan.maximum_logical_calls == MAX_LOGICAL_CALLS
    assert plan.maximum_logical_calls == 20
    assert plan.max_settled_cost_usd == MAX_SETTLED_COST_USD
    assert plan.single_attempt_cost_envelope_usd < MAX_SETTLED_COST_USD
    assert plan.expected_cost_estimate_usd < plan.single_attempt_cost_envelope_usd
    assert all(
        item.producer_prompt_chars < MAX_FULL_CASE_PROMPT_CHARS
        for item in plan.cases
    )
    assert plan.paid_dispatch_authorized is False


def test_provider_free_canary_plan_binds_france_hungary_inputs() -> None:
    plan = build_canary_plan(
        data_root=DATA_ROOT,
        repository_revision="b" * 40,
        cohort_id="france_hungary",
    )

    assert plan.cohort_id == "france_hungary"
    assert {item.case_id for item in plan.cases} == {
        FRANCE_CASE_ID,
        HUNGARY_CASE_ID,
    }
    assert {item.provisional_outcome for item in plan.cases} == {
        "revolutionary_transformation",
        "non_transformation",
    }
    assert all("plan044_france_hungary" in item.design_path for item in plan.cases)
    assert all("plan044_france_hungary_complete_v2" in item.source_packet_path for item in plan.cases)
    assert all(
        item.producer_prompt_chars < MAX_FULL_CASE_PROMPT_CHARS
        for item in plan.cases
    )
    assert plan.single_attempt_cost_envelope_usd < MAX_SETTLED_COST_USD


@pytest.mark.parametrize(
    ("cohort_id", "case_ids", "packet_marker"),
    [
        (
            "russia_1905_february_1917",
            {RUSSIA_1905_CASE_ID, FEBRUARY_1917_CASE_ID},
            "plan044_russia_complete_v1",
        ),
        (
            "east_germany_velvet",
            {EAST_GERMANY_1953_CASE_ID, VELVET_CASE_ID},
            "plan044_east_germany_velvet_complete_v1",
        ),
        (
            "iran_may1968_boundary",
            {IRAN_CASE_ID, MAY_1968_CASE_ID},
            "plan044_iran_may1968_complete_v2",
        ),
    ],
)
def test_provider_free_canary_plan_binds_remaining_cohort_inputs(
    cohort_id: str, case_ids: set[str], packet_marker: str
) -> None:
    plan = build_canary_plan(
        data_root=DATA_ROOT,
        repository_revision="c" * 40,
        cohort_id=cohort_id,  # type: ignore[arg-type]
    )

    assert plan.cohort_id == cohort_id
    assert {item.case_id for item in plan.cases} == case_ids
    assert {item.provisional_outcome for item in plan.cases} == {
        "revolutionary_transformation",
        "non_transformation",
    }
    assert all(packet_marker in item.source_packet_path for item in plan.cases)
    assert all(
        item.producer_prompt_chars < MAX_FULL_CASE_PROMPT_CHARS
        for item in plan.cases
    )
    assert plan.paid_dispatch_authorized is False


def test_blocked_successor_imports_completed_full_case_repair_lineage() -> None:
    predecessor = (
        DATA_ROOT
        / "revolution_study/v1/full_case_canaries/plan044_france_hungary_v28"
    )
    _, study, design, traces, packets = _load_inputs(
        DATA_ROOT, cohort_id="france_hungary"
    )

    proposals, imports = _load_proposal_checkpoint_imports(
        predecessor_dir=predecessor,
        study=study,
        design=design,
        traces=traces,
        packets=packets,
        case_ids=(FRANCE_CASE_ID, HUNGARY_CASE_ID),
    )

    assert set(proposals) == {FRANCE_CASE_ID, HUNGARY_CASE_ID}
    france = next(item for item in imports if item["case_id"] == FRANCE_CASE_ID)
    assert "full_case_repair_source_path" in france
    assert "final_full_case_audit_source_path" in france
    assert "accepted_projection_source_path" in france
    hungary = next(item for item in imports if item["case_id"] == HUNGARY_CASE_ID)
    assert "second_full_case_repair_source_path" in hungary
    assert "second_full_case_audit_source_path" in hungary


def test_successor_preserves_imported_second_round_trace_lineage() -> None:
    predecessor = (
        DATA_ROOT
        / "revolution_study/v1/full_case_canaries/plan044_east_checkpoint_bundle_v2"
    )
    _, study, design, traces, packets = _load_inputs(
        DATA_ROOT, cohort_id="east_germany_velvet"
    )

    _, imports = _load_proposal_checkpoint_imports(
        predecessor_dir=predecessor,
        study=study,
        design=design,
        traces=traces,
        packets=packets,
        case_ids=(EAST_GERMANY_1953_CASE_ID,),
    )

    predecessor_manifest = json.loads(
        (predecessor / "manifest.json").read_text(encoding="utf-8")
    )
    predecessor_east_germany = next(
        item
        for item in predecessor_manifest["checkpoint_imports"]
        if item["case_id"] == EAST_GERMANY_1953_CASE_ID
    )
    east_germany = imports[0]
    assert (
        east_germany["second_full_case_repair_trace_id"]
        == predecessor_east_germany["second_full_case_repair_trace_id"]
    )
    assert (
        east_germany["second_full_case_audit_trace_id"]
        == predecessor_east_germany["second_full_case_audit_trace_id"]
    )


def test_successor_imports_first_pass_accepted_audit_without_repair() -> None:
    predecessor = (
        DATA_ROOT
        / "revolution_study/v1/full_case_canaries/"
        "plan044_remaining_cohort_dispatch_v10/iran_may1968"
    )
    _, study, design, traces, packets = _load_inputs(
        DATA_ROOT, cohort_id="iran_may1968_boundary"
    )

    proposals, imports = _load_proposal_checkpoint_imports(
        predecessor_dir=predecessor,
        study=study,
        design=design,
        traces=traces,
        packets=packets,
        case_ids=(IRAN_CASE_ID, MAY_1968_CASE_ID),
    )

    assert set(proposals) == {IRAN_CASE_ID, MAY_1968_CASE_ID}
    may_1968 = next(item for item in imports if item["case_id"] == MAY_1968_CASE_ID)
    assert "initial_audit_source_path" in may_1968
    assert "full_case_repair_source_path" not in may_1968
    iran = next(item for item in imports if item["case_id"] == IRAN_CASE_ID)
    assert "accepted_projection_source_path" in iran


def test_execute_requires_explicit_paid_dispatch_before_artifact_access(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="requires --authorize-paid-dispatch"):
        execute(
            data_root=DATA_ROOT,
            output_dir=tmp_path / "not_prepared",
            repo_root=Path(__file__).parents[1],
            authorize_paid_dispatch=False,
        )


def test_budget_scope_can_be_a_slash_delimited_ancestor() -> None:
    scope = "plan044-full-case-canary-budget:fixture"
    execution_trace = execution_trace_for_budget_scope(
        scope, attempt_id="attempt_fixture"
    )
    case_trace = f"{execution_trace}/{ROMANIA_CASE_ID}/full-case"

    assert case_trace.startswith(f"{scope}/")
    assert "/" not in scope


def test_terminal_progress_records_completion(tmp_path: Path) -> None:
    completed = [{"case_id": ROMANIA_CASE_ID, "projection_sha256": "a" * 64}]

    _write_progress(tmp_path, status="complete", completed=completed)

    assert json.loads((tmp_path / "progress.json").read_text()) == {
        "status": "complete",
        "completed": completed,
    }
