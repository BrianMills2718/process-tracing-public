"""Shared HTML renderers for the typed causal trace and dependence hierarchy."""

from __future__ import annotations

import html
import json

from pt.bayesian import effective_cluster_count
from pt.schemas import (
    BayesianResult,
    MechanismAuditResolution,
    MechanismTraceResult,
    TestingResult,
)


MECHANISM_TRACE_CSS = """
.mechanism-summary{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0 0 16px}
.mechanism-summary>div{border-left:4px solid #4d6a61;padding:9px 12px;background:#f5f7f6}
.mechanism-summary .unresolved{border-color:#a56500;background:#fff7e3}
.mechanism-graph-shell{border:1px solid #bfc9c5;background:#f8faf9;margin:0 0 16px}
.mechanism-graph-toolbar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:10px 12px;border-bottom:1px solid #d7dfdc;background:#fff}
.mechanism-graph-toolbar .graph-help{margin-left:auto;color:#59666c;font-size:12px}
.mechanism-network{height:660px;min-height:660px;background:#f8faf9}
.mechanism-graph-legend{display:flex;gap:14px;flex-wrap:wrap;padding:9px 12px;border-top:1px solid #d7dfdc;background:#fff;font-size:12px}
.mechanism-graph-legend span{display:inline-flex;align-items:center;gap:6px}
.mechanism-legend-line{display:inline-block;width:28px;height:0;border-top:3px solid currentColor}
.mechanism-legend-line.sequence{color:#3e596b}.mechanism-legend-line.supported{color:#17663f}
.mechanism-legend-line.contested{color:#a23b34;border-top-style:double}.mechanism-legend-line.unresolved{color:#965f00;border-top-style:dashed}
.mechanism-graph-inspector{min-height:92px;padding:12px;border:1px solid #bfc9c5;background:#fff;margin:0 0 16px;font-size:13px}
.mechanism-graph-inspector p{margin:4px 0}
.mechanism-lane{display:flex;align-items:stretch;gap:0;overflow-x:auto;padding:4px 0 14px}
.mechanism-stage{flex:1 1 185px;min-width:170px;overflow-wrap:anywhere;border:1px solid #bfc9c5;border-top:4px solid #4d6a61;padding:11px;background:#fff}
.mechanism-stage code{overflow-wrap:anywhere;word-break:break-word}
.mechanism-stage.unresolved{border-top-color:#a56500}
.mechanism-stage h3,.mechanism-stage h4{font-size:14px;margin:0 0 7px}
.mechanism-stage p{font-size:13px;margin:5px 0}
.mechanism-connector{align-self:center;flex:0 0 38px;text-align:center;font-size:24px;color:#4d6a61}
.trace-status{display:inline-block;font-size:11px;font-weight:700;text-transform:uppercase;padding:2px 5px;border:1px solid currentColor}
.trace-status.supported_causal_link{color:#17663f}
.trace-status.contested_causal_link{color:#a23b34}
.trace-status.observed_sequence{color:#3e596b}
.trace-status.unresolved_link,.trace-status.unresolved{color:#965f00}
.mechanism-edge-table td{font-size:13px}
.mechanism-audit-meta{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:12px 0}
.mechanism-audit-meta>div{border:1px solid #bfc9c5;padding:9px;overflow-wrap:anywhere}
.mechanism-audit-meta code{white-space:normal;overflow-wrap:anywhere;word-break:break-all}
.mechanism-audit .table-wrap{margin:0 0 16px}
.mechanism-audit table{width:100%;min-width:720px;border-collapse:collapse}
.mechanism-audit th,.mechanism-audit td{padding:8px;border-bottom:1px solid #d7dfdc;text-align:left;vertical-align:top;font-size:13px}
.mechanism-audit th{background:#f5f7f6;font-weight:700}
.mechanism-audit-correction{border-left:4px solid #a56500;padding:8px 12px;margin:8px 0;background:#fff7e3}
.mechanism-audit-accepted{color:#17663f;font-weight:700}
.mechanism-audit-blocked{color:#a23b34;font-weight:700}
.dependence-funnel{display:grid;grid-template-columns:repeat(4,minmax(135px,1fr));gap:8px;margin:0 0 14px}
.dependence-level{border:1px solid #bfc9c5;padding:10px;background:#f5f7f6}
.dependence-level strong{display:block;text-transform:capitalize}
.dependence-level span{font-size:12px;color:#59666c}
@media(max-width:700px){.mechanism-summary,.mechanism-audit-meta{grid-template-columns:1fr}.mechanism-lane{display:block;overflow:visible}.mechanism-stage{width:100%}.mechanism-connector{display:block;transform:rotate(90deg);height:36px}.dependence-funnel{grid-template-columns:1fr 1fr}}
"""


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _ids(values: list[str]) -> str:
    return ", ".join(f"<code>{_esc(value)}</code>" for value in values) or "none"


def _json_for_script(value: object) -> str:
    """Serialize graph data without permitting a model string to close the script tag."""

    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def mechanism_graph_data(
    trace: MechanismTraceResult,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Map the typed temporal DAG to stable vis-network nodes and edges."""

    stage_colors = {
        "observed": {"background": "#edf7f2", "border": "#17663f"},
        "partially_observed": {"background": "#eef3f7", "border": "#3e596b"},
        "unresolved": {"background": "#fff7e3", "border": "#965f00"},
    }
    edge_styles: dict[str, dict[str, object]] = {
        "observed_sequence": {"color": "#3e596b", "dashes": False, "width": 2},
        "supported_causal_link": {"color": "#17663f", "dashes": False, "width": 4},
        "contested_causal_link": {"color": "#a23b34", "dashes": [10, 4], "width": 3},
        "unresolved_link": {"color": "#965f00", "dashes": [5, 5], "width": 3},
    }
    edge_labels = {
        "observed_sequence": "sequence",
        "supported_causal_link": "causal",
        "contested_causal_link": "contested",
        "unresolved_link": "unresolved",
    }
    nodes = []
    ordered_stages = sorted(trace.stages, key=lambda item: item.sequence_index)
    columns = min(6, len(ordered_stages))
    for position, stage in enumerate(ordered_stages):
        row = position // columns
        offset = position % columns
        column = offset if row % 2 == 0 else columns - 1 - offset
        nodes.append(
            {
                "id": stage.stage_id,
                "label": f"{stage.sequence_index}. {stage.label}",
                "level": stage.sequence_index,
                "x": column * 240,
                "y": row * 210,
                "fixed": {"x": True, "y": True},
                "shape": "box",
                "color": stage_colors[stage.status],
                "borderWidth": 2,
                "stage_type": stage.stage_type,
                "status": stage.status,
                "date": stage.approximate_date or "not established",
                "description": stage.description,
                "evidence_ids": stage.evidence_ids,
                "prediction_ids": stage.prediction_ids,
                "hypothesis_ids": stage.hypothesis_ids,
            }
        )
    sequence_by_id = {stage.stage_id: stage.sequence_index for stage in trace.stages}
    edges = [
        {
            "id": edge.edge_id,
            "from": edge.source_stage_id,
            "to": edge.target_stage_id,
            "label": edge_labels[edge.status],
            "arrows": "to",
            "color": {"color": edge_styles[edge.status]["color"]},
            "dashes": edge_styles[edge.status]["dashes"],
            "width": edge_styles[edge.status]["width"],
            "smooth": (
                {"enabled": True, "type": "curvedCW", "roundness": 0.28}
                if sequence_by_id[edge.target_stage_id]
                - sequence_by_id[edge.source_stage_id]
                > 1
                else {"enabled": True, "type": "continuous", "roundness": 0.12}
            ),
            "status": edge.status,
            "relationship": edge.relationship,
            "reasoning": edge.reasoning,
            "missing_test": edge.missing_test,
            "evidence_ids": edge.evidence_ids,
            "hypothesis_ids": edge.hypothesis_ids,
        }
        for edge in trace.edges
    ]
    return nodes, edges


def render_mechanism_trace(trace: MechanismTraceResult | None) -> str:
    """Render the primary temporal causal view plus its canonical text equivalent."""

    if trace is None:
        return (
            "<p>This legacy result predates the typed temporal mechanism trace. "
            "Rerun the analysis before making an edge-level causal claim.</p>"
        )

    stages = sorted(trace.stages, key=lambda item: item.sequence_index)
    graph_nodes, graph_edges = mechanism_graph_data(trace)
    lane: list[str] = []
    for index, stage in enumerate(stages):
        if index:
            lane.append('<div class="mechanism-connector" aria-hidden="true">&#8594;</div>')
        lane.append(
            f'<article class="mechanism-stage {_esc(stage.status)}">'
            f"<h3>{stage.sequence_index}. {_esc(stage.label)}</h3>"
            f'<span class="trace-status {_esc(stage.status)}">{_esc(stage.status.replace("_", " "))}</span>'
            f"<p>{_esc(stage.description)}</p>"
            f"<p><strong>Date:</strong> {_esc(stage.approximate_date or 'not established')}</p>"
            f"<p><strong>Evidence:</strong> {_ids(stage.evidence_ids)}</p>"
            f"<p><strong>Predictions:</strong> {_ids(stage.prediction_ids)}</p>"
            f"<p><strong>Rivals:</strong> {_ids(stage.hypothesis_ids)}</p>"
            "</article>"
        )

    rows = []
    for edge in sorted(
        trace.edges,
        key=lambda item: (
            next(stage.sequence_index for stage in stages if stage.stage_id == item.source_stage_id),
            next(stage.sequence_index for stage in stages if stage.stage_id == item.target_stage_id),
            item.edge_id,
        ),
    ):
        missing = _esc(edge.missing_test) if edge.missing_test else "not applicable"
        rows.append(
            "<tr>"
            f"<td><code>{_esc(edge.source_stage_id)}</code> &#8594; <code>{_esc(edge.target_stage_id)}</code><br>{_esc(edge.relationship)}</td>"
            f'<td><span class="trace-status {_esc(edge.status)}">{_esc(edge.status.replace("_", " "))}</span></td>'
            f"<td>{_ids(edge.evidence_ids)}</td>"
            f"<td>{_ids(edge.hypothesis_ids)}</td>"
            f"<td>{_esc(edge.reasoning)}</td>"
            f"<td>{missing}</td>"
            "</tr>"
        )

    return (
        '<div class="mechanism-summary">'
        f"<div><strong>Established within this corpus</strong><br>{_esc(trace.established_summary)}</div>"
        f'<div class="unresolved"><strong>Still unresolved</strong><br>{_esc(trace.unresolved_summary)}</div>'
        "</div>"
        '<div class="mechanism-graph-shell">'
        '<div class="mechanism-graph-toolbar" role="toolbar" aria-label="Temporal mechanism graph controls">'
        '<button type="button" class="btn btn-sm btn-outline-secondary" id="mechanism-zoom-out" aria-label="Zoom out of temporal mechanism graph" title="Zoom out while preserving the current graph center.">&minus;</button>'
        '<button type="button" class="btn btn-sm btn-outline-secondary" id="mechanism-zoom-in" aria-label="Zoom in to temporal mechanism graph" title="Zoom in on the current graph center.">+</button>'
        '<button type="button" class="btn btn-sm btn-outline-primary" id="mechanism-fit" title="Fit every reviewed mechanism stage and transition inside the canvas.">Fit entire DAG</button>'
        '<span class="graph-help">Follow the numbered rows in a snake; drag to pan, scroll to zoom, and select any stage or transition.</span>'
        '</div>'
        '<div id="mechanism-network" class="mechanism-network" role="img" aria-label="Directed temporal mechanism graph"></div>'
        '<div class="mechanism-graph-legend" aria-label="Transition status legend">'
        '<span><i class="mechanism-legend-line sequence"></i>Observed sequence</span>'
        '<span><i class="mechanism-legend-line supported"></i>Supported causal link</span>'
        '<span><i class="mechanism-legend-line contested"></i>Contested causal link</span>'
        '<span><i class="mechanism-legend-line unresolved"></i>Unresolved link</span>'
        '</div></div>'
        '<div id="mechanism-graph-inspector" class="mechanism-graph-inspector" role="status">'
        '<strong>Select a stage or transition.</strong>'
        '<p>The graph shows the reviewed forward-only DAG. Selection reveals its exact evidence and causal assessment.</p>'
        '</div>'
        '<script type="application/json" id="mechanism-nodes-data">'
        f'{_json_for_script(graph_nodes)}</script>'
        '<script type="application/json" id="mechanism-edges-data">'
        f'{_json_for_script(graph_edges)}</script>'
        '<details class="mb-3"><summary title="Show or hide the text alternative with stage evidence, predictions, and statuses."><strong>Text timeline and stage evidence</strong></summary>'
        '<div class="mechanism-lane" aria-label="Temporally ordered mechanism stages">'
        f"{''.join(lane)}</div></details>"
        "<p><strong>Reading rule.</strong> Left-to-right order is necessary but not sufficient for causation. "
        "Only green supported links assert corpus-grounded causal leverage; sequence, contested, and unresolved links retain their weaker status.</p>"
        '<div class="table-wrap"><table class="mechanism-edge-table"><thead><tr>'
        "<th>Transition</th><th>Status</th><th>Evidence</th><th>Rivals</th>"
        f"<th>Assessment</th><th>Missing test</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def render_mechanism_audit(
    resolution: MechanismAuditResolution | None,
) -> str:
    """Render independent semantic judgments and correction lineage."""

    if resolution is None:
        return (
            "<p><strong>Independent mechanism audit unavailable.</strong> This "
            "artifact predates the stage/edge semantic gate.</p>"
        )
    status_class = (
        "mechanism-audit-accepted"
        if resolution.status == "accepted"
        else "mechanism-audit-blocked"
    )
    critique = resolution.final_critique
    candidate_stages = {
        stage.stage_id: stage
        for stage in resolution.attempts[-1].candidate_mechanism_trace.stages
    }
    attempt_rows = "".join(
        "<tr>"
        f"<td>{item.attempt}</td><td>{_esc(item.action)}</td>"
        f"<td>{_esc(item.reviewer_model)}</td>"
        f"<td><code>{_esc(item.candidate_mechanism_trace_sha256)}</code></td>"
        f"<td>{len(item.critique.omission_findings)}</td>"
        "</tr>"
        for item in resolution.attempts
    )
    stage_rows = "".join(
        "<tr>"
        f"<td><code>{_esc(item.stage_id)}</code></td>"
        f"<td>{_esc(item.disposition.replace('_', ' '))}</td>"
        f"<td>{_ids(item.evidence_ids or candidate_stages[item.stage_id].evidence_ids)}</td>"
        f"<td>{_ids(item.prediction_ids or candidate_stages[item.stage_id].prediction_ids)}</td>"
        f"<td>{_esc(item.reasoning)}</td>"
        f"<td>{_esc(item.recommendation)}</td>"
        f"<td>{_esc(item.missing_test or 'not applicable')}</td>"
        "</tr>"
        for item in critique.stage_judgments
    )
    edge_rows = "".join(
        "<tr>"
        f"<td><code>{_esc(item.edge_id)}</code></td>"
        f"<td>{_esc(item.disposition)}</td>"
        f"<td>{_esc(item.recommended_status.replace('_', ' '))}</td>"
        f"<td>{_esc(item.evidence_assessment.replace('_', ' '))}</td>"
        f"<td>{_esc(item.reasoning)}</td>"
        f"<td>{_esc(item.missing_test or 'not applicable')}</td>"
        "</tr>"
        for item in critique.edge_judgments
    )
    corrections = "".join(
        '<div class="mechanism-audit-correction">'
        f"<strong><code>{_esc(item.edge_id)}</code>: "
        f"{_esc(item.from_status.replace('_', ' '))} &rarr; "
        f"{_esc(item.to_status.replace('_', ' '))}</strong><br>"
        f"{_esc(item.reasoning)}</div>"
        for item in resolution.corrections
    ) or "<p>No edge statuses required correction.</p>"
    repair_constraints = "".join(
        "<tr>"
        f"<td>{item.originating_attempt}</td>"
        f"<td>{_esc(item.constraint_type.replace('_', ' '))}</td>"
        f"<td><code>{_esc(item.target_kind)}:{_esc(item.target_id)}</code></td>"
        f"<td>{_ids(item.evidence_ids)}</td>"
        f"<td>{_ids(item.prediction_ids)}</td>"
        f"<td>{_esc(item.finding_basis)}</td>"
        f"<td>{_esc(item.required_action)}</td>"
        f"<td>{_esc(item.missing_test or 'not applicable')}</td>"
        "</tr>"
        for item in resolution.repair_constraints
    ) or '<tr><td colspan="8">No repair constraints.</td></tr>'
    constraint_judgments = "".join(
        "<tr>"
        f"<td><code>{_esc(item.constraint_id)}</code></td>"
        f"<td>{_esc(item.disposition)}</td>"
        f"<td>{_ids(item.satisfied_by_stage_ids)}</td>"
        f"<td>{_ids(item.satisfied_by_edge_ids)}</td>"
        f"<td>{_esc(item.reasoning)}</td>"
        "</tr>"
        for item in critique.repair_constraint_judgments
    ) or '<tr><td colspan="5">No prior repair constraints required review.</td></tr>'
    omissions = "".join(
        "<tr>"
        f"<td>{_esc(item.severity)}</td><td>{_esc(item.target_type)}</td>"
        f"<td>{_esc(item.grounding.replace('_', ' '))}</td>"
        f"<td>{_esc(item.description)}</td><td>{_ids(item.evidence_ids)}</td>"
        f"<td>{_ids(item.prediction_ids)}</td>"
        f"<td>{_esc(item.recommendation)}</td>"
        f"<td>{_esc(item.missing_test or 'not applicable')}</td></tr>"
        for item in critique.omission_findings
    ) or '<tr><td colspan="8">No omitted stage or transition findings.</td></tr>'
    return (
        '<div class="mechanism-audit">'
        f'<p class="{status_class}">Independent mechanism audit: '
        f"{_esc(resolution.status)}</p>"
        '<div class="mechanism-audit-meta">'
        f"<div><strong>Attempts</strong><br>{len(resolution.attempts)}</div>"
        f"<div><strong>Candidate hash</strong><br><code>{_esc(critique.mechanism_trace_sha256)}</code></div>"
        f"<div><strong>Final hash</strong><br><code>{_esc(resolution.final_mechanism_trace_sha256)}</code></div>"
        "</div>"
        f"<p>{_esc(critique.overall_assessment)}</p>"
        "<h5>Audit lineage</h5>"
        '<div class="table-wrap"><table><thead><tr><th>Attempt</th><th>Action</th>'
        "<th>Reviewer model</th><th>Candidate hash</th><th>Omissions</th>"
        f"</tr></thead><tbody>{attempt_rows}</tbody></table></div>"
        "<h5>Cumulative repair constraints</h5>"
        '<div class="table-wrap"><table><thead><tr><th>Origin attempt</th>'
        "<th>Type</th><th>Target</th><th>Evidence</th><th>Predictions</th><th>Finding</th>"
        f"<th>Required action</th><th>Missing test</th></tr></thead><tbody>{repair_constraints}</tbody></table></div>"
        "<h5>Terminal constraint-satisfaction judgments</h5>"
        '<div class="table-wrap"><table><thead><tr><th>Constraint</th>'
        "<th>Disposition</th><th>Candidate stages</th><th>Candidate edges</th>"
        f"<th>Reasoning</th></tr></thead><tbody>{constraint_judgments}</tbody></table></div>"
        "<h5>Stage judgments and recommendations</h5>"
        '<div class="table-wrap"><table><thead><tr><th>Stage</th><th>Disposition</th>'
        "<th>Candidate / critic evidence</th><th>Candidate / critic predictions</th><th>Reasoning</th>"
        "<th>Recommendation</th><th>Missing test</th>"
        f"</tr></thead><tbody>{stage_rows}</tbody></table></div>"
        "<h5>Conservative corrections</h5>"
        f"{corrections}"
        "<h5>Edge judgments</h5>"
        '<div class="table-wrap"><table><thead><tr><th>Edge</th><th>Disposition</th>'
        "<th>Final status</th><th>Evidence assessment</th><th>Reasoning</th>"
        f"<th>Missing test</th></tr></thead><tbody>{edge_rows}</tbody></table></div>"
        "<h5>Omission review and recommendations</h5>"
        '<div class="table-wrap"><table><thead><tr><th>Severity</th><th>Target</th>'
        "<th>Grounding</th><th>Finding</th><th>Evidence</th><th>Predictions</th><th>Recommendation</th>"
        f"<th>Missing test</th></tr></thead><tbody>{omissions}</tbody></table></div>"
        "</div>"
    )


def render_dependence_hierarchy(testing: TestingResult, bayesian: BayesianResult) -> str:
    """Render ordered effective-count reductions with a legacy fallback."""

    if testing.dependence_model is not None:
        summaries = {item.level: item for item in bayesian.dependence_summary}
        levels = []
        for level in testing.dependence_model.level_order:
            summary = summaries.get(level)
            if summary is None:
                levels.append(
                    f'<div class="dependence-level"><strong>{_esc(level)}</strong><span>not summarized</span></div>'
                )
            else:
                levels.append(
                    '<div class="dependence-level">'
                    f"<strong>{_esc(level)}</strong>"
                    f"{summary.input_effective_count:.2f} &#8594; {summary.output_effective_count:.2f}<br>"
                    f"<span>{summary.group_count} pooled group(s)</span></div>"
                )
        rows = "".join(
            "<tr>"
            f"<td>{_esc(group.level)}</td><td><code>{_esc(group.group_id)}</code></td>"
            f"<td>{group.dependence_strength:.2f}</td><td>{_ids(group.evidence_ids)}</td>"
            f"<td>{_esc(group.reason)}</td></tr>"
            for group in testing.dependence_model.groups
        )
        group_table = (
            '<div class="table-wrap"><table><thead><tr><th>Level</th><th>Group</th>'
            "<th>Dependence</th><th>Evidence IDs</th><th>Lineage rationale</th>"
            f"</tr></thead><tbody>{rows}</tbody></table></div>"
            if rows
            else "<p>No multi-item dependence groups were required.</p>"
        )
        return (
            '<div class="dependence-funnel">'
            f"{''.join(levels)}</div>"
            "<p>Counts are pooled in order: repeated claims within events, events within sources, "
            "sources within authors. A later level cannot restore independence removed earlier.</p>"
            f"{group_table}"
        )

    if not testing.dependence_clusters:
        return "<p>No dependence clusters were declared in this legacy result.</p>"
    rows = "".join(
        "<tr>"
        f"<td>{_esc(item.lineage_type or 'unclassified')}</td>"
        f"<td>{item.dependence_strength:.2f}</td>"
        f"<td>{len(item.evidence_ids)}</td>"
        f"<td>{effective_cluster_count(len(item.evidence_ids), item.dependence_strength):.2f}</td>"
        f"<td>{_ids(item.evidence_ids)}</td><td>{_esc(item.reason)}</td></tr>"
        for item in testing.dependence_clusters
    )
    return (
        "<p><strong>Legacy flat-cluster model.</strong> Rerun to obtain ordered claim/event/source/author lineage.</p>"
        '<div class="table-wrap"><table><thead><tr><th>Lineage</th><th>Strength</th>'
        "<th>Raw items</th><th>Effective observations</th><th>Evidence IDs</th><th>Reason</th>"
        f"</tr></thead><tbody>{rows}</tbody></table></div>"
    )
