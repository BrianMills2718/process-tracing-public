"""HTML report with vis.js network and Bootstrap 5."""

from __future__ import annotations

import hashlib
import heapq
import html
import json
import math
import re
import textwrap
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, TypedDict, cast

from pt.bayesian import (
    RELEVANCE_GATE,
    RESIDUAL_ID,
    effective_cluster_count,
    lr_matrix,
    replay_bayesian_policy_analysis,
)
from pt.comparative_conclusion import (
    MVP_NUMERICAL_HEADLINE_REASON,
    comparative_conclusion,
)
from pt.causal_report import (
    MECHANISM_TRACE_CSS,
    mechanism_graph_data,
    render_dependence_hierarchy,
    render_mechanism_audit,
    render_mechanism_trace,
)
from pt.diagnostic_strength import (
    diagnostic_strength_stats,
    favorable_diagnostic_strength_stats,
    strong_support_blockers,
)
from pt.inference_readout import inference_readout_for_result
from pt.schemas import (
    Evidence,
    Hypothesis,
    HypothesisPosterior,
    InferenceReadoutPolicy,
    PredictionClassification,
    ProcessTracingResult,
)
from pt.temporal import first_year as _shared_first_year
from pt.temporal import focal_year as _shared_focal_year
from pt.temporal import normalized_year as _normalized_year
from pt.temporal import temporal_bucket
from pt.html_safe import clean_text as _clean_text
from pt.html_safe import esc as _esc
from pt.verdict_calibration import calibrate_synthesis_verdicts


def require_publishable_result(result: ProcessTracingResult) -> None:
    """Reject publication when the terminal central-claim gate is absent or blocked."""

    review = result.central_claim_review
    if review is None:
        raise ValueError(
            "cannot publish a process-tracing report without terminal central-claim review"
        )
    if review.status != "accepted":
        raise ValueError("cannot publish a process-tracing report with blocked central-claim review")
    from pt.pass_central_claim_review import require_central_claim_review_integrity

    if result.mechanism_trace is None:
        raise ValueError("cannot publish a process-tracing report without a mechanism trace")
    require_central_claim_review_integrity(
        review,
        result.extraction,
        result.mechanism_trace,
        result.synthesis,
        hypothesis_space=result.hypothesis_space,
        absence=result.absence,
        testing=result.audited_testing,
        bayesian=result.bayesian,
        diagnostic_matrix=result.diagnostic_matrix,
        discriminator_audit_resolution=result.discriminator_audit_resolution,
    )


class _TemporalAudit(TypedDict):
    """Temporal proximity summary for the report audit card."""
    focal_year: int | None
    proximate: int
    intermediate: int
    background: int
    downstream: int
    unknown: int
    total: int
    top_driver_background: list[str]
    top_driver_downstream: list[str]


class _NetworkCoverage(TypedDict):
    """Connectivity summary for the network coverage audit."""
    node_count: int
    edge_count: int
    isolated_node_count: int
    isolated_evidence_count: int
    top_id: str | None
    top_degree: int
    active_update_evidence_count: int
    support_edges_expected: bool


def _clean_for_json(value: object) -> object:
    """Recursively remove control characters from values embedded in script JSON."""
    if isinstance(value, str):
        return _clean_text(value)
    if isinstance(value, list):
        return [_clean_for_json(item) for item in value]
    if isinstance(value, tuple):
        return [_clean_for_json(item) for item in value]
    if isinstance(value, dict):
        return {
            _clean_text(key) if isinstance(key, str) else key: _clean_for_json(item)
            for key, item in value.items()
        }
    return value


def _json_for_script(value: object) -> str:
    """Serialize JSON safely for embedding directly inside a script tag."""
    return json.dumps(_clean_for_json(value)).replace("</", "<\\/").replace("<!--", "<\\!--")


def _dom_id(prefix: str, value: str) -> str:
    """Build a stable, selector-safe HTML id from model-provided IDs."""
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-_") or "id"
    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()[:8]
    return f"{prefix}-{slug[:48]}-{digest}"


def _status_color(status: str) -> str:
    return {
        "strongly_supported": "#28a745",
        "supported": "#5cb85c",
        "weakened": "#f0ad4e",
        "eliminated": "#d9534f",
        "indeterminate": "#6c757d",
    }.get(status, "#6c757d")


_DIAGNOSTIC_TOOLTIPS = {
    "hoop": "Hoop test: necessary but not sufficient. Failing eliminates the hypothesis; passing keeps it alive but doesn't confirm it.",
    "smoking_gun": "Smoking gun: sufficient but not necessary. Passing strongly confirms the hypothesis; failing doesn't eliminate it.",
    "doubly_decisive": "Doubly decisive: both necessary and sufficient. Passing confirms, failing eliminates.",
    "straw_in_the_wind": "Straw in the wind: neither necessary nor sufficient. Provides a small update in one direction.",
}

_STATUS_TOOLTIPS = {
    "strongly_supported": "High comparative support that passes robustness, sensitivity, residual, and hypothesis-specific diagnostic-strength gates",
    "supported": "Comparative support above prior with a target-favorable source-grounded discriminator against every declared rival",
    "weakened": "Evidence weighs against this hypothesis; posterior below prior",
    "eliminated": "Failed critical hoop or doubly decisive tests; very low posterior",
    "indeterminate": "Evidence is mixed or insufficient to move the posterior significantly",
}


def _diagnostic_badge(dtype: str) -> str:
    colors = {
        "hoop": "#17a2b8",
        "smoking_gun": "#dc3545",
        "doubly_decisive": "#6f42c1",
        "straw_in_the_wind": "#6c757d",
    }
    color = colors.get(dtype, "#6c757d")
    label = dtype.replace("_", " ").title()
    tip = _esc(_DIAGNOSTIC_TOOLTIPS.get(dtype, ""))
    return (
        f'<span class="badge" style="background:{color}" '
        f'data-bs-toggle="tooltip" data-bs-placement="top" title="{tip}">'
        f'{label}</span>'
    )


def _robustness_badge(robustness: str) -> str:
    colors = {"robust": "#28a745", "moderate": "#f0ad4e", "fragile": "#dc3545"}
    tips = {
        "robust": "Posterior driven by a few decisive evidence items with strong likelihood ratios (|log(LR)| > 1.6)",
        "moderate": "Posterior driven by a mix of strong and weak evidence",
        "fragile": "Posterior driven by accumulation of many weak evidence items (|log(LR)| < 0.7) that could individually go either way",
    }
    color = colors.get(robustness, "#6c757d")
    tip = _esc(tips.get(robustness, ""))
    return (
        f'<span class="badge" style="background:{color}" '
        f'data-bs-toggle="tooltip" data-bs-placement="top" title="{tip}">'
        f'{_esc(robustness.title())}</span>'
    )


def _status_badge(status: str) -> str:
    color = _status_color(status)
    tip = _esc(_STATUS_TOOLTIPS.get(status, ""))
    label = status.replace("_", " ").title()
    return (
        f'<span class="badge" style="background:{color}" '
        f'data-bs-toggle="tooltip" data-bs-placement="top" title="{tip}">'
        f'{_esc(label)}</span>'
    )


def _severity_badge(severity: str) -> str:
    colors = {"damaging": "#dc3545", "notable": "#f0ad4e", "minor": "#6c757d"}
    color = colors.get(severity, "#6c757d")
    return f'<span class="badge" style="background:{color}">{_esc(severity.title())}</span>'


def _th(label: str, tooltip: str = "", extra: str = "") -> str:
    """Sortable table header with optional tooltip."""
    tip_attr = ""
    if tooltip:
        tip_attr = f' data-bs-toggle="tooltip" data-bs-placement="top" title="{_esc(tooltip)}"'
    return f'<th class="sortable" role="button"{tip_attr} {extra}>{label}</th>'


def _render_narrative(text: str, ev_map: dict) -> str:
    """Render narrative with paragraph splitting, basic formatting, and evidence ID replacement."""
    paragraphs = text.split("\n\n")
    out = []
    for p in paragraphs:
        p = p.strip()
        if not p:
            continue
        escaped = _esc(p)
        # Replace **bold** patterns
        import re
        escaped = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', escaped)
        escaped = re.sub(r'\*(.+?)\*', r'<em>\1</em>', escaped)
        # Replace evidence IDs with human-readable descriptions
        for eid, ev in ev_map.items():
            esc_eid = _esc(eid)
            if esc_eid in escaped:
                desc = _esc(ev.description[:60])
                escaped = escaped.replace(
                    esc_eid,
                    f'<abbr class="text-primary" data-bs-toggle="tooltip" title="{_esc(ev.source_text[:200])}">{desc}</abbr>'
                )
        out.append(f"<p>{escaped}</p>")
    return "\n".join(out)


def _first_year(value: str | None) -> int | None:
    """Extract the first plausible four-digit year from free-text dates."""
    return _shared_first_year(value)


_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def _date_key(value: date) -> int:
    return value.year * 10000 + value.month * 100 + value.day


def _temporal_bounds(value: str | None) -> tuple[int, int] | None:
    """Return conservative earliest/latest calendar bounds for a free-text date."""

    if not value:
        return None
    lowered = value.lower()

    exact_iso = [
        date(int(year), int(month), int(day))
        for year, month, day in re.findall(
            r"\b(1[5-9]\d{2}|20\d{2})-(0?[1-9]|1[0-2])-(0?[1-9]|[12]\d|3[01])\b",
            lowered,
        )
    ]
    if exact_iso:
        return _date_key(min(exact_iso)), _date_key(max(exact_iso))

    textual_dates: list[date] = []
    for month_name, month_number in _MONTHS.items():
        for day_value, year_value in re.findall(
            rf"\b(\d{{1,2}})\s+{month_name}\s+(1[5-9]\d{{2}}|20\d{{2}})\b",
            lowered,
        ):
            textual_dates.append(
                date(int(year_value), month_number, int(day_value))
            )
    if textual_dates:
        return _date_key(min(textual_dates)), _date_key(max(textual_dates))

    iso_months = [
        (int(year), int(month))
        for year, month in re.findall(
            r"\b(1[5-9]\d{2}|20\d{2})-(0?[1-9]|1[0-2])(?!\d|-\d)",
            lowered,
        )
    ]
    if iso_months:
        starts = [date(year, month, 1) for year, month in iso_months]
        ends = [
            date(year, month, monthrange(year, month)[1])
            for year, month in iso_months
        ]
        return _date_key(min(starts)), _date_key(max(ends))

    year_range = re.search(
        r"\b(1[5-9]\d{2}|20\d{2})\s*(?:-|to)\s*(1[5-9]\d{2}|20\d{2})\b",
        lowered,
    )
    if year_range:
        start, end = sorted((int(year_range.group(1)), int(year_range.group(2))))
        return start * 10000 + 101, end * 10000 + 1231

    years = [int(year) for year in re.findall(r"\b(1[5-9]\d{2}|20\d{2})\b", lowered)]
    if years:
        return min(years) * 10000 + 101, max(years) * 10000 + 1231
    return None


def _temporal_position(value: str | None) -> int | None:
    """Return a sortable coarse date key for DAG levels."""
    year = _first_year(value)
    if year is None:
        return None
    month = 6
    day = 15
    lowered = value.lower() if value else ""

    iso_match = re.search(r"\b(1[5-9]\d{2}|20\d{2})-(\d{1,2})(?:-(\d{1,2}))?\b", lowered)
    if iso_match:
        month = int(iso_match.group(2))
        if iso_match.group(3):
            day = int(iso_match.group(3))
    else:
        for name, number in _MONTHS.items():
            if name in lowered:
                month = number
                day_match = re.search(rf"\b(\d{{1,2}})\s+{name}\b", lowered)
                if day_match:
                    day = int(day_match.group(1))
                break

    return year * 10000 + month * 100 + day


def _layout_temporal_position(primary: str | None, *context: str | None) -> int | None:
    """Return a sortable date key using contextual before/after cues for layout."""
    primary_position = _temporal_position(primary)
    context_text = " ".join(part for part in context if part)
    if not context_text:
        return primary_position
    contextual_position = _temporal_position(f"{primary or ''} {context_text}")
    if primary_position is None:
        return contextual_position
    lowered = context_text.lower()
    has_prior_cue = any(
        cue in lowered
        for cue in ("before", "prior to", "earlier than", "weeks before", "months before")
    )
    if has_prior_cue:
        # The context supplies relative order even when it does not contain a
        # machine-readable calendar date.
        year, remainder = divmod(primary_position, 10000)
        month, day = divmod(remainder, 100)
        offset_days = 31 if "months before" in lowered else 14 if "weeks before" in lowered else 1
        relative = date(year, month, day) - timedelta(days=offset_days)
        relative_position = relative.year * 10000 + relative.month * 100 + relative.day
        candidates = [relative_position]
        if contextual_position is not None:
            candidates.append(contextual_position)
        return min(candidates)
    return primary_position


def _focal_year(result: ProcessTracingResult) -> int | None:
    """Infer the outcome year for temporal-proximity reporting."""
    return _shared_focal_year(result)


def _normalized_temporal_text(
    source_date: str | None,
    normalized_year: int | None,
) -> str | None:
    """Add an explicit normalized year only when source wording lacks one."""

    if _first_year(source_date) is not None or normalized_year is None:
        return source_date
    return f"{source_date or ''} [{normalized_year}]".strip()


def _temporal_evidence_mix(
    result: ProcessTracingResult,
    top_id: str | None,
    ev_map: dict[str, Evidence],
    posteriors: dict[str, HypothesisPosterior],
) -> _TemporalAudit:
    """Summarize proximate/background evidence and background top drivers."""
    focal_year = _focal_year(result)
    counts = {
        "proximate": 0,
        "intermediate": 0,
        "background": 0,
        "downstream": 0,
        "unknown": 0,
    }
    if focal_year is None:
        counts["unknown"] = len(result.extraction.evidence)
    else:
        for ev in result.extraction.evidence:
            bucket = temporal_bucket(
                _normalized_year(ev.approximate_date, ev.normalized_year),
                focal_year,
            )
            counts[bucket] += 1

    top_driver_background: list[str] = []
    top_driver_downstream: list[str] = []
    top = posteriors.get(top_id) if top_id else None
    if focal_year is not None and top:
        for evidence_id in top.top_drivers:
            driver_ev = ev_map.get(evidence_id)
            year = (
                _normalized_year(
                    driver_ev.approximate_date,
                    driver_ev.normalized_year,
                )
                if driver_ev
                else None
            )
            bucket = temporal_bucket(year, focal_year)
            if bucket == "background":
                top_driver_background.append(evidence_id)
            elif bucket == "downstream":
                top_driver_downstream.append(evidence_id)

    return {
        "focal_year": focal_year,
        "proximate": counts["proximate"],
        "intermediate": counts["intermediate"],
        "background": counts["background"],
        "downstream": counts["downstream"],
        "unknown": counts["unknown"],
        "total": len(result.extraction.evidence),
        "top_driver_background": top_driver_background,
        "top_driver_downstream": top_driver_downstream,
    }


def _effective_evidence_count(result: ProcessTracingResult) -> tuple[float, int]:
    """Estimate effective observations after dependence-cluster pooling."""
    active_ids = {
        item.evidence_id
        for item in result.audited_testing.evidence_likelihoods
        if item.relevance > RELEVANCE_GATE
    }
    if result.bayesian.dependence_summary:
        final = result.bayesian.dependence_summary[-1]
        grouped_ids = {
            evidence_id
            for group in (
                result.audited_testing.dependence_model.groups
                if result.audited_testing.dependence_model
                else []
            )
            for evidence_id in group.evidence_ids
        }
        return final.output_effective_count, len(grouped_ids & active_ids)
    clustered: set[str] = set()
    cluster_effective = 0.0
    for cluster in result.audited_testing.dependence_clusters:
        members = [
            evidence_id
            for evidence_id in dict.fromkeys(cluster.evidence_ids)
            if evidence_id in active_ids
        ]
        if not members:
            continue
        clustered.update(members)
        k = len(members)
        cluster_effective += effective_cluster_count(
            k, cluster.dependence_strength
        )
    unclustered = len(active_ids - clustered)
    return unclustered + cluster_effective, len(clustered)


def _network_coverage(
    result: ProcessTracingResult,
    nodes: list[dict[str, object]],
    edges: list[dict[str, object]],
) -> _NetworkCoverage:
    """Summarize what the network hides or connects."""
    degree = {str(node["id"]): 0 for node in nodes}
    for edge in edges:
        source = str(edge["from"])
        target = str(edge["to"])
        degree[source] = degree.get(source, 0) + 1
        degree[target] = degree.get(target, 0) + 1
    evidence_ids = {ev.id for ev in result.extraction.evidence}
    support_groups = {"top_driver_link", "background_driver_link", "evidence_link"}
    active_update_evidence_ids = {
        str(edge["from"])
        for edge in edges
        if edge.get("group") in support_groups
    }
    active_update_evidence_count = len(active_update_evidence_ids)
    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else None
    )
    return {
        "node_count": len(nodes),
        "edge_count": len(edges),
        "isolated_node_count": sum(1 for node_id in degree if degree[node_id] == 0),
        "isolated_evidence_count": sum(1 for evidence_id in evidence_ids if degree.get(evidence_id, 0) == 0),
        "top_id": top_id,
        "top_degree": degree.get(top_id or "", 0),
        "active_update_evidence_count": active_update_evidence_count,
        "support_edges_expected": active_update_evidence_count > 0,
    }


def _assign_temporal_dag_positions(nodes: list[dict], edges: list[dict]) -> None:
    """Assign deterministic left-to-right DAG coordinates to network nodes."""
    if not nodes:
        return

    node_by_id = {str(node["id"]): node for node in nodes}
    level_spacing = 135
    row_spacing = 72
    occupied_by_level: dict[int, list[float]] = defaultdict(list)
    ordered_levels = sorted({int(node.get("level") or 0) for node in nodes})
    x_by_level = {
        level: index * level_spacing for index, level in enumerate(ordered_levels)
    }

    def node_level(node: dict) -> int:
        return int(node.get("level") or 0)

    def reserve_y(level: int, desired: float, spacing: int = row_spacing) -> float:
        used = occupied_by_level[level]
        candidates = [desired]
        for step in range(1, 24):
            candidates.extend((desired + step * spacing, desired - step * spacing))
        for candidate in candidates:
            if all(abs(candidate - existing) >= spacing * 0.72 for existing in used):
                used.append(candidate)
                return candidate
        fallback = desired + len(used) * spacing
        used.append(fallback)
        return fallback

    def pin(node: dict, y: float) -> None:
        node["x"] = x_by_level[node_level(node)]
        node["y"] = int(round(y))
        node["fixed"] = {"x": True, "y": True}

    hypothesis_nodes = sorted(
        (node for node in nodes if node.get("group") == "hypothesis"),
        key=lambda node: str(node["id"]),
    )
    hypothesis_y: dict[str, float] = {}
    if hypothesis_nodes:
        start = -((len(hypothesis_nodes) - 1) * row_spacing) / 2
        for idx, node in enumerate(hypothesis_nodes):
            y = start + idx * row_spacing
            pin(node, y)
            hypothesis_y[str(node["id"])] = y

    top_driver_targets: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        if edge.get("group") == "top_driver_link":
            top_driver_targets[str(edge["from"])].append(str(edge["to"]))

    for node_id, target_ids in sorted(top_driver_targets.items()):
        top_driver_node = node_by_id.get(node_id)
        if top_driver_node is None:
            continue
        target_ys = [hypothesis_y[target_id] for target_id in target_ids if target_id in hypothesis_y]
        desired_y = sum(target_ys) / len(target_ys) if target_ys else 0
        pin(top_driver_node, reserve_y(node_level(top_driver_node), desired_y))

    group_base_y = {
        "event": -260,
        "evidence": 250,
        "mechanism": -140,
        "actor": 380,
    }
    buckets: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for node in nodes:
        if "fixed" in node:
            continue
        buckets[(node_level(node), str(node.get("group") or ""))].append(node)

    for (level, group), bucket in sorted(buckets.items()):
        base_y = group_base_y.get(group, 0)
        start = base_y - ((len(bucket) - 1) * row_spacing) / 2
        for idx, node in enumerate(sorted(bucket, key=lambda item: str(item["id"]))):
            desired_y = start + idx * row_spacing
            pin(node, reserve_y(level, desired_y))


def _process_dag_levels(
    result: ProcessTracingResult,
    intrinsic_positions: dict[str, int],
    intrinsic_bounds: dict[str, tuple[int, int]],
) -> tuple[dict[str, int], set[tuple[str, str]]]:
    """Layer the maximal acyclic process graph and return rejected cycle edges."""

    extraction = result.extraction
    process_ids = {
        item.id for item in extraction.events
    } | {
        item.id for item in extraction.actors
    } | {
        item.id for item in extraction.mechanisms
    }
    temporal_constraints: set[tuple[str, str]] = set()
    event_ids = [item.id for item in extraction.events]
    for left_index, left_id in enumerate(event_ids):
        left_bounds = intrinsic_bounds.get(left_id)
        if left_bounds is None:
            continue
        for right_id in event_ids[left_index + 1:]:
            right_bounds = intrinsic_bounds.get(right_id)
            if right_bounds is None:
                continue
            if left_bounds[1] < right_bounds[0]:
                temporal_constraints.add((left_id, right_id))
            elif right_bounds[1] < left_bounds[0]:
                temporal_constraints.add((right_id, left_id))

    successors: dict[str, set[str]] = {
        node_id: set() for node_id in process_ids
    }
    for source_id, target_id in temporal_constraints:
        successors[source_id].add(target_id)

    def has_path(source_id: str, target_id: str) -> bool:
        pending = [source_id]
        seen: set[str] = set()
        while pending:
            node_id = pending.pop()
            if node_id == target_id:
                return True
            if node_id in seen:
                continue
            seen.add(node_id)
            pending.extend(successors[node_id] - seen)
        return False

    conflict_edges: set[tuple[str, str]] = set()
    for edge in extraction.causal_edges:
        source_id = edge.source_id
        target_id = edge.target_id
        if source_id not in process_ids or target_id not in process_ids:
            continue
        source_bounds = intrinsic_bounds.get(source_id)
        target_bounds = intrinsic_bounds.get(target_id)
        strict_conflict = (
            source_bounds is not None
            and target_bounds is not None
            and source_bounds[0] > target_bounds[1]
        )
        if strict_conflict or source_id == target_id or has_path(target_id, source_id):
            conflict_edges.add((source_id, target_id))
            continue
        successors[source_id].add(target_id)

    indegree = {node_id: 0 for node_id in process_ids}
    for targets in successors.values():
        for target_id in targets:
            indegree[target_id] += 1

    queue: list[tuple[int, str]] = []
    for node_id, degree in indegree.items():
        if degree == 0:
            heapq.heappush(
                queue,
                (intrinsic_positions.get(node_id, 99999999), node_id),
            )
    levels = {node_id: 0 for node_id in process_ids}
    visited = 0
    topological_order: list[str] = []
    while queue:
        _, node_id = heapq.heappop(queue)
        visited += 1
        topological_order.append(node_id)
        for target_id in sorted(successors[node_id]):
            levels[target_id] = max(levels[target_id], levels[node_id] + 1)
            indegree[target_id] -= 1
            if indegree[target_id] == 0:
                heapq.heappush(
                    queue,
                    (intrinsic_positions.get(target_id, 99999999), target_id),
                )
    if visited != len(process_ids):
        raise ValueError("internal error: process layout constraints are cyclic")

    # Earliest-start layering puts every undated cause in column zero. Move
    # undated nodes as late as their successors permit so mechanisms and actors
    # sit beside the events they explain without violating any DAG edge.
    horizon = max(levels.values(), default=0)
    latest = {node_id: horizon for node_id in process_ids}
    for node_id in reversed(topological_order):
        if node_id in intrinsic_positions:
            latest[node_id] = levels[node_id]
            continue
        if successors[node_id]:
            latest[node_id] = min(latest[target_id] - 1 for target_id in successors[node_id])
        latest[node_id] = max(levels[node_id], latest[node_id])
    for node_id in process_ids:
        if node_id not in intrinsic_positions:
            levels[node_id] = latest[node_id]
    return levels, conflict_edges


def _verdict_calibration_issues(
    result: ProcessTracingResult,
    posteriors: dict[str, HypothesisPosterior],
) -> list[str]:
    """Find synthesis labels that conflict with deterministic support contracts."""
    calibrated = calibrate_synthesis_verdicts(
        result.synthesis,
        result.bayesian,
        result.audited_testing,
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
                f"{verdict.hypothesis_id} is labeled "
                f"{verdict.status.replace('_', ' ')}; deterministic calibration "
                f"requires {expected.status.replace('_', ' ')}"
            )
        if verdict.posterior_robustness != expected.posterior_robustness:
            issues.append(
                f"{verdict.hypothesis_id} reports robustness "
                f"{verdict.posterior_robustness!r}, expected "
                f"{expected.posterior_robustness!r}"
            )
    return issues


def _broad_winning_hypothesis(
    result: ProcessTracingResult,
    top_id: str | None,
) -> bool:
    """Return the partition critic's typed broad/absorptive finding for the leader."""

    audit = result.partition_audit
    if audit is None or top_id is None:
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


def _render_output_quality_audit(
    result: ProcessTracingResult,
    *,
    top_id: str | None,
    top_h: Hypothesis | None,
    top_post: float,
    top_robust: str,
    posteriors: dict[str, HypothesisPosterior],
    ev_map: dict[str, Evidence],
    network_coverage: _NetworkCoverage,
) -> str:
    """Render caveats that keep the report from overstating its own evidence."""
    temporal = _temporal_evidence_mix(result, top_id, ev_map, posteriors)
    effective_count, clustered_count = _effective_evidence_count(result)
    verdict_issues = _verdict_calibration_issues(result, posteriors)
    damaging_absences = [ae for ae in result.absence.evaluations if ae.severity == "damaging"]
    total_evidence = len(result.extraction.evidence)
    active_evidence_count = len(
        [
            item
            for item in result.audited_testing.evidence_likelihoods
            if item.relevance > RELEVANCE_GATE
        ]
    )
    cluster_count = len(
        result.audited_testing.dependence_model.groups
        if result.audited_testing.dependence_model is not None
        else result.audited_testing.dependence_clusters
    )
    triage_counts = _evidence_triage_summary(result)["counts"]
    cards: list[str] = []

    if top_post >= 0.75 and top_robust == "fragile":
        cards.append(f"""
        <div class="alert alert-warning mb-2">
          <strong>High Support, Fragile.</strong>
          The top hypothesis has comparative support {_percent(top_post)}, but the robustness label is fragile.
          Treat the magnitude as provisional and read it with the sensitivity range and rank-stable flag.
        </div>""")

    bg_drivers = temporal["top_driver_background"]
    bg_driver_text = ""
    if bg_drivers:
        labels = ", ".join(_esc(eid) for eid in bg_drivers)
        bg_driver_text = (
            f"<br><strong>background top-driver:</strong> {labels}. "
            "These influential items are background context rather than proximate outcome evidence."
        )
    focal = temporal["focal_year"] if temporal["focal_year"] is not None else "not inferred"
    support_edge_note = (
        f'Top hypothesis {_esc(str(network_coverage["top_id"]))} has visual degree '
        f'{network_coverage["top_degree"]}.'
        if network_coverage["support_edges_expected"]
        else (
            "No active support edges are expected because no non-neutral corpus "
            "evidence is eligible for the current update."
        )
    )
    cards.append(f"""
    <div class="alert alert-light border mb-2">
      <strong>Temporal Evidence Mix.</strong>
      Focal year: {_esc(str(focal))}. Background: {temporal["background"]};
      intermediate: {temporal["intermediate"]}; proximate: {temporal["proximate"]};
      downstream: {temporal["downstream"]}; unknown: {temporal["unknown"]}
      (total {temporal["total"]}).{bg_driver_text}
    </div>""")

    cards.append(f"""
    <div class="alert alert-light border mb-2">
      <strong>Effective Evidence vs raw counts.</strong>
      The report lists {total_evidence} raw evidence items; {active_evidence_count} are eligible for updating after
      exclusions and exact-zero relevance neutralization. Every positive relevance value contributes continuously.
      Dependence pooling estimates about {effective_count:.1f} effective evidence
      observations across {cluster_count} declared group(s), with {clustered_count} eligible grouped item(s).
      Raw counts can overstate corroboration when items share a source,
      event, or mechanism.
    </div>""")

    cards.append(f"""
    <div class="alert alert-light border mb-2">
      <strong>Network Coverage.</strong>
      The causal network has {network_coverage["node_count"]} nodes and {network_coverage["edge_count"]} edges.
      The first view hides {network_coverage["isolated_node_count"]} isolated nodes by default, but they are
      <strong>not discarded</strong>; the network toggle restores them and the Evidence Inventory keeps the full list.
      {network_coverage["isolated_evidence_count"]} evidence item(s) currently have no visual edge because they are
      not top drivers and do not clear the displayed LR threshold. Every item has a visible analytical disposition:
      {triage_counts["excluded_from_update"]} excluded from updating, {triage_counts["low_relevance"]} zero-relevance,
      {triage_counts["near_neutral"]} near-neutral, and {triage_counts["weak_signal"]} tested weak-signal item(s).
      {support_edge_note}
    </div>""")

    if verdict_issues:
        issues = "<br>".join(_esc(issue) for issue in verdict_issues)
        cards.append(f"""
        <div class="alert alert-warning mb-2">
          <strong>Verdict Calibration.</strong>
          {issues}. Read this as a secondary mechanism caveat, not as a standalone winning explanation.
        </div>""")

    if _broad_winning_hypothesis(result, top_id):
        cards.append("""
        <div class="alert alert-warning mb-2">
          <strong>Broad Winning Hypothesis.</strong>
          The leading hypothesis is broad enough to absorb mechanisms from rivals. Interpret the win as a
          comparative umbrella explanation unless the diagnostic matrix identifies evidence that separates it
          from narrower alternatives.
        </div>""")

    if damaging_absences:
        cards.append(f"""
        <div class="alert alert-warning mb-2">
          <strong>Source-scope Absence.</strong>
          {len(damaging_absences)} damaging absence finding(s) depend on whether the input text's scope should
          contain the missing micro-evidence. Broad overview texts may omit such details even when the mechanism
          is real, so absence should be read with source-scope caution.
        </div>""")

    if not cards:
        cards.append("""
        <div class="alert alert-success mb-2">
          <strong>No major output-quality caveats triggered.</strong>
          Contract checks, temporal proximity, robustness, dependence, verdict calibration, and absence handling
          did not raise visible report warnings.
        </div>""")

    return f"""
    <div class="card mb-4 shadow-sm border-warning">
      <div class="card-header bg-warning text-dark"><h4 class="mb-0">Output Quality Audit</h4></div>
      <div class="card-body">
        <p class="small text-muted mb-3">This audit highlights conditions that can make a ranked result misleading even when the pipeline contract is valid.</p>
        {''.join(cards)}
      </div>
    </div>"""


def _evidence_signal_badge(evidence_id: str, matrix: dict[str, dict[str, float]]) -> str:
    """Render the strongest displayed Bayesian signal for one evidence item."""
    lrs = matrix.get(evidence_id, {})
    if not lrs:
        return '<span class="badge bg-secondary">not tested</span>'
    hyp_id, lr = max(
        lrs.items(),
        key=lambda item: abs(math.log(max(item[1], 0.01))),
    )
    strength = abs(math.log(max(lr, 0.01)))
    if strength < 0.01:
        return '<span class="badge bg-secondary">neutral LR 1.00</span>'
    if lr > 1:
        return f'<span class="badge bg-success">supports {_esc(hyp_id)} LR {lr:.2f}</span>'
    return f'<span class="badge bg-danger">opposes {_esc(hyp_id)} LR {lr:.2f}</span>'


def _render_temporal_timeline(
    result: ProcessTracingResult,
    *,
    include_comparative_support: bool = True,
) -> str:
    """Render a chronological table of extracted events and evidence."""
    hyp_ids = [h.id for h in result.hypothesis_space.hypotheses]
    matrix = dict(lr_matrix(result.audited_testing, hyp_ids))
    top_driver_for: dict[str, list[str]] = {}
    if include_comparative_support:
        for posterior in result.bayesian.posteriors:
            for evidence_id in posterior.top_drivers:
                top_driver_for.setdefault(evidence_id, []).append(
                    posterior.hypothesis_id
                )

    edge_counts: dict[str, list[str]] = {}
    for edge in result.extraction.causal_edges:
        edge_counts.setdefault(edge.source_id, []).append(f"out: {edge.relationship}")
        edge_counts.setdefault(edge.target_id, []).append(f"in: {edge.relationship}")

    timeline_rows: list[tuple[tuple[int, int, str], str]] = []
    for event in result.extraction.events:
        year = _first_year(event.date)
        date_label = event.date or "unknown"
        role = "; ".join(edge_counts.get(event.id, [])) or "no extracted causal edge"
        row = f"""
        <tr>
          <td>{_esc(date_label)}</td>
          <td><span class="badge bg-primary">Event</span></td>
          <td><code>{_esc(event.id)}</code><br>{_esc(event.description)}</td>
          <td class="small">{_esc(role)}</td>
        </tr>"""
        timeline_rows.append(((1 if year is None else 0, year or 9999, event.id), row))

    for evidence in result.extraction.evidence:
        year = _normalized_year(
            evidence.approximate_date,
            evidence.normalized_year,
        )
        date_label = evidence.approximate_date or "unknown"
        type_class = "bg-info" if evidence.evidence_type == "empirical" else "bg-warning text-dark"
        top_driver_badges = "".join(
            f' <span class="badge bg-dark">top driver {_esc(hyp_id)}</span>'
            for hyp_id in top_driver_for.get(evidence.id, [])
        )
        row = f"""
        <tr>
          <td>{_esc(date_label)}</td>
          <td><span class="badge {type_class}">{_esc(evidence.evidence_type.title())}</span></td>
          <td><code>{_esc(evidence.id)}</code><br>{_esc(evidence.description)}{top_driver_badges}</td>
          <td class="small">{_evidence_signal_badge(evidence.id, matrix)}</td>
        </tr>"""
        timeline_rows.append(((1 if year is None else 0, year or 9999, evidence.id), row))

    rows = "".join(row for _, row in sorted(timeline_rows, key=lambda item: item[0]))
    return f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Temporal Causal Timeline</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#timelineBody">Collapse</button>
      </div>
      <div class="collapse show" id="timelineBody">
      <div class="card-body">
        <p class="small text-muted">Extracted events and evidence are ordered by date before the network view. Temporal order is necessary for causal interpretation but is not sufficient by itself; use this with the diagnostic matrix and evidence links.</p>
        <div class="table-responsive" style="max-height:520px;overflow:auto">
          <table class="table table-sm table-striped sortable-table" id="timeline-table">
            <thead><tr>
              {_th("Date")}
              {_th("Type")}
              {_th("Item")}
              {_th("Causal/Bayesian signal")}
            </tr></thead>
            <tbody>{rows}</tbody>
          </table>
        </div>
      </div>
      </div>
    </div>"""


def _diagnostic_strength_summary(result: ProcessTracingResult) -> dict[str, int | float]:
    """Summarize diagnostic strength of evidence likelihood vectors."""
    if result.partition_audit is None:
        return {
            "decisive": 0,
            "moderate": 0,
            "independent_moderate_units": 0,
            "weak": 0,
            "near_neutral": len(result.audited_testing.evidence_likelihoods),
            "max_log_lr": 0.0,
        }
    stats = diagnostic_strength_stats(
        result.audited_testing,
        [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses],
        result.partition_audit,
    )
    return {
        "decisive": stats["decisive_items"],
        "moderate": stats["moderate_items"],
        "independent_moderate_units": stats["independent_moderate_units"],
        "weak": stats["weak_items"],
        "near_neutral": stats["near_neutral_items"],
        "max_log_lr": stats["max_log_lr"],
    }


def _evidence_triage_summary(result: ProcessTracingResult) -> dict[str, Any]:
    """Classify extracted evidence by how it is used in the current analysis."""
    focal_year = _focal_year(result)
    hyp_ids = [h.id for h in result.hypothesis_space.hypotheses]
    matrix = dict(lr_matrix(result.audited_testing, hyp_ids))
    by_item = {item.evidence_id: item for item in result.audited_testing.evidence_likelihoods}
    readout = inference_readout_for_result(result)
    top_driver_ids = (
        {
            evidence_id
            for posterior in result.bayesian.posteriors
            for evidence_id in posterior.top_drivers
        }
        if readout.normalized_comparative_support_available
        else set()
    )
    exclusions = {
        exclusion.evidence_id: exclusion
        for exclusion in result.audited_testing.evidence_exclusions
    }
    counts = {
        "excluded_from_update": 0,
        "top_driver": 0,
        "displayed_discriminator": 0,
        "background_weak_signal": 0,
        "low_relevance": 0,
        "near_neutral": 0,
        "weak_signal": 0,
        "not_tested": 0,
    }
    labels = {
        "excluded_from_update": "Excluded from update",
        "top_driver": "Top driver",
        "displayed_discriminator": "Displayed discriminator",
        "background_weak_signal": "Background weak signal",
        "low_relevance": "Zero relevance",
        "near_neutral": "Near-neutral",
        "weak_signal": "Tested weak signal",
        "not_tested": "Not tested",
    }
    actions = {
        "excluded_from_update": "Retain for provenance; do not count again in the likelihood update.",
        "top_driver": (
            "Audit exact anchoring, temporal proximity, dependence, and bearing on "
            "the named rival contrast before treating this accepted-corpus item as "
            "mechanism evidence."
        ),
        "displayed_discriminator": "Check whether the signal is independent or shares a source/mechanism with other items.",
        "background_weak_signal": "Keep as enabling context unless paired with proximate mechanism traces.",
        "low_relevance": "Neutral by construction; revise relevance only with a source-grounded justification.",
        "near_neutral": "Move to inventory/context unless a new hypothesis makes it discriminating.",
        "weak_signal": "Retain as tested inventory; seek a sharper pre-specified discriminator before relying on it.",
        "not_tested": "Repair test coverage before interpreting the result.",
    }
    samples: dict[str, list[str]] = {key: [] for key in counts}
    dispositions: dict[str, str] = {}

    for evidence in result.extraction.evidence:
        item = by_item.get(evidence.id)
        lrs = matrix.get(evidence.id, {})
        max_strength = max(
            (abs(math.log(max(lr, 0.01))) for lr in lrs.values()),
            default=0.0,
        )
        displayed = evidence.id in top_driver_ids or any(
            not (0.67 <= lr <= 1.5) for lr in lrs.values()
        )
        year = _normalized_year(
            evidence.approximate_date,
            evidence.normalized_year,
        )
        if evidence.id in exclusions:
            bucket = "excluded_from_update"
        elif item is None:
            bucket = "not_tested"
        elif item.relevance <= 0.0:
            bucket = "low_relevance"
        elif max_strength <= 0.1:
            bucket = "near_neutral"
        elif evidence.id in top_driver_ids:
            bucket = "top_driver"
        elif displayed:
            bucket = "displayed_discriminator"
        elif focal_year is not None and year is not None and year < focal_year - 5:
            bucket = "background_weak_signal"
        else:
            bucket = "weak_signal"

        counts[bucket] += 1
        dispositions[evidence.id] = bucket
        if len(samples[bucket]) < 3:
            samples[bucket].append(f"{evidence.id}: {evidence.description[:80]}")

    return {
        "counts": counts,
        "labels": labels,
        "actions": actions,
        "samples": samples,
        "dispositions": dispositions,
    }


def _render_academic_review(
    result: ProcessTracingResult,
    *,
    top_id: str | None,
    top_h: Hypothesis | None,
    top_post: float,
    top_robust: str,
    posteriors: dict[str, HypothesisPosterior],
    ev_map: dict[str, Evidence],
    network_coverage: _NetworkCoverage,
) -> str:
    """Render a corpus-conditional methods critique with concrete next steps."""
    temporal = _temporal_evidence_mix(result, top_id, ev_map, posteriors)
    diagnostic = _diagnostic_strength_summary(result)
    verdict_issues = _verdict_calibration_issues(result, posteriors)
    broad_winner = _broad_winning_hypothesis(result, top_id)
    triage = _evidence_triage_summary(result)
    source_packet = result.source_packet
    source_coverage = result.source_coverage
    if source_packet is None:
        source_scope_status = (
            "No accepted source-packet contract is stored with this result."
        )
        source_scope_recommendation = (
            "Claims are conditional on the supplied text. Build or load a source "
            "packet only when extending beyond this accepted-source critique."
        )
    else:
        source_kinds = ", ".join(source_packet.source_kinds) or "unspecified"
        if source_coverage is None:
            coverage_phrase = "source coverage was not computed"
        else:
            coverage_phrase = (
                f"{source_coverage.sources_with_evidence}/"
                f"{source_coverage.source_count} packet source(s) represented "
                "in extracted evidence"
            )
        source_scope_status = (
            f"Source packet accepted for {source_packet.case_name}: "
            f"{source_packet.source_count} source(s), kinds: {source_kinds}; "
            f"high-priority gaps: {source_packet.unresolved_high_priority_gap_count} unresolved "
            f"of {source_packet.high_priority_gap_count}; "
            f"{coverage_phrase}."
        )
        if source_packet.unresolved_high_priority_gap_count:
            gap_text = ", ".join(source_packet.high_priority_gaps)
            source_scope_recommendation = (
                f"Do not treat this as a flaw in the given-source critique. Treat "
                f"it as a claim-scope limit: resolve or explicitly accept these "
                f"gaps before broader publication-strength claims: {gap_text}."
            )
        else:
            source_scope_recommendation = (
                "Use the packet to constrain absence claims and verify that extracted "
                "evidence quotes come from the represented source groups."
            )
    triage_counts = triage["counts"]
    triage_rows = "".join(
        f"""
        <tr>
          <td><strong>{_esc(triage['labels'][key])}</strong></td>
          <td>{count}</td>
          <td>{_esc('; '.join(triage['samples'][key]) or 'None')}</td>
          <td>{_esc(triage['actions'][key])}</td>
        </tr>"""
        for key, count in triage_counts.items()
    )
    total_evidence = temporal["total"] or 1
    proximate_share = temporal["proximate"] / total_evidence
    high_fragile = top_post >= 0.75 and top_robust == "fragile"
    top_verdict = next(
        (verdict for verdict in result.synthesis.verdicts if verdict.hypothesis_id == top_id),
        None,
    )
    top_status = top_verdict.status if top_verdict is not None else "indeterminate"
    confident_causal_claim = top_status in {"supported", "strongly_supported"}
    source_scope_blockers: list[str] = []
    given_source_blockers: list[str] = []
    evidence_development_needs: list[str] = []

    methodology_issues: list[str] = []
    try:
        from pt.pass_hypothesize import (
            refinement_evidence_delta,
            require_generation_view_integrity,
            require_hypothesis_exposure_integrity,
            validate_hypothesis_provenance,
        )
        from pt.pass_partition import partition_blockers
        from pt.pass_test import (
            post_selection_reason_for_design,
            require_evidence_exclusion_integrity,
        )

        if (
            result.partition_audit is None
            or result.partition_resolution is None
            or result.partition_resolution.status != "accepted"
            or partition_blockers(result.hypothesis_space, result.partition_audit)
        ):
            methodology_issues.append("partition not accepted")
        elif (
            not result.partition_resolution.attempts
            or any(
                attempt.hypothesis_space is None
                for attempt in result.partition_resolution.attempts
            )
            or result.partition_resolution.attempts[-1].hypothesis_space
            != result.hypothesis_space
        ):
            methodology_issues.append("partition candidate lineage incomplete")
        if (
            result.inference_design is None
            or result.hypothesis_generation_view is None
            or result.inference_status == "legacy_unclassified"
        ):
            methodology_issues.append("inference exposure lineage missing")
        else:
            validate_hypothesis_provenance(
                result.extraction,
                result.hypothesis_space,
                result.hypothesis_generation_view,
            )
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
        if result.prior_specification is None:
            methodology_issues.append("prior provenance missing")
        else:
            result.prior_specification.validate_for(
                [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses],
                [evidence.id for evidence in result.extraction.evidence],
            )
            require_evidence_exclusion_integrity(
                result.audited_testing,
                result.hypothesis_space,
                result.prior_specification.evidence_ids,
                result.post_selection_evidence_ids,
                {item.id for item in result.extraction.evidence},
                post_selection_reason_for_design(result.inference_design),
            )
        if any(cluster.lineage_type is None for cluster in result.audited_testing.dependence_clusters):
            methodology_issues.append("dependence lineage missing")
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
            methodology_issues.append("refinement transition inconsistent")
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
        if result.synthesis.rank_stability != expected_rank_stability:
            methodology_issues.append("synthesis rank-stability contract inconsistent")
    except ValueError as exc:
        methodology_issues.append(str(exc))
    given_source_blockers.extend(f"methodology integrity: {issue}" for issue in methodology_issues)
    if source_packet is None:
        source_scope_blockers.append("source scope is not bounded by a source packet")
    elif source_packet is not None and (
        source_packet.source_count < 3
        or source_packet.unresolved_high_priority_gap_count > 0
        or source_packet.limitations
    ):
        source_scope_blockers.append("source-packet gaps or limitations")
    if source_packet is not None and source_coverage is None:
        given_source_blockers.append("accepted-source coverage not computed")
    elif source_coverage is not None and (
        source_coverage.sources_with_evidence < source_coverage.source_count
        or source_coverage.unconfigured_source_ids
        or source_coverage.unassigned_evidence_ids
    ):
        given_source_blockers.append("accepted-source coverage gaps")
    if diagnostic["decisive"] == 0 and diagnostic["moderate"] == 0:
        evidence_development_needs.append("no moderate or decisive accepted-corpus discriminator")
        if confident_causal_claim:
            given_source_blockers.append("supported claim rests only on weak diagnostic tests")
    elif diagnostic["decisive"] == 0:
        evidence_development_needs.append("no decisive accepted-corpus process trace")
    if (
        top_status == "strongly_supported"
        and top_id is not None
        and result.partition_audit is not None
    ):
        favorable = favorable_diagnostic_strength_stats(
            result.audited_testing,
            [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses],
            top_id,
            result.partition_audit,
        )
        blockers = strong_support_blockers(top_id, result.bayesian, favorable)
        if blockers:
            given_source_blockers.append(
                "strong-support contract: " + "; ".join(blockers)
            )
    if proximate_share < 0.20:
        evidence_development_needs.append("thin proximate evidence")
        if confident_causal_claim:
            given_source_blockers.append("supported claim lacks sufficient proximate evidence")
    if temporal["top_driver_background"]:
        evidence_development_needs.append("background top drivers")
        if confident_causal_claim:
            given_source_blockers.append("supported claim is driven by background evidence")
    if temporal["top_driver_downstream"]:
        evidence_development_needs.append(
            "downstream top drivers require explicit trace-production interpretation"
        )
    if broad_winner and not methodology_issues:
        evidence_development_needs.append("leading configuration is substantively broad; preserve pairwise discrimination")
    if high_fragile:
        evidence_development_needs.append("high comparative support remains fragile")
    if verdict_issues:
        given_source_blockers.append("verdict calibration")
    optimal_given_sources = not given_source_blockers
    rows = [
        (
            "Extraction and provenance",
            f"{len(result.extraction.evidence)} evidence items extracted; {network_coverage['isolated_evidence_count']} currently have no displayed graph edge.",
            "Classify every evidence item as mechanism trace, background condition, context, discarded, or pending-test evidence; preserve source quote and date confidence.",
        ),
        (
            "Hypothesis space",
            "The leading hypothesis is broad or absorptive." if broad_winner else "Leading hypothesis is not flagged as broad or absorptive; rival mechanisms are visibly separated.",
            "Split broad hypotheses when flagged; otherwise preserve pairwise discriminators and keep overlap visible in synthesis.",
        ),
        (
            "Diagnostic tests",
            f"Diagnostic strength: {diagnostic['decisive']} decisive, {diagnostic['moderate']} moderate across {diagnostic['independent_moderate_units']} dependence-distinct units, {diagnostic['weak']} weak, {diagnostic['near_neutral']} near-neutral items.",
            "Pre-register hoop and smoking-gun tests before likelihood scoring; seek direct traces unlikely under rival hypotheses when decisive counts are low.",
        ),
        (
            "Temporal process sequence",
            f"Year-level buckets: {temporal['background']} background, {temporal['intermediate']} intermediate, {temporal['proximate']} proximate, {temporal['downstream']} downstream, and {temporal['unknown']} unknown; background top drivers: {len(temporal['top_driver_background'])}.",
            "Construct and preserve a dated mechanism sequence for the final decision window; distinguish enabling background from proximate causal action.",
        ),
        (
            "Bayesian update and dependence",
            f"Top hypothesis {top_id or 'N/A'} has comparative support {_percent(top_post)} with robustness {top_robust}.",
            "Treat high-support fragile results as rankings, not calibrated truth probabilities; audit dependence clusters and rerun sensitivity after adding stronger traces.",
        ),
        (
            "Absence, counterfactuals, and scope",
            f"{sum(1 for ae in result.absence.evaluations if ae.severity == 'damaging')} damaging absence finding(s); source scope determines whether absence is meaningful.",
            "Specify the archive or source genre where the missing trace should appear; add counterfactual evidence on failed alternatives and non-events.",
        ),
        (
            "Synthesis and claims",
            f"{len(verdict_issues)} verdict calibration issue(s) detected.",
            "Phrase conclusions as exploratory under the present corpus; separate mechanism plausibility from publication-strength causal identification.",
        ),
    ]
    row_html = "".join(
        f"""
        <tr>
          <td><strong>{_esc(output)}</strong></td>
          <td>{_esc(critique)}</td>
          <td>{_esc(recommendation)}</td>
        </tr>"""
        for output, critique, recommendation in rows
    )
    if source_packet is None:
        packet_html = """
        <h5>Source Material Available to Review</h5>
        <p class="small text-muted">No source packet is stored in this result. Source-scope
        caps therefore depend on extracted evidence and synthesis limitations. The
        given-source critique is conditional on the supplied input text.</p>"""
    else:
        packet_limitations = "; ".join(source_packet.limitations) or "None stated"
        packet_gaps = "; ".join(source_packet.high_priority_gaps) or "None"
        packet_groups = ", ".join(source_packet.source_groups) or "No groups specified"
        packet_path = source_packet.source_packet_path or "not stored"
        packet_html = f"""
        <h5>Source Material Available to Review</h5>
        <p class="small text-muted">The corpus-conditional critique below uses
        this accepted source material and the source coverage
        table. Known gaps are claim-scope caveats, not automatic failures of the
        analysis given these sources.</p>
        <div class="table-responsive">
          <table class="table table-sm table-bordered">
            <tbody>
              <tr><th>Case</th><td>{_esc(source_packet.case_name)}</td></tr>
              <tr><th>Focal Window</th><td>{_esc(source_packet.focal_window)}</td></tr>
              <tr><th>Outcome</th><td>{_esc(source_packet.outcome)}</td></tr>
              <tr><th>Sources</th><td>{source_packet.source_count} source(s); groups: {_esc(packet_groups)}; kinds: {_esc(', '.join(source_packet.source_kinds) or 'unspecified')}</td></tr>
              <tr><th>Known Gaps</th><td>{source_packet.known_gap_count} total; high priority: {_esc(packet_gaps)}; unresolved high priority: {source_packet.unresolved_high_priority_gap_count}</td></tr>
              <tr><th>Pre-specified Tests</th><td>{source_packet.pre_specified_test_count}</td></tr>
              <tr><th>Packet Limitations</th><td>{_esc(packet_limitations)}</td></tr>
              <tr><th>Packet Path</th><td>{_esc(packet_path)}</td></tr>
            </tbody>
          </table>
        </div>
        <p class="small text-muted">Interpretation rule: the packet governs source scope,
        observability, and missing-source claims. Packet metadata is not itself evidence;
        evidence still must appear in the input text and likelihood matrix.</p>"""
        if source_packet.source_gap_dispositions:
            disposition_rows = "".join(
                f"""
                <tr>
                  <td>{_esc(disposition.missing_source_class)}</td>
                  <td>{_esc(disposition.status)}</td>
                  <td class="small">{_esc(', '.join(disposition.relevant_source_ids) or 'None')}</td>
                  <td class="small">{_esc(disposition.claim_implications)}</td>
                  <td class="small">{_esc(disposition.disposition_reason)}</td>
                </tr>"""
                for disposition in source_packet.source_gap_dispositions
            )
            packet_html += f"""
            <h5>Source Gap Dispositions</h5>
            <p class="small text-muted">Dispositions distinguish acquired evidence,
            partial mitigation, unresolved source classes, unavailable sources, and
            explicitly accepted limits. Partial mitigation does not clear
            publication-strength claim-scope caps.</p>
            <div class="table-responsive">
              <table class="table table-sm table-bordered">
                <thead><tr>
                  <th>Source Gap</th>
                  <th>Status</th>
                  <th>Relevant Sources</th>
                  <th>Claim Implications</th>
                  <th>Reason</th>
                </tr></thead>
                <tbody>{disposition_rows}</tbody>
              </table>
            </div>"""
    segmented_source = result.segmented_source
    if segmented_source is None:
        transport_html = """
        <h5>Source Transport</h5>
        <p class="small text-muted">This run used the native plain-text input path;
        no producer-owned segmentation contract is stored.</p>"""
    else:
        transport_html = f"""
        <h5>Source Transport</h5>
        <p class="small text-muted">Pass 1 used a strict, digest-replayed upstream
        source partition. Atoms and work units establish source custody and prompt
        bounds; they are not evidence observations and do not add likelihood weight.</p>
        <div class="table-responsive">
          <table class="table table-sm table-bordered">
            <tbody>
              <tr><th>Producer revision</th><td><code>{_esc(segmented_source.producer_revision)}</code></td></tr>
              <tr><th>Source document</th><td><code>{_esc(segmented_source.source_document_id)}</code></td></tr>
              <tr><th>Segmentation plan</th><td><code>{_esc(segmented_source.segmentation_plan_id)}</code></td></tr>
              <tr><th>Atoms / work units</th><td>{segmented_source.atom_count} / {segmented_source.work_unit_count}</td></tr>
              <tr><th>Maximum work-unit characters</th><td>{segmented_source.maximum_work_unit_characters:,}</td></tr>
            </tbody>
          </table>
        </div>"""
    if source_coverage is None:
        coverage_html = """
        <h5>Packet Source Coverage</h5>
        <p class="small text-muted">No packet source coverage report is stored in this result.</p>"""
    else:
        coverage_rows = "".join(
            f"""
            <tr>
              <td><code>{_esc(item.source_id)}</code></td>
              <td>{_esc(item.title)}</td>
              <td>{_esc(item.status)}</td>
              <td>{item.input_marker_hits}</td>
              <td>{item.evidence_count}</td>
              <td class="small">{_esc(', '.join(item.evidence_ids[:8]) or 'None')}</td>
            </tr>"""
            for item in source_coverage.items
        )
        unassigned = ", ".join(source_coverage.unassigned_evidence_ids[:12]) or "None"
        coverage_html = f"""
        <h5>Packet Source Coverage</h5>
        <p class="small text-muted">Coverage is matched from exact packet text markers in
        the input text and extracted evidence quotes. It is provenance plumbing, not a
        semantic judgment about evidentiary quality.</p>
        <div class="table-responsive">
          <table class="table table-sm table-bordered">
            <thead><tr>
              <th>Source ID</th>
              <th>Title</th>
              <th>Status</th>
              <th>Input Marker Hits</th>
              <th>Evidence Count</th>
              <th>Evidence IDs</th>
            </tr></thead>
            <tbody>{coverage_rows}</tbody>
          </table>
        </div>
        <p class="small text-muted">Assigned evidence:
        {source_coverage.assigned_evidence_count}/{source_coverage.evidence_count};
        unassigned evidence sample: {_esc(unassigned)}</p>"""
    given_source_steps = [
        "Freeze a sharper research question and focal decision window.",
        "Split broad hypotheses and define pairwise discriminators before testing.",
        "Collect proximate dated traces for the decisive sequence.",
        "Rerun likelihood scoring, dependence clustering, sensitivity, and this audit.",
        "Only then upgrade the given-source analysis from exploratory ranking to a stronger conditional claim.",
    ]
    source_scope_steps = [
        "Keep the current conclusions explicitly conditional on the accepted source set.",
        "Acquire, add, or explicitly disposition the high-priority source gaps before claims that exceed the current corpus.",
        "After source changes, rerun extraction through audit rather than treating packet metadata as evidence.",
    ]
    steps_html = "".join(f"<li>{_esc(step)}</li>" for step in given_source_steps)
    source_steps_html = "".join(f"<li>{_esc(step)}</li>" for step in source_scope_steps)
    given_blockers_html = "".join(f"<li>{_esc(blocker)}</li>" for blocker in given_source_blockers)
    source_blockers_html = "".join(f"<li>{_esc(blocker)}</li>" for blocker in source_scope_blockers)
    evidence_needs_html = "".join(
        f"<li>{_esc(need)}</li>" for need in evidence_development_needs
    ) or "<li>No unresolved evidentiary-resolution need detected.</li>"
    if optimal_given_sources:
        status_text = (
            "The methodological application clears the given-source critique gate. This is not "
            "a claim of historical truth, source completeness, or decisive evidentiary resolution; "
            "it means the accepted partition, provenance, updating, calibration, and report "
            "contracts are coherent conditional on the accepted source set."
        )
        gate_html = """
        <div class="alert alert-success">
          <strong>Automated Contract Check:</strong> complete for the accepted-source run.
          No structural blocker detected. Independent disciplinary argument quality and historical
          truth are not assessed by this check.
        </div>"""
        proceed_html = (
            "<p class=\"small mb-2\">No required report/model iteration remains for the "
            "accepted-source critique. The following items can improve evidentiary resolution "
            "without changing the recorded contract-coverage result.</p>"
        )
    else:
        status_text = (
            "Exploratory process-tracing output under the accepted sources. The critique below "
            "evaluates the analysis given the current corpus; source-scope limits are recorded "
            "separately as claim-strength caveats."
        )
        gate_html = f"""
        <div class="alert alert-danger">
          <strong>Automated Contract Check:</strong> incomplete for the given-source critique. Next iteration mode:
          <strong>repair analysis or design stronger traces</strong>. Conditional-analysis blockers:
          <ul class="mb-0">{given_blockers_html}</ul>
        </div>"""
        proceed_html = f"<ol>{steps_html}</ol>"
    if source_scope_blockers:
        source_scope_html = f"""
        <div class="alert alert-warning">
          <strong>Claim-Scope Caveat:</strong> the critique above is conditional on the accepted
          source set. These source-scope limits cap broader publication-strength claims, but
          they are not themselves criticisms of whether the analysis is coherent given the
          supplied sources:
          <ul class="mb-0">{source_blockers_html}</ul>
          <p class="small mb-0 mt-2">Accepted-source status: {_esc(source_scope_status)}</p>
          <p class="small mb-0 mt-2">{_esc(source_scope_recommendation)}</p>
        </div>"""
    else:
        source_scope_html = f"""
        <div class="alert alert-success">
          <strong>Claim-Scope Caveat:</strong> no separate source-scope blocker is active beyond
          the accepted-source critique. Accepted-source status: {_esc(source_scope_status)}
          {_esc(source_scope_recommendation)}
        </div>"""
    card_border = "border-success" if optimal_given_sources else "border-danger"
    header_class = "bg-success" if optimal_given_sources else "bg-danger"
    return f"""
    <div class="card mb-4 shadow-sm {card_border}">
      <div class="card-header {header_class} text-white"><h4 class="mb-0">Corpus-Conditional Methodology Review</h4></div>
      <div class="card-body">
        <p><strong>Current scholarly status:</strong> {_esc(status_text)}</p>
        {gate_html}
        {source_scope_html}
        {packet_html}
        {transport_html}
        {coverage_html}
        <h5>Recommendations by Pipeline Output</h5>
        <div class="table-responsive">
          <table class="table table-sm table-bordered">
            <thead><tr>
              <th>Output</th>
              <th>Corpus-conditional critique</th>
              <th>How to improve</th>
            </tr></thead>
            <tbody>{row_html}</tbody>
          </table>
        </div>
        <h5>Evidence Triage</h5>
        <div class="table-responsive">
          <table class="table table-sm table-bordered">
            <thead><tr>
              <th>Class</th>
              <th>Count</th>
              <th>Examples</th>
              <th>Next action</th>
            </tr></thead>
            <tbody>{triage_rows}</tbody>
          </table>
        </div>
        <h5>Recommended Next Steps</h5>
        {proceed_html}
        <h5>Evidence Development</h5>
        <p class="small text-muted">These needs describe what additional evidence could clarify
        the process trace. They block a confident claim only when the synthesis currently makes
        one; an explicitly indeterminate conclusion may still be methodologically optimal given
        the accepted corpus.</p>
        <ul>{evidence_needs_html}</ul>
        <h5>When Extending Beyond These Sources</h5>
        <ol>{source_steps_html}</ol>
      </div>
    </div>"""


def _build_vis_data(
    result: ProcessTracingResult,
    *,
    include_comparative_support: bool = True,
) -> tuple[list[dict], list[dict]]:
    """Build vis.js nodes and edges including evidence-hypothesis links."""
    nodes: list[dict[str, object]] = []
    edges: list[dict[str, object]] = []
    ext = result.extraction
    posteriors = {p.hypothesis_id: p.final_posterior for p in result.bayesian.posteriors}
    posterior_objs = {p.hypothesis_id: p for p in result.bayesian.posteriors}
    evidence_triage = _evidence_triage_summary(result)
    evidence_dispositions = evidence_triage["dispositions"]
    evidence_colors = {
        "excluded_from_update": "#9ca3af",
        "top_driver": "#c2413b",
        "displayed_discriminator": "#df6b4f",
        "background_weak_signal": "#9a7b4f",
        "low_relevance": "#b7bdc6",
        "near_neutral": "#cdd2d8",
        "weak_signal": "#8d99a6",
        "not_tested": "#111827",
    }
    node_ids: set[str] = set()
    node_levels: dict[str, int] = {}
    intrinsic_positions: dict[str, int] = {}
    intrinsic_bounds: dict[str, tuple[int, int]] = {}
    for event_item in ext.events:
        temporal_text = _normalized_temporal_text(
            event_item.date,
            event_item.normalized_year,
        )
        position = _temporal_position(temporal_text)
        if position is not None:
            intrinsic_positions[event_item.id] = position
        bounds = _temporal_bounds(temporal_text)
        if bounds is not None:
            intrinsic_bounds[event_item.id] = bounds
    for evidence_item in ext.evidence:
        temporal_text = _normalized_temporal_text(
            evidence_item.approximate_date,
            evidence_item.normalized_year,
        )
        position = _layout_temporal_position(
            temporal_text,
            evidence_item.description,
            evidence_item.source_text,
        )
        if position is not None:
            intrinsic_positions[evidence_item.id] = position
        bounds = _temporal_bounds(temporal_text)
        if bounds is not None:
            intrinsic_bounds[evidence_item.id] = bounds
    dated_positions = sorted({
        position for position in intrinsic_positions.values()
    })
    # Leave an intermediate column between dated observations for undated actors
    # and mechanisms whose position is inferred from incident process edges.
    level_by_position = {
        position: idx * 2 for idx, position in enumerate(dated_positions)
    }
    unknown_temporal_level = len(level_by_position) * 2

    def position_level(pos: int | None) -> int:
        if pos is None:
            return unknown_temporal_level
        return level_by_position.get(pos, unknown_temporal_level)

    def temporal_level(value: str | None) -> int:
        return position_level(_temporal_position(value))

    process_levels, process_order_conflicts = _process_dag_levels(
        result, intrinsic_positions, intrinsic_bounds
    )
    hypothesis_level = max(
        unknown_temporal_level,
        max(process_levels.values(), default=0),
    ) + 2

    for e in ext.events:
        level = process_levels.get(e.id, temporal_level(e.date))
        nodes.append({
            "id": e.id,
            "label": f"{e.date or 'undated'}\n{e.description[:18]}",
            "title": _esc(e.description),
            "color": "#66b3ff", "shape": "dot", "size": 15, "group": "event",
            "level": level,
        })
        node_ids.add(e.id)
        node_levels[e.id] = level

    for a in ext.actors:
        level = process_levels.get(a.id, unknown_temporal_level)
        nodes.append({
            "id": a.id, "label": a.name[:30], "title": _esc(a.description),
            "color": "#ff99cc", "shape": "dot", "size": 12, "group": "actor",
            "level": level,
        })
        node_ids.add(a.id)
        node_levels[a.id] = level

    for ev in ext.evidence:
        level = position_level(_layout_temporal_position(ev.approximate_date, ev.description, ev.source_text))
        disposition = evidence_dispositions.get(ev.id, "not_tested")
        disposition_label = evidence_triage["labels"][disposition]
        nodes.append({
            "id": ev.id,
            "label": ev.description[:24],
            "title": _esc(
                f"Disposition: {disposition_label}\nSource: {ev.source_id or 'unassigned'}\n"
                f"Span: {ev.source_span_id or 'legacy/unassigned'}\n"
                f"Exact anchor: {ev.source_quote or 'legacy/unavailable'}\n"
                f"{ev.source_text[:200]}"
            ),
            "color": evidence_colors[disposition],
            "shape": "diamond",
            "size": 10,
            "group": "evidence",
            "triage": disposition,
            "hidden": True,
            "level": level,
        })
        node_ids.add(ev.id)
        node_levels[ev.id] = level

    for m in ext.mechanisms:
        level = process_levels.get(m.id, unknown_temporal_level)
        nodes.append({
            "id": m.id, "label": m.description[:18], "title": _esc(m.description),
            "color": "#99ff99", "shape": "dot", "size": 12, "group": "mechanism",
            "level": level,
        })
        node_ids.add(m.id)
        node_levels[m.id] = level

    for h in result.hypothesis_space.hypotheses:
        post = posteriors.get(h.id, 0)
        size = 15 + post * 30 if include_comparative_support else 18
        hypothesis_title = h.description
        if include_comparative_support:
            hypothesis_title += f"\nComparative support: {_percent(post)}"
        nodes.append({
            "id": h.id, "label": f"{h.id}: {h.description[:18]}",
            "title": _esc(hypothesis_title),
            "color": "#ffcc00", "shape": "star", "size": int(size),
            "group": "hypothesis", "hidden": True, "level": hypothesis_level,
        })
        node_ids.add(h.id)
        node_levels[h.id] = hypothesis_level

    # Causal edges from extraction
    for ce in ext.causal_edges:
        if ce.source_id in node_ids and ce.target_id in node_ids:
            source_bounds = intrinsic_bounds.get(ce.source_id)
            target_bounds = intrinsic_bounds.get(ce.target_id)
            temporal_conflict = (
                source_bounds is not None
                and target_bounds is not None
                and source_bounds[0] > target_bounds[1]
            ) or (ce.source_id, ce.target_id) in process_order_conflicts
            support_lines: list[str] = []
            if ce.support_evidence_ids:
                support_lines.append(
                    "Evidence support: " + ", ".join(ce.support_evidence_ids)
                )
            if ce.support_source_span_id:
                direct_source = ce.support_source_id or "unpacketized source"
                support_lines.append(
                    f"Direct source: {direct_source} / {ce.support_source_span_id}"
                )
            if ce.support_quote:
                support_lines.append(f'Exact anchor: "{ce.support_quote}"')
            edge_title = ce.relationship
            if support_lines:
                edge_title += "\n" + "\n".join(support_lines)
            edges.append({
                "from": ce.source_id, "to": ce.target_id,
                "arrows": "to",
                "color": {"color": "#b23a48" if temporal_conflict else "#5f6670", "opacity": 0.82 if temporal_conflict else 0.78},
                "width": 1.5 if temporal_conflict else 1.6,
                "dashes": temporal_conflict,
                "hidden": temporal_conflict,
                "title": _esc(
                    "Temporal/DAG-order warning: this extracted relation either "
                    "runs backward across non-overlapping source dates or would "
                    "create a directed cycle at the available temporal granularity.\n"
                    + edge_title
                    if temporal_conflict
                    else edge_title
                ),
                "group": "temporal_conflict" if temporal_conflict else "causal",
            })

    # Evidence-hypothesis edges from the uncapped headline likelihood matrix.
    # Exploratory appraisal keeps this internal update lineage out of the public graph.
    if not include_comparative_support:
        _assign_temporal_dag_positions(nodes, edges)
        return nodes, edges

    hyp_ids = [h.id for h in result.hypothesis_space.hypotheses]
    focal = _focal_year(result)
    evidence_buckets = {
        evidence.id: temporal_bucket(_first_year(evidence.approximate_date), focal)
        for evidence in ext.evidence
    }
    top_driver_pairs = {
        (hyp_id, evidence_id)
        for hyp_id, posterior in posterior_objs.items()
        if hyp_id in hyp_ids
        for evidence_id in posterior.top_drivers
    }
    for evidence_id, lrs in lr_matrix(result.audited_testing, hyp_ids):
        if evidence_id not in node_ids:
            continue
        for hyp_id, lr in lrs.items():
            if hyp_id not in node_ids:
                continue
            is_top_driver = (hyp_id, evidence_id) in top_driver_pairs
            if 0.67 <= lr <= 1.5 and not is_top_driver:
                continue  # Skip uninformative
            log_lr = abs(math.log(max(lr, 0.01)))
            width = max(0.9 if is_top_driver else 0.5, min(4, log_lr))
            color = "#28a745" if lr > 1 else "#dc3545"
            is_background_driver = (
                is_top_driver
                and evidence_buckets.get(evidence_id) == "background"
            )
            edge_group = (
                "background_driver_link"
                if is_background_driver
                else "top_driver_link"
                if is_top_driver
                else "evidence_link"
            )
            edge: dict[str, object] = {
                "from": evidence_id, "to": hyp_id,
                "arrows": "to", "width": round(width, 1),
                "color": {"color": color, "opacity": 0.85 if is_top_driver else 0.6},
                "group": edge_group,
                "hidden": True,
                "title": f"LR={lr:.2f}" + (
                    "; background top driver; top driver edge" if is_background_driver
                    else "; top driver edge" if is_top_driver
                    else ""
                ),
            }
            if is_top_driver and 0.67 <= lr <= 1.5:
                edge["dashes"] = [5, 5]
            edges.append(edge)

    _assign_temporal_dag_positions(nodes, edges)
    return nodes, edges


def _reviewed_mechanism_vis_data(
    result: ProcessTracingResult,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Adapt the independently reviewed mechanism into the shared network canvas."""
    if result.mechanism_trace is None:
        return [], []

    graph_nodes, graph_edges = mechanism_graph_data(result.mechanism_trace)
    prefix = "reviewed:"
    nodes: list[dict[str, object]] = []
    for node in graph_nodes:
        evidence = ", ".join(cast(list[str], node["evidence_ids"])) or "none"
        predictions = ", ".join(cast(list[str], node["prediction_ids"])) or "none"
        rivals = ", ".join(cast(list[str], node["hypothesis_ids"])) or "none"
        nodes.append(
            {
                **node,
                "id": prefix + str(node["id"]),
                "label": "\n".join(textwrap.wrap(str(node["label"]), width=24)),
                "review_group": "reviewed_stage",
                "hidden": True,
                "margin": 10,
                "widthConstraint": {"minimum": 150, "maximum": 190},
                "font": {"size": 13, "strokeWidth": 0, "color": "#172126"},
                "dashes": node["status"] == "unresolved",
                "title": _esc(
                    f"Independently reviewed stage\nDate: {node['date']}\n"
                    f"Status: {node['status']}\n{node['description']}\n"
                    f"Evidence: {evidence}\nPredictions: {predictions}\nRivals: {rivals}"
                ),
            }
        )

    edges: list[dict[str, object]] = []
    for edge in graph_edges:
        missing_test = edge["missing_test"] or "not applicable"
        evidence = ", ".join(cast(list[str], edge["evidence_ids"])) or "none"
        rivals = ", ".join(cast(list[str], edge["hypothesis_ids"])) or "none"
        edges.append(
            {
                **edge,
                "id": prefix + str(edge["id"]),
                "from": prefix + str(edge["from"]),
                "to": prefix + str(edge["to"]),
                "group": "reviewed_transition",
                "hidden": True,
                "title": _esc(
                    f"Independently reviewed transition\nStatus: {edge['status']}\n"
                    f"Relationship: {edge['relationship']}\n{edge['reasoning']}\n"
                    f"Evidence: {evidence}\nRivals: {rivals}\nMissing test: {missing_test}"
                ),
            }
        )
    return nodes, edges


def _network_edge_example(edges: list[dict], nodes: list[dict], group: str) -> str:
    """Return a compact concrete example for a network edge group."""
    node_by_id = {str(node["id"]): node for node in nodes}
    edge = next((item for item in edges if item.get("group") == group), None)
    if edge is None:
        return "No edge of this type was generated for this run."

    source = node_by_id.get(str(edge["from"]), {})
    target = node_by_id.get(str(edge["to"]), {})
    source_label = str(source.get("label") or edge["from"])
    target_label = str(target.get("label") or edge["to"])
    title = html.unescape(str(edge.get("title") or ""))
    title_html = f' <span class="text-muted">({_esc(title)})</span>' if title else ""
    return f"{_esc(source_label)} &rarr; {_esc(target_label)}{title_html}"


def _render_network_interpretation_guide(
    result: ProcessTracingResult,
    nodes: list[dict],
    edges: list[dict],
    readout: InferenceReadoutPolicy,
) -> str:
    """Explain the network ontology, edge layers, and interpretation rules."""
    node_counts: dict[str, int] = {}
    edge_counts: dict[str, int] = {}
    for node in nodes:
        group = str(node.get("review_group") or node.get("group") or "unknown")
        node_counts[group] = node_counts.get(group, 0) + 1
    for edge in edges:
        group = str(edge.get("group") or "unknown")
        edge_counts[group] = edge_counts.get(group, 0) + 1

    inference_note = (
        "Inference links and normalized hypothesis support are available for this "
        "confirmatory-eligible design."
        if readout.normalized_comparative_support_available
        else (
            f"{readout.label}: evidence-to-hypothesis update links and normalized "
            "support are unavailable in this public view. " + readout.explanation
        )
    )
    hypothesis_meaning = (
        "Candidate explanation being compared by the Bayesian update."
        if readout.normalized_comparative_support_available
        else "Candidate explanation retained for exploratory mechanism and rival appraisal."
    )
    return f"""
        <div class="border rounded p-3 mb-3 bg-light">
          <h5 class="mb-2">How to Read This Network</h5>
          <p class="small mb-2">
            This map is an analyst-facing projection of the mixed-methods research ontology,
            with separate <strong>process</strong>, <strong>inference</strong>,
            <strong>reviewed-mechanism</strong>, and <strong>full-audit</strong> views over one typed result.
            <strong>Events</strong>, <strong>evidence</strong>, <strong>hypotheses</strong>,
            <strong>actors</strong>, and <strong>mechanisms</strong> are node types. The driver/link
            toggles are edge layers and review filters; they are not additional kinds of causal things.
            The goal is to make within-case causal inference inspectable enough to automate, audit, and
            connect to quantitative designs.
          </p>
          <p class="small alert alert-secondary py-2">{_esc(inference_note)}</p>
          <div class="row g-3 small">
            <div class="col-lg-6">
              <table class="table table-sm mb-0">
                <thead><tr><th>Node type</th><th>Meaning</th><th>Count</th></tr></thead>
                <tbody>
                  <tr><td><strong>Event</strong></td><td>Dated occurrence that can participate in a causal sequence.</td><td>{node_counts.get("event", 0)}</td></tr>
                  <tr><td><strong>Evidence</strong></td><td>Source-anchored observation, quotation, claim, or fact retained for testing or provenance. Neutral, low-relevance, and upstream-used items remain visible but do not update support. Evidence is not itself the same as a cause.</td><td>{node_counts.get("evidence", 0)}</td></tr>
                  <tr><td><strong>Hypothesis</strong></td><td>{_esc(hypothesis_meaning)}</td><td>{node_counts.get("hypothesis", 0)}</td></tr>
                  <tr><td><strong>Actor</strong></td><td>Person or institution participating in the extracted process; shown in Process view.</td><td>{node_counts.get("actor", 0)}</td></tr>
                  <tr><td><strong>Mechanism</strong></td><td>Proposed generative process linking actions or events; positioned from incident dated nodes when it has no intrinsic date.</td><td>{node_counts.get("mechanism", 0)}</td></tr>
                  <tr><td><strong>Reviewed stage</strong></td><td>Stage in the independently audited forward-only mechanism DAG. Shown only in Reviewed mechanism view so it cannot be confused with extractor-produced topology.</td><td>{node_counts.get("reviewed_stage", 0)}</td></tr>
                </tbody>
              </table>
            </div>
            <div class="col-lg-6">
              <table class="table table-sm mb-0">
                <thead><tr><th>Edge layer</th><th>How it is determined</th><th>Count</th></tr></thead>
                <tbody>
                  <tr><td><strong>Extracted process edge</strong></td><td>Extractor-produced source &rarr; target process relation. Evidence and hypotheses are hidden in Process view so evidentiary inference is not mistaken for causation.</td><td>{edge_counts.get("causal", 0)}</td></tr>
                  <tr><td><strong>Top drivers</strong></td><td>Evidence &rarr; hypothesis links named in that hypothesis posterior's <code>top_drivers</code>. They are the largest update contributors, not necessarily favorable evidence.</td><td>{edge_counts.get("top_driver_link", 0)}</td></tr>
                  <tr><td><strong>Background drivers</strong></td><td>Top-driver links whose evidence predates the source-packet focal year by more than five years. This is a temporal subclass of top drivers, not a separate causal entity.</td><td>{edge_counts.get("background_driver_link", 0)}</td></tr>
                  <tr><td><strong>Additional evidence links</strong></td><td>Informative evidence &rarr; hypothesis links outside the neutral LR band [0.67, 1.50] that were not selected as top drivers.</td><td>{edge_counts.get("evidence_link", 0)}</td></tr>
                  <tr><td><strong>Temporal/order conflicts</strong></td><td>Extractor-produced relations that run backward across non-overlapping dates or would create a directed cycle at the available temporal granularity. They are retained for audit but excluded from the displayed causal DAG.</td><td>{edge_counts.get("temporal_conflict", 0)}</td></tr>
                  <tr><td><strong>Reviewed transition</strong></td><td>Independently audited stage-to-stage transition, retaining observed-sequence, supported, contested, or unresolved status.</td><td>{edge_counts.get("reviewed_transition", 0)}</td></tr>
                </tbody>
              </table>
            </div>
          </div>
          <div class="small mt-3">
            <strong>Concrete examples from this run:</strong>
            <ul class="mb-2">
              <li><strong>Extracted process edge:</strong> {_network_edge_example(edges, nodes, "causal")}</li>
              <li><strong>Top driver:</strong> {_network_edge_example(edges, nodes, "top_driver_link")} &mdash; this is one of the largest updates for its target hypothesis; LR &gt; 1 favors that target, LR &lt; 1 weighs against it.</li>
              <li><strong>Background driver:</strong> {_network_edge_example(edges, nodes, "background_driver_link")}</li>
              <li><strong>Additional evidence link:</strong> {_network_edge_example(edges, nodes, "evidence_link")}</li>
              <li><strong>Temporal conflict:</strong> {_network_edge_example(edges, nodes, "temporal_conflict")} &mdash; toggle this on to inspect likely extraction or date-direction problems.</li>
            </ul>
            <strong>Interpretation rule:</strong> use Process view for the extracted temporal-generative topology, Inference view for why rival support changed, and Reviewed mechanism for the independently audited causal account. Read gray process arrows as extracted process claims that still need review.
            Read green/red evidence-to-hypothesis arrows as diagnostic support or opposition, not as a claim that
            the evidence node caused the hypothesis. A dashed driver can still be important because it is one of the
            largest updates available in a limited corpus, even if its absolute LR is weak. Evidence nodes without
            displayed edges are classified individually in the Evidence Inventory; hiding them from the first graph
            view is a readability filter, not deletion or a judgment that they lack evidentiary value.
          </div>
        </div>"""


def _partition_audit_section(result: ProcessTracingResult) -> str:
    """Render the hypothesis partition audit (Pass 2.5) as a collapsible card.

    Returns empty string when no partition audit is stored (e.g. --from-result without re-run).
    """
    if result.partition_audit is None:
        return ""

    audit = result.partition_audit
    quality = audit.overall_quality

    if quality == "needs_review":
        quality_badge = '<span class="badge bg-danger">Needs Review</span>'
        header_style = 'background:#dc3545;color:white'
        alert_html = (
            '<div class="alert alert-danger mb-3">'
            "<strong>Partition concerns detected.</strong> "
            f"{_esc(audit.summary)} "
            "Support scores in this run may reflect hypothesis overlap rather than genuine causal discrimination. "
            "Use <code>--partition-review</code> on the next run to address these concerns before re-testing."
            "</div>"
        )
    else:
        quality_badge = '<span class="badge bg-success">Adequate</span>'
        header_style = 'background:#28a745;color:white'
        alert_html = f'<p class="text-muted">{_esc(audit.summary)}</p>'

    pair_rows = ""
    for pair in audit.rival_pairs:
        concern_badges = ""
        if pair.overlap_concern:
            concern_badges += ' <span class="badge bg-danger">Overlap</span>'
        if pair.complementary_concern:
            concern_badges += ' <span class="badge bg-warning text-dark">Complementary</span>'
        if pair.absorptive_concern:
            concern_badges += ' <span class="badge bg-info">Absorptive</span>'
        if not concern_badges:
            concern_badges = '<span class="badge bg-success">None</span>'
        disc_color = "#dc3545" if pair.discriminator_count < 1 else (
            "#f0ad4e" if pair.discriminator_count < 3 else "#28a745"
        )
        contrast_html = (
            '<ul class="mb-0 ps-3">'
            + "".join(
                '<li class="small">'
                f'<code>{_esc(contrast.h1_prediction_id)}</code> &harr; '
                f'<code>{_esc(contrast.h2_prediction_id)}</code> '
                f'<span class="badge bg-light text-dark">{_esc(contrast.contrast_dimension)}</span>'
                f'<br><span class="text-muted">{_esc(contrast.reasoning)}</span>'
                '</li>'
                for contrast in pair.prediction_contrasts
            )
            + "</ul>"
            if pair.prediction_contrasts
            else '<span class="text-danger small">No concrete prediction contrast</span>'
        )
        pair_rows += f"""
        <tr>
          <td><code>{_esc(pair.h1_id)}</code> &harr; <code>{_esc(pair.h2_id)}</code></td>
          <td>{concern_badges}</td>
          <td><strong style="color:{disc_color}">{pair.discriminator_count}</strong></td>
          <td>{contrast_html}</td>
          <td class="small">{_esc(pair.concern_detail)}</td>
        </tr>"""

    flagged_html = ""
    if audit.hypotheses_flagged:
        flagged_labels = ", ".join(f"<code>{_esc(h)}</code>" for h in audit.hypotheses_flagged)
        flagged_html = (
            "<p><strong>Model-flagged hypotheses:</strong> "
            f"{flagged_labels}. Flags are advisory when every affected pair has a "
            "validated opposed prediction.</p>"
        )
    warnings_html = ""
    if audit.decision_warnings:
        warnings_html = (
            '<div class="alert alert-warning"><strong>Advisory partition risks:</strong><ul class="mb-0">'
            + "".join(f"<li>{_esc(item)}</li>" for item in audit.decision_warnings)
            + "</ul></div>"
        )

    rq_badge = (
        '<span class="badge bg-success">Adequate</span>'
        if audit.research_question_adequate
        else '<span class="badge bg-warning text-dark">Needs clarification</span>'
    )

    table_html = ""
    if audit.rival_pairs:
        table_html = f"""
        <h6>Rival Pair Assessment</h6>
        <div class="table-responsive">
        <table class="table table-sm table-bordered">
          <thead><tr>
            {_th("Pair")}
            {_th("Concerns")}
            {_th("Contrasts", "Pipeline-derived count of concrete opposed prediction pairs with validated hypothesis ownership.")}
            {_th("Accepted prediction lineage", "Exact opposed prediction IDs that define what evidence may count as a discriminator for this pair.")}
            {_th("Detail")}
          </tr></thead>
          <tbody>{pair_rows}</tbody>
        </table>
        </div>"""
    else:
        table_html = "<p class='text-muted'>No rival pairs (single hypothesis).</p>"

    history_html = ""
    if result.partition_resolution is not None:
        history_rows = []
        for attempt in result.partition_resolution.attempts:
            candidate_ids = (
                ", ".join(hypothesis.id for hypothesis in attempt.hypothesis_space.hypotheses)
                if attempt.hypothesis_space is not None
                else "legacy snapshot unavailable"
            )
            decision = "accepted" if not attempt.audit.decision_blockers else "blocked"
            blocker_text = "; ".join(attempt.audit.decision_blockers) or "none"
            history_rows.append(
                f"<tr><td>{attempt.attempt}</td><td>{_esc(attempt.action)}</td>"
                f"<td>{_esc(candidate_ids)}</td><td>{_esc(decision)}</td>"
                f"<td class='small'>{_esc(blocker_text)}</td></tr>"
            )
        history_html = f"""
        <h6 class="mt-3">Audit and Repair Lineage</h6>
        <p class="small text-muted">Each row freezes the exact candidate rival set that the auditor evaluated. A repair has no authority until a later row accepts its replacement.</p>
        <div class="table-responsive"><table class="table table-sm table-bordered">
          <thead><tr>{_th("Attempt")}{_th("Transition")}{_th("Candidate hypothesis IDs")}{_th("Decision")}{_th("Blockers")}</tr></thead>
          <tbody>{''.join(history_rows)}</tbody>
        </table></div>"""

    return f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center" style="{header_style}">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="Pass 2.5: Assesses whether hypotheses are genuine rivals with distinct observable predictions before diagnostic testing. Overlap or complementary hypotheses inflate support scores.">Hypothesis Partition Audit {quality_badge}</h4>
        <button class="btn btn-sm btn-outline-light section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#partitionBody">Expand</button>
      </div>
      <div class="collapse" id="partitionBody">
      <div class="card-body">
        {alert_html}
        <p><strong>Research question:</strong> {rq_badge}</p>
        {flagged_html}
        {warnings_html}
        {table_html}
        {history_html}
        <p class="small text-muted mt-2 mb-0">
          <strong>Overlap:</strong> both hypotheses predict the same evidence patterns (can&rsquo;t discriminate).
          <strong>Complementary:</strong> decisive claims may both be true; this blocks only without an opposed prediction.
          <strong>Absorptive:</strong> one decisive claim may absorb another unchanged; shared background factors alone are not fatal.
          <strong>Discriminators:</strong> predictions where H<sub>i</sub> expects X but H<sub>j</sub> expects NOT-X (&#8805;3 strongly preferred per pair).
        </p>
      </div>
      </div>
    </div>"""


def _percent(value: float) -> str:
    """Decision-surface formatting; exact values remain in the update audit trail."""
    return f"{value * 100:.0f}%"


def _discriminator_audit_section(result: ProcessTracingResult) -> str:
    """Render exhaustive mode-scoped judgments over non-equal comparisons."""

    resolution = result.discriminator_audit_resolution
    if resolution is None:
        return """
        <div class="card mb-4 shadow-sm border-danger">
          <div class="card-header bg-danger text-white">
            <h4 class="mb-0">Independent Discriminator Audit: Missing</h4>
          </div>
          <div class="card-body">
            <p class="mb-0">This legacy result did not independently audit whether its
            proposed likelihood splits actually distinguish the named rival accounts.
            It is not methodology-certified.</p>
          </div>
        </div>"""

    audit = resolution.final_audit
    historical_candidate_count = sum(
        len(attempt.audit.candidates) for attempt in resolution.attempts
    )
    historical_rejected_count = sum(
        attempt.audit.rejected_count for attempt in resolution.attempts
    )
    candidates = {candidate.candidate_id: candidate for candidate in audit.candidates}
    judgment_rows = []
    for judgment in audit.judgments:
        candidate = candidates[judgment.candidate_id]
        contrast_text = "<br>".join(
            f"<code>{_esc(contrast.h1_prediction_id)}</code> &harr; "
            f"<code>{_esc(contrast.h2_prediction_id)}</code> "
            f"({_esc(contrast.contrast_dimension)})"
            for contrast in candidate.accepted_prediction_contrasts
        )
        if judgment.disposition == "accepted":
            decision = (
                '<span class="badge bg-success">Accepted</span><br>'
                f'<code class="small">{_esc(judgment.basis)}</code>'
            )
            repair = "not required"
        else:
            decision = (
                '<span class="badge bg-danger">Rejected</span><br>'
                f'<code class="small">{_esc(judgment.basis)}</code><br>'
                f'<code class="small">{_esc(judgment.failure_class)}</code>'
            )
            repair = judgment.repair_instruction
        judgment_rows.append(
            "<tr>"
            f"<td><code>{_esc(candidate.candidate_id)}</code><br>"
            f"<strong>{_esc(candidate.evidence_id)}</strong><br>"
            f"<span class='small text-muted'>{_esc(candidate.source_id or 'unassigned')} / "
            f"{_esc(candidate.source_span_id or 'legacy span')}</span></td>"
            f"<td class='small'>&ldquo;{_esc(candidate.evidence_source_text)}&rdquo;</td>"
            f"<td><code>{_esc(candidate.h1_id)}</code> &harr; "
            f"<code>{_esc(candidate.h2_id)}</code><br>"
            f"Favored: <strong>{_esc(candidate.favored_hypothesis_id)}</strong> "
            f"({_esc(f'{candidate.raw_likelihood_ratio:.2f}')}x)<br>"
            f"<span class='small'>{contrast_text}</span></td>"
            f"<td>{decision}<br><span class='small'>{_esc(judgment.reasoning)}</span></td>"
            f"<td class='small'>{_esc(repair)}</td>"
            "</tr>"
        )

    if judgment_rows:
        judgments_html = f"""
        <div class="table-responsive"><table class="table table-sm table-bordered">
          <thead><tr>
            {_th("Candidate")}
            {_th("Exact corpus quote", "The source-grounded text judged by the independent role.")}
            {_th("Rival contrast", "The proposed direction, ratio, and accepted opposed predictions.")}
            {_th("Independent judgment")}
            {_th("Required repair")}
          </tr></thead>
          <tbody>{''.join(judgment_rows)}</tbody>
        </table></div>"""
    else:
        if historical_candidate_count:
            judgments_html = (
                '<p class="text-muted mb-0">There is no final candidate table. '
                "Earlier candidate judgments are "
                "preserved in the lineage below.</p>"
            )
        else:
            judgments_html = (
                '<p class="text-muted mb-0">The raw testing artifact contains no '
                "non-equal evidence-by-rival comparison, so no candidate-level "
                "semantic judgment was required.</p>"
            )

    if not audit.candidates and historical_candidate_count:
        transition = (
            "the independent rejections that caused unsupported comparisons to be neutralized "
            "the earlier claims"
            if historical_rejected_count
            else "the earlier candidate-level judgments"
        )
        audit_summary_html = (
            "<p><strong>Final testing state:</strong> no accepted non-equal comparison "
            f"remains. The lineage records {transition}.</p>"
        )
    else:
        audit_summary_html = f"<p>{_esc(audit.summary)}</p>"

    if resolution.effective_testing is not None:
        audit_summary_html += (
            "<p class='small text-muted'><strong>Raw/effective custody:</strong> "
            "the candidate ratios below are the unchanged model-produced values. "
            "Updating, diagnostics, mechanism review, and report interpretation use "
            "the separately audited effective comparison graph.</p>"
        )

    history_rows = []
    for attempt in resolution.attempts:
        attempt_audit = attempt.audit
        history_rows.append(
            f"<tr><td>{attempt.attempt}</td><td>{_esc(attempt.action)}</td>"
            f"<td>{_esc(attempt.testing_sha256[:12])}&hellip;</td>"
            f"<td>{_esc(attempt_audit.reviewer_model)}</td>"
            f"<td>{attempt_audit.accepted_count} accepted / "
            f"{attempt_audit.rejected_count} rejected</td>"
            f"<td class='small'>{_esc(attempt_audit.summary)}</td></tr>"
        )
    status_class = "bg-success" if resolution.status == "accepted" else "bg-danger"
    history_html = f"""
    <h6 class="mt-3">Audit and Re-elicitation Lineage</h6>
    <div class="table-responsive"><table class="table table-sm">
      <thead><tr>{_th("Attempt")}{_th("Transition")}{_th("Testing hash")}
      {_th("Reviewer model")}{_th("Decision counts")}{_th("Summary")}</tr></thead>
      <tbody>{''.join(history_rows)}</tbody>
    </table></div>"""

    return f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="Pass 3a: a separate role checks whether each exact quote genuinely distinguishes the accepted rival predictions before Bayesian updating.">
          Independent Discriminator Audit
          <span class="badge {status_class}">{_esc(resolution.status.title())}</span>
        </h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button"
          data-bs-toggle="collapse" data-bs-target="#discriminatorAuditBody">Expand</button>
      </div>
      <div class="collapse" id="discriminatorAuditBody"><div class="card-body">
        {audit_summary_html}
        {judgments_html}
        {history_html}
      </div></div>
    </div>"""


def _methodology_integrity_section(result: ProcessTracingResult) -> str:
    """Render the provenance that prevents hypothesis/prior evidence double use."""
    evidence_map = {item.id: item for item in result.extraction.evidence}
    prior = result.prior_specification
    design = result.inference_design
    generation_view = result.hypothesis_generation_view
    if design is None or generation_view is None:
        inference_html = (
            '<div class="alert alert-danger mb-3"><strong>Missing inference design.</strong> '
            "This legacy artifact does not record what Pass 2 saw. Numerical support cannot "
            "be treated as confirmatory.</div>"
        )
    else:
        status_class = (
            "bg-warning text-dark"
            if result.inference_status == "exploratory_post_selection"
            else "bg-success"
        )
        visible_sources = ", ".join(generation_view.visible_source_ids) or "none"
        post_selection = ", ".join(result.post_selection_evidence_ids) or "none"
        inference_html = f"""
        <div class="alert alert-light border mb-3">
          <div class="d-flex flex-wrap gap-2 align-items-center mb-2">
            <strong>Inference design</strong>
            <span class="badge bg-secondary">{_esc(design.mode)}</span>
            <span class="badge {status_class}">{_esc(result.inference_status)}</span>
          </div>
          <dl class="row small mb-0">
            <dt class="col-sm-3">Design rationale</dt><dd class="col-sm-9">{_esc(design.rationale)}</dd>
            <dt class="col-sm-3">Pass 2 evidence exposure</dt><dd class="col-sm-9">{len(generation_view.visible_evidence_ids)} item(s)</dd>
            <dt class="col-sm-3">Visible source IDs</dt><dd class="col-sm-9">{_esc(visible_sources)}</dd>
            <dt class="col-sm-3">Post-selection exposure</dt><dd class="col-sm-9">{_esc(post_selection)}</dd>
          </dl>
          <p class="small text-muted mb-0">The status is derived from actual system-recorded
          exposure. It is not a model self-report and does not establish historical truth.</p>
        </div>"""
    if prior is None:
        prior_html = (
            '<div class="alert alert-danger mb-3"><strong>Missing prior provenance.</strong> '
            "This legacy result does not declare how its prior was constructed and should not "
            "be treated as methodology-certified.</div>"
        )
    else:
        prior_inputs = [
            f"corpus: {_esc(evidence_id)}" for evidence_id in prior.evidence_ids
        ] + [f"external: {_esc(reference)}" for reference in prior.external_source_refs]
        inputs_text = ", ".join(prior_inputs) if prior_inputs else "none"
        prior_html = f"""
        <dl class="row mb-3">
          <dt class="col-sm-2">Prior method</dt><dd class="col-sm-10">{_esc(prior.method)}</dd>
          <dt class="col-sm-2">Rationale</dt><dd class="col-sm-10">{_esc(prior.rationale)}</dd>
          <dt class="col-sm-2">Inputs</dt><dd class="col-sm-10">{inputs_text}</dd>
        </dl>"""

    hypothesis_rows = []
    for hypothesis in result.hypothesis_space.hypotheses:
        evidence_labels = []
        for evidence_id in hypothesis.generation_evidence_ids:
            evidence = evidence_map.get(evidence_id)
            label = evidence.description if evidence is not None else "unknown evidence"
            evidence_labels.append(f"{_esc(evidence_id)}: {_esc(label)}")
        evidence_text = "<br>".join(evidence_labels) if evidence_labels else "Theory/contrast only"
        hypothesis_rows.append(
            f"<tr><td><strong>{_esc(hypothesis.id)}</strong></td>"
            f"<td>{_esc(hypothesis.source)}</td>"
            f"<td>{_esc(hypothesis.generation_rationale)}</td>"
            f"<td>{evidence_text}</td></tr>"
        )

    exclusion_rows = []
    for exclusion in result.audited_testing.evidence_exclusions:
        evidence = evidence_map.get(exclusion.evidence_id)
        description = evidence.description if evidence is not None else "Unknown evidence"
        reasons = ", ".join(reason.replace("_", " ") for reason in exclusion.reasons)
        related = ", ".join(exclusion.related_hypothesis_ids) or "all prior weights"
        exclusion_rows.append(
            f"<tr><td><strong>{_esc(exclusion.evidence_id)}</strong><br>"
            f"<span class='small text-muted'>{_esc(description)}</span></td>"
            f"<td>{_esc(reasons)}</td><td>{_esc(related)}</td>"
            "<td><span class='badge bg-secondary'>neutral 1:1 vector; relevance 0</span></td></tr>"
        )
    exclusions_html = (
        "".join(exclusion_rows)
        if exclusion_rows
        else "<tr><td colspan='4' class='text-muted'>No corpus evidence was used for hypothesis generation or prior construction.</td></tr>"
    )

    return f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="Shows which inputs created the rival set or prior and therefore cannot also count as diagnostic tests.">Inference Provenance</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#provenanceBody">Expand</button>
      </div>
      <div class="collapse" id="provenanceBody"><div class="card-body">
        {inference_html}
        {prior_html}
        <h5>Hypothesis formulation</h5>
        <div class="table-responsive"><table class="table table-sm">
          <thead><tr>{_th("Hypothesis")}{_th("Origin")}{_th("Why included")}{_th("System-recorded exposure", "Every item serialized into hypothesis formulation; excluded from likelihood updating")}</tr></thead>
          <tbody>{''.join(hypothesis_rows)}</tbody>
        </table></div>
        <h5 class="mt-3">Evidence excluded from updating</h5>
        <div class="table-responsive"><table class="table table-sm">
          <thead><tr>{_th("Evidence")}{_th("Reason")}{_th("Related hypotheses")}{_th("Enforced treatment")}</tr></thead>
          <tbody>{exclusions_html}</tbody>
        </table></div>
      </div></div>
    </div>"""


def generate_report(
    result: ProcessTracingResult,
    *,
    allow_unreviewed_draft: bool = False,
) -> str:
    """Generate self-contained HTML; fresh results require terminal review."""

    if not allow_unreviewed_draft and result.central_claim_review is None:
        if result.source_text_sha256 is not None:
            require_publishable_result(result)
    elif not allow_unreviewed_draft:
        require_publishable_result(result)

    readout = inference_readout_for_result(result)
    comparative_support_available = (
        readout.normalized_comparative_support_available
    )
    persisted_bayesian = result.bayesian
    if comparative_support_available:
        result = result.model_copy(deep=True)
        result.bayesian = replay_bayesian_policy_analysis(result)
    policy_replay_changed = (
        result.bayesian.ranking != persisted_bayesian.ranking
        or {
            item.hypothesis_id: item.final_posterior
            for item in result.bayesian.posteriors
        }
        != {
            item.hypothesis_id: item.final_posterior
            for item in persisted_bayesian.posteriors
        }
    )
    posteriors = {p.hypothesis_id: p for p in result.bayesian.posteriors}
    sensitivity = {s.hypothesis_id: s for s in result.bayesian.sensitivity}
    h_map = {h.id: h for h in result.hypothesis_space.hypotheses}
    # The residual hypothesis is added only at the Bayesian stage; give the report a
    # description so it renders in the posterior table / network.
    if any(p.hypothesis_id == RESIDUAL_ID for p in result.bayesian.posteriors) and RESIDUAL_ID not in h_map:
        h_map[RESIDUAL_ID] = Hypothesis(
            id=RESIDUAL_ID,
            description="None of the listed explanations (other cause, or a genuinely conjunctural combination)",
            source="generated",
            generation_rationale="A deterministic residual category reserved by the updater.",
            theoretical_basis="Exhaustiveness: reserve mass so the listed set need not contain the truth.",
            causal_mechanism="(residual — no specific mechanism)",
            observable_predictions=[],
        )
    ev_map = {e.id: e for e in result.extraction.evidence}

    vis_nodes, vis_edges = _build_vis_data(
        result,
        include_comparative_support=comparative_support_available,
    )
    network_coverage = _network_coverage(result, vis_nodes, vis_edges)
    reviewed_nodes, reviewed_edges = _reviewed_mechanism_vis_data(result)
    vis_nodes.extend(reviewed_nodes)
    vis_edges.extend(reviewed_edges)
    network_guide = _render_network_interpretation_guide(
        result,
        vis_nodes,
        vis_edges,
        readout,
    )
    nodes_json = _json_for_script(vis_nodes)
    edges_json = _json_for_script(vis_edges)

    # -- Build prediction lookup: (hypothesis_id, prediction_id) -> PredictionClassification
    pred_class_map: dict[tuple[str, str], PredictionClassification] = {}
    for pc in result.audited_testing.prediction_classifications:
        pred_class_map[(pc.hypothesis_id, pc.prediction_id)] = pc

    # -- Build prediction descriptions: pred_id -> description
    pred_desc_map: dict[str, str] = {}
    for h in result.hypothesis_space.hypotheses:
        for pred in h.observable_predictions:
            pred_desc_map[pred.id] = pred.description

    # ===== Section 1: Executive Summary =====
    conclusion = comparative_conclusion(result.bayesian)
    leading_ids = conclusion.leading_hypothesis_ids
    has_unique_leader = conclusion.status == "unique_leader"
    top_id = leading_ids[0] if has_unique_leader else None
    top_h = h_map.get(top_id) if top_id else None
    top_post = conclusion.maximum_comparative_support or 0
    top_robust = posteriors[top_id].robustness if top_id and top_id in posteriors else "unknown"

    # Slice 4: surface the support interval + rank/prior stability as the headline.
    top_sens = sensitivity.get(top_id) if top_id else None
    interval_badge = ""
    if top_sens:
        rank_txt = "rank-stable" if top_sens.rank_stable else "rank NOT stable"
        interval_badge = (
            f'<span class="badge bg-light text-dark border" data-bs-toggle="tooltip" '
            f'title="Support range when the most influential likelihoods are perturbed ±50%, and whether the ranking holds.">'
            f'range {_percent(top_sens.posterior_low)}–{_percent(top_sens.posterior_high)} · {rank_txt}</span>'
        )
    expected_rank_stability = (
        "not_assessed"
        if top_sens is None
        else "stable"
        if top_sens.rank_stable
        else "unstable"
    )
    synthesis_rank_consistent = result.synthesis.rank_stability == expected_rank_stability
    synthesis_rank_badge = (
        '<span class="badge bg-success">synthesis rank interpretation verified</span>'
        if synthesis_rank_consistent
        else '<span class="badge bg-danger">synthesis rank interpretation conflict</span>'
    )
    prior_badge = ""
    ps = result.bayesian.prior_sensitivity
    if ps and has_unique_leader:
        ptxt = "robust to prior" if ps.stable_under_prior_perturbation else "prior-sensitive"
        pcolor = "bg-success" if ps.stable_under_prior_perturbation else "bg-warning text-dark"
        prior_badge = (
            f'<span class="badge {pcolor}" data-bs-toggle="tooltip" '
            f'title="Whether the top hypothesis stays on top when each prior is up/down-weighted {ps.perturbation_factor:g}×.">'
            f'{ptxt}</span>'
        )

    # Honest overconfidence flag: a near-degenerate top support that is still "fragile"
    # after dependence pooling means the items weren't grouped strongly enough to offset
    # accumulation. Treat such a result as a ranking, not a calibrated number.
    overconfidence_banner = ""
    if top_post > 0.99 and top_robust == "fragile":
        overconfidence_banner = (
            '<div class="alert alert-warning mb-3"><strong>Likely overconfident.</strong> '
            'The top support is near-degenerate and the posterior is <em>fragile</em> - driven by '
            'accumulation of many weakly-discriminating (and possibly correlated) evidence items. '
            'Dependence pooling is applied, but if it did not group these items strongly enough the '
            'magnitude remains unreliable. Read this as a <strong>ranking</strong>, not a calibrated probability.</div>'
        )
    if not comparative_support_available:
        overconfidence_banner = ""

    inference_status_badge = (
        f'<span class="badge bg-warning text-dark" data-bs-toggle="tooltip" '
        f'title="Inference status derived from recorded formulation and refinement exposure.">'
        f'{_esc(result.inference_status.replace("_", " "))}</span>'
    )
    if not comparative_support_available:
        comparative_headline = f"""
        <div class="alert alert-info mb-3" data-inference-readout="{_esc(readout.kind)}">
          <div class="d-flex flex-wrap gap-2 align-items-center mb-2">
            <strong>{_esc(readout.label)}</strong>
            {inference_status_badge}
          </div>
          <p class="mb-2">{_esc(readout.explanation)}</p>
          <p class="mb-0"><strong>Use this result for:</strong> {_esc(readout.next_step)}</p>
        </div>"""
    else:
        diagnostic_state = (
            "The experimental layer has no unique leading hypothesis."
            if not has_unique_leader
            else "The experimental layer produced an ordering, but it is not an MVP conclusion."
        )
        tied_sensitivity_badge = (
            '<span class="badge bg-light text-dark border">leader-specific sensitivity '
            'not assessed because the lead is tied</span>'
            if not has_unique_leader
            else ""
        )
        comparative_headline = f"""
        <div class="alert alert-warning mb-3" data-numerical-headline="withheld">
          <strong>Numerical conclusion withheld from the MVP headline.</strong>
          {_esc(MVP_NUMERICAL_HEADLINE_REASON)} {_esc(diagnostic_state)}
          <span class="badge bg-light text-dark border">advanced diagnostics remain inspectable below</span>
          {tied_sensitivity_badge}
          {_robustness_badge(top_robust)}
          {prior_badge}
          {inference_status_badge}
        </div>"""

    numbers_guide = (
        """<p class="small text-muted mb-0"><em>Advanced diagnostic only:</em> values are <strong>comparative support</strong> &mdash;
           each hypothesis's share of the evidence-weighted odds <em>among the hypotheses listed here</em>. They are not
           an MVP conclusion, and they are not absolute probabilities of truth, causal-effect sizes, or counterfactual quantities. The
           label-invariance smoke did not license promotion of the ordering.</p>"""
        if comparative_support_available
        else (
            '<p class="small text-muted mb-0">The internal neutral update remains '
            'in <code>result.json</code> for audit and replay. It is intentionally '
            'not rendered as public comparative support.</p>'
        )
    )
    policy = result.bayesian.likelihood_policy
    policy_sensitivity = result.bayesian.policy_sensitivity
    policy_summary = ""
    if comparative_support_available and policy is not None:
        dependence_text = "not assessed"
        if policy_sensitivity is not None:
            dependence_text = (
                "rank changes under at least one legacy policy"
                if policy_sensitivity.any_rank_change
                else "rank is unchanged under all named legacy scenarios"
            )
            dependence_text += (
                "; maximum comparative-support shift "
                f"{_percent(policy_sensitivity.max_absolute_support_shift)}"
            )
        policy_summary = f"""
        <div class="alert alert-secondary mt-3 mb-0">
          <strong>Experimental aggregation policy:</strong> {_esc(policy.label)}.
          {_esc(policy.rationale)} <strong>Legacy-policy dependence:</strong>
          {_esc(dependence_text)}.
        </div>"""

    accepted_source_silence_count = 0
    if result.absence.source_silence_audit_resolution is not None:
        accepted_source_silence_count = sum(
            judgment.accepted
            for judgment in result.absence.source_silence_audit_resolution.judgments
        )
    source_silence_summary = ""
    if (
        comparative_support_available
        and accepted_source_silence_count
        and result.absence.no_absence_bayesian is not None
    ):
        source_silence_summary = f"""
        <div class="alert alert-info mt-3 mb-0">
          <strong>Source-silence sensitivity applied.</strong>
          {accepted_source_silence_count} independently audited source-silence
          {'comparison has' if accepted_source_silence_count == 1 else 'comparisons have'}
          changed the comparative-support readout. This is separate from the
          positive-evidence diagnostic matrix.
          <a href="#source-silence" class="alert-link">Inspect the assumptions,
          audit, and with/without-silence comparison.</a>
        </div>"""

    if result.mechanism_trace is None:
        process_headline = (
            "<p><strong>Primary process finding unavailable.</strong> This legacy "
            "artifact predates the typed temporal mechanism trace; rerun before "
            "making an edge-level causal claim.</p>"
        )
        source_overview = _esc(result.extraction.summary)
    else:
        process_headline = (
            "<p><strong>Established within the accepted corpus:</strong> "
            f"{_esc(result.mechanism_trace.established_summary)}</p>"
            "<p><strong>Still contested or unresolved:</strong> "
            f"{_esc(result.mechanism_trace.unresolved_summary)}</p>"
        )
        # The extraction summary is a preliminary inventory artifact. Once a
        # reviewed mechanism exists, it must not compete with that final account.
        source_overview = (
            "This report is limited to the supplied source material. "
            "The reviewed temporal account above is the authoritative summary; "
            "the retained extraction inventory is not an additional finding."
        )

    review_candidate_banner = ""
    if (
        allow_unreviewed_draft
        and result.central_claim_review is not None
        and result.central_claim_review.status == "blocked"
    ):
        review = result.central_claim_review
        failed_claim_count = sum(
            claim.disposition in {"overstated", "unsupported"}
            for claim in review.claims
        )
        review_candidate_banner = f"""
    <div class="alert alert-danger mb-4" role="alert">
      <strong>Review candidate — not accepted.</strong>
      Terminal claim review blocked publication because
      <strong>{failed_claim_count} of {len(review.claims)}</strong> reviewed claims
      are overstated or unsupported. This report is for inspection and repair only.
    </div>"""

    exec_summary = f"""
    <div class="card mb-4 shadow-sm" id="summary">
      <div class="card-header bg-primary text-white"><h4 class="mb-0">Executive Summary</h4></div>
      <div class="card-body">
        {overconfidence_banner}
        <p><strong>Research Question:</strong> {_esc(result.hypothesis_space.research_question)}</p>
        {process_headline}
        <h5>{'Secondary whole-story comparison' if comparative_support_available else 'Candidate-explanation appraisal'}</h5>
        {comparative_headline}
        <p><strong>Hypotheses evaluated:</strong> {len(result.hypothesis_space.hypotheses)} &nbsp;|&nbsp;
           <strong>Evidence items:</strong> {len(result.extraction.evidence)} &nbsp;|&nbsp;
           <strong>Causal edges:</strong> {len(result.extraction.causal_edges)}</p>
        <p>{source_overview}</p>
        {numbers_guide}
        {policy_summary}
        {source_silence_summary}
      </div>
    </div>"""

    central_claim_review_section = ""
    if result.central_claim_review is not None:
        review = result.central_claim_review
        disposition_counts = {
            disposition: sum(
                claim.disposition == disposition for claim in review.claims
            )
            for disposition in ("entailed", "overstated", "unsupported")
        }
        manifest_targets = review.manifest.targets if review.manifest else []
        fresh_target_count = sum(
            target.judgment_origin == "fresh" for target in manifest_targets
        )
        carried_target_count = sum(
            target.judgment_origin == "carried_forward"
            for target in manifest_targets
        )
        assessment_sentences = re.split(
            r"(?<=[.!?])\s+",
            review.overall_assessment.strip(),
        )
        review_assessment_items = "".join(
            f"<li>{_esc(sentence)}</li>"
            for sentence in dict.fromkeys(
                sentence for sentence in assessment_sentences if sentence
            )
        )
        status_class = "bg-success" if review.status == "accepted" else "bg-danger"
        central_claim_review_section = f"""
    <div class="card mb-4 shadow-sm" id="terminal-review">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Terminal Claim Review</h4>
        <span class="badge {status_class}" data-bs-toggle="tooltip" title="Every final mechanism and synthesis target was inventoried and reviewed before this report was published.">{_esc(review.status)}</span>
      </div>
      <div class="card-body">
        <p class="mb-0"><strong>{len(review.claims)}</strong> claims reviewed:
          {disposition_counts["entailed"]} entailed,
          {disposition_counts["overstated"]} overstated,
          {disposition_counts["unsupported"]} unsupported.</p>
        <p class="small text-muted mt-2 mb-0"><strong>{fresh_target_count}</strong> targets received fresh judgments;
          <strong>{carried_target_count}</strong> accepted target judgments were carried forward under unchanged dependency hashes.</p>
        <details class="mt-3">
          <summary class="text-primary fw-semibold" title="Show or hide the terminal reviewer's overall explanation; the claim counts remain visible above.">Read the reviewer assessment</summary>
          <ul class="mt-2 mb-0">{review_assessment_items}</ul>
        </details>
      </div>
    </div>"""
    else:
        central_claim_review_section = """
    <div class="alert alert-danger mb-4" role="alert">
      <strong>Unreviewed draft — no accepted terminal review is attached.</strong>
      Terminal central-claim review is either pending or did not clear publication.
      This rendering is for inspection and repair only; it is not eligible for
      publication or evidentiary use.
    </div>"""

    output_quality_audit = ""
    academic_review = ""
    if comparative_support_available:
        output_quality_audit = _render_output_quality_audit(
            result,
            top_id=top_id,
            top_h=top_h,
            top_post=top_post,
            top_robust=top_robust,
            posteriors=posteriors,
            ev_map=ev_map,
            network_coverage=network_coverage,
        )

        academic_review = _render_academic_review(
            result,
            top_id=top_id,
            top_h=top_h,
            top_post=top_post,
            top_robust=top_robust,
            posteriors=posteriors,
            ev_map=ev_map,
            network_coverage=network_coverage,
        )

    temporal_timeline = _render_temporal_timeline(
        result,
        include_comparative_support=comparative_support_available,
    )

    mechanism_section = f"""
    <div class="card mb-4 shadow-sm" id="mechanism-audit">
      <div class="card-header bg-dark text-white d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Reviewed Mechanism Detail and Audit</h4>
        <button class="btn btn-sm btn-outline-light section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#mechanismAuditBody">Expand</button>
      </div>
      <div class="collapse" id="mechanismAuditBody"><div class="card-body">
        <h5>Temporal Mechanism DAG</h5>
        {render_mechanism_trace(result.mechanism_trace)}
        <hr>
        <h5>Independent stage and edge audit</h5>
        {render_mechanism_audit(result.mechanism_audit_resolution)}
      </div></div>
    </div>"""

    dependence_section = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Claim, Event, Source, and Author Dependence</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#dependenceBody">Expand</button>
      </div>
      <div class="collapse" id="dependenceBody"><div class="card-body">
        {render_dependence_hierarchy(result.audited_testing, result.bayesian)}
      </div></div>
    </div>"""

    # ===== Section 2.5: Hypothesis Partition Audit =====
    partition_section = _partition_audit_section(result)
    discriminator_audit_section = _discriminator_audit_section(result)
    methodology_integrity_section = _methodology_integrity_section(result)

    # ===== Section 2: Interactive Network =====
    inference_control_attributes = (
        ""
        if comparative_support_available
        else (
            ' disabled aria-disabled="true" title="Inference view unavailable: '
            'this exploratory appraisal has no publishable normalized support."'
        )
    )
    inference_control_class = (
        "btn btn-outline-primary network-mode"
        if comparative_support_available
        else "btn btn-outline-secondary network-mode"
    )
    inference_control_label = (
        "Inference" if comparative_support_available else "Inference unavailable"
    )
    inference_network_notice = (
        ""
        if comparative_support_available
        else f"""
        <div class="alert alert-info py-2 small">
          <strong>{_esc(readout.label)}:</strong> {_esc(readout.explanation)}
          The reviewed mechanism, process, and full provenance layers remain available.
        </div>"""
    )
    network_section = f"""
    <div class="card mb-4 shadow-sm" id="causal-network">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Causal Account and Audit Views</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#networkBody">Collapse</button>
      </div>
      <div class="collapse show" id="networkBody">
      <div class="card-body">
        <div class="btn-group btn-group-sm mb-3" role="group" aria-label="Network view">
          <button type="button" class="btn btn-primary network-mode" data-network-mode="reviewed" title="Independently audited stages and transitions">Reviewed mechanism</button>
          <button type="button" class="btn btn-outline-primary network-mode" data-network-mode="process" title="Dated events, actors, mechanisms, and extracted process arrows">Process</button>
          <button type="button" class="{inference_control_class}" data-network-mode="inference"{inference_control_attributes}>{inference_control_label}</button>
          <button type="button" class="btn btn-outline-primary network-mode" data-network-mode="audit" title="All extraction and inference layers, including isolated nodes and temporal warnings">Full audit</button>
        </div>
        <div class="alert alert-secondary py-2 small">
          <strong>Provenance boundary:</strong> Process shows extractor-produced topology and is not an independent causal audit.
          Reviewed mechanism shows the separately produced and independently audited stage/transition DAG.
        </div>
        {inference_network_notice}
        <div class="d-flex flex-wrap gap-3 mb-3 align-items-center">
          <strong>Show:</strong>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-event" checked>
            <label class="form-check-label" for="toggle-event"><span style="display:inline-block;width:12px;height:12px;background:#66b3ff;border-radius:50%"></span> Events</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-hypothesis">
            <label class="form-check-label" for="toggle-hypothesis"><span style="display:inline-block;width:12px;height:12px;background:#ffcc00;border-radius:50%"></span> Hypotheses</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-evidence">
            <label class="form-check-label" for="toggle-evidence"><span style="display:inline-block;width:12px;height:12px;background:#ff6666;border-radius:50%"></span> Evidence</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-actor" checked>
            <label class="form-check-label" for="toggle-actor"><span style="display:inline-block;width:12px;height:12px;background:#ff99cc;border-radius:50%"></span> Actors</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-mechanism" checked>
            <label class="form-check-label" for="toggle-mechanism"><span style="display:inline-block;width:12px;height:12px;background:#99ff99;border-radius:50%"></span> Mechanisms</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-top_driver_link"{inference_control_attributes}>
            <label class="form-check-label" for="toggle-top_driver_link">
              <span style="display:inline-block;width:12px;height:3px;background:#28a745;vertical-align:middle"></span> Top drivers</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-background_driver_link"{inference_control_attributes}>
            <label class="form-check-label" for="toggle-background_driver_link">
              <span style="display:inline-block;width:12px;height:3px;background:#6f8f45;vertical-align:middle"></span> Background drivers</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-evidence_link"{inference_control_attributes}>
            <label class="form-check-label" for="toggle-evidence_link">
              <span style="display:inline-block;width:12px;height:3px;background:#28a745;vertical-align:middle"></span>/<span style="display:inline-block;width:12px;height:3px;background:#dc3545;vertical-align:middle"></span> Additional evidence links</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-temporal_conflict">
            <label class="form-check-label" for="toggle-temporal_conflict">
              <span style="display:inline-block;width:12px;height:3px;border-top:2px dashed #b23a48;vertical-align:middle"></span> Temporal/order warnings</label>
          </div>
          <div class="form-check form-check-inline">
            <input class="form-check-input" type="checkbox" id="toggle-isolated" checked>
            <label class="form-check-label" for="toggle-isolated">Hide isolated nodes</label>
          </div>
          <div class="btn-group btn-group-sm ms-auto">
            <button class="btn btn-outline-secondary" id="net-zoom-in" title="Zoom in">+</button>
            <button class="btn btn-outline-secondary" id="net-zoom-out" title="Zoom out">&minus;</button>
            <button class="btn btn-outline-secondary" id="net-focus" title="Focus on the downstream causal window">Focus</button>
            <button class="btn btn-outline-secondary" id="net-fit" title="Fit all">Fit</button>
          </div>
        </div>
        <div id="network" role="img" tabindex="0" aria-label="Interactive reviewed temporal mechanism graph" style="width:100%;height:720px;border:1px solid #ddd;border-radius:4px"></div>
        <div id="network-info" class="alert alert-light mt-2 small">Reviewed mechanism: the independently audited forward-only stage and transition DAG. Edge color and line style retain observed-sequence, supported, contested, and unresolved status.</div>
        <details class="mt-3">
          <summary class="text-primary fw-semibold" title="Show or hide definitions, edge semantics, counts, and examples for every graph layer.">Graph interpretation guide</summary>
          <div class="mt-2">{network_guide}</div>
        </details>
      </div>
      </div>
    </div>"""

    # ===== Section 3: Hypothesis Comparison Table =====
    h_rows = []
    for rank, hid in enumerate(result.bayesian.ranking, 1):
        hyp = h_map.get(hid)
        p = posteriors.get(hid)
        s = sensitivity.get(hid)
        if not hyp or not p:
            continue
        verdict = next(
            (v for v in result.synthesis.verdicts if v.hypothesis_id == hid),
            None,
        )
        status = (
            verdict.status
            if verdict is not None and not policy_replay_changed
            else "indeterminate"
        )
        status_cell = _status_badge(status)
        if policy_replay_changed:
            status_cell += (
                '<div class="small text-warning mt-1">fresh policy-aware verdict review required</div>'
            )
        if status in {"supported", "strongly_supported"} and p.final_posterior < 0.10:
            status_cell += (
                '<div class="small text-warning mt-1">secondary mechanism; low comparative support</div>'
            )
        sens_range = f"{_percent(s.posterior_low)}–{_percent(s.posterior_high)}" if s else "N/A"
        rank_badge = f'<span class="badge bg-{"success" if s and s.rank_stable else "warning"} bg-opacity-75" data-bs-toggle="tooltip" title="{"Rank is stable under sensitivity perturbation" if s and s.rank_stable else "Rank may change under sensitivity perturbation"}">{"Stable" if s and s.rank_stable else "Unstable"}</span>' if s else ""
        steelman_html = _esc(verdict.steelman) if verdict else ""
        mechanism_html = _esc(hyp.causal_mechanism)
        basis_html = _esc(hyp.theoretical_basis)

        source_label = "residual" if hid == RESIDUAL_ID else hyp.source
        source_badge_class = "bg-secondary"
        if hyp.source == "text":
            source_badge_class = "bg-info"
        elif hyp.source == "generated":
            source_badge_class = "bg-warning text-dark"
        elif "theory" in hyp.source.lower():
            source_badge_class = "bg-purple"
        detail_id = _dom_id("detail", hid)

        h_rows.append(f"""
        <tr id="hyp-{_esc(hid)}">
          <td>{rank}</td>
          <td><strong>{_esc(hid)}</strong></td>
          <td>{_esc(hyp.description)}</td>
          <td><span class="badge {source_badge_class}" data-bs-toggle="tooltip" title="{_esc(hyp.theoretical_basis)}">{_esc(source_label)}</span></td>
          <td>{_percent(p.prior)}</td>
          <td><strong>{_percent(p.final_posterior)}</strong></td>
          <td>{status_cell}</td>
          <td>{_robustness_badge(p.robustness)}</td>
          <td><span data-bs-toggle="tooltip" title="Posterior range under ±50% perturbation of top drivers">{sens_range}</span> {rank_badge}</td>
          <td>
            <a class="btn btn-sm btn-outline-secondary" data-bs-toggle="collapse" href="#{detail_id}" role="button">Details</a>
          </td>
        </tr>
        <tr class="collapse" id="{detail_id}">
          <td colspan="10" class="bg-light">
            <div class="row p-2">
              <div class="col-md-4"><strong>Causal Mechanism:</strong><br>{mechanism_html}</div>
              <div class="col-md-4"><strong>Theoretical Basis:</strong><br>{basis_html}</div>
              <div class="col-md-4"><strong>Steelman Case:</strong><br>{steelman_html}</div>
            </div>
            <div class="row px-2 pb-2">
              <div class="col-md-4"><strong>Why included:</strong><br>{_esc(hyp.generation_rationale)}</div>
              <div class="col-md-8"><strong>Formulation evidence:</strong><br>{_esc(', '.join(hyp.generation_evidence_ids) or 'Theory/contrast only')}</div>
            </div>
          </td>
        </tr>""")

    comparison_table = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Hypothesis Comparison</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#comparisonBody">Expand</button>
      </div>
      <div class="collapse" id="comparisonBody">
      <div class="card-body table-responsive">
        <table class="table table-striped table-hover sortable-table" id="hypothesis-table">
          <thead><tr>
            {_th("Rank")}
            {_th("ID")}
            {_th("Hypothesis")}
            {_th("Source")}
            {_th("Prior", "Starting support before any evidence is considered (uniform across hypotheses by default)")}
            {_th("Support", "Comparative support: normalized odds across the listed hypotheses after Bayesian updating — not an absolute probability of truth")}
            {_th("Status")}
            {_th("Robustness", "Whether the posterior is driven by few decisive tests (robust) or many weak ones (fragile)")}
            {_th("Sensitivity", "Range of posterior values under ±50% perturbation of the most influential evidence")}
            <th></th>
          </tr></thead>
          <tbody>{''.join(h_rows)}</tbody>
        </table>
      </div>
      </div>
    </div>"""

    if not comparative_support_available:
        candidate_rows = []
        for hyp in result.hypothesis_space.hypotheses:
            prediction_items = "".join(
                f"<li>{_esc(prediction.description)}</li>"
                for prediction in hyp.observable_predictions
            )
            formulation_basis = (
                ", ".join(hyp.generation_evidence_ids)
                or "Theory or contrast only"
            )
            candidate_rows.append(f"""
            <tr id="hyp-{_esc(hyp.id)}">
              <td><strong>{_esc(hyp.id)}</strong></td>
              <td>{_esc(hyp.description)}</td>
              <td>{_esc(hyp.causal_mechanism)}</td>
              <td>{_esc(hyp.theoretical_basis)}</td>
              <td>{_esc(hyp.generation_rationale)}<br>
                <span class="small text-muted">Visible formulation material: {_esc(formulation_basis)}</span>
              </td>
              <td><ul class="mb-0 ps-3">{prediction_items}</ul></td>
            </tr>""")
        comparison_table = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Candidate Explanations</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#comparisonBody">Expand</button>
      </div>
      <div class="collapse" id="comparisonBody">
      <div class="card-body">
        <div class="alert alert-info small">
          <strong>{_esc(readout.label)}:</strong> {_esc(readout.explanation)}
          These candidates are shown without a rank, normalized support percentage, or verdict.
        </div>
        <div class="table-responsive">
          <table class="table table-striped table-hover" id="hypothesis-table">
            <thead><tr>
              {_th("ID")}
              {_th("Candidate explanation")}
              {_th("Proposed mechanism")}
              {_th("Theoretical basis")}
              {_th("Formulation provenance")}
              {_th("Observable follow-up predictions")}
            </tr></thead>
            <tbody>{''.join(candidate_rows)}</tbody>
          </table>
        </div>
      </div>
      </div>
    </div>"""

    # ===== Section 4: Robustness & Sensitivity =====
    sens_rows = []
    for hid in result.bayesian.ranking:
        p = posteriors.get(hid)
        s = sensitivity.get(hid)
        hyp = h_map.get(hid)
        if not p or not hyp:
            continue
        # Top drivers with descriptions
        drivers_html = ""
        for did in p.top_drivers[:3]:
            ev = ev_map.get(did)
            desc = ev.description[:60] if ev else did
            # Find the LR for this driver
            lr_val = None
            for u in p.updates:
                if u.evidence_id == did:
                    lr_val = u.likelihood_ratio
                    break
            lr_str = f" (LR={lr_val:.2f})" if lr_val is not None else ""
            drivers_html += f'<div class="small mb-1"><code>{_esc(did)}</code>: {_esc(desc)}{lr_str}</div>'

        baseline = s.baseline_posterior if s else p.final_posterior
        low = s.posterior_low if s else baseline
        high = s.posterior_high if s else baseline
        # Scale to percentage for bar widths (max 100%)
        bar_low_pct = low * 100
        bar_high_pct = high * 100
        bar_base_pct = baseline * 100

        sens_rows.append(f"""
        <div class="mb-3 p-3 border rounded">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <div><strong>{_esc(hid)}</strong>: {_esc(hyp.description[:80])}
              {_robustness_badge(p.robustness)}</div>
            <div class="text-end">
              <span class="badge bg-primary">Comparative support: {_percent(baseline)}</span>
              {'<span class="badge bg-' + ('success' if s.rank_stable else 'warning') + '">Rank ' + ('stable' if s.rank_stable else 'unstable') + '</span>' if s else ''}
            </div>
          </div>
          <div class="position-relative" style="height:24px;background:#e9ecef;border-radius:4px;overflow:hidden">
            <div style="position:absolute;left:{bar_low_pct:.1f}%;width:{(bar_high_pct - bar_low_pct):.1f}%;height:100%;background:rgba(0,123,255,0.2);border-radius:4px"
              data-bs-toggle="tooltip" title="Sensitivity range: {_percent(low)} to {_percent(high)}"></div>
            <div style="position:absolute;left:0;width:{bar_base_pct:.1f}%;height:100%;background:#007bff;border-radius:4px;opacity:0.8"></div>
            <span style="position:absolute;right:8px;top:2px;font-size:0.8em;font-weight:bold;color:#333">{_percent(baseline)} [{_percent(low)} – {_percent(high)}]</span>
          </div>
          <div class="mt-2"><strong class="small">Top drivers:</strong>{drivers_html}</div>
        </div>""")

    robustness_section = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="How stable are the posteriors? Robustness measures whether results depend on a few strong pieces of evidence or many weak ones. Sensitivity shows how much posteriors change under perturbation.">Robustness &amp; Sensitivity Analysis</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#robustnessBody">Expand</button>
      </div>
      <div class="collapse" id="robustnessBody">
      <div class="card-body">
        {''.join(sens_rows)}
      </div>
      </div>
    </div>"""
    if not comparative_support_available:
        robustness_section = ""

    policy_sensitivity_section = ""
    if comparative_support_available and policy_sensitivity is not None:
        primary_support = {
            posterior.hypothesis_id: posterior.final_posterior
            for posterior in result.bayesian.posteriors
        }
        policy_rows = []
        for scenario in policy_sensitivity.scenarios:
            scenario_support = ", ".join(
                f"{hypothesis_id}: {_percent(scenario.comparative_support[hypothesis_id])}"
                for hypothesis_id in scenario.ranking
            )
            rank_badge = (
                '<span class="badge bg-danger">rank changed</span>'
                if scenario.rank_changed_from_primary
                else '<span class="badge bg-success">rank preserved</span>'
            )
            policy_rows.append(f"""
            <tr>
              <td><strong>{_esc(scenario.label)}</strong></td>
              <td>{_esc(' → '.join(scenario.ranking))}</td>
              <td>{_esc(scenario_support)}</td>
              <td>{rank_badge}</td>
              <td>{_percent(scenario.max_absolute_support_shift)}</td>
              <td>{'fresh review required' if scenario.narrative_reassessment_required else 'no numerical trigger'}</td>
            </tr>""")
        primary_support_text = ", ".join(
            f"{hypothesis_id}: {_percent(primary_support[hypothesis_id])}"
            for hypothesis_id in result.bayesian.ranking
        )
        policy_sensitivity_section = f"""
    <div class="card mb-4 shadow-sm" id="policy-sensitivity">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Likelihood Policy Custody and Legacy Sensitivity</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#policySensitivityBody">Expand</button>
      </div>
      <div class="collapse" id="policySensitivityBody"><div class="card-body">
        <div class="alert alert-info small">
          <strong>Primary:</strong> uncapped centered raw likelihood ratios with continuous log-scale relevance.
          Source type does not cap diagnostic strength. Primary support: {_esc(primary_support_text)}.
        </div>
        <div class="table-responsive"><table class="table table-sm table-striped">
          <thead><tr>{_th('Scenario')}{_th('Ranking')}{_th('Comparative support')}{_th('Rank effect')}{_th('Largest support shift')}{_th('Verdict / strength prose')}</tr></thead>
          <tbody>{''.join(policy_rows)}</tbody>
        </table></div>
        <p class="small text-muted mb-0">The 20:1 cap, 5:1/20:1 source-type caps, and former 0.4 floor are historical stress scenarios. They are not privileged estimates and do not overwrite the raw likelihood vectors.</p>
      </div></div>
    </div>"""

    # ===== Section 5: Diagnostic Test Matrix (Accordion by hypothesis) =====
    # Built from the coherent likelihood vectors: per evidence item the relative
    # likelihood under each hypothesis, and the derived per-hypothesis LR
    # (relative_likelihood / geometric mean of the item's vector).
    hyp_ids = [h.id for h in result.hypothesis_space.hypotheses]
    matrix = dict(lr_matrix(result.audited_testing, hyp_ids))  # evidence_id -> {hyp_id: lr}
    # evidence_id -> {hyp_id: (relative_likelihood, diagnostic_type)}, plus item meta
    vec_by_ev: dict[str, dict] = {}
    for item in result.audited_testing.evidence_likelihoods:
        vec_by_ev[item.evidence_id] = {
            "relevance": item.relevance,
            "justification": item.justification,
            "cells": {
                hl.hypothesis_id: (hl.relative_likelihood, hl.diagnostic_type)
                for hl in item.hypothesis_likelihoods
            },
        }

    test_accordion_items = []
    total_evals = 0
    informative_evals = 0

    for h in result.hypothesis_space.hypotheses:
        h_label = f"{h.id}: {h.description[:60]}"
        matrix_rows: list[tuple[float, str]] = []
        for evidence_id, lrs in matrix.items():
            lr = lrs.get(h.id, 1.0)
            total_evals += 1
            if 0.9 < lr < 1.1:
                continue
            informative_evals += 1
            matrix_rows.append((lr, evidence_id))
        matrix_rows.sort(key=lambda x: abs(math.log(max(x[0], 0.01))), reverse=True)

        body = f"""
            <table class="table table-sm table-bordered mb-0 sortable-table">
              <thead><tr>
                {_th("Evidence")}
                {_th("Direction", "Whether this evidence favors (LR>1) or weighs against (LR<1) this hypothesis relative to the others")}
                {_th("Rel. likelihood", "Relative likelihood of this evidence under this hypothesis on the item's shared scale (only ratios across hypotheses matter)")}
                {_th("Effective LR", "Centered raw likelihood ratio raised to the continuous relevance weight. The headline path applies no pairwise or source-type cap. LR>1 favors this hypothesis")}
                {_th("Diagnostic", "Van Evera character of this evidence for this hypothesis")}
                {_th("Relevance", "Continuous log-scale weight from 0 to 1. Only exact 0 is neutral")}
                {_th("Justification")}
              </tr></thead>
              <tbody>"""
        for lr, evidence_id in matrix_rows:
            ev = ev_map.get(evidence_id)
            ev_label = ev.description[:80] if ev else evidence_id
            meta = vec_by_ev.get(evidence_id, {})
            rel_like, dtype = meta.get("cells", {}).get(h.id, (None, "straw_in_the_wind"))
            relevance = meta.get("relevance", 1.0)
            justification = meta.get("justification", "")
            lr_color = "#28a745" if lr > 1.1 else "#dc3545"
            direction = "favors" if lr > 1.1 else "against"
            dir_color = "#28a745" if lr > 1.1 else "#dc3545"
            rel_like_str = f"{rel_like:.2f}" if rel_like is not None else "—"
            body += f"""
                <tr>
                  <td class="small" data-bs-toggle="tooltip" title="{_esc(ev.source_text[:200]) if ev else ''}">{_esc(ev_label)}</td>
                  <td><span class="badge" style="background:{dir_color}">{direction}</span></td>
                  <td>{rel_like_str}</td>
                  <td><strong style="color:{lr_color}">{lr:.2f}</strong></td>
                  <td>{_diagnostic_badge(dtype)}</td>
                  <td>{relevance:.2f}</td>
                  <td class="small">{_esc(justification)}</td>
                </tr>"""
        body += "</tbody></table>"

        collapsed = "" if h == result.hypothesis_space.hypotheses[0] else "collapsed"
        show = "show" if h == result.hypothesis_space.hypotheses[0] else ""
        test_id = _dom_id("test", h.id)
        test_accordion_items.append(f"""
        <div class="accordion-item">
          <h2 class="accordion-header">
            <button class="accordion-button {collapsed}" type="button" data-bs-toggle="collapse" data-bs-target="#{test_id}" title="Show or hide diagnostic evidence evaluations for {_esc(h_label)}.">
              {_esc(h_label)} <span class="badge bg-info ms-2">{len(matrix_rows)} informative</span>
            </button>
          </h2>
          <div id="{test_id}" class="accordion-collapse collapse {show}" data-bs-parent="#testAccordion">
            <div class="accordion-body">{body}</div>
          </div>
        </div>""")

    skipped_count = total_evals - informative_evals
    skipped_note = f'<p class="text-muted mb-3">{informative_evals} informative / {total_evals} total evaluations shown. {skipped_count} uninformative (LR ≈ 1.0) hidden.</p>'

    test_matrix = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="Each evidence item gets a likelihood vector across all hypotheses; the per-hypothesis LR is derived from that vector (relative likelihood over the geometric mean), so the comparisons are coherent.">Diagnostic Test Matrix</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#testMatrixBody">Expand</button>
      </div>
      <div class="collapse" id="testMatrixBody">
      <div class="card-body">
        {skipped_note}
        <div class="accordion" id="testAccordion">
          {''.join(test_accordion_items)}
        </div>
      </div>
      </div>
    </div>"""

    # ===== Section 6: Bayesian Update Summary =====
    trail_items = []
    for p_obj in result.bayesian.posteriors:
        hyp = h_map.get(p_obj.hypothesis_id)
        h_label = f"{p_obj.hypothesis_id}: {hyp.description[:50]}" if hyp else p_obj.hypothesis_id
        final_width = max(2, int(p_obj.final_posterior * 100))

        # Build SVG sparkline of posterior progression
        svg_points: list[tuple[float, float]] = []
        svg_w, svg_h = 500, 80
        updates_with_movement = [u for u in p_obj.updates if not (0.95 < u.likelihood_ratio < 1.05)]
        n_points = len(updates_with_movement) + 1  # +1 for the prior
        if n_points > 1:
            x_step = svg_w / max(n_points - 1, 1)
            # Start with prior
            svg_points.append((0, svg_h - p_obj.prior * svg_h))
            for i, u in enumerate(updates_with_movement):
                x = (i + 1) * x_step
                y = svg_h - u.posterior * svg_h
                svg_points.append((x, y))
            polyline_str = " ".join(f"{x:.1f},{y:.1f}" for x, y in svg_points)
            # Color dots by LR direction
            svg_dots = ""
            for i, u in enumerate(updates_with_movement):
                x = (i + 1) * x_step
                y = svg_h - u.posterior * svg_h
                dot_color = "#28a745" if u.likelihood_ratio > 1 else "#dc3545"
                ev = ev_map.get(u.evidence_id)
                tip = f"{ev.description[:40] if ev else u.evidence_id} (LR={u.likelihood_ratio:.2f})"
                svg_dots += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{dot_color}"><title>{_esc(tip)}</title></circle>'
            sparkline_svg = f"""
            <svg width="100%" viewBox="0 0 {svg_w} {svg_h + 10}" style="max-height:100px" class="mt-1">
              <rect x="0" y="0" width="{svg_w}" height="{svg_h}" fill="#f8f9fa" rx="3"/>
              <line x1="0" y1="{svg_h - p_obj.prior * svg_h:.1f}" x2="{svg_w}" y2="{svg_h - p_obj.prior * svg_h:.1f}" stroke="#ccc" stroke-dasharray="4"/>
              <text x="{svg_w - 2}" y="{svg_h - p_obj.prior * svg_h - 3:.1f}" font-size="9" fill="#999" text-anchor="end">prior {p_obj.prior:.3f}</text>
              <polyline points="{polyline_str}" fill="none" stroke="#007bff" stroke-width="1.5"/>
              <circle cx="0" cy="{svg_h - p_obj.prior * svg_h:.1f}" r="3" fill="#007bff"><title>Prior: {p_obj.prior:.3f}</title></circle>
              {svg_dots}
              <text x="{svg_w - 2}" y="{svg_h + 9}" font-size="9" fill="#333" text-anchor="end">{n_points - 1} updates</text>
            </svg>"""
        else:
            sparkline_svg = ""
        trail_graph_id = _dom_id("trailGraph", p_obj.hypothesis_id)
        trail_table_id = _dom_id("trail", p_obj.hypothesis_id)

        # Build collapsible update trail table
        trail_rows = ""
        for u in p_obj.updates:
            ev = ev_map.get(u.evidence_id)
            ev_label = ev.description[:60] if ev else u.evidence_id
            lr_color = "#28a745" if u.likelihood_ratio > 1 else "#dc3545" if u.likelihood_ratio < 1 else "#6c757d"
            # Skip LR ≈ 1 in the detail table too
            if 0.95 < u.likelihood_ratio < 1.05:
                continue
            trail_rows += f"""
            <tr>
              <td class="small">{_esc(ev_label)}</td>
              <td style="color:{lr_color};font-weight:bold">{u.likelihood_ratio:.3f}</td>
              <td>{u.posterior:.4f}</td>
            </tr>"""

        trail_items.append(f"""
        <div class="mb-3 p-2 border-bottom">
          <div class="d-flex justify-content-between align-items-center mb-1">
            <strong>{_esc(h_label)}</strong>
            <div>
              {_robustness_badge(p_obj.robustness)}
              <span class="badge bg-primary ms-1">{p_obj.final_posterior:.3f}</span>
            </div>
          </div>
          <div style="background:#e9ecef;border-radius:4px;overflow:hidden;height:22px;position:relative">
            <div style="width:{final_width}%;height:100%;background:#007bff;border-radius:4px;transition:width 0.3s"></div>
            <span style="position:absolute;right:8px;top:1px;font-size:0.8em;font-weight:bold">{p_obj.prior:.3f} → {p_obj.final_posterior:.3f}</span>
          </div>
          <div class="mt-1">
            <a class="btn btn-sm btn-link p-0" data-bs-toggle="collapse" href="#{trail_graph_id}">Show update graph</a>
            <span class="text-muted mx-1">|</span>
            <a class="btn btn-sm btn-link p-0" data-bs-toggle="collapse" href="#{trail_table_id}">Show update table</a>
          </div>
          <div class="collapse" id="{trail_graph_id}">
            {sparkline_svg}
            <div class="small text-muted mt-1">Each dot is an evidence update. <span style="color:#28a745">Green</span> = LR &gt; 1 (supports). <span style="color:#dc3545">Red</span> = LR &lt; 1 (opposes). Dashed line = prior. Hover dots for details.</div>
          </div>
          <div class="collapse" id="{trail_table_id}">
            <table class="table table-sm mt-1 sortable-table" style="font-size:0.85em">
              <thead><tr>{_th("Evidence")}{_th("Effective LR", "Uncapped centered likelihood ratio after continuous log-scale relevance discount")}{_th("Cumulative Posterior", "Running posterior after this update")}</tr></thead>
              <tbody>{trail_rows}</tbody>
            </table>
          </div>
        </div>""")

    bayesian_section = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="Starting from the prior, each evidence item updates the comparative support via its likelihood ratio. LR > 1 increases support, LR < 1 decreases it. The result is support relative to the listed hypotheses, not an absolute probability.">Bayesian Update Summary</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#bayesianBody">Expand</button>
      </div>
      <div class="collapse" id="bayesianBody">
      <div class="card-body">{''.join(trail_items)}</div>
      </div>
    </div>"""
    if not comparative_support_available:
        bayesian_section = ""

    # ===== Section 6b: Diagnostic Test Matrix =====
    diagnostic_section = ""
    if result.diagnostic_matrix:
        dm = result.diagnostic_matrix
        ev_lookup = {ev.id: ev for ev in result.extraction.evidence}
        h_lookup = {h.id: h.description[:50] for h in result.hypothesis_space.hypotheses}
        dm_rows = []
        for pair in dm.rival_pair_diagnostics:
            cap_badge = '<span class="badge bg-danger ms-1">NO ACCEPTED DISCRIMINATORS — GRADE LIMITED</span>' if pair.grade_capped else ""
            disc_items = []
            for d in sorted(pair.discriminators, key=lambda x: -abs(x.log_lr_h1_over_h2))[:5]:
                ev = ev_lookup.get(d.evidence_id)
                ev_label = (ev.description[:55] + "…") if ev else d.evidence_id
                strength_cls = "bg-danger" if d.strength == "decisive" else "bg-warning text-dark"
                favors_label = pair.h1_id if d.favors == "h1" else pair.h2_id
                lr_ratio = abs(d.log_lr_h1_over_h2)
                prediction_lineage = ", ".join(
                    f"{link.prediction_id} ({link.assessment})"
                    for link in d.prediction_links
                )
                disc_items.append(
                    f'<li class="small">'
                    f'<span class="badge {strength_cls}">{d.strength}</span> '
                    f'<span data-bs-toggle="tooltip" title="{_esc(ev.source_text[:200]) if ev else ""}">{_esc(ev_label)}</span> '
                    f'→ favors <strong>{_esc(favors_label)}</strong> '
                    f'(log-ratio={lr_ratio:.2f})<br>'
                    f'<span class="text-muted">Prediction lineage: '
                    f'{_esc(prediction_lineage)}</span>'
                    f'</li>'
                )
            overflow = len(pair.discriminators) - 5
            if overflow > 0:
                disc_items.append(f'<li class="small text-muted">…and {overflow} more</li>')
            disc_html = (
                f'<ul class="mb-0 ps-3">{"".join(disc_items)}</ul>'
                if disc_items
                else '<span class="text-muted small">none</span>'
            )
            dm_rows.append(f"""
            <tr>
              <td class="small"><code>{_esc(pair.h1_id)}</code> <span class="text-muted">vs</span> <code>{_esc(pair.h2_id)}</code>{cap_badge}</td>
              <td class="small">{_esc(h_lookup.get(pair.h1_id, pair.h1_id))}</td>
              <td class="small">{_esc(h_lookup.get(pair.h2_id, pair.h2_id))}</td>
              <td>{_esc(str(pair.discriminator_count))}</td>
              <td>{disc_html}</td>
            </tr>""")
        cap_note = (
            f'<div class="alert alert-danger mb-3 small">A-level claim blocked: '
            f'{len(dm.pairs_without_discriminators)} rival pair(s) have no source-grounded discriminators. '
            f'These pairs: {", ".join(f"{p[0]}↔{p[1]}" for p in dm.pairs_without_discriminators)}.'
            f'</div>'
            if dm.grade_cap_applied else ""
        )
        diagnostic_section = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="For each rival pair, every non-equal comparison retained by the independent semantic audit. Predeclared predictions are strong provenance, not a universal gate.">Diagnostic Test Matrix</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#diagnosticBody">Expand</button>
      </div>
      <div class="collapse" id="diagnosticBody">
        <div class="card-body">
          {cap_note}
          <p class="small text-muted">Every non-equal audited comparison is a discriminator. Limited = below 2×, strong = 2–5×, and decisive = 5×+; these are magnitude descriptions, not admission thresholds. Up to 5 strongest are shown per pair.</p>
          <div class="table-responsive">
            <table class="table table-sm table-striped sortable-table" id="diagnostic-matrix-table">
              <thead><tr>
                {_th("Rival pair")}
                {_th("H1 description")}
                {_th("H2 description")}
                {_th("# discriminators")}
                {_th("Top discriminators")}
              </tr></thead>
              <tbody>{''.join(dm_rows)}</tbody>
            </table>
          </div>
        </div>
      </div>
    </div>"""

    # ===== Section 6c: Structural Critic (collapsed by default) =====
    _CRITIC_SEVERITY_COLOR = {"high": "danger", "medium": "warning", "low": "secondary"}
    _CRITIC_TYPE_COLOR = {
        "confound": "danger",
        "missing_pathway": "warning",
        "void_link": "secondary",
        "too_strong_claim": "warning",
        "confirmed_link": "success",
    }

    critic_section = ""
    if result.critic:
        cr = result.critic
        reelicit_note = ""
        if cr.re_elicitation_needed:
            reelicit_note = (
                '<div class="alert alert-info mt-2 mb-2 py-2 px-3">'
                '<strong>Pass 3 was re-elicited</strong> after high-severity findings. '
                'result.json contains updated posteriors; result_base.json has the pre-critic snapshot.'
                '</div>'
            )

        # Build findings table
        ev_ids = {ev.id for ev in result.extraction.evidence}
        critic_hyp_ids = {h.id for h in result.hypothesis_space.hypotheses}
        defect_rows = []
        confirmed_rows = []
        for f in cr.findings:
            sev_color = _CRITIC_SEVERITY_COLOR.get(f.severity, "secondary")
            type_color = _CRITIC_TYPE_COLOR.get(f.finding_type, "secondary")
            target_html = _esc(f.target)
            if f.target_type == "evidence" and f.target in ev_ids:
                target_html = f'<a href="#ev-{_esc(f.target)}">{_esc(f.target)}</a>'
            elif f.target_type == "hypothesis" and f.target in critic_hyp_ids:
                target_html = f'<a href="#hyp-{_esc(f.target)}">{_esc(f.target)}</a>'

            row = f"""
            <tr>
              <td><span class="badge bg-{type_color}">{_esc(f.finding_type)}</span></td>
              <td class="small font-monospace">{target_html}</td>
              <td><span class="badge bg-{sev_color}">{_esc(f.severity)}</span></td>
              <td class="small">{_esc(f.reasoning)}</td>
              <td class="small">{_esc(f.recommendation)}</td>
            </tr>"""

            if f.finding_type == "confirmed_link":
                confirmed_rows.append(row)
            else:
                defect_rows.append(row)

        findings_html = ""
        if defect_rows:
            findings_html = f"""
          <div class="table-responsive mt-3">
            <table class="table table-sm table-striped">
              <thead><tr>
                <th>Type</th><th>Target</th><th>Severity</th><th>Reasoning</th><th>Recommendation</th>
              </tr></thead>
              <tbody>{''.join(defect_rows)}</tbody>
            </table>
          </div>"""
        else:
            findings_html = '<p class="text-muted small mt-2">No structural defects found.</p>'

        confirmed_html = ""
        if confirmed_rows:
            confirmed_html = f"""
          <div class="mt-3">
            <h6 class="text-success">&#10003; Structural Anchors (confirmed_link)</h6>
            <div class="table-responsive">
              <table class="table table-sm table-bordered border-success">
                <thead class="table-success"><tr>
                  <th>Type</th><th>Target</th><th>Severity</th><th>Reasoning</th><th>Recommendation</th>
                </tr></thead>
                <tbody>{''.join(confirmed_rows)}</tbody>
              </table>
            </div>
          </div>"""

        # Badge counts only defects (confirmed_link is positive, not a problem)
        n_high = sum(1 for f in cr.findings if f.severity == "high" and f.finding_type != "confirmed_link")
        n_defects = sum(1 for f in cr.findings if f.finding_type != "confirmed_link")
        n_finding_badge = (
            f'<span class="badge bg-danger ms-2">{n_high} high</span>'
            if n_high else
            f'<span class="badge bg-secondary ms-2">{n_defects} findings</span>'
        )

        critic_section = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="Structural review of causal graph and likelihood claims. Flags confounds, missing pathways, void links, too-strong claims, and confirmed links. Advisory only — numeric changes route through re-elicitation of Pass 3.">
          Structural Critic{n_finding_badge}
        </h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#criticBody">Expand</button>
      </div>
      <div class="collapse" id="criticBody">
        <div class="card-body">
          {reelicit_note}
          <p class="small text-muted mb-2">{_esc(cr.summary)}</p>
          {findings_html}
          {confirmed_html}
        </div>
      </div>
    </div>"""

    # ===== Section 7: Evidence List (collapsed by default) =====
    _GENRE_BADGE: dict[str, str] = {
        "overview": "bg-secondary",
        "primary_document": "bg-success",
        "speech": "bg-info text-dark",
        "legal_constitutional": "bg-primary",
        "memoir": "bg-warning text-dark",
        "parliamentary_record": "bg-dark",
        "secondary_analysis": "bg-secondary",
        "news_dispatch": "bg-danger",
        "other": "bg-light text-dark border",
    }
    _TRACE_BADGE: dict[str, str] = {
        "direct": "bg-success",
        "indirect": "bg-warning text-dark",
        "background": "bg-light text-dark border",
    }

    inventory_triage = _evidence_triage_summary(result)
    _TRIAGE_BADGE = {
        "excluded_from_update": "bg-secondary",
        "top_driver": "bg-danger",
        "displayed_discriminator": "bg-warning text-dark",
        "background_weak_signal": "bg-dark",
        "low_relevance": "bg-light text-dark border",
        "near_neutral": "bg-light text-dark border",
        "weak_signal": "bg-secondary",
        "not_tested": "bg-danger",
    }
    ev_rows = []
    for ev in result.extraction.evidence:
        type_badge = '<span class="badge bg-info">Empirical</span>' if ev.evidence_type == "empirical" else '<span class="badge bg-warning text-dark">Interpretive</span>'
        genre_html = (
            f'<span class="badge {_GENRE_BADGE.get(ev.source_genre, "bg-secondary")}">{_esc(ev.source_genre)}</span>'
            if ev.source_genre
            else '<span class="text-muted small">—</span>'
        )
        trace_html = (
            f'<span class="badge {_TRACE_BADGE.get(ev.trace_production_relevance, "bg-secondary")}">{_esc(ev.trace_production_relevance)}</span>'
            if ev.trace_production_relevance
            else '<span class="text-muted small">—</span>'
        )
        group_html = f'<span class="small text-muted">{_esc(ev.source_group)}</span>' if ev.source_group else ""
        disposition = inventory_triage["dispositions"].get(ev.id, "not_tested")
        disposition_html = (
            f'<span class="badge {_TRIAGE_BADGE[disposition]}">'
            f'{_esc(inventory_triage["labels"][disposition])}</span>'
        )
        ev_rows.append(f"""
        <tr id="ev-{_esc(ev.id)}" data-evidence-triage="{_esc(disposition)}">
          <td><code class="small">{_esc(ev.id)}</code></td>
          <td>{_esc(ev.description)}</td>
          <td>{type_badge}</td>
          <td>{disposition_html}</td>
          <td>{_esc(ev.approximate_date or 'N/A')}</td>
          <td><code class="small">{_esc(ev.source_id or 'unassigned')}</code><br><code class="small text-muted">{_esc(ev.source_span_id or 'legacy span')}</code><br><span class="small">Anchor: &ldquo;{_esc(ev.source_quote or 'legacy/unavailable')}&rdquo;</span><br>{genre_html}{(' ' + group_html) if group_html else ''}</td>
          <td>{trace_html}</td>
          <td>
            <span class="d-inline-block text-truncate" style="max-width:200px" data-bs-toggle="tooltip" title="{_esc(ev.source_text)}">{_esc(ev.source_text[:80])}...</span>
          </td>
        </tr>""")

    evidence_section = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0">Evidence Inventory</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#evidenceBody" title="Show or hide the complete evidence inventory; no items are deleted.">
          Show/Hide ({len(result.extraction.evidence)} items)
        </button>
      </div>
      <div class="collapse" id="evidenceBody">
        <div class="card-body table-responsive">
          <table class="table table-sm table-striped sortable-table" id="evidence-table">
            <thead><tr>
              {_th("ID")}
              {_th("Description")}
              {_th("Type", "Empirical = facts/events/actions. Interpretive = historian arguments/scholarly claims.")}
              {_th("Disposition", "How this item enters the current analysis; retained items are never silently discarded.")}
              {_th("Date")}
              {_th("Source / Genre / Group", "Typed packet source ID, source genre, and section group for provenance auditing.")}
              {_th("Trace role", "direct = mechanism acting; indirect = circumstantial; background = context.")}
              {_th("Source Text")}
            </tr></thead>
            <tbody>{''.join(ev_rows)}</tbody>
          </table>
        </div>
      </div>
    </div>"""

    # ===== Section 8: Absence-of-Evidence Findings =====
    absence_section = ""
    if result.absence and (
        result.absence.evaluations or result.absence.source_silence_likelihoods
    ):
        # Group by hypothesis
        absence_by_hyp: dict[str, list] = {}
        for ae in result.absence.evaluations:
            absence_by_hyp.setdefault(ae.hypothesis_id, []).append(ae)

        absence_items = []
        for hid, aes in absence_by_hyp.items():
            hyp = h_map.get(hid)
            h_label = f"{hid}: {hyp.description}" if hyp else hid
            rows = ""
            for ae in aes:
                pred_desc = pred_desc_map.get(ae.prediction_id) or ae.prediction_id
                extractable_tip = "Would this evidence appear in a text of this scope if it existed?"
                extractable_badge = (
                    f'<span class="badge bg-warning text-dark" data-bs-toggle="tooltip" title="{extractable_tip}">Yes</span>'
                    if ae.would_be_extractable
                    else f'<span class="badge bg-secondary" data-bs-toggle="tooltip" title="{extractable_tip}">No</span>'
                )
                genre_cell = ""
                if ae.expected_source_genre:
                    genre_cell = f'<span class="badge bg-info text-dark">{_esc(ae.expected_source_genre)}</span>'
                    if ae.expected_source_location:
                        genre_cell += f'<br><small class="text-muted">{_esc(ae.expected_source_location)}</small>'
                else:
                    genre_cell = '<span class="text-muted small">—</span>'
                rows += f"""
                <tr>
                  <td class="small">{_esc(pred_desc)}</td>
                  <td>{_esc(ae.missing_evidence)}</td>
                  <td>{_severity_badge(ae.severity)}</td>
                  <td>{extractable_badge}</td>
                  <td>{genre_cell}</td>
                  <td class="small">{_esc(ae.reasoning)}</td>
                </tr>"""

            absence_items.append(f"""
            <div class="mb-3">
              <h6>{_esc(h_label)}</h6>
              <table class="table table-sm table-bordered">
                <thead><tr>
                  {_th("Prediction")}
                  {_th("Missing Evidence")}
                  {_th("Severity")}
                  {_th("Extractable?", "Would this evidence appear in a text of this scope and genre if it actually existed?")}
                  {_th("Acquire from", "Source genre and collection where this missing trace would appear — use to plan source acquisition.")}
                  {_th("Reasoning")}
                </tr></thead>
                <tbody>{rows}</tbody>
              </table>
            </div>""")

        quantitative_absence = ""
        absence_audit = result.absence.source_silence_audit_resolution
        no_absence = result.absence.no_absence_bayesian
        if absence_audit is not None and no_absence is not None:
            accepted_ids = {
                judgment.finding_id
                for judgment in absence_audit.judgments
                if judgment.accepted
            }
            audit_judgments = {
                judgment.finding_id: judgment
                for judgment in absence_audit.judgments
            }
            source_silence_rows = ""
            for candidate in result.absence.source_silence_likelihoods:
                if candidate.finding_id not in accepted_ids:
                    continue
                judgment = audit_judgments[candidate.finding_id]
                vector = ", ".join(
                    f"{item.hypothesis_id}: {item.source_silence_probability:.3f}"
                    for item in candidate.hypothesis_likelihoods
                )
                opportunity_items = "".join(
                    f"""
                    <li class="mb-2"><code>{_esc(opportunity.source_id)}</code>:
                      trace-if-true observability
                      <strong>{opportunity.trace_if_true_observability:.3f}</strong>;
                      false-assertion probability
                      <strong>{opportunity.false_assertion_probability:.3f}</strong>.
                      {_esc(opportunity.reasoning)}
                      {'<br><span class="text-muted">Limitations: ' + _esc('; '.join(opportunity.limitations)) + '</span>' if opportunity.limitations else ''}
                    </li>"""
                    for opportunity in candidate.source_opportunities
                )
                source_silence_rows += f"""
                <tr><td>{_esc(candidate.finding_id)}</td>
                <td>{_esc(candidate.prediction_id)}</td>
                <td>{_esc(', '.join(item.source_id for item in candidate.source_opportunities))}</td>
                <td class="font-monospace small">{_esc(vector)}</td></tr>
                <tr class="table-light"><td colspan="4">
                  <details>
                    <summary class="text-primary fw-semibold">Assumptions and independent audit</summary>
                    <div class="mt-2 small">
                      <ul class="mb-2">{opportunity_items}</ul>
                      <p class="mb-1"><strong>Dependence group:</strong>
                        <code>{_esc(candidate.dependence_group or 'none declared')}</code></p>
                      <p class="mb-1"><strong>Audit:</strong> {_esc(judgment.reasoning)}</p>
                      <p class="mb-1"><strong>Reviewer route:</strong>
                        <code>{_esc(absence_audit.reviewer_model)}</code></p>
                      <p class="mb-0 text-muted"><strong>Bound lineage:</strong>
                        candidate <code>{_esc(absence_audit.candidate_sha256)}</code>;
                        testing <code>{_esc(absence_audit.testing_sha256)}</code>;
                        audit context <code>{_esc(absence_audit.audit_context_sha256)}</code>.</p>
                    </div>
                  </details>
                </td></tr>"""
            if source_silence_rows:
                no_absence_support = {
                    item.hypothesis_id: item.final_posterior
                    for item in no_absence.posteriors
                }
                with_absence_support = {
                    item.hypothesis_id: item.final_posterior
                    for item in result.bayesian.posteriors
                }
                support_delta_rows = "".join(
                    f"<tr><td>{_esc(hypothesis_id)}</td><td>{no_absence_support[hypothesis_id]:.3f}</td>"
                    f"<td>{with_absence_support[hypothesis_id]:.3f}</td>"
                    f"<td>{with_absence_support[hypothesis_id] - no_absence_support[hypothesis_id]:+.3f}</td></tr>"
                    for hypothesis_id in sorted(
                        no_absence_support.keys() & with_absence_support.keys()
                    )
                )
                quantitative_absence = f"""
            <div class="alert alert-info">
              <strong>Audited source-silence inference.</strong> These are likelihoods
              of this source record remaining silent under each rival—not probabilities
              that an event was absent from the world. Compare the retained no-absence
              counterfactual below. These accepted comparisons are source-silence
              discriminators; they are separate from the ordinary positive-evidence
              diagnostic matrix. Any statement that the positive-evidence matrix has
              no realized discriminator does not negate this update.
            </div>
            <table class="table table-sm table-bordered">
              <thead><tr><th>Finding</th><th>Prediction</th><th>Admitted source opportunity</th><th>P(source silence | rival)</th></tr></thead>
              <tbody>{source_silence_rows}</tbody>
            </table>
            <table class="table table-sm table-bordered">
              <thead><tr><th>Hypothesis</th><th>Without source silence</th><th>With source silence</th><th>Shift</th></tr></thead>
              <tbody>{support_delta_rows}</tbody>
            </table>"""

        absence_note = (
            "Predicted evidence not found in the text. Independently accepted "
            "source-silence vectors affect confirmatory comparative support; all "
            "other findings remain qualitative or acquisition-only."
            if quantitative_absence
            else "Predicted evidence not found in the text. These findings inform "
            "the synthesis qualitatively but do not affect comparative support."
        )
        absence_section = f"""
    <div class="card mb-4 shadow-sm" id="source-silence">
      <div class="card-header d-flex justify-content-between align-items-center">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="Evidence that hypotheses predict should exist but was not found in the text. These are 'failed hoop tests' — the absence of expected evidence is informative about hypothesis validity.">Absence-of-Evidence Findings</h4>
        <button class="btn btn-sm btn-outline-primary section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#absenceBody">Expand</button>
      </div>
      <div class="collapse" id="absenceBody">
      <div class="card-body">
        <p class="text-muted">{_esc(absence_note)}</p>
        {quantitative_absence}
        {''.join(absence_items)}
      </div>
      </div>
    </div>"""

    # ===== Section 8b: Analytical Refinement =====
    refinement_section = ""
    if result.refinement is not None:
        ref = result.refinement

        # Summary stats
        stats_parts = []
        if ref.new_evidence:
            stats_parts.append(f"{len(ref.new_evidence)} new evidence")
        if ref.reinterpreted_evidence:
            stats_parts.append(f"{len(ref.reinterpreted_evidence)} reinterpretations")
        if ref.new_causal_edges:
            stats_parts.append(f"{len(ref.new_causal_edges)} new edges")
        if ref.spurious_extractions:
            stats_parts.append(f"{len(ref.spurious_extractions)} removed")
        if ref.hypothesis_refinements:
            stats_parts.append(f"{len(ref.hypothesis_refinements)} refinements")
        if ref.missing_mechanisms:
            stats_parts.append(f"{len(ref.missing_mechanisms)} missing mechanisms")
        stats_bar = " | ".join(stats_parts) if stats_parts else "No changes"

        # New evidence table
        new_ev_html = ""
        if ref.new_evidence:
            new_ev_rows = ""
            for ne in ref.new_evidence:
                type_badge = '<span class="badge bg-info">Empirical</span>' if ne.evidence_type == "empirical" else '<span class="badge bg-warning text-dark">Interpretive</span>'
                new_ev_rows += f"""
                <tr>
                  <td><code class="small">{_esc(ne.id)}</code></td>
                  <td>{_esc(ne.description)}</td>
                  <td>{type_badge}</td>
                  <td class="small"><em>{_esc(ne.source_text[:200])}</em></td>
                  <td class="small">{_esc(ne.rationale)}</td>
                </tr>"""
            new_ev_html = f"""
            <h6>New Evidence</h6>
            <table class="table table-sm table-striped">
              <thead><tr>
                {_th("ID")}{_th("Description")}{_th("Type")}{_th("Source Text")}{_th("Rationale")}
              </tr></thead>
              <tbody>{new_ev_rows}</tbody>
            </table>"""

        # Reinterpretations table
        reint_html = ""
        if ref.reinterpreted_evidence:
            reint_rows = ""
            for ri in ref.reinterpreted_evidence:
                reint_rows += f"""
                <tr>
                  <td><code class="small">{_esc(ri.evidence_id)}</code></td>
                  <td><span class="badge bg-secondary">{_esc(ri.original_type)}</span> &rarr; <span class="badge bg-info">{_esc(ri.new_type)}</span></td>
                  <td class="small">{_esc(ri.reinterpretation)}</td>
                </tr>"""
            reint_html = f"""
            <h6>Reinterpretations</h6>
            <table class="table table-sm table-striped">
              <thead><tr>
                {_th("Evidence ID")}{_th("Type Change")}{_th("Reinterpretation")}
              </tr></thead>
              <tbody>{reint_rows}</tbody>
            </table>"""

        # Spurious removals table
        spur_html = ""
        if ref.spurious_extractions:
            spur_rows = ""
            for se in ref.spurious_extractions:
                type_badge = '<span class="badge bg-danger">Evidence</span>' if se.item_type == "evidence" else '<span class="badge bg-warning text-dark">Causal Edge</span>'
                spur_rows += f"""
                <tr>
                  <td><code class="small" style="text-decoration:line-through">{_esc(se.item_id)}</code></td>
                  <td>{type_badge}</td>
                  <td class="small">{_esc(se.reason)}</td>
                </tr>"""
            spur_html = f"""
            <h6>Spurious Removals</h6>
            <table class="table table-sm table-striped">
              <thead><tr>
                {_th("Item ID")}{_th("Type")}{_th("Reason")}
              </tr></thead>
              <tbody>{spur_rows}</tbody>
            </table>"""

        # Hypothesis refinements (grouped by hypothesis)
        hyp_ref_html = ""
        if ref.hypothesis_refinements:
            by_hyp: dict[str, list] = {}
            for hr in ref.hypothesis_refinements:
                by_hyp.setdefault(hr.hypothesis_id, []).append(hr)

            hyp_ref_items = ""
            for hid, refinements in by_hyp.items():
                hyp = h_map.get(hid)
                h_label = f"{hid}: {hyp.description[:60]}" if hyp else hid
                ref_rows = ""
                for hr in refinements:
                    type_colors = {
                        "sharpen_mechanism": "bg-info",
                        "add_prediction": "bg-success",
                        "reframe": "bg-primary",
                        "merge_suggestion": "bg-warning text-dark",
                    }
                    badge_class = type_colors.get(hr.refinement_type, "bg-secondary")
                    label = hr.refinement_type.replace("_", " ").title()

                    if hr.refinement_type == "merge_suggestion":
                        ref_rows += f"""
                        <div class="alert alert-warning small mb-2">
                          <span class="badge {badge_class}">{label}</span>
                          {_esc(hr.description)}
                        </div>"""
                    else:
                        ref_rows += f"""
                        <div class="mb-2 small">
                          <span class="badge {badge_class}">{label}</span>
                          {_esc(hr.description)}
                        </div>"""

                hyp_ref_items += f"""
                <div class="mb-3">
                  <strong>{_esc(h_label)}</strong>
                  {ref_rows}
                </div>"""

            hyp_ref_html = f"""
            <h6>Hypothesis Refinements</h6>
            {hyp_ref_items}"""

        # Missing mechanisms table
        mech_html = ""
        if ref.missing_mechanisms:
            mech_rows = ""
            for mm in ref.missing_mechanisms:
                hyps = ", ".join(mm.relevant_hypotheses)
                mech_rows += f"""
                <tr>
                  <td class="small">{_esc(mm.description)}</td>
                  <td class="small"><em>{_esc(mm.source_text_support[:200])}</em></td>
                  <td class="small">{_esc(hyps)}</td>
                </tr>"""
            mech_html = f"""
            <h6>Missing Mechanisms</h6>
            <table class="table table-sm table-striped">
              <thead><tr>
                {_th("Description")}{_th("Source Text Support")}{_th("Relevant Hypotheses")}
              </tr></thead>
              <tbody>{mech_rows}</tbody>
            </table>"""

        # Analyst notes
        notes_html = ""
        if ref.analyst_notes:
            notes_html = f"""
            <h6>Analyst Notes</h6>
            <div class="narrative-body">{_render_narrative(ref.analyst_notes, ev_map)}</div>"""

        refinement_section = f"""
    <div class="card mb-4 shadow-sm">
      <div class="card-header d-flex justify-content-between align-items-center" style="background-color: #17a2b8; color: white;">
        <h4 class="mb-0" data-bs-toggle="tooltip" title="Second reading of the source text, informed by the full first-pass analysis. Surfaces missed evidence, reinterpretations, and hypothesis refinements.">Analytical Refinement (Second Reading)</h4>
        <button class="btn btn-sm btn-outline-light section-toggle" type="button" data-bs-toggle="collapse" data-bs-target="#refinementBody">Expand</button>
      </div>
      <div class="collapse" id="refinementBody">
      <div class="card-body">
        <p class="fw-bold">{_esc(stats_bar)}</p>
        {new_ev_html}
        {reint_html}
        {spur_html}
        {hyp_ref_html}
        {mech_html}
        {notes_html}
      </div>
      </div>
    </div>"""

    # ===== Section 9: Analytical Narrative =====
    narrative_html = _render_narrative(result.synthesis.analytical_narrative, ev_map)
    comparative_html = _render_narrative(result.synthesis.comparative_analysis, ev_map)

    narrative_section = f"""
    <div class="card mb-4 shadow-sm" id="narrative">
      <div class="card-header bg-dark text-white"><h4 class="mb-0">Analytical Narrative</h4></div>
      <div class="card-body narrative-body">
        {narrative_html}
        <hr>
        <h5>Comparative Analysis</h5>
        {comparative_html}
      </div>
    </div>"""
    if not comparative_support_available:
        narrative_section = f"""
    <div class="card mb-4 shadow-sm" id="narrative">
      <div class="card-header bg-dark text-white"><h4 class="mb-0">Exploratory Interpretation Boundary</h4></div>
      <div class="card-body">
        <p><strong>{_esc(readout.label)}.</strong> {_esc(readout.explanation)}</p>
        <p class="mb-0">{_esc(readout.next_step)}</p>
      </div>
    </div>"""
    elif policy_replay_changed:
        current_support = ", ".join(
            f"{hypothesis_id}: {_percent(posteriors[hypothesis_id].final_posterior)}"
            for hypothesis_id in result.bayesian.ranking
        )
        narrative_section = f"""
    <div class="card mb-4 shadow-sm" id="narrative">
      <div class="card-header bg-warning"><h4 class="mb-0">Policy-Aware Narrative Boundary</h4></div>
      <div class="card-body">
        <p><strong>The current deterministic ranking is {_esc(' → '.join(result.bayesian.ranking))}.</strong>
        Current comparative support is {_esc(current_support)}.</p>
        <p class="mb-0">The persisted synthesis and hypothesis-verdict prose were reviewed against
        a different likelihood policy and are therefore withheld from this regenerated presentation.
        The source-grounded evidence, reviewed mechanism, steelman material, and acquisition agenda
        remain available; revised verdict or strength language requires fresh synthesis and terminal review.</p>
      </div>
    </div>"""

    # ===== Section 10: Limitations & Further Research =====
    lim_items = "".join(
        f"<li>{_esc(limitation)}</li>"
        for limitation in result.synthesis.limitations
    )
    test_items = "".join(f"<li>{_esc(t)}</li>" for t in result.synthesis.suggested_further_tests)

    limitations_section = f"""
    <div class="card mb-4 shadow-sm" id="limitations">
      <div class="card-header"><h4 class="mb-0">Limitations &amp; Further Research</h4></div>
      <div class="card-body">
        <h5>Limitations</h5>
        <ul>{lim_items}</ul>
        <h5>Suggested Further Tests</h5>
        <ul>{test_items}</ul>
      </div>
    </div>"""

    # ===== Assemble =====
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link rel="icon" href="data:,">
  <title>Process Tracing Analysis Report</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f8f9fa; }}
    .card-header h4 {{ font-size: 1.1rem; }}
    .sortable th.sortable {{ cursor: pointer; user-select: none; white-space: nowrap; }}
    .sortable th.sortable:hover {{ background: rgba(0,0,0,0.05); }}
    .sortable th.sortable::after {{ content: ' ⇅'; opacity: 0.3; font-size: 0.8em; }}
    .sortable th.sortable.asc::after {{ content: ' ▲'; opacity: 0.7; }}
    .sortable th.sortable.desc::after {{ content: ' ▼'; opacity: 0.7; }}
    .narrative-body p {{ line-height: 1.7; margin-bottom: 1em; }}
    .narrative-body abbr {{ text-decoration: underline dotted; cursor: help; }}
    .badge {{ font-size: 0.8em; }}
    code {{ font-size: 0.85em; }}
    .accordion-button:not(.collapsed) {{ background-color: rgba(13,110,253,0.1); }}
    .table-wrap {{ overflow-x:auto; }}
    {MECHANISM_TRACE_CSS}
  </style>
</head>
<body>
<main class="container-fluid py-4" style="max-width:1400px">
  <div class="d-flex justify-content-between align-items-center mb-4">
    <div>
      <h1 class="mb-1">Process Tracing Analysis Report</h1>
      <a class="small" href="/">&larr; Return to workbench</a>
    </div>
    <button class="btn btn-sm btn-outline-secondary" id="expand-all-btn" title="Open or close every collapsible technical evidence section in this report.">Expand all technical sections</button>
  </div>
  <nav class="card card-body mb-4 py-3" aria-label="Report sections">
    <div class="d-flex flex-wrap gap-3 small">
      <a href="#summary">Summary</a>
      <a href="#causal-network">Reviewed mechanism</a>
      <a href="#terminal-review">Claim review</a>
      <a href="#mechanism-audit">Mechanism audit</a>
      {'<a href="#source-silence">Source silence</a>' if accepted_source_silence_count else ''}
      <a href="#narrative">Narrative</a>
      <a href="#limitations">Limitations</a>
    </div>
  </nav>
  {review_candidate_banner}
  {exec_summary}
  {central_claim_review_section}
  {network_section}
  {mechanism_section}
  {output_quality_audit}
  {academic_review}
  {temporal_timeline}
  {partition_section}
  {discriminator_audit_section}
  {methodology_integrity_section}
  {dependence_section}
  {comparison_table}
  {robustness_section}
  {policy_sensitivity_section}
  {test_matrix}
  {bayesian_section}
  {diagnostic_section}
  {critic_section}
  {evidence_section}
  {absence_section}
  {refinement_section}
  {narrative_section}
  {limitations_section}
</main>

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/vis-network@10.1.0/standalone/umd/vis-network.min.js"></script>
<script>
// === Tooltip initialization ===
var reportTooltipCopy = {{
  'toggle-event': 'Show or hide extracted dated events in Process and Full audit views.',
  'toggle-hypothesis': 'Show or hide the rival hypotheses used in the comparative update.',
  'toggle-evidence': 'Show or hide source-grounded evidence nodes. Hiding them changes only the view.',
  'toggle-actor': 'Show or hide people and institutions identified in the extracted process.',
  'toggle-mechanism': 'Show or hide extractor-proposed generative mechanisms; these are distinct from reviewed mechanism stages.',
  'toggle-top_driver_link': 'Show evidence-to-hypothesis links for the most influential accepted updates.',
  'toggle-background_driver_link': 'Show influential update links whose evidence predates the focal source-packet window.',
  'toggle-evidence_link': 'Show other active evidence-to-hypothesis update links beyond the selected driver layers.',
  'toggle-temporal_conflict': 'Show extracted relations excluded from the process DAG because their dates run backward or would create a cycle.',
  'toggle-isolated': 'Hide nodes with no currently visible edge. This is a readability filter and does not delete evidence.'
}};

function registerReportTooltips(root) {{
  root.querySelectorAll('.section-toggle').forEach(function(button) {{
    if (button.hasAttribute('title')) return;
    var heading = button.closest('.card-header')?.querySelector('h4')?.textContent.trim() || 'this section';
    button.setAttribute('title', 'Show or hide ' + heading + '.');
  }});
  Object.entries(reportTooltipCopy).forEach(function(entry) {{
    var element = document.getElementById(entry[0]);
    if (!element) return;
    element.setAttribute('title', entry[1]);
    element.setAttribute('aria-description', entry[1]);
  }});
  root.querySelectorAll('[title]').forEach(function(element) {{
    var copy = element.getAttribute('title');
    if (copy) element.setAttribute('aria-description', copy);
    if (!bootstrap.Tooltip.getInstance(element)) {{
      element.addEventListener('show.bs.tooltip', function() {{
        document.querySelectorAll('[data-ui-tooltip-ready="true"]').forEach(function(other) {{
          if (other === element) return;
          bootstrap.Tooltip.getInstance(other)?.hide();
        }});
      }});
      element.dataset.uiTooltipReady = 'true';
      new bootstrap.Tooltip(element, {{trigger: 'hover focus'}});
    }}
  }});
}}
registerReportTooltips(document);

// === Primary temporal mechanism DAG ===
(function initializeMechanismGraph() {{
  var container = document.getElementById('mechanism-network');
  var nodeData = document.getElementById('mechanism-nodes-data');
  var edgeData = document.getElementById('mechanism-edges-data');
  var inspector = document.getElementById('mechanism-graph-inspector');
  if (!container || !nodeData || !edgeData || !inspector) return;
  if (typeof vis === 'undefined') {{
    container.textContent = 'Temporal mechanism graph unavailable: vis-network did not load.';
    container.classList.add('alert', 'alert-danger');
    return;
  }}
  function escapeMechanismHtml(value) {{
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }}
  function ids(values) {{
    return (values || []).length ? values.map(escapeMechanismHtml).join(', ') : 'none';
  }}
  var nodes = new vis.DataSet(JSON.parse(nodeData.textContent));
  var edges = new vis.DataSet(JSON.parse(edgeData.textContent));
  var network = new vis.Network(container, {{nodes: nodes, edges: edges}}, {{
    nodes: {{
      shape: 'box',
      margin: 12,
      widthConstraint: {{minimum: 160, maximum: 205}},
      font: {{face: 'system-ui', size: 14, color: '#172126', bold: {{size: 14}}}},
      shadow: {{enabled: true, color: 'rgba(28,43,38,.12)', size: 5, x: 0, y: 2}}
    }},
    edges: {{
      arrows: {{to: {{enabled: true, scaleFactor: 0.8}}}},
      font: {{face: 'system-ui', size: 11, align: 'middle', background: '#f8faf9'}},
      selectionWidth: 2
    }},
    layout: {{improvedLayout: false, randomSeed: 42}},
    physics: {{enabled: false}},
    interaction: {{hover: true, tooltipDelay: 150, dragView: true, zoomView: true, keyboard: {{enabled: true, bindToWindow: false}}}}
  }});
  window.ptMechanismNetwork = network;
  window.ptMechanismNodes = nodes;
  window.ptMechanismEdges = edges;

  network.on('click', function(params) {{
    if (params.nodes.length) {{
      var node = nodes.get(params.nodes[0]);
      inspector.innerHTML = '<strong>Stage ' + escapeMechanismHtml(node.label) + '</strong>' +
        '<p><strong>Date:</strong> ' + escapeMechanismHtml(node.date) +
        ' &nbsp; <strong>Type:</strong> ' + escapeMechanismHtml(String(node.stage_type).replaceAll('_', ' ')) +
        ' &nbsp; <strong>Status:</strong> ' + escapeMechanismHtml(String(node.status).replaceAll('_', ' ')) + '</p>' +
        '<p>' + escapeMechanismHtml(node.description) + '</p>' +
        '<p><strong>Evidence:</strong> ' + ids(node.evidence_ids) +
        '<br><strong>Predictions:</strong> ' + ids(node.prediction_ids) +
        '<br><strong>Rivals:</strong> ' + ids(node.hypothesis_ids) + '</p>';
      return;
    }}
    if (params.edges.length) {{
      var edge = edges.get(params.edges[0]);
      inspector.innerHTML = '<strong>Transition ' + escapeMechanismHtml(edge.id) + ': ' +
        escapeMechanismHtml(edge.from) + ' &rarr; ' + escapeMechanismHtml(edge.to) + '</strong>' +
        '<p><strong>Status:</strong> ' + escapeMechanismHtml(String(edge.status).replaceAll('_', ' ')) +
        ' &nbsp; <strong>Relationship:</strong> ' + escapeMechanismHtml(edge.relationship) + '</p>' +
        '<p>' + escapeMechanismHtml(edge.reasoning) + '</p>' +
        '<p><strong>Evidence:</strong> ' + ids(edge.evidence_ids) +
        '<br><strong>Rivals:</strong> ' + ids(edge.hypothesis_ids) +
        (edge.missing_test ? '<br><strong>Missing test:</strong> ' + escapeMechanismHtml(edge.missing_test) : '') + '</p>';
      return;
    }}
    inspector.innerHTML = '<strong>Select a stage or transition.</strong><p>The graph shows the reviewed forward-only DAG. Selection reveals its exact evidence and causal assessment.</p>';
  }});
  document.getElementById('mechanism-zoom-in').addEventListener('click', function() {{
    network.moveTo({{scale: Math.min(network.getScale() * 1.3, 2.5), animation: true}});
  }});
  document.getElementById('mechanism-zoom-out').addEventListener('click', function() {{
    network.moveTo({{scale: Math.max(network.getScale() / 1.3, 0.08), animation: true}});
  }});
  document.getElementById('mechanism-fit').addEventListener('click', function() {{ network.fit({{animation: true}}); }});
  network.once('afterDrawing', function() {{ network.fit({{animation: false}}); }});
}})();

// === Section collapse toggle button text ===
document.querySelectorAll('.section-toggle').forEach(function(btn) {{
  var targetId = btn.getAttribute('data-bs-target');
  var target = document.querySelector(targetId);
  if (!target) return;
  target.addEventListener('shown.bs.collapse', function() {{ btn.textContent = 'Collapse'; }});
  target.addEventListener('hidden.bs.collapse', function() {{ btn.textContent = 'Expand'; }});
}});

// === Expand All / Collapse All ===
(function() {{
  var expandAllBtn = document.getElementById('expand-all-btn');
  var allExpanded = false;
  var sectionIds = ['#networkBody','#partitionBody','#provenanceBody','#dependenceBody','#comparisonBody','#robustnessBody','#testMatrixBody','#bayesianBody','#evidenceBody','#absenceBody','#refinementBody'];
  expandAllBtn.addEventListener('click', function() {{
    allExpanded = !allExpanded;
    sectionIds.forEach(function(id) {{
      var el = document.querySelector(id);
      if (!el) return;
      var inst = bootstrap.Collapse.getOrCreateInstance(el, {{toggle: false}});
      allExpanded ? inst.show() : inst.hide();
    }});
    expandAllBtn.textContent = allExpanded ? 'Collapse All Sections' : 'Expand All Sections';
  }});
}})();
// Re-init tooltips when accordions/collapses open (new content becomes visible)
document.addEventListener('shown.bs.collapse', function() {{
  registerReportTooltips(document);
}});

// === Sortable tables ===
document.querySelectorAll('.sortable-table').forEach(function(table) {{
  var headers = table.querySelectorAll('th.sortable');
  headers.forEach(function(th, colIdx) {{
    th.addEventListener('click', function() {{
      var tbody = table.querySelector('tbody');
      if (!tbody) return;
      var rows = Array.from(tbody.querySelectorAll('tr:not(.collapse)'));
      var isAsc = th.classList.contains('asc');
      // Clear all sort indicators in this table
      headers.forEach(function(h) {{ h.classList.remove('asc', 'desc'); }});
      th.classList.add(isAsc ? 'desc' : 'asc');
      var dir = isAsc ? -1 : 1;
      rows.sort(function(a, b) {{
        var aCell = a.cells[colIdx];
        var bCell = b.cells[colIdx];
        if (!aCell || !bCell) return 0;
        var aText = aCell.textContent.trim();
        var bText = bCell.textContent.trim();
        var aNum = parseFloat(aText);
        var bNum = parseFloat(bText);
        if (!isNaN(aNum) && !isNaN(bNum)) return (aNum - bNum) * dir;
        return aText.localeCompare(bText) * dir;
      }});
      rows.forEach(function(row) {{
        // Also move the detail row if it exists right after
        var next = row.nextElementSibling;
        tbody.appendChild(row);
        if (next && next.classList.contains('collapse')) tbody.appendChild(next);
      }});
    }});
  }});
}});

// === Network graph ===
document.addEventListener('DOMContentLoaded', function() {{
  var networkInitialized = false;
  function initializeNetworkGraph() {{
  if (networkInitialized) return;
  networkInitialized = true;
  var nodesData = {nodes_json};
  var edgesData = {edges_json};
  function escapeHtml(value) {{
    return String(value || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }}
  var nodes = new vis.DataSet(nodesData);
  var edges = new vis.DataSet(edgesData);
  var basePositions = {{}};
  nodesData.forEach(function(node) {{
    basePositions[node.id] = {{x: Number(node.x || 0), y: Number(node.y || 0)}};
  }});
  var container = document.getElementById('network');
  var network = new vis.Network(container, {{nodes: nodes, edges: edges}}, {{
    nodes: {{font: {{size: 13, strokeWidth: 3, strokeColor: '#ffffff'}}, borderWidth: 2}},
    edges: {{
      arrows: {{to: {{enabled: true, scaleFactor: 0.7}}}},
      font: {{size: 8, align: 'middle'}},
      width: 1.2,
      smooth: {{type: 'cubicBezier', forceDirection: 'horizontal', roundness: 0.35}}
    }},
    layout: {{
      improvedLayout: false,
      randomSeed: 42
    }},
    physics: {{
      enabled: false
    }},
    interaction: {{hover: true, tooltipDelay: 200, zoomView: true, dragView: true}}
  }});
  window.ptNetwork = network;
  window.ptNodes = nodes;
  window.ptEdges = edges;

  function restoreProcessPositions() {{
    var updates = [];
    nodes.forEach(function(node) {{
      var position = basePositions[node.id];
      if (position) updates.push({{id: node.id, x: position.x, y: position.y, fixed: {{x: true, y: true}}}});
    }});
    nodes.update(updates);
  }}

  function applyInferencePositions() {{
    var hypotheses = nodes.get().filter(function(node) {{
      return node.group === 'hypothesis';
    }}).sort(function(left, right) {{ return String(left.id).localeCompare(String(right.id)); }});
    var hypothesisY = {{}};
    var hypothesisGap = 230;
    var hypothesisStart = -((hypotheses.length - 1) * hypothesisGap) / 2;
    var updates = hypotheses.map(function(node, index) {{
      var y = hypothesisStart + index * hypothesisGap;
      hypothesisY[node.id] = y;
      return {{id: node.id, x: 380, y: y, fixed: {{x: true, y: true}}}};
    }});

    var targetsByEvidence = {{}};
    edges.forEach(function(edge) {{
      if (!['top_driver_link', 'background_driver_link', 'evidence_link'].includes(edge.group)) return;
      if (hypothesisY[edge.to] === undefined) return;
      if (!targetsByEvidence[edge.from]) targetsByEvidence[edge.from] = [];
      if (!targetsByEvidence[edge.from].includes(edge.to)) targetsByEvidence[edge.from].push(edge.to);
    }});
    var lanes = {{}};
    Object.keys(targetsByEvidence).forEach(function(evidenceId) {{
      var targets = targetsByEvidence[evidenceId].sort();
      var lane = targets.join('|');
      if (!lanes[lane]) lanes[lane] = [];
      lanes[lane].push(evidenceId);
    }});
    Object.keys(lanes).sort().forEach(function(lane) {{
      var targets = lane.split('|');
      var center = targets.reduce(function(total, targetId) {{
        return total + hypothesisY[targetId];
      }}, 0) / targets.length;
      var evidenceIds = lanes[lane].sort(function(leftId, rightId) {{
        var left = nodes.get(leftId);
        var right = nodes.get(rightId);
        return Number(left.level || 0) - Number(right.level || 0) || String(leftId).localeCompare(String(rightId));
      }});
      var evidenceGap = 92;
      var start = center - ((evidenceIds.length - 1) * evidenceGap) / 2;
      evidenceIds.forEach(function(evidenceId, index) {{
        updates.push({{id: evidenceId, x: -380, y: start + index * evidenceGap, fixed: {{x: true, y: true}}}});
      }});
    }});
    nodes.update(updates);
  }}

  network.on('click', function(params) {{
    var info = document.getElementById('network-info');
    if (params.nodes.length > 0) {{
      var node = nodes.get(params.nodes[0]);
      info.innerHTML = '<strong>' + escapeHtml(node.label) + '</strong><br>' + escapeHtml(node.title);
      info.className = 'alert alert-info mt-2 small';
    }} else if (params.edges.length > 0) {{
      var edge = edges.get(params.edges[0]);
      info.innerHTML = '<strong>Edge:</strong> ' + escapeHtml(edge.label || 'relationship') +
        (edge.title ? '<br>' + escapeHtml(edge.title) : '');
      info.className = 'alert alert-secondary mt-2 small';
    }}
  }});

  // Zoom controls
  document.getElementById('net-zoom-in').addEventListener('click', function() {{
    var scale = network.getScale();
    network.moveTo({{scale: scale * 1.3}});
  }});
  document.getElementById('net-zoom-out').addEventListener('click', function() {{
    var scale = network.getScale();
    network.moveTo({{scale: scale / 1.3}});
  }});
  var currentNetworkMode = 'process';
  function focusNetwork() {{
    if (currentNetworkMode === 'process' || currentNetworkMode === 'reviewed' || currentNetworkMode === 'audit') {{
      network.fit({{animation: false}});
      return;
    }}
    var visibleNodes = nodes.get().filter(function(n) {{ return n.hidden !== true; }});
    if (!visibleNodes.length) {{
      network.fit({{animation: false}});
      return;
    }}
    var topDriverNodeIds = new Set();
    edges.forEach(function(e) {{
      if (e.hidden !== true && e.group === 'top_driver_link') {{
        topDriverNodeIds.add(e.from);
        topDriverNodeIds.add(e.to);
      }}
    }});
    var maxLevel = Math.max.apply(null, visibleNodes.map(function(n) {{ return Number(n.level || 0); }}));
    var focusNodes = visibleNodes.filter(function(n) {{
      var level = Number(n.level || 0);
      return n.group === 'hypothesis' || topDriverNodeIds.has(n.id) || level >= maxLevel - 8;
    }});
    if (!focusNodes.length) focusNodes = visibleNodes;
    var focusIds = focusNodes.map(function(n) {{ return n.id; }});
    var positions = network.getPositions(focusIds);
    var xs = [];
    var ys = [];
    Object.keys(positions).forEach(function(id) {{
      xs.push(positions[id].x);
      ys.push(positions[id].y);
    }});
    if (!xs.length) {{
      network.fit({{animation: false}});
      return;
    }}
    var minX = Math.min.apply(null, xs);
    var maxX = Math.max.apply(null, xs);
    var minY = Math.min.apply(null, ys);
    var maxY = Math.max.apply(null, ys);
    var width = Math.max(1, maxX - minX);
    var height = Math.max(1, maxY - minY);
    var scaleX = container.clientWidth / (width + 460);
    var scaleY = container.clientHeight / (height + 260);
    var scale = Math.max(0.16, Math.min(0.9, Math.min(scaleX, scaleY)));
    network.moveTo({{
      position: {{x: (minX + maxX) / 2, y: (minY + maxY) / 2}},
      scale: scale,
      animation: false
    }});
  }}
  document.getElementById('net-focus').addEventListener('click', function() {{
    focusNetwork();
  }});
  document.getElementById('net-fit').addEventListener('click', function() {{
    network.fit();
  }});
  var networkBody = document.getElementById('networkBody');
  if (networkBody) {{
    networkBody.addEventListener('shown.bs.collapse', function() {{
      setTimeout(focusNetwork, 100);
    }});
  }}

  var topDriverCb = document.getElementById('toggle-top_driver_link');
  var backgroundDriverCb = document.getElementById('toggle-background_driver_link');
  var evLinkCb = document.getElementById('toggle-evidence_link');
  var temporalConflictCb = document.getElementById('toggle-temporal_conflict');
  var isolatedCb = document.getElementById('toggle-isolated');

  function edgeVisible(edge) {{
    if (edge.group === 'top_driver_link' && topDriverCb && !topDriverCb.checked) return false;
    if (edge.group === 'background_driver_link' && backgroundDriverCb && !backgroundDriverCb.checked) return false;
    if (edge.group === 'evidence_link' && evLinkCb && !evLinkCb.checked) return false;
    if (edge.group === 'temporal_conflict' && temporalConflictCb && !temporalConflictCb.checked) return false;
    return !edge.hidden;
  }}

  function syncOptionalEdgeGroup(group, cb) {{
    if (!cb) return;
    var show = cb.checked;
    var updates = [];
    edges.forEach(function(e) {{
      if (e.group === group) updates.push({{id: e.id, hidden: !show}});
    }});
    edges.update(updates);
  }}

  function syncOptionalEdges() {{
    syncOptionalEdgeGroup('top_driver_link', topDriverCb);
    syncOptionalEdgeGroup('background_driver_link', backgroundDriverCb);
    syncOptionalEdgeGroup('evidence_link', evLinkCb);
    syncOptionalEdgeGroup('temporal_conflict', temporalConflictCb);
  }}

  function syncModeEdges() {{
    var reviewedMode = currentNetworkMode === 'reviewed';
    var showCausal = currentNetworkMode === 'process' || currentNetworkMode === 'audit';
    var updates = [];
    edges.forEach(function(edge) {{
      if (edge.group === 'causal') updates.push({{id: edge.id, hidden: !showCausal}});
      if (edge.group === 'reviewed_transition') updates.push({{id: edge.id, hidden: !reviewedMode}});
    }});
    edges.update(updates);
  }}

  function updateNodeVisibility() {{
    function groupVisible(node) {{
      if (!node) return false;
      if (node.review_group === 'reviewed_stage') return currentNetworkMode === 'reviewed';
      var cb = document.getElementById('toggle-' + node.group);
      return !cb || cb.checked;
    }}
    var connected = new Set();
    edges.forEach(function(e) {{
      if (edgeVisible(e) && groupVisible(nodes.get(e.from)) && groupVisible(nodes.get(e.to))) {{
        connected.add(e.from);
        connected.add(e.to);
      }}
    }});
    var hideIsolated = isolatedCb && isolatedCb.checked;
    var updates = [];
    nodes.forEach(function(n) {{
      if (n.review_group === 'reviewed_stage') {{
        updates.push({{id: n.id, hidden: currentNetworkMode !== 'reviewed'}});
        return;
      }}
      var groupCb = document.getElementById('toggle-' + n.group);
      var groupVisible = !groupCb || groupCb.checked;
      var isIsolated = !connected.has(n.id);
      var preserveIsolated = n.group === 'hypothesis';
      updates.push({{id: n.id, hidden: !groupVisible || (hideIsolated && isIsolated && !preserveIsolated)}});
    }});
    nodes.update(updates);
  }}

  function setChecked(id, checked) {{
    var input = document.getElementById(id);
    if (input) input.checked = checked;
  }}

  function applyNetworkMode(mode) {{
    currentNetworkMode = mode;
    var processMode = mode === 'process';
    var inferenceMode = mode === 'inference';
    var reviewedMode = mode === 'reviewed';
    var auditMode = mode === 'audit';

    setChecked('toggle-event', processMode || auditMode);
    setChecked('toggle-actor', processMode || auditMode);
    setChecked('toggle-mechanism', processMode || auditMode);
    setChecked('toggle-evidence', inferenceMode || auditMode);
    setChecked('toggle-hypothesis', inferenceMode || auditMode);
    setChecked('toggle-top_driver_link', inferenceMode || auditMode);
    setChecked('toggle-background_driver_link', inferenceMode || auditMode);
    setChecked('toggle-evidence_link', auditMode);
    setChecked('toggle-temporal_conflict', auditMode);
    setChecked('toggle-isolated', !auditMode && !reviewedMode);

    document.querySelectorAll('.network-mode').forEach(function(button) {{
      var active = button.getAttribute('data-network-mode') === mode;
      button.classList.toggle('btn-primary', active);
      button.classList.toggle('btn-outline-primary', !active);
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    }});
    syncModeEdges();
    syncOptionalEdges();
    updateNodeVisibility();
    if (inferenceMode) applyInferencePositions();
    else restoreProcessPositions();
    var info = document.getElementById('network-info');
    if (info) {{
      info.textContent = processMode
        ? 'Process view: the full deterministic left-to-right temporal DAG. Relations that would reverse non-overlapping dates or create a cycle are excluded from this view and retained under Temporal/order conflicts.'
        : inferenceMode
        ? '{'Inference view: a readable evidence-to-hypothesis DAG. Green and red arrows are comparative update links, not claims that evidence caused a hypothesis.' if network_coverage['support_edges_expected'] else 'Inference view: no active support edges are eligible for this update, so only the rival hypotheses are shown. The retained evidence remains available in Full audit and the Evidence Inventory.'}'
        : reviewedMode
        ? 'Reviewed mechanism: the independently audited forward-only stage and transition DAG. Edge color and line style retain observed-sequence, supported, contested, and unresolved status.'
        : 'Full audit: every extraction and inference layer, including isolated evidence and temporal/order warnings. The independently audited mechanism remains in its dedicated Reviewed mechanism view.';
    }}
    setTimeout(focusNetwork, 50);
  }}

  // Toggle node groups
  ['event','hypothesis','evidence','actor','mechanism'].forEach(function(group) {{
    var cb = document.getElementById('toggle-' + group);
    if (!cb) return;
    cb.addEventListener('change', updateNodeVisibility);
  }});

  // Toggle evidence link edges
  if (topDriverCb) {{
    topDriverCb.addEventListener('change', function() {{
      syncOptionalEdges();
      updateNodeVisibility();
      focusNetwork();
    }});
  }}
  if (backgroundDriverCb) {{
    backgroundDriverCb.addEventListener('change', function() {{
      syncOptionalEdges();
      updateNodeVisibility();
      focusNetwork();
    }});
  }}
  if (evLinkCb) {{
    evLinkCb.addEventListener('change', function() {{
      syncOptionalEdges();
      updateNodeVisibility();
      focusNetwork();
    }});
  }}
  if (temporalConflictCb) {{
    temporalConflictCb.addEventListener('change', function() {{
      syncOptionalEdges();
      updateNodeVisibility();
      focusNetwork();
    }});
  }}

  // Toggle isolated nodes (nodes with no visible edges)
  if (isolatedCb) {{
    isolatedCb.addEventListener('change', updateNodeVisibility);
  }}

  document.querySelectorAll('.network-mode').forEach(function(button) {{
    button.addEventListener('click', function() {{
      applyNetworkMode(button.getAttribute('data-network-mode'));
    }});
  }});

  applyNetworkMode('reviewed');
  }}
  var networkPanel = document.getElementById('networkBody');
  if (networkPanel) {{
    if (networkPanel.classList.contains('show')) initializeNetworkGraph();
    networkPanel.addEventListener('shown.bs.collapse', initializeNetworkGraph);
  }}
}});
</script>
</body>
</html>"""
