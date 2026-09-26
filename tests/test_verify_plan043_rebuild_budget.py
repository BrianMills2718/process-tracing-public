from __future__ import annotations

import pytest

import scripts.verify_plan043_rebuild_budget as budget_module
from scripts.verify_plan043_rebuild_budget import verify_budget

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.
pytestmark = requires_data_root



def test_installed_runtime_pricing_and_frozen_cap_cover_51_task_plan() -> None:
    result = verify_budget()
    assert result["task_count"] == 51
    assert result["base_cost_bound_usd"] < result["covered_cost_usd"] < 3.5
    assert result["aggregate_admission_cap_usd"] == 3.5
    assert result["paid_exposure_authorized"] is False


def test_pricing_drift_blocks_budget_verification(monkeypatch) -> None:
    pricing = dict(budget_module.litellm.model_cost["gpt-5.6-luna"])
    pricing["output_cost_per_token"] = 0.99
    monkeypatch.setitem(budget_module.litellm.model_cost, "gpt-5.6-luna", pricing)
    with pytest.raises(ValueError, match="pricing drift"):
        verify_budget()
