"""Deterministic tests for target-only terminal prose repair."""

from __future__ import annotations

from pathlib import Path

import pytest

from pt.pass_mechanism_audit import mechanism_trace_sha256
from pt.pass_terminal_prose_patch import (
    apply_terminal_prose_patch,
    synthesis_sha256,
    terminal_prose_patch_targets,
    terminal_repair_plan_sha256,
)
from pt.schemas import (
    HypothesisVerdict,
    MechanismEdgeAssessment,
    MechanismStage,
    MechanismTraceResult,
    SynthesisResult,
    TerminalProsePatch,
    TerminalRepairDirective,
    TerminalRepairPlan,
)


def _trace() -> MechanismTraceResult:
    return MechanismTraceResult(
        stages=[
            MechanismStage(
                stage_id="s1",
                sequence_index=1,
                label="Opening move",
                description="The source records the opening move.",
                approximate_date="1799",
                stage_type="initiation",
                status="observed",
                evidence_ids=["e1"],
                prediction_ids=[],
                hypothesis_ids=["h1"],
            ),
            MechanismStage(
                stage_id="s2",
                sequence_index=2,
                label="Later decree",
                description="The source records the later decree.",
                approximate_date="1799",
                stage_type="outcome",
                status="observed",
                evidence_ids=["e2"],
                prediction_ids=[],
                hypothesis_ids=["h1"],
            ),
        ],
        edges=[
            MechanismEdgeAssessment(
                edge_id="e1_2",
                source_stage_id="s1",
                target_stage_id="s2",
                relationship="preceded the decree",
                status="observed_sequence",
                evidence_ids=["e1", "e2"],
                hypothesis_ids=["h1"],
                reasoning="The opening move caused the later decree.",
            )
        ],
        established_summary="The source records an opening move and a later decree.",
        unresolved_summary="The source does not establish what caused the later decree.",
    )


def _synthesis() -> SynthesisResult:
    return SynthesisResult(
        verdicts=[
            HypothesisVerdict(
                hypothesis_id="h1",
                status="indeterminate",
                key_evidence_for=["e1"],
                key_evidence_against=["e2"],
                reasoning="The evidence leaves h1 indeterminate.",
                steelman="A defender can cite the opening move.",
            )
        ],
        comparative_analysis="The corpus does not distinguish the rival explanations.",
        analytical_narrative=(
            "The corpus establishes one causal sequence from move to decree.\n\n"
            "Further evidence is required to identify the mechanism."
        ),
        rank_stability="not_assessed",
        limitations=["Only a narrow corpus is available."],
        suggested_further_tests=["Find a contemporaneous operational record."],
    )


def _plan() -> TerminalRepairPlan:
    return TerminalRepairPlan(
        directives=[
            TerminalRepairDirective(
                target_kind="transition",
                target_id="edge_e1_2",
                accepted_statement=(
                    "The evidence establishes sequence but does not establish causation."
                ),
                forbidden_statement="The opening move caused the later decree.",
                required_disposition=(
                    "Replace the causal wording with the observed chronology only."
                ),
                evidence_ids=["e1", "e2"],
            ),
            TerminalRepairDirective(
                target_kind="synthesis",
                target_id="narrative_1",
                accepted_statement=(
                    "The component events are observed but not one established relation."
                ),
                forbidden_statement=(
                    "The corpus establishes one causal sequence from move to decree."
                ),
                required_disposition=(
                    "Describe the observations separately without a causal sequence."
                ),
                evidence_ids=["e1", "e2"],
            ),
        ]
    )


def _patch() -> TerminalProsePatch:
    trace = _trace()
    synthesis = _synthesis()
    plan = _plan()
    targets = terminal_prose_patch_targets(trace, synthesis, plan)
    return TerminalProsePatch.model_validate(
        {
            "base_mechanism_trace_sha256": mechanism_trace_sha256(trace),
            "base_synthesis_sha256": synthesis_sha256(synthesis),
            "source_repair_plan_sha256": terminal_repair_plan_sha256(plan),
            "operations": [
                {
                    "target_kind": target["target_kind"],
                    "target_id": target["target_id"],
                    "source_field": target["source_field"],
                    "replacement_text": (
                        "The source records the opening move before the later decree."
                        if target["target_kind"] == "transition"
                        else (
                            "The source records an opening move and a later decree; "
                            "it does not establish a causal relation between them."
                        )
                    ),
                }
                for target in targets
            ],
        }
    )


def test_patch_changes_only_exact_edge_and_narrative_targets() -> None:
    trace = _trace()
    synthesis = _synthesis()

    patched_trace, patched_synthesis = apply_terminal_prose_patch(
        trace,
        synthesis,
        _plan(),
        _patch(),
    )

    assert patched_trace.stages == trace.stages
    assert patched_trace.edges[0].model_dump(exclude={"reasoning"}) == (
        trace.edges[0].model_dump(exclude={"reasoning"})
    )
    assert patched_trace.edges[0].reasoning == (
        "The source records the opening move before the later decree."
    )
    assert patched_trace.established_summary == trace.established_summary
    assert patched_trace.unresolved_summary == trace.unresolved_summary
    assert patched_synthesis.verdicts == synthesis.verdicts
    assert patched_synthesis.comparative_analysis == synthesis.comparative_analysis
    assert patched_synthesis.analytical_narrative.split("\n\n")[1] == (
        synthesis.analytical_narrative.split("\n\n")[1]
    )
    assert patched_synthesis.limitations == synthesis.limitations
    assert patched_synthesis.suggested_further_tests == (
        synthesis.suggested_further_tests
    )


def test_patch_can_change_only_an_exact_edge_relationship_target() -> None:
    trace = _trace()
    synthesis = _synthesis()
    plan = TerminalRepairPlan(
        directives=[
            TerminalRepairDirective(
                target_kind="transition",
                target_id="edge_relationship_e1_2",
                accepted_statement=(
                    "The source establishes that the move preceded the decree."
                ),
                forbidden_statement=(
                    "The opening move and later decree occurred in reverse order."
                ),
                required_disposition=(
                    "State only the source-supported chronological relationship."
                ),
                evidence_ids=["e1", "e2"],
            )
        ]
    )
    targets = terminal_prose_patch_targets(trace, synthesis, plan)
    target = targets[0]
    patch = TerminalProsePatch.model_validate(
        {
            "base_mechanism_trace_sha256": mechanism_trace_sha256(trace),
            "base_synthesis_sha256": synthesis_sha256(synthesis),
            "source_repair_plan_sha256": terminal_repair_plan_sha256(plan),
            "operations": [
                {
                    "target_kind": target["target_kind"],
                    "target_id": target["target_id"],
                    "source_field": target["source_field"],
                    "replacement_text": (
                        "The source records the opening move before the later decree."
                    ),
                }
            ],
        }
    )

    patched_trace, patched_synthesis = apply_terminal_prose_patch(
        trace,
        synthesis,
        plan,
        patch,
    )

    assert patched_trace.edges[0].model_dump(exclude={"relationship"}) == (
        trace.edges[0].model_dump(exclude={"relationship"})
    )
    assert patched_trace.edges[0].relationship == (
        "The source records the opening move before the later decree."
    )
    assert patched_trace.stages == trace.stages
    assert patched_synthesis == synthesis


def test_patch_rejects_incomplete_target_coverage() -> None:
    patch = _patch().model_copy(update={"operations": _patch().operations[:1]})

    with pytest.raises(ValueError, match="target coverage mismatch"):
        apply_terminal_prose_patch(_trace(), _synthesis(), _plan(), patch)


def test_patch_rejects_retained_forbidden_statement() -> None:
    patch = _patch()
    first = patch.operations[0].model_copy(
        update={
            "replacement_text": (
                "The opening move caused the later decree. The source says so."
            )
        }
    )
    patch = patch.model_copy(update={"operations": [first, *patch.operations[1:]]})

    with pytest.raises(ValueError, match="retains forbidden statement"):
        apply_terminal_prose_patch(_trace(), _synthesis(), _plan(), patch)


def test_patch_rejects_reviewer_diagnosis_copied_into_publication_prose() -> None:
    patch = _patch()
    first = patch.operations[0].model_copy(
        update={
            "replacement_text": (
                "The evidence establishes sequence but does not establish causation."
            )
        }
    )
    patch = patch.model_copy(update={"operations": [first, *patch.operations[1:]]})

    with pytest.raises(ValueError, match="copies reviewer diagnosis"):
        apply_terminal_prose_patch(_trace(), _synthesis(), _plan(), patch)


def test_patch_schema_rejects_invalid_control_characters() -> None:
    payload = _patch().model_dump(mode="json")
    payload["operations"][0]["replacement_text"] = "Invalid\x03 replacement prose"

    with pytest.raises(ValueError, match="invalid control character"):
        TerminalProsePatch.model_validate(payload)


def test_target_mapping_supports_stage_verdict_and_comparative_fields() -> None:
    plan = TerminalRepairPlan(
        directives=[
            TerminalRepairDirective(
                target_kind="stage",
                target_id="stage_s1",
                accepted_statement="The source records only the opening move itself.",
                forbidden_statement="The opening move guaranteed the later decree.",
                required_disposition="Retain only the directly observed opening move.",
            ),
            TerminalRepairDirective(
                target_kind="synthesis",
                target_id="verdict_h1",
                accepted_statement="The evidence leaves the hypothesis indeterminate.",
                forbidden_statement="The evidence proves the hypothesis conclusively.",
                required_disposition="Preserve the indeterminate verdict exactly.",
            ),
            TerminalRepairDirective(
                target_kind="synthesis",
                target_id="comparative",
                accepted_statement="The corpus does not distinguish the explanations.",
                forbidden_statement="The corpus decisively favors one explanation.",
                required_disposition="Preserve neutral comparative support exactly.",
            ),
        ]
    )

    targets = terminal_prose_patch_targets(_trace(), _synthesis(), plan)

    assert [target["source_field"] for target in targets] == [
        "mechanism_established",
        "verdict_reasoning",
        "comparative_analysis",
    ]


def test_prompt_names_the_observed_failure_boundaries() -> None:
    prompt = Path("pt/prompts/pass_terminal_prose_patch.yaml").read_text()

    assert "Return a small typed patch, not a new" in prompt
    assert "reverse" in prompt and "chronology" in prompt
    assert "contraction into recovery" in prompt
    assert "corpus-established sequence" in prompt
    assert "Return one complete replacement" in prompt
