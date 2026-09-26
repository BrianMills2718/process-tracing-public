"""Plan 038 study-design and revolution-corpus contract tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from pt.schemas_study import (
    CandidateRecord,
    CaseDefinition,
    CaseOutcomeReview,
    CorpusSource,
    RevolutionCorpusManifest,
    SourceAnchor,
    StudyContractError,
    load_study_design,
    validate_selected_case_variation,
)
from pt.revolution_corpus import (
    CorpusAcquisitionError,
    FetchedPage,
    PageBatch,
    build_revolution_corpus,
    enumerate_surface_candidates,
    load_corpus_manifest,
    replay_revolution_corpus,
)


DESIGN_PATH = Path("input_text/revolution_study/study_design_v1.json")
SHA = "a" * 64


def _case(
    case_id: str,
    outcome: str,
    *,
    source_id: str | None = None,
) -> CaseDefinition:
    owned_source = source_id or f"source_{case_id}"
    return CaseDefinition(
        case_id=case_id,
        episode_name=case_id.replace("_", " ").title(),
        temporal_start="1900",
        temporal_end="1901",
        boundary_rationale="A bounded challenge and observable endpoint.",
        provisional_outcome=outcome,
        outcome_rationale="The bounded episode supports this provisional status.",
        outcome_uncertainty="Discovery-source limits remain.",
        selection_roles=["exploratory"],
        source_ids=[owned_source],
        inclusion_rationale="Retained for the declared discovery comparison.",
    )


def _source(source_id: str, case_id: str) -> CorpusSource:
    return CorpusSource(
        source_id=source_id,
        case_ids=[case_id],
        canonical_title=case_id.title(),
        canonical_url=f"https://en.wikipedia.org/wiki/{case_id.title()}",
        page_id=1,
        revision_id=2,
        revision_timestamp="2026-08-01T00:00:00Z",
        mediawiki_sha1="base36sha1",
        content_bytes=1,
        license_name="CC BY-SA 4.0",
        attribution="Wikipedia contributors.",
        retrieved_at="2026-08-11T00:00:00Z",
        retrieval_method="mediawiki_action_api",
        retrieval_request_url="https://en.wikipedia.org/w/api.php?oldid=2",
        raw_path=f"raw/{source_id}.json",
        raw_sha256=SHA,
        normalized_path=f"plain/{source_id}.txt",
        normalized_sha256=SHA,
        lifecycle="acquired",
    )


def _review(case_id: str, source_id: str) -> CaseOutcomeReview:
    return CaseOutcomeReview(
        case_id=case_id,
        proposed_outcome="revolutionary_transformation",
        proposed_selection_roles=["exploratory"],
        anchors=[
            SourceAnchor(
                source_id=source_id,
                exact_quote="A sufficiently long exact quotation.",
                locator="lead paragraph",
            )
        ],
        rationale="The source anchors support the provisional judgment.",
        uncertainty="Secondary discovery source only.",
        producer_model="model-a",
        producer_trace_id="trace-a",
        disposition="accepted",
        reviewer_model="model-b",
        reviewer_trace_id="trace-b",
        review_rationale="Independent review accepted the bounded judgment.",
    )


def _manifest() -> RevolutionCorpusManifest:
    case = _case("case_alpha", "revolutionary_transformation")
    source = _source("source_case_alpha", "case_alpha")
    return RevolutionCorpusManifest(
        schema_version="revolution-corpus-manifest/v1",
        study_id="revolution_discovery_v1",
        selection_design_id="revolution_selection_v1",
        study_design_sha256=SHA,
        built_at="2026-08-11T00:00:00Z",
        build_revision="abcdef0",
        data_root="revolution_study/v1",
        lifecycle="reviewed",
        candidates=[
            CandidateRecord(
                candidate_id="candidate_alpha",
                discovery_surface_id="revolutions_rebellions",
                candidate_kind="list_item",
                source_locator="lines:1-1",
                exact_source_text="* [[Alpha Revolution]]",
                encountered_label="Alpha Revolution",
                linked_titles=["Alpha Revolution"],
                source_ids=["source_case_alpha"],
                disposition="included",
                disposition_rationale="Resolved to a bounded episode.",
                case_ids=["case_alpha"],
            )
        ],
        cases=[case],
        sources=[source],
        outcome_reviews=[_review("case_alpha", "source_case_alpha")],
        source_bytes=1,
        aggregate_sha256=SHA,
        validation_status="valid",
    )


@pytest.mark.plans(38)
def test_frozen_design_loads_and_round_trips() -> None:
    design = load_study_design(DESIGN_PATH)

    assert design.question.study_id == "revolution_discovery_v1"
    assert design.selection_design.status == "frozen"
    assert design.selection_design.frozen_before_acquisition is True
    assert len(design.selection_design.discovery_surfaces) == 3
    assert all(
        surface.outcome_coding_prohibited
        for surface in design.selection_design.discovery_surfaces
    )
    assert design.model_validate_json(design.model_dump_json()) == design


@pytest.mark.plans(38)
def test_design_rejects_unknown_fields_and_study_mismatch() -> None:
    payload = json.loads(DESIGN_PATH.read_text(encoding="utf-8"))
    payload["question"]["silent_new_field"] = True
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        load_study_design_from_payload(payload)

    payload = json.loads(DESIGN_PATH.read_text(encoding="utf-8"))
    payload["selection_design"]["study_id"] = "different_study"
    with pytest.raises(ValidationError, match="same study_id"):
        load_study_design_from_payload(payload)


@pytest.mark.plans(38)
def test_outcome_status_cannot_be_used_as_selection_role() -> None:
    payload = _case("case_alpha", "revolutionary_transformation").model_dump()
    payload["selection_roles"] = ["revolutionary_transformation"]

    with pytest.raises(ValidationError, match="selection_roles"):
        CaseDefinition.model_validate(payload)


@pytest.mark.plans(38)
def test_discovered_case_may_remain_unassigned_until_selection() -> None:
    payload = _case("case_alpha", "revolutionary_transformation").model_dump()
    payload["selection_roles"] = []

    case = CaseDefinition.model_validate(payload)

    assert case.selection_roles == []


@pytest.mark.plans(38)
def test_variation_gate_requires_both_directional_outcomes_without_quota() -> None:
    positive = _case("case_positive", "revolutionary_transformation")
    negative = _case("case_negative", "non_transformation")
    indeterminate = _case("case_unclear", "indeterminate")

    validate_selected_case_variation(
        [positive, negative], ["case_positive", "case_negative"]
    )
    with pytest.raises(StudyContractError, match="non_transformation"):
        validate_selected_case_variation([positive], ["case_positive"])
    with pytest.raises(StudyContractError, match="required outcome variation"):
        validate_selected_case_variation([indeterminate], ["case_unclear"])
    with pytest.raises(ValueError, match="unknown IDs"):
        validate_selected_case_variation([positive, negative], ["case_missing"])


@pytest.mark.plans(38)
def test_candidate_disposition_cannot_silently_drop_case_identity() -> None:
    with pytest.raises(ValidationError, match="included candidate"):
        CandidateRecord(
            candidate_id="candidate_alpha",
            discovery_surface_id="revolutions_rebellions",
            candidate_kind="list_item",
            source_locator="lines:1-1",
            exact_source_text="* [[Alpha Revolution]]",
            encountered_label="Alpha Revolution",
            linked_titles=["Alpha Revolution"],
            source_ids=["source_alpha"],
            disposition="included",
            disposition_rationale="Claimed inclusion without a case.",
        )


@pytest.mark.plans(38)
def test_source_custody_requires_aware_revision_time_and_exact_hash() -> None:
    payload = _source("source_case_alpha", "case_alpha").model_dump()
    payload["revision_timestamp"] = "2026-08-01T00:00:00"
    with pytest.raises(ValidationError, match="timezone"):
        CorpusSource.model_validate(payload)

    payload = _source("source_case_alpha", "case_alpha").model_dump()
    payload["raw_sha256"] = "not-a-content-hash"
    with pytest.raises(ValidationError, match="raw_sha256"):
        CorpusSource.model_validate(payload)


@pytest.mark.plans(38)
def test_manifest_rejects_duplicate_and_dangling_references() -> None:
    manifest = _manifest()
    payload = manifest.model_dump()
    payload["cases"].append(payload["cases"][0])
    with pytest.raises(ValidationError, match="duplicate case IDs"):
        RevolutionCorpusManifest.model_validate(payload)

    payload = manifest.model_dump()
    payload["outcome_reviews"][0]["anchors"][0]["source_id"] = "source_missing"
    with pytest.raises(ValidationError, match="unknown source"):
        RevolutionCorpusManifest.model_validate(payload)

    payload = manifest.model_dump()
    payload["candidates"][0]["case_ids"] = ["case_missing"]
    with pytest.raises(ValidationError, match="unknown IDs"):
        RevolutionCorpusManifest.model_validate(payload)

    payload = manifest.model_dump()
    payload["cases"][0]["provisional_outcome"] = "non_transformation"
    with pytest.raises(ValidationError, match="differs from its accepted review"):
        RevolutionCorpusManifest.model_validate(payload)


@pytest.mark.plans(38)
def test_manifest_requires_reciprocal_case_source_custody() -> None:
    payload = _manifest().model_dump()
    payload["sources"][0]["case_ids"] = []

    with pytest.raises(ValidationError, match="must reference each other"):
        RevolutionCorpusManifest.model_validate(payload)


@pytest.mark.plans(38)
def test_selected_manifest_requires_digest_and_variation() -> None:
    manifest = _manifest()
    negative = _case("case_beta", "non_transformation")
    negative_source = _source("source_case_beta", "case_beta")
    payload = manifest.model_dump()
    payload["lifecycle"] = "selected"
    payload["selected_case_ids"] = ["case_alpha"]
    payload["selected_set_sha256"] = SHA
    with pytest.raises(ValidationError, match="non_transformation"):
        RevolutionCorpusManifest.model_validate(payload)

    payload["cases"].append(negative.model_dump())
    payload["sources"].append(negative_source.model_dump())
    payload["candidates"].append(
        CandidateRecord(
            candidate_id="candidate_beta",
            discovery_surface_id="revolutions_rebellions",
            candidate_kind="list_item",
            source_locator="lines:2-2",
            exact_source_text="* [[Beta Revolt]]",
            encountered_label="Beta Revolt",
            linked_titles=["Beta Revolt"],
            source_ids=["source_case_beta"],
            disposition="included",
            disposition_rationale="Resolved to a bounded episode.",
            case_ids=["case_beta"],
        ).model_dump()
    )
    payload["outcome_reviews"].append(
        _review("case_beta", "source_case_beta").model_copy(
            update={"proposed_outcome": "non_transformation"}
        ).model_dump()
    )
    payload["selected_case_ids"] = ["case_alpha", "case_beta"]
    payload["source_bytes"] = 2
    selected = RevolutionCorpusManifest.model_validate(payload)
    assert selected.lifecycle == "selected"

    payload["cases"][1]["selection_roles"] = []
    payload["outcome_reviews"][1]["proposed_selection_roles"] = []
    with pytest.raises(ValidationError, match="require justified selection roles"):
        RevolutionCorpusManifest.model_validate(payload)


@pytest.mark.plans(38)
def test_structural_enumeration_is_high_recall_and_order_stable() -> None:
    first = """Intro [[Context Page]].
{| class="wikitable"
! Date !! Event
|-
| 1900 || [[Alpha Revolution|Alpha]]
|-
| 1901 || Unlinked attempt
|}
* [[Beta Revolt]] was suppressed.
"""
    reordered = first.replace(
        "* [[Beta Revolt]] was suppressed.\n",
        "",
    ).replace(
        "Intro [[Context Page]].\n",
        "Intro [[Context Page]].\n* [[Beta Revolt]] was suppressed.\n",
    )

    candidates, links = enumerate_surface_candidates(
        surface_id="surface_alpha",
        wikitext=first,
    )
    reordered_candidates, _ = enumerate_surface_candidates(
        surface_id="surface_alpha",
        wikitext=reordered,
    )

    assert links == ["Alpha Revolution", "Beta Revolt", "Context Page"]
    assert {item.candidate_kind for item in candidates} == {
        "table_row",
        "list_item",
        "direct_link",
    }
    assert any("Unlinked attempt" in item.exact_source_text for item in candidates)
    assert {item.candidate_id for item in candidates} == {
        item.candidate_id for item in reordered_candidates
    }


class _FakeMediaWikiClient:
    def __init__(self) -> None:
        self.pages = {
            "List of revolutions and rebellions": _fetched(
                "List of revolutions and rebellions",
                1,
                "{| class=\"wikitable\"\n! Date !! Event\n|-\n"
                "| 1900 || [[Alpha Revolution]]\n|}\n",
            ),
            "List of coups and coup attempts": _fetched(
                "List of coups and coup attempts",
                2,
                "* [[Beta Revolt]] was suppressed.\n",
            ),
            "List of protests in the 21st century": _fetched(
                "List of protests in the 21st century",
                3,
                "* [[Missing Protest]] remains unresolved.\n",
            ),
            "Alpha Revolution": _fetched("Alpha Revolution", 4, "Alpha source\n"),
            "Beta Revolt": _fetched("Beta Revolt", 5, "Beta source\n"),
        }

    def fetch_pages(self, titles):
        requested = sorted(set(titles))
        pages = {
            self.pages[title].page_id: self.pages[title]
            for title in requested
            if title in self.pages
        }
        requested_page_ids = {
            title: self.pages[title].page_id
            for title in requested
            if title in self.pages
        }
        return PageBatch(
            pages=pages,
            requested_page_ids=requested_page_ids,
            unavailable_titles=tuple(
                title for title in requested if title not in self.pages
            ),
            non_main_titles=(),
        )

    def fetch_revisions(self, revision_ids):
        by_revision = {page.revision_id: page for page in self.pages.values()}
        return {revision_id: by_revision[revision_id] for revision_id in revision_ids}


def _fetched(title: str, page_id: int, content: str) -> FetchedPage:
    return FetchedPage(
        canonical_title=title,
        page_id=page_id,
        revision_id=page_id + 100,
        revision_timestamp="2026-08-11T00:00:00Z",
        mediawiki_sha1=f"sha1{page_id}",
        content=content,
        redirect_lineage=(title,),
    )


@pytest.mark.plans(38)
def test_provider_free_build_replay_and_legacy_reconciliation(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    manifest_path = tmp_path / "manifest.json"
    legacy_root = tmp_path / "legacy"
    legacy_root.mkdir()
    legacy_path = legacy_root / "alpha_revolution.txt"
    legacy_path.write_text("Alpha source\n", encoding="utf-8")
    original_legacy = legacy_path.read_bytes()
    client = _FakeMediaWikiClient()

    manifest = build_revolution_corpus(
        design_path=DESIGN_PATH,
        manifest_path=manifest_path,
        data_root=data_root,
        legacy_root=legacy_root,
        build_revision="abcdef0",
        client=client,  # type: ignore[arg-type]
    )

    assert manifest.semantic_call_count == 0
    assert len(manifest.surface_receipts) == 3
    assert len(manifest.candidates) == 3
    assert len(manifest.sources) == 5
    assert manifest.legacy_inputs[0].disposition == "reconciled_exact"
    assert legacy_path.read_bytes() == original_legacy
    assert any("Missing Protest" in item for item in manifest.omissions)
    assert load_corpus_manifest(manifest_path) == manifest

    receipt = replay_revolution_corpus(
        manifest_path=manifest_path,
        data_root=data_root,
        verify_remote=True,
        client=client,  # type: ignore[arg-type]
    )
    assert receipt.local_source_count == 5
    assert receipt.remote_source_count == 5

    first_source = manifest.sources[0]
    (data_root / first_source.raw_path).unlink()
    (data_root / first_source.normalized_path).unlink()
    restored = replay_revolution_corpus(
        manifest_path=manifest_path,
        data_root=data_root,
        verify_remote=False,
        restore_missing=True,
        client=client,  # type: ignore[arg-type]
    )
    assert restored.remote_source_count == 5
    assert (data_root / first_source.raw_path).exists()

    (data_root / first_source.raw_path).write_text("corrupt", encoding="utf-8")
    with pytest.raises(CorpusAcquisitionError, match="raw hash drift"):
        replay_revolution_corpus(
            manifest_path=manifest_path,
            data_root=data_root,
            verify_remote=False,
        )


def load_study_design_from_payload(payload: dict[str, object]):
    """Exercise the same strict model path without writing a temporary file."""

    from pt.schemas_study import RevolutionStudyDesign

    return RevolutionStudyDesign.model_validate(payload)
