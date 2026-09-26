from __future__ import annotations

from types import SimpleNamespace

import pytest

from pt.revolution_review_dependence import (
    ProposedDependenceCluster,
    ReviewDependencePlanResponse,
    RivalDependenceNote,
    validate_review_dependence_plan,
)


def _inputs():
    design = SimpleNamespace(
        rivals=[SimpleNamespace(rival_id="h1"), SimpleNamespace(rival_id="h2")]
    )
    trace = SimpleNamespace(
        case_id="case_a",
        candidate_universe=[
            SimpleNamespace(anchor_id="a1", disposition="admitted"),
            SimpleNamespace(anchor_id="a2", disposition="admitted"),
            SimpleNamespace(anchor_id="a3", disposition="nondiagnostic"),
        ],
    )
    return design, trace


def _response() -> ReviewDependencePlanResponse:
    notes = [
        RivalDependenceNote(rival_id="h1", assessment="Possible common production."),
        RivalDependenceNote(rival_id="h2", assessment="Dependence remains unresolved."),
    ]
    return ReviewDependencePlanResponse(
        schema_version="revolution-review-dependence-plan/v1",
        case_id="case_a",
        clusters=[
            ProposedDependenceCluster(
                cluster_id="cluster_a",
                anchor_ids=["a1", "a2"],
                rationale="Both anchors share a stated production pathway.",
                joint_judgment_required=True,
                rival_dependence_notes=notes,
            )
        ],
        global_limit="The packet cannot establish full conditional independence.",
    )


def test_dependence_plan_partitions_admitted_anchors_and_retains_rival_notes() -> None:
    design, trace = _inputs()
    clusters = validate_review_dependence_plan(_response(), design=design, trace=trace)
    assert clusters[0].anchor_ids == ["a1", "a2"]
    assert "h1:" in clusters[0].rationale
    assert clusters[0].joint_judgment_required is True


def test_dependence_plan_rejects_missing_anchor_or_rival_note() -> None:
    design, trace = _inputs()
    missing_anchor = _response()
    missing_anchor.clusters[0].anchor_ids = ["a1"]
    with pytest.raises(ValueError, match="partition admitted anchors"):
        validate_review_dependence_plan(missing_anchor, design=design, trace=trace)

    missing_rival = _response()
    missing_rival.clusters[0].rival_dependence_notes.pop()
    with pytest.raises(ValueError, match="assess every rival"):
        validate_review_dependence_plan(missing_rival, design=design, trace=trace)
