from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pt.revolution_case_trace import sha256_json
from pt.revolution_ncase_source_development import (
    freeze_ncase_source_cohort,
    freeze_ncase_source_packet_completion,
    load_case_definitions,
    load_ncase_source_cohort_specification,
    load_ncase_source_packet_specification,
)
from pt.revolution_ncase_study import (
    FEBRUARY_1917_CASE_ID,
    RUSSIA_1905_CASE_ID,
    RevolutionNCaseStudy,
)
from pt.revolution_source_development import sha256_path
from pt.schemas_study import ComparativeSourceDesign, RevolutionCaseSourceManifest
from scripts.run_revolution_source_packets import parse_args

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
STUDY_PATH = DATA_ROOT / "ncase_studies/plan044_adoption_v3/study.json"
INVENTORY_PATH = DATA_ROOT / "reconciliation/plan038_identity_v1/case_inventory.json"
SPECIFICATION_PATH = (
    ROOT
    / "input_text/revolution_study/russia_1905_february_1917_source_cohort_v1.json"
)
PACKET_SPECIFICATION_PATH = (
    ROOT
    / "input_text/revolution_study/"
    "russia_1905_february_1917_source_packet_completion_v1.json"
)
EAST_GERMANY_VELVET_SPECIFICATION_PATH = (
    ROOT
    / "input_text/revolution_study/east_germany_velvet_source_cohort_v1.json"
)
EAST_GERMANY_VELVET_PACKET_SPECIFICATION_PATH = (
    ROOT
    / "input_text/revolution_study/"
    "east_germany_velvet_source_packet_completion_v1.json"
)
IRAN_MAY1968_SPECIFICATION_PATH = (
    ROOT
    / "input_text/revolution_study/iran_may1968_boundary_source_cohort_v1.json"
)
IRAN_MAY1968_PACKET_SPECIFICATION_PATH = (
    ROOT
    / "input_text/revolution_study/iran_may1968_source_packet_completion_v1.json"
)
IRAN_MAY1968_UPSTREAM_ROOT = (
    DATA_ROOT / "source_development/plan044_iran_may1968_v1"
)
EAST_GERMANY_VELVET_UPSTREAM_ROOT = (
    DATA_ROOT / "source_development/plan044_east_germany_velvet_v1"
)
UPSTREAM_ROOT = DATA_ROOT / "source_development/plan044_russia_cohort_v1"


@pytest.mark.plans(44)
def test_russia_temporal_cohort_freezes_four_roles_per_case() -> None:
    study = RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text("utf-8"))
    specification = load_ncase_source_cohort_specification(SPECIFICATION_PATH)
    design, plans = freeze_ncase_source_cohort(
        study=study,
        study_sha256=sha256_json(study),
        case_definitions=load_case_definitions(INVENTORY_PATH),
        specification=specification,
    )

    assert design.design_id == "russia_1905_february_1917_source_cohort_v1"
    assert {item.case.case_id for item in plans} == {
        RUSSIA_1905_CASE_ID,
        FEBRUARY_1917_CASE_ID,
    }
    assert all(len(item.candidate_sources) == 4 for item in plans)
    assert all(
        {item.source_role for item in plan.source_role_dispositions}
        == {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }
        for plan in plans
    )
    assert any(
        "dependent same-polity temporal comparison" in item
        for item in specification.non_claims
    )


def test_russia_candidates_are_direct_and_not_admitted_evidence() -> None:
    specification = load_ncase_source_cohort_specification(SPECIFICATION_PATH)
    candidates = [
        source for case in specification.cases for source in case.candidate_sources
    ]

    assert len(candidates) == 8
    assert len({item.source_id for item in candidates}) == 8
    assert all(item.requested_url.startswith("https://") for item in candidates)
    assert all(item.source_use == "case_evidence_candidate" for item in candidates)
    assert all(len(item.known_pre_acquisition_limits) >= 2 for item in candidates)
    assert all(item.translation_lineage for item in candidates)


@pytest.mark.plans(44)
def test_east_germany_velvet_cohort_freezes_four_roles_per_case() -> None:
    study_path = DATA_ROOT / "ncase_studies/plan044_adoption_v5/study.json"
    study = RevolutionNCaseStudy.model_validate_json(study_path.read_text("utf-8"))
    specification = load_ncase_source_cohort_specification(
        EAST_GERMANY_VELVET_SPECIFICATION_PATH
    )
    design, plans = freeze_ncase_source_cohort(
        study=study,
        study_sha256=sha256_json(study),
        case_definitions=load_case_definitions(INVENTORY_PATH),
        specification=specification,
    )

    assert design.design_id == "east_germany_velvet_source_cohort_v1"
    assert len(plans) == 2
    assert all(len(item.candidate_sources) == 4 for item in plans)
    assert all(
        {item.source_role for item in plan.source_role_dispositions}
        == {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }
        for plan in plans
    )


@pytest.mark.plans(44)
def test_iran_may1968_boundary_cohort_freezes_four_roles_per_case() -> None:
    study_path = DATA_ROOT / "ncase_studies/plan044_adoption_v7/study.json"
    study = RevolutionNCaseStudy.model_validate_json(study_path.read_text("utf-8"))
    specification = load_ncase_source_cohort_specification(
        IRAN_MAY1968_SPECIFICATION_PATH
    )
    design, plans = freeze_ncase_source_cohort(
        study=study,
        study_sha256=sha256_json(study),
        case_definitions=load_case_definitions(INVENTORY_PATH),
        specification=specification,
    )

    assert design.design_id == "iran_may1968_boundary_source_cohort_v1"
    assert len(plans) == 2
    assert all(len(item.candidate_sources) == 4 for item in plans)
    assert all(
        {item.source_role for item in plan.source_role_dispositions}
        == {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }
        for plan in plans
    )
    assert any(
        "construct-boundary exclusion" in item
        for item in specification.non_claims
    )


@pytest.mark.plans(44)
def test_iran_may1968_packet_completion_targets_reviewed_gaps() -> None:
    study_path = DATA_ROOT / "ncase_studies/plan044_adoption_v7/study.json"
    study = RevolutionNCaseStudy.model_validate_json(study_path.read_text("utf-8"))
    upstream_manifest = RevolutionCaseSourceManifest.model_validate_json(
        (IRAN_MAY1968_UPSTREAM_ROOT / "manifest.json").read_text("utf-8")
    )
    upstream_design = ComparativeSourceDesign.model_validate_json(
        (IRAN_MAY1968_UPSTREAM_ROOT / "comparative_source_design.json").read_text(
            "utf-8"
        )
    )
    design, plans = freeze_ncase_source_packet_completion(
        study=study,
        study_sha256=sha256_json(study),
        case_definitions=load_case_definitions(INVENTORY_PATH),
        upstream_manifest=upstream_manifest,
        upstream_manifest_sha256=sha256_path(
            IRAN_MAY1968_UPSTREAM_ROOT / "manifest.json"
        ),
        upstream_design=upstream_design,
        specification=load_ncase_source_packet_specification(
            IRAN_MAY1968_PACKET_SPECIFICATION_PATH
        ),
    )

    assert design.design_id == "iran_may1968_complete_source_packets_v1"
    assert len(plans) == 4
    assert sum(len(item.candidate_sources) for item in plans) == 7
    assert {item.focal_need.need_id for item in plans} == {
        "iran1978_incumbent_authority_records",
        "iran1979_military_endpoint",
        "france1968_incumbent_external_authority",
        "france1968_electoral_endpoint",
    }


@pytest.mark.plans(44)
def test_east_germany_velvet_packet_completion_targets_reviewed_gaps() -> None:
    study_path = DATA_ROOT / "ncase_studies/plan044_adoption_v5/study.json"
    study = RevolutionNCaseStudy.model_validate_json(study_path.read_text("utf-8"))
    upstream_manifest = RevolutionCaseSourceManifest.model_validate_json(
        (EAST_GERMANY_VELVET_UPSTREAM_ROOT / "manifest.json").read_text("utf-8")
    )
    upstream_design = ComparativeSourceDesign.model_validate_json(
        (
            EAST_GERMANY_VELVET_UPSTREAM_ROOT / "comparative_source_design.json"
        ).read_text("utf-8")
    )
    design, plans = freeze_ncase_source_packet_completion(
        study=study,
        study_sha256=sha256_json(study),
        case_definitions=load_case_definitions(INVENTORY_PATH),
        upstream_manifest=upstream_manifest,
        upstream_manifest_sha256=sha256_path(
            EAST_GERMANY_VELVET_UPSTREAM_ROOT / "manifest.json"
        ),
        upstream_design=upstream_design,
        specification=load_ncase_source_packet_specification(
            EAST_GERMANY_VELVET_PACKET_SPECIFICATION_PATH
        ),
    )

    assert design.design_id == "east_germany_velvet_complete_source_packets_v1"
    assert len(plans) == 4
    assert sum(len(item.candidate_sources) for item in plans) == 4
    assert {item.focal_need.need_id for item in plans} == {
        "gdr1953_domestic_command_transmission",
        "gdr1953_archival_endpoint",
        "cz1989_army_security_implementation",
        "cz1989_slovak_regional_counterperspective",
    }


@pytest.mark.plans(44)
def test_russia_packet_completion_targets_observed_review_gaps() -> None:
    study = RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text("utf-8"))
    upstream_manifest = RevolutionCaseSourceManifest.model_validate_json(
        (UPSTREAM_ROOT / "manifest.json").read_text("utf-8")
    )
    upstream_design = ComparativeSourceDesign.model_validate_json(
        (UPSTREAM_ROOT / "comparative_source_design.json").read_text("utf-8")
    )
    design, plans = freeze_ncase_source_packet_completion(
        study=study,
        study_sha256=sha256_json(study),
        case_definitions=load_case_definitions(INVENTORY_PATH),
        upstream_manifest=upstream_manifest,
        upstream_manifest_sha256=sha256_path(UPSTREAM_ROOT / "manifest.json"),
        upstream_design=upstream_design,
        specification=load_ncase_source_packet_specification(
            PACKET_SPECIFICATION_PATH
        ),
    )

    assert design.design_id == (
        "russia_1905_february_1917_complete_source_packets_v1"
    )
    assert len(plans) == 4
    assert sum(len(item.candidate_sources) for item in plans) == 5
    assert {
        item.focal_need.need_id for item in plans
    } == {
        "ru1905_participant_military_substance",
        "ru1905_june_1907_endpoint",
        "ru1917_military_elite_counterperspective",
        "ru1917_september_boundary_endpoint",
    }


def test_source_packet_recovery_accepts_distinct_manifest_bound_trace_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_revolution_source_packets.py",
            "--resume-source-trace-id",
            "cohort_source_v1",
            "--trace-id",
            "cohort_recovery_v1",
        ],
    )

    args = parse_args()

    assert args.resume_source_trace_id == "cohort_source_v1"
    assert args.trace_id == "cohort_recovery_v1"


def test_source_packet_recovery_rejects_same_trace_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_revolution_source_packets.py",
            "--resume-source-trace-id",
            "same_trace",
            "--trace-id",
            "same_trace",
        ],
    )

    with pytest.raises(ValueError, match="must differ"):
        parse_args()


def test_packet_review_prompt_states_corrected_finding_contract() -> None:
    prompt = (ROOT / "pt/prompts/revolution_source_packet_review.yaml").read_text(
        "utf-8"
    )

    assert "accepted need, set `corrected_bounded_finding` to null" in prompt
    assert "`downgrade_to_source_limited` need, supply a nonempty" in prompt
    assert "If any need is\n        source-limited or downgraded" in prompt
