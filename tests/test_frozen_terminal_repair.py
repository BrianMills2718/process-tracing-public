"""Corruption-first tests for the frozen terminal-only repair boundary."""

from __future__ import annotations

from pydantic import BaseModel
import pytest

import pt.frozen_terminal_repair as terminal_repair
from pt.pass_mechanism_audit import mechanism_repair_constraint_sha256
from pt.schemas import (
    CentralClaimEntailmentReview,
    MechanismAuditResolution,
    MechanismTraceResult,
    SynthesisResult,
)
from pt.frozen_terminal_repair import (
    FrozenTerminalBaseline,
    TerminalRepairConstraint,
    TerminalRepairDirective,
    TerminalRepairPlan,
    build_terminal_repair_plan,
    build_terminal_audit_context,
    immutable_terminal_field_hashes,
    render_terminal_repair_context,
    render_terminal_synthesis_repair_context,
    require_terminal_only_repair,
    run_frozen_terminal_repair,
)


class _TerminalFixture(BaseModel):
    extraction: dict[str, object]
    testing: dict[str, object]
    bayesian: dict[str, object]
    mechanism_trace: dict[str, object]
    mechanism_audit_resolution: dict[str, object]
    synthesis: dict[str, object]
    central_claim_review: dict[str, object] | None = None
    llm_client_runtime: dict[str, object] | None = None
    llm_timeout_seconds: int | None = None


def _baseline() -> _TerminalFixture:
    return _TerminalFixture(
        extraction={"evidence": ["e1"]},
        testing={"rows": ["fixed"]},
        bayesian={"ranking": ["h1"]},
        mechanism_trace={"stage": "old"},
        mechanism_audit_resolution={"status": "accepted"},
        synthesis={"text": "old"},
    )


def _frozen(result: _TerminalFixture) -> FrozenTerminalBaseline:
    return FrozenTerminalBaseline(
        result=result,  # type: ignore[arg-type]
        immutable_field_sha256=immutable_terminal_field_hashes(result),
    )


def test_terminal_only_repair_allows_only_declared_terminal_fields() -> None:
    baseline = _baseline()
    candidate = baseline.model_copy(
        update={
            "mechanism_trace": {"stage": "corrected"},
            "mechanism_audit_resolution": {"status": "accepted", "attempt": 2},
            "synthesis": {"text": "corrected"},
            "central_claim_review": {"status": "accepted"},
            "llm_timeout_seconds": 300,
        }
    )

    require_terminal_only_repair(_frozen(baseline), candidate)  # type: ignore[arg-type]


@pytest.mark.parametrize("field", ["extraction", "testing", "bayesian"])
def test_terminal_only_repair_rejects_upstream_or_numerical_drift(field: str) -> None:
    baseline = _baseline()
    candidate = baseline.model_copy(update={field: {"changed": True}})

    with pytest.raises(ValueError, match=field):
        require_terminal_only_repair(_frozen(baseline), candidate)  # type: ignore[arg-type]


class _RunnerFixture(BaseModel):
    extraction: str = "frozen extraction"
    hypothesis_space: str = "frozen hypotheses"
    partition_audit: str | None = "accepted partition"
    testing: str = "frozen tests"
    effective_testing: str | None = None
    discriminator_audit_resolution: str | None = "accepted discriminator audit"
    bayesian: str = "frozen update"
    absence: str = "frozen absence review"
    diagnostic_matrix: str | None = "frozen diagnostics"
    mechanism_trace: object = "old trace"
    mechanism_audit_resolution: object = "old audit"
    synthesis: object = "old synthesis"
    central_claim_review: object | None = "old review"
    source_packet: object | None = None
    llm_client_runtime: dict[str, object] | None = None
    llm_timeout_seconds: int | None = None

    @property
    def audited_testing(self) -> str:
        """Mirrors ProcessTracingResult.audited_testing: effective_testing or testing."""
        return self.effective_testing or self.testing


class _Review(BaseModel):
    status: str


class _Synthesis(BaseModel):
    marker: str = "new synthesis"


def _runner_baseline() -> FrozenTerminalBaseline:
    result = _RunnerFixture()
    return FrozenTerminalBaseline(
        result=result,  # type: ignore[arg-type]
        immutable_field_sha256=immutable_terminal_field_hashes(result),
    )


def _constraint() -> TerminalRepairConstraint:
    return TerminalRepairConstraint(
        target_stage_id="stage_s2",
        accepted_statement="The source reports an advance-concerted movement.",
        forbidden_statement="The scope of agreement is unclear.",
        required_uncertainty_disposition=(
            "State the unresolved evidentiary need only as an unresolved edge or missing test."
        ),
    )


def _multi_target_plan() -> TerminalRepairPlan:
    return TerminalRepairPlan(
        directives=[
            TerminalRepairDirective(
                target_kind="stage",
                target_id="s8",
                accepted_statement="The roundup preceded a later institutional decree.",
                forbidden_statement="A reduced session itself abolished the Directory.",
                required_disposition=(
                    "Represent the roundup and decree as distinct observed moments."
                ),
                evidence_ids=["e_roundup", "e_decree"],
            ),
            TerminalRepairDirective(
                target_kind="transition",
                target_id="e2",
                accepted_statement="The source reports that Bonaparte reshaped the project.",
                forbidden_statement="Whether Bonaparte converted the project is unresolved.",
                required_disposition=(
                    "Treat the reported conversion as observed and keep only civilian-control continuity unresolved."
                ),
            ),
            TerminalRepairDirective(
                target_kind="synthesis",
                target_id="verdict_h3",
                accepted_statement="The corpus records prior planning and later design.",
                forbidden_statement="Those projects were not reducible to institutional breakdown.",
                required_disposition=(
                    "Do not infer incompatibility with the rival explanation."
                ),
            ),
        ]
    )


def test_multi_target_plan_routes_constraints_to_their_semantic_phase() -> None:
    plan = _multi_target_plan()

    mechanism_context = render_terminal_repair_context(plan)
    synthesis_context = render_terminal_synthesis_repair_context(plan)
    audit_context = build_terminal_audit_context(plan)

    assert "reduced session itself abolished" in mechanism_context
    assert "Bonaparte converted" in mechanism_context
    assert "not reducible" not in mechanism_context
    assert "not reducible" in synthesis_context
    assert "reduced session itself abolished" not in synthesis_context
    assert "instruction only" in mechanism_context
    assert "do not copy or paraphrase" in mechanism_context
    assert "instruction only" in synthesis_context
    assert [item.target_kind for item in audit_context.constraints] == [
        "stage",
        "transition",
    ]
    assert [item.target_id for item in audit_context.constraints] == ["s8", "e2"]
    assert audit_context.constraints[0].evidence_ids == ["e_roundup", "e_decree"]
    assert audit_context.constraints[0].required_action.startswith(
        "Delete the forbidden proposition."
    )
    assert "do not copy or paraphrase" in audit_context.constraints[0].required_action


def test_multi_target_plan_rejects_duplicate_directives() -> None:
    directive = _multi_target_plan().directives[0]

    with pytest.raises(ValueError, match="duplicates a target constraint"):
        TerminalRepairPlan(directives=[directive, directive])


def test_terminal_repair_plan_allows_synthesis_only_directives() -> None:
    synthesis_directive = _multi_target_plan().directives[-1]

    plan = TerminalRepairPlan(directives=[synthesis_directive])

    assert plan.directives == [synthesis_directive]


def test_terminal_repair_directive_rejects_duplicate_references() -> None:
    directive = _multi_target_plan().directives[0].model_dump(mode="json")
    directive["evidence_ids"] = ["e1", "e1"]

    with pytest.raises(ValueError, match="duplicates evidence IDs"):
        TerminalRepairDirective.model_validate(directive)


def test_blocked_review_becomes_complete_typed_terminal_constraints() -> None:
    review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_stage",
                    "target_id": "stage_s4",
                    "claim_text": "The mechanism boundaries were undetermined.",
                    "source_field": "mechanism_established",
                    "disposition": "overstated",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["e1"],
                    "reasoning": "The evidence supports unresolved direction but not unresolved boundaries.",
                },
                {
                    "claim_id": "claim_narrative",
                    "target_id": "narrative_2",
                    "claim_text": "This method is preferable to naive counting.",
                    "source_field": "analytical_narrative",
                    "disposition": "unsupported",
                    "support_basis": "pipeline_artifact",
                    "artifact_refs": [],
                    "reasoning": "The supplied artifacts do not support this normative comparison.",
                },
                {
                    "claim_id": "claim_entailed",
                    "target_id": "narrative_3",
                    "claim_text": "The comparative support values are tied.",
                    "source_field": "analytical_narrative",
                    "disposition": "entailed",
                    "support_basis": "pipeline_artifact",
                    "artifact_refs": ["bayesian"],
                    "artifact_locators": [
                        {"artifact_ref": "bayesian", "json_pointer": "/posteriors/0"}
                    ],
                    "reasoning": "The deterministic update records tied values.",
                },
            ],
            "overall_assessment": "Two terminal claims require source-bounded correction.",
        }
    )

    plan = build_terminal_repair_plan(review)

    assert [(item.target_kind, item.target_id) for item in plan.directives] == [
        ("stage", "stage_s4"),
        ("synthesis", "narrative_2"),
    ]
    assert plan.directives[0].evidence_ids == ["e1"]
    assert "unresolved direction" in plan.directives[0].accepted_statement
    assert plan.directives[0].required_disposition.startswith("Narrow")
    assert plan.directives[1].required_disposition.startswith("Delete")
    assert "without replacement" in plan.directives[1].required_disposition
    assert all(
        "preferable to naive counting" not in item.accepted_statement
        for item in plan.directives
    )


def test_terminal_repair_uses_phase_specific_execution_contexts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered: list[str] = []

    class _PhaseContext:
        def __init__(self, phase: str) -> None:
            self.phase = phase

        def __enter__(self) -> None:
            entered.append(self.phase)

        def __exit__(self, *_args: object) -> None:
            return None

    monkeypatch.setattr(
        terminal_repair,
        "run_mechanism_trace",
        lambda *args, **kwargs: "new trace",
    )
    monkeypatch.setattr(
        terminal_repair,
        "resolve_mechanism_audit",
        lambda *args, **kwargs: ("audited trace", "new audit"),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_synthesize",
        lambda *args, **kwargs: _Synthesis(),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_central_claim_review",
        lambda *args, **kwargs: _Review(status="accepted"),
    )

    run_frozen_terminal_repair(
        _runner_baseline(),
        _constraint(),
        model="test-model",
        trace_id="terminal-context-test",
        phase_context_factory=lambda phase: _PhaseContext(phase),
    )

    assert entered == [
        "mechanism",
        "mechanism_audit",
        "synthesis",
        "central_claim_review",
    ]


def test_synthesis_only_terminal_repair_preserves_mechanism_lineage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered: list[str] = []

    class _PhaseContext:
        def __init__(self, phase: str) -> None:
            self.phase = phase

        def __enter__(self) -> None:
            entered.append(self.phase)

        def __exit__(self, *_args: object) -> None:
            return None

    synthesis_directive = _multi_target_plan().directives[-1]
    plan = TerminalRepairPlan(directives=[synthesis_directive])
    baseline = _runner_baseline()

    def unexpected_mechanism_call(*_args, **_kwargs):
        raise AssertionError("synthesis-only repair regenerated the mechanism")

    monkeypatch.setattr(
        terminal_repair,
        "run_mechanism_trace",
        unexpected_mechanism_call,
    )
    monkeypatch.setattr(
        terminal_repair,
        "resolve_mechanism_audit",
        unexpected_mechanism_call,
    )
    monkeypatch.setattr(
        terminal_repair,
        "require_mechanism_audit_integrity",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_synthesize",
        lambda *_args, **_kwargs: _Synthesis(),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_central_claim_review",
        lambda *_args, **_kwargs: _Review(status="accepted"),
    )

    outcome = run_frozen_terminal_repair(
        baseline,
        plan,
        model="test-model",
        trace_id="synthesis-only-terminal-test",
        phase_context_factory=lambda phase: _PhaseContext(phase),
    )

    assert entered == ["synthesis", "central_claim_review"]
    assert outcome.result.mechanism_trace == baseline.result.mechanism_trace
    assert (
        outcome.result.mechanism_audit_resolution
        == baseline.result.mechanism_audit_resolution
    )
    assert outcome.result.synthesis == _Synthesis()


def test_central_claim_review_binds_to_audited_testing_not_raw_testing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """require_publishable_result validates the review against
    result.audited_testing (effective_testing or testing). If the review
    itself were computed against raw testing while effective_testing
    differs, the manifest hash check at publish time would fail even though
    the review content is otherwise accepted - exactly the failure this
    guards against."""

    plan = TerminalRepairPlan(directives=[_multi_target_plan().directives[-1]])
    result = _RunnerFixture(testing="raw tests", effective_testing="audited tests")
    baseline = FrozenTerminalBaseline(
        result=result,
        immutable_field_sha256=immutable_terminal_field_hashes(result),
    )
    observed_testing: list[object] = []

    monkeypatch.setattr(
        terminal_repair,
        "require_mechanism_audit_integrity",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_terminal_prose_patch",
        lambda *_args, **_kwargs: "typed patch",
    )
    monkeypatch.setattr(
        terminal_repair,
        "apply_terminal_prose_patch",
        lambda mechanism, _synthesis, _plan, _patch: (mechanism, _Synthesis()),
    )

    def capture_review(*_args: object, **kwargs: object) -> _Review:
        observed_testing.append(kwargs["testing"])
        return _Review(status="accepted")

    monkeypatch.setattr(terminal_repair, "run_central_claim_review", capture_review)

    run_frozen_terminal_repair(
        baseline,
        plan,
        model="test-model",
        trace_id="audited-testing-binding-test",
        surgical_synthesis_repair=True,
    )

    assert observed_testing == ["audited tests"]


def test_surgical_synthesis_repair_patches_only_rejected_prose(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered: list[str] = []
    plan = TerminalRepairPlan(directives=[_multi_target_plan().directives[-1]])
    baseline = _runner_baseline()

    class _PhaseContext:
        def __init__(self, phase: str) -> None:
            self.phase = phase

        def __enter__(self) -> None:
            entered.append(self.phase)

        def __exit__(self, *_args: object) -> None:
            return None

    monkeypatch.setattr(
        terminal_repair,
        "require_mechanism_audit_integrity",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_terminal_prose_patch",
        lambda *_args, **_kwargs: "typed patch",
    )
    monkeypatch.setattr(
        terminal_repair,
        "apply_terminal_prose_patch",
        lambda mechanism, _synthesis, _plan, _patch: (mechanism, _Synthesis()),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_synthesize",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("surgical repair regenerated the full synthesis")
        ),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_central_claim_review",
        lambda *_args, **_kwargs: _Review(status="accepted"),
    )

    outcome = run_frozen_terminal_repair(
        baseline,
        plan,
        model="test-model",
        trace_id="surgical-synthesis-terminal-test",
        surgical_synthesis_repair=True,
        phase_context_factory=lambda phase: _PhaseContext(phase),
    )

    assert entered == ["synthesis", "central_claim_review"]
    assert outcome.result.mechanism_trace == baseline.result.mechanism_trace
    assert outcome.result.synthesis == _Synthesis()


def test_surgical_synthesis_repair_rejects_mechanism_targets_before_any_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PT-CONTRACT-005: the prose patch may not rewrite audited mechanism prose.

    This test previously asserted the defect itself: a mixed stage + synthesis
    plan returned a patched mechanism trace while ``mechanism_audit_resolution``
    still described the pre-patch lineage. In
    ``plan050-normal-route-psychosisbank-20260924`` that published edges e4/e5
    that no mechanism audit had judged, with status ``accepted``. The plan is now
    rejected before any model call, so the normal route blocks loudly instead.
    """

    plan = TerminalRepairPlan(
        directives=[_multi_target_plan().directives[0], _multi_target_plan().directives[-1]]
    )
    baseline = _runner_baseline()

    def fail_if_called(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("mechanism-target prose patch reached a model call")

    for name in (
        "run_mechanism_trace",
        "resolve_mechanism_audit",
        "run_terminal_prose_patch",
        "run_synthesize",
        "run_central_claim_review",
    ):
        monkeypatch.setattr(terminal_repair, name, fail_if_called)
    monkeypatch.setattr(
        terminal_repair,
        "require_mechanism_audit_integrity",
        lambda *_args, **_kwargs: None,
    )

    with pytest.raises(ValueError, match="cannot change the audited mechanism trace"):
        run_frozen_terminal_repair(
            baseline,
            plan,
            model="test-model",
            trace_id="surgical-mixed-terminal-test",
            surgical_synthesis_repair=True,
        )


def test_synthesis_only_patch_that_changes_mechanism_prose_fails_loud(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan = TerminalRepairPlan(directives=[_multi_target_plan().directives[-1]])
    baseline = _runner_baseline()
    monkeypatch.setattr(
        terminal_repair,
        "require_mechanism_audit_integrity",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_terminal_prose_patch",
        lambda *_args, **_kwargs: "typed patch",
    )
    monkeypatch.setattr(
        terminal_repair,
        "apply_terminal_prose_patch",
        lambda _mechanism, _synthesis, _plan, _patch: ("patched trace", _Synthesis()),
    )

    with pytest.raises(ValueError, match="changed mechanism prose"):
        run_frozen_terminal_repair(
            baseline,
            plan,
            model="test-model",
            trace_id="synthesis-only-mutation-test",
            surgical_synthesis_repair=True,
        )


def test_surgical_mechanism_repair_reuses_accepted_trace_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan = TerminalRepairPlan(directives=[_multi_target_plan().directives[1]])
    baseline = _runner_baseline()
    audited_trace = MechanismTraceResult.model_construct()
    audit_resolution = MechanismAuditResolution.model_construct()
    seen_candidate: list[object] = []

    def fail_if_called(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("surgical mechanism repair regenerated the full DAG")

    def fake_audit(candidate: object, *_args: object, **_kwargs: object):
        seen_candidate.append(candidate)
        return audited_trace, audit_resolution

    monkeypatch.setattr(terminal_repair, "run_mechanism_trace", fail_if_called)
    monkeypatch.setattr(terminal_repair, "resolve_mechanism_audit", fake_audit)
    monkeypatch.setattr(
        terminal_repair,
        "run_synthesize",
        lambda *_args, **_kwargs: _Synthesis(),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_central_claim_review",
        lambda *_args, **_kwargs: _Review(status="accepted"),
    )

    outcome = run_frozen_terminal_repair(
        baseline,
        plan,
        model="test-model",
        trace_id="surgical-mechanism-terminal-test",
        surgical_mechanism_repair=True,
    )

    assert seen_candidate == [baseline.result.mechanism_trace]
    assert outcome.result.mechanism_trace == audited_trace
    assert outcome.result.mechanism_audit_resolution == audit_resolution


def test_surgical_mechanism_repair_rejects_surgical_synthesis_repair_combo() -> None:
    plan = TerminalRepairPlan(directives=[_multi_target_plan().directives[1]])
    with pytest.raises(ValueError, match="mutually exclusive"):
        run_frozen_terminal_repair(
            _runner_baseline(),
            plan,
            model="test-model",
            trace_id="surgical-combo-test",
            surgical_mechanism_repair=True,
            surgical_synthesis_repair=True,
        )


def test_surgical_mechanism_repair_rejects_supplied_mechanism_candidate() -> None:
    plan = TerminalRepairPlan(directives=[_multi_target_plan().directives[1]])
    with pytest.raises(ValueError, match="cannot also receive a replacement"):
        run_frozen_terminal_repair(
            _runner_baseline(),
            plan,
            model="test-model",
            trace_id="surgical-candidate-test",
            surgical_mechanism_repair=True,
            mechanism_candidate=MechanismTraceResult.model_construct(),
        )


def test_surgical_mechanism_repair_requires_a_mechanism_directive() -> None:
    plan = TerminalRepairPlan(directives=[_multi_target_plan().directives[-1]])
    with pytest.raises(ValueError, match="requires at least one stage or"):
        run_frozen_terminal_repair(
            _runner_baseline(),
            plan,
            model="test-model",
            trace_id="surgical-no-mechanism-test",
            surgical_mechanism_repair=True,
        )


def test_terminal_repair_uses_one_no_retry_independent_audit(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    calls: dict[str, object] = {}
    candidate = MechanismTraceResult.model_construct()
    audited_trace = MechanismTraceResult.model_construct()
    audit_resolution = MechanismAuditResolution.model_construct()

    def fake_mechanism(*args, **kwargs):
        calls["mechanism_context"] = kwargs["critic_context"]
        calls["mechanism_num_retries"] = kwargs["num_retries"]
        calls["mechanism_validation_repair_attempts"] = kwargs[
            "validation_repair_attempts"
        ]
        calls["mechanism_validation_artifact_dir"] = kwargs[
            "validation_artifact_dir"
        ]
        return candidate

    def fake_audit(*args, **kwargs):
        calls["repair_attempts"] = kwargs["repair_attempts"]
        calls["initial_repair_context"] = kwargs["initial_repair_context"]
        calls["audit_num_retries"] = kwargs["audit_num_retries"]
        calls["audit_validation_repair_attempts"] = kwargs[
            "audit_validation_repair_attempts"
        ]
        calls["analyst_num_retries"] = kwargs["analyst_num_retries"]
        return audited_trace, audit_resolution

    def fake_synthesis(*args, **kwargs):
        calls["synthesis_num_retries"] = kwargs["num_retries"]
        calls["synthesis_repair_context"] = kwargs["terminal_repair_context"]
        return _Synthesis()

    def fake_review(*args, **kwargs):
        calls["review_num_retries"] = kwargs["num_retries"]
        calls["carry_forward"] = kwargs["carry_forward"]
        return _Review(status="accepted")

    monkeypatch.setattr(terminal_repair, "run_mechanism_trace", fake_mechanism)
    monkeypatch.setattr(terminal_repair, "resolve_mechanism_audit", fake_audit)
    monkeypatch.setattr(terminal_repair, "run_synthesize", fake_synthesis)
    monkeypatch.setattr(terminal_repair, "run_central_claim_review", fake_review)

    outcome = run_frozen_terminal_repair(
        _runner_baseline(),
        _constraint(),
        model="test-model",
        trace_id="terminal-test",
        output_dir=tmp_path,
        initial_review=_Review(status="blocked"),  # type: ignore[arg-type]
    )

    assert calls["repair_attempts"] == 0
    assert calls["mechanism_num_retries"] == 0
    assert calls["mechanism_validation_repair_attempts"] == 1
    assert calls["mechanism_validation_artifact_dir"] == str(tmp_path)
    assert calls["audit_num_retries"] == 0
    assert calls["audit_validation_repair_attempts"] == 2
    assert calls["analyst_num_retries"] == 0
    assert calls["synthesis_num_retries"] == 0
    assert "No target-scoped constraints apply" in str(
        calls["synthesis_repair_context"]
    )
    assert calls["review_num_retries"] == 0
    carry_forward = calls["carry_forward"]
    assert carry_forward is not None
    assert carry_forward.review.status == "blocked"
    assert "scope of agreement is unclear" in str(calls["mechanism_context"])
    audit_context = calls["initial_repair_context"]
    audit_constraint = audit_context.constraints[0]
    assert "scope of agreement is unclear" in audit_constraint.finding_basis.lower()
    assert "advance-concerted movement" in audit_constraint.required_action
    assert outcome.result.mechanism_trace is audited_trace
    assert outcome.result.synthesis == _Synthesis()
    assert (tmp_path / "central_claim_review.json").is_file()


def test_terminal_repair_propagates_explicit_retry_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: list[int] = []

    def capture(*args, **kwargs):
        observed.append(kwargs["num_retries"])
        return "new trace"

    def capture_audit(*args, **kwargs):
        observed.extend(
            [kwargs["audit_num_retries"], kwargs["analyst_num_retries"]]
        )
        return "audited trace", "new audit"

    def capture_synthesis(*args, **kwargs):
        observed.append(kwargs["num_retries"])
        return _Synthesis()

    def capture_review(*args, **kwargs):
        observed.append(kwargs["num_retries"])
        return _Review(status="accepted")

    monkeypatch.setattr(terminal_repair, "run_mechanism_trace", capture)
    monkeypatch.setattr(terminal_repair, "resolve_mechanism_audit", capture_audit)
    monkeypatch.setattr(terminal_repair, "run_synthesize", capture_synthesis)
    monkeypatch.setattr(terminal_repair, "run_central_claim_review", capture_review)

    run_frozen_terminal_repair(
        _runner_baseline(),
        _constraint(),
        model="test-model",
        trace_id="terminal-retry-test",
        terminal_num_retries=2,
    )

    assert observed == [2, 2, 2, 2, 2]


def test_terminal_repair_propagates_explicit_mechanism_repair_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: dict[str, int] = {}

    monkeypatch.setattr(
        terminal_repair,
        "run_mechanism_trace",
        lambda *args, **kwargs: "new trace",
    )

    def capture_audit(*args, **kwargs):
        observed["repair_attempts"] = kwargs["repair_attempts"]
        return "audited trace", "new audit"

    monkeypatch.setattr(terminal_repair, "resolve_mechanism_audit", capture_audit)
    monkeypatch.setattr(
        terminal_repair,
        "run_synthesize",
        lambda *args, **kwargs: _Synthesis(),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_central_claim_review",
        lambda *args, **kwargs: _Review(status="accepted"),
    )

    run_frozen_terminal_repair(
        _runner_baseline(),
        _constraint(),
        model="test-model",
        trace_id="terminal-repair-budget-test",
        terminal_mechanism_repair_attempts=1,
    )

    assert observed == {"repair_attempts": 1}


@pytest.mark.parametrize("invalid", [-1, True, 1.5])
def test_terminal_repair_rejects_invalid_retry_budget(invalid: object) -> None:
    with pytest.raises(ValueError, match="terminal_num_retries"):
        run_frozen_terminal_repair(
            _runner_baseline(),
            _constraint(),
            model="test-model",
            trace_id="terminal-retry-test",
            terminal_num_retries=invalid,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("invalid", [-1, True, 1.5])
def test_terminal_repair_rejects_invalid_mechanism_repair_budget(
    invalid: object,
) -> None:
    with pytest.raises(ValueError, match="terminal_mechanism_repair_attempts"):
        run_frozen_terminal_repair(
            _runner_baseline(),
            _constraint(),
            model="test-model",
            trace_id="terminal-repair-budget-test",
            terminal_mechanism_repair_attempts=invalid,  # type: ignore[arg-type]
        )


def test_terminal_audit_context_is_stable_and_binding() -> None:
    first = build_terminal_audit_context(_constraint())
    second = build_terminal_audit_context(_constraint())

    assert first == second
    assert len(first.constraints) == 1
    constraint = first.constraints[0]
    assert constraint.originating_attempt == 0
    assert constraint.constraint_type == "enforce_terminal_constraint"
    assert constraint.target_id == "stage_s2"
    assert constraint.basis_sha256 == mechanism_repair_constraint_sha256(constraint)
    assert constraint.constraint_id == f"mrc_{constraint.basis_sha256[:24]}"


def test_terminal_audit_context_hashes_non_ascii_text_consistently() -> None:
    source = _constraint().model_copy(
        update={"accepted_statement": "Actors reported a concerted avancée."}
    )

    constraint = build_terminal_audit_context(source).constraints[0]

    assert constraint.basis_sha256 == mechanism_repair_constraint_sha256(constraint)


def test_terminal_repair_retains_blocked_claim_review_without_another_repair(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    mechanism_calls = 0
    candidate = MechanismTraceResult.model_construct()
    audited_trace = MechanismTraceResult.model_construct()
    audit_resolution = MechanismAuditResolution.model_construct()

    def fake_mechanism(*args, **kwargs):
        nonlocal mechanism_calls
        mechanism_calls += 1
        return candidate

    monkeypatch.setattr(terminal_repair, "run_mechanism_trace", fake_mechanism)
    monkeypatch.setattr(
        terminal_repair,
        "resolve_mechanism_audit",
        lambda *args, **kwargs: (audited_trace, audit_resolution),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_synthesize",
        lambda *args, **kwargs: _Synthesis(),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_central_claim_review",
        lambda *args, **kwargs: _Review(status="blocked"),
    )

    with pytest.raises(ValueError, match="central-claim review blocked"):
        run_frozen_terminal_repair(
            _runner_baseline(),
            _constraint(),
            model="test-model",
            trace_id="terminal-test",
            output_dir=tmp_path,
        )

    assert mechanism_calls == 1
    assert (tmp_path / "central_claim_review.json").is_file()


def test_terminal_repair_resumes_completed_semantic_stages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    candidate = MechanismTraceResult.model_construct()
    audit = MechanismAuditResolution.model_construct()
    synthesis = SynthesisResult.model_construct()

    monkeypatch.setattr(
        terminal_repair,
        "run_mechanism_trace",
        lambda *args, **kwargs: pytest.fail("resume must not invoke producer"),
    )
    monkeypatch.setattr(
        terminal_repair,
        "resolve_mechanism_audit",
        lambda *args, **kwargs: pytest.fail("resume must not invoke audit"),
    )
    monkeypatch.setattr(
        terminal_repair,
        "require_mechanism_audit_integrity",
        lambda *args, **kwargs: audit,
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_synthesize",
        lambda *args, **kwargs: pytest.fail("resume must not invoke synthesis"),
    )
    monkeypatch.setattr(
        terminal_repair,
        "run_central_claim_review",
        lambda *args, **kwargs: _Review(status="accepted"),
    )

    outcome = run_frozen_terminal_repair(
        _runner_baseline(),
        _constraint(),
        model="test-model",
        trace_id="terminal-resume",
        mechanism_candidate=candidate,
        mechanism_audit_resolution=audit,
        synthesis=synthesis,
    )

    assert outcome.result.mechanism_trace is candidate
    assert outcome.result.mechanism_audit_resolution is audit
    assert outcome.result.synthesis is synthesis


# --- Plan 051: bounded normal-route terminal claim repair loop -----------------


class _LoopResult(BaseModel):
    tag: str
    central_claim_review: object | None = None


def _blocked_review(target_id: str) -> CentralClaimEntailmentReview:
    return CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_bad",
                    "target_id": target_id,
                    "claim_text": "This method is preferable to naive counting.",
                    "source_field": "analytical_narrative",
                    "disposition": "unsupported",
                    "support_basis": "pipeline_artifact",
                    "artifact_refs": [],
                    "reasoning": "The supplied artifacts do not support this comparison.",
                },
                {
                    "claim_id": "claim_ok",
                    "target_id": "narrative_9",
                    "claim_text": "The comparative support values are tied.",
                    "source_field": "analytical_narrative",
                    "disposition": "entailed",
                    "support_basis": "pipeline_artifact",
                    "artifact_refs": ["bayesian"],
                    "artifact_locators": [
                        {"artifact_ref": "bayesian", "json_pointer": "/posteriors/0"}
                    ],
                    "reasoning": "The deterministic update records tied values.",
                },
            ],
            "overall_assessment": "One terminal claim requires source-bounded correction.",
        }
    )


def _accepted_review() -> CentralClaimEntailmentReview:
    payload = _blocked_review("narrative_2").model_dump(mode="json")
    payload["status"] = "accepted"
    payload["claims"] = payload["claims"][1:]
    payload["overall_assessment"] = "Every terminal claim is entailed by its support."
    return CentralClaimEntailmentReview.model_validate(payload)


def _record_rounds(monkeypatch: pytest.MonkeyPatch, responses: list[object]):
    calls: list[dict[str, object]] = []

    def fake_repair(baseline, plan, **kwargs):
        calls.append({"baseline": baseline, "plan": plan, **kwargs})
        response = responses[len(calls) - 1]
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(terminal_repair, "run_frozen_terminal_repair", fake_repair)
    monkeypatch.setattr(
        terminal_repair, "frozen_terminal_baseline", lambda result: result
    )
    return calls


def test_bounded_claim_repair_feeds_each_round_the_previous_state(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    first_review = _blocked_review("narrative_2")
    second_review = _blocked_review("narrative_4")
    round_one = _LoopResult(tag="round-1", central_claim_review=second_review)
    round_two = _LoopResult(tag="round-2", central_claim_review=_accepted_review())
    calls = _record_rounds(
        monkeypatch,
        [
            terminal_repair.TerminalRepairBlocked(
                "blocked", candidate=round_one, review=second_review  # type: ignore[arg-type]
            ),
            terminal_repair.TerminalRepairOutcome(
                result=round_two, constraint=_constraint()  # type: ignore[arg-type]
            ),
        ],
    )

    outcome = terminal_repair.run_bounded_terminal_claim_repair(
        _LoopResult(tag="initial"),  # type: ignore[arg-type]
        first_review,
        attempts=3,
        model="test-model",
        trace_id="loop",
        output_dir=tmp_path,
    )

    assert len(calls) == 2
    assert outcome.rounds_run == 2
    assert outcome.failure is None
    assert outcome.review.status == "accepted"
    assert outcome.result.tag == "round-2"  # type: ignore[attr-defined]
    # Each round starts from the last round's patched prose and hands its review
    # to the re-review, which is what makes carry-forward possible.
    assert calls[0]["baseline"].tag == "initial"  # type: ignore[attr-defined]
    assert calls[0]["initial_review"] is first_review
    assert calls[1]["baseline"].tag == "round-1"  # type: ignore[attr-defined]
    assert calls[1]["initial_review"] is second_review
    assert all(call["surgical_synthesis_repair"] is True for call in calls)
    assert [
        [directive.target_id for directive in call["plan"].directives]  # type: ignore[attr-defined]
        for call in calls
    ] == [["narrative_2"], ["narrative_4"]]
    assert (tmp_path / "terminal_repair_1" / "terminal_repair_plan.json").is_file()
    assert (tmp_path / "terminal_repair_2" / "terminal_repair_plan.json").is_file()
    assert not (tmp_path / "terminal_repair_3").exists()


def test_bounded_claim_repair_never_exceeds_configured_rounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    still_blocked = _blocked_review("narrative_2")
    calls = _record_rounds(
        monkeypatch,
        [
            terminal_repair.TerminalRepairBlocked(
                "blocked",
                candidate=_LoopResult(tag=f"round-{index}"),  # type: ignore[arg-type]
                review=still_blocked,
            )
            for index in (1, 2, 3)
        ],
    )

    outcome = terminal_repair.run_bounded_terminal_claim_repair(
        _LoopResult(tag="initial"),  # type: ignore[arg-type]
        _blocked_review("narrative_2"),
        attempts=2,
        model=None,
        trace_id="loop",
    )

    assert len(calls) == 2
    assert outcome.rounds_run == 2
    assert outcome.review.status == "blocked"
    assert outcome.failure is None


def test_bounded_claim_repair_zero_attempts_makes_no_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _record_rounds(monkeypatch, [])
    review = _blocked_review("narrative_2")

    outcome = terminal_repair.run_bounded_terminal_claim_repair(
        _LoopResult(tag="initial"),  # type: ignore[arg-type]
        review,
        attempts=0,
        model=None,
        trace_id="loop",
    )

    assert calls == []
    assert outcome.rounds_run == 0
    assert outcome.review is review


def test_bounded_claim_repair_keeps_last_good_state_when_a_round_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _record_rounds(
        monkeypatch, [ValueError("prose patch changed an unnamed target")]
    )
    review = _blocked_review("narrative_2")

    outcome = terminal_repair.run_bounded_terminal_claim_repair(
        _LoopResult(tag="initial"),  # type: ignore[arg-type]
        review,
        attempts=2,
        model=None,
        trace_id="loop",
    )

    assert len(calls) == 1
    assert outcome.review is review
    assert outcome.result.tag == "initial"  # type: ignore[attr-defined]
    assert outcome.failure == (
        "terminal repair round 1 failed: prose patch changed an unnamed target"
    )


@pytest.mark.parametrize("invalid", [-1, True, 1.0])
def test_bounded_claim_repair_rejects_invalid_attempts(invalid: object) -> None:
    with pytest.raises(ValueError, match="non-negative integer"):
        terminal_repair.run_bounded_terminal_claim_repair(
            _LoopResult(tag="initial"),  # type: ignore[arg-type]
            _blocked_review("narrative_2"),
            attempts=invalid,  # type: ignore[arg-type]
            model=None,
            trace_id="loop",
        )


def _mechanism_blocked_review() -> CentralClaimEntailmentReview:
    """The Plan 050 Romania r4 shape: a flagged claim on mechanism edge prose."""

    payload = _blocked_review("edge_relationship_e2").model_dump(mode="json")
    payload["claims"][0]["source_field"] = "mechanism_unresolved"
    payload["claims"][0]["claim_text"] = "The barricade was destroyed during violent intervention"
    return CentralClaimEntailmentReview.model_validate(payload)


def test_bounded_route_repairs_flagged_mechanism_prose_through_an_audit(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """PT-PORT-017: on the bounded route a flagged stage/transition is re-audited,
    never prose-patched (PT-CONTRACT-005)."""

    calls = _record_rounds(
        monkeypatch,
        [
            terminal_repair.TerminalRepairOutcome(
                result=_LoopResult(tag="audited", central_claim_review=_accepted_review()),  # type: ignore[arg-type]
                constraint=_constraint(),  # type: ignore[arg-type]
            )
        ],
    )
    outcome = terminal_repair.run_bounded_terminal_claim_repair(
        _LoopResult(tag="initial"),  # type: ignore[arg-type]
        _mechanism_blocked_review(),
        attempts=1,
        model="test-model",
        trace_id="loop",
        output_dir=tmp_path,
        mechanism_audit_route="bounded",
    )
    assert outcome.review.status == "accepted"
    assert calls[0]["surgical_mechanism_repair"] is True
    assert calls[0]["surgical_synthesis_repair"] is False
    assert calls[0]["mechanism_audit_route"] == "bounded"


def test_synthesis_only_rounds_stay_prose_patches_on_the_bounded_route(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    calls = _record_rounds(
        monkeypatch,
        [
            terminal_repair.TerminalRepairOutcome(
                result=_LoopResult(tag="patched", central_claim_review=_accepted_review()),  # type: ignore[arg-type]
                constraint=_constraint(),  # type: ignore[arg-type]
            )
        ],
    )
    terminal_repair.run_bounded_terminal_claim_repair(
        _LoopResult(tag="initial"),  # type: ignore[arg-type]
        _blocked_review("narrative_2"),
        attempts=1,
        model="test-model",
        trace_id="loop",
        output_dir=tmp_path,
        mechanism_audit_route="bounded",
    )
    assert calls[0]["surgical_synthesis_repair"] is True
    assert calls[0]["surgical_mechanism_repair"] is False


def test_legacy_route_keeps_refusing_to_prose_patch_mechanism_targets(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    calls = _record_rounds(monkeypatch, [ValueError("prose-patch terminal repair cannot change the audited mechanism trace")])
    outcome = terminal_repair.run_bounded_terminal_claim_repair(
        _LoopResult(tag="initial"),  # type: ignore[arg-type]
        _mechanism_blocked_review(),
        attempts=1,
        model="test-model",
        trace_id="loop",
        output_dir=tmp_path,
    )
    assert calls[0]["surgical_synthesis_repair"] is True
    assert outcome.failure is not None and "cannot change the audited mechanism" in outcome.failure

