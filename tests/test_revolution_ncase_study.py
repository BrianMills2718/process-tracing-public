from __future__ import annotations

import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pt.revolution_ncase_study import (
    FRANCE_CASE_ID,
    FEBRUARY_1917_CASE_ID,
    HUNGARY_CASE_ID,
    NCaseStudyContractError,
    NCaseStudyCohortAdoptionSpecification,
    RUSSIA_1905_CASE_ID,
    RevolutionNCaseStudy,
    adopt_source_cohort,
    compile_ncase_study,
    load_adoption_specification,
    load_cohort_adoption_specification,
)

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.
pytestmark = requires_data_root



ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = (
    Path(
        os.environ.get(
            "PT_DATA_ROOT", str(Path.home() / "projects/data/process_tracing")
        )
    )
    / "revolution_study/v1"
)
SPECIFICATION = (
    ROOT / "input_text/revolution_study/ten_case_study_adoption_v2.json"
)
SELECTED_SET = DATA_ROOT / "selection/plan044_ten_case_v6/selected_set.json"
CASE_INVENTORY = (
    DATA_ROOT / "reconciliation/plan038_identity_v1/case_inventory.json"
)
TRACE_ROOT = DATA_ROOT / "case_traces/plan041_slice_c_v1"
COHORT_ADOPTION = (
    ROOT / "input_text/revolution_study/russia_sequence_cohort_adoption_v2.json"
)
BASE_STUDY = DATA_ROOT / "ncase_studies/plan044_adoption_v2/study.json"
RUSSIA_CASE_IDS = {
    "case_6102c81eae146d4f1bf2",
    "case_79dc55f30d6425331536",
}
FRANCE_HUNGARY_TRACE_ROOT = DATA_ROOT / "case_traces/plan044_france_hungary_v1"
RUSSIA_TRACE_ROOT = DATA_ROOT / "case_traces/plan044_russia_v1"
EAST_GERMANY_VELVET_TRACE_ROOT = (
    DATA_ROOT / "case_traces/plan044_east_germany_velvet_v1"
)
IRAN_MAY1968_TRACE_ROOT = DATA_ROOT / "case_traces/plan044_iran_may1968_v1"
COMPLETED_COHORT_TRACE_ROOTS = {
    "france_hungary_source_cohort_v1": FRANCE_HUNGARY_TRACE_ROOT,
    "russia_1905_february_1917_source_cohort_v1": RUSSIA_TRACE_ROOT,
    "east_germany_velvet_source_cohort_v1": EAST_GERMANY_VELVET_TRACE_ROOT,
    "iran_may1968_boundary_source_cohort_v1": IRAN_MAY1968_TRACE_ROOT,
}


def _compile():
    return compile_ncase_study(
        specification=load_adoption_specification(SPECIFICATION),
        selected_set_path=SELECTED_SET,
        case_inventory_path=CASE_INVENTORY,
        inherited_trace_root=TRACE_ROOT,
        completed_cohort_trace_roots=COMPLETED_COHORT_TRACE_ROOTS,
        compiler_revision="1" * 40,
        compiled_at=datetime(2026, 8, 13, tzinfo=UTC),
    )


@pytest.mark.plans(44)
def test_exact_ten_case_selection_adopts_existing_traces_and_ordered_cohorts() -> None:
    study = _compile()
    assert len(study.cases) == 10
    outcomes = [item.provisional_outcome for item in study.cases]
    assert outcomes.count("revolutionary_transformation") == 5
    assert outcomes.count("non_transformation") == 5
    by_status: dict[str, set[str]] = {}
    for item in study.cases:
        by_status.setdefault(item.development_status, set()).add(item.case_id)
    assert by_status["inherited_source_limited_trace"] == set(
        study.stable_anchor_case_ids
    )
    assert by_status["source_limited_trace"] == {
        FRANCE_CASE_ID,
        HUNGARY_CASE_ID,
        RUSSIA_1905_CASE_ID,
        FEBRUARY_1917_CASE_ID,
        "case_0924a7811344e3cedeeb",
        "case_414625cdf018aed83266",
        "case_c9a372ce5364d2c9f184",
        "case_00adb6a1581564863393",
    }
    assert len(study.comparison_blocks) == 5
    assert {item.readiness for item in study.comparison_blocks} == {
        "trace_inspectable"
    }
    assert study.numerical_inference_status == "experimental_post_mvp_calibration"
    assert study.next_action == "run_bounded_cross_case_comparison"
    assert study.lifecycle == "case_tracing_complete"
    assert len(study.completed_trace_manifests) == 4
    assert [item.cohort_id for item in study.source_cohorts] == [
        "france_hungary_source_cohort_v1",
        "russia_1905_february_1917_source_cohort_v1",
        "east_germany_velvet_source_cohort_v1",
        "iran_may1968_boundary_source_cohort_v1",
    ]
    assert all(
        item.developed_trace is not None
        for item in study.cases
        if item.case_id
        in {
            FRANCE_CASE_ID,
            HUNGARY_CASE_ID,
            RUSSIA_1905_CASE_ID,
            FEBRUARY_1917_CASE_ID,
            "case_0924a7811344e3cedeeb",
            "case_414625cdf018aed83266",
            "case_c9a372ce5364d2c9f184",
            "case_00adb6a1581564863393",
        }
    )
    boundary_block = next(
        item
        for item in study.comparison_blocks
        if item.block_id == "transformation_and_boundary_scope"
    )
    assert any(
        "May 1968 events in France [finalist_14]" in risk
        for risk in boundary_block.dependence_risks
    )
    may_trace = next(
        item.developed_trace
        for item in study.cases
        if item.case_id == "case_00adb6a1581564863393"
    )
    assert may_trace is not None
    assert "boundary" in boundary_block.rationale


def test_inherited_pair_lineage_is_referenced_not_rebound() -> None:
    study = _compile()
    inherited = [
        item for item in study.cases if item.inherited_trace is not None
    ]
    assert len(inherited) == 2
    assert all(item.inherited_trace.semantic_sha256 for item in inherited)
    specification = load_adoption_specification(SPECIFICATION)
    assert {
        item.inherited_selected_set_sha256
        for item in specification.inherited_case_traces
    } == {"7ce411a4cb647d26308c56a3c096f535df52c018e1bdcd97420fada90bcccd10"}
    assert specification.accepted_selection.semantic_sha256 != next(
        iter(
            {
                item.inherited_selected_set_sha256
                for item in specification.inherited_case_traces
            }
        )
    )


def test_selection_file_drift_fails_before_ncase_adoption(tmp_path: Path) -> None:
    changed = tmp_path / "selected_set.json"
    changed.write_bytes(SELECTED_SET.read_bytes() + b"\n")
    with pytest.raises(NCaseStudyContractError, match="selection file digest drift"):
        compile_ncase_study(
            specification=load_adoption_specification(SPECIFICATION),
            selected_set_path=changed,
            case_inventory_path=CASE_INVENTORY,
            inherited_trace_root=TRACE_ROOT,
            completed_cohort_trace_roots=COMPLETED_COHORT_TRACE_ROOTS,
            compiler_revision="1" * 40,
        )


def test_completed_roots_must_match_declared_completed_cohorts() -> None:
    with pytest.raises(
        NCaseStudyContractError,
        match="completed cohort trace roots must cover completed bindings exactly",
    ):
        compile_ncase_study(
            specification=load_adoption_specification(SPECIFICATION),
            selected_set_path=SELECTED_SET,
            case_inventory_path=CASE_INVENTORY,
            inherited_trace_root=TRACE_ROOT,
            completed_cohort_trace_roots={},
            compiler_revision="1" * 40,
        )


def _adopt_russia():
    authentic = RevolutionNCaseStudy.model_validate_json(
        BASE_STUDY.read_text(encoding="utf-8")
    )
    return adopt_source_cohort(
        study=authentic,
        study_file_sha256=hashlib.sha256(BASE_STUDY.read_bytes()).hexdigest(),
        specification=load_cohort_adoption_specification(COHORT_ADOPTION),
        compiler_revision="2" * 40,
        compiled_at=datetime(2026, 8, 14, tzinfo=UTC),
    )


@pytest.mark.plans(44)
def test_second_cohort_adoption_preserves_traces_and_marks_only_russia_frozen() -> None:
    before = RevolutionNCaseStudy.model_validate_json(
        BASE_STUDY.read_text(encoding="utf-8")
    )
    after = _adopt_russia()
    assert [item.cohort_id for item in after.source_cohorts] == [
        "france_hungary_source_cohort_v1",
        "russia_sequence_source_cohort_v1",
    ]
    by_id = {item.case_id: item for item in after.cases}
    assert {
        case_id
        for case_id, item in by_id.items()
        if item.development_status == "source_cohort_frozen"
    } == RUSSIA_CASE_IDS
    assert all(
        by_id[case_id].source_cohort_id == "russia_sequence_source_cohort_v1"
        for case_id in RUSSIA_CASE_IDS
    )
    assert after.completed_trace_manifests == before.completed_trace_manifests
    assert [item.inherited_trace for item in after.cases] == [
        item.inherited_trace for item in before.cases
    ]
    assert [item.developed_trace for item in after.cases] == [
        item.developed_trace for item in before.cases
    ]
    assert len(
        [item for item in after.cases if item.development_status == "selected_pending"]
    ) == 4


def test_second_cohort_rejects_overlap_and_wrong_dependence_treatment() -> None:
    specification = load_cohort_adoption_specification(COHORT_ADOPTION)
    with pytest.raises(ValueError):
        NCaseStudyCohortAdoptionSpecification.model_validate(
            specification.model_copy(
                update={"dependence_treatment": "independent_replication"}
            ).model_dump(mode="python")
        )
    overlapping = specification.model_copy(
        update={
            "source_cohort": specification.source_cohort.model_copy(
                update={
                    "case_ids": [FRANCE_CASE_ID, next(iter(RUSSIA_CASE_IDS))],
                    "case_questions": {
                        FRANCE_CASE_ID: ["overlap must fail"],
                        next(iter(RUSSIA_CASE_IDS)): ["overlap must fail"],
                    },
                }
            )
        }
    )
    authentic = RevolutionNCaseStudy.model_validate_json(
        BASE_STUDY.read_text(encoding="utf-8")
    )
    with pytest.raises(NCaseStudyContractError, match="case-disjoint"):
        adopt_source_cohort(
            study=authentic,
            study_file_sha256=hashlib.sha256(BASE_STUDY.read_bytes()).hexdigest(),
            specification=overlapping,
            compiler_revision="2" * 40,
        )


def test_second_cohort_rejects_base_study_digest_drift() -> None:
    authentic = RevolutionNCaseStudy.model_validate_json(
        BASE_STUDY.read_text(encoding="utf-8")
    )
    with pytest.raises(NCaseStudyContractError, match="file digest drift"):
        adopt_source_cohort(
            study=authentic,
            study_file_sha256="0" * 64,
            specification=load_cohort_adoption_specification(COHORT_ADOPTION),
            compiler_revision="2" * 40,
        )
