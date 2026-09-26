"""Pass 4: Written synthesis and verdicts."""

from __future__ import annotations

import json
from typing import Any, Literal

from llm_client import render_prompt
from pydantic import Field, create_model

from pt.diagnostic_strength import (
    favorable_diagnostic_strength_stats,
    supported_support_blockers,
    strong_support_blockers,
)
from pt.comparative_conclusion import comparative_conclusion
from pt.llm import call_llm
from pt.schemas import (
    AbsenceResult,
    BayesianResult,
    DiagnosticMatrix,
    ExtractionResult,
    HypothesisSpace,
    MechanismTraceResult,
    PartitionAudit,
    SynthesisResult,
    TestingResult,
)
from pt.verdict_calibration import (
    calibrate_synthesis_verdicts,
    require_verdict_evidence_citations,
)
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs

SYNTHESIS_CONTEXT_MAX_CHARS = 3_000_000


def _expected_rank_stability(bayesian: BayesianResult) -> str:
    """Return the authoritative sensitivity interpretation for the leader."""

    conclusion = comparative_conclusion(bayesian)
    if conclusion.status != "unique_leader":
        return "not_assessed"
    top_id = conclusion.leading_hypothesis_ids[0]
    sensitivity = next(
        (item for item in bayesian.sensitivity if item.hypothesis_id == top_id),
        None,
    )
    if sensitivity is None:
        return "not_assessed"
    return "stable" if sensitivity.rank_stable else "unstable"


def _synthesis_response_model(expected_rank_stability: str) -> type[SynthesisResult]:
    """Require the producer to acknowledge the deterministic rank-stability result."""

    expected_type: Any = Literal.__getitem__((expected_rank_stability,))
    return create_model(
        "SynthesisResponse",
        __base__=SynthesisResult,
        rank_stability=(
            expected_type,
            Field(
                description=(
                    "Authoritative leading-rank stability supplied by the deterministic "
                    "sensitivity analysis"
                )
            ),
        ),
    )


def _compact_extraction_context(
    extraction: ExtractionResult,
    *,
    bounded_transport: bool = False,
) -> dict[str, Any]:
    """Remove repeated source bodies while retaining grounded quote context."""

    payload = extraction.model_dump(
        exclude={"source_spans", "source_anchor_exclusions"}
    )

    def compact(value: Any) -> Any:
        if isinstance(value, dict):
            source_text = value.pop("source_text", None)
            if bounded_transport:
                value.pop("source_quote", None)
            elif source_text and not value.get("source_quote"):
                value["source_quote"] = source_text[:500]
            return {key: compact(item) for key, item in value.items()}
        if isinstance(value, list):
            return [compact(item) for item in value]
        return value

    return compact(payload)


def _compact_testing_context(testing: TestingResult) -> dict[str, Any]:
    """Retain every typed testing decision while omitting repeated explanations."""

    payload = testing.model_dump(mode="json")
    payload["transport"] = (
        "Complete typed testing inventory; per-row justification prose is omitted "
        "because likelihood vectors and prediction links are retained exactly."
    )
    for row in payload["evidence_likelihoods"]:
        row.pop("justification", None)
        for link in row["prediction_links"]:
            link.pop("reasoning", None)
    for classification in payload["prediction_classifications"]:
        classification.pop("reasoning", None)
    return payload


def _compact_diagnostic_matrix_context(
    diagnostic_matrix: DiagnosticMatrix,
) -> dict[str, Any]:
    """Retain every discriminator result without duplicating testing link prose."""

    payload = diagnostic_matrix.model_dump(mode="json")
    payload["transport"] = (
        "Complete deterministic discriminator inventory; prediction links are omitted "
        "here because the complete typed links remain in testing."
    )
    for pair in payload["rival_pair_diagnostics"]:
        for discriminator in pair["discriminators"]:
            discriminator.pop("prediction_links", None)
    return payload


def _compact_bayesian_context(bayesian: BayesianResult) -> dict[str, Any]:
    """Retain conclusion-level update results without duplicating row arithmetic."""

    payload = bayesian.model_dump(mode="json")
    payload["transport"] = (
        "Conclusion-complete Bayesian summary. Per-evidence update arithmetic and "
        "likelihood-policy lineage are omitted because the complete typed likelihood "
        "vectors, dependence model, and deterministic discriminator matrix are supplied "
        "separately."
    )
    for posterior in payload["posteriors"]:
        posterior.pop("updates", None)
    payload.pop("likelihood_lineage", None)
    return payload


def _render_synthesis_messages(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    testing: TestingResult,
    bayesian: BayesianResult,
    absence: AbsenceResult,
    diagnostic_matrix: DiagnosticMatrix,
    mechanism_trace: MechanismTraceResult | None,
    *,
    expected_rank_stability: str,
    supported_support_eligibility: dict[str, dict[str, object]],
    strong_support_eligibility: dict[str, dict[str, object]],
    source_scope_context: str | None,
    terminal_repair_context: str | None,
    bounded_transport: bool = False,
) -> list[dict[str, str]]:
    return render_prompt(
        PROMPTS_DIR / "pass4_synthesize.yaml",
        extraction_json=json.dumps(
            _compact_extraction_context(
                extraction,
                bounded_transport=bounded_transport,
            ),
            indent=2,
        ),
        hypotheses_json=json.dumps(hypothesis_space.model_dump(), indent=2),
        testing_json=json.dumps(
            _compact_testing_context(testing)
            if bounded_transport
            else testing.model_dump(),
            indent=2,
        ),
        bayesian_json=json.dumps(
            _compact_bayesian_context(bayesian)
            if bounded_transport
            else bayesian.model_dump(),
            indent=2,
        ),
        absence_json=json.dumps(absence.model_dump(), indent=2),
        diagnostic_matrix_json=json.dumps(
            _compact_diagnostic_matrix_context(diagnostic_matrix)
            if bounded_transport
            else diagnostic_matrix.model_dump(),
            indent=2,
        ),
        mechanism_trace_json=json.dumps(
            mechanism_trace.model_dump() if mechanism_trace is not None else None,
            indent=2,
        ),
        expected_rank_stability=expected_rank_stability,
        supported_support_eligibility=json.dumps(
            supported_support_eligibility,
            indent=2,
        ),
        strong_support_eligibility=json.dumps(
            strong_support_eligibility,
            indent=2,
        ),
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
        terminal_repair_context=(
            terminal_repair_context.strip()
            if terminal_repair_context
            else "No frozen terminal repair constraints supplied."
        ),
    )


def _bounded_synthesis_messages(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    testing: TestingResult,
    bayesian: BayesianResult,
    absence: AbsenceResult,
    diagnostic_matrix: DiagnosticMatrix,
    mechanism_trace: MechanismTraceResult | None,
    *,
    expected_rank_stability: str,
    supported_support_eligibility: dict[str, dict[str, object]],
    strong_support_eligibility: dict[str, dict[str, object]],
    source_scope_context: str | None,
    terminal_repair_context: str | None,
    max_chars: int = SYNTHESIS_CONTEXT_MAX_CHARS,
) -> tuple[list[dict[str, str]], bool]:
    """Preserve safe historical prompts and compact only oversized synthesis prose."""

    if max_chars <= 0:
        raise ValueError("synthesis context max_chars must be greater than 0")
    full = _render_synthesis_messages(
        extraction,
        hypothesis_space,
        testing,
        bayesian,
        absence,
        diagnostic_matrix,
        mechanism_trace,
        expected_rank_stability=expected_rank_stability,
        supported_support_eligibility=supported_support_eligibility,
        strong_support_eligibility=strong_support_eligibility,
        source_scope_context=source_scope_context,
        terminal_repair_context=terminal_repair_context,
    )
    if len(full[0]["content"]) <= max_chars:
        return full, False
    compact = _render_synthesis_messages(
        extraction,
        hypothesis_space,
        testing,
        bayesian,
        absence,
        diagnostic_matrix,
        mechanism_trace,
        expected_rank_stability=expected_rank_stability,
        supported_support_eligibility=supported_support_eligibility,
        strong_support_eligibility=strong_support_eligibility,
        source_scope_context=source_scope_context,
        terminal_repair_context=terminal_repair_context,
        bounded_transport=True,
    )
    if len(compact[0]["content"]) > max_chars:
        raise ValueError(
            "compact synthesis context exceeds the context-safe transport boundary: "
            f"{len(compact[0]['content'])} > {max_chars} characters; hierarchical "
            "synthesis batching is required"
        )
    return compact, True


def run_synthesize(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    testing: TestingResult,
    bayesian: BayesianResult,
    absence: AbsenceResult,
    diagnostic_matrix: DiagnosticMatrix,
    partition_audit: PartitionAudit,
    mechanism_trace: MechanismTraceResult | None = None,
    *,
    model: str | None = None,
    trace_id: str | None = None,
    source_scope_context: str | None = None,
    terminal_repair_context: str | None = None,
    num_retries: int | None = None,
) -> SynthesisResult:
    """Generate final synthesis from all pipeline results."""
    trace_id = default_trace_id(trace_id)
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if (
            isinstance(num_retries, bool)
            or not isinstance(num_retries, int)
            or num_retries < 0
        ):
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    expected_rank_stability = _expected_rank_stability(bayesian)
    hypothesis_ids = [hypothesis.id for hypothesis in hypothesis_space.hypotheses]
    interpretive_ids = {
        evidence.id
        for evidence in extraction.evidence
        if evidence.evidence_type == "interpretive"
    }
    strong_support_eligibility: dict[str, dict[str, object]] = {}
    supported_support_eligibility: dict[str, dict[str, object]] = {}
    for hypothesis in hypothesis_space.hypotheses:
        favorable = favorable_diagnostic_strength_stats(
            testing,
            hypothesis_ids,
            hypothesis.id,
            partition_audit,
            interpretive_ids,
        )
        support_blockers = supported_support_blockers(
            hypothesis.id,
            bayesian,
            testing,
            hypothesis_ids,
            partition_audit,
            interpretive_ids,
        )
        strong_blockers = [
            *support_blockers,
            *strong_support_blockers(hypothesis.id, bayesian, favorable),
        ]
        supported_support_eligibility[hypothesis.id] = {
            "eligible": not support_blockers,
            "blockers": support_blockers,
        }
        strong_support_eligibility[hypothesis.id] = {
            "eligible": not strong_blockers,
            "blockers": strong_blockers,
            "favorable_diagnostic_strength": favorable,
        }
    messages, _ = _bounded_synthesis_messages(
        extraction,
        hypothesis_space,
        testing,
        bayesian,
        absence,
        diagnostic_matrix,
        mechanism_trace,
        expected_rank_stability=expected_rank_stability,
        supported_support_eligibility=supported_support_eligibility,
        strong_support_eligibility=strong_support_eligibility,
        source_scope_context=source_scope_context,
        terminal_repair_context=terminal_repair_context,
    )
    response = call_llm(
        messages[0]["content"],
        _synthesis_response_model(expected_rank_stability),
        task="process_tracing.synthesize",
        trace_id=trace_id,
        **kwargs,
    )
    synthesis = SynthesisResult.model_validate(response.model_dump())
    require_verdict_evidence_citations(synthesis, extraction)
    if source_scope_context:
        scope_limitation = (
            "Source-scope constraint: this synthesis is conditional on the supplied "
            "source packet and its provenance, transmission, coverage, and gap "
            "metadata. That metadata is non-evidentiary and cannot create evidence "
            "items or likelihood splits."
        )
        if scope_limitation not in synthesis.limitations:
            synthesis.limitations.insert(0, scope_limitation)
    return calibrate_synthesis_verdicts(
        synthesis,
        bayesian,
        absence.absence_adjusted_testing or testing,
        extraction,
        partition_audit,
    )
