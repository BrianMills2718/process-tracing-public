"""Focused checks for the experimental cross-method anchor consumer."""

from __future__ import annotations

import json
import threading
import urllib.request
from copy import deepcopy
from http.server import ThreadingHTTPServer

import pytest

from pt.evidence_anchor_view import (
    AnchorViewError,
    DEFAULT_EVIDENCE_ANCHOR_FIXTURE,
    EvidenceAnchor,
    SOURCE_CONTRACT_REVISION,
    load_evidence_anchor_view,
)
from pt.workbench import make_handler


def test_consumer_preserves_shared_anchor_identity_without_method_flattening() -> None:
    comparison = load_evidence_anchor_view()

    assert comparison.source_contract.revision == SOURCE_CONTRACT_REVISION
    assert comparison.source_contract.decision == "candidate_compatible"
    assert [(record.method_id, len(record.anchors)) for record in comparison.records] == [
        ("grounded_theory", 4),
        ("process_tracing", 1),
    ]
    assert set(comparison.shared_fields) == set(EvidenceAnchor.model_fields)
    assert set(comparison.records[0].method_specific_fields) == {
        "incident_index",
        "open_code",
        "meaning",
    }
    assert set(comparison.records[1].method_specific_fields) == {
        "evidence_id",
        "case_id",
        "evidence_type",
        "source_genre",
        "temporal_context",
        "trace_production_relevance",
    }
    assert {anchor.selection_match for anchor in comparison.records[0].anchors} == {
        "exact"
    }
    assert comparison.records[1].anchors[0].selection_match == "whitespace_normalized"
    common_anchor = comparison.records[0].anchors[0].model_dump()
    assert set(common_anchor).isdisjoint(comparison.records[0].method_specific_fields)
    assert set(common_anchor).isdisjoint(comparison.records[1].method_specific_fields)


def test_consumer_refuses_corrupted_source_text_hash(tmp_path) -> None:
    raw = json.loads(DEFAULT_EVIDENCE_ANCHOR_FIXTURE.read_text(encoding="utf-8"))
    corrupted = deepcopy(raw)
    corrupted["records"][0]["anchors"][0]["context_text_sha256"] = "0" * 64
    path = tmp_path / "corrupted.json"
    path.write_text(json.dumps(corrupted), encoding="utf-8")

    with pytest.raises(AnchorViewError, match="context_hash_mismatch"):
        load_evidence_anchor_view(path)


def test_workbench_exposes_anchor_api_and_researcher_view(tmp_path) -> None:
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), make_handler(run_root=tmp_path / "runs")
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urllib.request.urlopen(f"{base_url}/api/evidence-anchors", timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        assert payload["comparison"]["capability_ref"] == "evidence.anchor"
        assert sum(
            len(record["anchors"]) for record in payload["comparison"]["records"]
        ) == 5

        with urllib.request.urlopen(
            f"{base_url}/?page=evidence-anchors", timeout=5
        ) as response:
            html = response.read().decode("utf-8")
        assert "One source anchor, two methodological uses" in html
        assert "Evidence-anchor contract" in html
        assert "/api/evidence-anchors" in html
        assert "openEvidenceAnchorView" in html
        assert "no shared evidence score" in html
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
