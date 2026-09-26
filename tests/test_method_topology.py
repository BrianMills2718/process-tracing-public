"""Focused controls for the producer-owned Process Tracing topology record."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from pt.method_topology import ConnectionKind, ProcessTracingMethodTopology, process_tracing_method_topology


def test_topology_preserves_non_linear_method_controls() -> None:
    """The workbench fixture must not collapse back into an ordered list."""
    topology = process_tracing_method_topology()
    kinds = {connection.connection_kind for connection in topology.connections}

    assert len(topology.phases) == 4
    assert len(topology.moves) >= 12
    assert {
        ConnectionKind.ARTIFACT_FLOW,
        ConnectionKind.RETAINED_CONTEXT,
        ConnectionKind.CONTROL_GATE,
        ConnectionKind.FEEDBACK,
        ConnectionKind.PROHIBITED_TRANSITION,
    } == kinds
    assert any(connection.creates_successor_version for connection in topology.connections)
    assert {outcome.outcome_kind for outcome in topology.terminal_outcomes} == {
        "bounded_result",
        "qualified_result",
        "refusal",
        "acquisition_agenda",
    }


def test_topology_json_is_deterministic() -> None:
    """A downstream fixture can bind exact producer bytes without a network dependency."""
    first = json.dumps(process_tracing_method_topology().model_dump(mode="json"), indent=2, sort_keys=True)
    second = json.dumps(process_tracing_method_topology().model_dump(mode="json"), indent=2, sort_keys=True)
    assert first == second


def test_topology_rejects_a_dangling_connection() -> None:
    """Projection cannot silently invent or lose an endpoint."""
    payload = process_tracing_method_topology().model_dump(mode="json")
    payload["connections"][0]["target_ref"] = "pt.move.missing"
    with pytest.raises(ValidationError, match="connection endpoint"):
        ProcessTracingMethodTopology.model_validate(payload)


def test_topology_rejects_removed_feedback() -> None:
    """A linearized mutation fails at the producer boundary."""
    payload = process_tracing_method_topology().model_dump(mode="json")
    payload["connections"] = [
        connection
        for connection in payload["connections"]
        if connection["connection_kind"] != ConnectionKind.FEEDBACK
    ]
    with pytest.raises(ValidationError, match="preserve flow, gates, feedback"):
        ProcessTracingMethodTopology.model_validate(payload)
