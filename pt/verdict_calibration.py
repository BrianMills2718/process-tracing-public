"""Deterministic calibration for synthesis verdict status labels."""

from __future__ import annotations

from pt.bayesian import RESIDUAL_ID, lr_matrix
from pt.diagnostic_strength import (
    STRONG_COMPARATIVE_SUPPORT_FLOOR,
    favorable_diagnostic_strength_stats,
    supported_support_blockers,
    strong_support_blockers,
)
from pt.schemas import (
    BayesianResult,
    ExtractionResult,
    HypothesisVerdict,
    PartitionAudit,
    SynthesisResult,
    TestingResult,
    VerdictStatus,
)


LOW_SUPPORT_FLOOR = 0.10
ELIMINATION_FLOOR = 0.02
STRONG_SUPPORT_FLOOR = STRONG_COMPARATIVE_SUPPORT_FLOOR


def _calibrated_status(
    status: VerdictStatus,
    *,
    posterior: float,
    prior: float,
) -> VerdictStatus:
    """Return a status label that cannot overstate computed comparative support."""
    if posterior < ELIMINATION_FLOOR and status in {"supported", "strongly_supported"}:
        return "eliminated"
    if posterior < LOW_SUPPORT_FLOOR and status in {"supported", "strongly_supported"}:
        return "weakened"
    if status == "strongly_supported" and posterior < STRONG_SUPPORT_FLOOR:
        return "supported" if posterior >= prior else "weakened"
    if status == "supported" and posterior < prior:
        return "weakened"
    return status


def require_verdict_evidence_citations(
    synthesis: SynthesisResult,
    extraction: ExtractionResult,
) -> None:
    """Fail loud when a verdict cites an evidence ID the run does not contain.

    PT-CONTRACT-004: a corrupted ID (``c80_evi_not_conclusive`` for the real
    ``c80_evi_miller_not_conclusive``) reached a published verdict because
    calibration keeps cited IDs it cannot score. Unknown IDs are never dropped
    or guessed; the synthesis is rejected with every offending citation named.
    """

    evidence_ids = {item.id for item in extraction.evidence}
    unknown: list[str] = []
    for verdict in synthesis.verdicts:
        for field in ("key_evidence_for", "key_evidence_against"):
            for evidence_id in getattr(verdict, field):
                if evidence_id not in evidence_ids:
                    unknown.append(f"{verdict.hypothesis_id}.{field}={evidence_id}")
    if unknown:
        raise ValueError(
            "synthesis verdicts cite evidence IDs absent from the run's "
            f"{len(evidence_ids)} extracted evidence items: {', '.join(unknown)}"
        )


def calibrate_synthesis_verdicts(
    synthesis: SynthesisResult,
    bayesian: BayesianResult,
    testing: TestingResult | None = None,
    extraction: ExtractionResult | None = None,
    partition_audit: PartitionAudit | None = None,
) -> SynthesisResult:
    """Downgrade synthesis status labels that contradict computed posteriors.

    Also overwrites posterior_robustness with the mechanically computed value
    from the Bayesian result. The correction remains structural: provider-call
    custody retains the original response, while public analytical reasoning
    states only claims supported by the final artifacts.
    """
    posterior_by_id = {p.hypothesis_id: p for p in bayesian.posteriors}
    hypothesis_ids = [
        item.hypothesis_id
        for item in bayesian.posteriors
        if item.hypothesis_id != RESIDUAL_ID
    ]
    interpretive_ids = {
        item.id
        for item in extraction.evidence
        if item.evidence_type == "interpretive"
    } if extraction is not None else set()
    evidence_lrs = (
        dict(lr_matrix(testing, hypothesis_ids))
        if testing is not None
        else {}
    )
    verdicts: list[HypothesisVerdict] = []
    for verdict in synthesis.verdicts:
        posterior = posterior_by_id.get(verdict.hypothesis_id)
        if posterior is None:
            verdicts.append(verdict)
            continue
        calibrated = _calibrated_status(
            verdict.status,
            posterior=posterior.final_posterior,
            prior=posterior.prior,
        )

        updates: dict = {}
        notes: list[str] = []

        if evidence_lrs:
            cited_ids = list(
                dict.fromkeys(
                    [*verdict.key_evidence_for, *verdict.key_evidence_against]
                )
            )
            directional_for = [
                evidence_id
                for evidence_id in cited_ids
                if (
                    evidence_id not in evidence_lrs
                    and evidence_id in verdict.key_evidence_for
                )
                or (
                    evidence_id in evidence_lrs
                    and evidence_lrs[evidence_id].get(verdict.hypothesis_id, 1.0)
                    > 1.0 + 1e-12
                )
            ]
            directional_against = [
                evidence_id
                for evidence_id in cited_ids
                if (
                    evidence_id not in evidence_lrs
                    and evidence_id in verdict.key_evidence_against
                )
                or (
                    evidence_id in evidence_lrs
                    and evidence_lrs[evidence_id].get(verdict.hypothesis_id, 1.0)
                    < 1.0 - 1e-12
                )
            ]
            if directional_for != verdict.key_evidence_for:
                updates["key_evidence_for"] = directional_for
            if directional_against != verdict.key_evidence_against:
                updates["key_evidence_against"] = directional_against

        support_blockers: list[str] = []
        strong_blockers: list[str] = []
        if (
            verdict.status in {"supported", "strongly_supported"}
            and testing is not None
            and partition_audit is not None
        ):
            support_blockers = supported_support_blockers(
                verdict.hypothesis_id,
                bayesian,
                testing,
                hypothesis_ids,
                partition_audit,
                interpretive_ids,
            )
        elif verdict.status in {"supported", "strongly_supported"} and testing is not None:
            support_blockers = ["no accepted prediction-contrast lineage exists"]
        if (
            verdict.status == "strongly_supported"
            and testing is not None
            and partition_audit is not None
        ):
            favorable = favorable_diagnostic_strength_stats(
                testing,
                hypothesis_ids,
                verdict.hypothesis_id,
                partition_audit,
                interpretive_ids,
            )
            strong_blockers = strong_support_blockers(
                verdict.hypothesis_id,
                bayesian,
                favorable,
            )
        if strong_blockers:
            calibrated = (
                "supported"
                if posterior.final_posterior > posterior.prior and not support_blockers
                else "weakened"
                if posterior.final_posterior < posterior.prior
                else "indeterminate"
            )
        if calibrated in {"supported", "strongly_supported"} and support_blockers:
            calibrated = (
                "weakened"
                if posterior.final_posterior < posterior.prior
                else "indeterminate"
            )

        if calibrated != verdict.status:
            updates["status"] = calibrated
            notes.append(
                f"Status label calibrated from {verdict.status} to {calibrated} because "
                f"computed comparative support is {posterior.final_posterior:.3f} "
                f"against prior {posterior.prior:.3f}."
            )
            if strong_blockers:
                notes.append(
                    "Strong-support contract blockers: "
                    + "; ".join(strong_blockers)
                    + "."
                )
            if support_blockers:
                notes.append(
                    "Positive-support contract blockers: "
                    + "; ".join(support_blockers)
                    + "."
                )

        # Always enforce the mechanically computed robustness label.
        if verdict.posterior_robustness != posterior.robustness:
            updates["posterior_robustness"] = posterior.robustness

        if not updates:
            verdicts.append(verdict)
            continue

        calibrated_values = dict(updates)
        if notes:
            calibrated_values["reasoning"] = (
                f"{verdict.reasoning.rstrip()} {' '.join(notes)}"
            )
        verdicts.append(
            verdict.model_copy(update=calibrated_values)
        )
    return synthesis.model_copy(update={"verdicts": verdicts})
