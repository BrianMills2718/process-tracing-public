"""Unit tests for the repair CLI's full-review cost guard.

A 2026-08-18 incident: 13 back-to-back repair-round invocations of
scripts/repair_frozen_terminal.py, none passing --initial-review, each paid
full price to review the entire ~70-80-target claim set from scratch and
burned ~$42 in OpenRouter credits in about an hour. These tests cover the
pure guard-decision function in isolation; a real end-to-end smoke test
(using an actual frozen terminal result) is documented separately since
constructing a full valid ProcessTracingResult fixture is out of proportion
for this guard's own logic.
"""

from __future__ import annotations

from scripts.repair_frozen_terminal import (
    FULL_REVIEW_TARGET_WARNING_THRESHOLD,
    full_review_cost_guard_message,
)


def test_guard_silent_at_or_below_threshold() -> None:
    assert full_review_cost_guard_message(
        FULL_REVIEW_TARGET_WARNING_THRESHOLD,
        has_initial_review=False,
        acknowledged=False,
    ) is None


def test_guard_fires_above_threshold_with_no_initial_review_and_no_ack() -> None:
    message = full_review_cost_guard_message(
        FULL_REVIEW_TARGET_WARNING_THRESHOLD + 1,
        has_initial_review=False,
        acknowledged=False,
    )
    assert message is not None
    assert "--initial-review" in message
    assert "--acknowledge-full-review-cost" in message
    assert str(FULL_REVIEW_TARGET_WARNING_THRESHOLD + 1) in message


def test_guard_silent_above_threshold_with_initial_review() -> None:
    assert full_review_cost_guard_message(
        FULL_REVIEW_TARGET_WARNING_THRESHOLD + 50,
        has_initial_review=True,
        acknowledged=False,
    ) is None


def test_guard_silent_above_threshold_when_acknowledged() -> None:
    assert full_review_cost_guard_message(
        FULL_REVIEW_TARGET_WARNING_THRESHOLD + 50,
        has_initial_review=False,
        acknowledged=True,
    ) is None
