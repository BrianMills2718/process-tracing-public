"""The context budget shipped beside pass_central_claim_review.yaml.

This is the call site the contract mechanism was built for: it reached
2,917,684 bytes of computed artifacts, 96.8% of a prompt whose actual evidence
was 2.9%, at roughly 615K prompt tokens and $0.31 a call, repeatedly, inside an
iterative repair loop.

These tests pin the two things that make the budget worth having: that it would
catch that payload, and that it does not fire on a large corpus. The second
matters as much as the first. A ceiling on source material fails on a long
document and passes on a short one, which is the job working rather than a
defect, and turns a cost control into an outage.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from llm_client.prompt_context_contract import (
    PromptContextContractError,
    enforce_contract,
    load_contract,
)

TEMPLATE = Path(__file__).resolve().parents[1] / "pt" / "prompts" / "pass_central_claim_review.yaml"

# Measured, not guessed: the worst real stored payload for this task, and the
# same payload re-measured through the current trimming code.
WORST_ARTIFACTS_AS_SENT = 2_917_684
WORST_ARTIFACTS_TODAY = 679_617


def _context(**overrides) -> dict[str, str]:
    base = {
        "target_json": json.dumps({"target_id": "t1", "source_field": "central_claim"}),
        "claim_inventory_json": json.dumps({"claims": []}),
        "evidence_json": "e" * 87_830,
        "analysis_artifacts_json": "a" * WORST_ARTIFACTS_TODAY,
    }
    base.update(overrides)
    return base


def test_the_contract_ships_beside_the_template() -> None:
    contract = load_contract(TEMPLATE)
    assert contract is not None, "pass_central_claim_review.yaml has no context contract"
    assert not contract.allow_undeclared, (
        "a new context variable must be budgeted before it can be sent; "
        "that is how this call site grew a 2.9MB payload unnoticed"
    )


def test_todays_worst_real_payload_passes() -> None:
    """The budget must not fire on anything the pipeline currently produces."""
    assert enforce_contract(TEMPLATE, _context(), strict=True) == []


def test_the_payload_that_caused_this_would_be_caught() -> None:
    with pytest.raises(PromptContextContractError, match="analysis_artifacts_json"):
        enforce_contract(
            TEMPLATE,
            _context(analysis_artifacts_json="a" * WORST_ARTIFACTS_AS_SENT),
            strict=True,
        )


def test_a_large_corpus_is_not_a_failure() -> None:
    """Evidence is source material: its size is a fact about the case."""
    assert (
        enforce_contract(TEMPLATE, _context(evidence_json="e" * 20_000_000), strict=True)
        == []
    )


def test_evidence_is_declared_but_deliberately_unbounded() -> None:
    """Guards the reasoning, not just the behaviour.

    If someone later gives evidence_json a ceiling, the tests above still pass
    until a corpus happens to exceed it, and then the failure looks like a
    provider limit. Pin the intent so the change has to be deliberate.
    """
    contract = load_contract(TEMPLATE)
    assert contract is not None
    evidence = contract.variables.get("evidence_json")
    assert evidence is not None, "evidence_json must stay declared"
    assert evidence.unbounded, (
        "evidence_json carries the source material and must not be budgeted; "
        "budget only context that should not grow with the input"
    )


def test_computed_artifacts_are_budgeted() -> None:
    """The converse: the input-independent variable must keep its ceiling."""
    contract = load_contract(TEMPLATE)
    assert contract is not None
    artifacts = contract.variables.get("analysis_artifacts_json")
    assert artifacts is not None and not artifacts.unbounded
    assert artifacts.max_bytes > WORST_ARTIFACTS_TODAY, (
        "the budget must clear the worst payload the pipeline currently produces"
    )
    assert artifacts.max_bytes < WORST_ARTIFACTS_AS_SENT, (
        "a budget above the payload that caused this would catch nothing"
    )
