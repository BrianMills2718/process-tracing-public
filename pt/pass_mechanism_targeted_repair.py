"""Targeted repair of exactly the frozen mechanism defects (Plan 050 Slice A).

Plan 046's bounded audit discovers defects once and freezes them, but its one
repair used to regenerate the whole mechanism from scratch. Every stage the
audit had accepted was then at the mercy of a fresh generation. This pass asks
the model only for operations on the frozen defects: revise a flagged stage,
revise a flagged transition, insert a missing stage, or insert a missing
transition. Code composes the repaired trace by carrying every other stage and
edge forward unchanged, and rejects a response that touches anything else.

The one field code may change on an untouched stage is ``sequence_index``: an
inserted stage takes a position in the order, so indexes are renumbered
1..N without changing the relative order of existing stages. Protected-stage
content (label, description, evidence, predictions) never changes.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from llm_client import render_prompt
from pydantic import create_model, model_validator

from pt.llm import call_llm
from pt.pass_common import PROMPTS_DIR, optional_model_kwargs
from pt.pass_mechanism import require_mechanism_trace_integrity
from pt.pass_mechanism_audit import _ALLOWED_FINAL_STATUSES, mechanism_trace_sha256
from pt.pass_mechanism_patch import _relevant_evidence, _relevant_hypotheses
from pt.pass_mechanism_repair_verify import (
    FrozenMechanismDefect,
    FrozenMechanismDefectInventory,
    inventory_sha256,
)
from pt.schemas import (
    ExtractionResult,
    HypothesisSpace,
    MechanismCritique,
    MechanismEdgeAssessment,
    MechanismEdgeStatus,
    MechanismStage,
    MechanismTraceResult,
    TargetedEdgeRevision,
    TargetedMechanismRepair,
    TargetedRepairOperation,
    TargetedStageContent,
    TargetedStageInsertion,
    TargetedStageSplit,
    TargetedStageRevision,
    TargetedTransitionInsertion,
)

__all__ = [
    "INSERTED_EDGE_STATUSES",
    "TargetedEdgeRevision",
    "TargetedMechanismRepair",
    "TargetedRepairOperation",
    "TargetedStageContent",
    "TargetedStageInsertion",
    "TargetedStageSplit",
    "TargetedStageRevision",
    "TargetedTransitionInsertion",
    "apply_targeted_mechanism_repair",
    "run_targeted_mechanism_repair",
    "targeted_repair_evidence_ids",
]

# A targeted repair can record an observed ordering or name a missing link, but
# it cannot introduce a new causal claim: nothing downstream re-audits inserted
# edges open-world, so a causal status here would be unreviewed.
INSERTED_EDGE_STATUSES: frozenset[MechanismEdgeStatus] = frozenset(
    {"observed_sequence", "unresolved_link"}
)


def _allowed_operations(
    defect: FrozenMechanismDefect,
    stage_ids: set[str],
    edge_ids: set[str],
) -> set[str]:
    """Operation kinds that may resolve one defect."""

    if defect.kind == "stage_revision":
        return {"stage_revision", "stage_split"}
    if defect.kind == "edge_revision":
        return {"edge_revision"}
    if defect.kind == "omission":
        if defect.target_type == "stage":
            return {"stage_insertion"}
        return {"transition_insertion", "stage_insertion"}
    # constraint: revise the named object when it exists, otherwise insert it.
    if defect.target_type == "stage":
        if defect.target_id in stage_ids:
            return {"stage_revision", "stage_split"}
        return {"stage_insertion"}
    if defect.target_id in edge_ids:
        return {"edge_revision"}
    return {"transition_insertion", "stage_insertion"}


def apply_targeted_mechanism_repair(
    trace: MechanismTraceResult,
    inventory: FrozenMechanismDefectInventory,
    critique: MechanismCritique,
    repair: TargetedMechanismRepair,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    *,
    permitted_evidence_ids: set[str] | None = None,
) -> MechanismTraceResult:
    """Compose the repaired trace, rejecting any change outside the frozen defects."""

    if repair.base_mechanism_trace_sha256 != mechanism_trace_sha256(trace):
        raise ValueError("targeted repair is stale for the base trace")
    if inventory.base_mechanism_trace_sha256 != mechanism_trace_sha256(trace):
        raise ValueError("defect inventory is not bound to the base trace")
    if repair.inventory_sha256 != inventory_sha256(inventory):
        raise ValueError("targeted repair is stale for the defect inventory")

    stage_by_id = {stage.stage_id: stage for stage in trace.stages}
    edge_by_id = {edge.edge_id: edge for edge in trace.edges}
    defect_by_id = {defect.defect_id: defect for defect in inventory.defects}
    recommended_status = {
        judgment.edge_id: judgment.recommended_status
        for judgment in critique.edge_judgments
    }

    # --- coverage: every frozen defect resolved exactly once, by a compatible operation
    covered: dict[str, str] = {}
    operations: list[tuple[str, TargetedRepairOperation]] = (
        [("stage_revision", item) for item in repair.stage_revisions]
        + [("edge_revision", item) for item in repair.edge_revisions]
        + [("stage_insertion", item) for item in repair.stage_insertions]
        + [("stage_split", item) for item in repair.stage_splits]
        + [("transition_insertion", item) for item in repair.transition_insertions]
    )
    for kind, operation in operations:
        for defect_id in operation.defect_ids:
            defect = defect_by_id.get(defect_id)
            if defect is None:
                raise ValueError(f"targeted repair cites unknown defect {defect_id}")
            if defect_id in covered:
                raise ValueError(f"targeted repair resolves defect {defect_id} twice")
            if kind not in _allowed_operations(defect, set(stage_by_id), set(edge_by_id)):
                raise ValueError(
                    f"defect {defect_id} ({defect.kind} on {defect.target_type} "
                    f"{defect.target_id}) cannot be resolved by a {kind}"
                )
            covered[defect_id] = kind
    missing = sorted(set(defect_by_id) - set(covered))
    if missing:
        raise ValueError(f"targeted repair leaves frozen defects unresolved: {missing}")

    # --- revisions stay on their own target and never strengthen a transition
    revised_stages: dict[str, MechanismStage] = {}
    for revision in repair.stage_revisions:
        stage_id = revision.stage.stage_id
        if stage_id not in stage_by_id:
            raise ValueError(f"stage revision targets unknown stage {stage_id}")
        if stage_id in revised_stages:
            raise ValueError(f"stage {stage_id} is revised twice")
        if any(defect_by_id[d].target_id != stage_id for d in revision.defect_ids):
            raise ValueError(f"stage revision of {stage_id} cites a defect on another object")
        revised_stages[stage_id] = revision.stage.at(stage_by_id[stage_id].sequence_index)
    revised_edges: dict[str, MechanismEdgeAssessment] = {}
    for edge_revision in repair.edge_revisions:
        edge = edge_revision.edge
        original = edge_by_id.get(edge.edge_id)
        if original is None:
            raise ValueError(f"edge revision targets unknown edge {edge.edge_id}")
        if edge.edge_id in revised_edges:
            raise ValueError(f"edge {edge.edge_id} is revised twice")
        if any(defect_by_id[d].target_id != edge.edge_id for d in edge_revision.defect_ids):
            raise ValueError(f"edge revision of {edge.edge_id} cites a defect on another object")
        if (edge.source_stage_id, edge.target_stage_id) != (
            original.source_stage_id,
            original.target_stage_id,
        ):
            raise ValueError(f"edge revision of {edge.edge_id} moves its endpoints")
        if edge.status not in _ALLOWED_FINAL_STATUSES[original.status]:
            raise ValueError(
                f"edge revision cannot strengthen {edge.edge_id} from "
                f"{original.status} to {edge.status}"
            )
        ceiling = recommended_status.get(edge.edge_id)
        if ceiling is not None and edge.status not in _ALLOWED_FINAL_STATUSES[ceiling]:
            raise ValueError(
                f"edge revision of {edge.edge_id} exceeds the audit's recommended "
                f"status {ceiling}"
            )
        revised_edges[edge.edge_id] = edge

    # --- splits: the first part keeps the stage ID, later parts are new stages
    taken_stage_ids = set(stage_by_id)
    taken_edge_ids = set(edge_by_id)
    inserted_edges: list[MechanismEdgeAssessment] = []
    split_parts: dict[str, list[MechanismStage]] = {}
    for split in repair.stage_splits:
        stage_id = split.stage_id
        if stage_id not in stage_by_id:
            raise ValueError(f"stage split targets unknown stage {stage_id}")
        if stage_id in split_parts or stage_id in revised_stages:
            raise ValueError(f"stage {stage_id} is changed twice")
        if any(defect_by_id[d].target_id != stage_id for d in split.defect_ids):
            raise ValueError(f"stage split of {stage_id} cites a defect on another object")
        if split.parts[0].stage_id != stage_id:
            raise ValueError(f"the first part of split {stage_id} must keep its stage ID")
        parts = [part.at(stage_by_id[stage_id].sequence_index) for part in split.parts]
        for part in parts[1:]:
            if part.stage_id in taken_stage_ids:
                raise ValueError(f"split part reuses stage ID {part.stage_id}")
            taken_stage_ids.add(part.stage_id)
        part_ids = [part.stage_id for part in parts]
        consecutive = set(zip(part_ids, part_ids[1:]))
        supplied = [(edge.source_stage_id, edge.target_stage_id) for edge in split.edges]
        if sorted(supplied) != sorted(consecutive):
            raise ValueError(
                f"split of {stage_id} must connect each consecutive pair of parts "
                f"exactly once: expected {sorted(consecutive)}, got {sorted(supplied)}"
            )
        inserted_edges.extend(split.edges)
        split_parts[stage_id] = parts
    # Transitions out of a split stage leave from its last part.
    moved_source = {stage_id: parts[-1].stage_id for stage_id, parts in split_parts.items()}

    def _carried(edge: MechanismEdgeAssessment) -> MechanismEdgeAssessment:
        if edge.source_stage_id in moved_source:
            return edge.model_copy(
                update={"source_stage_id": moved_source[edge.source_stage_id]}
            )
        return edge

    # --- insertions use fresh IDs and cite the evidence their defects named
    inserted_after: dict[str | None, list[MechanismStage]] = {}
    inserted_ids = {insertion.stage.stage_id for insertion in repair.stage_insertions}
    split_part_ids = {
        part.stage_id for parts in split_parts.values() for part in parts[1:]
    }
    for insertion in repair.stage_insertions:
        # Provisional position; the final order is renumbered below.
        stage = insertion.stage.at(len(trace.stages) + 1)
        if stage.stage_id in taken_stage_ids:
            raise ValueError(f"inserted stage reuses stage ID {stage.stage_id}")
        anchor = insertion.insert_after_stage_id
        # An anchor may be an existing stage or another stage inserted by this
        # same repair (two consecutive missing stages); checked after the loop.
        if (
            anchor is not None
            and anchor not in stage_by_id
            and anchor not in inserted_ids
            and anchor not in split_part_ids
        ):
            raise ValueError(f"inserted stage {stage.stage_id} follows unknown stage {anchor}")
        taken_stage_ids.add(stage.stage_id)
        inserted_after.setdefault(anchor, []).append(stage)
        cited = set(stage.evidence_ids) | {
            evidence_id for edge in insertion.edges for evidence_id in edge.evidence_ids
        }
        for edge in insertion.edges:
            if stage.stage_id not in {edge.source_stage_id, edge.target_stage_id}:
                raise ValueError(
                    f"edge {edge.edge_id} supplied with inserted stage {stage.stage_id} "
                    "does not touch it"
                )
            inserted_edges.append(_carried(edge))
        _require_defect_evidence(insertion.defect_ids, defect_by_id, cited)
    for transition in repair.transition_insertions:
        inserted_edges.append(_carried(transition.edge))
        _require_defect_evidence(
            transition.defect_ids, defect_by_id, set(transition.edge.evidence_ids)
        )
    pairs = {
        (edge.source_stage_id, edge.target_stage_id)
        for edge in (_carried(edge) for edge in trace.edges)
    }
    for edge in inserted_edges:
        if edge.edge_id in taken_edge_ids:
            raise ValueError(f"inserted edge reuses edge ID {edge.edge_id}")
        if edge.source_stage_id not in taken_stage_ids or edge.target_stage_id not in taken_stage_ids:
            raise ValueError(f"inserted edge {edge.edge_id} has an unknown endpoint")
        if (edge.source_stage_id, edge.target_stage_id) in pairs:
            raise ValueError(f"inserted edge {edge.edge_id} duplicates a transition")
        if edge.status not in INSERTED_EDGE_STATUSES:
            raise ValueError(
                f"inserted edge {edge.edge_id} has status {edge.status}; a targeted "
                "repair can record only observed_sequence or unresolved_link"
            )
        taken_edge_ids.add(edge.edge_id)
        pairs.add((edge.source_stage_id, edge.target_stage_id))

    if permitted_evidence_ids is not None:
        used = {
            evidence_id
            for stage in [
                *revised_stages.values(),
                *(s for group in inserted_after.values() for s in group),
                *(s for parts in split_parts.values() for s in parts),
            ]
            for evidence_id in stage.evidence_ids
        } | {
            evidence_id
            for edge in [*revised_edges.values(), *inserted_edges]
            for evidence_id in edge.evidence_ids
        }
        unsupplied = sorted(used - permitted_evidence_ids)
        if unsupplied:
            raise ValueError(
                f"targeted repair cites evidence it was not shown: {unsupplied}"
            )

    # --- compose: carry everything else forward, then renumber the order
    ordered: list[MechanismStage] = []

    def _place_inserted_after(anchor: str | None) -> None:
        for inserted in inserted_after.get(anchor, []):
            ordered.append(inserted)
            _place_inserted_after(inserted.stage_id)

    _place_inserted_after(None)
    for stage in sorted(trace.stages, key=lambda item: item.sequence_index):
        if stage.stage_id in split_parts:
            ordered.append(split_parts[stage.stage_id][0])
            for part in split_parts[stage.stage_id][1:]:
                ordered.append(part)
                _place_inserted_after(part.stage_id)
        else:
            ordered.append(revised_stages.get(stage.stage_id, stage))
        # Stages inserted after a split stage follow its last part.
        _place_inserted_after(stage.stage_id)
    placed = {stage.stage_id for stage in ordered}
    unplaced = sorted(inserted_ids - placed)
    if unplaced:
        raise ValueError(
            f"inserted stages {unplaced} anchor on each other in a cycle and "
            "never reach an existing stage"
        )
    stages = [
        stage.model_copy(update={"sequence_index": index}, deep=True)
        for index, stage in enumerate(ordered, start=1)
    ]
    edges = [
        _carried(revised_edges.get(edge.edge_id, edge)).model_copy(deep=True)
        for edge in trace.edges
    ] + [edge.model_copy(deep=True) for edge in inserted_edges]
    repaired = MechanismTraceResult(
        stages=stages,
        edges=edges,
        established_summary=repair.established_summary,
        unresolved_summary=repair.unresolved_summary,
    )

    # --- envelope: untouched objects are byte-identical apart from their position
    repaired_stage_by_id = {stage.stage_id: stage for stage in repaired.stages}
    for stage in trace.stages:
        if stage.stage_id in revised_stages or stage.stage_id in split_parts:
            continue
        before = stage.model_dump(mode="json", exclude={"sequence_index"})
        after = repaired_stage_by_id[stage.stage_id].model_dump(
            mode="json", exclude={"sequence_index"}
        )
        if before != after:  # pragma: no cover - composition guarantees this
            raise ValueError(f"targeted repair changed untouched stage {stage.stage_id}")
    repaired_edge_by_id = {edge.edge_id: edge for edge in repaired.edges}
    for edge in trace.edges:
        if edge.edge_id not in revised_edges and _carried(edge) != repaired_edge_by_id[edge.edge_id]:
            raise ValueError(  # pragma: no cover - composition guarantees this
                f"targeted repair changed untouched edge {edge.edge_id}"
            )
    require_mechanism_trace_integrity(repaired, extraction, hypothesis_space)
    return repaired


def _require_defect_evidence(
    defect_ids: list[str],
    defect_by_id: dict[str, FrozenMechanismDefect],
    cited: set[str],
) -> None:
    for defect_id in defect_ids:
        absent = sorted(set(defect_by_id[defect_id].evidence_ids) - cited)
        if absent:
            raise ValueError(
                f"insertion for defect {defect_id} drops the evidence that defect "
                f"names: {absent}"
            )


def targeted_repair_evidence_ids(
    trace: MechanismTraceResult,
    inventory: FrozenMechanismDefectInventory,
) -> set[str]:
    """Evidence the repair model is shown: the defects' and their targets' citations."""

    stage_by_id = {stage.stage_id: stage for stage in trace.stages}
    edge_by_id = {edge.edge_id: edge for edge in trace.edges}
    evidence_ids: set[str] = set()
    for defect in inventory.defects:
        evidence_ids.update(defect.evidence_ids)
        if defect.target_type == "stage" and defect.target_id in stage_by_id:
            evidence_ids.update(stage_by_id[defect.target_id].evidence_ids)
        if defect.target_type == "transition" and defect.target_id in edge_by_id:
            edge = edge_by_id[defect.target_id]
            evidence_ids.update(edge.evidence_ids)
            for stage_id in (edge.source_stage_id, edge.target_stage_id):
                evidence_ids.update(stage_by_id[stage_id].evidence_ids)
    return evidence_ids


def run_targeted_mechanism_repair(
    trace: MechanismTraceResult,
    inventory: FrozenMechanismDefectInventory,
    critique: MechanismCritique,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    *,
    model: str | None,
    trace_id: str,
    source_scope_context: str | None = None,
    num_retries: int | None = None,
) -> tuple[MechanismTraceResult, TargetedMechanismRepair]:
    """One model call that returns operations for exactly the frozen defects."""

    if not inventory.defects:
        raise ValueError("targeted mechanism repair requires at least one frozen defect")
    base_hash = mechanism_trace_sha256(trace)
    frozen_hash = inventory_sha256(inventory)
    evidence_ids = targeted_repair_evidence_ids(trace, inventory)
    hypothesis_ids = {
        hypothesis_id for stage in trace.stages for hypothesis_id in stage.hypothesis_ids
    } | {hypothesis_id for edge in trace.edges for hypothesis_id in edge.hypothesis_ids}
    messages = render_prompt(
        PROMPTS_DIR / "pass_mechanism_targeted_repair.yaml",
        research_question=hypothesis_space.research_question,
        base_mechanism_trace_sha256=base_hash,
        inventory_sha256=frozen_hash,
        defects_json=json.dumps(
            [defect.model_dump(mode="json") for defect in inventory.defects], indent=2
        ),
        mechanism_trace_json=trace.model_dump_json(indent=2),
        evidence_json=json.dumps(
            _relevant_evidence(extraction, evidence_ids=evidence_ids), indent=2
        ),
        hypotheses_json=json.dumps(
            _relevant_hypotheses(hypothesis_space, hypothesis_ids=hypothesis_ids),
            indent=2,
        ),
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
    )
    class _ComposingRepair(TargetedMechanismRepair):
        # The composition rules are part of the response contract, so a broken
        # rule is a validation error: the shared client returns its exact text
        # to the model within the same bounded retry budget as a schema error.
        @model_validator(mode="after")
        def _composes(self) -> "_ComposingRepair":
            apply_targeted_mechanism_repair(
                trace,
                inventory,
                critique,
                TargetedMechanismRepair.model_validate(self.model_dump()),
                extraction,
                hypothesis_space,
                permitted_evidence_ids=evidence_ids,
            )
            return self

    response_model = create_model(
        "TargetedMechanismRepairResponse",
        __base__=_ComposingRepair,
        base_mechanism_trace_sha256=(Literal[base_hash], ...),
        inventory_sha256=(Literal[frozen_hash], ...),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if isinstance(num_retries, bool) or num_retries < 0:
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    raw = call_llm(
        messages[0]["content"],
        response_model,
        task="process_tracing.mechanism_targeted_repair",
        trace_id=trace_id,
        **kwargs,
    )
    repair = TargetedMechanismRepair.model_validate(raw.model_dump())
    repaired = apply_targeted_mechanism_repair(
        trace,
        inventory,
        critique,
        repair,
        extraction,
        hypothesis_space,
        permitted_evidence_ids=evidence_ids,
    )
    return repaired, repair
