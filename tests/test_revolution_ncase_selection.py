from __future__ import annotations

import importlib.util
from pathlib import Path

import litellm
import pytest

from revolution_corpus import requires_revolution_corpus

from pt.revolution_ncase_selection import (
    AGGREGATE_ADMISSION_CAP_USD,
    CaseDependenceEdge,
    EligibilityCriterionAssessment,
    FocusedComparisonBlock,
    HypothesisPartitionSensitivity,
    INPUT_COST_PER_TOKEN_USD,
    OUTPUT_COST_PER_TOKEN_USD,
    PreOutcomeCaseAssessment,
    PreOutcomeDimensionAssessment,
    PreOutcomeFinalistPacket,
    PreOutcomeSelectionMatrix,
    ReserveAssignment,
    SelectionAuditFinding,
    SelectionSlotAssignment,
    TenCaseSelectionContractError,
    TenCaseSelectionDesign,
    TenCaseSelectionProposal,
    TenCaseSelectionReview,
    artifact_sha256,
    assert_preoutcome_payload_shape,
    compile_outcome_relative_slots,
    compile_selected_dependence_graph,
    compile_selection_execution_plan,
    load_ten_case_selection_design,
    materialize_ten_case_selected_set,
    outcome_join_payload,
    preoutcome_selector_payload,
    render_preoutcome_matrix_prompt,
    render_ten_case_selection_repair_prompt,
    render_ten_case_selection_prompt,
    validate_preoutcome_matrix,
    validate_reference_status_language,
    validate_ten_case_selection,
)
from pt.revolution_selection import load_case_inventory


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "compile_plan044", ROOT / "scripts/compile_plan044_ten_case_selection.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.mark.plans(44)
@requires_revolution_corpus
def test_provider_free_packet_has_twenty_exact_outcome_field_blinded_cases() -> None:
    packet = MODULE.compile_packet()
    assert len(packet.candidates) == 20
    assert len({item.case_id for item in packet.candidates}) == 20
    distinct_sources = {
        source_id for item in packet.candidates for source_id in item.source_ids
    }
    assert len(distinct_sources) >= 20
    assert {item.episode_name for item in packet.candidates} >= {
        "French Revolution",
        "February Revolution",
        "Iranian Revolution",
        "People Power Revolution",
        "Romanian Revolution",
        "Paris Commune",
        "Russian Revolution of 1905",
        "Hungarian Revolution of 1956",
        "8888 Uprising",
        "1989 Tiananmen Square protests and massacre",
    }
    serialized = packet.model_dump(mode="json")
    candidate_keys = set(serialized["candidates"][0])
    assert candidate_keys == {
        "selection_ref",
        "case_id",
        "episode_name",
        "temporal_start",
        "temporal_end",
        "source_ids",
    }
    assert artifact_sha256(packet) == artifact_sha256(serialized)


def test_frozen_design_declares_roles_replacements_and_bounded_claims() -> None:
    design = load_ten_case_selection_design(MODULE.DESIGN_PATH)
    assert design.target_case_count == 10
    assert design.finalist_case_count == 20
    assert len(design.theoretical_slots) == 10
    assert design.target_outcome_distribution.model_dump() == {
        "revolutionary_transformation": 5,
        "non_transformation": 5,
    }
    assert len(design.replacement_rules) >= 4
    assert len(design.mandatory_review_rejections) >= 6
    assert "calibration is not a release criterion" in design.mvp_validation_scope


@requires_revolution_corpus
def test_selector_payload_omits_outcome_written_case_fields() -> None:
    design = load_ten_case_selection_design(MODULE.DESIGN_PATH)
    packet = MODULE.compile_packet()
    cases, _ = load_case_inventory(MODULE.DEFAULT_CASE_INVENTORY_PATH)
    payload = preoutcome_selector_payload(
        design=design, packet=packet, cases=cases
    )
    assert_preoutcome_payload_shape(payload)
    assert all(
        "case_id" not in candidate
        for candidate in payload["finalist_packet"]["candidates"]
    )
    context_by_ref = {
        item["selection_ref"]: item for item in payload["eligibility_context"]
    }
    assert "nationwide uprising" in context_by_ref["finalist_02"][
        "boundary_rationale"
    ]
    assert all(
        "provisional_outcome" not in item for item in payload["eligibility_context"]
    )
    forbidden = {
        "provisional_outcome",
        "outcome_rationale",
        "outcome_uncertainty",
        "boundary_rationale",
        "inclusion_rationale",
        "selection_eligible",
        "selection_roles",
    }
    assert all(
        not (set(candidate) & forbidden)
        for candidate in payload["finalist_packet"]["candidates"]
    )


@requires_revolution_corpus
def test_selector_payload_fails_closed_on_case_field_drift() -> None:
    design = load_ten_case_selection_design(MODULE.DESIGN_PATH)
    packet = MODULE.compile_packet()
    cases, _ = load_case_inventory(MODULE.DEFAULT_CASE_INVENTORY_PATH)
    payload = preoutcome_selector_payload(
        design=design, packet=packet, cases=cases
    )
    payload["finalist_packet"]["candidates"][0]["provisional_outcome"] = (
        "revolutionary_transformation"
    )
    with pytest.raises(TenCaseSelectionContractError, match="non-whitelisted"):
        assert_preoutcome_payload_shape(payload)


def _matrix() -> tuple[
    TenCaseSelectionDesign, PreOutcomeFinalistPacket, PreOutcomeSelectionMatrix
]:
    design = load_ten_case_selection_design(MODULE.DESIGN_PATH)
    packet = MODULE.compile_packet()
    matrix = PreOutcomeSelectionMatrix(
        schema_version="revolution-preoutcome-selection-matrix/v2",
        finalist_packet_sha256=artifact_sha256(packet),
        assessment_status="semantic_proposal",
        cases=[
            PreOutcomeCaseAssessment(
                selection_ref=candidate.selection_ref,
                eligibility_disposition="provisionally_eligible",
                eligibility=[
                    EligibilityCriterionAssessment(
                        criterion_index=index,
                        status="provisional",
                        rationale=f"Criterion {index} requires semantic review.",
                        verification_need="Develop exact source anchors.",
                    )
                    for index in range(1, 7)
                ],
                dimensions=[
                    PreOutcomeDimensionAssessment(
                        dimension=dimension,
                        status="provisional",
                        assessment="Provisional design characterization.",
                        verification_need="Develop exact source anchors.",
                    )
                    for dimension in design.preoutcome_dimensions
                ],
                plausible_dependence_refs=[],
                dependence_rationale="No independence claim before source review.",
                source_opportunity_risks=["Discovery sources may be inadequate."],
                external_orientation_used=[],
                selection_relevance="Candidate for theory-relative comparison.",
            )
            for candidate in packet.candidates
        ],
        cross_case_dependence_notes=["Dependence requires explicit later review."],
        matrix_limitations=["This matrix does not establish historical facts."],
    )
    return design, packet, matrix


def _valid_proposal() -> tuple[
    TenCaseSelectionDesign,
    PreOutcomeFinalistPacket,
    PreOutcomeSelectionMatrix,
    list[dict[str, str]],
    TenCaseSelectionProposal,
]:
    design, packet, matrix = _matrix()
    cases, _ = load_case_inventory(MODULE.DEFAULT_CASE_INVENTORY_PATH)
    outcomes = outcome_join_payload(packet=packet, cases=cases)
    outcome_by_ref = {
        item["selection_ref"]: item["provisional_outcome"] for item in outcomes
    }
    anchors = {"finalist_01", "finalist_02"}
    transformations = [
        ref
        for ref, outcome in outcome_by_ref.items()
        if outcome == "revolutionary_transformation"
    ]
    non_transformations = [
        ref
        for ref, outcome in outcome_by_ref.items()
        if outcome == "non_transformation"
    ]
    selected_refs = list(anchors)
    selected_refs.extend(
        ref for ref in transformations if ref not in anchors
    )
    selected_transformations = [
        ref
        for ref in selected_refs
        if outcome_by_ref[ref] == "revolutionary_transformation"
    ][:5]
    selected_non_transformations = [
        ref
        for ref in selected_refs
        if outcome_by_ref[ref] == "non_transformation"
    ]
    selected_non_transformations.extend(
        ref
        for ref in non_transformations
        if ref not in selected_non_transformations
    )
    selected_refs = selected_transformations + selected_non_transformations[:5]
    all_refs = [item.selection_ref for item in packet.candidates]
    reserve_refs = [ref for ref in all_refs if ref not in selected_refs]
    slots = [item.slot_id for item in design.theoretical_slots]
    proposal = TenCaseSelectionProposal(
        schema_version="revolution-ten-case-selection-proposal/v2",
        preoutcome_matrix_sha256=artifact_sha256(matrix),
        selection_question=(
            "Which configurations distinguish displacement from restoration?"
        ),
        selected=[
            SelectionSlotAssignment(
                selection_ref=ref,
                slot_ids=[slots[index]],
                rationale="Theory-relative role pending source development.",
                verification_needs=["Trace the proposed mechanism within the case."],
            )
            for index, ref in enumerate(selected_refs)
        ],
        reserves=[
            ReserveAssignment(
                selection_ref=ref,
                rank=index,
                replaceable_slot_ids=[slots[index - 1]],
                rationale="Role-compatible reserve pending source development.",
            )
            for index, ref in enumerate(reserve_refs, start=1)
        ],
        comparison_blocks=[
            FocusedComparisonBlock(
                block_id="anchor_block",
                question="How do coercive responses diverge?",
                case_refs=selected_refs[:4],
                rationale="Bounded mechanism contrast.",
                dependence_risks=["Shared regional or temporal context."],
            ),
            FocusedComparisonBlock(
                block_id="sequence_block",
                question="How do challenge sequences diverge?",
                case_refs=selected_refs[3:7],
                rationale="Bounded sequence contrast.",
                dependence_risks=["Possible diffusion or shared historiography."],
            ),
            FocusedComparisonBlock(
                block_id="scope_block",
                question="Where does the proposed pathway travel?",
                case_refs=selected_refs[6:10],
                rationale="Bounded scope contrast.",
                dependence_risks=["Most-different cases are not representative."],
            ),
        ],
        dependence_edges=[
            CaseDependenceEdge(
                left_ref=selected_refs[0],
                right_ref=selected_refs[1],
                relationship="other_plausible_dependence",
                implication="Do not count the cases as independent replications.",
            )
        ],
        partition_sensitivity=[
            HypothesisPartitionSensitivity(
                explanation_family=f"parent_family_{index}",
                split_variants=["variant_a", "variant_b"],
                stable_parent_claim="Aggregate at the declared parent family.",
                sensitivity_risk="Ranks may shift when variants are split.",
            )
            for index in range(1, 3)
        ],
        set_rationale="Ten cases fill declared roles without a population claim.",
        selection_limitations=["All assignments require source development."],
        non_claims=["The set is purposive, not representative."],
    )
    return design, packet, matrix, outcomes, proposal


@requires_revolution_corpus
def test_matrix_and_selection_contract_enforce_stage_order_and_five_five_set() -> None:
    design, packet, matrix, outcomes, proposal = _valid_proposal()
    validate_preoutcome_matrix(matrix, design=design, packet=packet)
    validate_ten_case_selection(
        proposal,
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
    )
    changed = proposal.model_copy(
        update={"preoutcome_matrix_sha256": "0" * 64}
    )
    with pytest.raises(TenCaseSelectionContractError, match="matrix hash"):
        validate_ten_case_selection(
            changed,
            design=design,
            packet=packet,
            matrix=matrix,
            outcomes=outcomes,
        )


@requires_revolution_corpus
def test_dependence_graph_compiler_closes_matrix_edges_and_drops_reserve_edges() -> None:
    design, packet, matrix, outcomes, proposal = _valid_proposal()
    selected_refs = [item.selection_ref for item in proposal.selected]
    reserve_ref = proposal.reserves[0].selection_ref
    declaring = matrix.cases[2].model_copy(
        update={
            "plausible_dependence_refs": [selected_refs[3]],
            "dependence_rationale": "Shared coercive structures may connect cases.",
        }
    )
    matrix = matrix.model_copy(
        update={"cases": [*matrix.cases[:2], declaring, *matrix.cases[3:]]}
    )
    proposal = proposal.model_copy(
        update={
            "preoutcome_matrix_sha256": artifact_sha256(matrix),
            "dependence_edges": [
                *proposal.dependence_edges,
                CaseDependenceEdge(
                    left_ref=selected_refs[0],
                    right_ref=reserve_ref,
                    relationship="other_plausible_dependence",
                    implication="Reserve edges do not belong in the selected graph.",
                ),
            ],
        }
    )
    compiled, receipt = compile_selected_dependence_graph(
        proposal, matrix=matrix
    )
    assert len(receipt["dropped_nonselected_edges"]) == 1
    assert len(receipt["added_matrix_declared_edges"]) == 1
    added = receipt["added_matrix_declared_edges"][0]
    assert {added["left_ref"], added["right_ref"]} == {
        declaring.selection_ref,
        selected_refs[3],
    }
    assert "Compiler-preserved" in added["implication"]
    validate_ten_case_selection(
        compiled,
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
    )


@requires_revolution_corpus
def test_outcome_role_compiler_removes_redundant_incompatible_role() -> None:
    design, packet, matrix, outcomes, proposal = _valid_proposal()
    first = proposal.selected[0]
    assert "anchor_pathway" in first.slot_ids
    changed = proposal.model_copy(
        update={
            "selected": [
                first.model_copy(update={"slot_ids": [*first.slot_ids, "near_miss"]}),
                *proposal.selected[1:],
            ]
        }
    )
    with pytest.raises(TenCaseSelectionContractError, match="outcome-incompatible"):
        validate_ten_case_selection(
            changed,
            design=design,
            packet=packet,
            matrix=matrix,
            outcomes=outcomes,
        )
    compiled, receipt = compile_outcome_relative_slots(changed, outcomes=outcomes)
    assert receipt["removed_outcome_incompatible_roles"] == [
        {
            "selection_ref": first.selection_ref,
            "removed_slot_id": "near_miss",
            "observed_outcome": "revolutionary_transformation",
            "required_outcome": "non_transformation",
        }
    ]
    validate_ten_case_selection(
        compiled,
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
    )


@requires_revolution_corpus
def test_reference_status_language_rejects_selected_case_called_reserve() -> None:
    *_unused, proposal = _valid_proposal()
    first = proposal.selected[0]
    changed = proposal.model_copy(
        update={
            "selected": [
                first.model_copy(
                    update={
                        "verification_needs": [
                            f"Compare with reserve {first.selection_ref}."
                        ]
                    }
                ),
                *proposal.selected[1:],
            ]
        }
    )
    with pytest.raises(TenCaseSelectionContractError, match="prose contradicts"):
        validate_reference_status_language(changed)


@requires_revolution_corpus
def test_prompts_expose_methodological_failure_modes_without_opaque_ids() -> None:
    design, packet, matrix, outcomes, proposal = _valid_proposal()
    cases, _ = load_case_inventory(MODULE.DEFAULT_CASE_INVENTORY_PATH)
    matrix_prompt = render_preoutcome_matrix_prompt(
        design=design, packet=packet, cases=cases
    )
    assert "insufficient_information" in matrix_prompt
    assert "general historical knowledge only to orient" in matrix_prompt
    assert '"case_id"' not in matrix_prompt
    assert "not genuinely outcome-blind" in matrix_prompt
    assert "boundary_rationale" in matrix_prompt
    selection_prompt = render_ten_case_selection_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
    )
    assert "five `revolutionary_transformation`" in selection_prompt
    assert "famous, canonical, easy to source" in selection_prompt
    assert "construct_boundary_only_refs" in selection_prompt
    assert "dependence_edge_rules" in selection_prompt
    assert "Dependence edges form a graph over selected cases only" in selection_prompt
    review_prompt = render_ten_case_selection_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
        reviewer=True,
        proposal=proposal,
    )
    assert artifact_sha256(proposal) in review_prompt
    assert "outcome_relative_slot_rules" in review_prompt
    assert "selected/reserve label" in review_prompt
    repair_prompt = render_ten_case_selection_repair_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
        candidate=proposal,
        violation=(
            "selection outcome distribution mismatch: "
            "{'revolutionary_transformation': 6, 'non_transformation': 4}"
        ),
    )
    assert artifact_sha256(proposal) in repair_prompt
    assert "selection outcome distribution mismatch" in repair_prompt
    assert "smallest methodologically coherent correction" in repair_prompt


@requires_revolution_corpus
def test_provider_free_execution_plan_bounds_four_calls_under_fifty_cent_cap() -> None:
    design = load_ten_case_selection_design(MODULE.DESIGN_PATH)
    packet = MODULE.compile_packet()
    cases, _ = load_case_inventory(MODULE.DEFAULT_CASE_INVENTORY_PATH)
    plan = compile_selection_execution_plan(
        design=design, packet=packet, cases=cases
    )
    assert [item.task_id for item in plan.tasks] == [
        "preoutcome_matrix",
        "ten_case_selection",
        "selection_repair",
        "selection_review",
    ]
    assert plan.paid_exposure_authorized is False
    assert plan.base_cost_bound_usd * plan.contingency_multiplier < (
        AGGREGATE_ADMISSION_CAP_USD
    )
    assert plan.tasks[0].prompt_sha256
    assert all(
        item.prompt_measurement_uses_semantic_placeholders
        for item in plan.tasks[1:]
    )
    pricing = litellm.model_cost["gpt-5.6-luna"]
    assert pricing["input_cost_per_token"] == INPUT_COST_PER_TOKEN_USD
    assert pricing["output_cost_per_token"] == OUTPUT_COST_PER_TOKEN_USD


@requires_revolution_corpus
def test_accepted_review_materializes_ten_named_cases_with_exact_lineage() -> None:
    design, packet, matrix, _outcomes, proposal = _valid_proposal()
    review = TenCaseSelectionReview(
        schema_version="revolution-ten-case-selection-review/v2",
        proposal_sha256=artifact_sha256(proposal),
        disposition="accepted",
        findings=[
            SelectionAuditFinding(
                check=check,
                status="pass",
                finding="No blocking defect in the structural test fixture.",
                affected_case_refs=[],
            )
            for check in (
                "outcome_driven_eligibility",
                "fame_or_source_convenience",
                "post_hoc_theory",
                "dependence_and_diffusion",
                "construct_and_unit_drift",
                "partition_sensitivity",
                "claim_overreach",
            )
        ],
        review_rationale="The structural fixture satisfies the frozen contract.",
    )
    cases, _ = load_case_inventory(MODULE.DEFAULT_CASE_INVENTORY_PATH)
    selected_set = materialize_ten_case_selected_set(
        design=design,
        packet=packet,
        cases=cases,
        matrix=matrix,
        producer=proposal,
        review=review,
        design_sha256="1" * 64,
    )
    assert len(selected_set.selected) == 10
    assert len(selected_set.reserves) == 10
    assert {item.episode_name for item in selected_set.selected} >= {
        "Romanian Revolution",
        "8888 Uprising",
    }
    assert selected_set.source_readiness == "requires_source_development"
    INPUT_COST_PER_TOKEN_USD,
    OUTPUT_COST_PER_TOKEN_USD,
