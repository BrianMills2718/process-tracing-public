"""Bounded Plan 042 comparison of two immutable within-case traces."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from llm_client import render_prompt  # type: ignore[import-untyped]

from pt.llm import call_llm
from pt.revolution_source_development import canonical_json, sha256_json, sha256_path
from pt.schemas_study import (
    CaseTrace,
    CaseTraceDesignProposal,
    CaseTraceSurfaceRef,
    ComparativeClaim,
    ComparativeStudy,
    ComparativeStudyAudit,
    ComparativeStudyDesign,
    ComparativeStudyProposal,
    ConstructHarmonization,
    RevolutionCaseTraceManifest,
)

PROMPT_DIR = Path(__file__).with_name("prompts")
PROPOSAL_PROMPT_PATH = PROMPT_DIR / "revolution_comparative_study.yaml"
AUDIT_PROMPT_PATH = PROMPT_DIR / "revolution_comparative_study_audit.yaml"
DEFAULT_MODEL = "openrouter/openai/gpt-5.6-luna"
SYSTEM_PROMPT = (
    "You are a careful comparative process-tracing scholar. Use only the supplied "
    "immutable within-case traces and evidence catalog. Preserve case-local meanings, "
    "source asymmetry, and uncertainty. Follow the typed output contract exactly."
)


class ComparativeStudyContractError(ValueError):
    """Raised when a proposed comparison violates code-owned invariants."""


def _single_user_prompt(path: Path, **context: str) -> str:
    messages = render_prompt(path, **context)
    if len(messages) != 1 or messages[0]["role"] != "user":
        raise ComparativeStudyContractError(f"{path.name} must render one user message")
    return messages[0]["content"]


def _artifact_path(root: Path, path: str) -> Path:
    candidate = Path(path)
    resolved = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
    if not resolved.is_file():
        raise ComparativeStudyContractError(f"missing accepted artifact: {resolved}")
    return resolved


def load_accepted_case_traces(
    root: Path,
    *,
    expected_manifest_sha256: str,
    expected_trace_sha256s: dict[str, str],
) -> tuple[RevolutionCaseTraceManifest, CaseTraceDesignProposal, list[CaseTrace]]:
    """Load and semantically replay the immutable Plan 041 inputs."""

    manifest_path = root / "manifest.json"
    if sha256_path(manifest_path) != expected_manifest_sha256:
        raise ComparativeStudyContractError("accepted CaseTrace manifest digest drift")
    manifest = RevolutionCaseTraceManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {"accepted", "source_limited"} or manifest.accepted_design is None:
        raise ComparativeStudyContractError("CaseTrace manifest is not terminal and accepted")
    design_path = _artifact_path(root, manifest.accepted_design.path)
    if sha256_path(design_path) != manifest.accepted_design.sha256:
        raise ComparativeStudyContractError("accepted CaseTrace design drift")
    design = CaseTraceDesignProposal.model_validate_json(design_path.read_text(encoding="utf-8"))
    traces: list[CaseTrace] = []
    for item in manifest.cases:
        if item.case_trace is None:
            raise ComparativeStudyContractError(f"accepted trace missing for {item.case_id}")
        path = _artifact_path(root, item.case_trace.path)
        if sha256_path(path) != item.case_trace.sha256:
            raise ComparativeStudyContractError(f"accepted trace file drift: {item.case_id}")
        trace = CaseTrace.model_validate_json(path.read_text(encoding="utf-8"))
        if sha256_json(trace) != expected_trace_sha256s.get(item.case_id):
            raise ComparativeStudyContractError(f"accepted trace semantic drift: {item.case_id}")
        traces.append(trace)
    if {item.case_id for item in traces} != set(expected_trace_sha256s):
        raise ComparativeStudyContractError("accepted traces do not cover the planned pair")
    return manifest, design, traces


def build_comparison_design(
    *,
    manifest: RevolutionCaseTraceManifest,
    accepted_design: CaseTraceDesignProposal,
    traces: list[CaseTrace],
    manifest_sha256: str,
    source_packet_manifest_sha256: str,
) -> ComparativeStudyDesign:
    """Bind the adopted coercive-command comparison to exact Plan 041 inputs."""

    from pt.schemas_study import ComparativeConstruct

    case_ids = [item.case_id for item in traces]
    constructs = [
        ComparativeConstruct(
            construct_id="mobilization_response",
            comparison_question="What mobilization and visible coercive response are observed within each bounded episode?",
            required_case_ids=case_ids,
        ),
        ComparativeConstruct(
            construct_id="command_configuration",
            comparison_question="What does each record permit us to call cohesion, withdrawal, refusal, defection, rupture, or reengagement?",
            required_case_ids=case_ids,
        ),
        ComparativeConstruct(
            construct_id="authority_transition",
            comparison_question="What bounded authority configuration is observed, and what transmission or replacement remains unobserved?",
            required_case_ids=case_ids,
        ),
        ComparativeConstruct(
            construct_id="command_to_authority_link",
            comparison_question="What evidence links the command configuration to the bounded authority endpoint rather than merely sequencing them?",
            required_case_ids=case_ids,
        ),
    ]
    return ComparativeStudyDesign(
        schema_version="revolution-comparative-study-design/v1",
        design_id="plan042_coercive_command_comparison",
        selected_set_sha256=manifest.selected_set.sha256,
        source_packet_manifest_sha256=source_packet_manifest_sha256,
        case_trace_manifest_sha256=manifest_sha256,
        accepted_case_trace_sha256s={item.case_id: sha256_json(item) for item in traces},
        case_ids=case_ids,
        comparison_question=(
            "How do the observed coercive-command configurations and their temporal "
            "relationship to bounded authority outcomes compare across the Romanian "
            "Revolution and 8888 Uprising, given unequal source regimes?"
        ),
        constructs=constructs,
        permitted_claim_kinds=[
            "descriptive_contrast",
            "configuration_implication",
            "sequence_implication",
            "evidence_limitation",
        ],
        non_claims=[
            "This two-case comparison does not estimate a population effect.",
            "The comparison does not establish necessity, sufficiency, historical truth, or representative generality.",
            "Within-case appraisals are not averaged, summed, normalized, or converted into cross-case probabilities.",
            "Missing producer perspectives and packet silence are source limits, not evidence of world absence.",
        ],
    )


def compact_trace_transport(
    *, design: CaseTraceDesignProposal, traces: list[CaseTrace]
) -> dict[str, Any]:
    """Deduplicate exact evidence while retaining every semantic trace surface."""

    evidence: dict[tuple[str, str], dict[str, Any]] = {}
    trace_views: list[dict[str, Any]] = []
    for trace in traces:
        def refs(items: list[Any]) -> list[dict[str, Any]]:
            rendered: list[dict[str, Any]] = []
            for ref in items:
                key = (trace.case_id, ref.anchor_id)
                payload = ref.model_dump(mode="json", exclude={"relevance"})
                prior = evidence.get(key)
                if prior is not None and prior != payload:
                    raise ComparativeStudyContractError(
                        f"inconsistent repeated evidence anchor: {trace.case_id}/{ref.anchor_id}"
                    )
                evidence[key] = payload
                rendered.append({"anchor_id": ref.anchor_id, "relevance": ref.relevance})
            return rendered

        trace_views.append(
            {
                "case_id": trace.case_id,
                "lifecycle": trace.lifecycle,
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
    return {
        "accepted_design": accepted_design_transport(design),
        "case_traces": trace_views,
        "evidence_catalog": [
            {"case_id": case_id, **payload}
            for (case_id, _anchor_id), payload in sorted(evidence.items())
        ],
    }


def accepted_design_transport(design: CaseTraceDesignProposal) -> dict[str, Any]:
    return {
        "design_id": design.design_id,
        "research_question": design.research_question,
        "rivals": [item.model_dump(mode="json") for item in design.rivals],
        "relationships": [item.model_dump(mode="json") for item in design.relationships],
        "observable_implications": [
            item.model_dump(mode="json") for item in design.observable_implications
        ],
        "numerical_appraisal_rationale": design.numerical_appraisal_rationale,
        "non_claims": design.non_claims,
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


def _validate_surface_ref(
    ref: CaseTraceSurfaceRef,
    *, catalog: dict[tuple[str, str, str], set[str]],
) -> None:
    anchors = catalog.get((ref.case_id, ref.surface_kind, ref.surface_id))
    if anchors is None:
        raise ComparativeStudyContractError(
            f"unknown CaseTrace surface: {ref.case_id}/{ref.surface_kind}/{ref.surface_id}"
        )
    if not set(ref.evidence_anchor_ids) <= anchors:
        raise ComparativeStudyContractError(f"surface reference selects unknown anchor: {ref.surface_id}")


def validate_proposal(
    proposal: ComparativeStudyProposal,
    *, design: ComparativeStudyDesign,
    accepted_design: CaseTraceDesignProposal,
    traces: list[CaseTrace],
) -> ComparativeStudyProposal:
    """Bind model output and reject incomplete or invented comparative surfaces."""

    bound = proposal.model_copy(update={"design_sha256": sha256_json(design)})
    bound = ComparativeStudyProposal.model_validate(bound.model_dump(mode="json"))
    construct_ids = {item.construct_id for item in design.constructs}
    if {item.construct_id for item in bound.harmonizations} != construct_ids:
        raise ComparativeStudyContractError("proposal must harmonize every selected construct exactly once")
    case_ids = set(design.case_ids)
    catalog = _surface_catalog(traces)
    for harmonization in bound.harmonizations:
        if {item.case_id for item in harmonization.case_views} != case_ids:
            raise ComparativeStudyContractError("harmonization must retain both case-local views")
        for view in harmonization.case_views:
            for ref in view.surface_refs:
                if ref.case_id != view.case_id:
                    raise ComparativeStudyContractError("case-local view contains cross-case surface")
                _validate_surface_ref(ref, catalog=catalog)
    for observation in bound.observations:
        if not set(observation.construct_ids) <= construct_ids:
            raise ComparativeStudyContractError("observation references unknown construct")
        if {item.case_id for item in observation.case_trace_refs} != case_ids:
            raise ComparativeStudyContractError("every comparative observation must step down to both cases")
        for ref in observation.case_trace_refs:
            _validate_surface_ref(ref, catalog=catalog)
    if any(item.claim_kind not in design.permitted_claim_kinds for item in bound.claims):
        raise ComparativeStudyContractError("proposal uses a prohibited comparative claim kind")
    trace_by_case = {item.case_id: item for item in traces}
    target = bound.evidence_target
    if target.case_id not in trace_by_case:
        raise ComparativeStudyContractError("evidence target references unknown case")
    if target.target_kind == "implication":
        valid_target_ids = {item.implication_id for item in accepted_design.observable_implications}
    else:
        valid_target_ids = {item.edge_id for item in trace_by_case[target.case_id].edges}
    if target.target_trace_id not in valid_target_ids:
        raise ComparativeStudyContractError("evidence target references unknown implication or edge")
    return bound


def render_proposal_prompt(
    *, design: ComparativeStudyDesign, transport: dict[str, Any]
) -> str:
    return _single_user_prompt(
        PROPOSAL_PROMPT_PATH,
        comparison_design_json=canonical_json(design).decode(),
        trace_transport_json=canonical_json(transport).decode(),
    )


def run_proposal(
    *,
    design: ComparativeStudyDesign,
    accepted_design: CaseTraceDesignProposal,
    traces: list[CaseTrace],
    transport: dict[str, Any],
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[ComparativeStudyProposal, str]:
    prompt = render_proposal_prompt(design=design, transport=transport)
    proposal = call_llm(
        prompt,
        ComparativeStudyProposal,
        task="revolution_comparative_study",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=20_000,
        system=SYSTEM_PROMPT,
    )
    return validate_proposal(
        proposal, design=design, accepted_design=accepted_design, traces=traces
    ), prompt


def render_audit_prompt(
    *,
    design: ComparativeStudyDesign,
    proposal: ComparativeStudyProposal,
    transport: dict[str, Any],
) -> str:
    return _single_user_prompt(
        AUDIT_PROMPT_PATH,
        comparison_design_json=canonical_json(design).decode(),
        proposal_sha256=sha256_json(proposal),
        proposal_json=canonical_json(proposal).decode(),
        trace_transport_json=canonical_json(transport).decode(),
    )


_COMPARABILITY_RANK = {"not_comparable": 0, "partially_comparable": 1, "equivalent": 2}
_CONFIDENCE_RANK = {"unresolved": 0, "tentative": 1, "bounded_supported": 2}


def validate_audit(
    audit: ComparativeStudyAudit,
    *, proposal: ComparativeStudyProposal,
) -> ComparativeStudyAudit:
    """Require exhaustive coverage and reject strengthening corrections."""

    bound = audit.model_copy(update={"proposal_sha256": sha256_json(proposal)})
    bound = ComparativeStudyAudit.model_validate(bound.model_dump(mode="json"))
    expected = {
        "harmonization": {item.harmonization_id for item in proposal.harmonizations},
        "observation": {item.observation_id for item in proposal.observations},
        "claim": {item.claim_id for item in proposal.claims},
    }
    actual = {
        "harmonization": [item.target_id for item in bound.harmonization_audits],
        "observation": [item.target_id for item in bound.observation_audits],
        "claim": [item.target_id for item in bound.claim_audits],
    }
    for label, ids in actual.items():
        if len(ids) != len(set(ids)) or set(ids) != expected[label]:
            raise ComparativeStudyContractError(f"audit must cover every {label} exactly once")
    harmonization_by_id = {item.harmonization_id: item for item in proposal.harmonizations}
    for harmonization_item in bound.harmonization_audits:
        if harmonization_item.disposition == "weaken" and _COMPARABILITY_RANK[harmonization_item.weakened_disposition] >= _COMPARABILITY_RANK[harmonization_by_id[harmonization_item.target_id].disposition]:  # type: ignore[index]
            raise ComparativeStudyContractError("audit attempted to upgrade or preserve comparability as a weakening")
    claim_by_id = {item.claim_id: item for item in proposal.claims}
    for claim_item in bound.claim_audits:
        if claim_item.disposition == "weaken" and _CONFIDENCE_RANK[claim_item.weakened_confidence] >= _CONFIDENCE_RANK[claim_by_id[claim_item.target_id].confidence]:  # type: ignore[index]
            raise ComparativeStudyContractError("audit attempted to strengthen claim confidence")
    changed = (
        any(item.disposition != "retain" for item in bound.harmonization_audits)
        or any(item.disposition != "retain" for item in bound.observation_audits)
        or any(item.disposition != "retain" for item in bound.claim_audits)
    )
    if bound.disposition == "accepted" and changed:
        raise ComparativeStudyContractError("accepted audit cannot contain corrections")
    if bound.disposition == "accepted_with_corrections" and not changed:
        raise ComparativeStudyContractError("corrected audit requires at least one correction")
    return bound


def run_audit(
    *,
    design: ComparativeStudyDesign,
    proposal: ComparativeStudyProposal,
    transport: dict[str, Any],
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[ComparativeStudyAudit, str]:
    prompt = render_audit_prompt(design=design, proposal=proposal, transport=transport)
    audit = call_llm(
        prompt,
        ComparativeStudyAudit,
        task="revolution_comparative_study_audit",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=12_000,
        system=SYSTEM_PROMPT,
    )
    return validate_audit(audit, proposal=proposal), prompt


def materialize_comparative_study(
    *,
    design: ComparativeStudyDesign,
    proposal: ComparativeStudyProposal,
    audit: ComparativeStudyAudit,
    traces: list[CaseTrace],
) -> ComparativeStudy:
    """Apply only conservative terminal decisions to the accepted proposal."""

    if audit.disposition == "blocked":
        raise ComparativeStudyContractError("blocked audit cannot produce an accepted study")
    harmonization_audit = {item.target_id: item for item in audit.harmonization_audits}
    observation_audit = {item.target_id: item for item in audit.observation_audits}
    claim_audit = {item.target_id: item for item in audit.claim_audits}
    harmonizations: list[ConstructHarmonization] = []
    for harmonization in proposal.harmonizations:
        harmonization_decision = harmonization_audit[harmonization.harmonization_id]
        updates: dict[str, Any] = {}
        if harmonization_decision.disposition == "weaken":
            updates = {
                "disposition": harmonization_decision.weakened_disposition,
                "rationale": f"{harmonization.rationale} Independent audit limitation: {harmonization_decision.rationale}",
            }
        harmonizations.append(harmonization.model_copy(update=updates))
    observations = [
        item
        for item in proposal.observations
        if observation_audit[item.observation_id].disposition == "retain"
    ]
    retained_observation_ids = {item.observation_id for item in observations}
    if not retained_observation_ids:
        raise ComparativeStudyContractError("audit removed every comparative observation")
    if not set(proposal.configuration_comparison.observation_ids) <= retained_observation_ids:
        raise ComparativeStudyContractError("audit retained configuration comparison after removing its observation")
    claims: list[ComparativeClaim] = []
    for claim in proposal.claims:
        claim_decision = claim_audit[claim.claim_id]
        if claim_decision.disposition == "remove":
            continue
        if not set(claim.observation_ids) <= retained_observation_ids:
            raise ComparativeStudyContractError("audit retained claim after removing its observation")
        updates = {}
        if claim_decision.disposition == "weaken":
            updates = {
                "confidence": claim_decision.weakened_confidence,
                "limiting_conditions": [*claim.limiting_conditions, claim_decision.rationale],
            }
        claims.append(claim.model_copy(update=updates))
    lifecycle: Literal["accepted", "source_limited"] = (
        "source_limited"
        if any(item.lifecycle == "source_limited" for item in traces)
        else "accepted"
    )
    return ComparativeStudy(
        schema_version="revolution-comparative-study/v1",
        design=design,
        proposal_sha256=sha256_json(proposal),
        terminal_audit_sha256=sha256_json(audit),
        harmonizations=harmonizations,
        observations=observations,
        configuration_comparison=proposal.configuration_comparison,
        claims=claims,
        source_asymmetry_summary=proposal.source_asymmetry_summary,
        comparative_summary=proposal.comparative_summary,
        evidence_target=proposal.evidence_target,
        non_claims=list(dict.fromkeys([*design.non_claims, *proposal.non_claims])),
        lifecycle=lifecycle,
    )
