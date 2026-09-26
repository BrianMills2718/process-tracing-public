"""Focused Plan 038 comparative-case selection tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from pt.revolution_corpus import load_corpus_manifest
from pt.revolution_selection import (
    SelectionContractError,
    bind_catalog_case_ids,
    bind_catalog_references_in_prose,
    bind_catalog_references_in_review_prose,
    bind_selection_review_hash,
    build_selection_catalog,
    load_adjudication_proposals,
    load_case_inventory,
    materialize_selected_set,
    proposal_sha256,
    proposal_with_selection_refs,
    render_selection_prompt,
    selection_catalog_sha256,
    selection_transport_catalog,
    validate_selection_proposal,
    validate_selection_review,
)
from pt.schemas_study import (
    ComparativeCaseSelectionProposal,
    ComparativeCaseSelectionReview,
    ComparativeExpectation,
    SelectedCaseAssignment,
    SelectedCasePairAssessment,
    SelectionFinalistExclusion,
    SourceDevelopmentNeed,
    load_study_design,
)

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
    requires_revolution_corpus,
)

# The corpus is pipeline output that is not committed to the repository.
# Skip rather than fail when this machine does not have it; a corpus that
# is present but incomplete still fails loudly.
pytestmark = requires_revolution_corpus


REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = REVOLUTION_STUDY_ROOT
DESIGN_PATH = REPO_ROOT / "input_text/revolution_study/study_design_v1.json"
MANIFEST_PATH = REPO_ROOT / "input_text/revolution_study/corpus_v1_manifest.json"
INVENTORY_PATH = DATA_ROOT / "reconciliation/plan038_identity_v1/case_inventory.json"
LEDGER_PATH = (
    DATA_ROOT / "adjudication_full/plan038_slice_c_full_v1/effective_ledger.json"
)
PEOPLE_POWER_CASE_ID = "case_818d79b06459e6cb48e9"
ROSE_CASE_ID = "case_9978432d3b9cf533c45c"
SAFFRON_CASE_ID = "case_43426209343b86c6fbd5"


@pytest.fixture(scope="module")
def selection_inputs():
    design = load_study_design(DESIGN_PATH)
    manifest = load_corpus_manifest(MANIFEST_PATH)
    cases, dispositions = load_case_inventory(INVENTORY_PATH)
    proposals = load_adjudication_proposals(LEDGER_PATH)
    catalog = build_selection_catalog(
        design=design,
        manifest=manifest,
        cases=cases,
        candidate_dispositions=dispositions,
        proposals=proposals,
    )
    return design, manifest, cases, catalog


def _source_need(case_id: str, suffix: str, source_class: str) -> SourceDevelopmentNeed:
    return SourceDevelopmentNeed(
        need_id=f"need_{suffix}",
        case_id=case_id,
        priority="high",
        source_class=source_class,
        inferential_question="When did the coercive apparatus obey, defect, or remain neutral?",
        diagnostic_value="Distinguishes coercive cohesion from a mobilization-only account.",
        source_risks=["Strategic self-presentation and incomplete surviving records."],
        stop_when="Two independent source classes establish the sequence or conflict visibly.",
    )


def _assignment(case_id: str, *, positive: bool, suffix: str) -> SelectedCaseAssignment:
    return SelectedCaseAssignment(
        case_id=case_id,
        selection_roles=["positive_case" if positive else "negative_case"],
        comparison_rationale="A bounded nonviolent authority challenge within the focal contrast.",
        expectation_fit="The case exposes the proposed coercive-cohesion pathway and its rival.",
        comparability_strengths=[
            "Named mass challenge with a bounded political endpoint."
        ],
        comparability_limits=[
            "Different institutional and regional settings require review."
        ],
        source_readiness="requires_source_development",
        source_agenda=[
            _source_need(case_id, f"{suffix}_security", "security_apparatus_record"),
            _source_need(case_id, f"{suffix}_scholarship", "scholarly_case_study"),
        ],
    )


def _proposal() -> ComparativeCaseSelectionProposal:
    return ComparativeCaseSelectionProposal(
        proposal_id="selection_proposal_v1",
        selection_question=(
            "When does nonviolent mass mobilization displace an incumbent political order?"
        ),
        expectation=ComparativeExpectation(
            expectation_id="coercive_cohesion_v1",
            proposition=(
                "Transformation is more plausible when incumbent elite cohesion erodes "
                "and coercive organizations defect or remain neutral."
            ),
            mechanism_candidates=[
                "Incumbent elite fragmentation precedes authority transfer.",
                "Coercive neutrality or defection prevents decisive repression.",
            ],
            rival_expectations=[
                "Mobilization scale and persistence suffice without elite or coercive change."
            ],
            scope_conditions=[
                "Bounded nonviolent mass challenges to incumbent national authority."
            ],
            observable_contrast=(
                "Compare the sequence from mobilization through coercive response and "
                "elite behavior to the bounded political endpoint."
            ),
        ),
        selected_cases=[
            _assignment(SAFFRON_CASE_ID, positive=False, suffix="saffron"),
            _assignment(PEOPLE_POWER_CASE_ID, positive=True, suffix="people_power"),
        ],
        pair_assessments=[
            SelectedCasePairAssessment(
                left_case_id=SAFFRON_CASE_ID,
                right_case_id=PEOPLE_POWER_CASE_ID,
                relationship_status="no_declared_overlap_pending_source_review",
                comparability_rationale=(
                    "Both are bounded nonviolent challenges, while institutional setting "
                    "and source regime remain explicit comparison limits."
                ),
                dependence_risks=[
                    "Transnational diffusion and retrospective color-revolution framing."
                ],
            )
        ],
        finalist_exclusions=[
            SelectionFinalistExclusion(
                case_id=ROSE_CASE_ID,
                reason="outcome_conflict",
                rationale="Merged candidate judgments disagree on the Rose outcome.",
            ),
            SelectionFinalistExclusion(
                case_id="case_fba8ffbde49c5459d754",
                reason="indeterminate_outcome",
                rationale="The Orange Revolution cannot supply directional variation yet.",
            ),
        ],
        set_rationale="The pair exposes outcome variation under one mechanism contrast.",
        selection_limitations=[
            "The cases are not representative and require source development."
        ],
        non_claims=[
            "Selection does not establish the proposed mechanism or independence."
        ],
    )


@pytest.mark.plans(38)
def test_exact_selection_catalog_replays_every_case_and_conflict_gate(
    selection_inputs,
) -> None:
    _design, _manifest, _cases, catalog = selection_inputs

    assert catalog["case_count"] == 1963
    assert catalog["eligible_case_count"] == 1460
    assert catalog["outcome_conflict_case_count"] == 47
    assert catalog["declared_overlap_case_count"] == 47
    assert selection_catalog_sha256(catalog) == selection_catalog_sha256(catalog)
    assert len({item["case_id"] for item in catalog["cases"]}) == 1963
    assert catalog["cases"][0]["selection_ref"] == "selection_case_1"
    assert catalog["cases"][-1]["selection_ref"] == "selection_case_1963"
    transport = selection_transport_catalog(catalog)
    assert all("case_id" not in item for item in transport["cases"])
    assert all("overlaps_case_ids" not in item for item in transport["cases"])


@pytest.mark.plans(38)
def test_selection_requires_directional_variation_roles_and_no_conflict(
    selection_inputs,
) -> None:
    design, _manifest, _cases, catalog = selection_inputs
    proposal = _proposal()
    validate_selection_proposal(proposal, design=design, catalog=catalog)
    reversed_pair = proposal.pair_assessments[0].model_dump(mode="json")
    reversed_pair["left_case_id"], reversed_pair["right_case_id"] = (
        reversed_pair["right_case_id"],
        reversed_pair["left_case_id"],
    )
    assert (
        SelectedCasePairAssessment.model_validate(reversed_pair)
        == (proposal.pair_assessments[0])
    )

    ineligible = next(
        item
        for item in catalog["cases"]
        if "outcome_conflict" in item["selection_exclusion_reasons"]
    )
    corrupted_assignment = proposal.selected_cases[0].model_copy(
        update={"case_id": ineligible["case_id"]}
    )
    corrupted = proposal.model_copy(
        update={"selected_cases": [corrupted_assignment, proposal.selected_cases[1]]}
    )
    with pytest.raises(SelectionContractError, match="ineligible"):
        validate_selection_proposal(corrupted, design=design, catalog=catalog)

    wrong_role = proposal.selected_cases[1].model_copy(
        update={"selection_roles": ["negative_case"]}
    )
    with pytest.raises(SelectionContractError, match="directional role differs"):
        validate_selection_proposal(
            proposal.model_copy(
                update={"selected_cases": [proposal.selected_cases[0], wrong_role]}
            ),
            design=design,
            catalog=catalog,
        )


@pytest.mark.plans(38)
def test_only_unique_one_character_case_id_transcription_is_repaired(
    selection_inputs,
) -> None:
    _design, _manifest, _cases, catalog = selection_inputs
    proposal = _proposal()
    mistyped = ROSE_CASE_ID[:-1] + ("0" if ROSE_CASE_ID[-1] != "0" else "1")
    payload = proposal.model_dump(mode="json")
    payload["finalist_exclusions"][0]["case_id"] = mistyped
    corrupted = ComparativeCaseSelectionProposal.model_validate(payload)

    repaired = bind_catalog_case_ids(corrupted, catalog=catalog)

    assert repaired.finalist_exclusions[0].case_id == ROSE_CASE_ID
    transported = proposal_with_selection_refs(proposal, catalog=catalog)
    first_ref = transported["selected_cases"][0]["case_id"]
    transported["selected_cases"][0]["case_id"] = first_ref.replace(
        "selection_case_", "selection_case_000"
    )
    padded_ref = transported["selected_cases"][0]["case_id"]
    for need in transported["selected_cases"][0]["source_agenda"]:
        need["case_id"] = padded_ref
    for pair in transported["pair_assessments"]:
        if pair["left_case_id"] == first_ref:
            pair["left_case_id"] = padded_ref
        if pair["right_case_id"] == first_ref:
            pair["right_case_id"] = padded_ref
    padded = bind_catalog_case_ids(
        ComparativeCaseSelectionProposal.model_validate(transported),
        catalog=catalog,
    )
    assert padded.selected_cases[0].case_id == proposal.selected_cases[0].case_id
    inserted = repaired.model_dump(mode="json")
    inserted["finalist_exclusions"][0]["case_id"] = (
        ROSE_CASE_ID[:6] + "0" + ROSE_CASE_ID[6:]
    )
    assert (
        bind_catalog_case_ids(
            ComparativeCaseSelectionProposal.model_validate(inserted),
            catalog=catalog,
        )
        .finalist_exclusions[0]
        .case_id
        == ROSE_CASE_ID
    )
    too_distant = repaired.model_dump(mode="json")
    too_distant["finalist_exclusions"][0]["case_id"] = "case_missing_case_id_00"
    with pytest.raises(SelectionContractError, match="repair is unavailable"):
        bind_catalog_case_ids(
            ComparativeCaseSelectionProposal.model_validate(too_distant),
            catalog=catalog,
        )


@pytest.mark.plans(38)
def test_full_catalog_prompt_and_review_remain_hash_bound(selection_inputs) -> None:
    design, _manifest, _cases, catalog = selection_inputs
    proposal = _proposal()
    producer_prompt = render_selection_prompt(
        role="producer", design=design, catalog=catalog
    )
    assert '"case_count":1963' in producer_prompt
    assert "quality score" in producer_prompt
    assert "requires_source_development" in producer_prompt
    assert "cannot be the sole non-transformation comparator" in producer_prompt
    assert '"selection_ref":"selection_case_1"' in producer_prompt
    assert ROSE_CASE_ID not in producer_prompt

    reviewer_prompt = render_selection_prompt(
        role="reviewer", design=design, catalog=catalog, producer=proposal
    )
    assert proposal_sha256(proposal) in reviewer_prompt
    assert "transformation-versus-policy-protest pair" in reviewer_prompt
    assert ROSE_CASE_ID not in reviewer_prompt
    transported = proposal_with_selection_refs(proposal, catalog=catalog)
    assert transported["selected_cases"][0]["case_id"].startswith("selection_case_")
    rebound = bind_catalog_case_ids(
        ComparativeCaseSelectionProposal.model_validate(transported),
        catalog=catalog,
    )
    assert rebound == proposal
    payload = proposal.model_dump(mode="json")
    payload["set_rationale"] = "Compare selection_case_104 with selection_case_138."
    prose_bound = bind_catalog_references_in_prose(
        ComparativeCaseSelectionProposal.model_validate(payload),
        catalog=catalog,
    )
    assert prose_bound.set_rationale == (
        "Compare 8888 Uprising with Romanian Revolution."
    )
    review_with_refs = ComparativeCaseSelectionReview(
        proposal_sha256="0" * 64,
        disposition="accepted_with_corrections",
        review_rationale="Prefer selection_case_104 to selection_case_8.",
        challenge_findings=["Compare selection_case_138 with selection_case_104."],
        corrected_proposal=ComparativeCaseSelectionProposal.model_validate(payload),
    )
    bound_review = bind_catalog_references_in_review_prose(
        review_with_refs,
        catalog=catalog,
    )
    assert bound_review.review_rationale == (
        "Prefer 8888 Uprising to May 1968 events in France."
    )
    assert bound_review.challenge_findings == [
        "Compare Romanian Revolution with 8888 Uprising."
    ]
    stale_review = ComparativeCaseSelectionReview(
        proposal_sha256="0" * 64,
        disposition="accepted",
        review_rationale="The pair passes the bounded selection gates.",
        challenge_findings=["Source development remains required."],
    )
    bound = bind_selection_review_hash(stale_review, proposal)
    validate_selection_review(
        bound,
        producer=proposal,
        design=design,
        catalog=catalog,
    )
    assert bound.proposal_sha256 == proposal_sha256(proposal)
    assert stale_review.proposal_sha256 == "0" * 64


@pytest.mark.plans(38)
def test_selected_set_materializes_roles_without_changing_outcomes(
    selection_inputs,
) -> None:
    design, _manifest, cases, catalog = selection_inputs
    proposal = _proposal()
    selected = materialize_selected_set(
        design=design,
        cases=cases,
        proposal=proposal,
        study_design_sha256="a" * 64,
        case_inventory_sha256="b" * 64,
        catalog_sha256=selection_catalog_sha256(catalog),
        prompt_sha256="c" * 64,
        producer_sha256_value=proposal_sha256(proposal),
        review_sha256="d" * 64,
        model="openrouter/openai/gpt-5.6-luna",
    )

    assert selected.outcome_distribution == {
        "revolutionary_transformation": 1,
        "non_transformation": 1,
        "indeterminate": 0,
    }
    assert {case.case_id: case.selection_roles for case in selected.selected_cases} == {
        PEOPLE_POWER_CASE_ID: ["positive_case"],
        SAFFRON_CASE_ID: ["negative_case"],
    }
