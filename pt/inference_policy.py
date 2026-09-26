"""Named deterministic likelihood policies and their custody metadata."""

from __future__ import annotations

from pt.schemas import LikelihoodPolicyId, LikelihoodPolicySpec


PRIMARY_POLICY = LikelihoodPolicySpec(
    policy_id="uncapped_continuous_relevance",
    label="Uncapped, continuous relevance",
    policy_class="headline_estimand",
    relevance_floor=0.0,
    general_pairwise_cap=None,
    interpretive_pairwise_cap=None,
    binding_headline=True,
    rationale=(
        "Preserve the elicited likelihood ratios and discount every nonzero item "
        "continuously on the log scale; source type does not set diagnostic strength."
    ),
)

LEGACY_GENERAL_CAP_POLICY = LikelihoodPolicySpec(
    policy_id="legacy_general_20_1",
    label="Legacy 20:1 cap",
    policy_class="legacy_sensitivity",
    relevance_floor=0.0,
    general_pairwise_cap=20.0,
    interpretive_pairwise_cap=None,
    binding_headline=False,
    rationale=(
        "Historical engineering bound applied to every item's pairwise spread; "
        "retained only to reveal whether prior conclusions depended on it."
    ),
)

LEGACY_TYPE_CAP_POLICY = LikelihoodPolicySpec(
    policy_id="legacy_type_specific_5_1_20_1",
    label="Legacy 5:1 interpretive / 20:1 general caps",
    policy_class="legacy_sensitivity",
    relevance_floor=0.0,
    general_pairwise_cap=20.0,
    interpretive_pairwise_cap=5.0,
    binding_headline=False,
    rationale=(
        "Historical source-type rule that capped interpretive evidence more tightly; "
        "retained only as a stress scenario, not as methodological authority."
    ),
)

LEGACY_FULL_POLICY = LikelihoodPolicySpec(
    policy_id="legacy_floor_0_4_and_type_caps",
    label="Historical 0.4 floor plus 5:1 / 20:1 caps",
    policy_class="legacy_sensitivity",
    relevance_treatment="hard_floor_then_log_discount",
    relevance_floor=0.4,
    general_pairwise_cap=20.0,
    interpretive_pairwise_cap=5.0,
    binding_headline=False,
    rationale=(
        "Reconstruct the former complete rule set so changes caused by the hard "
        "relevance floor are visible rather than attributed only to cap removal."
    ),
)

LIKELIHOOD_POLICY_REGISTRY: dict[LikelihoodPolicyId, LikelihoodPolicySpec] = {
    policy.policy_id: policy
    for policy in (
        PRIMARY_POLICY,
        LEGACY_GENERAL_CAP_POLICY,
        LEGACY_TYPE_CAP_POLICY,
        LEGACY_FULL_POLICY,
    )
}


def likelihood_policy(policy_id: LikelihoodPolicyId) -> LikelihoodPolicySpec:
    """Return an isolated typed copy so callers cannot mutate the registry."""

    return LIKELIHOOD_POLICY_REGISTRY[policy_id].model_copy(deep=True)
