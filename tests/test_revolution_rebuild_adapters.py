from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from pt.revolution_bounded_source_assessment import (
    SourceAnchorReviewChunkResponse,
    SourceAnchorReviewJudgment,
    SourceChunkObservation,
)
from pt.revolution_candidate_screening import (
    AnchorScreenJudgment,
    CandidateScreeningChunkResponse,
)
from pt.revolution_rebuild_adapters import RevolutionRebuildStageAdapters
from pt.revolution_rebuild_runner import execute_rebuild_plan
from pt.revolution_review_dependence import (
    ProposedDependenceCluster,
    ReviewDependencePlanResponse,
    RivalDependenceNote,
)
from pt.revolution_source_development import sha256_json
from pt.schemas_study import CaseTraceProposal, EffectiveSourceAssessment

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.
pytestmark = requires_data_root



ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "compile_plan043_adapters",
    ROOT / "scripts/compile_plan043_revolution_rebuild.py",
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _historical_assessments() -> dict[str, EffectiveSourceAssessment]:
    values: dict[str, EffectiveSourceAssessment] = {}
    for path in MODULE.SLICE_A.glob("cases/*/assessment.json"):
        item = EffectiveSourceAssessment.model_validate_json(path.read_text())
        values[item.proposal.need_id] = item
    for path in MODULE.SLICE_B.glob("cases/*/complete_source_packet.json"):
        payload = json.loads(path.read_text())
        for need in payload["need_packets"]:
            item = EffectiveSourceAssessment.model_validate(need["assessment"])
            values[item.proposal.need_id] = item
    return values


def _chunk_fixture(task, adapters, assessments) -> bytes:
    anchors = adapters._chunks(task)[task.chunk_index - 1]
    selected = {
        anchor_id
        for judgment in assessments[task.need_id].proposal.source_judgments
        for anchor_id in judgment.relevant_anchor_ids
    }
    response = SourceAnchorReviewChunkResponse(
        schema_version="revolution-source-anchor-review-chunk/v1",
        chunk_id=f"source_review_{task.need_id}_{task.chunk_index:03d}",
        judgments=[
            SourceAnchorReviewJudgment(
                anchor_id=item.anchor_id,
                source_id=item.source_id,
                disposition=(
                    "retain_for_assessment"
                    if item.anchor_id in selected
                    else "not_relevant"
                ),
                substantive_relevance="Provider-free replay of retained prior disposition.",
                context_limit="Fixture replay does not make a fresh semantic judgment.",
            )
            for item in anchors
        ],
        source_observations=[
            SourceChunkObservation(
                source_id=source_id,
                observed_contribution="Provider-free retained fixture observation.",
                authorship_or_origin_limit="Retained fixture; no fresh adjudication.",
                audience_and_purpose_limit="Retained fixture; no fresh adjudication.",
                competence_and_access_limit="Retained fixture; no fresh adjudication.",
                temporal_proximity_limit="Retained fixture; no fresh adjudication.",
                preservation_and_authenticity_limit="Retained fixture; no fresh adjudication.",
                incentive_and_dependence_limit="Retained fixture; no fresh adjudication.",
            )
            for source_id in sorted({item.source_id for item in anchors})
        ],
    )
    return response.model_dump_json().encode()


def _reconciliation_fixture(assessment: EffectiveSourceAssessment) -> bytes:
    payload = assessment.proposal.model_dump(mode="json")
    for judgment in payload["source_judgments"]:
        for field in (
            "audience",
            "purpose",
            "competence",
            "preservation",
            "temporal_proximity",
        ):
            if not judgment.get(field):
                judgment[field] = (
                    "Provider-free fixture value; fresh semantic review remains unexecuted."
                )
    return json.dumps(payload).encode()


def _historical_trace_proposals() -> dict[str, CaseTraceProposal]:
    values = {}
    for path in MODULE.TRACE_ROOT.glob("cases/*/case_trace_proposal.json"):
        item = CaseTraceProposal.model_validate_json(path.read_text())
        values[item.case_id] = item
    return values


def _screening_fixture(task, adapters, proposals) -> bytes:
    selected = {
        selection.anchor_id
        for surface in [
            *proposals[task.case_id].evidence_appraisals,
            *proposals[task.case_id].stages,
            *proposals[task.case_id].edges,
        ]
        for selection in surface.anchor_selections
    }
    design = adapters.effective_design()
    anchors = adapters._screening_chunks(task.case_id)[task.chunk_index - 1]
    return CandidateScreeningChunkResponse(
        schema_version="revolution-candidate-screening-chunk/v1",
        chunk_id=f"screen_{task.case_id}_{task.chunk_index:04d}",
        judgments=[
            AnchorScreenJudgment(
                anchor_id=item.anchor_id,
                source_id=item.source_id,
                disposition="eligible" if item.anchor_id in selected else "rejected",
                proposition="Provider-free retained fixture proposition.",
                disposition_reason="Fixture replay does not make a fresh semantic judgment.",
                rival_ids=(
                    [rival.rival_id for rival in design.rivals]
                    if item.anchor_id in selected
                    else []
                ),
                implication_ids=(
                    [value.implication_id for value in design.observable_implications]
                    if item.anchor_id in selected
                    else []
                ),
            )
            for item in anchors
        ],
    ).model_dump_json().encode()


def _trace_fixture(task, adapters, proposals) -> bytes:
    proposal = proposals[task.case_id]
    payload = proposal.model_dump(mode="json")
    screening = adapters.screening_artifact(task.case_id)
    eligible = {item.anchor_id: item for item in adapters._screening_chunks(task.case_id)[0]}
    eligible = {
        item.anchor_id: item
        for chunk in adapters._screening_chunks(task.case_id)
        for item in chunk
        if any(
            record.anchor_id == item.anchor_id and record.disposition == "eligible"
            for record in screening.records
        )
    }
    for surface_name in ("evidence_appraisals", "stages", "edges"):
        for surface in payload[surface_name]:
            for selection in surface["anchor_selections"]:
                selection["selected_quote"] = eligible[selection["anchor_id"]].exact_text[:300]
    design = adapters.effective_design()
    payload["candidate_dispositions"] = [
        {
            "anchor_id": record.anchor_id,
            "source_id": record.source_id,
            "disposition": "admitted",
            "proposition": record.proposition,
            "disposition_reason": "Provider-free replay of an already used anchor.",
            "rival_ids": [item.rival_id for item in design.rivals],
            "implication_ids": [
                item.implication_id for item in design.observable_implications
            ],
        }
        for record in screening.records
        if record.disposition == "eligible"
    ]
    return json.dumps(payload).encode()


def _dependence_fixture(task, adapters) -> bytes:
    trace = {item.case_id: item for item in adapters.materialized_traces()}[
        task.case_id
    ]
    anchors = [
        item.anchor_id for item in trace.candidate_universe if item.disposition == "admitted"
    ]
    design = adapters.effective_design()
    return ReviewDependencePlanResponse(
        schema_version="revolution-review-dependence-plan/v1",
        case_id=task.case_id,
        clusters=[
            ProposedDependenceCluster(
                cluster_id=f"fixture_cluster_{task.case_id}",
                anchor_ids=anchors,
                rationale="Provider-free complete-custody fixture cluster.",
                joint_judgment_required=True,
                rival_dependence_notes=[
                    RivalDependenceNote(
                        rival_id=item.rival_id,
                        assessment="Fixture replay; fresh dependence judgment unexecuted.",
                    )
                    for item in design.rivals
                ],
            )
        ],
        global_limit="Provider-free fixture; no fresh semantic judgment.",
    ).model_dump_json().encode()


@pytest.mark.plans(43)
def test_source_and_design_adapters_replay_real_prompts_and_typed_lineage(
    tmp_path: Path,
) -> None:
    plan = MODULE.compile_plan()
    context = MODULE.build_adapter_context(plan, run_root=tmp_path)
    adapters = RevolutionRebuildStageAdapters(context)
    assessments = _historical_assessments()
    pair_review = (MODULE.SLICE_A / "pair_review.json").read_bytes()
    packet_review = (MODULE.SLICE_B / "packet_review.json").read_bytes()
    design_proposal = (MODULE.TRACE_ROOT / "design_proposal.json").read_bytes()
    design_audit = (MODULE.TRACE_ROOT / "design_audit.json").read_bytes()
    executed = []

    for task in plan.tasks:
        if task.stage == "candidate_screening":
            break
        dependencies = {
            item: (tmp_path / adapters.tasks[item].output_path).read_bytes()
            for item in task.depends_on
        }
        prompt = adapters.render_prompt(task, dependencies)
        assert prompt.strip()
        if task.stage == "source_anchor_review":
            raw = _chunk_fixture(task, adapters, assessments)
        elif task.stage == "source_assessment_reconciliation":
            raw = _reconciliation_fixture(assessments[task.need_id])
        elif task.stage == "source_pair_review":
            raw = pair_review
        elif task.stage == "source_packet_review":
            raw = packet_review
        elif task.stage == "design_proposal":
            raw = design_proposal
        elif task.stage == "design_audit":
            raw = design_audit
        else:  # pragma: no cover - protects additions to the frozen stage order
            raise AssertionError(task.stage)
        semantic_sha = adapters.validate_artifact(task, raw)
        assert len(semantic_sha) == 64
        path = tmp_path / task.output_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        executed.append(task.stage)

    assert set(executed) == {
        "source_anchor_review",
        "source_assessment_reconciliation",
        "source_pair_review",
        "source_packet_review",
        "design_proposal",
        "design_audit",
    }
    assert adapters.effective_design_brief()["source_packet_sha256s"] == [
        sha256_json(item) for item in adapters.complete_packets()
    ]
    assert adapters.effective_design().case_ids == [
        item.case_id for item in context.source_design.selected_cases
    ]


@pytest.mark.plans(43)
def test_all_stage_adapters_execute_and_resume_the_frozen_51_task_fixture(
    tmp_path: Path,
) -> None:
    plan = MODULE.compile_plan()
    context = MODULE.build_adapter_context(plan, run_root=tmp_path)
    adapters = RevolutionRebuildStageAdapters(context)
    assessments = _historical_assessments()
    proposals = _historical_trace_proposals()
    calls = []

    def dispatch(task, prompt, logical_call_id):
        del prompt, logical_call_id
        calls.append(task.task_id)
        if task.stage == "source_anchor_review":
            return _chunk_fixture(task, adapters, assessments)
        if task.stage == "source_assessment_reconciliation":
            return _reconciliation_fixture(assessments[task.need_id])
        if task.stage == "source_pair_review":
            return (MODULE.SLICE_A / "pair_review.json").read_bytes()
        if task.stage == "source_packet_review":
            return (MODULE.SLICE_B / "packet_review.json").read_bytes()
        if task.stage == "design_proposal":
            return (MODULE.TRACE_ROOT / "design_proposal.json").read_bytes()
        if task.stage == "design_audit":
            return (MODULE.TRACE_ROOT / "design_audit.json").read_bytes()
        if task.stage == "candidate_screening":
            return _screening_fixture(task, adapters, proposals)
        if task.stage == "case_trace":
            return _trace_fixture(task, adapters, proposals)
        if task.stage == "terminal_audit":
            return (MODULE.TRACE_ROOT / "terminal_audit.json").read_bytes()
        if task.stage == "dependence_plan":
            return _dependence_fixture(task, adapters)
        raise AssertionError(task.stage)

    first = execute_rebuild_plan(
        plan=plan,
        run_root=tmp_path,
        render_prompt=adapters.render_prompt,
        dispatch=dispatch,
        dispatch_kind="fixture",
        authorize_paid_dispatch=False,
        artifact_validator=adapters.validate_artifact,
    )
    assert len(calls) == 51
    assert {item.status for item in first.task_receipts} == {"executed"}
    calls.clear()
    second = execute_rebuild_plan(
        plan=plan,
        run_root=tmp_path,
        render_prompt=adapters.render_prompt,
        dispatch=dispatch,
        dispatch_kind="fixture",
        authorize_paid_dispatch=False,
        artifact_validator=adapters.validate_artifact,
    )
    assert calls == []
    assert {item.status for item in second.task_receipts} == {"resumed"}
