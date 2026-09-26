"""Pass 5: Analytical refinement — second reading of source text."""

from __future__ import annotations

import json
from types import GenericAlias
from typing import Any, ClassVar

from llm_client import render_prompt
from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

from pt.llm import call_llm
from pt.pass_extract import (
    QuoteAnchorResolutionError,
    _format_source_spans,
    _quote_anchor_failures,
    _source_span_map,
    repair_source_quote_anchors,
    resolve_source_quote_span_id,
)
from pt.schemas import (
    AbsenceResult,
    BayesianResult,
    EvidenceType,
    ExtractionResult,
    HypothesisRefinement,
    HypothesisSpace,
    MissingMechanism,
    NewCausalEdge,
    NewEvidence,
    ReinterpretedEvidence,
    RefinementResult,
    SpuriousExtraction,
    SynthesisResult,
)
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs


class _NewEvidenceSpanCandidateBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Unique evidence ID beginning with evi_ref_")
    description: str
    source_quote: str = Field(
        min_length=8,
        description=(
            "Distinctive exact quote copied from one enumerated source span that "
            "entails the new evidence description. Code resolves the span ID."
        ),
    )
    evidence_type: EvidenceType = "empirical"
    approximate_date: str | None = None
    rationale: str


class _NewCausalEdgeSpanCandidateBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    target_id: str
    relationship: str
    support_quote: str = Field(
        min_length=8,
        description=(
            "Distinctive exact quote copied from one enumerated source span that "
            "supports the edge direction and relationship. Code resolves the span ID."
        ),
    )


class _MissingMechanismSpanCandidateBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str
    source_quote: str = Field(
        min_length=8,
        description=(
            "Distinctive exact quote copied from one enumerated source span that "
            "supports the missing-mechanism claim. Code resolves the span ID."
        ),
    )
    relevant_hypotheses: list[str]


class _StrictReinterpretedEvidence(ReinterpretedEvidence):
    model_config = ConfigDict(extra="forbid")


class _StrictSpuriousExtraction(SpuriousExtraction):
    model_config = ConfigDict(extra="forbid")


class _RefinementResponseBase(RefinementResult):
    model_config = ConfigDict(extra="forbid")
    allowed_existing_endpoint_ids: ClassVar[frozenset[str]] = frozenset()
    source_span_texts: ClassVar[dict[str, str]] = {}
    admissible_source_span_ids: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _validate_new_graph_items(self) -> "_RefinementResponseBase":
        new_evidence_ids = [item.id for item in self.new_evidence]
        invalid_prefixes = sorted(
            item_id for item_id in new_evidence_ids if not item_id.startswith("evi_ref_")
        )
        if invalid_prefixes:
            raise ValueError(
                "new refinement evidence ids must begin with evi_ref_: "
                f"{invalid_prefixes}"
            )
        duplicates = sorted(
            {item_id for item_id in new_evidence_ids if new_evidence_ids.count(item_id) > 1}
        )
        if duplicates:
            raise ValueError(f"duplicate new refinement evidence ids: {duplicates}")

        valid_endpoints = self.allowed_existing_endpoint_ids | frozenset(new_evidence_ids)
        unknown_endpoints = sorted(
            {
                endpoint
                for edge in self.new_causal_edges
                for endpoint in (edge.source_id, edge.target_id)
                if endpoint not in valid_endpoints
            }
        )
        if unknown_endpoints:
            raise ValueError(
                "new refinement causal edges reference unknown endpoints: "
                f"{unknown_endpoints}"
            )
        self_loops = sorted(
            edge.source_id
            for edge in self.new_causal_edges
            if edge.source_id == edge.target_id
        )
        if self_loops:
            raise ValueError(
                f"new refinement causal edges cannot be self-loops: {self_loops}"
            )
        edge_keys = [
            (edge.source_id, edge.target_id, edge.relationship.strip())
            for edge in self.new_causal_edges
        ]
        duplicate_edges = sorted({key for key in edge_keys if edge_keys.count(key) > 1})
        if duplicate_edges:
            raise ValueError(f"duplicate new refinement causal edges: {duplicate_edges}")

        return self


def _refinement_response_model(
    source_spans: dict[str, str],
    source_packet_ids: list[str] | None,
    allowed_endpoint_ids: set[str],
    span_source_ids: dict[str, set[str]] | None = None,
) -> type[_RefinementResponseBase]:
    """Bind refinement quotes, provenance, and endpoints to accepted IDs."""

    if not source_spans:
        raise ValueError("refinement requires at least one source span")
    if source_packet_ids:
        if span_source_ids is None:
            raise ValueError(
                "source-packet refinement requires retained source-span attribution"
            )
        known_source_ids = set(source_packet_ids)
        mapped_source_ids = {
            source_id
            for allowed_ids in span_source_ids.values()
            for source_id in allowed_ids
        }
        unknown_source_ids = sorted(mapped_source_ids - known_source_ids)
        if unknown_source_ids:
            raise ValueError(
                "refinement source spans reference unknown packet source IDs: "
                f"{unknown_source_ids}"
            )
        admissible_span_ids = [
            span_id
            for span_id in source_spans
            if len(span_source_ids.get(span_id, set())) == 1
        ]
        if not admissible_span_ids:
            raise ValueError(
                "refinement has no unambiguously attributed packet source spans"
            )
    else:
        admissible_span_ids = list(source_spans)
    evidence_type = create_model(
        "NewEvidenceSpanCandidate",
        __base__=_NewEvidenceSpanCandidateBase,
    )
    edge_type = create_model(
        "NewCausalEdgeSpanCandidate",
        __base__=_NewCausalEdgeSpanCandidateBase,
    )
    mechanism_type = create_model(
        "MissingMechanismSpanCandidate",
        __base__=_MissingMechanismSpanCandidateBase,
    )
    response_model = create_model(
        "RefinementResponse",
        __base__=_RefinementResponseBase,
        new_evidence=(GenericAlias(list, evidence_type), Field(default_factory=list)),
        reinterpreted_evidence=(
            list[_StrictReinterpretedEvidence],
            Field(default_factory=list),
        ),
        new_causal_edges=(GenericAlias(list, edge_type), Field(default_factory=list)),
        spurious_extractions=(
            list[_StrictSpuriousExtraction],
            Field(default_factory=list),
        ),
        hypothesis_refinements=(
            list[HypothesisRefinement],
            Field(default_factory=list),
        ),
        missing_mechanisms=(GenericAlias(list, mechanism_type), Field(default_factory=list)),
    )
    response_model.allowed_existing_endpoint_ids = frozenset(allowed_endpoint_ids)
    response_model.source_span_texts = dict(source_spans)
    response_model.admissible_source_span_ids = frozenset(admissible_span_ids)
    return response_model


def _materialize_refinement(
    response: _RefinementResponseBase,
    source_spans: dict[str, str],
    span_source_ids: dict[str, set[str]] | None = None,
) -> RefinementResult:
    """Resolve model quotes and materialize exact source passages and IDs."""

    failures = _quote_anchor_failures(
        [
            *[
                (
                    f"new_evidence:{item.id}",
                    f"refinement evidence {item.id}",
                    item.description,
                    str(getattr(item, "source_quote")),
                )
                for item in response.new_evidence
            ],
            *[
                (
                    f"new_edge:{index}",
                    f"refinement edge {item.source_id}->{item.target_id}",
                    item.relationship,
                    str(getattr(item, "support_quote")),
                )
                for index, item in enumerate(response.new_causal_edges, start=1)
            ],
            *[
                (
                    f"missing_mechanism:{index}",
                    f"refinement missing mechanism {index}",
                    item.description,
                    str(getattr(item, "source_quote")),
                )
                for index, item in enumerate(response.missing_mechanisms, start=1)
            ],
        ],
        source_spans,
        response.admissible_source_span_ids,
    )
    if failures:
        raise QuoteAnchorResolutionError(failures)

    payload = response.model_dump()
    payload["new_evidence"] = []
    for evidence_candidate in response.new_evidence:
        values = evidence_candidate.model_dump()
        source_quote = str(getattr(evidence_candidate, "source_quote"))
        span_id = resolve_source_quote_span_id(
            source_quote,
            source_spans,
            response.admissible_source_span_ids,
            item_label=f"refinement evidence {evidence_candidate.id}",
        )
        values["source_span_id"] = span_id
        values["source_text"] = source_spans[span_id]
        allowed_source_ids = (span_source_ids or {}).get(span_id, set())
        values["source_id"] = (
            next(iter(allowed_source_ids)) if len(allowed_source_ids) == 1 else None
        )
        payload["new_evidence"].append(values)

    payload["new_causal_edges"] = []
    for edge_candidate in response.new_causal_edges:
        values = edge_candidate.model_dump()
        support_quote = str(getattr(edge_candidate, "support_quote"))
        span_id = resolve_source_quote_span_id(
            support_quote,
            source_spans,
            response.admissible_source_span_ids,
            item_label=(
                f"refinement edge {edge_candidate.source_id}->{edge_candidate.target_id}"
            ),
        )
        values["support_source_span_id"] = span_id
        values["source_text_support"] = source_spans[span_id]
        allowed_source_ids = (span_source_ids or {}).get(span_id, set())
        values["support_source_id"] = (
            next(iter(allowed_source_ids)) if len(allowed_source_ids) == 1 else None
        )
        payload["new_causal_edges"].append(values)

    payload["missing_mechanisms"] = []
    for mechanism_candidate in response.missing_mechanisms:
        values = mechanism_candidate.model_dump()
        source_quote = str(getattr(mechanism_candidate, "source_quote"))
        span_id = resolve_source_quote_span_id(
            source_quote,
            source_spans,
            response.admissible_source_span_ids,
            item_label="refinement missing mechanism",
        )
        values["source_span_id"] = span_id
        values["source_text_support"] = source_spans[span_id]
        allowed_source_ids = (span_source_ids or {}).get(span_id, set())
        values["source_id"] = (
            next(iter(allowed_source_ids)) if len(allowed_source_ids) == 1 else None
        )
        payload["missing_mechanisms"].append(values)
    return RefinementResult.model_validate(payload)


def _build_bayesian_summary(
    bayesian: BayesianResult,
    hypothesis_space: HypothesisSpace,
    extraction: ExtractionResult,
) -> str:
    """Build a condensed Bayesian summary (~1.5K tokens) for the refinement prompt.

    Includes: posteriors, rankings, robustness, top drivers, evidence balance,
    and sensitivity ranges. Avoids sending the full 34K-token TestingResult.
    """
    h_map = {h.id: h for h in hypothesis_space.hypotheses}
    ev_map = {e.id: e for e in extraction.evidence}

    entries = []
    for p in bayesian.posteriors:
        h = h_map.get(p.hypothesis_id)
        h_desc = h.description[:80] if h else p.hypothesis_id

        # Count supporting vs opposing evidence
        n_supporting = sum(1 for u in p.updates if u.likelihood_ratio > 1.1)
        n_opposing = sum(1 for u in p.updates if u.likelihood_ratio < 0.9)

        # Top drivers with descriptions
        drivers = []
        for did in p.top_drivers[:3]:
            ev = ev_map.get(did)
            lr_val = next((u.likelihood_ratio for u in p.updates if u.evidence_id == did), None)
            desc = ev.description[:60] if ev else did
            lr_str = f" (LR={lr_val:.2f})" if lr_val is not None else ""
            drivers.append(f"{did}: {desc}{lr_str}")

        # Sensitivity
        sens = next((s for s in bayesian.sensitivity if s.hypothesis_id == p.hypothesis_id), None)
        sens_str = ""
        if sens:
            sens_str = (
                f"sensitivity=[{sens.posterior_low:.3f}, {sens.posterior_high:.3f}], "
                f"rank_stable={sens.rank_stable}"
            )

        entry = {
            "hypothesis_id": p.hypothesis_id,
            "description": h_desc,
            "prior": round(p.prior, 3),
            "posterior": round(p.final_posterior, 3),
            "robustness": p.robustness,
            "n_supporting": n_supporting,
            "n_opposing": n_opposing,
            "top_drivers": drivers,
        }
        if sens_str:
            entry["sensitivity"] = sens_str

        entries.append(entry)

    return json.dumps(
        {"ranking": bayesian.ranking, "posteriors": entries},
        indent=2,
    )


def _build_causal_edge_endpoint_inventory(extraction: ExtractionResult) -> str:
    """List valid existing endpoint ids for Pass 5 causal-edge additions."""

    rows: list[str] = []
    for actor in extraction.actors:
        rows.append(f"- {actor.id} (actor): {actor.name}")
    for event in extraction.events:
        date = f", date={event.date}" if event.date else ""
        rows.append(f"- {event.id} (event{date}): {event.description}")
    for mechanism in extraction.mechanisms:
        rows.append(f"- {mechanism.id} (mechanism): {mechanism.description}")
    for evidence in extraction.evidence:
        rows.append(f"- {evidence.id} (evidence): {evidence.description}")
    return "\n".join(rows) if rows else "- No existing causal-edge endpoints."


def _causal_edge_endpoint_ids(extraction: ExtractionResult) -> set[str]:
    """Return accepted causal/process node IDs available to refinement."""

    return {
        *[actor.id for actor in extraction.actors],
        *[event.id for event in extraction.events],
        *[mechanism.id for mechanism in extraction.mechanisms],
        *[evidence.id for evidence in extraction.evidence],
    }


def run_refine(
    text: str,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    bayesian: BayesianResult,
    absence: AbsenceResult,
    synthesis: SynthesisResult,
    *,
    model: str | None = None,
    repair_model: str | None = None,
    source_packet_ids: list[str] | None = None,
    trace_id: str | None = None,
) -> RefinementResult:
    """Re-read source text with full first-pass context, return structured delta."""
    trace_id = default_trace_id(trace_id)
    kwargs: dict[str, Any] = optional_model_kwargs(model)

    source_spans = (
        {span.id: span.source_text for span in extraction.source_spans}
        if extraction.source_spans
        else _source_span_map(text, 0)
    )
    span_source_ids = (
        {span.id: set(span.allowed_source_ids) for span in extraction.source_spans}
        if extraction.source_spans and source_packet_ids
        else None
    )
    bayesian_summary = _build_bayesian_summary(bayesian, hypothesis_space, extraction)
    causal_edge_endpoint_inventory = _build_causal_edge_endpoint_inventory(extraction)
    response_model = _refinement_response_model(
        source_spans,
        source_packet_ids,
        _causal_edge_endpoint_ids(extraction),
        span_source_ids,
    )

    messages = render_prompt(
        PROMPTS_DIR / "pass5_refine.yaml",
        source_text=_format_source_spans(source_spans),
        source_packet_ids=(
            ", ".join(source_packet_ids)
            if source_packet_ids
            else "None; set source provenance fields to null."
        ),
        extraction_json=json.dumps(
            extraction.model_dump(
                exclude={"source_spans", "source_anchor_exclusions"}
            ),
            indent=2,
        ),
        hypotheses_json=json.dumps(hypothesis_space.model_dump(), indent=2),
        causal_edge_endpoint_inventory=causal_edge_endpoint_inventory,
        bayesian_summary=bayesian_summary,
        absence_json=json.dumps(absence.model_dump(), indent=2),
        synthesis_json=json.dumps(synthesis.model_dump(), indent=2),
    )
    response = call_llm(
        messages[0]["content"],
        response_model,
        task="process_tracing.refine",
        trace_id=trace_id,
        **kwargs,
    )
    validated = response_model.model_validate(response.model_dump())
    try:
        return _materialize_refinement(validated, source_spans, span_source_ids)
    except QuoteAnchorResolutionError as exc:
        repaired_anchors = repair_source_quote_anchors(
            exc.failures,
            source_spans,
            validated.admissible_source_span_ids,
            model=repair_model or model,
            trace_id=f"{trace_id}-grounding-repair-1",
        )
        for evidence_item in validated.new_evidence:
            evidence_item.source_quote = repaired_anchors.get(
                f"new_evidence:{evidence_item.id}",
                str(getattr(evidence_item, "source_quote")),
            )
        for index, edge_item in enumerate(validated.new_causal_edges, start=1):
            edge_item.support_quote = repaired_anchors.get(
                f"new_edge:{index}", str(getattr(edge_item, "support_quote"))
            )
        for index, mechanism_item in enumerate(
            validated.missing_mechanisms, start=1
        ):
            mechanism_item.source_quote = repaired_anchors.get(
                f"missing_mechanism:{index}",
                str(getattr(mechanism_item, "source_quote")),
            )
        return _materialize_refinement(validated, source_spans, span_source_ids)
