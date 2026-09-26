"""Finite-state mechanism audit orchestration.

This module is intentionally parallel to ``pt.mechanism_repair`` until its
focused regression tests pass. It guarantees that one open-world discovery
audit can trigger at most one repair and one closed-world verification.
There is no recursive rediscovery/repair loop.

The repair is targeted (Plan 050): the model returns operations on the frozen
defects only, and code carries every other stage and edge forward unchanged
(``pt.pass_mechanism_targeted_repair``). It no longer regenerates the whole
mechanism, so an accepted stage cannot regress by chance.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Literal

from pt.pass_mechanism import require_mechanism_trace_integrity
from pt.llm import DEFAULT_MODEL, LLMError
from pt.pass_mechanism_audit import (
    MechanismAuditBlockedError,
    apply_mechanism_critique,
    build_mechanism_repair_context,
    material_mechanism_findings,
    mechanism_trace_sha256,
    merge_mechanism_repair_contexts,
    require_mechanism_audit_integrity,
    run_mechanism_critic,
)
from pt.pass_mechanism_repair_verify import (
    FrozenMechanismDefectInventory,
    MechanismRepairVerification,
    freeze_mechanism_defects,
    run_mechanism_repair_verifier,
)
from pt.pass_mechanism_targeted_repair import (
    TargetedMechanismRepair,
    run_targeted_mechanism_repair,
)
from pt.schemas import (
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisSpace,
    MechanismAuditAttempt,
    MechanismAuditCorrection,
    MechanismAuditResolution,
    MechanismBoundedRepairLineage,
    MechanismCritique,
    MechanismRepairContext,
    MechanismTraceResult,
    PartitionAudit,
    TestingResult,
)


MechanismAuditRoute = Literal["legacy", "bounded"]


# Validation corrections allowed for the one discovery audit (see resolve_...).
DISCOVERY_VALIDATION_REPAIRS = 1


@dataclass(frozen=True)
class BoundedMechanismAuditResolution:
    """Terminal result of the finite-state mechanism audit protocol."""

    status: Literal["accepted", "blocked"]
    initial_candidate: MechanismTraceResult
    discovery_critique: MechanismCritique
    defect_inventory: FrozenMechanismDefectInventory | None
    repaired_candidate: MechanismTraceResult | None
    verification: MechanismRepairVerification | None
    final_trace: MechanismTraceResult
    corrections: tuple[MechanismAuditCorrection, ...] = ()
    semantic_calls_after_construction: int = 1
    targeted_repair: TargetedMechanismRepair | None = None
    repair_failure: str | None = None
    verification_failure: str | None = None


class BoundedMechanismAuditBlockedError(ValueError):
    """Raised when one repair fails closed-world verification."""

    def __init__(
        self,
        message: str,
        resolution: BoundedMechanismAuditResolution,
    ) -> None:
        super().__init__(message)
        self.resolution = resolution


def resolve_bounded_mechanism_audit(
    candidate: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    testing: TestingResult,
    discriminator_resolution: DiscriminatorAuditResolution,
    *,
    analyst_model: str | None,
    audit_model: str | None,
    trace_id: str,
    source_scope_context: str | None = None,
    initial_repair_context: MechanismRepairContext | None = None,
    audit_num_retries: int | None = None,
    analyst_num_retries: int | None = None,
    verifier_num_retries: int | None = None,
) -> BoundedMechanismAuditResolution:
    """Run discovery -> at most one repair -> closed-world verification."""

    repair_context = initial_repair_context or MechanismRepairContext(constraints=[])
    require_mechanism_trace_integrity(candidate, extraction, hypothesis_space)

    # One valid discovery audit. A response that fails the critique's own
    # integrity rules (for example an unknown evidence ID) was never a critique,
    # so it may be returned once with the exact rule text; the frozen defect
    # inventory is only ever built from a valid critique.
    try:
        discovery = run_mechanism_critic(
            candidate,
            extraction,
            hypothesis_space,
            partition_audit,
            testing,
            discriminator_resolution,
            model=audit_model,
            trace_id=f"{trace_id}/mechanism-discovery",
            source_scope_context=source_scope_context,
            repair_context=repair_context,
            num_retries=audit_num_retries,
            validation_repair_attempts=DISCOVERY_VALIDATION_REPAIRS,
        )
    except (ValueError, LLMError) as exc:
        raise MechanismAuditBlockedError(
            f"bounded mechanism discovery audit returned no valid critique: {exc}"
        ) from exc

    if not material_mechanism_findings(discovery):
        final_trace, corrections = apply_mechanism_critique(
            candidate,
            discovery,
            extraction,
            hypothesis_space,
            repair_context,
        )
        require_mechanism_trace_integrity(final_trace, extraction, hypothesis_space)
        return BoundedMechanismAuditResolution(
            status="accepted",
            initial_candidate=candidate.model_copy(deep=True),
            discovery_critique=discovery,
            defect_inventory=None,
            repaired_candidate=None,
            verification=None,
            final_trace=final_trace,
            corrections=tuple(corrections),
            semantic_calls_after_construction=1,
        )

    inventory = freeze_mechanism_defects(candidate, discovery, repair_context)
    try:
        repaired, targeted_repair = run_targeted_mechanism_repair(
            candidate,
            inventory,
            discovery,
            extraction,
            hypothesis_space,
            model=analyst_model,
            trace_id=f"{trace_id}/mechanism-repair",
            source_scope_context=source_scope_context,
            num_retries=analyst_num_retries,
        )
    except (ValueError, LLMError) as exc:
        # The one repair (with its bounded retries) was spent and still broke a
        # deterministic rule (coverage, envelope, evidence) or the schema.
        # There is no second repair: block, keep lineage.
        failed = BoundedMechanismAuditResolution(
            status="blocked",
            initial_candidate=candidate.model_copy(deep=True),
            discovery_critique=discovery,
            defect_inventory=inventory,
            repaired_candidate=None,
            verification=None,
            final_trace=candidate.model_copy(deep=True),
            corrections=(),
            semantic_calls_after_construction=2,
            repair_failure=str(exc),
        )
        raise BoundedMechanismAuditBlockedError(
            f"bounded mechanism repair was rejected: {exc}", failed
        ) from exc

    try:
        verification = run_mechanism_repair_verifier(
            repaired,
            inventory,
            extraction,
            hypothesis_space,
            model=audit_model,
            trace_id=f"{trace_id}/mechanism-repair-verify",
            num_retries=verifier_num_retries,
            candidate=candidate,
        )
    except LLMError as exc:
        # The one verification returned no usable judgment. An unverified
        # repair is never published: block, and keep the repair for lineage.
        failed = BoundedMechanismAuditResolution(
            status="blocked",
            initial_candidate=candidate.model_copy(deep=True),
            discovery_critique=discovery,
            defect_inventory=inventory,
            repaired_candidate=repaired.model_copy(deep=True),
            verification=None,
            final_trace=candidate.model_copy(deep=True),
            corrections=(),
            semantic_calls_after_construction=3,
            targeted_repair=targeted_repair,
            verification_failure=f"repair verification returned no usable judgment: {exc}",
        )
        raise BoundedMechanismAuditBlockedError(
            f"bounded mechanism repair verification returned no usable judgment: {exc}",
            failed,
        ) from exc
    resolution = BoundedMechanismAuditResolution(
        status=verification.status,
        initial_candidate=candidate.model_copy(deep=True),
        discovery_critique=discovery,
        defect_inventory=inventory,
        repaired_candidate=repaired.model_copy(deep=True),
        verification=verification,
        final_trace=repaired.model_copy(deep=True),
        corrections=(),
        semantic_calls_after_construction=3,
        targeted_repair=targeted_repair,
    )
    if verification.status == "blocked":
        raise BoundedMechanismAuditBlockedError(
            "bounded mechanism repair failed closed-world verification",
            resolution,
        )
    return resolution


def bounded_audit_resolution(
    resolution: BoundedMechanismAuditResolution,
    *,
    reviewer_model: str,
    initial_repair_context: MechanismRepairContext | None = None,
) -> MechanismAuditResolution:
    """Express a bounded-route result in the audit record every consumer reads.

    With no material discovery finding this is exactly the legacy one-attempt
    record. After a repair, ``bounded_repair`` carries the frozen inventory,
    the targeted repair, and the verification, which
    ``require_mechanism_audit_integrity`` replays.
    """

    context = initial_repair_context or MechanismRepairContext(constraints=[])
    candidate = resolution.initial_candidate
    attempts = [
        MechanismAuditAttempt(
            attempt=1,
            action="initial_audit",
            reviewer_model=reviewer_model,
            candidate_mechanism_trace=candidate.model_copy(deep=True),
            candidate_mechanism_trace_sha256=mechanism_trace_sha256(candidate),
            critique=resolution.discovery_critique,
        )
    ]
    lineage = None
    if (
        resolution.defect_inventory is not None
        and resolution.targeted_repair is not None
        and resolution.verification is not None
    ):
        lineage = MechanismBoundedRepairLineage(
            defect_inventory=resolution.defect_inventory,
            targeted_repair=resolution.targeted_repair,
            verification=resolution.verification,
        )
    return MechanismAuditResolution(
        status=resolution.status,
        attempts=attempts,
        repair_constraints=merge_mechanism_repair_contexts(
            context, build_mechanism_repair_context(attempts)
        ).constraints,
        corrections=list(resolution.corrections),
        final_mechanism_trace_sha256=mechanism_trace_sha256(resolution.final_trace),
        final_critique=resolution.discovery_critique,
        bounded_repair=lineage,
    )


def _write_json(output_dir: str | None, name: str, payload: object) -> None:
    if output_dir is None:
        return
    os.makedirs(output_dir, exist_ok=True)
    with open(os.path.join(output_dir, name), "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def run_bounded_mechanism_audit_route(
    candidate: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    testing: TestingResult,
    discriminator_resolution: DiscriminatorAuditResolution,
    *,
    analyst_model: str | None,
    audit_model: str | None,
    trace_id: str,
    output_dir: str | None = None,
    source_scope_context: str | None = None,
    initial_repair_context: MechanismRepairContext | None = None,
) -> tuple[MechanismTraceResult, MechanismAuditResolution]:
    """Normal-route adapter: run the bounded protocol and return the legacy pair.

    Writes the same ``mechanism_trace.json`` / ``mechanism_audit_resolution.json``
    the legacy resolver writes, plus the bounded protocol's own records. A
    blocked verification or rejected repair raises ``MechanismAuditBlockedError``
    after persisting everything, exactly as the legacy route blocks.
    """

    reviewer_model = audit_model or DEFAULT_MODEL
    _write_json(output_dir, "mechanism_candidate_attempt_1.json", candidate.model_dump(mode="json"))
    try:
        resolution = resolve_bounded_mechanism_audit(
            candidate,
            extraction,
            hypothesis_space,
            partition_audit,
            testing,
            discriminator_resolution,
            analyst_model=analyst_model,
            audit_model=audit_model,
            trace_id=trace_id,
            source_scope_context=source_scope_context,
            initial_repair_context=initial_repair_context,
        )
        blocked: BoundedMechanismAuditBlockedError | None = None
    except BoundedMechanismAuditBlockedError as exc:
        resolution = exc.resolution
        blocked = exc
    record = bounded_audit_resolution(
        resolution,
        reviewer_model=reviewer_model,
        initial_repair_context=initial_repair_context,
    )
    if resolution.defect_inventory is not None:
        _write_json(
            output_dir,
            "mechanism_defect_inventory.json",
            resolution.defect_inventory.model_dump(mode="json"),
        )
    if resolution.targeted_repair is not None:
        _write_json(
            output_dir,
            "mechanism_targeted_repair.json",
            resolution.targeted_repair.model_dump(mode="json"),
        )
    if resolution.verification is not None:
        _write_json(
            output_dir,
            "mechanism_repair_verification.json",
            resolution.verification.model_dump(mode="json"),
        )
    _write_json(output_dir, "mechanism_trace.json", resolution.final_trace.model_dump(mode="json"))
    _write_json(output_dir, "mechanism_audit_resolution.json", record.model_dump(mode="json"))
    if blocked is not None:
        detail = (
            resolution.repair_failure
            or resolution.verification_failure
            or "closed-world verification left defects unresolved"
        )
        raise MechanismAuditBlockedError(
            f"bounded mechanism audit blocked: {detail}"
        ) from blocked
    require_mechanism_audit_integrity(
        record,
        resolution.final_trace,
        extraction,
        hypothesis_space,
        initial_repair_context,
    )
    return resolution.final_trace, record
