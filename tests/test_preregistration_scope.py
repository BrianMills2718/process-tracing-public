"""What a preregistration freezes, and what it deliberately does not."""

from __future__ import annotations

import json

import pytest

from pt.preregistration import (
    PreregistrationDriftError,
    assert_plan_document_preregistered,
    assert_work_graph_preregistered,
    compare_plan_document,
    is_plan_document,
    is_work_graph,
)

PLAN = """# Plan #001: Example

**Status:** Preregistered
**Priority:** Critical
**Blocked By:** Plan 000
**Blocks:** everything downstream

## Decision And Claim

The producer distinguishes eligible silence from positive observation.

## Checklist

- [ ] Preregistration commit pushed.
- [ ] Cases acquired.

## Stop Rules

- Stop before dispatch until the preregistration commit is on the remote.
"""


def _lifecycle_advanced() -> str:
    """The same plan after it ran: status, boxes, and a readout section."""
    return (
        PLAN.replace("**Status:** Preregistered", "**Status:** Complete")
        .replace("**Blocked By:** Plan 000", "**Blocked By:** None")
        .replace("**Blocks:** everything downstream", "**Blocks:** nothing")
        .replace("- [ ]", "- [x]")
        + "\n## Readout\n\nThe run completed and was signed off.\n"
    )


def test_lifecycle_progress_is_not_drift() -> None:
    """Status, priority, dependencies, boxes, and a new section are all fine."""
    drift = assert_plan_document_preregistered(
        PLAN, _lifecycle_advanced(), relative_path="docs/plans/001_example.md"
    )
    assert drift.added == ("Readout",)
    assert not drift.violates_preregistration


def test_editing_a_preregistered_section_is_drift() -> None:
    """The case the guard exists for: loosening a stop rule after the fact."""
    tampered = PLAN.replace("Stop before dispatch", "Proceed before dispatch")

    with pytest.raises(PreregistrationDriftError, match="Stop Rules"):
        assert_plan_document_preregistered(
            PLAN, tampered, relative_path="docs/plans/001_example.md"
        )


def test_rewriting_the_claim_is_drift() -> None:
    tampered = PLAN.replace(
        "distinguishes eligible silence from positive observation",
        "distinguishes whatever the data happened to support",
    )

    with pytest.raises(PreregistrationDriftError, match="Decision And Claim"):
        assert_plan_document_preregistered(
            PLAN, tampered, relative_path="docs/plans/001_example.md"
        )


def test_deleting_a_preregistered_section_is_drift() -> None:
    without = "\n".join(
        line for line in PLAN.splitlines() if line != "## Stop Rules"
    )

    with pytest.raises(PreregistrationDriftError, match="Stop Rules"):
        assert_plan_document_preregistered(
            PLAN, without, relative_path="docs/plans/001_example.md"
        )


def test_a_new_section_alone_never_violates() -> None:
    """Recording what happened is always allowed; altering the promise is not."""
    drift = compare_plan_document(PLAN, PLAN + "\n## Later\n\nnotes\n")
    assert drift.added == ("Later",)
    assert drift.modified == ()
    assert drift.removed == ()
    assert not drift.violates_preregistration


GRAPH = {
    "units": [
        {
            "id": "u1",
            "scope": "acquire three formal-record cases",
            "depends_on": [],
            "status": "ready",
            "updated_at": "2026-08-06T00:00:00Z",
            "record_version": 1,
            "claimability": "ready_for_execution",
        }
    ]
}


def _graph(**overrides) -> bytes:
    unit = {**GRAPH["units"][0], **overrides}
    return json.dumps({"units": [unit]}).encode("utf-8")


def test_work_unit_execution_state_may_advance() -> None:
    assert_work_graph_preregistered(
        _graph(),
        _graph(
            status="accepted",
            updated_at="2026-08-07T03:37:58Z",
            record_version=2,
            claimability="not_applicable",
        ),
        relative_path="docs/plans/001.work-graph.json",
    )


def test_changing_a_work_unit_scope_is_drift() -> None:
    with pytest.raises(PreregistrationDriftError, match="work graph changed"):
        assert_work_graph_preregistered(
            _graph(),
            _graph(scope="acquire whichever cases are convenient"),
            relative_path="docs/plans/001.work-graph.json",
        )


def test_changing_work_unit_dependencies_is_drift() -> None:
    with pytest.raises(PreregistrationDriftError, match="work graph changed"):
        assert_work_graph_preregistered(
            _graph(),
            _graph(depends_on=["u0"]),
            relative_path="docs/plans/001.work-graph.json",
        )


def test_unparseable_graph_is_not_waved_through() -> None:
    """A graph that cannot be read is not a graph that can be shown unchanged."""
    with pytest.raises(PreregistrationDriftError, match="unparseable"):
        assert_work_graph_preregistered(
            b"{not json", b"{also not json", relative_path="x.work-graph.json"
        )


def test_only_plan_narrative_and_work_graphs_are_lifecycle_bearing() -> None:
    """Source packets, theories, and designs keep an exact byte comparison."""
    assert is_plan_document("docs/plans/034_example.md")
    assert is_work_graph("docs/plans/34_example.work-graph.json")
    for exact in (
        "docs/source_packets/FOMC_OCTOBER_1979_SOURCE_PACKET.json",
        "input_text/theories/fomc_october_1979_rivals.txt",
        "input_text/inference_designs/fomc_october_1979_theory_first.json",
    ):
        assert not is_plan_document(exact)
        assert not is_work_graph(exact)


def _graph_with_approvals(approvals: list[str], status: str = "ready") -> bytes:
    return json.dumps(
        {
            "units": [
                {
                    "id": "u1",
                    "scope": "acquire three formal-record cases",
                    "depends_on": [],
                    "status": status,
                    "updated_at": "2026-08-06T00:00:00Z",
                    "record_version": 1,
                    "claimability": "ready_for_execution",
                    "readiness": {"status": status, "approvals": approvals},
                }
            ]
        }
    ).encode("utf-8")


def test_a_sign_off_may_be_recorded() -> None:
    """Approvals accumulate as work is reviewed."""
    assert_work_graph_preregistered(
        _graph_with_approvals([]),
        _graph_with_approvals(["eval-decision-signoff:SIGNED-OFF"], status="complete"),
        relative_path="docs/plans/001.work-graph.json",
    )


def test_removing_a_recorded_sign_off_is_drift() -> None:
    with pytest.raises(PreregistrationDriftError, match="appended"):
        assert_work_graph_preregistered(
            _graph_with_approvals(["eval-decision-signoff:SIGNED-OFF"]),
            _graph_with_approvals([]),
            relative_path="docs/plans/001.work-graph.json",
        )


def test_rewriting_a_recorded_sign_off_is_drift() -> None:
    """Changing a verdict already on the record is exactly what this catches."""
    with pytest.raises(PreregistrationDriftError, match="appended"):
        assert_work_graph_preregistered(
            _graph_with_approvals(["eval-decision-signoff:REJECTED"]),
            _graph_with_approvals(["eval-decision-signoff:SIGNED-OFF"]),
            relative_path="docs/plans/001.work-graph.json",
        )


def test_dependency_frontmatter_is_not_drift() -> None:
    """Project-meta Plan #289 added typed dependency metadata to locked plans."""

    from pt.preregistration import compare_plan_document

    frozen = "# Plan 35\n\n**Status:** Preregistered\n\n## Contract\n\nRun six cases.\n"
    current = (
        "---\n"
        'plan_id: "process_tracing#35"\n'
        'dependencies: ["process_tracing#34"]\n'
        "dependency_evidence:\n"
        '  "process_tracing#34": "**Blocked By:** Plan 034"\n'
        'dependencies_reviewed: "2026-09-15"\n'
        "---\n" + frozen
    )
    assert not compare_plan_document(frozen, current).violates_preregistration


def test_frontmatter_with_any_other_key_is_still_drift() -> None:
    from pt.preregistration import compare_plan_document

    frozen = "# Plan 35\n\n## Contract\n\nRun six cases.\n"
    current = '---\nplan_id: "process_tracing#35"\ncase_count: 5\n---\n' + frozen
    assert compare_plan_document(frozen, current).modified == ("<preamble>",)
