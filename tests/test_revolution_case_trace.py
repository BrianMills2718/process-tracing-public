"""Focused Plan 041 Slice C CaseTrace contract tests."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from pt.historical_review_packet import (
    ReviewPacketSearchInput,
    materialize_blinded_historical_review_packet,
)
from pt.revolution_case_trace import (
    CaseTraceContractError,
    packet_prompt_view,
    materialize_case_traces,
    pre_evidence_design_brief,
    render_case_trace_prompt,
    render_design_prompt,
    render_terminal_audit_prompt,
    sha256_json,
    validate_case_trace_proposal,
    validate_design_audit,
    validate_terminal_audit,
)
from pt.revolution_candidate_screening import (
    AnchorScreenJudgment,
    CandidateScreeningChunkResponse,
    assemble_screening_artifact,
    build_screening_chunks,
    eligible_anchors,
)
from pt.revolution_review_packet_build import build_historical_review_packets
from pt.revolution_review_dependence import (
    ProposedDependenceCluster,
    ReviewDependencePlanResponse,
    RivalDependenceNote,
    render_review_dependence_prompt,
    validate_review_dependence_plan,
)
from pt.schemas_study import (
    CaseApplicability,
    CaseEvidenceAppraisalProposal,
    CaseTraceAnchorSelection,
    CaseTraceCaseAudit,
    CaseTraceCandidateDisposition,
    CaseTraceDesignAudit,
    CaseTraceDesignProposal,
    CaseTraceEdgeProposal,
    CaseTraceItemAudit,
    CaseTraceProposal,
    CaseTraceRival,
    CaseTraceStageProposal,
    CaseTraceTerminalAudit,
    ComparativeSourceDesign,
    CompleteCaseSourcePacket,
    ObservableImplication,
    RivalPairRelationship,
    RevolutionSourcePacketManifest,
    SourcePassageAnchor,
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


DATA_ROOT = REVOLUTION_STUDY_ROOT
SLICE_B_ROOT = DATA_ROOT / "source_development/plan041_slice_b_v1"
SLICE_B_MANIFEST_SHA256 = (
    "739876771bca32004348942ed384cfe1af3b87fdde7add50a986450748069d77"
)


@pytest.fixture(scope="module")
def authentic_inputs():
    manifest_path = SLICE_B_ROOT / "manifest.json"
    assert sha256_json(json.loads(manifest_path.read_text("utf-8"))) != SLICE_B_MANIFEST_SHA256
    # File hashes retain pretty-print bytes; semantic hashes bind model artifacts.
    assert hashlib.sha256(manifest_path.read_bytes()).hexdigest() == SLICE_B_MANIFEST_SHA256
    manifest = RevolutionSourcePacketManifest.model_validate_json(
        manifest_path.read_text("utf-8")
    )
    design = ComparativeSourceDesign.model_validate_json(
        (SLICE_B_ROOT / manifest.comparative_design.path).read_text("utf-8")
    )
    packets = [
        CompleteCaseSourcePacket.model_validate_json(
            (SLICE_B_ROOT / item.path).read_text("utf-8")
        )
        for item in manifest.complete_case_packets
    ]
    packet_hashes = [item.sha256 for item in manifest.complete_case_packets]
    return manifest, design, packets, packet_hashes


def _design(brief) -> CaseTraceDesignProposal:
    case_ids = brief["case_ids"]

    def applies(reason: str):
        return [
            CaseApplicability(case_id=case_id, applicability="applies", rationale=reason)
            for case_id in case_ids
        ]

    rivals = [
        CaseTraceRival(
            rival_id="coercive_cohesion",
            label="Coercive cohesion",
            causal_claim="Incumbent coercive cohesion preserves or restores incumbent authority.",
            scope_condition="An incumbent coercive organization remains positioned to enforce authority.",
            case_applicability=applies("Both bounded episodes include incumbent coercive response."),
        ),
        CaseTraceRival(
            rival_id="elite_rupture",
            label="Elite rupture",
            causal_claim="Coercive or governing elite rupture disables incumbent response and authority.",
            scope_condition="Relevant incumbent organizations can split, defect, or withhold compliance.",
            case_applicability=applies("Both designs ask about fragmentation or cohesion."),
        ),
        CaseTraceRival(
            rival_id="challenger_organization",
            label="Challenger organization",
            causal_claim="Challenger coordination provides an alternative capacity to claim authority.",
            scope_condition="Challengers can coordinate beyond episodic participation.",
            case_applicability=applies("Both designs ask about challenger coordination."),
        ),
    ]
    relationships = [
        RivalPairRelationship(
            relationship_id="rel_cohesion_rupture",
            left_rival_id="coercive_cohesion",
            right_rival_id="elite_rupture",
            relationship_types=["mutually_exclusive"],
            rationale="The same bounded organization cannot remain cohesive and rupture in the same respect and time.",
            inferential_consequence="Trace appraisal must preserve timing and organizational level.",
        ),
        RivalPairRelationship(
            relationship_id="rel_cohesion_organization",
            left_rival_id="coercive_cohesion",
            right_rival_id="challenger_organization",
            relationship_types=["compatible"],
            rationale="Both capacities may be present without one logically excluding the other.",
            inferential_consequence="Evidence for one component is not automatically evidence against the other.",
        ),
        RivalPairRelationship(
            relationship_id="rel_rupture_organization",
            left_rival_id="elite_rupture",
            right_rival_id="challenger_organization",
            relationship_types=["conjunctural", "sequential"],
            directional_order=["challenger_organization", "elite_rupture"],
            rationale="Organization may precede and combine with elite rupture.",
            inferential_consequence="Appraise the link and sequence rather than allocate rival shares.",
        ),
    ]
    implications = [
        ObservableImplication(
            implication_id=f"imp_{rival.rival_id}",
            rival_ids=[rival.rival_id],
            description=f"Trace bearing on {rival.label}.",
            expected_trace="A dated organizational action or constraint within the bounded episode.",
            trace_production_process="The relevant organization produces a record through action, order, public claim, or observed response.",
            counterfactual_observation="A directly observed response inconsistent with the proposed component.",
            timing="Within the bounded episode before the endpoint.",
            source_roles=["external_observer", "scholarly_historiography"],
            diagnostic_use="mechanism_link",
            case_applicability=applies("The shared source questions make the trace applicable."),
        )
        for rival in rivals
    ]
    return CaseTraceDesignProposal(
        schema_version="revolution-case-trace-design/v1",
        design_id="case_trace_design_fixture",
        selected_set_sha256=brief["selected_set_sha256"],
        slice_b_manifest_sha256=brief["slice_b_manifest_sha256"],
        source_packet_sha256s=brief["source_packet_sha256s"],
        case_ids=case_ids,
        research_mode="mechanism_focused_explaining_outcome",
        appraisal_mode="qualitative_non_simplex",
        research_question=brief["research_question"],
        design_rationale="The design separates compatible components and one local opposed relationship.",
        rivals=rivals,
        relationships=relationships,
        observable_implications=implications,
        numerical_appraisal_eligibility="not_eligible_nonexclusive",
        numerical_appraisal_rationale="The complete rival graph includes compatible and conjunctural components.",
        non_claims=["This design makes no historical or cross-case causal finding."],
    )


def _proposal(design: CaseTraceDesignProposal, packet: CompleteCaseSourcePacket) -> CaseTraceProposal:
    packet_view = packet_prompt_view(packet)
    selected = []
    for need in packet_view["needs"]:
        if need["exact_relevant_spans"]:
            selected.append(
                CaseTraceAnchorSelection(
                    anchor_id=need["exact_relevant_spans"][0]["anchor_id"],
                    relevance="The admitted span bears directly on the bounded trace.",
                )
            )
    assert selected
    appraisals = [
        CaseEvidenceAppraisalProposal(
            appraisal_id=f"app_{item.implication_id}",
            implication_id=item.implication_id,
            status="observed_consistent",
            anchor_selections=[selected[index % len(selected)]],
            interpretation="The exact packet span is consistent with this bounded trace expectation.",
            rival_relative_implication="Consistency does not allocate normalized support among compatible components.",
            source_limit="The packet remains source-limited and source-conditional.",
        )
        for index, item in enumerate(design.observable_implications)
    ]
    stages = [
        CaseTraceStageProposal(
            stage_id="stage_one",
            sequence=1,
            label="Bounded opening stage",
            description="The packet records a bounded opening action.",
            timing="Early in the bounded episode.",
            status="observed",
            rival_ids=[design.rivals[0].rival_id],
            implication_ids=[design.observable_implications[0].implication_id],
            anchor_selections=[selected[0]],
            source_limit="The trace is limited to the admitted source standpoint.",
        ),
        CaseTraceStageProposal(
            stage_id="stage_two",
            sequence=2,
            label="Bounded endpoint stage",
            description="The packet records a later bounded authority state.",
            timing="By the bounded endpoint.",
            status="contested",
            rival_ids=[design.rivals[1].rival_id],
            implication_ids=[design.observable_implications[1].implication_id],
            anchor_selections=[selected[-1]],
            source_limit="Direct internal authority records remain incomplete.",
        ),
    ]
    return CaseTraceProposal(
        schema_version="revolution-case-trace-proposal/v1",
        proposal_id=f"proposal_{packet.case_id}",
        case_id=packet.case_id,
        accepted_design_sha256=sha256_json(design),
        source_packet_sha256=sha256_json(packet),
        research_mode="mechanism_focused_explaining_outcome",
        appraisal_mode="qualitative_non_simplex",
        evidence_appraisals=appraisals,
        stages=stages,
        edges=[
            CaseTraceEdgeProposal(
                edge_id="edge_one_two",
                from_stage_id="stage_one",
                to_stage_id="stage_two",
                status="observed_sequence",
                description="The admitted packet places the two bounded stages in sequence.",
                rival_ids=[design.rivals[0].rival_id, design.rivals[1].rival_id],
                implication_ids=[design.observable_implications[0].implication_id],
                anchor_selections=[selected[0], selected[-1]],
                missing_test="Direct records are needed to establish whether the first stage caused the second.",
            )
        ],
        outcome_summary="The packet supports a bounded source-conditional endpoint description.",
        claim_limits=["Do not infer causation from sequence alone."],
        evidence_agenda=["Seek the direct record identified by the missing test."],
        non_claims=["This trace is not a probability or cross-case causal conclusion."],
    )


def _candidate_anchors(manifest, case_id: str) -> list[SourcePassageAnchor]:
    anchors: list[SourcePassageAnchor] = []
    slice_a_manifest_path = Path(manifest.slice_a_manifest.path)
    slice_a = json.loads(slice_a_manifest_path.read_text("utf-8"))
    for item in slice_a["cases"]:
        if item["case_id"] != case_id:
            continue
        path = slice_a_manifest_path.parent / item["anchor_catalog"]["path"]
        anchors.extend(
            SourcePassageAnchor.model_validate(value)
            for value in json.loads(path.read_text("utf-8"))
        )
    for item in manifest.needs:
        if item.case_id != case_id:
            continue
        path = SLICE_B_ROOT / item.anchor_catalog.path
        anchors.extend(
            SourcePassageAnchor.model_validate(value)
            for value in json.loads(path.read_text("utf-8"))
        )
    return anchors


def _with_candidate_dispositions(
    proposal: CaseTraceProposal,
    design: CaseTraceDesignProposal,
    packet: CompleteCaseSourcePacket,
    anchors: list[SourcePassageAnchor],
) -> CaseTraceProposal:
    proposal = proposal.model_copy(deep=True)
    anchors_by_id = {item.anchor_id: item for item in anchors}
    compact_quotes = {
        anchor_id: anchor.exact_text[: min(120, len(anchor.exact_text))]
        for anchor_id, anchor in anchors_by_id.items()
    }
    for surface in [
        *proposal.evidence_appraisals,
        *proposal.stages,
        *proposal.edges,
    ]:
        for selection in surface.anchor_selections:
            selection.selected_quote = compact_quotes[selection.anchor_id]
    used_ids = {
        selection.anchor_id
        for surface in [
            *proposal.evidence_appraisals,
            *proposal.stages,
            *proposal.edges,
        ]
        for selection in surface.anchor_selections
    }
    admitted_sources = {
        source_id
        for need in packet.need_packets
        for source_id in need.assessment.admitted_source_ids
    }
    dispositions = []
    for anchor in anchors:
        if anchor.anchor_id in used_ids:
            disposition = "admitted"
        elif anchor.source_id in admitted_sources:
            disposition = "nondiagnostic"
        else:
            disposition = "rejected"
        dispositions.append(
            CaseTraceCandidateDisposition(
                anchor_id=anchor.anchor_id,
                source_id=anchor.source_id,
                disposition=disposition,
                proposition="A bounded candidate proposition retained for selection audit.",
                disposition_reason=(
                    "Selected in the proposed trace."
                    if disposition == "admitted"
                    else "Not selected under the bounded fixture judgment."
                ),
                rival_ids=(
                    [design.rivals[0].rival_id]
                    if disposition == "admitted"
                    else []
                ),
                implication_ids=(
                    [design.observable_implications[0].implication_id]
                    if disposition == "admitted"
                    else []
                ),
            )
        )
    return proposal.model_copy(update={"candidate_dispositions": dispositions})


def _enrich_source_criticism(packet: CompleteCaseSourcePacket) -> CompleteCaseSourcePacket:
    payload = packet.model_dump(mode="json")
    for need in payload["need_packets"]:
        for judgment in need["assessment"]["proposal"]["source_judgments"]:
            judgment.update(
                {
                    "audience": "Bounded fixture audience.",
                    "purpose": "Bounded fixture purpose.",
                    "competence": "Bounded fixture competence.",
                    "preservation": "Bounded fixture preservation custody.",
                    "temporal_proximity": "Bounded fixture temporal proximity.",
                }
            )
    return CompleteCaseSourcePacket.model_validate(payload)


def _screening_for_trace(design, packet, anchors, used_ids):
    chunks = build_screening_chunks(packet=packet, anchors=anchors)
    responses = []
    for index, chunk in enumerate(chunks, start=1):
        eligible_ids = {chunk[0].anchor_id, *used_ids}
        rejected_id = next(
            (
                anchor.anchor_id
                for anchor in chunk
                if anchor.anchor_id not in eligible_ids
            ),
            None,
        )
        responses.append(
            CandidateScreeningChunkResponse(
                schema_version="revolution-candidate-screening-chunk/v1",
                chunk_id=f"screen_{packet.case_id}_{index:04d}",
                judgments=[
                    AnchorScreenJudgment(
                        anchor_id=anchor.anchor_id,
                        source_id=anchor.source_id,
                        disposition=(
                            "eligible"
                            if anchor.anchor_id in eligible_ids
                            else "rejected"
                            if anchor.anchor_id == rejected_id
                            else "nondiagnostic"
                        ),
                        proposition="A bounded screening fixture proposition.",
                        disposition_reason="Fixture screening disposition.",
                        rival_ids=[design.rivals[0].rival_id]
                        if anchor.anchor_id in eligible_ids
                        else [],
                        implication_ids=[
                            design.observable_implications[0].implication_id
                        ]
                        if anchor.anchor_id in eligible_ids
                        else [],
                    )
                    for anchor in chunk
                ],
            )
        )
    return assemble_screening_artifact(
        design=design, packet=packet, anchors=anchors, responses=responses
    )


def _audit(design, proposals, *, strengthen=False):
    case_audits = []
    for proposal in proposals:
        case_audits.append(
            CaseTraceCaseAudit(
                case_id=proposal.case_id,
                proposal_sha256=sha256_json(proposal),
                appraisal_audits=[
                    CaseTraceItemAudit(
                        target_id=item.appraisal_id,
                        disposition="retain",
                        rationale="The exact source binding and bounded interpretation remain warranted.",
                    )
                    for item in proposal.evidence_appraisals
                ],
                stage_audits=[
                    CaseTraceItemAudit(
                        target_id=item.stage_id,
                        disposition="retain",
                        rationale="The stage remains bounded to its exact source span.",
                    )
                    for item in proposal.stages
                ],
                edge_audits=[
                    CaseTraceItemAudit(
                        target_id=item.edge_id,
                        disposition="weaken" if strengthen else "retain",
                        weakened_status="supported_causal_link" if strengthen else None,
                        rationale="Fixture decision for conservative audit validation.",
                    )
                    for item in proposal.edges
                ],
                disposition="accepted_with_corrections" if strengthen else "accepted",
                source_regime_assessment="The case remains bounded by its accepted asymmetric source packet.",
                case_limit_review="The proposal preserves packet-level claim limits.",
                rationale="All candidate surfaces received an exact audit decision.",
            )
        )
    return CaseTraceTerminalAudit(
        schema_version="revolution-case-trace-terminal-audit/v1",
        audit_id="case_trace_terminal_audit_fixture",
        accepted_design_sha256=sha256_json(design),
        case_audits=case_audits,
        pair_disposition="accepted_with_corrections" if strengthen else "accepted",
        source_asymmetry_summary="The two producer regimes differ and are not evidentiary equivalents.",
        comparison_limits=["This paired audit makes no cross-case causal conclusion."],
        non_claims=["No population, effect, or representativeness claim is made."],
    )


@pytest.mark.plans(41)
def test_pre_evidence_design_prompt_excludes_packet_findings_and_exact_spans(authentic_inputs):
    manifest, source_design, _packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    prompt = render_design_prompt(brief)
    assert "exact_relevant_spans" not in prompt
    assert "bounded_finding" not in prompt
    assert set(brief) == {
        "selected_set_sha256",
        "slice_b_manifest_sha256",
        "source_packet_sha256s",
        "case_ids",
        "selected_cases",
        "research_question",
        "theory_expectation",
        "shared_constructs",
        "shared_questions",
        "admissible_source_roles",
        "asymmetry_policy",
        "non_claims",
        "research_mode",
        "appraisal_mode",
    }


@pytest.mark.plans(41)
def test_case_trace_design_requires_every_rival_pair_exactly_once(authentic_inputs):
    _manifest, source_design, _packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    payload = design.model_dump(mode="json")
    payload["relationships"][-1]["left_rival_id"] = "coercive_cohesion"
    payload["relationships"][-1]["right_rival_id"] = "elite_rupture"
    payload["relationships"][-1]["directional_order"] = [
        "coercive_cohesion",
        "elite_rupture",
    ]
    with pytest.raises(ValidationError, match="unordered rival relationship pairs"):
        CaseTraceDesignProposal.model_validate(payload)


@pytest.mark.plans(41)
def test_design_audit_cannot_silently_change_an_accepted_design(authentic_inputs):
    _manifest, source_design, _packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    proposal = _design(brief)
    changed = proposal.model_copy(update={"design_rationale": "Silently changed."})
    audit = CaseTraceDesignAudit(
        schema_version="revolution-case-trace-design-audit/v1",
        audit_id="design_audit_fixture",
        proposal_sha256=sha256_json(proposal),
        disposition="accepted",
        rival_omission_audit="No material omission identified.",
        rival_absorption_audit="No rival absorbs the remaining components.",
        relationship_coverage_audit="All unordered pairs are covered.",
        implication_coverage_audit="Every rival has an implication.",
        case_applicability_audit="Both cases are dispositioned.",
        effective_design=changed,
        rationale="The design is accepted.",
    )
    with pytest.raises(CaseTraceContractError, match="cannot silently change"):
        validate_design_audit(audit, brief=brief, proposal=proposal)


@pytest.mark.plans(41)
def test_case_trace_uses_one_global_anchor_key_and_rejects_unknown_anchor(authentic_inputs):
    _manifest, source_design, packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    proposal = _proposal(design, packets[0])
    bad = proposal.model_copy(deep=True)
    bad.evidence_appraisals[0].anchor_selections[0].anchor_id = "anchor_missing_0001"
    with pytest.raises(CaseTraceContractError, match="unknown, rejected, or cross-case"):
        validate_case_trace_proposal(bad, design=design, packet=packets[0])

    redundant = proposal.model_dump(mode="json")
    redundant["evidence_appraisals"][0]["anchor_selections"][0]["need_id"] = (
        "redundant_need"
    )
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        CaseTraceProposal.model_validate(redundant)


@pytest.mark.plans(43)
def test_fresh_case_trace_dispositions_cover_full_anchor_universe(authentic_inputs):
    manifest, source_design, packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    packet = _enrich_source_criticism(packets[0])
    anchors = _candidate_anchors(manifest, packet.case_id)
    base = _proposal(design, packet)
    used_ids = {
        selection.anchor_id
        for surface in [*base.evidence_appraisals, *base.stages, *base.edges]
        for selection in surface.anchor_selections
    }
    screening = _screening_for_trace(design, packet, anchors, used_ids)
    screened_eligible = eligible_anchors(screening)
    proposal = _with_candidate_dispositions(
        base, design, packet, screened_eligible
    )
    validated = validate_case_trace_proposal(
        proposal,
        design=design,
        packet=packet,
        candidate_screening=screening,
    )
    assert len(validated.candidate_dispositions) == len(screened_eligible)
    assert len(screened_eligible) < len(anchors) / 5
    assert {item.disposition for item in validated.candidate_dispositions} >= {
        "admitted",
        "nondiagnostic",
    }

    missing = validated.model_copy(deep=True)
    missing.candidate_dispositions.pop()
    with pytest.raises(CaseTraceContractError, match="every supplied anchor"):
        validate_case_trace_proposal(
            missing,
            design=design,
            packet=packet,
            candidate_screening=screening,
        )

    missing_quote = validated.model_copy(deep=True)
    missing_quote.evidence_appraisals[0].anchor_selections[0].selected_quote = None
    with pytest.raises(CaseTraceContractError, match="lacks compact exact quote"):
        validate_case_trace_proposal(
            missing_quote,
            design=design,
            packet=packet,
            candidate_screening=screening,
        )


@pytest.mark.plans(43)
def test_screening_and_trace_reconstruct_complete_review_universe(
    authentic_inputs, tmp_path
):
    manifest, source_design, packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    enriched_packets = [_enrich_source_criticism(packet) for packet in packets]
    proposals = []
    screenings = {}
    for packet in enriched_packets:
        anchors = _candidate_anchors(manifest, packet.case_id)
        base = _proposal(design, packet)
        used_ids = {
            selection.anchor_id
            for surface in [*base.evidence_appraisals, *base.stages, *base.edges]
            for selection in surface.anchor_selections
        }
        screening = _screening_for_trace(design, packet, anchors, used_ids)
        proposal = _with_candidate_dispositions(
            base, design, packet, eligible_anchors(screening)
        )
        proposals.append(
            validate_case_trace_proposal(
                proposal,
                design=design,
                packet=packet,
                candidate_screening=screening,
            )
        )
        screenings[packet.case_id] = screening
    audit = validate_terminal_audit(
        _audit(design, proposals),
        design=design,
        packets=enriched_packets,
        proposals=proposals,
    )
    traces = materialize_case_traces(
        design=design,
        packets=enriched_packets,
        proposals=proposals,
        audit=audit,
        candidate_screening_by_case=screenings,
    )
    build_cases = []
    design_path = tmp_path / "accepted_design.json"
    design_payload = json.dumps(design.model_dump(mode="json"), indent=2) + "\n"
    design_path.write_text(design_payload, encoding="utf-8")
    for trace in traces:
        assert len(trace.candidate_universe) == len(screenings[trace.case_id].records)
        assert {item.disposition for item in trace.candidate_universe} >= {
            "admitted",
            "nondiagnostic",
        }
        selected_refs = [
            ref
            for appraisal in trace.evidence_appraisals
            for ref in appraisal.evidence_refs
        ]
        assert selected_refs
        assert all(ref.selected_quote in ref.exact_text for ref in selected_refs)
        assert all(ref.selected_quote_sha256 for ref in selected_refs)
        admitted_ids = [
            item.anchor_id
            for item in trace.candidate_universe
            if item.disposition == "admitted"
        ]
        dependence_prompt = render_review_dependence_prompt(
            design=design,
            packet=next(
                item for item in enriched_packets if item.case_id == trace.case_id
            ),
            trace=trace,
        )
        assert len(dependence_prompt) < 180_000
        dependence_clusters = validate_review_dependence_plan(
            ReviewDependencePlanResponse(
                schema_version="revolution-review-dependence-plan/v1",
                case_id=trace.case_id,
                clusters=[
                    ProposedDependenceCluster(
                        cluster_id=f"cluster_{trace.case_id}",
                        anchor_ids=admitted_ids,
                        rationale="Fixture joint review cluster.",
                        joint_judgment_required=len(admitted_ids) > 1,
                        rival_dependence_notes=[
                            RivalDependenceNote(
                                rival_id=rival.rival_id,
                                assessment="Fixture retains unresolved rival-specific dependence.",
                            )
                            for rival in design.rivals
                        ],
                    )
                ],
                global_limit="Fixture does not establish conditional independence.",
            ),
            design=design,
            trace=trace,
        )
        review_packet = materialize_blinded_historical_review_packet(
            packet_id=f"review_{trace.case_id}",
            design=design,
            source_packet=next(
                item for item in enriched_packets if item.case_id == trace.case_id
            ),
            screening=screenings[trace.case_id],
            trace=trace,
            search=ReviewPacketSearchInput(
                queries=["Frozen authentic-catalog retrieval queries."],
                inclusion_rules=["Retain every exact anchor in the catalog."],
                exclusion_rules=["Reject only under the frozen relevance rules."],
                stopping_rule="Stop after every retained source anchor is screened.",
            ),
            dependence_clusters=dependence_clusters,
        )
        assert len(review_packet.candidate_universe) == len(
            screenings[trace.case_id].records
        )
        assert {item.candidate_id for item in review_packet.evidence} == set(
            admitted_ids
        )
        rendered = json.dumps(review_packet.model_dump(mode="json"))
        assert "openrouter" not in rendered
        assert "gpt-" not in rendered
        packet = next(
            item for item in enriched_packets if item.case_id == trace.case_id
        )
        artifact_refs = {}
        for label, artifact in (
            ("source_packet", packet),
            ("screening", screenings[trace.case_id]),
            ("trace", trace),
        ):
            path = tmp_path / f"{trace.case_id}_{label}.json"
            payload = json.dumps(artifact.model_dump(mode="json"), indent=2) + "\n"
            path.write_text(payload, encoding="utf-8")
            artifact_refs[label] = {
                "path": path.name,
                "sha256": hashlib.sha256(payload.encode()).hexdigest(),
            }
        build_cases.append(
            {
                "case_id": trace.case_id,
                "packet_id": f"review_{trace.case_id}",
                **artifact_refs,
                "search": {
                    "queries": ["Frozen authentic-catalog retrieval queries."],
                    "inclusion_rules": ["Retain every exact anchor in the catalog."],
                    "exclusion_rules": ["Reject only under frozen relevance rules."],
                    "stopping_rule": "Stop after every retained source anchor is screened.",
                },
                "dependence_clusters": [
                    item.model_dump(mode="json") for item in dependence_clusters
                ],
                "output_filename": f"{trace.case_id}.review.json",
            }
        )
    specification = {
        "schema_version": "plan043-historical-review-build/v1",
        "design": {
            "path": design_path.name,
            "sha256": hashlib.sha256(design_payload.encode()).hexdigest(),
        },
        "cases": build_cases,
    }
    specification_path = tmp_path / "build.json"
    specification_path.write_text(json.dumps(specification), encoding="utf-8")
    receipt = build_historical_review_packets(
        specification_path=specification_path,
        output_dir=tmp_path / "review_packets",
    )
    assert len(receipt.packets) == 2
    assert all(item.candidate_count > item.admitted_count > 0 for item in receipt.packets)

@pytest.mark.plans(41)
def test_case_prompt_contains_only_its_packet_and_exact_admitted_spans(authentic_inputs):
    _manifest, source_design, packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    prompt = render_case_trace_prompt(design=design, packet=packets[0])
    assert packets[0].case_id in prompt
    other_view = packet_prompt_view(packets[1])
    other_exact_text = other_view["needs"][0]["exact_relevant_spans"][0]["exact_text"]
    assert other_exact_text not in prompt
    view = packet_prompt_view(packets[0])
    assert sum(len(item["exact_relevant_spans"]) for item in view["needs"]) > 0
    assert all("raw_path" not in json.dumps(item) for item in view["needs"])


@pytest.mark.plans(41)
def test_terminal_audit_is_exhaustive_and_cannot_strengthen(authentic_inputs):
    _manifest, source_design, packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    proposals = [_proposal(design, packet) for packet in packets]
    audit = _audit(design, proposals, strengthen=True)
    with pytest.raises(CaseTraceContractError, match="strengthen edge"):
        validate_terminal_audit(
            audit, design=design, packets=packets, proposals=proposals
        )

    complete = _audit(design, proposals)
    complete.case_audits[0].appraisal_audits.pop()
    with pytest.raises(CaseTraceContractError, match="every evidence appraisal"):
        validate_terminal_audit(
            complete, design=design, packets=packets, proposals=proposals
        )


@pytest.mark.plans(41)
def test_terminal_prompt_binds_both_proposals_without_cross_case_conclusion(authentic_inputs):
    _manifest, source_design, packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    proposals = [_proposal(design, packet) for packet in packets]
    prompt = render_terminal_audit_prompt(
        design=design, packets=packets, proposals=proposals
    )
    assert all(sha256_json(proposal) in prompt for proposal in proposals)
    assert "make no cross-case causal" in prompt.lower()


@pytest.mark.plans(41)
def test_terminal_materialization_preserves_exact_evidence_and_source_limits(authentic_inputs):
    _manifest, source_design, packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    proposals = [_proposal(design, packet) for packet in packets]
    audit = validate_terminal_audit(
        _audit(design, proposals),
        design=design,
        packets=packets,
        proposals=proposals,
    )
    traces = materialize_case_traces(
        design=design,
        packets=packets,
        proposals=proposals,
        audit=audit,
    )

    assert len(traces) == 2
    assert all(item.lifecycle == "source_limited" for item in traces)
    assert all(item.appraisal_mode == "qualitative_non_simplex" for item in traces)
    assert all(item.evidence_appraisals[0].evidence_refs for item in traces)
    assert all(
        ref.exact_text_sha256 == hashlib.sha256(ref.exact_text.encode()).hexdigest()
        for trace in traces
        for appraisal in trace.evidence_appraisals
        for ref in appraisal.evidence_refs
    )


@pytest.mark.plans(44)
def test_legacy_trace_discards_fresh_only_fields(authentic_inputs):
    _manifest, source_design, packets, packet_hashes = authentic_inputs
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=packet_hashes,
        slice_b_manifest_sha256=SLICE_B_MANIFEST_SHA256,
    )
    design = _design(brief)
    proposal = _proposal(design, packets[0])
    first = proposal.evidence_appraisals[0]
    altered_selection = first.anchor_selections[0].model_copy(
        update={"selected_quote": "decoded text that is not a literal substring"}
    )
    candidate_disposition = CaseTraceCandidateDisposition(
        anchor_id=altered_selection.anchor_id,
        source_id="unused_source",
        disposition="nondiagnostic",
        proposition="A fresh-only candidate-universe judgment.",
        disposition_reason="No screened universe exists in legacy mode.",
        rival_ids=[],
        implication_ids=[],
    )
    altered = proposal.model_copy(
        update={
            "evidence_appraisals": [
                first.model_copy(update={"anchor_selections": [altered_selection]}),
                *proposal.evidence_appraisals[1:],
            ],
            "candidate_dispositions": [candidate_disposition],
        }
    )

    validated = validate_case_trace_proposal(
        altered,
        design=design,
        packet=packets[0],
    )

    assert validated.evidence_appraisals[0].anchor_selections[0].selected_quote is None
    assert validated.candidate_dispositions == []


@pytest.mark.plans(41)
def test_runner_prepare_preflights_inputs_and_schemas_without_paid_dispatch(tmp_path: Path):
    output = tmp_path / "slice_c"
    completed = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "scripts/run_revolution_case_traces.py"),
            "--mode",
            "prepare",
            "--output-dir",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    readout = json.loads(completed.stdout)
    manifest = json.loads((output / "manifest.json").read_text("utf-8"))
    measurements = json.loads((output / "prompt_measurements.json").read_text("utf-8"))

    assert readout["lifecycle"] == "prepared"
    assert manifest["semantic_call_count_completed"] == 0
    assert set(measurements["response_schemas"]) == {
        "design_proposal",
        "design_audit",
        "case_trace",
        "terminal_audit",
    }
    assert set(measurements["calls"]) == {"design_proposal"}
    assert "adaptive" in measurements["adaptive_prompt_policy"].lower()


@pytest.mark.plans(44)
def test_runner_prepare_binds_plan044_source_cohort_without_paid_dispatch(
    tmp_path: Path,
):
    source_root = (
        DATA_ROOT
        / "source_development"
        / "plan044_france_hungary_complete_v2"
    )
    output = tmp_path / "plan044_case_traces"
    trace_id = "plan044-france-hungary-case-traces-v1"
    completed = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "scripts/run_revolution_case_traces.py"),
            "--mode",
            "prepare",
            "--slice-b-root",
            str(source_root),
            "--output-dir",
            str(output),
            "--trace-id",
            trace_id,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    readout = json.loads(completed.stdout)
    manifest = json.loads((output / "manifest.json").read_text("utf-8"))

    assert readout["lifecycle"] == "prepared"
    assert manifest["trace_id"] == trace_id
    assert manifest["slice_b_manifest"]["sha256"] == hashlib.sha256(
        (source_root / "manifest.json").read_bytes()
    ).hexdigest()
    assert {item["case_id"] for item in manifest["cases"]} == {
        "case_829e1f5a806ecf64cd5d",
        "case_df5e5dd293f3bf14155c",
    }
