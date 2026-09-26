#!/usr/bin/env python3
"""Freeze and acquire one Plan 044 N-case source cohort."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pt.data_root import revolution_study_root
from pt.revolution_ncase_source_development import (
    apply_ncase_source_cohort_correction,
    freeze_ncase_source_cohort,
    load_case_definitions,
    load_ncase_source_cohort_correction,
    load_ncase_source_cohort_specification,
)
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.revolution_source_development import (
    ASSESSMENT_PROMPT_PATH,
    PAIR_REVIEW_PROMPT_PATH,
    SourceDevelopmentContractError,
    acquire_source,
    build_anchor_catalog,
    prompt_measurement,
    render_assessment_prompt,
    sha256_json,
    sha256_path,
    write_json,
)
from pt.schemas_study import (
    AcquiredSource,
    CaseSourceManifestItem,
    RevolutionCaseSourceManifest,
    SourceArtifactRef,
)


DATA_ROOT = revolution_study_root()
DEFAULT_SELECTION = DATA_ROOT / "selection/plan044_ten_case_v6/selected_set.json"
DEFAULT_INVENTORY = DATA_ROOT / "reconciliation/plan038_identity_v1/case_inventory.json"
MODEL = "openrouter/openai/gpt-5.6-luna"
REASONING_EFFORT: Literal["medium"] = "medium"


def _relative(path: Path, root: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(root.resolve()))
    except ValueError:
        return str(resolved)


def _ref(path: Path, root: Path) -> SourceArtifactRef:
    return SourceArtifactRef(path=_relative(path, root), sha256=sha256_path(path))


def prepare(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = args.output_dir.expanduser().resolve()
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        raise SourceDevelopmentContractError(
            f"source cohort already prepared: {manifest_path}"
        )

    study_path = args.study.expanduser().resolve()
    study = RevolutionNCaseStudy.model_validate_json(study_path.read_text("utf-8"))
    study_sha256 = sha256_json(study)
    base_specification = load_ncase_source_cohort_specification(
        args.specification.expanduser().resolve()
    )
    correction_path = args.correction.expanduser().resolve() if args.correction else None
    if correction_path is None:
        correction = None
        specification = base_specification
    else:
        correction = load_ncase_source_cohort_correction(correction_path)
        specification = apply_ncase_source_cohort_correction(
            base_specification, correction
        )
    design, plans = freeze_ncase_source_cohort(
        study=study,
        study_sha256=study_sha256,
        case_definitions=load_case_definitions(args.inventory.expanduser().resolve()),
        specification=specification,
    )

    selection_path = args.selected_set.expanduser().resolve()
    if sha256_path(selection_path) != study.accepted_selection.file_sha256:
        raise SourceDevelopmentContractError("accepted ten-case selection file drift")

    output_dir.mkdir(parents=True, exist_ok=True)
    specification_path = output_dir / "source_specification.json"
    design_path = output_dir / "comparative_source_design.json"
    lineage_path = output_dir / "ncase_lineage.json"
    write_json(specification_path, specification)
    if correction is not None:
        correction_receipt_path = output_dir / "source_specification_correction.json"
        write_json(correction_receipt_path, correction)
    write_json(design_path, design)
    write_json(
        lineage_path,
        {
            "ncase_study_path": str(study_path),
            "ncase_study_file_sha256": sha256_path(study_path),
            "ncase_study_semantic_sha256": study_sha256,
            "base_source_specification_path": str(
                args.specification.expanduser().resolve()
            ),
            "base_source_specification_semantic_sha256": sha256_json(
                base_specification
            ),
            "source_specification_correction_path": (
                str(correction_path) if correction_path is not None else None
            ),
            "source_specification_correction_file_sha256": (
                sha256_path(correction_path) if correction_path is not None else None
            ),
            "accepted_selection_path": str(selection_path),
            "accepted_selection_file_sha256": sha256_path(selection_path),
            "accepted_selection_semantic_sha256": (
                study.accepted_selection.semantic_sha256
            ),
        },
    )

    case_items: list[CaseSourceManifestItem] = []
    measurements: dict[str, Any] = {
        "model": MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "semantic_call_count": len(plans) + 1,
        "assessment_calls": {},
        "review_call": (
            "measured after both source assessments; review must treat the cases "
            "as an execution cohort rather than a matched-pair estimate"
        ),
        "prompt_template_sha256": {
            "assessment": sha256_path(ASSESSMENT_PROMPT_PATH),
            "cohort_review": sha256_path(PAIR_REVIEW_PROMPT_PATH),
        },
    }
    for plan in plans:
        case_dir = output_dir / "cases" / plan.case.case_id
        plan_path = case_dir / "case_source_plan.json"
        write_json(plan_path, plan)
        acquired: list[AcquiredSource] = []
        acquired_refs: list[SourceArtifactRef] = []
        for source_spec in plan.candidate_sources:
            receipt_path = case_dir / "acquired" / f"{source_spec.source_id}.json"
            if receipt_path.exists():
                source = AcquiredSource.model_validate_json(
                    receipt_path.read_text(encoding="utf-8")
                )
                if (
                    source.source_id != source_spec.source_id
                    or sha256_path(output_dir / source.raw_path) != source.raw_sha256
                    or sha256_path(output_dir / source.normalized_path)
                    != source.normalized_sha256
                ):
                    raise SourceDevelopmentContractError(
                        f"{source_spec.source_id}: retained acquisition drift"
                    )
            else:
                try:
                    source = acquire_source(
                        source_spec,
                        output_dir=output_dir,
                        timeout_seconds=args.retrieval_timeout,
                        trace_id_prefix=f"{args.trace_id}-retrieval",
                        task="process_tracing.revolution_ncase_source_acquisition",
                    )
                except Exception as exc:
                    write_json(
                        output_dir
                        / "retrieval_failures"
                        / f"{source_spec.source_id}.json",
                        {
                            "source_id": source_spec.source_id,
                            "requested_url": source_spec.requested_url,
                            "source_specification_sha256": sha256_json(source_spec),
                            "failed_at": datetime.now(UTC).isoformat(),
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                            "disposition": "failed_loud_retry_or_correct_locator",
                        },
                    )
                    raise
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
            "work_count": len({item.work_id for item in acquired}),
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
        selected_set=_ref(selection_path, output_dir),
        source_specification=_ref(specification_path, output_dir),
        comparative_design=_ref(design_path, output_dir),
        cases=case_items,
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
        semantic_call_count_expected=len(plans) + 1,
        semantic_call_count_completed=0,
        trace_id=args.trace_id,
        prepared_at=datetime.now(UTC),
        non_claims=list(design.non_claims),
    )
    write_json(manifest_path, manifest)
    write_json(output_dir / "prompt_measurements.json", measurements)
    result = {
        "lifecycle": manifest.lifecycle,
        "manifest": str(manifest_path),
        "manifest_file_sha256": sha256_path(manifest_path),
        "ncase_lineage": str(lineage_path),
        "cases": [
            {
                "case_id": item.case_id,
                "need_id": item.need_id,
                "source_count": len(item.acquired_sources),
            }
            for item in manifest.cases
        ],
        "measurements": measurements,
    }
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--selected-set", type=Path, default=DEFAULT_SELECTION)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    parser.add_argument("--specification", type=Path, required=True)
    parser.add_argument("--correction", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--retrieval-timeout", type=float, default=120.0)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    print(json.dumps(prepare(args), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
