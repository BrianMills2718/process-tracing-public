#!/usr/bin/env python3
"""Acquire and assemble Plan 031's pre-registered archival corpora."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import requests
from pypdf import PdfReader


PREREGISTRATION_COMMIT = "4d132dcc948e8422026b1de1fba9d035c577f665"
BIBLIOGRAPHIC_AMENDMENT_COMMIT = "ebbc43723e2f40e8790c694a5e2572f01631183d"
USER_AGENT = "process-tracing-plan031-archival-acquisition/1.0"
FRUS_ROOT = "https://history.state.gov/historicaldocuments"
LOC_ROOT = "https://tile.loc.gov/storage-services/service/ll/llscd"

CMC_DOCUMENTS = (23, 31, 34, 36, 43, 45)
ISRAEL_NAMED_DOCUMENTS = (259, 269, 283)
ISRAEL_WINDOW_DOCUMENTS = tuple(
    number for number in range(254, 271) if number not in {259, 269}
)

FARRAND_SOURCES: dict[str, tuple[str, tuple[int, ...]]] = {
    "convention_farrand_v1_journal": (
        "farrand_v1.pdf",
        (539, 554, 555, 568, 569, 578, 587, 588, 593, 594, 595, 605, 606, 607, 619, 620, 628, 629),
    ),
    "convention_farrand_v1_madison": (
        "farrand_v1.pdf",
        tuple(
            list(range(540, 546))
            + list(range(556, 565))
            + list(range(570, 578))
            + list(range(579, 583))
            + list(range(589, 592))
            + list(range(596, 602))
            + list(range(608, 619))
            + list(range(621, 628))
            + list(range(630, 637))
        ),
    ),
    "convention_farrand_v1_yates": (
        "farrand_v1.pdf",
        (546, 547, 548, 549, 552, 553, 565),
    ),
    "convention_farrand_v2_journal": (
        "farrand_v2.pdf",
        (5, 17, 18, 25, 26, 27, 28),
    ),
    "convention_farrand_v2_madison": (
        "farrand_v2.pdf",
        tuple(list(range(6, 16)) + list(range(19, 25)) + list(range(29, 41))),
    ),
    "convention_farrand_v2_king": ("farrand_v2.pdf", (16,)),
}

CASE_CONTRACTS = {
    "cuban_missile_quarantine": {
        "packet": "docs/source_packets/CUBAN_MISSILE_QUARANTINE_SOURCE_PACKET.json",
        "theory": "input_text/theories/cuban_missile_quarantine_rivals.txt",
        "inference_design": "input_text/inference_designs/cuban_missile_quarantine_theory_first.json",
    },
    "federal_convention_representation": {
        "packet": "docs/source_packets/FEDERAL_CONVENTION_REPRESENTATION_SOURCE_PACKET.json",
        "theory": "input_text/theories/federal_convention_representation_rivals.txt",
        "inference_design": "input_text/inference_designs/federal_convention_representation_theory_first.json",
    },
    "truman_israel_recognition": {
        "packet": "docs/source_packets/TRUMAN_ISRAEL_RECOGNITION_SOURCE_PACKET.json",
        "theory": "input_text/theories/truman_israel_recognition_rivals.txt",
        "inference_design": "input_text/inference_designs/truman_israel_recognition_theory_first.json",
    },
}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def normalize_text(value: str) -> str:
    lines = [re.sub(r"[ \t\f\v]+", " ", line).strip() for line in value.splitlines()]
    compact: list[str] = []
    for line in lines:
        if line:
            compact.append(line)
        elif compact and compact[-1] != "":
            compact.append("")
    return "\n".join(compact).strip() + "\n"


class ElementTextParser(HTMLParser):
    """Extract human-readable text from one element selected by exact id."""

    BLOCK_TAGS = {"br", "div", "h1", "h2", "h3", "h4", "li", "p", "tr"}
    SKIP_TAGS = {"script", "style"}

    def __init__(self, target_id: str) -> None:
        super().__init__(convert_charrefs=True)
        self.target_id = target_id
        self.depth = 0
        self.skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_by_name = dict(attrs)
        if self.depth == 0 and attrs_by_name.get("id") == self.target_id:
            self.depth = 1
            return
        if self.depth:
            self.depth += 1
            if tag in self.SKIP_TAGS:
                self.skip_depth += 1
            elif not self.skip_depth and tag in self.BLOCK_TAGS:
                self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if not self.depth:
            return
        if tag in self.SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
        elif not self.skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")
        self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.depth and not self.skip_depth:
            self.parts.append(data)

    def text(self) -> str:
        result = normalize_text("".join(self.parts))
        if len(result) < 80:
            raise ValueError(f"element #{self.target_id} yielded only {len(result)} characters")
        return result


def extract_html_element(html: bytes, target_id: str) -> str:
    parser = ElementTextParser(target_id)
    parser.feed(html.decode("utf-8"))
    return parser.text()


def fetch(url: str, raw_path: Path) -> tuple[bytes, dict[str, Any]]:
    response = requests.get(url, timeout=120, headers={"User-Agent": USER_AGENT})
    response.raise_for_status()
    body = response.content
    if not body:
        raise ValueError(f"empty response from {url}")
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(body)
    return body, {
        "url": url,
        "raw_file": raw_path.name,
        "byte_count": len(body),
        "sha256": sha256_bytes(body),
        "content_type": response.headers.get("content-type"),
    }


def source_block(source_id: str, locator: str, body: str) -> str:
    return normalize_text(f"[SOURCE {source_id}]\nLocator: {locator}\n\n{body}")


def acquire_frus_document(
    volume: str,
    number: int,
    source_id: str,
    raw_root: Path,
) -> tuple[str, dict[str, Any]]:
    url = f"{FRUS_ROOT}/{volume}/d{number}"
    raw, record = fetch(url, raw_root / volume / f"d{number}.html")
    extracted = extract_html_element(raw, f"d{number}")
    block = source_block(source_id, url, extracted)
    record.update(
        {
            "source_id": source_id,
            "document_id": f"d{number}",
            "extracted_sha256": sha256_bytes(block.encode()),
            "extracted_characters": len(block),
        }
    )
    return block, record


def acquire_frus_introduction(raw_root: Path) -> tuple[str, dict[str, Any]]:
    volume = "frus1948v05p2"
    url = f"{FRUS_ROOT}/{volume}/introduction"
    raw, record = fetch(url, raw_root / volume / "introduction.html")
    block = source_block(
        "israel_frus_introduction", url, extract_html_element(raw, "introduction")
    )
    record.update(
        {
            "source_id": "israel_frus_introduction",
            "document_id": "introduction",
            "extracted_sha256": sha256_bytes(block.encode()),
            "extracted_characters": len(block),
        }
    )
    return block, record


def extract_pdf_pages(pdf_path: Path, page_numbers: tuple[int, ...]) -> str:
    reader = PdfReader(pdf_path)
    if not page_numbers or max(page_numbers) > len(reader.pages):
        raise ValueError(f"invalid page selection for {pdf_path}: {page_numbers}")
    sections: list[str] = []
    for page_number in page_numbers:
        page_text = normalize_text(reader.pages[page_number - 1].extract_text() or "")
        if len(page_text) < 80:
            raise ValueError(f"PDF page {page_number} in {pdf_path} yielded too little text")
        sections.append(f"[PDF PAGE {page_number}]\n{page_text}")
    return normalize_text("\n\n".join(sections))


def acquire_farrand(raw_root: Path) -> tuple[list[str], list[dict[str, Any]]]:
    urls = {
        "farrand_v1.pdf": f"{LOC_ROOT}/llfr001/llfr001.pdf",
        "farrand_v2.pdf": f"{LOC_ROOT}/llfr002/llfr002.pdf",
    }
    raw_records: dict[str, dict[str, Any]] = {}
    for filename, url in urls.items():
        _, raw_records[filename] = fetch(url, raw_root / "loc" / filename)

    blocks: list[str] = []
    records: list[dict[str, Any]] = []
    for source_id, (filename, pages) in FARRAND_SOURCES.items():
        raw_path = raw_root / "loc" / filename
        extracted = extract_pdf_pages(raw_path, pages)
        block = source_block(source_id, urls[filename], extracted)
        blocks.append(block)
        records.append(
            {
                "source_id": source_id,
                "url": urls[filename],
                "raw_file": filename,
                "raw_sha256": raw_records[filename]["sha256"],
                "page_numbers": list(pages),
                "extracted_sha256": sha256_bytes(block.encode()),
                "extracted_characters": len(block),
            }
        )
    return blocks, records


def write_corpus(path: Path, blocks: list[str]) -> dict[str, Any]:
    text = normalize_text("\n\n".join(blocks))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return {
        "path": str(path),
        "sha256": sha256_bytes(text.encode()),
        "characters": len(text),
        "source_markers": re.findall(r"\[SOURCE ([a-z0-9_]+)\]", text),
    }


def contract_records() -> dict[str, Any]:
    records: dict[str, Any] = {}
    for case_name, paths in CASE_CONTRACTS.items():
        case: dict[str, Any] = {}
        for role, configured_path in paths.items():
            path = Path(configured_path)
            body = path.read_bytes()
            case[role] = {"path": configured_path, "sha256": sha256_bytes(body)}
        packet = json.loads(Path(paths["packet"]).read_text(encoding="utf-8"))
        source_ids = [source.get("source_id") for source in packet["source_candidates"]]
        if not source_ids or any(not source_id for source_id in source_ids):
            raise ValueError(f"packet source ids must all be stable: {paths['packet']}")
        if len(source_ids) != len(set(source_ids)):
            raise ValueError(f"duplicate packet source id: {paths['packet']}")
        case["source_ids"] = source_ids
        records[case_name] = case
    return records


def verify_manifest(manifest_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    contracts = manifest.get("contracts")
    if contracts is not None:
        for case_name, case in contracts.items():
            for role in ("packet", "theory", "inference_design"):
                path = Path(case[role]["path"])
                if sha256_bytes(path.read_bytes()) != case[role]["sha256"]:
                    raise ValueError(f"contract hash mismatch: {path}")
    for corpus in manifest["corpora"]:
        path = Path(corpus["path"])
        body = path.read_bytes()
        if sha256_bytes(body) != corpus["sha256"]:
            raise ValueError(f"corpus hash mismatch: {path}")
        text = body.decode("utf-8")
        actual_markers = re.findall(r"\[SOURCE ([a-z0-9_]+)\]", text)
        if actual_markers != corpus["source_markers"]:
            raise ValueError(f"source marker mismatch: {path}")
        if len(actual_markers) != len(set(actual_markers)):
            raise ValueError(f"duplicate source marker: {path}")
        if contracts is not None:
            case_name = path.stem
            if actual_markers != contracts[case_name]["source_ids"]:
                raise ValueError(f"packet/corpus source mismatch: {path}")
    return manifest


def acquire(output_root: Path, raw_root: Path, manifest_path: Path) -> dict[str, Any]:
    contracts = contract_records()
    cmc_blocks: list[str] = []
    cmc_records: list[dict[str, Any]] = []
    for number in CMC_DOCUMENTS:
        block, record = acquire_frus_document(
            "frus1961-63v11", number, f"cmc_frus_d{number}", raw_root
        )
        cmc_blocks.append(block)
        cmc_records.append(record)

    convention_blocks, convention_records = acquire_farrand(raw_root)

    israel_blocks: list[str] = []
    israel_records: list[dict[str, Any]] = []
    block, record = acquire_frus_introduction(raw_root)
    israel_blocks.append(block)
    israel_records.append(record)
    for number in ISRAEL_NAMED_DOCUMENTS:
        block, record = acquire_frus_document(
            "frus1948v05p2", number, f"israel_frus_d{number}", raw_root
        )
        israel_blocks.append(block)
        israel_records.append(record)
    window_parts: list[str] = []
    window_records: list[dict[str, Any]] = []
    for number in ISRAEL_WINDOW_DOCUMENTS:
        block, record = acquire_frus_document(
            "frus1948v05p2", number, "israel_frus_d254_d270_window", raw_root
        )
        window_parts.append(block.replace("[SOURCE israel_frus_d254_d270_window]", f"[DOCUMENT d{number}]", 1))
        window_records.append(record)
    window_locator = f"{FRUS_ROOT}/frus1948v05p2/comp1?start=254"
    window_block = source_block(
        "israel_frus_d254_d270_window", window_locator, "\n\n".join(window_parts)
    )
    israel_blocks.append(window_block)
    israel_records.append(
        {
            "source_id": "israel_frus_d254_d270_window",
            "url": window_locator,
            "documents": window_records,
            "extracted_sha256": sha256_bytes(window_block.encode()),
            "extracted_characters": len(window_block),
        }
    )

    corpora = [
        write_corpus(output_root / "cuban_missile_quarantine.txt", cmc_blocks),
        write_corpus(output_root / "federal_convention_representation.txt", convention_blocks),
        write_corpus(output_root / "truman_israel_recognition.txt", israel_blocks),
    ]
    manifest = {
        "plan": 31,
        "acquired_at": datetime.now(timezone.utc).isoformat(),
        "extractor": "scripts/acquire_archival_validation_cases.py",
        "preregistration_commit": PREREGISTRATION_COMMIT,
        "bibliographic_amendment_commit": BIBLIOGRAPHIC_AMENDMENT_COMMIT,
        "contracts": contracts,
        "corpora": corpora,
        "sources": {
            "cuban_missile_quarantine": cmc_records,
            "federal_convention_representation": convention_records,
            "truman_israel_recognition": israel_records,
        },
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return verify_manifest(manifest_path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("input_text/archival_validation"),
    )
    parser.add_argument(
        "--raw-root",
        type=Path,
        default=Path.home() / "projects/data/process_tracing/source_acquisition/plan031/raw",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("input_text/archival_validation/plan031_acquisition_manifest.json"),
    )
    parser.add_argument("--verify-only", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest = verify_manifest(args.manifest) if args.verify_only else acquire(
        args.output_root, args.raw_root, args.manifest
    )
    for corpus in manifest["corpora"]:
        print(f"{corpus['path']}: {corpus['sha256']} ({corpus['characters']} chars)")


if __name__ == "__main__":
    main()
