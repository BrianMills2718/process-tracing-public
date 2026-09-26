from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from pydantic import ValidationError

from pt.revolution_full_case_projection import (
    ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    BLOCK_REQUIRED_CONSTRUCTS,
    COMMON_QUESTION_IDS,
    MAY_1968_CASE_ID,
    BlockEligibility,
    BoundaryAndOutcome,
    CommonQuestionAnswer,
    ComparativeConstructEntry,
    ComparativeNextEvidence,
    FullCaseComparativeProjection,
    FullCaseComparativeProjectionAudit,
    FullCaseComparativeProjectionRepair,
    FullCaseComparativeSourceCatalog,
    FullCaseFinding,
    FullCaseMechanismSurface,
    FullCaseNextEvidenceSurface,
    FullCaseProjectionContractError,
    FullCaseRivalRelationshipSurface,
    LocalRivalDisposition,
    LocalRivalRelationship,
    LocalRivalSummary,
    OutcomeComponent,
    ProjectionFindingRef,
    ProjectionAuditItem,
    ProjectionMechanismRef,
    SensitivityInput,
    SourceAndContextLimits,
    apply_projection_repair,
    bind_projection_audit_target_ids,
    bind_projection_repair_lineage,
    conservatively_bind_projection_to_source,
    conservatively_complete_projection_audit,
    load_projection_file,
    load_terminal_projection_registry,
    materialize_accepted_projection,
    materialize_projection_reaudit,
    materialize_terminal_projection_set,
    projection_audit_targets,
    validate_projection_audit,
    validate_projection_against_source,
    validate_projection_against_study,
)
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import sha256_json
from pt.revolution_full_case_projection_producer import (
    render_projection_audit_prompt,
    render_projection_reaudit_prompt,
)

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.



DATA_ROOT = Path.home() / "projects/data/process_tracing"
TERMINAL_REGISTRY_PATH = (
    Path(__file__).parents[1]
    / "input_text/revolution_study/plan044_terminal_projection_inputs_v1.json"
)
STUDY_PATH = DATA_ROOT / "revolution_study/v1/ncase_studies/plan044_adoption_v8/study.json"
CONTRACT_PATH = (
    Path(__file__).parents[1]
    / "docs/research/TEN_CASE_COMPARATIVE_METHOD_CONTRACT.md"
)
ROMANIA_CASE_ID = "case_10ab0a304e6c740a3a19"
MYANMAR_CASE_ID = "case_0dd48cb9920ee1627483"
ROMANIA_ANCHOR_ID = "anchor_ro_scurtu_revolution_2010_0011"
MYANMAR_ANCHOR_ID = "anchor_mm_usdos_human_rights_1988_0001"
PROTOCOL_SHA256 = ACCEPTED_COMPARATIVE_PROTOCOL_SHA256
pytestmark = [pytest.mark.plans(44), requires_data_root]


def test_accepted_protocol_digest_matches_contract() -> None:
    assert hashlib.sha256(CONTRACT_PATH.read_bytes()).hexdigest() == PROTOCOL_SHA256


def _study() -> RevolutionNCaseStudy:
    return RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text(encoding="utf-8"))


def _anchor(case_id: str) -> str:
    if case_id == ROMANIA_CASE_ID:
        return ROMANIA_ANCHOR_ID
    if case_id == MYANMAR_CASE_ID:
        return MYANMAR_ANCHOR_ID
    return f"anchor_{case_id.removeprefix('case_')}"


def _source_and_projection(study: RevolutionNCaseStudy, case_id: str):
    case = next(item for item in study.cases if item.case_id == case_id)
    anchor_id = _anchor(case_id)
    full_case_sha256 = hashlib.sha256(f"full-case:{case_id}".encode()).hexdigest()
    source_packet_sha256 = hashlib.sha256(f"source-packet:{case_id}".encode()).hexdigest()
    block_ids = [
        item.block_id for item in study.comparison_blocks if case_id in item.case_ids
    ]
    finding_specs = [
        ("finding_outcome", "outcome"),
        ("finding_mobilization", "mobilization"),
        ("finding_coercion", "coercion"),
        ("finding_elites", "elite_alignment"),
        ("finding_external", "external_path"),
        ("finding_sequence", "sequence"),
        ("finding_rivals", "rival_appraisal"),
        ("finding_limits", "source_limit"),
    ]
    findings = [
        FullCaseFinding(
            finding_id=finding_id,
            finding_kind=finding_kind,
            status="contested",
            statement=f"Fixture-only accepted finding for {case.episode_name}.",
            evidence_anchor_ids=[anchor_id],
        )
        for finding_id, finding_kind in finding_specs
    ]
    source = FullCaseComparativeSourceCatalog(
        schema_version="full-case-comparative-source-catalog/v1",
        case_id=case_id,
        episode_name=case.episode_name,
        full_case_semantic_sha256=full_case_sha256,
        source_packet_sha256=source_packet_sha256,
        full_case_status="source_limited_complete",
        findings=findings,
        mechanism_surfaces=[
            FullCaseMechanismSurface(
                surface_id="critical_transition",
                surface_kind="edge",
                status="contested_causal_link",
                statement="The fixture preserves a contested transition.",
                evidence_anchor_ids=[anchor_id],
            )
        ],
        rival_relationships=[
            FullCaseRivalRelationshipSurface(
                relationship_id="local_relationship",
                left_rival_id="local_rival_a",
                right_rival_id="local_rival_b",
                relationship_types=["mutually_exclusive"],
                case_interpretation="The fixture preserves one frozen relationship.",
            )
        ],
        local_rival_ids=["local_rival_a", "local_rival_b"],
        focused_block_ids=block_ids,
        nonclaims=["Fixture findings are not historical conclusions."],
    )

    finding_by_question = {
        "cq_outcome": "finding_outcome",
        "cq_mobilization": "finding_mobilization",
        "cq_coercion": "finding_coercion",
        "cq_elites": "finding_elites",
        "cq_external": "finding_external",
        "cq_sequence": "finding_sequence",
        "cq_rivals": "finding_rivals",
        "cq_limits": "finding_limits",
    }
    finding_refs = {
        finding_id: ProjectionFindingRef(
            finding_id=finding_id, evidence_anchor_ids=[anchor_id]
        )
        for finding_id, _ in finding_specs
    }
    mechanism_ref = ProjectionMechanismRef(
        surface_id="critical_transition",
        surface_kind="edge",
        projected_status="contested_causal_link",
        shared_function="coercive_response",
        evidence_anchor_ids=[anchor_id],
    )
    required_constructs = sorted(
        set().union(*(BLOCK_REQUIRED_CONSTRUCTS[block_id] for block_id in block_ids))
    )
    is_boundary = case_id == MAY_1968_CASE_ID
    projection = FullCaseComparativeProjection(
        schema_version="full-case-comparative-projection/v1",
        protocol_sha256=PROTOCOL_SHA256,
        case_id=case_id,
        episode_name=case.episode_name,
        full_case_semantic_sha256=full_case_sha256,
        source_packet_sha256=source_packet_sha256,
        projection_status="accepted",
        producer_trace_id=f"fixture_projection_producer_{case_id}",
        audit_trace_id=f"fixture_projection_audit_{case_id}",
        projection_audit_sha256=hashlib.sha256(
            f"projection-audit:{case_id}".encode()
        ).hexdigest(),
        boundary_and_outcome=BoundaryAndOutcome(
            temporal_start=case.temporal_start,
            temporal_end=case.temporal_end,
            unit=case.episode_name,
            outcome_classification=case.provisional_outcome,
            selection_outcome_consistency="confirmed",
            outcome_components=[
                OutcomeComponent(
                    component_id="authority_endpoint",
                    status="contested",
                    finding="The fixture preserves a source-conditional authority endpoint.",
                    finding_refs=[finding_refs["finding_outcome"]],
                )
            ],
            alternative_boundary="One defensible narrower endpoint window.",
            outcome_coding_audit="The fixture keeps de facto and de jure authority distinct.",
        ),
        common_question_answers=[
            CommonQuestionAnswer(
                question_id=question_id,
                status="contested",
                finding=f"Fixture answer for {question_id}.",
                finding_refs=[finding_refs[finding_by_question[question_id]]],
                limits=["The fixture tests transport, not historical validity."],
            )
            for question_id in COMMON_QUESTION_IDS
        ],
        local_rival_summary=LocalRivalSummary(
            rivals=[
                LocalRivalDisposition(
                    rival_id=rival_id,
                    label=label,
                    disposition="unresolved",
                    finding_refs=[finding_refs["finding_rivals"]],
                )
                for rival_id, label in (
                    ("local_rival_a", "Local rival A"),
                    ("local_rival_b", "Local rival B"),
                )
            ],
            relationships=[
                LocalRivalRelationship(
                    left_rival_id="local_rival_a",
                    right_rival_id="local_rival_b",
                    relationship="competing",
                    rationale="The fixture requires an explicit rival relationship.",
                )
            ],
            strongest_surviving_alternative="The apparent difference may reflect source opportunity.",
            cross_case_family_ids=["xf_conjunctural_sequence"],
        ),
        construct_entries=[
            ComparativeConstructEntry(
                construct_id=construct_id,
                common_question_ids=["cq_sequence"],
                local_definition=f"Case-local meaning of {construct_id}.",
                temporal_interval=f"{case.temporal_start} to {case.temporal_end}",
                status="contested",
                finding=f"Fixture mapping for {construct_id}.",
                finding_refs=[finding_refs["finding_sequence"]],
                rival_ids=["local_rival_a", "local_rival_b"],
                mechanism_refs=[mechanism_ref],
                comparability=(
                    "construct_boundary_only" if is_boundary else "partially_comparable"
                ),
                comparability_rationale="The parent concept retains case-specific meaning.",
                source_limits=["The fixture does not establish substantive equivalence."],
            )
            for construct_id in required_constructs
        ],
        mechanism_projection=[mechanism_ref],
        source_and_context_limits=SourceAndContextLimits(
            coverage_limits=["The fixture source universe is deliberately bounded."],
            context_criticism=["The exact passage requires its surrounding context."],
            dependence_limits=["Recurrence is not independent replication."],
            translation_or_mediation_limits=["Mediation remains visible."],
        ),
        block_eligibility=[
            BlockEligibility(
                block_id=block_id,
                disposition=("construct_boundary_only" if is_boundary else "eligible"),
                rationale="The role follows the accepted N-case study.",
            )
            for block_id in block_ids
        ],
        sensitivity_inputs=[
            SensitivityInput(
                dimension=dimension,
                primary_specification="Accepted fixture specification.",
                alternative_specification="One reasonable alternative fixture specification.",
                affected_surface_ids=["critical_transition"],
                rationale="The terminal comparison must expose sensitivity qualitatively.",
            )
            for dimension in (
                "boundary",
                "construct_harmonization",
                "explanation_partition",
                "source_coverage",
            )
        ],
        next_evidence=[
            ComparativeNextEvidence(
                target_id="next_command_record",
                evidence_needed="A direct command record for the contested transition.",
                decision_it_could_change="Whether the transition remains contested.",
                availability_nonclaim="The record may not exist or be accessible.",
            )
        ],
        nonclaims=list(source.nonclaims),
    )
    return source, projection


def _proposed(projection: FullCaseComparativeProjection) -> FullCaseComparativeProjection:
    return FullCaseComparativeProjection.model_validate(
        {
            **projection.model_dump(mode="json"),
            "projection_status": "proposed",
            "producer_trace_id": "pending_producer_trace",
            "audit_trace_id": "pending_audit_trace",
            "projection_audit_sha256": "0" * 64,
        }
    )


def _projection_audit(
    proposal: FullCaseComparativeProjection,
    *,
    blocked: tuple[str, str] | None = None,
) -> FullCaseComparativeProjectionAudit:
    return FullCaseComparativeProjectionAudit(
        schema_version="full-case-comparative-projection-audit/v1",
        audit_id=f"audit_{proposal.case_id.removeprefix('case_')}",
        case_id=proposal.case_id,
        proposal_sha256=sha256_json(proposal),
        item_audits=[
            ProjectionAuditItem(
                target_kind=kind,
                target_id=target_id,
                disposition=(
                    "block_for_revision" if (kind, target_id) == blocked else "retain"
                ),
                rationale="Provider-free exhaustive projection audit fixture.",
            )
            for kind, target_id in sorted(projection_audit_targets(proposal))
        ],
        no_strengthening_audit="All statuses resolve to accepted source surfaces.",
        comparability_audit="Every required construct has an explicit disposition.",
        source_context_audit="Source and mediation limits remain visible.",
        nonclaim_audit="Full-case nonclaims survive projection.",
        disposition="blocked_for_revision" if blocked else "accepted",
        rationale="Provider-free audit fixture.",
    )


@pytest.mark.plans(44)
def test_terminal_projection_set_accepts_all_ten_exact_full_case_inputs() -> None:
    study = _study()
    pairs = [_source_and_projection(study, item.case_id) for item in study.cases]
    sources = {item.case_id: source for source, item in pairs}
    projections = [item for _, item in pairs]

    result = materialize_terminal_projection_set(
        study=study, projections=projections, sources=sources
    )

    assert len(result.projections) == 10
    assert result.protocol_sha256 == PROTOCOL_SHA256
    assert result.projection_semantic_sha256s.keys() == sources.keys()


def test_terminal_registry_binds_all_ten_accepted_projection_artifacts() -> None:
    registry, study, sources, terminal = load_terminal_projection_registry(
        registry_path=TERMINAL_REGISTRY_PATH,
        data_root=DATA_ROOT,
    )

    expected_case_ids = {item.case_id for item in study.cases}
    assert {item.case_id for item in registry.cases} == expected_case_ids
    assert set(sources) == expected_case_ids
    assert {item.case_id for item in terminal.projections} == expected_case_ids
    assert all(item.projection_status == "accepted" for item in terminal.projections)
    assert sha256_json(terminal) == (
        "bc804ce36c391339c4c2ef6be77d06695c0622b6ae99861c4e059b5fae84bc97"
    )


@pytest.mark.plans(44)
def test_romania_myanmar_fixtures_preserve_exact_anchor_and_opposite_outcome() -> None:
    study = _study()
    _, romania = _source_and_projection(study, ROMANIA_CASE_ID)
    _, myanmar = _source_and_projection(study, MYANMAR_CASE_ID)

    assert romania.boundary_and_outcome.outcome_classification == "revolutionary_transformation"
    assert myanmar.boundary_and_outcome.outcome_classification == "non_transformation"
    assert ROMANIA_ANCHOR_ID in romania.common_question_answers[0].finding_refs[0].evidence_anchor_ids
    assert MYANMAR_ANCHOR_ID in myanmar.common_question_answers[0].finding_refs[0].evidence_anchor_ids


def test_preliminary_case_trace_is_rejected_as_terminal_input() -> None:
    path = (
        DATA_ROOT
        / "revolution_study/v1/case_traces/plan041_slice_c_v1/cases"
        / ROMANIA_CASE_ID
        / "case_trace.json"
    )
    with pytest.raises(
        FullCaseProjectionContractError,
        match="preliminary CaseTrace/v1 is not a completed input",
    ):
        load_projection_file(path)


def test_projection_requires_all_eight_common_questions() -> None:
    study = _study()
    _, projection = _source_and_projection(study, ROMANIA_CASE_ID)
    payload = projection.model_dump(mode="json")
    payload["common_question_answers"].pop()

    with pytest.raises(ValidationError, match="at least 8 items"):
        FullCaseComparativeProjection.model_validate(payload)


def test_projection_cannot_invent_an_evidence_anchor() -> None:
    study = _study()
    source, projection = _source_and_projection(study, ROMANIA_CASE_ID)
    payload = projection.model_dump(mode="json")
    payload["common_question_answers"][0]["finding_refs"][0]["evidence_anchor_ids"] = [
        "anchor_not_in_full_case"
    ]
    altered = FullCaseComparativeProjection.model_validate(payload)

    with pytest.raises(FullCaseProjectionContractError, match="finding reference"):
        validate_projection_against_source(altered, source=source)


def test_projection_cannot_strengthen_an_observed_sequence_to_causation() -> None:
    study = _study()
    source, projection = _source_and_projection(study, MYANMAR_CASE_ID)
    source_payload = source.model_dump(mode="json")
    source_payload["mechanism_surfaces"][0]["status"] = "observed_sequence"
    source = FullCaseComparativeSourceCatalog.model_validate(source_payload)
    projection_payload = projection.model_dump(mode="json")
    projection_payload["mechanism_projection"][0]["projected_status"] = "supported_causal_link"
    for entry in projection_payload["construct_entries"]:
        entry["mechanism_refs"][0]["projected_status"] = "supported_causal_link"
    altered = FullCaseComparativeProjection.model_validate(projection_payload)

    with pytest.raises(FullCaseProjectionContractError, match="strengthened mechanism status"):
        validate_projection_against_source(altered, source=source)


def test_conservative_binding_only_removes_or_weakens_projection_content() -> None:
    study = _study()
    source, projection = _source_and_projection(study, ROMANIA_CASE_ID)
    non_outcome_component = OutcomeComponent(
        component_id="misplaced_mobilization",
        status="contested",
        finding="This belongs in the common-question surface, not outcome coding.",
        finding_refs=[
            ProjectionFindingRef(
                finding_id="finding_mobilization",
                evidence_anchor_ids=[ROMANIA_ANCHOR_ID],
            )
        ],
    )
    strengthened = projection.mechanism_projection[0].model_copy(
        update={
            "projected_status": "supported_causal_link",
            "evidence_anchor_ids": [ROMANIA_ANCHOR_ID, "invented_anchor"],
        }
    )
    altered = projection.model_copy(
        update={
            "boundary_and_outcome": projection.boundary_and_outcome.model_copy(
                update={
                    "outcome_components": [
                        *projection.boundary_and_outcome.outcome_components,
                        non_outcome_component,
                    ]
                }
            ),
            "mechanism_projection": [strengthened],
            "nonclaims": ["Projection-local nonclaim."],
        }
    )

    bound = conservatively_bind_projection_to_source(altered, source=source)

    validate_projection_against_source(bound, source=source)
    assert {item.component_id for item in bound.boundary_and_outcome.outcome_components} == {
        "authority_endpoint"
    }
    assert bound.mechanism_projection[0].projected_status == "contested_causal_link"
    assert bound.mechanism_projection[0].evidence_anchor_ids == [ROMANIA_ANCHOR_ID]
    assert set(source.nonclaims) <= set(bound.nonclaims)


def test_conservative_binding_corrects_only_uniquely_licensed_relationship_label() -> None:
    study = _study()
    source, projection = _source_and_projection(study, ROMANIA_CASE_ID)
    relationship_surface = source.rival_relationships[0].model_copy(
        update={"relationship_types": ["compatible", "equifinal"]}
    )
    source = source.model_copy(update={"rival_relationships": [relationship_surface]})

    bound = conservatively_bind_projection_to_source(projection, source=source)

    relationship = bound.local_rival_summary.relationships[0]
    assert relationship.relationship == "compatible"
    assert relationship_surface.case_interpretation in relationship.rationale
    assert "compatible, equifinal" in relationship.rationale
    assert "adds no ranking" in bound.local_rival_summary.strongest_surviving_alternative
    assert conservatively_bind_projection_to_source(bound, source=source) == bound
    validate_projection_against_source(bound, source=source)


def test_conservative_binding_rejects_ambiguous_relationship_translation() -> None:
    study = _study()
    source, projection = _source_and_projection(study, ROMANIA_CASE_ID)
    relationship_surface = source.rival_relationships[0].model_copy(
        update={"relationship_types": ["complementary"]}
    )
    source = source.model_copy(update={"rival_relationships": [relationship_surface]})

    bound = conservatively_bind_projection_to_source(projection, source=source)

    assert bound.local_rival_summary.relationships[0].relationship == "competing"
    with pytest.raises(FullCaseProjectionContractError, match="not licensed"):
        validate_projection_against_source(bound, source=source)


def test_separate_audit_materializes_accepted_projection() -> None:
    study = _study()
    source, accepted_fixture = _source_and_projection(study, ROMANIA_CASE_ID)
    proposal = _proposed(accepted_fixture)
    audit = validate_projection_audit(_projection_audit(proposal), proposal=proposal)

    accepted = materialize_accepted_projection(
        proposal=proposal,
        audit=audit,
        source=source,
        study=study,
        producer_trace_id="authentic_projection_producer",
        audit_trace_id="authentic_projection_audit",
    )

    assert accepted.projection_status == "accepted"
    assert accepted.projection_audit_sha256 == sha256_json(audit)


def test_projection_audit_must_cover_every_surface() -> None:
    study = _study()
    _, accepted_fixture = _source_and_projection(study, ROMANIA_CASE_ID)
    proposal = _proposed(accepted_fixture)
    audit = _projection_audit(proposal)
    incomplete = audit.model_copy(update={"item_audits": audit.item_audits[:-1]})

    with pytest.raises(FullCaseProjectionContractError, match="every comparison surface"):
        validate_projection_audit(incomplete, proposal=proposal)


def test_projection_audit_reversed_relationship_key_is_canonicalized() -> None:
    study = _study()
    _, accepted_fixture = _source_and_projection(study, ROMANIA_CASE_ID)
    proposal = _proposed(accepted_fixture)
    audit = _projection_audit(proposal)
    aliased = audit.model_copy(
        update={
            "proposal_sha256": "f" * 64,
            "item_audits": [
                item.model_copy(update={"target_id": "local_rival_b__local_rival_a"})
                if item.target_kind == "relationship"
                else item
                for item in audit.item_audits
            ]
        }
    )

    rebound = bind_projection_audit_target_ids(aliased, proposal=proposal)

    validate_projection_audit(rebound, proposal=proposal)
    assert rebound.proposal_sha256 == sha256_json(proposal)


def test_projection_audit_omissions_become_explicit_blocks() -> None:
    study = _study()
    _, accepted_fixture = _source_and_projection(study, ROMANIA_CASE_ID)
    proposal = _proposed(accepted_fixture)
    complete = _projection_audit(proposal)
    omitted = complete.item_audits[-1]
    incomplete = complete.model_copy(
        update={
            "item_audits": complete.item_audits[:-1],
            "disposition": "accepted",
        }
    )

    completed = conservatively_complete_projection_audit(
        incomplete, proposal=proposal
    )

    recovered = next(
        item
        for item in completed.item_audits
        if (item.target_kind, item.target_id)
        == (omitted.target_kind, omitted.target_id)
    )
    assert recovered.disposition == "block_for_revision"
    assert completed.disposition == "blocked_for_revision"
    validate_projection_audit(completed, proposal=proposal)


def test_projection_audit_duplicate_aliases_merge_conservatively() -> None:
    study = _study()
    _, accepted_fixture = _source_and_projection(study, ROMANIA_CASE_ID)
    proposal = _proposed(accepted_fixture)
    audit = _projection_audit(proposal)
    relationship = next(
        item for item in audit.item_audits if item.target_kind == "relationship"
    )
    reversed_block = relationship.model_copy(
        update={
            "target_id": "local_rival_b__local_rival_a",
            "disposition": "block_for_revision",
            "rationale": "The reversed alias records a substantive block.",
        }
    )
    duplicated = audit.model_copy(
        update={"item_audits": [*audit.item_audits, reversed_block]}
    )

    rebound = bind_projection_audit_target_ids(duplicated, proposal=proposal)

    merged = [
        item for item in rebound.item_audits if item.target_kind == "relationship"
    ]
    assert len(merged) == 1
    assert merged[0].disposition == "block_for_revision"
    assert "substantive block" in merged[0].rationale
    validate_projection_audit(rebound, proposal=proposal)


def test_projection_target_only_repair_freezes_retained_surfaces() -> None:
    study = _study()
    _, accepted_fixture = _source_and_projection(study, ROMANIA_CASE_ID)
    proposal = _proposed(accepted_fixture)
    blocked_target = ("question", "cq_elites")
    audit = _projection_audit(proposal, blocked=blocked_target)
    original = next(
        item for item in proposal.common_question_answers if item.question_id == "cq_elites"
    )
    replacement = original.model_copy(
        update={"finding": "Narrowed fixture-only elite finding."}
    )
    repair = FullCaseComparativeProjectionRepair(
        schema_version="full-case-comparative-projection-repair/v1",
        repair_id="projection_repair_fixture",
        case_id=proposal.case_id,
        proposal_sha256=sha256_json(proposal),
        audit_sha256=sha256_json(audit),
        question_replacements=[replacement],
        rationale="Replace only the rejected elite question.",
    )

    revised = apply_projection_repair(repair, proposal=proposal, audit=audit)

    assert next(
        item for item in revised.common_question_answers if item.question_id == "cq_elites"
    ).finding == replacement.finding
    assert revised.boundary_and_outcome == proposal.boundary_and_outcome
    assert revised.local_rival_summary == proposal.local_rival_summary
    assert revised.construct_entries == proposal.construct_entries


def test_code_owned_projection_repair_lineage_is_bound_before_validation() -> None:
    study = _study()
    _, accepted_fixture = _source_and_projection(study, MYANMAR_CASE_ID)
    proposal = _proposed(accepted_fixture)
    audit = _projection_audit(proposal, blocked=("question", "cq_elites"))
    original = next(
        item for item in proposal.common_question_answers if item.question_id == "cq_elites"
    )
    drifted = FullCaseComparativeProjectionRepair(
        schema_version="full-case-comparative-projection-repair/v1",
        repair_id="projection_repair_lineage_fixture",
        case_id=ROMANIA_CASE_ID,
        proposal_sha256="0" * 64,
        audit_sha256="1" * 64,
        question_replacements=[
            original.model_copy(update={"finding": "Narrowed fixture finding."})
        ],
        rationale="Exercise code-owned lineage binding.",
    )

    rebound = bind_projection_repair_lineage(
        drifted,
        proposal=proposal,
        audit=audit,
    )

    assert rebound.case_id == proposal.case_id
    assert rebound.proposal_sha256 == sha256_json(proposal)
    assert rebound.audit_sha256 == sha256_json(audit)
    assert rebound.question_replacements == drifted.question_replacements


def test_projection_reaudit_carries_forward_retained_prior_dispositions() -> None:
    study = _study()
    source, accepted_fixture = _source_and_projection(study, ROMANIA_CASE_ID)
    proposal = _proposed(accepted_fixture)
    blocked_target = ("question", "cq_elites")
    prior_audit = _projection_audit(proposal, blocked=blocked_target)
    original = next(
        item
        for item in proposal.common_question_answers
        if item.question_id == blocked_target[1]
    )
    repair = FullCaseComparativeProjectionRepair(
        schema_version="full-case-comparative-projection-repair/v1",
        repair_id="projection_repair_audit_fixture",
        case_id=proposal.case_id,
        proposal_sha256=sha256_json(proposal),
        audit_sha256=sha256_json(prior_audit),
        question_replacements=[
            original.model_copy(update={"finding": "Narrowed elite finding."})
        ],
        rationale="Repair the one blocked question.",
    )
    revised = conservatively_bind_projection_to_source(
        apply_projection_repair(repair, proposal=proposal, audit=prior_audit),
        source=source,
    )
    repair_audit = FullCaseComparativeProjectionAudit(
        schema_version="full-case-comparative-projection-audit/v1",
        audit_id="repair_audit_fixture",
        case_id=proposal.case_id,
        proposal_sha256=sha256_json(revised),
        item_audits=[
            ProjectionAuditItem(
                target_kind="question",
                target_id="cq_elites",
                disposition="retain",
                rationale="The narrowed repaired question remains source bounded.",
            )
        ],
        no_strengthening_audit="The repaired wording is weaker.",
        comparability_audit="The repaired wording preserves comparability limits.",
        source_context_audit="The repaired wording preserves source limits.",
        nonclaim_audit="No nonclaim changed.",
        disposition="accepted",
        rationale="The repaired target is accepted.",
    )

    audit = materialize_projection_reaudit(
        repair_audit,
        prior_proposal=proposal,
        revised_proposal=revised,
        prior_audit=prior_audit,
        repair=repair,
    )

    validate_projection_audit(audit, proposal=revised)
    assert len(audit.item_audits) == len(prior_audit.item_audits)
    assert audit.disposition == "accepted"
    retained_key = ("boundary", "boundary_and_outcome")
    assert {
        (item.target_kind, item.target_id): item for item in audit.item_audits
    }[retained_key] == {
        (item.target_kind, item.target_id): item for item in prior_audit.item_audits
    }[retained_key]

    prompt = render_projection_reaudit_prompt(
        proposal=revised,
        prior_audit=prior_audit,
        repair=repair,
        source=source,
        study=study,
    )
    assert "Audit only" in prompt
    assert sha256_json(revised) in prompt
    assert '[["question","cq_elites"]]' in prompt


def test_projection_audit_prompt_renders_exact_proposal_and_catalog() -> None:
    study = _study()
    source, accepted_fixture = _source_and_projection(study, ROMANIA_CASE_ID)
    proposal = _proposed(accepted_fixture)
    prompt = render_projection_audit_prompt(
        proposal=proposal, source=source, study=study
    )

    assert sha256_json(proposal) in prompt
    assert "fail-closed audit" in prompt
    assert "Sensitivity inputs are explicit robustness specifications" in prompt


def test_projection_must_cover_catalog_next_evidence_targets() -> None:
    study = _study()
    source, projection = _source_and_projection(study, ROMANIA_CASE_ID)
    source = source.model_copy(
        update={
            "next_evidence_surfaces": [
                FullCaseNextEvidenceSurface(
                    target_id="next_catalog_target",
                    evidence_needed="One exact missing record.",
                    source_role="incumbent official record",
                    decision_it_could_change="Whether one transition remains unresolved.",
                    availability_nonclaim="The record may not be available.",
                )
            ]
        }
    )

    with pytest.raises(
        FullCaseProjectionContractError, match="next-evidence coverage drift"
    ):
        validate_projection_against_source(projection, source=source)


def test_blocked_projection_audit_cannot_materialize() -> None:
    study = _study()
    source, accepted_fixture = _source_and_projection(study, MYANMAR_CASE_ID)
    proposal = _proposed(accepted_fixture)
    blocked_target = next(iter(projection_audit_targets(proposal)))
    audit = _projection_audit(proposal, blocked=blocked_target)

    with pytest.raises(FullCaseProjectionContractError, match="cannot materialize"):
        materialize_accepted_projection(
            proposal=proposal,
            audit=audit,
            source=source,
            study=study,
            producer_trace_id="authentic_projection_producer",
            audit_trace_id="authentic_projection_audit",
        )


def test_projection_cannot_drop_a_block_required_construct() -> None:
    study = _study()
    _, projection = _source_and_projection(study, ROMANIA_CASE_ID)
    payload = projection.model_dump(mode="json")
    payload["construct_entries"] = [
        item
        for item in payload["construct_entries"]
        if item["construct_id"] != "coercive_apparatus_alignment"
    ]
    altered = FullCaseComparativeProjection.model_validate(payload)

    with pytest.raises(FullCaseProjectionContractError, match="block-required constructs"):
        validate_projection_against_study(altered, study=study)


def test_may_1968_cannot_enter_as_an_ordinary_substantive_projection() -> None:
    study = _study()
    _, projection = _source_and_projection(study, MAY_1968_CASE_ID)
    payload = projection.model_dump(mode="json")
    payload["block_eligibility"][0]["disposition"] = "eligible"
    altered = FullCaseComparativeProjection.model_validate(payload)

    with pytest.raises(FullCaseProjectionContractError, match="construct-boundary-only"):
        validate_projection_against_study(altered, study=study)


def test_terminal_set_blocks_unreviewed_outcome_reclassification() -> None:
    study = _study()
    pairs = [_source_and_projection(study, item.case_id) for item in study.cases]
    sources = {item.case_id: source for source, item in pairs}
    projections = [item for _, item in pairs]
    payload = projections[0].model_dump(mode="json")
    payload["boundary_and_outcome"]["selection_outcome_consistency"] = "unresolved"
    projections[0] = FullCaseComparativeProjection.model_validate(payload)

    with pytest.raises(FullCaseProjectionContractError, match="reviewed outcome consistency"):
        materialize_terminal_projection_set(
            study=study, projections=projections, sources=sources
        )
