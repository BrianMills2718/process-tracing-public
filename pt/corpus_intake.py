"""Auditable multi-document intake for professor-supplied case corpora.

The intake layer performs only deterministic custody and text extraction.  It
does not infer source genre, authorship, reliability, dates, or case scope from
the uploaded material.  Those remain explicit research judgments.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pypdf import PdfReader

from pt.source_packet import SourceCandidate, SourcePacket

MAX_CORPUS_DOCUMENTS = 50
MAX_DOCUMENT_BYTES = 20_000_000
MAX_CORPUS_BYTES = 50_000_000
MAX_EXTRACTED_CHARACTERS = 5_000_000
ALLOWED_CORPUS_SUFFIXES = {".txt", ".md", ".text", ".pdf"}
CORPUS_ID_PATTERN = re.compile(r"^corpus_[a-f0-9]{24}$")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _safe_filename(filename: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).stem).strip("._")
    return f"{(stem[:80] or 'document')}{Path(filename).suffix.lower()}"


class CorpusDocumentUpload(BaseModel):
    """One browser-supplied corpus document encoded for the JSON API."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1)

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        if Path(value).name != value or value in {".", ".."}:
            raise ValueError("filename must not contain path components")
        suffix = Path(value).suffix.lower()
        if suffix not in ALLOWED_CORPUS_SUFFIXES:
            allowed = ", ".join(sorted(ALLOWED_CORPUS_SUFFIXES))
            raise ValueError(f"document must use one of: {allowed}")
        return value

    def decode(self) -> bytes:
        try:
            value = base64.b64decode(self.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError(f"{self.filename}: content is not valid base64") from exc
        if not value:
            raise ValueError(f"{self.filename}: document is empty")
        if len(value) > MAX_DOCUMENT_BYTES:
            raise ValueError(
                f"{self.filename}: document exceeds {MAX_DOCUMENT_BYTES:,} bytes"
            )
        return value


class CorpusIntakeRequest(BaseModel):
    """Researcher declaration and documents for one bounded case corpus."""

    model_config = ConfigDict(extra="forbid")

    case_name: str = Field(min_length=2, max_length=200)
    research_question: str = Field(min_length=8, max_length=2_000)
    inference_mode: Literal["exploratory_full_corpus", "theory_first"]
    theory_material: str | None = Field(default=None, max_length=500_000)
    case_scope_confirmed: bool
    documents: list[CorpusDocumentUpload] = Field(
        min_length=1, max_length=MAX_CORPUS_DOCUMENTS
    )


class CorpusTextBoundary(BaseModel):
    """Character offsets for one retained document or PDF page."""

    model_config = ConfigDict(extra="forbid")

    label: str
    start_character: int = Field(ge=0)
    end_character: int = Field(ge=0)


class CorpusDocumentReceipt(BaseModel):
    """Custody and extraction record for one uploaded document."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    filename: str
    suffix: str
    disposition: Literal["admitted", "excluded_exact_duplicate"]
    duplicate_of_source_id: str | None = None
    original_sha256: str
    extracted_sha256: str | None
    extraction_method: str
    original_bytes: int = Field(ge=1)
    extracted_characters: int = Field(ge=0)
    boundaries: list[CorpusTextBoundary]
    original_relpath: str
    extracted_relpath: str | None = None


class CorpusReceipt(BaseModel):
    """Immutable receipt binding a declared case to its admitted source text."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["CorpusReceipt/v1"] = "CorpusReceipt/v1"
    corpus_id: str
    created_at: str
    case_name: str
    research_question: str
    inference_mode: Literal["exploratory_full_corpus", "theory_first"]
    case_scope_declaration: str
    documents: list[CorpusDocumentReceipt]
    admitted_source_ids: list[str]
    assembled_corpus_sha256: str
    assembled_characters: int = Field(ge=1)
    source_packet_sha256: str
    theory_material_sha256: str | None = None
    limitations: list[str]


class CorpusPublicDocument(BaseModel):
    """Path-free document summary returned to an external browser."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    filename: str
    disposition: Literal["admitted", "excluded_exact_duplicate"]
    duplicate_of_source_id: str | None = None
    original_sha256: str
    extracted_sha256: str | None
    extraction_method: str
    original_bytes: int
    extracted_characters: int
    boundary_count: int


class CorpusIntakeResponse(BaseModel):
    """Path-free corpus receipt projection for browser and API clients."""

    model_config = ConfigDict(extra="forbid")

    corpus_id: str
    schema_version: Literal["CorpusReceipt/v1"] = "CorpusReceipt/v1"
    case_name: str
    research_question: str
    inference_mode: Literal["exploratory_full_corpus", "theory_first"]
    documents: list[CorpusPublicDocument]
    admitted_source_count: int
    excluded_duplicate_count: int
    assembled_characters: int
    assembled_corpus_sha256: str


class CorpusArtifacts(BaseModel):
    """Server-side paths created by a successful intake."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    receipt: CorpusReceipt
    corpus_dir: Path
    input_path: Path
    source_packet_path: Path
    receipt_path: Path
    theories_path: Path | None = None

    def public_response(self) -> CorpusIntakeResponse:
        documents = [
            CorpusPublicDocument(
                source_id=item.source_id,
                filename=item.filename,
                disposition=item.disposition,
                duplicate_of_source_id=item.duplicate_of_source_id,
                original_sha256=item.original_sha256,
                extracted_sha256=item.extracted_sha256,
                extraction_method=item.extraction_method,
                original_bytes=item.original_bytes,
                extracted_characters=item.extracted_characters,
                boundary_count=len(item.boundaries),
            )
            for item in self.receipt.documents
        ]
        return CorpusIntakeResponse(
            corpus_id=self.receipt.corpus_id,
            case_name=self.receipt.case_name,
            research_question=self.receipt.research_question,
            inference_mode=self.receipt.inference_mode,
            documents=documents,
            admitted_source_count=len(self.receipt.admitted_source_ids),
            excluded_duplicate_count=sum(
                item.disposition == "excluded_exact_duplicate" for item in documents
            ),
            assembled_characters=self.receipt.assembled_characters,
            assembled_corpus_sha256=self.receipt.assembled_corpus_sha256,
        )


def _extract_text_document(filename: str, raw: bytes) -> tuple[str, str, list[CorpusTextBoundary]]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{filename}: text documents must be UTF-8") from exc
    if "\x00" in text:
        raise ValueError(f"{filename}: text document contains binary null bytes")
    text = text.strip()
    if not text:
        raise ValueError(f"{filename}: document contains no non-whitespace text")
    return (
        text,
        "utf8_text_v1",
        [CorpusTextBoundary(label="document", start_character=0, end_character=len(text))],
    )


def _extract_pdf_document(filename: str, raw: bytes) -> tuple[str, str, list[CorpusTextBoundary]]:
    try:
        reader = PdfReader(BytesIO(raw))
    except Exception as exc:
        raise ValueError(f"{filename}: PDF could not be read") from exc
    if reader.is_encrypted:
        raise ValueError(f"{filename}: encrypted PDFs are not supported")
    parts: list[str] = []
    boundaries: list[CorpusTextBoundary] = []
    cursor = 0
    for page_number, page in enumerate(reader.pages, start=1):
        try:
            page_text = (page.extract_text() or "").strip()
        except Exception as exc:
            raise ValueError(f"{filename}: text extraction failed on page {page_number}") from exc
        if not page_text:
            continue
        marker = f"[PAGE {page_number}]\n"
        chunk = f"{marker}{page_text}"
        if parts:
            cursor += 2
        start = cursor + len(marker)
        cursor += len(chunk)
        boundaries.append(
            CorpusTextBoundary(
                label=f"page {page_number}",
                start_character=start,
                end_character=cursor,
            )
        )
        parts.append(chunk)
    text = "\n\n".join(parts)
    if not text.strip():
        raise ValueError(
            f"{filename}: no embedded text was found; OCR is not supported in this MVP"
        )
    return text, "pypdf_6_13_3", boundaries


def _extract_document(filename: str, raw: bytes) -> tuple[str, str, list[CorpusTextBoundary]]:
    if Path(filename).suffix.lower() == ".pdf":
        return _extract_pdf_document(filename, raw)
    return _extract_text_document(filename, raw)


def _write_json(path: Path, value: BaseModel | dict[str, object]) -> None:
    payload = value.model_dump() if isinstance(value, BaseModel) else value
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def persist_corpus(request: CorpusIntakeRequest, *, corpus_root: Path) -> CorpusArtifacts:
    """Validate, extract, and immutably persist one single-case corpus."""

    if not request.case_scope_confirmed:
        raise ValueError("confirm that every uploaded document belongs to one bounded case")
    theory_material = (request.theory_material or "").strip()
    if request.inference_mode == "theory_first" and not theory_material:
        raise ValueError("testing specified explanations requires pasted theory material")
    if request.inference_mode == "exploratory_full_corpus" and theory_material:
        raise ValueError("theory material is only accepted when testing specified explanations")

    decoded: list[tuple[CorpusDocumentUpload, bytes]] = []
    total_bytes = 0
    for document in request.documents:
        raw = document.decode()
        total_bytes += len(raw)
        if total_bytes > MAX_CORPUS_BYTES:
            raise ValueError(f"corpus exceeds {MAX_CORPUS_BYTES:,} uploaded bytes")
        decoded.append((document, raw))

    corpus_id = f"corpus_{uuid4().hex[:24]}"
    root = corpus_root.expanduser().resolve()
    corpus_dir = root / corpus_id
    corpus_dir.mkdir(parents=True, exist_ok=False)
    originals_dir = corpus_dir / "originals"
    extracted_dir = corpus_dir / "extracted"
    originals_dir.mkdir()
    extracted_dir.mkdir()

    receipts: list[CorpusDocumentReceipt] = []
    admitted_chunks: list[str] = []
    source_candidates: list[SourceCandidate] = []
    source_by_hash: dict[str, str] = {}
    extracted_total = 0
    try:
        for index, (document, raw) in enumerate(decoded, start=1):
            original_sha256 = _sha256_bytes(raw)
            source_id = f"source_{original_sha256[:24]}"
            safe_name = _safe_filename(document.filename)
            original_relpath = f"originals/{index:03d}_{safe_name}"
            original_path = corpus_dir / original_relpath
            original_path.write_bytes(raw)

            duplicate_of = source_by_hash.get(original_sha256)
            if duplicate_of is not None:
                receipts.append(
                    CorpusDocumentReceipt(
                        source_id=source_id,
                        filename=document.filename,
                        suffix=Path(document.filename).suffix.lower(),
                        disposition="excluded_exact_duplicate",
                        duplicate_of_source_id=duplicate_of,
                        original_sha256=original_sha256,
                        extracted_sha256=None,
                        extraction_method="not_run_exact_duplicate",
                        original_bytes=len(raw),
                        extracted_characters=0,
                        boundaries=[],
                        original_relpath=original_relpath,
                    )
                )
                continue

            text, extraction_method, boundaries = _extract_document(document.filename, raw)
            extracted_total += len(text)
            if extracted_total > MAX_EXTRACTED_CHARACTERS:
                raise ValueError(
                    f"corpus exceeds {MAX_EXTRACTED_CHARACTERS:,} extracted characters"
                )
            extracted_sha256 = _sha256_bytes(text.encode("utf-8"))
            extracted_relpath = f"extracted/{index:03d}_{Path(safe_name).stem}.txt"
            (corpus_dir / extracted_relpath).write_text(text, encoding="utf-8")
            marker = f"[SOURCE {source_id}]"
            admitted_chunks.append(f"{marker}\n[DOCUMENT {document.filename}]\n{text}")
            source_candidates.append(
                SourceCandidate(
                    source_id=source_id,
                    title=document.filename,
                    source_kind="user-supplied document (unclassified)",
                    date_coverage="not specified at intake",
                    provenance_note=(
                        "Supplied by the researcher and retained byte-for-byte with an "
                        "immutable custody hash in CorpusReceipt/v1."
                    ),
                    reliability_note=(
                        "Not assessed at intake; authorship, purpose, competence, "
                        "translation, and incentives to misrepresent require source criticism."
                    ),
                    expected_observability=(
                        "Not assessed at intake; nonappearance must not be treated as "
                        "evidence of world absence without a later observability judgment."
                    ),
                    relevance_to_question=(
                        "Admitted by the researcher as relevant to the pinned causal question."
                    ),
                    text_markers=[marker],
                )
            )
            source_by_hash[original_sha256] = source_id
            receipts.append(
                CorpusDocumentReceipt(
                    source_id=source_id,
                    filename=document.filename,
                    suffix=Path(document.filename).suffix.lower(),
                    disposition="admitted",
                    original_sha256=original_sha256,
                    extracted_sha256=extracted_sha256,
                    extraction_method=extraction_method,
                    original_bytes=len(raw),
                    extracted_characters=len(text),
                    boundaries=boundaries,
                    original_relpath=original_relpath,
                    extracted_relpath=extracted_relpath,
                )
            )

        if not source_candidates:
            raise ValueError("corpus contains no admitted source after duplicate handling")

        assembled = "\n\n".join(admitted_chunks) + "\n"
        input_path = corpus_dir / "assembled_corpus.txt"
        input_path.write_text(assembled, encoding="utf-8")
        source_packet = SourcePacket(
            case_name=request.case_name.strip(),
            research_question=request.research_question.strip(),
            focal_window="not specified by the researcher at intake",
            outcome="bounded by the pinned research question; not inferred at intake",
            source_candidates=source_candidates,
            observability_notes=[
                "Source metadata and opportunity to observe remain unassessed at intake.",
                "The uploaded corpus bounds this run; source silence is not world silence.",
            ],
            proposed_next_steps=[
                "Review source criticism and corpus gaps before treating the result as confirmatory."
            ],
            limitations=[
                "The researcher declared that all admitted documents concern one bounded case.",
                "Authorship, genre, date coverage, dependence, and reliability were not inferred automatically.",
                "Results are conditional on the supplied corpus and declared rival design.",
            ],
        )
        source_packet_path = corpus_dir / "source_packet.json"
        _write_json(source_packet_path, source_packet)
        theories_path: Path | None = None
        theory_sha256: str | None = None
        if theory_material:
            theories_path = corpus_dir / "theories.txt"
            theories_path.write_text(theory_material + "\n", encoding="utf-8")
            theory_sha256 = _sha256_bytes(theory_material.encode("utf-8"))

        receipt = CorpusReceipt(
            corpus_id=corpus_id,
            created_at=_utcnow(),
            case_name=request.case_name.strip(),
            research_question=request.research_question.strip(),
            inference_mode=request.inference_mode,
            case_scope_declaration=(
                "The researcher confirmed that every admitted document belongs to one bounded case."
            ),
            documents=receipts,
            admitted_source_ids=[source.source_id or "" for source in source_candidates],
            assembled_corpus_sha256=_sha256_bytes(assembled.encode("utf-8")),
            assembled_characters=len(assembled),
            source_packet_sha256=_sha256_bytes(source_packet_path.read_bytes()),
            theory_material_sha256=theory_sha256,
            limitations=list(source_packet.limitations),
        )
        receipt_path = corpus_dir / "corpus_receipt.json"
        _write_json(receipt_path, receipt)
        return CorpusArtifacts(
            receipt=receipt,
            corpus_dir=corpus_dir,
            input_path=input_path,
            source_packet_path=source_packet_path,
            receipt_path=receipt_path,
            theories_path=theories_path,
        )
    except Exception:
        # The unique target was created by this call and was never returned to a
        # client, so a failed intake must not retain partial uploaded documents.
        if corpus_dir.exists():
            shutil.rmtree(corpus_dir)
        raise


def load_corpus_artifacts(corpus_id: str, *, corpus_root: Path) -> CorpusArtifacts:
    """Resolve one previously persisted corpus without accepting a path from the client."""

    if not CORPUS_ID_PATTERN.fullmatch(corpus_id):
        raise ValueError("invalid corpus id")
    corpus_dir = corpus_root.expanduser().resolve() / corpus_id
    receipt_path = corpus_dir / "corpus_receipt.json"
    if not receipt_path.is_file():
        raise ValueError(f"corpus not found: {corpus_id}")
    receipt = CorpusReceipt.model_validate_json(receipt_path.read_text(encoding="utf-8"))
    if receipt.corpus_id != corpus_id:
        raise ValueError("corpus receipt identity mismatch")
    input_path = corpus_dir / "assembled_corpus.txt"
    source_packet_path = corpus_dir / "source_packet.json"
    if not input_path.is_file() or not source_packet_path.is_file():
        raise ValueError("corpus artifacts are incomplete")
    if _sha256_bytes(input_path.read_bytes()) != receipt.assembled_corpus_sha256:
        raise ValueError("assembled corpus hash does not match its receipt")
    if _sha256_bytes(source_packet_path.read_bytes()) != receipt.source_packet_sha256:
        raise ValueError("source packet hash does not match its receipt")
    theories_path = corpus_dir / "theories.txt"
    if receipt.inference_mode == "theory_first" and not theories_path.is_file():
        raise ValueError("theory-first corpus is missing its theory material")
    if receipt.theory_material_sha256 is not None:
        theory_text = theories_path.read_text(encoding="utf-8").strip()
        if _sha256_bytes(theory_text.encode("utf-8")) != receipt.theory_material_sha256:
            raise ValueError("theory material hash does not match its receipt")
    return CorpusArtifacts(
        receipt=receipt,
        corpus_dir=corpus_dir,
        input_path=input_path,
        source_packet_path=source_packet_path,
        receipt_path=receipt_path,
        theories_path=theories_path if theories_path.is_file() else None,
    )
