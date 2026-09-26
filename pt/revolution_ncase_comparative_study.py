"""Bounded, block-structured comparison across the ten-case revolution study."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from llm_client import render_prompt  # type: ignore[import-untyped]
from pydantic import AwareDatetime, Field, model_validator

from pt.llm import call_llm
from pt.revolution_case_trace import sha256_json
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.schemas_study import (
    CaseTrace,
    CaseTraceSurfaceRef,
    SourceArtifactRef,
    SourceRole,
    StrictStudyModel,
)


PROMPT_DIR = Path(__file__).with_name("prompts")
PROPOSAL_PROMPT_PATH = PROMPT_DIR / "revolution_ncase_comparative_study.yaml"
AUDIT_PROMPT_PATH = PROMPT_DIR / "revolution_ncase_comparative_study_audit.yaml"
DEFAULT_MODEL = "openrouter/openai/gpt-5.6-luna"
SYSTEM_PROMPT = (
    "You are a careful comparative process-tracing scholar. Use only the supplied "
    "source-limited traces, preserve focused-block boundaries, and follow the typed "
    "output contract exactly."
)


class NCaseComparativeContractError(ValueError):
    """Raised when N-case comparative lineage or semantic coverage drifts."""


class NCaseComparisonCase(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    provisional_outcome: Literal["revolutionary_transformation", "non_transformation"]


class NCaseComparisonBlockDesign(StrictStudyModel):
    block_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    question: str = Field(min_length=1)
    case_ids: list[str] = Field(min_length=2, max_length=5)
    rationale: str = Field(min_length=1)
    dependence_risks: list[str] = Field(min_length=1)


class NCaseComparisonDesign(StrictStudyModel):
    schema_version: Literal["revolution-ncase-comparison-design/v1"]
    design_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    ncase_study_file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ncase_study_semantic_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    case_trace_semantic_sha256s: dict[str, str]
    cases: list[NCaseComparisonCase] = Field(min_length=10, max_length=10)
    blocks: list[NCaseComparisonBlockDesign] = Field(min_length=5, max_length=5)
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
    non_claims: list[str] = Field(min_length=4)

    @model_validator(mode="after")
    def _coherent_design(self) -> NCaseComparisonDesign:
        case_ids = [item.case_id for item in self.cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("N-case comparison design repeats case identity")
        if set(self.case_trace_semantic_sha256s) != set(case_ids):
            raise ValueError("trace digests must cover all ten cases")
        if not set(self.construct_boundary_only_case_ids) <= set(case_ids):
            raise ValueError("construct-boundary case is outside the design")
        block_ids = [item.block_id for item in self.blocks]
        if len(block_ids) != len(set(block_ids)):
            raise ValueError("N-case comparison design repeats block identity")
        if {case_id for item in self.blocks for case_id in item.case_ids} != set(case_ids):
            raise ValueError("comparison blocks must cover all ten cases")
        return self


class NCaseBlockCaseDisposition(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    comparative_role: Literal["substantive_comparison", "construct_boundary_only"]
    rationale: str = Field(min_length=1)
    trace_refs: list[CaseTraceSurfaceRef] = Field(min_length=1)


class NCaseBlockObservation(StrictStudyModel):
    observation_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    observation_kind: Literal[
        "similarity",
        "difference",
        "configuration",
        "sequence",
        "construct_boundary_assessment",
        "evidence_limitation",
    ]
    case_trace_refs: list[CaseTraceSurfaceRef] = Field(min_length=2)
    observation: str = Field(min_length=1)
    comparative_implication: str = Field(min_length=1)
    source_limit: str = Field(min_length=1)

    @model_validator(mode="after")
    def _at_least_two_cases(self) -> NCaseBlockObservation:
        if len({item.case_id for item in self.case_trace_refs}) < 2:
            raise ValueError("comparative observation requires at least two cases")
        return self


class NCaseBlockSynthesis(StrictStudyModel):
    block_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    case_dispositions: list[NCaseBlockCaseDisposition] = Field(min_length=2)
    observations: list[NCaseBlockObservation] = Field(min_length=1)
    synthesis: str = Field(min_length=1)
    alternative_interpretations: list[str] = Field(min_length=1)
    dependence_assessment: str = Field(min_length=1)
    causal_language_limit: str = Field(min_length=1)


class NCaseCrossBlockSynthesis(StrictStudyModel):
    recurring_configurations: list[str] = Field(min_length=1)
    pathway_variation: list[str] = Field(min_length=1)
    construct_boundary_conclusion: str = Field(min_length=1)
    dependence_conclusion: str = Field(min_length=1)
    unresolved_explanations: list[str] = Field(min_length=1)


class NCaseComparativeClaim(StrictStudyModel):
    claim_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    claim_kind: Literal[
        "descriptive_contrast",
        "configuration_implication",
        "sequence_implication",
        "construct_boundary",
        "evidence_limitation",
    ]
    block_ids: list[str] = Field(min_length=1)
    observation_ids: list[str] = Field(min_length=1)
    claim: str = Field(min_length=1)
    confidence: Literal["bounded_supported", "tentative", "unresolved"]
    scope: str = Field(min_length=1)
    limiting_conditions: list[str] = Field(min_length=1)


class NCaseComparativeEvidenceTarget(StrictStudyModel):
    target_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    surface_kind: Literal["appraisal", "stage", "edge"]
    surface_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    requested_source_role: SourceRole
    evidence_needed: str = Field(min_length=1)
    decision_it_could_change: str = Field(min_length=1)
    availability_nonclaim: str = Field(min_length=1)


class NCaseComparativeProposal(StrictStudyModel):
    schema_version: Literal["revolution-ncase-comparative-proposal/v1"]
    proposal_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    design_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    blocks: list[NCaseBlockSynthesis] = Field(min_length=5, max_length=5)
    cross_block_synthesis: NCaseCrossBlockSynthesis
    claims: list[NCaseComparativeClaim] = Field(min_length=1)
    evidence_targets: list[NCaseComparativeEvidenceTarget] = Field(min_length=1, max_length=5)
    comparative_summary: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=4)


class NCaseAuditDecision(StrictStudyModel):
    target_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    disposition: Literal["retain", "remove"]
    rationale: str = Field(min_length=1)


class NCaseComparativeAudit(StrictStudyModel):
    schema_version: Literal["revolution-ncase-comparative-audit/v1"]
    audit_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    block_audits: list[NCaseAuditDecision] = Field(min_length=5, max_length=5)
    observation_audits: list[NCaseAuditDecision] = Field(min_length=1)
    claim_audits: list[NCaseAuditDecision] = Field(min_length=1)
    evidence_target_audits: list[NCaseAuditDecision] = Field(min_length=1)
    construct_boundary_audit: str = Field(min_length=1)
    dependence_audit: str = Field(min_length=1)
    overclaim_audit: str = Field(min_length=1)
    disposition: Literal["accepted", "accepted_with_corrections", "blocked"]
    rationale: str = Field(min_length=1)


def audit_coverage_counts(
    proposal: NCaseComparativeProposal,
    audit: NCaseComparativeAudit,
) -> dict[str, int]:
    """Return deterministic audit coverage counts; never rely on prose totals."""

    return {
        "blocks": len(audit.block_audits),
        "observations": len(audit.observation_audits),
        "claims": len(audit.claim_audits),
        "evidence_targets": len(audit.evidence_target_audits),
    }


class NCaseComparativeStudy(StrictStudyModel):
    schema_version: Literal["revolution-ncase-comparative-study/v1"]
    design: NCaseComparisonDesign
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    terminal_audit_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    blocks: list[NCaseBlockSynthesis] = Field(min_length=1)
    cross_block_synthesis: NCaseCrossBlockSynthesis
    claims: list[NCaseComparativeClaim]
    evidence_targets: list[NCaseComparativeEvidenceTarget]
    comparative_summary: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=4)
    lifecycle: Literal["source_limited"]


class NCaseComparativeManifest(StrictStudyModel):
    schema_version: Literal["revolution-ncase-comparative-manifest/v1"]
    lifecycle: Literal[
        "prepared", "proposing", "auditing", "source_limited", "blocked"
    ]
    ncase_study: SourceArtifactRef
    design: SourceArtifactRef
    compact_trace_transport: SourceArtifactRef
    proposal: SourceArtifactRef | None = None
    terminal_audit: SourceArtifactRef | None = None
    comparative_study: SourceArtifactRef | None = None
    model: str = Field(min_length=1)
    reasoning_effort: Literal["medium"]
    semantic_call_count_expected: Literal[2]
    semantic_call_count_completed: int = Field(ge=0, le=2)
    trace_id: str = Field(min_length=1)
    observed_run_id: str | None = None
    source_revision: str | None = None
    revision: str | None = None
    prepared_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    non_claims: list[str] = Field(min_length=4)
    failure: str | None = None

    @model_validator(mode="after")
    def _coherent_manifest(self) -> NCaseComparativeManifest:
        if self.lifecycle == "source_limited" and (
            self.proposal is None
            or self.terminal_audit is None
            or self.comparative_study is None
            or self.semantic_call_count_completed != 2
            or self.observed_run_id is None
            or self.source_revision is None
            or self.revision is None
            or self.completed_at is None
        ):
            raise ValueError("completed N-case comparison requires full two-call lineage")
        if self.lifecycle == "blocked" and not self.failure:
            raise ValueError("blocked N-case comparison requires a failure")
        return self


def _sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _data_path(data_root: Path, data_uri: str) -> Path:
    if not data_uri.startswith("data://"):
        raise NCaseComparativeContractError("comparison input is not a data URI")
    path = (data_root / data_uri.removeprefix("data://")).resolve()
    if data_root.resolve() not in path.parents:
        raise NCaseComparativeContractError("comparison input escapes data root")
    return path


def load_ncase_inputs(
    *, study_path: Path, expected_study_sha256: str, data_root: Path
) -> tuple[RevolutionNCaseStudy, list[CaseTrace]]:
    if _sha256_path(study_path) != expected_study_sha256:
        raise NCaseComparativeContractError("accepted N-case study digest drift")
    study = RevolutionNCaseStudy.model_validate_json(study_path.read_text(encoding="utf-8"))
    if study.lifecycle != "case_tracing_complete":
        raise NCaseComparativeContractError("all ten traces must be complete before comparison")
    traces: list[CaseTrace] = []
    for item in study.cases:
        binding = item.inherited_trace or item.developed_trace
        if binding is None or binding.semantic_sha256 is None:
            raise NCaseComparativeContractError(f"case has no semantic trace binding: {item.case_id}")
        path = _data_path(data_root, binding.data_uri)
        if _sha256_path(path) != binding.file_sha256:
            raise NCaseComparativeContractError(f"case trace file drift: {item.case_id}")
        trace = CaseTrace.model_validate_json(path.read_text(encoding="utf-8"))
        if trace.case_id != item.case_id or sha256_json(trace) != binding.semantic_sha256:
            raise NCaseComparativeContractError(f"case trace semantic drift: {item.case_id}")
        traces.append(trace)
    return study, traces


def build_design(
    *, study: RevolutionNCaseStudy, traces: list[CaseTrace], study_file_sha256: str
) -> NCaseComparisonDesign:
    return NCaseComparisonDesign(
        schema_version="revolution-ncase-comparison-design/v1",
        design_id="plan044_ten_case_bounded_comparison",
        ncase_study_file_sha256=study_file_sha256,
        ncase_study_semantic_sha256=sha256_json(study),
        case_trace_semantic_sha256s={item.case_id: sha256_json(item) for item in traces},
        cases=[
            NCaseComparisonCase(
                case_id=item.case_id,
                episode_name=item.episode_name,
                provisional_outcome=item.provisional_outcome,
            )
            for item in study.cases
        ],
        blocks=[
            NCaseComparisonBlockDesign(
                block_id=item.block_id,
                question=item.question,
                case_ids=item.case_ids,
                rationale=item.rationale,
                dependence_risks=item.dependence_risks,
            )
            for item in study.comparison_blocks
        ],
        construct_boundary_only_case_ids=["case_00adb6a1581564863393"],
        permitted_claim_kinds=[
            "descriptive_contrast",
            "configuration_implication",
            "sequence_implication",
            "construct_boundary",
            "evidence_limitation",
        ],
        non_claims=[
            "The ten cases are purposively selected and do not represent a population.",
            "The study does not estimate effects, prevalence, necessity, or sufficiency.",
            "Case-local appraisals are not averaged, normalized, or treated as common measurements.",
            "Cases and blocks with shared history, diffusion, or source ancestry are not independent replications.",
            "May 1968 is restricted to construct-boundary assessment and is not a substantive negative case.",
            "Numerical calibration remains post-MVP and no cross-case probability is produced.",
        ],
    )


def compact_trace_transport(*, study: RevolutionNCaseStudy, traces: list[CaseTrace]) -> dict[str, Any]:
    case_meta = {item.case_id: item for item in study.cases}
    evidence: dict[tuple[str, str], dict[str, Any]] = {}
    views: list[dict[str, Any]] = []
    for trace in traces:
        def refs(items: list[Any]) -> list[dict[str, Any]]:
            rendered: list[dict[str, Any]] = []
            for ref in items:
                key = (trace.case_id, ref.anchor_id)
                payload = ref.model_dump(mode="json", exclude={"relevance"})
                if key in evidence and evidence[key] != payload:
                    raise NCaseComparativeContractError(f"inconsistent anchor: {trace.case_id}/{ref.anchor_id}")
                evidence[key] = payload
                rendered.append({"anchor_id": ref.anchor_id, "relevance": ref.relevance})
            return rendered

        meta = case_meta[trace.case_id]
        views.append(
            {
                "case_id": trace.case_id,
                "episode_name": meta.episode_name,
                "provisional_outcome": meta.provisional_outcome,
                "outcome_summary": trace.outcome_summary,
                "source_regime_assessment": trace.source_regime_assessment,
                "evidence_appraisals": [
                    {**item.model_dump(mode="json", exclude={"evidence_refs"}), "evidence_refs": refs(item.evidence_refs)}
                    for item in trace.evidence_appraisals
                ],
                "stages": [
                    {**item.model_dump(mode="json", exclude={"evidence_refs"}), "evidence_refs": refs(item.evidence_refs)}
                    for item in trace.stages
                ],
                "edges": [
                    {**item.model_dump(mode="json", exclude={"evidence_refs"}), "evidence_refs": refs(item.evidence_refs)}
                    for item in trace.edges
                ],
                "claim_limits": trace.claim_limits,
                "evidence_agenda": trace.evidence_agenda,
                "non_claims": trace.non_claims,
            }
        )
    allowed_surfaces = [
        {
            "case_id": trace.case_id,
            "surface_kind": kind,
            "surface_id": getattr(item, id_field),
            "allowed_anchor_ids": [ref.anchor_id for ref in item.evidence_refs],
        }
        for trace in traces
        for kind, items, id_field in (
            ("appraisal", trace.evidence_appraisals, "appraisal_id"),
            ("stage", trace.stages, "stage_id"),
            ("edge", trace.edges, "edge_id"),
        )
        for item in items
        if item.evidence_refs
    ]
    return {
        "case_traces": views,
        "allowed_surface_catalog": allowed_surfaces,
        "evidence_catalog": [
            {"case_id": case_id, **payload}
            for (case_id, _), payload in sorted(evidence.items())
        ],
    }


def _surface_catalog(traces: list[CaseTrace]) -> dict[tuple[str, str, str], set[str]]:
    catalog: dict[tuple[str, str, str], set[str]] = {}
    for trace in traces:
        for kind, items, id_field in (
            ("appraisal", trace.evidence_appraisals, "appraisal_id"),
            ("stage", trace.stages, "stage_id"),
            ("edge", trace.edges, "edge_id"),
        ):
            for item in items:
                catalog[(trace.case_id, kind, getattr(item, id_field))] = {
                    ref.anchor_id for ref in item.evidence_refs
                }
    return catalog


def _validate_ref(ref: CaseTraceSurfaceRef, catalog: dict[tuple[str, str, str], set[str]]) -> None:
    anchors = catalog.get((ref.case_id, ref.surface_kind, ref.surface_id))
    if anchors is None or not set(ref.evidence_anchor_ids) <= anchors:
        raise NCaseComparativeContractError(
            f"unknown comparative trace reference: {ref.case_id}/{ref.surface_kind}/{ref.surface_id}"
        )


def validate_proposal(
    proposal: NCaseComparativeProposal,
    *,
    design: NCaseComparisonDesign,
    traces: list[CaseTrace],
) -> NCaseComparativeProposal:
    bound = NCaseComparativeProposal.model_validate(
        proposal.model_copy(update={"design_sha256": sha256_json(design)}).model_dump(mode="json")
    )
    blocks = {item.block_id: item for item in design.blocks}
    if {item.block_id for item in bound.blocks} != set(blocks):
        raise NCaseComparativeContractError("proposal must cover every focused block exactly once")
    catalog = _surface_catalog(traces)
    observation_to_block: dict[str, str] = {}
    for synthesis in bound.blocks:
        block = blocks[synthesis.block_id]
        if {item.case_id for item in synthesis.case_dispositions} != set(block.case_ids):
            raise NCaseComparativeContractError(f"case dispositions drift in block {block.block_id}")
        for disposition in synthesis.case_dispositions:
            expected_role = (
                "construct_boundary_only"
                if disposition.case_id in design.construct_boundary_only_case_ids
                else "substantive_comparison"
            )
            if disposition.comparative_role != expected_role:
                raise NCaseComparativeContractError(f"case role violates design: {disposition.case_id}")
            for ref in disposition.trace_refs:
                if ref.case_id != disposition.case_id:
                    raise NCaseComparativeContractError("case disposition contains a cross-case reference")
                _validate_ref(ref, catalog)
        for observation in synthesis.observations:
            if observation.observation_id in observation_to_block:
                raise NCaseComparativeContractError("observation IDs must be globally unique")
            observation_to_block[observation.observation_id] = synthesis.block_id
            ref_cases = {item.case_id for item in observation.case_trace_refs}
            if not ref_cases <= set(block.case_ids):
                raise NCaseComparativeContractError("observation escapes its focused block")
            if ref_cases & set(design.construct_boundary_only_case_ids) and observation.observation_kind not in {
                "construct_boundary_assessment", "evidence_limitation"
            }:
                raise NCaseComparativeContractError("construct-boundary case entered substantive observation")
            for ref in observation.case_trace_refs:
                _validate_ref(ref, catalog)
    for claim in bound.claims:
        if claim.claim_kind not in design.permitted_claim_kinds:
            raise NCaseComparativeContractError("claim kind is outside the design")
        if not set(claim.block_ids) <= set(blocks):
            raise NCaseComparativeContractError("claim references an unknown block")
        if not set(claim.observation_ids) <= set(observation_to_block):
            raise NCaseComparativeContractError("claim references an unknown observation")
        if {observation_to_block[item] for item in claim.observation_ids} - set(claim.block_ids):
            raise NCaseComparativeContractError("claim observation escapes declared blocks")
    case_ids = {item.case_id for item in design.cases}
    for target in bound.evidence_targets:
        if target.case_id not in case_ids:
            raise NCaseComparativeContractError("evidence target references an unknown case")
        if (target.case_id, target.surface_kind, target.surface_id) not in catalog:
            raise NCaseComparativeContractError("evidence target references an unknown surface")
    return bound


def _single_prompt(path: Path, **context: str) -> str:
    messages = render_prompt(path, **context)
    if len(messages) != 1 or messages[0]["role"] != "user":
        raise NCaseComparativeContractError(f"{path.name} must render one user message")
    return messages[0]["content"]


def render_proposal_prompt(*, design: NCaseComparisonDesign, transport: dict[str, Any]) -> str:
    return _single_prompt(
        PROPOSAL_PROMPT_PATH,
        comparison_design_json=json.dumps(design.model_dump(mode="json"), sort_keys=True),
        trace_transport_json=json.dumps(transport, sort_keys=True),
    )


def run_proposal(
    *, design: NCaseComparisonDesign, traces: list[CaseTrace], transport: dict[str, Any], trace_id: str
) -> tuple[NCaseComparativeProposal, str]:
    prompt = render_proposal_prompt(design=design, transport=transport)
    proposal = call_llm(
        prompt,
        NCaseComparativeProposal,
        task="revolution_ncase_comparative_study",
        trace_id=trace_id,
        model=DEFAULT_MODEL,
        temperature=0.1,
        max_tokens=24_000,
        system=SYSTEM_PROMPT,
    )
    return validate_proposal(proposal, design=design, traces=traces), prompt


def render_audit_prompt(
    *, design: NCaseComparisonDesign, proposal: NCaseComparativeProposal, transport: dict[str, Any]
) -> str:
    return _single_prompt(
        AUDIT_PROMPT_PATH,
        comparison_design_json=json.dumps(design.model_dump(mode="json"), sort_keys=True),
        proposal_sha256=sha256_json(proposal),
        proposal_json=json.dumps(proposal.model_dump(mode="json"), sort_keys=True),
        trace_transport_json=json.dumps(transport, sort_keys=True),
    )


def validate_audit(
    audit: NCaseComparativeAudit, *, proposal: NCaseComparativeProposal
) -> NCaseComparativeAudit:
    bound = NCaseComparativeAudit.model_validate(
        audit.model_copy(update={"proposal_sha256": sha256_json(proposal)}).model_dump(mode="json")
    )
    expected = {
        "block": {item.block_id for item in proposal.blocks},
        "observation": {item.observation_id for block in proposal.blocks for item in block.observations},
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
            raise NCaseComparativeContractError(f"audit must cover every {kind} exactly once")
    decisions = [
        *bound.block_audits,
        *bound.observation_audits,
        *bound.claim_audits,
        *bound.evidence_target_audits,
    ]
    changed = any(item.disposition == "remove" for item in decisions)
    if bound.disposition == "accepted" and changed:
        raise NCaseComparativeContractError("accepted audit cannot remove content")
    if bound.disposition == "accepted_with_corrections" and not changed:
        raise NCaseComparativeContractError("corrected audit requires a removal")
    expected_counts = {
        "blocks": len(expected["block"]),
        "observations": len(expected["observation"]),
        "claims": len(expected["claim"]),
        "evidence_targets": len(expected["target"]),
    }
    if audit_coverage_counts(proposal, bound) != expected_counts:
        raise NCaseComparativeContractError("audit coverage counts drift from proposal")
    return bound


def run_audit(
    *, design: NCaseComparisonDesign, proposal: NCaseComparativeProposal, transport: dict[str, Any], trace_id: str
) -> tuple[NCaseComparativeAudit, str]:
    prompt = render_audit_prompt(design=design, proposal=proposal, transport=transport)
    audit = call_llm(
        prompt,
        NCaseComparativeAudit,
        task="revolution_ncase_comparative_study_audit",
        trace_id=trace_id,
        model=DEFAULT_MODEL,
        temperature=0.1,
        max_tokens=14_000,
        system=SYSTEM_PROMPT,
    )
    return validate_audit(audit, proposal=proposal), prompt


def materialize_study(
    *, design: NCaseComparisonDesign, proposal: NCaseComparativeProposal, audit: NCaseComparativeAudit
) -> NCaseComparativeStudy:
    if audit.disposition == "blocked":
        raise NCaseComparativeContractError("blocked audit cannot materialize a comparison")
    block_keep = {item.target_id for item in audit.block_audits if item.disposition == "retain"}
    observation_keep = {
        item.target_id for item in audit.observation_audits if item.disposition == "retain"
    }
    blocks: list[NCaseBlockSynthesis] = []
    for block in proposal.blocks:
        if block.block_id not in block_keep:
            continue
        retained = [item for item in block.observations if item.observation_id in observation_keep]
        if retained:
            blocks.append(block.model_copy(update={"observations": retained}))
    retained_observations = {item.observation_id for block in blocks for item in block.observations}
    claims = [
        item
        for item in proposal.claims
        if next(a for a in audit.claim_audits if a.target_id == item.claim_id).disposition == "retain"
        and set(item.observation_ids) <= retained_observations
    ]
    targets = [
        item
        for item in proposal.evidence_targets
        if next(a for a in audit.evidence_target_audits if a.target_id == item.target_id).disposition == "retain"
    ]
    if not blocks or not claims or not targets:
        raise NCaseComparativeContractError("audit corrections removed the minimum coherent comparison")
    return NCaseComparativeStudy(
        schema_version="revolution-ncase-comparative-study/v1",
        design=design,
        proposal_sha256=sha256_json(proposal),
        terminal_audit_sha256=sha256_json(audit),
        blocks=blocks,
        cross_block_synthesis=proposal.cross_block_synthesis,
        claims=claims,
        evidence_targets=targets,
        comparative_summary=proposal.comparative_summary,
        non_claims=list(dict.fromkeys([*design.non_claims, *proposal.non_claims])),
        lifecycle="source_limited",
    )
