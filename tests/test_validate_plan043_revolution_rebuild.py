from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.
pytestmark = requires_data_root



ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/validate_plan043_revolution_rebuild.py"
SPEC = importlib.util.spec_from_file_location("validate_rebuild", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
DESIGN = ROOT / "docs/evaluations/plan043_revolution_packet_rebuild_design.json"


def payload() -> dict:
    return json.loads(DESIGN.read_text("utf-8"))


@pytest.mark.plans(43)
def test_revolution_rebuild_transport_measurements_recompute() -> None:
    readout = MODULE.validate_design(payload())
    assert readout["measurements"]["myanmar"]["anchor_count"] == 213
    assert readout["measurements"]["myanmar"]["chunk_count"] == 9
    assert readout["paid_exposure_authorized"] is False
    assert readout["transport_measurement_uses_semantic_placeholders"] is True


@pytest.mark.plans(43)
def test_rebuild_design_cannot_silently_authorize_exposure_or_drift_bound() -> None:
    changed = payload()
    changed["paid_exposure_authorized"] = True
    with pytest.raises(ValueError, match="cannot authorize exposure"):
        MODULE.validate_design(changed)

    changed = payload()
    changed["screening_contract"]["maximum_rendered_prompt_characters"] += 1
    with pytest.raises(ValueError, match="screening prompt bound drift"):
        MODULE.validate_design(changed)
