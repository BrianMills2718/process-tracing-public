#!/usr/bin/env python3
"""Prepare or execute complete revolution case-source packets."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pt.data_root import revolution_study_root
from pt.llm import llm_run_config
from pt.revolution_ncase_source_development import (
    apply_ncase_source_packet_correction,
    freeze_ncase_source_packet_completion,
    load_case_definitions,
    load_ncase_source_packet_correction,
    load_ncase_source_packet_specification,
)
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import (
    ASSESSMENT_PROMPT_PATH,
    PACKET_REVIEW_PROMPT_PATH,
    SourceDevelopmentContractError,
    acquire_source,
    build_anchor_catalog,
    build_source_role_inventory,
    freeze_source_packet_design_and_plans,
    load_selected_set,
    load_source_packet_specification,
    materialize_complete_case_packets,
    prompt_measurement,
    render_assessment_prompt,
    render_packet_review_prompt,
    run_packet_completeness_review,
    run_source_assessment,
    sha256_json,
    sha256_path,
    validate_and_materialize_assessment,
    validate_packet_completeness_review,
    write_json,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import (
    AcquiredSource,
    CaseSourcePacket,
    CaseSourcePlan,
    ComparativeSourceDesign,
    CompleteCaseSourcePacket,
    EffectiveSourceAssessment,
    RevolutionCaseSourceManifest,
    RevolutionSourcePacketManifest,
    SourceArtifactRef,
    SourcePacketCompletenessReview,
    SourcePacketManifestItem,
    SourcePassageAnchor,
    UpstreamCaseSourcePacketRef,
)

DATA_ROOT = revolution_study_root()
DEFAULT_SELECTED_SET = DATA_ROOT / "selection/plan038_slice_d_v4/selected_set.json"
DEFAULT_SLICE_A = DATA_ROOT / "source_development/plan041_slice_a_v1"
DEFAULT_OUTPUT = DATA_ROOT / "source_development/plan041_slice_b_v1"
DEFAULT_SPECIFICATION = DEFAULT_OUTPUT / "source_specification_input.json"
EXPECTED_SELECTED_SET_SHA256 = (
    "7ce411a4cb647d26308c56a3c096f535df52c018e1bdcd97420fada90bcccd10"
)
EXPECTED_SLICE_A_MANIFEST_SHA256 = (
    "24026bf29496d7c71e1ed1a80be1f10c6cd671a8a1d481a4a7eb24302e567f93"
)
MODEL = "openrouter/openai/gpt-5.6-luna"
REASONING_EFFORT: Literal["medium"] = "medium"
TRACE_ID = "plan041-revolution-source-packets-v1"
MAX_BUDGET = 0.50


def _artifact_path(ref: SourceArtifactRef, root: Path) -> Path:
    path = Path(ref.path)
    return path if path.is_absolute() else root / path


def _relative(path: Path, root: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(root.resolve()))
    except ValueError:
        return str(resolved)


def _ref(path: Path, root: Path) -> SourceArtifactRef:
    return SourceArtifactRef(path=_relative(path, root), sha256=sha256_path(path))


def _load_object(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SourceDevelopmentContractError(f"cannot load artifact {path}") from exc
    if not isinstance(payload, dict):
        raise SourceDevelopmentContractError(f"artifact must be an object: {path}")
    return payload


def _clean_revision() -> str:
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise RuntimeError("source-packet checkout must be clean before paid dispatch")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _observed_config_sha256(manifest_sha256: str) -> str:
    if len(manifest_sha256) != 64:
        raise ValueError("runtime manifest digest must be SHA-256")
    int(manifest_sha256, 16)
    return f"sha256:{manifest_sha256}"


def _load_slice_a_packets(
    slice_a_root: Path, *, expected_manifest_sha256: str
) -> tuple[RevolutionCaseSourceManifest, list[CaseSourcePacket]]:
    manifest_path = slice_a_root / "manifest.json"
    if sha256_path(manifest_path) != expected_manifest_sha256:
        raise SourceDevelopmentContractError("accepted Slice A manifest digest drift")
    manifest = RevolutionCaseSourceManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {"accepted", "source_limited"}:
        raise SourceDevelopmentContractError("Slice A manifest is not terminal and accepted")
    packets = []
    for case_item in manifest.cases:
        if case_item.packet is None:
            raise SourceDevelopmentContractError(
                f"accepted Slice A case lacks packet: {case_item.case_id}"
            )
        path = _artifact_path(case_item.packet, slice_a_root)
        if sha256_path(path) != case_item.packet.sha256:
            raise SourceDevelopmentContractError(
                f"accepted Slice A packet digest drift: {case_item.case_id}"
            )
        packets.append(CaseSourcePacket.model_validate_json(path.read_text("utf-8")))
    return manifest, packets


def _prepare(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.expanduser().resolve()
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        raise SourceDevelopmentContractError(
            f"prepared Slice B manifest already exists: {manifest_path}"
        )
    selected_path = args.selected_set.expanduser().resolve()
    slice_a_root = args.slice_a_root.expanduser().resolve()
    specification_path = args.specification.expanduser().resolve()
    raw_specification = _load_object(specification_path)
    if raw_specification.get("schema_version") == (
        "revolution-ncase-source-packet-specification/v1"
    ):
        if args.ncase_study is None or args.case_inventory is None:
            raise SourceDevelopmentContractError(
                "N-case packet preparation requires --ncase-study and --case-inventory"
            )
        specification = load_ncase_source_packet_specification(specification_path)
        if args.correction is not None:
            specification = apply_ncase_source_packet_correction(
                specification,
                load_ncase_source_packet_correction(
                    args.correction.expanduser().resolve()
                ),
            )
        slice_a_manifest, slice_a_packets = _load_slice_a_packets(
            slice_a_root,
            expected_manifest_sha256=specification.upstream_source_manifest_sha256,
        )
        if sha256_path(selected_path) != slice_a_manifest.selected_set.sha256:
            raise SourceDevelopmentContractError("accepted selected-set digest drift")
        upstream_design_path = _artifact_path(
            slice_a_manifest.comparative_design, slice_a_root
        )
        if sha256_path(upstream_design_path) != slice_a_manifest.comparative_design.sha256:
            raise SourceDevelopmentContractError("upstream source design digest drift")
        upstream_design = ComparativeSourceDesign.model_validate_json(
            upstream_design_path.read_text(encoding="utf-8")
        )
        study = RevolutionNCaseStudy.model_validate_json(
            args.ncase_study.expanduser().resolve().read_text(encoding="utf-8")
        )
        design, plans = freeze_ncase_source_packet_completion(
            study=study,
            study_sha256=sha256_json(study),
            case_definitions=load_case_definitions(
                args.case_inventory.expanduser().resolve()
            ),
            upstream_manifest=slice_a_manifest,
            upstream_manifest_sha256=sha256_path(
                slice_a_root / "manifest.json"
            ),
            upstream_design=upstream_design,
            specification=specification,
        )
    else:
        if sha256_path(selected_path) != EXPECTED_SELECTED_SET_SHA256:
            raise SourceDevelopmentContractError("accepted selected-set digest drift")
        slice_a_manifest, slice_a_packets = _load_slice_a_packets(
            slice_a_root,
            expected_manifest_sha256=EXPECTED_SLICE_A_MANIFEST_SHA256,
        )
        legacy_specification = load_source_packet_specification(specification_path)
        design, plans = freeze_source_packet_design_and_plans(
            selected_set=load_selected_set(selected_path),
            selected_set_sha256=sha256_path(selected_path),
            slice_a_manifest_sha256=sha256_path(slice_a_root / "manifest.json"),
            specification=legacy_specification,
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    design_path = output_dir / "comparative_source_design.json"
    write_json(design_path, design)
    need_items: list[SourcePacketManifestItem] = []
    measurements: dict[str, Any] = {
        "model": MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "max_budget_usd": args.max_budget,
        "semantic_call_count": 5,
        "assessment_calls": {},
        "review_call": "depends on completed assessments; measured before dispatch",
        "prompt_template_sha256": {
            "assessment": sha256_path(ASSESSMENT_PROMPT_PATH),
            "packet_review": sha256_path(PACKET_REVIEW_PROMPT_PATH),
        },
    }
    for plan in plans:
        need_id = plan.focal_need.need_id
        need_dir = output_dir / "cases" / plan.case.case_id / "needs" / need_id
        plan_path = need_dir / "case_source_plan.json"
        write_json(plan_path, plan)
        acquired: list[AcquiredSource] = []
        acquired_refs: list[SourceArtifactRef] = []
        for source_spec in plan.candidate_sources:
            source = acquire_source(
                source_spec,
                output_dir=output_dir,
                timeout_seconds=args.retrieval_timeout,
                trace_id_prefix=f"{args.trace_id}/retrieval",
                task="process_tracing.revolution_source_packet_acquisition",
            )
            receipt_path = need_dir / "acquired" / f"{source.source_id}.json"
            write_json(receipt_path, source)
            acquired.append(source)
            acquired_refs.append(_ref(receipt_path, output_dir))
        anchors = build_anchor_catalog(acquired, output_dir=output_dir)
        anchor_path = need_dir / "anchor_catalog.json"
        write_json(anchor_path, anchors)
        prompt = render_assessment_prompt(
            design=design, plan=plan, acquired=acquired, anchors=anchors
        )
        measurements["assessment_calls"][need_id] = {
            **prompt_measurement(prompt),
            "case_id": plan.case.case_id,
            "source_count": len(acquired),
            "work_count": len({item.work_id for item in acquired}),
            "anchor_count": len(anchors),
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        }
        need_items.append(
            SourcePacketManifestItem(
                case_id=plan.case.case_id,
                need_id=need_id,
                case_plan=_ref(plan_path, output_dir),
                acquired_sources=acquired_refs,
                anchor_catalog=_ref(anchor_path, output_dir),
                lifecycle="acquired",
            )
    )
    slice_a_item_by_case = {item.case_id: item for item in slice_a_manifest.cases}
    slice_a_packet_refs: list[UpstreamCaseSourcePacketRef] = []
    for packet in slice_a_packets:
        packet_ref = slice_a_item_by_case[packet.case_id].packet
        if packet_ref is None:
            raise SourceDevelopmentContractError(
                f"accepted Slice A case lacks packet: {packet.case_id}"
            )
        slice_a_packet_refs.append(
            UpstreamCaseSourcePacketRef(
                case_id=packet.case_id,
                need_id=packet.need_id,
                packet=_ref(_artifact_path(packet_ref, slice_a_root), output_dir),
            )
        )
    manifest = RevolutionSourcePacketManifest(
        schema_version="revolution-source-packet-manifest/v1",
        lifecycle="prepared",
        selected_set=_ref(selected_path, output_dir),
        slice_a_manifest=_ref(slice_a_root / "manifest.json", output_dir),
        slice_a_packets=slice_a_packet_refs,
        source_specification=_ref(specification_path, output_dir),
        source_correction=(
            _ref(args.correction.expanduser().resolve(), output_dir)
            if args.correction is not None
            else None
        ),
        comparative_design=_ref(design_path, output_dir),
        needs=need_items,
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
        semantic_call_count_expected=5,
        semantic_call_count_completed=0,
        trace_id=args.trace_id,
        prepared_at=datetime.now(UTC),
        non_claims=list(design.non_claims),
    )
    write_json(manifest_path, manifest)
    write_json(output_dir / "prompt_measurements.json", measurements)
    print(
        json.dumps(
            {
                "lifecycle": manifest.lifecycle,
                "manifest": str(manifest_path),
                "comparative_design_sha256": manifest.comparative_design.sha256,
                "slice_a_manifest_sha256": manifest.slice_a_manifest.sha256,
                "needs": [
                    {
                        "case_id": item.case_id,
                        "need_id": item.need_id,
                        "source_count": len(item.acquired_sources),
                    }
                    for item in manifest.needs
                ],
                "prompt_measurements": measurements,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def _load_prepared(
    *,
    output_dir: Path,
    selected_set_path: Path,
    slice_a_root: Path,
    correction_path: Path | None,
) -> tuple[
    RevolutionSourcePacketManifest,
    ComparativeSourceDesign,
    list[CaseSourcePlan],
    list[CaseSourcePacket],
    dict[str, list[AcquiredSource]],
    dict[str, list[SourcePassageAnchor]],
]:
    manifest = RevolutionSourcePacketManifest.model_validate_json(
        (output_dir / "manifest.json").read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {"prepared", "assessing", "reviewing", "blocked"}:
        raise SourceDevelopmentContractError(f"Slice B is already terminal: {manifest.lifecycle}")
    if sha256_path(selected_set_path) != manifest.selected_set.sha256:
        raise SourceDevelopmentContractError("selected-set digest drift before dispatch")
    if sha256_path(slice_a_root / "manifest.json") != manifest.slice_a_manifest.sha256:
        raise SourceDevelopmentContractError("Slice A manifest digest drift before dispatch")
    if manifest.source_correction is None:
        if correction_path is not None:
            raise SourceDevelopmentContractError(
                "prepared manifest does not declare the supplied source correction"
            )
    else:
        if correction_path is None:
            raise SourceDevelopmentContractError(
                "prepared manifest requires its source correction"
            )
        if sha256_path(correction_path) != manifest.source_correction.sha256:
            raise SourceDevelopmentContractError("source correction digest drift")
    _, slice_a_packets = _load_slice_a_packets(
        slice_a_root,
        expected_manifest_sha256=manifest.slice_a_manifest.sha256,
    )
    upstream_by_case = {item.case_id: item for item in slice_a_packets}
    for ref in manifest.slice_a_packets:
        path = _artifact_path(ref.packet, output_dir)
        if sha256_path(path) != ref.packet.sha256:
            raise SourceDevelopmentContractError(f"Slice A packet digest drift: {ref.case_id}")
        if CaseSourcePacket.model_validate_json(path.read_text("utf-8")) != upstream_by_case[ref.case_id]:
            raise SourceDevelopmentContractError(f"Slice A packet substitution: {ref.case_id}")
    for artifact_ref, label in (
        (manifest.source_specification, "source specification"),
        (manifest.comparative_design, "comparative source design"),
    ):
        if sha256_path(_artifact_path(artifact_ref, output_dir)) != artifact_ref.sha256:
            raise SourceDevelopmentContractError(f"{label} digest drift")
    design = ComparativeSourceDesign.model_validate_json(
        _artifact_path(manifest.comparative_design, output_dir).read_text("utf-8")
    )
    plans: list[CaseSourcePlan] = []
    acquired_by_need: dict[str, list[AcquiredSource]] = {}
    anchors_by_need: dict[str, list[SourcePassageAnchor]] = {}
    for item in manifest.needs:
        plan_path = _artifact_path(item.case_plan, output_dir)
        if sha256_path(plan_path) != item.case_plan.sha256:
            raise SourceDevelopmentContractError(f"{item.need_id}: case-plan digest drift")
        plan = CaseSourcePlan.model_validate_json(plan_path.read_text("utf-8"))
        if plan.focal_need.need_id != item.need_id or plan.case.case_id != item.case_id:
            raise SourceDevelopmentContractError(f"{item.need_id}: case-plan identity drift")
        plans.append(plan)
        acquired = []
        for source_ref in item.acquired_sources:
            path = _artifact_path(source_ref, output_dir)
            if sha256_path(path) != source_ref.sha256:
                raise SourceDevelopmentContractError(f"{item.need_id}: source-receipt drift")
            source = AcquiredSource.model_validate_json(path.read_text("utf-8"))
            raw = output_dir / source.raw_path
            normalized = output_dir / source.normalized_path
            if sha256_path(raw) != source.raw_sha256 or sha256_path(normalized) != source.normalized_sha256:
                raise SourceDevelopmentContractError(f"{source.source_id}: retained source drift")
            acquired.append(source)
        acquired_by_need[item.need_id] = acquired
        anchor_path = _artifact_path(item.anchor_catalog, output_dir)
        if sha256_path(anchor_path) != item.anchor_catalog.sha256:
            raise SourceDevelopmentContractError(f"{item.need_id}: anchor-catalog drift")
        raw_anchors = json.loads(anchor_path.read_text("utf-8"))
        anchors_by_need[item.need_id] = [
            SourcePassageAnchor.model_validate(anchor) for anchor in raw_anchors
        ]
    return manifest, design, plans, slice_a_packets, acquired_by_need, anchors_by_need


def _load_assessment_checkpoint(
    *,
    output_dir: Path,
    item: SourcePacketManifestItem,
    expected_prompt_sha256: str,
) -> EffectiveSourceAssessment | None:
    if item.assessment is None:
        return None
    path = _artifact_path(item.assessment, output_dir)
    checkpoint = path.with_name("assessment_checkpoint.json")
    if not path.exists() or not checkpoint.exists():
        raise SourceDevelopmentContractError(f"{item.need_id}: partial assessment checkpoint")
    if _load_object(checkpoint) != {
        "assessment_sha256": sha256_path(path),
        "case_plan_sha256": item.case_plan.sha256,
        "model": MODEL,
        "prompt_sha256": expected_prompt_sha256,
    }:
        raise SourceDevelopmentContractError(f"{item.need_id}: assessment checkpoint mismatch")
    return EffectiveSourceAssessment.model_validate_json(path.read_text("utf-8"))


def _run(args: argparse.Namespace) -> int:
    if not args.authorize_paid_dispatch:
        raise ValueError("paid source-packet run requires --authorize-paid-dispatch")
    output_dir = args.output_dir.expanduser().resolve()
    selected_set_path = args.selected_set.expanduser().resolve()
    slice_a_root = args.slice_a_root.expanduser().resolve()
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    manifest, design, plans, slice_a_packets, acquired_by_need, anchors_by_need = _load_prepared(
        output_dir=output_dir,
        selected_set_path=selected_set_path,
        slice_a_root=slice_a_root,
        correction_path=(
            args.correction.expanduser().resolve()
            if args.correction is not None
            else None
        ),
    )
    expected_trace_id = args.resume_source_trace_id or args.trace_id
    if manifest.trace_id != expected_trace_id:
        raise SourceDevelopmentContractError(
            "requested trace ID differs from the prepared source-packet manifest"
        )
    plan_by_need = {item.focal_need.need_id: item for item in plans}
    manifest_by_need = {item.need_id: item for item in manifest.needs}
    inventory = build_source_role_inventory(
        case_ids=[item.case_id for item in design.selected_cases],
        slice_a_packets=slice_a_packets,
        slice_b_plans=plans,
        acquired_by_need=acquired_by_need,
    )

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    observed_run_id: str | None = None
    source_observed_run_id = (
        manifest.observed_run_id if args.resume_source_trace_id else None
    )
    source_revision = (
        manifest.source_revision
        or (manifest.revision if args.resume_source_trace_id else revision)
    )
    assessments: list[EffectiveSourceAssessment] = []
    review: SourcePacketCompletenessReview | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_complete_source_packets",
            executable="scripts/run_revolution_source_packets.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime.actual_revision,
            config_sha256=_observed_config_sha256(runtime.manifest_sha256),
            requested_model=MODEL,
            reasoning_effort=REASONING_EFFORT,
            max_budget=args.max_budget,
        ) as observed:
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=args.trace_id,
                reasoning_effort=REASONING_EFFORT,
                model_justification=(
                    "Luna Medium performs four need-bounded historical source "
                    "assessments and one independent packet completeness review "
                    "under the frozen source design."
                ),
                llm_timeout=args.llm_timeout,
                resume_source_trace_id=args.resume_source_trace_id,
                resume_target_trace_id=(
                    args.trace_id if args.resume_source_trace_id else None
                ),
                resume_ledger_path=(
                    str(output_dir / "resume_ledger.jsonl")
                    if args.resume_source_trace_id
                    else None
                ),
            ):
                observed_run_id = observed.run_id
                observed.set_phase("source_need_assessments")
                for plan in plans:
                    need_id = plan.focal_need.need_id
                    prompt = render_assessment_prompt(
                        design=design,
                        plan=plan,
                        acquired=acquired_by_need[need_id],
                        anchors=anchors_by_need[need_id],
                    )
                    prompt_sha = hashlib.sha256(prompt.encode()).hexdigest()
                    assessment = _load_assessment_checkpoint(
                        output_dir=output_dir,
                        item=manifest_by_need[need_id],
                        expected_prompt_sha256=prompt_sha,
                    )
                    if assessment is None:
                        assessment, _ = run_source_assessment(
                            design=design,
                            plan=plan,
                            acquired=acquired_by_need[need_id],
                            anchors=anchors_by_need[need_id],
                            trace_id=observed.child_trace_id(f"assessment-{need_id}"),
                            model=MODEL,
                        )
                        path = output_dir / "cases" / plan.case.case_id / "needs" / need_id / "assessment.json"
                        write_json(path, assessment)
                        write_json(
                            path.with_name("assessment_checkpoint.json"),
                            {
                                "assessment_sha256": sha256_path(path),
                                "case_plan_sha256": manifest_by_need[need_id].case_plan.sha256,
                                "model": MODEL,
                                "prompt_sha256": prompt_sha,
                            },
                        )
                        manifest_by_need[need_id] = manifest_by_need[need_id].model_copy(
                            update={"assessment": _ref(path, output_dir), "lifecycle": "assessed"}
                        )
                        completed_count = sum(
                            item.assessment is not None for item in manifest_by_need.values()
                        )
                        manifest = manifest.model_copy(
                            update={
                                "lifecycle": "assessing",
                                "needs": [manifest_by_need[item.need_id] for item in manifest.needs],
                                "semantic_call_count_completed": completed_count,
                                "observed_run_id": observed_run_id,
                                "execution_trace_id": args.trace_id,
                                "resume_source_trace_id": args.resume_source_trace_id,
                                "source_revision": source_revision,
                                "revision": revision,
                                "failure": None,
                            }
                        )
                        write_json(output_dir / "manifest.json", manifest)
                    assessment = validate_and_materialize_assessment(
                        assessment.proposal,
                        design=design,
                        plan=plan,
                        acquired=acquired_by_need[need_id],
                        anchors=anchors_by_need[need_id],
                    )
                    assessments.append(assessment)

                observed.set_phase("independent_packet_completeness_review")
                review_prompt = render_packet_review_prompt(
                    design=design,
                    slice_a_packets=slice_a_packets,
                    slice_b_assessments=assessments,
                    source_role_inventory=inventory,
                    selected_set_sha256=manifest.selected_set.sha256,
                    slice_a_manifest_sha256=manifest.slice_a_manifest.sha256,
                )
                review_measurement = {
                    **prompt_measurement(review_prompt),
                    "prompt_sha256": hashlib.sha256(review_prompt.encode()).hexdigest(),
                }
                measurements_path = output_dir / "prompt_measurements.json"
                measurements = _load_object(measurements_path)
                measurements["review_call"] = review_measurement
                measurements["aggregate_estimated_tokens_at_four_chars"] = sum(
                    item["estimated_tokens_at_four_chars"]
                    for item in measurements["assessment_calls"].values()
                ) + review_measurement["estimated_tokens_at_four_chars"]
                write_json(measurements_path, measurements)
                review_path = output_dir / "packet_review.json"
                review_checkpoint = output_dir / "packet_review_checkpoint.json"
                if manifest.packet_review is not None:
                    if (
                        not review_path.exists()
                        or sha256_path(review_path) != manifest.packet_review.sha256
                        or not review_checkpoint.exists()
                    ):
                        raise SourceDevelopmentContractError("packet review checkpoint mismatch")
                    review = validate_packet_completeness_review(
                        SourcePacketCompletenessReview.model_validate_json(review_path.read_text("utf-8")),
                        design=design,
                        slice_a_packets=slice_a_packets,
                        slice_b_assessments=assessments,
                        source_role_inventory=inventory,
                        selected_set_sha256=manifest.selected_set.sha256,
                        slice_a_manifest_sha256=manifest.slice_a_manifest.sha256,
                    )
                    expected_checkpoint = {
                        "assessment_sha256s": sorted(sha256_json(item) for item in assessments),
                        "slice_a_packet_sha256s": sorted(sha256_json(item) for item in slice_a_packets),
                        "comparative_design_sha256": sha256_json(design),
                        "model": MODEL,
                        "prompt_sha256": review_measurement["prompt_sha256"],
                        "review_sha256": sha256_path(review_path),
                    }
                    if _load_object(review_checkpoint) != expected_checkpoint:
                        raise SourceDevelopmentContractError("packet review checkpoint lineage mismatch")
                else:
                    review, _ = run_packet_completeness_review(
                        design=design,
                        slice_a_packets=slice_a_packets,
                        slice_b_assessments=assessments,
                        source_role_inventory=inventory,
                        selected_set_sha256=manifest.selected_set.sha256,
                        slice_a_manifest_sha256=manifest.slice_a_manifest.sha256,
                        trace_id=observed.child_trace_id("independent-packet-review"),
                        model=MODEL,
                    )
                    write_json(review_path, review)
                    write_json(
                        review_checkpoint,
                        {
                            "assessment_sha256s": sorted(sha256_json(item) for item in assessments),
                            "slice_a_packet_sha256s": sorted(sha256_json(item) for item in slice_a_packets),
                            "comparative_design_sha256": sha256_json(design),
                            "model": MODEL,
                            "prompt_sha256": review_measurement["prompt_sha256"],
                            "review_sha256": sha256_path(review_path),
                        },
                    )
                manifest = manifest.model_copy(
                    update={
                        "lifecycle": "reviewing",
                        "packet_review": _ref(review_path, output_dir),
                        "semantic_call_count_completed": 5,
                        "observed_run_id": observed_run_id,
                        "execution_trace_id": args.trace_id,
                        "resume_source_trace_id": args.resume_source_trace_id,
                        "source_revision": source_revision,
                        "revision": revision,
                        "failure": None,
                    }
                )
                write_json(output_dir / "manifest.json", manifest)
    except (Exception, KeyboardInterrupt) as exc:
        manifest = manifest.model_copy(
            update={
                "lifecycle": "blocked",
                "needs": [manifest_by_need[item.need_id] for item in manifest.needs],
                "observed_run_id": observed_run_id,
                "execution_trace_id": args.trace_id,
                "resume_source_trace_id": args.resume_source_trace_id,
                "source_revision": source_revision,
                "revision": revision,
                "failure": f"{type(exc).__name__}: {exc}",
            }
        )
        write_json(output_dir / "manifest.json", manifest)
        trace = summarize_trace(args.resume_source_trace_id or args.trace_id)
        if trace is not None:
            write_json(output_dir / "trace_summary.json", trace)
        if observed_run_id is not None:
            write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
        raise

    assert observed_run_id is not None and review is not None
    resume_ledger_ref = None
    resume_ledger_path = output_dir / "resume_ledger.jsonl"
    if resume_ledger_path.exists():
        resume_ledger_ref = _ref(resume_ledger_path, output_dir)
    exact_resume = args.resume_source_trace_id if resume_ledger_ref is not None else None
    corrected_source = (
        args.resume_source_trace_id
        if args.resume_source_trace_id and resume_ledger_ref is None
        else None
    )
    recovery_mode = (
        "exact_resume"
        if exact_resume
        else "corrected_prompt_contract"
        if corrected_source
        else None
    )
    complete_packets = materialize_complete_case_packets(
        design=design,
        slice_a_manifest_sha256=manifest.slice_a_manifest.sha256,
        slice_a_packets=slice_a_packets,
        slice_b_plans=plans,
        acquired_by_need=acquired_by_need,
        slice_b_assessments=assessments,
        review=review,
    )
    review_by_case = {item.case_id: item for item in review.case_reviews}
    packet_refs = []
    for packet in complete_packets:
        path = output_dir / "cases" / packet.case_id / "complete_source_packet.json"
        write_json(path, packet)
        packet_refs.append(_ref(path, output_dir))
        for need_packet in packet.need_packets:
            if need_packet.need_id not in manifest_by_need:
                continue
            need_path = output_dir / "cases" / packet.case_id / "needs" / need_packet.need_id / "source_packet.json"
            write_json(need_path, need_packet)
            manifest_by_need[need_packet.need_id] = manifest_by_need[need_packet.need_id].model_copy(
                update={"packet": _ref(need_path, output_dir), "lifecycle": need_packet.lifecycle}
            )
    lifecycle = (
        "source_limited"
        if any(item.trace_readiness == "source_limited" for item in review_by_case.values())
        else "accepted"
    )
    packet_review_ref = _ref(output_dir / "packet_review.json", output_dir)
    completed = manifest.model_copy(
        update={
            "lifecycle": lifecycle,
            "needs": [manifest_by_need[item.need_id] for item in manifest.needs],
            "complete_case_packets": packet_refs,
            "packet_review": packet_review_ref,
            "semantic_call_count_completed": 5,
            "observed_run_id": observed_run_id,
            "execution_trace_id": args.trace_id,
            "resume_source_trace_id": exact_resume,
            "corrected_source_trace_id": corrected_source,
            "recovery_mode": recovery_mode,
            "resume_ledger": resume_ledger_ref,
            "source_revision": source_revision,
            "revision": revision,
            "completed_at": datetime.now(UTC),
            "failure": None,
        }
    )
    write_json(output_dir / "manifest.json", completed)
    evidence_trace_id = args.resume_source_trace_id or args.trace_id
    trace = summarize_trace(evidence_trace_id)
    if trace is None:
        raise RuntimeError("completed source-packet run lacks trace custody")
    write_json(output_dir / "trace_summary.json", trace)
    if source_observed_run_id and source_observed_run_id != observed_run_id:
        write_json(
            output_dir / "resume_source_observed_run.json",
            get_observed_run(source_observed_run_id),
        )
    write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    readout = {
        "schema_version": "revolution-source-packet-readout/v1",
        "lifecycle": lifecycle,
        "manifest_sha256": sha256_path(output_dir / "manifest.json"),
        "packet_review_disposition": review.pair_disposition,
        "packet_review_sha256": packet_review_ref.sha256,
        "semantic_call_count": trace["llm_calls"],
        "evidence_trace_id": evidence_trace_id,
        "execution_trace_id": args.trace_id,
        "source_revision": source_revision,
        "finalization_revision": revision,
        "total_tokens": trace["total_tokens"],
        "total_cost_usd": trace["total_cost"],
        "cases": [
            {
                "case_id": packet.case_id,
                "trace_readiness": packet.trace_readiness,
                "need_dispositions": {
                    item.need_id: item.lifecycle for item in packet.need_packets
                },
                "source_role_dispositions": {
                    item.source_role: item.disposition for item in packet.source_role_dispositions
                },
                "distinct_work_count": len(
                    {
                        work_id
                        for item in packet.source_role_dispositions
                        for work_id in item.work_ids
                    }
                ),
                "claim_limits": packet.effective_claim_limits,
            }
            for packet in complete_packets
        ],
        "non_claims": completed.non_claims,
    }
    write_json(output_dir / "readout.json", readout)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("prepare", "run"), default="prepare")
    parser.add_argument("--selected-set", type=Path, default=DEFAULT_SELECTED_SET)
    parser.add_argument("--slice-a-root", type=Path, default=DEFAULT_SLICE_A)
    parser.add_argument("--ncase-study", type=Path)
    parser.add_argument("--case-inventory", type=Path)
    parser.add_argument("--specification", type=Path, default=DEFAULT_SPECIFICATION)
    parser.add_argument("--correction", type=Path)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--trace-id", default=TRACE_ID)
    parser.add_argument("--resume-source-trace-id")
    parser.add_argument("--max-budget", type=float, default=MAX_BUDGET)
    parser.add_argument("--retrieval-timeout", type=float, default=180.0)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()
    if not args.trace_id.strip():
        raise ValueError("source-packet trace ID cannot be empty")
    if args.resume_source_trace_id is not None:
        if not args.resume_source_trace_id.strip():
            raise ValueError("source-packet resume source trace ID cannot be empty")
        if args.resume_source_trace_id == args.trace_id:
            raise ValueError(
                "source-packet recovery target trace ID must differ from its source"
            )
    if args.max_budget != MAX_BUDGET:
        raise ValueError(f"source-packet budget cap is frozen to {MAX_BUDGET}")
    return args


def main() -> int:
    args = parse_args()
    return _prepare(args) if args.mode == "prepare" else _run(args)


if __name__ == "__main__":
    raise SystemExit(main())
