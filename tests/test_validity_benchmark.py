"""Deterministic and corruption checks for the Plan 043 known-DGP preflight."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pt.validity_benchmark import (
    FAMILIES,
    canonical_bytes,
    compute_metrics,
    generate_bundle,
    oracle_predictions,
    preflight_readout,
    run_corruption_controls,
    sha256,
    validate_prediction_coverage,
    verify_written_bundle,
    write_bundle,
)


def test_generator_is_deterministic_and_balanced() -> None:
    first = generate_bundle()
    second = generate_bundle()
    assert canonical_bytes(first) == canonical_bytes(second)
    assert len(first.public_cases) == 132
    held_out = [item for item in first.public_cases if item.split == "held_out"]
    assert len(held_out) == 96
    assert {family: sum(item.family == family for item in held_out) for family in FAMILIES} == {
        family: 16 for family in FAMILIES
    }


def test_public_packets_do_not_contain_latent_answers() -> None:
    bundle = generate_bundle()
    public_bytes = canonical_bytes([item.model_dump(mode="json") for item in bundle.public_cases])
    assert b'"likelihoods"' not in public_bytes
    assert b'"true_hypothesis"' not in public_bytes
    assert b'"expected_top_hypothesis"' not in public_bytes
    assert b'"dependence_by_hypothesis"' not in public_bytes
    assert b'"ancestry_id"' not in public_bytes
    evidence_surfaces = " ".join(
        f"{item.proposition} {item.citation_anchor} {item.context_window}"
        for case in bundle.public_cases
        for item in case.evidence
    )
    assert "predicted most directly by" not in evidence_surfaces
    assert "bears on h" not in evidence_surfaces
    assert "leading parent" not in public_bytes.decode("utf-8")


def test_partition_target_does_not_reveal_the_latent_leader() -> None:
    bundle = generate_bundle()
    matches = 0
    for public, latent in zip(bundle.public_cases, bundle.latent_cases, strict=True):
        partition = next(
            item for item in public.stress_variants if item.kind == "partition_split"
        )
        matches += int(partition.payload["parent"] == latent.true_hypothesis)
    assert 0 < matches < len(bundle.public_cases)


def test_written_bundle_verifies_and_tampering_fails(tmp_path: Path) -> None:
    target = tmp_path / "suite"
    write_bundle(generate_bundle(), target)
    manifest = verify_written_bundle(target)
    assert manifest["held_out_case_count"] == 96
    packet_path = target / "packets.json"
    packet_path.write_bytes(packet_path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="packets.json hash drift"):
        verify_written_bundle(target)


def test_oracle_preflight_recomputes_every_binding_metric() -> None:
    bundle = generate_bundle()
    predictions = oracle_predictions(bundle)
    metrics = compute_metrics(bundle, predictions)
    readout = preflight_readout(bundle, "0" * 64)
    assert len(readout.metrics) == 14
    assert {item.id for item in readout.metrics} <= set(metrics)
    assert all(item.passed for item in readout.metrics)
    assert readout.build_adequacy_passed is True
    assert readout.empirical_claim_licensed is False


def test_missing_prediction_and_evidence_coverage_fail_loud() -> None:
    bundle = generate_bundle()
    predictions = oracle_predictions(bundle)
    with pytest.raises(ValueError, match="case coverage"):
        validate_prediction_coverage(bundle, predictions[:-1])
    corrupted = predictions[0].model_copy(
        update={"evidence_scores": dict(list(predictions[0].evidence_scores.items())[1:])}
    )
    with pytest.raises(ValueError, match="evidence coverage"):
        validate_prediction_coverage(bundle, [corrupted, *predictions[1:]])


def test_all_preregistered_corruption_classes_are_exercised() -> None:
    controls = run_corruption_controls(generate_bundle())
    assert controls == {
        "manifest_tamper_rejected": True,
        "missing_trace_rejected": True,
        "duplicate_new_id_rejected": True,
        "entity_pair_required": True,
        "partition_parent_required": True,
        "negative_null_control_present": True,
        "overweighting_negative_rejected": True,
        "duplicate_metric_uses_support_shift": True,
    }


def test_preflight_cli_artifact_is_explicitly_non_empirical(tmp_path: Path) -> None:
    bundle = generate_bundle()
    target = tmp_path / "suite"
    result = write_bundle(bundle, target)
    readout = preflight_readout(bundle, result["receipt"]["manifest_sha256"])
    path = target / "preflight_readout.json"
    path.write_bytes(canonical_bytes(readout) + b"\n")
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["build_adequacy_passed"] is True
    assert loaded["empirical_claim_licensed"] is False
    assert loaded["next_action"] == "implement_model_adapter_before_paid_execution"


def test_case_hash_changes_when_public_semantics_change() -> None:
    case = generate_bundle().public_cases[0]
    changed = case.model_copy(update={"research_question": case.research_question + " changed"})
    assert sha256(case) != sha256(changed)
