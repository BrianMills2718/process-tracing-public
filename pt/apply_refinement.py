"""Apply a RefinementResult delta to extraction and hypothesis data.

Pure Python, no LLM. Returns deep copies — originals are preserved for audit.
"""

from __future__ import annotations

from pt.schemas import (
    AddPredictionRefinement,
    CausalEdge,
    Evidence,
    ExtractionResult,
    HypothesisSpace,
    MergeSuggestionRefinement,
    ReframeHypothesisRefinement,
    RefinementResult,
    SharpenMechanismRefinement,
)


def apply_refinement(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    refinement: RefinementResult,
    *,
    verbose: bool = True,
) -> tuple[ExtractionResult, HypothesisSpace]:
    """Apply refinement delta, return updated (extraction, hypothesis_space).

    Application order:
    1. Remove spurious evidence items
    2. Remove spurious causal edges
    3. Add new evidence (validate no ID collisions)
    4. Apply reinterpretations (update evidence_type, optionally description)
    5. Add new causal edges
    6. Apply hypothesis refinements
    """
    ext = extraction.model_copy(deep=True)
    hs = hypothesis_space.model_copy(deep=True)

    # Build lookup for quick access
    ev_by_id = {e.id: e for e in ext.evidence}
    h_by_id = {h.id: h for h in hs.hypotheses}

    # 1. Remove spurious evidence (fail loud on unknown targets; report ACTUAL removals)
    spurious_ev_ids = {
        s.item_id for s in refinement.spurious_extractions if s.item_type == "evidence"
    }
    unknown_spurious_ev = spurious_ev_ids - {e.id for e in ext.evidence}
    if unknown_spurious_ev:
        raise ValueError(
            f"Refinement: spurious evidence ids not found: {sorted(unknown_spurious_ev)}"
        )
    if spurious_ev_ids:
        before = len(ext.evidence)
        ext.evidence = [e for e in ext.evidence if e.id not in spurious_ev_ids]
        edges_before = len(ext.causal_edges)
        retained_edges: list[CausalEdge] = []
        for edge in ext.causal_edges:
            if edge.source_id in spurious_ev_ids or edge.target_id in spurious_ev_ids:
                continue
            retained_support_ids = [
                evidence_id
                for evidence_id in edge.support_evidence_ids
                if evidence_id not in spurious_ev_ids
            ]
            lost_support = len(retained_support_ids) != len(edge.support_evidence_ids)
            has_direct_support = bool(
                edge.source_text_support or edge.support_source_span_id
            )
            if lost_support and not retained_support_ids and not has_direct_support:
                continue
            retained_edges.append(
                edge.model_copy(
                    update={"support_evidence_ids": retained_support_ids}
                )
                if lost_support
                else edge
            )
        ext.causal_edges = retained_edges
        if verbose:
            print(f"  Refinement: removed {before - len(ext.evidence)} spurious evidence items")
            removed_edges = edges_before - len(ext.causal_edges)
            if removed_edges:
                print(
                    "  Refinement: removed "
                    f"{removed_edges} causal edges incident to removed evidence"
                )

    # 2. Remove spurious causal edges (fail loud on unknown targets)
    spurious_edge_ids = {
        s.item_id for s in refinement.spurious_extractions if s.item_type == "causal_edge"
    }
    unknown_spurious_edge = spurious_edge_ids - {
        f"{e.source_id}->{e.target_id}" for e in ext.causal_edges
    }
    if unknown_spurious_edge:
        raise ValueError(
            f"Refinement: spurious causal-edge ids not found: {sorted(unknown_spurious_edge)}"
        )
    if spurious_edge_ids:
        before = len(ext.causal_edges)
        ext.causal_edges = [
            e for e in ext.causal_edges
            if f"{e.source_id}->{e.target_id}" not in spurious_edge_ids
        ]
        if verbose:
            print(f"  Refinement: removed {before - len(ext.causal_edges)} spurious causal edges")

    # 3. Add new evidence (validate no ID collisions)
    existing_ids = {e.id for e in ext.evidence}
    for ne in refinement.new_evidence:
        if ne.id in existing_ids:
            raise ValueError(f"New evidence ID '{ne.id}' collides with existing evidence")
        ext.evidence.append(Evidence(
            id=ne.id,
            description=ne.description,
            source_text=ne.source_text,
            source_id=ne.source_id,
            source_span_id=ne.source_span_id,
            source_quote=ne.source_quote,
            evidence_type=ne.evidence_type,
            approximate_date=ne.approximate_date,
            normalized_year=ne.normalized_year,
        ))
        existing_ids.add(ne.id)
    if refinement.new_evidence and verbose:
        print(f"  Refinement: added {len(refinement.new_evidence)} new evidence items")

    # 4. Apply reinterpretations
    # Rebuild lookup after removals/additions
    ev_by_id = {e.id: e for e in ext.evidence}
    for ri in refinement.reinterpreted_evidence:
        ev = ev_by_id.get(ri.evidence_id)
        if ev is None:
            # A target removed as spurious in this same delta is a legitimate
            # no-op; anything else is a dangling reference (e.g. a hallucinated
            # id) and must fail loud rather than be silently dropped.
            if ri.evidence_id in spurious_ev_ids:
                continue
            raise ValueError(
                f"Refinement: reinterpretation targets unknown evidence id '{ri.evidence_id}'"
            )
        ev.evidence_type = ri.new_type
        if ri.updated_description:
            ev.description = ri.updated_description
    if refinement.reinterpreted_evidence and verbose:
        print(f"  Refinement: reinterpreted {len(refinement.reinterpreted_evidence)} evidence items")

    # 5. Add new causal edges (validate endpoints are known nodes)
    valid_endpoints = (
        {e.id for e in ext.events}
        | {a.id for a in ext.actors}
        | {m.id for m in ext.mechanisms}
        | {e.id for e in ext.evidence}
        | {h.id for h in ext.hypotheses_in_text}
    )
    for nce in refinement.new_causal_edges:
        for endpoint in (nce.source_id, nce.target_id):
            if endpoint not in valid_endpoints:
                raise ValueError(
                    f"Refinement: new causal edge endpoint '{endpoint}' is not a known node"
                )
        ext.causal_edges.append(CausalEdge(
            source_id=nce.source_id,
            target_id=nce.target_id,
            relationship=nce.relationship,
            source_text_support=nce.source_text_support,
            support_source_id=nce.support_source_id,
            support_source_span_id=nce.support_source_span_id,
            support_quote=nce.support_quote,
        ))
    if refinement.new_causal_edges and verbose:
        print(f"  Refinement: added {len(refinement.new_causal_edges)} new causal edges")

    # 6. Apply hypothesis refinements. Advisory merge suggestions are not state
    # changes, so they may name a synthetic pair such as "h1_h4_merge_suggestion".
    # State-changing refinements still fail loud on unknown targets.
    for hr in refinement.hypothesis_refinements:
        if isinstance(hr, MergeSuggestionRefinement):
            if verbose:
                print(f"  Refinement: MERGE SUGGESTION for {hr.hypothesis_id} — {hr.description}")
                print(f"    (Not auto-applied. Review and merge manually if appropriate.)")
            continue

        h = h_by_id.get(hr.hypothesis_id)
        if h is None:
            # Hypotheses are never removed by a refinement delta, so a missing
            # target is always a dangling reference — fail loud.
            raise ValueError(
                f"Refinement: hypothesis refinement targets unknown hypothesis id '{hr.hypothesis_id}'"
            )

        if isinstance(hr, SharpenMechanismRefinement):
            h.causal_mechanism = hr.updated_causal_mechanism
            if verbose:
                print(f"  Refinement: sharpened mechanism for {hr.hypothesis_id}")

        elif isinstance(hr, AddPredictionRefinement):
            h.observable_predictions.extend(hr.new_predictions)
            if verbose:
                print(f"  Refinement: added {len(hr.new_predictions)} predictions to {hr.hypothesis_id}")

        elif isinstance(hr, ReframeHypothesisRefinement):
            h.causal_mechanism = hr.updated_causal_mechanism
            h.description = hr.updated_description
            if verbose:
                print(f"  Refinement: reframed {hr.hypothesis_id}")

        else:  # pragma: no cover - Pydantic's discriminated union owns this boundary.
            raise TypeError(f"Unsupported hypothesis refinement: {type(hr).__name__}")

    return (
        ExtractionResult.model_validate(ext.model_dump()),
        HypothesisSpace.model_validate(hs.model_dump()),
    )
