"""N-case source-cohort adoption over the accepted source-development contracts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import CaseSourcePlanInput, sha256_json
from pt.schemas_study import (
    CaseDefinition,
    CaseSourcePlan,
    ComparativeExpectation,
    ComparativeSourceDesign,
    SourceDevelopmentNeed,
    SourceDesignCase,
    SourceRole,
    SourceCandidateSpec,
    RevolutionCaseSourceManifest,
    StrictStudyModel,
)


_SHA256_PATTERN = r"^[0-9a-f]{64}$"
_ALL_SOURCE_ROLES: tuple[SourceRole, ...] = (
    "incumbent_official",
    "challenger_participant",
    "external_observer",
    "scholarly_historiography",
)
_ALL_SOURCE_ROLE_SET = set(_ALL_SOURCE_ROLES)


class NCaseSourceCohortContractError(ValueError):
    """Raised when N-case, inventory, or source-cohort lineage drifts."""


class NCaseSourcePlanInput(CaseSourcePlanInput):
    """Case input with the new cohort-owned focal source need."""

    focal_need: SourceDevelopmentNeed

    @model_validator(mode="after")
    def _coherent_focal_need(self) -> NCaseSourcePlanInput:
        if (
            self.focal_need.case_id != self.case_id
            or self.focal_need.need_id != self.need_id
        ):
            raise ValueError("focal need lineage differs from N-case source input")
        return self


class NCaseSourceCohortSpecification(StrictStudyModel):
    """Researcher-frozen source inputs for one N-case execution cohort."""

    schema_version: Literal["revolution-ncase-source-cohort-specification/v1"]
    study_id: str = Field(min_length=1)
    cohort_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    ncase_study_sha256: str = Field(pattern=_SHA256_PATTERN)
    accepted_selection_sha256: str = Field(pattern=_SHA256_PATTERN)
    frozen_at: AwareDatetime
    expectation: ComparativeExpectation
    shared_constructs: list[str] = Field(min_length=1)
    shared_questions: list[str] = Field(min_length=1)
    asymmetry_policy: str = Field(min_length=1)
    stopping_policy: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)
    cases: list[NCaseSourcePlanInput] = Field(min_length=2, max_length=4)

    @model_validator(mode="after")
    def _coherent_cohort(self) -> NCaseSourceCohortSpecification:
        case_ids = [item.case_id for item in self.cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("source cohort repeats a case ID")
        for item in self.cases:
            roles = {
                disposition.source_role
                for disposition in item.source_role_dispositions
            }
            if roles != _ALL_SOURCE_ROLE_SET:
                raise ValueError("every cohort case must retain all four source roles")
        return self


class NCaseSourceCohortCorrection(StrictStudyModel):
    """One hash-bound locator correction after an observed retrieval failure."""

    schema_version: Literal["revolution-ncase-source-cohort-correction/v1"]
    base_specification_sha256: str = Field(pattern=_SHA256_PATTERN)
    corrected_at: AwareDatetime
    failed_source_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    failure: str = Field(min_length=1)
    replacement: SourceCandidateSpec
    rationale: str = Field(min_length=1)


class NCaseSourcePacketSpecification(StrictStudyModel):
    """Two additional needs per case completing one source-development cohort."""

    schema_version: Literal["revolution-ncase-source-packet-specification/v1"]
    study_id: str = Field(min_length=1)
    cohort_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    design_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    ncase_study_sha256: str = Field(pattern=_SHA256_PATTERN)
    accepted_selection_sha256: str = Field(pattern=_SHA256_PATTERN)
    upstream_source_manifest_sha256: str = Field(pattern=_SHA256_PATTERN)
    frozen_at: AwareDatetime
    shared_constructs: list[str] = Field(min_length=1)
    shared_questions: list[str] = Field(min_length=1)
    asymmetry_policy: str = Field(min_length=1)
    stopping_policy: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)
    needs: list[NCaseSourcePlanInput] = Field(min_length=4, max_length=4)

    @model_validator(mode="after")
    def _coherent_packet_completion(self) -> NCaseSourcePacketSpecification:
        need_ids = [item.need_id for item in self.needs]
        if len(need_ids) != len(set(need_ids)):
            raise ValueError("source packet specification repeats a source need")
        case_ids = [item.case_id for item in self.needs]
        if len(set(case_ids)) != 2 or any(
            case_ids.count(case_id) != 2 for case_id in set(case_ids)
        ):
            raise ValueError("source packet completion requires two needs per case")
        return self


class NCaseSourcePacketCorrection(StrictStudyModel):
    """One hash-bound locator correction for a packet-completion source."""

    schema_version: Literal["revolution-ncase-source-packet-correction/v1"]
    base_specification_sha256: str = Field(pattern=_SHA256_PATTERN)
    corrected_at: AwareDatetime
    failed_source_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    failure: str = Field(min_length=1)
    replacement: SourceCandidateSpec
    rationale: str = Field(min_length=1)


def load_ncase_source_cohort_correction(
    path: Path,
) -> NCaseSourceCohortCorrection:
    try:
        return NCaseSourceCohortCorrection.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        raise NCaseSourceCohortContractError(
            f"cannot load N-case source-cohort correction: {path}"
        ) from exc


def apply_ncase_source_cohort_correction(
    specification: NCaseSourceCohortSpecification,
    correction: NCaseSourceCohortCorrection,
) -> NCaseSourceCohortSpecification:
    """Replace only one failed locator while preserving case, need, and role."""

    if sha256_json(specification) != correction.base_specification_sha256:
        raise NCaseSourceCohortContractError("source-cohort correction base drift")
    matches = [
        (case_index, source_index, source)
        for case_index, case in enumerate(specification.cases)
        for source_index, source in enumerate(case.candidate_sources)
        if source.source_id == correction.failed_source_id
    ]
    if len(matches) != 1:
        raise NCaseSourceCohortContractError(
            "source-cohort correction must identify one frozen source"
        )
    case_index, source_index, failed = matches[0]
    replacement = correction.replacement
    if (
        replacement.case_id != failed.case_id
        or replacement.need_id != failed.need_id
        or replacement.source_role != failed.source_role
    ):
        raise NCaseSourceCohortContractError(
            "source-cohort correction must preserve case, need, and source role"
        )
    case = specification.cases[case_index]
    candidates = list(case.candidate_sources)
    candidates[source_index] = replacement
    dispositions = [
        item.model_copy(
            update={
                "source_ids": [
                    replacement.source_id
                    if source_id == failed.source_id
                    else source_id
                    for source_id in item.source_ids
                ]
            }
        )
        for item in case.source_role_dispositions
    ]
    cases = list(specification.cases)
    cases[case_index] = case.model_copy(
        update={
            "candidate_sources": candidates,
            "source_role_dispositions": dispositions,
        }
    )
    return NCaseSourceCohortSpecification.model_validate(
        specification.model_copy(
            update={"frozen_at": correction.corrected_at, "cases": cases}
        ).model_dump(mode="python")
    )


def load_ncase_source_cohort_specification(
    path: Path,
) -> NCaseSourceCohortSpecification:
    try:
        return NCaseSourceCohortSpecification.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        raise NCaseSourceCohortContractError(
            f"cannot load N-case source-cohort specification: {path}"
        ) from exc


def load_ncase_source_packet_specification(
    path: Path,
) -> NCaseSourcePacketSpecification:
    try:
        return NCaseSourcePacketSpecification.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        raise NCaseSourceCohortContractError(
            f"cannot load N-case source-packet specification: {path}"
        ) from exc


def load_ncase_source_packet_correction(
    path: Path,
) -> NCaseSourcePacketCorrection:
    try:
        return NCaseSourcePacketCorrection.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        raise NCaseSourceCohortContractError(
            f"cannot load N-case source-packet correction: {path}"
        ) from exc


def apply_ncase_source_packet_correction(
    specification: NCaseSourcePacketSpecification,
    correction: NCaseSourcePacketCorrection,
) -> NCaseSourcePacketSpecification:
    """Replace one failed locator without changing its case, need, or role."""

    if sha256_json(specification) != correction.base_specification_sha256:
        raise NCaseSourceCohortContractError("source-packet correction base drift")
    matches = [
        (need_index, source_index, source)
        for need_index, need in enumerate(specification.needs)
        for source_index, source in enumerate(need.candidate_sources)
        if source.source_id == correction.failed_source_id
    ]
    if len(matches) != 1:
        raise NCaseSourceCohortContractError(
            "source-packet correction must identify one frozen source"
        )
    need_index, source_index, failed = matches[0]
    replacement = correction.replacement
    if (
        replacement.case_id != failed.case_id
        or replacement.need_id != failed.need_id
        or replacement.source_role != failed.source_role
    ):
        raise NCaseSourceCohortContractError(
            "source-packet correction must preserve case, need, and source role"
        )
    need = specification.needs[need_index]
    sources = list(need.candidate_sources)
    sources[source_index] = replacement
    dispositions = [
        item.model_copy(
            update={
                "source_ids": [
                    replacement.source_id
                    if source_id == failed.source_id
                    else source_id
                    for source_id in item.source_ids
                ]
            }
        )
        for item in need.source_role_dispositions
    ]
    needs = list(specification.needs)
    needs[need_index] = need.model_copy(
        update={
            "candidate_sources": sources,
            "source_role_dispositions": dispositions,
        }
    )
    return NCaseSourcePacketSpecification.model_validate(
        specification.model_copy(
            update={"frozen_at": correction.corrected_at, "needs": needs}
        ).model_dump(mode="python")
    )


def load_case_definitions(path: Path) -> list[CaseDefinition]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return [CaseDefinition.model_validate(item) for item in payload["cases"]]
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise NCaseSourceCohortContractError(
            f"cannot load case inventory: {path}"
        ) from exc


def freeze_ncase_source_cohort(
    *,
    study: RevolutionNCaseStudy,
    study_sha256: str,
    case_definitions: list[CaseDefinition],
    specification: NCaseSourceCohortSpecification,
) -> tuple[ComparativeSourceDesign, list[CaseSourcePlan]]:
    """Bind one source cohort to the exact accepted N-case study and inventory."""

    if sha256_json(study) != study_sha256:
        raise NCaseSourceCohortContractError("supplied N-case study digest is invalid")
    if specification.ncase_study_sha256 != study_sha256:
        raise NCaseSourceCohortContractError("N-case study semantic digest drift")
    if specification.study_id != study.study_id:
        raise NCaseSourceCohortContractError("N-case study identity drift")
    selected_sha256 = study.accepted_selection.semantic_sha256
    if selected_sha256 is None:
        raise NCaseSourceCohortContractError(
            "accepted N-case selection lacks a semantic digest"
        )
    if specification.accepted_selection_sha256 != selected_sha256:
        raise NCaseSourceCohortContractError("accepted selection semantic digest drift")

    cohort_by_id = {item.cohort_id: item for item in study.source_cohorts}
    if specification.cohort_id not in cohort_by_id:
        raise NCaseSourceCohortContractError("unknown N-case source cohort")
    adopted_cohort = cohort_by_id[specification.cohort_id]
    specification_case_ids = [item.case_id for item in specification.cases]
    if set(specification_case_ids) != set(adopted_cohort.case_ids):
        raise NCaseSourceCohortContractError(
            "source specification must cover the adopted cohort exactly"
        )
    if specification.shared_questions != adopted_cohort.shared_questions:
        raise NCaseSourceCohortContractError("adopted shared questions drift")

    cases_by_id = {item.case_id: item for item in case_definitions}
    missing = sorted(set(specification_case_ids) - set(cases_by_id))
    if missing:
        raise NCaseSourceCohortContractError(
            f"cohort cases are missing from the accepted inventory: {missing}"
        )
    study_cases = {item.case_id: item for item in study.cases}
    for case_id in specification_case_ids:
        study_case = study_cases.get(case_id)
        inventory_case = cases_by_id[case_id]
        if study_case is None or study_case.source_cohort_id != specification.cohort_id:
            raise NCaseSourceCohortContractError(
                f"{case_id}: N-case study does not assign the frozen cohort"
            )
        if (
            study_case.episode_name != inventory_case.episode_name
            or study_case.temporal_start != inventory_case.temporal_start
            or study_case.temporal_end != inventory_case.temporal_end
            or study_case.provisional_outcome != inventory_case.provisional_outcome
        ):
            raise NCaseSourceCohortContractError(
                f"{case_id}: N-case study and inventory case boundary differ"
            )

    design = ComparativeSourceDesign(
        schema_version="revolution-comparative-source-design/v1",
        design_id=specification.cohort_id,
        selected_set_sha256=selected_sha256,
        selected_cases=[
            SourceDesignCase(
                case_id=cases_by_id[case_id].case_id,
                episode_name=cases_by_id[case_id].episode_name,
                temporal_start=cases_by_id[case_id].temporal_start,
                temporal_end=cases_by_id[case_id].temporal_end,
                provisional_outcome=cases_by_id[case_id].provisional_outcome,
            )
            for case_id in specification_case_ids
        ],
        expectation=specification.expectation,
        shared_constructs=specification.shared_constructs,
        shared_questions=specification.shared_questions,
        admissible_source_roles=list(_ALL_SOURCE_ROLES),
        criticism_dimensions=[
            "authenticity",
            "standpoint",
            "incentives",
            "access",
            "retrospective_bias",
            "strategic_silence",
            "survival_selection",
            "translation",
            "dependence",
            "need_fit",
        ],
        asymmetry_policy=specification.asymmetry_policy,
        stopping_policy=specification.stopping_policy,
        non_claims=specification.non_claims,
        status="frozen",
        frozen_at=specification.frozen_at,
    )
    design_sha256 = sha256_json(design)
    plans = [
        CaseSourcePlan(
            schema_version="revolution-case-source-plan/v1",
            plan_id=f"plan_{item.need_id}",
            comparative_design_sha256=design_sha256,
            selected_set_sha256=selected_sha256,
            case=cases_by_id[item.case_id],
            focal_need=item.focal_need,
            expected_trace_production=item.expected_trace_production,
            inclusion_rules=item.inclusion_rules,
            exclusion_rules=item.exclusion_rules,
            candidate_sources=item.candidate_sources,
            source_role_dispositions=item.source_role_dispositions,
            lifecycle="frozen",
        )
        for item in specification.cases
    ]
    return design, plans


def freeze_ncase_source_packet_completion(
    *,
    study: RevolutionNCaseStudy,
    study_sha256: str,
    case_definitions: list[CaseDefinition],
    upstream_manifest: RevolutionCaseSourceManifest,
    upstream_manifest_sha256: str,
    upstream_design: ComparativeSourceDesign,
    specification: NCaseSourcePacketSpecification,
) -> tuple[ComparativeSourceDesign, list[CaseSourcePlan]]:
    """Bind two new needs per case to one exact terminal source cohort."""

    if sha256_json(study) != study_sha256:
        raise NCaseSourceCohortContractError("supplied N-case study digest is invalid")
    if specification.ncase_study_sha256 != study_sha256:
        raise NCaseSourceCohortContractError("N-case study semantic digest drift")
    if specification.study_id != study.study_id:
        raise NCaseSourceCohortContractError("N-case study identity drift")
    selected_sha256 = study.accepted_selection.semantic_sha256
    if selected_sha256 is None or specification.accepted_selection_sha256 != selected_sha256:
        raise NCaseSourceCohortContractError("accepted selection semantic digest drift")
    if specification.upstream_source_manifest_sha256 != upstream_manifest_sha256:
        raise NCaseSourceCohortContractError("upstream source manifest digest drift")
    if upstream_manifest.lifecycle not in {"accepted", "source_limited"}:
        raise NCaseSourceCohortContractError("upstream source cohort is not terminal")
    if upstream_manifest.comparative_design.sha256 == "0" * 64:
        raise NCaseSourceCohortContractError("invalid upstream source-design digest")

    cohort_by_id = {item.cohort_id: item for item in study.source_cohorts}
    adopted = cohort_by_id.get(specification.cohort_id)
    if adopted is None:
        raise NCaseSourceCohortContractError("unknown N-case source cohort")
    case_ids = [item.case_id for item in specification.needs]
    if set(case_ids) != set(adopted.case_ids):
        raise NCaseSourceCohortContractError(
            "source-packet needs must cover the adopted cohort exactly"
        )
    upstream_case_ids = {item.case_id for item in upstream_manifest.cases}
    if set(case_ids) != upstream_case_ids:
        raise NCaseSourceCohortContractError(
            "source-packet needs differ from the upstream source cohort"
        )
    if specification.shared_constructs != upstream_design.shared_constructs:
        raise NCaseSourceCohortContractError("shared source constructs drift")
    if specification.shared_questions != upstream_design.shared_questions:
        raise NCaseSourceCohortContractError("shared source questions drift")

    cases_by_id = {item.case_id: item for item in case_definitions}
    if not set(case_ids) <= set(cases_by_id):
        raise NCaseSourceCohortContractError("source cohort case missing from inventory")
    design = ComparativeSourceDesign(
        schema_version="revolution-comparative-source-design/v1",
        design_id=specification.design_id,
        selected_set_sha256=selected_sha256,
        selected_cases=list(upstream_design.selected_cases),
        expectation=upstream_design.expectation,
        shared_constructs=list(specification.shared_constructs),
        shared_questions=list(specification.shared_questions),
        admissible_source_roles=list(_ALL_SOURCE_ROLES),
        criticism_dimensions=list(upstream_design.criticism_dimensions),
        asymmetry_policy=specification.asymmetry_policy,
        stopping_policy=specification.stopping_policy,
        non_claims=list(specification.non_claims),
        status="frozen",
        frozen_at=specification.frozen_at,
    )
    design_sha256 = sha256_json(design)
    plans = [
        CaseSourcePlan(
            schema_version="revolution-case-source-plan/v1",
            plan_id=f"plan_{item.need_id}",
            comparative_design_sha256=design_sha256,
            selected_set_sha256=selected_sha256,
            case=cases_by_id[item.case_id],
            focal_need=item.focal_need,
            expected_trace_production=list(item.expected_trace_production),
            inclusion_rules=list(item.inclusion_rules),
            exclusion_rules=list(item.exclusion_rules),
            candidate_sources=list(item.candidate_sources),
            source_role_dispositions=list(item.source_role_dispositions),
            lifecycle="frozen",
        )
        for item in specification.needs
    ]
    return design, plans
