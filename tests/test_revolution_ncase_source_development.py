from __future__ import annotations

import json
from pathlib import Path

import pytest

from pt.revolution_case_trace import sha256_json
from pt.revolution_ncase_source_development import (
    NCaseSourceCohortContractError,
    apply_ncase_source_cohort_correction,
    apply_ncase_source_packet_correction,
    freeze_ncase_source_cohort,
    freeze_ncase_source_packet_completion,
    load_case_definitions,
    load_ncase_source_cohort_correction,
    load_ncase_source_cohort_specification,
    load_ncase_source_packet_specification,
    load_ncase_source_packet_correction,
)
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import sha256_path
from pt.schemas_study import ComparativeSourceDesign, RevolutionCaseSourceManifest

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.
pytestmark = requires_data_root



ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path.home() / "projects/data/process_tracing/revolution_study/v1"
STUDY_PATH = DATA_ROOT / "ncase_studies/plan044_adoption_v1/study.json"
INVENTORY_PATH = DATA_ROOT / "reconciliation/plan038_identity_v1/case_inventory.json"
SPECIFICATION_PATH = (
    ROOT / "input_text/revolution_study/france_hungary_source_cohort_v1.json"
)
CORRECTION_PATH = (
    ROOT
    / "input_text/revolution_study/france_hungary_source_cohort_correction_v1.json"
)
PACKET_SPECIFICATION_PATH = (
    ROOT
    / "input_text/revolution_study/france_hungary_source_packet_completion_v1.json"
)
PACKET_CORRECTION_PATH = (
    ROOT
    / "input_text/revolution_study/france_hungary_source_packet_correction_v1.json"
)
UPSTREAM_ROOT = (
    DATA_ROOT / "source_development/plan044_france_hungary_v2"
)


def _freeze():
    study = RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text("utf-8"))
    specification = apply_ncase_source_cohort_correction(
        load_ncase_source_cohort_specification(SPECIFICATION_PATH),
        load_ncase_source_cohort_correction(CORRECTION_PATH),
    )
    return freeze_ncase_source_cohort(
        study=study,
        study_sha256=sha256_json(study),
        case_definitions=load_case_definitions(INVENTORY_PATH),
        specification=specification,
    )


def _freeze_packet_completion():
    study = RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text("utf-8"))
    upstream_manifest = RevolutionCaseSourceManifest.model_validate_json(
        (UPSTREAM_ROOT / "manifest.json").read_text("utf-8")
    )
    upstream_design = ComparativeSourceDesign.model_validate_json(
        (UPSTREAM_ROOT / "comparative_source_design.json").read_text("utf-8")
    )
    return freeze_ncase_source_packet_completion(
        study=study,
        study_sha256=sha256_json(study),
        case_definitions=load_case_definitions(INVENTORY_PATH),
        upstream_manifest=upstream_manifest,
        upstream_manifest_sha256=sha256_path(UPSTREAM_ROOT / "manifest.json"),
        upstream_design=upstream_design,
        specification=apply_ncase_source_packet_correction(
            load_ncase_source_packet_specification(PACKET_SPECIFICATION_PATH),
            load_ncase_source_packet_correction(PACKET_CORRECTION_PATH),
        ),
    )


@pytest.mark.plans(44)
def test_exact_ncase_cohort_freezes_native_source_plans() -> None:
    design, plans = _freeze()
    assert design.design_id == "france_hungary_source_cohort_v1"
    assert design.selected_set_sha256 == (
        "ccfa0e91b8a79180314b03bed26e444d7e1bb3972495b5962749fc53e9b86a47"
    )
    assert [item.case.episode_name for item in plans] == [
        "French Revolution",
        "Hungarian Revolution of 1956",
    ]
    assert {len(item.candidate_sources) for item in plans} == {4}
    for plan in plans:
        assert {item.source_role for item in plan.source_role_dispositions} == {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }
        assert all(
            item.source_use == "case_evidence_candidate"
            for item in plan.candidate_sources
        )
        assert all(item.requested_url.startswith("https://") for item in plan.candidate_sources)


def test_every_candidate_retains_edition_translation_and_source_limits() -> None:
    _design, plans = _freeze()
    sources = [item for plan in plans for item in plan.candidate_sources]
    assert len(sources) == 8
    assert len({item.source_id for item in sources}) == 8
    assert all(item.translation_lineage for item in sources)
    assert all(item.access_and_license for item in sources)
    assert all(len(item.known_pre_acquisition_limits) >= 2 for item in sources)
    assert all(item.work_id != item.source_id for item in sources)
    assert "fr_morris_necker_1789" in {item.source_id for item in sources}
    assert "fr_jefferson_madison_1789" not in {item.source_id for item in sources}


def test_locator_correction_is_hash_bound_and_role_preserving() -> None:
    base = load_ncase_source_cohort_specification(SPECIFICATION_PATH)
    correction = load_ncase_source_cohort_correction(CORRECTION_PATH)
    effective = apply_ncase_source_cohort_correction(base, correction)
    france = next(item for item in effective.cases if item.case_id.startswith("case_829"))
    replacement = next(
        item for item in france.candidate_sources if item.source_id == "fr_morris_necker_1789"
    )
    assert replacement.source_role == "external_observer"
    external = next(
        item
        for item in france.source_role_dispositions
        if item.source_role == "external_observer"
    )
    assert external.source_ids == ["fr_morris_necker_1789"]


def test_ncase_study_drift_fails_before_source_plan_materialization() -> None:
    study = RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text("utf-8"))
    with pytest.raises(
        NCaseSourceCohortContractError,
        match="supplied N-case study digest is invalid",
    ):
        freeze_ncase_source_cohort(
            study=study,
            study_sha256="0" * 64,
            case_definitions=load_case_definitions(INVENTORY_PATH),
            specification=apply_ncase_source_cohort_correction(
                load_ncase_source_cohort_specification(SPECIFICATION_PATH),
                load_ncase_source_cohort_correction(CORRECTION_PATH),
            ),
        )


def test_inventory_boundary_drift_fails_closed(tmp_path: Path) -> None:
    inventory = json.loads(INVENTORY_PATH.read_text("utf-8"))
    france = next(
        item
        for item in inventory["cases"]
        if item["case_id"] == "case_829e1f5a806ecf64cd5d"
    )
    france["temporal_end"] = "1794-07-28"
    changed = tmp_path / "case_inventory.json"
    changed.write_text(json.dumps(inventory), encoding="utf-8")
    study = RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text("utf-8"))
    with pytest.raises(
        NCaseSourceCohortContractError,
        match="N-case study and inventory case boundary differ",
    ):
        freeze_ncase_source_cohort(
            study=study,
            study_sha256=sha256_json(study),
            case_definitions=load_case_definitions(changed),
            specification=apply_ncase_source_cohort_correction(
                load_ncase_source_cohort_specification(SPECIFICATION_PATH),
                load_ncase_source_cohort_correction(CORRECTION_PATH),
            ),
        )


@pytest.mark.plans(44)
def test_packet_completion_adds_two_exact_needs_per_cohort_case() -> None:
    design, plans = _freeze_packet_completion()
    assert design.design_id == "france_hungary_complete_source_packets_v1"
    assert design.expectation.expectation_id == (
        "authority_displacement_and_coercive_reorganization"
    )
    assert len(plans) == 4
    assert {item.case.case_id for item in plans} == {
        "case_829e1f5a806ecf64cd5d",
        "case_df5e5dd293f3bf14155c",
    }
    assert all(
        sum(other.case.case_id == plan.case.case_id for other in plans) == 2
        for plan in plans
    )
    assert sum(len(item.candidate_sources) for item in plans) == 11


def test_packet_completion_is_bound_to_terminal_upstream_manifest() -> None:
    study = RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text("utf-8"))
    upstream_manifest = RevolutionCaseSourceManifest.model_validate_json(
        (UPSTREAM_ROOT / "manifest.json").read_text("utf-8")
    )
    upstream_design = ComparativeSourceDesign.model_validate_json(
        (UPSTREAM_ROOT / "comparative_source_design.json").read_text("utf-8")
    )
    with pytest.raises(
        NCaseSourceCohortContractError,
        match="upstream source manifest digest drift",
    ):
        freeze_ncase_source_packet_completion(
            study=study,
            study_sha256=sha256_json(study),
            case_definitions=load_case_definitions(INVENTORY_PATH),
            upstream_manifest=upstream_manifest,
            upstream_manifest_sha256="0" * 64,
            upstream_design=upstream_design,
            specification=apply_ncase_source_packet_correction(
                load_ncase_source_packet_specification(PACKET_SPECIFICATION_PATH),
                load_ncase_source_packet_correction(PACKET_CORRECTION_PATH),
            ),
        )


def test_packet_locator_correction_preserves_work_need_and_role() -> None:
    base = load_ncase_source_packet_specification(PACKET_SPECIFICATION_PATH)
    effective = apply_ncase_source_packet_correction(
        base, load_ncase_source_packet_correction(PACKET_CORRECTION_PATH)
    )
    need = next(
        item
        for item in effective.needs
        if item.need_id == "fr_institutional_phase_transitions"
    )
    replacement = next(
        item
        for item in need.candidate_sources
        if item.source_id == "fr_constitution_1791_elysee"
    )
    assert replacement.work_id == "fr_work_constitution_1791"
    assert replacement.source_role == "incumbent_official"
    assert "fr_constitution_1791_perpignan" not in {
        item.source_id for item in need.candidate_sources
    }
