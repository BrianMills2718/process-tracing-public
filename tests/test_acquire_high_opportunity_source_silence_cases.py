from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "acquire_high_opportunity_source_silence_cases.py"
)
SPEC = importlib.util.spec_from_file_location("plan034_acquisition", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_select_congressional_pages_uses_date_and_senate_header() -> None:
    pages = [
        "11249 CONGRESSIONAL RECORD — SENATE May 26\nH.R. 7152 was considered.",
        "11250 CONGRESSIONAL RECORD — HOUSE May 26\nH.R. 7152 was considered.",
        "1964 CONGRESSIONAL RECORD — SENATE 11251\nH.R. 7152 was considered.",
        "11252 CONGRESSIONAL RECORD — SENATE May 26\nAmendment to H.R.7152.",
    ]

    text, selected = MODULE.select_congressional_pages(pages, target_date="May 26")

    assert selected == [1, 3, 4]
    assert "BOUND PDF PAGE 1" in text
    assert "BOUND PDF PAGE 3" in text
    assert "BOUND PDF PAGE 4" in text
    assert "HOUSE" not in text


def test_select_congressional_pages_fails_without_measure_marker() -> None:
    pages = ["11249 CONGRESSIONAL RECORD — SENATE May 26\nUnrelated business."]

    with pytest.raises(ValueError, match="do not mention H.R. 7152"):
        MODULE.select_congressional_pages(pages, target_date="May 26")


def test_source_block_normalizes_and_rejects_tiny_text() -> None:
    body = "Formal motion and recorded vote. " * 5
    block = MODULE.source_block("source_one", "https://example.test/one", body)
    assert block.startswith("[SOURCE source_one]\nLocator: https://example.test/one")
    with pytest.raises(ValueError, match="yielded only"):
        MODULE.source_block("tiny", "https://example.test/tiny", "short")


def test_write_corpus_rejects_duplicate_markers(tmp_path: Path) -> None:
    block = MODULE.source_block("same", "https://example.test", "formal record " * 10)
    with pytest.raises(ValueError, match="duplicate source marker"):
        MODULE.write_corpus(tmp_path / "corpus.txt", [block, block])


def test_verify_preregistration_binds_current_contracts() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    result = MODULE.verify_preregistration(repo_root)
    assert result["preregistration_commit"] == MODULE.PREREGISTRATION_COMMIT
    assert result["canonical_binding_commit"] == MODULE.CANONICAL_BINDING_COMMIT
    assert len(result["contracts"]) == len(MODULE.CONTRACT_PATHS)
    assert result["work_graph"]["path"].startswith("docs/plans/34_")


def test_acquire_fails_before_fetch_when_output_exists(tmp_path: Path) -> None:
    output_root = tmp_path / "output"
    output_root.mkdir()
    with pytest.raises(FileExistsError, match="immutable output root"):
        MODULE.acquire(Path(__file__).resolve().parents[1], output_root, tmp_path / "raw")


def test_fetch_retries_transport_failure_before_writing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    class FakeResponse:
        url = "https://example.test/resolved"
        headers = {"content-type": "application/pdf"}

        def raise_for_status(self) -> None:
            return None

        def close(self) -> None:
            return None

        def iter_content(self, chunk_size: int) -> list[bytes]:
            return [b"official bytes"]

    calls = 0

    def fake_get(*args: object, **kwargs: object) -> FakeResponse:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise MODULE.requests.ConnectionError("cut short")
        return FakeResponse()

    monkeypatch.setattr(MODULE.requests, "get", fake_get)
    monkeypatch.setattr(MODULE.time, "sleep", lambda _: None)
    body, record = MODULE.fetch("https://example.test/file", tmp_path / "file.pdf")

    assert body == b"official bytes"
    assert calls == 2
    assert len(record["transport_failures_before_success"]) == 1
    assert (tmp_path / "file.pdf").read_bytes() == body


def test_fetch_does_not_compare_compressed_length_to_decoded_body(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    class FakeResponse:
        url = "https://example.test/resolved"
        headers = {
            "content-type": "text/html",
            "content-encoding": "gzip",
            "content-length": "7",
        }

        def raise_for_status(self) -> None:
            return None

        def close(self) -> None:
            return None

        def iter_content(self, chunk_size: int) -> list[bytes]:
            return [b"fully decoded response body"]

    monkeypatch.setattr(MODULE.requests, "get", lambda *args, **kwargs: FakeResponse())
    body, record = MODULE.fetch("https://example.test/file", tmp_path / "file.html")

    assert body == b"fully decoded response body"
    assert record["content_encoding"] == "gzip"
    assert record["declared_content_length"] == "7"
    assert record["content_length_checked"] is False
