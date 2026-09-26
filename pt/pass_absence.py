"""Pass 3b: Absence-of-evidence evaluation (failed hoop tests)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from llm_client import render_prompt

from pt.bayesian import RELEVANCE_GATE
from pt.llm import call_llm
from pt.schemas import (
    AbsenceResponse,
    AbsenceResult,
    ExtractionResult,
    HypothesisSpace,
    TestingResult,
)
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs

ABSENCE_CONTEXT_MAX_CHARS = 500_000


def _build_testing_summary(testing: TestingResult) -> dict:
    """Summarize which evidence was substantive, WITHOUT leaking hypothesis strength.

    The absence evaluator should know what evidence the testing pass found
    discriminating (so it can reason about what is genuinely missing) but not which
    hypothesis that evidence favored — that would invite confirmation bias.
    """
    substantive = sorted(
        {item.evidence_id for item in testing.evidence_likelihoods if item.relevance > RELEVANCE_GATE}
    )
    return {"substantive_evidence_ids": substantive}


def _absence_evidence_payload(
    extraction: ExtractionResult,
    *,
    compact: bool = False,
) -> object:
    """Return complete absence evidence, deduplicating exact bodies when compact."""

    if not compact:
        return [item.model_dump() for item in extraction.evidence]

    source_text_registry: dict[str, dict[str, str]] = {}
    evidence_registry: list[dict[str, Any]] = []
    for item in extraction.evidence:
        source_text_sha256 = hashlib.sha256(item.source_text.encode("utf-8")).hexdigest()
        source_text_ref = f"sha256:{source_text_sha256}"
        source_text_registry.setdefault(
            source_text_ref,
            {
                "source_text_ref": source_text_ref,
                "source_text": item.source_text,
            },
        )
        evidence_registry.append(
            {
                **item.model_dump(exclude={"source_text", "source_quote"}),
                "source_text_ref": source_text_ref,
            }
        )
    return {
        "transport": (
            "Complete evidence registry with byte-identical source bodies stored once "
            "and referenced by SHA-256; no evidence item or source text is omitted."
        ),
        "evidence_registry": evidence_registry,
        "source_text_registry": list(source_text_registry.values()),
    }


def _bounded_absence_evidence_json(
    extraction: ExtractionResult,
    *,
    max_chars: int = ABSENCE_CONTEXT_MAX_CHARS,
) -> tuple[str, bool]:
    """Render historical full input when safe, else deduplicate exact source bodies."""

    if max_chars <= 0:
        raise ValueError("absence evidence max_chars must be greater than 0")
    full = json.dumps(_absence_evidence_payload(extraction), indent=2)
    if len(full) <= max_chars:
        return full, False
    compact = json.dumps(_absence_evidence_payload(extraction, compact=True), indent=2)
    if len(compact) > max_chars:
        raise ValueError(
            "compact absence evidence exceeds the context-safe transport boundary: "
            f"{len(compact)} > {max_chars} characters; hierarchical absence batching "
            "is required"
        )
    return compact, True


def run_absence(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    testing: TestingResult,
    *,
    model: str | None = None,
    trace_id: str | None = None,
    source_scope_context: str | None = None,
) -> AbsenceResult:
    """Evaluate absence of evidence for all hypotheses."""
    if not extraction.evidence:
        raise ValueError("absence evaluation cannot run against an empty evidence set")
    trace_id = default_trace_id(trace_id)
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    testing_summary = _build_testing_summary(testing)
    evidence_json, _ = _bounded_absence_evidence_json(extraction)

    messages = render_prompt(
        PROMPTS_DIR / "pass3b_absence.yaml",
        text_summary=extraction.summary,
        evidence_json=evidence_json,
        hypotheses_json=json.dumps(
            hypothesis_space.model_dump()["hypotheses"], indent=2
        ),
        testing_summary_json=json.dumps(testing_summary, indent=2),
        source_scope_context=(
            source_scope_context
            or "No source packet was supplied. Infer corpus scope only from the "
            "typed source genres in the extracted evidence, and default "
            "would_be_extractable to false when the required source class is not "
            "represented."
        ),
    )
    response = call_llm(
        messages[0]["content"],
        AbsenceResponse,
        task="process_tracing.absence",
        trace_id=trace_id,
        **kwargs,
    )
    result = AbsenceResult.model_validate(response.model_dump())
    known_hypothesis_ids = {item.id for item in hypothesis_space.hypotheses}
    known_prediction_ids = {
        prediction.id
        for hypothesis in hypothesis_space.hypotheses
        for prediction in hypothesis.observable_predictions
    }
    for evaluation in result.evaluations:
        if evaluation.hypothesis_id not in known_hypothesis_ids:
            raise ValueError(
                f"absence evaluation references unknown hypothesis_id "
                f"{evaluation.hypothesis_id!r}"
            )
        if evaluation.prediction_id not in known_prediction_ids:
            raise ValueError(
                f"absence evaluation references unknown prediction_id "
                f"{evaluation.prediction_id!r}"
            )
    calibrated = []
    for evaluation in result.evaluations:
        if not evaluation.would_be_extractable and evaluation.severity != "minor":
            calibrated.append(
                evaluation.model_copy(
                    update={
                        "severity": "minor",
                        "reasoning": (
                            f"{evaluation.reasoning.rstrip()} Severity was capped to "
                            "minor because the accepted corpus was not expected to "
                            "carry this trace."
                        ),
                    }
                )
            )
        else:
            calibrated.append(evaluation)
    return result.model_copy(update={"evaluations": calibrated})
