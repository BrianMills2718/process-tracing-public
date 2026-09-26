from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from pt.segmented_source import (
    AtomicPlainTextSourceDocumentV1,
    DocumentSegmentationPlanV1,
    SegmentedSourceBundleV1,
    compile_segmented_source_bundle,
    load_segmented_source_bundle,
)
from pt.pipeline import run_pipeline


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "segmented_source_v1"
PRODUCER_REVISION = "75963cc4fdb0208e0108947e6b156a8d9895b648"


def _payload(name: str) -> dict[str, object]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _canonical_sha(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _repair_plan_digest(payload: dict[str, object]) -> None:
    body = {key: value for key, value in payload.items() if key not in {"plan_id", "plan_digest"}}
    digest = _canonical_sha(body)
    payload["plan_digest"] = digest
    payload["plan_id"] = f"segplan1_{digest[:24]}"


def test_valid_upstream_fixture_compiles_exact_work_units() -> None:
    bundle = load_segmented_source_bundle(
        FIXTURE_DIR / "source_document.json",
        FIXTURE_DIR / "segmentation_plan.json",
        producer_revision=PRODUCER_REVISION,
    )

    assert bundle.source_document.source_content_sha256 == (
        "b19d27999c094ec3b4e653f992296d71cc7118091d775d54abe2ee2de70753be"
    )
    assert tuple(
        atom_id for unit in bundle.work_units for atom_id in unit.atom_ids
    ) == tuple(atom.atom_id for atom in bundle.source_document.atoms)
    assert all(unit.producer_revision == PRODUCER_REVISION for unit in bundle.work_units)
    assert all(unit.segmentation_plan_digest == bundle.segmentation_plan.plan_digest for unit in bundle.work_units)


def test_source_digest_corruption_fails_closed() -> None:
    payload = _payload("source_document.json")
    payload["source_digest"] = "0" * 64
    with pytest.raises(ValidationError, match="source_document_digest_mismatch"):
        AtomicPlainTextSourceDocumentV1.model_validate(payload)


def test_plan_source_identity_corruption_fails_cross_contract() -> None:
    source = AtomicPlainTextSourceDocumentV1.model_validate(_payload("source_document.json"))
    payload = _payload("segmentation_plan.json")
    payload["source_document_id"] = "srcdoc1_" + "0" * 24
    _repair_plan_digest(payload)
    plan = DocumentSegmentationPlanV1.model_validate(payload)
    with pytest.raises(ValueError, match="segmentation_source_document_id_mismatch"):
        compile_segmented_source_bundle(source, plan, producer_revision=PRODUCER_REVISION)


@pytest.mark.parametrize("mutation", ["omitted", "duplicated", "reordered"])
def test_primary_atom_partition_corruption_fails(mutation: str) -> None:
    payload = _payload("segmentation_plan.json")
    atom_ids = payload["segments"][0]["atom_ids"]  # type: ignore[index]
    if mutation == "omitted":
        atom_ids.pop()
    elif mutation == "duplicated":
        atom_ids.append(atom_ids[-1])
    else:
        atom_ids[0], atom_ids[1] = atom_ids[1], atom_ids[0]
    _repair_plan_digest(payload)
    with pytest.raises(
        ValidationError,
        match="primary_partition_does_not_match_declared_atoms|primary_partition_atom_reused",
    ):
        DocumentSegmentationPlanV1.model_validate(payload)


def test_changed_atom_text_fails_even_with_recomputed_atom_hash() -> None:
    payload = _payload("source_document.json")
    atom = payload["atoms"][0]  # type: ignore[index]
    atom["exact_text"] += " changed"
    atom["text_sha256"] = hashlib.sha256(atom["exact_text"].encode()).hexdigest()
    with pytest.raises(
        ValidationError,
        match="plain_text_atom_locator_length_mismatch|source_document_digest_mismatch",
    ):
        AtomicPlainTextSourceDocumentV1.model_validate(payload)


def test_changed_segment_text_fails_atom_projection_after_hash_repair() -> None:
    source = AtomicPlainTextSourceDocumentV1.model_validate(_payload("source_document.json"))
    payload = _payload("segmentation_plan.json")
    segment = payload["segments"][0]  # type: ignore[index]
    segment["exact_text"] += " changed"
    segment["text_sha256"] = hashlib.sha256(segment["exact_text"].encode()).hexdigest()
    _repair_plan_digest(payload)
    plan = DocumentSegmentationPlanV1.model_validate(payload)
    with pytest.raises(ValueError, match="segmentation_segment_text_does_not_match_atoms"):
        compile_segmented_source_bundle(source, plan, producer_revision=PRODUCER_REVISION)


def test_unknown_dependency_atom_fails_after_plan_digest_repair() -> None:
    source = AtomicPlainTextSourceDocumentV1.model_validate(_payload("source_document.json"))
    payload = _payload("segmentation_plan.json")
    payload["segments"][0]["dependency_atom_ids"] = ["satom1_" + "0" * 24]  # type: ignore[index]
    _repair_plan_digest(payload)
    plan = DocumentSegmentationPlanV1.model_validate(payload)
    with pytest.raises(ValueError, match="segmentation_dependency_atom_unknown"):
        compile_segmented_source_bundle(source, plan, producer_revision=PRODUCER_REVISION)


def test_extra_field_fails_closed() -> None:
    payload = copy.deepcopy(_payload("source_document.json"))
    payload["consumer_hint"] = "trust me"
    with pytest.raises(ValidationError, match="extra_forbidden"):
        AtomicPlainTextSourceDocumentV1.model_validate(payload)


def test_pipeline_passes_validated_bundle_to_extraction_before_any_other_stage() -> None:
    bundle = load_segmented_source_bundle(
        FIXTURE_DIR / "source_document.json",
        FIXTURE_DIR / "segmentation_plan.json",
        producer_revision=PRODUCER_REVISION,
    )
    source_text = "".join(atom.exact_text for atom in bundle.source_document.atoms)

    with patch("pt.pipeline.run_extract", side_effect=RuntimeError("bounded stop")) as extract:
        with pytest.raises(RuntimeError, match="bounded stop"):
            run_pipeline(
                source_text,
                segmented_source=bundle,
                verbose=False,
            )

    assert extract.call_args.kwargs["segmented_source"] is bundle


def test_pipeline_rejects_source_text_drift_before_extraction() -> None:
    bundle = load_segmented_source_bundle(
        FIXTURE_DIR / "source_document.json",
        FIXTURE_DIR / "segmentation_plan.json",
        producer_revision=PRODUCER_REVISION,
    )
    source_text = "".join(atom.exact_text for atom in bundle.source_document.atoms)

    with patch("pt.pipeline.run_extract") as extract:
        with pytest.raises(ValueError, match="exact pipeline input"):
            run_pipeline(
                source_text + " changed",
                segmented_source=bundle,
                verbose=False,
            )
    extract.assert_not_called()


def test_every_source_character_and_primary_atom_has_exactly_one_owner() -> None:
    bundle = load_segmented_source_bundle(
        FIXTURE_DIR / "source_document.json",
        FIXTURE_DIR / "segmentation_plan.json",
        producer_revision=PRODUCER_REVISION,
    )
    atoms = bundle.source_document.atoms
    source_text = "".join(atom.exact_text for atom in atoms)
    owners = [0] * len(source_text)
    for atom in atoms:
        for index in range(atom.locator.start_char, atom.locator.end_char):
            owners[index] += 1
        assert source_text[atom.locator.start_char : atom.locator.end_char] == atom.exact_text
    assert owners and set(owners) == {1}
    primary_owners = [atom_id for unit in bundle.work_units for atom_id in unit.atom_ids]
    assert sorted(primary_owners) == sorted(atom.atom_id for atom in atoms)
    assert len(primary_owners) == len(set(primary_owners))


def test_work_units_retain_complete_lineage() -> None:
    bundle = load_segmented_source_bundle(
        FIXTURE_DIR / "source_document.json",
        FIXTURE_DIR / "segmentation_plan.json",
        producer_revision=PRODUCER_REVISION,
    )
    segments = {segment.segment_id: segment for segment in bundle.segmentation_plan.segments}
    for unit in bundle.work_units:
        segment = segments[unit.segment_id]
        assert unit.producer_revision == PRODUCER_REVISION
        assert unit.source_document_id == bundle.source_document.source_document_id
        assert unit.source_digest == bundle.source_document.source_digest
        assert unit.segmentation_plan_id == bundle.segmentation_plan.plan_id
        assert unit.segmentation_plan_digest == bundle.segmentation_plan.plan_digest
        assert unit.atom_ids == segment.atom_ids
        assert unit.dependency_atom_ids == segment.dependency_atom_ids
        assert unit.text_sha256 == hashlib.sha256(unit.exact_text.encode("utf-8")).hexdigest()


def _two_segment_bundle_with_context_dependency() -> tuple[object, list[str]]:
    """Split the upstream fixture into two segments; segment 2 cites atom 3 as context."""

    source = AtomicPlainTextSourceDocumentV1.model_validate(_payload("source_document.json"))
    atom_text = {atom.atom_id: atom.exact_text for atom in source.atoms}
    payload = _payload("segmentation_plan.json")
    original = payload["segments"][0]  # type: ignore[index]
    atom_ids = list(original["atom_ids"])
    first = copy.deepcopy(original)
    second = copy.deepcopy(original)
    for segment, ordinal, ids, dependencies in (
        (first, 1, atom_ids[:3], []),
        (second, 2, atom_ids[3:], [atom_ids[2]]),
    ):
        segment["ordinal"] = ordinal
        segment["atom_ids"] = ids
        segment["dependency_atom_ids"] = dependencies
        segment["segment_id"] = f"seg1_{ordinal:024d}"
        segment["exact_text"] = "\n".join(atom_text[atom_id] for atom_id in ids)
        segment["text_sha256"] = hashlib.sha256(segment["exact_text"].encode()).hexdigest()
    second["boundary_before"] = "topic_transition"
    payload["segments"] = [first, second]
    _repair_plan_digest(payload)
    plan = DocumentSegmentationPlanV1.model_validate(payload)
    bundle = compile_segmented_source_bundle(source, plan, producer_revision=PRODUCER_REVISION)
    return bundle, atom_ids


def test_segment_atom_and_dependency_counts_do_not_become_evidence_quantity() -> None:
    from pt.pass_extract import run_extract

    bundle, atom_ids = _two_segment_bundle_with_context_dependency()
    assert isinstance(bundle, SegmentedSourceBundleV1)
    assert len(bundle.work_units) == 2
    assert bundle.work_units[1].dependency_atom_ids == (atom_ids[2],)
    source_text = "".join(atom.exact_text for atom in bundle.source_document.atoms)
    first_quote = bundle.source_document.atoms[0].exact_text.splitlines()[0]
    inventory_prompts: list[str] = []

    # mock-ok: the LLM boundary is replaced so the test can pin how many
    # observations the model returned and compare that to transport counts.
    def fake_call(prompt, response_model, *, task, **kwargs):  # type: ignore[no-untyped-def]
        if task == "process_tracing.extract_inventory":
            inventory_prompts.append(prompt)
            evidence = (
                [
                    {
                        "id": "evi_only_trace",
                        "description": "The fixture states its research focus.",
                        "source_quote": first_quote,
                        # Plan 049: an item names the span its quote comes from.
                        "source_span_id": atom_ids[0],
                    }
                ]
                if atom_ids[0] in prompt
                else []
            )
            return response_model.model_validate(
                {"summary": "Unit inventory.", "evidence": evidence}
            )
        if task == "process_tracing.extract_structure":
            return response_model.model_validate({"summary": "Consolidated."})
        raise AssertionError(f"unexpected LLM task {task}")

    with patch("pt.pass_extract.call_llm", side_effect=fake_call):
        result = run_extract(
            source_text,
            segmented_source=bundle,
            trace_id="segmented-quantity",
            max_workers=1,
        )

    # Two segments, five atoms, and one context dependency yield exactly the
    # one observation the model extracted; transport metadata adds nothing.
    assert [evidence.id for evidence in result.evidence] == ["c01_evi_only_trace"]
    assert [span.id for span in result.source_spans] == atom_ids
    # The dependency atom is context lineage only: it is never offered to the
    # second unit as a citable primary source span.
    assert len(inventory_prompts) == 2
    second_prompt = next(prompt for prompt in inventory_prompts if atom_ids[3] in prompt)
    assert atom_ids[2] not in second_prompt
