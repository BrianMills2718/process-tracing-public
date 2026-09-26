#!/usr/bin/env python3
"""Validate the frozen Plan 043 historical-stratum design without exposure."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any


DESIGN_PATH = Path("docs/evaluations/plan043_historical_stratum_design.json")
REQUIRED_METRICS = {
    "direction_agreement",
    "magnitude_bin_agreement",
    "context_reversal_recall",
    "source_criticism_blocker_recall",
    "rank_agreement",
    "useful_disagreement_rate",
    "contamination_stability",
    "dependence_cluster_stability",
    "partition_split_merge_stability",
    "evidence_selection_audit",
    "rerun_rank_agreement",
}
REQUIRED_CASE_FIELDS = {
    "case_id",
    "topic",
    "period",
    "source_regime",
    "outcome_type",
    "familiarity",
    "language_review_pool",
    "artifact_uri",
    "artifact_sha256",
}
REQUIRED_REVIEWER_FIELDS = {
    "reviewer_id",
    "case_ids",
    "substantive_expertise",
    "language_competence",
    "source_criticism_experience",
    "conflicts",
    "compensation_usd",
    "consent_record_sha256",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_artifact(uri: str, data_root: Path) -> Path:
    prefix = "${PT_DATA_ROOT}/"
    if not uri.startswith(prefix):
        raise ValueError(f"artifact URI is not PT_DATA_ROOT-relative: {uri}")
    return data_root / uri.removeprefix(prefix)


def validate_design(
    payload: dict[str, Any], *, data_root: Path | None = None, repo_root: Path | None = None
) -> dict[str, Any]:
    if payload.get("schema_version") != "plan043-historical-stratum-design-v1":
        raise ValueError("historical design schema version drift")
    frame = payload.get("case_frame", {})
    cases = frame.get("cases", [])
    if len(cases) != frame.get("minimum_cases") or len(cases) != 12:
        raise ValueError("historical frame must freeze exactly twelve cases")
    case_ids = [case.get("case_id") for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("historical case IDs must be unique")
    for case in cases:
        if set(case) != REQUIRED_CASE_FIELDS:
            raise ValueError(f"historical case field drift: {case.get('case_id')}")
        digest = case["artifact_sha256"]
        if len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
            raise ValueError(f"invalid artifact digest: {case['case_id']}")
        if data_root is not None:
            path = _resolve_artifact(case["artifact_uri"], data_root)
            if not path.is_file():
                raise ValueError(f"historical case artifact missing: {case['case_id']}")
            if _sha256(path) != digest:
                raise ValueError(f"historical case artifact hash drift: {case['case_id']}")
    if len({case["topic"] for case in cases}) < 6:
        raise ValueError("historical frame lacks topic variation")
    if len({case["outcome_type"] for case in cases}) < 6:
        raise ValueError("historical frame lacks outcome variation")
    multilingual = {
        language
        for case in cases
        for language in case["language_review_pool"].split("/")
        if language != "English"
    }
    if len(multilingual) < 2:
        raise ValueError("historical frame requires at least two non-English review pools")

    metric_ids = [metric.get("id") for metric in payload.get("metrics", [])]
    if set(metric_ids) != REQUIRED_METRICS or len(metric_ids) != len(set(metric_ids)):
        raise ValueError("historical metric coverage drift")
    if any(not metric.get("threshold") or not metric.get("failure_action") for metric in payload["metrics"]):
        raise ValueError("every historical metric needs a threshold and failure action")

    review = payload.get("review_design", {})
    if set(review.get("required_qualification_fields", [])) != REQUIRED_REVIEWER_FIELDS:
        raise ValueError("reviewer qualification contract drift")
    roster = review.get("reviewer_roster", [])
    roster_complete = bool(roster)
    if roster_complete:
        coverage = {case_id: 0 for case_id in case_ids}
        for reviewer in roster:
            if set(reviewer) != REQUIRED_REVIEWER_FIELDS:
                raise ValueError("reviewer roster field drift")
            if reviewer["compensation_usd"] < 0:
                raise ValueError("reviewer compensation cannot be negative")
            if len(reviewer["consent_record_sha256"]) != 64:
                raise ValueError("reviewer consent record must be hash-bound")
            for case_id in reviewer["case_ids"]:
                if case_id not in coverage:
                    raise ValueError(f"reviewer assigned unknown case: {case_id}")
                coverage[case_id] += 1
        roster_complete = all(
            count >= review["minimum_reviewers_per_case"] for count in coverage.values()
        )

    system = payload.get("system_under_test", {})
    route_complete = bool(
        system.get("required_revision")
        and system.get("required_runtime_manifest_sha256")
        and system.get("required_prompt_hashes")
    )
    controls = payload.get("controls", {})
    controls_complete = bool(
        controls.get("positive")
        and controls.get("negative")
        and len(controls.get("corruption", [])) >= 5
        and payload.get("control_packet_hashes")
    )
    eligibility_hashes = payload.get("packet_eligibility_audit_hashes", {})
    eligibility_complete = set(eligibility_hashes) == set(case_ids) and all(
        isinstance(digest, str) and len(digest) == 64
        for digest in eligibility_hashes.values()
    )
    known_dgp_complete = bool(payload.get("known_dgp_continue_signoff_sha256"))
    attempt = payload.get("packet_eligibility_attempt") or {}
    attempt_verified = False
    if attempt:
        if attempt.get("eligible_count", 0) + attempt.get("repair_required_count", 0) != len(cases):
            raise ValueError("packet eligibility attempt count drift")
        if repo_root is not None:
            report_path = repo_root / attempt["report_uri"]
            if not report_path.is_file() or _sha256(report_path) != attempt["report_sha256"]:
                raise ValueError("packet eligibility attempt hash drift")
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if report.get("eligible_count") != attempt["eligible_count"] or report.get("repair_required_count") != attempt["repair_required_count"]:
                raise ValueError("packet eligibility attempt summary drift")
            attempt_verified = True
    computed_ready = (
        roster_complete
        and route_complete
        and controls_complete
        and eligibility_complete
        and known_dgp_complete
    )
    if bool(payload.get("exposure_readiness")) != computed_ready:
        raise ValueError("historical exposure readiness is not derived from its prerequisites")
    blockers = payload.get("readiness_blockers", [])
    if computed_ready and blockers:
        raise ValueError("exposure-ready design cannot retain readiness blockers")
    if not computed_ready and not blockers:
        raise ValueError("non-ready design must state its readiness blockers")
    return {
        "schema_version": payload["schema_version"],
        "case_count": len(cases),
        "metric_count": len(metric_ids),
        "topic_count": len({case["topic"] for case in cases}),
        "outcome_type_count": len({case["outcome_type"] for case in cases}),
        "non_english_review_pools": sorted(multilingual),
        "artifact_hashes_verified": data_root is not None,
        "reviewer_roster_complete": roster_complete,
        "route_binding_complete": route_complete,
        "controls_frozen": controls_complete,
        "packet_eligibility_complete": eligibility_complete,
        "packet_eligibility_attempt_verified": attempt_verified,
        "known_dgp_continue_signoff_present": known_dgp_complete,
        "exposure_ready": computed_ready,
        "empirical_claim_licensed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", type=Path, default=DESIGN_PATH)
    parser.add_argument("--check-artifacts", action="store_true")
    args = parser.parse_args()
    payload = json.loads(args.design.read_text(encoding="utf-8"))
    data_root: Path | None = None
    if args.check_artifacts:
        raw_root = os.environ.get("PT_DATA_ROOT")
        if not raw_root:
            raise ValueError("PT_DATA_ROOT is required with --check-artifacts")
        data_root = Path(raw_root)
    print(json.dumps(validate_design(payload, data_root=data_root, repo_root=Path.cwd()), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
