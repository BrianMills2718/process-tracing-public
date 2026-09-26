"""Shared temporal classification for reports and deterministic audits."""

from __future__ import annotations

import re
from typing import Literal

from pt.schemas import ProcessTracingResult

TemporalBucket = Literal[
    "background",
    "intermediate",
    "proximate",
    "downstream",
    "unknown",
]

_YEAR_RE = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")


def first_year(value: str | None) -> int | None:
    """Extract the first plausible four-digit year from free text."""

    if not value:
        return None
    match = _YEAR_RE.search(value)
    return int(match.group(1)) if match else None


def normalized_year(
    source_date: str | None,
    explicit_normalized_year: int | None,
) -> int | None:
    """Prefer explicit semantic normalization while retaining legacy fallback."""

    if explicit_normalized_year is not None:
        return explicit_normalized_year
    return first_year(source_date)


def focal_year(
    result: ProcessTracingResult,
    override: int | None = None,
) -> int | None:
    """Return the outcome year, preferring the accepted source-packet contract."""

    if override is not None:
        return override
    if result.source_packet is not None:
        packet_years = [
            int(value) for value in _YEAR_RE.findall(result.source_packet.focal_window)
        ]
        if packet_years:
            return max(packet_years)

    for text in (
        result.hypothesis_space.research_question,
        result.extraction.summary,
    ):
        years = [int(value) for value in _YEAR_RE.findall(text)]
        if years:
            return max(years)

    evidence_years = [
        year
        for evidence in result.extraction.evidence
        if (
            year := normalized_year(
                evidence.approximate_date,
                evidence.normalized_year,
            )
        )
        is not None
    ]
    return max(evidence_years) if evidence_years else None


def temporal_bucket(year: int | None, outcome_year: int | None) -> TemporalBucket:
    """Classify an observation into exhaustive outcome-relative year bands."""

    if year is None or outcome_year is None:
        return "unknown"
    if year > outcome_year:
        return "downstream"
    if year >= outcome_year - 2:
        return "proximate"
    if year >= outcome_year - 5:
        return "intermediate"
    return "background"
