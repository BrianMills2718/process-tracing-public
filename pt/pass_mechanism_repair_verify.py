"""Closed-world verification for one bounded mechanism repair.

This module deliberately separates defect discovery from repair verification.
The discovery critic may inspect the whole candidate and create a frozen defect
inventory. The verifier may only decide whether that exact inventory was
resolved and whether previously accepted stage content survived the repair.
It is not allowed to discover new defects.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from llm_client import render_prompt
from pydantic import BaseModel, ConfigDict, Field, model_validator

from pt.llm import call_llm
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs
from pt.pass_mechanism_audit import (
    changed_mechanism_object_ids,
    mechanism_trace_sha256,
    unjudged_bounded_repair_objects,
)
from pt.schemas import (
    DefectKind,
    ExtractionResult,
    FrozenMechanismDefect,
    FrozenMechanismDefectInventory,
    FrozenProtectedStage,
    HypothesisSpace,
    MechanismCritique,
    MechanismDefectVerification,
    MechanismProtectedStageVerification,
    MechanismRepairContext,
    MechanismRepairVerification,
    MechanismTraceResult,
    PreservationDisposition,
    VerificationDisposition,
)

__all__ = [
    "DefectKind",
    "FrozenMechanismDefect",
    "FrozenMechanismDefectInventory",
    "FrozenProtectedStage",
    "MechanismDefectVerification",
    "MechanismProtectedStageVerification",
    "MechanismRepairVerification",
    "MechanismRepairVerificationResponse",
    "PreservationDisposition",
    "VerificationDisposition",
    "freeze_mechanism_defects",
    "inventory_sha256",
    "require_mechanism_repair_verification_integrity",
    "run_mechanism_repair_verifier",
]


def _canonical_sha256(value: object) -> str:
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class MechanismRepairVerificationResponse(BaseModel):
    """Model-owned judgments only; runtime binds identity and terminal status."""

    model_config = ConfigDict(extra="forbid")

    defect_judgments: list[MechanismDefectVerification]
    protected_stage_judgments: list[MechanismProtectedStageVerification]
    overall_assessment: str = Field(min_length=12)


def freeze_mechanism_defects(
    candidate: MechanismTraceResult,
    critique: MechanismCritique,
    repair_context: MechanismRepairContext | None = None,
) -> FrozenMechanismDefectInventory:
    """Freeze the first critic's complete correction scope into one inventory."""

    if critique.mechanism_trace_sha256 != mechanism_trace_sha256(candidate):
        raise ValueError("mechanism critique is not bound to the candidate being frozen")

    repair_context = repair_context or MechanismRepairContext(constraints=[])
    constraint_by_id = {
        constraint.constraint_id: constraint for constraint in repair_context.constraints
    }
    stage_by_id = {stage.stage_id: stage for stage in candidate.stages}
    edge_by_id = {edge.edge_id: edge for edge in candidate.edges}
    defects: list[FrozenMechanismDefect] = []

    def add_defect(payload: dict[str, Any]) -> None:
        body = dict(payload)
        defect_id = f"md_{_canonical_sha256(body)[:24]}"
        defects.append(FrozenMechanismDefect(defect_id=defect_id, **body))

    material_stage_ids: set[str] = set()
    for stage_judgment in critique.stage_judgments:
        if stage_judgment.disposition != "material_revision_required":
            continue
        material_stage_ids.add(stage_judgment.stage_id)
        stage = stage_by_id[stage_judgment.stage_id]
        add_defect(
            {
                "kind": "stage_revision",
                "source_ref": f"stage:{stage_judgment.stage_id}",
                "target_type": "stage",
                "target_id": stage_judgment.stage_id,
                "requirement": stage_judgment.recommendation,
                "reasoning": stage_judgment.reasoning,
                "evidence_ids": stage_judgment.evidence_ids,
                "prediction_ids": stage_judgment.prediction_ids,
                "missing_test": stage_judgment.missing_test,
                "target_snapshot": stage.model_dump(mode="json"),
            }
        )

    for edge_judgment in critique.edge_judgments:
        if edge_judgment.disposition != "weaken":
            continue
        edge = edge_by_id[edge_judgment.edge_id]
        replacement = edge_judgment.replacement_reasoning or edge_judgment.reasoning
        add_defect(
            {
                "kind": "edge_revision",
                "source_ref": f"edge:{edge_judgment.edge_id}",
                "target_type": "transition",
                "target_id": edge_judgment.edge_id,
                "requirement": (
                    f"Represent this transition no stronger than {edge_judgment.recommended_status}; "
                    f"publication reasoning must remain evidence-bounded: {replacement}"
                ),
                "reasoning": edge_judgment.reasoning,
                "evidence_ids": list(edge.evidence_ids),
                "prediction_ids": [],
                "missing_test": edge_judgment.missing_test,
                "target_snapshot": edge.model_dump(mode="json"),
            }
        )

    for finding in critique.omission_findings:
        if finding.severity != "material":
            continue
        add_defect(
            {
                "kind": "omission",
                "source_ref": f"omission:{finding.finding_id}",
                "target_type": finding.target_type,
                "target_id": finding.finding_id,
                "requirement": finding.recommendation,
                "reasoning": finding.description,
                "evidence_ids": finding.evidence_ids,
                "prediction_ids": finding.prediction_ids,
                "missing_test": finding.missing_test,
                "target_snapshot": {},
            }
        )

    for constraint_judgment in critique.repair_constraint_judgments:
        if constraint_judgment.disposition != "unsatisfied":
            continue
        source = constraint_by_id.get(constraint_judgment.constraint_id)
        if source is None:
            raise ValueError(
                "unsatisfied mechanism constraint cannot be frozen without its exact source constraint"
            )
        add_defect(
            {
                "kind": "constraint",
                "source_ref": f"constraint:{constraint_judgment.constraint_id}",
                "target_type": source.target_kind,
                "target_id": source.target_id,
                "requirement": source.required_action,
                "reasoning": constraint_judgment.reasoning,
                "evidence_ids": source.evidence_ids,
                "prediction_ids": source.prediction_ids,
                "missing_test": source.missing_test,
                "target_snapshot": source.model_dump(mode="json"),
            }
        )

    protected_stages = []
    for protected_judgment in critique.stage_judgments:
        if protected_judgment.stage_id in material_stage_ids or protected_judgment.disposition != "accepted":
            continue
        stage = stage_by_id[protected_judgment.stage_id]
        protected_stages.append(
            FrozenProtectedStage(
                source_stage_id=stage.stage_id,
                stage_sha256=_canonical_sha256(stage.model_dump(mode="json")),
                label=stage.label,
                description=stage.description,
                evidence_ids=list(stage.evidence_ids),
                prediction_ids=list(stage.prediction_ids),
            )
        )

    return FrozenMechanismDefectInventory(
        base_mechanism_trace_sha256=mechanism_trace_sha256(candidate),
        source_critique_sha256=_canonical_sha256(critique.model_dump(mode="json")),
        defects=defects,
        protected_stages=protected_stages,
    )


def inventory_sha256(inventory: FrozenMechanismDefectInventory) -> str:
    return _canonical_sha256(inventory.model_dump(mode="json"))


def require_mechanism_repair_verification_integrity(
    verification: MechanismRepairVerification,
    inventory: FrozenMechanismDefectInventory,
    repaired: MechanismTraceResult,
) -> MechanismRepairVerification:
    """Enforce closed-world coverage and terminal acceptance deterministically."""

    expected_inventory_hash = inventory_sha256(inventory)
    if verification.inventory_sha256 != expected_inventory_hash:
        raise ValueError("mechanism repair verification is bound to the wrong defect inventory")
    if verification.repaired_mechanism_trace_sha256 != mechanism_trace_sha256(repaired):
        raise ValueError("mechanism repair verification is stale for the repaired trace")

    expected_defects = [item.defect_id for item in inventory.defects]
    actual_defects = [item.defect_id for item in verification.defect_judgments]
    if actual_defects != expected_defects:
        raise ValueError(
            "closed-world verification must review each frozen defect exactly once and may not add defects"
        )

    expected_stages = [item.source_stage_id for item in inventory.protected_stages]
    actual_stages = [item.source_stage_id for item in verification.protected_stage_judgments]
    if actual_stages != expected_stages:
        raise ValueError(
            "closed-world verification must review each protected stage exactly once"
        )

    repaired_stage_ids = {item.stage_id for item in repaired.stages}
    repaired_edge_ids = {item.edge_id for item in repaired.edges}
    for defect_judgment in verification.defect_judgments:
        if set(defect_judgment.satisfied_by_stage_ids) - repaired_stage_ids:
            raise ValueError(f"verification {defect_judgment.defect_id} cites unknown repaired stages")
        if set(defect_judgment.satisfied_by_edge_ids) - repaired_edge_ids:
            raise ValueError(f"verification {defect_judgment.defect_id} cites unknown repaired edges")
    for protected_verification in verification.protected_stage_judgments:
        if set(protected_verification.preserved_by_stage_ids) - repaired_stage_ids:
            raise ValueError(
                f"protected-stage verification {protected_verification.source_stage_id} cites unknown repaired stages"
            )

    has_failure = any(
        item.disposition == "unresolved" for item in verification.defect_judgments
    ) or any(
        item.disposition == "regressed"
        for item in verification.protected_stage_judgments
    )
    expected_status = "blocked" if has_failure else "accepted"
    if verification.status != expected_status:
        raise ValueError(
            f"mechanism repair verification status must be {expected_status} from its judgments"
        )
    return verification


def _relevant_verification_context(
    inventory: FrozenMechanismDefectInventory,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    evidence_ids = {
        evidence_id
        for defect in inventory.defects
        for evidence_id in defect.evidence_ids
    }
    evidence_ids.update(
        evidence_id
        for stage in inventory.protected_stages
        for evidence_id in stage.evidence_ids
    )
    prediction_ids = {
        prediction_id
        for defect in inventory.defects
        for prediction_id in defect.prediction_ids
    }
    prediction_ids.update(
        prediction_id
        for stage in inventory.protected_stages
        for prediction_id in stage.prediction_ids
    )
    evidence = [
        item.model_dump(mode="json")
        for item in extraction.evidence
        if item.id in evidence_ids
    ]
    predictions = [
        prediction.model_dump(mode="json")
        | {"hypothesis_id": hypothesis.id}
        for hypothesis in hypothesis_space.hypotheses
        for prediction in hypothesis.observable_predictions
        if prediction.id in prediction_ids
    ]
    return evidence, predictions


def _ids_by_kind(objects: list[str]) -> dict[str, list[str]]:
    """Split ``stage:<id>``/``edge:<id>`` labels into plain ID lists for the model."""

    return {
        "stage_ids": [item.split(":", 1)[1] for item in objects if item.startswith("stage:")],
        "edge_ids": [item.split(":", 1)[1] for item in objects if item.startswith("edge:")],
    }


def run_mechanism_repair_verifier(
    repaired: MechanismTraceResult,
    inventory: FrozenMechanismDefectInventory,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    *,
    model: str | None = None,
    trace_id: str | None = None,
    num_retries: int | None = None,
    candidate: MechanismTraceResult | None = None,
) -> MechanismRepairVerification:
    """Verify one repair against the frozen inventory without rediscovering defects.

    With ``candidate`` (the discovery-audited trace), the prompt lists every
    stage and edge the repair added or changed, and an accepting response must
    cite each in a resolved defect or preserved protected stage. A response that
    leaves one unjudged is a validation error, returned to the model within the
    call's retries; published mechanism content must carry a judgment
    (PT-CONTRACT-005).
    """

    evidence, predictions = _relevant_verification_context(
        inventory,
        extraction,
        hypothesis_space,
    )
    repaired_hash = mechanism_trace_sha256(repaired)
    inv_hash = inventory_sha256(inventory)
    prompt = render_prompt(
        PROMPTS_DIR / "pass_mechanism_repair_verify.yaml",
        inventory_json=inventory.model_dump_json(indent=2),
        repaired_mechanism_trace_json=repaired.model_dump_json(indent=2),
        relevant_evidence_json=json.dumps(evidence, indent=2),
        relevant_predictions_json=json.dumps(predictions, indent=2),
        inventory_sha256=inv_hash,
        repaired_mechanism_trace_sha256=repaired_hash,
        changed_objects_json=json.dumps(
            _ids_by_kind(changed_mechanism_object_ids(candidate, repaired))
            if candidate
            else {"stage_ids": [], "edge_ids": []},
            indent=2,
        ),
    )[0]["content"]
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if isinstance(num_retries, bool) or not isinstance(num_retries, int) or num_retries < 0:
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    response_model: type[MechanismRepairVerificationResponse] = (
        MechanismRepairVerificationResponse
    )
    if candidate is not None:
        audited_candidate = candidate

        class _CoveringVerification(MechanismRepairVerificationResponse):
            @model_validator(mode="after")
            def _judges_every_change(self) -> "_CoveringVerification":
                accepting = all(
                    item.disposition == "resolved" for item in self.defect_judgments
                ) and all(
                    item.disposition == "preserved"
                    for item in self.protected_stage_judgments
                )
                if accepting:
                    unjudged = unjudged_bounded_repair_objects(
                        audited_candidate,
                        repaired,
                        self.defect_judgments,
                        self.protected_stage_judgments,
                    )
                    if unjudged:
                        missing = _ids_by_kind(unjudged)
                        raise ValueError(
                            "every added or changed object must be cited, by its "
                            "plain ID, in the satisfied_by_stage_ids or "
                            "satisfied_by_edge_ids of the resolved defect it "
                            "serves (or preserved_by_stage_ids); not cited: "
                            f"stage IDs {missing['stage_ids']}, "
                            f"edge IDs {missing['edge_ids']}"
                        )
                return self

        response_model = _CoveringVerification
    raw = call_llm(
        prompt,
        response_model,
        task="process_tracing.mechanism_repair_verify",
        trace_id=default_trace_id(trace_id),
        **kwargs,
    )
    response = MechanismRepairVerificationResponse.model_validate(raw.model_dump())
    has_failure = any(
        item.disposition == "unresolved" for item in response.defect_judgments
    ) or any(
        item.disposition == "regressed"
        for item in response.protected_stage_judgments
    )
    verification = MechanismRepairVerification(
        inventory_sha256=inv_hash,
        repaired_mechanism_trace_sha256=repaired_hash,
        defect_judgments=response.defect_judgments,
        protected_stage_judgments=response.protected_stage_judgments,
        status="blocked" if has_failure else "accepted",
        overall_assessment=response.overall_assessment,
    )
    return require_mechanism_repair_verification_integrity(
        verification,
        inventory,
        repaired,
    )
