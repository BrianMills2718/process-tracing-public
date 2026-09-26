#!/usr/bin/env python3
"""Acquire Plan 034's preregistered high-opportunity formal records."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import re
import subprocess
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from typing import Any, Iterable

import requests
from pypdf import PdfReader

from pt import preregistration


PREREGISTRATION_COMMIT = "ce08189f8f9bc47c52b353efe1acca537d0c806c"
CANONICAL_BINDING_COMMIT = "064d1e2db3e2ac2e1a75f94dfe43560b9e91c6cf"
USER_AGENT = "process-tracing-plan034-formal-record-acquisition/1.0"
GRAPH_PATH = "docs/plans/34_high_opportunity_held_out_source_silence_cases.work-graph.json"
PREREGISTERED_GRAPH_PATH = (
    "docs/plans/034_high_opportunity_held_out_source_silence_cases.work-graph.json"
)

CONTRACT_PATHS = (
    "docs/plans/034_high_opportunity_held_out_source_silence_cases.md",
    "docs/source_packets/FOMC_OCTOBER_1979_SOURCE_PACKET.json",
    "docs/source_packets/SENATE_CIVIL_RIGHTS_CLOTURE_SOURCE_PACKET.json",
    "docs/source_packets/UNSC_RESOLUTION_678_SOURCE_PACKET.json",
    "input_text/theories/fomc_october_1979_rivals.txt",
    "input_text/theories/senate_civil_rights_cloture_rivals.txt",
    "input_text/theories/unsc_resolution_678_rivals.txt",
    "input_text/inference_designs/fomc_october_1979_theory_first.json",
    "input_text/inference_designs/senate_civil_rights_cloture_theory_first.json",
    "input_text/inference_designs/unsc_resolution_678_theory_first.json",
)

FOMC_SOURCES = (
    (
        "fomc_19791005_conference_call_transcript",
        "https://www.federalreserve.gov/monetarypolicy/files/FOMC19791005confcall.pdf",
    ),
    (
        "fomc_19791006_meeting_transcript",
        "https://www.federalreserve.gov/monetarypolicy/files/FOMC19791006meeting.pdf",
    ),
    (
        "fomc_19791006_minutes_of_actions",
        "https://www.federalreserve.gov/monetarypolicy/files/fomcmoa19791006.pdf",
    ),
    (
        "fomc_19791006_policy_record",
        "https://www.federalreserve.gov/monetarypolicy/files/fomcropa19791006.pdf",
    ),
)

UNSC_SOURCES = (
    (
        "unsc_2963_verbatim_record",
        "https://digitallibrary.un.org/record/105331/files/S_PV.2963-EN.pdf",
    ),
    (
        "unsc_draft_21969",
        "https://digitallibrary.un.org/record/103521/files/S_21969-EN.pdf",
    ),
    (
        "unsc_resolution_678",
        "https://digitallibrary.un.org/record/102245/files/S_RES_678(1990)-EN.pdf",
    ),
)

SENATE_PARTS = (
    (
        "may_26",
        "May 26",
        "https://www.govinfo.gov/content/pkg/GPO-CRECB-1964-pt9/pdf/"
        "GPO-CRECB-1964-pt9-6-1.pdf",
    ),
    (
        "june_10",
        "June 10",
        "https://www.govinfo.gov/content/pkg/GPO-CRECB-1964-pt10/pdf/"
        "GPO-CRECB-1964-pt10-6-2.pdf",
    ),
)

SENATE_CLOTURE_PAGE = (
    "https://www.senate.gov/artandhistory/history/common/image/"
    "CivilRights_cloturemotion.htm"
)
SENATE_CLOTURE_PDF = (
    "https://www.senate.gov/artandhistory/history/resources/pdf/"
    "CivilRights1964_ClotureMotion.pdf"
)
SENATE_CLOTURE_TABLE = "https://www.senate.gov/legislative/cloture/88.htm"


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


def source_block(source_id: str, locator: str, body: str) -> str:
    normalized = normalize_text(body)
    if len(normalized) < 80:
        raise ValueError(f"source {source_id} yielded only {len(normalized)} characters")
    return normalize_text(f"[SOURCE {source_id}]\nLocator: {locator}\n\n{normalized}")


class ElementTextParser(HTMLParser):
    """Extract visible text from the first element with one exact id."""

    BLOCK_TAGS = {"br", "div", "h1", "h2", "h3", "li", "p", "section", "td", "th", "tr"}
    SKIP_TAGS = {"script", "style", "noscript"}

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
        if not self.depth:
            return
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
        return normalize_text("".join(self.parts))


def extract_html_element(html: bytes, target_id: str) -> str:
    parser = ElementTextParser(target_id)
    parser.feed(html.decode("utf-8"))
    text = parser.text()
    if len(text) < 80:
        raise ValueError(f"element #{target_id} yielded only {len(text)} characters")
    return text


def git_bytes(repo_root: Path, revision: str, path: str) -> bytes:
    result = subprocess.run(
        ["git", "show", f"{revision}:{path}"],
        cwd=repo_root,
        check=False,
        capture_output=True,
    )
    if result.returncode:
        raise ValueError(
            f"cannot read {path} at {revision}: {result.stderr.decode(errors='replace')}"
        )
    return result.stdout


def verify_preregistration(repo_root: Path) -> dict[str, Any]:
    if not (repo_root / ".git").exists() and not (repo_root / ".git").is_file():
        raise ValueError(f"not a Git checkout: {repo_root}")
    contracts: dict[str, dict[str, str]] = {}
    for relative in CONTRACT_PATHS:
        frozen = git_bytes(repo_root, PREREGISTRATION_COMMIT, relative)
        current_path = repo_root / relative
        if not current_path.is_file():
            raise ValueError(f"missing current preregistered contract: {relative}")
        current = current_path.read_bytes()
        # A plan document carries lifecycle bookkeeping - status, checklist
        # boxes, a readout added once the work lands - so it is compared by
        # preregistered section. Every other contract stays byte-exact.
        if preregistration.is_plan_document(relative):
            preregistration.assert_plan_document_preregistered(
                frozen.decode("utf-8"),
                current.decode("utf-8"),
                relative_path=relative,
            )
        elif preregistration.is_work_graph(relative):
            preregistration.assert_work_graph_preregistered(
                frozen, current, relative_path=relative
            )
        elif current != frozen:
            raise ValueError(f"preregistered contract drift: {relative}")
        contracts[relative] = {
            "sha256": sha256_bytes(current),
            "preregistration_sha256": sha256_bytes(frozen),
        }
    prereg_graph = git_bytes(
        repo_root, PREREGISTRATION_COMMIT, PREREGISTERED_GRAPH_PATH
    )
    current_graph = (repo_root / GRAPH_PATH).read_bytes()
    # The work graph records both the promise - unit scope, dependencies,
    # acceptance criteria - and how far execution has got. Only the latter may
    # move; anything else is drift.
    preregistration.assert_work_graph_preregistered(
        prereg_graph, current_graph, relative_path=GRAPH_PATH
    )
    return {
        "preregistration_commit": PREREGISTRATION_COMMIT,
        "canonical_binding_commit": CANONICAL_BINDING_COMMIT,
        "contracts": contracts,
        "work_graph": {
            "path": GRAPH_PATH,
            "sha256": sha256_bytes(current_graph),
            "preregistered_path": PREREGISTERED_GRAPH_PATH,
        },
    }


def fetch(url: str, raw_path: Path) -> tuple[bytes, dict[str, Any]]:
    if raw_path.is_file():
        body = raw_path.read_bytes()
        if not body:
            raise ValueError(f"retained raw file is empty: {raw_path}")
        return body, {
            "requested_url": url,
            "resolved_url": url,
            "raw_file": str(raw_path),
            "byte_count": len(body),
            "sha256": sha256_bytes(body),
            "content_type": None,
            "transport_failures_before_success": [],
            "reused_from_partial_attempt": True,
        }
    failures: list[str] = []
    response: requests.Response | None = None
    partial_path = raw_path.with_suffix(raw_path.suffix + ".partial")
    for attempt in range(1, 5):
        try:
            response = requests.get(
                url,
                timeout=240,
                headers={"User-Agent": USER_AGENT},
                allow_redirects=True,
                stream=True,
            )
            response.raise_for_status()
            raw_path.parent.mkdir(parents=True, exist_ok=True)
            with partial_path.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        handle.write(chunk)
            expected_length = response.headers.get("content-length")
            content_encoding = response.headers.get("content-encoding")
            if (
                expected_length
                and not content_encoding
                and partial_path.stat().st_size != int(expected_length)
            ):
                raise requests.ConnectionError(
                    f"incomplete body: expected {expected_length} bytes, got {partial_path.stat().st_size}"
                )
            partial_path.replace(raw_path)
            break
        except requests.RequestException as exc:
            failures.append(f"attempt {attempt}: {type(exc).__name__}: {exc}")
            if response is not None:
                response.close()
            if partial_path.exists():
                partial_path.unlink()
            if attempt < 4:
                time.sleep(2 ** (attempt - 1))
    if response is None or not raw_path.is_file():
        raise RuntimeError(f"download failed after four attempts for {url}: {'; '.join(failures)}")
    body = raw_path.read_bytes()
    if not body:
        raise ValueError(f"empty response from {url}")
    return body, {
        "requested_url": url,
        "resolved_url": response.url,
        "raw_file": str(raw_path),
        "byte_count": len(body),
        "sha256": sha256_bytes(body),
        "content_type": response.headers.get("content-type"),
        "content_encoding": response.headers.get("content-encoding"),
        "declared_content_length": response.headers.get("content-length"),
        "content_length_checked": not bool(response.headers.get("content-encoding")),
        "transport_failures_before_success": failures,
        "reused_from_partial_attempt": False,
    }


def pdf_pages(raw: bytes) -> list[str]:
    reader = PdfReader(BytesIO(raw))
    pages = [normalize_text(page.extract_text() or "") for page in reader.pages]
    if not pages:
        raise ValueError("PDF contains no pages")
    return pages


def render_pdf(raw: bytes, *, minimum_text: int = 80) -> tuple[str, list[int]]:
    pages = pdf_pages(raw)
    rendered: list[str] = []
    included: list[int] = []
    for index, text in enumerate(pages, start=1):
        if len(text) >= minimum_text:
            rendered.append(f"[PDF PAGE {index}]\n{text}")
            included.append(index)
    combined = normalize_text("\n\n".join(rendered))
    if len(combined) < minimum_text:
        raise ValueError("PDF yielded too little extractable text")
    return combined, included


def ocr_pdf(raw: bytes, *, minimum_page_text: int = 40) -> tuple[str, list[int], dict[str, Any]]:
    try:
        import pymupdf
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise RuntimeError(
            "image-only official PDF requires optional acquisition dependencies "
            "pymupdf and rapidocr-onnxruntime"
        ) from exc
    document = pymupdf.open(stream=raw, filetype="pdf")
    engine = RapidOCR()
    rendered: list[str] = []
    pages: list[int] = []
    for index, page in enumerate(document, start=1):
        images = page.get_images(full=True)
        if len(images) == 1:
            image_bytes = document.extract_image(images[0][0])["image"]
        else:
            image_bytes = page.get_pixmap(
                matrix=pymupdf.Matrix(2.5, 2.5), colorspace=pymupdf.csGRAY
            ).tobytes("png")
        result, _ = engine(image_bytes)
        text = normalize_text("\n".join(line[1] for line in (result or [])))
        if len(text) < minimum_page_text:
            raise ValueError(
                f"OCR page {index} yielded only {len(text)} characters"
            )
        rendered.append(f"[OCR PDF PAGE {index}]\n{text}")
        pages.append(index)
    combined = normalize_text("\n\n".join(rendered))
    if len(combined) < 80:
        raise ValueError("OCR PDF yielded too little text")
    return combined, pages, {
        "method": "rapidocr-onnxruntime over original embedded page image; 2.5x grayscale render fallback",
        "pymupdf_version": importlib.metadata.version("pymupdf"),
        "rapidocr_onnxruntime_version": importlib.metadata.version(
            "rapidocr-onnxruntime"
        ),
    }


def render_pdf_with_fallback(raw: bytes) -> tuple[str, list[int], dict[str, Any]]:
    try:
        text, pages = render_pdf(raw)
        return text, pages, {"method": "pypdf embedded text layer"}
    except ValueError as text_error:
        text, pages, method = ocr_pdf(raw)
        method["text_layer_failure"] = str(text_error)
        return text, pages, method


def select_congressional_pages(
    pages: Iterable[str], *, target_date: str
) -> tuple[str, list[int]]:
    selected: list[str] = []
    page_numbers: list[int] = []
    target = target_date.casefold()
    date_header_seen = False
    for index, text in enumerate(pages, start=1):
        header = " ".join(text.splitlines()[:8]).casefold()
        normalized_header = re.sub(r"[^a-z0-9]+", "", header)
        is_explicit_house_page = "house" in normalized_header and "senate" not in normalized_header
        if is_explicit_house_page:
            continue
        date_header_seen = date_header_seen or target.replace(" ", "") in normalized_header
        selected.append(f"[BOUND PDF PAGE {index}; PRINT DATE {target_date}]\n{text}")
        page_numbers.append(index)
    if not page_numbers:
        raise ValueError(f"no Senate Congressional Record pages found for {target_date}")
    if not date_header_seen:
        raise ValueError(f"Senate granule has no validating {target_date} header")
    combined = normalize_text("\n\n".join(selected))
    if "H.R. 7152" not in combined and "H.R.7152" not in combined:
        raise ValueError(f"selected {target_date} pages do not mention H.R. 7152")
    return combined, page_numbers


def write_corpus(path: Path, blocks: list[str]) -> dict[str, Any]:
    markers = [block.splitlines()[0] for block in blocks]
    if len(markers) != len(set(markers)):
        raise ValueError(f"duplicate source marker for {path}")
    body = normalize_text("\n\n".join(blocks))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return {
        "path": str(path),
        "characters": len(body),
        "sha256": sha256_bytes(body.encode()),
        "source_markers": markers,
    }


def acquire_pdf_sources(
    sources: Iterable[tuple[str, str]], raw_root: Path, group: str
) -> tuple[list[str], list[dict[str, Any]]]:
    blocks: list[str] = []
    records: list[dict[str, Any]] = []
    for source_id, url in sources:
        raw, record = fetch(url, raw_root / group / f"{source_id}.pdf")
        text, pages, extraction = render_pdf_with_fallback(raw)
        block = source_block(source_id, url, text)
        record.update(
            {
                "source_id": source_id,
                "extracted_pages": pages,
                "extracted_characters": len(block),
                "extracted_sha256": sha256_bytes(block.encode()),
                "extraction": extraction,
            }
        )
        blocks.append(block)
        records.append(record)
    return blocks, records


def acquire_senate(raw_root: Path) -> tuple[list[str], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    floor_sections: list[str] = []
    floor_pages: dict[str, list[int]] = {}
    for slug, date_label, url in SENATE_PARTS:
        raw, record = fetch(url, raw_root / "senate" / f"congressional_record_{slug}.pdf")
        selected, page_numbers = select_congressional_pages(
            pdf_pages(raw), target_date=date_label
        )
        floor_sections.append(selected)
        floor_pages[slug] = page_numbers
        record.update(
            {
                "source_id": "senate_1964_congressional_record_focal_window",
                "date_selection": date_label,
                "selected_pdf_pages": page_numbers,
                "selected_sha256": sha256_bytes(selected.encode()),
            }
        )
        records.append(record)
    floor_body = normalize_text("\n\n".join(floor_sections))
    floor_block = source_block(
        "senate_1964_congressional_record_focal_window",
        "https://www.govinfo.gov/app/collection/crecb/1964",
        floor_body,
    )

    page_raw, page_record = fetch(
        SENATE_CLOTURE_PAGE, raw_root / "senate" / "cloture_motion_page.html"
    )
    page_text = extract_html_element(page_raw, "secondary_col2")
    motion_raw, motion_record = fetch(
        SENATE_CLOTURE_PDF, raw_root / "senate" / "cloture_motion.pdf"
    )
    motion_text, motion_pages, motion_extraction = render_pdf_with_fallback(motion_raw)
    motion_block = source_block(
        "senate_1964_cloture_motion",
        SENATE_CLOTURE_PAGE,
        normalize_text(page_text + "\n\n" + motion_text),
    )
    page_record.update(
        {
            "source_id": "senate_1964_cloture_motion",
            "companion_pdf": motion_record,
            "companion_pdf_extracted_pages": motion_pages,
            "companion_pdf_extraction": motion_extraction,
            "extracted_sha256": sha256_bytes(motion_block.encode()),
        }
    )
    records.append(page_record)

    table_raw, table_record = fetch(
        SENATE_CLOTURE_TABLE, raw_root / "senate" / "cloture_88th_congress.html"
    )
    table_text = extract_html_element(table_raw, "secondary_col2")
    if (
        "Civil Rights bill" not in table_text
        or "H.R.7152" not in table_text
        or re.search(r"71\s*-\s*29", table_text) is None
    ):
        raise ValueError("official cloture table is missing the preregistered H.R. 7152 row")
    table_block = source_block(
        "senate_1964_cloture_roll_call", SENATE_CLOTURE_TABLE, table_text
    )
    table_record.update(
        {
            "source_id": "senate_1964_cloture_roll_call",
            "extracted_sha256": sha256_bytes(table_block.encode()),
        }
    )
    records.append(table_record)
    records.append(
        {
            "source_id": "senate_1964_congressional_record_focal_window",
            "assembled_selected_pages": floor_pages,
            "extracted_sha256": sha256_bytes(floor_block.encode()),
        }
    )
    return [floor_block, motion_block, table_block], records


def acquire(repo_root: Path, output_root: Path, raw_root: Path) -> dict[str, Any]:
    if output_root.exists():
        raise FileExistsError(f"immutable output root already exists: {output_root}")
    if raw_root.exists():
        allowed = {
            *(f"fomc/{source_id}.pdf" for source_id, _ in FOMC_SOURCES),
            "senate/congressional_record_may_26.pdf",
            "senate/congressional_record_june_10.pdf",
            "senate/cloture_motion_page.html",
            "senate/cloture_motion.pdf",
            "senate/cloture_88th_congress.html",
            *(f"unsc/{source_id}.pdf" for source_id, _ in UNSC_SOURCES),
        }
        observed = {
            str(path.relative_to(raw_root)) for path in raw_root.rglob("*") if path.is_file()
        }
        unexpected = sorted(observed - allowed)
        if unexpected:
            raise ValueError(f"unexpected retained raw files: {unexpected}")
    custody = verify_preregistration(repo_root)

    fomc_blocks, fomc_records = acquire_pdf_sources(FOMC_SOURCES, raw_root, "fomc")
    senate_blocks, senate_records = acquire_senate(raw_root)
    unsc_blocks, unsc_records = acquire_pdf_sources(UNSC_SOURCES, raw_root, "unsc")

    corpora = {
        "fomc_october_1979": write_corpus(
            output_root / "fomc_october_1979.txt", fomc_blocks
        ),
        "senate_civil_rights_cloture": write_corpus(
            output_root / "senate_civil_rights_cloture.txt", senate_blocks
        ),
        "unsc_resolution_678": write_corpus(
            output_root / "unsc_resolution_678.txt", unsc_blocks
        ),
    }
    for corpus in corpora.values():
        corpus["path"] = str(Path(corpus["path"]).relative_to(repo_root))
    manifest = {
        "schema_version": "1.0",
        "plan": 34,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selection_provenance": "model-held-out, not human-blind; see Plan 034",
        "semantic_model_calls": 0,
        "prior_attempts": [
            {
                "status": "failed_before_corpus_write",
                "reason": "Whole GovInfo bound-part PDFs were about 600 MB each; the runner was changed to the official date-and-chamber granules before retry.",
                "retained_partial_raw_root": str(raw_root.parent / "raw"),
            },
            {
                "status": "failed_before_corpus_write",
                "reason": "GovInfo closed the first daily-granule transfer early; bounded whole-request retries were added without changing the source or extraction contract.",
                "retained_partial_raw_root": str(raw_root.parent / "raw-v2"),
            },
            {
                "status": "rejected_before_commit",
                "reason": "Post-run audit found that alternating year/date page headers caused the first successful extraction to omit valid Senate pages. The uncommitted corpus was discarded and the rule changed to include every Senate page in each official date-and-chamber granule.",
                "rejected_corpus_hashes": {
                    "fomc_october_1979": "37a6a3adc6da5ab2bd75656114045467080cb8063a02154d16152e2e84f391ed",
                    "senate_civil_rights_cloture": "f212f747fd0b829452066df2037cf0e225a0f3329d154f2aefc9d0e546ab4683",
                    "unsc_resolution_678": "b4c0e6b5ab200ead8e80fe5fae506b03d26c071d35a0171d6765674af3a96ee0"
                }
            },
            {
                "status": "rejected_before_commit",
                "reason": "A second post-run audit found a small number of OCR-corrupted Senate header tokens still escaped keyword classification. The final rule relies on the official Senate-granule identity and excludes only pages explicitly labeled House.",
                "rejected_corpus_hashes": {
                    "fomc_october_1979": "37a6a3adc6da5ab2bd75656114045467080cb8063a02154d16152e2e84f391ed",
                    "senate_civil_rights_cloture": "1450de64e2a1addd5385fd1aac51da03f954d0c954062c60cc12573132602a2e",
                    "unsc_resolution_678": "b4c0e6b5ab200ead8e80fe5fae506b03d26c071d35a0171d6765674af3a96ee0"
                }
            },
        ],
        "custody": custody,
        "raw_root": str(raw_root),
        "sources": {
            "fomc_october_1979": fomc_records,
            "senate_civil_rights_cloture": senate_records,
            "unsc_resolution_678": unsc_records,
        },
        "corpora": corpora,
    }
    manifest_path = output_root / "plan034_acquisition_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    manifest["manifest_path"] = str(manifest_path.relative_to(repo_root))
    manifest["manifest_sha256"] = sha256_bytes(manifest_path.read_bytes())
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("input_text/archival_validation/plan034"),
    )
    parser.add_argument(
        "--raw-root",
        type=Path,
        default=Path.home()
        / "projects/data/process_tracing/acquisition/plan034-high-opportunity-cases/raw-v3",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = acquire(
        args.repo_root.resolve(), args.output_root.resolve(), args.raw_root.resolve()
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
