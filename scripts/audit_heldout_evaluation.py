"""Audit a targeted, selection-reviewed evaluation artifact.

This is a deterministic contract audit. It does not grade historical truth or
substitute for disciplinary review of the argument and source interpretation.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from pt.acquisition_session import (
    AcquisitionSession,
    HeldOutEvaluationResult,
    _model_sha256,
)
from pt.pass_discriminator_audit import require_discriminator_audit_integrity
from pt.pass_mechanism_audit import require_mechanism_audit_integrity
from pt.pass_partition import partition_blockers
from pt.pass_test import (
    prediction_classification_issues,
    require_prediction_lineage_integrity,
)
from pt.schemas import PriorSpecification


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _repo_file(repo_root: Path, value: str) -> Path:
    path = (repo_root / value).resolve()
    path.relative_to(repo_root.resolve())
    if not path.is_file():
        raise ValueError(f"artifact file is missing: {value}")
    return path


def load_session_for_result(result_path: Path) -> AcquisitionSession:
    """Load the canonical parent session for an evaluation result path."""

    try:
        session_path = result_path.resolve().parents[2] / "session.json"
    except IndexError as exc:
        raise ValueError("result path is not inside an evaluation directory") from exc
    if not session_path.is_file():
        raise ValueError(f"parent acquisition session is missing: {session_path}")
    return AcquisitionSession.model_validate_json(
        session_path.read_text(encoding="utf-8")
    )


def audit_heldout_evaluation(
    result: HeldOutEvaluationResult,
    report_html: str,
    *,
    session: AcquisitionSession,
    repo_root: Path,
) -> dict[str, Any]:
    """Return a hard-gated structural audit for one held-out evaluation."""

    repo_root = repo_root.resolve()
    categories: dict[str, dict[str, Any]] = {}

    def record(
        name: str,
        weight: int,
        issues: list[str],
        recommendation: str,
        **details: Any,
    ) -> None:
        categories[name] = {
            "points": weight if not issues else 0,
            "max": weight,
            "ok": not issues,
            "issues": issues,
            "recommendations": [] if not issues else [recommendation],
            **details,
        }

    lineage_issues: list[str] = []
    if result.status_label != "targeted_selection_reviewed_evaluation":
        lineage_issues.append(
            "evaluation status label is not the bounded Plan 010 label"
        )
    if result.session_id != session.session_id:
        lineage_issues.append("result session id does not match its parent session")
    if result.baseline_result_sha256 != session.baseline.result_sha256:
        lineage_issues.append("baseline result hash does not match the frozen session")
    if result.frozen_hypothesis_space_sha256 != _model_sha256(result.hypothesis_space):
        lineage_issues.append(
            "result hypothesis-space bytes do not match the frozen hash"
        )
    if result.hypothesis_space != session.baseline.hypothesis_space:
        lineage_issues.append("evaluated hypotheses differ from the frozen hypotheses")
    if result.partition_audit != session.baseline.partition_audit:
        lineage_issues.append("evaluated partition differs from the frozen partition")
    if session.status != "evaluated" or session.evaluation is None:
        lineage_issues.append("parent session does not publish a completed evaluation")
    elif session.evaluation.evaluation_id != result.evaluation_id:
        lineage_issues.append("parent session points to a different evaluation")
    record(
        "frozen_lineage",
        20,
        lineage_issues,
        "Refreeze the exact baseline and rerun without changing hypotheses, partition, or result bytes.",
        session_id=result.session_id,
        evaluation_id=result.evaluation_id,
    )

    corpus_issues: list[str] = []
    selected_ids = result.admitted_source_ids
    if not selected_ids or len(selected_ids) != len(set(selected_ids)):
        corpus_issues.append("admitted source ids are empty or duplicated")
    admissions = {source.admitted_source_id: source for source in session.admissions}
    if not set(selected_ids).issubset(admissions):
        corpus_issues.append(
            "result references a source absent from the admission ledger"
        )
    unreviewed = [
        candidate.candidate_id
        for candidate in session.candidates
        if candidate.status in {"review_ready", "extraction_failed"}
    ]
    if unreviewed:
        corpus_issues.append(f"retained candidates lack dispositions: {unreviewed}")
    expected_blocks: list[str] = []
    for source_id in selected_ids:
        source = admissions.get(source_id)
        if source is None:
            continue
        try:
            text = _repo_file(repo_root, source.text_path).read_text(encoding="utf-8")
        except (OSError, ValueError) as exc:
            corpus_issues.append(str(exc))
            continue
        if _sha256_text(text) != source.text_sha256:
            corpus_issues.append(f"admitted text hash mismatch for {source_id}")
        expected_blocks.append(f"[SOURCE {source_id}]\n\n{text}")
    expected_corpus = "\n\n".join(expected_blocks).strip() + "\n"
    try:
        corpus = _repo_file(repo_root, result.evaluation_corpus_path).read_text(
            encoding="utf-8"
        )
    except (OSError, ValueError) as exc:
        corpus = ""
        corpus_issues.append(str(exc))
    if corpus != expected_corpus:
        corpus_issues.append(
            "evaluation corpus is not exactly the admitted-source assembly"
        )
    if _sha256_text(corpus) != result.evaluation_corpus_sha256:
        corpus_issues.append("evaluation corpus hash mismatch")
    record(
        "admitted_only_corpus",
        20,
        corpus_issues,
        "Rebuild the corpus solely from hash-verified admitted source files after every candidate is dispositioned.",
        admitted_source_ids=selected_ids,
        retained_candidate_count=len(session.candidates),
    )

    grounding_issues: list[str] = []
    span_by_id = {span.id: span for span in result.extraction.source_spans}
    if len(span_by_id) != len(result.extraction.source_spans):
        grounding_issues.append("source-span ids are duplicated")
    for evidence in result.extraction.evidence:
        if evidence.source_id not in selected_ids:
            grounding_issues.append(
                f"{evidence.id} is not attributed to an admitted source"
            )
        if not evidence.source_span_id or evidence.source_span_id not in span_by_id:
            grounding_issues.append(f"{evidence.id} lacks a retained source span")
            continue
        span = span_by_id[evidence.source_span_id]
        if evidence.source_id not in span.allowed_source_ids:
            grounding_issues.append(
                f"{evidence.id} conflicts with deterministic marker attribution"
            )
        if evidence.source_text != span.source_text:
            grounding_issues.append(f"{evidence.id} source text differs from its span")
        if evidence.source_text not in corpus:
            grounding_issues.append(
                f"{evidence.id} source text is absent from the corpus"
            )
        if evidence.source_text.strip().startswith("[SOURCE "):
            grounding_issues.append(f"{evidence.id} was generated from a marker")
    record(
        "source_grounding",
        20,
        grounding_issues,
        "Repair every evidence item against an exact retained source span and admitted source id before testing.",
        evidence_count=len(result.extraction.evidence),
        source_span_count=len(result.extraction.source_spans),
    )

    inference_issues: list[str] = []
    hypothesis_ids = [item.id for item in result.hypothesis_space.hypotheses]
    evidence_ids = [item.id for item in result.extraction.evidence]
    likelihood_ids = [item.evidence_id for item in result.testing.evidence_likelihoods]
    if len(evidence_ids) != len(set(evidence_ids)) or set(evidence_ids) != set(
        likelihood_ids
    ):
        inference_issues.append("evidence ids and likelihood-vector coverage differ")
    expected_hypotheses = set(hypothesis_ids)
    if any(
        {item.hypothesis_id for item in vector.hypothesis_likelihoods}
        != expected_hypotheses
        for vector in result.testing.evidence_likelihoods
    ):
        inference_issues.append(
            "one or more likelihood vectors omits a frozen hypothesis"
        )
    blockers = partition_blockers(result.hypothesis_space, result.partition_audit)
    if blockers:
        inference_issues.extend(f"partition blocker: {item}" for item in blockers)
    try:
        require_prediction_lineage_integrity(
            result.testing,
            result.hypothesis_space,
            result.partition_audit,
            excluded_evidence_ids=set(),
        )
    except ValueError as exc:
        inference_issues.append(f"prediction lineage: {exc}")
    inference_issues.extend(
        f"prediction classification: {issue}"
        for issue in prediction_classification_issues(
            result.testing, result.hypothesis_space
        )
    )
    try:
        require_discriminator_audit_integrity(
            result.discriminator_audit_resolution,
            result.extraction,
            result.hypothesis_space,
            result.partition_audit,
            result.testing,
        )
    except ValueError as exc:
        inference_issues.append(f"discriminator audit: {exc}")
    try:
        prior = PriorSpecification.model_validate_json(
            _repo_file(
                repo_root,
                str(
                    Path(result.evaluation_corpus_path).parent
                    / "prior_specification.json"
                ),
            ).read_text(encoding="utf-8")
        )
        prior.validate_for(hypothesis_ids, evidence_ids)
        if prior.method != "uniform" or result.prior_policy != "uniform_reassessment":
            inference_issues.append(
                "evaluation prior is not a uniform reassessment prior"
            )
    except (OSError, ValueError) as exc:
        inference_issues.append(f"prior contract: {exc}")
    dependence_groups = (
        result.testing.dependence_model.groups
        if result.testing.dependence_model is not None
        else result.testing.dependence_clusters
    )
    clustered_ids = [
        evidence_id
        for group in dependence_groups
        for evidence_id in group.evidence_ids
    ]
    if len(clustered_ids) != len(set(clustered_ids)):
        inference_issues.append("evidence appears in more than one dependence cluster")
    if set(clustered_ids) - set(evidence_ids):
        inference_issues.append("dependence cluster references unknown evidence")
    if result.testing.dependence_model is not None:
        expected_levels = result.testing.dependence_model.level_order
        actual_levels = [item.level for item in result.bayesian.dependence_summary]
        if actual_levels != expected_levels:
            inference_issues.append("dependence summary does not cover the ordered hierarchy")
        if any(
            item.output_effective_count > item.input_effective_count + 1e-9
            for item in result.bayesian.dependence_summary
        ):
            inference_issues.append("dependence hierarchy increases effective evidence")
    try:
        require_mechanism_audit_integrity(
            result.mechanism_audit_resolution,
            result.mechanism_trace,
            result.extraction,
            result.hypothesis_space,
        )
    except ValueError as exc:
        inference_issues.append(f"independent mechanism audit: {exc}")
    record(
        "comparative_inference_contracts",
        20,
        inference_issues,
        "Repair vector coverage, prediction lineage, independent discriminator and mechanism review, prior provenance, and dependence membership before interpreting support.",
        hypothesis_ids=hypothesis_ids,
        dependence_cluster_count=len(dependence_groups),
    )

    claim_issues: list[str] = []
    from scripts.audit_result_quality import _verdict_calibration_issues

    claim_issues.extend(_verdict_calibration_issues(result))  # type: ignore[arg-type]
    comparison_by_id = {item.hypothesis_id: item for item in result.support_comparison}
    posterior_by_id = {item.hypothesis_id: item for item in result.bayesian.posteriors}
    if set(comparison_by_id) != expected_hypotheses:
        claim_issues.append(
            "support comparison does not cover the frozen hypothesis set"
        )
    for hypothesis_id in expected_hypotheses:
        comparison = comparison_by_id.get(hypothesis_id)
        posterior = posterior_by_id.get(hypothesis_id)
        baseline = session.baseline.baseline_support.get(hypothesis_id)
        if comparison is None or posterior is None:
            continue
        if comparison.baseline_support != baseline:
            claim_issues.append(f"{hypothesis_id} baseline support mismatch")
        if comparison.new_evidence_support != posterior.final_posterior:
            claim_issues.append(f"{hypothesis_id} new-corpus support mismatch")
    limitation_text = " ".join(result.limitations).lower()
    for phrase in [
        "not random-sample",
        "not a probability of historical truth",
        "corpus completeness",
    ]:
        if phrase not in limitation_text:
            claim_issues.append(f"missing result limitation: {phrase}")
    record(
        "claim_calibration",
        10,
        claim_issues,
        "Keep the comparison descriptive and corpus-conditional, calibrate verdicts deterministically, and restore all targeted-selection limitations.",
    )

    report_issues: list[str] = []
    normalized_report = " ".join(report_html.lower().split())
    for phrase in [
        "targeted, selection-reviewed evaluation",
        "interpretation boundary",
        "uniform reassessment prior",
        "not a probability that the hypothesis is historically true",
        "admitted evaluation sources",
        "frozen hypotheses and predictions",
        "evidence-by-hypothesis matrix",
        "temporal mechanism dag",
        "comparative support (secondary)",
        "dependence handling",
        "independent discriminator audit",
        "independent mechanism audit",
        "absence findings and next-source agenda",
        "immutable lineage",
    ]:
        if phrase not in normalized_report:
            report_issues.append(f"report omits required disclosure: {phrase}")
    if "<script" in normalized_report or 'href="javascript:' in normalized_report:
        report_issues.append(
            "report contains an executable script or unsafe source link"
        )
    record(
        "report_disclosure_and_safety",
        10,
        report_issues,
        "Regenerate the standalone report with the interpretation boundary, provenance, inference audit, limitations, and safe escaped links visible.",
    )

    base_score = sum(item["points"] for item in categories.values())
    core_names = {
        "frozen_lineage",
        "admitted_only_corpus",
        "source_grounding",
        "comparative_inference_contracts",
    }
    core_ok = all(categories[name]["ok"] for name in core_names)
    score = base_score if core_ok else min(base_score, 59)
    recommendations = [
        recommendation
        for category in categories.values()
        for recommendation in category["recommendations"]
    ]
    return {
        "assessment_kind": "targeted_evaluation_structural_contract_audit",
        "independent_academic_argument_grade": "not_assessed",
        "historical_truth": "not_assessed",
        "status_label": result.status_label,
        "contract_score": score,
        "contract_grade": _grade(score),
        "base_score": base_score,
        "core_ok": core_ok,
        "categories": categories,
        "priority_recommendations": recommendations,
    }


def render_heldout_audit(audit: dict[str, Any]) -> str:
    """Render a concise human-readable held-out audit."""

    lines = [
        f"Targeted-evaluation structural contract score: {audit['contract_score']}/100 ({audit['contract_grade']})",
        "Independent academic argument grade: not assessed",
        "Historical truth: not assessed",
        f"Bounded status: {audit['status_label']}",
    ]
    for name, details in audit["categories"].items():
        lines.append(f"- {name}: {details['points']}/{details['max']}")
        for issue in details["issues"]:
            lines.append(f"  issue: {issue}")
    if audit["priority_recommendations"]:
        lines.append("- priority_recommendations:")
        lines.extend(f"  - {item}" for item in audit["priority_recommendations"])
    return "\n".join(lines)
