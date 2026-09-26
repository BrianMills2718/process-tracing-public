"""CLI smoke tests for source-packet wiring.

mock-ok: These tests replace the expensive LLM pipeline with a fake return
object and verify CLI argument plumbing plus JSON persistence.
"""

from __future__ import annotations

import json
import os
import sys
from hashlib import sha256

import pytest

from pt.cli import main
from pt.schemas import InferenceDesign, LLMClientRuntimeBinding
from pt.source_packet import (
    QualitativeHandoffError,
    SourceCandidate,
    SourcePacket,
    load_qualitative_handoff,
)


class _FakeResult:
    """Minimal result object used by the CLI JSON writer."""

    def __init__(self, source_packet_path: str) -> None:
        self.source_packet_path = source_packet_path

    def model_dump(self) -> dict[str, object]:
        return {
            "ok": True,
            "source_packet_path": self.source_packet_path,
        }


def _packet() -> SourcePacket:
    return SourcePacket(
        case_name="18 Brumaire",
        research_question="Why did Brumaire produce the Consulate?",
        focal_window="1799-11",
        outcome="Creation of the Consulate",
        source_candidates=[
            SourceCandidate(
                title="Official proclamation",
                source_group="official public justification",
                source_kind="primary proclamation",
                date_coverage="1799-11",
                locator="https://example.test/proclamation",
                provenance_note="Official post-coup source.",
                reliability_note="Justificatory and public-facing.",
                expected_observability="Public legitimacy claims.",
                relevance_to_question="Tests post-coup legitimation.",
            )
        ],
    )


def _qualitative_handoff() -> dict[str, object]:
    quote = "CHAIR: I prefer to hold the rate while we assess the disruption."
    anchor_id = "anchor:finding:0"
    return {
        "package_type": "qualitative_coding.process_tracing_handoff",
        "schema_version": 1,
        "project_id": "qc-project-1",
        "project_name": "FOMC September 2008",
        "corpus_scope": {"phenomenon": "FOMC policy reasoning"},
        "documents": [
            {
                "doc_id": "doc-1",
                "name": "transcript.pdf",
                "char_count": 1000,
                "content_sha256": "a" * 64,
            }
        ],
        "analytic_claims": [
            {
                "id": "claim-finding",
                "claim_text": "Participants preferred to hold while uncertainty remained high.",
                "origin_object_type": "synthesis_key_finding",
                "source_stage": "synthesis",
                "support_status": "supported",
                "supporting_anchor_ids": [anchor_id],
                "scope": {"code_ids": ["HOLD", "UNCERTAINTY"], "corpus_level": True},
            },
            {
                "id": "claim-recommendation",
                "claim_text": "The committee should communicate more clearly.",
                "origin_object_type": "synthesis_recommendation",
                "source_stage": "synthesis",
                "support_status": "supported",
                "supporting_anchor_ids": [anchor_id],
                "scope": {"code_ids": ["COMMUNICATION"], "corpus_level": True},
            },
        ],
        "anchors": [
            {
                "anchor_id": anchor_id,
                "doc_id": "doc-1",
                "quote_hash": sha256(quote.encode("utf-8")).hexdigest(),
                "quote_text": quote,
            }
        ],
        "caveats": ["Qualitative findings are not causal proof."],
        "provenance": {
            "producer": "qualitative_coding.process_tracing_handoff",
            "project_state_sha256": "b" * 64,
        },
    }


def test_qualitative_handoff_compiles_only_anchored_findings(tmp_path):
    handoff_path = tmp_path / "handoff.json"
    handoff_path.write_text(json.dumps(_qualitative_handoff()), encoding="utf-8")

    receipt = load_qualitative_handoff(handoff_path)

    assert receipt.theory_evidence_relationship == "same_case_reuse"
    assert receipt.selected_claim_ids == ["claim-finding"]
    assert receipt.selected_anchor_ids == ["anchor:finding:0"]
    assert receipt.excluded_claim_count == 1
    assert "SAME-CASE EVIDENCE" in receipt.compiled_material
    assert "claim-finding" in receipt.compiled_material
    assert "claim-recommendation" not in receipt.compiled_material


def test_qualitative_handoff_rejects_mutated_anchor_text(tmp_path):
    payload = _qualitative_handoff()
    payload["anchors"][0]["quote_text"] = "mutated"
    handoff_path = tmp_path / "handoff.json"
    handoff_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(QualitativeHandoffError, match="quote hash"):
        load_qualitative_handoff(handoff_path)


def test_cli_passes_qualitative_handoff_as_same_case_context(monkeypatch, tmp_path):
    captured: dict[str, object] = {}
    input_path = tmp_path / "input.txt"
    handoff_path = tmp_path / "handoff.json"
    output_dir = tmp_path / "out"
    input_path.write_text(" ".join(["substantive"] * 400), encoding="utf-8")
    handoff_path.write_text(json.dumps(_qualitative_handoff()), encoding="utf-8")

    def fake_run_pipeline(text: str, **kwargs):
        captured["text"] = text
        captured["kwargs"] = kwargs
        return _FakeResult(str(kwargs["source_packet_path"]))

    monkeypatch.setattr("pt.pipeline.run_pipeline", fake_run_pipeline)
    runtime_binding = LLMClientRuntimeBinding(
        package="llm_client",
        expected_revision="a" * 40,
        actual_revision="a" * 40,
        imported_file="/tmp/llm_client/__init__.py",
        git_root="/tmp/llm_client",
        tracked_worktree_clean=True,
        manifest_path="/tmp/runtime.json",
        manifest_sha256="b" * 64,
    )
    monkeypatch.setattr(
        "pt.runtime_binding.validate_llm_client_runtime",
        lambda: runtime_binding,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pt",
            str(input_path),
            "--qualitative-handoff",
            str(handoff_path),
            "--research-question",
            "Why did the committee hold the policy rate?",
            "--output-dir",
            str(output_dir),
            "--reasoning-effort",
            "low",
            "--model-justification",
            "Test the typed same-case qualitative handoff intake.",
            "--json-only",
        ],
    )

    main()

    kwargs = captured["kwargs"]
    assert "SAME-CASE EVIDENCE" in kwargs["theories"]
    assert kwargs["research_question"] == "Why did the committee hold the policy rate?"
    assert kwargs["inference_design"] == InferenceDesign(
        mode="exploratory_full_corpus",
        theory_evidence_relationship="same_case_reuse",
        rationale=(
            "Anchored qualitative findings were produced from the same corpus and "
            "are admitted only as exploratory hypothesis context."
        ),
    )
    receipt = json.loads(
        (output_dir / "qualitative_handoff_receipt.json").read_text(encoding="utf-8")
    )
    assert receipt["theory_evidence_relationship"] == "same_case_reuse"
    assert receipt["selected_claim_ids"] == ["claim-finding"]
    assert (output_dir / "qualitative_handoff_context.txt").is_file()


@pytest.mark.plans(3)
def test_cli_passes_source_packet_to_pipeline(monkeypatch, tmp_path):
    captured: dict[str, object] = {}
    input_path = tmp_path / "input.txt"
    packet_path = tmp_path / "packet.json"
    output_dir = tmp_path / "out"
    design_path = tmp_path / "inference_design.json"
    input_path.write_text(" ".join(["substantive"] * 400), encoding="utf-8")
    packet_path.write_text(json.dumps(_packet().model_dump()), encoding="utf-8")
    design_path.write_text(
        InferenceDesign(
            mode="theory_first",
            rationale="Pre-specified theory test.",
        ).model_dump_json(),
        encoding="utf-8",
    )

    def fake_run_pipeline(text: str, **kwargs):
        captured["text"] = text
        captured["kwargs"] = kwargs
        return _FakeResult(str(kwargs["source_packet_path"]))

    monkeypatch.setattr("pt.pipeline.run_pipeline", fake_run_pipeline)
    runtime_binding = LLMClientRuntimeBinding(
        package="llm_client",
        expected_revision="a" * 40,
        actual_revision="a" * 40,
        imported_file="/tmp/llm_client/__init__.py",
        git_root="/tmp/llm_client",
        tracked_worktree_clean=True,
        manifest_path="/tmp/runtime.json",
        manifest_sha256="b" * 64,
    )
    monkeypatch.setattr(
        "pt.runtime_binding.validate_llm_client_runtime",
        lambda: runtime_binding,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pt",
            str(input_path),
            "--source-packet",
            str(packet_path),
            "--inference-design",
            str(design_path),
            "--output-dir",
            str(output_dir),
            "--trace-id",
            "plan008-cli-test",
            "--partition-repair-model",
            "independent-repair-model",
            "--extraction-model",
            "bounded-extraction-model",
            "--grounding-repair-model",
            "exact-quote-repair-model",
            "--prediction-audit-model",
            "independent-semantic-model",
            "--prediction-audit-attempts",
            "1",
            "--reasoning-effort",
            "high",
            "--model-justification",
            "Use reviewed analyst and audit routes for this process trace.",
            "--llm-timeout",
            "45",
            "--json-only",
        ],
    )

    main()

    kwargs = captured["kwargs"]
    assert isinstance(kwargs["source_packet"], SourcePacket)
    assert kwargs["source_packet"].research_question == "Why did Brumaire produce the Consulate?"
    assert kwargs["source_packet_path"] == str(packet_path)
    assert kwargs["trace_id"] == "plan008-cli-test"
    assert kwargs["partition_repair_model"] == "independent-repair-model"
    assert kwargs["extraction_model"] == "bounded-extraction-model"
    assert kwargs["grounding_repair_model"] == "exact-quote-repair-model"
    assert kwargs["prediction_audit_model"] == "independent-semantic-model"
    assert kwargs["prediction_audit_attempts"] == 1
    assert kwargs["reasoning_effort"] == "high"
    assert (
        kwargs["model_justification"]
        == "Use reviewed analyst and audit routes for this process trace."
    )
    assert kwargs["llm_client_runtime"] == runtime_binding
    assert kwargs["llm_timeout"] == 45
    assert os.environ["LLM_CLIENT_TIMEOUT_POLICY"] == "allow"
    assert kwargs["inference_design"] == InferenceDesign(
        mode="theory_first",
        rationale="Pre-specified theory test.",
    )
    assert json.loads((output_dir / "result.json").read_text(encoding="utf-8")) == {
        "ok": True,
        "source_packet_path": str(packet_path),
    }
