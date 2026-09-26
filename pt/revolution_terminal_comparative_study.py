"""Terminal five-block comparison over ten accepted full-case projections."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from llm_client import render_prompt  # type: ignore[import-untyped]
from pydantic import AwareDatetime, Field, model_validator

from pt.llm import call_llm
from pt.revolution_full_case_projection import (
    MAY_1968_CASE_ID,
    FullCaseComparativeProjection,
    TerminalProjectionSet,
)
from pt.revolution_ncase_comparative_study import (
    NCaseAuditDecision,
    NCaseComparativeClaim,
    NCaseCrossBlockSynthesis,
)
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import sha256_json
from pt.schemas_study import SourceArtifactRef, SourceRole, StableId, StrictStudyModel


PROMPT_DIR = Path(__file__).with_name("prompts")
PROPOSAL_PROMPT_PATH = PROMPT_DIR / "revolution_terminal_comparative_study.yaml"
AUDIT_PROMPT_PATH = PROMPT_DIR / "revolution_terminal_comparative_study_audit.yaml"
DEFAULT_MODEL = "openrouter/openai/gpt-5.6-luna"
SYSTEM_PROMPT = (
    "You are a careful comparative process-tracing scholar. Use only the supplied "
    "accepted full-case projections, preserve focused-block boundaries, and follow "
    "the typed output contract exactly."
)


class TerminalComparativeContractError(ValueError):
    """Raised when terminal projection comparison lineage or coverage drifts."""


def _require_unique(values: Sequence[object], label: str) -> None:
    rendered = [json.dumps(value, sort_keys=True) for value in values]
    if len(rendered) != len(set(rendered)):
        raise ValueError(f"{label} must be unique")


class TerminalComparisonCase(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    outcome_classification: Literal[
        "revolutionary_transformation", "non_transformation", "indeterminate"
    ]


class TerminalComparisonBlockDesign(StrictStudyModel):
    block_id: StableId
    question: str = Field(min_length=1)
    case_ids: list[str] = Field(min_length=2, max_length=5)
    rationale: str = Field(min_length=1)
    dependence_risks: list[str] = Field(min_length=1)


class TerminalComparisonDesign(StrictStudyModel):
    schema_version: Literal["revolution-terminal-comparison-design/v2"]
    design_id: StableId
    ncase_study_semantic_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    terminal_projection_set_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    projection_semantic_sha256s: dict[str, str]
    protocol_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    cases: list[TerminalComparisonCase] = Field(min_length=10, max_length=10)
    blocks: list[TerminalComparisonBlockDesign] = Field(min_length=5, max_length=5)
    construct_boundary_only_case_ids: list[str] = Field(min_length=1)
    permitted_claim_kinds: list[
        Literal[
            "descriptive_contrast",
            "configuration_implication",
            "sequence_implication",
            "construct_boundary",
            "evidence_limitation",
        ]
    ] = Field(min_length=1)
    nonclaims: list[str] = Field(min_length=4)

    @model_validator(mode="after")
    def _coherent_design(self) -> TerminalComparisonDesign:
        case_ids = [item.case_id for item in self.cases]
        _require_unique(case_ids, "terminal comparison cases")
        if set(self.projection_semantic_sha256s) != set(case_ids):
            raise ValueError("projection digests must cover all ten cases")
        _require_unique([item.block_id for item in self.blocks], "comparison blocks")
        if {case_id for block in self.blocks for case_id in block.case_ids} != set(
            case_ids
        ):
            raise ValueError("terminal comparison blocks must cover all ten cases")
        if not set(self.construct_boundary_only_case_ids) <= set(case_ids):
            raise ValueError("construct-boundary case is outside the design")
        _require_unique(self.nonclaims, "terminal comparison nonclaims")
        return self


class ProjectionSurfaceRef(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    surface_kind: Literal["finding", "stage", "edge"]
    surface_id: StableId
    evidence_anchor_ids: list[StableId] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_anchors(self) -> ProjectionSurfaceRef:
        _require_unique(self.evidence_anchor_ids, f"anchors for {self.surface_id}")
        return self


class TerminalBlockCaseDisposition(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    comparative_role: Literal["substantive_comparison", "construct_boundary_only"]
    rationale: str = Field(min_length=1)
    projection_refs: list[ProjectionSurfaceRef] = Field(min_length=1)


class TerminalBlockObservation(StrictStudyModel):
    observation_id: StableId
    observation_kind: Literal[
        "similarity",
        "difference",
        "configuration",
        "sequence",
        "construct_boundary_assessment",
        "evidence_limitation",
    ]
    projection_refs: list[ProjectionSurfaceRef] = Field(min_length=2)
    observation: str = Field(min_length=1)
    comparative_implication: str = Field(min_length=1)
    strongest_alternative: str = Field(min_length=1)
    source_limit: str = Field(min_length=1)

    @model_validator(mode="after")
    def _comparative_observation(self) -> TerminalBlockObservation:
        if len({item.case_id for item in self.projection_refs}) < 2:
            raise ValueError("terminal observation requires at least two cases")
        return self


class TerminalBlockSynthesis(StrictStudyModel):
    block_id: StableId
    case_dispositions: list[TerminalBlockCaseDisposition] = Field(min_length=2)
    observations: list[TerminalBlockObservation] = Field(min_length=1)
    synthesis: str = Field(min_length=1)
    alternative_interpretations: list[str] = Field(min_length=1)
    dependence_assessment: str = Field(min_length=1)
    causal_language_limit: str = Field(min_length=1)


class TerminalComparativeEvidenceTarget(StrictStudyModel):
    target_id: StableId
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    surface_kind: Literal["finding", "stage", "edge"]
    surface_id: StableId
    requested_source_role: SourceRole
    evidence_needed: str = Field(min_length=1)
    decision_it_could_change: str = Field(min_length=1)
    availability_nonclaim: str = Field(min_length=1)


class TerminalComparativeProposal(StrictStudyModel):
    schema_version: Literal["revolution-terminal-comparative-proposal/v2"]
    proposal_id: StableId
    design_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    blocks: list[TerminalBlockSynthesis] = Field(min_length=5, max_length=5)
    cross_block_synthesis: NCaseCrossBlockSynthesis
    claims: list[NCaseComparativeClaim] = Field(min_length=1)
    evidence_targets: list[TerminalComparativeEvidenceTarget] = Field(
        min_length=1, max_length=5
    )
    comparative_summary: str = Field(min_length=1)
    nonclaims: list[str] = Field(min_length=4)


class TerminalComparativeAudit(StrictStudyModel):
    schema_version: Literal["revolution-terminal-comparative-audit/v2"]
    audit_id: StableId
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    block_audits: list[NCaseAuditDecision] = Field(min_length=5, max_length=5)
    observation_audits: list[NCaseAuditDecision] = Field(min_length=1)
    claim_audits: list[NCaseAuditDecision] = Field(min_length=1)
    evidence_target_audits: list[NCaseAuditDecision] = Field(min_length=1)
    construct_boundary_audit: str = Field(min_length=1)
    dependence_audit: str = Field(min_length=1)
    rival_relationship_audit: str = Field(min_length=1)
    sensitivity_audit: str = Field(min_length=1)
    overclaim_audit: str = Field(min_length=1)
    disposition: Literal["accepted", "accepted_with_corrections", "blocked"]
    rationale: str = Field(min_length=1)


class TerminalComparativeStudy(StrictStudyModel):
    schema_version: Literal["revolution-terminal-comparative-study/v2"]
    design: TerminalComparisonDesign
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    terminal_audit_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    blocks: list[TerminalBlockSynthesis] = Field(min_length=1)
    cross_block_synthesis: NCaseCrossBlockSynthesis
    claims: list[NCaseComparativeClaim] = Field(min_length=1)
    evidence_targets: list[TerminalComparativeEvidenceTarget] = Field(min_length=1)
    comparative_summary: str = Field(min_length=1)
    nonclaims: list[str] = Field(min_length=4)
    lifecycle: Literal["source_limited"]


class TerminalComparativeManifest(StrictStudyModel):
    schema_version: Literal["revolution-terminal-comparative-manifest/v2"]
    lifecycle: Literal["prepared", "proposing", "auditing", "source_limited", "blocked"]
    input_registry: SourceArtifactRef
    terminal_projection_set: SourceArtifactRef
    design: SourceArtifactRef
    projection_transport: SourceArtifactRef
    proposal_candidate: SourceArtifactRef | None = None
    proposal: SourceArtifactRef | None = None
    audit_candidate: SourceArtifactRef | None = None
    terminal_audit: SourceArtifactRef | None = None
    comparative_study: SourceArtifactRef | None = None
    model: str = Field(min_length=1)
    reasoning_effort: Literal["medium"]
    max_budget_usd: float = Field(gt=0)
    semantic_call_count_expected: Literal[2]
    semantic_call_count_completed: int = Field(ge=0, le=2)
    budget_scope_trace_id: str = Field(min_length=1)
    observed_run_id: str | None = None
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    prepared_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    failure: str | None = None
    nonclaims: list[str] = Field(min_length=4)

    @model_validator(mode="after")
    def _coherent_manifest(self) -> TerminalComparativeManifest:
        if self.lifecycle == "source_limited" and (
            self.proposal is None
            or self.terminal_audit is None
            or self.comparative_study is None
            or self.semantic_call_count_completed != 2
            or self.observed_run_id is None
            or self.completed_at is None
        ):
            raise ValueError("completed terminal comparison requires full lineage")
        if self.lifecycle == "blocked" and not self.failure:
            raise ValueError("blocked terminal comparison requires a failure")
        return self


def build_terminal_design(
    *, study: RevolutionNCaseStudy, terminal: TerminalProjectionSet
) -> TerminalComparisonDesign:
    if terminal.ncase_study_semantic_sha256 != sha256_json(study):
        raise TerminalComparativeContractError("terminal set does not bind the study")
    projections = {item.case_id: item for item in terminal.projections}
    if set(projections) != {item.case_id for item in study.cases}:
        raise TerminalComparativeContractError("terminal set case coverage drift")
    return TerminalComparisonDesign(
        schema_version="revolution-terminal-comparison-design/v2",
        design_id="plan044_terminal_ten_case_comparison",
        ncase_study_semantic_sha256=sha256_json(study),
        terminal_projection_set_sha256=sha256_json(terminal),
        projection_semantic_sha256s=terminal.projection_semantic_sha256s,
        protocol_sha256=terminal.protocol_sha256,
        cases=[
            TerminalComparisonCase(
                case_id=item.case_id,
                episode_name=item.episode_name,
                outcome_classification=projections[
                    item.case_id
                ].boundary_and_outcome.outcome_classification,
            )
            for item in study.cases
        ],
        blocks=[
            TerminalComparisonBlockDesign(
                block_id=item.block_id,
                question=item.question,
                case_ids=item.case_ids,
                rationale=item.rationale,
                dependence_risks=item.dependence_risks,
            )
            for item in study.comparison_blocks
        ],
        construct_boundary_only_case_ids=[MAY_1968_CASE_ID],
        permitted_claim_kinds=[
            "descriptive_contrast",
            "configuration_implication",
            "sequence_implication",
            "construct_boundary",
            "evidence_limitation",
        ],
        nonclaims=[
            "The ten cases are purposively selected and do not represent a population.",
            "The comparison does not estimate effects, prevalence, necessity, or sufficiency.",
            "Within-case appraisals are not averaged, normalized, or converted into probabilities.",
            "Shared history, diffusion, polity, and source ancestry prevent replication counting.",
            "May 1968 is construct-boundary-only, not a substantive negative case.",
            "Automated numerical calibration remains post-MVP.",
        ],
    )


def _all_projection_refs(
    projection: FullCaseComparativeProjection,
) -> list[ProjectionSurfaceRef]:
    refs: list[ProjectionSurfaceRef] = []
    finding_refs = [
        *(
            ref
            for item in projection.boundary_and_outcome.outcome_components
            for ref in item.finding_refs
        ),
        *(
            ref
            for item in projection.common_question_answers
            for ref in item.finding_refs
        ),
        *(
            ref
            for item in projection.local_rival_summary.rivals
            for ref in item.finding_refs
        ),
        *(ref for item in projection.construct_entries for ref in item.finding_refs),
    ]
    for ref in finding_refs:
        if ref.evidence_anchor_ids:
            refs.append(
                ProjectionSurfaceRef(
                    case_id=projection.case_id,
                    surface_kind="finding",
                    surface_id=ref.finding_id,
                    evidence_anchor_ids=ref.evidence_anchor_ids,
                )
            )
    mechanism_refs = [
        *projection.mechanism_projection,
        *(ref for item in projection.construct_entries for ref in item.mechanism_refs),
    ]
    for mechanism_ref in mechanism_refs:
        if mechanism_ref.evidence_anchor_ids:
            refs.append(
                ProjectionSurfaceRef(
                    case_id=projection.case_id,
                    surface_kind=mechanism_ref.surface_kind,
                    surface_id=mechanism_ref.surface_id,
                    evidence_anchor_ids=mechanism_ref.evidence_anchor_ids,
                )
            )
    return refs


def projection_surface_catalog(
    terminal: TerminalProjectionSet,
) -> dict[tuple[str, str, str], set[str]]:
    catalog: dict[tuple[str, str, str], set[str]] = {}
    for projection in terminal.projections:
        for ref in _all_projection_refs(projection):
            key = (ref.case_id, ref.surface_kind, ref.surface_id)
            catalog.setdefault(key, set()).update(ref.evidence_anchor_ids)
    return catalog


def compact_projection_transport(terminal: TerminalProjectionSet) -> dict[str, Any]:
    catalog = projection_surface_catalog(terminal)
    return {
        "terminal_projection_set_sha256": sha256_json(terminal),
        "accepted_full_case_projections": [
            item.model_dump(mode="json") for item in terminal.projections
        ],
        "allowed_surface_catalog": [
            {
                "case_id": case_id,
                "surface_kind": kind,
                "surface_id": surface_id,
                "allowed_anchor_ids": sorted(anchors),
            }
            for (case_id, kind, surface_id), anchors in sorted(catalog.items())
        ],
    }


def _validate_ref(
    ref: ProjectionSurfaceRef,
    catalog: dict[tuple[str, str, str], set[str]],
) -> None:
    anchors = catalog.get((ref.case_id, ref.surface_kind, ref.surface_id))
    if anchors is None or not set(ref.evidence_anchor_ids) <= anchors:
        raise TerminalComparativeContractError(
            f"unknown projection reference: {ref.case_id}/{ref.surface_kind}/{ref.surface_id}"
        )


def validate_terminal_proposal(
    proposal: TerminalComparativeProposal,
    *,
    design: TerminalComparisonDesign,
    terminal: TerminalProjectionSet,
) -> TerminalComparativeProposal:
    bound = TerminalComparativeProposal.model_validate(
        proposal.model_copy(update={"design_sha256": sha256_json(design)}).model_dump(
            mode="json"
        )
    )
    blocks = {item.block_id: item for item in design.blocks}
    if {item.block_id for item in bound.blocks} != set(blocks):
        raise TerminalComparativeContractError(
            "terminal proposal must cover every focused block"
        )
    catalog = projection_surface_catalog(terminal)
    observation_to_block: dict[str, str] = {}
    for synthesis in bound.blocks:
        block = blocks[synthesis.block_id]
        if {item.case_id for item in synthesis.case_dispositions} != set(
            block.case_ids
        ):
            raise TerminalComparativeContractError(
                f"case dispositions drift in block {block.block_id}"
            )
        for disposition in synthesis.case_dispositions:
            expected_role = (
                "construct_boundary_only"
                if disposition.case_id in design.construct_boundary_only_case_ids
                else "substantive_comparison"
            )
            if disposition.comparative_role != expected_role:
                raise TerminalComparativeContractError(
                    f"case role violates design: {disposition.case_id}"
                )
            for ref in disposition.projection_refs:
                if ref.case_id != disposition.case_id:
                    raise TerminalComparativeContractError(
                        "case disposition contains a cross-case reference"
                    )
                _validate_ref(ref, catalog)
        for observation in synthesis.observations:
            if observation.observation_id in observation_to_block:
                raise TerminalComparativeContractError(
                    "observation IDs must be globally unique"
                )
            observation_to_block[observation.observation_id] = synthesis.block_id
            ref_cases = {item.case_id for item in observation.projection_refs}
            if not ref_cases <= set(block.case_ids):
                raise TerminalComparativeContractError(
                    "observation escapes its focused block"
                )
            if ref_cases & set(design.construct_boundary_only_case_ids) and (
                observation.observation_kind
                not in {"construct_boundary_assessment", "evidence_limitation"}
            ):
                raise TerminalComparativeContractError(
                    "construct-boundary case entered substantive observation"
                )
            for ref in observation.projection_refs:
                _validate_ref(ref, catalog)
    for claim in bound.claims:
        if claim.claim_kind not in design.permitted_claim_kinds:
            raise TerminalComparativeContractError("claim kind is outside the design")
        if not set(claim.block_ids) <= set(blocks):
            raise TerminalComparativeContractError("claim references an unknown block")
        if not set(claim.observation_ids) <= set(observation_to_block):
            raise TerminalComparativeContractError(
                "claim references an unknown observation"
            )
        if {
            observation_to_block[item] for item in claim.observation_ids
        } - set(claim.block_ids):
            raise TerminalComparativeContractError(
                "claim observation escapes declared blocks"
            )
    for target in bound.evidence_targets:
        if (target.case_id, target.surface_kind, target.surface_id) not in catalog:
            raise TerminalComparativeContractError(
                "evidence target references an unknown projection surface"
            )
    return bound


def _single_prompt(path: Path, **context: str) -> str:
    messages = render_prompt(path, **context)
    if len(messages) != 1 or messages[0]["role"] != "user":
        raise TerminalComparativeContractError(
            f"{path.name} must render one user message"
        )
    return messages[0]["content"]


def render_terminal_proposal_prompt(
    *, design: TerminalComparisonDesign, transport: dict[str, Any]
) -> str:
    return _single_prompt(
        PROPOSAL_PROMPT_PATH,
        comparison_design_json=json.dumps(design.model_dump(mode="json"), sort_keys=True),
        projection_transport_json=json.dumps(transport, sort_keys=True),
    )


def run_terminal_proposal(
    *,
    design: TerminalComparisonDesign,
    terminal: TerminalProjectionSet,
    transport: dict[str, Any],
    trace_id: str,
) -> tuple[TerminalComparativeProposal, str]:
    proposal, prompt = run_terminal_proposal_candidate(
        design=design,
        transport=transport,
        trace_id=trace_id,
    )
    return (
        validate_terminal_proposal(
            proposal, design=design, terminal=terminal
        ),
        prompt,
    )


def run_terminal_proposal_candidate(
    *,
    design: TerminalComparisonDesign,
    transport: dict[str, Any],
    trace_id: str,
) -> tuple[TerminalComparativeProposal, str]:
    prompt = render_terminal_proposal_prompt(design=design, transport=transport)
    proposal = call_llm(
        prompt,
        TerminalComparativeProposal,
        task="revolution_terminal_comparative_study",
        trace_id=trace_id,
        model=DEFAULT_MODEL,
        temperature=0.1,
        max_tokens=24_000,
        system=SYSTEM_PROMPT,
    )
    return proposal, prompt


def render_terminal_audit_prompt(
    *,
    design: TerminalComparisonDesign,
    proposal: TerminalComparativeProposal,
    transport: dict[str, Any],
) -> str:
    return _single_prompt(
        AUDIT_PROMPT_PATH,
        comparison_design_json=json.dumps(design.model_dump(mode="json"), sort_keys=True),
        proposal_sha256=sha256_json(proposal),
        proposal_json=json.dumps(proposal.model_dump(mode="json"), sort_keys=True),
        projection_transport_json=json.dumps(transport, sort_keys=True),
    )


def validate_terminal_audit(
    audit: TerminalComparativeAudit, *, proposal: TerminalComparativeProposal
) -> TerminalComparativeAudit:
    bound = TerminalComparativeAudit.model_validate(
        audit.model_copy(update={"proposal_sha256": sha256_json(proposal)}).model_dump(
            mode="json"
        )
    )
    expected = {
        "block": {item.block_id for item in proposal.blocks},
        "observation": {
            item.observation_id for block in proposal.blocks for item in block.observations
        },
        "claim": {item.claim_id for item in proposal.claims},
        "target": {item.target_id for item in proposal.evidence_targets},
    }
    actual = {
        "block": [item.target_id for item in bound.block_audits],
        "observation": [item.target_id for item in bound.observation_audits],
        "claim": [item.target_id for item in bound.claim_audits],
        "target": [item.target_id for item in bound.evidence_target_audits],
    }
    for kind, ids in actual.items():
        if len(ids) != len(set(ids)) or set(ids) != expected[kind]:
            raise TerminalComparativeContractError(
                f"audit must cover every {kind} exactly once"
            )
    changed = any(
        item.disposition == "remove"
        for item in [
            *bound.block_audits,
            *bound.observation_audits,
            *bound.claim_audits,
            *bound.evidence_target_audits,
        ]
    )
    if bound.disposition == "accepted" and changed:
        raise TerminalComparativeContractError(
            "accepted terminal audit cannot remove content"
        )
    if bound.disposition == "accepted_with_corrections" and not changed:
        raise TerminalComparativeContractError(
            "corrected terminal audit requires a removal"
        )
    return bound


def run_terminal_audit(
    *,
    design: TerminalComparisonDesign,
    proposal: TerminalComparativeProposal,
    transport: dict[str, Any],
    trace_id: str,
) -> tuple[TerminalComparativeAudit, str]:
    audit, prompt = run_terminal_audit_candidate(
        design=design,
        proposal=proposal,
        transport=transport,
        trace_id=trace_id,
    )
    return validate_terminal_audit(audit, proposal=proposal), prompt


def run_terminal_audit_candidate(
    *,
    design: TerminalComparisonDesign,
    proposal: TerminalComparativeProposal,
    transport: dict[str, Any],
    trace_id: str,
) -> tuple[TerminalComparativeAudit, str]:
    prompt = render_terminal_audit_prompt(
        design=design, proposal=proposal, transport=transport
    )
    audit = call_llm(
        prompt,
        TerminalComparativeAudit,
        task="revolution_terminal_comparative_study_audit",
        trace_id=trace_id,
        model=DEFAULT_MODEL,
        temperature=0.1,
        max_tokens=16_000,
        system=SYSTEM_PROMPT,
    )
    return audit, prompt


def materialize_terminal_study(
    *,
    design: TerminalComparisonDesign,
    proposal: TerminalComparativeProposal,
    audit: TerminalComparativeAudit,
) -> TerminalComparativeStudy:
    if audit.disposition == "blocked":
        raise TerminalComparativeContractError(
            "blocked audit cannot materialize a terminal comparison"
        )
    block_keep = {
        item.target_id for item in audit.block_audits if item.disposition == "retain"
    }
    observation_keep = {
        item.target_id
        for item in audit.observation_audits
        if item.disposition == "retain"
    }
    blocks: list[TerminalBlockSynthesis] = []
    for block in proposal.blocks:
        if block.block_id not in block_keep:
            continue
        retained = [
            item
            for item in block.observations
            if item.observation_id in observation_keep
        ]
        if retained:
            blocks.append(block.model_copy(update={"observations": retained}))
    retained_observations = {
        item.observation_id for block in blocks for item in block.observations
    }
    claims = [
        item
        for item in proposal.claims
        if next(
            audit_item
            for audit_item in audit.claim_audits
            if audit_item.target_id == item.claim_id
        ).disposition
        == "retain"
        and set(item.observation_ids) <= retained_observations
    ]
    targets = [
        item
        for item in proposal.evidence_targets
        if next(
            audit_item
            for audit_item in audit.evidence_target_audits
            if audit_item.target_id == item.target_id
        ).disposition
        == "retain"
    ]
    if not blocks or not claims or not targets:
        raise TerminalComparativeContractError(
            "audit corrections removed the minimum coherent comparison"
        )
    return TerminalComparativeStudy(
        schema_version="revolution-terminal-comparative-study/v2",
        design=design,
        proposal_sha256=sha256_json(proposal),
        terminal_audit_sha256=sha256_json(audit),
        blocks=blocks,
        cross_block_synthesis=proposal.cross_block_synthesis,
        claims=claims,
        evidence_targets=targets,
        comparative_summary=proposal.comparative_summary,
        nonclaims=list(dict.fromkeys([*design.nonclaims, *proposal.nonclaims])),
        lifecycle="source_limited",
    )
