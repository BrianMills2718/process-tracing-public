#!/usr/bin/env python3
"""Prepare or execute a frozen revolution source-development cohort."""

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
from pt.revolution_source_development import (
    ASSESSMENT_PROMPT_PATH,
    PAIR_REVIEW_PROMPT_PATH,
    SourceDevelopmentContractError,
    acquire_source,
    build_anchor_catalog,
    freeze_source_design_and_plans,
    load_selected_set,
    load_source_specification,
    materialize_case_packets,
    prompt_measurement,
    render_assessment_prompt,
    render_pair_review_prompt,
    run_pair_review,
    run_source_assessment,
    sha256_json,
    sha256_path,
    validate_pair_review,
    write_json,
)
from pt.runtime_binding import validate_llm_client_runtime
from pt.schemas_study import (
    AcquiredSource,
    CaseSourceManifestItem,
    CaseSourcePacket,
    CaseSourcePlan,
    ComparativeSourceDesign,
    EffectiveSourceAssessment,
    PairedSourceReview,
    RevolutionCaseSourceManifest,
    SourceArtifactRef,
    SourcePassageAnchor,
)

DEFAULT_SELECTED_SET = revolution_study_root() / "selection/plan038_slice_d_v4/selected_set.json"
DEFAULT_OUTPUT = revolution_study_root() / "source_development/plan041_slice_a_v1"
DEFAULT_SPECIFICATION = DEFAULT_OUTPUT / "source_specification_input.json"
MODEL = "openrouter/openai/gpt-5.6-luna"
REASONING_EFFORT: Literal["medium"] = "medium"
TRACE_ID = "plan041-revolution-source-canary-v1"
MAX_BUDGET = 0.50


def _relative(path: Path, root: Path) -> str:
    return str(path.resolve().relative_to(root.resolve()))


def _ref(path: Path, root: Path) -> SourceArtifactRef:
    return SourceArtifactRef(path=_relative(path, root), sha256=sha256_path(path))


def _clean_revision() -> str:
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise RuntimeError("source canary checkout must be clean before paid dispatch")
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


def _require_manifest_trace(
    manifest: RevolutionCaseSourceManifest, requested_trace_id: str
) -> None:
    """Prevent a prepared cohort from executing under a different trace root."""
    if manifest.trace_id != requested_trace_id:
        raise SourceDevelopmentContractError(
            "requested trace ID differs from the prepared source manifest"
        )


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SourceDevelopmentContractError(f"cannot load artifact {path}") from exc
    if not isinstance(value, dict):
        raise SourceDevelopmentContractError(f"artifact must be an object: {path}")
    return value


def _load_prepared(
    output_dir: Path,
    *,
    selected_set_path: Path,
) -> tuple[
    RevolutionCaseSourceManifest,
    ComparativeSourceDesign,
    list[CaseSourcePlan],
    dict[str, list[AcquiredSource]],
    dict[str, list[SourcePassageAnchor]],
]:
    manifest_path = output_dir / "manifest.json"
    manifest = RevolutionCaseSourceManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if manifest.lifecycle not in {"prepared", "assessing", "reviewing", "blocked"}:
        raise SourceDevelopmentContractError(
            f"canary is already terminal: {manifest.lifecycle}"
        )
    if sha256_path(selected_set_path) != manifest.selected_set.sha256:
        raise SourceDevelopmentContractError("selected-set digest drift before dispatch")
    specification_path = output_dir / manifest.source_specification.path
    if sha256_path(specification_path) != manifest.source_specification.sha256:
        raise SourceDevelopmentContractError("source specification digest drift")
    design_path = output_dir / manifest.comparative_design.path
    if sha256_path(design_path) != manifest.comparative_design.sha256:
        raise SourceDevelopmentContractError("comparative source design digest drift")
    design = ComparativeSourceDesign.model_validate_json(
        design_path.read_text(encoding="utf-8")
    )
    plans: list[CaseSourcePlan] = []
    acquired_by_case: dict[str, list[AcquiredSource]] = {}
    anchors_by_case: dict[str, list[SourcePassageAnchor]] = {}
    for case_item in manifest.cases:
        plan_path = output_dir / case_item.case_plan.path
        if sha256_path(plan_path) != case_item.case_plan.sha256:
            raise SourceDevelopmentContractError(
                f"{case_item.case_id}: case plan digest drift"
            )
        plan = CaseSourcePlan.model_validate_json(plan_path.read_text("utf-8"))
        plans.append(plan)
        acquired: list[AcquiredSource] = []
        for source_ref in case_item.acquired_sources:
            path = output_dir / source_ref.path
            if sha256_path(path) != source_ref.sha256:
                raise SourceDevelopmentContractError(
                    f"{case_item.case_id}: acquired-source receipt drift"
                )
            source = AcquiredSource.model_validate_json(path.read_text("utf-8"))
            raw = output_dir / source.raw_path
            normalized = output_dir / source.normalized_path
            if sha256_path(raw) != source.raw_sha256:
                raise SourceDevelopmentContractError(
                    f"{source.source_id}: retained raw source drift"
                )
            if sha256_path(normalized) != source.normalized_sha256:
                raise SourceDevelopmentContractError(
                    f"{source.source_id}: normalized source drift"
                )
            acquired.append(source)
        acquired_by_case[case_item.case_id] = acquired
        anchor_path = output_dir / case_item.anchor_catalog.path
        if sha256_path(anchor_path) != case_item.anchor_catalog.sha256:
            raise SourceDevelopmentContractError(
                f"{case_item.case_id}: anchor catalog digest drift"
            )
        raw_anchors = json.loads(anchor_path.read_text("utf-8"))
        anchors_by_case[case_item.case_id] = [
            SourcePassageAnchor.model_validate(item) for item in raw_anchors
        ]
    return manifest, design, plans, acquired_by_case, anchors_by_case


def _prepare(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.expanduser().resolve()
    selected_path = args.selected_set.expanduser().resolve()
    selected_sha = sha256_path(selected_path)
    selected = load_selected_set(selected_path)
    specification = load_source_specification(args.specification.expanduser().resolve())
    design, plans = freeze_source_design_and_plans(
        selected_set=selected,
        selected_set_sha256=selected_sha,
        specification=specification,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    design_path = output_dir / "comparative_source_design.json"
    write_json(design_path, design)
    case_items: list[CaseSourceManifestItem] = []
    measurements: dict[str, Any] = {
        "model": MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "max_budget_usd": args.max_budget,
        "semantic_call_count": 3,
        "assessment_calls": {},
        "review_call": "depends on completed assessments; measured immediately before dispatch",
        "prompt_template_sha256": {
            "assessment": sha256_path(ASSESSMENT_PROMPT_PATH),
            "pair_review": sha256_path(PAIR_REVIEW_PROMPT_PATH),
        },
    }
    for plan in plans:
        case_dir = output_dir / "cases" / plan.case.case_id
        plan_path = case_dir / "case_source_plan.json"
        write_json(plan_path, plan)
        acquired: list[AcquiredSource] = []
        acquired_refs: list[SourceArtifactRef] = []
        for source_spec in plan.candidate_sources:
            source = acquire_source(
                source_spec,
                output_dir=output_dir,
                timeout_seconds=args.retrieval_timeout,
            )
            receipt_path = case_dir / "acquired" / f"{source.source_id}.json"
            write_json(receipt_path, source)
            acquired.append(source)
            acquired_refs.append(_ref(receipt_path, output_dir))
        anchors = build_anchor_catalog(acquired, output_dir=output_dir)
        anchor_path = case_dir / "anchor_catalog.json"
        write_json(anchor_path, anchors)
        prompt = render_assessment_prompt(
            design=design,
            plan=plan,
            acquired=acquired,
            anchors=anchors,
        )
        measurements["assessment_calls"][plan.case.case_id] = {
            **prompt_measurement(prompt),
            "source_count": len(acquired),
            "anchor_count": len(anchors),
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        }
        case_items.append(
            CaseSourceManifestItem(
                case_id=plan.case.case_id,
                need_id=plan.focal_need.need_id,
                case_plan=_ref(plan_path, output_dir),
                acquired_sources=acquired_refs,
                anchor_catalog=_ref(anchor_path, output_dir),
                lifecycle="acquired",
            )
        )
    manifest = RevolutionCaseSourceManifest(
        schema_version="revolution-case-source-manifest/v1",
        lifecycle="prepared",
        selected_set=SourceArtifactRef(
            path=str(selected_path), sha256=selected_sha
        ),
        source_specification=_ref(
            args.specification.expanduser().resolve(), output_dir
        ),
        comparative_design=_ref(design_path, output_dir),
        cases=case_items,
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
        semantic_call_count_expected=3,
        semantic_call_count_completed=0,
        trace_id=args.trace_id,
        prepared_at=datetime.now(UTC),
        non_claims=list(design.non_claims),
    )
    write_json(output_dir / "manifest.json", manifest)
    write_json(output_dir / "prompt_measurements.json", measurements)
    print(
        json.dumps(
            {
                "lifecycle": manifest.lifecycle,
                "manifest": str(output_dir / "manifest.json"),
                "comparative_design_sha256": manifest.comparative_design.sha256,
                "cases": [
                    {
                        "case_id": item.case_id,
                        "need_id": item.need_id,
                        "source_count": len(item.acquired_sources),
                    }
                    for item in manifest.cases
                ],
                "prompt_measurements": measurements,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def _load_assessment_checkpoint(
    *,
    output_dir: Path,
    case_item: CaseSourceManifestItem,
    expected_prompt_sha256: str,
) -> EffectiveSourceAssessment | None:
    if case_item.assessment is None:
        return None
    path = output_dir / case_item.assessment.path
    checkpoint = path.with_name("assessment_checkpoint.json")
    if not path.exists() or not checkpoint.exists():
        raise SourceDevelopmentContractError(
            f"{case_item.case_id}: partial source assessment checkpoint"
        )
    receipt = _load_json(checkpoint)
    if receipt != {
        "assessment_sha256": sha256_path(path),
        "case_plan_sha256": case_item.case_plan.sha256,
        "model": MODEL,
        "prompt_sha256": expected_prompt_sha256,
    }:
        raise SourceDevelopmentContractError(
            f"{case_item.case_id}: source assessment checkpoint mismatch"
        )
    return EffectiveSourceAssessment.model_validate_json(path.read_text("utf-8"))


def _run(args: argparse.Namespace) -> int:
    if not args.authorize_paid_dispatch:
        raise ValueError("paid source canary requires --authorize-paid-dispatch")
    output_dir = args.output_dir.expanduser().resolve()
    revision = _clean_revision()
    runtime = validate_llm_client_runtime()
    manifest, design, plans, acquired_by_case, anchors_by_case = _load_prepared(
        output_dir,
        selected_set_path=args.selected_set.expanduser().resolve(),
    )
    _require_manifest_trace(manifest, args.trace_id)
    plan_by_case = {item.case.case_id: item for item in plans}
    manifest_by_case = {item.case_id: item for item in manifest.cases}

    from llm_client import ObservedRun, get_observed_run  # type: ignore[import-untyped]
    from llm_client.observability.query import summarize_trace  # type: ignore[import-untyped]

    observed_run_id: str | None = None
    assessments: list[EffectiveSourceAssessment] = []
    review: PairedSourceReview | None = None
    try:
        with ObservedRun(
            project="process_tracing",
            operation="revolution_source_cohort_development",
            executable="scripts/run_revolution_source_canary.py",
            root_trace_id=args.trace_id,
            runtime_revision=runtime.actual_revision,
            config_sha256=_observed_config_sha256(runtime.manifest_sha256),
            requested_model=MODEL,
            reasoning_effort=REASONING_EFFORT,
            max_budget=args.max_budget,
        ) as observed:
            observed_run_id = observed.run_id
            observed.set_phase("case_source_assessment")
            with llm_run_config(
                max_budget=args.max_budget,
                budget_scope_trace_id=args.trace_id,
                reasoning_effort=REASONING_EFFORT,
                model_justification=(
                    "Luna Medium performs source-bounded comparative-historical "
                    "source criticism for two case bundles and an independent "
                    "cohort asymmetry review under the frozen source design."
                ),
                llm_timeout=args.llm_timeout,
            ):
                for plan in plans:
                    case_id = plan.case.case_id
                    prompt = render_assessment_prompt(
                        design=design,
                        plan=plan,
                        acquired=acquired_by_case[case_id],
                        anchors=anchors_by_case[case_id],
                    )
                    prompt_sha = hashlib.sha256(prompt.encode()).hexdigest()
                    assessment = _load_assessment_checkpoint(
                        output_dir=output_dir,
                        case_item=manifest_by_case[case_id],
                        expected_prompt_sha256=prompt_sha,
                    )
                    if assessment is None:
                        assessment, _ = run_source_assessment(
                            design=design,
                            plan=plan,
                            acquired=acquired_by_case[case_id],
                            anchors=anchors_by_case[case_id],
                            trace_id=observed.child_trace_id(
                                f"assessment-{plan.focal_need.need_id}"
                            ),
                            model=MODEL,
                        )
                        assessment_path = (
                            output_dir / "cases" / case_id / "assessment.json"
                        )
                        write_json(assessment_path, assessment)
                        write_json(
                            assessment_path.with_name("assessment_checkpoint.json"),
                            {
                                "assessment_sha256": sha256_path(assessment_path),
                                "case_plan_sha256": manifest_by_case[
                                    case_id
                                ].case_plan.sha256,
                                "model": MODEL,
                                "prompt_sha256": prompt_sha,
                            },
                        )
                        manifest_by_case[case_id] = manifest_by_case[
                            case_id
                        ].model_copy(
                            update={
                                "assessment": _ref(assessment_path, output_dir),
                                "lifecycle": "assessed",
                            }
                        )
                        completed_assessment_count = sum(
                            item.assessment is not None
                            for item in manifest_by_case.values()
                        )
                        manifest = manifest.model_copy(
                            update={
                                "lifecycle": "assessing",
                                "cases": [
                                    manifest_by_case[item.case_id]
                                    for item in manifest.cases
                                ],
                                "semantic_call_count_completed": (
                                    completed_assessment_count
                                ),
                                "observed_run_id": observed_run_id,
                                "revision": revision,
                                "failure": None,
                            }
                        )
                        write_json(output_dir / "manifest.json", manifest)
                    assessments.append(assessment)
                observed.set_phase("independent_cohort_review")
                review_prompt = render_pair_review_prompt(
                    design=design, plans=plans, assessments=assessments
                )
                review_measurement = {
                    **prompt_measurement(review_prompt),
                    "prompt_sha256": hashlib.sha256(
                        review_prompt.encode()
                    ).hexdigest(),
                }
                measurements_path = output_dir / "prompt_measurements.json"
                measurements = _load_json(measurements_path)
                measurements["review_call"] = review_measurement
                write_json(measurements_path, measurements)
                review_path = output_dir / "pair_review.json"
                review_checkpoint = output_dir / "pair_review_checkpoint.json"
                if manifest.pair_review is not None:
                    if (
                        not review_path.exists()
                        or sha256_path(review_path) != manifest.pair_review.sha256
                        or not review_checkpoint.exists()
                    ):
                        raise SourceDevelopmentContractError(
                            "paired source review checkpoint mismatch"
                        )
                    review = PairedSourceReview.model_validate_json(
                        review_path.read_text("utf-8")
                    )
                    review = validate_pair_review(
                        review, design=design, assessments=assessments
                    )
                    expected_review_checkpoint = {
                        "assessment_sha256s": sorted(
                            sha256_json(item) for item in assessments
                        ),
                        "comparative_design_sha256": sha256_json(design),
                        "model": MODEL,
                        "prompt_sha256": review_measurement["prompt_sha256"],
                        "review_sha256": sha256_path(review_path),
                    }
                    if _load_json(review_checkpoint) != expected_review_checkpoint:
                        raise SourceDevelopmentContractError(
                            "paired source review checkpoint lineage mismatch"
                        )
                else:
                    review, _ = run_pair_review(
                        design=design,
                        plans=plans,
                        assessments=assessments,
                        trace_id=observed.child_trace_id("independent-pair-review"),
                        model=MODEL,
                    )
                    write_json(review_path, review)
                    write_json(
                        review_checkpoint,
                        {
                            "assessment_sha256s": sorted(
                                sha256_json(item) for item in assessments
                            ),
                            "comparative_design_sha256": sha256_json(design),
                            "model": MODEL,
                            "prompt_sha256": review_measurement["prompt_sha256"],
                            "review_sha256": sha256_path(review_path),
                        },
                    )
                manifest = manifest.model_copy(
                    update={
                        "lifecycle": "reviewing",
                        "pair_review": _ref(review_path, output_dir),
                        "semantic_call_count_completed": 3,
                        "observed_run_id": observed_run_id,
                        "revision": revision,
                        "failure": None,
                    }
                )
                write_json(output_dir / "manifest.json", manifest)
    except (Exception, KeyboardInterrupt) as exc:
        failed_cases = [manifest_by_case[item.case_id] for item in manifest.cases]
        blocked = manifest.model_copy(
            update={
                "lifecycle": "blocked",
                "cases": failed_cases,
                "observed_run_id": observed_run_id,
                "revision": revision,
                "failure": f"{type(exc).__name__}: {exc}",
            }
        )
        write_json(output_dir / "manifest.json", blocked)
        trace = summarize_trace(args.trace_id)
        if trace is not None:
            write_json(output_dir / "trace_summary.json", trace)
        if observed_run_id is not None:
            write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
        raise

    assert observed_run_id is not None
    assert review is not None
    packets = materialize_case_packets(
        design=design,
        plans=plans,
        acquired_by_case=acquired_by_case,
        assessments=assessments,
        review=review,
    )
    packet_by_case: dict[str, CaseSourcePacket] = {}
    for packet in packets:
        path = output_dir / "cases" / packet.case_id / "source_packet.json"
        write_json(path, packet)
        packet_by_case[packet.case_id] = packet
        manifest_by_case[packet.case_id] = manifest_by_case[
            packet.case_id
        ].model_copy(
            update={"packet": _ref(path, output_dir), "lifecycle": packet.lifecycle}
        )
    lifecycle = (
        "source_limited"
        if any(item.lifecycle == "source_limited" for item in packets)
        else "accepted"
    )
    completed_manifest = manifest.model_copy(
        update={
            "lifecycle": lifecycle,
            "cases": [manifest_by_case[item.case_id] for item in manifest.cases],
            "pair_review": _ref(output_dir / "pair_review.json", output_dir),
            "semantic_call_count_completed": 3,
            "observed_run_id": observed_run_id,
            "revision": revision,
            "completed_at": datetime.now(UTC),
            "failure": None,
        }
    )
    write_json(output_dir / "manifest.json", completed_manifest)
    trace = summarize_trace(args.trace_id)
    if trace is None:
        raise RuntimeError("completed source canary lacks trace custody")
    write_json(output_dir / "trace_summary.json", trace)
    write_json(output_dir / "observed_run.json", get_observed_run(observed_run_id))
    readout = {
        "schema_version": "revolution-source-canary-readout/v1",
        "lifecycle": lifecycle,
        "manifest_sha256": sha256_path(output_dir / "manifest.json"),
        "comparative_design_sha256": completed_manifest.comparative_design.sha256,
        "pair_review_disposition": review.pair_disposition,
        "pair_review_sha256": completed_manifest.pair_review.sha256,
        "semantic_call_count": trace["llm_calls"],
        "total_tokens": trace["total_tokens"],
        "total_cost_usd": trace["total_cost"],
        "cases": [
            {
                "case_id": packet.case_id,
                "need_id": packet.need_id,
                "lifecycle": packet.lifecycle,
                "bounded_finding": packet.effective_bounded_finding,
                "claim_limits": packet.effective_claim_limits,
                "unresolved_source_roles": packet.unresolved_source_roles,
                "source_count": len(packet.acquired_sources),
                "admitted_source_count": len(
                    packet.assessment.admitted_source_ids
                ),
            }
            for packet in packets
        ],
        "non_claims": completed_manifest.non_claims,
    }
    write_json(output_dir / "readout.json", readout)
    print(json.dumps(readout, indent=2, sort_keys=True))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("prepare", "run"), default="prepare")
    parser.add_argument("--selected-set", type=Path, default=DEFAULT_SELECTED_SET)
    parser.add_argument("--specification", type=Path, default=DEFAULT_SPECIFICATION)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--trace-id", default=TRACE_ID)
    parser.add_argument("--max-budget", type=float, default=MAX_BUDGET)
    parser.add_argument("--retrieval-timeout", type=float, default=180.0)
    parser.add_argument("--llm-timeout", type=int, default=900)
    parser.add_argument("--authorize-paid-dispatch", action="store_true")
    args = parser.parse_args()
    if not args.trace_id.strip():
        raise ValueError("source cohort trace ID cannot be empty")
    if args.max_budget != MAX_BUDGET:
        raise ValueError(f"source canary budget cap is frozen to {MAX_BUDGET}")
    if args.retrieval_timeout <= 0 or args.llm_timeout <= 0:
        raise ValueError("timeouts must be positive")
    return args


def main() -> int:
    args = parse_args()
    if args.mode == "prepare":
        return _prepare(args)
    return _run(args)


if __name__ == "__main__":
    raise SystemExit(main())
