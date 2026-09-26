"""Registry tests for named likelihood-policy custody."""

from pt.inference_policy import (
    LEGACY_GENERAL_CAP_POLICY,
    LEGACY_FULL_POLICY,
    LEGACY_TYPE_CAP_POLICY,
    LIKELIHOOD_POLICY_REGISTRY,
    PRIMARY_POLICY,
    likelihood_policy,
)


def test_registry_has_one_binding_headline_and_named_legacy_scenarios() -> None:
    assert [policy.policy_id for policy in LIKELIHOOD_POLICY_REGISTRY.values()] == [
        PRIMARY_POLICY.policy_id,
        LEGACY_GENERAL_CAP_POLICY.policy_id,
        LEGACY_TYPE_CAP_POLICY.policy_id,
        LEGACY_FULL_POLICY.policy_id,
    ]
    assert sum(policy.binding_headline for policy in LIKELIHOOD_POLICY_REGISTRY.values()) == 1
    assert PRIMARY_POLICY.general_pairwise_cap is None
    assert LEGACY_GENERAL_CAP_POLICY.general_pairwise_cap == 20.0
    assert LEGACY_TYPE_CAP_POLICY.interpretive_pairwise_cap == 5.0
    assert LEGACY_FULL_POLICY.relevance_floor == 0.4


def test_registry_lookup_returns_an_independent_copy() -> None:
    copy = likelihood_policy(PRIMARY_POLICY.policy_id)
    assert copy == PRIMARY_POLICY
    assert copy is not PRIMARY_POLICY
