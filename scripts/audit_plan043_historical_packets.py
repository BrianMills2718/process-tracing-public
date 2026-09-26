#!/usr/bin/env python3
"""Audit whether frozen historical artifacts can supply blinded review packets.

This is deliberately a structural custody audit.  It never infers missing
historical meaning from field names or text.  A requirement passes only when
the retained artifact explicitly carries the required material.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any


DESIGN_PATH = Path("docs/evaluations/plan043_historical_stratum_design.json")
REPORT_PATH = Path("docs/evaluations/plan043_historical_packet_eligibility.json")
REQUIREMENTS = (
    "frozen_question_rivals_predictions",
    "exact_anchor_and_context_window",
    "complete_source_criticism",
    "candidate_evidence_universe",
    "evidentiary_ancestry_graph_and_clusters",
)
SOURCE_CRITICISM_FIELDS = {
    "authorship",
    "audience",
    "purpose",
    "competence",
    "authenticity",
    "temporal_proximity",
    "translation_provenance",
    "genre",
    "preservation",
    "incentive_to_misrepresent",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve(uri: str, data_root: Path) -> Path:
    prefix = "${PT_DATA_ROOT}/"
    if not uri.startswith(prefix):
        raise ValueError(f"artifact URI is not PT_DATA_ROOT-relative: {uri}")
    return data_root / uri.removeprefix(prefix)


def _nonempty(value: Any) -> bool:
    return value not in (None, "", [], {})


def _all_records_have(records: Any, fields: set[str]) -> bool:
    return bool(records) and all(
        isinstance(record, dict)
        and fields.issubset(record)
        and all(_nonempty(record[field]) for field in fields)
        for record in records
    )


def _audit_case_trace(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    refs = [
        ref
        for group in (payload.get("evidence_appraisals", []), payload.get("stages", []), payload.get("edges", []))
        for record in group
        for ref in record.get("evidence_refs", [])
    ]
    return {
        "frozen_question_rivals_predictions": {
            "passed": False,
            "evidence": "CaseTrace retains rival IDs but no complete frozen rival definitions and observable-prediction objects.",
        },
        "exact_anchor_and_context_window": {
            "passed": _all_records_have(refs, {"exact_text", "exact_text_sha256", "locator", "source_id"}),
            "evidence": "All retained evidence references must carry exact text, its digest, locator, and source ID.",
        },
        "complete_source_criticism": {
            "passed": False,
            "evidence": "Source-assessment hashes and a regime summary do not embed all ten required source-criticism fields in this artifact.",
        },
        "candidate_evidence_universe": {
            "passed": False,
            "evidence": "The artifact has admitted appraisals but no explicit admitted/rejected/nondiagnostic candidate universe with inclusion reasons.",
        },
        "evidentiary_ancestry_graph_and_clusters": {
            "passed": False,
            "evidence": "Source/work IDs are retained, but no explicit evidentiary ancestry graph and declared cluster set is embedded.",
        },
    }


def _audit_result(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    hypothesis_space = payload.get("hypothesis_space") or {}
    hypotheses = hypothesis_space.get("hypotheses") or []
    evidence = (payload.get("extraction") or {}).get("evidence") or []
    source_packet = payload.get("source_packet") or {}
    criticism = source_packet.get("source_criticism") or []
    candidate_universe = (payload.get("extraction") or {}).get("candidate_evidence_universe")
    testing = payload.get("testing") or {}
    ancestry = testing.get("evidentiary_ancestry_graph")
    return {
        "frozen_question_rivals_predictions": {
            "passed": bool(hypothesis_space.get("research_question"))
            and len(hypotheses) >= 2
            and all(_nonempty(item.get("observable_predictions")) for item in hypotheses),
            "evidence": "Requires a research question, at least two rivals, and nonempty observable predictions for every rival.",
        },
        "exact_anchor_and_context_window": {
            "passed": _all_records_have(evidence, {"source_quote", "source_text", "source_id", "source_span_id"}),
            "evidence": "Every extracted evidence record must retain an exact quote, contextual source text, source ID, and span ID.",
        },
        "complete_source_criticism": {
            "passed": _all_records_have(criticism, SOURCE_CRITICISM_FIELDS),
            "evidence": "Every source criticism record must explicitly retain all ten preregistered fields; generic limitations do not substitute.",
        },
        "candidate_evidence_universe": {
            "passed": isinstance(candidate_universe, dict)
            and all(_nonempty(candidate_universe.get(kind)) for kind in ("admitted", "rejected", "nondiagnostic")),
            "evidence": "Requires explicit admitted, rejected, and nondiagnostic collections with retained inclusion lineage.",
        },
        "evidentiary_ancestry_graph_and_clusters": {
            "passed": _nonempty(ancestry) and _nonempty(testing.get("dependence_clusters")),
            "evidence": "Dependence clusters alone do not substitute for an explicit ancestry graph.",
        },
    }


def build_report(design: dict[str, Any], *, data_root: Path) -> dict[str, Any]:
    cases = []
    for case in design["case_frame"]["cases"]:
        path = _resolve(case["artifact_uri"], data_root)
        if not path.is_file() or _sha256(path) != case["artifact_sha256"]:
            raise ValueError(f"missing or hash-drifted artifact: {case['case_id']}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        family = "case_trace" if str(payload.get("schema_version", "")).startswith("revolution-case-trace") else "pipeline_result"
        checks = _audit_case_trace(payload) if family == "case_trace" else _audit_result(payload)
        if set(checks) != set(REQUIREMENTS):
            raise AssertionError("eligibility requirement coverage drift")
        passed = all(check["passed"] for check in checks.values())
        passed_requirements = sorted(name for name, check in checks.items() if check["passed"])
        failed_requirements = sorted(name for name, check in checks.items() if not check["passed"])
        cases.append({
            "case_id": case["case_id"],
            "artifact_sha256": case["artifact_sha256"],
            "artifact_family": family,
            "status": "eligible" if passed else "repair_required",
            "passed_requirements": passed_requirements,
            "failed_requirements": failed_requirements,
        })
    return {
        "schema_version": "plan043-historical-packet-eligibility-v1",
        "audit_kind": "deterministic_structural_custody",
        "claim_limit": "Passing proves retained structural availability, not historical adequacy; failing forbids inventing missing lineage.",
        "case_count": len(cases),
        "eligible_count": sum(case["status"] == "eligible" for case in cases),
        "repair_required_count": sum(case["status"] == "repair_required" for case in cases),
        "repair_contract": {
            "frozen_question_rivals_predictions": "Retain the exact question, complete rival definitions, and every observable prediction before evaluation exposure.",
            "exact_anchor_and_context_window": "Retain each proposition separately from its exact quotation, contextual source window, source identity, and stable locator.",
            "complete_source_criticism": "Retain authorship, audience, purpose, competence, authenticity, temporal proximity, translation provenance, genre, preservation, and incentive-to-misrepresent for every source.",
            "candidate_evidence_universe": "Retain admitted, rejected, and nondiagnostic candidates with inclusion or exclusion reasons and the frozen search/stopping rule.",
            "evidentiary_ancestry_graph_and_clusters": "Retain explicit evidence-to-span-to-source-to-author ancestry plus declared dependence clusters.",
        },
        "cases": cases,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", type=Path, default=DESIGN_PATH)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    parser.add_argument("--verify-report", action="store_true")
    args = parser.parse_args()
    raw_root = os.environ.get("PT_DATA_ROOT")
    if not raw_root:
        raise ValueError("PT_DATA_ROOT is required")
    design = json.loads(args.design.read_text(encoding="utf-8"))
    report = build_report(design, data_root=Path(raw_root))
    if args.verify_report:
        retained = json.loads(args.report.read_text(encoding="utf-8"))
        if retained != report:
            raise ValueError("retained packet eligibility report drift")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
