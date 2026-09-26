"""Plan 050 Slice A: targeted repair changes only the frozen mechanism defects."""

from __future__ import annotations

import json

import pytest

import pt.bounded_mechanism_audit as bounded
import pt.pass_mechanism_targeted_repair as targeted
from pt.pass_mechanism_audit import mechanism_trace_sha256
from pt.pass_mechanism_repair_verify import (
    MechanismRepairVerification,
    freeze_mechanism_defects,
    inventory_sha256,
)
from pt.pass_mechanism_targeted_repair import (
    TargetedEdgeRevision,
    TargetedMechanismRepair,
    TargetedStageContent,
    TargetedStageInsertion,
    TargetedStageRevision,
    TargetedStageSplit,
    TargetedTransitionInsertion,
    apply_targeted_mechanism_repair,
)
from pt.schemas import (
    MechanismEdgeAssessment,
    MechanismOmissionFinding,
)
from test_mechanism_audit import _critique
from test_mechanism_trace import _extraction, _space, _trace


def _mixed_case():
    """Real defect mix: one stage revision, one weakening, one missing stage."""

    trace = _trace()
    critique = _critique(trace=trace, weaken_edge="edge_2")
    critique.stage_judgments[0] = critique.stage_judgments[0].model_copy(
        update={
            "disposition": "material_revision_required",
            "reasoning": "The stage claims more than the initiation passage records.",
            "recommendation": "Narrow the stage to the initiation the passage records.",
            "evidence_ids": ["e1"],
        }
    )
    critique = critique.model_copy(
        update={
            "omission_findings": [
                MechanismOmissionFinding(
                    finding_id="om_1",
                    severity="material",
                    target_type="stage",
                    grounding="directly_observed",
                    description="A mobilisation step between resistance and coercion is recorded.",
                    evidence_ids=["e2", "e3"],
                    hypothesis_ids=["h2"],
                    recommendation="Add a bounded mobilisation stage after resistance.",
                )
            ]
        }
    )
    inventory = freeze_mechanism_defects(trace, critique)
    return trace, critique, inventory


def _defect(inventory, kind: str) -> str:
    return next(d.defect_id for d in inventory.defects if d.kind == kind)


def _valid_repair(trace, inventory, **overrides) -> TargetedMechanismRepair:
    s1 = TargetedStageContent(
        **trace.stages[0].model_dump(exclude={"sequence_index"})
    ).model_copy(update={"description": "Civilian initiation is recorded in the passage."})
    edge_2 = trace.edges[1].model_copy(
        update={
            "status": "observed_sequence",
            "reasoning": "The corpus records resistance followed by coercive closure.",
        }
    )
    new_stage = TargetedStageContent(
        stage_id="s_mobilise",
        label="Mobilisation",
        description="Mobilisation after resistance is recorded.",
        stage_type="escalation",
        status="observed",
        evidence_ids=["e2"],
        prediction_ids=["p2"],
        hypothesis_ids=["h2"],
    )
    new_edge = MechanismEdgeAssessment(
        edge_id="edge_mobilise",
        source_stage_id="s_mobilise",
        target_stage_id="s3",
        relationship="Mobilisation preceded coercive closure.",
        status="observed_sequence",
        evidence_ids=["e2", "e3"],
        hypothesis_ids=["h2"],
        reasoning="The corpus records mobilisation before coercive closure.",
    )
    incoming_edge = MechanismEdgeAssessment(
        edge_id="edge_to_mobilise",
        source_stage_id="s2",
        target_stage_id="s_mobilise",
        relationship="Resistance preceded mobilisation.",
        status="observed_sequence",
        evidence_ids=["e2"],
        hypothesis_ids=["h2"],
        reasoning="The corpus records resistance before mobilisation.",
    )
    payload = {
        "base_mechanism_trace_sha256": mechanism_trace_sha256(trace),
        "inventory_sha256": inventory_sha256(inventory),
        "stage_revisions": [
            TargetedStageRevision(defect_ids=[_defect(inventory, "stage_revision")], stage=s1)
        ],
        "edge_revisions": [
            TargetedEdgeRevision(defect_ids=[_defect(inventory, "edge_revision")], edge=edge_2)
        ],
        "stage_insertions": [
            TargetedStageInsertion(
                defect_ids=[_defect(inventory, "omission")],
                insert_after_stage_id="s2",
                stage=new_stage,
                edges=[incoming_edge, new_edge],
            )
        ],
        "established_summary": "The corpus records initiation, resistance, mobilisation and coercive closure.",
        "unresolved_summary": "The effect of coercion on later control remains unresolved.",
    }
    payload.update(overrides)
    return TargetedMechanismRepair(**payload)


def _apply(trace, critique, inventory, repair, **kwargs):
    return apply_targeted_mechanism_repair(
        trace, inventory, critique, repair, _extraction(), _space(), **kwargs
    )


def test_mixed_case_carries_every_untouched_object_forward() -> None:
    trace, critique, inventory = _mixed_case()
    assert sorted(d.kind for d in inventory.defects) == [
        "edge_revision",
        "omission",
        "stage_revision",
    ]

    repaired = _apply(trace, critique, inventory, _valid_repair(trace, inventory))

    assert [(s.stage_id, s.sequence_index) for s in repaired.stages] == [
        ("s1", 1),
        ("s2", 2),
        ("s_mobilise", 3),
        ("s3", 4),
        ("s4", 5),
    ]
    before = {s.stage_id: s for s in trace.stages}
    after = {s.stage_id: s for s in repaired.stages}
    for stage_id in ("s2", "s3", "s4"):
        assert after[stage_id].model_dump(exclude={"sequence_index"}) == before[
            stage_id
        ].model_dump(exclude={"sequence_index"})
    assert after["s1"].description == "Civilian initiation is recorded in the passage."
    edges = {e.edge_id: e for e in repaired.edges}
    assert edges["edge_1"] == trace.edges[0]
    assert edges["edge_3"] == trace.edges[2]
    assert edges["edge_2"].status == "observed_sequence"
    assert "edge_mobilise" in edges


def test_rejects_repair_that_leaves_a_defect_unresolved() -> None:
    trace, critique, inventory = _mixed_case()
    with pytest.raises(ValueError, match="leaves frozen defects unresolved"):
        _apply(trace, critique, inventory, _valid_repair(trace, inventory, edge_revisions=[]))


def test_rejects_revision_of_a_stage_no_defect_names() -> None:
    trace, critique, inventory = _mixed_case()
    rewritten_s3 = TargetedStageContent(
        **trace.stages[2].model_dump(exclude={"sequence_index"})
    ).model_copy(update={"description": "Coercive closure is recorded in detail."})
    repair = _valid_repair(trace, inventory)
    repair.stage_revisions.append(
        TargetedStageRevision(
            defect_ids=[_defect(inventory, "stage_revision")], stage=rewritten_s3
        )
    )
    with pytest.raises(ValueError, match="twice"):
        _apply(trace, critique, inventory, repair)


def test_rejects_stage_revision_pointed_at_another_object() -> None:
    trace, critique, inventory = _mixed_case()
    rewritten_s3 = TargetedStageContent(
        **trace.stages[2].model_dump(exclude={"sequence_index"})
    ).model_copy(update={"description": "Coercive closure is recorded in detail."})
    repair = _valid_repair(
        trace,
        inventory,
        stage_revisions=[
            TargetedStageRevision(
                defect_ids=[_defect(inventory, "stage_revision")], stage=rewritten_s3
            )
        ],
    )
    with pytest.raises(ValueError, match="cites a defect on another object"):
        _apply(trace, critique, inventory, repair)


def test_rejects_edge_revision_stronger_than_the_audit_recommends() -> None:
    trace, critique, inventory = _mixed_case()
    repair = _valid_repair(
        trace,
        inventory,
        edge_revisions=[
            TargetedEdgeRevision(
                defect_ids=[_defect(inventory, "edge_revision")],
                edge=trace.edges[1].model_copy(
                    update={"reasoning": "Resistance was directly closed by coercion."}
                ),
            )
        ],
    )
    with pytest.raises(ValueError, match="exceeds the audit's recommended status"):
        _apply(trace, critique, inventory, repair)


def test_rejects_inserted_causal_claim() -> None:
    trace, critique, inventory = _mixed_case()
    repair = _valid_repair(trace, inventory)
    insertion = repair.stage_insertions[0]
    insertion.edges[1] = insertion.edges[1].model_copy(
        update={"status": "supported_causal_link"}
    )
    with pytest.raises(ValueError, match="observed_sequence or unresolved_link"):
        _apply(trace, critique, inventory, repair)


def test_rejects_insertion_that_drops_the_defect_evidence() -> None:
    trace, critique, inventory = _mixed_case()
    repair = _valid_repair(trace, inventory)
    insertion = repair.stage_insertions[0]
    insertion.stage = insertion.stage.model_copy(update={"evidence_ids": ["e1"]})
    insertion.edges = [
        edge.model_copy(update={"evidence_ids": ["e1"]}) for edge in insertion.edges
    ]
    with pytest.raises(ValueError, match="drops the evidence that defect names"):
        _apply(trace, critique, inventory, repair)


def test_rejects_evidence_the_model_was_not_shown() -> None:
    trace, critique, inventory = _mixed_case()
    with pytest.raises(ValueError, match="not shown"):
        _apply(
            trace,
            critique,
            inventory,
            _valid_repair(trace, inventory),
            permitted_evidence_ids={"e1", "e2"},
        )


def test_rejects_omission_resolved_by_the_wrong_operation() -> None:
    trace, critique, inventory = _mixed_case()
    repair = _valid_repair(trace, inventory, stage_insertions=[])
    repair.transition_insertions.append(
        TargetedTransitionInsertion(
            defect_ids=[_defect(inventory, "omission")],
            edge=MechanismEdgeAssessment(
                edge_id="edge_skip",
                source_stage_id="s1",
                target_stage_id="s3",
                relationship="Initiation preceded coercive closure.",
                status="observed_sequence",
                evidence_ids=["e1", "e2", "e3"],
                hypothesis_ids=["h2"],
                reasoning="The corpus records initiation before coercive closure.",
            ),
        )
    )
    with pytest.raises(ValueError, match="cannot be resolved by a transition_insertion"):
        _apply(trace, critique, inventory, repair)


def test_rejects_stale_inventory_binding() -> None:
    trace, critique, inventory = _mixed_case()
    repair = _valid_repair(trace, inventory, inventory_sha256="0" * 64)
    with pytest.raises(ValueError, match="stale for the defect inventory"):
        _apply(trace, critique, inventory, repair)


def test_bounded_audit_uses_targeted_repair_not_full_regeneration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace, critique, inventory = _mixed_case()
    calls: list[str] = []

    monkeypatch.setattr(
        bounded, "run_mechanism_critic", lambda *a, **k: calls.append("discovery") or critique
    )

    def fake_llm(prompt, response_model, *, task, trace_id, **kwargs):
        calls.append(task)
        assert trace_id.endswith("/mechanism-repair")
        assert "Mobilisation" not in prompt  # the model is not shown an answer
        return response_model.model_validate(
            _valid_repair(trace, inventory).model_dump(mode="json")
        )

    monkeypatch.setattr(targeted, "call_llm", fake_llm)

    def fake_verifier(repaired, frozen, *a, **k):
        calls.append("verify")
        return MechanismRepairVerification(
            inventory_sha256=inventory_sha256(frozen),
            repaired_mechanism_trace_sha256=mechanism_trace_sha256(repaired),
            defect_judgments=[],
            protected_stage_judgments=[],
            status="accepted",
            overall_assessment="Every frozen defect is resolved by the repair.",
        )

    monkeypatch.setattr(bounded, "run_mechanism_repair_verifier", fake_verifier)

    resolution = bounded.resolve_bounded_mechanism_audit(
        trace,
        _extraction(),
        _space(),
        None,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        analyst_model=None,
        audit_model=None,
        trace_id="plan050",
    )

    assert calls == ["discovery", "process_tracing.mechanism_targeted_repair", "verify"]
    assert resolution.status == "accepted"
    assert resolution.semantic_calls_after_construction == 3
    assert resolution.targeted_repair is not None
    protected = {p.source_stage_id for p in resolution.defect_inventory.protected_stages}
    assert protected == {"s2", "s3", "s4"}
    final = {s.stage_id: s for s in resolution.final_trace.stages}
    for stage in trace.stages:
        if stage.stage_id in protected:
            assert final[stage.stage_id].model_dump(exclude={"sequence_index"}) == (
                stage.model_dump(exclude={"sequence_index"})
            )


# --- Slice B: normal-route adapter -------------------------------------------

from pt.pass_mechanism_audit import (  # noqa: E402
    MechanismAuditBlockedError,
    require_mechanism_audit_integrity,
)
from pt.pass_mechanism_repair_verify import (  # noqa: E402
    MechanismDefectVerification,
    MechanismProtectedStageVerification,
)
from pt.schemas import MechanismAuditResolution  # noqa: E402


def _complete_verification(repaired, frozen, status="accepted"):
    disposition = "resolved" if status == "accepted" else "unresolved"
    return MechanismRepairVerification(
        inventory_sha256=inventory_sha256(frozen),
        repaired_mechanism_trace_sha256=mechanism_trace_sha256(repaired),
        defect_judgments=[
            MechanismDefectVerification(
                defect_id=defect.defect_id,
                disposition=disposition,
                # PT-CONTRACT-005: a complete verification names every repaired
                # stage and edge it judged; the integrity gate rejects a changed
                # or inserted object that no judgment covers.
                satisfied_by_stage_ids=[stage.stage_id for stage in repaired.stages]
                if disposition == "resolved"
                else [],
                satisfied_by_edge_ids=[edge.edge_id for edge in repaired.edges]
                if disposition == "resolved"
                else [],
                reasoning="Judged against the frozen requirement only.",
            )
            for defect in frozen.defects
        ],
        protected_stage_judgments=[
            MechanismProtectedStageVerification(
                source_stage_id=stage.source_stage_id,
                disposition="preserved",
                preserved_by_stage_ids=[stage.source_stage_id],
                reasoning="The accepted stage is carried forward unchanged.",
            )
            for stage in frozen.protected_stages
        ],
        status=status,
        overall_assessment="Closed-world verification of the frozen defects.",
    )


def _route(
    monkeypatch, tmp_path, *, verification_status="accepted", repair=None, critique=None, verifier=None
):
    trace, mixed_critique, inventory = _mixed_case()
    critique = critique or mixed_critique
    monkeypatch.setattr(bounded, "run_mechanism_critic", lambda *a, **k: critique)
    monkeypatch.setattr(
        targeted,
        "call_llm",
        lambda prompt, response_model, **k: response_model.model_validate(
            (repair or _valid_repair(trace, inventory)).model_dump(mode="json")
        ),
    )
    monkeypatch.setattr(
        bounded,
        "run_mechanism_repair_verifier",
        verifier
        or (
            lambda repaired, frozen, *a, **k: _complete_verification(
                repaired, frozen, verification_status
            )
        ),
    )
    return trace, bounded.run_bounded_mechanism_audit_route(
        trace,
        _extraction(),
        _space(),
        None,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        analyst_model=None,
        audit_model="audit-model",
        trace_id="route",
        output_dir=str(tmp_path),
    )


def test_route_record_is_accepted_by_the_consumer_integrity_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    trace, (final, record) = _route(monkeypatch, tmp_path)

    assert record.status == "accepted"
    assert record.bounded_repair is not None
    reloaded = MechanismAuditResolution.model_validate_json(
        (tmp_path / "mechanism_audit_resolution.json").read_text(encoding="utf-8")
    )
    require_mechanism_audit_integrity(reloaded, final, _extraction(), _space())
    for name in (
        "mechanism_trace.json",
        "mechanism_defect_inventory.json",
        "mechanism_targeted_repair.json",
        "mechanism_repair_verification.json",
        "mechanism_candidate_attempt_1.json",
    ):
        assert (tmp_path / name).is_file(), name
    tampered = final.model_copy(deep=True)
    tampered.stages[-1] = tampered.stages[-1].model_copy(
        update={"description": tampered.stages[-1].description + " Tampered."}
    )
    with pytest.raises(ValueError, match="not the deterministic targeted repair result"):
        require_mechanism_audit_integrity(reloaded, tampered, _extraction(), _space())


def test_route_blocks_when_verification_leaves_defects_unresolved(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    with pytest.raises(MechanismAuditBlockedError, match="closed-world verification"):
        _route(monkeypatch, tmp_path, verification_status="blocked")
    record = MechanismAuditResolution.model_validate_json(
        (tmp_path / "mechanism_audit_resolution.json").read_text(encoding="utf-8")
    )
    assert record.status == "blocked"
    assert record.bounded_repair is not None


def test_route_blocks_when_the_one_repair_breaks_a_rule(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    trace, _critique_, inventory = _mixed_case()
    bad = _valid_repair(trace, inventory, edge_revisions=[])
    with pytest.raises(MechanismAuditBlockedError, match="leaves frozen defects unresolved"):
        _route(monkeypatch, tmp_path, repair=bad)
    record = MechanismAuditResolution.model_validate_json(
        (tmp_path / "mechanism_audit_resolution.json").read_text(encoding="utf-8")
    )
    assert record.status == "blocked"
    assert record.bounded_repair is None
    assert (tmp_path / "mechanism_defect_inventory.json").is_file()


def test_route_without_defects_writes_the_plain_legacy_record(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    clean = _critique(trace=_trace())
    trace, (final, record) = _route(monkeypatch, tmp_path, critique=clean)

    assert record.bounded_repair is None
    assert "bounded_repair" not in record.model_dump(mode="json")
    assert len(record.attempts) == 1
    require_mechanism_audit_integrity(record, final, _extraction(), _space())


def test_pipeline_rejects_unknown_mechanism_audit_route() -> None:
    from pt.pipeline import run_pipeline

    with pytest.raises(ValueError, match="mechanism audit route"):
        run_pipeline("substantive text", verbose=False, mechanism_audit_route="fast")  # type: ignore[arg-type]


def test_prompt_requires_hypothesis_ids_on_every_returned_edge() -> None:
    """Plan 050 Romania replay: Luna returned every edge with ``hypothesis_ids: []``.

    The schema's ``min_length=1`` does not reach the model reliably, so the
    prompt must state the requirement and the carry-forward rule itself.
    """
    from pt.pass_common import PROMPTS_DIR

    text = (PROMPTS_DIR / "pass_mechanism_targeted_repair.yaml").read_text()
    assert "must list at least one\n         hypothesis ID in `hypothesis_ids`" in text
    assert "A revised edge keeps its current `hypothesis_ids`" in text
    assert "Never return an empty list." in text


def _two_consecutive_omissions_case():
    """Plan 050 Romania replay shape: two missing stages back to back."""

    trace, critique, _ = _mixed_case()
    first = critique.omission_findings[0]
    second = first.model_copy(
        update={
            "finding_id": "om_2",
            "description": "A demand for coercion after mobilisation is recorded.",
            "evidence_ids": ["e3"],
            "recommendation": "Add a bounded demand stage after mobilisation.",
        }
    )
    critique = critique.model_copy(update={"omission_findings": [first, second]})
    inventory = freeze_mechanism_defects(trace, critique)
    omissions = [d for d in inventory.defects if d.kind == "omission"]
    assert len(omissions) == 2
    om1, om2 = (next(d.defect_id for d in omissions if f in str(d.source_ref)) for f in ("om_1", "om_2"))
    base = _valid_repair(trace, inventory)
    mobilise = base.stage_insertions[0]
    demand_stage = mobilise.stage.model_copy(
        update={
            "stage_id": "s_demand",
            "label": "Demand",
            "description": "A demand for coercion after mobilisation is recorded.",
            "evidence_ids": ["e3"],
        }
    )

    def edge(edge_id, source, target, evidence):
        return mobilise.edges[0].model_copy(
            update={
                "edge_id": edge_id,
                "source_stage_id": source,
                "target_stage_id": target,
                "evidence_ids": evidence,
            }
        )

    def repair(mobilise_anchor, demand_anchor):
        return _valid_repair(
            trace,
            inventory,
            stage_insertions=[
                TargetedStageInsertion(
                    defect_ids=[om1],
                    insert_after_stage_id=mobilise_anchor,
                    stage=mobilise.stage,
                    edges=[edge("edge_to_mobilise", "s2", "s_mobilise", ["e2", "e3"])],
                ),
                TargetedStageInsertion(
                    defect_ids=[om2],
                    insert_after_stage_id=demand_anchor,
                    stage=demand_stage,
                    edges=[
                        edge("edge_to_demand", "s_mobilise", "s_demand", ["e3"]),
                        edge("edge_from_demand", "s_demand", "s3", ["e3"]),
                    ],
                ),
            ],
        )

    return trace, critique, inventory, repair


def test_second_inserted_stage_may_follow_the_first() -> None:
    trace, critique, inventory, repair = _two_consecutive_omissions_case()
    repaired = _apply(trace, critique, inventory, repair("s2", "s_mobilise"))
    assert [s.stage_id for s in repaired.stages] == ["s1", "s2", "s_mobilise", "s_demand", "s3", "s4"]
    assert [s.sequence_index for s in repaired.stages] == [1, 2, 3, 4, 5, 6]


def test_inserted_stages_anchored_on_each_other_are_rejected() -> None:
    trace, critique, inventory, repair = _two_consecutive_omissions_case()
    with pytest.raises(ValueError, match="cycle"):
        _apply(trace, critique, inventory, repair("s_demand", "s_mobilise"))


def test_inserted_stage_following_a_stage_nobody_inserted_is_rejected() -> None:
    trace, critique, inventory, repair = _two_consecutive_omissions_case()
    with pytest.raises(ValueError, match="follows unknown stage s_ghost"):
        _apply(trace, critique, inventory, repair("s2", "s_ghost"))


def test_route_blocks_with_lineage_when_the_verifier_returns_no_usable_judgment(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """Plan 050 Romania replay r5: the verifier wrote ``overall_assessment: "blocked"``.

    The malformed response must block the audit with the repair kept on disk,
    not crash the run and lose the repair.
    """
    from pt.llm import LLMError

    def malformed_verifier(*_a, **_k):
        raise LLMError(
            "LLM structured call failed: Pydantic validation failed on "
            "provider-accepted response: 1 error(s). First: String should have "
            "at least 12 characters"
        )

    with pytest.raises(MechanismAuditBlockedError, match="no usable judgment"):
        _route(monkeypatch, tmp_path, verifier=malformed_verifier)
    record = MechanismAuditResolution.model_validate_json(
        (tmp_path / "mechanism_audit_resolution.json").read_text(encoding="utf-8")
    )
    assert record.status == "blocked"
    assert record.bounded_repair is None
    assert (tmp_path / "mechanism_targeted_repair.json").is_file()
    assert (tmp_path / "mechanism_defect_inventory.json").is_file()
    assert not (tmp_path / "mechanism_repair_verification.json").exists()
    original, _critique_, _inventory = _mixed_case()
    published = json.loads((tmp_path / "mechanism_trace.json").read_text(encoding="utf-8"))
    assert published == original.model_dump(mode="json")


def test_verifier_prompt_does_not_ask_for_an_outcome_word() -> None:
    from pt.pass_common import PROMPTS_DIR

    text = (PROMPTS_DIR / "pass_mechanism_repair_verify.yaml").read_text()
    assert "otherwise return `blocked`" not in text
    assert "Do not return an\n         outcome word." in text
    assert "never a single word" in text


# --- Stage splits (Plan 050 Romania r7: four composite stages needed a split) ----


def _split_repair(trace, inventory, *, parts=None, edges=None, **overrides):
    s1 = trace.stages[0]
    first = TargetedStageContent(**s1.model_dump(exclude={"sequence_index"})).model_copy(
        update={"label": "Civilian initiation", "description": "Civilian initiation is recorded."}
    )
    second = first.model_copy(
        update={
            "stage_id": "s1b",
            "label": "Initial response",
            "description": "A response to the initiation is recorded.",
        }
    )
    link = MechanismEdgeAssessment(
        edge_id="edge_s1_s1b",
        source_stage_id="s1",
        target_stage_id="s1b",
        relationship="Initiation preceded the response.",
        status="observed_sequence",
        evidence_ids=["e1"],
        hypothesis_ids=["h1"],
        reasoning="The corpus records the initiation before the response.",
    )
    split = TargetedStageSplit(
        defect_ids=[_defect(inventory, "stage_revision")],
        stage_id="s1",
        parts=parts or [first, second],
        edges=edges or [link],
    )
    return _valid_repair(trace, inventory, stage_revisions=[], stage_splits=[split], **overrides)


def test_split_divides_a_composite_stage_and_moves_only_its_outgoing_transitions() -> None:
    trace, critique, inventory = _mixed_case()
    repaired = _apply(trace, critique, inventory, _split_repair(trace, inventory))

    assert [s.stage_id for s in repaired.stages] == ["s1", "s1b", "s2", "s_mobilise", "s3", "s4"]
    assert [s.sequence_index for s in repaired.stages] == [1, 2, 3, 4, 5, 6]
    edges = {e.edge_id: e for e in repaired.edges}
    assert (edges["edge_s1_s1b"].source_stage_id, edges["edge_s1_s1b"].target_stage_id) == ("s1", "s1b")
    # The transition out of s1 now leaves from its last part; nothing else about it changed.
    original = {e.edge_id: e for e in trace.edges}["edge_1"]
    assert edges["edge_1"] == original.model_copy(update={"source_stage_id": "s1b"})
    assert edges["edge_3"] == {e.edge_id: e for e in trace.edges}["edge_3"]


def test_split_must_keep_the_stage_id_on_its_first_part() -> None:
    trace, critique, inventory = _mixed_case()
    base = _split_repair(trace, inventory).stage_splits[0]
    renamed = [base.parts[0].model_copy(update={"stage_id": "s1a"}), base.parts[1]]
    link = base.edges[0].model_copy(update={"source_stage_id": "s1a"})
    with pytest.raises(ValueError, match="must keep its stage ID"):
        _apply(trace, critique, inventory, _split_repair(trace, inventory, parts=renamed, edges=[link]))


def test_split_must_connect_each_consecutive_pair_of_parts() -> None:
    trace, critique, inventory = _mixed_case()
    base = _split_repair(trace, inventory).stage_splits[0]
    backwards = base.edges[0].model_copy(update={"source_stage_id": "s1b", "target_stage_id": "s1"})
    with pytest.raises(ValueError, match="consecutive pair of parts"):
        _apply(trace, critique, inventory, _split_repair(trace, inventory, edges=[backwards]))


def test_stage_cannot_be_both_revised_and_split() -> None:
    trace, critique, inventory = _mixed_case()
    split = _split_repair(trace, inventory)
    both = split.model_copy(update={"stage_revisions": _valid_repair(trace, inventory).stage_revisions})
    with pytest.raises(ValueError, match="twice"):
        _apply(trace, critique, inventory, both)


def test_route_with_a_split_is_accepted_by_the_consumer_integrity_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    trace, _critique_, inventory = _mixed_case()
    trace, (final, record) = _route(monkeypatch, tmp_path, repair=_split_repair(trace, inventory))

    assert record.status == "accepted"
    assert [s.stage_id for s in final.stages][:2] == ["s1", "s1b"]
    reloaded = MechanismAuditResolution.model_validate_json(
        (tmp_path / "mechanism_audit_resolution.json").read_text(encoding="utf-8")
    )
    require_mechanism_audit_integrity(reloaded, final, _extraction(), _space())


def test_prompt_offers_the_split_operation() -> None:
    from pt.pass_common import PROMPTS_DIR

    text = (PROMPTS_DIR / "pass_mechanism_targeted_repair.yaml").read_text()
    assert "`stage_splits`" in text
    assert "Do not delete, merge, split or reorder" not in text



# --- Composition rules are part of the repair's response contract -------------


def _capture_response_model(monkeypatch, trace, inventory, critique):
    captured = {}

    def fake_llm(prompt, response_model, **kwargs):
        captured["model"] = response_model
        captured["kwargs"] = kwargs
        return response_model.model_validate(
            _valid_repair(trace, inventory).model_dump(mode="json")
        )

    monkeypatch.setattr(targeted, "call_llm", fake_llm)
    targeted.run_targeted_mechanism_repair(
        trace, inventory, critique, _extraction(), _space(),
        model=None, trace_id="t", num_retries=1,
    )
    return captured


def test_a_broken_composition_rule_is_a_validation_error_the_client_can_return(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Romania r3/r4/r6/r8/r9 broke a rule the schema cannot see; with this the
    shared client's validation retry hands the exact rule text back to the model."""

    from pydantic import ValidationError

    trace, critique, inventory = _mixed_case()
    captured = _capture_response_model(monkeypatch, trace, inventory, critique)
    assert captured["kwargs"]["num_retries"] == 1
    skipped = _valid_repair(trace, inventory, edge_revisions=[])
    with pytest.raises(ValidationError, match="leaves frozen defects unresolved"):
        captured["model"].model_validate(skipped.model_dump(mode="json"))


def test_route_blocks_with_lineage_when_repair_retries_are_exhausted(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from pt.llm import LLMError

    def exhausted(*_a, **_k):
        raise LLMError("LLM structured call failed: targeted repair leaves frozen defects unresolved")

    monkeypatch.setattr(targeted, "call_llm", exhausted)
    trace, critique, _inventory = _mixed_case()
    monkeypatch.setattr(bounded, "run_mechanism_critic", lambda *a, **k: critique)
    with pytest.raises(MechanismAuditBlockedError, match="leaves frozen defects unresolved"):
        bounded.run_bounded_mechanism_audit_route(
            trace, _extraction(), _space(),
            None, None, None,  # type: ignore[arg-type]
            analyst_model=None, audit_model="audit-model",
            trace_id="route", output_dir=str(tmp_path),
        )
    assert (tmp_path / "mechanism_defect_inventory.json").is_file()


def test_discovery_audit_gets_one_validation_correction_then_blocks(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """Plan 050 Romania normal run: the discovery audit cited an unknown evidence
    ID and the run crashed. It now gets the rule text back once, then blocks."""

    seen = {}

    def invalid_critic(*_a, **kwargs):
        seen["validation_repair_attempts"] = kwargs["validation_repair_attempts"]
        raise ValueError(
            "mechanism stage judgment s6 cites unknown IDs: "
            "evidence=['c06_evi_fsn_army_support'], predictions=[]"
        )

    monkeypatch.setattr(bounded, "run_mechanism_critic", invalid_critic)
    trace, _critique_, _inventory = _mixed_case()
    with pytest.raises(MechanismAuditBlockedError, match="no valid critique.*cites unknown IDs"):
        bounded.run_bounded_mechanism_audit_route(
            trace, _extraction(), _space(),
            None, None, None,  # type: ignore[arg-type]
            analyst_model=None, audit_model="audit-model",
            trace_id="route", output_dir=str(tmp_path),
        )
    assert seen["validation_repair_attempts"] == 1


def _verifier_response_model(monkeypatch, repaired, inventory, candidate):
    import pt.pass_mechanism_repair_verify as verify

    captured = {}

    def fake_llm(prompt, response_model, **kwargs):
        captured["prompt"] = prompt
        captured["model"] = response_model
        complete = _complete_verification(repaired, inventory)
        return response_model.model_validate(
            {
                "defect_judgments": [j.model_dump(mode="json") for j in complete.defect_judgments],
                "protected_stage_judgments": [
                    j.model_dump(mode="json") for j in complete.protected_stage_judgments
                ],
                "overall_assessment": complete.overall_assessment,
            }
        )

    monkeypatch.setattr(verify, "call_llm", fake_llm)
    verify.run_mechanism_repair_verifier(
        repaired, inventory, _extraction(), _space(), model=None, trace_id="v", candidate=candidate
    )
    return captured


def test_accepting_verifier_must_cite_every_added_or_changed_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Plan 050 Romania normal run: the verifier accepted but did not cite an
    inserted edge, so the published-record gate refused the run afterwards.
    The omission is now a validation error the verifier sees and can correct."""

    from pydantic import ValidationError

    trace, critique, inventory = _mixed_case()
    repaired = _apply(trace, critique, inventory, _valid_repair(trace, inventory))
    captured = _verifier_response_model(monkeypatch, repaired, inventory, trace)
    assert '"edge_mobilise"' in captured["prompt"]
    assert '"s_mobilise"' in captured["prompt"]
    assert "edge:edge_mobilise" not in captured["prompt"]

    complete = _complete_verification(repaired, inventory)
    payload = {
        "defect_judgments": [j.model_dump(mode="json") for j in complete.defect_judgments],
        "protected_stage_judgments": [
            j.model_dump(mode="json") for j in complete.protected_stage_judgments
        ],
        "overall_assessment": complete.overall_assessment,
    }
    for judgment in payload["defect_judgments"]:
        judgment["satisfied_by_edge_ids"] = [
            e for e in judgment["satisfied_by_edge_ids"] if e != "edge_mobilise"
        ]
    with pytest.raises(ValidationError, match=r"not cited: stage IDs \[\], edge IDs \['edge_mobilise'\]"):
        captured["model"].model_validate(payload)
    # A blocking verdict needs no coverage: nothing is published.
    payload["defect_judgments"][0]["disposition"] = "unresolved"
    captured["model"].model_validate(payload)
