from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "historical_review_packet", ROOT / "pt/historical_review_packet.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
BlindedHistoricalReviewPacket = MODULE.BlindedHistoricalReviewPacket


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def complete_packet() -> dict:
    quote = "The committee adopted the motion."
    context = f"Before debate. {quote} After debate."
    payload = {
        "schema_version": "plan043-blinded-historical-review-packet/v1",
        "packet_id": "control_packet_01",
        "case_id": "control_case",
        "artifact_sha256s": ["1" * 64],
        "frozen_question": "Why was the motion adopted?",
        "rivals": [
            {"rival_id": "h1", "label": "Coordination", "causal_claim": "Prior coordination enabled adoption.", "scope_condition": "Committee decision", "observable_prediction_ids": ["p1"]},
            {"rival_id": "h2", "label": "Crisis", "causal_claim": "A new crisis induced adoption.", "scope_condition": "Committee decision", "observable_prediction_ids": ["p2"]},
        ],
        "predictions": [
            {"prediction_id": "p1", "rival_ids": ["h1"], "description": "Plans precede debate.", "expected_trace": "Prior agreement", "counterfactual_observation": "No prior agreement", "timing": "Before debate"},
            {"prediction_id": "p2", "rival_ids": ["h2"], "description": "Crisis precedes adoption.", "expected_trace": "New warning", "counterfactual_observation": "No new warning", "timing": "During debate"},
        ],
        "evidence": [{"evidence_id": "e1", "candidate_id": "c1", "proposition": "The motion was adopted after debate.", "source_id": "s1", "span_id": "sp1", "exact_quote": quote, "exact_quote_sha256": digest(quote), "contextual_text": context, "contextual_text_sha256": digest(context), "locator": "page 4"}],
        "source_criticism": [
            {"source_id": source_id, "authorship": "Named clerk", "audience": "Committee members", "purpose": "Official minutes", "competence": "Present at meeting", "authenticity": "Hash-bound scan", "temporal_proximity": "Contemporaneous", "translation_provenance": "Original language", "genre": "minutes", "preservation": "Institutional archive", "incentive_to_misrepresent": "May regularize disorder"}
            for source_id in ("s1", "s2", "s3")
        ],
        "candidate_universe": [
            {"candidate_id": "c1", "source_id": "s1", "span_id": "sp1", "disposition": "admitted", "proposition": "Adoption followed debate", "exact_quote": quote, "disposition_reason": "Directly relevant sequence"},
            {"candidate_id": "c2", "source_id": "s2", "span_id": "sp2", "disposition": "rejected", "proposition": "Later recollection", "exact_quote": "I later remembered it.", "disposition_reason": "Outside frozen window"},
            {"candidate_id": "c3", "source_id": "s3", "span_id": "sp3", "disposition": "nondiagnostic", "proposition": "Meeting opened", "exact_quote": "The meeting opened.", "disposition_reason": "Relevant background but shared by rivals"},
        ],
        "search_protocol": {"queries": ["committee motion minutes"], "inclusion_rules": ["Within date window"], "exclusion_rules": ["Outside date window"], "stopping_rule": "Stop after all indexed minutes and named appendices are reviewed.", "candidate_universe_sha256": "0" * 64},
        "ancestry_graph": {
            "nodes": [
                {"node_id": "evidence:e1", "node_type": "evidence", "label": "Adoption sequence"},
                {"node_id": "span:sp1", "node_type": "span", "label": "Page 4 span"},
                {"node_id": "source:s1", "node_type": "source", "label": "Minutes"},
                {"node_id": "author:a1", "node_type": "author", "label": "Clerk"},
                {"node_id": "span:sp2", "node_type": "span", "label": "Page 8 span"},
                {"node_id": "source:s2", "node_type": "source", "label": "Recollection"},
                {"node_id": "author:a2", "node_type": "author", "label": "Participant"},
                {"node_id": "span:sp3", "node_type": "span", "label": "Page 1 span"},
                {"node_id": "source:s3", "node_type": "source", "label": "Opening record"},
                {"node_id": "author:a3", "node_type": "author", "label": "Secretary"},
            ],
            "edges": [
                {"from_node_id": "evidence:e1", "to_node_id": "span:sp1", "edge_type": "evidence_to_span"},
                {"from_node_id": "span:sp1", "to_node_id": "source:s1", "edge_type": "span_to_source"},
                {"from_node_id": "source:s1", "to_node_id": "author:a1", "edge_type": "source_to_author"},
                {"from_node_id": "span:sp2", "to_node_id": "source:s2", "edge_type": "span_to_source"},
                {"from_node_id": "source:s2", "to_node_id": "author:a2", "edge_type": "source_to_author"},
                {"from_node_id": "span:sp3", "to_node_id": "source:s3", "edge_type": "span_to_source"},
                {"from_node_id": "source:s3", "to_node_id": "author:a3", "edge_type": "source_to_author"},
            ],
        },
        "dependence_clusters": [{"cluster_id": "d1", "evidence_ids": ["e1"], "rationale": "Single admitted source", "joint_judgment_required": False}],
        "claim_limits": ["Synthetic contract control; no historical claim."],
        "packet_receipt_sha256": "3" * 64,
    }
    canonical = json.dumps(
        payload["candidate_universe"], sort_keys=True, separators=(",", ":")
    )
    payload["search_protocol"]["candidate_universe_sha256"] = digest(canonical)
    receipt_payload = {
        key: value for key, value in payload.items() if key != "packet_receipt_sha256"
    }
    payload["packet_receipt_sha256"] = digest(
        json.dumps(
            receipt_payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    return payload


def test_complete_blinded_packet_passes() -> None:
    packet = BlindedHistoricalReviewPacket.model_validate(complete_packet())
    assert packet.case_id == "control_case"


@pytest.mark.parametrize("surface", ["source_criticism", "candidate_universe", "ancestry_graph", "dependence_clusters"])
def test_missing_required_custody_fails(surface: str) -> None:
    payload = complete_packet()
    payload[surface] = []
    with pytest.raises(ValidationError):
        BlindedHistoricalReviewPacket.model_validate(payload)


def test_candidate_universe_must_retain_nondiagnostic_items() -> None:
    payload = complete_packet()
    payload["candidate_universe"][2]["disposition"] = "rejected"
    with pytest.raises(ValidationError, match="admitted, rejected, and nondiagnostic"):
        BlindedHistoricalReviewPacket.model_validate(payload)


def test_candidate_universe_hash_drift_fails() -> None:
    payload = complete_packet()
    payload["candidate_universe"][1]["disposition_reason"] = "Changed after freeze"
    with pytest.raises(ValidationError, match="candidate universe hash drift"):
        BlindedHistoricalReviewPacket.model_validate(payload)


def test_rejected_candidate_ancestry_cannot_be_hidden() -> None:
    payload = complete_packet()
    payload["ancestry_graph"]["edges"] = [
        edge
        for edge in payload["ancestry_graph"]["edges"]
        if not edge["from_node_id"].startswith("span:sp2")
    ]
    with pytest.raises(ValidationError, match="candidate span-to-source"):
        BlindedHistoricalReviewPacket.model_validate(payload)


def test_blinding_rejects_provider_or_system_judgment_fields() -> None:
    for forbidden in ("provider", "model", "system_judgment", "prior_reviewer_judgments"):
        payload = complete_packet()
        payload[forbidden] = "revealed"
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            BlindedHistoricalReviewPacket.model_validate(payload)


def test_context_must_contain_exact_anchor_and_match_hash() -> None:
    payload = complete_packet()
    payload["evidence"][0]["contextual_text"] = "Unrelated text."
    payload["evidence"][0]["contextual_text_sha256"] = digest("Unrelated text.")
    with pytest.raises(ValidationError, match="citation anchor must occur"):
        BlindedHistoricalReviewPacket.model_validate(payload)


def test_dependence_clusters_must_partition_admitted_evidence() -> None:
    payload = complete_packet()
    payload["dependence_clusters"][0]["evidence_ids"] = ["unknown"]
    with pytest.raises(ValidationError, match="partition admitted evidence"):
        BlindedHistoricalReviewPacket.model_validate(payload)


def test_packet_receipt_detects_otherwise_valid_mutation() -> None:
    payload = complete_packet()
    payload["claim_limits"].append("Mutated after receipt.")
    with pytest.raises(ValidationError, match="packet receipt drift"):
        BlindedHistoricalReviewPacket.model_validate(payload)
