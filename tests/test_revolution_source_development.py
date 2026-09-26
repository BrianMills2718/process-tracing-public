"""Focused Plan 041 Slice A source-development contract tests."""

from __future__ import annotations

import hashlib
import json
from io import BytesIO
from datetime import UTC, datetime
from pathlib import Path

import pytest
from open_web_retrieval.models import ExtractedDocument, FetchedResource
from pydantic import ValidationError
from pypdf import PdfWriter

from pt.acquisition_session import extract_retained_source_text
from pt.revolution_source_development import (
    SourceDevelopmentContractError,
    build_anchor_catalog,
    build_source_role_inventory,
    freeze_source_design_and_plans,
    freeze_source_packet_design_and_plans,
    load_selected_set,
    load_source_packet_specification,
    load_source_specification,
    materialize_complete_case_packets,
    materialize_case_packets,
    render_packet_review_prompt,
    sha256_json,
    sha256_path,
    validate_and_materialize_assessment,
    validate_packet_completeness_review,
    validate_pair_review,
)
from pt.schemas_study import (
    AcquiredSource,
    CaseAssessmentReview,
    CaseNeedJudgment,
    CasePacketCompletenessReview,
    CaseSourcePacket,
    CompletedSourceRoleDisposition,
    PairedSourceReview,
    RevolutionSourcePacketManifest,
    SourceAssessmentProposal,
    SourceNeedReview,
    SourcePacketCompletenessReview,
    SourceJudgment,
)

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
SELECTED_SET_PATH = Path(
    str(REVOLUTION_STUDY_ROOT) + "/"
    "selection/plan038_slice_d_v4/selected_set.json"
)
SPECIFICATION_PATH = (
    REVOLUTION_STUDY_ROOT
    / "source_development/plan041_slice_a_v1/source_specification_input.json"
)
SLICE_A_ROOT = (
    REVOLUTION_STUDY_ROOT
    / "source_development/plan041_slice_a_v1"
)
SLICE_B_SPECIFICATION_PATH = (
    REVOLUTION_STUDY_ROOT
    / "source_development/plan041_slice_b_v1/source_specification_input.json"
)


@pytest.fixture(scope="module")
def frozen_inputs():
    selected = load_selected_set(SELECTED_SET_PATH)
    specification = load_source_specification(SPECIFICATION_PATH)
    design, plans = freeze_source_design_and_plans(
        selected_set=selected,
        selected_set_sha256=sha256_path(SELECTED_SET_PATH),
        specification=specification,
    )
    return design, plans


@pytest.fixture(scope="module")
def packet_inputs():
    selected = load_selected_set(SELECTED_SET_PATH)
    specification = load_source_packet_specification(SLICE_B_SPECIFICATION_PATH)
    design, plans = freeze_source_packet_design_and_plans(
        selected_set=selected,
        selected_set_sha256=sha256_path(SELECTED_SET_PATH),
        slice_a_manifest_sha256=sha256_path(SLICE_A_ROOT / "manifest.json"),
        specification=specification,
    )
    manifest = json.loads(
        (SLICE_A_ROOT / "manifest.json").read_text(encoding="utf-8")
    )
    upstream = [
        CaseSourcePacket.model_validate_json(
            (SLICE_A_ROOT / item["packet"]["path"]).read_text(encoding="utf-8")
        )
        for item in manifest["cases"]
    ]
    return design, plans, upstream


def _acquired(plan, source_spec, tmp_path: Path, text: str) -> AcquiredSource:
    source_root = tmp_path / "sources" / source_spec.source_id
    source_root.mkdir(parents=True, exist_ok=True)
    raw_path = source_root / "raw.bin"
    normalized_path = source_root / "normalized.txt"
    raw = text.encode()
    raw_path.write_bytes(raw)
    normalized_path.write_text(text, encoding="utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return AcquiredSource(
        schema_version="revolution-acquired-source/v1",
        source_id=source_spec.source_id,
        case_id=plan.case.case_id,
        need_id=plan.focal_need.need_id,
        work_id=source_spec.work_id,
        title=source_spec.title,
        author_or_originator=source_spec.author_or_originator,
        publisher=source_spec.publisher,
        publication_date=source_spec.publication_date,
        language=source_spec.language,
        source_role=source_spec.source_role,
        source_genre=source_spec.source_genre,
        source_use=source_spec.source_use,
        requested_url=source_spec.requested_url,
        final_url=source_spec.requested_url,
        discovery_method=source_spec.discovery_method,
        discovery_query=source_spec.discovery_query,
        discovery_result_url=source_spec.discovery_result_url,
        retrieved_at=datetime.now(UTC),
        retrieval_method="fixture",
        fetch_status=200,
        content_type="text/plain",
        raw_path=str(raw_path.relative_to(tmp_path)),
        raw_sha256=digest,
        raw_bytes=len(raw),
        normalized_path=str(normalized_path.relative_to(tmp_path)),
        normalized_sha256=digest,
        normalized_chars=len(text),
        extraction_method="fixture",
        access_and_license=source_spec.access_and_license,
        translation_lineage=source_spec.translation_lineage,
        lifecycle="acquired",
    )


def _proposal(design, plan, acquired, anchors, *, source_ready=True):
    judgments = []
    for source in acquired:
        anchor = next(item for item in anchors if item.source_id == source.source_id)
        judgments.append(
            SourceJudgment(
                source_id=source.source_id,
                source_role=source.source_role,
                work_id=source.work_id,
                audience="The bounded fixture does not establish the full audience.",
                purpose="The retained item serves its declared institutional or scholarly purpose.",
                competence="Competence is limited to the producer's stated access and standpoint.",
                preservation="Only the hash-bound retained fixture is evaluated.",
                temporal_proximity="The fixture states its bounded timing relationship.",
                need_fit="direct",
                relevant_anchor_ids=[anchor.anchor_id],
                authenticity_limit="The retained fixture does not establish authenticity beyond exact custody.",
                standpoint="The producer has a bounded institutional or scholarly standpoint.",
                incentives="The producer may select facts for its institutional purpose.",
                access_limits="The source does not expose every internal command exchange.",
                retrospective_bias="Later narration may compress sequence and conflict.",
                strategic_silence="The producer may omit embarrassing internal dissent.",
                survival_selection="Only the retained record is assessed.",
                translation_limit="No independent translation audit is available.",
                dependence_assessment="This is one distinct work and not independent of itself.",
                contribution="The anchor directly observes a bounded command behavior.",
                decision="admit",
                rationale="The exact anchor bears on the inherited need within its limits.",
            )
        )
    return SourceAssessmentProposal(
        schema_version="revolution-source-assessment-proposal/v1",
        assessment_id=f"assessment_{plan.focal_need.need_id}",
        comparative_design_sha256="0" * 64,
        case_plan_sha256="0" * 64,
        case_id=plan.case.case_id,
        need_id=plan.focal_need.need_id,
        source_judgments=judgments,
        need_judgment=CaseNeedJudgment(
            disposition="source_ready" if source_ready else "source_limited",
            bounded_finding="The supplied sources record bounded command behavior.",
            timing_assessment="The trace occurs inside the selected episode.",
            conflicts=[],
            unresolved_gaps=["Direct internal command records remain unavailable."],
            claim_limits=["This is a fixture-level source-conditional judgment."],
            stop_reason="The fixture supplies exact spans for the bounded contract test.",
        ),
    )


def _complete_packet_fixture(packet_inputs, tmp_path: Path):
    design, plans, upstream = packet_inputs
    acquired_by_need = {}
    assessments = []
    for plan in plans:
        acquired = [
            _acquired(
                plan,
                item,
                tmp_path,
                f"{item.title}\nUnique retained packet-fixture trace for {item.source_id}.",
            )
            for item in plan.candidate_sources
        ]
        anchors = build_anchor_catalog(acquired, output_dir=tmp_path, target_chars=120)
        assessments.append(
            validate_and_materialize_assessment(
                _proposal(design, plan, acquired, anchors),
                design=design,
                plan=plan,
                acquired=acquired,
                anchors=anchors,
            )
        )
        acquired_by_need[plan.focal_need.need_id] = acquired
    inventory = build_source_role_inventory(
        case_ids=[item.case_id for item in design.selected_cases],
        slice_a_packets=upstream,
        slice_b_plans=plans,
        acquired_by_need=acquired_by_need,
    )
    records = {
        item.need_id: (item.case_id, "accepted_slice_a_packet", item.lifecycle)
        for item in upstream
    }
    records.update(
        {
            item.proposal.need_id: (
                item.proposal.case_id,
                "slice_b_assessment",
                item.proposal.need_judgment.disposition,
            )
            for item in assessments
        }
    )
    case_reviews = []
    for case in design.selected_cases:
        need_reviews = [
            SourceNeedReview(
                need_id=need_id,
                source_record_sha256="0" * 64,
                record_kind=record_kind,
                disposition="accepted",
                rationale="The bounded record remains usable within its explicit limits.",
                additional_claim_limits=[],
            )
            for need_id, (case_id, record_kind, _lifecycle) in records.items()
            if case_id == case.case_id
        ]
        roles = [
            CompletedSourceRoleDisposition(
                source_role=item["source_role"],
                disposition="covered" if item["source_ids"] else "unavailable",
                source_ids=item["source_ids"],
                work_ids=item["work_ids"],
                rationale=(
                    "At least one retained work directly represents this standpoint."
                    if item["source_ids"]
                    else "No retained work directly represents this standpoint."
                ),
            )
            for item in inventory[case.case_id]
        ]
        case_reviews.append(
            CasePacketCompletenessReview(
                case_id=case.case_id,
                need_reviews=need_reviews,
                source_role_dispositions=roles,
                trace_readiness="source_limited",
                source_regime_assessment="The packet supports bounded tracing with visible source limitations.",
                source_opportunity_assessment="Access differs by producer and surviving record system.",
                dependence_risks=["Repeated documents from one work are not independent corroboration."],
                missing_counter_perspectives=["At least one direct producer perspective remains absent."],
                case_claim_limits=["Treat conclusions as source-conditional."],
                next_evidence=["Seek a direct record from the missing producer perspective."],
                rationale="The three needs are usable, but the accepted security need remains source-limited.",
            )
        )
    review = SourcePacketCompletenessReview(
        schema_version="revolution-source-packet-completeness-review/v1",
        review_id="packet_review_fixture",
        comparative_design_sha256="0" * 64,
        selected_set_sha256="0" * 64,
        slice_a_manifest_sha256="0" * 64,
        case_reviews=case_reviews,
        pair_disposition="accepted_with_limits",
        comparative_questions_preserved="Both packets retain the same three inherited questions.",
        asymmetry_summary="The producer mix differs across the two retained records.",
        comparison_limits=["Do not treat document counts as evidentiary symmetry."],
        next_actions=["Build bounded CaseTrace artifacts with these limits visible."],
        non_claims=["This is not a cross-case causal conclusion."],
    )
    return design, plans, upstream, acquired_by_need, assessments, inventory, review


@pytest.mark.plans(41)
def test_exact_selected_set_freezes_shared_design_and_two_case_plans(frozen_inputs):
    design, plans = frozen_inputs

    assert design.selected_set_sha256 == sha256_path(SELECTED_SET_PATH)
    assert {item.case.case_id for item in plans} == {
        "case_0dd48cb9920ee1627483",
        "case_10ab0a304e6c740a3a19",
    }
    assert {item.focal_need.need_id for item in plans} == {
        "mm_security_cohesion",
        "ro_security_cohesion",
    }
    assert all(len(item.source_role_dispositions) == 4 for item in plans)
    assert len(sha256_json(design)) == 64


@pytest.mark.plans(41)
def test_selected_set_digest_drift_fails_before_retrieval():
    selected = load_selected_set(SELECTED_SET_PATH)
    specification = load_source_specification(SPECIFICATION_PATH)

    with pytest.raises(SourceDevelopmentContractError, match="digest drift"):
        freeze_source_design_and_plans(
            selected_set=selected,
            selected_set_sha256="0" * 64,
            specification=specification,
        )


@pytest.mark.plans(41)
def test_pdf_extraction_uses_pypdf_instead_of_binary_fallback():
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    payload = BytesIO()
    writer.write(payload)
    raw = payload.getvalue()
    fetched = FetchedResource(
        requested_url="https://example.test/source.pdf",
        final_url="https://example.test/source.pdf",
        status=200,
        content_type="application/pdf",
        content_bytes=raw,
        retrieved_at_utc=datetime.now(UTC),
        fetch_method="fixture",
        sha256=hashlib.sha256(raw).hexdigest(),
    )
    fallback = ExtractedDocument(
        source_url=fetched.requested_url,
        final_url=fetched.final_url,
        text="%PDF binary fallback",
        document_type="unknown",
        extraction_method="fallback_strip",
    )

    with pytest.raises(Exception, match="no extractable text"):
        extract_retained_source_text(fetched, fallback)


@pytest.mark.plans(41)
def test_plain_text_extraction_retains_the_complete_fetched_document():
    raw = ("A complete source line.\n" * 100).encode()
    fetched = FetchedResource(
        requested_url="https://example.test/source.txt",
        final_url="https://example.test/source.txt",
        status=200,
        content_type="text/plain;charset=UTF-8",
        content_bytes=raw,
        retrieved_at_utc=datetime.now(UTC),
        fetch_method="fixture",
        sha256=hashlib.sha256(raw).hexdigest(),
    )

    extracted = extract_retained_source_text(fetched)

    assert extracted.extraction_method == "utf8_text_plain"
    assert extracted.text.count("A complete source line.") == 100
    assert extracted.text_sha256 == hashlib.sha256(extracted.text.encode()).hexdigest()


@pytest.mark.plans(41)
def test_exact_anchor_binding_rejects_unknown_and_allows_source_limited_zero_admission(
    frozen_inputs, tmp_path
):
    design, plans = frozen_inputs
    plan = plans[0]
    acquired = [
        _acquired(plan, item, tmp_path, f"{item.title}\nObserved command trace.")
        for item in plan.candidate_sources
    ]
    anchors = build_anchor_catalog(acquired, output_dir=tmp_path, target_chars=80)
    proposal = _proposal(design, plan, acquired, anchors)
    effective = validate_and_materialize_assessment(
        proposal, design=design, plan=plan, acquired=acquired, anchors=anchors
    )
    assert len(effective.relevant_spans) == len(acquired)
    assert all(
        hashlib.sha256(item.exact_text.encode()).hexdigest()
        == item.exact_text_sha256
        for item in effective.relevant_spans
    )

    bad = proposal.model_copy(deep=True)
    bad.source_judgments[0].relevant_anchor_ids = ["anchor_missing"]
    with pytest.raises(SourceDevelopmentContractError, match="unknown"):
        validate_and_materialize_assessment(
            bad, design=design, plan=plan, acquired=acquired, anchors=anchors
        )

    limited = proposal.model_copy(deep=True)
    limited.need_judgment.disposition = "source_limited"
    for judgment in limited.source_judgments:
        judgment.decision = "defer"
        judgment.need_fit = "unresolved"
        judgment.relevant_anchor_ids = []
    effective_limited = validate_and_materialize_assessment(
        limited, design=design, plan=plan, acquired=acquired, anchors=anchors
    )
    assert effective_limited.admitted_source_ids == []
    assert effective_limited.relevant_spans == []


@pytest.mark.plans(41)
def test_admitted_source_requires_relevant_exact_span(frozen_inputs):
    _design, plans = frozen_inputs
    plan = plans[0]
    item = plan.candidate_sources[0]

    with pytest.raises(ValidationError, match="relevant exact anchor"):
        SourceJudgment(
            source_id=item.source_id,
            source_role=item.source_role,
            work_id=item.work_id,
            need_fit="direct",
            relevant_anchor_ids=[],
            authenticity_limit="Bounded.",
            standpoint="Bounded.",
            incentives="Bounded.",
            access_limits="Bounded.",
            retrospective_bias="Bounded.",
            strategic_silence="Bounded.",
            survival_selection="Bounded.",
            translation_limit="Bounded.",
            dependence_assessment="Bounded.",
            contribution="Bounded.",
            decision="admit",
            rationale="Bounded.",
        )


@pytest.mark.plans(43)
def test_fresh_source_assessment_requires_review_packet_criticism(
    frozen_inputs, tmp_path
):
    design, plans = frozen_inputs
    plan = plans[0]
    acquired = [
        _acquired(
            plan,
            item,
            tmp_path,
            f"{item.title}\nBounded source-criticism fixture.",
        )
        for item in plan.candidate_sources
    ]
    anchors = build_anchor_catalog(acquired, output_dir=tmp_path, target_chars=120)
    proposal = _proposal(design, plan, acquired, anchors)
    proposal.source_judgments[0].temporal_proximity = None
    with pytest.raises(
        SourceDevelopmentContractError,
        match="missing review-packet source criticism: temporal_proximity",
    ):
        validate_and_materialize_assessment(
            proposal,
            design=design,
            plan=plan,
            acquired=acquired,
            anchors=anchors,
        )


@pytest.mark.plans(41)
def test_discovery_orientation_source_cannot_be_admitted(frozen_inputs, tmp_path):
    design, plans = frozen_inputs
    plan = plans[0]
    source_spec = plan.candidate_sources[0]
    source = _acquired(
        plan, source_spec, tmp_path, "Discovery orientation with a command mention."
    ).model_copy(update={"source_use": "discovery_orientation"})
    anchors = build_anchor_catalog([source], output_dir=tmp_path, target_chars=80)
    proposal = _proposal(design, plan, [source], anchors)

    with pytest.raises(SourceDevelopmentContractError, match="cannot be admitted"):
        validate_and_materialize_assessment(
            proposal,
            design=design,
            plan=plan,
            acquired=[source],
            anchors=anchors,
        )


@pytest.mark.plans(41)
def test_duplicate_work_identity_is_retained_and_pair_review_cannot_hide_asymmetry(
    frozen_inputs, tmp_path
):
    design, plans = frozen_inputs
    assessments = []
    acquired_by_case = {}
    for plan in plans:
        acquired = [
            _acquired(
                plan,
                item,
                tmp_path,
                f"{item.title}\nObserved command trace for {plan.case.episode_name}.",
            )
            for item in plan.candidate_sources
        ]
        anchors = build_anchor_catalog(acquired, output_dir=tmp_path, target_chars=120)
        proposal = _proposal(design, plan, acquired, anchors)
        assessment = validate_and_materialize_assessment(
            proposal, design=design, plan=plan, acquired=acquired, anchors=anchors
        )
        assessments.append(assessment)
        acquired_by_case[plan.case.case_id] = acquired

    review = PairedSourceReview(
        schema_version="revolution-paired-source-review/v1",
        review_id="paired_review_fixture",
        comparative_design_sha256="0" * 64,
        case_reviews=[
            CaseAssessmentReview(
                case_id=item.proposal.case_id,
                assessment_sha256="0" * 64,
                construct_equivalence="limited" if index else "adequate",
                source_regime_assessment="The source regimes differ and remain visible.",
                missing_counter_perspectives=["Direct incumbent command records."],
                unsupported_symmetry_risks=["Different institutional access."],
                disposition=(
                    "downgrade_to_source_limited" if index else "accepted"
                ),
                rationale="The second case has weaker internal command observability.",
                corrected_bounded_finding=(
                    "The retained sources show coercive outputs but do not resolve internal command cohesion."
                    if index
                    else None
                ),
                additional_claim_limits=["Do not infer unobserved command unanimity."],
            )
            for index, item in enumerate(assessments)
        ],
        pair_disposition="accepted_with_limits",
        comparative_questions_preserved="Both cases assess coercive-command behavior and timing.",
        asymmetry_summary="One case has stronger command-level records than the other.",
        comparison_limits=["The packets cannot be treated as equal-strength evidence."],
        next_actions=["Acquire direct incumbent records where available."],
        non_claims=["This review is not a cross-case causal conclusion."],
    )
    bound = validate_pair_review(review, design=design, assessments=assessments)
    packets = materialize_case_packets(
        design=design,
        plans=plans,
        acquired_by_case=acquired_by_case,
        assessments=assessments,
        review=bound,
    )

    assert {item.lifecycle for item in packets} == {"source_ready", "source_limited"}
    assert any(item.unresolved_source_roles for item in packets)
    assert all(item.pair_review_sha256 == sha256_json(bound) for item in packets)


@pytest.mark.plans(41)
def test_slice_b_freezes_exact_four_remaining_needs_and_preserves_work_dependence(
    packet_inputs,
):
    design, plans, upstream = packet_inputs

    assert {item.focal_need.need_id for item in plans} == {
        "ro_chronology",
        "ro_external_context",
        "mm_chronology",
        "mm_challenger_organization",
    }
    assert {item.need_id for item in upstream} == {
        "ro_security_cohesion",
        "mm_security_cohesion",
    }
    burma_chronology = next(
        item for item in plans if item.focal_need.need_id == "mm_chronology"
    )
    assert len(burma_chronology.candidate_sources) == 2
    assert len({item.work_id for item in burma_chronology.candidate_sources}) == 1
    assert design.selected_set_sha256 == sha256_path(SELECTED_SET_PATH)


@pytest.mark.plans(41)
def test_slice_b_rejects_upstream_manifest_drift():
    selected = load_selected_set(SELECTED_SET_PATH)
    specification = load_source_packet_specification(SLICE_B_SPECIFICATION_PATH)

    with pytest.raises(SourceDevelopmentContractError, match="Slice A manifest digest drift"):
        freeze_source_packet_design_and_plans(
            selected_set=selected,
            selected_set_sha256=sha256_path(SELECTED_SET_PATH),
            slice_a_manifest_sha256="0" * 64,
            specification=specification,
        )


@pytest.mark.plans(41)
def test_packet_review_binds_all_needs_record_kinds_and_source_role_custody(
    packet_inputs, tmp_path
):
    (
        design,
        _plans,
        upstream,
        _acquired_by_need,
        assessments,
        inventory,
        review,
    ) = _complete_packet_fixture(packet_inputs, tmp_path)
    bound = validate_packet_completeness_review(
        review,
        design=design,
        slice_a_packets=upstream,
        slice_b_assessments=assessments,
        source_role_inventory=inventory,
        selected_set_sha256=design.selected_set_sha256,
        slice_a_manifest_sha256=sha256_path(SLICE_A_ROOT / "manifest.json"),
    )

    assert {len(item.need_reviews) for item in bound.case_reviews} == {3}
    assert all(len(item.source_role_dispositions) == 4 for item in bound.case_reviews)
    expected_hashes = {
        item.need_id: sha256_json(item) for item in upstream
    } | {
        item.proposal.need_id: sha256_json(item) for item in assessments
    }
    assert {
        item.need_id: item.source_record_sha256
        for case in bound.case_reviews
        for item in case.need_reviews
    } == expected_hashes

    bad_kind = review.model_copy(deep=True)
    bad_kind.case_reviews[0].need_reviews[0].record_kind = "slice_b_assessment"
    with pytest.raises(SourceDevelopmentContractError, match="source-record kind"):
        validate_packet_completeness_review(
            bad_kind,
            design=design,
            slice_a_packets=upstream,
            slice_b_assessments=assessments,
            source_role_inventory=inventory,
            selected_set_sha256=design.selected_set_sha256,
            slice_a_manifest_sha256=sha256_path(SLICE_A_ROOT / "manifest.json"),
        )

    bad_custody = review.model_copy(deep=True)
    role = next(
        item
        for item in bad_custody.case_reviews[0].source_role_dispositions
        if item.source_ids
    )
    role.source_ids = ["invented_source"]
    with pytest.raises(SourceDevelopmentContractError, match="changed .* custody"):
        validate_packet_completeness_review(
            bad_custody,
            design=design,
            slice_a_packets=upstream,
            slice_b_assessments=assessments,
            source_role_inventory=inventory,
            selected_set_sha256=design.selected_set_sha256,
            slice_a_manifest_sha256=sha256_path(SLICE_A_ROOT / "manifest.json"),
        )


@pytest.mark.plans(41)
def test_complete_packets_compose_slice_a_without_mutation(packet_inputs, tmp_path):
    (
        design,
        plans,
        upstream,
        acquired_by_need,
        assessments,
        inventory,
        review,
    ) = _complete_packet_fixture(packet_inputs, tmp_path)
    bound = validate_packet_completeness_review(
        review,
        design=design,
        slice_a_packets=upstream,
        slice_b_assessments=assessments,
        source_role_inventory=inventory,
        selected_set_sha256=design.selected_set_sha256,
        slice_a_manifest_sha256=sha256_path(SLICE_A_ROOT / "manifest.json"),
    )
    packets = materialize_complete_case_packets(
        design=design,
        slice_a_manifest_sha256=sha256_path(SLICE_A_ROOT / "manifest.json"),
        slice_a_packets=upstream,
        slice_b_plans=plans,
        acquired_by_need=acquired_by_need,
        slice_b_assessments=assessments,
        review=bound,
    )

    assert len(packets) == 2
    upstream_hashes = {item.case_id: sha256_json(item) for item in upstream}
    for packet in packets:
        assert len(packet.need_packets) == 3
        inherited = next(
            item
            for item in packet.need_packets
            if item.need_id.endswith("security_cohesion")
        )
        assert sha256_json(inherited) == upstream_hashes[packet.case_id]
        assert packet.trace_readiness == "source_limited"


@pytest.mark.plans(41)
def test_packet_review_prompt_uses_summaries_not_exact_source_spans(
    packet_inputs, tmp_path
):
    (
        design,
        _plans,
        upstream,
        _acquired_by_need,
        assessments,
        inventory,
        _review,
    ) = _complete_packet_fixture(packet_inputs, tmp_path)
    prompt = render_packet_review_prompt(
        design=design,
        slice_a_packets=upstream,
        slice_b_assessments=assessments,
        source_role_inventory=inventory,
        selected_set_sha256=design.selected_set_sha256,
        slice_a_manifest_sha256=sha256_path(SLICE_A_ROOT / "manifest.json"),
    )

    assert "exact_text" not in prompt
    assert "relevant_spans" not in prompt
    assert "Unique retained packet-fixture trace" not in prompt
    assert all(item.proposal.need_id in prompt for item in assessments)


def test_completed_packet_manifest_allows_clean_or_exact_resume_lineage():
    manifest_path = SLICE_B_SPECIFICATION_PATH.parent / "manifest.json"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))

    recovered = RevolutionSourcePacketManifest.model_validate(payload)
    assert recovered.resume_source_trace_id is not None
    assert recovered.resume_ledger is not None

    payload["resume_source_trace_id"] = None
    payload["resume_ledger"] = None
    clean = RevolutionSourcePacketManifest.model_validate(payload)
    assert clean.resume_source_trace_id is None
    assert clean.resume_ledger is None

    payload["resume_source_trace_id"] = recovered.resume_source_trace_id
    with pytest.raises(ValidationError, match="both resume source and ledger"):
        RevolutionSourcePacketManifest.model_validate(payload)

    payload["resume_source_trace_id"] = None
    payload["corrected_source_trace_id"] = recovered.resume_source_trace_id
    payload["recovery_mode"] = "corrected_prompt_contract"
    corrected = RevolutionSourcePacketManifest.model_validate(payload)
    assert corrected.corrected_source_trace_id == recovered.resume_source_trace_id
    assert corrected.resume_ledger is None
