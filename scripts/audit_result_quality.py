"""Score structural process-tracing contract coverage and claim readiness."""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pt.comparative_conclusion import comparative_conclusion
from pt.schemas import ProcessTracingResult
from pt.diagnostic_strength import (
    diagnostic_strength_stats,
    favorable_diagnostic_strength_stats,
    strong_support_blockers,
)
from pt.temporal import focal_year as _shared_focal_year
from pt.temporal import normalized_year as _normalized_year
from pt.temporal import temporal_bucket
from pt.verdict_calibration import calibrate_synthesis_verdicts


def _focal_year(result: ProcessTracingResult, override: int | None = None) -> int | None:
    return _shared_focal_year(result, override)


def _grade(score: float) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _report_has(report_html: str, *phrases: str) -> bool:
    lower = " ".join(report_html.lower().split())
    return all(" ".join(p.lower().split()) in lower for p in phrases)


def _methodology_integrity(
    result: ProcessTracingResult,
    report_html: str,
) -> dict[str, Any]:
    """Check inferential contracts; this is not an independent argument-quality grade."""
    from pt.pass_hypothesize import (
        refinement_evidence_delta,
        require_generation_view_integrity,
        require_hypothesis_exposure_integrity,
        validate_hypothesis_provenance,
    )
    from pt.pass_discriminator_audit import require_discriminator_audit_integrity
    from pt.pass_mechanism import require_mechanism_trace_integrity
    from pt.pass_mechanism_audit import require_mechanism_audit_integrity
    from pt.pass_partition import partition_blockers
    from pt.pass_test import (
        require_evidence_exclusion_integrity,
        require_prediction_lineage_integrity,
    )
    from pt.source_lineage import source_span_lineage_issues

    issues: list[str] = []
    recommendations: list[str] = []

    partition_ok = False
    partition_lineage_ok = False
    audit = result.partition_audit
    resolution = result.partition_resolution
    if audit is None or resolution is None:
        issues.append("missing partition audit or resolution")
    elif resolution.status != "accepted" or not resolution.attempts:
        issues.append(f"partition resolution is not accepted: {resolution.status}")
    elif resolution.final_audit.model_dump() != audit.model_dump():
        issues.append("partition resolution final audit does not match result partition audit")
    else:
        blockers = partition_blockers(result.hypothesis_space, audit)
        if blockers:
            issues.extend(f"partition blocker: {blocker}" for blocker in blockers)
        else:
            partition_ok = True
        missing_snapshots = [
            attempt.attempt
            for attempt in resolution.attempts
            if attempt.hypothesis_space is None
        ]
        if missing_snapshots:
            issues.append(
                "partition attempts lack candidate snapshots: "
                + ", ".join(str(attempt) for attempt in missing_snapshots)
            )
        elif resolution.attempts[-1].hypothesis_space != result.hypothesis_space:
            issues.append("final partition snapshot does not match result hypothesis space")
        else:
            inconsistent_attempts: list[int] = []
            for attempt in resolution.attempts:
                expected = partition_blockers(attempt.hypothesis_space, attempt.audit)
                if expected != attempt.audit.decision_blockers:
                    inconsistent_attempts.append(attempt.attempt)
            if inconsistent_attempts:
                issues.append(
                    "partition attempt blockers are inconsistent with their snapshots: "
                    + ", ".join(str(attempt) for attempt in inconsistent_attempts)
                )
            else:
                partition_lineage_ok = True
    if not partition_ok:
        recommendations.append(
            "Run the bounded partition audit/repair loop and require an accepted, complete "
            "final audit before Pass 3."
        )
    if not partition_lineage_ok:
        recommendations.append(
            "Persist the exact candidate hypothesis space beside every initial, repair, "
            "and refinement partition audit."
        )

    hypothesis_provenance_ok = True
    try:
        validate_hypothesis_provenance(
            result.extraction,
            result.hypothesis_space,
            result.hypothesis_generation_view,
        )
    except ValueError as exc:
        hypothesis_provenance_ok = False
        issues.append(f"hypothesis provenance invalid: {exc}")
        recommendations.append(
            "Declare direct generation evidence for every text-derived hypothesis and a "
            "nonblank rationale for every rival."
        )

    inference_exposure_ok = hypothesis_provenance_ok
    if (
        result.inference_design is None
        or result.hypothesis_generation_view is None
        or result.inference_status == "legacy_unclassified"
    ):
        inference_exposure_ok = False
        issues.append("missing valid inference design or hypothesis-generation exposure")
        recommendations.append(
            "Rerun from source with a typed theory-first, discovery/evaluation split, "
            "or explicitly exploratory full-corpus inference design."
        )
    else:
        try:
            added_ids, removed_ids = refinement_evidence_delta(result.refinement)
            require_generation_view_integrity(
                result.extraction,
                result.inference_design,
                result.hypothesis_generation_view,
                added_evidence_ids=added_ids,
                removed_evidence_ids=removed_ids,
            )
            require_hypothesis_exposure_integrity(
                result.extraction,
                result.hypothesis_space,
                result.hypothesis_generation_view,
            )
            expected_status = {
                "theory_first": "confirmatory_eligible_theory_first",
                "discovery_evaluation_split": (
                    "confirmatory_eligible_discovery_evaluation_split"
                ),
                "exploratory_full_corpus": "exploratory_post_selection",
            }[result.inference_design.mode]
            if (
                result.inference_design.mode == "theory_first"
                and result.inference_design.theory_material_sha256 is None
            ):
                raise ValueError(
                    "theory-first result lacks a system-bound theory-material hash"
                )
            material_refinement = (
                result.refinement_status == "applied"
                and result.refinement is not None
                and result.refinement.has_material_changes()
            )
            if material_refinement:
                expected_status = "exploratory_post_selection"
                expected_post_selection = [
                    item.id for item in result.extraction.evidence
                ]
                if result.post_selection_evidence_ids != expected_post_selection:
                    raise ValueError(
                        "material same-corpus refinement must record every final evidence id "
                        "as post-selection exposure"
                    )
            elif result.post_selection_evidence_ids:
                raise ValueError(
                    "post-selection evidence is recorded without a material refinement"
                )
            if result.inference_status != expected_status:
                raise ValueError(
                    f"inference status must be {expected_status}, got "
                    f"{result.inference_status}"
                )
        except ValueError as exc:
            inference_exposure_ok = False
            issues.append(f"inference exposure invalid: {exc}")
            recommendations.append(
                "Bind support claims to the exact system-recorded Pass 2 exposure and "
                "neutralize every item exposed during material same-corpus refinement."
            )

    prior_ok = result.prior_specification is not None
    if result.prior_specification is None:
        issues.append("missing typed prior specification")
        recommendations.append(
            "Store a typed prior specification, including a provenance-free uniform default."
        )
    else:
        try:
            result.prior_specification.validate_for(
                [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses],
                [evidence.id for evidence in result.extraction.evidence],
            )
        except ValueError as exc:
            prior_ok = False
            issues.append(f"prior specification invalid: {exc}")
            recommendations.append(
                "Make prior weights complete for the accepted rival set and resolve all "
                "unknown evidentiary inputs."
            )

    exclusions_ok = prior_ok and inference_exposure_ok
    if exclusions_ok:
        try:
            require_evidence_exclusion_integrity(
                result.testing,
                result.hypothesis_space,
                result.prior_specification.evidence_ids,
                result.post_selection_evidence_ids,
                {item.id for item in result.extraction.evidence},
            )
        except ValueError as exc:
            exclusions_ok = False
            issues.append(f"evidence exclusion integrity invalid: {exc}")
            recommendations.append(
                "Keep formulation/prior evidence visible but enforce a complete 1:1 vector, "
                "zero relevance, and exclusion from dependence clusters."
            )
    elif not exclusions_ok:
        issues.append("evidence exclusion integrity cannot be verified without valid provenance")

    prediction_lineage_ok = partition_ok
    if prediction_lineage_ok and audit is not None:
        try:
            require_prediction_lineage_integrity(
                result.testing,
                result.hypothesis_space,
                audit,
                excluded_evidence_ids={
                    exclusion.evidence_id
                    for exclusion in result.testing.evidence_exclusions
                },
            )
        except ValueError as exc:
            prediction_lineage_ok = False
            issues.append(f"prediction lineage invalid: {exc}")
    if not prediction_lineage_ok:
        recommendations.append(
            "Name concrete opposed prediction IDs for every rival pair and require each "
            ">=2x likelihood split to carry an aligned direct evidence-to-prediction link."
        )

    discriminator_audit_ok = prediction_lineage_ok
    if discriminator_audit_ok and audit is not None:
        try:
            require_discriminator_audit_integrity(
                result.discriminator_audit_resolution,
                result.extraction,
                result.hypothesis_space,
                audit,
                result.testing,
            )
        except ValueError as exc:
            discriminator_audit_ok = False
            issues.append(f"independent discriminator audit invalid: {exc}")
    if not discriminator_audit_ok:
        recommendations.append(
            "Run an independent exact-quote semantic audit over every >=2x candidate, "
            "re-elicit rejected Pass 3 rows within bounds, and bind acceptance to the "
            "exact testing hash before Bayesian updating."
        )

    hierarchy = result.testing.dependence_model
    if hierarchy is not None:
        dependence_lineage_ok = (
            [item.level for item in result.bayesian.dependence_summary]
            == hierarchy.level_order
            and all(bool(group.reason.strip()) for group in hierarchy.groups)
            and all(
                item.output_effective_count <= item.input_effective_count + 1e-9
                for item in result.bayesian.dependence_summary
            )
        )
    else:
        dependence_lineage_ok = all(
            cluster.lineage_type is not None and bool(cluster.reason.strip())
            for cluster in result.testing.dependence_clusters
        )
    if not dependence_lineage_ok:
        issues.append("dependence hierarchy or legacy cluster lineage is incomplete")
        recommendations.append(
            "Persist ordered claim/event/source/author groups, substantive reasons, and a monotonic per-level effective-count summary."
        )

    mechanism_trace_ok = hierarchy is None and result.mechanism_trace is None
    if result.mechanism_trace is not None:
        try:
            require_mechanism_trace_integrity(
                result.mechanism_trace,
                result.extraction,
                result.hypothesis_space,
            )
            mechanism_trace_ok = True
        except ValueError as exc:
            mechanism_trace_ok = False
            issues.append(f"temporal mechanism trace invalid: {exc}")
    elif hierarchy is not None:
        mechanism_trace_ok = False
        issues.append("fresh hierarchical result lacks a temporal mechanism trace")
    if not mechanism_trace_ok:
        recommendations.append(
            "Rerun the mechanism pass and require connected forward stages, grounded edge statuses, complete rival coverage, and missing tests for unresolved links."
        )
    mechanism_audit_ok = hierarchy is None and result.mechanism_trace is None
    if result.mechanism_trace is not None:
        try:
            require_mechanism_audit_integrity(
                result.mechanism_audit_resolution,
                result.mechanism_trace,
                result.extraction,
                result.hypothesis_space,
            )
            mechanism_audit_ok = True
        except ValueError as exc:
            mechanism_audit_ok = False
            issues.append(f"independent mechanism audit invalid: {exc}")
            recommendations.append(
                "Run the independent stage/edge critic, apply only conservative "
                "corrections, retain exact candidate bytes and reviewer lineage, "
                "and require deterministic reconstruction of the final DAG."
            )

    span_issues = source_span_lineage_issues(
        result.extraction,
        result.refinement,
        require_catalog=True,
        require_packet_attribution=result.source_packet is not None,
    )
    source_lineage_ok = not span_issues
    if span_issues:
        issues.append("source span lineage is incomplete: " + "; ".join(span_issues))
        recommendations.append(
            "Retain the system-generated source-span catalog and bind every grounded "
            "claim to a catalog passage and its deterministically allowed packet source."
        )
    if result.source_packet is not None:
        coverage = result.source_coverage
        known_source_ids = {
            item.source_id for item in coverage.items
        } if coverage is not None else set()
        missing_source_ids = [
            evidence.id for evidence in result.extraction.evidence if not evidence.source_id
        ]
        unknown_source_ids = [
            evidence.id
            for evidence in result.extraction.evidence
            if evidence.source_id and evidence.source_id not in known_source_ids
        ]
        source_lineage_ok = source_lineage_ok and bool(coverage) and not (
            missing_source_ids
            or unknown_source_ids
            or coverage.unassigned_evidence_ids
        )
        if not source_lineage_ok:
            issues.append(
                "source-packet evidence lineage is incomplete: "
                f"missing={missing_source_ids}, unknown={unknown_source_ids}, "
                f"unassigned={coverage.unassigned_evidence_ids if coverage else [evidence.id for evidence in result.extraction.evidence]}"
            )
            recommendations.append(
                "Assign every evidence item to a typed packet source ID permitted by its "
                "immutable source-span marker context."
            )

    refinement_transition_ok = (
        (
            result.refinement_status == "not_requested"
            and result.refinement is None
            and not result.is_refined
        )
        or (
            result.refinement_status == "no_changes"
            and result.refinement is not None
            and not result.refinement.has_material_changes()
            and not result.is_refined
        )
        or (
            result.refinement_status == "applied"
            and result.refinement is not None
            and result.refinement.has_material_changes()
            and result.is_refined
        )
    )
    if not refinement_transition_ok:
        issues.append("refinement status is inconsistent with its typed delta")
        recommendations.append(
            "Use not_requested/no_changes/applied consistently and never mark advisory-only "
            "refinement as an inferential transition."
        )

    refinement_lineage_ok = refinement_transition_ok
    if (
        refinement_lineage_ok
        and result.refinement_status == "applied"
        and result.refinement is not None
    ):
        changed_ids = {
            item.hypothesis_id
            for item in result.refinement.hypothesis_refinements
            if item.refinement_type != "merge_suggestion"
        }
        if changed_ids:
            refined_attempt = next(
                (
                    attempt
                    for attempt in (resolution.attempts if resolution is not None else [])
                    if attempt.action == "refinement_reaudit"
                ),
                None,
            )
            refined_ids = {
                hypothesis.id
                for hypothesis in refined_attempt.hypothesis_space.hypotheses
            } if refined_attempt and refined_attempt.hypothesis_space else set()
            if not changed_ids.issubset(refined_ids):
                refinement_lineage_ok = False
                issues.append(
                    "refinement targets cannot be located in the re-audited candidate snapshot"
                )
                recommendations.append(
                    "Preserve the post-delta, pre-repair hypothesis snapshot so each refinement "
                    "target remains reconstructable."
                )

    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else None
    )
    top_sensitivity = next(
        (
            item
            for item in result.bayesian.sensitivity
            if item.hypothesis_id == top_id
        ),
        None,
    )
    expected_rank_stability = (
        "not_assessed"
        if top_sensitivity is None
        else "stable"
        if top_sensitivity.rank_stable
        else "unstable"
    )
    verdict_calibration_issues = _verdict_calibration_issues(result)
    rank_stability_ok = result.synthesis.rank_stability == expected_rank_stability
    synthesis_calibration_ok = rank_stability_ok and not verdict_calibration_issues
    if not rank_stability_ok:
        issues.append(
            "synthesis rank-stability contract conflicts with deterministic sensitivity: "
            f"expected {expected_rank_stability}, got {result.synthesis.rank_stability}"
        )
        recommendations.append(
            "Regenerate synthesis with the deterministic leading-rank stability supplied as "
            "a required structured value."
        )
    if verdict_calibration_issues:
        issues.extend(
            f"synthesis verdict calibration: {issue}"
            for issue in verdict_calibration_issues
        )
        recommendations.append(
            "Run deterministic verdict calibration after synthesis and persist only labels "
            "that satisfy the hypothesis-specific support and robustness contract."
        )

    report_provenance_visible = _report_has(
        report_html,
        "inference provenance",
        "inference design",
        "evidence excluded from updating",
        "prediction lineage",
        "independent discriminator audit",
    )
    unique_rank_visible = bool(
        re.search(r"rank 1\s*[·&middot;]+\s*comparative support\s+\d+%", report_html.lower())
    )
    explicit_tie_visible = bool(
        re.search(
            r"no unique leading hypothesis.*tied at comparative support\s+\d+%",
            " ".join(report_html.lower().split()),
        )
    )
    numerical_headline_withheld = _report_has(
        report_html,
        'data-numerical-headline="withheld"',
        "numerical conclusion withheld from the MVP headline",
        "advanced diagnostics remain inspectable below",
    )
    rank_status_visible = unique_rank_visible or explicit_tie_visible or numerical_headline_withheld
    causal_contract_visible = hierarchy is None or (
        _report_has(report_html, "temporal mechanism dag")
        and _report_has(report_html, "claim, event, source, and author dependence")
        and _report_has(report_html, "independent stage and edge audit")
    )
    report_integrity_ok = (
        report_provenance_visible and rank_status_visible and causal_contract_visible
    )
    if not report_integrity_ok:
        issues.append(
            "report does not foreground the numerical-presentation status or expose inference provenance"
        )
        recommendations.append(
            "Show either the unique-rank/tie readout or an explicit numerical-headline "
            "withholding notice, plus sensitivity, prior provenance, and evidence exclusions."
        )

    checks = {
        "partition_accepted": (partition_ok, 2),
        "partition_lineage": (partition_lineage_ok, 1),
        "prediction_lineage": (prediction_lineage_ok, 1),
        "independent_discriminator_audit": (discriminator_audit_ok, 2),
        "inference_exposure": (inference_exposure_ok, 1),
        "prior_provenance": (prior_ok, 1),
        "evidence_exclusions": (exclusions_ok, 1),
        "source_lineage": (source_lineage_ok, 1),
        "dependence_lineage": (dependence_lineage_ok, 1),
        "independent_mechanism_audit": (mechanism_audit_ok, 1),
        "refinement_transition": (refinement_lineage_ok, 1),
        "synthesis_calibration": (synthesis_calibration_ok, 1),
        "report_integrity_visible": (report_integrity_ok, 1),
    }
    methodology_max = 15
    configured_max = sum(weight for _, weight in checks.values())
    if configured_max != methodology_max:
        raise AssertionError(
            "methodology integrity weights must sum to "
            f"{methodology_max}, got {configured_max}"
        )
    points = sum(weight for ok, weight in checks.values() if ok)
    core_ok = (
        partition_ok
        and partition_lineage_ok
        and prediction_lineage_ok
        and discriminator_audit_ok
        and hypothesis_provenance_ok
        and inference_exposure_ok
        and prior_ok
        and exclusions_ok
        and source_lineage_ok
        and dependence_lineage_ok
        and mechanism_trace_ok
        and mechanism_audit_ok
        and refinement_lineage_ok
        and synthesis_calibration_ok
    )
    return {
        "points": points,
        "max": methodology_max,
        "ok": not issues,
        "core_ok": core_ok,
        "hypothesis_provenance": hypothesis_provenance_ok,
        "mechanism_trace": mechanism_trace_ok,
        "mechanism_audit": mechanism_audit_ok,
        **{name: ok for name, (ok, _) in checks.items()},
        "issues": issues,
        "recommendations": list(dict.fromkeys(recommendations)),
    }


def _verdict_calibration_issues(result: ProcessTracingResult) -> list[str]:
    calibrated = calibrate_synthesis_verdicts(
        result.synthesis,
        result.bayesian,
        result.testing,
        result.extraction,
        result.partition_audit,
    )
    expected_by_id = {
        verdict.hypothesis_id: verdict for verdict in calibrated.verdicts
    }
    issues: list[str] = []
    for verdict in result.synthesis.verdicts:
        expected = expected_by_id.get(verdict.hypothesis_id)
        if expected is None:
            continue
        if verdict.status != expected.status:
            issues.append(
                f"{verdict.hypothesis_id} is labeled {verdict.status}; "
                f"deterministic calibration requires {expected.status}"
            )
        if verdict.posterior_robustness != expected.posterior_robustness:
            issues.append(
                f"{verdict.hypothesis_id} reports robustness "
                f"{verdict.posterior_robustness!r}, expected "
                f"{expected.posterior_robustness!r}"
            )
    return issues


def _temporal_stats(result: ProcessTracingResult, focal_year: int | None) -> dict[str, Any]:
    if focal_year is None:
        return {
            "focal_year": None,
            "proximate": 0,
            "intermediate": 0,
            "background": 0,
            "downstream": 0,
            "unknown": len(result.extraction.evidence),
            "total": len(result.extraction.evidence),
            "top_driver_background": [],
            "top_driver_downstream": [],
        }

    counts = {
        "proximate": 0,
        "intermediate": 0,
        "background": 0,
        "downstream": 0,
        "unknown": 0,
    }
    by_id = {ev.id: ev for ev in result.extraction.evidence}
    for ev in result.extraction.evidence:
        bucket = temporal_bucket(
            _normalized_year(ev.approximate_date, ev.normalized_year),
            focal_year,
        )
        counts[bucket] += 1

    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else None
    )
    top = next((p for p in result.bayesian.posteriors if p.hypothesis_id == top_id), None)
    top_driver_background: list[str] = []
    top_driver_downstream: list[str] = []
    if top:
        for evidence_id in top.top_drivers:
            ev = by_id.get(evidence_id)
            if ev is None:
                continue
            bucket = temporal_bucket(
                _normalized_year(ev.approximate_date, ev.normalized_year),
                focal_year,
            )
            if bucket == "background":
                top_driver_background.append(evidence_id)
            elif bucket == "downstream":
                top_driver_downstream.append(evidence_id)

    return {
        "focal_year": focal_year,
        **counts,
        "total": len(result.extraction.evidence),
        "top_driver_background": top_driver_background,
        "top_driver_downstream": top_driver_downstream,
    }


def _top_fragility(result: ProcessTracingResult) -> dict[str, Any]:
    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else None
    )
    top = next((p for p in result.bayesian.posteriors if p.hypothesis_id == top_id), None)
    sens = next((s for s in result.bayesian.sensitivity if s.hypothesis_id == top_id), None)
    if top is None:
        return {"top_id": None, "high_fragile": False, "range_width": None}
    width = None
    if sens:
        width = sens.posterior_high - sens.posterior_low
    return {
        "top_id": top_id,
        "support": top.final_posterior,
        "robustness": top.robustness,
        "high_fragile": top.final_posterior >= 0.75 and top.robustness == "fragile",
        "range_width": width,
    }


def _broad_winner_risk(result: ProcessTracingResult) -> bool:
    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else None
    )
    audit = result.partition_audit
    if top_id is None or audit is None:
        return False
    return any(
        top_id in {pair.h1_id, pair.h2_id}
        and pair.discriminator_count < 1
        and (
            pair.absorptive_concern
            or pair.complementary_concern
            or pair.overlap_concern
        )
        for pair in audit.rival_pairs
    )


def _network_visual_stats(result: ProcessTracingResult) -> dict[str, Any]:
    from pt.report import _build_vis_data

    nodes, edges = _build_vis_data(result)
    node_ids = {str(node["id"]) for node in nodes}
    degree = {node_id: 0 for node_id in node_ids}
    for edge in edges:
        source = str(edge["from"])
        target = str(edge["to"])
        degree[source] = degree.get(source, 0) + 1
        degree[target] = degree.get(target, 0) + 1

    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else None
    )
    top_degree = degree.get(top_id or "", 0)
    top_in_graph = top_id in node_ids if top_id else True
    support_groups = {"top_driver_link", "background_driver_link", "evidence_link"}
    active_update_evidence_ids = {
        str(edge["from"])
        for edge in edges
        if edge.get("group") in support_groups
    }
    active_update_evidence_count = len(active_update_evidence_ids)
    support_edges_expected = active_update_evidence_count > 0
    top_graph_connected = (
        not support_edges_expected
        or top_id is None
        or (top_in_graph and top_degree > 0)
    )
    isolated_count = sum(1 for node_id in node_ids if degree.get(node_id, 0) == 0)
    evidence_ids = {ev.id for ev in result.extraction.evidence}
    isolated_evidence_count = sum(
        1 for evidence_id in evidence_ids if degree.get(evidence_id, 0) == 0
    )
    isolated_evidence_ids = sorted(
        evidence_id for evidence_id in evidence_ids if degree.get(evidence_id, 0) == 0
    )
    isolated_share = isolated_count / len(node_ids) if node_ids else 0.0

    return {
        "node_count": len(node_ids),
        "edge_count": len(edges),
        "isolated_count": isolated_count,
        "isolated_evidence_count": isolated_evidence_count,
        "isolated_evidence_ids": isolated_evidence_ids,
        "isolated_share": round(isolated_share, 3),
        "top_id": top_id,
        "top_in_graph": top_in_graph,
        "top_degree": top_degree,
        "top_graph_connected": top_graph_connected,
        "active_update_evidence_count": active_update_evidence_count,
        "support_edges_expected": support_edges_expected,
    }


def _diagnostic_strength_stats(result: ProcessTracingResult) -> dict[str, Any]:
    if result.partition_audit is None:
        return {
            "decisive_items": 0,
            "moderate_items": 0,
            "independent_moderate_units": 0,
            "weak_items": 0,
            "near_neutral_items": len(result.testing.evidence_likelihoods),
            "max_log_lr": 0.0,
        }
    return diagnostic_strength_stats(
        result.testing,
        [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses],
        result.partition_audit,
        {
            evidence.id
            for evidence in result.extraction.evidence
            if evidence.evidence_type == "interpretive"
        },
    )


def _favorable_diagnostic_strength_stats(
    result: ProcessTracingResult,
    hypothesis_id: str,
) -> dict[str, Any]:
    if result.partition_audit is None:
        return {
            "decisive_items": 0,
            "moderate_items": 0,
            "independent_moderate_units": 0,
            "weak_items": 0,
            "near_neutral_items": len(result.testing.evidence_likelihoods),
            "max_log_lr": 0.0,
        }
    return favorable_diagnostic_strength_stats(
        result.testing,
        [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses],
        hypothesis_id,
        result.partition_audit,
        {
            evidence.id
            for evidence in result.extraction.evidence
            if evidence.evidence_type == "interpretive"
        },
    )


def _evidence_development_recommendations(
    result: ProcessTracingResult,
    temporal: dict[str, Any],
) -> list[dict[str, str]]:
    """Recommend next evidence without treating corpus limitations as grading failures."""
    recommendations: list[dict[str, str]] = []
    diagnostic = _diagnostic_strength_stats(result)
    if diagnostic["moderate_items"] == 0 and diagnostic["decisive_items"] == 0:
        recommendations.append({
            "finding": "The accepted corpus does not contain a moderate discriminator.",
            "recommendation": "Prioritize a trace whose production differs under the leading rival pair; preserve an indeterminate conclusion until then.",
            "acceptance_criteria": "At least one acquired item produces a source-justified 2x or greater likelihood contrast, or the result remains explicitly indeterminate.",
        })
    elif diagnostic["decisive_items"] == 0:
        recommendations.append({
            "finding": "The corpus distinguishes rivals but contains no decisive process trace.",
            "recommendation": "Seek direct decision, coordination, implementation, or contemporaneous private traces that rivals predict differently.",
            "acceptance_criteria": "A new direct trace materially tests the leading mechanism, or claims remain bounded to moderate comparative support.",
        })
    if result.diagnostic_matrix and result.diagnostic_matrix.pairs_without_discriminators:
        pairs = ", ".join(
            f"{pair[0]}<->{pair[1]}"
            for pair in result.diagnostic_matrix.pairs_without_discriminators
        )
        recommendations.append({
            "finding": f"No accepted-corpus discriminator exists for: {pairs}.",
            "recommendation": "Acquire the prospective opposite-prediction trace named in the partition audit for each unresolved pair.",
            "acceptance_criteria": "Each supported pair has a source-grounded discriminator; unresolved pairs remain indeterminate.",
        })
    total = temporal["total"] or 1
    if temporal["proximate"] / total < 0.20:
        recommendations.append({
            "finding": "Outcome-proximate evidence is sparse in the accepted corpus.",
            "recommendation": "Prioritize records from the final decision and implementation window before adding more background material.",
            "acceptance_criteria": "The added source can observe the proximate mechanism and contributes at least one temporally proximate test item.",
        })
    return recommendations


def _source_material_context(result: ProcessTracingResult) -> dict[str, Any]:
    """Summarize the source material visible to the contract audit."""
    packet = result.source_packet
    coverage = result.source_coverage
    accepted_sources: list[dict[str, Any]] = []
    if coverage is not None:
        accepted_sources = [
            {
                "source_id": item.source_id,
                "title": item.title,
                "source_group": item.source_group,
                "source_kind": item.source_kind,
                "status": item.status,
                "input_marker_hits": item.input_marker_hits,
                "evidence_count": item.evidence_count,
            }
            for item in coverage.items
        ]
    return {
        "has_source_packet": packet is not None,
        "case_name": packet.case_name if packet else None,
        "research_question": packet.research_question if packet else result.hypothesis_space.research_question,
        "source_count": packet.source_count if packet else 0,
        "source_groups": packet.source_groups if packet else [],
        "source_kinds": packet.source_kinds if packet else [],
        "date_coverage": packet.date_coverage if packet else [],
        "known_gap_count": packet.known_gap_count if packet else 0,
        "high_priority_gap_count": packet.high_priority_gap_count if packet else 0,
        "high_priority_gaps": packet.high_priority_gaps if packet else [],
        "unresolved_high_priority_gap_count": (
            packet.unresolved_high_priority_gap_count if packet else 0
        ),
        "source_gap_dispositions": [
            disposition.model_dump()
            for disposition in packet.source_gap_dispositions
        ] if packet else [],
        "packet_limitations": packet.limitations if packet else [],
        "has_source_coverage": coverage is not None,
        "sources_with_evidence": coverage.sources_with_evidence if coverage else 0,
        "assigned_evidence_count": coverage.assigned_evidence_count if coverage else 0,
        "unassigned_evidence_count": len(coverage.unassigned_evidence_ids) if coverage else 0,
        "accepted_sources": accepted_sources,
        "interpretation": (
            "Conditional/given-source critique uses the accepted source packet and extracted "
            "evidence coverage. Known gaps cap broader claim scope; they are not by themselves "
            "failures of the analysis given the accepted sources."
        ),
    }


def _academic_caps(
    result: ProcessTracingResult,
    *,
    methodology: dict[str, Any],
    temporal: dict[str, Any],
    fragility: dict[str, Any],
    verdict_issues: list[str],
    network: dict[str, Any],
) -> tuple[int, list[dict[str, Any]], int, list[dict[str, Any]], list[str], list[str]]:
    """Hard caps split into given-source critique and broader claim scope."""
    conditional_caps: list[dict[str, Any]] = []
    claim_scope_caps: list[dict[str, Any]] = []
    conditional_recommendations: list[str] = []
    claim_scope_recommendations: list[str] = []

    def add(
        cap: int,
        reason: str,
        recommendation: str,
        action_type: str,
        acceptance_criteria: str,
        *,
        track: str,
    ) -> None:
        entry = {
            "cap": cap,
            "reason": reason,
            "recommendation": recommendation,
            "action_type": action_type,
            "acceptance_criteria": acceptance_criteria,
            "track": track,
        }
        if track == "conditional":
            conditional_caps.append(entry)
            conditional_recommendations.append(recommendation)
        elif track == "claim_scope":
            claim_scope_caps.append(entry)
            claim_scope_recommendations.append(recommendation)
        else:
            raise ValueError(f"unknown cap track: {track}")

    if not methodology["core_ok"]:
        add(
            59,
            "Core corpus-conditional methodology integrity is not demonstrated.",
            "Repair the accepted partition, hypothesis/prior provenance, no-double-use "
            "exclusions, dependence lineage, and refinement transition before interpreting support.",
            "model_design",
            "The methodology_integrity category reports core_ok=true with no unresolved "
            "partition, provenance, exclusion, lineage, or refinement-transition issue.",
            track="conditional",
        )
    elif not methodology["report_integrity_visible"]:
        add(
            89,
            "The inferential contracts pass, but the primary report does not expose them clearly enough for a maximum readiness score.",
            "Foreground rank and bounded comparative support, and show prior/formulation provenance plus exclusions.",
            "report_or_model",
            "The report contains the rank-first support headline and the complete inference-provenance section.",
            track="conditional",
        )

    source_packet = result.source_packet
    source_coverage = result.source_coverage
    if source_packet is None:
        add(
            78,
            "The given-source critique may be coherent, but no source packet is stored to define how far claims can travel beyond the supplied text.",
            "Keep conclusions conditional on the supplied text; add an explicit source packet only before broader publication-strength claims.",
            "claim_scope",
            "At least three independent source groups are represented, including one primary-source group and one rival/critical secondary account.",
            track="claim_scope",
        )
    elif (
        source_packet.source_count < 3
        or source_packet.unresolved_high_priority_gap_count > 0
        or source_packet.limitations
    ):
        add(
            82,
            "The critique is conditional on accepted sources; the packet still names source-scope limits that cap broader claims.",
            "Keep the critique conditional on accepted sources; repair or explicitly disposition packet limits only before broader publication-strength claims.",
            "claim_scope",
            "The packet has at least three independent source groups, no unresolved high-priority gaps, and packet limitations are either resolved or explicitly accepted.",
            track="claim_scope",
        )

    if source_packet is not None and source_coverage is None:
        add(
            82,
            "A source packet is present, but no packet-source coverage report is stored.",
            "Compute packet-source coverage so the audit can show which accepted source groups produced evidence.",
            "report_or_model",
            "Every accepted source-packet run stores source coverage with per-source input marker and evidence counts.",
            track="conditional",
        )
    elif source_coverage is not None and (
        source_coverage.sources_with_evidence < source_coverage.source_count
        or source_coverage.unconfigured_source_ids
        or source_coverage.unassigned_evidence_ids
    ):
        add(
            82,
            "Packet-source coverage is incomplete, not explicitly configured, or leaves extracted evidence without a typed source assignment.",
            "Assign every evidence item to an exact packet source ID and ensure every accepted source is represented, or explicitly accept the source gap.",
            "report_or_model",
            "Every packet source has explicit markers and evidence, and every evidence item has a typed packet source ID; missing sources are moved to known_gaps with an explicit disposition.",
            track="conditional",
        )

    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else None
    )
    top_verdict = next(
        (verdict for verdict in result.synthesis.verdicts if verdict.hypothesis_id == top_id),
        None,
    )
    top_status = top_verdict.status if top_verdict is not None else "indeterminate"
    confident_causal_claim = top_status in {"supported", "strongly_supported"}

    diagnostic = _diagnostic_strength_stats(result)
    strong_blockers: list[str] = []
    if (
        diagnostic["decisive_items"] == 0
        and diagnostic["moderate_items"] == 0
        and confident_causal_claim
    ):
        add(
            76,
            "The synthesis claims support even though no corpus item clears the moderate diagnostic-strength threshold.",
            "Conclude that the accepted corpus is underdetermining, or acquire a pre-specified discriminator before making a supported causal claim.",
            "test_design",
            "Either the leading verdict is indeterminate/weakened, or at least one evidence item reaches moderate diagnostic strength for each material claim.",
            track="conditional",
        )
    elif top_status == "strongly_supported" and top_id is not None:
        favorable = _favorable_diagnostic_strength_stats(result, top_id)
        strong_blockers = strong_support_blockers(top_id, result.bayesian, favorable)
    if strong_blockers:
        add(
            84,
            "The leading strongly_supported verdict fails the deterministic strong-support contract: "
            + "; ".join(strong_blockers)
            + ".",
            "Downgrade the verdict to supported or improve the specific failed robustness, sensitivity, residual, and diagnostic conditions.",
            "report_or_synthesis",
            "Every strongly_supported verdict passes the deterministic support, robustness, sensitivity, residual, and dependence-aware diagnostic gate.",
            track="conditional",
        )

    if (
        result.diagnostic_matrix
        and result.diagnostic_matrix.grade_cap_applied
        and confident_causal_claim
    ):
        missing = result.diagnostic_matrix.pairs_without_discriminators
        pair_labels = ", ".join(f"{p[0]}↔{p[1]}" for p in missing[:5])
        overflow = len(missing) - 5
        if overflow > 0:
            pair_labels += f" (+{overflow} more)"
        add(
            82,
            f"The synthesis claims support although {len(missing)} rival pair(s) have no source-grounded discriminators: {pair_labels}.",
            "Treat the accepted corpus as underdetermining for these pairs, or acquire a pre-specified distinguishing trace.",
            "test_design",
            "Every supported rival comparison has a source-grounded discriminator, while pairs without one remain explicitly indeterminate.",
            track="conditional",
        )

    # Source-lineage inflation check: high-influence items sharing a source_group but
    # not covered by any dependence cluster are potential raw-count inflation.
    clustered_eids = (
        {
            evidence_id
            for group in result.testing.dependence_model.groups
            for evidence_id in group.evidence_ids
        }
        if result.testing.dependence_model is not None
        else {
            evidence_id
            for cluster in result.testing.dependence_clusters
            for evidence_id in cluster.evidence_ids
        }
    )
    # Identify top-driver evidence IDs across all hypotheses
    top_driver_ids: set[str] = set()
    for hp in result.bayesian.posteriors:
        top_driver_ids.update(hp.top_drivers)
    # Group top drivers by source_group (only if source_group is populated)
    from collections import defaultdict
    group_to_top_drivers: dict[str, list[str]] = defaultdict(list)
    for ev in result.extraction.evidence:
        # Include any explicitly annotated source_group (even "Main text").
        # source_group=None means the LLM made no source annotation — skip those.
        if ev.id in top_driver_ids and ev.source_group:
            group_to_top_drivers[ev.source_group].append(ev.id)
    unclustered_shared = {
        grp: eids
        for grp, eids in group_to_top_drivers.items()
        if len(eids) >= 2 and not any(eid in clustered_eids for eid in eids)
    }
    if unclustered_shared:
        examples = "; ".join(
            f"'{grp}': {', '.join(eids[:3])}" for grp, eids in list(unclustered_shared.items())[:3]
        )
        add(
            84,
            f"{len(unclustered_shared)} source group(s) have multiple top-driver evidence items not covered by any dependence cluster: {examples}.",
            "Review these items for shared-source dependence; if they draw from the same document section or event, add them to a dependence cluster to prevent raw-count inflation.",
            "test_design",
            "Every set of top-driver evidence items drawn from the same named source group is either in a dependence cluster or explicitly confirmed as independent observations.",
            track="conditional",
        )

    total = temporal["total"] or 1
    proximate_share = temporal["proximate"] / total
    if proximate_share < 0.20 and confident_causal_claim:
        add(
            80,
            f"The synthesis claims support although only {temporal['proximate']}/{temporal['total']} evidence items are proximate to the focal outcome.",
            "Treat the corpus as insufficient for a proximate mechanism claim or collect final-window evidence; do not let background conditions carry the conclusion.",
            "test_design",
            "At least 20% of scored evidence is proximate to the focal outcome and one proximate item is among the leading hypothesis's top drivers.",
            track="conditional",
        )
    if temporal["top_driver_background"] and confident_causal_claim:
        add(
            82,
            "One or more top drivers are background-context items rather than proximate mechanism traces.",
            "Separate background enabling conditions from mechanism evidence and require at least one proximate top driver for a publication-strength claim.",
            "model_design",
            "Top-driver summaries distinguish enabling conditions from mechanism traces, with at least one proximate mechanism trace for the winner.",
            track="conditional",
        )

    if verdict_issues:
        add(
            86,
            "At least one synthesis verdict overstates a low-posterior hypothesis.",
            "Calibrate verdict labels to comparative support; label low-support but plausible mechanisms as residual or secondary, not supported.",
            "report_or_synthesis",
            "No supported/strongly-supported verdict has comparative support below 0.10 unless explicitly labeled secondary.",
            track="conditional",
        )

    if network.get("untriaged_isolated_evidence_ids") and confident_causal_claim:
        add(
            88,
            "One or more evidence items without a displayed graph edge lacks a visible analytical disposition.",
            "Classify each unlinked item as excluded, background, near-neutral, low-relevance, weak-signal, or pending-test evidence so unused inventory cannot masquerade as causal support.",
            "report_or_model",
            "Every unlinked evidence item is triaged as background, near-neutral, low-relevance, discarded, or pending-test evidence.",
            track="conditional",
        )

    conditional_cap = min([entry["cap"] for entry in conditional_caps], default=100)
    claim_scope_cap = min([entry["cap"] for entry in claim_scope_caps], default=100)
    return (
        conditional_cap,
        conditional_caps,
        claim_scope_cap,
        claim_scope_caps,
        conditional_recommendations,
        claim_scope_recommendations,
    )


def _optimality_status(
    conditional_score: int,
    conditional_caps: list[dict[str, Any]],
    claim_scope_caps: list[dict[str, Any]],
) -> dict[str, Any]:
    """Describe optimality for the given-source critique and claim scope."""
    design_types = {"test_design", "hypothesis_design"}
    design_blockers = [
        cap for cap in conditional_caps
        if cap.get("action_type") in design_types
    ]
    report_blockers = [
        cap for cap in conditional_caps
        if cap.get("action_type") in {"report_or_model", "report_or_synthesis", "model_design"}
    ]
    if conditional_score >= 90 and not conditional_caps:
        return {
            "status": "optimal_given_accepted_sources",
            "next_iteration_mode": "none_for_given_source_critique",
            "blocked_by_external_evidence": False,
            "blocked_by_claim_scope": bool(claim_scope_caps),
            "acceptance_criteria": [],
            "claim_scope_acceptance_criteria": [
                cap["acceptance_criteria"] for cap in claim_scope_caps
            ],
        }
    if design_blockers:
        mode = "design_stronger_conditional_tests"
    elif report_blockers:
        mode = "repair_report_or_model"
    else:
        mode = "repair_conditional_analysis"
    return {
        "status": "not_optimal",
        "next_iteration_mode": mode,
        "blocked_by_external_evidence": bool(design_blockers),
        "blocked_by_claim_scope": bool(claim_scope_caps),
        "acceptance_criteria": [
            cap["acceptance_criteria"] for cap in conditional_caps
        ],
        "claim_scope_acceptance_criteria": [
            cap["acceptance_criteria"] for cap in claim_scope_caps
        ],
    }


def audit_result(
    result: ProcessTracingResult,
    report_html: str,
    *,
    focal_year_override: int | None = None,
) -> dict[str, Any]:
    """Return rubric scoring details for a result/report pair."""
    score = 0
    categories: dict[str, dict[str, Any]] = {}

    evidence_ids = [ev.id for ev in result.extraction.evidence]
    vector_ids = [ev.evidence_id for ev in result.testing.evidence_likelihoods]
    hyp_ids = [h.id for h in result.hypothesis_space.hypotheses]
    vector_hyp_sets = [
        {hl.hypothesis_id for hl in ev.hypothesis_likelihoods}
        for ev in result.testing.evidence_likelihoods
    ]
    contract_ok = (
        len(evidence_ids) == len(set(evidence_ids))
        and len(hyp_ids) == len(set(hyp_ids))
        and set(evidence_ids) == set(vector_ids)
        and all(s == set(hyp_ids) for s in vector_hyp_sets)
    )
    categories["contract_integrity"] = {
        "points": 10 if contract_ok else 3,
        "max": 10,
        "ok": contract_ok,
        "recommendations": [] if contract_ok else [
            "Repair ID/vector coverage before interpreting any substantive output."
        ],
    }
    score += categories["contract_integrity"]["points"]

    methodology = _methodology_integrity(result, report_html)
    categories["methodology_integrity"] = methodology
    score += methodology["points"]

    verdict_issues = _verdict_calibration_issues(result)
    overclaim_issues: list[str] = []
    comparative_visible = _report_has(report_html, "comparative support", "not absolute")
    calibration_visible = (not verdict_issues) or _report_has(
        report_html, "verdict calibration", "secondary mechanism"
    )
    comparative_points = 10
    if not comparative_visible:
        comparative_points -= 4
    if verdict_issues:
        comparative_points -= 4
    elif not calibration_visible:
        comparative_points -= 2
    recs: list[str] = []
    if not comparative_visible:
        recs.append(
            "State that support is comparative, not absolute."
        )
    if verdict_issues:
        recs.append(
            "Persist synthesis only after deterministic verdict and robustness calibration; "
            "a report caveat does not repair a structurally invalid label."
        )
    elif not calibration_visible:
        recs.append(
            "Expose verdict calibration in the report when a legacy label needs a caveat."
        )
    categories["comparative_support_discipline"] = {
        "points": max(comparative_points, 0),
        "max": 10,
        "verdict_issues": verdict_issues,
        "overclaim_issues": overclaim_issues,
        "narrative_semantic_review": "contextual trace review; not keyword-scored",
        "comparative_visible": comparative_visible,
        "calibration_visible": calibration_visible,
        "recommendations": recs,
    }
    score += categories["comparative_support_discipline"]["points"]

    temporal = _temporal_stats(result, _focal_year(result, focal_year_override))
    temporal_visible = _report_has(
        report_html,
        "temporal evidence mix",
        "proximate",
        "temporal causal timeline",
    )
    background_visible = (not temporal["top_driver_background"]) or _report_has(
        report_html, "background top-driver"
    )
    temporal_points = 15
    if not temporal_visible:
        temporal_points -= 8
    if not background_visible:
        temporal_points -= 5
    categories["temporal_and_causal_proximity"] = {
        "points": max(temporal_points, 0),
        "max": 15,
        **temporal,
        "temporal_visible": temporal_visible,
        "background_visible": background_visible,
        "recommendations": [] if temporal_visible and background_visible else [
            "Add a chronological timeline and separate background conditions from proximate causal mechanism traces."
        ],
    }
    score += categories["temporal_and_causal_proximity"]["points"]

    fragility = _top_fragility(result)
    fragile_warning_visible = (not fragility["high_fragile"]) or _report_has(
        report_html, "high support, fragile"
    )
    robustness_visible = (
        _report_has(report_html, "range", "rank-stable")
        or _report_has(report_html, "rank NOT stable")
        or _report_has(
            report_html,
            "leader-specific sensitivity not assessed because the lead is tied",
        )
    )
    robustness_points = 15
    if not fragile_warning_visible:
        robustness_points -= 8
    if not robustness_visible:
        robustness_points -= 4
    categories["robustness_and_fragility"] = {
        "points": max(robustness_points, 0),
        "max": 15,
        **fragility,
        "fragile_warning_visible": fragile_warning_visible,
        "robustness_visible": robustness_visible,
        "recommendations": [] if fragile_warning_visible and robustness_visible else [
            "Surface high-support fragile winners, sensitivity ranges, rank stability, and prior sensitivity in the headline."
        ],
    }
    score += categories["robustness_and_fragility"]["points"]

    clustered_ids = (
        {
            evidence_id
            for group in result.testing.dependence_model.groups
            for evidence_id in group.evidence_ids
        }
        if result.testing.dependence_model is not None
        else {
            evidence_id
            for cluster in result.testing.dependence_clusters
            for evidence_id in cluster.evidence_ids
        }
    )
    dependence_visible = (
        _report_has(report_html, "claim, event, source, and author dependence")
        if result.testing.dependence_model is not None
        else _report_has(report_html, "dependence", "cluster")
    )
    weighted_visible = _report_has(report_html, "effective evidence", "raw counts")
    evidence_points = 10
    if (result.testing.dependence_clusters or result.testing.dependence_model) and not dependence_visible:
        evidence_points -= 3
    if not weighted_visible:
        evidence_points -= 5
    categories["evidence_weighting_and_dependence"] = {
        "points": max(evidence_points, 0),
        "max": 10,
        "clusters": len(
            result.testing.dependence_model.groups
            if result.testing.dependence_model is not None
            else result.testing.dependence_clusters
        ),
        "clustered_items": len(clustered_ids),
        "dependence_visible": dependence_visible,
        "weighted_visible": weighted_visible,
        "recommendations": [] if dependence_visible and weighted_visible else [
            "Show effective evidence after dependence pooling; do not let raw counts imply independent corroboration."
        ],
    }
    score += categories["evidence_weighting_and_dependence"]["points"]

    broad_risk = _broad_winner_risk(result)
    broad_visible = (not broad_risk) or _report_has(report_html, "broad winning hypothesis")
    discrimination_points = 10 if broad_visible else 4

    # Partition audit quality (Pass 2.5): needs_review means overlap/complementary concerns
    # that can inflate support scores by letting the winner absorb rivals.
    partition_needs_review = (
        result.partition_audit is not None
        and result.partition_audit.overall_quality == "needs_review"
    )
    partition_visible = not partition_needs_review or _report_has(
        report_html, "partition audit", "needs review"
    )
    if partition_needs_review and not partition_visible:
        discrimination_points -= 3
    discrimination_points = max(discrimination_points, 0)

    disc_recs: list[str] = []
    if not broad_visible:
        disc_recs.append("Flag broad winners and add sharper discriminators against overlapping rival hypotheses.")
    if partition_needs_review and not partition_visible:
        disc_recs.append(
            "Hypothesis partition needs review (overlap or complementary concerns). "
            "Run with --partition-review or check partition.json before trusting support scores."
        )
    categories["hypothesis_discrimination"] = {
        "points": discrimination_points,
        "max": 10,
        "broad_winner_risk": broad_risk,
        "broad_warning_visible": broad_visible,
        "partition_needs_review": partition_needs_review,
        "partition_visible": partition_visible,
        "recommendations": disc_recs,
    }
    score += discrimination_points

    damaging_absences = [
        ev for ev in result.absence.evaluations if ev.severity == "damaging"
    ]
    packet = result.source_packet
    coverage = result.source_coverage
    source_packet_visible = packet is None or _report_has(
        report_html, "source material available to review"
    ) or _report_has(report_html, "source packet contract")
    source_coverage_visible = coverage is None or _report_has(report_html, "packet source coverage")
    source_scope_visible = (not damaging_absences) or _report_has(
        report_html, "source-scope", "absence"
    )
    source_scope_visible = source_scope_visible and source_packet_visible and source_coverage_visible
    source_points = 10 if source_scope_visible else 5
    categories["source_scope_and_absence"] = {
        "points": source_points,
        "max": 10,
        "damaging_absence_count": len(damaging_absences),
        "source_packet_present": packet is not None,
        "source_packet_visible": source_packet_visible,
        "source_coverage_present": coverage is not None,
        "source_coverage_visible": source_coverage_visible,
        "source_count": packet.source_count if packet else 0,
        "sources_with_evidence": coverage.sources_with_evidence if coverage else 0,
        "assigned_evidence_count": coverage.assigned_evidence_count if coverage else 0,
        "unassigned_evidence_count": len(coverage.unassigned_evidence_ids) if coverage else 0,
        "known_gap_count": packet.known_gap_count if packet else 0,
        "high_priority_gap_count": packet.high_priority_gap_count if packet else 0,
        "unresolved_high_priority_gap_count": (
            packet.unresolved_high_priority_gap_count if packet else 0
        ),
        "source_gap_disposition_count": (
            len(packet.source_gap_dispositions) if packet else 0
        ),
        "source_scope_visible": source_scope_visible,
        "recommendations": [] if source_scope_visible else [
            "Caveat damaging absence claims by source scope; specify where the missing trace should be found."
        ],
    }
    score += source_points

    network = _network_visual_stats(result)
    from pt.report import _evidence_triage_summary

    evidence_triage = _evidence_triage_summary(result)
    dispositions = evidence_triage["dispositions"]
    untriaged_isolated_ids = [
        evidence_id
        for evidence_id in network["isolated_evidence_ids"]
        if dispositions.get(evidence_id) in {None, "not_tested"}
        or (
            f'id="ev-{html.escape(evidence_id, quote=True)}" '
            f'data-evidence-triage="{html.escape(dispositions.get(evidence_id, ""), quote=True)}"'
            not in report_html
        )
    ]
    network["untriaged_isolated_evidence_ids"] = untriaged_isolated_ids
    network_legend_visible = _report_has(report_html, "not discarded") and (
        _report_has(report_html, "top driver edge")
        if network["support_edges_expected"]
        else _report_has(report_html, "no active support edges are expected")
    )
    academic_review_visible = _report_has(
        report_html,
        "corpus-conditional methodology review",
        "recommendations by pipeline output",
        "recommended next steps",
        "automated contract check",
        "evidence triage",
    )
    safe = "</script><script>" not in report_html and 'id="detail-' in report_html
    visual_ok = network["top_graph_connected"] and network_legend_visible and academic_review_visible
    categories["report_usability_and_safety"] = {
        "points": 5 if safe and visual_ok else 2 if safe else 0,
        "max": 5,
        "safe": safe,
        "visual_ok": visual_ok,
        "network_legend_visible": network_legend_visible,
        "academic_review_visible": academic_review_visible,
        **network,
        "recommendations": [] if safe and visual_ok else [
            (
                "Connect the top-ranked hypothesis to visible support and disclose "
                "hidden isolated evidence as not discarded."
                if network["support_edges_expected"]
                else "Explain why no active support edge is expected and disclose hidden isolated evidence as not discarded."
            )
        ],
    }
    score += categories["report_usability_and_safety"]["points"]

    base_score = score
    (
        conditional_cap,
        conditional_caps,
        claim_scope_cap,
        claim_scope_caps,
        conditional_recommendations,
        claim_scope_recommendations,
    ) = _academic_caps(
        result,
        methodology=methodology,
        temporal=temporal,
        fragility=fragility,
        verdict_issues=verdict_issues,
        network=network,
    )
    conditional_score = min(base_score, conditional_cap)
    claim_scope_score = min(conditional_score, claim_scope_cap)
    academic_caps = conditional_caps + claim_scope_caps
    priority_recommendations = conditional_recommendations + claim_scope_recommendations
    optimality = _optimality_status(
        conditional_score,
        conditional_caps,
        claim_scope_caps,
    )
    evidence_development = _evidence_development_recommendations(result, temporal)

    return {
        "assessment_kind": "automated_structural_and_claim_readiness_scorecard",
        "independent_academic_argument_grade": "not_assessed",
        "historical_truth": "not_assessed",
        "inference_status": result.inference_status,
        "analysis_readiness_score": conditional_score,
        "scope_readiness_score": claim_scope_score,
        "contract_coverage_points": methodology["points"],
        "contract_coverage_max": methodology["max"],
        "score": claim_scope_score,
        "base_score": base_score,
        "academic_cap": min(conditional_cap, claim_scope_cap),
        "grade": _grade(claim_scope_score),
        "conditional_score": conditional_score,
        "conditional_grade": _grade(conditional_score),
        "conditional_cap": conditional_cap,
        "claim_scope_score": claim_scope_score,
        "claim_scope_grade": _grade(claim_scope_score),
        "claim_scope_cap": claim_scope_cap,
        "optimality": optimality,
        "source_material_context": _source_material_context(result),
        "categories": categories,
        "academic_caps": academic_caps,
        "conditional_caps": conditional_caps,
        "claim_scope_caps": claim_scope_caps,
        "priority_recommendations": priority_recommendations,
        "conditional_priority_recommendations": conditional_recommendations,
        "claim_scope_priority_recommendations": claim_scope_recommendations,
        "evidence_development_recommendations": evidence_development,
    }


def _render_text(audit: dict[str, Any]) -> str:
    lines = [
        (
            "Automated analysis-readiness score: "
            f"{audit['analysis_readiness_score']}/100"
        ),
        (
            "Broader claim-scope readiness: "
            f"{audit['scope_readiness_score']}/100"
        ),
        (
            "Methodology contract coverage: "
            f"{audit['contract_coverage_points']}/{audit['contract_coverage_max']}"
        ),
        f"Inference status: {audit['inference_status']}",
        "Independent academic argument grade: not assessed",
        "Historical truth: not assessed",
    ]
    if audit.get("base_score") != audit.get("score"):
        lines.append(
            "Report-surface score: "
            f"{audit['base_score']}/100; conditional cap: "
            f"{audit['conditional_cap']}/100; claim-scope cap: "
            f"{audit['claim_scope_cap']}/100"
        )
    source_context = audit.get("source_material_context") or {}
    lines.append("- source_material_context:")
    for key in [
        "has_source_packet",
        "case_name",
        "source_count",
        "source_groups",
        "source_kinds",
        "sources_with_evidence",
        "assigned_evidence_count",
        "known_gap_count",
        "high_priority_gap_count",
        "high_priority_gaps",
        "unresolved_high_priority_gap_count",
    ]:
        lines.append(f"  {key}: {source_context.get(key)}")
    if source_context.get("source_gap_dispositions"):
        lines.append("  source_gap_dispositions:")
        for disposition in source_context["source_gap_dispositions"]:
            lines.append(
                "    - "
                f"{disposition['missing_source_class']}: {disposition['status']} "
                f"(sources={', '.join(disposition.get('relevant_source_ids') or []) or 'none'})"
            )
    if source_context.get("accepted_sources"):
        lines.append("  accepted_sources:")
        for source in source_context["accepted_sources"]:
            lines.append(
                "    - "
                f"{source['source_id']}: {source['title']} "
                f"({source['source_kind']}, status={source['status']}, "
                f"evidence_count={source['evidence_count']})"
            )
    for name, details in audit["categories"].items():
        lines.append(f"- {name}: {details['points']}/{details['max']}")
        for key, value in details.items():
            if key in {"points", "max"}:
                continue
            lines.append(f"  {key}: {value}")
    if audit.get("conditional_caps"):
        lines.append("- conditional_caps:")
        for cap in audit["conditional_caps"]:
            lines.append(f"  cap {cap['cap']}: {cap['reason']}")
            lines.append(f"    recommendation: {cap['recommendation']}")
    if audit.get("claim_scope_caps"):
        lines.append("- claim_scope_caps:")
        for cap in audit["claim_scope_caps"]:
            lines.append(f"  cap {cap['cap']}: {cap['reason']}")
            lines.append(f"    recommendation: {cap['recommendation']}")
    if audit.get("priority_recommendations"):
        lines.append("- priority_recommendations:")
        for rec in audit["priority_recommendations"]:
            lines.append(f"  - {rec}")
    if audit.get("evidence_development_recommendations"):
        lines.append("- evidence_development_recommendations:")
        for item in audit["evidence_development_recommendations"]:
            lines.append(f"  - finding: {item['finding']}")
            lines.append(f"    recommendation: {item['recommendation']}")
            lines.append(f"    acceptance_criteria: {item['acceptance_criteria']}")
    if audit.get("optimality"):
        lines.append("- optimality:")
        for key, value in audit["optimality"].items():
            lines.append(f"  {key}: {value}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", help="Path to result.json")
    parser.add_argument("--report", required=True, help="Path to report.html")
    parser.add_argument("--focal-year", type=int, default=None)
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    args = parser.parse_args()

    result_path = Path(args.result)
    result_text = result_path.read_text(encoding="utf-8")
    report_html = Path(args.report).read_text(encoding="utf-8")
    raw_result = json.loads(result_text)
    if raw_result.get("status_label") == "targeted_selection_reviewed_evaluation":
        from pt.acquisition_session import HeldOutEvaluationResult
        from scripts.audit_heldout_evaluation import (
            audit_heldout_evaluation,
            load_session_for_result,
            render_heldout_audit,
        )

        heldout_result = HeldOutEvaluationResult.model_validate(raw_result)
        audit = audit_heldout_evaluation(
            heldout_result,
            report_html,
            session=load_session_for_result(result_path),
            repo_root=REPO_ROOT,
        )
        if args.json:
            print(json.dumps(audit, indent=2))
        else:
            print(render_heldout_audit(audit))
        return
    result = ProcessTracingResult.model_validate(raw_result)
    audit = audit_result(result, report_html, focal_year_override=args.focal_year)
    if args.json:
        print(json.dumps(audit, indent=2))
    else:
        print(_render_text(audit))


if __name__ == "__main__":
    main()
