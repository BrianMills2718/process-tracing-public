from __future__ import annotations

from pathlib import Path

import pytest

from revolution_corpus import requires_revolution_corpus

from pt.revolution_full_case_projection import (
    MAY_1968_CASE_ID,
    load_terminal_projection_registry,
)
from pt.revolution_ncase_comparative_study import (
    NCaseAuditDecision,
    NCaseComparativeClaim,
    NCaseCrossBlockSynthesis,
)
from pt.revolution_source_development import sha256_json
from pt.revolution_terminal_comparative_study import (
    ProjectionSurfaceRef,
    TerminalBlockCaseDisposition,
    TerminalBlockObservation,
    TerminalBlockSynthesis,
    TerminalComparativeAudit,
    TerminalComparativeContractError,
    TerminalComparativeEvidenceTarget,
    TerminalComparativeProposal,
    build_terminal_design,
    compact_projection_transport,
    materialize_terminal_study,
    projection_surface_catalog,
    render_terminal_audit_prompt,
    render_terminal_proposal_prompt,
    validate_terminal_audit,
    validate_terminal_proposal,
)


DATA_ROOT = Path.home() / "projects/data/process_tracing"
REGISTRY_PATH = (
    Path(__file__).parents[1]
    / "input_text/revolution_study/plan044_terminal_projection_inputs_v1.json"
)
pytestmark = pytest.mark.plans(44)


def _inputs():
    _, study, _, terminal = load_terminal_projection_registry(
        registry_path=REGISTRY_PATH,
        data_root=DATA_ROOT,
    )
    design = build_terminal_design(study=study, terminal=terminal)
    return study, terminal, design


def _refs(terminal):
    catalog = projection_surface_catalog(terminal)
    by_case = {}
    for (case_id, kind, surface_id), anchors in sorted(catalog.items()):
        by_case.setdefault(
            case_id,
            ProjectionSurfaceRef(
                case_id=case_id,
                surface_kind=kind,
                surface_id=surface_id,
                evidence_anchor_ids=sorted(anchors),
            ),
        )
    return by_case


def _proposal(design, terminal):
    refs = _refs(terminal)
    blocks = []
    claims = []
    for index, block in enumerate(design.blocks, start=1):
        dispositions = [
            TerminalBlockCaseDisposition(
                case_id=case_id,
                comparative_role=(
                    "construct_boundary_only"
                    if case_id == MAY_1968_CASE_ID
                    else "substantive_comparison"
                ),
                rationale="The role follows the frozen design and accepted projection.",
                projection_refs=[refs[case_id]],
            )
            for case_id in block.case_ids
        ]
        substantive = [
            case_id for case_id in block.case_ids if case_id != MAY_1968_CASE_ID
        ]
        observation = TerminalBlockObservation(
            observation_id=f"terminal_observation_{index}",
            observation_kind="difference",
            projection_refs=[refs[case_id] for case_id in substantive[:2]],
            observation="The accepted projections retain a bounded difference.",
            comparative_implication="The contrast motivates a pathway qualification.",
            strongest_alternative="Source opportunity may account for the difference.",
            source_limit="Both full cases remain source-limited.",
        )
        blocks.append(
            TerminalBlockSynthesis(
                block_id=block.block_id,
                case_dispositions=dispositions,
                observations=[observation],
                synthesis="The block supports one bounded descriptive contrast.",
                alternative_interpretations=["The contrast may be source-regime specific."],
                dependence_assessment="Declared dependence prevents replication counting.",
                causal_language_limit="Observed order is not identified causation.",
            )
        )
        claims.append(
            NCaseComparativeClaim(
                claim_id=f"terminal_claim_{index}",
                claim_kind="descriptive_contrast",
                block_ids=[block.block_id],
                observation_ids=[observation.observation_id],
                claim="The accepted projections support a bounded contrast.",
                confidence="tentative",
                scope="Only the named block and admitted case corpora.",
                limiting_conditions=["Source regimes and dependence differ."],
            )
        )
    first_case = design.cases[0].case_id
    first_ref = refs[first_case]
    return TerminalComparativeProposal(
        schema_version="revolution-terminal-comparative-proposal/v2",
        proposal_id="terminal_ten_case_candidate",
        design_sha256="0" * 64,
        blocks=blocks,
        cross_block_synthesis=NCaseCrossBlockSynthesis(
            recurring_configurations=["Configuration descriptions recur without frequency claims."],
            pathway_variation=["The accepted projections retain more than one sequence."],
            construct_boundary_conclusion="May 1968 remains boundary-only.",
            dependence_conclusion="The cases are not independent replications.",
            unresolved_explanations=["Several causal transitions remain unresolved."],
        ),
        claims=claims,
        evidence_targets=[
            TerminalComparativeEvidenceTarget(
                target_id="terminal_target_one",
                case_id=first_case,
                surface_kind=first_ref.surface_kind,
                surface_id=first_ref.surface_id,
                requested_source_role="incumbent_official",
                evidence_needed="A direct record bearing on the unresolved transition.",
                decision_it_could_change="Whether the contrast supports more than sequence.",
                availability_nonclaim="The record may not exist or be accessible.",
            )
        ],
        comparative_summary="A bounded five-block synthesis over accepted projections.",
        nonclaims=[
            "No population estimate.",
            "No necessity claim.",
            "No sufficiency claim.",
            "No calibrated probability.",
        ],
    )


def _audit(proposal):
    return TerminalComparativeAudit(
        schema_version="revolution-terminal-comparative-audit/v2",
        audit_id="terminal_separate_audit",
        proposal_sha256="0" * 64,
        block_audits=[
            NCaseAuditDecision(
                target_id=item.block_id, disposition="retain", rationale="Bounded."
            )
            for item in proposal.blocks
        ],
        observation_audits=[
            NCaseAuditDecision(
                target_id=item.observation_id,
                disposition="retain",
                rationale="Projection-grounded.",
            )
            for block in proposal.blocks
            for item in block.observations
        ],
        claim_audits=[
            NCaseAuditDecision(
                target_id=item.claim_id, disposition="retain", rationale="Qualified."
            )
            for item in proposal.claims
        ],
        evidence_target_audits=[
            NCaseAuditDecision(
                target_id=item.target_id, disposition="retain", rationale="Bound."
            )
            for item in proposal.evidence_targets
        ],
        construct_boundary_audit="May 1968 is boundary-only.",
        dependence_audit="Dependence is explicit.",
        rival_relationship_audit="Compatible and conjunctural rivals remain visible.",
        sensitivity_audit="Mandatory sensitivities constrain the claims.",
        overclaim_audit="No prohibited generalization is present.",
        disposition="accepted",
        rationale="Every terminal surface is covered and bounded.",
    )


@requires_revolution_corpus
def test_terminal_comparison_consumes_exact_ten_projection_set() -> None:
    _, terminal, design = _inputs()
    transport = compact_projection_transport(terminal)
    proposal = validate_terminal_proposal(
        _proposal(design, terminal), design=design, terminal=terminal
    )
    audit = validate_terminal_audit(_audit(proposal), proposal=proposal)
    result = materialize_terminal_study(
        design=design, proposal=proposal, audit=audit
    )

    assert len(result.design.projection_semantic_sha256s) == 10
    assert result.design.terminal_projection_set_sha256 == sha256_json(terminal)
    assert len(result.blocks) == 5
    assert result.lifecycle == "source_limited"
    assert len(transport["accepted_full_case_projections"]) == 10
    assert len(transport["allowed_surface_catalog"]) > 100


@requires_revolution_corpus
def test_terminal_prompts_name_full_case_projection_boundary() -> None:
    _, terminal, design = _inputs()
    transport = compact_projection_transport(terminal)
    proposal = validate_terminal_proposal(
        _proposal(design, terminal), design=design, terminal=terminal
    )

    producer = render_terminal_proposal_prompt(design=design, transport=transport)
    auditor = render_terminal_audit_prompt(
        design=design, proposal=proposal, transport=transport
    )

    assert "accepted full-case projections" in producer
    assert "not a 45-pair tournament" in producer
    assert "rival-relationship transport" in auditor
    assert "CaseTrace" not in producer + auditor


@requires_revolution_corpus
def test_terminal_proposal_rejects_unknown_projection_surface() -> None:
    _, terminal, design = _inputs()
    proposal = _proposal(design, terminal)
    proposal.blocks[0].observations[0].projection_refs[0].surface_id = "invented_surface"

    with pytest.raises(TerminalComparativeContractError, match="unknown projection"):
        validate_terminal_proposal(proposal, design=design, terminal=terminal)


@requires_revolution_corpus
def test_terminal_audit_must_cover_every_observation() -> None:
    _, terminal, design = _inputs()
    proposal = validate_terminal_proposal(
        _proposal(design, terminal), design=design, terminal=terminal
    )
    audit = _audit(proposal)
    audit.observation_audits.pop()

    with pytest.raises(TerminalComparativeContractError, match="every observation"):
        validate_terminal_audit(audit, proposal=proposal)
