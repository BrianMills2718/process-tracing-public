"""Strict consumer for producer-owned segmented plain-text sources."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _canonical_sha(value: object) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class PlainTextSpanLocatorV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    locator_kind: Literal["plain_text_span"]
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)
    boundary_kind: Literal["paragraph", "size_limit_continuation"]

    @model_validator(mode="after")
    def _ordered(self) -> "PlainTextSpanLocatorV1":
        if self.end_char <= self.start_char:
            raise ValueError("plain_text_span_not_ordered")
        return self


class PlainTextAtomV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    atom_id: str = Field(pattern=r"^satom1_[0-9a-f]{24}$")
    ordinal: int = Field(ge=1)
    unit_kind: Literal["plain_text_span"]
    text_origin: Literal["source_decoded"]
    locator: PlainTextSpanLocatorV1
    exact_text: str = Field(min_length=1)
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _replays(self) -> "PlainTextAtomV1":
        if not self.exact_text.strip():
            raise ValueError("source_atom_text_must_contain_nonwhitespace")
        if _sha256_text(self.exact_text) != self.text_sha256:
            raise ValueError("source_atom_text_digest_mismatch")
        return self


class SourceStructuralEdgeV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    edge_id: str = Field(pattern=r"^sedge1_[0-9a-f]{24}$")
    relation_type: Literal[
        "precedes",
        "contains",
        "thread_parent",
        "reply_to",
        "mentions",
        "quotes",
        "links_to",
    ]
    source_atom_id: str = Field(pattern=r"^satom1_[0-9a-f]{24}$")
    target_kind: Literal["unit", "external"]
    target_ref: str = Field(min_length=1)


class AtomicPlainTextSourceDocumentV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["atomic-source-document-v1"]
    source_document_id: str = Field(pattern=r"^srcdoc1_[0-9a-f]{24}$")
    source_kind: Literal["plain_text"]
    source_ref: str = Field(min_length=1)
    document_title: str = Field(min_length=1)
    declared_document_author: str | None
    source_content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    atoms: tuple[PlainTextAtomV1, ...] = Field(min_length=1)
    structural_edges: tuple[SourceStructuralEdgeV1, ...]
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _replays(self) -> "AtomicPlainTextSourceDocumentV1":
        atom_ids = tuple(atom.atom_id for atom in self.atoms)
        if tuple(atom.ordinal for atom in self.atoms) != tuple(
            range(1, len(self.atoms) + 1)
        ):
            raise ValueError("source_atom_ordinals_not_contiguous")
        if len(atom_ids) != len(set(atom_ids)):
            raise ValueError("source_atom_ids_not_unique")

        cursor = 0
        for atom in self.atoms:
            if atom.locator.start_char != cursor:
                raise ValueError("plain_text_atom_locators_not_contiguous")
            if atom.locator.end_char - atom.locator.start_char != len(atom.exact_text):
                raise ValueError("plain_text_atom_locator_length_mismatch")
            cursor = atom.locator.end_char
        source_text = "".join(atom.exact_text for atom in self.atoms)
        if cursor != len(source_text):
            raise ValueError("plain_text_atom_locator_coverage_mismatch")
        if _sha256_text(source_text) != self.source_content_sha256:
            raise ValueError("plain_text_source_content_digest_mismatch")

        edge_ids = tuple(edge.edge_id for edge in self.structural_edges)
        if len(edge_ids) != len(set(edge_ids)):
            raise ValueError("source_edge_ids_not_unique")
        atom_id_set = set(atom_ids)
        for edge in self.structural_edges:
            if edge.source_atom_id not in atom_id_set:
                raise ValueError("source_edge_source_atom_unknown")
            if edge.target_kind == "unit" and edge.target_ref not in atom_id_set:
                raise ValueError("source_edge_target_atom_unknown")
        actual_order = tuple(
            (edge.source_atom_id, edge.target_ref)
            for edge in self.structural_edges
            if edge.relation_type == "precedes" and edge.target_kind == "unit"
        )
        if actual_order != tuple(zip(atom_ids, atom_ids[1:], strict=False)):
            raise ValueError("source_precedes_edges_do_not_encode_atomic_order")

        body = self.model_dump(
            mode="json", exclude={"source_document_id", "source_digest"}
        )
        if _canonical_sha(body) != self.source_digest:
            raise ValueError("source_document_digest_mismatch")
        if self.source_document_id != f"srcdoc1_{self.source_digest[:24]}":
            raise ValueError("source_document_id_mismatch")
        return self


class NarratorNameEvidenceV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    observed_name: str = Field(min_length=1)
    supporting_atom_id: str = Field(pattern=r"^satom1_[0-9a-f]{24}$")


class NarratorCandidateV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_id: str = Field(pattern=r"^narrcand1_[0-9a-f]{24}$")
    name: str = Field(min_length=1)
    name_evidence: tuple[NarratorNameEvidenceV1, ...] = Field(min_length=1)
    supporting_atom_ids: tuple[str, ...] = Field(min_length=1)


class NarratorBindingV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["resolved", "ambiguous", "unresolved", "not_applicable"]
    candidates: tuple[NarratorCandidateV1, ...]
    selected_candidate_id: str


class PrimaryDocumentSegmentV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    segment_id: str = Field(pattern=r"^seg1_[0-9a-f]{24}$")
    ordinal: int = Field(ge=1)
    atom_ids: tuple[str, ...] = Field(min_length=1)
    section_label: str = Field(min_length=1)
    segment_label: str = Field(min_length=1)
    boundary_before: Literal[
        "document_start",
        "section_change",
        "speaker_or_narrator_change",
        "quotation_scope_change",
        "source_attribution_change",
        "proposition_or_event_complete",
        "discourse_transition",
        "topic_transition",
        "temporal_or_causal_transition",
        "size_limit_continuation",
    ]
    continues_previous_segment: bool
    exact_text: str = Field(min_length=1)
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    narrator: NarratorBindingV1
    dependency_atom_ids: tuple[str, ...]
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _text_replays(self) -> "PrimaryDocumentSegmentV1":
        if _sha256_text(self.exact_text) != self.text_sha256:
            raise ValueError("primary_segment_text_digest_mismatch")
        return self


class DocumentSegmentationPlanV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["document-segmentation-plan-v1"]
    plan_id: str = Field(pattern=r"^segplan1_[0-9a-f]{24}$")
    source_document_id: str = Field(pattern=r"^srcdoc1_[0-9a-f]{24}$")
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    preprocessing_profile_name: Literal[
        "book", "official_report", "conversation_event_graph"
    ]
    preprocessing_profile_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    trace_id: str = Field(min_length=1)
    logical_call_id: str = Field(min_length=1)
    requested_model: str = Field(min_length=1)
    resolved_model: str = Field(min_length=1)
    segments: tuple[PrimaryDocumentSegmentV1, ...] = Field(min_length=1)
    primary_atom_ids: tuple[str, ...] = Field(min_length=1)
    summaries_present: Literal[False]
    plan_digest: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _replays(self) -> "DocumentSegmentationPlanV1":
        if tuple(segment.ordinal for segment in self.segments) != tuple(
            range(1, len(self.segments) + 1)
        ):
            raise ValueError("primary_segment_ordinals_not_contiguous")
        flattened = tuple(
            atom_id for segment in self.segments for atom_id in segment.atom_ids
        )
        if flattened != self.primary_atom_ids:
            raise ValueError("primary_partition_does_not_match_declared_atoms")
        if len(flattened) != len(set(flattened)):
            raise ValueError("primary_partition_atom_reused")
        body = self.model_dump(mode="json", exclude={"plan_id", "plan_digest"})
        if _canonical_sha(body) != self.plan_digest:
            raise ValueError("segmentation_plan_digest_mismatch")
        if self.plan_id != f"segplan1_{self.plan_digest[:24]}":
            raise ValueError("segmentation_plan_id_mismatch")
        return self


class ExtractionWorkUnitV1(BaseModel):
    """One exact primary segment prepared for bounded extraction."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["pt-extraction-work-unit-v1"]
    work_unit_id: str = Field(pattern=r"^ptwork1_[0-9a-f]{24}$")
    producer_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_document_id: str = Field(pattern=r"^srcdoc1_[0-9a-f]{24}$")
    source_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    segmentation_plan_id: str = Field(pattern=r"^segplan1_[0-9a-f]{24}$")
    segmentation_plan_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    segment_id: str = Field(pattern=r"^seg1_[0-9a-f]{24}$")
    ordinal: int = Field(ge=1)
    atom_ids: tuple[str, ...] = Field(min_length=1)
    dependency_atom_ids: tuple[str, ...]
    exact_text: str = Field(min_length=1)
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _replays(self) -> "ExtractionWorkUnitV1":
        if _sha256_text(self.exact_text) != self.text_sha256:
            raise ValueError("extraction_work_unit_text_digest_mismatch")
        body = self.model_dump(mode="json", exclude={"work_unit_id"})
        if self.work_unit_id != f"ptwork1_{_canonical_sha(body)[:24]}":
            raise ValueError("extraction_work_unit_id_mismatch")
        return self


class SegmentedSourceBundleV1(BaseModel):
    """Validated cross-repository handoff plus deterministic work units."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["pt-segmented-source-bundle-v1"]
    producer_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_document: AtomicPlainTextSourceDocumentV1
    segmentation_plan: DocumentSegmentationPlanV1
    work_units: tuple[ExtractionWorkUnitV1, ...] = Field(min_length=1)


def compile_segmented_source_bundle(
    source_document: AtomicPlainTextSourceDocumentV1,
    segmentation_plan: DocumentSegmentationPlanV1,
    *,
    producer_revision: str,
) -> SegmentedSourceBundleV1:
    """Validate cross-contract integrity and compile exact extraction units."""

    if segmentation_plan.source_document_id != source_document.source_document_id:
        raise ValueError("segmentation_source_document_id_mismatch")
    if segmentation_plan.source_digest != source_document.source_digest:
        raise ValueError("segmentation_source_digest_mismatch")
    source_atom_ids = tuple(atom.atom_id for atom in source_document.atoms)
    if segmentation_plan.primary_atom_ids != source_atom_ids:
        raise ValueError("segmentation_primary_atoms_do_not_match_source")

    atom_by_id = {atom.atom_id: atom for atom in source_document.atoms}
    work_units: list[ExtractionWorkUnitV1] = []
    for segment in segmentation_plan.segments:
        unknown_dependencies = set(segment.dependency_atom_ids) - atom_by_id.keys()
        if unknown_dependencies:
            raise ValueError(
                "segmentation_dependency_atom_unknown:"
                + ",".join(sorted(unknown_dependencies))
            )
        expected_text = "\n".join(
            atom_by_id[atom_id].exact_text for atom_id in segment.atom_ids
        )
        if segment.exact_text != expected_text:
            raise ValueError("segmentation_segment_text_does_not_match_atoms")
        body = {
            "schema_version": "pt-extraction-work-unit-v1",
            "producer_revision": producer_revision,
            "source_document_id": source_document.source_document_id,
            "source_digest": source_document.source_digest,
            "segmentation_plan_id": segmentation_plan.plan_id,
            "segmentation_plan_digest": segmentation_plan.plan_digest,
            "segment_id": segment.segment_id,
            "ordinal": segment.ordinal,
            "atom_ids": list(segment.atom_ids),
            "dependency_atom_ids": list(segment.dependency_atom_ids),
            "exact_text": segment.exact_text,
            "text_sha256": segment.text_sha256,
        }
        work_units.append(
            ExtractionWorkUnitV1.model_validate(
                body | {"work_unit_id": f"ptwork1_{_canonical_sha(body)[:24]}"}
            )
        )
    return SegmentedSourceBundleV1(
        schema_version="pt-segmented-source-bundle-v1",
        producer_revision=producer_revision,
        source_document=source_document,
        segmentation_plan=segmentation_plan,
        work_units=tuple(work_units),
    )


def load_segmented_source_bundle(
    source_document_path: str | Path,
    segmentation_plan_path: str | Path,
    *,
    producer_revision: str,
) -> SegmentedSourceBundleV1:
    """Load and fail closed on a serialized segmented-source handoff."""

    source_payload = json.loads(Path(source_document_path).read_text(encoding="utf-8"))
    plan_payload = json.loads(Path(segmentation_plan_path).read_text(encoding="utf-8"))
    source_document = AtomicPlainTextSourceDocumentV1.model_validate(source_payload)
    segmentation_plan = DocumentSegmentationPlanV1.model_validate(plan_payload)
    return compile_segmented_source_bundle(
        source_document,
        segmentation_plan,
        producer_revision=producer_revision,
    )
