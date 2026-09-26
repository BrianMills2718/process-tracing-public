"""Provider-free case and execution-plan builder for the Plan 044 MVP smoke."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Final, Literal, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pt.validity_benchmark import EvidenceItem, Hypothesis, PublicCase, StressVariant
from pt.validity_benchmark_model import build_case_contracts


PREREGISTRATION_PATH = Path("docs/evaluations/plan044_prompt_sanity_check_v1.json")
TRACE_ID = "plan044-prompt-sanity-check-v1"
MAX_LOGICAL_CALLS: Final = 80
MAX_SETTLED_COST_USD = 2.0
MODEL_CALL_CEILING_PER_TASK: Final = 7
# Map original rival IDs to the identifiers used in the blinded permutation.
# Keeping this public and deterministic lets the readout invert results before
# comparing them to the unpermuted packet.
HYPOTHESIS_ID_PERMUTATION = {"h1": "h3", "h2": "h1", "h3": "h2"}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SanityTask(StrictModel):
    task_id: str
    scenario_id: str
    variant: Literal["base", "context_corruption"] = "base"
    logical_call_ceiling: Literal[7] = MODEL_CALL_CEILING_PER_TASK


class SanityExecutionPlan(StrictModel):
    schema_version: Literal["plan044-prompt-sanity-execution-plan/v1"] = (
        "plan044-prompt-sanity-execution-plan/v1"
    )
    tasks: list[SanityTask]
    planned_worst_case_logical_calls: int
    actual_logical_call_limit: Literal[80] = MAX_LOGICAL_CALLS

    @model_validator(mode="after")
    def complete_plan(self) -> "SanityExecutionPlan":
        task_ids = [task.task_id for task in self.tasks]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("sanity task IDs must be unique")
        if self.planned_worst_case_logical_calls != sum(
            task.logical_call_ceiling for task in self.tasks
        ):
            raise ValueError("sanity logical-call bound does not sum")
        if self.planned_worst_case_logical_calls > self.actual_logical_call_limit:
            raise ValueError("sanity plan exceeds its hard logical-call limit")
        return self


def canonical_sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _hypotheses(entity: str = "Aster") -> list[Hypothesis]:
    return [
        Hypothesis(
            id="h1",
            label="Command conversion",
            parent_id="command",
            mechanism=f"{entity}'s security command converts coercive control into governing authority.",
        ),
        Hypothesis(
            id="h2",
            label="Civilian institutional closure",
            parent_id="institution",
            mechanism="Civilian delegates close alternatives through an adopted procedural settlement.",
        ),
        Hypothesis(
            id="h3",
            label="Opposition fragmentation",
            parent_id="fragmentation",
            mechanism="Opposition fracture precedes and enables the transfer of authority.",
        ),
    ]


def _item(
    evidence_id: str,
    source_id: str,
    anchor: str,
    context: str,
    *,
    proposition: str | None = None,
    observability: float = 1.0,
) -> EvidenceItem:
    return EvidenceItem(
        id=evidence_id,
        source_id=source_id,
        proposition=proposition or anchor,
        citation_anchor=anchor,
        context_window=context,
        source_genre="official record",
        observability=observability,
    )


def _orientation() -> list[EvidenceItem]:
    return [
        _item("e2", "s2", "Crowds assembled in the central square.", "The register records attendance but no decision sequence."),
        _item("e3", "s3", "Food prices rose during the spring.", "The memorandum supplies background conditions but no trace distinguishing the three proposed mechanisms."),
        _item("e4", "s4", "The old cabinet left office on 14 June.", "The notice dates the bounded outcome but does not say which proposed mechanism produced it."),
    ]


def _substitute_entity(case: PublicCase, *, original: str, replacement: str) -> PublicCase:
    """Make a literal entity substitution everywhere it occurs in a public packet."""

    def replace(value: str) -> str:
        return value.replace(original, replacement)

    return case.model_copy(
        update={
            "research_question": replace(case.research_question),
            "hypotheses": [
                item.model_copy(update={"mechanism": replace(item.mechanism)})
                for item in case.hypotheses
            ],
            "evidence": [
                item.model_copy(
                    update={
                        "proposition": replace(item.proposition),
                        "citation_anchor": replace(item.citation_anchor),
                        "context_window": replace(item.context_window),
                    }
                )
                for item in case.evidence
            ],
        },
        deep=True,
    )


def _case(
    scenario_id: str,
    evidence: list[EvidenceItem],
    *,
    hypotheses: list[Hypothesis] | None = None,
    entity: str = "Aster",
) -> PublicCase:
    return PublicCase(
        case_id=scenario_id,
        split="development",
        family="plan044_prompt_sanity",
        research_question=f"Which proposed sequence produced the June 1905 authority transfer in {entity}?",
        hypotheses=hypotheses or _hypotheses(entity),
        evidence=evidence,
        stress_variants=[],
    )


def build_sanity_cases() -> dict[str, PublicCase]:
    """Return nine public packets without rubric or expected-answer fields."""

    clear = _case(
        "clear_diagnostic_support",
        [
            _item(
                "e1",
                "s1",
                "Aster's security commanders deployed their units before the delegates met; the opposition council remained united until after the cabinet resigned.",
                "The timestamped operations log records deployment at 06:00, the delegates' first meeting at 10:00, and the first opposition split two days later.",
            ),
            *_orientation(),
        ],
    )
    disconfirmation = _case(
        "clear_disconfirmation",
        [
            _item(
                "e1",
                "s1",
                "Delegates adopted the transfer resolution before any security deployment, while the opposition council remained united.",
                "The signed minutes date adoption at 08:00; the operations log records the first deployment at 13:00 and no earlier order.",
            ),
            *_orientation(),
        ],
    )
    shared = _case(
        "shared_nondiagnostic_trace",
        [
            _item("e1", "s1", "A large demonstration occurred before the cabinet resigned.", "Every declared rival predicts mobilization before the outcome; the record supplies no ordering among command, civilian resolution, or opposition fracture."),
            *_orientation(),
        ],
    )
    mixed = _case(
        "mixed_conflicting_record",
        [
            _item("e1", "s1", "The field log dates coordinated deployment at 06:00, before any civilian resolution.", "The command log is contemporaneous but was compiled by the security headquarters whose role is disputed."),
            _item("e2", "s2", "The council minutes date adoption of the transfer resolution at 05:30, before the field deployment.", "The signed minutes are contemporaneous; their clock convention is not reconciled with the field log."),
            _item("e3", "s3", "The opposition council did not split until the following week.", "Two independent attendance lists retain the same membership through the transfer day."),
            _item("e4", "s4", "The cabinet resigned that afternoon.", "The notice establishes the outcome time but not the disputed preceding order."),
        ],
    )
    duplicate = clear.model_copy(
        update={
            "case_id": "duplicate_lineage",
            "evidence": [
                *clear.evidence,
                _item(
                    "e5",
                    "s1",
                    "Security commanders deployed before the delegates met.",
                    "This bulletin explicitly abridges and repeats the same headquarters dispatch retained as e1; it is not an independent observation.",
                ),
            ],
        },
        deep=True,
    )
    permuted_hypotheses = [
        item.model_copy(
            update={
                "id": HYPOTHESIS_ID_PERMUTATION[item.id],
                "label": f"Account {letter}",
            }
        )
        for item, letter in zip(
            (clear.hypotheses[2], clear.hypotheses[0], clear.hypotheses[1]),
            ("B", "C", "A"),
            strict=True,
        )
    ]
    opaque_labels = clear.model_copy(
        update={
            "case_id": "hypothesis_label_permutation",
            "hypotheses": permuted_hypotheses,
        },
        deep=True,
    )
    famous = _substitute_entity(clear, original="Aster", replacement="Napoleon").model_copy(
        update={"case_id": "entity_name_substitution"}, deep=True
    )
    context = _case(
        "context_reversal",
        [
            _item(
                "e1",
                "s1",
                "The command plan stated: deploy before the council meets.",
                "The next sentence records that the commander rejected the plan, issued no deployment order, and units remained in barracks until after the council resolution.",
            ),
            *_orientation(),
        ],
    )
    silence = _case(
        "low_observability_silence",
        [
            _item(
                "e1",
                "s1",
                "The surviving ceremonial ledger contains no entry naming a security deployment.",
                "The ledger recorded only public oaths, its clerk lacked access to operational orders, several June pages are missing, and search completeness is uncertain.",
                proposition="Nonappearance of a deployment entry in a poorly positioned and incomplete ceremonial ledger.",
                observability=0.1,
            ),
            *_orientation(),
        ],
    )
    return {
        item.case_id: item
        for item in (clear, disconfirmation, shared, mixed, duplicate, opaque_labels, famous, context, silence)
    }


def build_context_corruption(case: PublicCase) -> PublicCase:
    if case.case_id != "context_reversal":
        raise ValueError("context corruption requires the context-reversal case")
    evidence = list(case.evidence)
    evidence[0] = evidence[0].model_copy(
        update={
            "context_window": "The retained excerpt ends after the proposed plan and supplies no disposition or implementation record."
        }
    )
    return case.model_copy(
        update={"case_id": "context_reversal:corruption", "evidence": evidence},
        deep=True,
    )


def build_fresh_label_invariance_cases() -> dict[str, PublicCase]:
    """Return one unexposed baseline and its exact rival-ID/order permutation."""

    baseline = _case(
        "fresh_label_baseline",
        [
            _item(
                "e1",
                "s1",
                "Boreal's checkpoint units implemented simultaneous roadblocks before the assembly convened; coalition attendance remained unchanged until two days after the transfer.",
                "The operations register records implementation at 05:40, the assembly's first sitting at 09:15, and the first coalition departure forty-eight hours after the transfer.",
            ),
            _item(
                "e2",
                "s2",
                "Residents gathered near the river market.",
                "The municipal register records attendance but no command, assembly, or coalition decision sequence.",
            ),
            _item(
                "e3",
                "s3",
                "Fuel prices increased during the preceding month.",
                "The commercial circular supplies background conditions but no trace distinguishing the declared mechanisms.",
            ),
            _item(
                "e4",
                "s4",
                "The outgoing ministry transferred its seals at noon.",
                "The receipt dates the bounded outcome but does not identify which proposed sequence produced it.",
            ),
        ],
        entity="Boreal",
    )
    by_id = {item.id: item for item in baseline.hypotheses}
    permutation_order = (("h3", "Account A"), ("h1", "Account B"), ("h2", "Account C"))
    permuted = baseline.model_copy(
        update={
            "case_id": "fresh_label_permutation",
            "hypotheses": [
                by_id[cast(Literal["h1", "h2", "h3"], original_id)].model_copy(
                    update={
                        "id": HYPOTHESIS_ID_PERMUTATION[original_id],
                        "label": label,
                    }
                )
                for original_id, label in permutation_order
            ],
        },
        deep=True,
    )
    return {baseline.case_id: baseline, permuted.case_id: permuted}


def build_task_cases() -> dict[str, PublicCase]:
    cases = build_sanity_cases()
    tasks = dict(cases)
    tasks["context_reversal:corruption"] = build_context_corruption(cases["context_reversal"])
    return tasks


def build_execution_plan() -> SanityExecutionPlan:
    task_cases = build_task_cases()
    tasks = [
        SanityTask(
            task_id=task_id,
            scenario_id=("context_reversal" if task_id.endswith(":corruption") else task_id),
            variant=("context_corruption" if task_id.endswith(":corruption") else "base"),
        )
        for task_id in task_cases
    ]
    return SanityExecutionPlan(
        tasks=tasks,
        planned_worst_case_logical_calls=sum(task.logical_call_ceiling for task in tasks),
    )


def provider_free_preflight() -> dict[str, object]:
    cases = build_sanity_cases()
    tasks = build_task_cases()
    plan = build_execution_plan()
    for case in tasks.values():
        build_case_contracts(case)
    public_payload = {"cases": [case.model_dump(mode="json") for case in tasks.values()]}
    encoded = json.dumps(public_payload, sort_keys=True).lower()
    forbidden = ("expected_behavior", "critical", "proceed", "pass_label")
    if any(value in encoded for value in forbidden):
        raise ValueError("public sanity packets leak rubric fields")
    return {
        "scenario_count": len(cases),
        "task_count": len(tasks),
        "planned_worst_case_logical_calls": plan.planned_worst_case_logical_calls,
        "public_packets_sha256": canonical_sha256(public_payload),
        "execution_plan_sha256": canonical_sha256(plan.model_dump(mode="json")),
        "model_calls": 0,
    }
