"""Prompted producer and separate audit for full-case comparative projections."""

from __future__ import annotations

from pathlib import Path

from llm_client import render_prompt  # type: ignore[import-untyped]

from pt.llm import call_llm
from pt.revolution_case_trace import DEFAULT_MODEL
from pt.revolution_full_case import FullCaseStudy
from pt.revolution_full_case_projection import (
    BLOCK_REQUIRED_CONSTRUCTS,
    COMMON_QUESTION_IDS,
    CROSS_CASE_EXPLANATION_IDS,
    MAY_1968_CASE_ID,
    FullCaseComparativeProjection,
    FullCaseComparativeProjectionAudit,
    FullCaseComparativeProjectionRepair,
    FullCaseComparativeSourceCatalog,
    FullCaseProjectionContractError,
    bind_projection_audit_target_ids,
    bind_projection_repair_lineage,
    conservatively_bind_projection_to_source,
    conservatively_complete_projection_audit,
    materialize_projection_reaudit,
    validate_projection_repair,
    validate_projection_against_source,
    validate_projection_against_study,
    validate_projection_audit,
)
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import canonical_json, sha256_json


PROMPT_DIR = Path(__file__).with_name("prompts")
PROJECTION_PROMPT_PATH = PROMPT_DIR / "revolution_full_case_projection.yaml"
AUDIT_PROMPT_PATH = PROMPT_DIR / "revolution_full_case_projection_audit.yaml"
REPAIR_PROMPT_PATH = PROMPT_DIR / "revolution_full_case_projection_repair.yaml"
REPAIR_AUDIT_PROMPT_PATH = (
    PROMPT_DIR / "revolution_full_case_projection_reaudit.yaml"
)
MAX_PROJECTION_PROMPT_CHARS = 100_000
MAX_PROJECTION_AUDIT_PROMPT_CHARS = 100_000
MAX_PROJECTION_REPAIR_PROMPT_CHARS = 140_000
MAX_PROJECTION_REPAIR_AUDIT_PROMPT_CHARS = 120_000
SYSTEM_PROMPT = (
    "You are a careful comparative process-tracing analyst. Produce only the "
    "typed, source-bound projection requested. Never add outside historical "
    "knowledge or strengthen the accepted full-case findings."
)


def _comparative_context(
    *, source: FullCaseComparativeSourceCatalog, study: RevolutionNCaseStudy
) -> dict[str, object]:
    case = next(item for item in study.cases if item.case_id == source.case_id)
    blocks = [
        item.model_dump(mode="json")
        for item in study.comparison_blocks
        if source.case_id in item.case_ids
    ]
    allowed_block_dispositions = (
        ["construct_boundary_only"]
        if source.case_id == MAY_1968_CASE_ID
        else ["eligible", "not_eligible"]
    )
    return {
        "case_metadata": case.model_dump(mode="json"),
        "focused_blocks": blocks,
        "allowed_block_dispositions_by_id": {
            item["block_id"]: allowed_block_dispositions for item in blocks
        },
        "mandatory_sensitivity_dimensions": [
            "boundary",
            "construct_harmonization",
            "explanation_partition",
            "source_coverage",
        ],
        "sensitivity_semantics": (
            "Sensitivity inputs are explicit robustness specifications over the "
            "accepted case and comparison design. They are not historical findings "
            "and need not pre-exist as source-catalog evidence surfaces."
        ),
    }


def _single_user_prompt(path: Path, **context: str) -> str:
    messages = render_prompt(path, **context)
    if len(messages) != 1 or messages[0]["role"] != "user":
        raise FullCaseProjectionContractError(f"{path.name} must render one user message")
    return messages[0]["content"]


def render_projection_prompt(
    *,
    full_case: FullCaseStudy,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
) -> str:
    comparative_context = _comparative_context(source=source, study=study)
    contract = {
        "common_question_ids": COMMON_QUESTION_IDS,
        "cross_case_explanation_ids": CROSS_CASE_EXPLANATION_IDS,
        "required_constructs_by_block": {
            block_id: sorted(BLOCK_REQUIRED_CONSTRUCTS[block_id])
            for block_id in source.focused_block_ids
        },
        "mandatory_sensitivity_dimensions": [
            "boundary",
            "construct_harmonization",
            "explanation_partition",
            "source_coverage",
        ],
        "allowed_block_dispositions_by_id": comparative_context[
            "allowed_block_dispositions_by_id"
        ],
    }
    prompt = _single_user_prompt(
        PROJECTION_PROMPT_PATH,
        full_case_json=canonical_json(full_case).decode(),
        full_case_semantic_sha256=sha256_json(full_case),
        source_catalog_json=canonical_json(source).decode(),
        source_catalog_sha256=sha256_json(source),
        case_metadata_json=canonical_json(
            comparative_context["case_metadata"]
        ).decode(),
        focused_blocks_json=canonical_json(
            comparative_context["focused_blocks"]
        ).decode(),
        projection_contract_json=canonical_json(contract).decode(),
    )
    if len(prompt) > MAX_PROJECTION_PROMPT_CHARS:
        raise FullCaseProjectionContractError("projection prompt exceeds its size ceiling")
    return prompt


def render_projection_audit_prompt(
    *,
    proposal: FullCaseComparativeProjection,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
) -> str:
    prompt = _single_user_prompt(
        AUDIT_PROMPT_PATH,
        proposal_json=canonical_json(proposal).decode(),
        proposal_sha256=sha256_json(proposal),
        source_catalog_json=canonical_json(source).decode(),
        comparative_context_json=canonical_json(
            _comparative_context(source=source, study=study)
        ).decode(),
    )
    if len(prompt) > MAX_PROJECTION_AUDIT_PROMPT_CHARS:
        raise FullCaseProjectionContractError("projection audit prompt exceeds its size ceiling")
    return prompt


def render_projection_repair_prompt(
    *,
    proposal: FullCaseComparativeProjection,
    audit: FullCaseComparativeProjectionAudit,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
) -> str:
    blocked = sorted(
        (item.target_kind, item.target_id)
        for item in audit.item_audits
        if item.disposition == "block_for_revision"
    )
    prompt = _single_user_prompt(
        REPAIR_PROMPT_PATH,
        proposal_json=canonical_json(proposal).decode(),
        proposal_sha256=sha256_json(proposal),
        audit_json=canonical_json(audit).decode(),
        audit_sha256=sha256_json(audit),
        blocked_targets_json=canonical_json(blocked).decode(),
        source_catalog_json=canonical_json(source).decode(),
        comparative_context_json=canonical_json(
            _comparative_context(source=source, study=study)
        ).decode(),
    )
    if len(prompt) > MAX_PROJECTION_REPAIR_PROMPT_CHARS:
        raise FullCaseProjectionContractError("projection repair prompt exceeds its size ceiling")
    return prompt


def render_projection_reaudit_prompt(
    *,
    proposal: FullCaseComparativeProjection,
    prior_audit: FullCaseComparativeProjectionAudit,
    repair: FullCaseComparativeProjectionRepair,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
) -> str:
    repaired_targets = sorted(
        (item.target_kind, item.target_id)
        for item in prior_audit.item_audits
        if item.disposition == "block_for_revision"
    )
    prompt = _single_user_prompt(
        REPAIR_AUDIT_PROMPT_PATH,
        proposal_json=canonical_json(proposal).decode(),
        proposal_sha256=sha256_json(proposal),
        prior_audit_json=canonical_json(prior_audit).decode(),
        repair_json=canonical_json(repair).decode(),
        repaired_targets_json=canonical_json(repaired_targets).decode(),
        source_catalog_json=canonical_json(source).decode(),
        comparative_context_json=canonical_json(
            _comparative_context(source=source, study=study)
        ).decode(),
    )
    if len(prompt) > MAX_PROJECTION_REPAIR_AUDIT_PROMPT_CHARS:
        raise FullCaseProjectionContractError(
            "projection repair-audit prompt exceeds its size ceiling"
        )
    return prompt


def run_projection_candidate(
    *,
    full_case: FullCaseStudy,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[FullCaseComparativeProjection, str]:
    """Produce a typed candidate without discarding it on contract failure."""

    prompt = render_projection_prompt(full_case=full_case, source=source, study=study)
    proposal = call_llm(
        prompt,
        FullCaseComparativeProjection,
        task="revolution_full_case_projection",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=18_000,
        system=SYSTEM_PROMPT,
    )
    if proposal.projection_status != "proposed":
        raise FullCaseProjectionContractError("projection producer must return proposed status")
    return proposal, prompt


def run_projection_proposal(
    *,
    full_case: FullCaseStudy,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[FullCaseComparativeProjection, str]:
    proposal, prompt = run_projection_candidate(
        full_case=full_case,
        source=source,
        study=study,
        trace_id=trace_id,
        model=model,
    )
    proposal = conservatively_bind_projection_to_source(proposal, source=source)
    validate_projection_against_source(proposal, source=source)
    validate_projection_against_study(proposal, study=study)
    return proposal, prompt


def run_projection_audit_candidate(
    *,
    proposal: FullCaseComparativeProjection,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[FullCaseComparativeProjectionAudit, str]:
    prompt = render_projection_audit_prompt(
        proposal=proposal, source=source, study=study
    )
    audit = call_llm(
        prompt,
        FullCaseComparativeProjectionAudit,
        task="revolution_full_case_projection_audit",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=16_000,
        system=SYSTEM_PROMPT,
    )
    return audit, prompt


def run_projection_audit(
    *,
    proposal: FullCaseComparativeProjection,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[FullCaseComparativeProjectionAudit, str]:
    audit, prompt = run_projection_audit_candidate(
        proposal=proposal,
        source=source,
        study=study,
        trace_id=trace_id,
        model=model,
    )
    audit = bind_projection_audit_target_ids(audit, proposal=proposal)
    audit = conservatively_complete_projection_audit(audit, proposal=proposal)
    return validate_projection_audit(audit, proposal=proposal), prompt


def run_projection_repair(
    *,
    proposal: FullCaseComparativeProjection,
    audit: FullCaseComparativeProjectionAudit,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[FullCaseComparativeProjectionRepair, str]:
    prompt = render_projection_repair_prompt(
        proposal=proposal,
        audit=audit,
        source=source,
        study=study,
    )
    repair = call_llm(
        prompt,
        FullCaseComparativeProjectionRepair,
        task="revolution_full_case_projection_repair",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=12_000,
        system=SYSTEM_PROMPT,
    )
    repair = bind_projection_repair_lineage(
        repair,
        proposal=proposal,
        audit=audit,
    )
    return validate_projection_repair(
        repair,
        proposal=proposal,
        audit=audit,
    ), prompt


def run_projection_reaudit(
    *,
    prior_proposal: FullCaseComparativeProjection,
    revised_proposal: FullCaseComparativeProjection,
    prior_audit: FullCaseComparativeProjectionAudit,
    repair: FullCaseComparativeProjectionRepair,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
    trace_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[
    FullCaseComparativeProjectionAudit,
    FullCaseComparativeProjectionAudit,
    str,
]:
    prompt = render_projection_reaudit_prompt(
        proposal=revised_proposal,
        prior_audit=prior_audit,
        repair=repair,
        source=source,
        study=study,
    )
    repair_audit = call_llm(
        prompt,
        FullCaseComparativeProjectionAudit,
        task="revolution_full_case_projection_reaudit",
        trace_id=trace_id,
        model=model,
        temperature=0.1,
        max_tokens=12_000,
        system=SYSTEM_PROMPT,
    )
    repair_audit = bind_projection_audit_target_ids(
        repair_audit,
        proposal=revised_proposal,
    )
    audit = materialize_projection_reaudit(
        repair_audit,
        prior_proposal=prior_proposal,
        revised_proposal=revised_proposal,
        prior_audit=prior_audit,
        repair=repair,
    )
    return audit, repair_audit, prompt
