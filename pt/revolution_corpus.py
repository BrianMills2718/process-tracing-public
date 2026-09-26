"""Deterministic MediaWiki acquisition for the revolution discovery corpus.

The acquisition layer maximizes recall and preserves ambiguity. It enumerates
structural list/table entries and direct main-namespace links from the exact
frozen discovery revisions, but it never decides whether a title is an episode
or whether an episode achieved revolutionary transformation. Those judgments
belong to the later source-anchored semantic review.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable, Literal
from urllib.parse import quote, unquote, urlparse

import requests

from pt.schemas_study import (
    CandidateRecord,
    CorpusSource,
    DiscoverySurface,
    DiscoverySurfaceReceipt,
    LegacyInputRecord,
    RevolutionCorpusManifest,
    RevolutionStudyDesign,
    load_study_design,
)


API_URL = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "process-tracing-research/1.0 (https://github.com/BrianMills2718/process_tracing)"
_LINK_RE = re.compile(r"\[\[([^\[\]]+?)\]\]")
_LIST_RE = re.compile(r"^\s*([*#]+)\s*(.+?)\s*$")
_ZERO_SHA256 = "0" * 64


class CorpusAcquisitionError(RuntimeError):
    """Raised when acquisition or replay cannot preserve exact corpus custody."""


@dataclass(frozen=True)
class FetchedPage:
    """One canonical MediaWiki revision returned by the Action API."""

    canonical_title: str
    page_id: int
    revision_id: int
    revision_timestamp: str
    mediawiki_sha1: str
    content: str
    redirect_lineage: tuple[str, ...] = ()


@dataclass(frozen=True)
class PageBatch:
    """Canonical pages and requested-title resolution for one or more batches."""

    pages: dict[int, FetchedPage]
    requested_page_ids: dict[str, int]
    unavailable_titles: tuple[str, ...]
    non_main_titles: tuple[str, ...]


@dataclass(frozen=True)
class CandidateDraft:
    """Stable structural candidate before linked-page source IDs are known."""

    candidate_id: str
    discovery_surface_id: str
    candidate_kind: Literal["table_row", "list_item", "direct_link"]
    source_locator: str
    exact_source_text: str
    encountered_label: str
    linked_titles: tuple[str, ...]


@dataclass(frozen=True)
class ReplayReceipt:
    """Exact result of replaying local and optional remote corpus custody."""

    manifest_sha256: str
    aggregate_sha256: str
    source_count: int
    candidate_count: int
    local_source_count: int
    remote_source_count: int
    source_bytes: int

    def as_dict(self) -> dict[str, int | str]:
        return {
            "manifest_sha256": self.manifest_sha256,
            "aggregate_sha256": self.aggregate_sha256,
            "source_count": self.source_count,
            "candidate_count": self.candidate_count,
            "local_source_count": self.local_source_count,
            "remote_source_count": self.remote_source_count,
            "source_bytes": self.source_bytes,
        }


class MediaWikiClient:
    """Small fail-loud Action API client with bounded transport retries."""

    def __init__(
        self,
        *,
        session: requests.Session | None = None,
        timeout_seconds: float = 60.0,
        max_attempts: int = 3,
        batch_size: int = 25,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least one")
        if not 1 <= batch_size <= 50:
            raise ValueError("batch_size must be between one and fifty")
        self._session = session or requests.Session()
        self._session.headers.update({"User-Agent": USER_AGENT})
        self._timeout_seconds = timeout_seconds
        self._max_attempts = max_attempts
        self._batch_size = batch_size

    def fetch_pages(self, titles: Iterable[str]) -> PageBatch:
        """Resolve current canonical revisions for all requested titles."""

        requested = sorted({_normalize_title(title) for title in titles if title.strip()})
        pages: dict[int, FetchedPage] = {}
        requested_page_ids: dict[str, int] = {}
        unavailable: set[str] = set()
        non_main: set[str] = set()
        for batch in _batches(requested, self._batch_size):
            payload = self._request(
                {
                    "action": "query",
                    "prop": "revisions",
                    "titles": "|".join(batch),
                    "redirects": "1",
                    "converttitles": "1",
                    "rvprop": "ids|timestamp|sha1|content",
                    "rvslots": "main",
                }
            )
            query = _require_mapping(payload, "query")
            edges = _title_edges(query)
            response_pages = query.get("pages")
            if not isinstance(response_pages, list):
                raise CorpusAcquisitionError("MediaWiki query omitted page list")
            pages_by_title: dict[str, dict[str, Any]] = {}
            for page_payload in response_pages:
                if not isinstance(page_payload, dict) or not isinstance(
                    page_payload.get("title"), str
                ):
                    raise CorpusAcquisitionError("MediaWiki returned malformed page")
                pages_by_title[page_payload["title"]] = page_payload
            for original in batch:
                lineage = _follow_title_edges(original, edges)
                resolved_title = lineage[-1]
                page_payload = pages_by_title.get(resolved_title)
                if page_payload is None or page_payload.get("missing") is True:
                    unavailable.add(original)
                    continue
                namespace = page_payload.get("ns")
                if namespace != 0:
                    non_main.add(original)
                    continue
                fetched = _page_from_payload(page_payload, lineage=lineage)
                existing = pages.get(fetched.page_id)
                if existing is not None:
                    fetched = replace(
                        existing,
                        redirect_lineage=tuple(
                            sorted(set(existing.redirect_lineage) | set(lineage))
                        ),
                    )
                pages[fetched.page_id] = fetched
                requested_page_ids[original] = fetched.page_id
        return PageBatch(
            pages=pages,
            requested_page_ids=requested_page_ids,
            unavailable_titles=tuple(sorted(unavailable)),
            non_main_titles=tuple(sorted(non_main)),
        )

    def fetch_revisions(self, revision_ids: Iterable[int]) -> dict[int, FetchedPage]:
        """Fetch exact immutable revisions for remote replay."""

        requested = sorted(set(revision_ids))
        fetched: dict[int, FetchedPage] = {}
        for batch in _batches(requested, self._batch_size):
            payload = self._request(
                {
                    "action": "query",
                    "prop": "revisions",
                    "revids": "|".join(str(item) for item in batch),
                    "rvprop": "ids|timestamp|sha1|content",
                    "rvslots": "main",
                }
            )
            query = _require_mapping(payload, "query")
            response_pages = query.get("pages")
            if not isinstance(response_pages, list):
                raise CorpusAcquisitionError("revision replay omitted page list")
            for page_payload in response_pages:
                if not isinstance(page_payload, dict):
                    raise CorpusAcquisitionError("revision replay returned malformed page")
                page = _page_from_payload(page_payload, lineage=())
                fetched[page.revision_id] = page
        missing = sorted(set(requested) - set(fetched))
        if missing:
            raise CorpusAcquisitionError(f"revision replay omitted revisions: {missing}")
        return fetched

    def _request(self, params: dict[str, str]) -> dict[str, Any]:
        request_params = {
            **params,
            "format": "json",
            "formatversion": "2",
            "maxlag": "5",
        }
        last_error: Exception | None = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = self._session.post(
                    API_URL,
                    data=request_params,
                    timeout=self._timeout_seconds,
                )
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict):
                    raise CorpusAcquisitionError("MediaWiki returned non-object JSON")
                api_error = payload.get("error")
                if api_error is not None:
                    raise CorpusAcquisitionError(f"MediaWiki API error: {api_error}")
                return payload
            except (requests.RequestException, ValueError, CorpusAcquisitionError) as exc:
                last_error = exc
                if attempt == self._max_attempts:
                    break
                time.sleep(0.5 * attempt)
        raise CorpusAcquisitionError(
            f"MediaWiki request failed after {self._max_attempts} attempts: {last_error}"
        ) from last_error


def enumerate_surface_candidates(
    *, surface_id: str, wikitext: str
) -> tuple[list[CandidateDraft], list[str]]:
    """Enumerate structural entries and otherwise-unowned direct links.

    The parser uses only wikitext structure. It makes no event, outcome, or
    relevance judgment. Direct links not contained in a table row or list item
    become explicit link-only candidates so a layout change cannot silently
    remove them from the discovery inventory.
    """

    text = normalize_wikitext(wikitext)
    lines = text.splitlines()
    structural: list[tuple[str, int, int, str]] = []
    table_start: int | None = None
    table_lines: list[str] = []
    table_row_start: int | None = None

    def flush_table_row(end_line: int) -> None:
        nonlocal table_lines, table_row_start
        if table_row_start is None:
            return
        exact = "\n".join(table_lines).strip()
        if exact and any(
            line.lstrip().startswith("|") and not line.lstrip().startswith("|-")
            for line in table_lines
        ):
            structural.append(("table_row", table_row_start, end_line, exact))
        table_lines = []
        table_row_start = None

    for line_number, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith("{|"):
            table_start = line_number
            table_lines = []
            table_row_start = None
            continue
        if table_start is not None:
            if stripped.startswith("|-"):
                flush_table_row(line_number - 1)
                table_row_start = line_number
                table_lines = [line]
                continue
            if stripped.startswith("|}"):
                flush_table_row(line_number - 1)
                table_start = None
                continue
            if table_row_start is not None:
                table_lines.append(line)
            continue
        list_match = _LIST_RE.match(line)
        if list_match and not stripped.upper().startswith("#REDIRECT"):
            exact = line.strip()
            structural.append(("list_item", line_number, line_number, exact))
    if table_start is not None:
        flush_table_row(len(lines))

    drafts: list[CandidateDraft] = []
    structurally_owned_links: set[str] = set()
    occurrence_by_key: dict[tuple[str, str], int] = {}
    for kind, start, end, exact in structural:
        links = tuple(dict.fromkeys(extract_direct_link_titles(exact)))
        structurally_owned_links.update(links)
        key = (kind, exact)
        occurrence_by_key[key] = occurrence_by_key.get(key, 0) + 1
        occurrence = occurrence_by_key[key]
        candidate_id = _candidate_id(surface_id, kind, exact, occurrence)
        drafts.append(
            CandidateDraft(
                candidate_id=candidate_id,
                discovery_surface_id=surface_id,
                candidate_kind=kind,  # type: ignore[arg-type]
                source_locator=f"lines:{start}-{end}",
                exact_source_text=exact,
                encountered_label=_collapse_whitespace(exact),
                linked_titles=links,
            )
        )

    direct_links = extract_direct_link_titles(text)
    for title in sorted(set(direct_links) - structurally_owned_links):
        exact = f"[[{title}]]"
        drafts.append(
            CandidateDraft(
                candidate_id=_candidate_id(surface_id, "direct_link", title, 1),
                discovery_surface_id=surface_id,
                candidate_kind="direct_link",
                source_locator=f"direct-link:{title}",
                exact_source_text=exact,
                encountered_label=title,
                linked_titles=(title,),
            )
        )
    drafts.sort(key=lambda item: item.candidate_id)
    return drafts, sorted(set(direct_links))


def extract_direct_link_titles(wikitext: str) -> list[str]:
    """Return direct internal-link targets in encounter order."""

    titles: list[str] = []
    for match in _LINK_RE.finditer(wikitext):
        target = match.group(1).split("|", 1)[0].split("#", 1)[0].strip()
        target = target.removeprefix(":").strip()
        if target:
            titles.append(_normalize_title(target))
    return titles


def normalize_wikitext(content: str) -> str:
    """Losslessly normalize line endings and ensure one terminal newline."""

    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.rstrip("\n") + "\n"


def build_revolution_corpus(
    *,
    design_path: Path,
    manifest_path: Path,
    data_root: Path,
    legacy_root: Path,
    build_revision: str,
    client: MediaWikiClient | None = None,
) -> RevolutionCorpusManifest:
    """Acquire the complete frozen high-recall discovery corpus."""

    design = load_study_design(design_path)
    study_design_sha256 = _sha256(design_path.read_bytes())
    api = client or MediaWikiClient()
    retrieved_at = datetime.now(UTC)

    surface_titles = {
        surface.surface_id: _title_from_wikipedia_url(surface)
        for surface in design.selection_design.discovery_surfaces
    }
    surface_batch = api.fetch_pages(surface_titles.values())
    if surface_batch.unavailable_titles or surface_batch.non_main_titles:
        raise CorpusAcquisitionError(
            "frozen discovery surface failed to resolve as a main page: "
            f"unavailable={surface_batch.unavailable_titles}, "
            f"non_main={surface_batch.non_main_titles}"
        )

    drafts_by_surface: dict[str, list[CandidateDraft]] = {}
    links_by_surface: dict[str, list[str]] = {}
    for surface_id, title in surface_titles.items():
        page_id = surface_batch.requested_page_ids[_normalize_title(title)]
        page = surface_batch.pages[page_id]
        drafts, links = enumerate_surface_candidates(
            surface_id=surface_id,
            wikitext=page.content,
        )
        if not drafts:
            raise CorpusAcquisitionError(
                f"discovery surface {surface_id} produced no candidates"
            )
        drafts_by_surface[surface_id] = drafts
        links_by_surface[surface_id] = links

    legacy_paths = sorted(legacy_root.glob("*.txt"))
    legacy_titles = [_legacy_title(path) for path in legacy_paths]
    all_link_titles = sorted(
        {
            title
            for links in links_by_surface.values()
            for title in links
        }
        | set(legacy_titles)
    )
    linked_batch = api.fetch_pages(all_link_titles)
    combined = _merge_page_batches(surface_batch, linked_batch)
    sources = _persist_pages(
        pages=combined.pages.values(),
        data_root=data_root,
        retrieved_at=retrieved_at,
    )
    source_by_page_id = {source.page_id: source for source in sources}
    source_id_by_title = {
        requested: source_by_page_id[page_id].source_id
        for requested, page_id in combined.requested_page_ids.items()
    }

    candidates: list[CandidateRecord] = []
    receipts: list[DiscoverySurfaceReceipt] = []
    unavailable_all = set(combined.unavailable_titles) | set(combined.non_main_titles)
    for surface_id in sorted(drafts_by_surface):
        surface_source_id = source_id_by_title[_normalize_title(surface_titles[surface_id])]
        surface_candidates: list[CandidateRecord] = []
        surface_unavailable = sorted(
            set(links_by_surface[surface_id]) & unavailable_all
        )
        for draft in drafts_by_surface[surface_id]:
            linked_source_ids = [
                source_id_by_title[title]
                for title in draft.linked_titles
                if title in source_id_by_title
            ]
            source_ids = list(dict.fromkeys([surface_source_id, *linked_source_ids]))
            missing_links = sorted(set(draft.linked_titles) & unavailable_all)
            disposition: Literal["pending", "unavailable"] = "pending"
            if draft.candidate_kind == "direct_link" and missing_links:
                disposition = "unavailable"
            rationale = (
                "Structurally exposed by the frozen discovery revision; episode "
                "eligibility, boundaries, and outcome remain unadjudicated."
            )
            if missing_links:
                rationale += f" Unavailable or non-main links: {missing_links}."
            surface_candidates.append(
                CandidateRecord(
                    candidate_id=draft.candidate_id,
                    discovery_surface_id=surface_id,
                    candidate_kind=draft.candidate_kind,
                    source_locator=draft.source_locator,
                    exact_source_text=draft.exact_source_text,
                    encountered_label=draft.encountered_label,
                    encountered_url=(
                        _wikipedia_url(draft.linked_titles[0])
                        if len(draft.linked_titles) == 1
                        else None
                    ),
                    linked_titles=list(draft.linked_titles),
                    source_ids=source_ids,
                    disposition=disposition,
                    disposition_rationale=rationale,
                )
            )
        surface_candidates.sort(key=lambda item: item.candidate_id)
        candidates.extend(surface_candidates)
        structural_count = sum(
            item.candidate_kind != "direct_link" for item in surface_candidates
        )
        receipt = DiscoverySurfaceReceipt(
            surface_id=surface_id,
            source_id=surface_source_id,
            candidate_ids=[item.candidate_id for item in surface_candidates],
            structural_candidate_count=structural_count,
            link_only_candidate_count=len(surface_candidates) - structural_count,
            direct_link_count=len(links_by_surface[surface_id]),
            unavailable_link_titles=surface_unavailable,
            candidate_inventory_sha256=candidate_inventory_sha256(surface_candidates),
        )
        receipts.append(receipt)

    candidates.sort(key=lambda item: item.candidate_id)
    legacy_inputs = _reconcile_legacy_inputs(
        paths=legacy_paths,
        repository_root=design_path.parents[2],
        legacy_root=legacy_root,
        source_id_by_title=source_id_by_title,
        sources=source_by_page_id,
        requested_page_ids=combined.requested_page_ids,
    )
    omissions = [
        *(f"unavailable:{title}" for title in combined.unavailable_titles),
        *(f"non_main_namespace:{title}" for title in combined.non_main_titles),
    ]
    manifest_payload: dict[str, Any] = {
        "schema_version": "revolution-corpus-manifest/v1",
        "study_id": design.question.study_id,
        "selection_design_id": design.selection_design.design_id,
        "study_design_sha256": study_design_sha256,
        "built_at": retrieved_at,
        "build_revision": build_revision,
        "data_root": "revolution_study/v1",
        "lifecycle": "acquired",
        "candidates": candidates,
        "cases": [],
        "sources": sources,
        "surface_receipts": receipts,
        "legacy_inputs": legacy_inputs,
        "outcome_reviews": [],
        "omissions": sorted(omissions),
        "source_bytes": sum(source.content_bytes for source in sources),
        "semantic_call_count": 0,
        "aggregate_sha256": _ZERO_SHA256,
        "validation_status": "valid",
    }
    provisional = RevolutionCorpusManifest.model_validate(manifest_payload)
    aggregate = manifest_aggregate_sha256(provisional)
    manifest_payload["aggregate_sha256"] = aggregate
    manifest = RevolutionCorpusManifest.model_validate(manifest_payload)
    _atomic_write(
        manifest_path,
        (json.dumps(manifest.model_dump(mode="json"), indent=2, sort_keys=True) + "\n").encode(
            "utf-8"
        ),
    )
    return manifest


def load_corpus_manifest(path: Path) -> RevolutionCorpusManifest:
    """Load a manifest and verify its aggregate digest."""

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CorpusAcquisitionError(f"cannot load corpus manifest {path}: {exc}") from exc
    manifest = RevolutionCorpusManifest.model_validate(payload)
    expected = manifest_aggregate_sha256(manifest)
    if manifest.aggregate_sha256 != expected:
        raise CorpusAcquisitionError(
            "corpus manifest aggregate mismatch: "
            f"{manifest.aggregate_sha256} != {expected}"
        )
    return manifest


def replay_revolution_corpus(
    *,
    manifest_path: Path,
    data_root: Path,
    verify_remote: bool = True,
    restore_missing: bool = False,
    client: MediaWikiClient | None = None,
) -> ReplayReceipt:
    """Replay local hashes, candidate coverage, and immutable remote revisions."""

    manifest = load_corpus_manifest(manifest_path)
    missing_sources: list[CorpusSource] = []
    for source in manifest.sources:
        raw_exists = (data_root / source.raw_path).exists()
        normalized_exists = (data_root / source.normalized_path).exists()
        if raw_exists != normalized_exists:
            raise CorpusAcquisitionError(
                f"partial local custody for {source.source_id}; refusing implicit repair"
            )
        if not raw_exists:
            missing_sources.append(source)
    if missing_sources and not restore_missing:
        raise CorpusAcquisitionError(
            f"local corpus lacks {len(missing_sources)} source(s); use restore_missing"
        )

    remote: dict[int, FetchedPage] = {}
    if verify_remote or missing_sources:
        api = client or MediaWikiClient()
        remote = api.fetch_revisions(source.revision_id for source in manifest.sources)
        for source in manifest.sources:
            _verify_remote_source(source, remote[source.revision_id])
        for source in missing_sources:
            page = remote[source.revision_id]
            raw = page.content.encode("utf-8")
            normalized = normalize_wikitext(page.content).encode("utf-8")
            _atomic_write(data_root / source.raw_path, raw)
            _atomic_write(data_root / source.normalized_path, normalized)

    for source in manifest.sources:
        raw_path = data_root / source.raw_path
        normalized_path = data_root / source.normalized_path
        try:
            raw = raw_path.read_bytes()
            normalized = normalized_path.read_bytes()
        except OSError as exc:
            raise CorpusAcquisitionError(
                f"cannot read source custody for {source.source_id}: {exc}"
            ) from exc
        if _sha256(raw) != source.raw_sha256:
            raise CorpusAcquisitionError(f"raw hash drift for {source.source_id}")
        if _sha256(normalized) != source.normalized_sha256:
            raise CorpusAcquisitionError(f"normalized hash drift for {source.source_id}")
        expected_normalized = normalize_wikitext(raw.decode("utf-8")).encode("utf-8")
        if normalized != expected_normalized:
            raise CorpusAcquisitionError(
                f"normalized content is not losslessly derived for {source.source_id}"
            )
    candidates_by_id = {item.candidate_id: item for item in manifest.candidates}
    for receipt in manifest.surface_receipts:
        receipt_candidates = [candidates_by_id[item] for item in receipt.candidate_ids]
        if candidate_inventory_sha256(receipt_candidates) != (
            receipt.candidate_inventory_sha256
        ):
            raise CorpusAcquisitionError(
                f"candidate inventory drift for {receipt.surface_id}"
            )

    return ReplayReceipt(
        manifest_sha256=_sha256(manifest_path.read_bytes()),
        aggregate_sha256=manifest.aggregate_sha256,
        source_count=len(manifest.sources),
        candidate_count=len(manifest.candidates),
        local_source_count=len(manifest.sources),
        remote_source_count=len(remote),
        source_bytes=manifest.source_bytes,
    )


def _verify_remote_source(source: CorpusSource, page: FetchedPage) -> None:
    if page.page_id != source.page_id:
        raise CorpusAcquisitionError(f"remote page ID drift for {source.source_id}")
    if page.canonical_title != source.canonical_title:
        raise CorpusAcquisitionError(
            f"remote canonical title drift for {source.source_id}"
        )
    if page.revision_timestamp != source.revision_timestamp.isoformat().replace(
        "+00:00", "Z"
    ):
        raise CorpusAcquisitionError(
            f"remote revision timestamp drift for {source.source_id}"
        )
    if page.mediawiki_sha1 != source.mediawiki_sha1:
        raise CorpusAcquisitionError(f"remote MediaWiki SHA-1 drift for {source.source_id}")
    if _sha256(page.content.encode("utf-8")) != source.raw_sha256:
        raise CorpusAcquisitionError(
            f"immutable remote content drift for {source.source_id}"
        )


def candidate_inventory_sha256(candidates: Iterable[CandidateRecord]) -> str:
    """Hash candidate identity and source text independent of list order."""

    payload = [
        {
            "candidate_id": item.candidate_id,
            "candidate_kind": item.candidate_kind,
            "source_locator": item.source_locator,
            "exact_source_text": item.exact_source_text,
            "linked_titles": item.linked_titles,
        }
        for item in sorted(candidates, key=lambda value: value.candidate_id)
    ]
    return _sha256(_canonical_json_bytes(payload))


def manifest_aggregate_sha256(manifest: RevolutionCorpusManifest) -> str:
    """Hash all manifest content except the self-referential digest field."""

    payload = manifest.model_dump(mode="json")
    payload.pop("aggregate_sha256", None)
    return _sha256(_canonical_json_bytes(payload))


def _persist_pages(
    *, pages: Iterable[FetchedPage], data_root: Path, retrieved_at: datetime
) -> list[CorpusSource]:
    sources: list[CorpusSource] = []
    for page in sorted(pages, key=lambda item: item.page_id):
        raw = page.content.encode("utf-8")
        normalized = normalize_wikitext(page.content).encode("utf-8")
        relative_dir = Path("pages") / str(page.page_id)
        raw_path = relative_dir / f"{page.revision_id}.wikitext"
        normalized_path = relative_dir / f"{page.revision_id}.txt"
        _atomic_write(data_root / raw_path, raw)
        _atomic_write(data_root / normalized_path, normalized)
        sources.append(
            CorpusSource(
                source_id=f"wiki_{page.page_id}",
                canonical_title=page.canonical_title,
                canonical_url=_wikipedia_url(page.canonical_title),
                page_id=page.page_id,
                revision_id=page.revision_id,
                revision_timestamp=page.revision_timestamp,  # type: ignore[arg-type]  # pydantic coerces ISO-8601 str to AwareDatetime at runtime
                redirect_lineage=list(page.redirect_lineage),
                mediawiki_sha1=page.mediawiki_sha1,
                content_bytes=len(raw),
                license_name="CC BY-SA 4.0",
                attribution=(
                    f'Wikipedia contributors, "{page.canonical_title}," '
                    f"revision {page.revision_id}."
                ),
                retrieved_at=retrieved_at,
                retrieval_method="mediawiki_action_api",
                retrieval_request_url=(
                    f"{API_URL}?action=query&prop=revisions&revids={page.revision_id}"
                    "&rvprop=ids%7Ctimestamp%7Csha1%7Ccontent&rvslots=main"
                    "&format=json&formatversion=2"
                ),
                raw_path=raw_path.as_posix(),
                raw_sha256=_sha256(raw),
                normalized_path=normalized_path.as_posix(),
                normalized_sha256=_sha256(normalized),
                lifecycle="acquired",
            )
        )
    return sources


def _reconcile_legacy_inputs(
    *,
    paths: list[Path],
    repository_root: Path,
    legacy_root: Path,
    source_id_by_title: dict[str, str],
    sources: dict[int, CorpusSource],
    requested_page_ids: dict[str, int],
) -> list[LegacyInputRecord]:
    records: list[LegacyInputRecord] = []
    for path in paths:
        content = path.read_bytes()
        inferred_title = _legacy_title(path)
        normalized_title = _normalize_title(inferred_title)
        source_id = source_id_by_title.get(normalized_title)
        matched_source_ids = [source_id] if source_id is not None else []
        exact = False
        if source_id is not None:
            source = sources[requested_page_ids[normalized_title]]
            exact = _sha256(content) in {source.raw_sha256, source.normalized_sha256}
        disposition: Literal["reconciled_exact", "legacy_unpinned"] = (
            "reconciled_exact" if exact else "legacy_unpinned"
        )
        rationale = (
            "Bytes exactly match the acquired immutable Wikipedia revision."
            if exact
            else "Convenience text lacks immutable revision custody or does not match the "
            "acquired revision; retained without overwrite and excluded from canonical custody."
        )
        records.append(
            LegacyInputRecord(
                path=_portable_legacy_path(path, repository_root, legacy_root),
                sha256=_sha256(content),
                inferred_title=inferred_title,
                matched_source_ids=matched_source_ids,
                disposition=disposition,
                rationale=rationale,
            )
        )
    return records


def _page_from_payload(
    page_payload: dict[str, Any], *, lineage: tuple[str, ...]
) -> FetchedPage:
    page_id = page_payload.get("pageid")
    title = page_payload.get("title")
    revisions = page_payload.get("revisions")
    if not isinstance(page_id, int) or not isinstance(title, str):
        raise CorpusAcquisitionError("MediaWiki page lacks canonical identity")
    if not isinstance(revisions, list) or len(revisions) != 1:
        raise CorpusAcquisitionError(f"MediaWiki page {title} lacks one revision")
    revision = revisions[0]
    if not isinstance(revision, dict):
        raise CorpusAcquisitionError(f"MediaWiki page {title} has malformed revision")
    revision_id = revision.get("revid")
    timestamp = revision.get("timestamp")
    mediawiki_sha1 = revision.get("sha1")
    slots = revision.get("slots")
    if not isinstance(slots, dict) or not isinstance(slots.get("main"), dict):
        raise CorpusAcquisitionError(f"MediaWiki page {title} lacks main content slot")
    content = slots["main"].get("content")
    if (
        not isinstance(revision_id, int)
        or not isinstance(timestamp, str)
        or not isinstance(mediawiki_sha1, str)
        or not isinstance(content, str)
    ):
        raise CorpusAcquisitionError(f"MediaWiki page {title} has incomplete custody")
    return FetchedPage(
        canonical_title=title,
        page_id=page_id,
        revision_id=revision_id,
        revision_timestamp=timestamp,
        mediawiki_sha1=mediawiki_sha1,
        content=content,
        redirect_lineage=lineage,
    )


def _title_edges(query: dict[str, Any]) -> dict[str, str]:
    edges: dict[str, str] = {}
    for key in ("normalized", "converted", "redirects"):
        records = query.get(key, [])
        if not isinstance(records, list):
            raise CorpusAcquisitionError(f"MediaWiki {key} mapping is malformed")
        for record in records:
            if not isinstance(record, dict):
                raise CorpusAcquisitionError(f"MediaWiki {key} record is malformed")
            source, target = record.get("from"), record.get("to")
            if isinstance(source, str) and isinstance(target, str):
                edges[source] = target
    return edges


def _follow_title_edges(title: str, edges: dict[str, str]) -> tuple[str, ...]:
    lineage = [_normalize_title(title)]
    seen = set(lineage)
    while lineage[-1] in edges:
        target = edges[lineage[-1]]
        if target in seen:
            raise CorpusAcquisitionError(f"redirect cycle for {title}: {lineage}")
        lineage.append(target)
        seen.add(target)
    return tuple(lineage)


def _merge_page_batches(*batches: PageBatch) -> PageBatch:
    pages: dict[int, FetchedPage] = {}
    requested: dict[str, int] = {}
    unavailable: set[str] = set()
    non_main: set[str] = set()
    for batch in batches:
        for page_id, page in batch.pages.items():
            existing = pages.get(page_id)
            if existing is not None and (
                existing.revision_id != page.revision_id or existing.content != page.content
            ):
                raise CorpusAcquisitionError(
                    f"inconsistent acquisition for page ID {page_id}"
                )
            if existing is not None:
                page = replace(
                    existing,
                    redirect_lineage=tuple(
                        sorted(set(existing.redirect_lineage) | set(page.redirect_lineage))
                    ),
                )
            pages[page_id] = page
        requested.update(batch.requested_page_ids)
        unavailable.update(batch.unavailable_titles)
        non_main.update(batch.non_main_titles)
    return PageBatch(
        pages=pages,
        requested_page_ids=requested,
        unavailable_titles=tuple(sorted(unavailable)),
        non_main_titles=tuple(sorted(non_main)),
    )


def _candidate_id(surface_id: str, kind: str, text: str, occurrence: int) -> str:
    digest = _sha256(f"{surface_id}\n{kind}\n{text}".encode("utf-8"))[:16]
    return f"candidate_{surface_id}_{digest}_{occurrence}"


def _title_from_wikipedia_url(surface: DiscoverySurface) -> str:
    parsed = urlparse(surface.url)
    prefix = "/wiki/"
    if parsed.scheme != "https" or parsed.netloc != "en.wikipedia.org":
        raise CorpusAcquisitionError(f"unsupported discovery URL: {surface.url}")
    if not parsed.path.startswith(prefix):
        raise CorpusAcquisitionError(f"discovery URL lacks /wiki/ title: {surface.url}")
    return _normalize_title(unquote(parsed.path[len(prefix) :]).replace("_", " "))


def _wikipedia_url(title: str) -> str:
    encoded = quote(title.replace(" ", "_"), safe="()_',-.~")
    return f"https://en.wikipedia.org/wiki/{encoded}"


def _legacy_title(path: Path) -> str:
    return path.stem.replace("_", " ").title()


def _portable_legacy_path(
    path: Path, repository_root: Path, legacy_root: Path
) -> str:
    try:
        return path.resolve().relative_to(repository_root.resolve()).as_posix()
    except ValueError:
        try:
            relative = path.resolve().relative_to(legacy_root.resolve()).as_posix()
        except ValueError as exc:
            raise CorpusAcquisitionError(
                f"legacy input is outside its declared root: {path}"
            ) from exc
        return f"external_legacy/{relative}"


def _normalize_title(title: str) -> str:
    normalized = title.replace("_", " ").strip()
    if not normalized:
        raise CorpusAcquisitionError("empty MediaWiki title")
    return normalized[0].upper() + normalized[1:]


def _collapse_whitespace(value: str) -> str:
    return " ".join(value.split())


def _require_mapping(payload: dict[str, Any], key: str) -> dict[str, Any]:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise CorpusAcquisitionError(f"MediaWiki response omitted {key}")
    return value


def _batches(values: list[Any], size: int) -> Iterable[list[Any]]:
    for start in range(0, len(values), size):
        yield values[start : start + size]


def _canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
