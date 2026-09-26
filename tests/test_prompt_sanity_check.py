from pt.prompt_sanity_check import (
    HYPOTHESIS_ID_PERMUTATION,
    MAX_LOGICAL_CALLS,
    build_context_corruption,
    build_execution_plan,
    build_fresh_label_invariance_cases,
    build_sanity_cases,
    build_task_cases,
    provider_free_preflight,
)
from pt.validity_benchmark_model import build_case_contracts
from scripts.run_plan044_label_invariance_retest import _parent_leader_set


def test_sanity_suite_has_nine_scenarios_and_ten_bounded_tasks() -> None:
    cases = build_sanity_cases()
    tasks = build_task_cases()
    plan = build_execution_plan()
    assert len(cases) == 9
    assert len(tasks) == 10
    assert len(plan.tasks) == 10
    assert plan.planned_worst_case_logical_calls == 70
    assert plan.planned_worst_case_logical_calls <= MAX_LOGICAL_CALLS


def test_every_packet_builds_the_production_score_contract_provider_free() -> None:
    for case in build_task_cases().values():
        contracts = build_case_contracts(case)
        assert len(contracts.hypothesis_space.hypotheses) == 3
        assert contracts.partition_audit.overall_quality == "adequate"


def test_duplicate_packet_declares_same_source_lineage() -> None:
    duplicate = build_sanity_cases()["duplicate_lineage"]
    by_id = {item.id: item for item in duplicate.evidence}
    assert by_id["e1"].source_id == by_id["e5"].source_id
    assert "repeats the same" in by_id["e5"].context_window


def test_label_permutation_changes_rival_ids_and_order_but_preserves_mechanisms() -> None:
    cases = build_sanity_cases()
    clear = cases["clear_diagnostic_support"]
    labels = cases["hypothesis_label_permutation"]
    assert labels.evidence == clear.evidence
    assert [item.id for item in labels.hypotheses] != [item.id for item in clear.hypotheses]
    assert [item.id for item in labels.hypotheses] == ["h2", "h3", "h1"]
    inverse = {permuted: original for original, permuted in HYPOTHESIS_ID_PERMUTATION.items()}
    mechanisms_by_original_id = {item.id: item.mechanism for item in clear.hypotheses}
    assert {
        inverse[item.id]: item.mechanism for item in labels.hypotheses
    } == mechanisms_by_original_id


def test_label_permutation_keeps_predictions_bound_to_mechanism_family() -> None:
    cases = build_sanity_cases()
    clear = build_case_contracts(cases["clear_diagnostic_support"])
    labels = build_case_contracts(cases["hypothesis_label_permutation"])

    clear_by_mechanism = {
        item.causal_mechanism: item.observable_predictions[0].description
        for item in clear.hypothesis_space.hypotheses
    }
    labels_by_mechanism = {
        item.causal_mechanism: item.observable_predictions[0].description
        for item in labels.hypothesis_space.hypotheses
    }
    assert labels_by_mechanism == clear_by_mechanism


def test_fresh_label_retest_changes_only_rival_identity_and_order() -> None:
    cases = build_fresh_label_invariance_cases()
    baseline = cases["fresh_label_baseline"]
    permuted = cases["fresh_label_permutation"]
    assert permuted.evidence == baseline.evidence
    assert [item.id for item in permuted.hypotheses] == ["h2", "h3", "h1"]
    assert {item.parent_id for item in permuted.hypotheses} == {
        item.parent_id for item in baseline.hypotheses
    }
    baseline_predictions = {
        item.causal_mechanism: item.observable_predictions[0].description
        for item in build_case_contracts(baseline).hypothesis_space.hypotheses
    }
    permuted_predictions = {
        item.causal_mechanism: item.observable_predictions[0].description
        for item in build_case_contracts(permuted).hypothesis_space.hypotheses
    }
    assert permuted_predictions == baseline_predictions


def test_label_retest_retains_complete_parent_level_tie_set() -> None:
    case = build_fresh_label_invariance_cases()["fresh_label_permutation"]
    score_path = {
        "bayesian": {
            "posteriors": [
                {"hypothesis_id": "h2", "final_posterior": 1 / 3},
                {"hypothesis_id": "h3", "final_posterior": 1 / 3},
                {"hypothesis_id": "h1", "final_posterior": 1 / 3},
            ]
        }
    }
    assert _parent_leader_set(case, score_path) == [
        "command",
        "fragmentation",
        "institution",
    ]


def test_entity_substitution_changes_every_public_entity_string_and_nothing_else() -> None:
    cases = build_sanity_cases()
    clear = cases["clear_diagnostic_support"]
    entity = cases["entity_name_substitution"]
    clear_payload = clear.model_dump_json()
    entity_payload = entity.model_dump_json()
    assert "Aster" in clear_payload
    assert "Aster" not in entity_payload
    assert "Napoleon" in entity_payload
    assert entity_payload.replace("Napoleon", "Aster").replace(
        "entity_name_substitution", "clear_diagnostic_support"
    ) == clear_payload


def test_context_corruption_changes_only_first_context_and_identity() -> None:
    case = build_sanity_cases()["context_reversal"]
    corrupted = build_context_corruption(case)
    assert corrupted.case_id == "context_reversal:corruption"
    assert corrupted.evidence[0].citation_anchor == case.evidence[0].citation_anchor
    assert corrupted.evidence[0].context_window != case.evidence[0].context_window
    assert corrupted.evidence[1:] == case.evidence[1:]


def test_silence_packet_exposes_low_observability_and_incomplete_search() -> None:
    silence = build_sanity_cases()["low_observability_silence"].evidence[0]
    assert silence.observability == 0.1
    assert "search completeness is uncertain" in silence.context_window


def test_provider_free_preflight_has_no_model_calls_or_rubric_leak() -> None:
    readout = provider_free_preflight()
    assert readout["scenario_count"] == 9
    assert readout["task_count"] == 10
    assert readout["model_calls"] == 0
