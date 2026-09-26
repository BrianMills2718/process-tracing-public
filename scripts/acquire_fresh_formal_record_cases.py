#!/usr/bin/env python3
"""Acquire Plan 036's preregistered post-fix formal-record cases."""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable

from pt import preregistration


BASE_SCRIPT = Path(__file__).with_name("acquire_high_opportunity_source_silence_cases.py")
BASE_SPEC = importlib.util.spec_from_file_location("plan034_acquisition_base", BASE_SCRIPT)
if BASE_SPEC is None or BASE_SPEC.loader is None:
    raise RuntimeError(f"cannot load acquisition base: {BASE_SCRIPT}")
BASE = importlib.util.module_from_spec(BASE_SPEC)
BASE_SPEC.loader.exec_module(BASE)

PREREGISTRATION_COMMIT = "e281cddfec5788f84f25bbd1f9112a1112864d8d"
USER_AGENT = "process-tracing-plan036-formal-record-acquisition/1.0"
BASE.USER_AGENT = USER_AGENT
GRAPH_PATH = "docs/plans/36_fresh_post_fix_formal_record_cases.work-graph.json"
CONTRACT_PATHS = (
    "docs/plans/036_fresh_post_fix_formal_record_cases.md",
    GRAPH_PATH,
    "docs/source_packets/FOMC_OCTOBER_1982_SOURCE_PACKET.json",
    "docs/source_packets/SENATE_VOTING_RIGHTS_CLOTURE_SOURCE_PACKET.json",
    "docs/source_packets/UNSC_RESOLUTION_1973_SOURCE_PACKET.json",
    "input_text/theories/fomc_october_1982_rivals.txt",
    "input_text/theories/senate_voting_rights_cloture_rivals.txt",
    "input_text/theories/unsc_resolution_1973_rivals.txt",
    "input_text/inference_designs/fomc_october_1982_theory_first.json",
    "input_text/inference_designs/senate_voting_rights_cloture_theory_first.json",
    "input_text/inference_designs/unsc_resolution_1973_theory_first.json",
)

FOMC_SOURCES = (
    (
        "fomc_19821005_meeting_transcript",
        "https://www.federalreserve.gov/monetarypolicy/files/FOMC19821005meeting.pdf",
    ),
    (
        "fomc_19821005_minutes_of_actions",
        "https://www.federalreserve.gov/monetarypolicy/files/fomcmoa19821005.pdf",
    ),
    (
        "fomc_19821005_policy_record",
        "https://www.federalreserve.gov/monetarypolicy/files/fomcropa19821005.pdf",
    ),
)

SENATE_FLOOR_SOURCES = (
    (
        "congressional_record_19650521_senate",
        "May 21",
        "https://www.congress.gov/89/crecb/1965/05/21/GPO-CRECB-1965-pt8-9.pdf",
    ),
    (
        "congressional_record_19650525_senate",
        "May 25",
        "https://www.congress.gov/89/crecb/1965/05/25/GPO-CRECB-1965-pt9-1-1.pdf",
    ),
    (
        "congressional_record_19650526_senate",
        "May 26",
        "https://www.congress.gov/89/crecb/1965/05/26/GPO-CRECB-1965-pt9-2-2.pdf",
    ),
)
SENATE_CLOTURE_TABLE = "https://www.senate.gov/legislative/cloture/89.htm"

UNSC_PDF_SOURCES = (
    (
        "unsc_6498_verbatim_record",
        "https://digitallibrary.un.org/record/699709/files/S_PV.6498-EN.pdf",
    ),
    (
        "unsc_draft_2011_142",
        "https://digitallibrary.un.org/record/699762/files/S_2011_142-EN.pdf",
    ),
    (
        "unsc_resolution_1973",
        "https://digitallibrary.un.org/record/699777/files/S_RES_1973(2011)-EN.pdf",
    ),
)
UNSC_VOTE_RECORD = "https://digitallibrary.un.org/record/699784?ln=en"


class VisibleTextParser(HTMLParser):
    """Extract visible HTML text without interpreting its semantics."""

    BLOCK_TAGS = {"br", "div", "h1", "h2", "h3", "li", "p", "section", "td", "th", "tr"}
    SKIP_TAGS = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.SKIP_TAGS:
            self.skip_depth += 1
        elif not self.skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
        elif not self.skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            self.parts.append(data)

    def text(self) -> str:
        return BASE.normalize_text("".join(self.parts))


def visible_html_text(raw: bytes) -> str:
    parser = VisibleTextParser()
    parser.feed(raw.decode("utf-8"))
    text = parser.text()
    if len(text) < 80:
        raise ValueError(f"HTML yielded only {len(text)} visible characters")
    return text


def git(repo_root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo_root, check=True, capture_output=True, text=True, timeout=20
    ).stdout.strip()


def verify_preregistration(repo_root: Path) -> dict[str, Any]:
    git(repo_root, "cat-file", "-e", f"{PREREGISTRATION_COMMIT}^{{commit}}")
    subprocess.run(
        ["git", "merge-base", "--is-ancestor", PREREGISTRATION_COMMIT, "origin/master"],
        cwd=repo_root,
        check=True,
        timeout=20,
    )
    contracts: dict[str, dict[str, str]] = {}
    for relative in CONTRACT_PATHS:
        frozen = BASE.git_bytes(repo_root, PREREGISTRATION_COMMIT, relative)
        current = (repo_root / relative).read_bytes()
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
        contracts[relative] = {"sha256": BASE.sha256_bytes(current)}
    return {
        "preregistration_commit": PREREGISTRATION_COMMIT,
        "canonical_remote": "origin/master",
        "contracts": contracts,
    }


def require_clean_pushed_execution(repo_root: Path) -> str:
    if git(repo_root, "status", "--porcelain"):
        raise ValueError("acquisition checkout must be clean before download")
    revision = git(repo_root, "rev-parse", "HEAD")
    remote_refs = git(repo_root, "branch", "-r", "--contains", revision).splitlines()
    if not any(ref.strip().startswith("origin/") for ref in remote_refs):
        raise ValueError("acquisition execution commit must be pushed before download")
    return revision


def select_senate_pages(
    pages: Iterable[str], *, target_date: str, measure_marker: str = "S. 1564"
) -> tuple[str, list[int]]:
    selected: list[str] = []
    page_numbers: list[int] = []
    target = re.sub(r"[^a-z0-9]+", "", target_date.casefold())
    date_header_seen = False
    for index, text in enumerate(pages, start=1):
        header = " ".join(text.splitlines()[:10]).casefold()
        compact = re.sub(r"[^a-z0-9]+", "", header)
        if "house" in compact and "senate" not in compact:
            continue
        date_header_seen = date_header_seen or target in compact
        selected.append(f"[BOUND PDF PAGE {index}; PRINT DATE {target_date}]\n{text}")
        page_numbers.append(index)
    if not page_numbers:
        raise ValueError(f"no Senate Congressional Record pages found for {target_date}")
    if not date_header_seen:
        raise ValueError(f"Senate granule has no validating {target_date} header")
    body = BASE.normalize_text("\n\n".join(selected))
    compact_body = re.sub(r"\s+", "", body).casefold()
    if re.sub(r"\s+", "", measure_marker).casefold() not in compact_body:
        raise ValueError(f"selected {target_date} pages do not mention {measure_marker}")
    return body, page_numbers


def acquire_senate(raw_root: Path) -> tuple[list[str], list[dict[str, Any]]]:
    blocks: list[str] = []
    records: list[dict[str, Any]] = []
    for source_id, date_label, url in SENATE_FLOOR_SOURCES:
        raw, record = BASE.fetch(url, raw_root / "senate" / f"{source_id}.pdf")
        selected, pages = select_senate_pages(BASE.pdf_pages(raw), target_date=date_label)
        block = BASE.source_block(source_id, url, selected)
        record.update(
            {
                "source_id": source_id,
                "date_selection": date_label,
                "selected_pdf_pages": pages,
                "extracted_characters": len(block),
                "extracted_sha256": BASE.sha256_bytes(block.encode()),
                "extraction": {"method": "pypdf embedded text; all official Senate-granule pages except explicit House pages"},
            }
        )
        blocks.append(block)
        records.append(record)

    raw, record = BASE.fetch(SENATE_CLOTURE_TABLE, raw_root / "senate" / "cloture_89th.html")
    text = visible_html_text(raw)
    compact = re.sub(r"\s+", " ", text)
    if "S.1564" not in compact or re.search(r"70\s*-\s*30", compact) is None:
        raise ValueError("official cloture table lacks the frozen S.1564 70-30 row")
    block = BASE.source_block("senate_89th_cloture_record", SENATE_CLOTURE_TABLE, text)
    record.update(
        {
            "source_id": "senate_89th_cloture_record",
            "extracted_characters": len(block),
            "extracted_sha256": BASE.sha256_bytes(block.encode()),
            "extraction": {"method": "stdlib visible HTML text"},
        }
    )
    blocks.insert(0, block)
    records.append(record)
    return blocks, records


def acquire_un_vote(raw_root: Path) -> tuple[str, dict[str, Any]]:
    raw, record = BASE.fetch(UNSC_VOTE_RECORD, raw_root / "unsc" / "resolution_1973_vote.html")
    text = visible_html_text(raw)
    compact = re.sub(r"\s+", " ", text)
    required = ("S/RES/1973(2011)", "S/PV.6498", "S/2011/142")
    if any(value not in compact for value in required):
        raise ValueError("UN voting record lacks frozen document lineage")
    if not all(re.search(pattern, compact, re.IGNORECASE) for pattern in (r"Yes:\s*0?10", r"No:\s*0?00", r"Abstentions:\s*0?05")):
        raise ValueError("UN voting record lacks the frozen 10-0-5 summary")
    block = BASE.source_block("unsc_resolution_1973_vote", UNSC_VOTE_RECORD, text)
    record.update(
        {
            "source_id": "unsc_resolution_1973_vote",
            "extracted_characters": len(block),
            "extracted_sha256": BASE.sha256_bytes(block.encode()),
            "extraction": {"method": "stdlib visible HTML text"},
        }
    )
    return block, record


def allowed_raw_files() -> set[str]:
    return {
        *(f"fomc/{source_id}.pdf" for source_id, _ in FOMC_SOURCES),
        *(f"senate/{source_id}.pdf" for source_id, _, _ in SENATE_FLOOR_SOURCES),
        "senate/cloture_89th.html",
        *(f"unsc/{source_id}.pdf" for source_id, _ in UNSC_PDF_SOURCES),
        "unsc/resolution_1973_vote.html",
    }


def acquire(repo_root: Path, output_root: Path, raw_root: Path) -> dict[str, Any]:
    if output_root.exists():
        raise FileExistsError(f"immutable output root already exists: {output_root}")
    staging_root = output_root.with_name(output_root.name + ".partial")
    if staging_root.exists():
        raise FileExistsError(f"retained partial output root already exists: {staging_root}")
    if raw_root.exists():
        observed = {str(path.relative_to(raw_root)) for path in raw_root.rglob("*") if path.is_file()}
        unexpected = sorted(observed - allowed_raw_files())
        if unexpected:
            raise ValueError(f"unexpected retained raw files: {unexpected}")

    custody = verify_preregistration(repo_root)
    execution_commit = require_clean_pushed_execution(repo_root)
    fomc_blocks, fomc_records = BASE.acquire_pdf_sources(FOMC_SOURCES, raw_root, "fomc")
    senate_blocks, senate_records = acquire_senate(raw_root)
    unsc_blocks, unsc_records = BASE.acquire_pdf_sources(UNSC_PDF_SOURCES, raw_root, "unsc")
    vote_block, vote_record = acquire_un_vote(raw_root)
    unsc_blocks.append(vote_block)
    unsc_records.append(vote_record)

    corpora = {
        "fomc_october_1982": BASE.write_corpus(staging_root / "fomc_october_1982.txt", fomc_blocks),
        "senate_voting_rights_cloture": BASE.write_corpus(staging_root / "senate_voting_rights_cloture.txt", senate_blocks),
        "unsc_resolution_1973": BASE.write_corpus(staging_root / "unsc_resolution_1973.txt", unsc_blocks),
    }
    for corpus in corpora.values():
        corpus["path"] = str(output_root.relative_to(repo_root) / Path(corpus["path"]).name)

    manifest = {
        "schema_version": "1.0",
        "plan": 36,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selection_provenance": "Luna-system-held-out, not selector-blind; see Plan 036",
        "semantic_model_calls": 0,
        "execution_commit": execution_commit,
        "custody": custody,
        "raw_root": str(raw_root),
        "extraction_runtime": {
            "python": sys.version.split()[0],
            "pypdf": importlib.metadata.version("pypdf"),
        },
        "sources": {
            "fomc_october_1982": fomc_records,
            "senate_voting_rights_cloture": senate_records,
            "unsc_resolution_1973": unsc_records,
        },
        "corpora": corpora,
    }
    manifest_path = staging_root / "plan036_acquisition_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    output_root.parent.mkdir(parents=True, exist_ok=True)
    staging_root.rename(output_root)
    manifest_path = output_root / manifest_path.name
    manifest["manifest_path"] = str(manifest_path.relative_to(repo_root))
    manifest["manifest_sha256"] = BASE.sha256_bytes(manifest_path.read_bytes())
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-root", type=Path, default=Path("input_text/archival_validation/plan036"))
    parser.add_argument(
        "--raw-root",
        type=Path,
        default=Path.home() / "projects/data/process_tracing/acquisition/plan036-fresh-formal-record-cases/raw",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = acquire(args.repo_root.resolve(), args.output_root.resolve(), args.raw_root.resolve())
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
