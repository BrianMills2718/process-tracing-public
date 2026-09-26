"""Bounded LLM repair of a rejected causal-hypothesis partition."""

from __future__ import annotations

import json
from typing import Any

from llm_client import render_prompt

from pt.llm import call_llm
from pt.pass_hypothesize import (
    _hypothesis_response_model,
    _materialize_hypothesis_exposure,
)
from pt.schemas import (
    ExtractionResult,
    HypothesisGenerationView,
    HypothesisSpace,
    PartitionAudit,
)
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs


def run_partition_repair(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    audit: PartitionAudit,
    *,
    generation_view: HypothesisGenerationView,
    model: str | None = None,
    trace_id: str | None = None,
) -> HypothesisSpace:
    """Rewrite a rejected partition; a separate audit must accept the result."""
    trace_id = default_trace_id(trace_id)

    messages = render_prompt(
        PROMPTS_DIR / "pass_partition_repair.yaml",
        extraction_json=json.dumps(
            [item.model_dump() for item in generation_view.visible_evidence],
            indent=2,
        ),
        hypothesis_space_json=json.dumps(hypothesis_space.model_dump(), indent=2),
        partition_audit_json=json.dumps(audit.model_dump(), indent=2),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    response = call_llm(
        messages[0]["content"],
        _hypothesis_response_model(
            forbidden_hypothesis_ids=set(audit.hypotheses_flagged),
        ),
        task="process_tracing.partition_repair",
        trace_id=trace_id,
        **kwargs,
    )
    return _materialize_hypothesis_exposure(
        response,
        generation_view,
        hypothesis_space.research_question,
    )
