"""Hash-bound repair of only terminal prose rejected by exhaustive review."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from typing import Any, Literal

from llm_client import render_prompt
from pydantic import create_model

from pt.llm import call_llm
from pt.pass_mechanism_audit import mechanism_trace_sha256
from pt.pass_mechanism_patch import _canonical_sha256
from pt.schemas import (
    ExtractionResult,
    HypothesisSpace,
    MechanismTraceResult,
    SynthesisResult,
    TerminalProsePatch,
    TerminalRepairDirective,
    TerminalRepairPlan,
)
from pt.pass_common import PROMPTS_DIR, optional_model_kwargs


def terminal_repair_directive_sha256(
    directive: TerminalRepairDirective,
) -> str:
    """Return the canonical identity of one exact terminal-review directive."""

    return _canonical_sha256(directive)


def terminal_repair_plan_sha256(plan: TerminalRepairPlan) -> str:
    """Return the canonical identity of the complete repair plan."""

    return _canonical_sha256(plan)


def synthesis_sha256(synthesis: SynthesisResult) -> str:
    """Return the canonical identity of terminal synthesis prose and metadata."""

    return _canonical_sha256(synthesis)


def terminal_prose_patch_sha256(patch: TerminalProsePatch) -> str:
    """Return the canonical identity of one exact terminal prose patch."""

    return _canonical_sha256(patch)


def _text_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalized(value: str) -> str:
    return " ".join(value.split()).casefold()


def _narrative_paragraphs(synthesis: SynthesisResult) -> list[str]:
    return [
        paragraph.strip()
        for paragraph in synthesis.analytical_narrative.split("\n\n")
        if paragraph.strip()
    ]


def _target_record(
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
    directive: TerminalRepairDirective,
) -> dict[str, str]:
    target_id = directive.target_id
    if directive.target_kind == "stage":
        if not target_id.startswith("stage_"):
            raise ValueError(f"stage repair target has invalid ID: {target_id}")
        stage_id = target_id.removeprefix("stage_")
        stage = next(
            (item for item in mechanism_trace.stages if item.stage_id == stage_id),
            None,
        )
        if stage is None:
            raise ValueError(
                f"terminal prose patch references unknown stage {stage_id}"
            )
        return {
            "target_kind": "stage",
            "target_id": target_id,
            "source_field": "mechanism_established",
            "text": stage.description,
        }
    if directive.target_kind == "transition":
        if target_id.startswith("edge_relationship_"):
            edge_id = target_id.removeprefix("edge_relationship_")
            edge = next(
                (item for item in mechanism_trace.edges if item.edge_id == edge_id),
                None,
            )
            if edge is None:
                raise ValueError(
                    "terminal prose patch references unknown edge relationship "
                    f"{edge_id}"
                )
            return {
                "target_kind": "transition",
                "target_id": target_id,
                "source_field": "mechanism_unresolved",
                "text": edge.relationship,
            }
        if not target_id.startswith("edge_"):
            raise ValueError(f"transition repair target has invalid ID: {target_id}")
        edge_id = target_id.removeprefix("edge_")
        edge = next(
            (item for item in mechanism_trace.edges if item.edge_id == edge_id),
            None,
        )
        if edge is None:
            raise ValueError(f"terminal prose patch references unknown edge {edge_id}")
        return {
            "target_kind": "transition",
            "target_id": target_id,
            "source_field": "mechanism_unresolved",
            "text": edge.reasoning,
        }
    if target_id.startswith("verdict_"):
        hypothesis_id = target_id.removeprefix("verdict_")
        verdict = next(
            (
                item
                for item in synthesis.verdicts
                if item.hypothesis_id == hypothesis_id
            ),
            None,
        )
        if verdict is None:
            raise ValueError(
                f"terminal prose patch references unknown verdict {hypothesis_id}"
            )
        return {
            "target_kind": "synthesis",
            "target_id": target_id,
            "source_field": "verdict_reasoning",
            "text": verdict.reasoning,
        }
    if target_id == "comparative":
        return {
            "target_kind": "synthesis",
            "target_id": target_id,
            "source_field": "comparative_analysis",
            "text": synthesis.comparative_analysis,
        }
    if target_id.startswith("narrative_"):
        try:
            index = int(target_id.removeprefix("narrative_"))
        except ValueError as exc:
            raise ValueError(
                f"terminal prose patch has invalid narrative target {target_id}"
            ) from exc
        paragraphs = _narrative_paragraphs(synthesis)
        if index < 1 or index > len(paragraphs):
            raise ValueError(
                f"terminal prose patch references unknown narrative target {target_id}"
            )
        return {
            "target_kind": "synthesis",
            "target_id": target_id,
            "source_field": "analytical_narrative",
            "text": paragraphs[index - 1],
        }
    raise ValueError(f"unsupported synthesis repair target: {target_id}")


def terminal_prose_patch_targets(
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
    plan: TerminalRepairPlan,
) -> list[dict[str, Any]]:
    """Return one immutable target record for every distinct repair target."""

    records: dict[tuple[str, str], dict[str, Any]] = {}
    directive_hashes: dict[tuple[str, str], list[str]] = defaultdict(list)
    for directive in plan.directives:
        record = _target_record(mechanism_trace, synthesis, directive)
        key = (directive.target_kind, directive.target_id)
        prior = records.get(key)
        if prior is not None and prior != record:
            raise ValueError(f"terminal repair target changed within plan: {key}")
        records[key] = record
        directive_hashes[key].append(terminal_repair_directive_sha256(directive))
    return [
        record
        | {
            "expected_text_sha256": _text_sha256(record["text"]),
            "directive_sha256s": directive_hashes[key],
        }
        for key, record in records.items()
    ]


def apply_terminal_prose_patch(
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
    plan: TerminalRepairPlan,
    patch: TerminalProsePatch,
) -> tuple[MechanismTraceResult, SynthesisResult]:
    """Apply complete target coverage while preserving all non-target fields."""

    if patch.base_mechanism_trace_sha256 != mechanism_trace_sha256(mechanism_trace):
        raise ValueError("terminal prose patch is stale for the mechanism trace")
    if patch.base_synthesis_sha256 != synthesis_sha256(synthesis):
        raise ValueError("terminal prose patch is stale for the synthesis")
    if patch.source_repair_plan_sha256 != terminal_repair_plan_sha256(plan):
        raise ValueError("terminal prose patch is stale for the repair plan")

    targets = terminal_prose_patch_targets(mechanism_trace, synthesis, plan)
    expected = {
        (target["target_kind"], target["target_id"]): target for target in targets
    }
    operations = {
        (operation.target_kind, operation.target_id): operation
        for operation in patch.operations
    }
    if set(operations) != set(expected):
        raise ValueError(
            "terminal prose patch target coverage mismatch: "
            f"expected={sorted(expected)}, actual={sorted(operations)}"
        )

    replacements: dict[tuple[str, str], str] = {}
    directives_by_hash = {
        terminal_repair_directive_sha256(directive): directive
        for directive in plan.directives
    }
    for key, operation in operations.items():
        target = expected[key]
        if operation.source_field != target["source_field"]:
            raise ValueError(f"terminal prose patch source field mismatch for {key}")
        replacement = operation.replacement_text.strip()
        if replacement == target["text"]:
            raise ValueError(f"terminal prose patch is a no-op for {key}")
        replacement_normalized = _normalized(replacement)
        for directive_hash in target["directive_sha256s"]:
            directive = directives_by_hash[directive_hash]
            forbidden = _normalized(directive.forbidden_statement)
            if forbidden and forbidden in replacement_normalized:
                raise ValueError(
                    f"terminal prose patch retains forbidden statement for {key}"
                )
            reviewer_diagnosis = _normalized(directive.accepted_statement)
            if reviewer_diagnosis and reviewer_diagnosis in replacement_normalized:
                raise ValueError(
                    "terminal prose patch copies reviewer diagnosis into publication "
                    f"prose for {key}"
                )
        replacements[key] = replacement

    patched_stages = [
        stage.model_copy(
            update={"description": replacements[("stage", f"stage_{stage.stage_id}")]},
            deep=True,
        )
        if ("stage", f"stage_{stage.stage_id}") in replacements
        else stage.model_copy(deep=True)
        for stage in mechanism_trace.stages
    ]
    patched_edges = [
        edge.model_copy(
            update={
                **(
                    {"reasoning": replacements[("transition", f"edge_{edge.edge_id}")]}
                    if ("transition", f"edge_{edge.edge_id}") in replacements
                    else {}
                ),
                **(
                    {
                        "relationship": replacements[
                            ("transition", f"edge_relationship_{edge.edge_id}")
                        ]
                    }
                    if (
                        "transition",
                        f"edge_relationship_{edge.edge_id}",
                    )
                    in replacements
                    else {}
                ),
            },
            deep=True,
        )
        if (
            ("transition", f"edge_{edge.edge_id}") in replacements
            or (
                "transition",
                f"edge_relationship_{edge.edge_id}",
            )
            in replacements
        )
        else edge.model_copy(deep=True)
        for edge in mechanism_trace.edges
    ]
    patched_mechanism = mechanism_trace.model_copy(
        update={"stages": patched_stages, "edges": patched_edges},
        deep=True,
    )

    patched_verdicts = [
        verdict.model_copy(
            update={
                "reasoning": replacements[
                    ("synthesis", f"verdict_{verdict.hypothesis_id}")
                ]
            },
            deep=True,
        )
        if ("synthesis", f"verdict_{verdict.hypothesis_id}") in replacements
        else verdict.model_copy(deep=True)
        for verdict in synthesis.verdicts
    ]
    comparative = replacements.get(
        ("synthesis", "comparative"), synthesis.comparative_analysis
    )
    narrative_replacements = {
        int(target_id.removeprefix("narrative_")): replacement
        for (kind, target_id), replacement in replacements.items()
        if kind == "synthesis" and target_id.startswith("narrative_")
    }
    paragraph_index = 0
    patched_raw_paragraphs = []
    for raw_paragraph in synthesis.analytical_narrative.split("\n\n"):
        if not raw_paragraph.strip():
            patched_raw_paragraphs.append(raw_paragraph)
            continue
        paragraph_index += 1
        patched_raw_paragraphs.append(
            narrative_replacements.get(paragraph_index, raw_paragraph)
        )
    patched_synthesis = synthesis.model_copy(
        update={
            "verdicts": patched_verdicts,
            "comparative_analysis": comparative,
            "analytical_narrative": "\n\n".join(patched_raw_paragraphs),
        },
        deep=True,
    )
    return patched_mechanism, patched_synthesis


def run_terminal_prose_patch(
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
    plan: TerminalRepairPlan,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    *,
    model: str | None,
    trace_id: str,
    source_scope_context: str | None = None,
    num_retries: int | None = None,
) -> TerminalProsePatch:
    """Elicit one complete target-only patch through the governed LLM boundary."""

    targets = terminal_prose_patch_targets(mechanism_trace, synthesis, plan)
    evidence_ids = {
        evidence_id
        for directive in plan.directives
        for evidence_id in directive.evidence_ids
    }
    evidence = [
        item.model_dump(mode="json")
        for item in extraction.evidence
        if item.id in evidence_ids
    ]
    base_mechanism_hash = mechanism_trace_sha256(mechanism_trace)
    base_synthesis_hash = synthesis_sha256(synthesis)
    plan_hash = terminal_repair_plan_sha256(plan)
    messages = render_prompt(
        PROMPTS_DIR / "pass_terminal_prose_patch.yaml",
        research_question=hypothesis_space.research_question,
        base_mechanism_trace_sha256=base_mechanism_hash,
        base_synthesis_sha256=base_synthesis_hash,
        source_repair_plan_sha256=plan_hash,
        targets_json=json.dumps(targets, indent=2),
        repair_plan_json=plan.model_dump_json(indent=2),
        evidence_json=json.dumps(evidence, indent=2),
        mechanism_trace_json=mechanism_trace.model_dump_json(indent=2),
        synthesis_json=synthesis.model_dump_json(indent=2),
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
    )
    response_model = create_model(
        "TerminalProsePatchResponse",
        __base__=TerminalProsePatch,
        base_mechanism_trace_sha256=(Literal[base_mechanism_hash], ...),
        base_synthesis_sha256=(Literal[base_synthesis_hash], ...),
        source_repair_plan_sha256=(Literal[plan_hash], ...),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if isinstance(num_retries, bool) or num_retries < 0:
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    raw = call_llm(
        messages[0]["content"],
        response_model,
        task="process_tracing.terminal_prose_patch",
        trace_id=trace_id,
        **kwargs,
    )
    patch = TerminalProsePatch.model_validate(raw.model_dump())
    apply_terminal_prose_patch(mechanism_trace, synthesis, plan, patch)
    return patch
