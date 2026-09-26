"""Strict Plan 041 Slice C within-case trace construction and audit."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Literal, cast

from llm_client import render_prompt  # type: ignore[import-untyped]

from pt.llm import call_llm
from pt.revolution_candidate_screening import (
    CandidateScreeningArtifact,
    eligible_anchors,
    screening_sha256,
)
from pt.revolution_source_development import canonical_json, sha256_json
from pt.schemas_study import (
    CaseEvidenceAppraisal,
    CaseEvidenceAppraisalProposal,
    CaseTrace,
    CaseTraceAnchorSelection,
    CaseTraceCandidateRecord,
    CaseTraceCaseAudit,
    CaseTraceDesignAudit,
    CaseTraceDesignProposal,
    CaseTraceEdge,
    CaseTraceEdgeProposal,
    CaseTraceEvidenceRef,
    CaseTraceItemAudit,
    CaseTraceProposal,
    CaseTraceStage,
    CaseTraceStageProposal,
    ComparativeSourceDesign,
    CompleteCaseSourcePacket,
    SourceRole,
    SourcePassageAnchor,
)

PROMPT_DIR = Path(__file__).with_name("prompts")
DESIGN_PROMPT_PATH = PROMPT_DIR / "revolution_case_trace_design.yaml"
DESIGN_AUDIT_PROMPT_PATH = PROMPT_DIR / "revolution_case_trace_design_audit.yaml"
CASE_TRACE_PROMPT_PATH = PROMPT_DIR / "revolution_case_trace.yaml"
TERMINAL_AUDIT_PROMPT_PATH = PROMPT_DIR / "revolution_case_trace_audit.yaml"

DEFAULT_MODEL = "openrouter/openai/gpt-5.6-luna"
MAX_FRESH_TRACE_PROMPT_CHARS = 220_000
SYSTEM_PROMPT = (
    "You are a careful academic process-tracing analyst. Follow the supplied "
    "evidence boundary and typed output contract exactly. Never supplement the "
    "packet with outside historical knowledge."
)


class CaseTraceContractError(ValueError):
    """Raised when an LLM proposal violates code-owned Slice C invariants."""


def _single_user_prompt(path: Path, **context: str) -> str:
    messages = render_prompt(path, **context)
    if len(messages) != 1 or messages[0]["role"] != "user":
        raise CaseTraceContractError(f"{path.name} must render one user message")
    return messages[0]["content"]


def pre_evidence_design_brief(
    *,
    source_design: ComparativeSourceDesign,
    source_packet_sha256s: list[str],
    slice_b_manifest_sha256: str,
) -> dict[str, Any]:
    """Build the only information exposed to both pre-evidence design calls."""

    return {
        "selected_set_sha256": source_design.selected_set_sha256,
        "slice_b_manifest_sha256": slice_b_manifest_sha256,
        "source_packet_sha256s": sorted(source_packet_sha256s),
        "case_ids": [item.case_id for item in source_design.selected_cases],
        "selected_cases": [item.model_dump(mode="json") for item in source_design.selected_cases],
        "research_question": (
            "Through what within-episode process did each serious challenge end in its "
            "bounded authority outcome, and what evidence bears on the causal components?"
        ),
        "theory_expectation": source_design.expectation.model_dump(mode="json"),
        "shared_constructs": source_design.shared_constructs,
        "shared_questions": source_design.shared_questions,
        "admissible_source_roles": source_design.admissible_source_roles,
        "asymmetry_policy": source_design.asymmetry_policy,
        "non_claims": source_design.non_claims,
        "research_mode": "mechanism_focused_explaining_outcome",
        "appraisal_mode": "qualitative_non_simplex",
    }


def render_design_prompt(brief: dict[str, Any]) -> str:
    return _single_user_prompt(
        DESIGN_PROMPT_PATH,
        design_brief_json=canonical_json(brief).decode(),
    )


def validate_design_proposal(
    proposal: CaseTraceDesignProposal,
    *,
    brief: dict[str, Any],
) -> CaseTraceDesignProposal:
    bound = proposal.model_copy(
        update={
            "selected_set_sha256": brief["selected_set_sha256"],
            "slice_b_manifest_sha256": brief["slice_b_manifest_sha256"],
            "source_packet_sha256s": brief["source_packet_sha256s"],
            "case_ids": brief["case_ids"],
            "research_mode": "mechanism_focused_explaining_outcome",
            "appraisal_mode": "qualitative_non_simplex",
            "numerical_appraisal_eligibility": "not_eligible_nonexclusive",
        }
    )
    expected_cases = set(brief["case_ids"])
    if any(
        {item.case_id for item in rival.case_applicability} != expected_cases
        for rival in bound.rivals
    ):
        raise CaseTraceContractError("design rival applicability changed selected cases")
    if any(
        {item.case_id for item in implication.case_applicability} != expected_cases
        for implication in bound.observable_implications
    ):
        raise CaseTraceContractError("design implication applicability changed selected cases")
    return CaseTraceDesignProposal.model_validate(bound.model_dump(mode="json"))


def run_design_proposal(
    *,
    brief: dict[str, Any],
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[CaseTraceDesignProposal, str]:
    prompt = render_design_prompt(brief)
    proposal = call_llm(
        prompt,
        CaseTraceDesignProposal,
        task="revolution_case_trace_design",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=16_000,
        system=SYSTEM_PROMPT,
    )
    return validate_design_proposal(proposal, brief=brief), prompt


def render_design_audit_prompt(
    *, brief: dict[str, Any], proposal: CaseTraceDesignProposal
) -> str:
    return _single_user_prompt(
        DESIGN_AUDIT_PROMPT_PATH,
        design_brief_json=canonical_json(brief).decode(),
        proposal_json=canonical_json(proposal).decode(),
        proposal_sha256=sha256_json(proposal),
    )


def validate_design_audit(
    audit: CaseTraceDesignAudit,
    *,
    brief: dict[str, Any],
    proposal: CaseTraceDesignProposal,
) -> CaseTraceDesignAudit:
    effective = validate_design_proposal(audit.effective_design, brief=brief)
    bound = audit.model_copy(
        update={
            "proposal_sha256": sha256_json(proposal),
            "effective_design": effective,
        }
    )
    if bound.disposition == "accepted" and sha256_json(effective) != sha256_json(proposal):
        raise CaseTraceContractError("accepted design audit cannot silently change proposal")
    return CaseTraceDesignAudit.model_validate(bound.model_dump(mode="json"))


def run_design_audit(
    *,
    brief: dict[str, Any],
    proposal: CaseTraceDesignProposal,
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[CaseTraceDesignAudit, str]:
    prompt = render_design_audit_prompt(brief=brief, proposal=proposal)
    audit = call_llm(
        prompt,
        CaseTraceDesignAudit,
        task="revolution_case_trace_design_audit",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=18_000,
        system=SYSTEM_PROMPT,
    )
    return validate_design_audit(audit, brief=brief, proposal=proposal), prompt


def packet_prompt_view(
    packet: CompleteCaseSourcePacket,
    *,
    include_exact_spans: bool = True,
    include_anchor_ids: set[str] | None = None,
    selected_quotes: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Retain source criticism and optionally the legacy exact-span view."""

    needs: list[dict[str, Any]] = []
    for need_packet in packet.need_packets:
        judgments = {
            item.source_id: item
            for item in need_packet.assessment.proposal.source_judgments
        }
        admitted = set(need_packet.assessment.admitted_source_ids)
        needs.append(
            {
                "need_id": need_packet.need_id,
                "lifecycle": need_packet.lifecycle,
                "bounded_finding": need_packet.effective_bounded_finding,
                "claim_limits": need_packet.effective_claim_limits,
                "admitted_sources": [
                    judgments[source_id].model_dump(mode="json")
                    for source_id in sorted(admitted)
                ],
                "exact_relevant_spans": (
                    [
                        _span_prompt_view(
                            span,
                            selected_quote=(selected_quotes or {}).get(span.anchor_id),
                        )
                        for span in need_packet.assessment.relevant_spans
                        if span.source_id in admitted
                        and (
                            include_anchor_ids is None
                            or span.anchor_id in include_anchor_ids
                        )
                    ]
                    if include_exact_spans
                    else []
                ),
                "source_assessment_sha256": sha256_json(need_packet.assessment),
            }
        )
    return {
        "case_id": packet.case_id,
        "trace_readiness": packet.trace_readiness,
        "source_regime_assessment": packet.source_regime_assessment,
        "source_role_dispositions": [
            item.model_dump(mode="json") for item in packet.source_role_dispositions
        ],
        "needs": needs,
        "effective_claim_limits": packet.effective_claim_limits,
        "next_evidence": packet.next_evidence,
    }


def _span_prompt_view(span: Any, *, selected_quote: str | None) -> dict[str, Any]:
    """Keep full custody by hash while bounding repeated terminal-audit context."""

    if selected_quote is None:
        return span.model_dump(mode="json")
    position = span.exact_text.find(selected_quote)
    if position < 0:
        raise CaseTraceContractError(
            f"terminal-audit quote is not inside anchor: {span.anchor_id}"
        )
    start = max(0, position - 450)
    end = min(len(span.exact_text), position + len(selected_quote) + 450)
    contextual_text = span.exact_text[start:end]
    return {
        "source_id": span.source_id,
        "anchor_id": span.anchor_id,
        "locator": span.locator,
        "exact_text_sha256": span.exact_text_sha256,
        "contextual_text": contextual_text,
        "contextual_text_sha256": hashlib.sha256(contextual_text.encode()).hexdigest(),
        "contextual_start": start,
        "contextual_end": end,
        "selected_quote": selected_quote,
    }


def candidate_universe_prompt_view(
    packet: CompleteCaseSourcePacket,
    anchors: list[SourcePassageAnchor],
) -> dict[str, Any]:
    """Expose the complete deterministic anchor universe with source judgments."""

    sources: dict[str, dict[str, Any]] = {}
    judgments: dict[str, dict[str, Any]] = {}
    for need_packet in packet.need_packets:
        for source in need_packet.acquired_sources:
            prior = sources.setdefault(source.source_id, source.model_dump(mode="json"))
            if prior != source.model_dump(mode="json"):
                raise CaseTraceContractError(
                    f"candidate source identity drift: {source.source_id}"
                )
        for judgment in need_packet.assessment.proposal.source_judgments:
            prior = judgments.setdefault(
                judgment.source_id, judgment.model_dump(mode="json")
            )
            if prior != judgment.model_dump(mode="json"):
                raise CaseTraceContractError(
                    f"candidate source judgment drift: {judgment.source_id}"
                )
    anchor_ids = [item.anchor_id for item in anchors]
    if len(anchor_ids) != len(set(anchor_ids)):
        raise CaseTraceContractError("candidate anchor IDs must be globally unique")
    if not anchors or not {item.source_id for item in anchors} <= set(sources):
        raise CaseTraceContractError(
            "candidate anchors must be nonempty and belong to acquired sources"
        )
    selected_source_ids = sorted({item.source_id for item in anchors})
    return {
        "sources": [sources[source_id] for source_id in selected_source_ids],
        "source_judgments": [
            judgments[source_id] for source_id in selected_source_ids
        ],
        "anchors": [item.model_dump(mode="json") for item in anchors],
    }


def _evidence_catalog(
    packet: CompleteCaseSourcePacket,
    candidate_anchors: list[SourcePassageAnchor] | None = None,
) -> dict[str, CaseTraceEvidenceRef]:
    catalog: dict[str, CaseTraceEvidenceRef] = {}
    for need_packet in packet.need_packets:
        acquired = {item.source_id: item for item in need_packet.acquired_sources}
        admitted = set(need_packet.assessment.admitted_source_ids)
        assessment_sha = sha256_json(need_packet.assessment)
        for span in need_packet.assessment.relevant_spans:
            if span.source_id not in admitted:
                continue
            source = acquired[span.source_id]
            if span.anchor_id in catalog:
                raise CaseTraceContractError(
                    f"duplicate admitted anchor identity: {span.anchor_id}"
                )
            catalog[span.anchor_id] = CaseTraceEvidenceRef(
                need_id=need_packet.need_id,
                source_id=span.source_id,
                work_id=source.work_id,
                anchor_id=span.anchor_id,
                locator=span.locator,
                exact_text=span.exact_text,
                exact_text_sha256=span.exact_text_sha256,
                source_assessment_sha256=assessment_sha,
                relevance="bound during proposal materialization",
            )
    if candidate_anchors is not None:
        source_lineage: dict[str, tuple[str, str, str]] = {}
        for need_packet in packet.need_packets:
            acquired = {item.source_id: item for item in need_packet.acquired_sources}
            assessment_sha = sha256_json(need_packet.assessment)
            for source_id in need_packet.assessment.admitted_source_ids:
                source = acquired[source_id]
                lineage = (need_packet.need_id, source.work_id, assessment_sha)
                prior = source_lineage.setdefault(source_id, lineage)
                if prior != lineage:
                    raise CaseTraceContractError(
                        f"ambiguous admitted source lineage: {source_id}"
                    )
        for anchor in candidate_anchors:
            anchor_lineage = source_lineage.get(anchor.source_id)
            if anchor_lineage is None:
                continue
            need_id, work_id, assessment_sha = anchor_lineage
            candidate_ref = CaseTraceEvidenceRef(
                need_id=need_id,
                source_id=anchor.source_id,
                work_id=work_id,
                anchor_id=anchor.anchor_id,
                locator=anchor.locator,
                exact_text=anchor.exact_text,
                exact_text_sha256=anchor.exact_text_sha256,
                source_assessment_sha256=assessment_sha,
                relevance="bound during proposal materialization",
            )
            prior_ref = catalog.setdefault(anchor.anchor_id, candidate_ref)
            if prior_ref.model_copy(update={"relevance": candidate_ref.relevance}) != candidate_ref:
                raise CaseTraceContractError(
                    f"candidate anchor differs from retained exact span: {anchor.anchor_id}"
                )
    return catalog


def _materialize_selections(
    selections: list[CaseTraceAnchorSelection],
    *,
    catalog: dict[str, CaseTraceEvidenceRef],
    require_compact_quote: bool = False,
) -> list[CaseTraceEvidenceRef]:
    refs: list[CaseTraceEvidenceRef] = []
    for selection in selections:
        ref = catalog.get(selection.anchor_id)
        if ref is None:
            raise CaseTraceContractError(
                f"unknown, rejected, or cross-case evidence anchor: {selection.anchor_id}"
            )
        if require_compact_quote and not selection.selected_quote:
            raise CaseTraceContractError(
                f"fresh candidate selection lacks compact exact quote: {selection.anchor_id}"
            )
        if selection.selected_quote and selection.selected_quote not in ref.exact_text:
            raise CaseTraceContractError(
                f"compact quote is not inside anchor: {selection.anchor_id}"
            )
        refs.append(
            ref.model_copy(
                update={
                    "relevance": selection.relevance,
                    "selected_quote": selection.selected_quote,
                    "selected_quote_sha256": (
                        hashlib.sha256(selection.selected_quote.encode()).hexdigest()
                        if selection.selected_quote
                        else None
                    ),
                }
            )
        )
    return refs


def _normalize_legacy_proposal(
    proposal: CaseTraceProposal,
) -> CaseTraceProposal:
    """Keep legacy output anchor-only, as required by its prompt contract."""

    def strip(surface: Any) -> Any:
        return surface.model_copy(
            update={
                "anchor_selections": [
                    selection.model_copy(update={"selected_quote": None})
                    for selection in surface.anchor_selections
                ]
            }
        )

    return proposal.model_copy(
        update={
            "evidence_appraisals": [strip(item) for item in proposal.evidence_appraisals],
            "stages": [strip(item) for item in proposal.stages],
            "edges": [strip(item) for item in proposal.edges],
            "candidate_dispositions": [],
        }
    )


def render_case_trace_prompt(
    *,
    design: CaseTraceDesignProposal,
    packet: CompleteCaseSourcePacket,
    candidate_anchors: list[SourcePassageAnchor] | None = None,
    candidate_screening_sha256: str | None = None,
) -> str:
    prompt = _single_user_prompt(
        CASE_TRACE_PROMPT_PATH,
        accepted_design_json=canonical_json(design).decode(),
        accepted_design_sha256=sha256_json(design),
        source_packet_sha256=sha256_json(packet),
        case_packet_json=canonical_json(
            packet_prompt_view(
                packet, include_exact_spans=candidate_anchors is None
            )
        ).decode(),
        candidate_universe_json=canonical_json(
            candidate_universe_prompt_view(packet, candidate_anchors)
            if candidate_anchors is not None
            else {"legacy_mode": True}
        ).decode(),
        candidate_screening_sha256=candidate_screening_sha256 or "legacy-none",
    )
    if candidate_anchors is not None and len(prompt) > MAX_FRESH_TRACE_PROMPT_CHARS:
        raise CaseTraceContractError(
            "screened eligible trace prompt exceeds frozen transport bound; "
            "revise screening or add another preregistered stage without dropping candidates"
        )
    return prompt


def validate_case_trace_proposal(
    proposal: CaseTraceProposal,
    *,
    design: CaseTraceDesignProposal,
    packet: CompleteCaseSourcePacket,
    candidate_anchors: list[SourcePassageAnchor] | None = None,
    candidate_screening: CandidateScreeningArtifact | None = None,
) -> CaseTraceProposal:
    if candidate_screening is not None:
        if candidate_screening.case_id != packet.case_id:
            raise CaseTraceContractError("candidate screening changed case identity")
        if candidate_screening.accepted_design_sha256 != sha256_json(design):
            raise CaseTraceContractError("candidate screening design lineage drift")
        if candidate_screening.source_packet_sha256 != sha256_json(packet):
            raise CaseTraceContractError("candidate screening packet lineage drift")
        screened_eligible = eligible_anchors(candidate_screening)
        if candidate_anchors is not None and candidate_anchors != screened_eligible:
            raise CaseTraceContractError("trace candidate anchors differ from screening")
        candidate_anchors = screened_eligible
    if candidate_anchors is None:
        proposal = _normalize_legacy_proposal(proposal)
    bound = proposal.model_copy(
        update={
            "case_id": packet.case_id,
            "accepted_design_sha256": sha256_json(design),
            "source_packet_sha256": sha256_json(packet),
            "research_mode": "mechanism_focused_explaining_outcome",
            "appraisal_mode": "qualitative_non_simplex",
        }
    )
    validated = CaseTraceProposal.model_validate(bound.model_dump(mode="json"))
    rival_ids = {item.rival_id for item in design.rivals}
    implication_ids = {item.implication_id for item in design.observable_implications}
    if {item.implication_id for item in validated.evidence_appraisals} != implication_ids:
        raise CaseTraceContractError("case trace must appraise every frozen implication exactly once")
    for stage_item in validated.stages:
        if not set(stage_item.rival_ids) <= rival_ids:
            raise CaseTraceContractError(f"{stage_item.stage_id}: unknown rival")
        if not set(stage_item.implication_ids) <= implication_ids:
            raise CaseTraceContractError("mechanism surface references unknown implication")
    for edge_item in validated.edges:
        if not set(edge_item.rival_ids) <= rival_ids:
            raise CaseTraceContractError(f"{edge_item.edge_id}: unknown rival")
        if not set(edge_item.implication_ids) <= implication_ids:
            raise CaseTraceContractError("mechanism surface references unknown implication")
    if sorted(item.sequence for item in validated.stages) != list(range(1, len(validated.stages) + 1)):
        raise CaseTraceContractError("case-trace stage sequence must be contiguous from one")
    catalog = _evidence_catalog(packet, candidate_anchors=candidate_anchors)
    for appraisal in validated.evidence_appraisals:
        _materialize_selections(
            appraisal.anchor_selections,
            catalog=catalog,
            require_compact_quote=candidate_anchors is not None,
        )
    for stage in validated.stages:
        _materialize_selections(
            stage.anchor_selections,
            catalog=catalog,
            require_compact_quote=candidate_anchors is not None,
        )
    for edge in validated.edges:
        _materialize_selections(
            edge.anchor_selections,
            catalog=catalog,
            require_compact_quote=candidate_anchors is not None,
        )
    if candidate_anchors is None:
        if validated.candidate_dispositions:
            raise CaseTraceContractError(
                "candidate dispositions require the exact supplied anchor universe"
            )
        return validated
    candidate_universe_prompt_view(packet, candidate_anchors)
    anchors_by_id = {item.anchor_id: item for item in candidate_anchors}
    dispositions = {item.anchor_id: item for item in validated.candidate_dispositions}
    if len(dispositions) != len(validated.candidate_dispositions):
        raise CaseTraceContractError("candidate anchor disposition IDs must be unique")
    if set(dispositions) != set(anchors_by_id):
        raise CaseTraceContractError(
            "fresh case trace must disposition every supplied anchor exactly once"
        )
    admitted_sources = {
        source_id
        for need_packet in packet.need_packets
        for source_id in need_packet.assessment.admitted_source_ids
    }
    for anchor_id, disposition in dispositions.items():
        anchor = anchors_by_id[anchor_id]
        if disposition.source_id != anchor.source_id:
            raise CaseTraceContractError(
                f"{anchor_id}: candidate disposition changed source identity"
            )
        if (
            anchor.source_id not in admitted_sources
            and disposition.disposition != "rejected"
        ):
            raise CaseTraceContractError(
                f"{anchor_id}: rejected or deferred source anchor cannot be admitted or nondiagnostic"
            )
        if not set(disposition.rival_ids) <= rival_ids:
            raise CaseTraceContractError(f"{anchor_id}: unknown candidate rival")
        if not set(disposition.implication_ids) <= implication_ids:
            raise CaseTraceContractError(f"{anchor_id}: unknown candidate implication")
    selected_ids = {
        selection.anchor_id
        for surface in cast(
            "list[CaseEvidenceAppraisalProposal | CaseTraceStageProposal | CaseTraceEdgeProposal]",
            [*validated.evidence_appraisals, *validated.stages, *validated.edges],
        )
        for selection in surface.anchor_selections
    }
    admitted_ids = {
        item.anchor_id
        for item in validated.candidate_dispositions
        if item.disposition == "admitted"
    }
    if admitted_ids != selected_ids:
        raise CaseTraceContractError(
            "admitted candidate anchors must exactly match anchors used in the proposed trace"
        )
    quotes_by_anchor: dict[str, set[str]] = {}
    for surface in cast(
        "list[CaseEvidenceAppraisalProposal | CaseTraceStageProposal | CaseTraceEdgeProposal]",
        [*validated.evidence_appraisals, *validated.stages, *validated.edges],
    ):
        for selection in surface.anchor_selections:
            assert selection.selected_quote is not None
            quotes_by_anchor.setdefault(selection.anchor_id, set()).add(
                selection.selected_quote
            )
    if any(len(quotes) != 1 for quotes in quotes_by_anchor.values()):
        raise CaseTraceContractError(
            "one admitted anchor must use one stable compact quote across surfaces"
        )
    return validated


def run_case_trace_proposal(
    *,
    design: CaseTraceDesignProposal,
    packet: CompleteCaseSourcePacket,
    trace_id: str,
    model: str = DEFAULT_MODEL,
    candidate_anchors: list[SourcePassageAnchor] | None = None,
    candidate_screening: CandidateScreeningArtifact | None = None,
) -> tuple[CaseTraceProposal, str]:
    if candidate_screening is not None:
        candidate_anchors = eligible_anchors(candidate_screening)
    prompt = render_case_trace_prompt(
        design=design,
        packet=packet,
        candidate_anchors=candidate_anchors,
        candidate_screening_sha256=(
            screening_sha256(candidate_screening)
            if candidate_screening is not None
            else None
        ),
    )
    proposal = call_llm(
        prompt,
        CaseTraceProposal,
        task="revolution_case_trace",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=24_000,
        system=SYSTEM_PROMPT,
    )
    return (
        validate_case_trace_proposal(
            proposal,
            design=design,
            packet=packet,
            candidate_anchors=candidate_anchors,
            candidate_screening=candidate_screening,
        ),
        prompt,
    )


def render_terminal_audit_prompt(
    *,
    design: CaseTraceDesignProposal,
    packets: list[CompleteCaseSourcePacket],
    proposals: list[CaseTraceProposal],
) -> str:
    selected_by_case = {
        proposal.case_id: {
            selection.anchor_id
            for surface in cast(
                "list[CaseEvidenceAppraisalProposal | CaseTraceStageProposal | CaseTraceEdgeProposal]",
                [*proposal.evidence_appraisals, *proposal.stages, *proposal.edges],
            )
            for selection in surface.anchor_selections
        }
        for proposal in proposals
    }
    selected_quotes_by_case = {
        proposal.case_id: {
            selection.anchor_id: selection.selected_quote
            for surface in cast(
                "list[CaseEvidenceAppraisalProposal | CaseTraceStageProposal | CaseTraceEdgeProposal]",
                [*proposal.evidence_appraisals, *proposal.stages, *proposal.edges],
            )
            for selection in surface.anchor_selections
            if selection.selected_quote is not None
        }
        for proposal in proposals
    }
    packet_views = [
        {
            "source_packet_sha256": sha256_json(packet),
            "packet": packet_prompt_view(
                packet,
                include_anchor_ids=selected_by_case[packet.case_id],
                selected_quotes=selected_quotes_by_case[packet.case_id],
            ),
        }
        for packet in packets
    ]
    return _single_user_prompt(
        TERMINAL_AUDIT_PROMPT_PATH,
        accepted_design_json=canonical_json(design).decode(),
        accepted_design_sha256=sha256_json(design),
        case_packets_json=canonical_json(packet_views).decode(),
        proposals_json=canonical_json(proposals).decode(),
        proposal_sha256s_json=canonical_json(
            {item.case_id: sha256_json(item) for item in proposals}
        ).decode(),
    )


_APPRAISAL_WEAKENING: dict[str, set[str]] = {
    "observed_consistent": {"shared_trace", "contested", "unresolved", "not_observable_in_packet"},
    "observed_inconsistent": {"shared_trace", "contested", "unresolved", "not_observable_in_packet"},
    "shared_trace": {"contested", "unresolved", "not_observable_in_packet"},
    "contested": {"unresolved", "not_observable_in_packet"},
    "unresolved": {"not_observable_in_packet"},
    "not_observable_in_packet": set(),
}
_STAGE_WEAKENING: dict[str, set[str]] = {
    "observed": {"contested", "unresolved"},
    "contested": {"unresolved"},
    "unresolved": set(),
}
_EDGE_WEAKENING: dict[str, set[str]] = {
    "supported_causal_link": {"contested_causal_link", "observed_sequence", "unresolved_link"},
    "contested_causal_link": {"observed_sequence", "unresolved_link"},
    "observed_sequence": {"unresolved_link"},
    "unresolved_link": set(),
}


def _audit_map(
    audits: list[CaseTraceItemAudit], *, expected: set[str], label: str
) -> dict[str, CaseTraceItemAudit]:
    by_id = {item.target_id: item for item in audits}
    if len(by_id) != len(audits) or set(by_id) != expected:
        raise CaseTraceContractError(f"terminal audit must cover every {label} exactly once")
    return by_id


def validate_terminal_audit(
    audit: Any,
    *,
    design: CaseTraceDesignProposal,
    packets: list[CompleteCaseSourcePacket],
    proposals: list[CaseTraceProposal],
) -> Any:
    proposal_by_case = {item.case_id: item for item in proposals}
    packet_cases = {item.case_id for item in packets}
    if set(proposal_by_case) != packet_cases:
        raise CaseTraceContractError("terminal audit inputs must cover the same two cases")
    if {item.case_id for item in audit.case_audits} != set(proposal_by_case):
        raise CaseTraceContractError("terminal audit must cover both proposals exactly once")
    bound_case_audits: list[CaseTraceCaseAudit] = []
    for case_audit in audit.case_audits:
        proposal = proposal_by_case[case_audit.case_id]
        appraisals = _audit_map(
            case_audit.appraisal_audits,
            expected={item.appraisal_id for item in proposal.evidence_appraisals},
            label="evidence appraisal",
        )
        stages = _audit_map(
            case_audit.stage_audits,
            expected={item.stage_id for item in proposal.stages},
            label="mechanism stage",
        )
        edges = _audit_map(
            case_audit.edge_audits,
            expected={item.edge_id for item in proposal.edges},
            label="mechanism edge",
        )
        for appraisal_candidate in proposal.evidence_appraisals:
            decision = appraisals[appraisal_candidate.appraisal_id]
            if decision.disposition == "weaken" and decision.weakened_status not in _APPRAISAL_WEAKENING[appraisal_candidate.status]:
                raise CaseTraceContractError("terminal audit attempted to strengthen appraisal")
        for stage_candidate in proposal.stages:
            decision = stages[stage_candidate.stage_id]
            if decision.disposition == "weaken" and decision.weakened_status not in _STAGE_WEAKENING[stage_candidate.status]:
                raise CaseTraceContractError("terminal audit attempted to strengthen stage")
        for edge_candidate in proposal.edges:
            decision = edges[edge_candidate.edge_id]
            if decision.disposition == "weaken" and decision.weakened_status not in _EDGE_WEAKENING[edge_candidate.status]:
                raise CaseTraceContractError("terminal audit attempted to strengthen edge")
        changed = any(
            item.disposition != "retain"
            for item in [*appraisals.values(), *stages.values(), *edges.values()]
        )
        if case_audit.disposition == "accepted" and changed:
            raise CaseTraceContractError("accepted case audit cannot contain corrections")
        if case_audit.disposition == "accepted_with_corrections" and not changed:
            raise CaseTraceContractError("corrected case audit requires a correction")
        bound_case_audits.append(
            case_audit.model_copy(update={"proposal_sha256": sha256_json(proposal)})
        )
    bound = audit.model_copy(
        update={
            "accepted_design_sha256": sha256_json(design),
            "case_audits": bound_case_audits,
        }
    )
    if bound.pair_disposition == "accepted" and any(
        item.disposition != "accepted" for item in bound.case_audits
    ):
        raise CaseTraceContractError("accepted pair audit requires two accepted cases")
    if bound.pair_disposition != "blocked" and any(
        item.disposition == "blocked" for item in bound.case_audits
    ):
        raise CaseTraceContractError("non-blocked pair audit cannot contain blocked case")
    return type(audit).model_validate(bound.model_dump(mode="json"))


def run_terminal_audit(
    *,
    design: CaseTraceDesignProposal,
    packets: list[CompleteCaseSourcePacket],
    proposals: list[CaseTraceProposal],
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[Any, str]:
    from pt.schemas_study import CaseTraceTerminalAudit

    prompt = render_terminal_audit_prompt(
        design=design, packets=packets, proposals=proposals
    )
    audit = call_llm(
        prompt,
        CaseTraceTerminalAudit,
        task="revolution_case_trace_terminal_audit",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=24_000,
        system=SYSTEM_PROMPT,
    )
    return (
        validate_terminal_audit(
            audit, design=design, packets=packets, proposals=proposals
        ),
        prompt,
    )


def _materialize_stage(
    candidate: CaseTraceStageProposal,
    *,
    catalog: dict[str, CaseTraceEvidenceRef],
    status: Literal["observed", "contested", "unresolved"],
) -> CaseTraceStage:
    return CaseTraceStage(
        **candidate.model_dump(exclude={"anchor_selections", "status"}),
        status=status,
        evidence_refs=_materialize_selections(candidate.anchor_selections, catalog=catalog),
    )


def _materialize_edge(
    candidate: CaseTraceEdgeProposal,
    *,
    catalog: dict[str, CaseTraceEvidenceRef],
    status: Literal[
        "observed_sequence",
        "supported_causal_link",
        "contested_causal_link",
        "unresolved_link",
    ],
) -> CaseTraceEdge:
    return CaseTraceEdge(
        **candidate.model_dump(exclude={"anchor_selections", "status"}),
        status=status,
        evidence_refs=_materialize_selections(candidate.anchor_selections, catalog=catalog),
    )


def materialize_case_traces(
    *,
    design: CaseTraceDesignProposal,
    packets: list[CompleteCaseSourcePacket],
    proposals: list[CaseTraceProposal],
    audit: Any,
    candidate_anchors_by_case: dict[str, list[SourcePassageAnchor]] | None = None,
    candidate_screening_by_case: dict[str, CandidateScreeningArtifact] | None = None,
) -> list[CaseTrace]:
    """Apply only terminal retain/remove/weaken decisions and bind exact evidence."""

    if audit.pair_disposition == "blocked":
        raise CaseTraceContractError("blocked terminal audit cannot produce accepted CaseTrace artifacts")
    packet_by_case = {item.case_id: item for item in packets}
    proposal_by_case = {item.case_id: item for item in proposals}
    audit_by_case = {item.case_id: item for item in audit.case_audits}
    audit_sha = sha256_json(audit)
    traces: list[CaseTrace] = []
    for case_id, proposal in proposal_by_case.items():
        packet = packet_by_case[case_id]
        case_audit = audit_by_case[case_id]
        candidate_anchors = (
            candidate_anchors_by_case.get(case_id)
            if candidate_anchors_by_case is not None
            else None
        )
        screening = (
            candidate_screening_by_case.get(case_id)
            if candidate_screening_by_case is not None
            else None
        )
        if screening is not None:
            screened_eligible = eligible_anchors(screening)
            if candidate_anchors is not None and candidate_anchors != screened_eligible:
                raise CaseTraceContractError(
                    "materialization candidate anchors differ from screening"
                )
            candidate_anchors = screened_eligible
        catalog = _evidence_catalog(packet, candidate_anchors=candidate_anchors)
        appraisal_audit = {item.target_id: item for item in case_audit.appraisal_audits}
        stage_audit = {item.target_id: item for item in case_audit.stage_audits}
        edge_audit = {item.target_id: item for item in case_audit.edge_audits}
        appraisals: list[CaseEvidenceAppraisal] = []
        for candidate in proposal.evidence_appraisals:
            decision = appraisal_audit[candidate.appraisal_id]
            if decision.disposition == "remove":
                continue
            appraisals.append(
                CaseEvidenceAppraisal(
                    **candidate.model_dump(exclude={"anchor_selections", "status"}),
                    status=decision.weakened_status or candidate.status,
                    evidence_refs=_materialize_selections(candidate.anchor_selections, catalog=catalog),
                )
            )
        stages = [
            _materialize_stage(
                candidate,
                catalog=catalog,
                status=cast(
                    Literal["observed", "contested", "unresolved"],
                    stage_audit[candidate.stage_id].weakened_status or candidate.status,
                ),
            )
            for candidate in proposal.stages
            if stage_audit[candidate.stage_id].disposition != "remove"
        ]
        retained_stage_ids = {item.stage_id for item in stages}
        edges = [
            _materialize_edge(
                candidate,
                catalog=catalog,
                status=cast(
                    Literal[
                        "observed_sequence",
                        "supported_causal_link",
                        "contested_causal_link",
                        "unresolved_link",
                    ],
                    edge_audit[candidate.edge_id].weakened_status or candidate.status,
                ),
            )
            for candidate in proposal.edges
            if edge_audit[candidate.edge_id].disposition != "remove"
            and candidate.from_stage_id in retained_stage_ids
            and candidate.to_stage_id in retained_stage_ids
        ]
        lifecycle: Literal["accepted", "source_limited"] = (
            "source_limited" if packet.trace_readiness == "source_limited" else "accepted"
        )
        candidate_universe: list[CaseTraceCandidateRecord] = []
        if proposal.candidate_dispositions:
            if candidate_anchors is None:
                raise CaseTraceContractError(
                    "candidate dispositions cannot materialize without exact anchor custody"
                )
            anchors_by_id = {item.anchor_id: item for item in candidate_anchors}
            source_lineage: dict[str, tuple[str, str]] = {}
            for need_packet in packet.need_packets:
                acquired = {
                    item.source_id: item for item in need_packet.acquired_sources
                }
                assessment_sha = sha256_json(need_packet.assessment)
                for source_id, source in acquired.items():
                    lineage = (source.work_id, assessment_sha)
                    prior = source_lineage.setdefault(source_id, lineage)
                    if prior != lineage:
                        raise CaseTraceContractError(
                            f"ambiguous candidate source lineage: {source_id}"
                        )
            for disposition in proposal.candidate_dispositions:
                anchor = anchors_by_id[disposition.anchor_id]
                work_id, assessment_sha = source_lineage[anchor.source_id]
                candidate_universe.append(
                    CaseTraceCandidateRecord(
                        **disposition.model_dump(exclude={"source_id"}),
                        source_id=anchor.source_id,
                        work_id=work_id,
                        locator=anchor.locator,
                        exact_text=anchor.exact_text,
                        exact_text_sha256=anchor.exact_text_sha256,
                        source_assessment_sha256=assessment_sha,
                    )
                )
        if screening is not None:
            final_by_anchor = {item.anchor_id: item for item in candidate_universe}
            merged_universe: list[CaseTraceCandidateRecord] = []
            for screened in screening.records:
                if screened.disposition == "eligible":
                    final = final_by_anchor.get(screened.anchor_id)
                    if final is None:
                        raise CaseTraceContractError(
                            "screened eligible anchor lacks final trace disposition"
                        )
                    merged_universe.append(final)
                    continue
                merged_universe.append(
                    CaseTraceCandidateRecord(
                        anchor_id=screened.anchor_id,
                        source_id=screened.source_id,
                        work_id=screened.work_id,
                        locator=screened.locator,
                        exact_text=screened.exact_text,
                        exact_text_sha256=screened.exact_text_sha256,
                        source_assessment_sha256=screened.source_assessment_sha256,
                        disposition=screened.disposition,
                        proposition=screened.proposition,
                        disposition_reason=screened.disposition_reason,
                        rival_ids=screened.rival_ids,
                        implication_ids=screened.implication_ids,
                    )
                )
            candidate_universe = merged_universe
        traces.append(
            CaseTrace(
                schema_version="revolution-case-trace/v1",
                case_id=case_id,
                accepted_design_sha256=sha256_json(design),
                source_packet_sha256=sha256_json(packet),
                candidate_proposal_sha256=sha256_json(proposal),
                terminal_audit_sha256=audit_sha,
                research_mode=proposal.research_mode,
                appraisal_mode=proposal.appraisal_mode,
                candidate_universe=candidate_universe,
                evidence_appraisals=appraisals,
                stages=stages,
                edges=edges,
                outcome_summary=proposal.outcome_summary,
                source_regime_assessment=case_audit.source_regime_assessment,
                claim_limits=list(dict.fromkeys([*packet.effective_claim_limits, *proposal.claim_limits])),
                evidence_agenda=list(dict.fromkeys([*packet.next_evidence, *proposal.evidence_agenda])),
                non_claims=proposal.non_claims,
                lifecycle=lifecycle,
            )
        )
    return traces
