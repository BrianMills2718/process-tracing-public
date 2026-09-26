from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from pt.revolution_full_case import (
    FullCaseAuditItem,
    FullCaseBoundary,
    FullCaseConclusion,
    FullCaseContractError,
    FullCaseEdge,
    FullCaseEvidenceTest,
    FullCaseNextEvidence,
    FullCaseQuestionAnswer,
    FullCaseRelationshipAppraisal,
    FullCaseRivalAppraisal,
    FullCaseSourceCriticism,
    FullCaseStage,
    FullCaseStudyAudit,
    FullCaseStudyProposal,
    FullCaseStudyRepair,
    apply_full_case_repair,
    bind_full_case_lineage,
    bind_full_case_audit_target_ids,
    bind_full_case_repair_lineage,
    build_comparative_source_catalog,
    conservatively_bind_full_case_to_packet,
    inherit_missing_source_criticisms,
    iter_audit_targets,
    materialize_full_case_study,
    render_full_case_audit_prompt,
    render_full_case_prompt,
    render_full_case_repair_prompt,
    validate_full_case_audit,
    validate_full_case_proposal,
    validate_full_case_repair,
)
from pt.revolution_full_case_projection import ACCEPTED_COMPARATIVE_PROTOCOL_SHA256
from pt.revolution_full_case_review import build_full_case_review_view
from pt.revolution_full_case_projection_producer import render_projection_prompt
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import canonical_json, sha256_json
from pt.schemas_study import CaseTrace, CaseTraceDesignProposal, CompleteCaseSourcePacket

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.



DATA_ROOT = Path.home() / "projects/data/process_tracing"
STUDY_PATH = DATA_ROOT / "revolution_study/v1/ncase_studies/plan044_adoption_v8/study.json"
PAIR_ROOT = DATA_ROOT / "revolution_study/v1/case_traces/plan041_slice_c_v1"
PACKET_ROOT = DATA_ROOT / "revolution_study/v1/source_development/plan041_slice_b_v1/cases"
ROMANIA_CASE_ID = "case_10ab0a304e6c740a3a19"
MYANMAR_CASE_ID = "case_0dd48cb9920ee1627483"
pytestmark = [pytest.mark.plans(44), requires_data_root]


def _inputs(case_id: str):
    study = RevolutionNCaseStudy.model_validate_json(STUDY_PATH.read_text(encoding="utf-8"))
    design = CaseTraceDesignProposal.model_validate_json(
        (PAIR_ROOT / "accepted_design.json").read_text(encoding="utf-8")
    )
    trace = CaseTrace.model_validate_json(
        (PAIR_ROOT / "cases" / case_id / "case_trace.json").read_text(encoding="utf-8")
    )
    packet = CompleteCaseSourcePacket.model_validate_json(
        (PACKET_ROOT / case_id / "complete_source_packet.json").read_text(encoding="utf-8")
    )
    return study, design, trace, packet


def _anchors_and_sources(packet: CompleteCaseSourcePacket) -> tuple[list[str], list[str]]:
    anchors: list[str] = []
    sources: set[str] = set()
    for need in packet.need_packets:
        admitted = set(need.assessment.admitted_source_ids)
        sources.update(admitted)
        anchors.extend(
            span.anchor_id
            for span in need.assessment.relevant_spans
            if span.source_id in admitted
        )
    return sorted(set(anchors)), sorted(sources)


def _proposal(case_id: str) -> tuple[
    FullCaseStudyProposal,
    RevolutionNCaseStudy,
    CaseTraceDesignProposal,
    CaseTrace,
    CompleteCaseSourcePacket,
]:
    study, design, trace, packet = _inputs(case_id)
    case = next(item for item in study.cases if item.case_id == case_id)
    anchors, sources = _anchors_and_sources(packet)
    anchor = anchors[0]
    questions = [
        FullCaseQuestionAnswer(
            question_id=question_id,
            status="contested",
            finding_id=f"finding_{question_id}",
            answer=f"Fixture-only source-conditional answer for {question_id}.",
            evidence_anchor_ids=[anchor],
            strongest_alternative_reading="The same trace permits a rival reading.",
            limits=["Provider-free fixture does not establish a historical conclusion."],
        )
        for question_id in (
            "cq_outcome",
            "cq_mobilization",
            "cq_coercion",
            "cq_elites",
            "cq_external",
            "cq_sequence",
            "cq_rivals",
            "cq_limits",
        )
    ]
    rival_appraisals = [
        FullCaseRivalAppraisal(
            rival_id=item.rival_id,
            disposition="unresolved",
            finding_id=f"finding_rival_{item.rival_id}",
            appraisal="The provider-free fixture preserves this frozen rival.",
            evidence_anchor_ids=[],
            strongest_challenge="Authentic semantic appraisal remains pending.",
            source_limit="No substantive judgment is claimed by this fixture.",
        )
        for item in design.rivals
    ]
    relationship_appraisals = [
        FullCaseRelationshipAppraisal(
            relationship_id=item.relationship_id,
            left_rival_id=item.left_rival_id,
            right_rival_id=item.right_rival_id,
            relationship_types=item.relationship_types,
            case_interpretation="Fixture preserves the frozen relationship types.",
        )
        for item in design.relationships
    ]
    appraisals = {item.implication_id: item for item in trace.evidence_appraisals}
    evidence_tests = [
        FullCaseEvidenceTest(
            test_id=f"test_{item.implication_id}",
            implication_id=item.implication_id,
            status=appraisals[item.implication_id].status,
            evidence_anchor_ids=[ref.anchor_id for ref in appraisals[item.implication_id].evidence_refs],
            evidence_proposition=appraisals[item.implication_id].interpretation,
            rival_relative_interpretation=appraisals[item.implication_id].rival_relative_implication,
            strongest_alternative_reading="A surviving rival interpretation remains visible.",
            source_criticism=appraisals[item.implication_id].source_limit,
            missing_discriminator="The authentic run must identify the decisive missing trace.",
        )
        for item in design.observable_implications
    ]
    stages = [
        FullCaseStage(
            stage_id=item.stage_id,
            sequence=item.sequence,
            label=item.label,
            timing=item.timing,
            status=item.status,
            description=item.description,
            rival_ids=item.rival_ids,
            implication_ids=item.implication_ids,
            evidence_anchor_ids=[ref.anchor_id for ref in item.evidence_refs],
            source_limit=item.source_limit,
        )
        for item in trace.stages
    ]
    edges = [
        FullCaseEdge(
            edge_id=item.edge_id,
            from_stage_id=item.from_stage_id,
            to_stage_id=item.to_stage_id,
            status=item.status,
            description=item.description,
            rival_ids=item.rival_ids,
            implication_ids=item.implication_ids,
            evidence_anchor_ids=[ref.anchor_id for ref in item.evidence_refs],
            alternative_transmission="A rival transmission path remains possible.",
            common_cause_or_no_link="Common cause or sequence without causation remains possible.",
            missing_test=item.missing_test,
        )
        for item in trace.edges
    ]
    proposal = FullCaseStudyProposal(
        schema_version="revolution-full-case-study-proposal/v1",
        proposal_id=f"full_case_{case_id.removeprefix('case_')}",
        case_id=case_id,
        episode_name=case.episode_name,
        accepted_design_sha256=sha256_json(design),
        preliminary_trace_sha256=sha256_json(trace),
        source_packet_sha256=sha256_json(packet),
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
        research_question=design.research_question,
        boundary=FullCaseBoundary(
            temporal_start=case.temporal_start,
            temporal_end=case.temporal_end,
            unit=case.episode_name,
            frozen_outcome=case.provisional_outcome,
            outcome_summary=trace.outcome_summary,
            alternative_boundary="Fixture retains a reasonable boundary sensitivity.",
            boundary_consequence="The endpoint interpretation could change.",
        ),
        question_answers=questions,
        rival_appraisals=rival_appraisals,
        relationship_appraisals=relationship_appraisals,
        evidence_tests=evidence_tests,
        stages=stages,
        edges=edges,
        source_criticisms=[
            FullCaseSourceCriticism(
                source_id=source_id,
                authorship_and_competence="Retained for authentic appraisal.",
                audience_and_purpose="Retained for authentic appraisal.",
                temporal_proximity="Retained for authentic appraisal.",
                authenticity_and_custody="Bound to the accepted packet.",
                translation_or_mediation="Retained for authentic appraisal.",
                incentives_to_misrepresent="Retained for authentic appraisal.",
                dependence="Retained for authentic appraisal.",
                usable_claim_scope="Fixture makes no substantive source claim.",
            )
            for source_id in sources
        ],
        conclusion=FullCaseConclusion(
            answer="Provider-free fixture preserves the complete analytical shape.",
            leading_rival_ids=[design.rivals[0].rival_id],
            leading_explanation="No substantive leading explanation is claimed.",
            strongest_alternative_rival_ids=[design.rivals[1].rival_id],
            strongest_surviving_alternative="All frozen rivals remain available.",
            unresolved_causal_transitions=[edges[0].edge_id],
            fragility_summary="Authentic model judgment and audit remain pending.",
            claim_ceiling="Structural fixture only.",
        ),
        source_regime_assessment=trace.source_regime_assessment,
        context_and_dependence_limits=trace.claim_limits,
        next_evidence=[
            FullCaseNextEvidence(
                target_id="next_authentic_appraisal",
                evidence_needed=trace.evidence_agenda[0],
                source_role="case-specific",
                decision_it_could_change="A local rival or causal-edge disposition.",
                availability_nonclaim="The fixture does not claim this evidence is available.",
            )
        ],
        nonclaims=trace.non_claims,
    )
    return proposal, study, design, trace, packet


def _audit(proposal: FullCaseStudyProposal, *, blocked: tuple[str, str] | None = None):
    items = [
        FullCaseAuditItem(
            target_kind=kind,
            target_id=target_id,
            disposition=("block_for_revision" if (kind, target_id) == blocked else "retain"),
            rationale="Provider-free exhaustive audit fixture.",
        )
        for kind, target_id in iter_audit_targets(proposal)
    ]
    return FullCaseStudyAudit(
        schema_version="revolution-full-case-study-audit/v1",
        audit_id=f"audit_{proposal.proposal_id}",
        proposal_sha256=sha256_json(proposal),
        case_id=proposal.case_id,
        item_audits=items,
        evidence_boundary_audit="Every cited anchor is packet-bound.",
        rival_and_prediction_coverage_audit="Every frozen surface is covered.",
        mechanism_causality_audit="Fixture preserves typed causal status.",
        source_context_audit="Every admitted source receives a criticism surface.",
        conclusion_strength_audit="Fixture claims no historical conclusion.",
        disposition="blocked_for_revision" if blocked else "accepted",
        rationale="Provider-free structural audit.",
    )


def _full_case_and_catalog(case_id: str):
    proposal, study, design, trace, packet = _proposal(case_id)
    validate_full_case_proposal(
        proposal,
        study=study,
        design=design,
        preliminary_trace=trace,
        packet=packet,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    )
    audit = validate_full_case_audit(_audit(proposal), proposal=proposal)
    full_case = materialize_full_case_study(
        proposal=proposal,
        audit=audit,
        preliminary_trace=trace,
        producer_trace_id=f"fixture_producer_{case_id}",
        audit_trace_id=f"fixture_audit_{case_id}",
    )
    return full_case, build_comparative_source_catalog(full_case=full_case, study=study), study


@pytest.mark.parametrize("case_id", [ROMANIA_CASE_ID, MYANMAR_CASE_ID])
def test_real_pair_fixture_validates_and_exports(case_id: str) -> None:
    full_case, catalog, _ = _full_case_and_catalog(case_id)
    assert catalog.case_id == case_id
    assert catalog.full_case_status == "source_limited_complete"
    assert {item.finding_kind for item in catalog.findings} == {
        "outcome",
        "mobilization",
        "coercion",
        "elite_alignment",
        "external_path",
        "sequence",
        "rival_appraisal",
        "source_limit",
    }
    assert catalog.source_limit_statements
    assert [item.target_id for item in catalog.next_evidence_surfaces] == [
        item.target_id for item in full_case.proposal.next_evidence
    ]


def test_catalog_disambiguates_typed_question_and_rival_finding_ids() -> None:
    proposal, study, design, trace, packet = _proposal(ROMANIA_CASE_ID)
    payload = proposal.model_dump(mode="json")
    shared_id = payload["question_answers"][0]["finding_id"]
    rival_id = payload["rival_appraisals"][0]["rival_id"]
    payload["rival_appraisals"][0]["finding_id"] = shared_id
    proposal = FullCaseStudyProposal.model_validate(payload)
    validate_full_case_proposal(
        proposal,
        study=study,
        design=design,
        preliminary_trace=trace,
        packet=packet,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    )
    audit = validate_full_case_audit(_audit(proposal), proposal=proposal)
    full_case = materialize_full_case_study(
        proposal=proposal,
        audit=audit,
        preliminary_trace=trace,
        producer_trace_id="fixture_producer_collision",
        audit_trace_id="fixture_audit_collision",
    )

    catalog = build_comparative_source_catalog(full_case=full_case, study=study)

    finding_ids = [item.finding_id for item in catalog.findings]
    assert shared_id in finding_ids
    assert f"rival_{rival_id}_{shared_id}" in finding_ids
    assert len(finding_ids) == len(set(finding_ids))


def test_full_case_rejects_duplicate_finding_ids_within_rival_namespace() -> None:
    proposal, _, _, _, _ = _proposal(ROMANIA_CASE_ID)
    payload = proposal.model_dump(mode="json")
    payload["rival_appraisals"][1]["finding_id"] = payload["rival_appraisals"][0][
        "finding_id"
    ]

    with pytest.raises(ValidationError, match="rival-appraisal finding IDs"):
        FullCaseStudyProposal.model_validate(payload)


def test_relationship_review_fields_are_backward_compatible_and_do_not_invent_basis() -> None:
    proposal, _, _, _, _ = _proposal(ROMANIA_CASE_ID)
    legacy_payload = proposal.relationship_appraisals[0].model_dump(mode="json")

    relationship = FullCaseRelationshipAppraisal.model_validate(legacy_payload)

    assert relationship.review_status == "unresolved"
    assert relationship.evidence_anchor_ids == []
    assert relationship.source_limit is None
    assert relationship.change_condition is None


def test_observed_relationship_requires_an_exact_anchor() -> None:
    proposal, _, _, _, _ = _proposal(ROMANIA_CASE_ID)
    payload = proposal.relationship_appraisals[0].model_dump(mode="json")
    payload["review_status"] = "observed"

    with pytest.raises(ValidationError, match="relationship appraisals require exact anchors"):
        FullCaseRelationshipAppraisal.model_validate(payload)


def test_review_projection_preserves_full_case_fields_and_flags_legacy_relationship_gaps() -> None:
    full_case, _, _ = _full_case_and_catalog(ROMANIA_CASE_ID)

    review = build_full_case_review_view(full_case)

    assert review.case_id == full_case.proposal.case_id
    assert review.research_question == full_case.proposal.research_question
    assert review.conclusion == full_case.proposal.conclusion
    assert review.nonclaims == full_case.proposal.nonclaims
    assert review.audit_receipt.status == "accepted"
    assert review.audit_receipt.audit_sha256 == full_case.audit_sha256
    assert review.source_context_status == "not_resolved"
    assert review.source_contexts == []
    assert review.relationship_review_gaps == [
        item.relationship_id for item in full_case.proposal.relationship_appraisals
    ]


@pytest.mark.parametrize("case_id", [ROMANIA_CASE_ID, MYANMAR_CASE_ID])
def test_real_pair_projection_prompt_renders_from_completed_full_case(case_id: str) -> None:
    full_case, catalog, study = _full_case_and_catalog(case_id)
    prompt = render_projection_prompt(full_case=full_case, source=catalog, study=study)

    assert sha256_json(full_case) in prompt
    assert "finding_kind` is exactly" in prompt
    assert "`outcome`" in prompt
    assert ACCEPTED_COMPARATIVE_PROTOCOL_SHA256 in prompt
    assert "Never strengthen a finding" in prompt
    assert "projection_status` as `proposed" in prompt
    if case_id in {ROMANIA_CASE_ID, MYANMAR_CASE_ID}:
        assert '"allowed_block_dispositions_by_id"' in prompt
        assert '["eligible","not_eligible"]' in prompt


@pytest.mark.parametrize("case_id", [ROMANIA_CASE_ID, MYANMAR_CASE_ID])
def test_real_pair_prompts_are_source_bound_and_render(case_id: str) -> None:
    proposal, study, design, trace, packet = _proposal(case_id)
    prompt = render_full_case_prompt(
        study=study,
        design=design,
        preliminary_trace=trace,
        packet=packet,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    )
    anchor = _anchors_and_sources(packet)[0][0]
    assert anchor in prompt
    assert "Never add a fact" in prompt
    assert "every frozen observable implication exactly once" in prompt
    allowed_anchors = set(_anchors_and_sources(packet)[0])
    preliminary_anchors = {
        ref.anchor_id
        for collection in (trace.evidence_appraisals, trace.stages, trace.edges)
        for item in collection
        for ref in item.evidence_refs
    }
    for rejected_preliminary_anchor in preliminary_anchors - allowed_anchors:
        assert rejected_preliminary_anchor not in prompt
    audit_prompt = render_full_case_audit_prompt(proposal=proposal, packet=packet)
    assert sha256_json(proposal) in audit_prompt
    assert "does not rewrite the proposal" in audit_prompt
    for cited_anchor in set(
        anchor
        for item in proposal.question_answers
        for anchor in item.evidence_anchor_ids
    ):
        assert cited_anchor in audit_prompt


def test_real_pair_fixture_audit_prompt_fits_envelope() -> None:
    proposal, _, _, _, packet = _proposal(ROMANIA_CASE_ID)
    audit_prompt = render_full_case_audit_prompt(proposal=proposal, packet=packet)

    assert len(audit_prompt) < 180_000


def test_invented_anchor_is_rejected() -> None:
    proposal, study, design, trace, packet = _proposal(ROMANIA_CASE_ID)
    answer = proposal.question_answers[0].model_copy(
        update={"evidence_anchor_ids": ["invented_anchor"]}
    )
    changed = proposal.model_copy(
        update={"question_answers": [answer, *proposal.question_answers[1:]]}
    )
    with pytest.raises(FullCaseContractError, match="outside the admitted packet"):
        validate_full_case_proposal(
            changed,
            study=study,
            design=design,
            preliminary_trace=trace,
            packet=packet,
            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
        )


def test_code_owned_full_case_lineage_is_bound_before_validation() -> None:
    proposal, _, design, trace, packet = _proposal(MYANMAR_CASE_ID)
    drifted = proposal.model_copy(
        update={
            "accepted_design_sha256": "0" * 64,
            "preliminary_trace_sha256": "1" * 64,
            "source_packet_sha256": "2" * 64,
            "protocol_sha256": "3" * 64,
        }
    )

    rebound = bind_full_case_lineage(
        drifted,
        design=design,
        preliminary_trace=trace,
        packet=packet,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    )

    assert rebound.accepted_design_sha256 == sha256_json(design)
    assert rebound.preliminary_trace_sha256 == sha256_json(trace)
    assert rebound.source_packet_sha256 == sha256_json(packet)
    assert rebound.protocol_sha256 == ACCEPTED_COMPARATIVE_PROTOCOL_SHA256
    assert rebound.question_answers == proposal.question_answers


def test_code_owned_relationship_ids_are_restored_from_unambiguous_frozen_pairs() -> None:
    proposal, _, design, trace, packet = _proposal(MYANMAR_CASE_ID)
    drifted_relationships = [
        item.model_copy(update={"relationship_id": f"alias_{index}"})
        for index, item in enumerate(proposal.relationship_appraisals)
    ]

    rebound = bind_full_case_lineage(
        proposal.model_copy(update={"relationship_appraisals": drifted_relationships}),
        design=design,
        preliminary_trace=trace,
        packet=packet,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    )

    assert [item.relationship_id for item in rebound.relationship_appraisals] == [
        item.relationship_id for item in design.relationships
    ]


def test_conservative_packet_binding_drops_only_invented_anchor_ids() -> None:
    proposal, study, design, trace, packet = _proposal(MYANMAR_CASE_ID)
    valid_anchor = proposal.question_answers[0].evidence_anchor_ids[0]
    changed_answer = proposal.question_answers[0].model_copy(
        update={"evidence_anchor_ids": [valid_anchor, "invented_anchor"]}
    )
    changed = proposal.model_copy(
        update={
            "question_answers": [
                changed_answer,
                *proposal.question_answers[1:],
            ]
        }
    )

    bound = conservatively_bind_full_case_to_packet(changed, packet=packet)

    assert bound.question_answers[0].evidence_anchor_ids == [valid_anchor]
    validate_full_case_proposal(
        bound,
        study=study,
        design=design,
        preliminary_trace=trace,
        packet=packet,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    )


def test_conservative_packet_binding_drops_invented_source_criticism() -> None:
    proposal, study, design, trace, packet = _proposal(MYANMAR_CASE_ID)
    invented = proposal.source_criticisms[0].model_copy(
        update={"source_id": "invented_source"}
    )
    changed = proposal.model_copy(
        update={"source_criticisms": [*proposal.source_criticisms, invented]}
    )

    bound = conservatively_bind_full_case_to_packet(changed, packet=packet)

    assert {item.source_id for item in bound.source_criticisms} == {
        item.source_id for item in proposal.source_criticisms
    }
    validate_full_case_proposal(
        bound,
        study=study,
        design=design,
        preliminary_trace=trace,
        packet=packet,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    )


def test_code_owned_full_case_audit_lineage_is_bound_before_validation() -> None:
    proposal, _, _, _, _ = _proposal(ROMANIA_CASE_ID)
    audit = _audit(proposal).model_copy(
        update={"case_id": MYANMAR_CASE_ID, "proposal_sha256": "0" * 64}
    )

    rebound = bind_full_case_audit_target_ids(audit, proposal=proposal)

    assert rebound.case_id == proposal.case_id
    assert rebound.proposal_sha256 == sha256_json(proposal)
    validate_full_case_audit(rebound, proposal=proposal)


def test_missing_source_criticism_is_inherited_from_accepted_packet_judgment() -> None:
    proposal, study, design, trace, packet = _proposal(ROMANIA_CASE_ID)
    missing_source_id = proposal.source_criticisms[-1].source_id
    incomplete = proposal.model_copy(
        update={"source_criticisms": proposal.source_criticisms[:-1]}
    )

    repaired = inherit_missing_source_criticisms(incomplete, packet=packet)

    validate_full_case_proposal(
        repaired,
        study=study,
        design=design,
        preliminary_trace=trace,
        packet=packet,
        protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
    )
    inherited = next(
        item for item in repaired.source_criticisms if item.source_id == missing_source_id
    )
    packet_judgment = next(
        judgment
        for need in packet.need_packets
        for judgment in need.assessment.proposal.source_judgments
        if judgment.source_id == missing_source_id
        and missing_source_id in need.assessment.admitted_source_ids
    )
    assert packet_judgment.dependence_assessment == inherited.dependence
    assert packet_judgment.translation_limit == inherited.translation_or_mediation
    assert packet_judgment.contribution in inherited.usable_claim_scope


def test_missing_common_question_is_rejected_by_schema() -> None:
    proposal, *_ = _proposal(ROMANIA_CASE_ID)
    with pytest.raises(ValidationError, match="at least 8 items"):
        FullCaseStudyProposal.model_validate(
            {**proposal.model_dump(mode="json"), "question_answers": proposal.question_answers[:-1]}
        )


def test_relationship_type_cannot_be_invented() -> None:
    proposal, study, design, trace, packet = _proposal(ROMANIA_CASE_ID)
    relationship = proposal.relationship_appraisals[0]
    changed_relationship = relationship.model_copy(update={"relationship_types": ["nested"]})
    changed = proposal.model_copy(
        update={
            "relationship_appraisals": [
                changed_relationship,
                *proposal.relationship_appraisals[1:],
            ]
        }
    )
    with pytest.raises(FullCaseContractError, match="unfrozen rival relationship"):
        validate_full_case_proposal(
            changed,
            study=study,
            design=design,
            preliminary_trace=trace,
            packet=packet,
            protocol_sha256=ACCEPTED_COMPARATIVE_PROTOCOL_SHA256,
        )


def test_audit_must_cover_every_surface() -> None:
    proposal, *_ = _proposal(ROMANIA_CASE_ID)
    audit = _audit(proposal)
    incomplete = audit.model_copy(update={"item_audits": audit.item_audits[:-1]})
    with pytest.raises(FullCaseContractError, match="every analytical surface"):
        validate_full_case_audit(incomplete, proposal=proposal)


def test_audit_question_prefix_is_rebound_without_changing_judgment() -> None:
    proposal, *_ = _proposal(ROMANIA_CASE_ID)
    audit = _audit(proposal)
    prefixed = audit.model_copy(
        update={
            "item_audits": [
                item.model_copy(update={"target_id": f"question_{item.target_id}"})
                if item.target_kind == "question"
                else item
                for item in audit.item_audits
            ]
        }
    )

    rebound = bind_full_case_audit_target_ids(prefixed, proposal=proposal)

    validate_full_case_audit(rebound, proposal=proposal)
    assert [item.rationale for item in rebound.item_audits] == [
        item.rationale for item in prefixed.item_audits
    ]


def test_audit_rival_finding_alias_is_rebound_to_rival_id() -> None:
    proposal, *_ = _proposal(ROMANIA_CASE_ID)
    audit = _audit(proposal)
    finding_by_rival = {
        item.rival_id: item.finding_id for item in proposal.rival_appraisals
    }
    aliased = audit.model_copy(
        update={
            "item_audits": [
                item.model_copy(update={"target_id": finding_by_rival[item.target_id]})
                if item.target_kind == "rival"
                else item
                for item in audit.item_audits
            ]
        }
    )

    rebound = bind_full_case_audit_target_ids(aliased, proposal=proposal)

    validate_full_case_audit(rebound, proposal=proposal)


def test_target_only_repair_changes_exactly_blocked_surface() -> None:
    proposal, _, _, _, packet = _proposal(ROMANIA_CASE_ID)
    blocked_target = ("question", proposal.question_answers[0].finding_id)
    audit = _audit(proposal, blocked=blocked_target)
    replacement = proposal.question_answers[0].model_copy(
        update={"answer": "Revised source-conditional fixture answer."}
    )
    repair = FullCaseStudyRepair(
        schema_version="revolution-full-case-study-repair/v1",
        repair_id="repair_fixture",
        proposal_sha256=sha256_json(proposal),
        audit_sha256=sha256_json(audit),
        case_id=proposal.case_id,
        question_replacements=[replacement],
        rationale="Replace only the separately rejected question surface.",
    )

    revised = apply_full_case_repair(repair, proposal=proposal, audit=audit)

    assert revised.question_answers[0].answer == replacement.answer
    assert revised.question_answers[1:] == proposal.question_answers[1:]
    assert revised.rival_appraisals == proposal.rival_appraisals
    assert revised.relationship_appraisals == proposal.relationship_appraisals
    assert revised.evidence_tests == proposal.evidence_tests
    assert revised.stages == proposal.stages
    assert revised.edges == proposal.edges
    assert revised.source_criticisms == proposal.source_criticisms
    prompt = render_full_case_repair_prompt(
        proposal=proposal,
        audit=audit,
        packet=packet,
    )
    assert blocked_target[1] in prompt
    assert sha256_json(audit) in prompt


def test_code_owned_repair_relationship_identity_is_bound() -> None:
    proposal, *_ = _proposal(ROMANIA_CASE_ID)
    original = proposal.relationship_appraisals[0]
    audit = _audit(proposal, blocked=("relationship", original.relationship_id))
    replacement = original.model_copy(
        update={
            "left_rival_id": original.right_rival_id,
            "right_rival_id": original.left_rival_id,
            "relationship_types": ["sequential"],
            "case_interpretation": "Revised source-conditional interpretation.",
        }
    )
    repair = FullCaseStudyRepair(
        schema_version="revolution-full-case-study-repair/v1",
        repair_id="repair_relationship_identity_fixture",
        proposal_sha256="0" * 64,
        audit_sha256="1" * 64,
        case_id=MYANMAR_CASE_ID,
        relationship_replacements=[replacement],
        rationale="Revise the interpretation without changing the frozen relation.",
    )

    rebound = bind_full_case_repair_lineage(
        repair,
        proposal=proposal,
        audit=audit,
    )

    assert rebound.relationship_replacements[0].left_rival_id == original.left_rival_id
    assert rebound.relationship_replacements[0].right_rival_id == original.right_rival_id
    assert rebound.relationship_replacements[0].relationship_types == original.relationship_types
    assert (
        rebound.relationship_replacements[0].case_interpretation
        == replacement.case_interpretation
    )
    validate_full_case_repair(rebound, proposal=proposal, audit=audit)


@pytest.mark.parametrize(
    ("kind", "collection_name", "identity_field", "replacement_field"),
    [
        (
            "relationship",
            "relationship_appraisals",
            "relationship_id",
            "case_interpretation",
        ),
        ("stage", "stages", "stage_id", "description"),
        ("edge", "edges", "edge_id", "description"),
        ("source", "source_criticisms", "source_id", "usable_claim_scope"),
    ],
)
def test_target_only_repair_supports_every_previously_unsupported_surface(
    kind: str,
    collection_name: str,
    identity_field: str,
    replacement_field: str,
) -> None:
    proposal, *_ = _proposal(ROMANIA_CASE_ID)
    collection = getattr(proposal, collection_name)
    original = collection[0]
    target_id = getattr(original, identity_field)
    audit = _audit(proposal, blocked=(kind, target_id))
    replacement = original.model_copy(
        update={replacement_field: "Revised source-conditional fixture judgment."}
    )
    repair = FullCaseStudyRepair(
        schema_version="revolution-full-case-study-repair/v1",
        repair_id=f"repair_{kind}_fixture",
        proposal_sha256=sha256_json(proposal),
        audit_sha256=sha256_json(audit),
        case_id=proposal.case_id,
        **{f"{kind}_replacements": [replacement]},
        rationale="Replace exactly the separately rejected surface.",
    )

    revised = apply_full_case_repair(repair, proposal=proposal, audit=audit)

    assert getattr(revised, collection_name)[0] == replacement
    for other_collection in (
        "question_answers",
        "rival_appraisals",
        "relationship_appraisals",
        "evidence_tests",
        "stages",
        "edges",
        "source_criticisms",
    ):
        if other_collection != collection_name:
            assert getattr(revised, other_collection) == getattr(
                proposal, other_collection
            )


def test_real_blocked_edge_audit_is_now_a_valid_repair_surface() -> None:
    root = (
        DATA_ROOT
        / "revolution_study/v1/full_case_canaries/plan044_runtime_indexed_v18"
        / "cases"
        / ROMANIA_CASE_ID
    )
    proposal = FullCaseStudyProposal.model_validate_json(
        (root / "full_case_proposal.json").read_text(encoding="utf-8")
    )
    audit = FullCaseStudyAudit.model_validate_json(
        (root / "full_case_audit_initial.json").read_text(encoding="utf-8")
    )
    blocked_questions = {
        item.target_id
        for item in audit.item_audits
        if item.target_kind == "question" and item.disposition == "block_for_revision"
    }
    blocked_tests = {
        item.target_id
        for item in audit.item_audits
        if item.target_kind == "test" and item.disposition == "block_for_revision"
    }
    blocked_edges = {
        item.target_id
        for item in audit.item_audits
        if item.target_kind == "edge" and item.disposition == "block_for_revision"
    }
    repair = FullCaseStudyRepair(
        schema_version="revolution-full-case-study-repair/v1",
        repair_id="repair_real_blocked_edge_fixture",
        proposal_sha256=sha256_json(proposal),
        audit_sha256=sha256_json(audit),
        case_id=proposal.case_id,
        question_replacements=[
            item.model_copy(update={"answer": f"Revised: {item.answer}"})
            for item in proposal.question_answers
            if item.finding_id in blocked_questions
        ],
        test_replacements=[
            item.model_copy(
                update={"evidence_proposition": f"Revised: {item.evidence_proposition}"}
            )
            for item in proposal.evidence_tests
            if item.test_id in blocked_tests
        ],
        edge_replacements=[
            item.model_copy(update={"description": f"Revised: {item.description}"})
            for item in proposal.edges
            if item.edge_id in blocked_edges
        ],
        rationale="Provider-free structural exercise of the exact blocked audit.",
    )

    revised = apply_full_case_repair(repair, proposal=proposal, audit=audit)

    assert revised != proposal
    assert blocked_edges == {"edge_coordination_to_authority"}


def test_audit_prompt_contains_exact_machine_generated_target_checklist() -> None:
    proposal, _, _, _, packet = _proposal(MYANMAR_CASE_ID)
    prompt = render_full_case_audit_prompt(proposal=proposal, packet=packet)
    checklist = canonical_json(list(iter_audit_targets(proposal))).decode()

    assert checklist in prompt


def test_blocked_audit_cannot_materialize() -> None:
    proposal, _, _, trace, _ = _proposal(ROMANIA_CASE_ID)
    blocked_target = next(iter(iter_audit_targets(proposal)))
    audit = _audit(proposal, blocked=blocked_target)
    with pytest.raises(FullCaseContractError, match="cannot materialize"):
        materialize_full_case_study(
            proposal=proposal,
            audit=audit,
            preliminary_trace=trace,
            producer_trace_id="fixture_producer",
            audit_trace_id="fixture_audit",
        )
