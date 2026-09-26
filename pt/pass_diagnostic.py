"""Pass 3.6: Diagnostic Test Matrix — deterministic derivation from likelihood vectors.

No LLM call. Reads the testing result's effective LRs and derives, for each rival
hypothesis pair, which evidence items discriminate between them and how strongly.

A discriminator is any semantically accepted non-equal comparison in the effective
testing artifact. Ratio categories describe magnitude; they do not grant eligibility.
"""

from __future__ import annotations

import math
from itertools import combinations
from typing import Literal

from pt.bayesian import item_lrs
from pt.pass_test import aligned_direct_prediction_links
from pt.schemas import (
    DiagnosticMatrix,
    DiagnosticType,
    DiscriminatorStrength,
    HypothesisSpace,
    PartitionAudit,
    RivalDiscriminator,
    RivalPairDiagnostic,
    TestingResult,
)

_LOG2 = math.log(2)   # strong threshold: |log_lr| >= log(2)  ≈ 0.693
_LOG5 = math.log(5)   # decisive threshold: |log_lr| >= log(5) ≈ 1.609


def _diagnostic_type_for(
    evidence_id: str,
    hypothesis_id: str,
    testing: TestingResult,
) -> DiagnosticType | None:
    """Look up the LLM-assigned diagnostic type for (evidence, hypothesis) from the testing result."""
    for item in testing.evidence_likelihoods:
        if item.evidence_id != evidence_id:
            continue
        for hl in item.hypothesis_likelihoods:
            if hl.hypothesis_id == hypothesis_id:
                return hl.diagnostic_type
    return None


def compute_diagnostic_matrix(
    testing: TestingResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    interpretive_evidence_ids: set[str] | None = None,
) -> DiagnosticMatrix:
    """Derive the diagnostic test matrix from an existing TestingResult.

    For each rival pair, finds non-equal effective likelihoods. Each becomes a
    RivalDiscriminator because unsupported comparisons were already neutralized by
    the independent semantic audit.
    Pairs with zero discriminators receive grade_capped=True.

    interpretive_evidence_ids: retained for call compatibility; source type no
        longer determines diagnostic strength.
    """
    hyp_ids = [h.id for h in hypothesis_space.hypotheses]

    # Build effective LR matrix: evidence_id -> {hyp_id: lr}
    lr_by_evidence: dict[str, dict[str, float]] = {}
    item_by_evidence = {
        item.evidence_id: item for item in testing.evidence_likelihoods
    }
    accepted_comparisons = {
        (item.evidence_id, frozenset((item.h1_id, item.h2_id)))
        for item in testing.accepted_semantic_comparisons
    }
    for item in testing.evidence_likelihoods:
        lr_by_evidence[item.evidence_id] = item_lrs(item, hyp_ids)

    pair_diagnostics: list[RivalPairDiagnostic] = []
    pairs_without: list[list[str]] = []

    for h1_id, h2_id in combinations(hyp_ids, 2):
        discriminators: list[RivalDiscriminator] = []

        for eid, lrs in lr_by_evidence.items():
            if testing.semantic_audit_complete and (
                eid,
                frozenset((h1_id, h2_id)),
            ) not in accepted_comparisons:
                continue
            lr_h1 = lrs.get(h1_id, 1.0)
            lr_h2 = lrs.get(h2_id, 1.0)
            if lr_h2 == 0.0:
                continue
            log_lr = math.log(lr_h1) - math.log(lr_h2)
            abs_log = abs(log_lr)
            if math.isclose(abs_log, 0.0, abs_tol=1e-12):
                continue
            strength: DiscriminatorStrength = (
                "decisive"
                if abs_log >= _LOG5
                else "strong"
                if abs_log >= _LOG2
                else "limited"
            )
            favors: Literal["h1", "h2"] = "h1" if log_lr > 0 else "h2"
            favored_id = h1_id if favors == "h1" else h2_id
            prediction_links = aligned_direct_prediction_links(
                item_by_evidence[eid],
                partition_audit,
                h1_id,
                h2_id,
                favored_id,
            )
            discriminators.append(
                RivalDiscriminator(
                    evidence_id=eid,
                    log_lr_h1_over_h2=log_lr,
                    favors=favors,
                    strength=strength,
                    diagnostic_type_h1=_diagnostic_type_for(eid, h1_id, testing),
                    diagnostic_type_h2=_diagnostic_type_for(eid, h2_id, testing),
                    prediction_links=prediction_links,
                )
            )

        grade_capped = len(discriminators) == 0
        if grade_capped:
            pairs_without.append([h1_id, h2_id])

        pair_diagnostics.append(
            RivalPairDiagnostic(
                h1_id=h1_id,
                h2_id=h2_id,
                discriminators=discriminators,
                discriminator_count=len(discriminators),
                grade_capped=grade_capped,
            )
        )

    return DiagnosticMatrix(
        rival_pair_diagnostics=pair_diagnostics,
        pairs_without_discriminators=pairs_without,
        grade_cap_applied=len(pairs_without) > 0,
    )
