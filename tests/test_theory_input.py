"""Focused contract tests for the bounded QC neutral-theory intake."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest
from pydantic import ValidationError

from pt.cli import main
from pt.pipeline import _initial_inference_status, _theory_reuse_evidence_ids
from pt.schemas import (
    Evidence,
    ExtractionResult,
    Hypothesis,
    HypothesisSpace,
    LLMClientRuntimeBinding,
    Prediction,
    InferenceDesign,
)
from pt.theory_input import (
    FrozenHypothesisInput,
    QCP5TheoryInput,
    QCTheoryInput,
    compile_qc_theory_input,
    load_frozen_hypothesis_input,
    load_qc_theory_input,
)


FIXTURE = (
    Path(__file__).parents[1]
    / "input_text"
    / "theories"
    / "qc_brumaire_neutral_theory_v1.json"
)
FROZEN_HYPOTHESES = (
    Path(__file__).parents[1]
    / "input_text"
    / "theories"
    / "qc_brumaire_hypothesis_space_v1.json"
)
P5_FIXTURE = (
    Path(__file__).parents[1]
    / "input_text"
    / "theories"
    / "qc_p5_process_tracing_input_v1.json"
)
P5_FROZEN_HYPOTHESES = (
    Path(__file__).parents[1]
    / "input_text"
    / "theories"
    / "qc_p5_psychosisbank_hypothesis_space_v1.json"
)


def _payload() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _rehash_theory(payload: dict) -> None:
    from hashlib import sha256

    canonical = json.dumps(
        payload["neutral_theory"],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    payload["neutral_theory_sha256"] = sha256(canonical.encode()).hexdigest()


def test_compiles_qc_neutral_theory_without_losing_roles() -> None:
    receipt = load_qc_theory_input(FIXTURE)

    assert receipt.producer_revision == (
        "d921baaf6f2b661e68d24aa243ee05da7fbe1823"
    )
    assert receipt.proposition_ids == ["h1", "h2", "h3"]
    assert receipt.research_question.startswith("Why did the French Revolution")
    assert "## Proposition h1" in receipt.compiled_material
    assert "Condition: Fragmented civilian elites" in receipt.compiled_material
    assert "Mechanism: They coordinated a constitutional revision" in (
        receipt.compiled_material
    )
    assert "Outcome: Representative power was reduced" in receipt.compiled_material
    assert "not as source evidence" in receipt.compiled_material


def test_rejects_changed_neutral_theory_without_matching_hash() -> None:
    payload = _payload()
    payload["neutral_theory"]["propositions"][0]["authoritative_statement"] += "!"

    with pytest.raises(ValidationError, match="neutral theory hash"):
        QCTheoryInput.model_validate(payload)


def test_rejects_causalized_relation_even_with_matching_hash() -> None:
    payload = _payload()
    root = payload["neutral_theory"]["propositions"][0]["components"][0]
    root["predicate"]["term"] = "causes"
    _rehash_theory(payload)

    with pytest.raises(ValidationError, match="brumaire:explains_through"):
        QCTheoryInput.model_validate(payload)


def test_rejects_role_reversal_even_with_matching_hash() -> None:
    payload = _payload()
    participants = payload["neutral_theory"]["propositions"][1]["components"][0][
        "participants"
    ]
    participants[0], participants[1] = participants[1], participants[0]
    _rehash_theory(payload)

    with pytest.raises(ValidationError, match="condition, mechanism, outcome"):
        QCTheoryInput.model_validate(payload)


def test_rejects_substituted_producer_revision() -> None:
    payload = _payload()
    payload["producer"]["revision"] = "a" * 40

    with pytest.raises(ValidationError, match="literal_error"):
        QCTheoryInput.model_validate(payload)


def test_rejects_role_from_unregistered_namespace() -> None:
    payload = _payload()
    root = payload["neutral_theory"]["propositions"][0]["components"][0]
    root["participants"][0]["role"]["namespace"] = "fixture-local"
    _rehash_theory(payload)

    with pytest.raises(ValidationError, match="condition, mechanism, outcome"):
        QCTheoryInput.model_validate(payload)


def test_receipt_binds_exact_input_bytes() -> None:
    raw = FIXTURE.read_bytes()
    contract = QCTheoryInput.model_validate_json(raw)
    receipt = compile_qc_theory_input(contract, raw)

    changed_bytes = raw + b"\n"
    changed_receipt = compile_qc_theory_input(contract, changed_bytes)
    assert receipt.input_contract_sha256 != changed_receipt.input_contract_sha256
    assert receipt.compiled_material_sha256 == changed_receipt.compiled_material_sha256


def test_loads_frozen_hypotheses_with_same_case_reuse_boundary() -> None:
    theory_receipt = load_qc_theory_input(FIXTURE)
    receipt = load_frozen_hypothesis_input(
        FROZEN_HYPOTHESES,
        theory_receipt=theory_receipt,
    )

    assert receipt.hypothesis_ids == ["h1", "h2", "h3"]
    assert receipt.theory_evidence_relationship == "same_case_reuse"
    assert all(
        not hypothesis.generation_evidence_ids
        for hypothesis in receipt.hypothesis_space.hypotheses
    )
    assert _initial_inference_status(
        InferenceDesign(
            mode="theory_first",
            theory_evidence_relationship="same_case_reuse",
        )
    ) == "exploratory_post_selection"
    extraction = ExtractionResult(
        evidence=[
            Evidence(
                id="evi_same_case",
                source_text="The source records the bounded historical trace.",
                type="empirical",
                description="A reused-case observation.",
                source_id="source_a",
                speaker="record",
                temporal_proximity=1.0,
                causal_relevance=1.0,
                reliability=0.9,
            )
        ],
        summary="One reused-case observation.",
    )
    assert _theory_reuse_evidence_ids(
        InferenceDesign(
            mode="theory_first",
            theory_evidence_relationship="same_case_reuse",
        ),
        extraction,
    ) == ["evi_same_case"]


def test_rejects_changed_frozen_hypothesis_without_matching_hash() -> None:
    payload = json.loads(FROZEN_HYPOTHESES.read_text(encoding="utf-8"))
    payload["hypothesis_space"]["hypotheses"][0]["description"] += "!"

    with pytest.raises(ValidationError, match="canonical hypothesis-space hash"):
        FrozenHypothesisInput.model_validate(payload)


def test_compiles_p5_process_structure_and_selection_limit() -> None:
    receipt = load_qc_theory_input(P5_FIXTURE)

    assert receipt.proposition_ids == ["P5"]
    assert receipt.neutral_theory_version == "p5-v1"
    assert "P5 / p5-v1" in receipt.compiled_material
    assert (
        "Where cleaning, anonymization, repository curation, permissions, priority "
        "concerns, criticism, and publication pressure remain individualized"
        in receipt.compiled_material
    )
    assert "Researchers calculate labour, risk, timing, and exposure" in (
        receipt.compiled_material
    )
    assert "Researchers weigh labour, risk, timing, and exposure" in (
        receipt.compiled_material
    )
    assert "delayed disclosure, restricted disclosure, minimum compliance" in (
        receipt.compiled_material
    )
    assert "case was selected after an analyst scan" in receipt.compiled_material
    assert "do not treat source availability or case selection as confirmation" in (
        receipt.compiled_material
    )


def test_p5_contract_rejects_changed_proposition_semantics() -> None:
    payload = json.loads(P5_FIXTURE.read_text(encoding="utf-8"))
    payload["proposition"]["mechanism"]["predicate"] = "causes"

    with pytest.raises(ValidationError, match="literal_error"):
        QCP5TheoryInput.model_validate(payload)


def test_loads_p5_frozen_hypotheses_as_independent_new_case_evidence() -> None:
    theory_receipt = load_qc_theory_input(P5_FIXTURE)
    receipt = load_frozen_hypothesis_input(
        P5_FROZEN_HYPOTHESES,
        theory_receipt=theory_receipt,
    )

    assert receipt.hypothesis_ids == ["h1", "h2", "h3"]
    assert receipt.source_model == "deterministic-reviewed-design"
    assert receipt.theory_evidence_relationship == "independent"
    assert _initial_inference_status(
        InferenceDesign(
            mode="theory_first",
            theory_evidence_relationship="independent",
        )
    ) == "confirmatory_eligible_theory_first"
    assert all(
        not hypothesis.generation_evidence_ids
        for hypothesis in receipt.hypothesis_space.hypotheses
    )


def test_p5_frozen_hypotheses_reject_wrong_theory_receipt() -> None:
    theory_receipt = load_qc_theory_input(P5_FIXTURE)
    changed = theory_receipt.model_copy(
        update={"compiled_material": theory_receipt.compiled_material + "\n"}
    )

    with pytest.raises(ValueError, match="different theory-input receipt"):
        load_frozen_hypothesis_input(P5_FROZEN_HYPOTHESES, theory_receipt=changed)


def _runtime_binding() -> LLMClientRuntimeBinding:
    return LLMClientRuntimeBinding(
        package="llm_client",
        expected_revision="a" * 40,
        actual_revision="a" * 40,
        imported_file="/tmp/llm_client/__init__.py",
        git_root="/tmp/llm_client",
        tracked_worktree_clean=True,
        manifest_path="/tmp/runtime.json",
        manifest_sha256="b" * 64,
    )


class _FakeResult:
    def model_dump(self) -> dict[str, bool]:
        return {"ok": True}


def test_cli_passes_compiled_contract_to_theory_first_pipeline(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    captured: dict[str, object] = {}
    input_path = tmp_path / "case.txt"
    output_dir = tmp_path / "out"
    input_path.write_text("Bounded historical source text.", encoding="utf-8")

    def fake_run_pipeline(text: str, **kwargs: object) -> _FakeResult:
        captured["text"] = text
        captured["kwargs"] = kwargs
        return _FakeResult()

    monkeypatch.setattr("pt.pipeline.run_pipeline", fake_run_pipeline)
    monkeypatch.setattr(
        "pt.runtime_binding.validate_llm_client_runtime",
        _runtime_binding,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pt",
            str(input_path),
            "--theory-contract",
            str(FIXTURE),
            "--output-dir",
            str(output_dir),
            "--reasoning-effort",
            "medium",
            "--model-justification",
            "Exercise the bounded typed theory-input seam.",
            "--trace-id",
            "qc-theory-input-test",
            "--json-only",
        ],
    )

    main()

    receipt = load_qc_theory_input(FIXTURE)
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["theories"] == receipt.compiled_material
    assert kwargs["research_question"] == receipt.research_question
    assert kwargs["inference_design"].mode == "theory_first"
    assert json.loads(
        (output_dir / "theory_input_receipt.json").read_text(encoding="utf-8")
    )["input_contract_sha256"] == receipt.input_contract_sha256
    assert (output_dir / "theory_material.txt").read_text(encoding="utf-8") == (
        receipt.compiled_material
    )


def test_cli_admits_frozen_hypotheses_without_regeneration(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    captured: dict[str, object] = {}
    input_path = tmp_path / "case.txt"
    output_dir = tmp_path / "out"
    input_path.write_text("Bounded historical source text.", encoding="utf-8")

    def fake_run_pipeline(text: str, **kwargs: object) -> _FakeResult:
        captured["text"] = text
        captured["kwargs"] = kwargs
        return _FakeResult()

    monkeypatch.setattr("pt.pipeline.run_pipeline", fake_run_pipeline)
    monkeypatch.setattr(
        "pt.runtime_binding.validate_llm_client_runtime",
        _runtime_binding,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pt",
            str(input_path),
            "--theory-contract",
            str(FIXTURE),
            "--frozen-hypotheses",
            str(FROZEN_HYPOTHESES),
            "--output-dir",
            str(output_dir),
            "--reasoning-effort",
            "medium",
            "--model-justification",
            "Exercise the bounded frozen-hypothesis seam.",
            "--trace-id",
            "qc-frozen-hypothesis-test",
            "--json-only",
        ],
    )

    main()

    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert [
        hypothesis.id for hypothesis in kwargs["frozen_hypothesis_space"].hypotheses
    ] == ["h1", "h2", "h3"]
    assert kwargs["inference_design"].mode == "theory_first"
    assert (
        kwargs["inference_design"].theory_evidence_relationship
        == "same_case_reuse"
    )
    assert kwargs["partition_repair_attempts"] == 0
    assert (output_dir / "frozen_hypothesis_receipt.json").is_file()


def test_cli_admits_p5_as_independent_case_appraisal(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    captured: dict[str, object] = {}
    input_path = tmp_path / "case.txt"
    output_dir = tmp_path / "out"
    input_path.write_text("Independent project records.", encoding="utf-8")

    def fake_run_pipeline(text: str, **kwargs: object) -> _FakeResult:
        captured["text"] = text
        captured["kwargs"] = kwargs
        return _FakeResult()

    monkeypatch.setattr("pt.pipeline.run_pipeline", fake_run_pipeline)
    monkeypatch.setattr(
        "pt.runtime_binding.validate_llm_client_runtime",
        _runtime_binding,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pt",
            str(input_path),
            "--theory-contract",
            str(P5_FIXTURE),
            "--frozen-hypotheses",
            str(P5_FROZEN_HYPOTHESES),
            "--output-dir",
            str(output_dir),
            "--reasoning-effort",
            "medium",
            "--model-justification",
            "Test reviewed P5 against evidence outside its generating interviews.",
            "--trace-id",
            "qc-p5-independent-case-test",
            "--json-only",
        ],
    )

    main()

    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["research_question"].startswith("What best explains")
    assert kwargs["inference_design"].mode == "theory_first"
    assert kwargs["inference_design"].theory_evidence_relationship == "independent"
    assert kwargs["partition_repair_attempts"] == 0
    assert [
        hypothesis.id for hypothesis in kwargs["frozen_hypothesis_space"].hypotheses
    ] == ["h1", "h2", "h3"]
    assert json.loads(
        (output_dir / "theory_input_receipt.json").read_text(encoding="utf-8")
    )["proposition_ids"] == ["P5"]


def test_cli_prepares_hypotheses_without_exposing_corpus_evidence(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    captured: dict[str, object] = {}
    output_dir = tmp_path / "out"

    def fake_hypothesize(extraction: object, **kwargs: object) -> HypothesisSpace:
        captured["extraction"] = extraction
        captured["kwargs"] = kwargs
        return HypothesisSpace(
            research_question=str(kwargs["research_question"]),
            hypotheses=[
                Hypothesis(
                    id="h1",
                    description="A bounded candidate explanation.",
                    source="generated",
                    generation_rationale="Derived from the supplied theory contract.",
                    theoretical_basis="The reviewed proposition supplies the lens.",
                    causal_mechanism="Condition activates a mechanism before the outcome.",
                    observable_predictions=[
                        Prediction(
                            id="pred_h1_01",
                            description="A prospective trace would be observable.",
                        )
                    ],
                )
            ],
        )

    monkeypatch.setattr("pt.pass_hypothesize.run_hypothesize", fake_hypothesize)
    monkeypatch.setattr(
        "pt.runtime_binding.validate_llm_client_runtime",
        _runtime_binding,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pt",
            "--theory-contract",
            str(FIXTURE),
            "--prepare-hypotheses-only",
            "--output-dir",
            str(output_dir),
            "--reasoning-effort",
            "medium",
            "--model-justification",
            "Exercise the bounded typed theory-input seam.",
            "--trace-id",
            "qc-theory-input-prepare-test",
        ],
    )

    main()

    assert captured["extraction"].evidence == []
    generation_view = captured["kwargs"]["generation_view"]
    assert generation_view.mode == "theory_first"
    assert generation_view.visible_evidence_ids == []
    assert captured["kwargs"]["trace_id"] == "qc-theory-input-prepare-test"
    assert (output_dir / "hypothesis_space.json").is_file()


def test_cli_rejects_corpus_input_during_hypothesis_preparation(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "case.txt"
    input_path.write_text("Corpus content must not enter preparation.", encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pt",
            str(input_path),
            "--theory-contract",
            str(FIXTURE),
            "--prepare-hypotheses-only",
            "--reasoning-effort",
            "medium",
            "--model-justification",
            "Exercise the bounded typed theory-input seam.",
        ],
    )

    with pytest.raises(SystemExit, match="1"):
        main()
