"""Derive one public inference-readout policy for every analyst-facing surface."""

from __future__ import annotations

from pt.schemas import (
    InferenceDesign,
    InferenceReadoutPolicy,
    InferenceStatus,
    ProcessTracingResult,
)


_CONFIRMATORY_STATUSES: frozenset[InferenceStatus] = frozenset(
    {
        "confirmatory_eligible_theory_first",
        "confirmatory_eligible_discovery_evaluation_split",
    }
)


def inference_readout_for_status(status: InferenceStatus) -> InferenceReadoutPolicy:
    """Return the public claim ceiling for one system-recorded inference status."""

    if status in _CONFIRMATORY_STATUSES:
        return InferenceReadoutPolicy(
            kind="confirmatory_comparative_support",
            label="Confirmatory comparative support",
            normalized_comparative_support_available=True,
            hypothesis_verdicts_available=True,
            explanation=(
                "The declared design keeps hypothesis formulation separate from "
                "the evidence used for this comparative update."
            ),
            next_step=(
                "Inspect support sensitivity, provenance, rival predictions, and "
                "source limits before interpreting the ranking."
            ),
        )
    if status == "exploratory_post_selection":
        return InferenceReadoutPolicy(
            kind="exploratory_appraisal",
            label="Exploratory appraisal",
            normalized_comparative_support_available=False,
            hypothesis_verdicts_available=False,
            explanation=(
                "The hypotheses were formulated with evidence that overlaps this "
                "corpus, or were otherwise revised after exposure. The neutralized "
                "update is retained for audit, but it does not provide an informative "
                "confirmatory ranking or hypothesis verdict."
            ),
            next_step=(
                "Use the candidate explanations, reviewed mechanism, provenance, and "
                "follow-up tests; freeze the rivals before evaluating distinct evidence."
            ),
        )
    return InferenceReadoutPolicy(
        kind="unclassified_unavailable",
        label="Inference readout unavailable",
        normalized_comparative_support_available=False,
        hypothesis_verdicts_available=False,
        explanation=(
            "This legacy result does not record a valid inference design and evidence-"
            "exposure status, so normalized support cannot be published safely."
        ),
        next_step="Rerun with an explicit inference design and recorded formulation view.",
    )


def inference_readout_for_design(design: InferenceDesign) -> InferenceReadoutPolicy:
    """Derive the pre-run readout consequence shown in the workbench."""

    if design.mode == "theory_first":
        status: InferenceStatus = (
            "confirmatory_eligible_theory_first"
            if design.theory_evidence_relationship == "independent"
            else "exploratory_post_selection"
        )
    elif design.mode == "discovery_evaluation_split":
        status = "confirmatory_eligible_discovery_evaluation_split"
    else:
        status = "exploratory_post_selection"
    return inference_readout_for_status(status)


def inference_readout_for_result(
    result: ProcessTracingResult,
) -> InferenceReadoutPolicy:
    """Derive the public readout from the result's system-owned status."""

    return inference_readout_for_status(result.inference_status)
