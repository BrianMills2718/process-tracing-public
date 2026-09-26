#!/usr/bin/env python3
"""Run the Plan 046 bounded mechanism protocol on retained stage artifacts.

``--mode retained-first-audit`` replays a run's saved first mechanism audit:
it freezes that audit's defects, runs the Plan 050 targeted repair (only the
frozen defects change), and runs the closed-world verifier. A run directory
either holds per-stage files (``extraction.json`` ...) or, for older runs, a
saved result (``result.json`` / ``result_blocked_prepublication.json``) plus
``mechanism_candidate_attempt_1.json``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pt.bounded_mechanism_audit import (
    BoundedMechanismAuditBlockedError,
    resolve_bounded_mechanism_audit,
)
from pt.llm import llm_run_config
from pt.pass_mechanism_repair_verify import (
    freeze_mechanism_defects,
    run_mechanism_repair_verifier,
)
from pt.pass_mechanism_targeted_repair import (
    TargetedMechanismRepair,
    apply_targeted_mechanism_repair,
    run_targeted_mechanism_repair,
    targeted_repair_evidence_ids,
)
from pt.schemas import (
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisSpace,
    MechanismCritique,
    MechanismRepairContext,
    MechanismTraceResult,
    PartitionAudit,
    ProcessTracingResult,
    TestingResult,
)


def _load(path: Path, model):
    return model.model_validate(json.loads(path.read_text(encoding="utf-8")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--max-budget", type=float, default=0.30)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--mode", choices=("fresh", "retained-first-audit"), default="fresh"
    )
    parser.add_argument(
        "--repair-num-retries",
        type=int,
        default=0,
        help=(
            "Retries for the targeted repair call (default 0). A schema error or a "
            "broken composition rule is returned to the model verbatim."
        ),
    )
    parser.add_argument(
        "--verifier-num-retries",
        type=int,
        default=0,
        help="Provider/schema retries for the closed-world verifier call (default 0).",
    )
    args = parser.parse_args()
    run_dir = args.run_dir.expanduser().resolve()
    out = args.output_dir.expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    if (run_dir / "extraction.json").is_file():
        extraction = _load(run_dir / "extraction.json", ExtractionResult)
        hypotheses = _load(run_dir / "hypothesis_space.json", HypothesisSpace)
        partition = _load(run_dir / "partition.json", PartitionAudit)
        testing = _load(run_dir / "testing.json", TestingResult)
        discriminator = _load(
            run_dir / "discriminator_audit_resolution.json", DiscriminatorAuditResolution
        )
        candidate = _load(run_dir / "mechanism_trace_candidate.json", MechanismTraceResult)
    else:
        result_path = next(
            (
                run_dir / name
                for name in ("result.json", "result_blocked_prepublication.json")
                if (run_dir / name).is_file()
            ),
            None,
        )
        if result_path is None:
            parser.error(f"{run_dir} has neither stage files nor a saved result")
        result = _load(result_path, ProcessTracingResult)
        if result.partition_audit is None or result.discriminator_audit_resolution is None:
            parser.error(f"{result_path} lacks partition or discriminator artifacts")
        extraction = result.extraction
        hypotheses = result.hypothesis_space
        partition = result.partition_audit
        testing = result.audited_testing
        discriminator = result.discriminator_audit_resolution
        candidate = _load(
            run_dir / "mechanism_candidate_attempt_1.json", MechanismTraceResult
        )

    with llm_run_config(
        max_budget=args.max_budget,
        budget_scope_trace_id=args.trace_id,
        reasoning_effort="medium",
        model_justification="Plan 046 bounded mechanism convergence canary.",
        llm_timeout=300,
    ):
        if args.mode == "fresh":
            try:
                resolution = resolve_bounded_mechanism_audit(
                    candidate,
                    extraction,
                    hypotheses,
                    partition,
                    testing,
                    discriminator,
                    analyst_model=args.model,
                    audit_model=args.model,
                    trace_id=args.trace_id,
                    audit_num_retries=0,
                    analyst_num_retries=0,
                    verifier_num_retries=0,
                )
            except BoundedMechanismAuditBlockedError as exc:
                resolution = exc.resolution
            summary = {
                "mode": args.mode,
                "status": resolution.status,
                "semantic_calls_after_construction": resolution.semantic_calls_after_construction,
                "defect_count": 0 if resolution.defect_inventory is None else len(resolution.defect_inventory.defects),
                "verification_status": None if resolution.verification is None else resolution.verification.status,
            }
            resolution.final_trace.model_dump_json(indent=2)
            (out / "final_trace.json").write_text(
                resolution.final_trace.model_dump_json(indent=2), encoding="utf-8"
            )
            if resolution.defect_inventory is not None:
                (out / "defect_inventory.json").write_text(
                    resolution.defect_inventory.model_dump_json(indent=2), encoding="utf-8"
                )
            if resolution.verification is not None:
                (out / "verification.json").write_text(
                    resolution.verification.model_dump_json(indent=2), encoding="utf-8"
                )
        else:
            attempt = json.loads(
                (run_dir / "mechanism_audit_attempt_1.json").read_text(encoding="utf-8")
            )
            critique = MechanismCritique.model_validate(attempt["critique"])
            inventory = freeze_mechanism_defects(
                candidate, critique, MechanismRepairContext(constraints=[])
            )
            saved_repair = out / "targeted_repair.json"
            if saved_repair.is_file():
                # Resume: re-apply the saved, hash-bound repair instead of paying
                # for a new one. apply_* re-checks every binding and envelope rule.
                targeted_repair = _load(saved_repair, TargetedMechanismRepair)
                repaired = apply_targeted_mechanism_repair(
                    candidate,
                    inventory,
                    critique,
                    targeted_repair,
                    extraction,
                    hypotheses,
                    permitted_evidence_ids=targeted_repair_evidence_ids(
                        candidate, inventory
                    ),
                )
            else:
                repaired, targeted_repair = run_targeted_mechanism_repair(
                    candidate,
                    inventory,
                    critique,
                    extraction,
                    hypotheses,
                    model=args.model,
                    trace_id=f"{args.trace_id}/repair",
                    num_retries=args.repair_num_retries,
                )
                saved_repair.write_text(
                    targeted_repair.model_dump_json(indent=2), encoding="utf-8"
                )
            verification = run_mechanism_repair_verifier(
                repaired,
                inventory,
                extraction,
                hypotheses,
                model=args.model,
                trace_id=f"{args.trace_id}/verify",
                num_retries=args.verifier_num_retries,
                candidate=candidate,
            )
            (out / "defect_inventory.json").write_text(
                inventory.model_dump_json(indent=2), encoding="utf-8"
            )
            (out / "final_trace.json").write_text(
                repaired.model_dump_json(indent=2), encoding="utf-8"
            )
            (out / "verification.json").write_text(
                verification.model_dump_json(indent=2), encoding="utf-8"
            )
            summary = {
                "mode": args.mode,
                "status": verification.status,
                "semantic_calls_after_construction": 2,
                "defect_count": len(inventory.defects),
                "defect_kinds": sorted(item.kind for item in inventory.defects),
                "protected_stage_count": len(inventory.protected_stages),
                "resolved_defect_count": sum(
                    item.disposition == "resolved"
                    for item in verification.defect_judgments
                ),
                "verification_status": verification.status,
            }

    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] == "accepted" else 2


if __name__ == "__main__":
    raise SystemExit(main())
