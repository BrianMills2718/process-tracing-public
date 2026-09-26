"""Pass 1: Extract causal graph from text."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextvars import copy_context
from dataclasses import dataclass
from pathlib import Path
from types import GenericAlias
from typing import Any, ClassVar, Literal

from llm_client import render_prompt
from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

from pt.llm import DEFAULT_MODEL, call_llm, task_max_prompt_tokens
from pt.pass_common import PROMPTS_DIR, optional_model_kwargs
from pt.schemas import (
    Actor,
    CausalEdge,
    DateConfidence,
    Event,
    Evidence,
    EvidenceType,
    ExtractionResult,
    Mechanism,
    SourceAnchorExclusion,
    SourceGenre,
    SourceSpan,
    SourceSpanAttribution,
    TextHypothesis,
    TraceProductionRelevance,
)
from pt.segmented_source import SegmentedSourceBundleV1

EXTRACTION_CHUNK_MAX_CHARS = 7_000
EXTRACTION_MAX_WORKERS = 3
EXTRACTION_CHECKPOINT_SCHEMA_VERSION = 3
STRUCTURE_CONSOLIDATION_MAX_CHARS = 500_000
# The shared client estimates ~4 characters per prompt token. The compact edge
# inventory must fit the edge task's declared prompt ceiling on its own; the
# shared forecast admission then enforces the full rendered prompt.
PROMPT_CHARS_PER_TOKEN_ESTIMATE = 4
FOCUSED_MAX_ACTORS_PER_CHUNK = 6
FOCUSED_MAX_EVENTS_PER_CHUNK = 6
FOCUSED_MAX_MECHANISMS_PER_CHUNK = 4
FOCUSED_MAX_EVIDENCE_PER_CHUNK = 6
FOCUSED_MAX_HYPOTHESES_PER_CHUNK = 3


def _load_inventory_checkpoint(
    path: Path,
    *,
    chunk_index: int,
    chunk_sha256: str,
    contract_sha256: str,
) -> ExtractionResult | None:
    """Load one exact chunk checkpoint, failing closed on stale bytes."""

    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError(f"invalid extraction checkpoint {path}: expected an object")
    expected = {
        "schema_version": EXTRACTION_CHECKPOINT_SCHEMA_VERSION,
        "chunk_index": chunk_index,
        "chunk_sha256": chunk_sha256,
        "contract_sha256": contract_sha256,
    }
    observed = {key: payload.get(key) for key in expected}
    if observed != expected:
        raise ValueError(
            f"stale extraction checkpoint {path}: expected {expected}, observed {observed}"
        )
    return ExtractionResult.model_validate(payload.get("inventory"))


def _write_inventory_checkpoint(
    path: Path,
    *,
    chunk_index: int,
    chunk_sha256: str,
    contract_sha256: str,
    inventory: ExtractionResult,
) -> None:
    """Atomically retain one completed extraction chunk for exact resume."""

    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": EXTRACTION_CHECKPOINT_SCHEMA_VERSION,
        "chunk_index": chunk_index,
        "chunk_sha256": chunk_sha256,
        "contract_sha256": contract_sha256,
        "inventory": inventory.model_dump(mode="json"),
    }
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    temporary.replace(path)


def normalize_source_anchor(value: str) -> str:
    """Normalize typography and whitespace without accepting paraphrases."""

    normalized = unicodedata.normalize("NFKC", value)
    translation_table: dict[int, str | int | None] = {
        ord("\u2018"): "'",
        ord("\u2019"): "'",
        ord("\u201c"): '"',
        ord("\u201d"): '"',
    }
    normalized = normalized.translate(translation_table)
    return " ".join(normalized.strip().strip("\"' ").split()).casefold()


def matching_source_span_ids(
    source_quote: str,
    source_spans: dict[str, str],
    admissible_span_ids: set[str] | frozenset[str],
) -> list[str]:
    """Return admissible immutable spans containing one normalized exact quote."""

    quote = normalize_source_anchor(source_quote)
    return sorted(
        span_id
        for span_id in admissible_span_ids
        if quote and quote in normalize_source_anchor(source_spans[span_id])
    )


# Plan 049 (ported from the 2026-09-24 doc-57 canary work): OCR'd archival scans
# put punctuation and hyphenation inside words ("Am.bassador", "re-\nceived") and
# substitute letters ("claining"). A model quoting the clean words has not
# paraphrased. Quotes of at least SCAN_TOLERANT_MIN_ALNUM letters/digits may match
# on letters and digits alone; quotes of at least SCAN_FUZZY_MIN_ALNUM may also
# differ by one edit per SCAN_FUZZY_CHARS_PER_EDIT. A paraphrase changes far more
# and still fails. The persisted quote is always the exact span slice.
SCAN_TOLERANT_MIN_ALNUM = 12
SCAN_FUZZY_MIN_ALNUM = 20
SCAN_FUZZY_CHARS_PER_EDIT = 20


def _closest_substring(pattern: str, text: str) -> tuple[int, int, int]:
    """Edit distance from ``pattern`` to its closest substring of ``text``.

    Returns (distance, start, end_exclusive) over ``text`` (Sellers' algorithm).
    """

    previous = [0] * (len(text) + 1)
    previous_start = list(range(len(text) + 1))
    for i in range(1, len(pattern) + 1):
        current = [i] + [0] * len(text)
        current_start = [0] * (len(text) + 1)
        for j in range(1, len(text) + 1):
            substitute = previous[j - 1] + (pattern[i - 1] != text[j - 1])
            delete = previous[j] + 1
            insert = current[j - 1] + 1
            best = min(substitute, delete, insert)
            current[j] = best
            if best == substitute:
                current_start[j] = previous_start[j - 1]
            elif best == delete:
                current_start[j] = previous_start[j]
            else:
                current_start[j] = current_start[j - 1]
        previous, previous_start = current, current_start
    end = min(range(len(text) + 1), key=lambda j: previous[j])
    return previous[end], previous_start[end], end


def _alnum_index(text: str) -> tuple[str, list[int]]:
    """Casefolded letters and digits of ``text`` with each one's original offset."""

    kept: list[str] = []
    offsets: list[int] = []
    for offset, char in enumerate(text):
        folded = unicodedata.normalize("NFKC", char).casefold()
        for piece in folded:
            if piece.isalnum():
                kept.append(piece)
                offsets.append(offset)
    return "".join(kept), offsets


def locate_scan_tolerant_quote(source_quote: str, span_text: str) -> str | None:
    """Return the verbatim span text a quote copies, ignoring scan noise.

    The quote is accepted only if its letters and digits appear in order inside
    the selected span (or, for long quotes, within the bounded edit budget);
    the returned text is the exact original slice of the span, never the
    model's wording.
    """

    quote_alnum, _ = _alnum_index(source_quote)
    if len(quote_alnum) < SCAN_TOLERANT_MIN_ALNUM:
        return None
    span_alnum, offsets = _alnum_index(span_text)
    start = span_alnum.find(quote_alnum)
    if start >= 0:
        end = start + len(quote_alnum)
    else:
        if len(quote_alnum) < SCAN_FUZZY_MIN_ALNUM or not span_alnum:
            return None
        distance, start, end = _closest_substring(quote_alnum, span_alnum)
        allowed = len(quote_alnum) // SCAN_FUZZY_CHARS_PER_EDIT
        if distance > allowed or end <= start:
            return None
    return span_text[offsets[start] : offsets[end - 1] + 1]


def verbatim_quote_in_span(source_quote: str, span_text: str) -> str | None:
    """Return the quote to persist when it is in the span, else None.

    An exact (typography/whitespace-normalized) quote is kept as written; a
    scan-tolerant match is replaced by the exact span slice it copies.
    """

    quote = normalize_source_anchor(source_quote)
    if quote and quote in normalize_source_anchor(span_text):
        return source_quote
    return locate_scan_tolerant_quote(source_quote, span_text)


def resolve_source_quote_span_id(
    source_quote: str,
    source_spans: dict[str, str],
    admissible_span_ids: set[str] | frozenset[str],
    *,
    item_label: str,
) -> str:
    """Resolve one exact quote to one admissible immutable source span."""

    matches = matching_source_span_ids(
        source_quote,
        source_spans,
        admissible_span_ids,
    )
    if len(matches) != 1:
        raise ValueError(
            f"{item_label} quote anchor does not identify exactly one admissible "
            f"source span; matches={matches}"
        )
    return matches[0]


@dataclass(frozen=True)
class QuoteAnchorFailure:
    item_key: str
    item_label: str
    claim: str
    source_quote: str
    matches: tuple[str, ...]


class QuoteAnchorResolutionError(ValueError):
    """One or more model-supplied anchors did not resolve uniquely."""

    def __init__(
        self,
        failures: list[QuoteAnchorFailure],
        *,
        resolved_anchors: dict[str, str] | None = None,
    ):
        self.failures = failures
        self.resolved_anchors = dict(resolved_anchors or {})
        detail = "; ".join(
            f"{item.item_label}: matches={list(item.matches)}" for item in failures
        )
        super().__init__(
            "quote anchors do not identify exactly one admissible source span: "
            + detail
        )


class _SourceQuoteRepairItemBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_key: str
    source_span_id: str = Field(
        description="Exact admissible immutable source-span ID selected for this claim."
    )
    source_quote: str = Field(
        min_length=8,
        description=(
            "Distinctive exact contiguous quote copied from one enumerated source "
            "span that entails the named claim."
        ),
    )


class _SourceQuoteRepairResponseBase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_item_keys: ClassVar[frozenset[str]] = frozenset()

    anchors: list[_SourceQuoteRepairItemBase]

    @model_validator(mode="after")
    def _complete_unique_keys(self) -> "_SourceQuoteRepairResponseBase":
        keys = [item.item_key for item in self.anchors]
        duplicates = sorted({key for key in keys if keys.count(key) > 1})
        if duplicates:
            raise ValueError(f"duplicate source-quote repair item keys: {duplicates}")
        missing = sorted(self.expected_item_keys - set(keys))
        extra = sorted(set(keys) - self.expected_item_keys)
        if missing or extra:
            raise ValueError(
                f"source-quote repair coverage mismatch: missing={missing}, extra={extra}"
            )
        return self


def _source_quote_repair_response_model(
    item_keys: list[str],
    admissible_span_ids: list[str],
) -> type[_SourceQuoteRepairResponseBase]:
    item_key_type: Any = Literal.__getitem__(tuple(item_keys))
    span_id_type: Any = Literal.__getitem__(tuple(admissible_span_ids))
    item_type = create_model(
        "SourceQuoteRepairItem",
        __base__=_SourceQuoteRepairItemBase,
        item_key=(
            item_key_type,
            Field(description="Exact failed item key supplied by the pipeline."),
        ),
        source_span_id=(
            span_id_type,
            Field(description="One exact admissible source-span ID from the prompt."),
        ),
    )
    response_model = create_model(
        "SourceQuoteRepairResponse",
        __base__=_SourceQuoteRepairResponseBase,
        anchors=(GenericAlias(list, item_type), ...),
    )
    response_model.expected_item_keys = frozenset(item_keys)
    return response_model


def repair_source_quote_anchors(
    failures: list[QuoteAnchorFailure],
    source_spans: dict[str, str],
    admissible_span_ids: set[str] | frozenset[str],
    *,
    model: str | None,
    trace_id: str,
) -> dict[str, str]:
    """Run one focused repair for unresolved quote anchors and verify it."""

    if not failures:
        return {}
    response_model = _source_quote_repair_response_model(
        [item.item_key for item in failures],
        sorted(admissible_span_ids),
    )
    messages = render_prompt(
        PROMPTS_DIR / "pass_source_anchor_repair.yaml",
        failed_items_json=json.dumps(
            [
                {
                    "item_key": item.item_key,
                    "item_label": item.item_label,
                    "claim": item.claim,
                    "rejected_quote": item.source_quote,
                    "prior_matches": list(item.matches),
                }
                for item in failures
            ],
            indent=2,
        ),
        source_spans=_format_source_spans(
            {span_id: source_spans[span_id] for span_id in sorted(admissible_span_ids)}
        ),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    response = call_llm(
        messages[0]["content"],
        response_model,
        task="process_tracing.source_anchor_repair",
        trace_id=trace_id,
        **kwargs,
    )
    anchors: dict[str, str] = {}
    unresolved: list[QuoteAnchorFailure] = []
    failure_by_key = {item.item_key: item for item in failures}
    for item in response.anchors:
        item_key = item.item_key
        source_quote = item.source_quote
        matches = matching_source_span_ids(
            source_quote,
            source_spans,
            admissible_span_ids,
        )
        if matches == [item.source_span_id]:
            anchors[item_key] = source_quote
            continue

        # The model made a copying error but selected a typed admissible span.
        # Preserve grounding by using that complete immutable span only when it
        # is itself unique in the admissible corpus.
        selected_span = source_spans[item.source_span_id]
        selected_matches = matching_source_span_ids(
            selected_span,
            source_spans,
            admissible_span_ids,
        )
        if selected_matches == [item.source_span_id]:
            anchors[item_key] = selected_span
        else:
            original = failure_by_key[item_key]
            unresolved.append(
                QuoteAnchorFailure(
                    item_key=item_key,
                    item_label=original.item_label,
                    claim=original.claim,
                    source_quote=selected_span,
                    matches=tuple(selected_matches),
                )
            )
    if unresolved:
        raise QuoteAnchorResolutionError(
            unresolved,
            resolved_anchors=anchors,
        )
    return anchors


def _quote_anchor_failures(
    bindings: list[tuple[str, str, str, str]],
    source_spans: dict[str, str],
    admissible_span_ids: set[str] | frozenset[str],
) -> list[QuoteAnchorFailure]:
    """Collect every unresolved anchor without losing the parsed stage output."""

    failures: list[QuoteAnchorFailure] = []
    for item_key, item_label, claim, source_quote in bindings:
        matches = matching_source_span_ids(
            source_quote,
            source_spans,
            admissible_span_ids,
        )
        if len(matches) != 1:
            failures.append(
                QuoteAnchorFailure(
                    item_key=item_key,
                    item_label=item_label,
                    claim=claim,
                    source_quote=source_quote,
                    matches=tuple(matches),
                )
            )
    return failures


class _StrictActor(Actor):
    model_config = ConfigDict(extra="forbid")


class _StrictEvent(Event):
    model_config = ConfigDict(extra="forbid")


class _StrictMechanism(Mechanism):
    model_config = ConfigDict(extra="forbid")


class _EvidenceSpanCandidateBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Unique evidence ID beginning with evi_")
    description: str
    source_span_id: str = Field(
        description="Exact ID of the one enumerated source span the quote is copied from."
    )
    source_quote: str = Field(
        min_length=8,
        description=(
            "Distinctive exact contiguous quote copied from the selected source "
            "span that entails the evidence description."
        ),
    )
    evidence_type: EvidenceType = "empirical"
    approximate_date: str | None = None
    normalized_year: int | None = Field(
        default=None,
        description=(
            "Gregorian/CE year for deterministic temporal comparison. Convert a "
            "non-Gregorian date only when safely inferable; negative for BCE, null "
            "when unresolved."
        ),
    )
    date_confidence: DateConfidence | None = None
    source_group: str | None = None
    source_genre: SourceGenre | None = None
    trace_production_relevance: TraceProductionRelevance | None = None


class _TextHypothesisSpanCandidateBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    description: str
    source_span_id: str = Field(
        description="Exact ID of the one enumerated source span the quote is copied from."
    )
    source_quote: str = Field(
        min_length=8,
        description=(
            "Distinctive exact contiguous quote copied from the selected source "
            "span that states or implies the causal claim."
        ),
    )


class _ExtractionInventoryResponseBase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allowed_span_source_ids: ClassVar[dict[str, frozenset[str]]] = {}
    source_span_texts: ClassVar[dict[str, str]] = {}
    admissible_source_span_ids: ClassVar[frozenset[str]] = frozenset()

    summary: str
    actors: list[_StrictActor] = Field(default_factory=list)
    events: list[_StrictEvent] = Field(default_factory=list)
    mechanisms: list[_StrictMechanism] = Field(default_factory=list)
    evidence: list[_EvidenceSpanCandidateBase] = Field(default_factory=list)
    hypotheses_in_text: list[_TextHypothesisSpanCandidateBase] = Field(
        default_factory=list
    )
    causal_edges: list[CausalEdge] = Field(default_factory=list, max_length=0)

    @model_validator(mode="after")
    def _unique_candidate_ids(self) -> "_ExtractionInventoryResponseBase":
        typed_ids = {
            "actor": [item.id for item in self.actors],
            "event": [item.id for item in self.events],
            "mechanism": [item.id for item in self.mechanisms],
            "evidence": [item.id for item in self.evidence],
            "text hypothesis": [item.id for item in self.hypotheses_in_text],
        }
        for label, ids in typed_ids.items():
            duplicates = sorted({item_id for item_id in ids if ids.count(item_id) > 1})
            if duplicates:
                raise ValueError(f"duplicate {label} ids: {duplicates}")
        owners: dict[str, list[str]] = {}
        for label, ids in typed_ids.items():
            for item_id in ids:
                owners.setdefault(item_id, []).append(label)
        collisions = {
            item_id: labels for item_id, labels in owners.items() if len(labels) > 1
        }
        if collisions:
            raise ValueError(f"extraction node ids collide across types: {collisions}")

        return self


def _extraction_response_model(
    source_spans: dict[str, str],
    source_packet_ids: list[str] | None,
    span_source_ids: dict[str, set[str]] | None = None,
    *,
    focused: bool = False,
) -> type[_ExtractionInventoryResponseBase]:
    """Bind producer quotes to unique admissible spans and packet provenance."""

    if not source_spans:
        raise ValueError("extraction requires at least one source span")
    if source_packet_ids and span_source_ids is None:
        raise ValueError(
            "source-packet extraction requires deterministic source-span attribution"
        )
    if span_source_ids is not None:
        known_source_ids = set(source_packet_ids or [])
        mapped_source_ids = {
            source_id
            for allowed_ids in span_source_ids.values()
            for source_id in allowed_ids
        }
        unknown_source_ids = sorted(mapped_source_ids - known_source_ids)
        if unknown_source_ids:
            raise ValueError(
                "source-span attribution references unknown packet source IDs: "
                f"{unknown_source_ids}"
            )
        admissible_span_ids = [
            span_id
            for span_id in source_spans
            if len(span_source_ids.get(span_id, set())) == 1
        ]
        if not admissible_span_ids:
            raise ValueError(
                "extraction chunk has no unambiguously attributed packet source spans"
            )
    else:
        admissible_span_ids = list(source_spans)
    span_id_type: Any = Literal.__getitem__(tuple(admissible_span_ids))
    span_id_field = (
        span_id_type,
        Field(
            description=(
                "Exact ID of the one admissible enumerated source span the quote "
                "is copied from."
            )
        ),
    )
    evidence_type = create_model(
        "EvidenceSpanCandidate",
        __base__=_EvidenceSpanCandidateBase,
        source_span_id=span_id_field,
    )
    text_hypothesis_type = create_model(
        "TextHypothesisSpanCandidate",
        __base__=_TextHypothesisSpanCandidateBase,
        source_span_id=span_id_field,
    )
    focused_fields: dict[str, Any] = {}
    if focused:
        focused_fields = {
            "actors": (
                list[_StrictActor],
                Field(default_factory=list, max_length=FOCUSED_MAX_ACTORS_PER_CHUNK),
            ),
            "events": (
                list[_StrictEvent],
                Field(default_factory=list, max_length=FOCUSED_MAX_EVENTS_PER_CHUNK),
            ),
            "mechanisms": (
                list[_StrictMechanism],
                Field(default_factory=list, max_length=FOCUSED_MAX_MECHANISMS_PER_CHUNK),
            ),
        }
    response_model = create_model(
        "ExtractionInventoryResponse",
        __base__=_ExtractionInventoryResponseBase,
        evidence=(
            GenericAlias(list, evidence_type),
            Field(
                default_factory=list,
                max_length=(FOCUSED_MAX_EVIDENCE_PER_CHUNK if focused else None),
            ),
        ),
        hypotheses_in_text=(
            GenericAlias(list, text_hypothesis_type),
            Field(
                default_factory=list,
                max_length=(FOCUSED_MAX_HYPOTHESES_PER_CHUNK if focused else None),
            ),
        ),
        **focused_fields,
    )
    response_model.allowed_span_source_ids = {
        span_id: frozenset(source_ids)
        for span_id, source_ids in (span_source_ids or {}).items()
    }
    response_model.source_span_texts = dict(source_spans)
    response_model.admissible_source_span_ids = frozenset(admissible_span_ids)
    return response_model


def _source_span_map(text: str, chunk_index: int) -> dict[str, str]:
    """Enumerate immutable paragraph-level spans for one extraction chunk."""

    paragraphs = [
        item.strip() for item in re.split(r"\n[ \t]*\n", text) if item.strip()
    ]
    if not paragraphs and text.strip():
        paragraphs = [text.strip()]
    return {
        f"span_c{chunk_index:02d}_{index:03d}": paragraph
        for index, paragraph in enumerate(paragraphs, start=1)
    }


def _format_source_spans(source_spans: dict[str, str]) -> str:
    """Render stable source-span IDs beside the exact immutable passage text."""

    return "\n\n".join(
        f"[{span_id}]\n{source_text}" for span_id, source_text in source_spans.items()
    )


def _source_span_records(
    source_spans: dict[str, str],
    source_packet_markers: dict[str, list[str]] | None,
    initial_source_ids: list[str] | None = None,
) -> list[SourceSpan]:
    """Attach deterministic packet-marker context to immutable source spans."""

    active_source_ids: list[str] = list(initial_source_ids or [])

    def _has_canonical_boundary(source_id: str) -> bool:
        if source_packet_markers is None:
            return False
        expected = f"[source {source_id}]".casefold()
        return any(
            marker.strip().casefold() == expected
            for marker in source_packet_markers.get(source_id, [])
        )

    records: list[SourceSpan] = []
    for span_id, source_text in source_spans.items():
        attribution: SourceSpanAttribution
        if source_packet_markers is None:
            allowed_source_ids: list[str] = []
            attribution = "unpacketized"
        else:
            lowered = source_text.casefold()
            marker_offsets = {
                source_id: min(offsets)
                for source_id, markers in source_packet_markers.items()
                if (
                    offsets := [
                        lowered.find(marker.strip().casefold())
                        for marker in markers
                        if marker.strip()
                        and lowered.find(marker.strip().casefold()) >= 0
                    ]
                )
            }
            earliest_offset = min(marker_offsets.values(), default=None)
            # The leading marker owns the passage; later source mentions are
            # cross-references. A tie remains ambiguous and is excluded below.
            explicit_source_ids = [
                source_id
                for source_id, offset in marker_offsets.items()
                if offset == earliest_offset
            ]
            if explicit_source_ids:
                active_source_ids = explicit_source_ids
                allowed_source_ids = explicit_source_ids
                attribution = "explicit_marker"
            elif active_source_ids and all(
                _has_canonical_boundary(source_id)
                for source_id in active_source_ids
            ):
                # Canonical packet boundaries establish source custody until the
                # next explicit boundary. Official records commonly contain
                # short document titles and page headings that must not erase it.
                allowed_source_ids = list(active_source_ids)
                attribution = "carried_marker_context"
            elif _looks_like_section_heading(source_text):
                active_source_ids = []
                allowed_source_ids = []
                attribution = "unassigned"
            elif active_source_ids:
                allowed_source_ids = list(active_source_ids)
                attribution = "carried_marker_context"
            else:
                allowed_source_ids = []
                attribution = "unassigned"
        records.append(
            SourceSpan(
                id=span_id,
                source_text=source_text,
                source_text_sha256=hashlib.sha256(
                    source_text.encode("utf-8")
                ).hexdigest(),
                allowed_source_ids=allowed_source_ids,
                attribution=attribution,
            )
        )
    return records


def _looks_like_section_heading(source_text: str) -> bool:
    """Identify short plain-text section boundaries that end carried attribution."""

    compact = " ".join(source_text.split())
    return (
        bool(compact)
        and len(compact) <= 100
        and len(compact.split()) <= 12
        and compact[-1] not in ".!?;:"
    )


def _selected_span_anchor_exclusions(
    response: _ExtractionInventoryResponseBase,
    source_spans: dict[str, str],
) -> list[SourceAnchorExclusion]:
    """Check each quote inside the span its producer selected; no search, no repair.

    The response schema already restricts ``source_span_id`` to admissible
    spans, so identity is structural. The only remaining failure is a quote that
    is not a contiguous (typography/whitespace-normalized) substring of the
    selected immutable span, even allowing for bounded scan noise. Such items
    are withheld with their full claim, not repaired by another model call.
    """

    exclusions: list[SourceAnchorExclusion] = []
    bindings = [
        *[
            (
                f"evidence:{item.id}",
                f"evidence {item.id}",
                item.description,
                item.source_quote,
                item.source_span_id,
            )
            for item in response.evidence
        ],
        *[
            (
                f"text_hypothesis:{item.id}",
                f"text hypothesis {item.id}",
                item.description,
                item.source_quote,
                item.source_span_id,
            )
            for item in response.hypotheses_in_text
        ],
    ]
    for item_key, item_label, claim, source_quote, span_id in bindings:
        if span_id not in response.admissible_source_span_ids:
            raise ValueError(
                f"{item_label} selected inadmissible source span {span_id!r}"
            )
        if verbatim_quote_in_span(source_quote, source_spans[span_id]) is not None:
            continue
        exclusions.append(
            SourceAnchorExclusion(
                item_key=item_key,
                item_label=item_label,
                claim=claim,
                rejected_quote=source_quote,
                matching_source_span_ids=matching_source_span_ids(
                    source_quote,
                    source_spans,
                    response.admissible_source_span_ids,
                ),
                selected_source_span_id=span_id,
                reason="quote_not_in_selected_span",
            )
        )
    return exclusions


def _materialize_inventory(
    response: _ExtractionInventoryResponseBase,
    source_spans: dict[str, str],
    source_span_records: list[SourceSpan] | None = None,
    *,
    default_source_id: str | None = None,
) -> ExtractionResult:
    """Materialize selected spans; withhold items whose quote is not in that span."""

    source_anchor_exclusions = _selected_span_anchor_exclusions(
        response,
        source_spans,
    )
    excluded_keys = {item.item_key for item in source_anchor_exclusions}
    payload = response.model_dump()
    span_records_by_id = {
        item.id: item
        for item in (
            source_span_records
            if source_span_records is not None
            else _source_span_records(source_spans, None)
        )
    }

    def grounded_values(candidate: BaseModel) -> dict[str, Any]:
        values = candidate.model_dump()
        span_id = values["source_span_id"]
        verbatim = verbatim_quote_in_span(values["source_quote"], source_spans[span_id])
        if verbatim is None:
            raise ValueError(
                f"{values['id']} quote is not located in its selected span {span_id}"
            )
        values["source_quote"] = verbatim
        values["source_text"] = source_spans[span_id]
        allowed_source_ids = span_records_by_id[span_id].allowed_source_ids
        values["source_id"] = (
            allowed_source_ids[0]
            if len(allowed_source_ids) == 1
            else default_source_id
        )
        return values

    payload["evidence"] = [
        grounded_values(item)
        for item in response.evidence
        if f"evidence:{item.id}" not in excluded_keys
    ]
    payload["hypotheses_in_text"] = [
        grounded_values(item)
        for item in response.hypotheses_in_text
        if f"text_hypothesis:{item.id}" not in excluded_keys
    ]
    payload["causal_edges"] = []
    payload["source_spans"] = [
        item.model_dump() for item in (span_records_by_id.values())
    ]
    payload["source_anchor_exclusions"] = [
        item.model_dump() for item in source_anchor_exclusions
    ]
    return ExtractionResult.model_validate(payload)


def _withhold_structure_from_partially_grounded_inventory(
    inventory: ExtractionResult,
) -> ExtractionResult:
    """Prevent an excluded claim from surviving through ungrounded node suggestions."""

    if not inventory.source_anchor_exclusions:
        return inventory
    payload = inventory.model_dump()
    payload.update(
        summary=(
            "System note: free-form process-node suggestions were withheld because "
            "one or more extraction items failed deterministic selected-span "
            "quote validation; "
            "independently grounded evidence and text hypotheses were retained."
        ),
        actors=[],
        events=[],
        mechanisms=[],
        causal_edges=[],
    )
    return ExtractionResult.model_validate(payload)


class _CausalEdgesResponseBase(BaseModel):
    """Shared strict checks for the dynamically typed edge response."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _no_self_loops_or_duplicates(self) -> "_CausalEdgesResponseBase":
        edges = getattr(self, "causal_edges", [])
        self_loops = [
            edge.source_id for edge in edges if edge.source_id == edge.target_id
        ]
        if self_loops:
            raise ValueError(f"causal edges cannot be self-loops: {sorted(self_loops)}")
        keys = [
            (edge.source_id, edge.target_id, edge.relationship.strip())
            for edge in edges
        ]
        duplicates = sorted({key for key in keys if keys.count(key) > 1})
        if duplicates:
            raise ValueError(f"duplicate causal edges: {duplicates}")
        duplicate_support = {
            f"{edge.source_id}->{edge.target_id}": sorted(
                {
                    evidence_id
                    for evidence_id in edge.support_evidence_ids
                    if edge.support_evidence_ids.count(evidence_id) > 1
                }
            )
            for edge in edges
            if len(edge.support_evidence_ids) != len(set(edge.support_evidence_ids))
        }
        if duplicate_support:
            raise ValueError(
                f"causal edges contain duplicate support evidence ids: {duplicate_support}"
            )
        return self


class _GroundedCausalEdgeCandidateBase(BaseModel):
    """Fresh edge producer contract; materialized as a public CausalEdge."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    target_id: str
    relationship: str
    support_evidence_ids: list[str] = Field(
        min_length=1,
        description=(
            "One or more exact evidence IDs whose immutable source spans support "
            "this process relationship."
        ),
    )


def _causal_edge_endpoint_ids(extraction: ExtractionResult) -> list[str]:
    """Return fresh-producer endpoints that can appear in the rendered causal graph."""

    return [
        *[actor.id for actor in extraction.actors],
        *[event.id for event in extraction.events],
        *[mechanism.id for mechanism in extraction.mechanisms],
        *[evidence.id for evidence in extraction.evidence],
    ]


def _causal_edge_response_model(
    extraction: ExtractionResult,
) -> type[_CausalEdgesResponseBase]:
    """Constrain every fresh causal-edge endpoint to the accepted inventory."""

    endpoint_ids = _causal_edge_endpoint_ids(extraction)
    evidence_ids = [item.id for item in extraction.evidence]
    if not endpoint_ids or not evidence_ids:
        edge_type: Any = _GroundedCausalEdgeCandidateBase
        max_length = 0
    else:
        endpoint_type: Any = Literal.__getitem__(tuple(endpoint_ids))
        evidence_id_type: Any = Literal.__getitem__(tuple(evidence_ids))
        edge_type = create_model(
            "GroundedCausalEdge",
            __base__=_GroundedCausalEdgeCandidateBase,
            source_id=(
                endpoint_type,
                Field(description="Exact source node ID from the accepted inventory."),
            ),
            target_id=(
                endpoint_type,
                Field(description="Exact target node ID from the accepted inventory."),
            ),
            support_evidence_ids=(
                GenericAlias(list, evidence_id_type),
                Field(
                    min_length=1,
                    description=(
                        "Exact accepted evidence IDs whose source spans support this edge."
                    ),
                ),
            ),
        )
        max_length = None

    field: Any = Field(
        default_factory=list,
        max_length=max_length,
        description="Directed causal/process relationships among accepted inventory nodes.",
    )
    response_model = create_model(
        "CausalEdgesResponse",
        __base__=_CausalEdgesResponseBase,
        causal_edges=(GenericAlias(list, edge_type), field),
    )
    return response_model


def _causal_edge_inventory(extraction: ExtractionResult) -> dict[str, object]:
    """Build the accepted-node edge inventory without any source body.

    Evidence carries its description, exact short quote anchor, and immutable
    source/span IDs. The full span text is never repeated per item, so the
    payload grows with accepted node metadata rather than source-body size.
    """

    return {
        "actors": [
            {"id": item.id, "name": item.name, "description": item.description}
            for item in extraction.actors
        ],
        "events": [
            {"id": item.id, "description": item.description, "date": item.date}
            for item in extraction.events
        ],
        "mechanisms": [
            {"id": item.id, "description": item.description}
            for item in extraction.mechanisms
        ],
        "evidence": [
            {
                "id": item.id,
                "description": item.description,
                "source_quote": item.source_quote,
                "source_span_id": item.source_span_id,
                "source_id": item.source_id,
                "approximate_date": item.approximate_date,
            }
            for item in extraction.evidence
        ],
    }


def _compact_causal_edge_inventory_json(
    extraction: ExtractionResult,
    *,
    max_chars: int | None = None,
) -> str:
    """Render the compact edge inventory, failing before dispatch above its ceiling."""

    ceiling = (
        max_chars
        if max_chars is not None
        else task_max_prompt_tokens("process_tracing.extract_edges")
        * PROMPT_CHARS_PER_TOKEN_ESTIMATE
    )
    if ceiling <= 0:
        raise ValueError("causal-edge inventory max_chars must be greater than 0")
    compact = json.dumps(
        _causal_edge_inventory(extraction),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    if len(compact) > ceiling:
        raise ValueError(
            "compact causal-edge inventory exceeds the edge prompt ceiling before "
            f"provider dispatch: {len(compact)} > {ceiling} characters; "
            "hierarchical edge batching is required"
        )
    return compact


def _split_extraction_chunks(
    text: str,
    *,
    max_chars: int = EXTRACTION_CHUNK_MAX_CHARS,
) -> list[str]:
    """Split long corpora at paragraph boundaries without rewriting source text."""

    if max_chars <= 0:
        raise ValueError("extraction chunk max_chars must be greater than 0")
    paragraphs = [
        item.strip() for item in re.split(r"\n[ \t]*\n", text) if item.strip()
    ]
    if not paragraphs:
        return [text]

    units: list[str] = []
    for paragraph in paragraphs:
        remaining = paragraph
        while len(remaining) > max_chars:
            split_at = remaining.rfind(" ", 0, max_chars + 1)
            if split_at <= 0:
                split_at = max_chars
            units.append(remaining[:split_at].strip())
            remaining = remaining[split_at:].strip()
        if remaining:
            units.append(remaining)

    chunks: list[str] = []
    current: list[str] = []
    current_length = 0
    for paragraph in units:
        added_length = len(paragraph) + (2 if current else 0)
        if current and current_length + added_length > max_chars:
            chunks.append("\n\n".join(current))
            current = []
            current_length = 0
        current.append(paragraph)
        current_length += len(paragraph) + (2 if len(current) > 1 else 0)
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def _source_marker_only_chunk(
    text: str,
    source_packet_markers: dict[str, list[str]] | None,
) -> bool:
    """Return whether a chunk contains provenance markers and no source body."""

    if not source_packet_markers:
        return False
    normalized_markers = {
        " ".join(marker.split()).casefold()
        for markers in source_packet_markers.values()
        for marker in markers
        if marker.strip()
    }
    paragraphs = [
        " ".join(item.split()).casefold()
        for item in re.split(r"\n[ \t]*\n", text)
        if item.strip()
    ]
    return bool(paragraphs) and all(
        paragraph in normalized_markers for paragraph in paragraphs
    )


def _namespace_chunk_inventory(
    extraction: ExtractionResult,
    chunk_index: int,
) -> ExtractionResult:
    """Make accepted chunk IDs globally unique before deterministic merging."""

    scoped = extraction.model_copy(deep=True)
    prefix = f"c{chunk_index:02d}_"
    replacements: dict[str, str] = {}
    for collection in (
        scoped.actors,
        scoped.events,
        scoped.mechanisms,
        scoped.evidence,
        scoped.hypotheses_in_text,
    ):
        for item in collection:
            old_id = item.id
            item.id = f"{prefix}{old_id}"
            replacements[old_id] = item.id
    for edge in scoped.causal_edges:
        edge.source_id = replacements.get(edge.source_id, edge.source_id)
        edge.target_id = replacements.get(edge.target_id, edge.target_id)
    for exclusion in scoped.source_anchor_exclusions:
        category, separator, item_id = exclusion.item_key.partition(":")
        if separator:
            namespaced_id = replacements.get(item_id, prefix + item_id)
            exclusion.item_key = f"{category}:{namespaced_id}"
    return ExtractionResult.model_validate(scoped.model_dump())


def _structure_response_model(
    reserved_ids: set[str],
) -> type[ExtractionResult]:
    """Create the structure-only consolidation contract for accepted chunk evidence."""

    class ExtractionStructureResponse(ExtractionResult):
        model_config = ConfigDict(extra="forbid")
        evidence: list[Evidence] = Field(default_factory=list, max_length=0)
        hypotheses_in_text: list[TextHypothesis] = Field(
            default_factory=list,
            max_length=0,
        )
        causal_edges: list[CausalEdge] = Field(default_factory=list, max_length=0)
        source_spans: list[SourceSpan] = Field(default_factory=list, max_length=0)
        @model_validator(mode="after")
        def _no_reserved_id_collisions(self) -> "ExtractionStructureResponse":
            produced_ids = {
                *[item.id for item in self.actors],
                *[item.id for item in self.events],
                *[item.id for item in self.mechanisms],
            }
            collisions = sorted(produced_ids & reserved_ids)
            if collisions:
                raise ValueError(
                    "consolidated process-node ids collide with retained evidence or "
                    f"text-hypothesis ids: {collisions}"
                )
            return self

    ExtractionStructureResponse.__name__ = "ExtractionStructureResponse"
    # Exclusions are deterministic consumer output, never model-produced structure.
    # Remove the inherited field so the structured-call contract remains byte-for-byte
    # replayable with pre-exclusion traces.
    ExtractionStructureResponse.model_fields.pop("source_anchor_exclusions")
    ExtractionStructureResponse.model_rebuild(force=True)
    return ExtractionStructureResponse


def _validate_structure_response(
    response: BaseModel,
    structure_model: type[ExtractionResult],
) -> ExtractionResult:
    """Accept only an empty legacy echo of the consumer-owned exclusion field."""

    payload = response.model_dump()
    model_exclusions = payload.pop("source_anchor_exclusions", None)
    if model_exclusions not in (None, []):
        raise ValueError(
            "structure consolidation cannot author source-anchor exclusions"
        )
    return structure_model.model_validate(payload)


def _structure_consolidation_input(
    inventories: list[ExtractionResult],
    *,
    compact_evidence: bool = False,
) -> dict[str, object]:
    """Expose accepted chunk suggestions and grounded traces without raw packet metadata."""

    return {
        "chunk_summaries": [item.summary for item in inventories],
        "actor_suggestions": [
            actor.model_dump()
            for inventory in inventories
            for actor in inventory.actors
        ],
        "event_suggestions": [
            event.model_dump()
            for inventory in inventories
            for event in inventory.events
        ],
        "mechanism_suggestions": [
            mechanism.model_dump()
            for inventory in inventories
            for mechanism in inventory.mechanisms
        ],
        "accepted_evidence": [
            {
                "id": evidence.id,
                "description": evidence.description,
                **(
                    {
                        "source_span_id": evidence.source_span_id,
                    }
                    if compact_evidence
                    else {"source_text": evidence.source_text}
                ),
                "source_id": evidence.source_id,
                "approximate_date": evidence.approximate_date,
                "normalized_year": evidence.normalized_year,
            }
            for inventory in inventories
            for evidence in inventory.evidence
        ],
        "accepted_text_hypotheses": [
            (
                {
                    "id": hypothesis.id,
                    "description": hypothesis.description,
                    "source_span_id": hypothesis.source_span_id,
                    "source_id": hypothesis.source_id,
                }
                if compact_evidence
                else hypothesis.model_dump()
            )
            for inventory in inventories
            for hypothesis in inventory.hypotheses_in_text
        ],
    }


def _bounded_structure_consolidation_json(
    inventories: list[ExtractionResult],
    *,
    max_chars: int = STRUCTURE_CONSOLIDATION_MAX_CHARS,
) -> tuple[str, bool]:
    """Render full context when safe, otherwise remove repeated immutable bodies."""

    if max_chars <= 0:
        raise ValueError("structure consolidation max_chars must be greater than 0")
    full = json.dumps(_structure_consolidation_input(inventories), indent=2)
    if len(full) <= max_chars:
        return full, False
    compact = json.dumps(
        _structure_consolidation_input(inventories, compact_evidence=True),
        indent=2,
    )
    if len(compact) > max_chars:
        raise ValueError(
            "compact structure consolidation exceeds the context-safe transport "
            f"boundary: {len(compact)} > {max_chars} characters; hierarchical "
            "structure batching is required"
        )
    return compact, True


def _merge_chunk_inventories(
    inventories: list[ExtractionResult],
    structure: ExtractionResult,
) -> ExtractionResult:
    """Combine immutable grounded claims with the consolidated process structure."""

    payload = structure.model_dump()
    payload["evidence"] = [
        evidence.model_dump()
        for inventory in inventories
        for evidence in inventory.evidence
    ]
    payload["hypotheses_in_text"] = [
        hypothesis.model_dump()
        for inventory in inventories
        for hypothesis in inventory.hypotheses_in_text
    ]
    payload["causal_edges"] = []
    payload["source_spans"] = [
        source_span.model_dump()
        for inventory in inventories
        for source_span in inventory.source_spans
    ]
    payload["source_anchor_exclusions"] = [
        exclusion.model_dump()
        for inventory in inventories
        for exclusion in inventory.source_anchor_exclusions
    ]
    return ExtractionResult.model_validate(payload)


def _ascii_id(raw: str) -> str:
    """Normalize an LLM-assigned id to an ASCII-safe identifier.

    Non-ASCII characters (e.g. 'é' in 'evi_levée_...') get mangled when ids round-trip
    through later LLM calls, which then fails the fail-loud id-matching in pass_test.
    Strip accents and restrict to [A-Za-z0-9_].
    """
    decomposed = unicodedata.normalize("NFKD", raw)
    ascii_str = decomposed.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", ascii_str).strip("_")
    return cleaned or "id"


def _sanitize_evidence_ids(extraction: ExtractionResult) -> ExtractionResult:
    """Make evidence ids ASCII-safe and unique so they survive later LLM round-trips."""
    seen: set[str] = set()
    replacements: dict[str, str] = {}
    for ev in extraction.evidence:
        old_id = ev.id
        new_id = _ascii_id(ev.id)
        if new_id in seen:
            suffix = 2
            while f"{new_id}_{suffix}" in seen:
                suffix += 1
            new_id = f"{new_id}_{suffix}"
        seen.add(new_id)
        ev.id = new_id
        replacements[old_id] = new_id
    for edge in extraction.causal_edges:
        edge.source_id = replacements.get(edge.source_id, edge.source_id)
        edge.target_id = replacements.get(edge.target_id, edge.target_id)
    return extraction


def run_extract(
    text: str,
    *,
    model: str | None = None,
    analysis_focus_context: str | None = None,
    source_packet_context: str | None = None,
    source_packet_ids: list[str] | None = None,
    source_packet_markers: dict[str, list[str]] | None = None,
    segmented_source: SegmentedSourceBundleV1 | None = None,
    trace_id: str | None = None,
    checkpoint_dir: str | Path | None = None,
    max_workers: int = EXTRACTION_MAX_WORKERS,
) -> ExtractionResult:
    """Extract causal graph from text.

    Args:
        analysis_focus_context: Optional frozen analytical scope for a targeted
            evaluation. The full corpus is still scanned chunk by chunk, but
            extraction is exhaustive relative to the named tests rather than
            unrelated content.
        source_packet_context: Optional accepted source-packet contract text.
            When present, extraction must use it as source-scope guidance while
            still extracting evidence only from the input text itself.
        segmented_source: Optional validated producer-owned source partition.
            Its primary atoms replace anonymous character chunks; segment and
            atom metadata remain lineage and never become evidence.
        checkpoint_dir: Optional durable directory for completed chunk
            inventories. Exact chunk hashes permit safe resume after failure.
        max_workers: Maximum concurrent chunk inventories. Output order remains
            deterministic and every completed chunk is checkpointed separately.
    """
    if (
        isinstance(max_workers, bool)
        or not isinstance(max_workers, int)
        or max_workers < 1
    ):
        raise ValueError("max_workers must be a positive integer")
    if trace_id is None:
        trace_id = hashlib.sha256(text.encode()).hexdigest()[:8]
    if source_packet_context:
        source_packet_block = (
            "## Accepted source-packet contract\n\n"
            "The analyst supplied this source packet before extraction. Use it "
            "to preserve source coverage, source genre, observability limits, "
            "and exact text markers. Packet metadata is NOT evidence by itself: "
            "each extracted item must still select an immutable source span from "
            "the input below.\n\n"
            f"{source_packet_context.strip()}"
        )
    else:
        source_packet_block = ""
    analysis_focus_block = (
        "## Accepted analytical focus\n\n"
        "This is a targeted source scan. Scan every corpus chunk, but define "
        "comprehensive extraction relative to the accepted focus below. "
        "Extract every distinct source-supported observation that bears on a "
        "named claim or prediction, the temporal or causal links connecting those "
        "observations, a rival alternative, or a source-production limitation "
        "needed to interpret them. Do not extract unrelated routine business, "
        "repeated rhetoric, or every named actor merely because it appears. Do "
        "not exhaustively inventory the chunk: retain at most 6 actors, 6 events, "
        "4 mechanisms, 6 evidence items, and 3 source-stated hypotheses, choosing "
        "the items with the greatest discriminatory value for the accepted focus. "
        "Do not infer absence from omission. The focus narrows relevance; it does "
        "not authorize favorable selection or importing facts outside the "
        "enumerated source spans.\n\n"
        f"{analysis_focus_context.strip()}"
        if analysis_focus_context
        else ""
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    extraction_units: list[tuple[str, dict[str, str], str | None]]
    if segmented_source is None:
        extraction_units = [
            (chunk, _source_span_map(chunk, index), None)
            for index, chunk in enumerate(_split_extraction_chunks(text), start=1)
        ]
    else:
        source_text = "".join(
            atom.exact_text for atom in segmented_source.source_document.atoms
        )
        if text != source_text:
            raise ValueError("segmented source atoms do not reconstruct pipeline input")
        atom_by_id = {
            atom.atom_id: atom for atom in segmented_source.source_document.atoms
        }
        extraction_units = [
            (
                unit.exact_text,
                {
                    atom_id: atom_by_id[atom_id].exact_text
                    for atom_id in unit.atom_ids
                },
                unit.segment_id,
            )
            for unit in segmented_source.work_units
        ]
    prepared_units: list[
        tuple[int, str, dict[str, str], str | None, list[SourceSpan]]
    ] = []
    active_packet_source_ids: list[str] = []
    for chunk_index, (chunk, source_spans, segment_id) in enumerate(
        extraction_units, start=1
    ):
        source_span_records = _source_span_records(
            source_spans,
            source_packet_markers,
            active_packet_source_ids,
        )
        if source_packet_markers is not None:
            active_packet_source_ids = (
                list(source_span_records[-1].allowed_source_ids)
                if source_span_records
                else []
            )
        if _source_marker_only_chunk(chunk, source_packet_markers):
            continue
        prepared_units.append(
            (chunk_index, chunk, source_spans, segment_id, source_span_records)
        )

    def extract_one_unit(
        prepared: tuple[int, str, dict[str, str], str | None, list[SourceSpan]],
    ) -> tuple[int, ExtractionResult]:
        chunk_index, chunk, source_spans, segment_id, source_span_records = prepared
        chunk_sha256 = hashlib.sha256(chunk.encode("utf-8")).hexdigest()
        checkpoint_path = (
            Path(checkpoint_dir) / f"inventory-{chunk_index:04d}.json"
            if checkpoint_dir is not None
            else None
        )
        chunk_scope_block = (
            "## Corpus chunk scope\n\n"
            f"This is {'producer segment ' + segment_id if segment_id else 'chunk'} "
            f"{chunk_index} of {len(extraction_units)}. Extract only claims and "
            "process elements present in this chunk. Do not try to reconstruct omitted "
            "chunks from general knowledge. Segment and atom identifiers are source "
            "custody metadata, not observations or causal evidence. Cross-unit "
            "consolidation happens only after every unit passes validation."
            if len(extraction_units) > 1 or segmented_source is not None
            else ""
        )
        messages = render_prompt(
            PROMPTS_DIR / "pass1_extract.yaml",
            text=_format_source_spans(source_spans),
            analysis_focus_block=analysis_focus_block,
            source_packet_block=source_packet_block,
            chunk_scope_block=chunk_scope_block,
        )
        response_model = _extraction_response_model(
            source_spans,
            source_packet_ids,
            {span.id: set(span.allowed_source_ids) for span in source_span_records}
            if source_packet_markers is not None
            else None,
            focused=analysis_focus_context is not None,
        )
        contract_payload = {
            "messages": messages,
            "model": model or DEFAULT_MODEL,
            "response_schema": response_model.model_json_schema(),
        }
        contract_sha256 = hashlib.sha256(
            json.dumps(
                contract_payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        if checkpoint_path is not None:
            checkpoint = _load_inventory_checkpoint(
                checkpoint_path,
                chunk_index=chunk_index,
                chunk_sha256=chunk_sha256,
                contract_sha256=contract_sha256,
            )
            if checkpoint is not None:
                print(f"  EXTRACTION_RESUME: chunk {chunk_index} from checkpoint")
                return chunk_index, checkpoint
        inventory_trace_id = (
            trace_id
            if len(extraction_units) == 1
            else f"{trace_id}-inventory-{chunk_index}"
        )
        response = call_llm(
            messages[0]["content"],
            response_model,
            task="process_tracing.extract_inventory",
            trace_id=inventory_trace_id,
            **kwargs,
        )
        validated_response = response_model.model_validate(response.model_dump())
        materialized_inventory = _materialize_inventory(
            validated_response,
            source_spans,
            source_span_records,
            default_source_id=(
                segmented_source.source_document.source_document_id
                if segmented_source is not None
                else None
            ),
        )
        if materialized_inventory.source_anchor_exclusions:
            print(
                "  GROUNDING_EXCLUSION: withheld "
                f"{len(materialized_inventory.source_anchor_exclusions)} item(s) "
                "whose quote is not in the selected span (no repair call)"
            )
        inventory = _sanitize_evidence_ids(
            _withhold_structure_from_partially_grounded_inventory(
                materialized_inventory
            )
        )
        if len(extraction_units) > 1:
            inventory = _namespace_chunk_inventory(inventory, chunk_index)
        if checkpoint_path is not None:
            _write_inventory_checkpoint(
                checkpoint_path,
                chunk_index=chunk_index,
                chunk_sha256=chunk_sha256,
                contract_sha256=contract_sha256,
                inventory=inventory,
            )
        return chunk_index, inventory

    indexed_inventories: dict[int, ExtractionResult] = {}
    worker_count = min(max_workers, len(prepared_units))
    if worker_count > 1:
        print(
            f"  EXTRACTION_PARALLELISM: {len(prepared_units)} chunks, "
            f"{worker_count} workers"
        )
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            future_to_index = {
                executor.submit(copy_context().run, extract_one_unit, prepared): prepared[0]
                for prepared in prepared_units
            }
            for future in as_completed(future_to_index):
                chunk_index, inventory = future.result()
                indexed_inventories[chunk_index] = inventory
    else:
        for prepared in prepared_units:
            chunk_index, inventory = extract_one_unit(prepared)
            indexed_inventories[chunk_index] = inventory

    inventories = [
        indexed_inventories[index]
        for index in sorted(indexed_inventories)
    ]

    if not inventories:
        raise ValueError("extraction corpus contains source markers but no source text")
    if len(inventories) == 1:
        inventory = inventories[0]
    else:
        reserved_ids = {
            *[
                evidence.id
                for chunk_inventory in inventories
                for evidence in chunk_inventory.evidence
            ],
            *[
                hypothesis.id
                for chunk_inventory in inventories
                for hypothesis in chunk_inventory.hypotheses_in_text
            ],
        }
        structure_model = _structure_response_model(reserved_ids)
        structure_input_json, structure_compacted = (
            _bounded_structure_consolidation_json(inventories)
        )
        if structure_compacted:
            print(
                "  STRUCTURE_COMPACTION: omitted repeated full source bodies; "
                "retained grounded descriptions and immutable provenance IDs"
            )
        structure_messages = render_prompt(
            PROMPTS_DIR / "pass1_consolidate.yaml",
            accepted_chunk_inventories=structure_input_json,
        )
        structure_response = call_llm(
            structure_messages[0]["content"],
            structure_model,
            task="process_tracing.extract_structure",
            trace_id=f"{trace_id}-structure",
            **kwargs,
        )
        validated_structure = _validate_structure_response(
            structure_response,
            structure_model,
        )
        inventory = _merge_chunk_inventories(
            inventories,
            ExtractionResult.model_validate(validated_structure.model_dump()),
        )

    endpoint_ids = _causal_edge_endpoint_ids(inventory)
    if len(endpoint_ids) < 2:
        return inventory

    edge_inventory_json = _compact_causal_edge_inventory_json(inventory)
    edge_messages = render_prompt(
        PROMPTS_DIR / "pass1_edges.yaml",
        endpoint_ids=", ".join(endpoint_ids),
        extraction_inventory=edge_inventory_json,
    )
    edge_model = _causal_edge_response_model(inventory)
    edge_response = call_llm(
        edge_messages[0]["content"],
        edge_model,
        task="process_tracing.extract_edges",
        trace_id=f"{trace_id}-edges",
        **kwargs,
    )
    validated_edges = edge_model.model_validate(edge_response.model_dump())
    result_payload = inventory.model_dump()
    result_payload["causal_edges"] = validated_edges.model_dump()["causal_edges"]
    return ExtractionResult.model_validate(result_payload)
