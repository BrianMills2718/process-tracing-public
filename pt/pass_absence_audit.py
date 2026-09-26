"""Independent integrity boundary for observability-weighted source silence."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from llm_client import render_prompt

from pt.llm import call_llm
from pt.pass_test import complete_source_dependence_groups
from pt.schemas import (
    AbsenceResult,
    EvidenceLikelihood,
    ExtractionResult,
    HypothesisLikelihood,
    InferenceMode,
    SourceSilenceAuditResponse,
    SourceSilenceAuditResolution,
    TestingResult,
    TraceDependenceModel,
)
from pt.pass_common import PROMPTS_DIR, optional_model_kwargs


def source_silence_candidate_sha256(absence: AbsenceResult) -> str:
    payload = [item.model_dump(mode="json") for item in absence.source_silence_likelihoods]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def source_silence_testing_sha256(testing: TestingResult) -> str:
    encoded = json.dumps(
        testing.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def source_silence_extraction_sha256(extraction: ExtractionResult) -> str:
    encoded = json.dumps(
        extraction.model_dump(
            mode="json",
            exclude={"source_anchor_exclusions"},
        ),
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def source_silence_source_scope_sha256(source_scope_context: str) -> str:
    return hashlib.sha256(source_scope_context.encode()).hexdigest()


def source_silence_audit_context_sha256(
    absence: AbsenceResult,
    *,
    testing: TestingResult,
    extraction_sha256: str,
    source_scope_sha256: str,
    inference_mode: InferenceMode,
    hypothesis_ids: list[str],
    evidence_ids: list[str],
    source_ids: list[str],
) -> str:
    payload = {
        "candidate_sha256": source_silence_candidate_sha256(absence),
        "testing_sha256": source_silence_testing_sha256(testing),
        "extraction_sha256": extraction_sha256,
        "source_scope_sha256": source_scope_sha256,
        "inference_mode": inference_mode,
        "hypothesis_ids": hypothesis_ids,
        "evidence_ids": evidence_ids,
        "admitted_source_ids": source_ids,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def require_source_silence_audit_integrity(
    absence: AbsenceResult,
    resolution: SourceSilenceAuditResolution,
    *,
    testing: TestingResult,
    extraction_sha256: str,
    source_scope_context: str,
    inference_mode: InferenceMode,
    hypothesis_ids: list[str],
    evidence_ids: list[str],
    source_ids: list[str],
) -> None:
    if resolution.candidate_sha256 != source_silence_candidate_sha256(absence):
        raise ValueError("source-silence audit is stale for the candidate artifact")
    if resolution.testing_sha256 != source_silence_testing_sha256(testing):
        raise ValueError("source-silence audit is stale for the testing artifact")
    source_scope_sha256 = source_silence_source_scope_sha256(source_scope_context)
    if (
        resolution.extraction_sha256 != extraction_sha256
        or resolution.source_scope_sha256 != source_scope_sha256
    ):
        raise ValueError("source-silence audit is stale for the corpus or source scope")
    expected_context = source_silence_audit_context_sha256(
        absence,
        testing=testing,
        extraction_sha256=extraction_sha256,
        source_scope_sha256=source_scope_sha256,
        inference_mode=inference_mode,
        hypothesis_ids=hypothesis_ids,
        evidence_ids=evidence_ids,
        source_ids=source_ids,
    )
    if (
        resolution.audit_context_sha256 != expected_context
        or resolution.inference_mode != inference_mode
        or resolution.hypothesis_ids != hypothesis_ids
        or resolution.evidence_ids != evidence_ids
        or resolution.admitted_source_ids != source_ids
    ):
        raise ValueError("source-silence audit context does not match the inference input")
    candidates = {item.finding_id: item for item in absence.source_silence_likelihoods}
    judgments = {item.finding_id: item for item in resolution.judgments}
    if set(judgments) != set(candidates) or len(judgments) != len(resolution.judgments):
        raise ValueError("source-silence audit must cover every candidate exactly once")
    expected_hypotheses = set(hypothesis_ids)
    expected_evidence = set(evidence_ids)
    known_sources = set(source_ids)
    accepted_dependence_groups: set[str] = set()
    for finding_id, candidate in candidates.items():
        vector_ids = [item.hypothesis_id for item in candidate.hypothesis_likelihoods]
        if set(vector_ids) != expected_hypotheses or len(vector_ids) != len(set(vector_ids)):
            raise ValueError(f"{finding_id} must contain the complete rival likelihood vector")
        if set(candidate.query_evidence_ids_checked) != expected_evidence:
            raise ValueError(f"{finding_id} did not check the complete extracted evidence set")
        if set(candidate.partial_observation_evidence_ids) - expected_evidence:
            raise ValueError(f"{finding_id} references unknown partial observations")
        if any(item.source_id not in known_sources for item in candidate.source_opportunities):
            raise ValueError(f"{finding_id} references an unadmitted source opportunity")
        judgment = judgments[finding_id]
        if judgment.accepted and (
            candidate.missingness_state != "source_silence"
            or judgment.missingness_state != "source_silence"
            or candidate.partial_observation_evidence_ids
            or not candidate.source_opportunities
            or not candidate.dependence_group
            or not judgment.query_complete
            or not judgment.source_opportunity_supported
            or not judgment.vector_direction_supported
            or not judgment.vector_magnitude_supported
        ):
            raise ValueError(f"{finding_id} cannot be accepted for numerical updating")
        if judgment.accepted:
            assert candidate.dependence_group is not None
            if candidate.dependence_group in accepted_dependence_groups:
                raise ValueError(
                    f"{finding_id} shares an accepted observation channel; "
                    "a joint source-silence likelihood is required"
                )
            accepted_dependence_groups.add(candidate.dependence_group)


def accepted_source_silence_likelihoods(
    absence: AbsenceResult,
    resolution: SourceSilenceAuditResolution,
) -> list[EvidenceLikelihood]:
    accepted = {item.finding_id for item in resolution.judgments if item.accepted}
    return [
        EvidenceLikelihood(
            evidence_id=f"source_silence:{candidate.finding_id}",
            relevance=1.0,
            justification="Independently audited source-silence likelihood vector.",
            hypothesis_likelihoods=[
                HypothesisLikelihood(
                    hypothesis_id=item.hypothesis_id,
                    relative_likelihood=item.source_silence_probability,
                    diagnostic_type="hoop",
                )
                for item in candidate.hypothesis_likelihoods
            ],
        )
        for candidate in absence.source_silence_likelihoods
        if candidate.finding_id in accepted
    ]


def apply_accepted_source_silence(
    testing: TestingResult,
    extraction: ExtractionResult,
    absence: AbsenceResult,
    resolution: SourceSilenceAuditResolution,
) -> TestingResult:
    """Append accepted vectors and bind each to its grounded source channel."""

    likelihoods = accepted_source_silence_likelihoods(absence, resolution)
    accepted_ids = {
        item.finding_id for item in resolution.judgments if item.accepted
    }
    source_by_silence: dict[str, str] = {}
    for candidate in absence.source_silence_likelihoods:
        if candidate.finding_id not in accepted_ids:
            continue
        source_ids = {item.source_id for item in candidate.source_opportunities}
        if len(source_ids) != 1:
            raise ValueError(
                f"{candidate.finding_id} spans multiple source channels; "
                "a typed joint-source dependence contract is required"
            )
        source_by_silence[f"source_silence:{candidate.finding_id}"] = next(
            iter(source_ids)
        )

    dependence_model = complete_source_dependence_groups(
        testing.dependence_model or TraceDependenceModel(),
        extraction,
        excluded_evidence_ids={
            item.evidence_id for item in testing.evidence_exclusions
        },
        additional_source_by_evidence=source_by_silence,
    )
    return testing.model_copy(
        update={
            "evidence_likelihoods": [*testing.evidence_likelihoods, *likelihoods],
            "dependence_model": dependence_model,
        },
        deep=True,
    )


def run_source_silence_audit(
    absence: AbsenceResult,
    *,
    testing: TestingResult,
    extraction: ExtractionResult,
    source_scope_context: str,
    inference_mode: InferenceMode,
    hypothesis_ids: list[str],
    source_ids: list[str],
    model: str | None = None,
    trace_id: str,
) -> SourceSilenceAuditResolution:
    candidate_hash = source_silence_candidate_sha256(absence)
    evidence_ids = [item.id for item in extraction.evidence]
    extraction_sha256 = source_silence_extraction_sha256(extraction)
    source_scope_sha256 = source_silence_source_scope_sha256(source_scope_context)
    messages = render_prompt(
        PROMPTS_DIR / "pass3c_absence_audit.yaml",
        candidates_json=json.dumps(
            [item.model_dump(mode="json") for item in absence.source_silence_likelihoods],
            indent=2,
        ),
        extraction_json=extraction.model_dump_json(
            indent=2,
            exclude={"source_anchor_exclusions"},
        ),
        testing_json=testing.model_dump_json(indent=2),
        source_scope_context=source_scope_context,
        inference_mode=inference_mode,
        hypothesis_ids_json=json.dumps(hypothesis_ids, indent=2),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    response = call_llm(
        messages[0]["content"],
        SourceSilenceAuditResponse,
        task="process_tracing.absence_audit",
        trace_id=trace_id,
        **kwargs,
    )
    result = SourceSilenceAuditResolution(
        candidate_sha256=candidate_hash,
        testing_sha256=source_silence_testing_sha256(testing),
        extraction_sha256=extraction_sha256,
        source_scope_sha256=source_scope_sha256,
        audit_context_sha256=source_silence_audit_context_sha256(
            absence,
            testing=testing,
            extraction_sha256=extraction_sha256,
            source_scope_sha256=source_scope_sha256,
            inference_mode=inference_mode,
            hypothesis_ids=hypothesis_ids,
            evidence_ids=evidence_ids,
            source_ids=source_ids,
        ),
        inference_mode=inference_mode,
        hypothesis_ids=hypothesis_ids,
        evidence_ids=evidence_ids,
        admitted_source_ids=source_ids,
        reviewer_model=model or "default",
        judgments=response.judgments,
    )
    require_source_silence_audit_integrity(
        absence,
        result,
        testing=testing,
        extraction_sha256=extraction_sha256,
        source_scope_context=source_scope_context,
        inference_mode=inference_mode,
        hypothesis_ids=hypothesis_ids,
        evidence_ids=evidence_ids,
        source_ids=source_ids,
    )
    return result
