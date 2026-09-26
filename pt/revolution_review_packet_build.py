"""Provider-free, hash-bound construction of paired historical review packets."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Literal, TypeVar

from pydantic import Field, model_validator

from pt.historical_review_packet import (
    BlindedHistoricalReviewPacket,
    ReviewDependenceClusterInput,
    ReviewPacketSearchInput,
    materialize_blinded_historical_review_packet,
)
from pt.revolution_candidate_screening import CandidateScreeningArtifact
from pt.schemas_study import (
    CaseTrace,
    CaseTraceDesignProposal,
    CompleteCaseSourcePacket,
    StrictStudyModel,
)


SHA256_PATTERN = r"^[0-9a-f]{64}$"
ModelT = TypeVar("ModelT", bound=StrictStudyModel)


class BuildArtifactRef(StrictStudyModel):
    path: str = Field(min_length=1)
    sha256: str = Field(pattern=SHA256_PATTERN)


class HistoricalReviewCaseBuild(StrictStudyModel):
    case_id: str = Field(min_length=1)
    packet_id: str = Field(min_length=1)
    source_packet: BuildArtifactRef
    screening: BuildArtifactRef
    trace: BuildArtifactRef
    search: ReviewPacketSearchInput
    dependence_clusters: list[ReviewDependenceClusterInput] = Field(min_length=1)
    output_filename: str = Field(pattern=r"^[a-zA-Z0-9_.-]+\.json$")


class HistoricalReviewBuildSpecification(StrictStudyModel):
    schema_version: Literal["plan043-historical-review-build/v1"]
    design: BuildArtifactRef
    cases: list[HistoricalReviewCaseBuild] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def _paired_cases(self) -> "HistoricalReviewBuildSpecification":
        case_ids = [item.case_id for item in self.cases]
        filenames = [item.output_filename for item in self.cases]
        if len(set(case_ids)) != 2:
            raise ValueError("historical review build requires two distinct cases")
        if len(set(filenames)) != 2:
            raise ValueError("historical review output filenames must be unique")
        return self


class HistoricalReviewPacketReceipt(StrictStudyModel):
    case_id: str
    packet_id: str
    path: str
    file_sha256: str = Field(pattern=SHA256_PATTERN)
    packet_receipt_sha256: str = Field(pattern=SHA256_PATTERN)
    candidate_count: int = Field(gt=0)
    admitted_count: int = Field(gt=0)


class HistoricalReviewBuildReceipt(StrictStudyModel):
    schema_version: Literal["plan043-historical-review-build-receipt/v1"]
    specification_sha256: str = Field(pattern=SHA256_PATTERN)
    packets: list[HistoricalReviewPacketReceipt] = Field(min_length=2, max_length=2)


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _load_ref(
    ref: BuildArtifactRef, *, base: Path, model: type[ModelT]
) -> ModelT:
    path = (base / ref.path).resolve()
    if not path.is_file():
        raise ValueError(f"missing historical review input: {ref.path}")
    payload = path.read_bytes()
    if _sha256_bytes(payload) != ref.sha256:
        raise ValueError(f"historical review input hash drift: {ref.path}")
    return model.model_validate_json(payload)


def _write_exact(path: Path, payload: bytes) -> None:
    if path.exists():
        if path.read_bytes() == payload:
            return
        raise ValueError(f"refusing to overwrite different review artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(payload)
    os.replace(temporary, path)


def build_historical_review_packets(
    *, specification_path: Path, output_dir: Path
) -> HistoricalReviewBuildReceipt:
    """Replay exact semantic artifacts into two blinded, receipt-bound packets."""

    spec_bytes = specification_path.read_bytes()
    specification = HistoricalReviewBuildSpecification.model_validate_json(spec_bytes)
    base = specification_path.resolve().parent
    design = _load_ref(
        specification.design, base=base, model=CaseTraceDesignProposal
    )
    receipts: list[HistoricalReviewPacketReceipt] = []
    for item in specification.cases:
        source_packet = _load_ref(
            item.source_packet, base=base, model=CompleteCaseSourcePacket
        )
        screening = _load_ref(
            item.screening, base=base, model=CandidateScreeningArtifact
        )
        trace = _load_ref(item.trace, base=base, model=CaseTrace)
        if {source_packet.case_id, screening.case_id, trace.case_id} != {item.case_id}:
            raise ValueError(f"case build identity drift: {item.case_id}")
        packet = materialize_blinded_historical_review_packet(
            packet_id=item.packet_id,
            design=design,
            source_packet=source_packet,
            screening=screening,
            trace=trace,
            search=item.search,
            dependence_clusters=item.dependence_clusters,
        )
        packet_bytes = (
            json.dumps(packet.model_dump(mode="json"), ensure_ascii=False, indent=2)
            + "\n"
        ).encode()
        output_path = output_dir / item.output_filename
        _write_exact(output_path, packet_bytes)
        receipts.append(
            HistoricalReviewPacketReceipt(
                case_id=item.case_id,
                packet_id=item.packet_id,
                path=str(output_path.resolve()),
                file_sha256=_sha256_bytes(packet_bytes),
                packet_receipt_sha256=packet.packet_receipt_sha256,
                candidate_count=len(packet.candidate_universe),
                admitted_count=len(packet.evidence),
            )
        )
    return HistoricalReviewBuildReceipt(
        schema_version="plan043-historical-review-build-receipt/v1",
        specification_sha256=_sha256_bytes(spec_bytes),
        packets=receipts,
    )
