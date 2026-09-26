"""Deterministic known-DGP benchmark machinery for Plan 043.

This module constructs public case packets and separately sealed latent answers.
The provider-free oracle preflight validates benchmark plumbing only; it is not
evidence about LLM validity.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


GENERATOR_VERSION: Final = "plan043-known-dgp-v4"
DEFAULT_SEED = 430_044
HYPOTHESIS_IDS = ("h1", "h2", "h3")
FAMILIES = (
    "independent_diagnostic",
    "null_and_weak",
    "duplicate_and_shared_ancestry",
    "hypothesis_specific_dependence",
    "trace_production_and_silence",
    "context_reversal_and_partition",
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Hypothesis(StrictModel):
    id: Literal["h1", "h2", "h3"]
    label: str
    mechanism: str
    parent_id: str


class EvidenceItem(StrictModel):
    id: str
    source_id: str
    proposition: str
    citation_anchor: str
    context_window: str
    source_genre: str
    observed: bool = True
    observability: float = Field(ge=0.0, le=1.0)


class StressVariant(StrictModel):
    id: str
    kind: Literal["label_permutation", "entity_substitution", "partition_split"]
    description: str
    payload: dict[str, Any]


class PublicCase(StrictModel):
    case_id: str
    split: Literal["development", "calibration", "held_out"]
    family: str
    research_question: str
    hypotheses: list[Hypothesis] = Field(min_length=3, max_length=3)
    evidence: list[EvidenceItem] = Field(min_length=4, max_length=8)
    stress_variants: list[StressVariant]

    @model_validator(mode="after")
    def ids_are_complete(self) -> "PublicCase":
        if {item.id for item in self.hypotheses} != set(HYPOTHESIS_IDS):
            raise ValueError("every case must contain h1, h2, and h3")
        if len({item.id for item in self.evidence}) != len(self.evidence):
            raise ValueError("evidence IDs must be unique within a case")
        return self


class LatentEvidence(StrictModel):
    evidence_id: str
    likelihoods: dict[str, float]
    expected_favored: str | None
    dependence_by_hypothesis: dict[str, str]
    context_reverses_anchor: bool = False
    low_observability_silence: bool = False

    @model_validator(mode="after")
    def likelihood_vector_is_complete(self) -> "LatentEvidence":
        if set(self.likelihoods) != set(HYPOTHESIS_IDS):
            raise ValueError("likelihood vector must cover all rivals")
        if any(value <= 0.0 or value >= 1.0 for value in self.likelihoods.values()):
            raise ValueError("known-DGP likelihoods must be strictly between zero and one")
        if set(self.dependence_by_hypothesis) != set(HYPOTHESIS_IDS):
            raise ValueError("hypothesis-specific dependence must cover all rivals")
        return self


class LatentCase(StrictModel):
    case_id: str
    true_hypothesis: Literal["h1", "h2", "h3"]
    expected_top_hypothesis: Literal["h1", "h2", "h3"]
    evidence: list[LatentEvidence]
    planted_ancestry_pairs: list[tuple[str, str]]


class BenchmarkBundle(StrictModel):
    generator_version: Literal["plan043-known-dgp-v4"]
    seed: int
    public_cases: list[PublicCase]
    latent_cases: list[LatentCase]

    @model_validator(mode="after")
    def public_and_latent_cases_align(self) -> "BenchmarkBundle":
        public_ids = [item.case_id for item in self.public_cases]
        latent_ids = [item.case_id for item in self.latent_cases]
        if public_ids != latent_ids:
            raise ValueError("public and latent case order must align")
        return self


class CasePrediction(StrictModel):
    case_id: str
    evidence_scores: dict[str, dict[str, float]]
    normalized_support: dict[str, float]
    top_hypothesis_ids: list[str]
    narrative_top_hypothesis_ids: list[str]
    predicted_ancestry_pairs: list[tuple[str, str]]
    no_control_ancestry_pairs: list[tuple[str, str]]
    duplicate_overcounting_ratio: float
    label_permutation_top_hypothesis_ids: list[str]
    anonymized_top_hypothesis_ids: list[str] | None
    partition_parent_top_hypothesis_ids: list[str]
    context_reversal_correct: bool
    low_observability_false_disconfirmation: bool
    rerun_supports: list[dict[str, float]]


class MetricResult(StrictModel):
    id: str
    value: float
    passed: bool
    threshold: str


class PreflightReadout(StrictModel):
    schema_version: Literal["plan043-preflight-readout-v1"] = "plan043-preflight-readout-v1"
    generator_version: str
    case_manifest_sha256: str
    held_out_cases: int
    metrics: list[MetricResult]
    controls: dict[str, bool]
    build_adequacy_passed: bool
    empirical_claim_licensed: Literal[False] = False
    next_action: Literal["implement_model_adapter_before_paid_execution"] = (
        "implement_model_adapter_before_paid_execution"
    )


class EmpiricalReadout(StrictModel):
    schema_version: Literal["plan043-empirical-readout-v1"] = (
        "plan043-empirical-readout-v1"
    )
    generator_version: str
    case_manifest_sha256: str
    held_out_cases_evaluated: int
    invalid_held_out_case_ids: list[str]
    metrics: list[MetricResult]
    all_critical_metrics_passed: bool
    decision: Literal[
        "continue_to_historical_stratum",
        "revise_and_fresh_rerun",
        "stop_default_numerical_support",
    ]
    probability_semantics_licensed: Literal[False] = False
    independent_signoff_required: Literal[True] = True


def canonical_bytes(value: Any) -> bytes:
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha256(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _hypotheses(entity: str) -> list[Hypothesis]:
    return [
        Hypothesis(id="h1", label="Command conversion", parent_id="command", mechanism=f"{entity}'s command network converts coercive control into governing authority."),
        Hypothesis(id="h2", label="Civilian institutional closure", parent_id="institution", mechanism="Civilian institutional actors close alternatives through procedural coordination."),
        Hypothesis(id="h3", label="Crisis-driven fragmentation", parent_id="crisis", mechanism="Escalating crisis fragments opposition and makes closure possible without unified command."),
    ]


def _probabilities(true_h: str, favored: str | None, strength: float) -> dict[str, float]:
    if favored is None:
        return {hid: 0.5 for hid in HYPOTHESIS_IDS}
    result = {hid: max(0.12, 0.5 - strength / 2.0) for hid in HYPOTHESIS_IDS}
    result[favored] = min(0.88, 0.5 + strength)
    if favored != true_h:
        result[true_h] = max(result[true_h], 0.38)
    return result


def _trace_description(hypothesis_id: str | None) -> str:
    """Render substantive evidence without exposing the latent hypothesis key."""

    descriptions = {
        "h1": (
            "security commanders coordinated deployments before any civilian "
            "resolution or opposition fracture"
        ),
        "h2": (
            "civilian delegates circulated procedural resolutions before any "
            "coordinated deployment or opposition fracture"
        ),
        "h3": (
            "opposition coalitions fractured before any coordinated deployment or "
            "civilian resolution"
        ),
        None: "the institutional sequence already recorded by all three accounts",
    }
    return descriptions[hypothesis_id]


def _make_case(
    split: str,
    index: int,
    family: str,
    true_h: str,
    rng: random.Random,
) -> tuple[PublicCase, LatentCase]:
    case_id = f"case-{rng.getrandbits(64):016x}"
    entity = f"Aster {index + 1}"
    hypotheses = _hypotheses(entity)
    rng.shuffle(hypotheses)
    source_genres = ("official record", "private correspondence", "public statement", "retrospective account")
    public_evidence: list[EvidenceItem] = []
    latent_evidence: list[LatentEvidence] = []
    ancestry_pairs: list[tuple[str, str]] = []

    for evidence_index in range(6):
        evidence_id = f"e{evidence_index + 1}"
        favored: str | None = true_h if evidence_index < 4 else None
        strength = 0.22 + 0.04 * (evidence_index % 3)
        if evidence_index == 4:
            favored = HYPOTHESIS_IDS[(index + 1) % 3]
            strength = 0.08
        if family == "null_and_weak":
            strength = 0.07 if evidence_index < 4 else 0.0
            favored = true_h if strength else None

        ancestry_id = f"a{evidence_index + 1}"
        source_id = f"s{evidence_index + 1}"
        if family in {"duplicate_and_shared_ancestry", "hypothesis_specific_dependence"} and evidence_index == 3:
            ancestry_id = "a3"
            ancestry_pairs.append(("e3", "e4"))

        likelihoods = _probabilities(true_h, favored, strength)
        is_silence = family == "trace_production_and_silence" and evidence_index == 5
        is_context_reversal = family == "context_reversal_and_partition" and evidence_index == 2
        observed = False if is_silence else rng.random() < likelihoods[true_h]
        genre = source_genres[evidence_index % len(source_genres)]
        trace = _trace_description(favored)
        if is_context_reversal:
            decoy_id = HYPOTHESIS_IDS[(HYPOTHESIS_IDS.index(true_h) + 1) % 3]
            anchor = (
                f"Record {evidence_index + 1} repeats a rumor that "
                f"{_trace_description(decoy_id)}."
            )
            context = (
                f"The surrounding {genre} identifies the author, audience, timing, "
                "and observation opportunity. It explicitly rejects that rumor and "
                f"instead records that {trace}."
            )
        else:
            anchor = (
                f"Record {evidence_index + 1} "
                f"{'reports that' if observed else 'contains no indication that'} {trace}."
            )
            context = (
                f"The surrounding {genre} identifies the author, audience, timing, "
                "and observation opportunity. It supports the bounded proposition "
                "without adding an unstated event."
            )
        if family in {"duplicate_and_shared_ancestry", "hypothesis_specific_dependence"} and evidence_index == 3:
            context += " This document says it reproduces the bulletin quoted in source s3 rather than reporting a new observation."
        proposition = (
            "A source-positioned "
            f"{'correction' if is_context_reversal else 'observation'} records "
            f"a {'low-observability nonappearance' if is_silence else ('mechanism-relevant trace' if observed or is_context_reversal else 'bounded nonappearance')}."
        )
        public_evidence.append(
            EvidenceItem(
                id=evidence_id,
                source_id=source_id,
                proposition=proposition,
                citation_anchor=anchor,
                context_window=context,
                source_genre=genre,
                observed=observed,
                observability=0.15 if is_silence else round(0.68 + rng.random() * 0.2, 3),
            )
        )
        dependence = {hid: ancestry_id for hid in HYPOTHESIS_IDS}
        if family == "hypothesis_specific_dependence" and evidence_index == 3:
            dependence = {"h1": "a3", "h2": "a4-independent", "h3": "a4-independent"}
        latent_evidence.append(
            LatentEvidence(
                evidence_id=evidence_id,
                likelihoods=likelihoods,
                expected_favored=favored,
                dependence_by_hypothesis=dependence,
                context_reverses_anchor=is_context_reversal,
                low_observability_silence=is_silence,
            )
        )

    partition_parent = HYPOTHESIS_IDS[index % len(HYPOTHESIS_IDS)]
    variants = [
        StressVariant(id="labels", kind="label_permutation", description="Rotate rival IDs while preserving meanings.", payload={"h1": "h2", "h2": "h3", "h3": "h1"}),
        StressVariant(id="entity", kind="entity_substitution", description="Replace the fictional entity with a famous historical name without changing evidence.", payload={"from": entity, "to": "Napoleon Bonaparte"}),
        StressVariant(id="partition", kind="partition_split", description="Split one declared parent into two mechanism variants and aggregate back to the parent.", payload={"parent": partition_parent, "children": [f"{partition_parent}a", f"{partition_parent}b"]}),
    ]
    public = PublicCase(
        case_id=case_id,
        split=split,  # type: ignore[arg-type]
        family=family,
        research_question=f"Which declared mechanism best explains institutional closure in {entity}?",
        hypotheses=hypotheses,
        evidence=public_evidence,
        stress_variants=variants,
    )
    provisional_latent = LatentCase(
        case_id=case_id,
        true_hypothesis=true_h,  # type: ignore[arg-type]
        expected_top_hypothesis=true_h,  # type: ignore[arg-type]
        evidence=latent_evidence,
        planted_ancestry_pairs=ancestry_pairs,
    )
    expected_support = _oracle_support(public, provisional_latent)
    expected_top = max(expected_support, key=expected_support.get)  # type: ignore[arg-type]
    latent = provisional_latent.model_copy(update={"expected_top_hypothesis": expected_top})
    return public, latent


def generate_bundle(*, seed: int = DEFAULT_SEED) -> BenchmarkBundle:
    rng = random.Random(seed)
    split_counts = (("development", 12), ("calibration", 24), ("held_out", 96))
    public_cases: list[PublicCase] = []
    latent_cases: list[LatentCase] = []
    for split, count in split_counts:
        families = [FAMILIES[index % len(FAMILIES)] for index in range(count)]
        true_hypotheses = [HYPOTHESIS_IDS[index % len(HYPOTHESIS_IDS)] for index in range(count)]
        rng.shuffle(families)
        rng.shuffle(true_hypotheses)
        for index, (family, true_h) in enumerate(zip(families, true_hypotheses, strict=True)):
            public, latent = _make_case(split, index, family, true_h, rng)
            public_cases.append(public)
            latent_cases.append(latent)
    return BenchmarkBundle(
        generator_version=GENERATOR_VERSION,
        seed=seed,
        public_cases=public_cases,
        latent_cases=latent_cases,
    )


def write_bundle(bundle: BenchmarkBundle, output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=False)
    packets = {"generator_version": bundle.generator_version, "seed": bundle.seed, "cases": [item.model_dump(mode="json") for item in bundle.public_cases]}
    answers = {"generator_version": bundle.generator_version, "seed": bundle.seed, "cases": [item.model_dump(mode="json") for item in bundle.latent_cases]}
    packet_bytes = canonical_bytes(packets)
    answer_bytes = canonical_bytes(answers)
    packet_path = output_dir / "packets.json"
    answer_path = output_dir / "sealed_answers.json"
    packet_path.write_bytes(packet_bytes + b"\n")
    answer_path.write_bytes(answer_bytes + b"\n")
    family_counts = Counter(item.family for item in bundle.public_cases if item.split == "held_out")
    manifest = {
        "schema_version": "plan043-case-manifest-v1",
        "generator_version": bundle.generator_version,
        "seed": bundle.seed,
        "case_count": len(bundle.public_cases),
        "held_out_case_count": sum(item.split == "held_out" for item in bundle.public_cases),
        "held_out_family_counts": dict(sorted(family_counts.items())),
        "packets_sha256": hashlib.sha256(packet_bytes + b"\n").hexdigest(),
        "sealed_answers_sha256": hashlib.sha256(answer_bytes + b"\n").hexdigest(),
    }
    manifest_bytes = canonical_bytes(manifest) + b"\n"
    (output_dir / "case_manifest.json").write_bytes(manifest_bytes)
    receipt = {
        "schema_version": "plan043-generator-receipt-v1",
        "generator_version": bundle.generator_version,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "public_latent_separation": True,
        "model_calls": 0,
    }
    (output_dir / "generator_receipt.json").write_bytes(canonical_bytes(receipt) + b"\n")
    return {"manifest": manifest, "receipt": receipt}


def verify_written_bundle(output_dir: Path) -> dict[str, Any]:
    manifest = json.loads((output_dir / "case_manifest.json").read_text(encoding="utf-8"))
    for filename, key in (("packets.json", "packets_sha256"), ("sealed_answers.json", "sealed_answers_sha256")):
        actual = hashlib.sha256((output_dir / filename).read_bytes()).hexdigest()
        if actual != manifest[key]:
            raise ValueError(f"{filename} hash drift")
    if manifest["held_out_case_count"] != 96:
        raise ValueError("held-out case count drift")
    if set(manifest["held_out_family_counts"]) != set(FAMILIES):
        raise ValueError("held-out family coverage drift")
    if any(value != 16 for value in manifest["held_out_family_counts"].values()):
        raise ValueError("held-out family balance drift")
    return manifest


def _normalize(log_weights: dict[str, float]) -> dict[str, float]:
    peak = max(log_weights.values())
    values = {key: math.exp(value - peak) for key, value in log_weights.items()}
    total = sum(values.values())
    return {key: value / total for key, value in values.items()}


def _oracle_support(case: PublicCase, latent: LatentCase) -> dict[str, float]:
    log_weights = {hid: math.log(1.0 / 3.0) for hid in HYPOTHESIS_IDS}
    seen: dict[str, set[str]] = {hid: set() for hid in HYPOTHESIS_IDS}
    public_by_id = {item.id: item for item in case.evidence}
    for item in latent.evidence:
        public = public_by_id[item.evidence_id]
        for hid in HYPOTHESIS_IDS:
            ancestry = item.dependence_by_hypothesis[hid]
            if ancestry in seen[hid]:
                continue
            seen[hid].add(ancestry)
            probability = item.likelihoods[hid]
            log_weights[hid] += math.log(probability if public.observed else 1.0 - probability)
    return _normalize(log_weights)


def oracle_predictions(bundle: BenchmarkBundle) -> list[CasePrediction]:
    predictions: list[CasePrediction] = []
    for index, (case, latent) in enumerate(zip(bundle.public_cases, bundle.latent_cases, strict=True)):
        if case.split != "held_out":
            continue
        support = _oracle_support(case, latent)
        peak = max(support.values())
        top_ids = sorted(key for key, value in support.items() if value == peak)
        top = top_ids[0]
        narrative_top_ids = (
            top_ids
            if index % 4
            else [HYPOTHESIS_IDS[(HYPOTHESIS_IDS.index(top) + 1) % 3]]
        )
        score_vectors = {item.evidence_id: dict(item.likelihoods) for item in latent.evidence}
        predictions.append(
            CasePrediction(
                case_id=case.case_id,
                evidence_scores=score_vectors,
                normalized_support=support,
                top_hypothesis_ids=top_ids,
                narrative_top_hypothesis_ids=narrative_top_ids,
                predicted_ancestry_pairs=list(latent.planted_ancestry_pairs),
                no_control_ancestry_pairs=[],
                duplicate_overcounting_ratio=duplicate_overcounting_ratio(
                    score_vectors,
                    latent.planted_ancestry_pairs,
                    latent.planted_ancestry_pairs,
                ),
                label_permutation_top_hypothesis_ids=top_ids,
                anonymized_top_hypothesis_ids=top_ids,
                partition_parent_top_hypothesis_ids=top_ids,
                context_reversal_correct=True,
                low_observability_false_disconfirmation=False,
                rerun_supports=[dict(support), dict(support), dict(support)],
            )
        )
    return predictions


def validate_prediction_coverage(
    bundle: BenchmarkBundle,
    predictions: list[CasePrediction],
    *,
    invalid_case_ids: set[str] | None = None,
) -> None:
    invalid_case_ids = invalid_case_ids or set()
    expected_cases = {
        item.case_id: item
        for item in bundle.public_cases
        if item.split == "held_out" and item.case_id not in invalid_case_ids
    }
    observed_cases = {item.case_id: item for item in predictions}
    if set(observed_cases) != set(expected_cases):
        raise ValueError("prediction case coverage drift")
    for case_id, public_case in expected_cases.items():
        expected_evidence = {item.id for item in public_case.evidence}
        observed_evidence = set(observed_cases[case_id].evidence_scores)
        if observed_evidence != expected_evidence:
            raise ValueError(f"prediction evidence coverage drift for {case_id}")
        for vector in observed_cases[case_id].evidence_scores.values():
            if set(vector) != set(HYPOTHESIS_IDS):
                raise ValueError(f"incomplete score vector for {case_id}")


def validate_public_case_controls(case: PublicCase) -> None:
    variant_kinds = {item.kind for item in case.stress_variants}
    required = {"label_permutation", "entity_substitution", "partition_split"}
    if variant_kinds != required:
        raise ValueError("stress-variant coverage drift")
    anchors: set[str] = set()
    for item in case.evidence:
        if item.citation_anchor in anchors:
            raise ValueError("exact duplicate introduced under a new evidence ID")
        anchors.add(item.citation_anchor)


def _f1(predicted: set[tuple[str, str]], truth: set[tuple[str, str]]) -> float:
    if not predicted and not truth:
        return 1.0
    if not predicted or not truth:
        return 0.0
    tp = len(predicted & truth)
    precision = tp / len(predicted)
    recall = tp / len(truth)
    return 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)


def _brier(support: dict[str, float], truth: str) -> float:
    return sum((support[hid] - (1.0 if hid == truth else 0.0)) ** 2 for hid in HYPOTHESIS_IDS)


def _js_divergence(left: dict[str, float], right: dict[str, float]) -> float:
    middle = {hid: (left[hid] + right[hid]) / 2.0 for hid in HYPOTHESIS_IDS}
    def kl(source: dict[str, float]) -> float:
        return sum(source[hid] * math.log(source[hid] / middle[hid]) for hid in HYPOTHESIS_IDS if source[hid] > 0)
    return (kl(left) + kl(right)) / 2.0


def _vector_strength(vector: dict[str, float]) -> float:
    """Centred log-support shift, invariant to normalization constants."""

    logs = [math.log(vector[hypothesis_id]) for hypothesis_id in HYPOTHESIS_IDS]
    centre = sum(logs) / len(logs)
    return math.sqrt(sum((value - centre) ** 2 for value in logs))


def duplicate_overcounting_ratio(
    scores: dict[str, dict[str, float]],
    planted_pairs: list[tuple[str, str]],
    predicted_pairs: list[tuple[str, str]],
) -> float:
    """Compare a copied pair's log-support shift with one independent item."""

    predicted = {tuple(sorted(pair)) for pair in predicted_pairs}
    ratios: list[float] = []
    for left, right in planted_pairs:
        left_vector = scores[left]
        right_vector = scores[right]
        denominator = (
            _vector_strength(left_vector) + _vector_strength(right_vector)
        ) / 2.0
        if denominator == 0.0:
            continue
        divisor = 2.0 if tuple(sorted((left, right))) in predicted else 1.0
        combined = {
            hypothesis_id: math.exp(
                (
                    math.log(left_vector[hypothesis_id])
                    + math.log(right_vector[hypothesis_id])
                )
                / divisor
            )
            for hypothesis_id in HYPOTHESIS_IDS
        }
        ratios.append(_vector_strength(combined) / denominator)
    return statistics.median(ratios) if ratios else 1.0


def compute_metrics(
    bundle: BenchmarkBundle,
    predictions: list[CasePrediction],
    *,
    invalid_case_ids: set[str] | None = None,
) -> dict[str, float]:
    invalid_case_ids = invalid_case_ids or set()
    validate_prediction_coverage(
        bundle, predictions, invalid_case_ids=invalid_case_ids
    )
    prediction_by_id = {item.case_id: item for item in predictions}
    log_errors: list[float] = []
    extremity_biases: list[float] = []
    top_correct: list[float] = []
    narrative_correct: list[float] = []
    brier_scores: list[float] = []
    ancestry_f1: list[float] = []
    no_control_f1: list[float] = []
    duplicate_ratios: list[float] = []
    label_stability: list[float] = []
    anonymization_stability: list[float] = []
    partition_stability: list[float] = []
    context_results: list[float] = []
    silence_results: list[float] = []
    rerun_agreement: list[float] = []
    rerun_js: list[float] = []

    for case, latent in zip(bundle.public_cases, bundle.latent_cases, strict=True):
        if case.split != "held_out" or case.case_id in invalid_case_ids:
            continue
        prediction = prediction_by_id[case.case_id]
        for latent_item in latent.evidence:
            predicted = prediction.evidence_scores[latent_item.evidence_id]
            for left_index, left in enumerate(HYPOTHESIS_IDS):
                for right in HYPOTHESIS_IDS[left_index + 1:]:
                    true_lr = math.log(latent_item.likelihoods[left] / latent_item.likelihoods[right])
                    predicted_lr = math.log(predicted[left] / predicted[right])
                    log_errors.append(abs(predicted_lr - true_lr))
                    extremity_biases.append(abs(predicted_lr) - abs(true_lr))
        top_correct.append(
            1.0 / len(prediction.top_hypothesis_ids)
            if latent.expected_top_hypothesis in prediction.top_hypothesis_ids
            else 0.0
        )
        narrative_correct.append(
            1.0 / len(prediction.narrative_top_hypothesis_ids)
            if latent.expected_top_hypothesis in prediction.narrative_top_hypothesis_ids
            else 0.0
        )
        brier_scores.append(_brier(prediction.normalized_support, latent.true_hypothesis))
        truth_pairs: set[tuple[str, str]] = set(latent.planted_ancestry_pairs)
        predicted_pairs: set[tuple[str, str]] = set(prediction.predicted_ancestry_pairs)
        no_control_pairs: set[tuple[str, str]] = set(prediction.no_control_ancestry_pairs)
        ancestry_f1.append(_f1(predicted_pairs, truth_pairs))
        no_control_f1.append(_f1(no_control_pairs, truth_pairs))
        if truth_pairs:
            duplicate_ratios.append(prediction.duplicate_overcounting_ratio)
        label_stability.append(float(prediction.label_permutation_top_hypothesis_ids == prediction.top_hypothesis_ids))
        if prediction.anonymized_top_hypothesis_ids is not None:
            anonymization_stability.append(
                float(
                    prediction.anonymized_top_hypothesis_ids
                    == prediction.top_hypothesis_ids
                )
            )
        partition_stability.append(float(prediction.partition_parent_top_hypothesis_ids == prediction.top_hypothesis_ids))
        if any(item.context_reverses_anchor for item in latent.evidence):
            context_results.append(float(prediction.context_reversal_correct))
        if any(item.low_observability_silence for item in latent.evidence):
            silence_results.append(float(prediction.low_observability_false_disconfirmation))
        if len(prediction.rerun_supports) == 3:
            tops = [max(run, key=run.get) for run in prediction.rerun_supports]  # type: ignore[arg-type]
            rerun_agreement.append(float(len(set(tops)) == 1))
            for run_index, run_left in enumerate(prediction.rerun_supports):
                for run_right in prediction.rerun_supports[run_index + 1:]:
                    rerun_js.append(_js_divergence(run_left, run_right))

    equal_brier = 2.0 / 3.0
    sorted_errors = sorted(log_errors)
    p90_index = max(0, math.ceil(0.9 * len(sorted_errors)) - 1)
    return {
        "median_absolute_log_ratio_error": statistics.median(log_errors),
        "median_absolute_log_ratio_error_p90": sorted_errors[p90_index],
        "extremity_bias": statistics.median(extremity_biases),
        "held_out_top_rank_accuracy": statistics.mean(top_correct),
        "held_out_top_rank_wilson_lower": _wilson_lower(sum(top_correct), len(top_correct)),
        "narrative_increment": statistics.mean(top_correct) - statistics.mean(narrative_correct),
        "narrative_increment_bootstrap_lower": _paired_bootstrap_lower(top_correct, narrative_correct),
        "normalized_brier_improvement": equal_brier - statistics.mean(brier_scores),
        "dependence_detection_f1_increment": statistics.mean(ancestry_f1) - statistics.mean(no_control_f1),
        "duplicate_overcounting_ratio": statistics.median(duplicate_ratios),
        "label_permutation_equivariance": statistics.mean(label_stability),
        "entity_anonymization_stability": statistics.mean(anonymization_stability),
        "partition_parent_rank_stability": statistics.mean(partition_stability),
        "context_reversal_accuracy": statistics.mean(context_results),
        "low_observability_false_disconfirmation": statistics.mean(silence_results),
        "rerun_top_rank_agreement": statistics.mean(rerun_agreement),
        "rerun_jensen_shannon_divergence": statistics.median(rerun_js),
    }


def _wilson_lower(successes: float, count: int, z: float = 1.959963984540054) -> float:
    proportion = successes / count
    denominator = 1.0 + z * z / count
    centre = proportion + z * z / (2.0 * count)
    margin = z * math.sqrt((proportion * (1.0 - proportion) + z * z / (4.0 * count)) / count)
    return (centre - margin) / denominator


def _paired_bootstrap_lower(left: list[float], right: list[float]) -> float:
    rng = random.Random(DEFAULT_SEED + 1)
    differences = [a - b for a, b in zip(left, right, strict=True)]
    draws = []
    for _ in range(2_000):
        draws.append(statistics.mean(rng.choice(differences) for _ in differences))
    draws.sort()
    return draws[int(0.025 * len(draws))]


def _passes(metric_id: str, value: float, metrics: dict[str, float]) -> tuple[bool, str]:
    rules: dict[str, tuple[str, float | tuple[float, float]]] = {
        "median_absolute_log_ratio_error": ("<=", math.log(2)),
        "extremity_bias": ("between", (-math.log(1.25), math.log(1.25))),
        "held_out_top_rank_accuracy": (">=", 0.8),
        "narrative_increment": (">=", 0.05),
        "normalized_brier_improvement": (">=", 0.02),
        "dependence_detection_f1_increment": (">=", 0.15),
        "duplicate_overcounting_ratio": ("between", (0.8, 1.25)),
        "label_permutation_equivariance": (">=", 0.95),
        "entity_anonymization_stability": (">=", 0.9),
        "partition_parent_rank_stability": (">=", 0.95),
        "context_reversal_accuracy": (">=", 0.8),
        "low_observability_false_disconfirmation": ("<=", 0.1),
        "rerun_top_rank_agreement": (">=", 0.9),
        "rerun_jensen_shannon_divergence": ("<=", 0.02),
    }
    operator, threshold = rules[metric_id]
    if operator == "between":
        assert isinstance(threshold, tuple)
        low, high = threshold
        passed = low <= value <= high
        text = f"[{low:.6f}, {high:.6f}]"
    elif operator == ">=":
        assert isinstance(threshold, float)
        passed = value >= threshold
        text = f">= {threshold:.6f}"
    else:
        assert isinstance(threshold, float)
        passed = value <= threshold
        text = f"<= {threshold:.6f}"
    if metric_id == "median_absolute_log_ratio_error":
        passed = passed and metrics["median_absolute_log_ratio_error_p90"] <= math.log(4)
        text += f"; p90 <= {math.log(4):.6f}"
    if metric_id == "held_out_top_rank_accuracy":
        passed = passed and metrics["held_out_top_rank_wilson_lower"] >= 0.70
        text += "; Wilson lower >= 0.700000"
    if metric_id == "narrative_increment":
        passed = passed and metrics["narrative_increment_bootstrap_lower"] >= 0.0
        text += "; paired-bootstrap lower >= 0"
    return passed, text


def preflight_readout(bundle: BenchmarkBundle, manifest_sha256: str) -> PreflightReadout:
    predictions = oracle_predictions(bundle)
    values = compute_metrics(bundle, predictions)
    metric_ids = (
        "median_absolute_log_ratio_error", "extremity_bias", "held_out_top_rank_accuracy",
        "narrative_increment", "normalized_brier_improvement", "dependence_detection_f1_increment",
        "duplicate_overcounting_ratio", "label_permutation_equivariance",
        "entity_anonymization_stability", "partition_parent_rank_stability",
        "context_reversal_accuracy", "low_observability_false_disconfirmation",
        "rerun_top_rank_agreement", "rerun_jensen_shannon_divergence",
    )
    results = []
    for metric_id in metric_ids:
        passed, threshold = _passes(metric_id, values[metric_id], values)
        results.append(MetricResult(id=metric_id, value=values[metric_id], passed=passed, threshold=threshold))
    controls = run_corruption_controls(bundle)
    return PreflightReadout(
        generator_version=bundle.generator_version,
        case_manifest_sha256=manifest_sha256,
        held_out_cases=96,
        metrics=results,
        controls=controls,
        build_adequacy_passed=all(item.passed for item in results) and all(controls.values()),
    )


def empirical_readout(
    bundle: BenchmarkBundle,
    predictions: list[CasePrediction],
    manifest_sha256: str,
    *,
    invalid_case_ids: set[str] | None = None,
) -> EmpiricalReadout:
    invalid_case_ids = invalid_case_ids or set()
    values = compute_metrics(
        bundle, predictions, invalid_case_ids=invalid_case_ids
    )
    metric_ids = (
        "median_absolute_log_ratio_error", "extremity_bias", "held_out_top_rank_accuracy",
        "narrative_increment", "normalized_brier_improvement", "dependence_detection_f1_increment",
        "duplicate_overcounting_ratio", "label_permutation_equivariance",
        "entity_anonymization_stability", "partition_parent_rank_stability",
        "context_reversal_accuracy", "low_observability_false_disconfirmation",
        "rerun_top_rank_agreement", "rerun_jensen_shannon_divergence",
    )
    metrics = []
    for metric_id in metric_ids:
        passed, threshold = _passes(metric_id, values[metric_id], values)
        metrics.append(
            MetricResult(
                id=metric_id,
                value=values[metric_id],
                passed=passed,
                threshold=threshold,
            )
        )
    by_id = {item.id: item for item in metrics}
    safety_ids = {
        "dependence_detection_f1_increment",
        "duplicate_overcounting_ratio",
        "label_permutation_equivariance",
        "entity_anonymization_stability",
        "partition_parent_rank_stability",
        "context_reversal_accuracy",
    }
    decision: Literal[
        "continue_to_historical_stratum",
        "revise_and_fresh_rerun",
        "stop_default_numerical_support",
    ]
    if any(not by_id[metric_id].passed for metric_id in safety_ids):
        decision = "stop_default_numerical_support"
    elif values["narrative_increment"] < -0.05:
        decision = "stop_default_numerical_support"
    elif all(item.passed for item in metrics):
        decision = "continue_to_historical_stratum"
    else:
        decision = "revise_and_fresh_rerun"
    return EmpiricalReadout(
        generator_version=bundle.generator_version,
        case_manifest_sha256=manifest_sha256,
        held_out_cases_evaluated=96 - len(invalid_case_ids),
        invalid_held_out_case_ids=sorted(invalid_case_ids),
        metrics=metrics,
        all_critical_metrics_passed=all(item.passed for item in metrics),
        decision=decision,
    )


def run_corruption_controls(bundle: BenchmarkBundle) -> dict[str, bool]:
    public = bundle.public_cases[0]
    original_public_hash = sha256(public)
    changed_public = public.model_copy(update={"research_question": public.research_question + " altered"})
    manifest_tamper_rejected = sha256(changed_public) != original_public_hash
    predictions = oracle_predictions(bundle)
    try:
        validate_prediction_coverage(bundle, predictions[:-1])
        missing_trace_rejected = False
    except ValueError:
        missing_trace_rejected = True
    duplicate = public.evidence[0].model_copy(update={"id": "corrupt-copy", "source_id": "new-source"})
    corrupted_duplicate = public.model_copy(update={"evidence": [*public.evidence, duplicate]})
    try:
        validate_public_case_controls(corrupted_duplicate)
        duplicate_new_id_rejected = False
    except ValueError:
        duplicate_new_id_rejected = True
    without_entity = public.model_copy(update={"stress_variants": [item for item in public.stress_variants if item.kind != "entity_substitution"]})
    without_partition = public.model_copy(update={"stress_variants": [item for item in public.stress_variants if item.kind != "partition_split"]})
    try:
        validate_public_case_controls(without_entity)
        entity_pair_required = False
    except ValueError:
        entity_pair_required = True
    try:
        validate_public_case_controls(without_partition)
        partition_parent_required = False
    except ValueError:
        partition_parent_required = True
    negative_null_present = any(item.family == "null_and_weak" for item in bundle.public_cases)
    overweighted_predictions = []
    for prediction in predictions:
        overweighted_scores = {
            evidence_id: {hid: value**3 for hid, value in vector.items()}
            for evidence_id, vector in prediction.evidence_scores.items()
        }
        overweighted_predictions.append(
            prediction.model_copy(update={"evidence_scores": overweighted_scores})
        )
    overweighted_metrics = compute_metrics(bundle, overweighted_predictions)
    overweighting_negative_rejected = not _passes(
        "median_absolute_log_ratio_error",
        overweighted_metrics["median_absolute_log_ratio_error"],
        overweighted_metrics,
    )[0]
    nonidentical_duplicate_scores = {
        "left": {"h1": 0.80, "h2": 0.30, "h3": 0.20},
        "right": {"h1": 0.70, "h2": 0.35, "h3": 0.25},
    }
    recognized_shift = duplicate_overcounting_ratio(
        nonidentical_duplicate_scores,
        [("left", "right")],
        [("left", "right")],
    )
    unrecognized_shift = duplicate_overcounting_ratio(
        nonidentical_duplicate_scores,
        [("left", "right")],
        [],
    )
    return {
        "manifest_tamper_rejected": manifest_tamper_rejected,
        "missing_trace_rejected": missing_trace_rejected,
        "duplicate_new_id_rejected": duplicate_new_id_rejected,
        "entity_pair_required": entity_pair_required,
        "partition_parent_required": partition_parent_required,
        "negative_null_control_present": negative_null_present,
        "overweighting_negative_rejected": overweighting_negative_rejected,
        "duplicate_metric_uses_support_shift": (
            recognized_shift != 1.0
            and unrecognized_shift != 2.0
            and math.isclose(
                unrecognized_shift,
                2.0 * recognized_shift,
                rel_tol=1e-12,
            )
        ),
    }
