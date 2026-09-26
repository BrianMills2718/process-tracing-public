"""Deterministic checks for source-span and packet-source lineage."""

from __future__ import annotations

from pt.pass_extract import verbatim_quote_in_span
from pt.schemas import ExtractionResult, RefinementResult


def source_span_lineage_issues(
    extraction: ExtractionResult,
    refinement: RefinementResult | None = None,
    *,
    require_catalog: bool = False,
    require_packet_attribution: bool = False,
) -> list[str]:
    """Return independently auditable source-span lineage failures."""

    if not extraction.source_spans:
        return ["source span catalog is missing"] if require_catalog else []

    issues: list[str] = []
    span_by_id = {span.id: span for span in extraction.source_spans}
    anchored_items: list[
        tuple[str, str | None, str | None, str | None, str | None]
    ] = [
        *[
            (
                item.id,
                item.source_span_id,
                item.source_text,
                item.source_id,
                item.source_quote,
            )
            for item in extraction.evidence
        ],
        *[
            (
                item.id,
                item.source_span_id,
                item.source_text,
                item.source_id,
                item.source_quote,
            )
            for item in extraction.hypotheses_in_text
        ],
    ]
    evidence_ids = {item.id for item in extraction.evidence}
    for edge in extraction.causal_edges:
        edge_id = f"{edge.source_id}->{edge.target_id}"
        duplicate_support_ids = sorted(
            {
                evidence_id
                for evidence_id in edge.support_evidence_ids
                if edge.support_evidence_ids.count(evidence_id) > 1
            }
        )
        if duplicate_support_ids:
            issues.append(
                f"causal edge {edge_id} repeats support evidence ids "
                f"{duplicate_support_ids}"
            )
        unknown_support_ids = sorted(set(edge.support_evidence_ids) - evidence_ids)
        if unknown_support_ids:
            issues.append(
                f"causal edge {edge_id} references unknown support evidence ids "
                f"{unknown_support_ids}"
            )

        has_direct_span = bool(edge.support_source_span_id or edge.source_text_support)
        if not edge.support_evidence_ids and not has_direct_span:
            issues.append(f"causal edge {edge_id} lacks source-grounded support")
        if has_direct_span:
            anchored_items.append(
                (
                    edge_id,
                    edge.support_source_span_id,
                    edge.source_text_support,
                    edge.support_source_id,
                    edge.support_quote,
                )
            )
    if refinement is not None:
        anchored_items.extend(
            (
                item.id,
                item.source_span_id,
                item.source_text,
                item.source_id,
                item.source_quote,
            )
            for item in refinement.new_evidence
        )
        anchored_items.extend(
            (
                f"{item.source_id}->{item.target_id}",
                item.support_source_span_id,
                item.source_text_support,
                item.support_source_id,
                item.support_quote,
            )
            for item in refinement.new_causal_edges
        )
        anchored_items.extend(
            (
                f"missing_mechanism_{index}",
                item.source_span_id,
                item.source_text_support,
                item.source_id,
                item.source_quote,
            )
            for index, item in enumerate(refinement.missing_mechanisms, start=1)
        )

    admissible_span_ids = {
        span.id
        for span in extraction.source_spans
        if not require_packet_attribution or len(span.allowed_source_ids) == 1
    }
    source_span_texts = {
        span.id: span.source_text for span in extraction.source_spans
    }
    for item_id, span_id, source_text, source_id, source_quote in anchored_items:
        if not span_id:
            issues.append(f"{item_id} lacks source_span_id")
            continue
        span = span_by_id.get(span_id)
        if span is None:
            issues.append(f"{item_id} references unknown source span {span_id}")
            continue
        if source_text != span.source_text:
            issues.append(f"{item_id} text does not match source span {span_id}")
        if not source_quote:
            issues.append(f"{item_id} lacks source_quote anchor")
        elif span_id not in admissible_span_ids:
            issues.append(
                f"{item_id} records source span {span_id}, which is not admissible"
            )
        else:
            # Plan 049: span identity is selected structurally by the producer,
            # so the quote must occur inside the recorded span. It need not be
            # globally unique (repeated boilerplate may appear in many spans).
            if verbatim_quote_in_span(source_quote, source_span_texts[span_id]) is None:
                issues.append(
                    f"{item_id} source_quote does not occur in recorded source "
                    f"span {span_id}"
                )
        if require_packet_attribution and source_id not in span.allowed_source_ids:
            issues.append(
                f"{item_id} source_id {source_id!r} is not allowed for source span "
                f"{span_id}"
            )
    return issues
