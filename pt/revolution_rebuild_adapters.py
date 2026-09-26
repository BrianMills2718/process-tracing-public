"""Typed stage adapters for the frozen Plan 043 revolution rebuild.

The generic runner owns ordering, authorization, and checkpoints.  These
adapters own the semantic-stage contract: reconstructing the exact prompt from
retained custody, validating raw structured responses, and deriving the
effective upstream artifacts needed by later stages.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from pt.revolution_bounded_source_assessment import (
    SYSTEM_PROMPT as SOURCE_REVIEW_SYSTEM_PROMPT,
    SourceAnchorReviewChunkResponse,
    build_source_assessment_chunks,
    render_source_anchor_review_prompt,
    render_source_assessment_reconciliation_prompt,
    validate_reconciled_source_assessment,
    validate_source_anchor_review_chunk,
)
from pt.revolution_case_trace import (
    SYSTEM_PROMPT as CASE_TRACE_SYSTEM_PROMPT,
    materialize_case_traces,
    render_case_trace_prompt,
    render_design_audit_prompt,
    render_design_prompt,
    render_terminal_audit_prompt,
    validate_case_trace_proposal,
    validate_design_audit,
    validate_design_proposal,
    validate_terminal_audit,
)
from pt.revolution_candidate_screening import (
    SYSTEM_PROMPT as SCREENING_SYSTEM_PROMPT,
    CandidateScreeningArtifact,
    CandidateScreeningChunkResponse,
    assemble_screening_artifact,
    build_screening_chunks,
    eligible_anchors,
    render_screening_prompt,
    screening_sha256,
    validate_screening_chunk,
)
from pt.revolution_rebuild_plan import RebuildTask, RevolutionRebuildExecutionPlan
from pt.revolution_source_development import (
    SYSTEM_PROMPT as SOURCE_DEVELOPMENT_SYSTEM_PROMPT,
    build_source_role_inventory,
    canonical_json,
    materialize_case_packets,
    materialize_complete_case_packets,
    render_packet_review_prompt,
    render_pair_review_prompt,
    sha256_json,
    validate_packet_completeness_review,
    validate_pair_review,
)
from pt.revolution_review_dependence import (
    SYSTEM_PROMPT as DEPENDENCE_SYSTEM_PROMPT,
    ReviewDependencePlanResponse,
    render_review_dependence_prompt,
    validate_review_dependence_plan,
)
from pt.schemas_study import (
    AcquiredSource,
    CaseSourcePlan,
    CaseSourcePacket,
    CaseTraceDesignAudit,
    CaseTraceDesignProposal,
    CaseTraceProposal,
    CaseTraceTerminalAudit,
    ComparativeSourceDesign,
    CompleteCaseSourcePacket,
    EffectiveSourceAssessment,
    PairedSourceReview,
    SourceAssessmentProposal,
    SourcePacketCompletenessReview,
    SourcePassageAnchor,
    StrictStudyModel,
)


@dataclass(frozen=True)
class RevolutionRebuildAdapterContext:
    """Immutable non-model custody required to reconstruct adaptive stages."""

    plan: RevolutionRebuildExecutionPlan
    run_root: Path
    source_design: ComparativeSourceDesign
    source_plans_by_need: dict[str, CaseSourcePlan]
    acquired_by_need: dict[str, list[AcquiredSource]]
    anchors_by_need: dict[str, list[SourcePassageAnchor]]
    base_design_brief: dict
    slice_a_manifest_sha256: str

    def __post_init__(self) -> None:
        retained = {item.need_id for item in self.plan.retained_source_custody}
        for label, values in (
            ("source plans", self.source_plans_by_need),
            ("acquired sources", self.acquired_by_need),
            ("anchor catalogs", self.anchors_by_need),
        ):
            if set(values) != retained:
                raise ValueError(f"rebuild adapter {label} changed retained need custody")


class RevolutionRebuildStageAdapters:
    """Render and validate every semantic stage in the frozen rebuild DAG."""

    def __init__(self, context: RevolutionRebuildAdapterContext):
        self.context = context
        self.tasks = {item.task_id: item for item in context.plan.tasks}
        self._cache: dict[tuple[str, str], object] = {}

    def _cached(self, kind: str, key: str, build):
        cache_key = (kind, key)
        if cache_key not in self._cache:
            self._cache[cache_key] = build()
        return self._cache[cache_key]

    def _raw(self, task_id: str) -> bytes:
        task = self.tasks[task_id]
        path = self.context.run_root / task.output_path
        if not path.is_file():
            raise ValueError(f"missing rebuild artifact for adaptive stage: {task_id}")
        return path.read_bytes()

    @staticmethod
    def _parse(raw: bytes, model: type[StrictStudyModel]) -> StrictStudyModel:
        return model.model_validate_json(raw)

    def _chunks(self, task: RebuildTask) -> list[list[SourcePassageAnchor]]:
        assert task.need_id is not None
        return build_source_assessment_chunks(self.context.anchors_by_need[task.need_id])

    def _chunk_response(
        self, task: RebuildTask, raw: bytes
    ) -> SourceAnchorReviewChunkResponse:
        if task.need_id is None or task.chunk_index is None:
            raise ValueError("source anchor review task lacks need/chunk identity")
        chunks = self._chunks(task)
        try:
            chunk = chunks[task.chunk_index - 1]
        except IndexError as exc:
            raise ValueError("source anchor review task changed chunk coverage") from exc
        prompt, chunk_id = render_source_anchor_review_prompt(
            design=self.context.source_design,
            plan=self.context.source_plans_by_need[task.need_id],
            acquired=self.context.acquired_by_need[task.need_id],
            chunk=chunk,
            chunk_index=task.chunk_index,
        )
        if task.prompt_sha256 and hashlib.sha256(prompt.encode()).hexdigest() != task.prompt_sha256:
            raise ValueError(f"source anchor review prompt drift: {task.task_id}")
        response = SourceAnchorReviewChunkResponse.model_validate_json(raw)
        return validate_source_anchor_review_chunk(
            response, chunk=chunk, chunk_id=chunk_id
        )

    def _effective_assessment(
        self, task_id: str, raw: bytes | None = None
    ) -> EffectiveSourceAssessment:
        if raw is None:
            return self._cached(
                "assessment",
                task_id,
                lambda: self._effective_assessment(task_id, self._raw(task_id)),
            )  # type: ignore[return-value]
        task = self.tasks[task_id]
        if task.stage != "source_assessment_reconciliation" or task.need_id is None:
            raise ValueError(f"not a reconciliation task: {task_id}")
        proposal = SourceAssessmentProposal.model_validate_json(raw or self._raw(task_id))
        responses = [
            self._chunk_response(self.tasks[item], self._raw(item))
            for item in task.depends_on
        ]
        return validate_reconciled_source_assessment(
            proposal,
            design=self.context.source_design,
            plan=self.context.source_plans_by_need[task.need_id],
            acquired=self.context.acquired_by_need[task.need_id],
            anchors=self.context.anchors_by_need[task.need_id],
            responses=responses,
        )

    def _pair_review(self, raw: bytes | None = None) -> PairedSourceReview:
        if raw is None:
            return self._cached(
                "pair_review",
                "singleton",
                lambda: self._pair_review(self._raw(next(
                    item.task_id
                    for item in self.context.plan.tasks
                    if item.stage == "source_pair_review"
                ))),
            )  # type: ignore[return-value]
        task = next(item for item in self.context.plan.tasks if item.stage == "source_pair_review")
        assessments = [self._effective_assessment(item) for item in task.depends_on]
        review = PairedSourceReview.model_validate_json(raw or self._raw(task.task_id))
        return validate_pair_review(
            review, design=self.context.source_design, assessments=assessments
        )

    def _slice_a_packets(self) -> list[CaseSourcePacket]:
        return self._cached(
            "slice_a_packets", "singleton", self._build_slice_a_packets
        )  # type: ignore[return-value]

    def _build_slice_a_packets(self) -> list[CaseSourcePacket]:
        task = next(item for item in self.context.plan.tasks if item.stage == "source_pair_review")
        assessments = [self._effective_assessment(item) for item in task.depends_on]
        plans = [
            self.context.source_plans_by_need[self.tasks[item].need_id]  # type: ignore[index]
            for item in task.depends_on
        ]
        acquired_by_case = {
            plan.case.case_id: self.context.acquired_by_need[plan.focal_need.need_id]
            for plan in plans
        }
        return materialize_case_packets(
            design=self.context.source_design,
            plans=plans,
            acquired_by_case=acquired_by_case,
            assessments=assessments,
            review=self._pair_review(),
        )

    def _slice_b_reconciliation_ids(self) -> list[str]:
        def build():
            pair = next(
                item
                for item in self.context.plan.tasks
                if item.stage == "source_pair_review"
            )
            return [
                item.task_id
                for item in self.context.plan.tasks
                if item.stage == "source_assessment_reconciliation"
                and item.task_id not in pair.depends_on
            ]

        return self._cached("slice_b_ids", "singleton", build)  # type: ignore[return-value]

    def _packet_review(
        self, raw: bytes | None = None
    ) -> SourcePacketCompletenessReview:
        if raw is None:
            return self._cached(
                "packet_review",
                "singleton",
                lambda: self._packet_review(self._raw(next(
                    item.task_id
                    for item in self.context.plan.tasks
                    if item.stage == "source_packet_review"
                ))),
            )  # type: ignore[return-value]
        task = next(item for item in self.context.plan.tasks if item.stage == "source_packet_review")
        slice_a_packets = self._slice_a_packets()
        slice_b_ids = self._slice_b_reconciliation_ids()
        slice_b_assessments = [self._effective_assessment(item) for item in slice_b_ids]
        slice_b_plans = [
            self.context.source_plans_by_need[self.tasks[item].need_id]  # type: ignore[index]
            for item in slice_b_ids
        ]
        inventory = build_source_role_inventory(
            case_ids=[item.case_id for item in self.context.source_design.selected_cases],
            slice_a_packets=slice_a_packets,
            slice_b_plans=slice_b_plans,
            acquired_by_need=self.context.acquired_by_need,
        )
        review = SourcePacketCompletenessReview.model_validate_json(
            raw or self._raw(task.task_id)
        )
        return validate_packet_completeness_review(
            review,
            design=self.context.source_design,
            slice_a_packets=slice_a_packets,
            slice_b_assessments=slice_b_assessments,
            source_role_inventory=inventory,
            selected_set_sha256=self.context.source_design.selected_set_sha256,
            slice_a_manifest_sha256=self.context.slice_a_manifest_sha256,
        )

    def complete_packets(self) -> list[CompleteCaseSourcePacket]:
        return self._cached(
            "complete_packets", "singleton", self._build_complete_packets
        )  # type: ignore[return-value]

    def _build_complete_packets(self) -> list[CompleteCaseSourcePacket]:
        slice_b_ids = self._slice_b_reconciliation_ids()
        slice_b_plans = [
            self.context.source_plans_by_need[self.tasks[item].need_id]  # type: ignore[index]
            for item in slice_b_ids
        ]
        return materialize_complete_case_packets(
            design=self.context.source_design,
            slice_a_manifest_sha256=self.context.slice_a_manifest_sha256,
            slice_a_packets=self._slice_a_packets(),
            slice_b_plans=slice_b_plans,
            acquired_by_need=self.context.acquired_by_need,
            slice_b_assessments=[self._effective_assessment(item) for item in slice_b_ids],
            review=self._packet_review(),
        )

    def effective_design_brief(self) -> dict:
        def build():
            packets = self.complete_packets()
            return {
                **self.context.base_design_brief,
                "source_packet_sha256s": [sha256_json(item) for item in packets],
            }

        return self._cached("design_brief", "singleton", build)  # type: ignore[return-value]

    def effective_design(self) -> CaseTraceDesignProposal:
        return self._cached(
            "effective_design", "singleton", self._build_effective_design
        )  # type: ignore[return-value]

    def _build_effective_design(self) -> CaseTraceDesignProposal:
        audit_task = next(item for item in self.context.plan.tasks if item.stage == "design_audit")
        proposal_task = self.tasks[audit_task.depends_on[0]]
        proposal = validate_design_proposal(
            CaseTraceDesignProposal.model_validate_json(self._raw(proposal_task.task_id)),
            brief=self.effective_design_brief(),
        )
        audit = validate_design_audit(
            CaseTraceDesignAudit.model_validate_json(self._raw(audit_task.task_id)),
            brief=self.effective_design_brief(),
            proposal=proposal,
        )
        return audit.effective_design

    def _packet_by_case(self) -> dict[str, CompleteCaseSourcePacket]:
        return self._cached(
            "packets_by_case",
            "singleton",
            lambda: {item.case_id: item for item in self.complete_packets()},
        )  # type: ignore[return-value]

    def _screening_tasks(self, case_id: str) -> list[RebuildTask]:
        return self._cached(
            "screening_tasks",
            case_id,
            lambda: [
                item
                for item in self.context.plan.tasks
                if item.stage == "candidate_screening" and item.case_id == case_id
            ],
        )  # type: ignore[return-value]

    def _screening_chunks(self, case_id: str) -> list[list[SourcePassageAnchor]]:
        def build():
            packet = self._packet_by_case()[case_id]
            anchors = [
                anchor
                for retained in self.context.plan.retained_source_custody
                if retained.case_id == case_id
                for anchor in self.context.anchors_by_need[retained.need_id]
            ]
            return build_screening_chunks(packet=packet, anchors=anchors)

        return self._cached("screening_chunks", case_id, build)  # type: ignore[return-value]

    def _screening_response(
        self, task: RebuildTask, raw: bytes
    ) -> CandidateScreeningChunkResponse:
        if task.case_id is None or task.chunk_index is None:
            raise ValueError("candidate screening task lacks case/chunk identity")
        packet = self._packet_by_case()[task.case_id]
        chunks = self._screening_chunks(task.case_id)
        try:
            chunk = chunks[task.chunk_index - 1]
        except IndexError as exc:
            raise ValueError("candidate screening task changed chunk coverage") from exc
        _, chunk_id = render_screening_prompt(
            design=self.effective_design(),
            packet=packet,
            chunk=chunk,
            chunk_index=task.chunk_index,
        )
        response = CandidateScreeningChunkResponse.model_validate_json(raw)
        return validate_screening_chunk(
            response,
            design=self.effective_design(),
            packet=packet,
            chunk=chunk,
            chunk_id=chunk_id,
        )

    def screening_artifact(self, case_id: str) -> CandidateScreeningArtifact:
        return self._cached(
            "screening_artifact",
            case_id,
            lambda: self._build_screening_artifact(case_id),
        )  # type: ignore[return-value]

    def _build_screening_artifact(self, case_id: str) -> CandidateScreeningArtifact:
        tasks = self._screening_tasks(case_id)
        chunks = self._screening_chunks(case_id)
        if len(tasks) != len(chunks):
            raise ValueError(f"candidate screening task coverage drift: {case_id}")
        return assemble_screening_artifact(
            design=self.effective_design(),
            packet=self._packet_by_case()[case_id],
            anchors=[anchor for chunk in chunks for anchor in chunk],
            responses=[
                self._screening_response(task, self._raw(task.task_id))
                for task in tasks
            ],
        )

    def _trace_proposal(
        self, task_id: str, raw: bytes | None = None
    ) -> CaseTraceProposal:
        if raw is None:
            return self._cached(
                "trace_proposal",
                task_id,
                lambda: self._trace_proposal(task_id, self._raw(task_id)),
            )  # type: ignore[return-value]
        task = self.tasks[task_id]
        if task.stage != "case_trace" or task.case_id is None:
            raise ValueError(f"not a case-trace task: {task_id}")
        screening = self.screening_artifact(task.case_id)
        return validate_case_trace_proposal(
            CaseTraceProposal.model_validate_json(raw or self._raw(task_id)),
            design=self.effective_design(),
            packet=self._packet_by_case()[task.case_id],
            candidate_screening=screening,
        )

    def _terminal_audit(
        self, raw: bytes | None = None
    ) -> CaseTraceTerminalAudit:
        if raw is None:
            return self._cached(
                "terminal_audit",
                "singleton",
                lambda: self._terminal_audit(self._raw(next(
                    item.task_id
                    for item in self.context.plan.tasks
                    if item.stage == "terminal_audit"
                ))),
            )  # type: ignore[return-value]
        task = next(item for item in self.context.plan.tasks if item.stage == "terminal_audit")
        proposals = [self._trace_proposal(item) for item in task.depends_on]
        audit = CaseTraceTerminalAudit.model_validate_json(raw or self._raw(task.task_id))
        return validate_terminal_audit(
            audit,
            design=self.effective_design(),
            packets=self.complete_packets(),
            proposals=proposals,
        )

    def materialized_traces(self):
        return self._cached(
            "materialized_traces", "singleton", self._build_materialized_traces
        )

    def _build_materialized_traces(self):
        terminal = next(item for item in self.context.plan.tasks if item.stage == "terminal_audit")
        proposals = [self._trace_proposal(item) for item in terminal.depends_on]
        screenings = {
            case_id: self.screening_artifact(case_id)
            for case_id in self._packet_by_case()
        }
        return materialize_case_traces(
            design=self.effective_design(),
            packets=self.complete_packets(),
            proposals=proposals,
            audit=self._terminal_audit(),
            candidate_screening_by_case=screenings,
        )

    def render_prompt(self, task: RebuildTask, dependencies: Mapping[str, bytes]) -> str:
        if set(dependencies) != set(task.depends_on):
            raise ValueError(f"adapter dependency coverage drift: {task.task_id}")
        if task.stage == "source_anchor_review":
            assert task.need_id is not None and task.chunk_index is not None
            prompt, _ = render_source_anchor_review_prompt(
                design=self.context.source_design,
                plan=self.context.source_plans_by_need[task.need_id],
                acquired=self.context.acquired_by_need[task.need_id],
                chunk=self._chunks(task)[task.chunk_index - 1],
                chunk_index=task.chunk_index,
            )
            return prompt
        if task.stage == "source_assessment_reconciliation":
            assert task.need_id is not None
            responses = [
                self._chunk_response(self.tasks[item], dependencies[item])
                for item in task.depends_on
            ]
            return render_source_assessment_reconciliation_prompt(
                design=self.context.source_design,
                plan=self.context.source_plans_by_need[task.need_id],
                acquired=self.context.acquired_by_need[task.need_id],
                anchors=self.context.anchors_by_need[task.need_id],
                responses=responses,
            )
        if task.stage == "source_pair_review":
            assessments = [
                self._effective_assessment(item, dependencies[item])
                for item in task.depends_on
            ]
            plans = [
                self.context.source_plans_by_need[self.tasks[item].need_id]  # type: ignore[index]
                for item in task.depends_on
            ]
            return render_pair_review_prompt(
                design=self.context.source_design,
                plans=plans,
                assessments=assessments,
            )
        if task.stage == "source_packet_review":
            slice_a_packets = self._slice_a_packets()
            slice_b_ids = self._slice_b_reconciliation_ids()
            slice_b_assessments = [self._effective_assessment(item) for item in slice_b_ids]
            slice_b_plans = [
                self.context.source_plans_by_need[self.tasks[item].need_id]  # type: ignore[index]
                for item in slice_b_ids
            ]
            inventory = build_source_role_inventory(
                case_ids=[item.case_id for item in self.context.source_design.selected_cases],
                slice_a_packets=slice_a_packets,
                slice_b_plans=slice_b_plans,
                acquired_by_need=self.context.acquired_by_need,
            )
            return render_packet_review_prompt(
                design=self.context.source_design,
                slice_a_packets=slice_a_packets,
                slice_b_assessments=slice_b_assessments,
                source_role_inventory=inventory,
                selected_set_sha256=self.context.source_design.selected_set_sha256,
                slice_a_manifest_sha256=self.context.slice_a_manifest_sha256,
            )
        if task.stage == "design_proposal":
            return render_design_prompt(self.effective_design_brief())
        if task.stage == "design_audit":
            proposal = validate_design_proposal(
                CaseTraceDesignProposal.model_validate_json(
                    dependencies[task.depends_on[0]]
                ),
                brief=self.effective_design_brief(),
            )
            return render_design_audit_prompt(
                brief=self.effective_design_brief(), proposal=proposal
            )
        if task.stage == "candidate_screening":
            assert task.case_id is not None and task.chunk_index is not None
            return render_screening_prompt(
                design=self.effective_design(),
                packet=self._packet_by_case()[task.case_id],
                chunk=self._screening_chunks(task.case_id)[task.chunk_index - 1],
                chunk_index=task.chunk_index,
            )[0]
        if task.stage == "case_trace":
            assert task.case_id is not None
            screening = self.screening_artifact(task.case_id)
            return render_case_trace_prompt(
                design=self.effective_design(),
                packet=self._packet_by_case()[task.case_id],
                candidate_anchors=eligible_anchors(screening),
                candidate_screening_sha256=screening_sha256(screening),
            )
        if task.stage == "terminal_audit":
            proposals = [
                self._trace_proposal(item, dependencies[item])
                for item in task.depends_on
            ]
            return render_terminal_audit_prompt(
                design=self.effective_design(),
                packets=self.complete_packets(),
                proposals=proposals,
            )
        if task.stage == "dependence_plan":
            assert task.case_id is not None
            traces = {item.case_id: item for item in self.materialized_traces()}
            return render_review_dependence_prompt(
                design=self.effective_design(),
                packet=self._packet_by_case()[task.case_id],
                trace=traces[task.case_id],
            )
        raise AssertionError(f"unknown frozen rebuild stage: {task.stage}")

    def validate_artifact(self, task: RebuildTask, artifact_bytes: bytes) -> str:
        if task.stage == "source_anchor_review":
            effective: StrictStudyModel = self._chunk_response(task, artifact_bytes)
        elif task.stage == "source_assessment_reconciliation":
            effective = self._effective_assessment(task.task_id, artifact_bytes)
        elif task.stage == "source_pair_review":
            effective = self._pair_review(artifact_bytes)
        elif task.stage == "source_packet_review":
            effective = self._packet_review(artifact_bytes)
        elif task.stage == "design_proposal":
            effective = validate_design_proposal(
                CaseTraceDesignProposal.model_validate_json(artifact_bytes),
                brief=self.effective_design_brief(),
            )
        elif task.stage == "design_audit":
            proposal = validate_design_proposal(
                CaseTraceDesignProposal.model_validate_json(
                    self._raw(task.depends_on[0])
                ),
                brief=self.effective_design_brief(),
            )
            effective = validate_design_audit(
                CaseTraceDesignAudit.model_validate_json(artifact_bytes),
                brief=self.effective_design_brief(),
                proposal=proposal,
            )
        elif task.stage == "candidate_screening":
            effective = self._screening_response(task, artifact_bytes)
        elif task.stage == "case_trace":
            effective = self._trace_proposal(task.task_id, artifact_bytes)
        elif task.stage == "terminal_audit":
            effective = self._terminal_audit(artifact_bytes)
        elif task.stage == "dependence_plan":
            assert task.case_id is not None
            traces = {item.case_id: item for item in self.materialized_traces()}
            response = ReviewDependencePlanResponse.model_validate_json(artifact_bytes)
            validate_review_dependence_plan(
                response, design=self.effective_design(), trace=traces[task.case_id]
            )
            effective = response
        else:
            raise AssertionError(f"unknown frozen rebuild stage: {task.stage}")
        return hashlib.sha256(canonical_json(effective)).hexdigest()

    @staticmethod
    def response_model(task: RebuildTask) -> type[StrictStudyModel]:
        models: dict[str, type[StrictStudyModel]] = {
            "source_anchor_review": SourceAnchorReviewChunkResponse,
            "source_assessment_reconciliation": SourceAssessmentProposal,
            "source_pair_review": PairedSourceReview,
            "source_packet_review": SourcePacketCompletenessReview,
            "design_proposal": CaseTraceDesignProposal,
            "design_audit": CaseTraceDesignAudit,
            "candidate_screening": CandidateScreeningChunkResponse,
            "case_trace": CaseTraceProposal,
            "terminal_audit": CaseTraceTerminalAudit,
            "dependence_plan": ReviewDependencePlanResponse,
        }
        try:
            return models[task.stage]
        except KeyError as exc:  # pragma: no cover - frozen Literal protects this
            raise AssertionError(f"unknown frozen rebuild stage: {task.stage}") from exc

    @staticmethod
    def system_prompt(task: RebuildTask) -> str:
        if task.stage in {"source_anchor_review", "source_assessment_reconciliation"}:
            return SOURCE_REVIEW_SYSTEM_PROMPT
        if task.stage in {"source_pair_review", "source_packet_review"}:
            return SOURCE_DEVELOPMENT_SYSTEM_PROMPT
        if task.stage == "candidate_screening":
            return SCREENING_SYSTEM_PROMPT
        if task.stage == "dependence_plan":
            return DEPENDENCE_SYSTEM_PROMPT
        if task.stage in {
            "design_proposal",
            "design_audit",
            "case_trace",
            "terminal_audit",
        }:
            return CASE_TRACE_SYSTEM_PROMPT
        raise AssertionError(f"unknown frozen rebuild stage: {task.stage}")
