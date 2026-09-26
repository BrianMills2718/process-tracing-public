#!/usr/bin/env python3
"""Compile the provider-free exact Plan 043 Romania–Myanmar rebuild DAG."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pt.data_root import revolution_study_root
from pt.revolution_case_trace import pre_evidence_design_brief
from pt.revolution_rebuild_plan import (
    RetainedNeedInput,
    RevolutionRebuildExecutionPlan,
    compile_revolution_rebuild_plan,
)
from pt.revolution_rebuild_adapters import RevolutionRebuildAdapterContext
from pt.revolution_source_development import sha256_path
from pt.revolution_bounded_source_assessment import (
    build_source_assessment_chunks,
    render_source_anchor_review_prompt,
)
from pt.schemas_study import (
    AcquiredSource,
    CaseSourcePlan,
    CaseTraceDesignProposal,
    ComparativeSourceDesign,
    CompleteCaseSourcePacket,
    SourcePassageAnchor,
)


DATA_ROOT = revolution_study_root()
SLICE_A = DATA_ROOT / "source_development/plan041_slice_a_v1"
SLICE_B = DATA_ROOT / "source_development/plan041_slice_b_v1"
TRACE_ROOT = DATA_ROOT / "case_traces/plan041_slice_c_v1"
TRACE_ID = "plan043-revolution-fresh-rebuild-v1"


def _load_ref(root: Path, ref: dict) -> Path:
    path = Path(ref["path"])
    path = path if path.is_absolute() else root / path
    if sha256_path(path) != ref["sha256"]:
        raise ValueError(f"retained artifact hash drift: {path}")
    return path


def _transport_packet(case_id: str) -> CompleteCaseSourcePacket:
    """Use explicit nonsemantic placeholders only for provider-free plan sizing."""

    payload = json.loads(
        (SLICE_B / "cases" / case_id / "complete_source_packet.json").read_text()
    )
    for need in payload["need_packets"]:
        for judgment in need["assessment"]["proposal"]["source_judgments"]:
            judgment.update(
                {
                    "audience": "Transport placeholder; fresh semantics unexecuted.",
                    "purpose": "Transport placeholder; fresh semantics unexecuted.",
                    "competence": "Transport placeholder; fresh semantics unexecuted.",
                    "preservation": "Transport placeholder; fresh semantics unexecuted.",
                    "temporal_proximity": "Transport placeholder; fresh semantics unexecuted.",
                }
            )
    return CompleteCaseSourcePacket.model_validate(payload)


def _anchors(case_id: str, slice_b_manifest: dict) -> list[SourcePassageAnchor]:
    values = json.loads(
        (SLICE_A / "cases" / case_id / "anchor_catalog.json").read_text()
    )
    for item in slice_b_manifest["needs"]:
        if item["case_id"] == case_id:
            values.extend(json.loads(_load_ref(SLICE_B, item["anchor_catalog"]).read_text()))
    return [SourcePassageAnchor.model_validate(item) for item in values]


def compile_plan() -> RevolutionRebuildExecutionPlan:
    slice_a_manifest = json.loads((SLICE_A / "manifest.json").read_text())
    slice_b_manifest_path = SLICE_B / "manifest.json"
    slice_b_manifest = json.loads(slice_b_manifest_path.read_text())
    retained = []
    assessment_prompts = {}
    source_design = ComparativeSourceDesign.model_validate_json(
        _load_ref(SLICE_B, slice_b_manifest["comparative_design"]).read_text()
    )
    for root, items in (
        (SLICE_A, slice_a_manifest["cases"]),
        (SLICE_B, slice_b_manifest["needs"]),
    ):
        for item in items:
            plan_path = _load_ref(root, item["case_plan"])
            source_paths = [_load_ref(root, ref) for ref in item["acquired_sources"]]
            catalog_path = _load_ref(root, item["anchor_catalog"])
            retained.append(
                RetainedNeedInput(
                    case_id=item["case_id"],
                    need_id=item["need_id"],
                    plan_path=str(plan_path),
                    plan_sha256=item["case_plan"]["sha256"],
                    acquired_paths=[str(path) for path in source_paths],
                    acquired_sha256s=[ref["sha256"] for ref in item["acquired_sources"]],
                    anchor_catalog_path=str(catalog_path),
                    anchor_catalog_sha256=item["anchor_catalog"]["sha256"],
                )
            )
            plan = CaseSourcePlan.model_validate_json(plan_path.read_text())
            acquired = [
                AcquiredSource.model_validate_json(path.read_text())
                for path in source_paths
            ]
            anchors_for_need = [
                SourcePassageAnchor.model_validate(value)
                for value in json.loads(catalog_path.read_text())
            ]
            assessment_prompts[item["need_id"]] = [
                render_source_anchor_review_prompt(
                    design=source_design,
                    plan=plan,
                    acquired=acquired,
                    chunk=chunk,
                    chunk_index=index,
                )[0]
                for index, chunk in enumerate(
                    build_source_assessment_chunks(anchors_for_need), start=1
                )
            ]
    design = CaseTraceDesignProposal.model_validate_json(
        (TRACE_ROOT / "accepted_design.json").read_text()
    )
    brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=[
            item["sha256"] for item in slice_b_manifest["complete_case_packets"]
        ],
        slice_b_manifest_sha256=sha256_path(slice_b_manifest_path),
    )
    packets = [_transport_packet(case_id) for case_id in design.case_ids]
    anchors = {
        case_id: _anchors(case_id, slice_b_manifest) for case_id in design.case_ids
    }
    return compile_revolution_rebuild_plan(
        trace_id=TRACE_ID,
        retained_needs=retained,
        design_brief=brief,
        accepted_design=design,
        packets=packets,
        anchors_by_case=anchors,
        source_anchor_review_prompts_by_need=assessment_prompts,
    )


def build_adapter_context(
    plan: RevolutionRebuildExecutionPlan, *, run_root: Path
) -> RevolutionRebuildAdapterContext:
    """Load the exact retained custody needed by adaptive execution stages."""

    source_plans = {}
    acquired_by_need = {}
    anchors_by_need = {}
    for retained in plan.retained_source_custody:
        source_plans[retained.need_id] = CaseSourcePlan.model_validate_json(
            Path(retained.plan_path).read_text()
        )
        acquired_by_need[retained.need_id] = [
            AcquiredSource.model_validate_json(Path(path).read_text())
            for path in retained.acquired_paths
        ]
        anchors_by_need[retained.need_id] = [
            SourcePassageAnchor.model_validate(item)
            for item in json.loads(Path(retained.anchor_catalog_path).read_text())
        ]
    source_design = ComparativeSourceDesign.model_validate_json(
        (SLICE_B / "comparative_source_design.json").read_text()
    )
    slice_b_manifest_path = SLICE_B / "manifest.json"
    slice_b_manifest = json.loads(slice_b_manifest_path.read_text())
    base_design_brief = pre_evidence_design_brief(
        source_design=source_design,
        source_packet_sha256s=[
            item["sha256"] for item in slice_b_manifest["complete_case_packets"]
        ],
        slice_b_manifest_sha256=sha256_path(slice_b_manifest_path),
    )
    return RevolutionRebuildAdapterContext(
        plan=plan,
        run_root=run_root,
        source_design=source_design,
        source_plans_by_need=source_plans,
        acquired_by_need=acquired_by_need,
        anchors_by_need=anchors_by_need,
        base_design_brief=base_design_brief,
        slice_a_manifest_sha256=sha256_path(SLICE_A / "manifest.json"),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    plan = compile_plan()
    payload = json.dumps(plan.model_dump(mode="json"), indent=2) + "\n"
    if args.output:
        if args.output.exists() and args.output.read_text() != payload:
            raise ValueError("refusing to overwrite a different rebuild plan")
        if not args.output.exists():
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(payload)
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
