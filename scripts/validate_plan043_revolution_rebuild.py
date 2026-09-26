#!/usr/bin/env python3
"""Recompute the provider-free Plan 043 revolution rebuild transport gate."""

from __future__ import annotations

import json
from pathlib import Path

from pt.data_root import revolution_study_root
from pt.revolution_candidate_screening import (
    MAX_SCREENING_PROMPT_CHARS,
    build_screening_chunks,
    render_screening_prompt,
)
from pt.revolution_case_trace import MAX_FRESH_TRACE_PROMPT_CHARS
from pt.schemas_study import (
    CaseTraceDesignProposal,
    CompleteCaseSourcePacket,
    SourcePassageAnchor,
)


DATA_ROOT = revolution_study_root()
SLICE_A = DATA_ROOT / "source_development/plan041_slice_a_v1"
SLICE_B = DATA_ROOT / "source_development/plan041_slice_b_v1"
TRACE_ROOT = DATA_ROOT / "case_traces/plan041_slice_c_v1"
DESIGN_PATH = Path("docs/evaluations/plan043_revolution_packet_rebuild_design.json")


def _transport_packet(case_id: str) -> CompleteCaseSourcePacket:
    """Add non-semantic placeholders only to measure the future typed transport."""

    payload = json.loads(
        (SLICE_B / "cases" / case_id / "complete_source_packet.json").read_text(
            "utf-8"
        )
    )
    for need in payload["need_packets"]:
        for judgment in need["assessment"]["proposal"]["source_judgments"]:
            judgment.update(
                {
                    "audience": "Transport measurement placeholder; no semantic claim.",
                    "purpose": "Transport measurement placeholder; no semantic claim.",
                    "competence": "Transport measurement placeholder; no semantic claim.",
                    "preservation": "Transport measurement placeholder; no semantic claim.",
                    "temporal_proximity": "Transport measurement placeholder; no semantic claim.",
                }
            )
    return CompleteCaseSourcePacket.model_validate(payload)


def _anchors(case_id: str) -> list[SourcePassageAnchor]:
    anchors = [
        SourcePassageAnchor.model_validate(item)
        for item in json.loads(
            (SLICE_A / "cases" / case_id / "anchor_catalog.json").read_text(
                "utf-8"
            )
        )
    ]
    manifest = json.loads((SLICE_B / "manifest.json").read_text("utf-8"))
    for item in manifest["needs"]:
        if item["case_id"] == case_id:
            anchors.extend(
                SourcePassageAnchor.model_validate(value)
                for value in json.loads(
                    (SLICE_B / item["anchor_catalog"]["path"]).read_text("utf-8")
                )
            )
    return anchors


def validate_design(payload: dict) -> dict:
    if payload.get("schema_version") != "plan043-revolution-packet-rebuild-design-v1":
        raise ValueError("revolution rebuild design schema drift")
    if payload.get("paid_exposure_authorized") is not False:
        raise ValueError("provider-free rebuild design cannot authorize exposure")
    design = CaseTraceDesignProposal.model_validate_json(
        (TRACE_ROOT / "accepted_design.json").read_text("utf-8")
    )
    measurements = {}
    name_by_case = {
        "case_10ab0a304e6c740a3a19": "romania",
        "case_0dd48cb9920ee1627483": "myanmar",
    }
    for case_id, name in name_by_case.items():
        packet = _transport_packet(case_id)
        anchors = _anchors(case_id)
        chunks = build_screening_chunks(packet=packet, anchors=anchors)
        prompts = [
            render_screening_prompt(
                design=design,
                packet=packet,
                chunk=chunk,
                chunk_index=index,
            )[0]
            for index, chunk in enumerate(chunks, start=1)
        ]
        measurements[name] = {
            "anchor_count": len(anchors),
            "chunk_count": len(chunks),
            "largest_prompt_characters": max(map(len, prompts)),
        }
    observed = payload["provider_free_observations"]
    if measurements["romania"]["anchor_count"] != payload["population"]["romania_anchor_count"]:
        raise ValueError("Romania anchor count drift")
    if measurements["myanmar"]["anchor_count"] != payload["population"]["myanmar_anchor_count"]:
        raise ValueError("Myanmar anchor count drift")
    if measurements["myanmar"]["chunk_count"] != observed["myanmar_chunk_count"]:
        raise ValueError("Myanmar screening chunk count drift")
    if measurements["myanmar"]["largest_prompt_characters"] != observed["largest_myanmar_screening_prompt_characters"]:
        raise ValueError("Myanmar screening prompt measurement drift")
    if payload["screening_contract"]["maximum_rendered_prompt_characters"] != MAX_SCREENING_PROMPT_CHARS:
        raise ValueError("screening prompt bound drift")
    if payload["trace_contract"]["maximum_rendered_prompt_characters"] != MAX_FRESH_TRACE_PROMPT_CHARS:
        raise ValueError("fresh trace prompt bound drift")
    return {
        "schema_version": payload["schema_version"],
        "paid_exposure_authorized": False,
        "transport_measurement_uses_semantic_placeholders": True,
        "measurements": measurements,
        "screening_prompt_bound": MAX_SCREENING_PROMPT_CHARS,
        "fresh_trace_prompt_bound": MAX_FRESH_TRACE_PROMPT_CHARS,
    }


def main() -> int:
    payload = json.loads(DESIGN_PATH.read_text("utf-8"))
    print(json.dumps(validate_design(payload), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
