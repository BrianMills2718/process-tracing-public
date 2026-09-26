"""Tests for process-trace-driven source acquisition planning."""

from __future__ import annotations

import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from pt.bayesian import run_bayesian_update
from pt.schemas import TestingResult
from pt.source_acquisition import build_acquisition_plan, retrieve_for_plan
from pt.source_design import (
    RetrievedCandidate,
    ReviewDecision,
    build_source_design_state,
)
from test_pipeline_integration import _make_audit_stress_result, _make_source_packet


@pytest.mark.plans(3)
def test_acquisition_plan_prioritizes_unresolved_source_gaps_and_absences():
    result = _make_audit_stress_result()
    packet = _make_source_packet()

    plan = build_acquisition_plan(result, source_packet=packet)

    assert plan.case_name == "18 Brumaire"
    assert plan.targets[0].kind == "source_gap"
    assert plan.targets[0].priority_score == 96
    assert "Private planning sequence" in plan.targets[0].evidence_need
    assert "claim-scope cap" in plan.targets[0].inferential_payoff
    assert any("18 Brumaire" in query for query in plan.targets[0].search_queries)
    assert any(target.kind == "damaging_absence" for target in plan.targets)
    assert any(
        "No named conspirators with a concrete operational plan" in target.evidence_need
        for target in plan.targets
    )


@pytest.mark.plans(3)
def test_acquisition_plan_omits_resolved_source_gap():
    result = _make_audit_stress_result()
    packet = _make_source_packet()
    packet.source_gap_dispositions[0].status = "accepted_limit"

    plan = build_acquisition_plan(result, source_packet=packet)

    assert all(target.kind != "source_gap" for target in plan.targets)
    assert any(target.kind == "damaging_absence" for target in plan.targets)


@pytest.mark.plans(3)
def test_acquisition_plan_emits_action_records_with_status():
    result = _make_audit_stress_result()
    packet = _make_source_packet()

    plan = build_acquisition_plan(result, source_packet=packet)
    actions = plan.to_action_records()

    assert actions[0].action_id == actions[0].target_id
    assert actions[0].status == "proposed"
    assert actions[0].stop_rule == plan.targets[0].stop_rule
    assert actions[0].target_source_class == plan.targets[0].target_source_class


def test_tied_support_does_not_create_arbitrary_winner_targets():
    result = _make_audit_stress_result()
    result.bayesian = run_bayesian_update(
        TestingResult(evidence_likelihoods=[]), ["h1", "h2"]
    )

    plan = build_acquisition_plan(result, source_packet=_make_source_packet())

    assert all(
        target.kind not in {"sensitivity_discriminator", "driver_corroboration"}
        for target in plan.targets
    )


@pytest.mark.plans(3)
def test_review_decision_updates_gap_disposition_without_admitting_evidence():
    result = _make_audit_stress_result()
    packet = _make_source_packet()
    state = build_source_design_state(result, source_packet=packet)
    state.retrieved_candidates.append(
        RetrievedCandidate(
            candidate_id="cand_001",
            action_id=state.acquisition_actions[0].action_id,
            title="Retrospective memoir",
            retrieved_status="pending",
            note="Candidate fixture awaiting source-design review.",
        )
    )

    updated = state.record_review_decision(
        ReviewDecision(
            candidate_id="cand_001",
            action_id=state.acquisition_actions[0].action_id,
            missing_source_class=state.acquisition_actions[0].target_source_class,
            decision="reject_as_adjacent",
            rationale="Retrospective memoir improves observability but remains adjacent.",
        )
    )

    assert updated.source_gap_dispositions[0].status == "partially_mitigated"
    assert updated.source_gap_dispositions[0].relevant_source_ids == ["source_c"]
    assert updated.source_candidates == state.source_candidates
    assert updated.review_log[-1].decision == "reject_as_adjacent"


@pytest.mark.plans(3)
def test_source_acquisition_cli_writes_json_plan(tmp_path):
    result = _make_audit_stress_result()
    packet = _make_source_packet()
    result.source_packet = packet.to_summary("packet.json")
    result_path = tmp_path / "result.json"
    packet_path = tmp_path / "packet.json"
    output_path = tmp_path / "acquisition_plan.json"
    result_path.write_text(result.model_dump_json(), encoding="utf-8")
    packet_path.write_text(packet.model_dump_json(), encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            "scripts/source_acquisition_plan.py",
            str(result_path),
            "--source-packet",
            str(packet_path),
            "--output",
            str(output_path),
            "--max-targets",
            "3",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert "Targets:" in completed.stdout
    assert payload["plan"]["targets"][0]["kind"] == "source_gap"
    assert payload["plan"]["targets"][0]["target_source_class"] == (
        "Private correspondence among conspirators"
    )
    assert payload["design_state"]["iteration"] == 1
    assert payload["design_state"]["acquisition_actions"][0]["status"] == "proposed"


def test_tavily_retrieval_uses_supported_query_capabilities(monkeypatch, tmp_path):
    result = _make_audit_stress_result()
    plan = build_acquisition_plan(
        result, source_packet=_make_source_packet(), max_targets=1
    )
    observed = []

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def retrieve(self, query, **_kwargs):
            observed.append(query)
            return SimpleNamespace(records=[])

    monkeypatch.setattr(
        "open_web_retrieval.client.OpenWebRetrievalClient", FakeClient
    )
    records = retrieve_for_plan(
        plan,
        providers=["tavily"],
        top_k=2,
        queries_per_target=1,
        cache_dir=tmp_path,
    )

    assert len(records) == 1
    assert observed[0].search_depth == "basic"
    assert observed[0].result_detail == "summary"
    assert observed[0].retrieval_instruction is None
