"""PT-CONTRACT-005: an accepted mechanism audit must bind every final stage and edge.

Fixtures replay the exact observed runs (provenance inside each JSON file):

* ``plan050-normal-route-psychosisbank-20260924`` (bounded route, one targeted
  repair plus closed-world verification). The published ``result.json`` trace
  differs from the audited trace at edges e4/e5: the Plan 051 terminal prose
  patch rewrote their ``relationship`` prose after the audit accepted.
* ``plan050-normal-route-psychosisbank-theoryfirst-20260924`` (no material
  finding, plain one-attempt record). The terminal patch rewrote stage s1.

In both, ``mechanism_trace.json`` (the trace the audit accepted) is the control.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pt.pass_mechanism_audit import require_mechanism_audit_integrity
from pt.schemas import (
    ExtractionResult,
    HypothesisSpace,
    MechanismAuditResolution,
    MechanismTraceResult,
)

FIXTURES = Path(__file__).parent / "fixtures"
BOUNDED = FIXTURES / "pt_contract_005_psychosisbank_mechanism.json"
PLAIN = FIXTURES / "pt_contract_005_psychosisbank_theoryfirst_mechanism.json"


def _load(path: Path) -> dict[str, object]:
    payload: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return payload


def _gate(
    fixture: dict[str, object],
    trace_key: str,
    resolution: MechanismAuditResolution | None = None,
) -> MechanismAuditResolution:
    return require_mechanism_audit_integrity(
        resolution
        or MechanismAuditResolution.model_validate(fixture["mechanism_audit_resolution"]),
        MechanismTraceResult.model_validate(fixture[trace_key]),
        ExtractionResult.model_validate(fixture["extraction"]),
        HypothesisSpace.model_validate(fixture["hypothesis_space"]),
    )


def test_observed_bounded_result_is_rejected_naming_the_unjudged_edges() -> None:
    fixture = _load(BOUNDED)
    resolution = MechanismAuditResolution.model_validate(
        fixture["mechanism_audit_resolution"]
    )
    assert resolution.status == "accepted"
    assert len(resolution.attempts) == 1
    assert resolution.final_mechanism_trace_sha256.startswith("35441890dd99")

    with pytest.raises(
        ValueError,
        match=r"no mechanism audit judgment is bound to the final content of: "
        r"edge:e4, edge:e5 \(audited=35441890dd99.*final=1b1c9c39ef8d",
    ):
        _gate(fixture, "published_mechanism_trace")


def test_observed_bounded_audited_trace_passes() -> None:
    fixture = _load(BOUNDED)
    record = _gate(fixture, "audited_mechanism_trace")
    assert record.bounded_repair is not None
    assert record.bounded_repair.verification.status == "accepted"


@pytest.mark.parametrize(
    ("drop_stage", "drop_edge", "expected"),
    [("s5", None, "stage:s5"), (None, "e5", "edge:e5")],
)
def test_bounded_repair_object_without_a_verification_judgment_is_rejected(
    drop_stage: str | None, drop_edge: str | None, expected: str
) -> None:
    """The inserted s5/e5 are judged only by the verifier; remove that and fail."""

    fixture = _load(BOUNDED)
    resolution = MechanismAuditResolution.model_validate(
        fixture["mechanism_audit_resolution"]
    )
    assert resolution.bounded_repair is not None
    verification = resolution.bounded_repair.verification
    judgments = []
    for judgment in verification.defect_judgments:
        judgments.append(
            judgment.model_copy(
                update={
                    "satisfied_by_stage_ids": [
                        item for item in judgment.satisfied_by_stage_ids if item != drop_stage
                    ],
                    "satisfied_by_edge_ids": [
                        item for item in judgment.satisfied_by_edge_ids if item != drop_edge
                    ],
                }
            )
        )
    tampered = resolution.model_copy(
        update={
            "bounded_repair": resolution.bounded_repair.model_copy(
                update={
                    "verification": verification.model_copy(
                        update={"defect_judgments": judgments}
                    )
                }
            )
        }
    )

    with pytest.raises(ValueError, match=f"judged: {expected}$"):
        _gate(fixture, "audited_mechanism_trace", tampered)


def test_observed_plain_result_is_rejected_naming_the_unjudged_stage() -> None:
    fixture = _load(PLAIN)
    with pytest.raises(
        ValueError,
        match=r"terminal critique result; no mechanism audit judgment is bound "
        r"to the final content of: stage:s1 ",
    ):
        _gate(fixture, "published_mechanism_trace")


def test_observed_plain_audited_trace_passes() -> None:
    fixture = _load(PLAIN)
    record = _gate(fixture, "audited_mechanism_trace")
    assert record.bounded_repair is None
    assert record.status == "accepted"
