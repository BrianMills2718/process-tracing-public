"""Tests for auditable professor-supplied corpus intake."""

from __future__ import annotations

import base64
import json
from io import BytesIO

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from pt.corpus_intake import (
    CorpusDocumentUpload,
    CorpusIntakeRequest,
    load_corpus_artifacts,
    persist_corpus,
)
from pt.source_packet import load_source_packet
from pt.trace_host import TraceHostStore, TraceRunRequest


def _upload(filename: str, content: bytes | str) -> CorpusDocumentUpload:
    raw = content.encode("utf-8") if isinstance(content, str) else content
    return CorpusDocumentUpload(
        filename=filename,
        content_base64=base64.b64encode(raw).decode("ascii"),
    )


def _text_pdf(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
    )
    content = DecodedStreamObject()
    content.set_data(
        f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    )
    page[NameObject("/Contents")] = writer._add_object(content)
    target = BytesIO()
    writer.write(target)
    return target.getvalue()


def test_multi_document_intake_builds_receipt_packet_and_path_free_projection(tmp_path):
    repeated = "Cabinet minutes record a disputed military order."
    request = CorpusIntakeRequest(
        case_name="Bounded constitutional crisis",
        research_question="Why did the constitutional transfer of power succeed?",
        inference_mode="exploratory_full_corpus",
        case_scope_confirmed=True,
        documents=[
            _upload("minutes.md", repeated),
            _upload("memo.pdf", _text_pdf("A later memorandum contests the order.")),
            _upload("copy.txt", repeated),
        ],
    )

    artifacts = persist_corpus(request, corpus_root=tmp_path / "corpora")
    response = artifacts.public_response().model_dump()

    assert response["admitted_source_count"] == 2
    assert response["excluded_duplicate_count"] == 1
    assert "path" not in json.dumps(response)
    assert artifacts.receipt.schema_version == "CorpusReceipt/v1"
    assert artifacts.receipt.documents[2].disposition == "excluded_exact_duplicate"
    assert artifacts.receipt.documents[2].duplicate_of_source_id == (
        artifacts.receipt.documents[0].source_id
    )
    assembled = artifacts.input_path.read_text(encoding="utf-8")
    assert assembled.count("[SOURCE source_") == 2
    assert "[PAGE 1]" in assembled
    assert "A later memorandum contests the order." in assembled
    packet = load_source_packet(artifacts.source_packet_path)
    assert packet.case_name == request.case_name
    assert len(packet.source_candidates) == 2
    assert all(source.text_markers for source in packet.source_candidates)
    assert all("Not assessed at intake" in source.reliability_note for source in packet.source_candidates)

    reloaded = load_corpus_artifacts(
        artifacts.receipt.corpus_id, corpus_root=tmp_path / "corpora"
    )
    assert reloaded.receipt == artifacts.receipt


def test_theory_first_freezes_pasted_material_and_binds_receipt_to_run(tmp_path):
    artifacts = persist_corpus(
        CorpusIntakeRequest(
            case_name="Bounded strike settlement",
            research_question="Why did the strike settlement endure?",
            inference_mode="theory_first",
            theory_material="H1: credible enforcement. H2: elite coordination.",
            case_scope_confirmed=True,
            documents=[_upload("settlement.txt", "The agreement created a joint council.")],
        ),
        corpus_root=tmp_path / "corpora",
    )
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(artifacts.input_path),
            source_packet_path=str(artifacts.source_packet_path),
            corpus_receipt_path=str(artifacts.receipt_path),
            theories_path=str(artifacts.theories_path),
            inference_design={"mode": "theory_first"},
            refine=False,
        )
    )

    assert run.corpus_receipt_path == str(artifacts.receipt_path.relative_to(tmp_path))
    run_dir = tmp_path / "runs" / run.run_id
    assert (run_dir / "corpus_receipt.json").is_file()
    copied = json.loads((run_dir / "corpus_receipt.json").read_text(encoding="utf-8"))
    assert copied["assembled_corpus_sha256"] == artifacts.receipt.assembled_corpus_sha256


def test_intake_rejects_unconfirmed_scope_missing_theory_and_image_only_pdf(tmp_path):
    with pytest.raises(ValueError, match="one bounded case"):
        persist_corpus(
            CorpusIntakeRequest(
                case_name="Unconfirmed case",
                research_question="Why did the declared outcome occur?",
                inference_mode="exploratory_full_corpus",
                case_scope_confirmed=False,
                documents=[_upload("source.txt", "Evidence")],
            ),
            corpus_root=tmp_path / "unconfirmed",
        )

    with pytest.raises(ValueError, match="pasted theory material"):
        persist_corpus(
            CorpusIntakeRequest(
                case_name="Theory-first case",
                research_question="Why did the declared outcome occur?",
                inference_mode="theory_first",
                case_scope_confirmed=True,
                documents=[_upload("source.txt", "Evidence")],
            ),
            corpus_root=tmp_path / "missing-theory",
        )

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    blank_pdf = BytesIO()
    writer.write(blank_pdf)
    with pytest.raises(ValueError, match="OCR is not supported"):
        persist_corpus(
            CorpusIntakeRequest(
                case_name="Scanned packet",
                research_question="Why did the declared outcome occur?",
                inference_mode="exploratory_full_corpus",
                case_scope_confirmed=True,
                documents=[_upload("scan.pdf", blank_pdf.getvalue())],
            ),
            corpus_root=tmp_path / "blank-pdf",
        )
    assert list((tmp_path / "blank-pdf").iterdir()) == []


def test_loading_fails_closed_when_assembled_corpus_changes(tmp_path):
    artifacts = persist_corpus(
        CorpusIntakeRequest(
            case_name="Tamper test",
            research_question="Why did the declared outcome occur?",
            inference_mode="exploratory_full_corpus",
            case_scope_confirmed=True,
            documents=[_upload("source.txt", "Evidence")],
        ),
        corpus_root=tmp_path / "corpora",
    )
    artifacts.input_path.write_text("changed", encoding="utf-8")

    with pytest.raises(ValueError, match="hash does not match"):
        load_corpus_artifacts(
            artifacts.receipt.corpus_id, corpus_root=tmp_path / "corpora"
        )
