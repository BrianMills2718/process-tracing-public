"""Self-contained report for targeted, selection-reviewed evaluations."""

from __future__ import annotations

import html
from typing import TYPE_CHECKING
from urllib.parse import urlparse

from pt.comparative_conclusion import comparative_conclusion
from pt.causal_report import (
    MECHANISM_TRACE_CSS,
    render_dependence_hierarchy,
    render_mechanism_audit,
    render_mechanism_trace,
)

if TYPE_CHECKING:
    from pt.acquisition_session import (
        AcquisitionSession,
        AdmittedSource,
        HeldOutEvaluationResult,
    )


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _paragraphs(value: str) -> str:
    return "".join(f"<p>{_esc(part)}</p>" for part in value.split("\n\n") if part)


def _source_link(url: str) -> str:
    parsed = urlparse(url)
    label = _esc(url)
    if parsed.scheme not in {"http", "https"}:
        return label
    return f'<a href="{label}" target="_blank" rel="noopener">{label}</a>'


def _render_support(result: HeldOutEvaluationResult) -> str:
    posterior_by_id = {item.hypothesis_id: item for item in result.bayesian.posteriors}
    sensitivity_by_id = {
        item.hypothesis_id: item for item in result.bayesian.sensitivity
    }
    verdict_by_id = {item.hypothesis_id: item for item in result.synthesis.verdicts}
    rows = []
    for comparison in result.support_comparison:
        posterior = posterior_by_id[comparison.hypothesis_id]
        sensitivity = sensitivity_by_id.get(comparison.hypothesis_id)
        verdict = verdict_by_id.get(comparison.hypothesis_id)
        interval = (
            f"{sensitivity.posterior_low:.3f}-{sensitivity.posterior_high:.3f}"
            if sensitivity is not None
            else "not assessed"
        )
        delta = (
            f"{comparison.delta:+.3f}"
            if comparison.delta is not None
            else "not available"
        )
        baseline = (
            f"{comparison.baseline_support:.3f}"
            if comparison.baseline_support is not None
            else "not available"
        )
        rows.append(
            "<tr>"
            f"<td><code>{_esc(comparison.hypothesis_id)}</code></td>"
            f"<td>{baseline}</td>"
            f"<td><strong>{comparison.new_evidence_support:.3f}</strong></td>"
            f"<td>{delta}</td>"
            f"<td>{_esc(interval)}</td>"
            f"<td>{_esc(posterior.robustness)}</td>"
            f"<td>{_esc(verdict.status if verdict else 'not synthesized')}</td>"
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table><thead><tr>'
        "<th>Frozen hypothesis</th><th>Baseline comparative support</th>"
        "<th>New-corpus comparative support</th><th>Descriptive difference</th>"
        "<th>Sensitivity range</th><th>Robustness</th><th>Verdict</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def _render_sources(
    session: AcquisitionSession,
    sources: list[AdmittedSource],
) -> str:
    candidate_by_id = {item.candidate_id: item for item in session.candidates}
    review_by_admission = {
        item.admitted_source_id: item
        for item in session.reviews
        if item.admitted_source_id is not None
    }
    rows = []
    for source in sources:
        candidate = candidate_by_id[source.candidate_id]
        review = review_by_admission[source.admitted_source_id]
        boundary = "complete extracted text"
        if source.text_selection is not None:
            boundary = (
                f"bounded extraction: {source.text_selection.rationale}; "
                f"start '{source.text_selection.start_quote}'; "
                f"end '{source.text_selection.end_quote}'"
            )
        rows.append(
            "<tr>"
            f'<td data-label="Admitted source"><div><code>{_esc(source.admitted_source_id)}</code><br>'
            f"{_esc(source.title)}</div></td>"
            f'<td data-label="Class and fit"><div>{_esc(source.source_class)}<br>'
            f"author/originator: {_esc(source.author_or_originator or 'not recorded')}<br>"
            f"work: {_esc(source.work_id or 'not recorded')}<br>"
            f"fit: {_esc(review.criteria.provenance_fit)}</div></td>"
            f'<td data-label="Retrieval"><div>{_esc(candidate.provider)} rank {candidate.provider_rank}<br>'
            f"HTTP {_esc(candidate.fetch_status)}; "
            f"{_esc(candidate.extraction_method)}</div></td>"
            f'<td data-label="Final URL"><div>{_source_link(source.final_url)}</div></td>'
            f'<td data-label="Review judgment"><div>{_esc(review.criteria.authenticity_notes)}<br>'
            f"Duplication: {_esc(review.criteria.duplication_assessment)}<br>"
            f"{_esc(review.rationale)}</div></td>"
            f'<td data-label="Evidence boundary and hash"><div>{_esc(boundary)}<br>'
            f"<code>{_esc(source.text_sha256)}</code></div></td>"
            "</tr>"
        )
    return (
        '<div class="table-wrap source-wrap"><table class="source-table"><thead><tr><th>Admitted source</th>'
        "<th>Class and fit</th><th>Retrieval</th><th>Final URL</th>"
        "<th>Review judgment</th><th>Evidence text boundary and hash</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def _render_hypotheses(result: HeldOutEvaluationResult) -> str:
    blocks = []
    for hypothesis in result.hypothesis_space.hypotheses:
        predictions = "".join(
            f"<li><code>{_esc(item.id)}</code> {_esc(item.description)}</li>"
            for item in hypothesis.observable_predictions
        )
        blocks.append(
            '<article class="hypothesis">'
            f"<h3><code>{_esc(hypothesis.id)}</code> {_esc(hypothesis.description)}</h3>"
            f"<p><strong>Mechanism.</strong> {_esc(hypothesis.causal_mechanism)}</p>"
            f"<p><strong>Theoretical basis.</strong> {_esc(hypothesis.theoretical_basis)}</p>"
            f"<h4>Observable predictions</h4><ol>{predictions}</ol>"
            "</article>"
        )
    return "".join(blocks)


def _render_evidence_matrix(result: HeldOutEvaluationResult) -> str:
    evidence_by_id = {item.id: item for item in result.extraction.evidence}
    rows = []
    for likelihood in result.testing.evidence_likelihoods:
        evidence = evidence_by_id[likelihood.evidence_id]
        vector = ", ".join(
            f"{item.hypothesis_id}={item.relative_likelihood:.3g} "
            f"({item.diagnostic_type.replace('_', ' ')})"
            for item in likelihood.hypothesis_likelihoods
        )
        links = (
            ", ".join(
                f"{item.hypothesis_id}/{item.prediction_id}: "
                f"{item.assessment}, {item.directness}"
                for item in likelihood.prediction_links
            )
            or "none"
        )
        rows.append(
            "<tr>"
            f"<td><code>{_esc(evidence.id)}</code><br>{_esc(evidence.description)}"
            f"<details><summary>Source text</summary>"
            f"<blockquote>{_esc(evidence.source_text)}</blockquote></details></td>"
            f"<td>{_esc(evidence.approximate_date or 'undated')}<br>"
            f"{_esc(evidence.source_genre or 'unclassified')}</td>"
            f"<td>{likelihood.relevance:.2f}</td>"
            f"<td>{_esc(vector)}</td>"
            f"<td>{_esc(links)}</td>"
            f"<td>{_esc(likelihood.justification)}</td>"
            "</tr>"
        )
    return (
        '<div class="table-wrap dense"><table><thead><tr><th>Evidence</th>'
        "<th>Date and genre</th><th>Relevance</th><th>Relative-likelihood vector</th>"
        "<th>Direct prediction links</th><th>Justification</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def _render_dependence(result: HeldOutEvaluationResult) -> str:
    return render_dependence_hierarchy(result.testing, result.bayesian)


def _render_discriminator_audit(result: HeldOutEvaluationResult) -> str:
    attempts = []
    for attempt in result.discriminator_audit_resolution.attempts:
        judgments = ""
        for judgment in attempt.audit.judgments:
            repair = getattr(judgment, "repair_instruction", None)
            judgments += (
                "<li>"
                f"<strong>{_esc(judgment.disposition)}</strong> "
                f"<code>{_esc(judgment.evidence_id)}</code>: "
                f"{_esc(judgment.reasoning)}"
                + (f" Repair: {_esc(repair)}" if repair else "")
                + "</li>"
            )
        attempts.append(
            '<article class="audit-attempt">'
            f"<h3>Attempt {attempt.attempt}: {_esc(attempt.action)}</h3>"
            f"<p>Testing SHA-256: <code>{_esc(attempt.testing_sha256)}</code></p>"
            f"<p>{_esc(attempt.audit.summary)}</p>"
            f"<ul>{judgments or '<li>No moderate or decisive candidates.</li>'}</ul>"
            "</article>"
        )
    return "".join(attempts)


def _render_absence(result: HeldOutEvaluationResult) -> str:
    rows = "".join(
        "<tr>"
        f"<td><code>{_esc(item.hypothesis_id)}</code> / "
        f"<code>{_esc(item.prediction_id)}</code></td>"
        f"<td>{_esc(item.missing_evidence)}</td>"
        f"<td>{_esc(item.reasoning)}</td>"
        f"<td>{_esc(item.severity)}; extractable: "
        f"{_esc(item.would_be_extractable)}</td>"
        f"<td>{_esc(item.expected_source_genre or 'unspecified')}<br>"
        f"{_esc(item.expected_source_location or 'unspecified')}</td>"
        "</tr>"
        for item in result.absence.evaluations
    )
    return (
        '<div class="table-wrap"><table><thead><tr><th>Prediction</th>'
        "<th>Missing trace</th><th>Scope reasoning</th><th>Severity</th>"
        f"<th>Best next source</th></tr></thead><tbody>{rows}</tbody></table></div>"
    )


def _render_synthesis(result: HeldOutEvaluationResult) -> str:
    verdicts = "".join(
        '<article class="verdict">'
        f"<h3><code>{_esc(item.hypothesis_id)}</code> {_esc(item.status)}</h3>"
        f"<p>{_esc(item.reasoning)}</p>"
        f"<p><strong>Steelman.</strong> {_esc(item.steelman)}</p>"
        "</article>"
        for item in result.synthesis.verdicts
    )
    tests = "".join(
        f"<li>{_esc(item)}</li>" for item in result.synthesis.suggested_further_tests
    )
    limitations = "".join(
        f"<li>{_esc(item)}</li>" for item in result.synthesis.limitations
    )
    return (
        f"{verdicts}<h3>Comparative analysis</h3>"
        f"{_paragraphs(result.synthesis.comparative_analysis)}"
        f"<h3>Analytical narrative</h3>"
        f"{_paragraphs(result.synthesis.analytical_narrative)}"
        f"<h3>Synthesis limitations</h3><ul>{limitations}</ul>"
        f"<h3>Recommended evidence development</h3><ol>{tests}</ol>"
    )


def generate_acquisition_evaluation_report(
    result: HeldOutEvaluationResult,
    session: AcquisitionSession,
    sources: list[AdmittedSource],
) -> str:
    """Render a transparent corpus-conditional held-out evaluation report."""

    conclusion = comparative_conclusion(result.bayesian)
    top_id = (
        conclusion.leading_hypothesis_ids[0]
        if conclusion.status == "unique_leader"
        else "none"
    )
    top = next(
        (item for item in result.bayesian.posteriors if item.hypothesis_id == top_id),
        None,
    )
    support_note = (
        f"{top_id} leads at {top.final_posterior:.3f} comparative support"
        if top is not None
        else (
            "Indeterminate: "
            f"{', '.join(conclusion.leading_hypothesis_ids)} are tied at "
            f"{conclusion.maximum_comparative_support:.3f} comparative support"
            if conclusion.status == "indeterminate_tie"
            else "No ranked hypothesis"
        )
    )
    boundary_headline = (
        result.mechanism_trace.established_summary
        if result.mechanism_trace is not None
        else "This legacy result has no typed temporal mechanism trace"
    )
    limitations = "".join(f"<li>{_esc(item)}</li>" for item in result.limitations)
    pairs = result.diagnostic_matrix.pairs_without_discriminators
    discriminator_note = (
        f"{len(pairs)} rival pair(s) lack a source-grounded comparison accepted by semantic audit."
        if pairs
        else "Every rival pair has a source-grounded comparison accepted by semantic audit."
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>{_esc(session.case_name)} - targeted source evaluation</title>
<style>
:root{{--ink:#182126;--muted:#59666c;--line:#ccd4d7;--paper:#fff;--band:#f2f5f4;
--accent:#12635b;--warn:#fff4d4;--warn-line:#bb7b00}}
*{{box-sizing:border-box}} body{{margin:0;color:var(--ink);background:var(--band);
font:15px/1.55 Inter,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
header,main{{max-width:1380px;margin:auto}} header{{padding:34px 24px 22px}}
main{{background:var(--paper);padding:0 24px 48px}} h1{{font-size:30px;margin:0 0 8px}}
h2{{font-size:21px;margin:0 0 14px}} h3{{font-size:16px;margin:0 0 9px}}
h4{{font-size:14px;margin:12px 0 4px}} section{{padding:26px 0;border-top:1px solid var(--line)}}
p{{max-width:1000px}} .eyebrow{{color:var(--accent);font-weight:700;text-transform:uppercase}}
.warning{{background:var(--warn);border-left:4px solid var(--warn-line);padding:12px 14px}}
.meta{{color:var(--muted);font-size:13px}} code{{overflow-wrap:anywhere}}
.table-wrap{{overflow-x:auto;border:1px solid var(--line)}} table{{border-collapse:collapse;
width:100%;min-width:820px}} th,td{{border-bottom:1px solid var(--line);padding:9px;
text-align:left;vertical-align:top}} th{{background:var(--band);font-size:12px}}
.dense td{{font-size:13px}} blockquote{{margin:8px 0;padding:8px;border-left:3px solid var(--line)}}
.hypothesis,.verdict,.audit-attempt{{padding:14px 0;border-bottom:1px solid var(--line)}}
.hashes{{display:grid;grid-template-columns:minmax(180px,280px) minmax(0,1fr);gap:7px 12px}}
{MECHANISM_TRACE_CSS}
@media(max-width:640px){{header,main{{padding-left:14px;padding-right:14px}}h1{{font-size:24px}}
.hashes{{grid-template-columns:1fr}}.source-wrap{{border:0;overflow:visible}}
.source-table{{min-width:0}}.source-table thead{{display:none}}
.source-table tbody,.source-table tr,.source-table td{{display:block;width:100%}}
.source-table tr{{border:1px solid var(--line);margin-bottom:12px}}
.source-table td{{display:grid;grid-template-columns:minmax(92px,110px) minmax(0,1fr);
gap:8px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}}
.source-table td:last-child{{border-bottom:0}}.source-table td::before{{content:attr(data-label);
color:var(--muted);font-size:11px;font-weight:700;text-transform:uppercase}}
.source-table td>div{{min-width:0}}}}
</style>
</head>
<body>
<header>
  <div class="eyebrow">Targeted, selection-reviewed evaluation</div>
  <h1>{_esc(session.case_name)}</h1>
  <p>{_esc(session.research_question)}</p>
  <p class="meta">Completed {_esc(result.completed_at)} using {_esc(result.model or "default model")}.</p>
</header>
<main>
<section>
  <h2>Interpretation boundary</h2>
  <div class="warning"><strong>{_esc(boundary_headline)}</strong> The mechanism assessment is bounded to
  the admitted corpus. As a secondary result, {_esc(support_note)} under a uniform reassessment prior; this is not a
  probability that the hypothesis is historically true. The baseline difference is
  descriptive, not a sequential Bayesian update. {_esc(discriminator_note)}</div>
  <ul>{limitations}</ul>
</section>
<section><h2>Temporal mechanism DAG</h2>{render_mechanism_trace(result.mechanism_trace)}
<h3>Independent mechanism audit</h3>{render_mechanism_audit(result.mechanism_audit_resolution)}</section>
<section><h2>Comparative support (secondary)</h2>{_render_support(result)}</section>
<section><h2>Admitted evaluation sources</h2>{_render_sources(session, sources)}</section>
<section><h2>Frozen hypotheses and predictions</h2>{_render_hypotheses(result)}</section>
<section><h2>Evidence-by-hypothesis matrix</h2>{_render_evidence_matrix(result)}</section>
<section><h2>Dependence handling</h2>{_render_dependence(result)}</section>
<section><h2>Independent discriminator audit</h2>{_render_discriminator_audit(result)}</section>
<section><h2>Absence findings and next-source agenda</h2>{_render_absence(result)}</section>
<section><h2>Corpus-conditional synthesis</h2>{_render_synthesis(result)}</section>
<section>
  <h2>Immutable lineage</h2>
  <div class="hashes">
    <strong>Session</strong><code>{_esc(result.session_id)}</code>
    <strong>Evaluation</strong><code>{_esc(result.evaluation_id)}</code>
    <strong>Baseline result SHA-256</strong><code>{_esc(result.baseline_result_sha256)}</code>
    <strong>Frozen hypothesis SHA-256</strong><code>{_esc(result.frozen_hypothesis_space_sha256)}</code>
    <strong>Evaluation corpus SHA-256</strong><code>{_esc(result.evaluation_corpus_sha256)}</code>
    <strong>Prior policy</strong><code>{_esc(result.prior_policy)}</code>
    <strong>Admitted source IDs</strong><code>{_esc(", ".join(result.admitted_source_ids))}</code>
  </div>
</section>
</main>
</body>
</html>
"""
