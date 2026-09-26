"""Focused Plan 038 cross-batch identity reconciliation tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from pt.revolution_corpus import load_corpus_manifest
from pt.revolution_reconciliation import (
    ReconciliationContractError,
    bind_review_hashes,
    build_identity_neighborhoods,
    candidate_identity_cards,
    canonicalize_overlap_symmetry,
    load_effective_ledger,
    materialize_case_inventory,
    neighborhood_packets,
    reconciliation_batch_specs,
    render_reconciliation_prompt,
    resolution_sha256,
    validate_resolution_batch,
    validate_review_batch,
)
from pt.schemas_study import (
    CandidateIdentityResolution,
    CandidateIdentityResolutionBatch,
    CandidateIdentityReviewBatch,
    CandidateIdentityReviewJudgment,
    ReconciledCaseGroup,
    load_study_design,
)
from scripts.run_revolution_reconciliation import _observed_config_sha256

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
    requires_revolution_corpus,
)

# The corpus is pipeline output that is not committed to the repository.
# Skip rather than fail when this machine does not have it; a corpus that
# is present but incomplete still fails loudly.
pytestmark = requires_revolution_corpus


REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPO_ROOT / "input_text/revolution_study/corpus_v1_manifest.json"
DESIGN_PATH = REPO_ROOT / "input_text/revolution_study/study_design_v1.json"
LEDGER_PATH = Path(
    str(REVOLUTION_STUDY_ROOT) + "/"
    "adjudication_full/plan038_slice_c_full_v1/effective_ledger.json"
)


@pytest.mark.plans(38)
def test_observed_config_digest_uses_shared_client_contract() -> None:
    digest = "a" * 64
    assert _observed_config_sha256(digest) == f"sha256:{digest}"
    with pytest.raises(ValueError, match="64 hexadecimal"):
        _observed_config_sha256("not-a-digest")


@pytest.fixture(scope="module")
def reconciliation_inputs():
    manifest = load_corpus_manifest(MANIFEST_PATH)
    proposals, rejected = load_effective_ledger(LEDGER_PATH)
    neighborhoods = build_identity_neighborhoods(manifest, proposals)
    cards = candidate_identity_cards(manifest, proposals)
    packets = neighborhood_packets(neighborhoods, cards=cards)
    return manifest, proposals, rejected, neighborhoods, cards, packets


@pytest.mark.plans(38)
def test_neighborhoods_exclude_discovery_list_cooccurrence_and_replay(
    reconciliation_inputs,
) -> None:
    manifest, proposals, _rejected, first, _cards, _packets = reconciliation_inputs
    second = build_identity_neighborhoods(manifest, proposals)
    assert first == second
    assert len(first) == 272
    assert sum(len(item.candidate_ids) for item in first) == 646
    assert max(len(item.candidate_ids) for item in first) == 5
    assert not any("wiki_5612881" in evidence for item in first for evidence in item.identity_evidence)
    assert not any("wiki_5612659" in evidence for item in first for evidence in item.identity_evidence)
    assert not any("wiki_61017374" in evidence for item in first for evidence in item.identity_evidence)


@pytest.mark.plans(38)
def test_same_episode_from_two_surfaces_enters_one_semantic_neighborhood(
    reconciliation_inputs,
) -> None:
    _manifest, proposals, _rejected, neighborhoods, _cards, _packets = reconciliation_inputs
    ayutla_ids = {
        item.candidate_id
        for item in proposals
        if item.episode_name == "Revolution of Ayutla"
    }
    assert len(ayutla_ids) == 2
    matching = [
        item for item in neighborhoods if ayutla_ids <= set(item.candidate_ids)
    ]
    assert len(matching) == 1


@pytest.mark.plans(38)
def test_transport_batches_preserve_whole_neighborhoods(
    reconciliation_inputs,
) -> None:
    _manifest, _proposals, _rejected, neighborhoods, _cards, packets = reconciliation_inputs
    specs = reconciliation_batch_specs(packets)
    observed = [item for spec in specs for item in spec.neighborhood_ids]
    assert 20 <= len(specs) <= 40
    assert observed == [item.neighborhood_id for item in neighborhoods]
    assert len(observed) == len(set(observed))
    assert all(spec.candidate_count <= 24 for spec in specs)
    assert all(spec.estimated_chars <= 60_000 for spec in specs)


def _merged_resolution(neighborhood_id: str, candidate_ids: list[str]) -> CandidateIdentityResolution:
    return CandidateIdentityResolution(
        neighborhood_id=neighborhood_id,
        groups=[
            ReconciledCaseGroup(
                group_id="group_1",
                candidate_ids=candidate_ids,
                canonical_candidate_id=candidate_ids[0],
                identity_rationale="Both entries describe the same bounded episode.",
                uncertainty="Discovery-source limitations remain.",
            )
        ],
        resolution_rationale="The exact reviewed identity and boundaries agree.",
        uncertainty="This is corpus-conditional identity reconciliation.",
    )


@pytest.mark.plans(38)
def test_resolution_requires_complete_partition_and_hash_bound_review(
    reconciliation_inputs,
) -> None:
    _manifest, _proposals, _rejected, neighborhoods, _cards, _packets = reconciliation_inputs
    neighborhood = neighborhoods[0]
    resolution = _merged_resolution(
        neighborhood.neighborhood_id, neighborhood.candidate_ids
    )
    producer = CandidateIdentityResolutionBatch(resolutions=[resolution])
    validate_resolution_batch(producer, neighborhoods=[neighborhood])
    review = CandidateIdentityReviewBatch(
        judgments=[
            CandidateIdentityReviewJudgment(
                neighborhood_id=neighborhood.neighborhood_id,
                resolution_sha256=resolution_sha256(resolution),
                disposition="accepted",
                review_rationale="The complete source-bounded partition is supported.",
            )
        ]
    )
    validate_review_batch(review, producer=producer, neighborhoods=[neighborhood])

    missing = resolution.model_copy(
        update={
            "groups": [
                resolution.groups[0].model_copy(
                    update={"candidate_ids": neighborhood.candidate_ids[:-1]}
                )
            ]
        }
    )
    with pytest.raises(ReconciliationContractError, match="partition mismatch"):
        validate_resolution_batch(
            CandidateIdentityResolutionBatch(resolutions=[missing]),
            neighborhoods=[neighborhood],
        )

    stale = review.model_copy(
        update={
            "judgments": [
                review.judgments[0].model_copy(update={"resolution_sha256": "0" * 64})
            ]
        }
    )
    with pytest.raises(ReconciliationContractError, match="hash mismatch"):
        validate_review_batch(stale, producer=producer, neighborhoods=[neighborhood])
    bound = bind_review_hashes(stale, producer)
    validate_review_batch(bound, producer=producer, neighborhoods=[neighborhood])
    assert bound.judgments[0].resolution_sha256 == resolution_sha256(resolution)
    assert stale.judgments[0].resolution_sha256 == "0" * 64


@pytest.mark.plans(38)
def test_declared_undirected_overlap_is_canonicalized_symmetrically() -> None:
    resolution = CandidateIdentityResolution(
        neighborhood_id="identity_example",
        groups=[
            ReconciledCaseGroup(
                group_id="group_1",
                candidate_ids=["candidate_example_1"],
                canonical_candidate_id="candidate_example_1",
                identity_rationale="First distinct episode.",
                uncertainty="Discovery-corpus limitation.",
            ),
            ReconciledCaseGroup(
                group_id="group_2",
                candidate_ids=["candidate_example_2"],
                canonical_candidate_id="candidate_example_2",
                overlaps_group_ids=["group_1"],
                identity_rationale="Second distinct but overlapping episode.",
                uncertainty="Discovery-corpus limitation.",
            ),
        ],
        resolution_rationale="Keep the episodes distinct and record their overlap.",
        uncertainty="The supplied source packet bounds the relationship.",
    )
    canonical = canonicalize_overlap_symmetry(resolution)
    assert canonical.groups[0].overlaps_group_ids == ["group_2"]
    assert canonical.groups[1].overlaps_group_ids == ["group_1"]
    assert resolution.groups[0].overlaps_group_ids == []


@pytest.mark.plans(38)
def test_case_inventory_merges_duplicate_without_selecting_it(
    reconciliation_inputs,
) -> None:
    manifest, proposals, rejected, neighborhoods, _cards, _packets = reconciliation_inputs
    ayutla = next(
        item
        for item in neighborhoods
        if {
            proposal.candidate_id
            for proposal in proposals
            if proposal.episode_name == "Revolution of Ayutla"
        }
        <= set(item.candidate_ids)
    )
    resolutions = []
    for neighborhood in neighborhoods:
        if neighborhood.neighborhood_id == ayutla.neighborhood_id:
            resolutions.append(
                _merged_resolution(neighborhood.neighborhood_id, neighborhood.candidate_ids)
            )
            continue
        resolutions.append(
            CandidateIdentityResolution(
                neighborhood_id=neighborhood.neighborhood_id,
                groups=[
                    ReconciledCaseGroup(
                        group_id=f"group_{index}",
                        candidate_ids=[candidate_id],
                        canonical_candidate_id=candidate_id,
                        identity_rationale=(
                            "The supplied source-bounded cards support a distinct episode."
                        ),
                        uncertainty="Discovery-source limitations remain.",
                    )
                    for index, candidate_id in enumerate(
                        neighborhood.candidate_ids, start=1
                    )
                ],
                resolution_rationale="Each candidate remains a distinct bounded episode.",
                uncertainty="This is corpus-conditional identity reconciliation.",
            )
        )
    inventory = materialize_case_inventory(manifest, proposals, resolutions)
    assert inventory["candidate_count"] == 3150
    assert inventory["case_count"] == 2245
    assert len(inventory["candidate_dispositions"]) == 3150
    assert sum(
        item["disposition"] == "duplicate"
        for item in inventory["candidate_dispositions"]
    ) == 1
    assert all(not item["selection_roles"] for item in inventory["cases"])
    rejected_rows = {
        item["candidate_id"]: item
        for item in inventory["candidate_dispositions"]
        if item["candidate_id"] in set(rejected)
    }
    assert len(rejected_rows) == 2
    assert {item["disposition"] for item in rejected_rows.values()} == {"pending"}

    with pytest.raises(ReconciliationContractError, match="every identity neighborhood"):
        materialize_case_inventory(manifest, proposals, resolutions[:-1])


@pytest.mark.plans(38)
def test_prompt_exposes_identity_nonclaim_and_hashes_producer(
    reconciliation_inputs,
) -> None:
    _manifest, _proposals, _rejected, neighborhoods, _cards, packets = reconciliation_inputs
    design = load_study_design(DESIGN_PATH)
    producer_prompt = render_reconciliation_prompt(
        role="producer", design=design, packets=packets[:1]
    )
    resolution = _merged_resolution(
        neighborhoods[0].neighborhood_id,
        neighborhoods[0].candidate_ids,
    )
    reviewer_prompt = render_reconciliation_prompt(
        role="reviewer",
        design=design,
        packets=packets[:1],
        producer=CandidateIdentityResolutionBatch(resolutions=[resolution]),
    )
    assert "high-recall review agendas, not" in producer_prompt
    assert "Do not use a one-way overlap" in producer_prompt
    assert "canonical_candidate_id" in producer_prompt
    assert resolution_sha256(resolution) in reviewer_prompt
    assert resolution.neighborhood_id in reviewer_prompt
