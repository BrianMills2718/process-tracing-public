"""Deterministic interpretation of comparative-support rankings.

The Bayesian result retains a total ordering for display, but an ordering alone
must never manufacture a unique winner when multiple hypotheses have the same
maximum comparative-support weight.
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel

from pt.schemas import BayesianResult


ConclusionStatus = Literal["unique_leader", "indeterminate_tie", "not_available"]

MVP_NUMERICAL_HEADLINE_ELIGIBLE = False
MVP_NUMERICAL_HEADLINE_REASON = (
    "The bounded MVP label-invariance smoke did not preserve the same qualitative "
    "leader or tie set after a fresh label permutation. Comparative-support values "
    "remain inspectable experimental diagnostics, not a public conclusion."
)


class ComparativeConclusion(BaseModel):
    """Machine-readable conclusion implied by one comparative-support result."""

    status: ConclusionStatus
    leading_hypothesis_ids: list[str]
    maximum_comparative_support: float | None


def comparative_conclusion(
    result: BayesianResult,
    *,
    relative_tolerance: float = 1e-9,
    absolute_tolerance: float = 1e-9,
) -> ComparativeConclusion:
    """Return every hypothesis tied at the maximum support weight."""

    support_by_id = {
        posterior.hypothesis_id: posterior.final_posterior
        for posterior in result.posteriors
    }
    if not support_by_id:
        return ComparativeConclusion(
            status="not_available",
            leading_hypothesis_ids=[],
            maximum_comparative_support=None,
        )
    maximum = max(support_by_id.values())
    ordered_ids = list(dict.fromkeys(result.ranking + list(support_by_id)))
    leaders = [
        hypothesis_id
        for hypothesis_id in ordered_ids
        if hypothesis_id in support_by_id
        and math.isclose(
            support_by_id[hypothesis_id],
            maximum,
            rel_tol=relative_tolerance,
            abs_tol=absolute_tolerance,
        )
    ]
    return ComparativeConclusion(
        status="unique_leader" if len(leaders) == 1 else "indeterminate_tie",
        leading_hypothesis_ids=leaders,
        maximum_comparative_support=maximum,
    )
