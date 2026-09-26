"""Independent mechanism semantic-audit contracts and correction tests."""

import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest

from pt.causal_report import render_mechanism_audit
from pt.frozen_terminal_repair import (
    TerminalRepairConstraint,
    build_terminal_audit_context,
)
from pt.pass_mechanism_audit import (
    MechanismAuditBlockedError,
    _bounded_mechanism_critic_prompt,
    _render_mechanism_critic_prompt,
    apply_mechanism_critique,
    build_mechanism_discriminator_context,
    build_mechanism_repair_context,
    discriminator_resolution_sha256,
    mechanism_repair_constraint_sha256,
    mechanism_trace_sha256,
    normalize_mechanism_edge_dispositions,
    require_complete_publication_edge_reasoning,
    require_mechanism_audit_integrity,
    require_mechanism_critique_integrity,
    run_mechanism_edge_prose_audit,
    run_mechanism_critic,
)
from pt.mechanism_repair import resolve_mechanism_audit
from pt.schemas import (
    DiscriminatorAudit,
    DiscriminatorAuditAttempt,
    DiscriminatorAuditResolution,
    MechanismAuditAttempt,
    MechanismAuditResolution,
    MechanismCritique,
    MechanismEdgeJudgment,
    MechanismOmissionFinding,
    MechanismRepairConstraint,
    MechanismRepairConstraintJudgment,
    MechanismRepairContext,
    MechanismStageJudgment,
    MechanismTraceResult,
    RejectedDiscriminatorJudgment,
)
from test_mechanism_trace import _extraction, _space, _trace
from test_pipeline_integration import (
    _make_accepted_discriminator_resolution,
    _make_adequate_partition,
    _make_extraction,
    _make_hypothesis_space,
    _make_mechanism_audit_resolution,
    _make_mechanism_trace,
    _make_testing,
)


def _critique(
    *,
    weaken_edge: str | None = None,
    trace=None,
) -> MechanismCritique:
    trace = trace or _trace()
    edge_judgments = []
    for edge in trace.edges:
        if edge.edge_id == weaken_edge:
            edge_judgments.append(
                MechanismEdgeJudgment(
                    edge_id=edge.edge_id,
                    disposition="weaken",
                    recommended_status="observed_sequence",
                    evidence_assessment="temporal_order_only",
                    reasoning=(
                        "The cited passages establish succession but do not show "
                        "that resistance produced coercive closure."
                    ),
                )
            )
        else:
            edge_judgments.append(
                MechanismEdgeJudgment(
                    edge_id=edge.edge_id,
                    disposition="accepted",
                    recommended_status=edge.status,
                    evidence_assessment=(
                        "direct_transition"
                        if edge.status == "supported_causal_link"
                        else "temporal_order_only"
                        if edge.status == "observed_sequence"
                        else "absent"
                    ),
                    reasoning="The proposed status does not exceed the supplied corpus trace.",
                    missing_test=edge.missing_test,
                )
            )
    return MechanismCritique(
        mechanism_trace_sha256=mechanism_trace_sha256(trace),
        stage_judgments=[
            MechanismStageJudgment(
                stage_id=stage.stage_id,
                disposition="accepted",
                reasoning="The stage is bounded to a cited trace or frozen missing test.",
                recommendation="Retain this stage.",
            )
            for stage in trace.stages
        ],
        edge_judgments=edge_judgments,
        recommended_established_summary=(
            "The accepted corpus establishes initiation, resistance, and coercive closure."
        ),
        recommended_unresolved_summary=(
            "The later allocation of control remains unresolved in the accepted corpus."
        ),
        overall_assessment=(
            "The DAG is adequate given the corpus after any listed conservative weakening."
        ),
    )


def _live_critique(trace: MechanismTraceResult) -> MechanismCritique:
    """Return a live-call fixture satisfying the complete publication contract."""

    critique = _make_mechanism_audit_resolution(trace).final_critique.model_copy(
        deep=True
    )
    edge_by_id = {edge.edge_id: edge for edge in trace.edges}
    for judgment in critique.edge_judgments:
        judgment.replacement_reasoning = edge_by_id[judgment.edge_id].reasoning
    return critique


def test_focused_edge_prose_audit_requests_only_one_edge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace = _trace()
    edge = trace.edges[0]
    captured: dict[str, object] = {}

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs
        captured.update(
            prompt=prompt,
            task=task,
            trace_id=trace_id,
            fields=set(response_model.model_fields),
        )
        return response_model.model_validate(
            {
                "mechanism_trace_sha256": mechanism_trace_sha256(trace),
                "edge_id": edge.edge_id,
                "relationship_disposition": "accepted",
                "relationship_reasoning": (
                    "The cited observations directly support the displayed sequence."
                ),
                "evidence_ids": edge.evidence_ids,
                "edge_judgment": {
                    "edge_id": edge.edge_id,
                    "disposition": "accepted",
                    "recommended_status": edge.status,
                    "evidence_assessment": "direct_transition",
                    "reasoning": "The supplied trace supports the retained edge status.",
                    "replacement_reasoning": edge.reasoning,
                    "missing_test": edge.missing_test,
                },
                "repair_constraint_judgments": [],
                "overall_assessment": "The changed displayed edge is source-grounded.",
            }
        )

    monkeypatch.setattr("pt.pass_mechanism_audit.call_llm", fake_call)
    audit = run_mechanism_edge_prose_audit(
        trace,
        _extraction(),
        edge_id=edge.edge_id,
        repair_context=MechanismRepairContext(constraints=[]),
        model="reviewer",
        trace_id="focused-edge",
    )

    assert audit.edge_id == edge.edge_id
    assert captured["task"] == "process_tracing.mechanism_edge_prose_audit"
    assert captured["trace_id"] == "focused-edge"
    assert captured["fields"] == {
        "mechanism_trace_sha256",
        "edge_id",
        "relationship_disposition",
        "relationship_reasoning",
        "evidence_ids",
        "edge_judgment",
        "repair_constraint_judgments",
        "overall_assessment",
    }
    assert "Judge this edge only" in str(captured["prompt"])


def _with_satisfied_constraint_judgments(
    critique: MechanismCritique,
    context,
    trace,
) -> MechanismCritique:
    stage_by_id = {stage.stage_id: stage for stage in trace.stages}
    judgments = []
    for constraint in context.constraints:
        stage_ids: list[str] = []
        edge_ids: list[str] = []
        if constraint.target_kind == "stage" and constraint.target_id in stage_by_id:
            stage_ids.append(constraint.target_id)
        for stage in trace.stages:
            if (
                set(constraint.prediction_ids).issubset(stage.prediction_ids)
                and set(constraint.evidence_ids).issubset(stage.evidence_ids)
                and stage.stage_id not in stage_ids
            ):
                stage_ids.append(stage.stage_id)
                break
        if constraint.target_kind == "transition":
            for edge in trace.edges:
                if set(constraint.evidence_ids).issubset(edge.evidence_ids):
                    edge_ids.append(edge.edge_id)
                    break
            for stage in trace.stages:
                if (
                    set(constraint.prediction_ids).issubset(stage.prediction_ids)
                    and stage.stage_id not in stage_ids
                ):
                    stage_ids.append(stage.stage_id)
                    break
        judgments.append(
            MechanismRepairConstraintJudgment(
                constraint_id=constraint.constraint_id,
                disposition="satisfied",
                satisfied_by_stage_ids=stage_ids,
                satisfied_by_edge_ids=edge_ids,
                reasoning=(
                    "The referenced candidate objects explicitly retain the "
                    "constraint's observed content and grounding."
                ),
            )
        )
    return critique.model_copy(
        update={"repair_constraint_judgments": judgments},
        deep=True,
    )


def _resolution_with_prior_rejection() -> DiscriminatorAuditResolution:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    terminal = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )
    candidate = terminal.final_audit.candidates[0]
    rejected_audit = DiscriminatorAudit(
        testing_sha256=terminal.final_audit.testing_sha256,
        candidates=[candidate],
        judgments=[
            RejectedDiscriminatorJudgment(
                disposition="rejected",
                candidate_id=candidate.candidate_id,
                evidence_id=candidate.evidence_id,
                h1_id=candidate.h1_id,
                h2_id=candidate.h2_id,
                failure_class="source_quote_mismatch",
                reasoning=(
                    "The exact quote does not distinguish the opposed predictions."
                ),
                repair_instruction=(
                    "Acquire a source that directly records the opposed mechanism trace."
                ),
            )
        ],
        reviewer_model="fixture-independent-auditor",
        summary="One proposed discriminator was rejected.",
    )
    return DiscriminatorAuditResolution(
        status="accepted",
        attempts=[
            DiscriminatorAuditAttempt(
                attempt=1,
                action="fixture_semantic_audit",
                testing_sha256=rejected_audit.testing_sha256,
                audit=rejected_audit,
            ),
            terminal.attempts[0].model_copy(
                update={"attempt": 2, "action": "fixture_terminal_enforcement"},
                deep=True,
            ),
        ],
        final_audit=terminal.final_audit,
    )


def test_compact_discriminator_context_preserves_decisions_without_corpus_prose() -> None:
    resolution = _resolution_with_prior_rejection()
    context = build_mechanism_discriminator_context(resolution)
    terminal = resolution.final_audit

    assert context.resolution_sha256 == discriminator_resolution_sha256(resolution)
    assert context.terminal_testing_sha256 == terminal.testing_sha256
    assert {item.candidate_id for item in context.accepted} == {
        item.candidate_id for item in terminal.candidates
    }
    assert len(context.prior_rejections) == 1
    assert context.prior_rejections[0].failure_class == "source_quote_mismatch"
    projected = context.model_dump_json()
    assert terminal.candidates[0].evidence_source_text not in projected
    assert terminal.candidates[0].h1_description not in projected
    assert terminal.candidates[0].h1_causal_mechanism not in projected


def test_compact_discriminator_context_is_byte_stable() -> None:
    resolution = _resolution_with_prior_rejection()
    first = build_mechanism_discriminator_context(resolution).model_dump_json()
    second = build_mechanism_discriminator_context(resolution).model_dump_json()
    assert first == second


def test_compact_discriminator_context_preserves_repeated_prior_identity() -> None:
    resolution = _resolution_with_prior_rejection()
    duplicate = resolution.attempts[0].model_copy(
        update={"attempt": 2, "action": "duplicate_fixture_attempt"},
        deep=True,
    )
    terminal = resolution.attempts[-1].model_copy(
        update={"attempt": 3},
        deep=True,
    )
    resolution.attempts = [resolution.attempts[0], duplicate, terminal]
    context = build_mechanism_discriminator_context(resolution)
    assert [item.attempt for item in context.prior_rejections] == [1, 2]


def test_mechanism_critic_rejects_stale_discriminator_before_llm_call() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )
    resolution.final_audit.testing_sha256 = "0" * 64

    with patch("pt.pass_mechanism_audit.call_llm") as call:
        with pytest.raises(ValueError, match="stale"):
            run_mechanism_critic(
                _make_mechanism_trace(),
                extraction,
                hypothesis_space,
                partition,
                testing,
                resolution,
            )
    call.assert_not_called()


def test_mechanism_critic_prompt_uses_compact_context() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )
    trace = _make_mechanism_trace()
    critique = _live_critique(trace)

    with patch(
        "pt.pass_mechanism_audit.call_llm",
        return_value=critique,
    ) as call:
        result = run_mechanism_critic(
            trace,
            extraction,
            hypothesis_space,
            partition,
            testing,
            resolution,
            trace_id="compact-context-fixture",
        )

    prompt = call.call_args.args[0]
    response_model = call.call_args.args[1]
    context = build_mechanism_discriminator_context(resolution)
    assert result == critique
    assert response_model.model_json_schema()["properties"][
        "mechanism_trace_sha256"
    ]["const"] == mechanism_trace_sha256(trace)
    assert context.resolution_sha256 in prompt
    assert "superseded by coherent likelihood repair" in prompt
    normalized_prompt = " ".join(prompt.split())
    assert "after applying your own permitted edge-status weakenings" in normalized_prompt
    assert "identify both the stage and edge" in normalized_prompt
    assert "not an immutable ID requirement" in normalized_prompt
    assert "Never return `unsatisfied` solely because" in prompt
    assert "deterministic applier can make" in normalized_prompt
    assert "publication-ready `replacement_reasoning`" in normalized_prompt
    assert "for every edge" in normalized_prompt
    assert "prevents producer prose from bypassing" in normalized_prompt
    assert "positive historical propositions" in normalized_prompt
    assert "Put analytical uncertainty in `recommended_status`" in normalized_prompt
    assert "compact enough to remain valid JSON" in normalized_prompt
    assert "one concise sentence for each stage or edge" in normalized_prompt
    assert "Concision never permits dropping a required judgment" in normalized_prompt
    assert resolution.final_audit.candidates[0].evidence_source_text not in (
        prompt.split("## Integrity-bound discriminator decision context", 1)[1]
    )
    assert len(context.model_dump_json()) < (
        len(resolution.model_dump_json()) * 0.25
    )


def test_mechanism_critic_transport_preserves_historical_prompt_when_safe() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )
    context = build_mechanism_discriminator_context(resolution)
    repair_context = MechanismRepairContext(constraints=[])
    expected = _render_mechanism_critic_prompt(
        _make_mechanism_trace(),
        extraction,
        hypothesis_space,
        context,
        repair_context,
        source_scope_context=None,
    )

    observed, compacted = _bounded_mechanism_critic_prompt(
        _make_mechanism_trace(),
        extraction,
        hypothesis_space,
        context,
        repair_context,
        source_scope_context=None,
    )

    assert compacted is False
    assert observed == expected


def test_mechanism_critic_transport_bounds_repeated_quote_and_rejection_prose() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )
    context = build_mechanism_discriminator_context(resolution)
    repair_context = MechanismRepairContext(constraints=[])
    for index, item in enumerate(extraction.evidence, start=1):
        item.source_span_id = f"span_{index}"
        item.source_quote = f"UNIQUE_AUDIT_QUOTE_{index}_" + ("Q" * 5_000)
    compact = _render_mechanism_critic_prompt(
        _make_mechanism_trace(),
        extraction,
        hypothesis_space,
        context,
        repair_context,
        source_scope_context=None,
        bounded_transport=True,
    )

    observed, compacted = _bounded_mechanism_critic_prompt(
        _make_mechanism_trace(),
        extraction,
        hypothesis_space,
        context,
        repair_context,
        source_scope_context=None,
        max_chars=len(compact),
    )

    assert compacted is True
    assert all(item.id in observed for item in extraction.evidence)
    assert all(item.source_span_id in observed for item in extraction.evidence)
    assert "UNIQUE_AUDIT_QUOTE_" not in observed
    assert "Complete discriminator decision inventory" in observed
    assert context.resolution_sha256 in observed


def test_mechanism_critic_transport_fails_locally_if_compact_is_oversized() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )

    with pytest.raises(ValueError, match="hierarchical mechanism audit batching"):
        _bounded_mechanism_critic_prompt(
            _make_mechanism_trace(),
            extraction,
            hypothesis_space,
            build_mechanism_discriminator_context(resolution),
            MechanismRepairContext(constraints=[]),
            source_scope_context=None,
            max_chars=20,
        )


def test_critic_domain_repair_preserves_candidate_and_error(tmp_path) -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )
    trace = _make_mechanism_trace()
    invalid = _live_critique(trace)
    invalid.stage_judgments[0].stage_id = "unknown_stage"
    repaired = _live_critique(trace)
    prompts: list[str] = []

    def fake_call_llm(prompt, response_model, **kwargs):
        prompts.append(prompt)
        return invalid if len(prompts) == 1 else repaired

    with patch(
        "pt.pass_mechanism_audit.call_llm",
        side_effect=fake_call_llm,
    ):
        result = run_mechanism_critic(
            trace,
            extraction,
            hypothesis_space,
            partition,
            testing,
            resolution,
            trace_id="preserved-critique",
            validation_repair_attempts=1,
            validation_artifact_dir=tmp_path,
        )

    assert result == repaired
    assert len(prompts) == 2
    assert "passed the provider's native JSON Schema boundary" in prompts[1]
    assert "unknown_stage" in prompts[1]
    assert "Preserve every judgment and grounding reference" in prompts[1]
    artifact = json.loads(
        (tmp_path / "preserved-critique_validation_attempt_01.json").read_text(
            encoding="utf-8"
        )
    )
    assert artifact["status"] == "domain_validation_failed"
    assert "unknown_stage" in artifact["error"]
    assert artifact["candidate"]["stage_judgments"][0]["stage_id"] == (
        "unknown_stage"
    )


def test_live_critic_requires_publication_reasoning_for_every_edge(tmp_path) -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )
    trace = _make_mechanism_trace()
    invalid = _live_critique(trace)
    invalid.edge_judgments[0].replacement_reasoning = None
    repaired = invalid.model_copy(deep=True)
    repaired.edge_judgments[0].replacement_reasoning = trace.edges[0].reasoning
    prompts: list[str] = []

    def fake_call_llm(prompt, response_model, **kwargs):
        prompts.append(prompt)
        return invalid if len(prompts) == 1 else repaired

    with patch(
        "pt.pass_mechanism_audit.call_llm",
        side_effect=fake_call_llm,
    ):
        result = run_mechanism_critic(
            trace,
            extraction,
            hypothesis_space,
            partition,
            testing,
            resolution,
            trace_id="publication-prose-repair",
            validation_repair_attempts=1,
            validation_artifact_dir=tmp_path,
        )

    assert result == repaired
    assert len(prompts) == 2
    assert "replacement_reasoning for every edge" in prompts[1]
    artifact = json.loads(
        (tmp_path / "publication-prose-repair_validation_attempt_01.json").read_text(
            encoding="utf-8"
        )
    )
    assert artifact["status"] == "domain_validation_failed"
    assert "replacement_reasoning for every edge" in artifact["error"]


def test_publication_reasoning_contract_reports_all_missing_edges() -> None:
    critique = _critique()
    critique.edge_judgments[0].replacement_reasoning = None
    critique.edge_judgments[-1].replacement_reasoning = None

    with pytest.raises(ValueError, match="replacement_reasoning for every edge") as exc:
        require_complete_publication_edge_reasoning(critique)

    assert critique.edge_judgments[0].edge_id in str(exc.value)
    assert critique.edge_judgments[-1].edge_id in str(exc.value)


def test_mechanism_critic_receives_non_evidentiary_source_scope() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )
    trace = _make_mechanism_trace()
    critique = _live_critique(trace)

    with patch(
        "pt.pass_mechanism_audit.call_llm",
        return_value=critique,
    ) as call:
        run_mechanism_critic(
            trace,
            extraction,
            hypothesis_space,
            partition,
            testing,
            resolution,
            source_scope_context=(
                "class=scholarly archival analysis with transcribed primary excerpts"
            ),
        )

    prompt = call.call_args.args[0]
    assert "Non-evidentiary source-scope context" in prompt
    assert "scholarly archival analysis with transcribed primary excerpts" in prompt
    assert "create or strengthen a stage, edge" in prompt
    assert '"source_group"' in prompt
    assert '"source_genre"' in prompt
    assert "one transmission chain, not" in prompt
    assert "retrospective claim" in prompt
    assert "Every historical and institutional characterization must be entailed" in prompt


def test_complete_hash_bound_critique_passes() -> None:
    critique = _critique()
    assert (
        require_mechanism_critique_integrity(
            critique,
            _trace(),
            _extraction(),
            _space(),
        )
        is critique
    )


def test_stage_judgment_accepts_concise_nonblank_recommendation() -> None:
    judgment = MechanismStageJudgment(
        stage_id="s1",
        disposition="accepted",
        reasoning="The cited evidence directly supports this observed stage.",
        recommendation="keep",
    )

    assert judgment.recommendation == "keep"


def test_stage_judgment_rejects_blank_recommendation() -> None:
    with pytest.raises(
        ValueError,
        match="mechanism stage recommendation must not be blank",
    ):
        MechanismStageJudgment(
            stage_id="s1",
            disposition="accepted",
            reasoning="The cited evidence directly supports this observed stage.",
            recommendation="   ",
        )


def test_critic_deterministically_weakens_supported_edge() -> None:
    trace = _trace()
    critique = _critique(weaken_edge="edge_2")
    final, corrections = apply_mechanism_critique(
        trace,
        critique,
        _extraction(),
        _space(),
    )
    edge = next(item for item in final.edges if item.edge_id == "edge_2")
    assert edge.status == "observed_sequence"
    assert "succession" in edge.reasoning
    assert [(item.from_status, item.to_status) for item in corrections] == [
        ("supported_causal_link", "observed_sequence")
    ]

    resolution = MechanismAuditResolution(
        status="accepted",
        attempts=[
            MechanismAuditAttempt(
                attempt=1,
                action="initial_audit",
                reviewer_model="fixture-auditor",
                candidate_mechanism_trace=trace.model_copy(deep=True),
                candidate_mechanism_trace_sha256=critique.mechanism_trace_sha256,
                critique=critique,
            )
        ],
        corrections=corrections,
        final_mechanism_trace_sha256=mechanism_trace_sha256(final),
        final_critique=critique,
    )
    assert (
        require_mechanism_audit_integrity(
            resolution,
            final,
            _extraction(),
            _space(),
        )
        is resolution
    )


def test_critic_deterministically_replaces_reasoning_without_status_change() -> None:
    trace = _trace()
    critique = _critique()
    judgment = next(
        item for item in critique.edge_judgments if item.edge_id == "edge_1"
    )
    original = next(item for item in trace.edges if item.edge_id == "edge_1")
    replacement = (
        "The corpus establishes temporal succession without an additional "
        "causal qualification."
    )
    judgment.replacement_reasoning = replacement

    final, corrections = apply_mechanism_critique(
        trace,
        critique,
        _extraction(),
        _space(),
    )

    edge = next(item for item in final.edges if item.edge_id == "edge_1")
    assert edge.status == original.status
    assert edge.reasoning == replacement
    assert [(item.from_status, item.to_status) for item in corrections] == [
        (original.status, original.status)
    ]


def test_accepted_edge_preserves_existing_missing_test_without_prose_repair() -> None:
    trace = _trace()
    edge = next(item for item in trace.edges if item.edge_id == "edge_1")
    edge.status = "unresolved_link"
    edge.missing_test = "The candidate already names its concrete missing trace."
    critique = _critique(trace=trace)
    judgment = next(
        item for item in critique.edge_judgments if item.edge_id == edge.edge_id
    )
    judgment.recommended_status = "unresolved_link"
    judgment.disposition = "accepted"
    judgment.missing_test = "The critic phrases a different acquisition test."

    final, corrections = apply_mechanism_critique(
        trace,
        critique,
        _extraction(),
        _space(),
    )

    retained = next(item for item in final.edges if item.edge_id == edge.edge_id)
    assert retained.missing_test == edge.missing_test
    assert corrections == []


def test_redundant_disposition_is_derived_from_recommended_status() -> None:
    trace = _trace()
    critique = _critique()
    critique.edge_judgments[0].disposition = "weaken"
    normalized = normalize_mechanism_edge_dispositions(critique, trace)
    assert normalized.edge_judgments[0].disposition == "accepted"


def test_resolution_rejects_final_trace_not_reconstructed_from_candidate() -> None:
    trace = _trace()
    critique = _critique(weaken_edge="edge_2")
    final, corrections = apply_mechanism_critique(
        trace,
        critique,
        _extraction(),
        _space(),
    )
    resolution = MechanismAuditResolution(
        status="accepted",
        attempts=[
            MechanismAuditAttempt(
                attempt=1,
                action="initial_audit",
                reviewer_model="fixture-auditor",
                candidate_mechanism_trace=trace.model_copy(deep=True),
                candidate_mechanism_trace_sha256=mechanism_trace_sha256(trace),
                critique=critique,
            )
        ],
        corrections=corrections,
        final_mechanism_trace_sha256=mechanism_trace_sha256(final),
        final_critique=critique,
    )
    final.edges[0].reasoning = "A producer-side mutation not authorized by the critic."
    resolution.final_mechanism_trace_sha256 = mechanism_trace_sha256(final)
    with pytest.raises(ValueError, match="deterministic terminal critique result"):
        require_mechanism_audit_integrity(
            resolution,
            final,
            _extraction(),
            _space(),
        )


def test_stale_critique_hash_fails() -> None:
    critique = _critique()
    critique.mechanism_trace_sha256 = "0" * 64
    with pytest.raises(ValueError, match="stale"):
        require_mechanism_critique_integrity(
            critique,
            _trace(),
            _extraction(),
            _space(),
        )


def test_report_exposes_reviewer_stage_edge_and_recommendation() -> None:
    trace = _trace()
    critique = _critique()
    resolution = MechanismAuditResolution(
        status="accepted",
        attempts=[
            MechanismAuditAttempt(
                attempt=1,
                action="initial_audit",
                reviewer_model="fixture-auditor",
                candidate_mechanism_trace=trace,
                candidate_mechanism_trace_sha256=mechanism_trace_sha256(trace),
                critique=critique,
            )
        ],
        corrections=[],
        final_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        final_critique=critique,
    )
    html = render_mechanism_audit(resolution)
    assert "fixture-auditor" in html
    assert "Stage judgments and recommendations" in html
    assert "Candidate / critic evidence" in html
    assert "Edge judgments" in html
    assert "Retain this stage" in html
    assert "e1" in html


def test_incomplete_edge_coverage_fails() -> None:
    critique = _critique()
    critique.edge_judgments.pop()
    with pytest.raises(ValueError, match="edge coverage mismatch"):
        require_mechanism_critique_integrity(
            critique,
            _trace(),
            _extraction(),
            _space(),
        )


def test_material_stage_judgment_requires_typed_corpus_basis() -> None:
    with pytest.raises(ValueError, match="material stage judgment requires"):
        MechanismStageJudgment(
            stage_id="stage_plot",
            disposition="material_revision_required",
            reasoning="The stage materially conflates planning and execution.",
            recommendation="Split the stage into distinct causal moments.",
        )


def test_stage_judgment_rejects_unknown_grounding_ids() -> None:
    critique = _critique()
    critique.stage_judgments[0] = MechanismStageJudgment(
        stage_id=critique.stage_judgments[0].stage_id,
        disposition="material_revision_required",
        reasoning="The stage materially conflates planning and execution.",
        recommendation="Split the stage into distinct causal moments.",
        evidence_ids=["unknown_evidence"],
    )
    with pytest.raises(ValueError, match="stage judgment .* cites unknown IDs"):
        require_mechanism_critique_integrity(
            critique,
            _trace(),
            _extraction(),
            _space(),
        )


def test_critic_cannot_strengthen_sequence_edge() -> None:
    critique = _critique()
    judgment = next(
        item for item in critique.edge_judgments if item.edge_id == "edge_1"
    )
    judgment.disposition = "weaken"
    judgment.recommended_status = "supported_causal_link"
    with pytest.raises(ValueError, match="cannot strengthen"):
        require_mechanism_critique_integrity(
            critique,
            _trace(),
            _extraction(),
            _space(),
        )


def test_material_omission_requires_replacement_dag() -> None:
    critique = _critique()
    critique.omission_findings.append(
        MechanismOmissionFinding(
            finding_id="missing_control_shift",
            severity="material",
            target_type="transition",
            grounding="directly_observed",
            description="The proposed DAG omits the rival-discriminating control shift.",
            evidence_ids=["e2"],
            hypothesis_ids=["h1", "h2"],
            prediction_ids=["p2"],
            recommendation="Add a distinct transition for the observed control shift.",
        )
    )
    with pytest.raises(MechanismAuditBlockedError, match="replacement DAG"):
        apply_mechanism_critique(
            _trace(),
            critique,
            _extraction(),
            _space(),
        )


def test_plan025_directly_observed_omission_cannot_be_advisory() -> None:
    with pytest.raises(
        ValueError,
        match="directly observed mechanism omission.*must be material",
    ):
        MechanismOmissionFinding(
            finding_id="om_001",
            severity="advisory",
            target_type="stage",
            grounding="directly_observed",
            description=(
                "The resignation of Barras from the Executive Directory on 19 "
                "Brumaire is an observed event absent from the candidate DAG."
            ),
            evidence_ids=["c01_evi_barras_resigns"],
            hypothesis_ids=["h4", "h5"],
            prediction_ids=["pred_h5_01"],
            recommendation=(
                "Include the resignation in the mechanism or explain its explicit "
                "non-central exclusion."
            ),
        )


def test_exact_retained_plan025_false_acceptance_is_rejected() -> None:
    fixture = (
        Path(__file__).parent
        / "fixtures"
        / "plan025_false_acceptance_critique.json"
    )
    payload = fixture.read_bytes()
    assert hashlib.sha256(payload).hexdigest() == (
        "ed4cfeae9cb958a605a2830c0b7ed16212f518a32df8f66eb5948f4c81509fa9"
    )

    with pytest.raises(
        ValueError,
        match="directly observed mechanism omission.*must be material",
    ):
        MechanismCritique.model_validate_json(payload)


def test_resolver_cannot_accept_without_external_constraint_judgment() -> None:
    extraction = _extraction()
    hypothesis_space = _space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )
    initial_context = MechanismRepairContext(
        constraints=[
            MechanismRepairConstraint(
                constraint_id=f"mrc_{'1' * 24}",
                originating_attempt=0,
                constraint_type="enforce_terminal_constraint",
                target_kind="stage",
                target_id="stage_s2",
                finding_basis=(
                    "The prior central review rejected an unsupported uncertainty "
                    "claim in stage_s2."
                ),
                required_action=(
                    "Retain only the reported concertation and move uncertainty to "
                    "an unresolved edge."
                ),
                missing_test="Obtain a direct trace of the scope of prior agreement.",
                basis_sha256="1" * 64,
            )
        ]
    )

    with patch("pt.mechanism_repair.run_mechanism_critic", return_value=_critique()):
        with pytest.raises(
            ValueError,
            match="repair constraint coverage mismatch",
        ):
            resolve_mechanism_audit(
                _trace(),
                extraction,
                hypothesis_space,
                partition,
                testing,
                discriminator,
                analyst_model="analyst",
                audit_model="auditor",
                trace_id="plan025-negative-control",
                repair_attempts=0,
                verbose=False,
                initial_repair_context=initial_context,
            )


@pytest.mark.parametrize(
    ("originating_attempt", "constraint_type"),
    [
        (0, "resolve_material_finding"),
        (1, "enforce_terminal_constraint"),
    ],
)
def test_external_constraint_type_and_origin_are_coupled(
    originating_attempt: int,
    constraint_type: str,
) -> None:
    with pytest.raises(
        ValueError,
        match="external mechanism constraints require attempt zero",
    ):
        MechanismRepairConstraint.model_validate(
            {
                "constraint_id": f"mrc_{'0' * 24}",
                "originating_attempt": originating_attempt,
                "constraint_type": constraint_type,
                "target_kind": "stage",
                "target_id": "s1",
                "finding_basis": (
                    "The prior review rejected an unsupported proposition."
                ),
                "required_action": "Retain only observed content.",
                "basis_sha256": "0" * 64,
            }
        )


def test_resolver_accepts_and_retains_satisfied_external_constraint() -> None:
    extraction = _extraction()
    hypothesis_space = _space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )
    candidate = _trace().model_copy(deep=True)
    candidate.stages = candidate.stages[:-1]
    candidate.edges = candidate.edges[:-1]
    external = MechanismRepairConstraint(
        constraint_id=f"mrc_{'0' * 24}",
        originating_attempt=0,
        constraint_type="enforce_terminal_constraint",
        target_kind="stage",
        target_id="s1",
        finding_basis=(
            "The prior review rejected a proposition that exceeded the corpus."
        ),
        required_action="Retain only the accepted observed proposition.",
        basis_sha256="0" * 64,
    )
    basis = mechanism_repair_constraint_sha256(external)
    external = external.model_copy(
        update={
            "constraint_id": f"mrc_{basis[:24]}",
            "basis_sha256": basis,
        }
    )
    initial_context = MechanismRepairContext(constraints=[external])
    accepted = _with_satisfied_constraint_judgments(
        _critique(trace=candidate),
        initial_context,
        candidate,
    )

    with patch("pt.mechanism_repair.run_mechanism_critic", return_value=accepted):
        final, resolution = resolve_mechanism_audit(
            candidate,
            extraction,
            hypothesis_space,
            partition,
            testing,
            discriminator,
            analyst_model="analyst",
            audit_model="auditor",
            trace_id="external-constraint-acceptance",
            repair_attempts=0,
            verbose=False,
            initial_repair_context=initial_context,
        )

    assert resolution.status == "accepted"
    assert resolution.repair_constraints == [external]
    assert require_mechanism_audit_integrity(
        resolution,
        final,
        extraction,
        hypothesis_space,
    ) == resolution


def test_non_observed_stage_cannot_receive_accepted_judgment() -> None:
    trace = _trace().model_copy(deep=True)
    trace.stages[0].status = "unresolved"
    constraint = TerminalRepairConstraint.model_validate_json(
        (
            Path(__file__).parents[1]
            / "docs/plans/021_council_terminal_repair_constraint.json"
        ).read_bytes()
    )
    context = build_terminal_audit_context(constraint)
    critique = _critique(trace=trace).model_copy(
        update={
            "repair_constraint_judgments": [
                MechanismRepairConstraintJudgment(
                    constraint_id=context.constraints[0].constraint_id,
                    disposition="unsatisfied",
                    reasoning=(
                        "The candidate does not yet satisfy the retained terminal "
                        "constraint."
                    ),
                )
            ]
        },
        deep=True,
    )

    with pytest.raises(
        ValueError,
        match="non-observed mechanism stage.*must require material revision",
    ):
        require_mechanism_critique_integrity(
            critique,
            trace,
            _extraction(),
            _space(),
            context,
        )


def test_exact_live_plan020_status_content_conflict_is_rejected() -> None:
    fixture_dir = Path(__file__).parent / "fixtures"
    mechanism_payload = (
        fixture_dir / "plan020_live_unaccepted_mechanism.json"
    ).read_bytes()
    audit_payload = (fixture_dir / "plan020_live_unaccepted_audit.json").read_bytes()
    assert hashlib.sha256(mechanism_payload).hexdigest() == (
        "b7186f228f8cb4619510b135804d33f341f95271140ab2ae1a230466a77c20f3"
    )
    assert hashlib.sha256(audit_payload).hexdigest() == (
        "f71c1d5194214f7d6c8d60c64e865d1e91132653ffea78b1eeb7f280eb162611"
    )
    trace = MechanismTraceResult.model_validate_json(mechanism_payload)
    critique = normalize_mechanism_edge_dispositions(
        MechanismCritique.model_validate_json(audit_payload),
        trace,
    )
    constraint = TerminalRepairConstraint.model_validate_json(
        (
            Path(__file__).parents[1]
            / "docs/plans/021_council_terminal_repair_constraint.json"
        ).read_bytes()
    )

    with pytest.raises(
        ValueError,
        match="non-observed mechanism stage s3 must require material revision",
    ):
        require_mechanism_critique_integrity(
            critique,
            trace,
            _extraction(),
            _space(),
            build_terminal_audit_context(constraint),
        )


def test_endpoint_only_omission_cannot_be_material() -> None:
    with pytest.raises(
        ValueError,
        match="material mechanism omission requires directly observed",
    ):
        MechanismOmissionFinding(
            finding_id="unobserved_decision_point",
            severity="material",
            target_type="transition",
            grounding="endpoint_only",
            description="The corpus observes planning and later coercion but not the decision point.",
            evidence_ids=["e1", "e2"],
            prediction_ids=["p1"],
            recommendation="Treat the missing decision trace as an acquisition need.",
            missing_test="Obtain a contemporaneous record of the decision to use force.",
        )


def test_material_stage_omission_cannot_reuse_existing_stage_grounding() -> None:
    critique = _critique()
    critique.omission_findings.append(
        MechanismOmissionFinding(
            finding_id="duplicated_resistance_stage",
            severity="material",
            target_type="stage",
            grounding="directly_observed",
            description=(
                "The critic claims resistance is absent even though the "
                "candidate already cites its complete grounding."
            ),
            evidence_ids=["e2"],
            hypothesis_ids=["h1", "h2"],
            prediction_ids=["p2"],
            recommendation=(
                "Split the represented resistance stage if two moments are required."
            ),
        )
    )

    with pytest.raises(ValueError, match="already contained by candidate stage"):
        require_mechanism_critique_integrity(
            critique,
            _trace(),
            _extraction(),
            _space(),
        )


def test_resolver_blocks_material_omission_when_repair_budget_is_zero() -> None:
    extraction = _extraction()
    hypothesis_space = _space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )
    candidate = _trace()
    critique = _critique()
    critique.omission_findings.append(
        MechanismOmissionFinding(
            finding_id="missing_control_shift",
            severity="material",
            target_type="transition",
            grounding="directly_observed",
            description="A material control transition is omitted from the candidate.",
            evidence_ids=["e2"],
            prediction_ids=["p2"],
            hypothesis_ids=["h2"],
            recommendation="Replace the DAG with an explicit control transition.",
        )
    )

    with patch("pt.mechanism_repair.run_mechanism_critic", return_value=critique):
        with pytest.raises(MechanismAuditBlockedError, match="remain"):
            resolve_mechanism_audit(
                candidate,
                extraction,
                hypothesis_space,
                partition,
                testing,
                discriminator,
                analyst_model="analyst",
                audit_model="auditor",
                trace_id="fixture",
                repair_attempts=0,
                verbose=False,
            )


def test_resolver_replaces_and_reaudits_material_omission() -> None:
    extraction = _extraction()
    hypothesis_space = _space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )
    candidate = _trace()
    material = _critique()
    material.omission_findings.append(
        MechanismOmissionFinding(
            finding_id="missing_control_shift",
            severity="material",
            target_type="transition",
            grounding="directly_observed",
            description="A directly observed control transition is absent from the DAG.",
            evidence_ids=["e2"],
            prediction_ids=["p2"],
            hypothesis_ids=["h2"],
            recommendation="Replace the DAG with an explicit control transition.",
        )
    )
    replacement = candidate.model_copy(deep=True)
    replacement.established_summary = (
        "The replacement DAG explicitly stages the observed transition in control."
    )
    first_attempt = MechanismAuditAttempt(
        attempt=1,
        action="initial_audit",
        reviewer_model="auditor",
        candidate_mechanism_trace=candidate,
        candidate_mechanism_trace_sha256=mechanism_trace_sha256(candidate),
        critique=material,
    )
    repair_context = build_mechanism_repair_context([first_attempt])
    accepted = _with_satisfied_constraint_judgments(
        _critique(trace=replacement),
        repair_context,
        replacement,
    )
    accepted.mechanism_trace_sha256 = mechanism_trace_sha256(replacement)
    phases: list[str] = []

    @contextmanager
    def phase_context(phase: str):
        phases.append(phase)
        yield

    with (
        patch(
            "pt.mechanism_repair.run_mechanism_critic",
            side_effect=[material, accepted],
        ),
        patch("pt.mechanism_repair.run_mechanism_trace", return_value=replacement),
    ):
        final, resolution = resolve_mechanism_audit(
            candidate,
            extraction,
            hypothesis_space,
            partition,
            testing,
            discriminator,
            analyst_model="analyst",
            audit_model="auditor",
            trace_id="fixture",
            repair_attempts=1,
            verbose=False,
            phase_context_factory=phase_context,
        )

    assert final == replacement.model_copy(
        update={
            "established_summary": accepted.recommended_established_summary,
            "unresolved_summary": accepted.recommended_unresolved_summary,
        },
        deep=True,
    )
    assert [attempt.action for attempt in resolution.attempts] == [
        "initial_audit",
        "omission_repair_audit",
    ]
    assert resolution.attempts[0].candidate_mechanism_trace_sha256 != (
        resolution.attempts[1].candidate_mechanism_trace_sha256
    )
    assert resolution.status == "accepted"
    assert phases == ["mechanism_audit", "mechanism", "mechanism_audit"]


def _cumulative_repair_fixture() -> tuple[
    list[MechanismAuditAttempt],
    object,
]:
    first_candidate = _trace()
    first_critique = _critique()
    first_critique.omission_findings.append(
        MechanismOmissionFinding(
            finding_id="missing_control_shift",
            severity="material",
            target_type="transition",
            grounding="directly_observed",
            description="The first candidate omits an observed shift in control.",
            evidence_ids=["e2"],
            hypothesis_ids=["h2"],
            prediction_ids=["p2"],
            recommendation="Add the observed control shift as a distinct transition.",
        )
    )
    second_candidate = first_candidate.model_copy(
        update={
            "established_summary": (
                "The second candidate adds the observed shift in control."
            )
        },
        deep=True,
    )
    second_critique = _critique()
    second_critique.mechanism_trace_sha256 = mechanism_trace_sha256(
        second_candidate
    )
    second_critique.stage_judgments[1] = MechanismStageJudgment(
        stage_id="s2",
        disposition="material_revision_required",
        reasoning="The stage combines two directly observed decision moments.",
        recommendation="Separate the observed decision moments.",
        evidence_ids=["e1", "e2"],
    )
    terminal_candidate = second_candidate.model_copy(
        update={
            "stages": [
                (
                    stage.model_copy(
                        update={"evidence_ids": ["e1", "e2"]},
                        deep=True,
                    )
                    if stage.stage_id == "s2"
                    else stage.model_copy(deep=True)
                )
                for stage in second_candidate.stages
            ],
            "established_summary": (
                "The terminal candidate separates the observed decision moments."
            )
        },
        deep=True,
    )
    terminal_critique = _critique()
    terminal_critique.mechanism_trace_sha256 = mechanism_trace_sha256(
        terminal_candidate
    )
    first_attempt = MechanismAuditAttempt(
        attempt=1,
        action="initial_audit",
        reviewer_model="fixture-auditor",
        candidate_mechanism_trace=first_candidate,
        candidate_mechanism_trace_sha256=mechanism_trace_sha256(
            first_candidate
        ),
        critique=first_critique,
    )
    second_critique = _with_satisfied_constraint_judgments(
        second_critique,
        build_mechanism_repair_context([first_attempt]),
        second_candidate,
    )
    second_attempt = MechanismAuditAttempt(
        attempt=2,
        action="omission_repair_audit",
        reviewer_model="fixture-auditor",
        candidate_mechanism_trace=second_candidate,
        candidate_mechanism_trace_sha256=mechanism_trace_sha256(
            second_candidate
        ),
        critique=second_critique,
    )
    terminal_critique = _with_satisfied_constraint_judgments(
        terminal_critique,
        build_mechanism_repair_context([first_attempt, second_attempt]),
        terminal_candidate,
    )
    attempts = [
        first_attempt,
        second_attempt,
        MechanismAuditAttempt(
            attempt=3,
            action="omission_repair_audit",
            reviewer_model="fixture-auditor",
            candidate_mechanism_trace=terminal_candidate,
            candidate_mechanism_trace_sha256=mechanism_trace_sha256(
                terminal_candidate
            ),
            critique=terminal_critique,
        ),
    ]
    return attempts, terminal_candidate


def test_repair_context_accumulates_all_material_constraints() -> None:
    attempts, _terminal_candidate = _cumulative_repair_fixture()

    context = build_mechanism_repair_context(attempts)

    assert [item.originating_attempt for item in context.constraints] == [
        1,
        1,
        1,
        1,
        1,
        2,
        2,
        2,
        2,
    ]
    assert [item.target_id for item in context.constraints] == [
        "missing_control_shift",
        "s1",
        "s2",
        "s3",
        "s4",
        "s2",
        "s1",
        "s3",
        "s4",
    ]
    assert all(item.basis_sha256 for item in context.constraints)
    assert [item.constraint_type for item in context.constraints].count(
        "preserve_accepted_stage"
    ) == 7
    assert "Add the observed control shift" in context.model_dump_json()
    assert "Separate the observed decision moments" in context.model_dump_json()
    assert "Preserve this accepted observed content" in context.model_dump_json()


def test_repair_context_preserves_accepted_stage_content() -> None:
    attempts, _terminal_candidate = _cumulative_repair_fixture()

    context = build_mechanism_repair_context(attempts[:1])
    preserved = [
        item
        for item in context.constraints
        if item.constraint_type == "preserve_accepted_stage"
    ]

    assert [item.target_id for item in preserved] == ["s1", "s2", "s3", "s4"]
    assert preserved[0].evidence_ids == ["e1"]
    assert "Initiation. Civilian initiation is observed." in preserved[0].finding_basis


def test_resolver_passes_cumulative_constraints_to_each_replacement(tmp_path) -> None:
    attempts, terminal_candidate = _cumulative_repair_fixture()
    first_attempt = attempts[0]
    second_candidate = attempts[1].candidate_mechanism_trace
    second_critique = _with_satisfied_constraint_judgments(
        _critique(trace=second_candidate),
        build_mechanism_repair_context([first_attempt]),
        second_candidate,
    )
    second_critique.omission_findings.append(
        MechanismOmissionFinding(
            finding_id="missing_later_control_shift",
            severity="material",
            target_type="transition",
            grounding="directly_observed",
            description="The second candidate omits a later observed shift in control.",
            evidence_ids=["e3"],
            hypothesis_ids=["h2"],
            prediction_ids=["p2"],
            recommendation="Add the later observed control shift as a transition.",
        )
    )
    second_attempt = MechanismAuditAttempt(
        attempt=2,
        action="omission_repair_audit",
        reviewer_model="fixture-auditor",
        candidate_mechanism_trace=second_candidate,
        candidate_mechanism_trace_sha256=mechanism_trace_sha256(second_candidate),
        critique=second_critique,
    )
    terminal_critique = _with_satisfied_constraint_judgments(
        _critique(trace=terminal_candidate),
        build_mechanism_repair_context([first_attempt, second_attempt]),
        terminal_candidate,
    )
    terminal_critique.mechanism_trace_sha256 = mechanism_trace_sha256(
        terminal_candidate
    )
    attempts = [
        first_attempt,
        second_attempt,
        MechanismAuditAttempt(
            attempt=3,
            action="omission_repair_audit",
            reviewer_model="fixture-auditor",
            candidate_mechanism_trace=terminal_candidate,
            candidate_mechanism_trace_sha256=mechanism_trace_sha256(
                terminal_candidate
            ),
            critique=terminal_critique,
        ),
    ]
    contexts: list[str] = []
    replacement_kwargs: list[dict[str, object]] = []
    replacements = [
        attempts[1].candidate_mechanism_trace,
        attempts[2].candidate_mechanism_trace,
    ]

    def capture_replacement(*_args, **kwargs):
        contexts.append(kwargs["critic_context"])
        replacement_kwargs.append(kwargs)
        return replacements[len(contexts) - 1]

    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )
    with (
        patch(
            "pt.mechanism_repair.run_mechanism_critic",
            side_effect=[item.critique for item in attempts],
        ),
        patch(
            "pt.mechanism_repair.run_mechanism_trace",
            side_effect=capture_replacement,
        ),
    ):
        _final, resolution = resolve_mechanism_audit(
            attempts[0].candidate_mechanism_trace,
            _extraction(),
            _space(),
            partition,
            testing,
            discriminator,
            analyst_model="analyst",
            audit_model="auditor",
            trace_id="cumulative-fixture",
            repair_attempts=2,
            output_dir=str(tmp_path),
            verbose=False,
        )

    assert len(contexts) == 2
    assert [item["validation_repair_attempts"] for item in replacement_kwargs] == [
        1,
        1,
    ]
    assert [item["validation_artifact_dir"] for item in replacement_kwargs] == [
        str(tmp_path),
        str(tmp_path),
    ]
    first_context = json.loads(contexts[0])
    second_context = json.loads(contexts[1])
    assert [item["target_id"] for item in first_context["constraints"]] == [
        "missing_control_shift",
        "s1",
        "s2",
        "s3",
        "s4",
    ]
    assert [item["target_id"] for item in second_context["constraints"]] == [
        "missing_control_shift",
        "s1",
        "s2",
        "s3",
        "s4",
        "missing_later_control_shift",
        "s1",
        "s2",
        "s3",
        "s4",
    ]
    assert resolution.repair_constraints == build_mechanism_repair_context(
        resolution.attempts
    ).constraints


def test_resolver_checkpoints_candidate_before_audit_failure(tmp_path) -> None:
    attempts, _terminal_candidate = _cumulative_repair_fixture()
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )

    with patch(
        "pt.mechanism_repair.run_mechanism_critic",
        side_effect=RuntimeError("provider unavailable"),
    ):
        with pytest.raises(RuntimeError, match="provider unavailable"):
            resolve_mechanism_audit(
                attempts[0].candidate_mechanism_trace,
                _extraction(),
                _space(),
                partition,
                testing,
                discriminator,
                analyst_model="analyst",
                audit_model="auditor",
                trace_id="checkpoint-before-audit",
                output_dir=str(tmp_path),
                verbose=False,
            )

    assert (tmp_path / "mechanism_candidate_attempt_1.json").is_file()
    assert not (tmp_path / "mechanism_audit_attempt_1.json").exists()


def test_resolver_checkpoints_audit_before_repair_failure(tmp_path) -> None:
    attempts, _terminal_candidate = _cumulative_repair_fixture()
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )

    with (
        patch(
            "pt.mechanism_repair.run_mechanism_critic",
            return_value=attempts[0].critique,
        ),
        patch(
            "pt.mechanism_repair.run_mechanism_trace",
            side_effect=RuntimeError("repair provider unavailable"),
        ),
    ):
        with pytest.raises(RuntimeError, match="repair provider unavailable"):
            resolve_mechanism_audit(
                attempts[0].candidate_mechanism_trace,
                _extraction(),
                _space(),
                partition,
                testing,
                discriminator,
                analyst_model="analyst",
                audit_model="auditor",
                trace_id="checkpoint-before-repair",
                repair_attempts=1,
                output_dir=str(tmp_path),
                verbose=False,
            )

    assert (tmp_path / "mechanism_candidate_attempt_1.json").is_file()
    assert (tmp_path / "mechanism_audit_attempt_1.json").is_file()


def test_critique_rejects_missing_repair_constraint_judgments() -> None:
    attempts, _terminal_candidate = _cumulative_repair_fixture()
    context = build_mechanism_repair_context(attempts[:1])

    with pytest.raises(ValueError, match="repair constraint coverage mismatch"):
        require_mechanism_critique_integrity(
            attempts[1].critique.model_copy(
                update={"repair_constraint_judgments": []},
                deep=True,
            ),
            attempts[1].candidate_mechanism_trace,
            _extraction(),
            _space(),
            context,
        )


def test_critique_rejects_dropped_preserved_grounding() -> None:
    attempts, _terminal_candidate = _cumulative_repair_fixture()
    context = build_mechanism_repair_context(attempts[:1])
    replacement = attempts[1].candidate_mechanism_trace.model_copy(deep=True)
    replacement.stages[0].evidence_ids = ["e2"]
    critique = _with_satisfied_constraint_judgments(
        _critique(trace=replacement),
        context,
        replacement,
    )
    constraint_by_id = {
        item.constraint_id: item for item in context.constraints
    }
    preserve_s1 = next(
        item
        for item in critique.repair_constraint_judgments
        if constraint_by_id[item.constraint_id].target_id == "s1"
    )
    preserve_s1.satisfied_by_edge_ids = ["edge_1"]

    with pytest.raises(ValueError, match="does not retain its grounding"):
        require_mechanism_critique_integrity(
            critique,
            replacement,
            _extraction(),
            _space(),
            context,
        )


def test_transition_constraint_accepts_grounded_referenced_endpoints() -> None:
    trace = _trace()
    constraint = MechanismRepairConstraint(
        constraint_id=f"mrc_{'a' * 24}",
        originating_attempt=1,
        constraint_type="resolve_material_finding",
        target_kind="transition",
        target_id="edge_1",
        finding_basis="The two observed endpoints must remain separately cited.",
        required_action="Retain both cited endpoints without strengthening the link.",
        evidence_ids=["e1", "e3"],
        prediction_ids=[],
        basis_sha256="a" * 64,
    )
    context = MechanismRepairContext(constraints=[constraint])
    critique = _critique().model_copy(
        update={
            "repair_constraint_judgments": [
                MechanismRepairConstraintJudgment(
                    constraint_id=constraint.constraint_id,
                    disposition="satisfied",
                    satisfied_by_stage_ids=["s1", "s3"],
                    satisfied_by_edge_ids=["edge_1"],
                    reasoning=(
                        "The referenced endpoint stages retain both citations and "
                        "the bounded edge remains explicit."
                    ),
                )
            ]
        },
        deep=True,
    )

    assert (
        require_mechanism_critique_integrity(
            critique,
            trace,
            _extraction(),
            _space(),
            context,
        )
        is critique
    )


def test_terminal_constraint_can_be_satisfied_by_same_status_reasoning_repair() -> None:
    trace = _trace()
    for stage in trace.stages:
        stage.status = "observed"
    edge = next(item for item in trace.edges if item.edge_id == "edge_1")
    constraint = MechanismRepairConstraint(
        constraint_id=f"mrc_{'b' * 24}",
        originating_attempt=0,
        constraint_type="enforce_terminal_constraint",
        target_kind="transition",
        target_id=edge.edge_id,
        finding_basis="The prior edge reasoning contained an unsupported qualifier.",
        required_action="Remove the qualifier without changing the supported status.",
        evidence_ids=[],
        prediction_ids=[],
        basis_sha256="b" * 64,
    )
    context = MechanismRepairContext(constraints=[constraint])
    replacement = (
        "The accepted evidence establishes only the recorded temporal succession."
    )
    critique = _critique(trace=trace)
    judgment = next(
        item for item in critique.edge_judgments if item.edge_id == edge.edge_id
    )
    judgment.replacement_reasoning = replacement
    critique.repair_constraint_judgments = [
        MechanismRepairConstraintJudgment(
            constraint_id=constraint.constraint_id,
            disposition="satisfied",
            satisfied_by_edge_ids=[edge.edge_id],
            reasoning=(
                "The audit-authored replacement removes the unsupported qualifier "
                "while retaining the candidate status."
            ),
        )
    ]

    final, corrections = apply_mechanism_critique(
        trace,
        critique,
        _extraction(),
        _space(),
        context,
    )

    repaired = next(item for item in final.edges if item.edge_id == edge.edge_id)
    assert repaired.status == edge.status
    assert repaired.reasoning == replacement
    assert corrections[0].from_status == corrections[0].to_status == edge.status


def test_resolver_blocks_unsatisfied_prior_constraint() -> None:
    attempts, _terminal_candidate = _cumulative_repair_fixture()
    first_attempt = attempts[0]
    replacement = attempts[1].candidate_mechanism_trace
    context = build_mechanism_repair_context([first_attempt])
    terminal = _with_satisfied_constraint_judgments(
        _critique(trace=replacement),
        context,
        replacement,
    )
    terminal.repair_constraint_judgments[0] = (
        terminal.repair_constraint_judgments[0].model_copy(
            update={"disposition": "unsatisfied"},
            deep=True,
        )
    )
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )

    with (
        patch(
            "pt.mechanism_repair.run_mechanism_critic",
            side_effect=[first_attempt.critique, terminal],
        ),
        patch("pt.mechanism_repair.run_mechanism_trace", return_value=replacement),
    ):
        with pytest.raises(
            MechanismAuditBlockedError,
            match="constraint:",
        ):
            resolve_mechanism_audit(
                first_attempt.candidate_mechanism_trace,
                _extraction(),
                _space(),
                partition,
                testing,
                discriminator,
                analyst_model="analyst",
                audit_model="auditor",
                trace_id="unsatisfied-constraint-fixture",
                repair_attempts=1,
                verbose=False,
            )


def test_mechanism_critic_receives_repair_context() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    testing = _make_testing()
    partition = _make_adequate_partition()
    trace = _make_mechanism_trace()
    stage = trace.stages[0]
    context = MechanismRepairContext(
        constraints=[
            MechanismRepairConstraint(
                constraint_id=f"mrc_{'0' * 24}",
                originating_attempt=1,
                constraint_type="preserve_accepted_stage",
                target_kind="stage",
                target_id=stage.stage_id,
                finding_basis=(
                    "Accepted observed stage content from the prior candidate."
                ),
                required_action="Preserve the accepted observed stage.",
                evidence_ids=stage.evidence_ids,
                prediction_ids=stage.prediction_ids,
                basis_sha256="0" * 64,
            )
        ]
    )
    critique = _live_critique(trace).model_copy(
        update={
            "repair_constraint_judgments": [
                MechanismRepairConstraintJudgment(
                    constraint_id=context.constraints[0].constraint_id,
                    disposition="satisfied",
                    satisfied_by_stage_ids=[stage.stage_id],
                    reasoning=(
                        "The candidate stage explicitly retains the accepted "
                        "observed proposition and grounding."
                    ),
                )
            ]
        },
        deep=True,
    )
    discriminator = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition,
    )

    with patch(
        "pt.pass_mechanism_audit.call_llm",
        return_value=critique,
    ) as call:
        run_mechanism_critic(
            trace,
            extraction,
            hypothesis_space,
            partition,
            testing,
            discriminator,
            trace_id="repair-context-fixture",
            repair_context=context,
        )

    prompt = call.call_args.args[0]
    assert "Cumulative mechanism repair constraints" in prompt
    assert context.constraints[0].constraint_id in prompt
    assert "prior independent findings" in prompt


def test_resolution_rejects_mutated_repair_constraint() -> None:
    attempts, terminal_candidate = _cumulative_repair_fixture()
    context = build_mechanism_repair_context(attempts)
    final, corrections = apply_mechanism_critique(
        terminal_candidate,
        attempts[-1].critique,
        _extraction(),
        _space(),
        build_mechanism_repair_context(attempts[:-1]),
    )
    resolution = MechanismAuditResolution(
        status="accepted",
        attempts=attempts,
        repair_constraints=context.constraints,
        corrections=corrections,
        final_mechanism_trace_sha256=mechanism_trace_sha256(final),
        final_critique=attempts[-1].critique,
    )
    html = render_mechanism_audit(resolution)
    assert "Cumulative repair constraints" in html
    assert "Terminal constraint-satisfaction judgments" in html
    assert "missing_control_shift" in html
    assert attempts[-1].critique.repair_constraint_judgments[0].constraint_id in html
    resolution.repair_constraints[0].required_action = (
        "Silently discard the original repair requirement."
    )

    with pytest.raises(ValueError, match="repair constraint ledger"):
        require_mechanism_audit_integrity(
            resolution,
            final,
            _extraction(),
            _space(),
        )


def test_resolution_rejects_missing_repair_constraint() -> None:
    attempts, terminal_candidate = _cumulative_repair_fixture()
    context = build_mechanism_repair_context(attempts)
    final, corrections = apply_mechanism_critique(
        terminal_candidate,
        attempts[-1].critique,
        _extraction(),
        _space(),
        build_mechanism_repair_context(attempts[:-1]),
    )
    resolution = MechanismAuditResolution(
        status="accepted",
        attempts=attempts,
        repair_constraints=context.constraints[1:],
        corrections=corrections,
        final_mechanism_trace_sha256=mechanism_trace_sha256(final),
        final_critique=attempts[-1].critique,
    )

    with pytest.raises(ValueError, match="repair constraint ledger"):
        require_mechanism_audit_integrity(
            resolution,
            final,
            _extraction(),
            _space(),
        )
