"""Pass 2: Build hypothesis space with rivals."""

from __future__ import annotations

import json
import re
from types import GenericAlias
from typing import Any, Literal

from llm_client import render_prompt
from pydantic import BaseModel, ConfigDict, Field, create_model, field_validator

from pt.llm import call_llm
from pt.schemas import (
    ExtractionResult,
    HypothesisGenerationView,
    HypothesisSpace,
    InferenceDesign,
    RefinementResult,
)
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs


# Internal extraction-graph id tokens (scaffolding) that occasionally leak into the
# LLM's natural-language prose. They are formatting noise, not content, so we strip
# them deterministically after parsing (the prompt also forbids them, but the model
# is unreliable about it). This is cosmetic cleanup, NOT semantic interpretation.
_SCAFFOLD_ID = re.compile(r"(?:hyp|actor|evt|evi|mech)_[a-z0-9_]+", re.IGNORECASE)


def _strip_scaffold_ids(s: str) -> str:
    """Remove leaked extraction ids from prose, including parenthetical citations,
    then tidy the whitespace/punctuation left behind."""
    if not s:
        return s
    # Drop "(evt_x)" / "(evt_x, evi_y)" parentheticals wholesale.
    s = re.sub(r"\s*\((?:[^()]*?)?" + _SCAFFOLD_ID.pattern + r"(?:[^()]*?)?\)", "", s)
    # Drop any remaining bare id tokens.
    s = _SCAFFOLD_ID.sub("", s)
    # Tidy: collapse spaces, fix space-before-punctuation and empty parens.
    s = re.sub(r"\(\s*[,;]?\s*\)", "", s)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def validate_hypothesis_provenance(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    generation_view: HypothesisGenerationView | None = None,
) -> HypothesisSpace:
    """Require explicit, source-valid provenance for every generated hypothesis."""
    known_evidence_ids = {evidence.id for evidence in extraction.evidence}
    if generation_view is not None:
        known_evidence_ids.update(generation_view.visible_evidence_ids)
    for hypothesis in hypothesis_space.hypotheses:
        if not hypothesis.generation_rationale.strip():
            raise ValueError(
                f"hypothesis '{hypothesis.id}' has no generation rationale"
            )
        generation_ids = hypothesis.generation_evidence_ids
        if len(generation_ids) != len(set(generation_ids)):
            raise ValueError(
                f"hypothesis '{hypothesis.id}' repeats generation evidence ids"
            )
        unknown = set(generation_ids) - known_evidence_ids
        if unknown:
            raise ValueError(
                f"hypothesis '{hypothesis.id}' references unknown generation evidence ids: "
                f"{sorted(unknown)}"
            )
        if hypothesis.source == "text" and not generation_ids:
            raise ValueError(
                f"text-derived hypothesis '{hypothesis.id}' must declare generation evidence ids"
            )
    return hypothesis_space


def require_hypothesis_exposure_integrity(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    generation_view: HypothesisGenerationView,
) -> HypothesisSpace:
    """Reject hypothesis provenance that differs from system-recorded exposure."""

    visible_ids = generation_view.visible_evidence_ids
    validate_hypothesis_provenance(extraction, hypothesis_space, generation_view)
    for hypothesis in hypothesis_space.hypotheses:
        if hypothesis.generation_evidence_ids != visible_ids:
            raise ValueError(
                f"hypothesis '{hypothesis.id}' exposure differs from the system-recorded "
                "generation view"
            )
    return hypothesis_space


def require_generation_view_integrity(
    extraction: ExtractionResult,
    design: InferenceDesign,
    generation_view: HypothesisGenerationView,
    *,
    added_evidence_ids: set[str] | None = None,
    removed_evidence_ids: set[str] | None = None,
) -> HypothesisGenerationView:
    """Validate formulation-time exposure against its immutable extraction snapshot."""

    if generation_view.mode != design.mode:
        raise ValueError("generation view mode does not match the inference design")
    snapshot_ids = generation_view.extraction_evidence_ids
    snapshot_sources = generation_view.extraction_source_assignments
    if snapshot_ids is None or snapshot_sources is None:
        raise ValueError("generation view lacks a formulation-time extraction snapshot")

    added = set(added_evidence_ids or set())
    removed = set(removed_evidence_ids or set())
    current_ids = {item.id for item in extraction.evidence}
    reconstructed_ids = (current_ids - added) | removed
    if reconstructed_ids != set(snapshot_ids):
        raise ValueError(
            "generation-time evidence universe does not reconcile with the current "
            "extraction and refinement delta"
        )
    current_sources = {item.id: item.source_id for item in extraction.evidence}
    changed_sources = {
        evidence_id: (snapshot_sources[evidence_id], current_sources[evidence_id])
        for evidence_id in (set(snapshot_ids) & current_ids)
        if snapshot_sources[evidence_id] != current_sources[evidence_id]
    }
    if changed_sources:
        raise ValueError(
            "evidence source assignments changed after hypothesis generation: "
            f"{changed_sources}"
        )

    if design.mode == "theory_first":
        expected_visible_ids: list[str] = []
        expected_source_ids: list[str] = []
    elif design.mode == "discovery_evaluation_split":
        discovery_ids = set(design.discovery_source_ids)
        expected_visible_ids = [
            evidence_id
            for evidence_id in snapshot_ids
            if snapshot_sources[evidence_id] in discovery_ids
        ]
        expected_source_ids = list(design.discovery_source_ids)
    else:
        expected_visible_ids = list(snapshot_ids)
        expected_source_ids = sorted(
            {
                source_id
                for source_id in snapshot_sources.values()
                if source_id is not None
            }
        )
    if generation_view.visible_evidence_ids != expected_visible_ids:
        raise ValueError(
            "visible evidence does not match the formulation-time inference design"
        )
    if generation_view.visible_source_ids != expected_source_ids:
        raise ValueError(
            "visible source ids do not match the formulation-time inference design"
        )
    visible_sources = {
        item.id: item.source_id for item in generation_view.visible_evidence
    }
    mismatched_material = {
        evidence_id: (snapshot_sources[evidence_id], visible_sources[evidence_id])
        for evidence_id in expected_visible_ids
        if visible_sources.get(evidence_id) != snapshot_sources[evidence_id]
    }
    if mismatched_material:
        raise ValueError(
            "materialized generation evidence has invalid source lineage: "
            f"{mismatched_material}"
        )
    return generation_view


def refinement_evidence_delta(
    refinement: RefinementResult | None,
) -> tuple[set[str], set[str]]:
    """Return evidence IDs added and removed by a persisted refinement delta."""

    if refinement is None or not refinement.has_material_changes():
        return set(), set()
    return (
        {item.id for item in refinement.new_evidence},
        {
            item.item_id
            for item in refinement.spurious_extractions
            if item.item_type == "evidence"
        },
    )


def _hypothesis_response_model(
    *,
    forbidden_hypothesis_ids: set[str] | None = None,
) -> type[BaseModel]:
    """Build a strict producer schema whose provenance IDs come from this extraction."""

    forbidden_ids = forbidden_hypothesis_ids or set()

    def reject_flagged_id(value: str) -> str:
        if value in forbidden_ids:
            raise ValueError(
                f"flagged hypothesis id '{value}' must be merged, removed, or replaced "
                "under a new id"
            )
        return value

    prediction_model = create_model(
        "HypothesisPredictionResponse",
        __config__=ConfigDict(extra="forbid"),
        id=(str, Field(description="Unique prediction identifier")),
        description=(str, Field(description="Prospective observable implication")),
    )
    hypothesis_model = create_model(
        "HypothesisResponse",
        __config__=ConfigDict(extra="forbid"),
        __validators__={
            "reject_flagged_id": field_validator("id")(reject_flagged_id),
        },
        id=(str, Field(description="Unique hypothesis identifier")),
        description=(str, Field(description="Bounded whole-story causal explanation")),
        source=(Literal["text", "generated"], ...),
        generation_rationale=(str, Field(description="Why this rival entered the set")),
        theoretical_basis=(str, Field(description="Why the causal configuration is plausible")),
        causal_mechanism=(str, Field(description="The proposed causal process")),
        observable_predictions=(GenericAlias(list, prediction_model), ...),
    )
    return create_model(
        "HypothesisSpaceResponse",
        __config__=ConfigDict(extra="forbid"),
        research_question=(str, ...),
        hypotheses=(GenericAlias(list, hypothesis_model), ...),
    )


def build_hypothesis_generation_view(
    extraction: ExtractionResult,
    design: InferenceDesign,
) -> HypothesisGenerationView:
    """Project the exact evidence exposure allowed by a pre-analysis design."""

    if design.mode == "theory_first":
        visible_evidence = []
        visible_source_ids: list[str] = []
    elif design.mode == "discovery_evaluation_split":
        discovery_ids = set(design.discovery_source_ids)
        visible_evidence = [
            evidence.model_copy(deep=True)
            for evidence in extraction.evidence
            if evidence.source_id in discovery_ids
        ]
        visible_source_ids = list(design.discovery_source_ids)
    else:
        visible_evidence = [item.model_copy(deep=True) for item in extraction.evidence]
        visible_source_ids = sorted(
            {item.source_id for item in visible_evidence if item.source_id}
        )
    return HypothesisGenerationView(
        mode=design.mode,
        extraction_evidence_ids=[item.id for item in extraction.evidence],
        extraction_source_assignments={
            item.id: item.source_id for item in extraction.evidence
        },
        visible_source_ids=visible_source_ids,
        visible_evidence_ids=[item.id for item in visible_evidence],
        visible_evidence=visible_evidence,
    )


def _materialize_hypothesis_exposure(
    response: BaseModel,
    generation_view: HypothesisGenerationView,
    research_question: str | None,
) -> HypothesisSpace:
    """Overwrite model-authored provenance with the exposure actually serialized."""

    payload = response.model_dump()
    visible_ids = generation_view.visible_evidence_ids
    for hypothesis in payload.get("hypotheses", []):
        hypothesis["generation_evidence_ids"] = list(visible_ids)
        if generation_view.mode == "theory_first":
            hypothesis["source"] = "generated"
    space = HypothesisSpace.model_validate(payload)
    if research_question:
        space.research_question = research_question
    return space


def run_hypothesize(
    extraction: ExtractionResult,
    *,
    model: str | None = None,
    theories: str | None = None,
    research_question: str | None = None,
    source_packet_context: str | None = None,
    generation_view: HypothesisGenerationView | None = None,
    trace_id: str | None = None,
) -> HypothesisSpace:
    """Build hypothesis space from extraction results.

    Args:
        theories: Optional plain-text description of theoretical frameworks
            to use as seeds for theory-derived hypotheses.
        research_question: Optional researcher-pinned research question. When
            provided, the LLM does NOT choose the outcome to explain — it must
            generate hypotheses for THIS exact question, and the returned
            research_question is overwritten with it verbatim for reproducibility.
            When None, the LLM selects the outcome (less reproducible across runs).
        source_packet_context: Optional source-packet contract text. When present,
            use it as the source-scope and observability design for hypothesis
            generation without treating it as extracted evidence.
    """
    rq = research_question.strip() if research_question else None
    if generation_view is None:
        generation_view = build_hypothesis_generation_view(
            extraction,
            InferenceDesign(mode="exploratory_full_corpus"),
        )
    if rq:
        research_question_block = (
            "## Pinned research question (use VERBATIM)\n\n"
            "The analyst has fixed the research question. Do NOT invent or rephrase it. "
            "Set `research_question` to exactly the text below, and generate hypotheses that "
            "all explain THIS outcome via different causal paths:\n\n"
            f"{rq}"
        )
    else:
        research_question_block = ""

    if source_packet_context:
        source_packet_block = (
            "## Source-packet contract\n\n"
            "The analyst supplied this source packet before inference. Use it to "
            "preserve source-scope limits, rival interpretations, observability "
            "expectations, and pre-specified tests. Do NOT treat the packet metadata "
            "as evidence unless the extracted text contains the trace itself. Do NOT "
            "claim source coverage beyond this packet.\n\n"
            f"{source_packet_context.strip()}"
        )
    else:
        source_packet_block = ""

    if theories:
        theories_block = (
            "## User-provided theoretical frameworks\n\n"
            "Use every framework below as a search lens, but do NOT generate one "
            "hypothesis per framework. Merge lenses that describe complementary parts "
            "of one causal process, incorporate shared conditions into complete "
            "configurations, and omit any lens that cannot produce a distinguishable "
            "whole-story rival for this outcome.\n\n"
            f"{theories}"
        )
    else:
        theories_block = ""

    trace_id = default_trace_id(trace_id)
    visible_evidence = [
        {
            "id": item.id,
            "description": item.description,
            "source_quote": item.source_quote or item.source_text[:500],
            "source_span_id": item.source_span_id,
            "source_id": item.source_id,
            "source_group": item.source_group,
            "source_genre": item.source_genre,
            "evidence_type": item.evidence_type,
            "approximate_date": item.approximate_date,
            "trace_production_relevance": item.trace_production_relevance,
        }
        for item in generation_view.visible_evidence
    ]
    messages = render_prompt(
        PROMPTS_DIR / "pass2_hypothesize.yaml",
        extraction_json=json.dumps(visible_evidence, indent=2),
        inference_mode=generation_view.mode,
        theories_block=theories_block,
        research_question_block=research_question_block,
        source_packet_block=source_packet_block,
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    response = call_llm(
        messages[0]["content"],
        _hypothesis_response_model(),
        task="process_tracing.hypothesize",
        trace_id=trace_id,
        **kwargs,
    )
    space = _materialize_hypothesis_exposure(response, generation_view, rq)

    # Strip any leaked extraction-graph ids from the human-facing prose fields.
    for h in space.hypotheses:
        h.description = _strip_scaffold_ids(h.description)
        h.generation_rationale = _strip_scaffold_ids(h.generation_rationale)
        h.theoretical_basis = _strip_scaffold_ids(h.theoretical_basis)
        h.causal_mechanism = _strip_scaffold_ids(h.causal_mechanism)
        for p in h.observable_predictions:
            p.description = _strip_scaffold_ids(p.description)
    validate_hypothesis_provenance(extraction, space, generation_view)
    return require_hypothesis_exposure_integrity(extraction, space, generation_view)
