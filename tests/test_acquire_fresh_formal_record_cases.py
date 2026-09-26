from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "acquire_fresh_formal_record_cases.py"
SPEC = importlib.util.spec_from_file_location("plan036_acquisition", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_verify_preregistration_binds_canonical_contracts() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    result = MODULE.verify_preregistration(repo_root)
    assert result["preregistration_commit"] == MODULE.PREREGISTRATION_COMMIT
    assert result["canonical_remote"] == "origin/master"
    assert set(result["contracts"]) == set(MODULE.CONTRACT_PATHS)


def test_select_senate_pages_uses_date_chamber_and_measure() -> None:
    pages = [
        "11188 CONGRESSIONAL RECORD — SENATE May 21\nS. 1564 was considered.",
        "11189 CONGRESSIONAL RECORD — HOUSE May 21\nS. 1564 was mentioned.",
        "CONGRESSIONAL RECORD — SENATE 11190\nDebate on S.1564 continued.",
    ]
    text, selected = MODULE.select_senate_pages(pages, target_date="May 21")
    assert selected == [1, 3]
    assert "BOUND PDF PAGE 1" in text
    assert "HOUSE" not in text


def test_select_senate_pages_rejects_wrong_measure() -> None:
    with pytest.raises(ValueError, match="do not mention S. 1564"):
        MODULE.select_senate_pages(
            ["CONGRESSIONAL RECORD — SENATE May 25\nUnrelated business."],
            target_date="May 25",
        )


def test_source_inventory_matches_frozen_packet_markers() -> None:
    configured = {
        *(source_id for source_id, _ in MODULE.FOMC_SOURCES),
        *(source_id for source_id, _, _ in MODULE.SENATE_FLOOR_SOURCES),
        "senate_89th_cloture_record",
        *(source_id for source_id, _ in MODULE.UNSC_PDF_SOURCES),
        "unsc_resolution_1973_vote",
    }
    packet_paths = [
        "FOMC_OCTOBER_1982_SOURCE_PACKET.json",
        "SENATE_VOTING_RIGHTS_CLOTURE_SOURCE_PACKET.json",
        "UNSC_RESOLUTION_1973_SOURCE_PACKET.json",
    ]
    declared: set[str] = set()
    for name in packet_paths:
        payload = __import__("json").loads(
            (Path(__file__).resolve().parents[1] / "docs" / "source_packets" / name).read_text()
        )
        declared.update(source["source_id"] for source in payload["source_candidates"])
    assert configured == declared


def test_acquire_rejects_existing_output_before_download(tmp_path: Path) -> None:
    output_root = tmp_path / "output"
    output_root.mkdir()
    with pytest.raises(FileExistsError, match="immutable output root"):
        MODULE.acquire(Path(__file__).resolve().parents[1], output_root, tmp_path / "raw")


def test_acquire_rejects_unexpected_retained_raw_file(tmp_path: Path) -> None:
    raw_root = tmp_path / "raw"
    raw_root.mkdir()
    (raw_root / "unregistered.pdf").write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="unexpected retained raw files"):
        MODULE.acquire(Path(__file__).resolve().parents[1], tmp_path / "output", raw_root)


def test_acquisition_runner_has_no_llm_import_or_call() -> None:
    tree = ast.parse(SCRIPT.read_text())
    imported = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }
    assert not any(name.startswith(("llm_client", "pt.llm")) for name in imported)
    assert "call_llm" not in SCRIPT.read_text()


def test_retained_plan036_manifest_replays_exact_corpora() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    manifest = json.loads(
        (repo_root / "input_text/archival_validation/plan036/plan036_acquisition_manifest.json").read_text()
    )
    assert manifest["semantic_model_calls"] == 0
    assert manifest["custody"]["preregistration_commit"] == MODULE.PREREGISTRATION_COMMIT
    assert set(manifest["corpora"]) == {
        "fomc_october_1982",
        "senate_voting_rights_cloture",
        "unsc_resolution_1973",
    }
    for corpus in manifest["corpora"].values():
        body = (repo_root / corpus["path"]).read_bytes()
        assert hashlib.sha256(body).hexdigest() == corpus["sha256"]
        markers = [
            line for line in body.decode().splitlines() if line.startswith("[SOURCE ")
        ]
        assert markers == corpus["source_markers"]
        assert len(markers) == len(set(markers))
