"""Immutable-boundary helpers for one explicit terminal-only repair."""

from __future__ import annotations

import hashlib
import json
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, ContextManager, Literal

from pydantic import BaseModel, ConfigDict, Field

from pt.pass_central_claim_review import (
    CentralClaimReviewBaseline,
    run_central_claim_review,
)
from pt.pass_mechanism import run_mechanism_trace
from pt.pass_mechanism_audit import (
    mechanism_repair_constraint_sha256,
    require_mechanism_audit_integrity,
)
from pt.pass_synthesize import run_synthesize
from pt.pass_terminal_prose_patch import (
    apply_terminal_prose_patch,
    run_terminal_prose_patch,
)
from pt.bounded_mechanism_audit import MechanismAuditRoute, run_bounded_mechanism_audit_route
from pt.mechanism_repair import resolve_mechanism_audit
from pt.schemas import (
    MechanismAuditResolution,
    MechanismRepairConstraint,
    MechanismRepairContext,
    MechanismTraceResult,
    ProcessTracingResult,
    SynthesisResult,
    TerminalRepairDirective,
    TerminalRepairPlan,
    CentralClaimEntailmentReview,
)


TERMINAL_MUTABLE_FIELDS = frozenset(
    {
        "llm_client_runtime",
        "llm_timeout_seconds",
        "mechanism_trace",
        "mechanism_audit_resolution",
        "synthesis",
        "central_claim_review",
        "terminal_repair_initial_review",
        "terminal_repair_plan",
    }
)


def _canonical_sha256(value: Any) -> str:
    """Hash typed JSON without depending on incidental serialization spacing."""

    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class FrozenTerminalBaseline:
    """One loaded result plus its immutable upstream field hashes."""

    result: ProcessTracingResult
    immutable_field_sha256: dict[str, str]


class TerminalRepairConstraint(BaseModel):
    """The explicit semantic boundary for one terminal DAG replacement."""

    model_config = ConfigDict(extra="forbid")

    target_stage_id: str = Field(min_length=1)
    accepted_statement: str = Field(min_length=12)
    forbidden_statement: str = Field(min_length=12)
    required_uncertainty_disposition: str = Field(min_length=12)


TerminalRepairSpec = TerminalRepairConstraint | TerminalRepairPlan


@dataclass(frozen=True)
class TerminalRepairOutcome:
    """A terminal-only candidate that cleared every semantic gate."""

    result: ProcessTracingResult
    constraint: TerminalRepairSpec


def immutable_terminal_field_hashes(result: BaseModel) -> dict[str, str]:
    """Return canonical hashes for every field outside the terminal repair seam."""

    payload = result.model_dump(mode="json")
    return {
        name: _canonical_sha256(value)
        for name, value in payload.items()
        if name not in TERMINAL_MUTABLE_FIELDS
    }


class TerminalRepairBlocked(ValueError):
    """A terminal repair round ran to completion but its re-review still blocks.

    Carries the blocked candidate (patched prose plus its hash-bound review) so
    a bounded caller can feed exactly that state into its next round without
    re-reading artifacts from disk.
    """

    def __init__(
        self,
        message: str,
        *,
        candidate: ProcessTracingResult,
        review: CentralClaimEntailmentReview,
    ) -> None:
        super().__init__(message)
        self.candidate = candidate
        self.review = review


def load_frozen_terminal_baseline(path: str | Path) -> FrozenTerminalBaseline:
    """Load a complete result eligible for a terminal-only repair."""

    result_path = Path(path)
    try:
        result = ProcessTracingResult.model_validate_json(
            result_path.read_text(encoding="utf-8")
        )
    except OSError as exc:
        raise ValueError(f"cannot read frozen terminal result: {result_path}") from exc
    return frozen_terminal_baseline(result)


def frozen_terminal_baseline(result: ProcessTracingResult) -> FrozenTerminalBaseline:
    """Bind an in-memory complete result as a terminal-only repair baseline."""

    if result.mechanism_trace is None:
        raise ValueError("frozen terminal result has no mechanism trace")
    if result.mechanism_audit_resolution is None:
        raise ValueError("frozen terminal result has no mechanism audit resolution")
    if result.discriminator_audit_resolution is None:
        raise ValueError("frozen terminal result has no discriminator audit resolution")
    return FrozenTerminalBaseline(
        result=result,
        immutable_field_sha256=immutable_terminal_field_hashes(result),
    )


def require_terminal_only_repair(
    baseline: FrozenTerminalBaseline,
    candidate: ProcessTracingResult,
) -> None:
    """Reject any candidate that changes frozen upstream or numerical state."""

    observed = immutable_terminal_field_hashes(candidate)
    if observed == baseline.immutable_field_sha256:
        return
    changed = sorted(
        name
        for name in baseline.immutable_field_sha256.keys() | observed.keys()
        if baseline.immutable_field_sha256.get(name) != observed.get(name)
    )
    raise ValueError(
        "terminal-only repair changed immutable fields: " + ", ".join(changed)
    )


def _as_repair_plan(constraint: TerminalRepairSpec) -> TerminalRepairPlan:
    if isinstance(constraint, TerminalRepairPlan):
        return constraint
    return TerminalRepairPlan(
        directives=[
            TerminalRepairDirective(
                target_kind="stage",
                target_id=constraint.target_stage_id,
                accepted_statement=constraint.accepted_statement,
                forbidden_statement=constraint.forbidden_statement,
                required_disposition=constraint.required_uncertainty_disposition,
            )
        ]
    )


def build_terminal_repair_plan(
    review: CentralClaimEntailmentReview,
) -> TerminalRepairPlan:
    """Carry every failed reviewer judgment into one typed repair constraint."""

    failed = [
        claim
        for claim in review.claims
        if claim.disposition in {"overstated", "unsupported"}
    ]
    if review.status != "blocked" or not failed:
        raise ValueError("terminal repair requires a blocked review with failed claims")
    kind_by_field = {
        "mechanism_established": "stage",
        "mechanism_unresolved": "transition",
        "verdict_reasoning": "synthesis",
        "comparative_analysis": "synthesis",
        "analytical_narrative": "synthesis",
    }
    return TerminalRepairPlan(
        directives=[
            TerminalRepairDirective(
                target_kind=kind_by_field[claim.source_field],  # type: ignore[arg-type]
                target_id=claim.target_id,
                accepted_statement=claim.reasoning,
                forbidden_statement=claim.claim_text,
                required_disposition=(
                    (
                        "Delete the forbidden proposition without replacement. "
                        "Do not copy, paraphrase, or publish the reviewer diagnosis."
                    )
                    if claim.disposition == "unsupported"
                    else (
                        "Narrow the forbidden proposition exactly as the independent "
                        "review requires; do not add a replacement claim that exceeds "
                        "its cited support."
                    )
                ),
                evidence_ids=claim.evidence_ids,
            )
            for claim in failed
        ]
    )


def _render_directives(
    plan: TerminalRepairPlan,
    *,
    target_kinds: set[str],
) -> str:
    selected = [
        directive
        for directive in plan.directives
        if directive.target_kind in target_kinds
    ]
    if not selected:
        return "- No target-scoped constraints apply to this phase."
    return "\n".join(
        (
            f"### {index}. {directive.target_kind} `{directive.target_id}`\n"
            "- Reviewer support diagnosis (instruction only; do not copy or "
            f"paraphrase into final prose): {directive.accepted_statement}\n"
            f"- Do not assert: {directive.forbidden_statement}\n"
            f"- Required disposition: {directive.required_disposition}\n"
            f"- Required evidence IDs: {directive.evidence_ids}\n"
            f"- Required prediction IDs: {directive.prediction_ids}"
        )
        for index, directive in enumerate(selected, start=1)
    )


def render_terminal_repair_context(constraint: TerminalRepairSpec) -> str:
    """Render all mechanism findings for the replacement-DAG producer."""

    plan = _as_repair_plan(constraint)
    return (
        "## Terminal-only claim-block repair constraint\n"
        "This is one explicitly authorized full-DAG replacement after a terminal "
        "claim review. Do not change evidence, hypotheses, predictions, testing, "
        "or comparative-support interpretation. Return a complete source-bounded "
        "DAG, not a prose patch. Synthesis-only directives are handled later and "
        "must not cause the DAG to invent or omit historical moments.\n\n"
        + _render_directives(
            plan,
            target_kinds={"stage", "transition"},
        )
        + "\n\nThe replacement must not assert any blocked statement or paraphrase "
        "as an observed historical fact.\n"
        "Do not infer absence, ambiguity, agreement, motive, or scope beyond the "
        "retained corpus evidence."
    )


def render_terminal_synthesis_repair_context(
    constraint: TerminalRepairSpec,
) -> str:
    """Render synthesis-only findings without changing frozen analysis inputs."""

    plan = _as_repair_plan(constraint)
    return (
        "## Frozen terminal synthesis repair constraints\n"
        "Revise only the final prose. Do not change the supplied evidence, "
        "hypotheses, testing, comparative-support values, diagnostic gates, or "
        "accepted mechanism. Do not repeat a forbidden statement or paraphrase.\n\n"
        + _render_directives(plan, target_kinds={"synthesis"})
    )


def build_terminal_audit_context(
    constraint: TerminalRepairSpec,
) -> MechanismRepairContext:
    """Bind the exact terminal constraint into the independent audit ledger."""

    legacy_constraint = isinstance(constraint, TerminalRepairConstraint)
    plan = _as_repair_plan(constraint)
    constraints = []
    for directive in plan.directives:
        if directive.target_kind == "synthesis":
            continue
        body = {
            "originating_attempt": 0,
            "constraint_type": "enforce_terminal_constraint",
            "target_kind": directive.target_kind,
            "target_id": directive.target_id,
            "finding_basis": (
                "The prior central review rejected this corpus-exceeding "
                f"proposition: {directive.forbidden_statement}"
            ),
            "required_action": (
                (
                    "Retain only this accepted proposition: "
                    f"{directive.accepted_statement} "
                    f"{directive.required_disposition}"
                )
                if legacy_constraint
                else (
                    "Delete the forbidden proposition. Treat this reviewer "
                    "support diagnosis as instruction-only; do not copy or "
                    "paraphrase it into final prose: "
                    f"{directive.accepted_statement} "
                    f"{directive.required_disposition}"
                )
            ),
            "evidence_ids": directive.evidence_ids,
            "prediction_ids": directive.prediction_ids,
            "missing_test": directive.required_disposition,
        }
        provisional = MechanismRepairConstraint.model_validate(
            body
            | {
                "constraint_id": f"mrc_{'0' * 24}",
                "basis_sha256": "0" * 64,
            }
        )
        basis_sha256 = mechanism_repair_constraint_sha256(provisional)
        constraints.append(
            MechanismRepairConstraint.model_validate(
                body
                | {
                    "constraint_id": f"mrc_{basis_sha256[:24]}",
                    "basis_sha256": basis_sha256,
                }
            )
        )
    return MechanismRepairContext(constraints=constraints)


def _source_scope_context(result: ProcessTracingResult) -> str | None:
    if result.source_packet is None:
        return None
    return json.dumps(result.source_packet.model_dump(mode="json"), indent=2)


def _require_terminal_inputs(result: ProcessTracingResult) -> None:
    missing = [
        name
        for name, value in {
            "partition_audit": result.partition_audit,
            "discriminator_audit_resolution": result.discriminator_audit_resolution,
            "diagnostic_matrix": result.diagnostic_matrix,
        }.items()
        if value is None
    ]
    if missing:
        raise ValueError(
            "frozen terminal result lacks required terminal inputs: "
            + ", ".join(missing)
        )


def run_frozen_terminal_repair(
    baseline: FrozenTerminalBaseline,
    constraint: TerminalRepairSpec,
    *,
    model: str | None,
    trace_id: str,
    output_dir: str | Path | None = None,
    terminal_num_retries: int = 0,
    terminal_mechanism_repair_attempts: int = 0,
    mechanism_candidate: MechanismTraceResult | None = None,
    mechanism_audit_resolution: MechanismAuditResolution | None = None,
    synthesis: SynthesisResult | None = None,
    initial_review: CentralClaimEntailmentReview | None = None,
    surgical_synthesis_repair: bool = False,
    surgical_mechanism_repair: bool = False,
    mechanism_audit_route: MechanismAuditRoute = "legacy",
    phase_context_factory: (
        Callable[[str], ContextManager[None]] | None
    ) = None,
) -> TerminalRepairOutcome:
    """Perform one bounded terminal replacement and fresh claim review.

    Mechanism directives receive one replacement DAG and independent audit,
    unless ``surgical_mechanism_repair`` or ``surgical_synthesis_repair``
    is set. A blocked audit or central review raises instead of silently
    spending another terminal replacement.

    ``surgical_mechanism_repair`` skips the whole-DAG replacement for a
    mechanism-kind constraint: the independent mechanism audit reviews the
    exact accepted trace unchanged, bound to the constraint as an
    ``enforce_terminal_constraint`` in its repair ledger. The audit already
    authors a publication-ready ``replacement_reasoning`` and may weaken
    ``recommended_status`` for every edge on a fresh pass and applies both
    automatically when the resolution is accepted (see
    ``apply_mechanism_critique``); reusing the accepted trace as the audit's
    starting candidate lets that existing per-edge correction mechanism fix
    one flagged edge or stage without re-authoring every other stage and edge
    from scratch, which is what made repeated full-DAG regeneration unstable.

    ``surgical_synthesis_repair`` skips both the whole-DAG replacement and the
    independent mechanism audit for every directive kind, including
    ``stage``/``transition``: it reuses ``result.mechanism_trace`` and
    ``result.mechanism_audit_resolution`` unchanged as the pre-patch baseline,
    then replaces exactly the synthesis targets named in the repair plan
    through one hash-bound ``run_terminal_prose_patch`` call, leaving every
    stage, edge, and other verdict and narrative paragraph byte-identical.
    A plan with any ``stage``/``transition`` target is rejected before the
    call (PT-CONTRACT-005): the patch has no mechanism audit, so changing
    mechanism prose would publish a trace that the accepted
    ``mechanism_audit_resolution`` no longer binds.
    """

    if (
        isinstance(terminal_num_retries, bool)
        or not isinstance(terminal_num_retries, int)
        or terminal_num_retries < 0
    ):
        raise ValueError("terminal_num_retries must be a non-negative integer")
    if (
        isinstance(terminal_mechanism_repair_attempts, bool)
        or not isinstance(terminal_mechanism_repair_attempts, int)
        or terminal_mechanism_repair_attempts < 0
    ):
        raise ValueError(
            "terminal_mechanism_repair_attempts must be a non-negative integer"
        )
    if mechanism_audit_resolution is not None and mechanism_candidate is None:
        raise ValueError("mechanism audit resume requires the exact mechanism candidate")
    if synthesis is not None and mechanism_audit_resolution is None:
        raise ValueError("synthesis resume requires the exact accepted mechanism audit")
    if surgical_mechanism_repair and surgical_synthesis_repair:
        raise ValueError(
            "surgical mechanism repair and surgical synthesis repair are mutually exclusive"
        )
    if surgical_mechanism_repair and mechanism_candidate is not None:
        raise ValueError(
            "surgical mechanism repair reuses the accepted trace unchanged; it "
            "cannot also receive a replacement mechanism candidate"
        )
    result = baseline.result
    _require_terminal_inputs(result)
    if result.mechanism_trace is None:
        raise ValueError("frozen terminal result lacks a mechanism trace")
    assert result.partition_audit is not None
    assert result.discriminator_audit_resolution is not None
    assert result.diagnostic_matrix is not None
    source_scope_context = _source_scope_context(result)
    artifact_dir = str(output_dir) if output_dir is not None else None
    repair_plan = _as_repair_plan(constraint)
    requires_mechanism_repair = any(
        directive.target_kind in {"stage", "transition"}
        for directive in repair_plan.directives
    )
    if surgical_mechanism_repair and not requires_mechanism_repair:
        raise ValueError(
            "surgical mechanism repair requires at least one stage or "
            "transition directive"
        )
    if surgical_synthesis_repair and requires_mechanism_repair:
        # PT-CONTRACT-005: the prose patch has no mechanism audit, so letting it
        # rewrite stage/edge prose published a trace the accepted mechanism
        # audit resolution no longer binds. Fail loud before spending a call.
        mechanism_targets = sorted(
            directive.target_id
            for directive in repair_plan.directives
            if directive.target_kind in {"stage", "transition"}
        )
        raise ValueError(
            "prose-patch terminal repair cannot change the audited mechanism "
            f"trace; mechanism targets {mechanism_targets} need an independent "
            "mechanism audit, not a prose patch"
        )

    def phase_context(phase: str) -> ContextManager[None]:
        if phase_context_factory is None:
            return nullcontext()
        return phase_context_factory(phase)

    candidate_trace = mechanism_candidate
    if not requires_mechanism_repair or surgical_synthesis_repair:
        if mechanism_candidate is not None or mechanism_audit_resolution is not None:
            raise ValueError(
                "bounded prose-patch repair cannot also supply replacement "
                "mechanism artifacts; it reuses the frozen baseline unchanged"
            )
        candidate_trace = result.mechanism_trace
        mechanism_audit_resolution = result.mechanism_audit_resolution
        require_mechanism_audit_integrity(
            mechanism_audit_resolution,
            candidate_trace,
            result.extraction,
            result.hypothesis_space,
        )
    elif candidate_trace is None and surgical_mechanism_repair:
        candidate_trace = result.mechanism_trace
        if artifact_dir is not None:
            (Path(artifact_dir) / "mechanism_candidate.json").write_text(
                candidate_trace.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
    elif candidate_trace is None:
        with phase_context("mechanism"):
            candidate_trace = run_mechanism_trace(
                result.extraction,
                result.hypothesis_space,
                result.partition_audit,
                result.testing,
                result.discriminator_audit_resolution,
                model=model,
                trace_id=f"{trace_id}-mechanism",
                critic_context=render_terminal_repair_context(constraint),
                source_scope_context=source_scope_context,
                num_retries=terminal_num_retries,
                validation_repair_attempts=1,
                validation_artifact_dir=artifact_dir,
            )
        if artifact_dir is not None:
            (Path(artifact_dir) / "mechanism_candidate.json").write_text(
                candidate_trace.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
    audit_context = build_terminal_audit_context(constraint)
    final_trace = candidate_trace
    if (
        requires_mechanism_repair
        and mechanism_audit_resolution is None
        and not surgical_synthesis_repair
    ):
        with phase_context("mechanism_audit"):
            if mechanism_audit_route == "bounded":
                # PT-PORT-017: flagged mechanism prose goes through the same finite
                # discovery -> frozen defects -> targeted repair -> closed-world
                # verification as the main audit, with the flagged claims as
                # external constraints that must be judged and, if unsatisfied,
                # frozen as defects. Its record replays like any bounded record.
                final_trace, mechanism_audit_resolution = run_bounded_mechanism_audit_route(
                    candidate_trace,
                    result.extraction,
                    result.hypothesis_space,
                    result.partition_audit,
                    result.testing,
                    result.discriminator_audit_resolution,
                    analyst_model=model,
                    audit_model=model,
                    trace_id=trace_id,
                    output_dir=str(artifact_dir) if artifact_dir is not None else None,
                    source_scope_context=source_scope_context,
                    initial_repair_context=audit_context,
                )
            else:
                final_trace, mechanism_audit_resolution = resolve_mechanism_audit(
                    candidate_trace,
                    result.extraction,
                    result.hypothesis_space,
                    result.partition_audit,
                    result.testing,
                    result.discriminator_audit_resolution,
                    analyst_model=model,
                    audit_model=model,
                    trace_id=trace_id,
                    repair_attempts=terminal_mechanism_repair_attempts,
                    output_dir=artifact_dir,
                    verbose=False,
                    pass_label="terminal repair",
                    source_scope_context=source_scope_context,
                    initial_repair_context=audit_context,
                    audit_num_retries=terminal_num_retries,
                    audit_validation_repair_attempts=2,
                    analyst_num_retries=terminal_num_retries,
                )
        if artifact_dir is not None:
            (Path(artifact_dir) / "mechanism_audit_resolution.json").write_text(
                mechanism_audit_resolution.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
    elif requires_mechanism_repair and not surgical_synthesis_repair:
        require_mechanism_audit_integrity(
            mechanism_audit_resolution,
            final_trace,
            result.extraction,
            result.hypothesis_space,
            audit_context,
        )
    if surgical_synthesis_repair and synthesis is None:
        with phase_context("synthesis"):
            patch = run_terminal_prose_patch(
                final_trace,
                result.synthesis,
                repair_plan,
                result.extraction,
                result.hypothesis_space,
                model=model,
                trace_id=f"{trace_id}-synthesis-patch",
                source_scope_context=source_scope_context,
                num_retries=terminal_num_retries,
            )
            patched_trace, synthesis = apply_terminal_prose_patch(
                final_trace,
                result.synthesis,
                repair_plan,
                patch,
            )
            if patched_trace != final_trace:
                raise ValueError("synthesis-only terminal patch changed mechanism prose")
            final_trace = patched_trace
        if artifact_dir is not None:
            (Path(artifact_dir) / "terminal_prose_patch.json").write_text(
                patch.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
    elif synthesis is None:
        with phase_context("synthesis"):
            synthesis = run_synthesize(
                result.extraction,
                result.hypothesis_space,
                result.testing,
                result.bayesian,
                result.absence,
                result.diagnostic_matrix,
                result.partition_audit,
                final_trace,
                model=model,
                trace_id=f"{trace_id}-synthesis",
                source_scope_context=source_scope_context,
                terminal_repair_context=render_terminal_synthesis_repair_context(
                    constraint
                ),
                num_retries=terminal_num_retries,
            )
    if artifact_dir is not None:
        (Path(artifact_dir) / "synthesis.json").write_text(
            synthesis.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
        )
    with phase_context("central_claim_review"):
        review = run_central_claim_review(
            result.extraction,
            final_trace,
            synthesis,
            hypothesis_space=result.hypothesis_space,
            absence=result.absence,
            model=model,
            trace_id=f"{trace_id}-central-review",
            output_dir=artifact_dir,
            testing=result.audited_testing,
            bayesian=result.bayesian,
            diagnostic_matrix=result.diagnostic_matrix,
            discriminator_audit_resolution=result.discriminator_audit_resolution,
            num_retries=terminal_num_retries,
            carry_forward=(
                CentralClaimReviewBaseline(
                    review=initial_review,
                    extraction=result.extraction,
                    mechanism_trace=result.mechanism_trace,
                    synthesis=result.synthesis,
                    hypothesis_space=result.hypothesis_space,
                    absence=result.absence,
                    testing=result.audited_testing,
                    bayesian=result.bayesian,
                    diagnostic_matrix=result.diagnostic_matrix,
                    discriminator_audit_resolution=(
                        result.discriminator_audit_resolution
                    ),
                )
                if initial_review is not None
                else None
            ),
        )
    if artifact_dir is not None:
        review_path = Path(artifact_dir) / "central_claim_review.json"
        review_path.parent.mkdir(parents=True, exist_ok=True)
        review_path.write_text(
            json.dumps(review.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )
    candidate = result.model_copy(
        update={
            "mechanism_trace": final_trace,
            "mechanism_audit_resolution": mechanism_audit_resolution,
            "synthesis": synthesis,
            "central_claim_review": review,
            "terminal_repair_initial_review": initial_review,
            "terminal_repair_plan": repair_plan,
        }
    )
    require_terminal_only_repair(baseline, candidate)
    if review.status != "accepted":
        raise TerminalRepairBlocked(
            "terminal central-claim review blocked the replacement",
            candidate=candidate,
            review=review,
        )
    return TerminalRepairOutcome(result=candidate, constraint=constraint)


@dataclass(frozen=True)
class BoundedTerminalClaimRepairOutcome:
    """Final state of the bounded normal-route terminal claim repair loop."""

    result: ProcessTracingResult
    review: CentralClaimEntailmentReview
    rounds_run: int
    failure: str | None = None


def run_bounded_terminal_claim_repair(
    result: ProcessTracingResult,
    review: CentralClaimEntailmentReview,
    *,
    attempts: int,
    model: str | None,
    trace_id: str,
    output_dir: str | Path | None = None,
    num_retries: int = 3,
    mechanism_audit_route: MechanismAuditRoute = "legacy",
) -> BoundedTerminalClaimRepairOutcome:
    """Repair only the prose targets a blocked claim review names, at most ``attempts`` times.

    A round whose flagged targets are all synthesis prose is a hash-bound
    surgical prose patch (``surgical_synthesis_repair``): the mechanism trace
    structure, its audit resolution, and every numerical and upstream field stay
    frozen. On the bounded mechanism route, a round that also flags stage or
    transition prose instead re-audits the accepted trace through the bounded
    protocol with the flagged claims as constraints and regenerates synthesis
    (PT-PORT-017); on the legacy route such a round fails loudly, since the
    prose patch has no mechanism audit (PT-CONTRACT-005). Every re-review receives the previous round's
    review as ``initial_review``, so each unchanged, previously entailed target is
    carried forward instead of re-judged (enforced inside
    ``run_central_claim_review``). The loop never exceeds ``attempts`` rounds and
    never raises on a still-blocked or failed round: it returns the last good
    state and names why it stopped in ``failure``, so the caller keeps one
    blocked exit.
    """

    if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 0:
        raise ValueError("terminal repair attempts must be a non-negative integer")
    current = result.model_copy(update={"central_claim_review": review})
    current_review = review
    rounds_run = 0
    for round_number in range(1, attempts + 1):
        if current_review.status == "accepted":
            break
        repair_plan = build_terminal_repair_plan(current_review)
        round_dir = (
            Path(output_dir) / f"terminal_repair_{round_number}"
            if output_dir is not None
            else None
        )
        if round_dir is not None:
            round_dir.mkdir(parents=True, exist_ok=True)
            (round_dir / "terminal_repair_plan.json").write_text(
                repair_plan.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
        rounds_run = round_number
        audited_mechanism_round = mechanism_audit_route == "bounded" and any(
            directive.target_kind in {"stage", "transition"}
            for directive in repair_plan.directives
        )
        try:
            outcome = run_frozen_terminal_repair(
                frozen_terminal_baseline(current),
                repair_plan,
                model=model,
                trace_id=f"{trace_id}-terminal-repair-{round_number}",
                output_dir=round_dir,
                terminal_num_retries=num_retries,
                initial_review=current_review,
                surgical_synthesis_repair=not audited_mechanism_round,
                surgical_mechanism_repair=audited_mechanism_round,
                mechanism_audit_route=mechanism_audit_route,
            )
        except TerminalRepairBlocked as blocked:
            current = blocked.candidate
            current_review = blocked.review
            continue
        except ValueError as exc:
            return BoundedTerminalClaimRepairOutcome(
                result=current,
                review=current_review,
                rounds_run=rounds_run,
                failure=f"terminal repair round {round_number} failed: {exc}",
            )
        current = outcome.result
        assert outcome.result.central_claim_review is not None
        current_review = outcome.result.central_claim_review
    return BoundedTerminalClaimRepairOutcome(
        result=current,
        review=current_review,
        rounds_run=rounds_run,
    )
