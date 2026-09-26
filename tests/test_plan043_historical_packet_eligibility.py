from __future__ import annotations

import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit_plan043_historical_packets.py"
SPEC = importlib.util.spec_from_file_location("packet_eligibility", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_result_requires_complete_source_criticism_and_selection_lineage() -> None:
    payload = {
        "hypothesis_space": {"research_question": "Why?", "hypotheses": [
            {"observable_predictions": ["a"]}, {"observable_predictions": ["b"]}
        ]},
        "extraction": {"evidence": [{
            "source_quote": "q", "source_text": "context", "source_id": "s", "source_span_id": "p"
        }]},
        "source_packet": {"limitations": ["known"]},
        "testing": {"dependence_clusters": [{"id": "c"}]},
    }
    checks = MODULE._audit_result(payload)
    assert checks["frozen_question_rivals_predictions"]["passed"] is True
    assert checks["exact_anchor_and_context_window"]["passed"] is True
    assert checks["complete_source_criticism"]["passed"] is False
    assert checks["candidate_evidence_universe"]["passed"] is False
    assert checks["evidentiary_ancestry_graph_and_clusters"]["passed"] is False


def test_retained_report_is_exact_replay_when_external_data_is_available() -> None:
    report = ROOT / "docs/evaluations/plan043_historical_packet_eligibility.json"
    if not report.exists():
        return
    retained = json.loads(report.read_text(encoding="utf-8"))
    assert retained["case_count"] == 12
    assert retained["eligible_count"] + retained["repair_required_count"] == 12
    assert all(
        set(case["passed_requirements"]) | set(case["failed_requirements"])
        == set(MODULE.REQUIREMENTS)
        for case in retained["cases"]
    )
