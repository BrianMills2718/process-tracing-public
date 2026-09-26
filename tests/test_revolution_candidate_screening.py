"""Provider-free controls for Plan 043 complete candidate screening."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pt.revolution_candidate_screening import (
    AnchorScreenJudgment,
    CandidateScreeningChunkResponse,
    CandidateScreeningError,
    assemble_screening_artifact,
    build_screening_chunks,
    render_screening_prompt,
    validate_screening_chunk,
)
from pt.schemas_study import (
    CaseTraceDesignProposal,
    CompleteCaseSourcePacket,
    SourcePassageAnchor,
)

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
    requires_revolution_corpus,
)

# The corpus is pipeline output that is not committed to the repository.
# Skip rather than fail when this machine does not have it; a corpus that
# is present but incomplete still fails loudly.
pytestmark = requires_revolution_corpus



DATA_ROOT = REVOLUTION_STUDY_ROOT
SLICE_A = DATA_ROOT / "source_development/plan041_slice_a_v1"
SLICE_B = DATA_ROOT / "source_development/plan041_slice_b_v1"
TRACE_ROOT = DATA_ROOT / "case_traces/plan041_slice_c_v1"
CASE_ID = "case_0dd48cb9920ee1627483"


def inputs():
    design = CaseTraceDesignProposal.model_validate_json(
        (TRACE_ROOT / "accepted_design.json").read_text("utf-8")
    )
    payload = json.loads(
        (SLICE_B / "cases" / CASE_ID / "complete_source_packet.json").read_text(
            "utf-8"
        )
    )
    for need in payload["need_packets"]:
        for judgment in need["assessment"]["proposal"]["source_judgments"]:
            judgment.update(
                {
                    "audience": "Bounded source audience retained for screening control.",
                    "purpose": "Declared institutional, participant, observer, or scholarly purpose.",
                    "competence": "Competence remains bounded by the retained access assessment.",
                    "preservation": "Only exact hash-bound retained custody is established.",
                    "temporal_proximity": "The retained record states its bounded timing relationship.",
                }
            )
    packet = CompleteCaseSourcePacket.model_validate(payload)
    anchors = []
    anchors.extend(
        SourcePassageAnchor.model_validate(item)
        for item in json.loads(
            (SLICE_A / "cases" / CASE_ID / "anchor_catalog.json").read_text(
                "utf-8"
            )
        )
    )
    manifest = json.loads((SLICE_B / "manifest.json").read_text("utf-8"))
    for item in manifest["needs"]:
        if item["case_id"] != CASE_ID:
            continue
        anchors.extend(
            SourcePassageAnchor.model_validate(value)
            for value in json.loads(
                (SLICE_B / item["anchor_catalog"]["path"]).read_text("utf-8")
            )
        )
    return design, packet, anchors


def response_for(design, chunk, index):
    return CandidateScreeningChunkResponse(
        schema_version="revolution-candidate-screening-chunk/v1",
        chunk_id=f"screen_{CASE_ID}_{index:04d}",
        judgments=[
            AnchorScreenJudgment(
                anchor_id=anchor.anchor_id,
                source_id=anchor.source_id,
                disposition="eligible" if position == 0 else "nondiagnostic",
                proposition="A bounded candidate proposition for the screening control.",
                disposition_reason=(
                    "Directly bears on the frozen implication in this control."
                    if position == 0
                    else "Retained as contextual or shared material in this control."
                ),
                rival_ids=[design.rivals[0].rival_id] if position == 0 else [],
                implication_ids=[design.observable_implications[0].implication_id]
                if position == 0
                else [],
            )
            for position, anchor in enumerate(chunk)
        ],
    )


@pytest.mark.plans(43)
def test_authentic_catalog_chunks_without_loss_or_oversized_prompt() -> None:
    design, packet, anchors = inputs()
    chunks = build_screening_chunks(packet=packet, anchors=anchors)
    assert sum(len(chunk) for chunk in chunks) == len(anchors) == 213
    assert all(len(chunk) <= 24 for chunk in chunks)
    prompts = [
        render_screening_prompt(
            design=design,
            packet=packet,
            chunk=chunk,
            chunk_index=index,
        )[0]
        for index, chunk in enumerate(chunks, start=1)
    ]
    assert max(map(len, prompts)) < 180_000
    assert max(map(len, prompts)) < 990_302 / 5


@pytest.mark.plans(43)
def test_screening_responses_reconstruct_every_exact_anchor() -> None:
    design, packet, anchors = inputs()
    chunks = build_screening_chunks(packet=packet, anchors=anchors)
    responses = []
    for index, chunk in enumerate(chunks, start=1):
        response = response_for(design, chunk, index)
        responses.append(
            validate_screening_chunk(
                response,
                design=design,
                packet=packet,
                chunk=chunk,
                chunk_id=response.chunk_id,
            )
        )
    artifact = assemble_screening_artifact(
        design=design, packet=packet, anchors=anchors, responses=responses
    )
    assert len(artifact.records) == len(anchors)
    assert [item.anchor_id for item in artifact.records] == [
        item.anchor_id for item in anchors
    ]
    assert all(item.exact_text for item in artifact.records)


@pytest.mark.plans(43)
def test_screening_fails_on_partial_chunk_or_unknown_frozen_link() -> None:
    design, packet, anchors = inputs()
    chunk = build_screening_chunks(packet=packet, anchors=anchors)[0]
    response = response_for(design, chunk, 1)
    response.judgments.pop()
    with pytest.raises(CandidateScreeningError, match="every chunk anchor"):
        validate_screening_chunk(
            response,
            design=design,
            packet=packet,
            chunk=chunk,
            chunk_id=response.chunk_id,
        )

    response = response_for(design, chunk, 1)
    response.judgments[0].rival_ids = ["unknown_rival"]
    with pytest.raises(CandidateScreeningError, match="unknown rival"):
        validate_screening_chunk(
            response,
            design=design,
            packet=packet,
            chunk=chunk,
            chunk_id=response.chunk_id,
        )


@pytest.mark.plans(43)
def test_old_incomplete_source_criticism_blocks_screening() -> None:
    packet = CompleteCaseSourcePacket.model_validate_json(
        (SLICE_B / "cases" / CASE_ID / "complete_source_packet.json").read_text(
            "utf-8"
        )
    )
    _design, _enriched, anchors = inputs()
    with pytest.raises(CandidateScreeningError, match="incomplete source criticism"):
        build_screening_chunks(packet=packet, anchors=anchors)
