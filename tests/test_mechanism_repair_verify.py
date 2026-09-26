"""Closed-world mechanism repair verification tests."""

import pytest

from pt.pass_mechanism_repair_verify import (
    MechanismDefectVerification,
    MechanismProtectedStageVerification,
    MechanismRepairVerification,
    freeze_mechanism_defects,
    inventory_sha256,
    require_mechanism_repair_verification_integrity,
    run_mechanism_repair_verifier,
)
from pt.pass_mechanism_audit import mechanism_trace_sha256
from test_mechanism_audit import _critique
from test_mechanism_trace import _extraction, _space, _trace


def _inventory():
    trace = _trace()
    critique = _critique(trace=trace)
    critique.stage_judgments[0] = critique.stage_judgments[0].model_copy(
        update={
            "disposition": "material_revision_required",
            "reasoning": "The stage combines two observations that the source records separately.",
            "recommendation": "Split the stage so each observed proposition remains explicit.",
            "evidence_ids": ["e1"],
        }
    )
    return trace, freeze_mechanism_defects(trace, critique)


def test_freeze_mechanism_defects_creates_one_stable_inventory() -> None:
    trace, inventory = _inventory()

    assert inventory.base_mechanism_trace_sha256 == mechanism_trace_sha256(trace)
    assert len(inventory.defects) == 1
    assert inventory.defects[0].kind == "stage_revision"
    assert inventory.defects[0].target_id == "s1"
    assert inventory.defects[0].defect_id.startswith("md_")
    assert [item.source_stage_id for item in inventory.protected_stages] == [
        "s2",
        "s3",
        "s4",
    ]


def test_closed_world_verification_accepts_exact_frozen_coverage() -> None:
    trace, inventory = _inventory()
    verification = MechanismRepairVerification(
        inventory_sha256=inventory_sha256(inventory),
        repaired_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        defect_judgments=[
            MechanismDefectVerification(
                defect_id=inventory.defects[0].defect_id,
                disposition="resolved",
                satisfied_by_stage_ids=["s1"],
                reasoning="The repaired stage explicitly implements the frozen correction.",
            )
        ],
        protected_stage_judgments=[
            MechanismProtectedStageVerification(
                source_stage_id=item.source_stage_id,
                disposition="preserved",
                preserved_by_stage_ids=[item.source_stage_id],
                reasoning="The accepted observed proposition and grounding remain explicit.",
            )
            for item in inventory.protected_stages
        ],
        status="accepted",
        overall_assessment="Every frozen defect is resolved and protected content is preserved.",
    )

    assert (
        require_mechanism_repair_verification_integrity(
            verification,
            inventory,
            trace,
        ).status
        == "accepted"
    )


def test_closed_world_verification_rejects_new_defect_ids() -> None:
    trace, inventory = _inventory()
    verification = MechanismRepairVerification(
        inventory_sha256=inventory_sha256(inventory),
        repaired_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        defect_judgments=[
            MechanismDefectVerification(
                defect_id="md_000000000000000000000000",
                disposition="unresolved",
                reasoning="This is an impermissible newly discovered defect.",
            )
        ],
        protected_stage_judgments=[
            MechanismProtectedStageVerification(
                source_stage_id=item.source_stage_id,
                disposition="preserved",
                preserved_by_stage_ids=[item.source_stage_id],
                reasoning="The accepted observed proposition and grounding remain explicit.",
            )
            for item in inventory.protected_stages
        ],
        status="blocked",
        overall_assessment="The response attempted to substitute a new defect for the frozen one.",
    )

    with pytest.raises(ValueError, match="may not add defects"):
        require_mechanism_repair_verification_integrity(
            verification,
            inventory,
            trace,
        )


def test_verifier_prompt_is_closed_world(monkeypatch: pytest.MonkeyPatch) -> None:
    trace, inventory = _inventory()
    captured: dict[str, str] = {}

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs
        captured["prompt"] = prompt
        captured["task"] = task
        captured["trace_id"] = trace_id
        return response_model(
            defect_judgments=[
                MechanismDefectVerification(
                    defect_id=inventory.defects[0].defect_id,
                    disposition="resolved",
                    satisfied_by_stage_ids=["s1"],
                    reasoning="The repaired object explicitly satisfies the frozen requirement.",
                )
            ],
            protected_stage_judgments=[
                MechanismProtectedStageVerification(
                    source_stage_id=item.source_stage_id,
                    disposition="preserved",
                    preserved_by_stage_ids=[item.source_stage_id],
                    reasoning="The accepted proposition and grounding remain explicit.",
                )
                for item in inventory.protected_stages
            ],
            overall_assessment="The repair satisfies the complete frozen verification scope.",
        )

    monkeypatch.setattr("pt.pass_mechanism_repair_verify.call_llm", fake_call)
    result = run_mechanism_repair_verifier(
        trace,
        inventory,
        _extraction(),
        _space(),
        model="reviewer",
        trace_id="bounded-verifier",
    )

    assert result.status == "accepted"
    assert captured["task"] == "process_tracing.mechanism_repair_verify"
    assert captured["trace_id"] == "bounded-verifier"
    prompt = captured["prompt"]
    assert "CLOSED-WORLD" in prompt
    assert "MUST NOT search for, invent, add, or report new defects" in prompt
    assert "cannot request another repair cycle" in prompt
