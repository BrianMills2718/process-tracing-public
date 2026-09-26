"""Focused checks for the experimental cross-method challenge consumer."""

from __future__ import annotations

import json
import threading
import urllib.request
from copy import deepcopy
from http.server import ThreadingHTTPServer

import pytest

from pt.challenge_variation_view import (
    AnalyticChallenge,
    ChallengeViewError,
    DEFAULT_CHALLENGE_FIXTURE,
    SOURCE_CONTRACT_REVISION,
    load_challenge_variation_view,
)
from pt.workbench import make_handler


def test_consumer_preserves_common_challenge_without_method_flattening() -> None:
    comparison = load_challenge_variation_view()

    assert comparison.source_contract.revision == SOURCE_CONTRACT_REVISION
    assert comparison.source_contract.decision == "candidate_compatible"
    qc, pt = comparison.records
    assert qc.challenge.disposition == "qualifies"
    assert qc.challenge.target_kind == "analytic_category"
    assert qc.method_payload["comparison_type"] == "negative_case"
    assert qc.method_payload["change_type"] == "split"
    assert qc.method_payload["prior_category"] != qc.method_payload["revised_category"]
    assert qc.anchors[0].selected_text.startswith(
        "We're talking about tens of thousands of articles"
    )
    assert qc.anchors[0].selected_text != qc.anchors[0].context_text
    assert pt.challenge.disposition == "challenges"
    assert pt.challenge.target_kind == "causal_hypothesis"
    assert pt.method_payload["relative_likelihoods"]["h3"] > pt.method_payload[
        "relative_likelihoods"
    ]["h1"]
    assert set(comparison.shared_fields) == set(AnalyticChallenge.model_fields)
    common = set(qc.challenge.model_dump())
    assert common.isdisjoint(qc.method_specific_fields)
    assert common.isdisjoint(pt.method_specific_fields)


def test_consumer_refuses_cross_method_semantic_flattening(tmp_path) -> None:
    raw = json.loads(DEFAULT_CHALLENGE_FIXTURE.read_text(encoding="utf-8"))
    corrupted = deepcopy(raw)
    corrupted["records"][1]["challenge"]["challenge_kind"] = (
        "negative_or_deviant_case"
    )
    corrupted["records"][1]["challenge"]["disposition"] = "qualifies"
    path = tmp_path / "corrupted.json"
    path.write_text(json.dumps(corrupted), encoding="utf-8")

    with pytest.raises(ChallengeViewError, match="method_semantics_mismatch"):
        load_challenge_variation_view(path)


def test_consumer_refuses_wrong_challenge_anchor(tmp_path) -> None:
    raw = json.loads(DEFAULT_CHALLENGE_FIXTURE.read_text(encoding="utf-8"))
    corrupted = deepcopy(raw)
    corrupted["records"][0]["challenge"]["evidence_anchor_ids"] = [
        "wrong-anchor"
    ]
    path = tmp_path / "corrupted.json"
    path.write_text(json.dumps(corrupted), encoding="utf-8")

    with pytest.raises(ChallengeViewError, match="challenge_anchor_mismatch"):
        load_challenge_variation_view(path)


def test_consumer_refuses_target_outside_hash_pinned_artifact(tmp_path) -> None:
    raw = json.loads(DEFAULT_CHALLENGE_FIXTURE.read_text(encoding="utf-8"))
    corrupted = deepcopy(raw)
    corrupted["records"][0]["challenge"]["target_ref"] = (
        "unbound-analysis.json#/proposal/categories/5"
    )
    path = tmp_path / "corrupted.json"
    path.write_text(json.dumps(corrupted), encoding="utf-8")

    with pytest.raises(ChallengeViewError, match="target_binding_mismatch"):
        load_challenge_variation_view(path)


def test_workbench_exposes_challenge_api_and_researcher_view(tmp_path) -> None:
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), make_handler(run_root=tmp_path / "runs")
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urllib.request.urlopen(
            f"{base_url}/api/analytic-challenges", timeout=5
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        assert payload["comparison"]["capability_ref"] == "challenge.variation"
        assert [
            item["challenge"]["disposition"]
            for item in payload["comparison"]["records"]
        ] == ["qualifies", "challenges"]

        with urllib.request.urlopen(
            f"{base_url}/?page=analytic-challenges", timeout=5
        ) as response:
            html = response.read().decode("utf-8")
        assert "One challenge shape, two methodological consequences" in html
        assert "/api/analytic-challenges" in html
        assert "openAnalyticChallengeView" in html
        assert "Comparative likelihoods are not a shared challenge-strength score" in html
        assert "Before · category" in html
        assert "Synthetic canary" in html
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
