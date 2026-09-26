"""Single LLM call abstraction — delegates to llm_client structured output.

The boundary is intentionally thin: it builds the system+user messages and hands
off to ``llm_client.call_llm_structured``, which owns schema enforcement (native
JSON-schema where the provider supports it, instructor fallback otherwise),
transient-error retry, and validated Pydantic parsing. We do not hand-roll schema
injection or JSON parsing here. Fail-loud: any failure raises ``LLMError``.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from typing import Callable, Iterator, Literal, ParamSpec, TypeVar
from uuid import uuid4

from dotenv import load_dotenv
from llm_client import OpenRouterRoutePolicyV1, call_llm_structured
from llm_client.core.model_execution_policy import evaluate_reasoning_policy
from pydantic import BaseModel

# Load API keys from shared secrets, then project .env for overrides
_secrets = Path.home() / ".secrets" / "api_keys.env"
if _secrets.exists():
    load_dotenv(_secrets)
load_dotenv(override=True)

T = TypeVar("T", bound=BaseModel)
P = ParamSpec("P")
R = TypeVar("R")

# Process-tracing semantic calls are deliberately pinned to the approved route.
# Environment and CLI values are validated at the shared call boundary below.
DEEPSEEK_V4_FLASH_MODEL = "openrouter/deepseek/deepseek-v4-flash"
LUNA_MODEL = "openrouter/openai/gpt-5.6-luna"
ALLOWED_MODELS = frozenset({LUNA_MODEL, DEEPSEEK_V4_FLASH_MODEL})
EXPERIMENTAL_MODEL_ALLOWLIST_ENV = "PT_EXPERIMENTAL_MODEL_ALLOWLIST"
DEFAULT_MODEL = LUNA_MODEL
DEFAULT_MAX_BUDGET = float(os.getenv("PT_MAX_BUDGET", "1.0"))
DEFAULT_LLM_TIMEOUT = int(os.getenv("PT_LLM_TIMEOUT", "300"))
DEFAULT_MAX_TOKENS = 12_000

TASK_MAX_TOKENS = {
    "process_tracing.extract_inventory": 12_000,
    "process_tracing.extract_structure": 12_000,
    "process_tracing.extract_edges": 8_000,
    "process_tracing.source_anchor_repair": 4_000,
    "process_tracing.hypothesize": 8_000,
    "process_tracing.partition": 8_000,
    "process_tracing.partition_repair": 12_000,
    "process_tracing.test": 24_000,
    "process_tracing.test.matrix": 12_000,
    "process_tracing.test.lineage": 12_000,
    "process_tracing.discriminator_audit": 16_000,
    "process_tracing.mechanism_audit": 12_000,
    "process_tracing.absence": 8_000,
    "process_tracing.synthesize": 8_000,
    "process_tracing.central_claim_inventory": 4_000,
    "process_tracing.central_claim_review": 4_000,
    "process_tracing.refine": 12_000,
    "process_tracing.critic": 12_000,
    "process_tracing.propose_model": 8_000,
}

# Prompt ceilings are part of worst-case admission (Plan 049). Every call is
# forecast against its task ceiling before provider dispatch: a prompt above the
# ceiling fails before any spend, and the admitted reservation is priced from
# the ceiling plus the output cap. The default sits at ~19% of the approved
# routes' ~1.05M-token context windows; extraction tasks are tighter because
# their inputs are bounded by chunking or by the compact edge inventory.
DEFAULT_MAX_PROMPT_TOKENS = 200_000
TASK_MAX_PROMPT_TOKENS = {
    "process_tracing.extract_inventory": 32_000,
    "process_tracing.extract_structure": 150_000,
    "process_tracing.extract_edges": 60_000,
    "process_tracing.source_anchor_repair": 32_000,
}

# Models that maintained Process Tracing code may never select, even through
# the experimental allowlist. Plan 049: the repository declares zero fallbacks
# and CONTROL-002's undeclared manual recovery-model path is retired.
PROHIBITED_MODEL_MARKERS = ("minimax",)

MAX_RETRIES = 3

_SYSTEM = (
    "You are an expert political scientist and historian performing Van Evera "
    "process tracing analysis. Respond with valid JSON matching the requested "
    "schema exactly. Keep your JSON output concise—use brief descriptions, not "
    "lengthy prose."
)

_RUN_MAX_BUDGET: ContextVar[float | None] = ContextVar(
    "process_tracing_run_max_budget",
    default=None,
)
_RUN_BUDGET_SCOPE_TRACE_ID: ContextVar[str | None] = ContextVar(
    "process_tracing_run_budget_scope_trace_id",
    default=None,
)
_RUN_BUDGET_SCOPE_MODE: ContextVar[Literal["sequential", "reserved_concurrent"]] = (
    ContextVar(
        "process_tracing_run_budget_scope_mode",
        default="sequential",
    )
)
BudgetReservation = float | Literal["forecast"]
FORECAST_RESERVATION: Literal["forecast"] = "forecast"

_RUN_BUDGET_RESERVATION: ContextVar[BudgetReservation] = ContextVar(
    "process_tracing_run_budget_reservation",
    default=FORECAST_RESERVATION,
)
_RUN_REASONING_EFFORT: ContextVar[str | None] = ContextVar(
    "process_tracing_run_reasoning_effort",
    default=None,
)
_RUN_MODEL_JUSTIFICATION: ContextVar[str | None] = ContextVar(
    "process_tracing_run_model_justification",
    default=None,
)
_RUN_LLM_TIMEOUT: ContextVar[int | None] = ContextVar(
    "process_tracing_run_llm_timeout",
    default=None,
)
_RUN_RESUME_SOURCE_TRACE_ID: ContextVar[str | None] = ContextVar(
    "process_tracing_run_resume_source_trace_id",
    default=None,
)
_RUN_RESUME_TARGET_TRACE_ID: ContextVar[str | None] = ContextVar(
    "process_tracing_run_resume_target_trace_id",
    default=None,
)
_RUN_RESUME_LEDGER_PATH: ContextVar[str | None] = ContextVar(
    "process_tracing_run_resume_ledger_path",
    default=None,
)


class LLMError(Exception):
    """Raised when an LLM call or its structured parse fails. No fallbacks—fail fast."""


def _normalize_budget_reservation(value: object) -> BudgetReservation:
    """Accept the forecast sentinel or a non-negative numeric reservation."""

    if value == FORECAST_RESERVATION:
        return FORECAST_RESERVATION
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(
            "budget_reservation must be 'forecast' or a non-negative number"
        )
    return float(value)


def task_max_prompt_tokens(task: str) -> int:
    """Return the declared prompt ceiling used for pre-dispatch admission."""

    return TASK_MAX_PROMPT_TOKENS.get(task, DEFAULT_MAX_PROMPT_TOKENS)


def _optional_nonblank(value: object, *, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string or None")
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{name} must not be blank")
    return normalized


def _approved_models() -> frozenset[str]:
    """Return canonical models plus an explicit, process-scoped experiment allowlist."""

    experimental = {
        value.strip()
        for value in os.getenv(EXPERIMENTAL_MODEL_ALLOWLIST_ENV, "").split(",")
        if value.strip()
    }
    return ALLOWED_MODELS | frozenset(experimental)


def validate_model_route(
    model: str | None,
    *,
    model_justification: str | None = None,
) -> str:
    """Validate one effective route before any pipeline call can spend budget."""

    resolved_model = model or DEFAULT_MODEL
    prohibited = [
        marker
        for marker in PROHIBITED_MODEL_MARKERS
        if marker in resolved_model.casefold()
    ]
    if prohibited:
        raise ValueError(
            f"model {resolved_model!r} is prohibited for process tracing "
            f"(retired fallback route: {prohibited}); this repository declares "
            "zero model fallbacks"
        )
    approved_models = _approved_models()
    if resolved_model not in approved_models:
        raise ValueError(
            f"model {resolved_model!r} is not approved for process tracing; "
            f"allowed models: {sorted(approved_models)}"
        )
    resolved_justification = _optional_nonblank(
        model_justification or _RUN_MODEL_JUSTIFICATION.get(),
        name="model_justification",
    )
    if resolved_model not in ALLOWED_MODELS and resolved_justification is None:
        raise ValueError(
            "an experimental process-tracing model requires model_justification"
        )
    return resolved_model


def validate_reasoning_routes(
    models: list[str],
    *,
    reasoning_effort: str | None,
) -> None:
    """Reject an unsupported shared reasoning policy before any LLM call."""

    try:
        evaluate_reasoning_policy(
            models,
            reasoning_effort=reasoning_effort,
        )
    except Exception as exc:
        raise ValueError(
            "reasoning_effort is incompatible with the configured model routes: "
            f"{exc}"
        ) from exc


@contextmanager
def llm_run_config(
    *,
    max_budget: float | None,
    budget_scope_trace_id: str | None = None,
    budget_scope_mode: Literal["sequential", "reserved_concurrent"] = "sequential",
    budget_reservation: BudgetReservation = FORECAST_RESERVATION,
    reasoning_effort: str | None = None,
    model_justification: str | None = None,
    llm_timeout: int | None = None,
    resume_source_trace_id: str | None = None,
    resume_target_trace_id: str | None = None,
    resume_ledger_path: str | None = None,
) -> Iterator[None]:
    """Scope per-run LLM configuration safely across concurrent host requests."""

    if max_budget is not None and max_budget <= 0:
        raise ValueError("max_budget must be greater than 0")
    if llm_timeout is not None and (
        isinstance(llm_timeout, bool)
        or not isinstance(llm_timeout, int)
        or llm_timeout <= 0
    ):
        raise ValueError("llm_timeout must be a positive integer")
    effort = _optional_nonblank(reasoning_effort, name="reasoning_effort")
    justification = _optional_nonblank(
        model_justification,
        name="model_justification",
    )
    budget_scope = _optional_nonblank(
        budget_scope_trace_id,
        name="budget_scope_trace_id",
    )
    if budget_scope_mode not in {"sequential", "reserved_concurrent"}:
        raise ValueError(f"unknown budget_scope_mode: {budget_scope_mode!r}")
    normalized_reservation = _normalize_budget_reservation(budget_reservation)
    if budget_scope_mode == "reserved_concurrent":
        if budget_scope is None:
            raise ValueError(
                "reserved_concurrent requires budget_scope_trace_id"
            )
        if normalized_reservation != FORECAST_RESERVATION and normalized_reservation <= 0:
            raise ValueError(
                "reserved_concurrent requires a positive budget_reservation "
                "or 'forecast'"
            )
    elif normalized_reservation != FORECAST_RESERVATION:
        raise ValueError(
            "sequential mode admits every call by worst-case forecast; a numeric "
            "budget_reservation requires reserved_concurrent"
        )
    resume_source = _optional_nonblank(
        resume_source_trace_id,
        name="resume_source_trace_id",
    )
    resume_target = _optional_nonblank(
        resume_target_trace_id,
        name="resume_target_trace_id",
    )
    resume_ledger = _optional_nonblank(
        resume_ledger_path,
        name="resume_ledger_path",
    )
    if (resume_source is None) != (resume_target is None) or (
        resume_source is None
    ) != (resume_ledger is None):
        raise ValueError(
            "resume source trace, target trace, and ledger path must be supplied together"
        )
    if resume_source is not None:
        source_traces = [item.strip() for item in resume_source.split(",")]
        if any(not item for item in source_traces):
            raise ValueError("resume source trace IDs must not be blank")
        if len(source_traces) != len(set(source_traces)):
            raise ValueError("resume source trace IDs must be unique")
        if resume_target in source_traces:
            raise ValueError("resume source and target trace IDs must differ")
    budget_token = _RUN_MAX_BUDGET.set(max_budget)
    budget_scope_token = _RUN_BUDGET_SCOPE_TRACE_ID.set(budget_scope)
    budget_scope_mode_token = _RUN_BUDGET_SCOPE_MODE.set(budget_scope_mode)
    budget_reservation_token = _RUN_BUDGET_RESERVATION.set(normalized_reservation)
    effort_token = _RUN_REASONING_EFFORT.set(effort)
    justification_token = _RUN_MODEL_JUSTIFICATION.set(justification)
    timeout_token = _RUN_LLM_TIMEOUT.set(llm_timeout)
    resume_source_token = _RUN_RESUME_SOURCE_TRACE_ID.set(resume_source)
    resume_target_token = _RUN_RESUME_TARGET_TRACE_ID.set(resume_target)
    resume_ledger_token = _RUN_RESUME_LEDGER_PATH.set(resume_ledger)
    try:
        yield
    finally:
        _RUN_RESUME_LEDGER_PATH.reset(resume_ledger_token)
        _RUN_RESUME_TARGET_TRACE_ID.reset(resume_target_token)
        _RUN_RESUME_SOURCE_TRACE_ID.reset(resume_source_token)
        _RUN_LLM_TIMEOUT.reset(timeout_token)
        _RUN_MODEL_JUSTIFICATION.reset(justification_token)
        _RUN_REASONING_EFFORT.reset(effort_token)
        _RUN_BUDGET_RESERVATION.reset(budget_reservation_token)
        _RUN_BUDGET_SCOPE_MODE.reset(budget_scope_mode_token)
        _RUN_BUDGET_SCOPE_TRACE_ID.reset(budget_scope_token)
        _RUN_MAX_BUDGET.reset(budget_token)


def with_llm_run_config(function: Callable[P, R]) -> Callable[P, R]:
    """Apply a function's run-policy keywords to all nested LLM calls."""

    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
        raw_max_budget = kwargs.get("max_budget")
        if raw_max_budget is not None and (
            isinstance(raw_max_budget, bool)
            or not isinstance(raw_max_budget, (int, float))
        ):
            raise TypeError("max_budget must be a number or None")
        max_budget = (
            float(raw_max_budget) if raw_max_budget is not None else None
        )
        reasoning_effort = _optional_nonblank(
            kwargs.get("reasoning_effort"),
            name="reasoning_effort",
        )
        budget_scope_trace_id = _optional_nonblank(
            kwargs.get("budget_scope_trace_id"),
            name="budget_scope_trace_id",
        )
        budget_scope_mode = kwargs.get("budget_scope_mode", "sequential")
        if budget_scope_mode not in {"sequential", "reserved_concurrent"}:
            raise ValueError(f"unknown budget_scope_mode: {budget_scope_mode!r}")
        raw_budget_reservation = kwargs.get(
            "budget_reservation",
            FORECAST_RESERVATION,
        )
        if raw_budget_reservation != FORECAST_RESERVATION and (
            isinstance(raw_budget_reservation, bool)
            or not isinstance(raw_budget_reservation, (int, float))
        ):
            raise TypeError("budget_reservation must be 'forecast' or a number")
        if max_budget is not None and budget_scope_trace_id is None:
            requested_trace_id = _optional_nonblank(
                kwargs.get("trace_id"),
                name="trace_id",
            )
            budget_scope_trace_id = requested_trace_id or uuid4().hex[:8]
            kwargs["trace_id"] = f"{budget_scope_trace_id}/run"
            budget_scope_mode = "reserved_concurrent"
            raw_budget_reservation = FORECAST_RESERVATION
        model_justification = _optional_nonblank(
            kwargs.get("model_justification"),
            name="model_justification",
        )
        raw_timeout = kwargs.get("llm_timeout")
        if raw_timeout is not None and (
            isinstance(raw_timeout, bool) or not isinstance(raw_timeout, int)
        ):
            raise TypeError("llm_timeout must be an integer or None")
        resume_source_trace_id = _optional_nonblank(
            kwargs.get("resume_source_trace_id"),
            name="resume_source_trace_id",
        )
        resume_target_trace_id = _optional_nonblank(
            kwargs.get("resume_target_trace_id"),
            name="resume_target_trace_id",
        )
        resume_ledger_path = _optional_nonblank(
            kwargs.get("resume_ledger_path"),
            name="resume_ledger_path",
        )
        with llm_run_config(
            max_budget=max_budget,
            budget_scope_trace_id=budget_scope_trace_id,
            budget_scope_mode=budget_scope_mode,
            budget_reservation=_normalize_budget_reservation(
                raw_budget_reservation
            ),
            reasoning_effort=reasoning_effort,
            model_justification=model_justification,
            llm_timeout=raw_timeout,
            resume_source_trace_id=resume_source_trace_id,
            resume_target_trace_id=resume_target_trace_id,
            resume_ledger_path=resume_ledger_path,
        ):
            return function(*args, **kwargs)

    return wrapped


def _task_max_tokens(task: str) -> int:
    """Return the centralized output-capacity profile for a traced task."""

    override = os.getenv("PT_MAX_TOKENS")
    if override is not None:
        try:
            value = int(override)
        except ValueError as exc:
            raise ValueError("PT_MAX_TOKENS must be a positive integer") from exc
        if value <= 0:
            raise ValueError("PT_MAX_TOKENS must be a positive integer")
        return value
    if task.startswith("process_tracing.binarize."):
        return 12_000
    return TASK_MAX_TOKENS.get(task, DEFAULT_MAX_TOKENS)


def _successful_call_ids_for_trace(trace_id: str, task: str) -> list[int]:
    """Resolve exact successful call IDs while the shared receipt adapter is broken."""

    import llm_client.io_log as io_log

    database = io_log._get_db()
    if database is None:
        return []
    rows = database.execute(
        "SELECT id FROM llm_calls "
        "WHERE trace_id = ? AND task = ? AND error IS NULL ORDER BY id",
        (trace_id, task),
    ).fetchall()
    return [int(row[0]) for row in rows]


def _resume_structured_call(
    *,
    trace_id: str,
    task: str,
    model: str,
    messages: list[dict[str, str]],
    response_model: type[T],
    max_budget: float,
    max_tokens: int,
    timeout: int,
    temperature: float,
    num_retries: int,
    reasoning_effort: str | None,
    model_justification: str | None,
) -> T | None:
    """Reuse one exact validated successful call from ordered prior trace families."""

    source_roots_value = _RUN_RESUME_SOURCE_TRACE_ID.get()
    target_root = _RUN_RESUME_TARGET_TRACE_ID.get()
    ledger_path = _RUN_RESUME_LEDGER_PATH.get()
    if source_roots_value is None:
        return None
    if target_root is None or ledger_path is None:
        raise LLMError("resume configuration is incomplete")
    if trace_id != target_root and not trace_id.startswith(target_root + "/"):
        raise LLMError(
            f"resume target trace mismatch: {trace_id!r} is outside {target_root!r}"
        )

    from llm_client.observability.replay import (
        get_call_record,
        snapshot_fingerprint,
    )

    expected_control = {
        "max_budget": max_budget,
        "timeout": timeout,
        "num_retries": num_retries,
        "reasoning_effort": reasoning_effort,
    }
    expected_kwargs = {
        "max_tokens": max_tokens,
        "temperature": temperature,
        "model_justification": model_justification,
    }
    ledger = Path(ledger_path)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    source_roots = [item.strip() for item in source_roots_value.split(",")]
    for source_root in source_roots:
        source_trace_id = source_root + trace_id[len(target_root) :]
        successful_call_ids = _successful_call_ids_for_trace(source_trace_id, task)
        if not successful_call_ids:
            continue
        if len(successful_call_ids) != 1:
            raise LLMError(
                f"resume source has ambiguous successful calls: {source_trace_id}"
            )
        call_id = successful_call_ids[0]
        record = get_call_record(call_id)
        snapshot = record.get("call_snapshot")
        if not isinstance(snapshot, dict):
            raise LLMError(f"resume source call {call_id} has no call snapshot")
        if record.get("error") is not None or record.get("task") != task:
            raise LLMError(f"resume source call {call_id} task or status mismatch")
        if record.get("call_fingerprint") != snapshot_fingerprint(snapshot):
            raise LLMError(f"resume source call {call_id} fingerprint mismatch")
        request = snapshot.get("request")
        replay = snapshot.get("replay")
        if not isinstance(request, dict) or replay != {"unsupported_keys": []}:
            raise LLMError(f"resume source call {call_id} is not exactly replayable")
        control = request.get("control")
        kwargs = request.get("kwargs")
        mismatches: list[str] = []
        if request.get("requested_model") != model:
            mismatches.append("requested_model")
        if request.get("messages") != messages:
            mismatches.append("messages")
        if request.get("response_model_fqn") != (
            f"{response_model.__module__}.{response_model.__qualname__}"
        ):
            mismatches.append("response_model_fqn")
        if request.get("response_model_schema") != response_model.model_json_schema():
            mismatches.append("response_model_schema")
        if not isinstance(control, dict) or any(
            control.get(key) != value for key, value in expected_control.items()
        ):
            mismatches.append("control")
        if not isinstance(kwargs, dict) or any(
            kwargs.get(key) != value for key, value in expected_kwargs.items()
        ):
            mismatches.append("kwargs")
        if mismatches:
            raise LLMError(
                f"resume source call {call_id} contract mismatch: {sorted(mismatches)}"
            )
        response = record.get("response")
        if not isinstance(response, str):
            raise LLMError(f"resume source call {call_id} has no structured response")
        entry = {
            "target_trace_id": trace_id,
            "source_trace_id": source_trace_id,
            "source_call_id": call_id,
            "task": task,
            "model": model,
            "call_fingerprint": record["call_fingerprint"],
            "response_sha256": hashlib.sha256(response.encode("utf-8")).hexdigest(),
        }
        try:
            parsed = response_model.model_validate_json(response)
        except Exception as exc:
            entry["status"] = "rejected_response_validation"
            entry["validation_error"] = str(exc)
            with ledger.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, sort_keys=True) + "\n")
            continue
        entry["status"] = "reused"
        with ledger.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
        print(f"  LLM call: resumed exact source call {call_id}, model={model}")
        return parsed
    return None


def call_llm(
    prompt: str,
    response_model: type[T],
    *,
    task: str,
    trace_id: str,
    model: str = DEFAULT_MODEL,
    temperature: float = 0.3,
    max_budget: float | None = None,
    max_tokens: int | None = None,
    reasoning_effort: str | None = None,
    model_justification: str | None = None,
    timeout: int | None = None,
    num_retries: int = MAX_RETRIES,
    system: str = _SYSTEM,
) -> T:
    """Call the LLM and return a validated instance of ``response_model``.

    Delegates structured-output handling (schema enforcement, instructor
    fallback, transient retry, parsing) to ``llm_client.call_llm_structured``.
    Raises ``LLMError`` on any failure (transient exhaustion, validation, etc.).
    """
    model = validate_model_route(
        model,
        model_justification=model_justification,
    )
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]
    resolved_budget = max_budget
    if resolved_budget is None:
        resolved_budget = _RUN_MAX_BUDGET.get()
    if resolved_budget is None:
        resolved_budget = float(os.getenv("PT_MAX_BUDGET", str(DEFAULT_MAX_BUDGET)))
    if resolved_budget <= 0:
        raise ValueError(
            "max_budget must be greater than 0. Set PT_MAX_BUDGET or pass "
            "max_budget explicitly."
        )
    if max_tokens is not None and max_tokens <= 0:
        raise ValueError("max_tokens must be greater than 0 when provided")
    if isinstance(num_retries, bool) or not isinstance(num_retries, int) or num_retries < 0:
        raise ValueError("num_retries must be a non-negative integer")
    resolved_max_tokens = _task_max_tokens(task) if max_tokens is None else max_tokens
    resolved_effort = _optional_nonblank(
        reasoning_effort
        or _RUN_REASONING_EFFORT.get()
        or os.getenv("PT_REASONING_EFFORT"),
        name="reasoning_effort",
    )
    resolved_justification = _optional_nonblank(
        model_justification
        or _RUN_MODEL_JUSTIFICATION.get()
        or os.getenv("PT_MODEL_JUSTIFICATION"),
        name="model_justification",
    )
    resolved_timeout = timeout or _RUN_LLM_TIMEOUT.get() or DEFAULT_LLM_TIMEOUT
    if resolved_timeout <= 0:
        raise ValueError("timeout must be greater than 0")

    call_kwargs = {
        "num_retries": num_retries,
        "task": task,
        "trace_id": trace_id,
        "max_budget": resolved_budget,
        "max_tokens": resolved_max_tokens,
        # Plan 049 admission: the shared client measures the serialized prompt
        # against this ceiling and, with a forecast reservation, prices the
        # ceiling plus output cap for every attempt before provider dispatch.
        "max_prompt_tokens": task_max_prompt_tokens(task),
        "budget_reservation": _RUN_BUDGET_RESERVATION.get(),
        "timeout": resolved_timeout,
        "temperature": temperature,
    }
    budget_scope_trace_id = _RUN_BUDGET_SCOPE_TRACE_ID.get()
    if budget_scope_trace_id is not None:
        call_kwargs["budget_scope_trace_id"] = budget_scope_trace_id
    budget_scope_mode = _RUN_BUDGET_SCOPE_MODE.get()
    if budget_scope_mode == "reserved_concurrent":
        call_kwargs["budget_scope_mode"] = budget_scope_mode
    if resolved_effort is not None:
        call_kwargs["reasoning_effort"] = resolved_effort
    if resolved_justification is not None:
        call_kwargs["model_justification"] = resolved_justification
    if model == DEEPSEEK_V4_FLASH_MODEL:
        call_kwargs["openrouter_route_policy"] = OpenRouterRoutePolicyV1(
            ignored_providers=("morph",),
        )
    if model.startswith("codex/"):
        call_kwargs.update(
            {
                "codex_transport": "cli",
                "sandbox_mode": "read-only",
                "approval_policy": "never",
                "skip_git_repo_check": True,
                "mcp_servers": {},
            }
        )

    resumed = _resume_structured_call(
        trace_id=trace_id,
        task=task,
        model=model,
        messages=messages,
        response_model=response_model,
        max_budget=resolved_budget,
        max_tokens=resolved_max_tokens,
        timeout=resolved_timeout,
        temperature=temperature,
        num_retries=num_retries,
        reasoning_effort=resolved_effort,
        model_justification=resolved_justification,
    )
    if resumed is not None:
        return resumed

    t0 = time.time()
    try:
        parsed, result = call_llm_structured(
            model,
            messages,
            response_model,
            **call_kwargs,
        )
    except Exception as e:  # fail loud — no silent fallback
        raise LLMError(f"LLM structured call failed: {e}") from e

    elapsed = time.time() - t0
    model_used = getattr(result, "model", model)
    finish = getattr(result, "finish_reason", "?")
    print(f"  LLM call: {elapsed:.1f}s, finish={finish}, model={model_used}")
    return parsed
