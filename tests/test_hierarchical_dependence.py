"""Contract and math tests for ordered trace-production dependence."""

import pytest
from pydantic import ValidationError

from pt.bayesian import run_bayesian_update
from pt.pass_test import complete_source_dependence_groups
from pt.schemas import (
    Evidence,
    EvidenceLikelihood,
    ExtractionResult,
    HypothesisLikelihood,
    TestingResult,
    TraceDependenceGroup,
    TraceDependenceModel,
)


def _vec(evidence_id: str) -> EvidenceLikelihood:
    return EvidenceLikelihood(
        evidence_id=evidence_id,
        hypothesis_likelihoods=[
            HypothesisLikelihood(
                hypothesis_id="h1",
                relative_likelihood=3.0,
                diagnostic_type="straw_in_the_wind",
            ),
            HypothesisLikelihood(
                hypothesis_id="h2",
                relative_likelihood=1.0,
                diagnostic_type="straw_in_the_wind",
            ),
        ],
        relevance=1.0,
        justification="Fixture likelihood vector.",
    )


def _group(
    group_id: str,
    level: str,
    evidence_ids: list[str],
    rho: float,
) -> TraceDependenceGroup:
    return TraceDependenceGroup(
        group_id=group_id,
        level=level,  # type: ignore[arg-type]
        evidence_ids=evidence_ids,
        dependence_strength=rho,
        reason=f"Fixture {level} lineage.",
    )


def test_hierarchy_rejects_overlap_within_one_level() -> None:
    with pytest.raises(ValidationError, match="same dependence level"):
        TraceDependenceModel(
            groups=[
                _group("event_a", "event", ["e1", "e2"], 0.8),
                _group("event_b", "event", ["e2", "e3"], 0.8),
            ]
        )


def test_hierarchy_rejects_partial_overlap_across_levels() -> None:
    with pytest.raises(ValidationError, match="partial cross-level overlap"):
        TraceDependenceModel(
            groups=[
                _group("event_a", "event", ["e1", "e2"], 0.8),
                _group("source_a", "source", ["e2", "e3"], 0.9),
            ]
        )


def test_source_groups_are_completed_from_grounded_source_ids() -> None:
    extraction = ExtractionResult(
        summary="Fixture",
        evidence=[
            Evidence(id="e1", description="First", source_text="First", source_id="s1"),
            Evidence(id="e2", description="Second", source_text="Second", source_id="s1"),
            Evidence(id="e3", description="Third", source_text="Third", source_id="s2"),
        ],
    )
    model = complete_source_dependence_groups(
        TraceDependenceModel(groups=[]),
        extraction,
        excluded_evidence_ids=set(),
    )

    source_groups = [group for group in model.groups if group.level == "source"]
    assert len(source_groups) == 1
    assert source_groups[0].evidence_ids == ["e1", "e2"]
    assert source_groups[0].group_id == "source_s1"


def test_source_completion_rejects_model_group_that_splits_one_source() -> None:
    extraction = ExtractionResult(
        summary="Fixture",
        evidence=[
            Evidence(id="e1", description="First", source_text="First", source_id="s1"),
            Evidence(id="e2", description="Second", source_text="Second", source_id="s1"),
            Evidence(id="e3", description="Third", source_text="Third", source_id="s1"),
        ],
    )
    proposed = TraceDependenceModel(
        groups=[_group("source_partial", "source", ["e1", "e2"], 0.9)]
    )

    with pytest.raises(ValueError, match="does not match deterministic source membership"):
        complete_source_dependence_groups(
            proposed,
            extraction,
            excluded_evidence_ids=set(),
        )


def test_cross_source_event_group_is_scoped_before_source_completion() -> None:
    extraction = ExtractionResult(
        summary="Fixture",
        evidence=[
            Evidence(id="e1", description="First", source_text="First", source_id="s1"),
            Evidence(id="e2", description="Second", source_text="Second", source_id="s1"),
            Evidence(id="e3", description="Third", source_text="Third", source_id="s2"),
            Evidence(id="e4", description="Fourth", source_text="Fourth", source_id="s2"),
        ],
    )
    proposed = TraceDependenceModel(
        groups=[_group("shared_event", "event", ["e1", "e2", "e3", "e4"], 0.8)]
    )

    completed = complete_source_dependence_groups(
        proposed,
        extraction,
        excluded_evidence_ids=set(),
    )

    event_groups = [group for group in completed.groups if group.level == "event"]
    source_groups = [group for group in completed.groups if group.level == "source"]
    assert {tuple(group.evidence_ids) for group in event_groups} == {
        ("e1", "e2"),
        ("e3", "e4"),
    }
    assert {tuple(group.evidence_ids) for group in source_groups} == {
        ("e1", "e2"),
        ("e3", "e4"),
    }


def test_model_groups_are_closed_into_a_laminar_hierarchy() -> None:
    extraction = ExtractionResult(
        summary="Fixture",
        evidence=[
            Evidence(id="e1", description="First", source_text="First", source_id="s1"),
            Evidence(id="e2", description="Second", source_text="Second", source_id="s1"),
            Evidence(id="e3", description="Third", source_text="Third", source_id="s1"),
            Evidence(id="e4", description="Fourth", source_text="Fourth", source_id="s1"),
        ],
    )
    proposed = TraceDependenceModel.model_construct(
        groups=[
            _group("claim_a", "claim", ["e1", "e2"], 0.95),
            _group("claim_b", "claim", ["e2", "e3"], 0.9),
            _group("event_a", "event", ["e3", "e4"], 0.8),
        ]
    )

    completed = complete_source_dependence_groups(
        proposed,
        extraction,
        excluded_evidence_ids=set(),
    )

    claim = next(group for group in completed.groups if group.level == "claim")
    event = next(group for group in completed.groups if group.level == "event")
    source = next(group for group in completed.groups if group.level == "source")
    assert claim.evidence_ids == ["e1", "e2", "e3"]
    assert set(event.evidence_ids) == {"e1", "e2", "e3", "e4"}
    assert source.evidence_ids == ["e1", "e2", "e3", "e4"]
    assert "Deterministic transitive closure" in claim.reason
    assert "Deterministic laminar closure" in event.reason


def test_ordered_pooling_reduces_two_event_units_to_one_source_lineage() -> None:
    testing = TestingResult(
        evidence_likelihoods=[_vec(f"e{i}") for i in range(1, 5)],
        dependence_model=TraceDependenceModel(
            groups=[
                _group("event_1", "event", ["e1", "e2"], 1.0),
                _group("event_2", "event", ["e3", "e4"], 1.0),
                _group("source_1", "source", ["e1", "e2", "e3", "e4"], 1.0),
            ]
        ),
    )

    result = run_bayesian_update(testing, ["h1", "h2"])

    assert [row.level for row in result.dependence_summary] == [
        "claim",
        "event",
        "source",
        "author",
    ]
    event = next(row for row in result.dependence_summary if row.level == "event")
    source = next(row for row in result.dependence_summary if row.level == "source")
    assert event.input_effective_count == pytest.approx(4.0)
    assert event.output_effective_count == pytest.approx(2.0)
    assert source.input_effective_count == pytest.approx(2.0)
    assert source.output_effective_count == pytest.approx(1.0)
    assert all(
        row.output_effective_count <= row.input_effective_count
        for row in result.dependence_summary
    )
    h1 = next(item for item in result.posteriors if item.hypothesis_id == "h1")
    assert len(h1.updates) == 1


def test_legacy_flat_clusters_remain_supported() -> None:
    legacy = TestingResult.model_validate(
        {
            "evidence_likelihoods": [
                _vec("e1").model_dump(),
                _vec("e2").model_dump(),
            ],
            "dependence_clusters": [
                {
                    "evidence_ids": ["e1", "e2"],
                    "reason": "Legacy same-source cluster.",
                    "lineage_type": "shared_source",
                    "dependence_strength": 1.0,
                }
            ],
        }
    )

    result = run_bayesian_update(legacy, ["h1", "h2"])
    h1 = next(item for item in result.posteriors if item.hypothesis_id == "h1")
    assert len(h1.updates) == 1
    assert result.dependence_summary == []


def test_hierarchy_effective_count_excludes_neutralized_rows() -> None:
    neutral = _vec("e1")
    neutral.relevance = 0.0
    testing = TestingResult(
        evidence_likelihoods=[neutral, _vec("e2")],
        dependence_model=TraceDependenceModel(groups=[]),
    )

    result = run_bayesian_update(testing, ["h1", "h2"])

    assert result.dependence_summary[0].input_effective_count == pytest.approx(1.0)
    assert result.dependence_summary[-1].output_effective_count == pytest.approx(1.0)


def test_hierarchy_uses_an_active_member_as_the_pooled_representative() -> None:
    neutral = _vec("e1")
    neutral.relevance = 0.0
    testing = TestingResult(
        evidence_likelihoods=[neutral, _vec("e2")],
        dependence_model=TraceDependenceModel(
            groups=[_group("claim_1", "claim", ["e1", "e2"], 1.0)]
        ),
    )

    result = run_bayesian_update(testing, ["h1", "h2"])

    h1 = next(item for item in result.posteriors if item.hypothesis_id == "h1")
    assert [update.evidence_id for update in h1.updates] == ["e2"]
