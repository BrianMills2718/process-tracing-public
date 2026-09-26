"""Independent mechanism-audit repair engine.

Extracted from pt/pipeline.py: this is the bounded repair loop that audits a
candidate mechanism DAG, applies one hash-bound graph or stage-description
patch when eligible, falls back to a complete DAG replacement otherwise, and
binds final acceptance. Used by the main pipeline (pt.pipeline), the frozen
terminal-only repair path (pt.frozen_terminal_repair), and the hosted trace
runner (pt.trace_host) - it had outgrown being a pipeline-private helper.
"""

from __future__ import annotations

import json
import os
from contextlib import nullcontext
from typing import Any, Callable, ContextManager, Literal, NamedTuple

from pt.llm import DEFAULT_MODEL
from pt.pass_mechanism import require_mechanism_trace_integrity, run_mechanism_trace
from pt.pass_mechanism_audit import (
    MechanismAuditBlockedError,
    apply_mechanism_critique,
    build_mechanism_repair_context,
    material_mechanism_findings,
    merge_mechanism_repair_contexts,
    mechanism_trace_sha256,
    require_mechanism_audit_integrity,
    require_mechanism_critique_integrity,
    run_mechanism_critic,
)
from pt.pass_mechanism_patch import (
    apply_mechanism_stage_description_patch,
    run_mechanism_stage_description_patch,
    run_mechanism_stage_description_patch_critic,
    stage_description_patch_target_ids,
)
from pt.pass_mechanism_graph_patch import (
    apply_mechanism_graph_patch,
    graph_patch_targets,
    run_mechanism_graph_patch,
    run_mechanism_graph_patch_critic,
)
from pt.schemas import (
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisSpace,
    MechanismAuditAttempt,
    MechanismAuditResolution,
    MechanismCritique,
    MechanismGraphPatch,
    MechanismRepairContext,
    MechanismStageDescriptionPatch,
    MechanismTraceResult,
    PartitionAudit,
    TestingResult,
)


def _write_mechanism_audit_artifacts(
    output_dir: str | None,
    trace: MechanismTraceResult,
    resolution: MechanismAuditResolution,
) -> None:
    """Persist the final mechanism and complete independent-audit lineage."""

    if output_dir is None:
        return
    os.makedirs(output_dir, exist_ok=True)
    with open(
        os.path.join(output_dir, "mechanism_trace.json"),
        "w",
        encoding="utf-8",
    ) as handle:
        json.dump(trace.model_dump(mode="json"), handle, indent=2)
    with open(
        os.path.join(output_dir, "mechanism_audit_resolution.json"),
        "w",
        encoding="utf-8",
    ) as handle:
        json.dump(resolution.model_dump(mode="json"), handle, indent=2)


def _write_mechanism_attempt_artifact(
    output_dir: str | None,
    *,
    attempt_number: int,
    candidate: MechanismTraceResult,
    audit_attempt: MechanismAuditAttempt | None = None,
) -> None:
    """Checkpoint each successful stage before a later LLM boundary can fail."""

    if output_dir is None:
        return
    os.makedirs(output_dir, exist_ok=True)
    candidate_path = os.path.join(
        output_dir,
        f"mechanism_candidate_attempt_{attempt_number}.json",
    )
    with open(candidate_path, "w", encoding="utf-8") as handle:
        json.dump(candidate.model_dump(mode="json"), handle, indent=2)
    if audit_attempt is None:
        return
    audit_path = os.path.join(
        output_dir,
        f"mechanism_audit_attempt_{attempt_number}.json",
    )
    with open(audit_path, "w", encoding="utf-8") as handle:
        json.dump(audit_attempt.model_dump(mode="json"), handle, indent=2)


def _write_mechanism_stage_patch_artifact(
    output_dir: str | None,
    patch: MechanismStageDescriptionPatch,
) -> None:
    """Retain the exact semantic patch before its independent audit."""

    if output_dir is None:
        return
    os.makedirs(output_dir, exist_ok=True)
    patch_path = os.path.join(output_dir, "mechanism_stage_description_patch.json")
    with open(patch_path, "w", encoding="utf-8") as handle:
        json.dump(patch.model_dump(mode="json"), handle, indent=2)


def _write_mechanism_graph_patch_artifact(
    output_dir: str | None,
    patch: MechanismGraphPatch,
) -> None:
    """Retain the exact bounded graph patch before independent re-audit."""

    if output_dir is None:
        return
    os.makedirs(output_dir, exist_ok=True)
    patch_path = os.path.join(output_dir, "mechanism_graph_patch.json")
    with open(patch_path, "w", encoding="utf-8") as handle:
        json.dump(patch.model_dump(mode="json"), handle, indent=2)


class _PatchStrategy(NamedTuple):
    """The parts that differ between the graph-patch and stage-patch branches.

    Both branches otherwise follow the identical shape: propose one bounded
    patch, apply it, re-audit only the patched trace, and block if material
    findings remain. Everything each patch function is called with (and
    returns) has the same positional/keyword shape across both strategies -
    only which functions, labels, and messages apply differs.
    """

    label: str
    trace_suffix: str
    run_patch: Callable[..., Any]
    write_patch_artifact: Callable[[str | None, Any], None]
    apply_patch: Callable[..., MechanismTraceResult]
    run_patch_critic: Callable[..., tuple[Any, MechanismCritique]]
    action: Literal["stage_description_patch_audit", "graph_patch_audit"]
    attempt_field: str
    blocked_message_prefix: str


def resolve_mechanism_audit(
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
    repair_attempts: int = 1,
    output_dir: str | None = None,
    verbose: bool = True,
    pass_label: str = "",
    source_scope_context: str | None = None,
    initial_repair_context: MechanismRepairContext | None = None,
    audit_num_retries: int | None = None,
    audit_validation_repair_attempts: int | None = None,
    analyst_num_retries: int | None = None,
    phase_context_factory: Callable[[str], ContextManager[None]] | None = None,
) -> tuple[MechanismTraceResult, MechanismAuditResolution]:
    """Audit a candidate DAG, repair material omissions, and bind final acceptance."""

    if repair_attempts < 0:
        raise ValueError("mechanism audit repair attempts must be >= 0")
    attempts: list[MechanismAuditAttempt] = []
    initial_repair_context = initial_repair_context or MechanismRepairContext(
        constraints=[]
    )
    current = candidate
    prefix = f"{pass_label} " if pass_label else ""

    def phase_context(phase: str) -> ContextManager[None]:
        if phase_context_factory is None:
            return nullcontext()
        return phase_context_factory(phase)

    def apply_one_bounded_patch(
        strategy: _PatchStrategy,
        current: MechanismTraceResult,
        critique: MechanismCritique,
        material: list[str],
        repair_context: MechanismRepairContext,
    ) -> tuple[
        MechanismTraceResult,
        MechanismCritique,
        list[str],
        MechanismRepairContext,
        MechanismRepairContext,
    ]:
        """Propose, apply, and re-audit one hash-bound patch.

        Returns (current, critique, material, repair_context,
        audit_repair_context) reflecting the patched trace and its focused
        re-audit. Raises MechanismAuditBlockedError if material findings
        remain after the patch's own re-audit.
        """

        source_critique = critique
        if verbose:
            print(
                f"  Applying one hash-bound {strategy.label} "
                f"({', '.join(material)})"
            )
        with phase_context("mechanism"):
            patch = strategy.run_patch(
                current,
                source_critique,
                extraction,
                hypothesis_space,
                model=analyst_model,
                trace_id=f"{trace_id}-mechanism-{strategy.trace_suffix}",
                repair_context=repair_context,
                source_scope_context=source_scope_context,
                num_retries=analyst_num_retries,
            )
        strategy.write_patch_artifact(output_dir, patch)
        patched = strategy.apply_patch(current, source_critique, patch)
        require_mechanism_trace_integrity(patched, extraction, hypothesis_space)
        patch_attempt_number = len(attempts) + 1
        _write_mechanism_attempt_artifact(
            output_dir,
            attempt_number=patch_attempt_number,
            candidate=patched,
        )
        with phase_context("mechanism_audit"):
            _focused_critique, critique = strategy.run_patch_critic(
                patched,
                source_critique,
                patch,
                extraction,
                hypothesis_space,
                model=audit_model,
                trace_id=f"{trace_id}-mechanism-{strategy.trace_suffix}-audit",
                repair_context=repair_context,
                source_scope_context=source_scope_context,
                num_retries=audit_num_retries,
            )
        audit_attempt = MechanismAuditAttempt(
            attempt=patch_attempt_number,
            action=strategy.action,
            reviewer_model=audit_model or DEFAULT_MODEL,
            candidate_mechanism_trace=patched.model_copy(deep=True),
            candidate_mechanism_trace_sha256=mechanism_trace_sha256(patched),
            critique=critique,
            **{strategy.attempt_field: patch},
        )
        attempts.append(audit_attempt)
        _write_mechanism_attempt_artifact(
            output_dir,
            attempt_number=patch_attempt_number,
            candidate=patched,
            audit_attempt=audit_attempt,
        )
        current = patched
        material = material_mechanism_findings(critique)
        audit_repair_context = repair_context
        repair_context = merge_mechanism_repair_contexts(
            initial_repair_context,
            build_mechanism_repair_context(attempts),
        )
        if material:
            blocked = MechanismAuditResolution(
                status="blocked",
                attempts=attempts,
                repair_constraints=repair_context.constraints,
                corrections=[],
                final_mechanism_trace_sha256=mechanism_trace_sha256(current),
                final_critique=critique,
            )
            _write_mechanism_audit_artifacts(output_dir, current, blocked)
            raise MechanismAuditBlockedError(
                strategy.blocked_message_prefix + ", ".join(material)
            )
        return current, critique, material, repair_context, audit_repair_context

    # Built locally (not as module-level constants) so each field's plain-name
    # lookup happens at call time against this module's current globals,
    # exactly like every other bare call in this function - tests that
    # mock.patch("pt.mechanism_repair.run_mechanism_graph_patch", ...) (etc.)
    # need that call-time lookup; a module-level constant would have captured
    # the pre-patch function object once at import time and never seen the
    # patch.
    graph_patch_strategy = _PatchStrategy(
        label="graph patch",
        trace_suffix="graph-patch",
        run_patch=run_mechanism_graph_patch,
        write_patch_artifact=_write_mechanism_graph_patch_artifact,
        apply_patch=apply_mechanism_graph_patch,
        run_patch_critic=run_mechanism_graph_patch_critic,
        action="graph_patch_audit",
        attempt_field="graph_patch",
        blocked_message_prefix=(
            "material findings remain after the bounded graph patch: "
        ),
    )
    stage_patch_strategy = _PatchStrategy(
        label="stage-description patch",
        trace_suffix="stage-patch",
        run_patch=run_mechanism_stage_description_patch,
        write_patch_artifact=_write_mechanism_stage_patch_artifact,
        apply_patch=apply_mechanism_stage_description_patch,
        run_patch_critic=run_mechanism_stage_description_patch_critic,
        action="stage_description_patch_audit",
        attempt_field="stage_description_patch",
        blocked_message_prefix=(
            "material stage findings remain after the bounded description patch: "
        ),
    )

    while True:
        attempt_number = len(attempts) + 1
        _write_mechanism_attempt_artifact(
            output_dir,
            attempt_number=attempt_number,
            candidate=current,
        )
        if verbose:
            print(f"{prefix}Pass 4.6: Independent mechanism edge audit...")
        audit_repair_context = merge_mechanism_repair_contexts(
            initial_repair_context,
            build_mechanism_repair_context(attempts),
        )
        with phase_context("mechanism_audit"):
            critique = run_mechanism_critic(
                current,
                extraction,
                hypothesis_space,
                partition_audit,
                testing,
                discriminator_resolution,
                model=audit_model,
                trace_id=f"{trace_id}-mechanism-audit-{len(attempts) + 1}",
                source_scope_context=source_scope_context,
                repair_context=audit_repair_context,
                num_retries=audit_num_retries,
                validation_repair_attempts=audit_validation_repair_attempts,
                validation_artifact_dir=output_dir,
            )
        require_mechanism_critique_integrity(
            critique,
            current,
            extraction,
            hypothesis_space,
            audit_repair_context,
        )
        audit_attempt = MechanismAuditAttempt(
            attempt=len(attempts) + 1,
            action=(
                "initial_audit"
                if not attempts
                else "omission_repair_audit"
            ),
            reviewer_model=audit_model or DEFAULT_MODEL,
            candidate_mechanism_trace=current.model_copy(deep=True),
            candidate_mechanism_trace_sha256=mechanism_trace_sha256(current),
            critique=critique,
        )
        attempts.append(audit_attempt)
        _write_mechanism_attempt_artifact(
            output_dir,
            attempt_number=attempt_number,
            candidate=current,
            audit_attempt=audit_attempt,
        )
        material = material_mechanism_findings(critique)
        repair_context = merge_mechanism_repair_contexts(
            initial_repair_context,
            build_mechanism_repair_context(attempts),
        )
        if material:
            try:
                graph_patch_targets(critique)
                graph_patch_eligible = True
            except ValueError:
                graph_patch_eligible = False
            try:
                stage_description_patch_target_ids(critique)
                description_patch_eligible = True
            except ValueError:
                description_patch_eligible = False

            if graph_patch_eligible:
                current, critique, material, repair_context, audit_repair_context = (
                    apply_one_bounded_patch(
                        graph_patch_strategy,
                        current,
                        critique,
                        material,
                        repair_context,
                    )
                )
            elif description_patch_eligible:
                current, critique, material, repair_context, audit_repair_context = (
                    apply_one_bounded_patch(
                        stage_patch_strategy,
                        current,
                        critique,
                        material,
                        repair_context,
                    )
                )
            else:
                if len(attempts) > repair_attempts:
                    blocked = MechanismAuditResolution(
                        status="blocked",
                        attempts=attempts,
                        repair_constraints=repair_context.constraints,
                        corrections=[],
                        final_mechanism_trace_sha256=mechanism_trace_sha256(current),
                        final_critique=critique,
                    )
                    _write_mechanism_audit_artifacts(output_dir, current, blocked)
                    raise MechanismAuditBlockedError(
                        "material mechanism findings remain after bounded repair: "
                        + ", ".join(material)
                    )
                if verbose:
                    print(
                        "  Material mechanism omission: replacing the complete DAG "
                        f"({', '.join(material)})"
                    )
                with phase_context("mechanism"):
                    current = run_mechanism_trace(
                        extraction,
                        hypothesis_space,
                        partition_audit,
                        testing,
                        discriminator_resolution,
                        model=analyst_model,
                        trace_id=f"{trace_id}-mechanism-repair-{len(attempts)}",
                        critic_context=repair_context.model_dump_json(indent=2),
                        source_scope_context=source_scope_context,
                        num_retries=analyst_num_retries,
                        validation_repair_attempts=1,
                        validation_artifact_dir=output_dir,
                    )
                continue

        final_trace, corrections = apply_mechanism_critique(
            current,
            critique,
            extraction,
            hypothesis_space,
            audit_repair_context,
        )
        require_mechanism_trace_integrity(
            final_trace,
            extraction,
            hypothesis_space,
        )
        resolution = MechanismAuditResolution(
            status="accepted",
            attempts=attempts,
            repair_constraints=repair_context.constraints,
            corrections=corrections,
            final_mechanism_trace_sha256=mechanism_trace_sha256(final_trace),
            final_critique=critique,
        )
        require_mechanism_audit_integrity(
            resolution,
            final_trace,
            extraction,
            hypothesis_space,
            initial_repair_context,
        )
        _write_mechanism_audit_artifacts(output_dir, final_trace, resolution)
        if verbose:
            print(
                f"  Mechanism audit accepted after {len(attempts)} attempt(s); "
                f"{len(corrections)} edge(s) weakened"
            )
        return final_trace, resolution
