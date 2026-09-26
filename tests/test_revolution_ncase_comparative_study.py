from __future__ import annotations

from pathlib import Path

import pytest

from pt.revolution_ncase_comparative_study import (
    NCaseAuditDecision,
    NCaseBlockCaseDisposition,
    NCaseBlockObservation,
    NCaseBlockSynthesis,
    NCaseComparativeAudit,
    NCaseComparativeClaim,
    NCaseComparativeContractError,
    NCaseComparativeEvidenceTarget,
    NCaseComparativeProposal,
    NCaseCrossBlockSynthesis,
    audit_coverage_counts,
    build_design,
    compact_trace_transport,
    load_ncase_inputs,
    materialize_study,
    render_proposal_prompt,
    validate_audit,
    validate_proposal,
)
from pt.schemas_study import CaseTraceSurfaceRef

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
    requires_revolution_corpus,
)

# The corpus is pipeline output that is not committed to the repository.
# Skip rather than fail when this machine does not have it; a corpus that
# is present but incomplete still fails loudly.
pytestmark = requires_data_root



DATA_ROOT = DATA_ROOT
STUDY_PATH = (
    DATA_ROOT
    / "revolution_study/v1/ncase_studies/plan044_adoption_v8/study.json"
)
STUDY_SHA256 = "31dedc1a82477db4f03d938ed1862ec042f67e92d4f9f88d9e1415e59b6f5144"
MAY_1968_CASE_ID = "case_00adb6a1581564863393"


def _inputs():
    study, traces = load_ncase_inputs(
        study_path=STUDY_PATH,
        expected_study_sha256=STUDY_SHA256,
        data_root=DATA_ROOT,
    )
    design = build_design(
        study=study,
        traces=traces,
        study_file_sha256=STUDY_SHA256,
    )
    return study, traces, design


def _ref(trace) -> CaseTraceSurfaceRef:
    appraisal = trace.evidence_appraisals[0]
    return CaseTraceSurfaceRef(
        case_id=trace.case_id,
        surface_kind="appraisal",
        surface_id=appraisal.appraisal_id,
        evidence_anchor_ids=[appraisal.evidence_refs[0].anchor_id],
    )


def _proposal(design, traces) -> NCaseComparativeProposal:
    trace_by_id = {item.case_id: item for item in traces}
    blocks = []
    claims = []
    for index, block in enumerate(design.blocks, start=1):
        dispositions = [
            NCaseBlockCaseDisposition(
                case_id=case_id,
                comparative_role=(
                    "construct_boundary_only"
                    if case_id == MAY_1968_CASE_ID
                    else "substantive_comparison"
                ),
                rationale="The role follows the frozen comparison design and trace limits.",
                trace_refs=[_ref(trace_by_id[case_id])],
            )
            for case_id in block.case_ids
        ]
        substantive_ids = [
            case_id for case_id in block.case_ids if case_id != MAY_1968_CASE_ID
        ]
        observation = NCaseBlockObservation(
            observation_id=f"observation_{index}",
            observation_kind="difference",
            case_trace_refs=[_ref(trace_by_id[case_id]) for case_id in substantive_ids[:2]],
            observation="The two bounded traces record different configurations.",
            comparative_implication="The contrast motivates a bounded pathway comparison.",
            source_limit="Both source-limited traces retain unresolved links.",
        )
        blocks.append(
            NCaseBlockSynthesis(
                block_id=block.block_id,
                case_dispositions=dispositions,
                observations=[observation],
                synthesis="The block supports a bounded descriptive contrast.",
                alternative_interpretations=["The apparent difference may reflect source opportunity."],
                dependence_assessment="The declared dependence risks prevent replication claims.",
                causal_language_limit="Sequence is not treated as identified causation.",
            )
        )
        claims.append(
            NCaseComparativeClaim(
                claim_id=f"claim_{index}",
                claim_kind="descriptive_contrast",
                block_ids=[block.block_id],
                observation_ids=[observation.observation_id],
                claim="The retained traces support a bounded descriptive contrast.",
                confidence="tentative",
                scope="Only the named block and admitted source packets.",
                limiting_conditions=["Source regimes and dependence differ."],
            )
        )
    first = traces[0]
    first_ref = _ref(first)
    return NCaseComparativeProposal(
        schema_version="revolution-ncase-comparative-proposal/v1",
        proposal_id="ten_case_candidate",
        design_sha256="0" * 64,
        blocks=blocks,
        cross_block_synthesis=NCaseCrossBlockSynthesis(
            recurring_configurations=["Mobilization and coercive alignment recur in differing sequences."],
            pathway_variation=["Authority endpoints follow more than one observed pathway."],
            construct_boundary_conclusion="May 1968 remains boundary-only.",
            dependence_conclusion="The cases cannot be counted as independent replications.",
            unresolved_explanations=["Several causal links remain unresolved."],
        ),
        claims=claims,
        evidence_targets=[
            NCaseComparativeEvidenceTarget(
                target_id="target_one",
                case_id=first.case_id,
                surface_kind=first_ref.surface_kind,
                surface_id=first_ref.surface_id,
                requested_source_role="incumbent_official",
                evidence_needed="A direct record addressing the unresolved transition.",
                decision_it_could_change="Whether the block supports more than sequence.",
                availability_nonclaim="The record may not exist or be accessible.",
            )
        ],
        comparative_summary="A bounded five-block synthesis with explicit limits.",
        non_claims=[
            "No population estimate.",
            "No necessity claim.",
            "No sufficiency claim.",
            "No calibrated probability.",
        ],
    )


def _accepted_audit(proposal) -> NCaseComparativeAudit:
    return NCaseComparativeAudit(
        schema_version="revolution-ncase-comparative-audit/v1",
        audit_id="separate_audit",
        proposal_sha256="0" * 64,
        block_audits=[
            NCaseAuditDecision(target_id=item.block_id, disposition="retain", rationale="Bounded.")
            for item in proposal.blocks
        ],
        observation_audits=[
            NCaseAuditDecision(target_id=item.observation_id, disposition="retain", rationale="Grounded.")
            for block in proposal.blocks
            for item in block.observations
        ],
        claim_audits=[
            NCaseAuditDecision(target_id=item.claim_id, disposition="retain", rationale="Limited.")
            for item in proposal.claims
        ],
        evidence_target_audits=[
            NCaseAuditDecision(target_id=item.target_id, disposition="retain", rationale="Trace-bound.")
            for item in proposal.evidence_targets
        ],
        construct_boundary_audit="May 1968 remains construct-boundary-only.",
        dependence_audit="Dependence is explicit.",
        overclaim_audit="No prohibited generalization is present.",
        disposition="accepted",
        rationale="The proposal is bounded and trace-grounded.",
    )


@pytest.mark.plans(44)
def test_ten_case_comparison_covers_five_blocks_and_exact_traces() -> None:
    study, traces, design = _inputs()
    proposal = validate_proposal(_proposal(design, traces), design=design, traces=traces)
    audit = validate_audit(_accepted_audit(proposal), proposal=proposal)
    result = materialize_study(design=design, proposal=proposal, audit=audit)

    assert len(result.design.cases) == 10
    assert len(result.blocks) == 5
    assert result.lifecycle == "source_limited"
    assert result.design.construct_boundary_only_case_ids == [MAY_1968_CASE_ID]
    may_roles = [
        item.comparative_role
        for block in result.blocks
        for item in block.case_dispositions
        if item.case_id == MAY_1968_CASE_ID
    ]
    assert may_roles == ["construct_boundary_only"]
    transport = compact_trace_transport(study=study, traces=traces)
    assert len(transport["case_traces"]) == 10
    assert len(transport["evidence_catalog"]) > 100
    assert len(transport["allowed_surface_catalog"]) > 100
    assert all(item["allowed_anchor_ids"] for item in transport["allowed_surface_catalog"])
    assert "45-pair tournament" in render_proposal_prompt(
        design=design, transport=transport
    )


def test_may_1968_cannot_enter_substantive_comparison() -> None:
    _, traces, design = _inputs()
    proposal = _proposal(design, traces)
    boundary_block = next(
        item for item in proposal.blocks if item.block_id == "transformation_and_boundary_scope"
    )
    may = next(item for item in boundary_block.case_dispositions if item.case_id == MAY_1968_CASE_ID)
    may.comparative_role = "substantive_comparison"

    with pytest.raises(NCaseComparativeContractError, match="case role violates design"):
        validate_proposal(proposal, design=design, traces=traces)


def test_separate_audit_must_cover_every_observation() -> None:
    _, traces, design = _inputs()
    proposal = validate_proposal(_proposal(design, traces), design=design, traces=traces)
    audit = _accepted_audit(proposal)
    audit.observation_audits.pop()

    with pytest.raises(NCaseComparativeContractError, match="every observation"):
        validate_audit(audit, proposal=proposal)


def test_audit_coverage_counts_are_derived_from_typed_decisions() -> None:
    _, traces, design = _inputs()
    proposal = validate_proposal(_proposal(design, traces), design=design, traces=traces)
    audit = validate_audit(_accepted_audit(proposal), proposal=proposal)
    assert audit_coverage_counts(proposal, audit) == {
        "blocks": 5,
        "observations": 5,
        "claims": 5,
        "evidence_targets": 1,
    }
