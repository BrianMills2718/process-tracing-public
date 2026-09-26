"""Deterministic diagnostic-strength and strong-verdict eligibility checks."""

from __future__ import annotations

import math
from itertools import combinations
from typing import TypedDict

from pt.bayesian import RESIDUAL_ID, lr_matrix
from pt.schemas import BayesianResult, PartitionAudit, TestingResult

DECISIVE_LOG_LR = math.log(5.0)
MODERATE_LOG_LR = math.log(2.0)
STRONG_COMPARATIVE_SUPPORT_FLOOR = 0.70
STRONG_SENSITIVITY_LOW_FLOOR = 0.50
STRONG_RESIDUAL_CEILING = 0.20


class DiagnosticStrengthStats(TypedDict):
    decisive_items: int
    moderate_items: int
    independent_moderate_units: int
    weak_items: int
    near_neutral_items: int
    max_log_lr: float


def _comparison_accepted(
    testing: TestingResult,
    evidence_id: str,
    h1_id: str,
    h2_id: str,
) -> bool:
    if not testing.semantic_audit_complete:
        return True
    pair = frozenset((h1_id, h2_id))
    return any(
        item.evidence_id == evidence_id
        and frozenset((item.h1_id, item.h2_id)) == pair
        for item in testing.accepted_semantic_comparisons
    )


def _summarize_strengths(
    strengths: dict[str, float],
    testing: TestingResult,
) -> DiagnosticStrengthStats:
    """Summarize item strengths while pooling moderate traces by lineage cluster."""

    decisive_ids = {
        evidence_id
        for evidence_id, strength in strengths.items()
        if strength >= DECISIVE_LOG_LR
    }
    moderate_ids = {
        evidence_id
        for evidence_id, strength in strengths.items()
        if MODERATE_LOG_LR <= strength < DECISIVE_LOG_LR
    }
    cluster_by_evidence = {
        evidence_id: cluster_index
        for cluster_index, cluster in enumerate(testing.dependence_clusters)
        for evidence_id in cluster.evidence_ids
    }
    independent_moderate_units = {
        ("cluster", cluster_by_evidence[evidence_id])
        if evidence_id in cluster_by_evidence
        else ("item", evidence_id)
        for evidence_id in moderate_ids
    }
    all_strengths = list(strengths.values())
    return {
        "decisive_items": len(decisive_ids),
        "moderate_items": len(moderate_ids),
        "independent_moderate_units": len(independent_moderate_units),
        "weak_items": sum(
            1 for strength in all_strengths if 0.1 < strength < MODERATE_LOG_LR
        ),
        "near_neutral_items": sum(1 for strength in all_strengths if strength <= 0.1),
        "max_log_lr": round(max(all_strengths), 3) if all_strengths else 0.0,
    }


def diagnostic_strength_stats(
    testing: TestingResult,
    hypothesis_ids: list[str],
    partition_audit: PartitionAudit,
    interpretive_evidence_ids: set[str] | None = None,
) -> DiagnosticStrengthStats:
    """Measure pairwise discrimination and dependence-aware moderate units."""

    strengths: dict[str, float] = {}
    for evidence_id, lrs in lr_matrix(testing, hypothesis_ids):
        pairwise_strengths: list[float] = []
        for h1_id, h2_id in combinations(hypothesis_ids, 2):
            if not _comparison_accepted(testing, evidence_id, h1_id, h2_id):
                continue
            h1_value = max(lrs[h1_id], 0.01)
            h2_value = max(lrs[h2_id], 0.01)
            pairwise_strengths.append(abs(math.log(h1_value / h2_value)))
        strengths[evidence_id] = max(pairwise_strengths, default=0.0)

    return _summarize_strengths(strengths, testing)


def favorable_diagnostic_strength_stats(
    testing: TestingResult,
    hypothesis_ids: list[str],
    hypothesis_id: str,
    partition_audit: PartitionAudit,
    interpretive_evidence_ids: set[str] | None = None,
) -> DiagnosticStrengthStats:
    """Measure traces that favor one hypothesis over its strongest declared rival."""

    if hypothesis_id not in hypothesis_ids:
        raise ValueError(f"Unknown hypothesis_id for diagnostic strength: {hypothesis_id}")
    strengths: dict[str, float] = {}
    for evidence_id, lrs in lr_matrix(testing, hypothesis_ids):
        target = max(lrs[hypothesis_id], 0.01)
        rival_items = [
            (key, max(value, 0.01))
            for key, value in lrs.items()
            if key != hypothesis_id
        ]
        if not rival_items:
            strengths[evidence_id] = 0.0
            continue
        strongest_rival_id, strongest_rival = max(
            rival_items,
            key=lambda item: item[1],
        )
        strengths[evidence_id] = (
            max(0.0, math.log(target / strongest_rival))
            if _comparison_accepted(
                testing, evidence_id, hypothesis_id, strongest_rival_id
            )
            else 0.0
        )
    return _summarize_strengths(strengths, testing)


def rivals_without_favorable_trace(
    testing: TestingResult,
    hypothesis_ids: list[str],
    hypothesis_id: str,
    partition_audit: PartitionAudit,
    interpretive_evidence_ids: set[str] | None = None,
) -> list[str]:
    """Return rivals lacking any audited effective trace that favors the target."""

    if hypothesis_id not in hypothesis_ids:
        raise ValueError(f"Unknown hypothesis_id for diagnostic strength: {hypothesis_id}")
    rows = list(lr_matrix(testing, hypothesis_ids))
    missing: list[str] = []
    for rival_id in hypothesis_ids:
        if rival_id == hypothesis_id:
            continue
        has_favorable_trace = any(
            math.log(
                max(likelihoods[hypothesis_id], 0.01)
                / max(likelihoods[rival_id], 0.01)
            )
            > 1e-12
            and _comparison_accepted(
                testing, evidence_id, hypothesis_id, rival_id
            )
            for evidence_id, likelihoods in rows
        )
        if not has_favorable_trace:
            missing.append(rival_id)
    return missing


def supported_support_blockers(
    hypothesis_id: str,
    bayesian: BayesianResult,
    testing: TestingResult,
    hypothesis_ids: list[str],
    partition_audit: PartitionAudit,
    interpretive_evidence_ids: set[str] | None = None,
) -> list[str]:
    """Return reasons a hypothesis cannot receive a positive support label."""

    posterior = next(
        (item for item in bayesian.posteriors if item.hypothesis_id == hypothesis_id),
        None,
    )
    if posterior is None:
        return ["no Bayesian posterior exists"]

    blockers: list[str] = []
    if posterior.final_posterior <= posterior.prior:
        blockers.append("comparative support does not exceed the declared prior")
    missing_rivals = rivals_without_favorable_trace(
        testing,
        hypothesis_ids,
        hypothesis_id,
        partition_audit,
        interpretive_evidence_ids,
    )
    if missing_rivals:
        blockers.append(
            "no target-favorable semantically audited trace against "
            "declared rival(s): " + ", ".join(missing_rivals)
        )
    return blockers


def strong_support_blockers(
    hypothesis_id: str,
    bayesian: BayesianResult,
    favorable_diagnostic: DiagnosticStrengthStats,
) -> list[str]:
    """Return reasons a hypothesis cannot receive the strongest verdict label."""

    posterior = next(
        (item for item in bayesian.posteriors if item.hypothesis_id == hypothesis_id),
        None,
    )
    if posterior is None:
        return ["no Bayesian posterior exists"]

    blockers: list[str] = []
    if posterior.final_posterior < STRONG_COMPARATIVE_SUPPORT_FLOOR:
        blockers.append(
            "comparative support is below "
            f"{STRONG_COMPARATIVE_SUPPORT_FLOOR:.2f}"
        )
    if posterior.robustness == "fragile":
        blockers.append("mechanical robustness is fragile")

    sensitivity = next(
        (
            item
            for item in bayesian.sensitivity
            if item.hypothesis_id == hypothesis_id
        ),
        None,
    )
    if sensitivity is None:
        blockers.append("sensitivity was not assessed")
    else:
        if not sensitivity.rank_stable:
            blockers.append("leading rank is not stable under sensitivity analysis")
        if sensitivity.posterior_low < STRONG_SENSITIVITY_LOW_FLOOR:
            blockers.append(
                "sensitivity lower bound is below "
                f"{STRONG_SENSITIVITY_LOW_FLOOR:.2f}"
            )

    residual = next(
        (
            item.final_posterior
            for item in bayesian.posteriors
            if item.hypothesis_id == RESIDUAL_ID
        ),
        0.0,
    )
    if residual > STRONG_RESIDUAL_CEILING:
        blockers.append(
            f"residual support exceeds {STRONG_RESIDUAL_CEILING:.2f}"
        )

    if (
        favorable_diagnostic["decisive_items"] == 0
        and favorable_diagnostic["independent_moderate_units"] < 2
    ):
        blockers.append(
            "fewer than one decisive or two dependence-distinct moderate traces "
            "favor this hypothesis over its strongest rival"
        )
    return blockers
