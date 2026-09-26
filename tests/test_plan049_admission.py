"""Plan 049: worst-case spend admission and zero-fallback policy.

These tests drive the real Process Tracing boundary (``pt.llm.call_llm``) into
the real pinned ``llm_client`` admission path. Only the provider runtime
function is replaced (mock-ok: the claim under test is that admission decides
before any provider function runs, and settles the observed cost afterwards).
The observability store is isolated per test.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from unittest.mock import patch

import pytest
from llm_client import io_log
from llm_client.core.data_types import LLMCallResult
from pydantic import BaseModel

from pt.llm import (
    LUNA_MODEL,
    LLMError,
    TASK_MAX_PROMPT_TOKENS,
    call_llm,
    llm_run_config,
    task_max_prompt_tokens,
    validate_model_route,
)

pytestmark = pytest.mark.plans(49)

REPO_ROOT = Path(__file__).resolve().parents[1]
PROVIDER = "llm_client.execution.structured_runtime._call_llm_structured_impl"


class _Answer(BaseModel):
    answer: str


@pytest.fixture(autouse=True)
def _isolated_observability(tmp_path: Path):
    saved = (
        io_log._enabled,
        io_log._data_root,
        io_log._project,
        io_log._db_path,
        io_log._db_conn,
        io_log._last_cleanup_date,
    )
    io_log._enabled = True
    io_log._data_root = tmp_path
    io_log._project = "process_tracing_plan049_test"
    io_log._db_path = tmp_path / "observability.db"
    io_log._db_conn = None
    io_log._last_cleanup_date = None
    with patch("llm_client.execution.call_contracts.check_project_month_budget"):
        yield
    if io_log._db_conn is not None:
        io_log._db_conn.close()
    (
        io_log._enabled,
        io_log._data_root,
        io_log._project,
        io_log._db_path,
        io_log._db_conn,
        io_log._last_cleanup_date,
    ) = saved


def _luna_forecast(task: str) -> float:
    """Worst-case reservation the shared client should price for one PT call."""

    from pt.llm import MAX_RETRIES, _task_max_tokens

    return (MAX_RETRIES + 1) * (
        task_max_prompt_tokens(task) * 0.0000002 + _task_max_tokens(task) * 0.0000012
    )


def test_call_that_would_cross_remaining_budget_is_rejected_before_dispatch():
    task = "process_tracing.extract_edges"
    forecast = _luna_forecast(task)
    settled = 1.0 - forecast / 2

    with (
        patch(
            "llm_client.execution.call_contracts._io_log.get_cost",
            return_value=settled,
        ),
        patch(PROVIDER) as provider,
        llm_run_config(max_budget=1.0, budget_scope_trace_id="plan049-run"),
        pytest.raises(LLMError, match="Budget reservation exceeds"),
    ):
        call_llm(
            "Construct edges.",
            _Answer,
            task=task,
            trace_id="plan049-run/edges",
            model=LUNA_MODEL,
            reasoning_effort="medium",
        )

    provider.assert_not_called()


def test_oversized_prompt_is_rejected_before_dispatch():
    task = "process_tracing.extract_inventory"
    oversized = "x" * (task_max_prompt_tokens(task) * 4 + 4_000)

    with (
        patch(PROVIDER) as provider,
        llm_run_config(max_budget=5.0, budget_scope_trace_id="plan049-size"),
        pytest.raises(LLMError, match="exceeds max_prompt_tokens before provider dispatch"),
    ):
        call_llm(
            oversized,
            _Answer,
            task=task,
            trace_id="plan049-size/inventory",
            model=LUNA_MODEL,
            reasoning_effort="medium",
        )

    provider.assert_not_called()


def test_forecast_reservation_settles_actual_cost_and_releases_capacity():
    task = "process_tracing.extract_inventory"
    observed_cost = 0.0031

    def provider(model, messages, response_model, **kwargs):
        return response_model(answer="ok"), LLMCallResult(
            content='{"answer":"ok"}',
            usage={"prompt_tokens": 100, "completion_tokens": 5, "total_tokens": 105},
            cost=observed_cost,
            model=model,
        )

    with (
        patch(PROVIDER, side_effect=provider),
        llm_run_config(
            max_budget=2.0,
            budget_scope_trace_id="plan049-settle",
            budget_scope_mode="reserved_concurrent",
        ),
    ):
        parsed = call_llm(
            "Extract.",
            _Answer,
            task=task,
            trace_id="plan049-settle/inventory",
            model=LUNA_MODEL,
            reasoning_effort="medium",
        )

    assert parsed.answer == "ok"
    rows = io_log._get_db().execute(
        "SELECT reserved_microusd, status, settled_cost_microusd "
        "FROM budget_reservations WHERE scope_trace_id = ?",
        ("plan049-settle",),
    ).fetchall()
    assert len(rows) == 1
    reserved, status, settled = rows[0]
    assert status == "settled"
    assert reserved == pytest.approx(_luna_forecast(task) * 1_000_000, rel=1e-6)
    assert settled == pytest.approx(observed_cost * 1_000_000, rel=1e-6)
    assert settled < reserved


def test_every_extraction_task_declares_a_ceiling_far_below_luna_context():
    luna_context_tokens = 1_050_000
    for task in (
        "process_tracing.extract_inventory",
        "process_tracing.extract_structure",
        "process_tracing.extract_edges",
    ):
        assert task in TASK_MAX_PROMPT_TOKENS
        assert TASK_MAX_PROMPT_TOKENS[task] <= luna_context_tokens * 0.2
    assert task_max_prompt_tokens("process_tracing.synthesize") <= luna_context_tokens * 0.2


@pytest.mark.parametrize(
    "model", ["openrouter/minimax/minimax-m3", "minimax/MiniMax-M3"]
)
def test_minimax_is_rejected_even_through_the_experimental_allowlist(
    monkeypatch, model
):
    monkeypatch.setenv("PT_EXPERIMENTAL_MODEL_ALLOWLIST", model)

    with pytest.raises(ValueError, match="prohibited for process tracing"):
        validate_model_route(model, model_justification="recovery attempt")


def test_repository_declares_zero_model_fallbacks():
    registry = json.loads((REPO_ROOT / "llm_client_fallbacks.json").read_text())

    assert registry["schema_version"] == "model-fallback-registry/v1"
    assert registry["project"] == "process_tracing"
    assert registry["fallbacks"] == []


def test_strict_fallback_inventory_passes_with_zero_sites():
    from llm_client.fallback_policy import build_fallback_inventory

    inventory = build_fallback_inventory([REPO_ROOT])

    assert inventory.status == "ok"
    assert inventory.records == []


def test_maintained_source_selects_no_minimax_route():
    """Maintained code and config may not name a MiniMax model at all."""

    pattern = re.compile(r"minimax", re.IGNORECASE)
    offenders = [
        f"{path.relative_to(REPO_ROOT)}:{line_number}"
        for directory in ("pt", "scripts", "config")
        for path in sorted((REPO_ROOT / directory).rglob("*"))
        if path.is_file() and path.suffix in {".py", ".json", ".yaml", ".yml", ".toml"}
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        )
        if pattern.search(line) and "PROHIBITED_MODEL_MARKERS" not in line
    ]

    assert offenders == [], offenders


def test_no_active_entrypoint_invokes_frozen_control002_runners():
    """The frozen A1/A2/A3 runners live only in the CONTROL-002 data root."""

    pattern = re.compile(r"control002_run[A-Za-z0-9_]*\.py")
    offenders = [
        str(path.relative_to(REPO_ROOT))
        for directory in ("pt", "scripts", "config")
        for path in sorted((REPO_ROOT / directory).rglob("*"))
        if path.is_file()
        and path.suffix in {".py", ".json", ".yaml", ".yml", ".toml", ".sh"}
        and pattern.search(path.read_text(encoding="utf-8"))
    ]
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

    assert offenders == []
    assert not pattern.search(makefile)


def test_ladder_groups_exact_pages_by_collection_document_number():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "control002_ladder", REPO_ROOT / "scripts" / "control002_ladder.py"
    )
    assert spec is not None and spec.loader is not None
    ladder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ladder)
    corpus = (
        "===== SOURCE_PDF_PAGE_0001 =====\nmap noise\n\n"
        "===== SOURCE_PDF_PAGE_0002 =====\n7. McCone, Memorandum. 1 October\nbody a\n\n"
        "===== SOURCE_PDF_PAGE_0003 =====\n7. (Continu ed)\nbody b\n\n"
        "===== SOURCE_PDF_PAGE_0004 =====\n8. Cable, 2 October\nbody c\n"
    )

    grouped = ladder.documents(corpus)

    assert sorted(grouped) == [7, 8]
    assert [page for page, _ in grouped[7]] == [2, 3]
    assert "".join(block for _, block in grouped[7]) + "".join(
        block for _, block in grouped[8]
    ) == corpus[corpus.index("===== SOURCE_PDF_PAGE_0002") :]
