from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.acquire_archival_validation_cases import (
    extract_html_element,
    normalize_text,
    verify_manifest,
)


def test_extract_html_element_selects_exact_document_and_normalizes() -> None:
    html = b"""
    <html><body><div id="other">ignore me</div>
    <div id="d23"><h2>Document 23</h2><p>First  sentence.</p>
    <p>Second <span>sentence</span>.</p><script>ignore()</script>
    <p>This deliberately extends the fixture beyond two hundred characters so
    the structural sanity guard accepts an authentic-looking bounded document body.
    It also checks nested inline elements and block separation without relying
    on the live Department of State website during unit tests.</p></div></body></html>
    """
    text = extract_html_element(html, "d23")
    assert "ignore me" not in text
    assert "ignore()" not in text
    assert "Document 23" in text
    assert "Second sentence." in text


def test_extract_html_element_fails_loud_for_missing_or_tiny_target() -> None:
    with pytest.raises(ValueError, match="yielded only"):
        extract_html_element(b'<div id="d23">tiny</div>', "d23")
    with pytest.raises(ValueError, match="yielded only"):
        extract_html_element(b'<div id="other">long enough perhaps</div>', "d23")


def test_normalize_text_is_stable() -> None:
    assert normalize_text(" A   B \n\n\n C\tD ") == "A B\n\nC D\n"


def test_verify_manifest_checks_hashes_markers_and_duplicates(tmp_path: Path) -> None:
    corpus = tmp_path / "case.txt"
    corpus.write_text("[SOURCE source_a]\nEvidence.\n", encoding="utf-8")
    digest = hashlib.sha256(corpus.read_bytes()).hexdigest()
    manifest_path = tmp_path / "manifest.json"
    manifest = {
        "corpora": [
            {
                "path": str(corpus),
                "sha256": digest,
                "source_markers": ["source_a"],
            }
        ]
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert verify_manifest(manifest_path) == manifest

    corpus.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="hash mismatch"):
        verify_manifest(manifest_path)


def test_verify_manifest_rejects_duplicate_source_markers(tmp_path: Path) -> None:
    corpus = tmp_path / "case.txt"
    corpus.write_text("[SOURCE a]\nOne\n[SOURCE a]\nTwo\n", encoding="utf-8")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "corpora": [
                    {
                        "path": str(corpus),
                        "sha256": hashlib.sha256(corpus.read_bytes()).hexdigest(),
                        "source_markers": ["a", "a"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate source marker"):
        verify_manifest(manifest_path)


def test_committed_corpora_match_frozen_contracts() -> None:
    manifest = verify_manifest(
        Path("input_text/archival_validation/plan031_acquisition_manifest.json")
    )
    assert manifest["preregistration_commit"] == (
        "4d132dcc948e8422026b1de1fba9d035c577f665"
    )
    assert manifest["bibliographic_amendment_commit"] == (
        "ebbc43723e2f40e8790c694a5e2572f01631183d"
    )
    assert [len(corpus["source_markers"]) for corpus in manifest["corpora"]] == [
        6,
        6,
        5,
    ]
