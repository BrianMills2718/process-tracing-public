"""Publication-aware return contract from Process Tracing to a theory owner.

This projection is intentionally narrower than :mod:`pt.export`.  It returns
one method-owned test of one externally owned proposition without exposing the
internal result as a public API or translating comparative support into a
cross-method confidence score.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pt.schemas import ProcessTracingResult


Sha256 = str


class ReturnModel(BaseModel):
    """Strict base for the public return and its reviewed input."""

    model_config = ConfigDict(extra="forbid")


class ArtifactBindingV1(ReturnModel):
    """Identity of one immutable input artifact."""

    artifact_id: str = Field(min_length=1)
    sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")


class TheoryTargetBindingV1(ReturnModel):
    """Exact externally owned proposition tested by the PT run."""

    repository: str = Field(min_length=1)
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    theory_id: str = Field(min_length=1)
    theory_version: str = Field(min_length=1)
    theory_sha256: Sha256 = Field(pattern=r"^[0-9a-f]{64}$")
    proposition_id: str = Field(min_length=1)
    authoritative_wording: str = Field(min_length=20)
    hypothesis_id: str = Field(min_length=1)


class ReviewedFindingInputV1(ReturnModel):
    """One reviewed plain-language observation tied to exact PT evidence."""

    finding_id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    wording: str = Field(min_length=20)
    evidence_ids: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_evidence(self) -> "ReviewedFindingInputV1":
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("reviewed finding duplicates evidence IDs")
        return self


class ReviewedUnresolvedInputV1(ReturnModel):
    """One unresolved inference and its exact method-owned handles."""

    question_id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    wording: str = Field(min_length=20)
    mechanism_edge_ids: list[str] = Field(default_factory=list)
    rival_pairs: list[tuple[str, str]] = Field(default_factory=list)
    source_gap_labels: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _require_handle(self) -> "ReviewedUnresolvedInputV1":
        if not (
            self.mechanism_edge_ids
            or self.rival_pairs
            or self.source_gap_labels
        ):
            raise ValueError("unresolved inference requires a method-owned handle")
        return self


class ReviewedTheoryUpdateV1(ReturnModel):
    """Researcher-reviewed implication for the externally owned theory."""

    disposition: Literal[
        "retain_unconfirmed",
        "revision_required",
        "rejection_proposed",
        "withhold",
    ]
    headline: str = Field(min_length=20)
    summary: str = Field(min_length=40)
    findings: list[ReviewedFindingInputV1] = Field(min_length=1)
    unresolved: list[ReviewedUnresolvedInputV1] = Field(min_length=1)
    allowed_uses: list[str] = Field(min_length=1)
    excluded_inferences: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_ids(self) -> "ReviewedTheoryUpdateV1":
        finding_ids = [item.finding_id for item in self.findings]
        question_ids = [item.question_id for item in self.unresolved]
        if len(finding_ids) != len(set(finding_ids)):
            raise ValueError("theory update duplicates finding IDs")
        if len(question_ids) != len(set(question_ids)):
            raise ValueError("theory update duplicates unresolved-question IDs")
        return self


class TheoryTestReturnInputV1(ReturnModel):
    """Reviewed instructions for one deterministic theory-test return."""

    schema_version: Literal["pt_theory_test_return_input_v1"] = (
        "pt_theory_test_return_input_v1"
    )
    return_id: str = Field(pattern=r"^[A-Za-z0-9_.-]+$")
    analysis_repository_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    result_artifact: ArtifactBindingV1
    central_review_artifact: ArtifactBindingV1
    theory_input_receipt_artifact: ArtifactBindingV1
    target: TheoryTargetBindingV1
    reviewed_update: ReviewedTheoryUpdateV1


class SourceSummaryV1(ReturnModel):
    source_id: str
    title: str
    source_group: str | None = None
    source_kind: str
    status: str
    evidence_count: int = Field(ge=0)


class EvidenceAnchorV1(ReturnModel):
    evidence_id: str
    description: str
    source_id: str
    source_title: str
    source_span_id: str | None = None
    source_quote: str | None = None


class ReviewedFindingV1(ReturnModel):
    finding_id: str
    wording: str
    evidence_ids: list[str]


class ReviewedUnresolvedV1(ReturnModel):
    question_id: str
    wording: str
    mechanism_edge_ids: list[str]
    rival_pairs: list[tuple[str, str]]
    source_gap_labels: list[str]


class PublicationFailureV1(ReturnModel):
    claim_id: str
    target_id: str
    claim_text: str
    source_field: str
    disposition: Literal["overstated", "unsupported"]
    reasoning: str


class PublicationGateV1(ReturnModel):
    status: Literal["accepted", "blocked"]
    public_conclusion_status: Literal["available", "withheld_pending_repair"]
    failed_claims: list[PublicationFailureV1]


class HypothesisAppraisalV1(ReturnModel):
    hypothesis_id: str
    description: str
    is_theory_target: bool
    status: str
    robustness: str
    reasoning: str


class MechanismEdgeV1(ReturnModel):
    edge_id: str
    source_stage: str
    target_stage: str
    relationship: str
    status: str
    evidence_ids: list[str]
    missing_test: str | None = None


class CaseScopeV1(ReturnModel):
    case_name: str
    research_question: str
    focal_window: str
    outcome: str
    selection_and_scope_limits: list[str]


class EvidencePacketV1(ReturnModel):
    source_count: int = Field(ge=0)
    evidence_count: int = Field(ge=0)
    sources: list[SourceSummaryV1]
    selected_evidence: list[EvidenceAnchorV1]
    high_priority_gaps: list[str]


class MethodAppraisalV1(ReturnModel):
    inference_mode: str
    inference_status: str
    theory_evidence_relationship: str
    publication_gate: PublicationGateV1
    target_status: str
    hypothesis_appraisals: list[HypothesisAppraisalV1]
    rival_pairs_without_discriminators: list[tuple[str, str]]
    grade_cap_applied: bool
    mechanism_edges: list[MechanismEdgeV1]


class TheoryUpdateV1(ReturnModel):
    disposition: Literal[
        "retain_unconfirmed",
        "revision_required",
        "rejection_proposed",
        "withhold",
    ]
    headline: str
    summary: str
    findings: list[ReviewedFindingV1]
    unresolved: list[ReviewedUnresolvedV1]
    allowed_uses: list[str]
    excluded_inferences: list[str]


class TheoryTestReturnV1(ReturnModel):
    """Stable, publication-aware result returned to a qualitative theory owner."""

    schema_version: Literal["pt_theory_test_return_v1"] = "pt_theory_test_return_v1"
    return_id: str
    producer_repository: Literal["process_tracing"] = "process_tracing"
    analysis_repository_revision: str
    result_artifact: ArtifactBindingV1
    central_review_artifact: ArtifactBindingV1
    theory_input_receipt_artifact: ArtifactBindingV1
    target: TheoryTargetBindingV1
    case_scope: CaseScopeV1
    evidence_packet: EvidencePacketV1
    method_appraisal: MethodAppraisalV1
    theory_update: TheoryUpdateV1


class _TheoryInputReceipt(ReturnModel):
    """The fields required from ``pt-theory-input-receipt/1``."""

    schema_version: Literal["pt-theory-input-receipt/1"]
    input_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    producer_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    neutral_theory_id: str
    neutral_theory_version: str
    neutral_theory_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    research_question: str = Field(min_length=1)
    proposition_ids: list[str] = Field(min_length=1)
    compiled_material_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    compiled_material: str = Field(min_length=1)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _require_artifact(path: Path, binding: ArtifactBindingV1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"artifact not found: {path}")
    observed = _sha256_file(path)
    if observed != binding.sha256:
        raise ValueError(
            f"{binding.artifact_id} sha256 mismatch: expected {binding.sha256}, "
            f"observed {observed}"
        )


def build_theory_test_return(
    result: ProcessTracingResult,
    *,
    result_path: Path,
    central_review_path: Path,
    theory_input_receipt_path: Path,
    reviewed_input: TheoryTestReturnInputV1,
) -> TheoryTestReturnV1:
    """Build one return without making semantic choices absent from reviewed input."""

    _require_artifact(result_path, reviewed_input.result_artifact)
    _require_artifact(central_review_path, reviewed_input.central_review_artifact)
    _require_artifact(
        theory_input_receipt_path,
        reviewed_input.theory_input_receipt_artifact,
    )

    persisted_result = ProcessTracingResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )
    if persisted_result != result:
        raise ValueError("result does not match the exact result artifact")
    if result.central_claim_review is None:
        raise ValueError("theory-test return requires terminal central-claim review")
    persisted_review = type(result.central_claim_review).model_validate_json(
        central_review_path.read_text(encoding="utf-8")
    )
    if persisted_review != result.central_claim_review:
        raise ValueError("central review does not match the result artifact")

    receipt = _TheoryInputReceipt.model_validate_json(
        theory_input_receipt_path.read_text(encoding="utf-8")
    )
    target = reviewed_input.target
    if target.revision != receipt.producer_revision:
        raise ValueError("target revision does not match theory input receipt")
    if target.theory_id != receipt.neutral_theory_id:
        raise ValueError("target theory ID does not match theory input receipt")
    if target.theory_version != receipt.neutral_theory_version:
        raise ValueError("target theory version does not match theory input receipt")
    if target.theory_sha256 != receipt.neutral_theory_sha256:
        raise ValueError("target theory hash does not match theory input receipt")
    if receipt.proposition_ids != [target.proposition_id]:
        raise ValueError("theory input receipt must identify exactly the target proposition")
    reviewed_wording_line = f"Reviewed wording: {target.authoritative_wording}"
    if reviewed_wording_line not in receipt.compiled_material.splitlines():
        raise ValueError("authoritative wording is absent from theory input receipt")

    hypotheses = {item.id: item for item in result.hypothesis_space.hypotheses}
    if target.hypothesis_id not in hypotheses:
        raise ValueError("target hypothesis is absent from the PT result")
    verdicts = {item.hypothesis_id: item for item in result.synthesis.verdicts}
    if target.hypothesis_id not in verdicts:
        raise ValueError("target hypothesis lacks a synthesis verdict")

    review = result.central_claim_review
    failed_claims = [
        PublicationFailureV1(
            claim_id=item.claim_id,
            target_id=item.target_id,
            claim_text=item.claim_text,
            source_field=item.source_field,
            disposition=item.disposition,
            reasoning=item.reasoning,
        )
        for item in review.claims
        if item.disposition in {"overstated", "unsupported"}
    ]
    if review.status == "blocked" and reviewed_input.reviewed_update.disposition in {
        "revision_required",
        "rejection_proposed",
    }:
        raise ValueError(
            "blocked publication cannot drive a stronger theory disposition"
        )
    target_verdict = verdicts[target.hypothesis_id]
    if target_verdict.status == "indeterminate" and reviewed_input.reviewed_update.disposition in {
        "revision_required",
        "rejection_proposed",
    }:
        raise ValueError(
            "indeterminate target appraisal cannot drive revision or rejection"
        )

    if result.source_packet is None or result.source_coverage is None:
        raise ValueError("theory-test return requires source packet and coverage")
    if result.mechanism_trace is None:
        raise ValueError("theory-test return requires a mechanism trace")
    if result.diagnostic_matrix is None:
        raise ValueError("theory-test return requires a diagnostic matrix")
    if result.inference_design is None:
        raise ValueError("theory-test return requires an inference design")
    packet = result.source_packet
    coverage = result.source_coverage
    source_items = {item.source_id: item for item in coverage.items}
    evidence_items = {item.id: item for item in result.extraction.evidence}

    selected_ids: list[str] = []
    for finding in reviewed_input.reviewed_update.findings:
        for evidence_id in finding.evidence_ids:
            if evidence_id not in evidence_items:
                raise ValueError(
                    f"reviewed finding references unknown evidence ID {evidence_id}"
                )
            if evidence_id not in selected_ids:
                selected_ids.append(evidence_id)

    edge_items = {item.edge_id: item for item in result.mechanism_trace.edges}
    pair_set = {
        tuple(pair)
        for pair in result.diagnostic_matrix.pairs_without_discriminators
    }
    for unresolved in reviewed_input.reviewed_update.unresolved:
        unknown_edges = set(unresolved.mechanism_edge_ids) - set(edge_items)
        if unknown_edges:
            raise ValueError(
                "unresolved inference references unknown mechanism edge(s): "
                + ", ".join(sorted(unknown_edges))
            )
        for pair in unresolved.rival_pairs:
            if tuple(pair) not in pair_set and tuple(reversed(pair)) not in pair_set:
                raise ValueError(
                    f"unresolved inference references unsupported rival pair {pair}"
                )
        unknown_gaps = set(unresolved.source_gap_labels) - set(
            packet.high_priority_gaps
        )
        if unknown_gaps:
            raise ValueError(
                "unresolved inference references unknown source gap(s): "
                + ", ".join(sorted(unknown_gaps))
            )

    evidence_anchors: list[EvidenceAnchorV1] = []
    for evidence_id in selected_ids:
        item = evidence_items[evidence_id]
        source = source_items.get(item.source_id or "")
        if source is None:
            raise ValueError(
                f"selected evidence {evidence_id} lacks a covered source"
            )
        evidence_anchors.append(
            EvidenceAnchorV1(
                evidence_id=item.id,
                description=item.description,
                source_id=source.source_id,
                source_title=source.title,
                source_span_id=item.source_span_id,
                source_quote=item.source_quote,
            )
        )

    stages = {item.stage_id: item for item in result.mechanism_trace.stages}
    mechanism_edges = [
        MechanismEdgeV1(
            edge_id=edge.edge_id,
            source_stage=stages[edge.source_stage_id].label,
            target_stage=stages[edge.target_stage_id].label,
            relationship=edge.relationship,
            status=edge.status,
            evidence_ids=edge.evidence_ids,
            missing_test=edge.missing_test,
        )
        for edge in result.mechanism_trace.edges
    ]

    hypothesis_appraisals = [
        HypothesisAppraisalV1(
            hypothesis_id=hypothesis.id,
            description=hypothesis.description,
            is_theory_target=hypothesis.id == target.hypothesis_id,
            status=verdicts[hypothesis.id].status,
            robustness=verdicts[hypothesis.id].posterior_robustness,
            reasoning=verdicts[hypothesis.id].reasoning,
        )
        for hypothesis in result.hypothesis_space.hypotheses
        if hypothesis.id in verdicts
    ]

    return TheoryTestReturnV1(
        return_id=reviewed_input.return_id,
        analysis_repository_revision=reviewed_input.analysis_repository_revision,
        result_artifact=reviewed_input.result_artifact,
        central_review_artifact=reviewed_input.central_review_artifact,
        theory_input_receipt_artifact=reviewed_input.theory_input_receipt_artifact,
        target=target,
        case_scope=CaseScopeV1(
            case_name=packet.case_name,
            research_question=packet.research_question,
            focal_window=packet.focal_window,
            outcome=packet.outcome,
            selection_and_scope_limits=packet.limitations,
        ),
        evidence_packet=EvidencePacketV1(
            source_count=coverage.source_count,
            evidence_count=coverage.evidence_count,
            sources=[
                SourceSummaryV1(
                    source_id=item.source_id,
                    title=item.title,
                    source_group=item.source_group,
                    source_kind=item.source_kind,
                    status=item.status,
                    evidence_count=item.evidence_count,
                )
                for item in coverage.items
            ],
            selected_evidence=evidence_anchors,
            high_priority_gaps=packet.high_priority_gaps,
        ),
        method_appraisal=MethodAppraisalV1(
            inference_mode=result.inference_design.mode,
            inference_status=result.inference_status,
            theory_evidence_relationship=result.inference_design.theory_evidence_relationship,
            publication_gate=PublicationGateV1(
                status=review.status,
                public_conclusion_status=(
                    "available"
                    if review.status == "accepted"
                    else "withheld_pending_repair"
                ),
                failed_claims=failed_claims,
            ),
            target_status=target_verdict.status,
            hypothesis_appraisals=hypothesis_appraisals,
            rival_pairs_without_discriminators=[
                cast(tuple[str, str], tuple(pair))
                for pair in result.diagnostic_matrix.pairs_without_discriminators
            ],
            grade_cap_applied=result.diagnostic_matrix.grade_cap_applied,
            mechanism_edges=mechanism_edges,
        ),
        theory_update=TheoryUpdateV1(
            disposition=reviewed_input.reviewed_update.disposition,
            headline=reviewed_input.reviewed_update.headline,
            summary=reviewed_input.reviewed_update.summary,
            findings=[
                ReviewedFindingV1(**item.model_dump())
                for item in reviewed_input.reviewed_update.findings
            ],
            unresolved=[
                ReviewedUnresolvedV1(**item.model_dump())
                for item in reviewed_input.reviewed_update.unresolved
            ],
            allowed_uses=reviewed_input.reviewed_update.allowed_uses,
            excluded_inferences=reviewed_input.reviewed_update.excluded_inferences,
        ),
    )


def write_theory_test_return(
    result: TheoryTestReturnV1,
    output_path: Path,
    *,
    overwrite: bool = False,
) -> None:
    """Write deterministic JSON and refuse implicit replacement."""

    if output_path.exists() and not overwrite:
        raise FileExistsError(
            f"theory-test return already exists: {output_path}; pass --force"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build one publication-aware Process Tracing theory-test return."
    )
    parser.add_argument("result", type=Path)
    parser.add_argument("central_review", type=Path)
    parser.add_argument("theory_input_receipt", type=Path)
    parser.add_argument("reviewed_input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    result = ProcessTracingResult.model_validate_json(
        args.result.read_text(encoding="utf-8")
    )
    reviewed_input = TheoryTestReturnInputV1.model_validate_json(
        args.reviewed_input.read_text(encoding="utf-8")
    )
    projection = build_theory_test_return(
        result,
        result_path=args.result,
        central_review_path=args.central_review,
        theory_input_receipt_path=args.theory_input_receipt,
        reviewed_input=reviewed_input,
    )
    write_theory_test_return(projection, args.output, overwrite=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
