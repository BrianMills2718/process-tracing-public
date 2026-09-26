"""Shared boilerplate for the pt/pass_*.py LLM-call wrapper modules."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

PROMPTS_DIR = Path(__file__).parent / "prompts"


def default_trace_id(trace_id: str | None) -> str:
    """Return the given trace_id, or a fresh short one if none was supplied."""
    return trace_id if trace_id is not None else uuid4().hex[:8]


def optional_model_kwargs(model: str | None) -> dict[str, Any]:
    """Build the call_llm ``model`` kwarg only when a model override is given."""
    return {"model": model} if model else {}
