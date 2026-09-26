"""Frozen mechanism defect inventory coverage tests."""

import hashlib
import json

import pytest

from pt.pass_mechanism_repair_verify import freeze_mechanism_defects
from pt.schemas import (
    MechanismRepairConstraint,
    MechanismRepairConstraintJudgment,
    MechanismRepairContext,
)
from test_mechanism_audit import _critique
from test_mechanism_trace import _trace


def _constraint() -> MechanismRepairConstraint:
    body = {
        "originating_attempt": 1,
        "constraint_type": "resolve_material_finding",
        "target_kind": "transition",
        "target_id": "edge_2",
        "finding_basis": "The original transition exceeded the directly observed causal trace.",
        "required_action": "Retain the transition only as observed sequence unless direct production is shown.",
        "evidence_ids": ["e2", "e3"],
        "prediction_ids": ["p2"],
        "missing_test": "Obtain a direct decision or action trace linking resistance to closure.",
    }
    encoded = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()
    return MechanismRepairConstraint(
        constraint_id=f"mrc_{digest[:24]}",
        basis_sha256=digest,
        **body,
    )


def test_freeze_captures_edge_weakening_as_defect() -> None:
    trace = _trace()
    critique = _critique(trace=trace, weaken_edge="edge_2")

    inventory = freeze_mechanism_defects(trace, critique)

    assert len(inventory.defects) == 1
    defect = inventory.defects[0]
    assert defect.kind == "edge_revision"
    assert defect.target_type == "transition"
    assert defect.target_id == "edge_2"
    assert defect.target_snapshot["status"] == "supported_causal_link"
    assert "observed_sequence" in defect.requirement


def test_freeze_binds_unsatisfied_constraint_to_exact_source_contract() -> None:
    trace = _trace()
    constraint = _constraint()
    context = MechanismRepairContext(constraints=[constraint])
    critique = _critique(trace=trace).model_copy(
        update={
            "repair_constraint_judgments": [
                MechanismRepairConstraintJudgment(
                    constraint_id=constraint.constraint_id,
                    disposition="unsatisfied",
                    reasoning="The candidate still states the stronger transition prohibited by the constraint.",
                )
            ]
        },
        deep=True,
    )

    inventory = freeze_mechanism_defects(trace, critique, context)

    assert len(inventory.defects) == 1
    defect = inventory.defects[0]
    assert defect.kind == "constraint"
    assert defect.target_type == "transition"
    assert defect.target_id == "edge_2"
    assert defect.requirement == constraint.required_action
    assert defect.evidence_ids == constraint.evidence_ids
    assert defect.prediction_ids == constraint.prediction_ids


def test_freeze_rejects_constraint_judgment_without_source_contract() -> None:
    trace = _trace()
    constraint = _constraint()
    critique = _critique(trace=trace).model_copy(
        update={
            "repair_constraint_judgments": [
                MechanismRepairConstraintJudgment(
                    constraint_id=constraint.constraint_id,
                    disposition="unsatisfied",
                    reasoning="The candidate still violates the earlier frozen correction.",
                )
            ]
        },
        deep=True,
    )

    with pytest.raises(ValueError, match="exact source constraint"):
        freeze_mechanism_defects(trace, critique)
