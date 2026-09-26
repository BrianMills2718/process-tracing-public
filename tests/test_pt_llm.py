"""Tests for the process-tracing LLM boundary contract.

The boundary delegates structured output to ``llm_client.call_llm_structured``.
These tests mock that delegate (mock-ok: the boundary's job is message assembly +
delegation + fail-loud, not provider behavior, which is covered by opt-in live
smoke tests).
"""

import os

import pytest
from pydantic import BaseModel, Field

from pt.llm import (
    DEEPSEEK_V4_FLASH_MODEL,
    DEFAULT_MAX_BUDGET,
    DEFAULT_MAX_TOKENS,
    LUNA_MODEL,
    LLMError,
    _task_max_tokens,
    call_llm,
    llm_run_config,
    with_llm_run_config,
)
from pt.schemas import InferenceDesign


def test_atomic_claim_review_uses_right_sized_output_budget() -> None:
    assert _task_max_tokens("process_tracing.central_claim_review") == 4_000


def test_run_scoped_output_cap_overrides_task_profile(monkeypatch) -> None:
    monkeypatch.setenv("PT_MAX_TOKENS", "2500")
    assert _task_max_tokens("process_tracing.mechanism_trace") == 2_500


def test_run_scoped_output_cap_rejects_invalid_value(monkeypatch) -> None:
    monkeypatch.setenv("PT_MAX_TOKENS", "0")
    with pytest.raises(ValueError, match="positive integer"):
        _task_max_tokens("process_tracing.mechanism_trace")


class _StructuredSmokeResult(BaseModel):
    """Small schema used to verify the boundary contract."""

    answer: str = Field(description="Short structured answer")


class _FakeResult:
    model = "fake-model"
    finish_reason = "stop"


def test_call_llm_delegates_to_structured(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured["model"] = model
        captured["messages"] = messages
        captured["response_model"] = response_model
        captured["kwargs"] = kwargs
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    out = call_llm("Why?", _StructuredSmokeResult, task="pt.test", trace_id="abc123")

    # Returns the validated model, not raw text.
    assert isinstance(out, _StructuredSmokeResult)
    assert out.answer == "ok"
    # Response model is passed through (no hand-rolled schema injection).
    assert captured["response_model"] is _StructuredSmokeResult
    assert captured["model"] == LUNA_MODEL
    # Required observability kwargs are forwarded.
    assert captured["kwargs"]["task"] == "pt.test"
    assert captured["kwargs"]["trace_id"] == "abc123"
    assert captured["kwargs"]["max_budget"] == DEFAULT_MAX_BUDGET
    assert captured["kwargs"]["max_tokens"] == DEFAULT_MAX_TOKENS
    assert captured["kwargs"]["timeout"] > 0
    # System + user messages are assembled; the prompt is the user content.
    assert captured["messages"][0]["role"] == "system"
    assert captured["messages"][1]["role"] == "user"
    assert captured["messages"][1]["content"] == "Why?"


def test_deepseek_excludes_morph_through_typed_route_policy(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured["model"] = model
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    call_llm(
        "Why?",
        _StructuredSmokeResult,
        task="pt.test",
        trace_id="deepseek-provider-exclusion",
        model=DEEPSEEK_V4_FLASH_MODEL,
    )

    assert captured["model"] == DEEPSEEK_V4_FLASH_MODEL
    assert captured["openrouter_route_policy"].ignored_providers == ("morph",)


def test_luna_does_not_receive_deepseek_provider_exclusion(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured["model"] = model
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    call_llm(
        "Why?",
        _StructuredSmokeResult,
        task="pt.test",
        trace_id="luna-default-policy",
    )

    assert captured["model"] == LUNA_MODEL
    assert "openrouter_route_policy" not in captured


def test_call_llm_fails_loud(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("provider exploded")

    monkeypatch.setattr("pt.llm.call_llm_structured", boom)

    with pytest.raises(LLMError):
        call_llm("Why?", _StructuredSmokeResult, task="pt.test", trace_id="abc123")


@pytest.mark.parametrize("model", ["codex/gpt-5.4", "gemini-2.5-flash"])
def test_call_llm_rejects_unapproved_model_before_provider(monkeypatch, model):
    def provider_must_not_run(*args, **kwargs):
        raise AssertionError("unapproved model reached provider boundary")

    monkeypatch.setattr("pt.llm.call_llm_structured", provider_must_not_run)

    with pytest.raises(ValueError, match="not approved"):
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="model-policy",
            model=model,
        )


def test_experimental_model_requires_justification(monkeypatch):
    model = "openrouter/example/experimental-model"
    monkeypatch.setenv("PT_EXPERIMENTAL_MODEL_ALLOWLIST", model)
    with pytest.raises(ValueError, match="requires model_justification"):
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="experimental-policy",
            model=model,
        )


def test_codex_subscription_route_is_cli_read_only_and_mcp_free(monkeypatch):
    captured = {}
    model = "codex/gpt-5.6-luna"
    monkeypatch.setenv("PT_EXPERIMENTAL_MODEL_ALLOWLIST", model)

    def fake_structured(model, messages, response_model, **kwargs):
        captured["model"] = model
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    call_llm(
        "Why?",
        _StructuredSmokeResult,
        task="pt.test",
        trace_id="codex-subscription-policy",
        model=model,
        reasoning_effort="medium",
        model_justification="Use subscription-backed Luna for the demo lineage.",
    )

    assert captured["model"] == model
    assert captured["codex_transport"] == "cli"
    assert captured["sandbox_mode"] == "read-only"
    assert captured["approval_policy"] == "never"
    assert captured["skip_git_repo_check"] is True
    assert captured["mcp_servers"] == {}


def test_call_llm_honors_scoped_run_budget(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    with llm_run_config(
        max_budget=0.37,
        budget_scope_trace_id="scoped-budget",
    ):
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="scoped-budget/extract",
        )

    assert captured["max_budget"] == 0.37
    assert captured["budget_scope_trace_id"] == "scoped-budget"


def test_call_llm_forwards_reserved_concurrent_budget(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    with llm_run_config(
        max_budget=8.0,
        budget_scope_trace_id="parallel-run",
        budget_scope_mode="reserved_concurrent",
        budget_reservation=0.03,
    ):
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="parallel-run/batch-1",
        )

    assert captured["budget_scope_trace_id"] == "parallel-run"
    assert captured["budget_scope_mode"] == "reserved_concurrent"
    assert captured["budget_reservation"] == 0.03


@pytest.mark.parametrize(
    ("scope", "mode", "reservation", "message"),
    [
        (None, "reserved_concurrent", 0.03, "requires budget_scope_trace_id"),
        ("parallel-run", "reserved_concurrent", 0.0, "positive budget_reservation"),
        ("parallel-run", "sequential", 0.03, "sequential mode"),
    ],
)
def test_llm_run_config_rejects_invalid_concurrent_budget_policy(
    scope,
    mode,
    reservation,
    message,
):
    with pytest.raises(ValueError, match=message):
        with llm_run_config(
            max_budget=8.0,
            budget_scope_trace_id=scope,
            budget_scope_mode=mode,
            budget_reservation=reservation,
        ):
            pass


def test_with_llm_run_config_forwards_explicit_budget_scope(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    @with_llm_run_config
    def configured_call(**kwargs):
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="case-a/extract",
        )

    configured_call(
        max_budget=5.0,
        budget_scope_trace_id="three-case-evaluation",
        reasoning_effort="medium",
        model_justification="Evaluate the frozen archival cases.",
        llm_timeout=900,
    )

    assert captured["max_budget"] == 5.0
    assert captured["budget_scope_trace_id"] == "three-case-evaluation"


def test_run_pipeline_propagates_cli_llm_policy(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    class PipelineStopped(Exception):
        pass

    def fake_extract(*args, **kwargs):
        captured["extraction_focus_context"] = kwargs.get(
            "analysis_focus_context"
        )
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id=f"{kwargs['trace_id']}/test",
        )
        raise PipelineStopped

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)
    monkeypatch.setattr("pt.pipeline.run_extract", fake_extract)

    from pt.pipeline import run_pipeline

    with pytest.raises(PipelineStopped):
        run_pipeline(
            "Source text " * 300,
            max_budget=0.43,
            reasoning_effort="medium",
            model_justification="Exercise the pipeline policy boundary.",
            theories="Only evidence bearing on the eight handoff claims.",
            inference_design=InferenceDesign(
                mode="exploratory_full_corpus",
                theory_evidence_relationship="same_case_reuse",
                rationale="Exercise same-case handoff focus.",
            ),
        )

    assert captured["max_budget"] == 0.43
    assert captured["reasoning_effort"] == "medium"
    assert captured["model_justification"] == (
        "Exercise the pipeline policy boundary."
    )
    assert captured["budget_scope_trace_id"]
    assert captured["trace_id"].startswith(
        captured["budget_scope_trace_id"] + "/"
    )
    assert captured["budget_scope_mode"] == "reserved_concurrent"
    assert captured["budget_reservation"] == "forecast"
    assert captured["extraction_focus_context"] == (
        "Only evidence bearing on the eight handoff claims."
    )


def test_call_llm_resumes_exact_validated_prior_trace_call(monkeypatch, tmp_path):
    from llm_client.observability.replay import build_call_snapshot, snapshot_fingerprint

    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert political scientist and historian performing Van Evera "
                "process tracing analysis. Respond with valid JSON matching the requested "
                "schema exactly. Keep your JSON output concise—use brief descriptions, not "
                "lengthy prose."
            ),
        },
        {"role": "user", "content": "Why?"},
    ]
    snapshot = build_call_snapshot(
        public_api="call_llm_structured",
        call_kind="structured",
        requested_model=LUNA_MODEL,
        messages=messages,
        prompt_ref=None,
        max_budget=5.0,
        timeout=900,
        num_retries=3,
        reasoning_effort="medium",
        api_base=None,
        base_delay=1.0,
        max_delay=30.0,
        retry_on=None,
        fallback_models=None,
        public_kwargs={"max_tokens": 12_000, "temperature": 0.3},
        structured_output_mode="auto",
        response_model=_StructuredSmokeResult,
    )
    fingerprint = snapshot_fingerprint(snapshot)
    record = {
        "error": None,
        "task": "pt.test",
        "call_fingerprint": fingerprint,
        "call_snapshot": snapshot,
        "response": '{"answer":"resumed"}',
    }
    monkeypatch.setattr(
        "pt.llm._successful_call_ids_for_trace",
        lambda trace_id, task: [41] if trace_id.startswith("source/") else [],
    )
    monkeypatch.setattr(
        "llm_client.observability.replay.get_call_record",
        lambda call_id: record,
    )
    monkeypatch.setattr(
        "pt.llm.call_llm_structured",
        lambda *args, **kwargs: pytest.fail("exact resume must not dispatch"),
    )
    ledger = tmp_path / "resume.jsonl"

    with llm_run_config(
        max_budget=5.0,
        reasoning_effort="medium",
        llm_timeout=900,
        resume_source_trace_id="missing,source",
        resume_target_trace_id="target",
        resume_ledger_path=str(ledger),
    ):
        result = call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="target/case/call",
        )

    assert result.answer == "resumed"
    assert '"source_trace_id": "source/case/call"' in ledger.read_text()


def test_call_llm_resume_fails_loud_on_contract_drift(monkeypatch, tmp_path):
    from llm_client.observability.replay import build_call_snapshot, snapshot_fingerprint

    snapshot = build_call_snapshot(
        public_api="call_llm_structured",
        call_kind="structured",
        requested_model=LUNA_MODEL,
        messages=[{"role": "user", "content": "different"}],
        prompt_ref=None,
        max_budget=5.0,
        timeout=900,
        num_retries=3,
        reasoning_effort="medium",
        api_base=None,
        base_delay=1.0,
        max_delay=30.0,
        retry_on=None,
        fallback_models=None,
        public_kwargs={"max_tokens": 12_000, "temperature": 0.3},
        structured_output_mode="auto",
        response_model=_StructuredSmokeResult,
    )
    monkeypatch.setattr(
        "pt.llm._successful_call_ids_for_trace",
        lambda trace_id, task: [42],
    )
    monkeypatch.setattr(
        "llm_client.observability.replay.get_call_record",
        lambda call_id: {
            "error": None,
            "task": "pt.test",
            "call_fingerprint": snapshot_fingerprint(snapshot),
            "call_snapshot": snapshot,
            "response": '{"answer":"stale"}',
        },
    )

    with llm_run_config(
        max_budget=5.0,
        reasoning_effort="medium",
        llm_timeout=900,
        resume_source_trace_id="source",
        resume_target_trace_id="target",
        resume_ledger_path=str(tmp_path / "resume.jsonl"),
    ):
        with pytest.raises(LLMError, match="contract mismatch"):
            call_llm(
                "Why?",
                _StructuredSmokeResult,
                task="pt.test",
                trace_id="target/case/call",
            )


def test_call_llm_honors_scoped_reasoning_policy(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    with llm_run_config(
        max_budget=0.37,
        reasoning_effort="high",
        model_justification="Use the reviewed analyst route for causal inference.",
    ):
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="scoped-reasoning",
        )

    assert captured["reasoning_effort"] == "high"
    assert (
        captured["model_justification"]
        == "Use the reviewed analyst route for causal inference."
    )


def test_call_llm_honors_scoped_hard_deadline(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)
    with llm_run_config(max_budget=0.1, llm_timeout=47):
        call_llm("Why?", _StructuredSmokeResult, task="pt.test", trace_id="timeout")

    assert captured["timeout"] == 47


@pytest.mark.parametrize("field", ["reasoning_effort", "model_justification"])
def test_llm_run_config_rejects_blank_policy(field):
    kwargs = {
        "max_budget": 0.1,
        "reasoning_effort": "high",
        "model_justification": "Reviewed route.",
    }
    kwargs[field] = " "
    with pytest.raises(ValueError, match=field):
        with llm_run_config(**kwargs):
            pass


def test_call_llm_rejects_unlimited_budget():
    with pytest.raises(ValueError, match="max_budget"):
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="abc123",
            max_budget=0,
        )


def test_call_llm_forwards_explicit_output_ceiling(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    call_llm(
        "Why?",
        _StructuredSmokeResult,
        task="pt.test",
        trace_id="bounded-output",
        max_tokens=12_000,
    )

    assert captured["max_tokens"] == 12_000


def test_call_llm_applies_task_output_profile(monkeypatch):
    captured = {}

    def fake_structured(model, messages, response_model, **kwargs):
        captured.update(kwargs)
        return response_model(answer="ok"), _FakeResult()

    monkeypatch.setattr("pt.llm.call_llm_structured", fake_structured)

    call_llm(
        "Why?",
        _StructuredSmokeResult,
        task="process_tracing.test",
        trace_id="profiled-output",
    )

    assert captured["max_tokens"] == 24_000


def test_call_llm_rejects_nonpositive_output_ceiling():
    with pytest.raises(ValueError, match="max_tokens"):
        call_llm(
            "Why?",
            _StructuredSmokeResult,
            task="pt.test",
            trace_id="bounded-output",
            max_tokens=0,
        )


@pytest.mark.skipif(
    os.getenv("PT_RUN_LIVE_LLM_TESTS") != "1",
    reason="live LLM smoke; set PT_RUN_LIVE_LLM_TESTS=1 to run",
)
def test_call_llm_structured_live_smoke():
    """Live smoke test of the real boundary against a provider (opt-in).

    Replaces the old direct-litellm exploratory tests: it exercises the actual
    pt.llm.call_llm path (llm_client.call_llm_structured), which is what the
    pipeline uses.
    """
    out = call_llm(
        "Classify this Van Evera test: 'If the suspect was in the city, we would "
        "expect hotel records.' Return diagnostic_type, confidence, reasoning.",
        _LiveAssessment,
        task="pt.test.live_smoke",
        trace_id="live-smoke",
        reasoning_effort=os.getenv("PT_REASONING_EFFORT", "high"),
        model_justification=os.getenv(
            "PT_MODEL_JUSTIFICATION",
            "Live boundary smoke for the process-tracing structured-call contract.",
        ),
    )
    assert isinstance(out, _LiveAssessment)
    assert out.diagnostic_type
    assert 0.0 <= out.confidence <= 1.0


class _LiveAssessment(BaseModel):
    diagnostic_type: str = Field(description="Van Evera test type")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score")
    reasoning: str = Field(description="Reasoning for the assessment")
