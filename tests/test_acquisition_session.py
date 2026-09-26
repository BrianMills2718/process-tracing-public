"""Contract and negative-control tests for targeted source evaluation."""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from open_web_retrieval.models import (
    ExtractedDocument,
    FetchedResource,
    SearchHit,
    SourceRecord,
)
from pt.acquisition_session import (
    AcquisitionSessionError,
    AcquisitionSessionStore,
    CandidateReviewRequest,
    DirectRetrievalRequest,
    EvidenceTextSelection,
    HeldOutEvaluationResult,
    RetrievalAttempt,
    ReviewCriteria,
    SupportComparison,
)
from pt.pass_diagnostic import compute_diagnostic_matrix
from pt.pass_discriminator_audit import testing_sha256 as _testing_sha256
from pt.pass_extract import (
    _source_marker_only_chunk,
    _source_span_map,
    _source_span_records,
    _split_extraction_chunks,
)
from pt.schemas import (
    DiscriminatorAudit,
    DiscriminatorAuditAttempt,
    DiscriminatorAuditResolution,
    MechanismEdgeAssessment,
    MechanismStage,
    MechanismTraceResult,
    PriorSpecification,
    ProcessTracingResult,
)
from test_pipeline_integration import (
    _make_audit_stress_result,
    _make_mechanism_audit_resolution,
    _make_source_packet,
)


def _store_with_session(tmp_path):
    result = _make_audit_stress_result()
    packet = _make_source_packet()
    packet.research_question = result.hypothesis_space.research_question
    result.source_packet = packet.to_summary("packet.json")
    result_path = tmp_path / "result.json"
    packet_path = tmp_path / "packet.json"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    packet_path.write_text(packet.model_dump_json(indent=2), encoding="utf-8")
    store = AcquisitionSessionStore(tmp_path, tmp_path / "sessions")
    session = store.create_session(
        result_path="result.json",
        source_packet_path="packet.json",
        max_targets=2,
    )
    return store, session, result_path


def test_store_allows_explicit_durable_input_root(tmp_path):
    repo_root = tmp_path / "repo"
    data_root = tmp_path / "data"
    repo_root.mkdir()
    data_root.mkdir()
    artifact = data_root / "result.json"
    artifact.write_text("{}", encoding="utf-8")

    restricted = AcquisitionSessionStore(repo_root, data_root / "restricted")
    with pytest.raises(AcquisitionSessionError, match="allowed input roots"):
        restricted._resolve_repo_path(str(artifact))

    configured = AcquisitionSessionStore(
        repo_root,
        data_root / "configured",
        allowed_input_roots=[data_root],
    )
    assert configured._resolve_repo_path(str(artifact)) == artifact
    assert configured._relativize(artifact) == str(artifact)


def _record(text: str = "A fully extracted candidate source.") -> SourceRecord:
    raw = text.encode("utf-8")
    now = datetime.now(timezone.utc)
    return SourceRecord(
        query="archival correspondence",
        search_hit=SearchHit(
            provider="exa",
            query="archival correspondence",
            title="Candidate source",
            url="https://example.test/requested",
            rank=1,
        ),
        fetched_resource=FetchedResource(
            requested_url="https://example.test/requested",
            final_url="https://example.test/final",
            status=200,
            content_type="text/html",
            content_bytes=raw,
            retrieved_at_utc=now,
            sha256=hashlib.sha256(raw).hexdigest(),
        ),
        extracted_document=ExtractedDocument(
            source_url="https://example.test/requested",
            final_url="https://example.test/final",
            title="Candidate source",
            text=text,
            document_type="html",
            extraction_method="fixture-parser",
        ),
        provenance={"cache": "miss"},
    )


def _add_candidate(store, session, *, text="A fully extracted candidate source."):
    action = session.plan.targets[0]
    attempt = RetrievalAttempt(
        attempt_id="attempt_fixture",
        action_id=action.target_id,
        query=action.search_queries[0],
        providers=["exa"],
        top_k=1,
        started_at=datetime.now(timezone.utc).isoformat(),
        completed_at=datetime.now(timezone.utc).isoformat(),
        status="complete",
    )
    session.attempts.append(attempt)
    candidate = store._candidate_from_record(session, attempt, _record(text))
    attempt.candidate_ids.append(candidate.candidate_id)
    session.candidates.append(candidate)
    session.status = "review_ready"
    store._save(session)
    return candidate


def _admit(store, session, candidate):
    return store.review_candidate(
        session.session_id,
        CandidateReviewRequest(
            candidate_id=candidate.candidate_id,
            decision="admit",
            criteria=ReviewCriteria(
                source_class="scholarly analysis",
                provenance_fit="adjacent",
                authenticity_notes="Publisher and retrieval chain are inspectable.",
                duplication_assessment="novel",
                legibility_notes="Extraction is complete and human-readable.",
            ),
            rationale="The source is adjacent to the target but adds newly reviewable evidence.",
            selection_basis_acknowledged=True,
        ),
    )


@pytest.mark.plans(10)
def test_session_freezes_exact_baseline_before_retrieval(tmp_path):
    store, session, _ = _store_with_session(tmp_path)

    assert session.status == "frozen"
    assert session.attempts == []
    assert len(session.baseline.result_sha256) == 64
    assert len(session.baseline.hypothesis_space_sha256) == 64
    assert store.get_session(session.session_id) == session


@pytest.mark.plans(10)
def test_full_candidate_record_retains_text_hash_and_fetch_provenance(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)

    assert candidate.extracted_text == "A fully extracted candidate source."
    assert (
        candidate.extracted_text_sha256
        == hashlib.sha256(candidate.extracted_text.encode("utf-8")).hexdigest()
    )
    assert candidate.content_sha256 is not None
    assert candidate.final_url == "https://example.test/final"
    assert candidate.extraction_method == "fixture-parser"
    assert candidate.provenance == {"cache": "miss"}


@pytest.mark.plans(15)
def test_direct_fetch_retains_discovery_and_transport_lineage(tmp_path, monkeypatch):
    store, session, _ = _store_with_session(tmp_path)
    source_record = _record("Directly fetched source text.")

    class StubFetcher:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def fetch(self, _request, **_kwargs):
            return source_record.fetched_resource

        def extract(self, _fetched, **_kwargs):
            return source_record.extracted_document

    monkeypatch.setattr(
        "open_web_retrieval.fetch_extract.SourceFetcher",
        StubFetcher,
    )
    target = session.plan.targets[0]
    updated = store.retrieve_direct_url(
        session.session_id,
        DirectRetrievalRequest(
            action_id=target.target_id,
            discovery_query="site:archive.test exact source",
            discovery_provider="exa",
            discovery_url="https://archive.test/catalog/record",
            source_url="https://archive.test/download/fulltext",
            title="Exact source",
            publisher="Archive",
        ),
    )

    attempt = updated.attempts[0]
    candidate = updated.candidates[0]
    assert attempt.origin == "direct_fetch"
    assert attempt.query == "site:archive.test exact source"
    assert candidate.status == "review_ready"
    assert candidate.extracted_text == "Directly fetched source text."
    assert candidate.provenance == {
        "provider": "exa",
        "provider_query": "site:archive.test exact source",
        "retrieval_route": "direct_url",
        "discovery_url": "https://archive.test/catalog/record",
    }


@pytest.mark.plans(15)
def test_direct_fetch_rejects_action_outside_frozen_agenda(tmp_path):
    store, session, _ = _store_with_session(tmp_path)

    with pytest.raises(AcquisitionSessionError, match="unknown acquisition action"):
        store.retrieve_direct_url(
            session.session_id,
            DirectRetrievalRequest(
                action_id="acq_gap_fabricated",
                discovery_query="site:archive.test exact source",
                discovery_provider="exa",
                discovery_url="https://archive.test/catalog/record",
                source_url="https://archive.test/download/fulltext",
                title="Exact source",
            ),
        )

    assert store.get_session(session.session_id).attempts == []


@pytest.mark.plans(15)
def test_direct_fetch_persists_failed_attempt(tmp_path, monkeypatch):
    store, session, _ = _store_with_session(tmp_path)

    class FailingFetcher:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def fetch(self, _request, **_kwargs):
            raise RuntimeError("upstream unavailable")

    monkeypatch.setattr(
        "open_web_retrieval.fetch_extract.SourceFetcher",
        FailingFetcher,
    )
    target = session.plan.targets[0]

    with pytest.raises(AcquisitionSessionError, match="upstream unavailable"):
        store.retrieve_direct_url(
            session.session_id,
            DirectRetrievalRequest(
                action_id=target.target_id,
                discovery_query="site:archive.test exact source",
                discovery_provider="exa",
                discovery_url="https://archive.test/catalog/record",
                source_url="https://archive.test/download/fulltext",
                title="Exact source",
            ),
        )

    failed = store.get_session(session.session_id)
    assert failed.status == "retrieval_failed"
    assert failed.attempts[0].status == "failed"
    assert failed.attempts[0].origin == "direct_fetch"
    assert failed.attempts[0].candidate_ids == []
    assert "upstream unavailable" in (failed.retrieval_error or "")


@pytest.mark.plans(10)
def test_session_reload_rejects_cross_object_lineage_corruption(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    session_path = tmp_path / "sessions" / session.session_id / "session.json"
    payload = json.loads(session_path.read_text(encoding="utf-8"))
    payload["candidates"][0]["attempt_id"] = "attempt_fabricated"
    session_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValidationError, match="conflicts with its retrieval attempt"):
        store.get_session(session.session_id)
    assert candidate.candidate_id in payload["attempts"][0]["candidate_ids"]


@pytest.mark.plans(10)
def test_candidate_can_be_carried_forward_with_explicit_live_lineage(tmp_path):
    store, source_session, _ = _store_with_session(tmp_path)
    source_candidate = _add_candidate(store, source_session)
    target_session = store.create_session(
        result_path="result.json",
        source_packet_path="packet.json",
        max_targets=2,
    )

    carried_session = store.carry_forward_candidate(
        target_session.session_id,
        source_session_id=source_session.session_id,
        source_candidate_id=source_candidate.candidate_id,
    )

    carried = carried_session.candidates[0]
    attempt = carried_session.attempts[0]
    assert carried.candidate_id != source_candidate.candidate_id
    assert carried.extracted_text_sha256 == source_candidate.extracted_text_sha256
    assert carried.retrieved_at == source_candidate.retrieved_at
    assert carried.status == "review_ready"
    assert carried.carried_from_session_id == source_session.session_id
    assert carried.carried_from_attempt_id == source_candidate.attempt_id
    assert carried.carried_from_candidate_id == source_candidate.candidate_id
    assert attempt.origin == "carried_forward"
    assert attempt.source_session_id == source_session.session_id
    assert attempt.source_attempt_id == source_candidate.attempt_id
    assert store.get_session(source_session.session_id).candidates[0].status == (
        "review_ready"
    )

    with pytest.raises(AcquisitionSessionError, match="already exists"):
        store.carry_forward_candidate(
            target_session.session_id,
            source_session_id=source_session.session_id,
            source_candidate_id=source_candidate.candidate_id,
        )


@pytest.mark.plans(10)
def test_carry_forward_rejects_unknown_candidate_and_baseline_mismatch(tmp_path):
    store, source_session, result_path = _store_with_session(tmp_path)
    source_candidate = _add_candidate(store, source_session)
    target_session = store.create_session(
        result_path="result.json",
        source_packet_path="packet.json",
        max_targets=2,
    )
    with pytest.raises(AcquisitionSessionError, match="has no candidate"):
        store.carry_forward_candidate(
            target_session.session_id,
            source_session_id=source_session.session_id,
            source_candidate_id="candidate_fabricated",
        )

    changed_result = ProcessTracingResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )
    changed_result.extraction.summary += " Materially changed frozen result."
    (tmp_path / "changed_result.json").write_text(
        changed_result.model_dump_json(indent=2), encoding="utf-8"
    )
    changed_session = store.create_session(
        result_path="changed_result.json",
        source_packet_path="packet.json",
        max_targets=2,
    )
    with pytest.raises(AcquisitionSessionError, match="exact same frozen baseline"):
        store.carry_forward_candidate(
            changed_session.session_id,
            source_session_id=source_session.session_id,
            source_candidate_id=source_candidate.candidate_id,
        )


@pytest.mark.plans(10)
def test_pdf_binary_fallback_is_retained_but_not_admissible(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    action = session.plan.targets[0]
    attempt = RetrievalAttempt(
        attempt_id="attempt_pdf_fixture",
        action_id=action.target_id,
        query=action.search_queries[0],
        providers=["exa"],
        top_k=1,
        started_at=datetime.now(timezone.utc).isoformat(),
        completed_at=datetime.now(timezone.utc).isoformat(),
        status="complete",
    )
    record = _record("%PDF-1.3 binary payload that fallback stripping cannot parse")
    assert record.fetched_resource is not None
    assert record.extracted_document is not None
    record = record.model_copy(
        update={
            "fetched_resource": record.fetched_resource.model_copy(
                update={"content_type": "application/pdf"}
            ),
            "extracted_document": record.extracted_document.model_copy(
                update={
                    "document_type": "pdf",
                    "extraction_method": "fallback_strip",
                }
            ),
        }
    )

    candidate = store._candidate_from_record(session, attempt, record)

    assert candidate.status == "extraction_failed"
    assert candidate.extracted_text_sha256 is not None
    assert candidate.retrieval_error is not None
    assert "non-PDF fallback extractor" in candidate.retrieval_error
    attempt.candidate_ids.append(candidate.candidate_id)
    session.attempts.append(attempt)
    session.candidates.append(candidate)
    session.status = "review_ready"
    store._save(session)
    with pytest.raises(AcquisitionSessionError, match="extraction failed"):
        _admit(store, session, candidate)


@pytest.mark.plans(10)
def test_review_rejects_fabricated_candidate_and_unacknowledged_selection(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    criteria = ReviewCriteria(
        source_class="private correspondence",
        provenance_fit="direct",
        authenticity_notes="Archive description and URL are inspectable.",
        duplication_assessment="novel",
        legibility_notes="The extracted text is legible and complete.",
    )
    with pytest.raises(AcquisitionSessionError, match="unknown candidate"):
        store.review_candidate(
            session.session_id,
            CandidateReviewRequest(
                candidate_id="candidate_fabricated",
                decision="reject",
                criteria=criteria,
                rationale="This candidate was never returned by a declared retrieval attempt.",
                selection_basis_acknowledged=True,
            ),
        )

    with pytest.raises(ValidationError, match="candidate_id"):
        CandidateReviewRequest(
            candidate_id="candidate_../../outside",
            decision="reject",
            criteria=criteria,
            rationale="Traversal-like identifiers must fail before any path is built.",
            selection_basis_acknowledged=True,
        )

    candidate = _add_candidate(store, session)
    with pytest.raises(AcquisitionSessionError, match="must acknowledge"):
        store.review_candidate(
            session.session_id,
            CandidateReviewRequest(
                candidate_id=candidate.candidate_id,
                decision="admit",
                criteria=criteria,
                rationale="The candidate appears useful for the declared source need.",
                selection_basis_acknowledged=False,
            ),
        )


@pytest.mark.plans(10)
def test_admission_is_candidate_bound_and_does_not_resolve_packet_gap(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    original_gap = _make_source_packet().source_gap_dispositions[0]
    candidate = _add_candidate(store, session)

    updated = _admit(store, session, candidate)

    assert updated.status == "sources_admitted"
    assert updated.admissions[0].candidate_id == candidate.candidate_id
    assert updated.admissions[0].text_sha256 == candidate.extracted_text_sha256
    packet = _make_source_packet()
    assert packet.source_gap_dispositions[0] == original_gap
    with pytest.raises(AcquisitionSessionError, match="already admitted"):
        _admit(store, updated, candidate)
    with pytest.raises(AcquisitionSessionError, match="cannot be re-dispositioned"):
        store.review_candidate(
            session.session_id,
            CandidateReviewRequest(
                candidate_id=candidate.candidate_id,
                decision="reject",
                criteria=ReviewCriteria(
                    source_class="scholarly analysis",
                    provenance_fit="adjacent",
                    authenticity_notes="Publisher and retrieval chain are inspectable.",
                    duplication_assessment="novel",
                    legibility_notes="Extraction is complete and human-readable.",
                ),
                rationale="An admitted source cannot later be removed through disposition.",
                selection_basis_acknowledged=True,
            ),
        )


@pytest.mark.plans(10)
def test_evaluation_rejects_zero_admissions_and_mutated_baseline(tmp_path):
    store, session, result_path = _store_with_session(tmp_path)
    with pytest.raises(AcquisitionSessionError, match="at least one admitted"):
        store.evaluate(session.session_id)

    candidate = _add_candidate(store, session)
    _admit(store, session, candidate)
    result_path.write_text(
        result_path.read_text(encoding="utf-8") + "\n", encoding="utf-8"
    )
    with pytest.raises(
        AcquisitionSessionError, match="changed after hypotheses were frozen"
    ):
        store.evaluate(session.session_id)


@pytest.mark.plans(10)
def test_evaluation_requires_disposition_for_every_retained_candidate(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    admitted_session = _admit(store, session, candidate)
    unreviewed = candidate.model_copy(
        update={
            "candidate_id": "candidate_unreviewed",
            "status": "review_ready",
            "extracted_text": "A second retained source awaiting explicit review.",
            "extracted_text_sha256": hashlib.sha256(
                b"A second retained source awaiting explicit review."
            ).hexdigest(),
            "final_url": "https://example.test/unreviewed",
        }
    )
    admitted_session.candidates.append(unreviewed)
    admitted_session.attempts[0].candidate_ids.append(unreviewed.candidate_id)
    store._save(admitted_session)

    with pytest.raises(AcquisitionSessionError, match="every retained candidate"):
        store.evaluate(session.session_id)


@pytest.mark.plans(10)
def test_evaluation_rejects_admitted_text_contamination_before_llm(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    admitted_session = _admit(store, session, candidate)
    admitted_path = tmp_path / admitted_session.admissions[0].text_path
    admitted_path.write_text("Contaminated after review.", encoding="utf-8")

    with pytest.raises(AcquisitionSessionError, match="changed after review"):
        store.evaluate(session.session_id)


@pytest.mark.plans(10)
def test_evaluation_corpus_excludes_review_metadata_from_evidence_text(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    admitted_session = _admit(store, session, candidate)

    corpus = store._assemble_corpus(admitted_session.admissions)

    assert corpus.startswith(
        f"[SOURCE {admitted_session.admissions[0].admitted_source_id}]\n\n"
    )
    assert "A fully extracted candidate source." in corpus
    assert "Title:" not in corpus
    assert "URL:" not in corpus
    assert "Source class:" not in corpus

    source_id = admitted_session.admissions[0].admitted_source_id
    spans = _source_span_map(corpus, 1)
    records = _source_span_records(
        spans,
        {source_id: [f"[SOURCE {source_id}]"]},
    )
    assert records[0].attribution == "explicit_marker"
    assert all(record.allowed_source_ids == [source_id] for record in records)

    long_corpus = f"[SOURCE {source_id}]\n\n" + ("Grounded source body. " * 30)
    chunks = _split_extraction_chunks(long_corpus, max_chars=120)
    markers = {source_id: [f"[SOURCE {source_id}]"]}
    assert _source_marker_only_chunk(chunks[0], markers)
    assert not any(_source_marker_only_chunk(chunk, markers) for chunk in chunks[1:])


@pytest.mark.plans(15)
def test_held_out_focus_binds_admitted_target_to_frozen_predictions(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    admitted_session = _admit(store, session, candidate)

    focus = json.loads(
        store._held_out_extraction_focus(
            admitted_session,
            admitted_session.admissions,
        )
    )

    assert [item["target_id"] for item in focus["acquisition_targets"]] == [
        admitted_session.admissions[0].action_id
    ]
    assert {
        hypothesis["id"] for hypothesis in focus["frozen_hypotheses"]
    } == {
        hypothesis.id
        for hypothesis in admitted_session.baseline.hypothesis_space.hypotheses
    }
    assert all(
        hypothesis["observable_predictions"]
        for hypothesis in focus["frozen_hypotheses"]
    )


@pytest.mark.plans(15)
def test_evaluation_wires_frozen_extraction_focus(
    tmp_path,
    monkeypatch,
):
    store, session, result_path = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    _admit(store, session, candidate)
    base = ProcessTracingResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )
    captured: dict[str, object] = {}

    def fake_extract(_corpus, **kwargs):
        captured["extract"] = kwargs
        return base.extraction

    def stop_after_wiring(*_args, **kwargs):
        captured["passes"] = kwargs
        raise RuntimeError("stop after wiring")

    monkeypatch.setattr("pt.acquisition_session.run_extract", fake_extract)
    monkeypatch.setattr(
        "pt.acquisition_session._run_passes_3_plus",
        stop_after_wiring,
    )

    with pytest.raises(RuntimeError, match="stop after wiring"):
        store.evaluate(session.session_id)

    assert "pred_h1" in str(captured["extract"])
    passes_kwargs = captured["passes"]
    assert isinstance(passes_kwargs, dict)
    assert "mechanism_audit_attempts" not in passes_kwargs


@pytest.mark.plans(10)
def test_evaluation_artifacts_include_safe_standalone_report(tmp_path):
    store, session, result_path = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    admitted_session = _admit(store, session, candidate)
    source = admitted_session.admissions[0].model_copy(
        update={
            "title": "Candidate <script>alert(1)</script>",
            "final_url": "javascript:alert(1)",
        }
    )
    base = ProcessTracingResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )
    test_hash = _testing_sha256(base.testing)
    audit = DiscriminatorAudit(
        testing_sha256=test_hash,
        candidates=[],
        judgments=[],
        reviewer_model="test-auditor",
        summary="No proposed moderate or decisive discriminators.",
    )
    resolution = DiscriminatorAuditResolution(
        status="accepted",
        attempts=[
            DiscriminatorAuditAttempt(
                attempt=1,
                action="initial_semantic_audit",
                testing_sha256=test_hash,
                audit=audit,
            )
        ],
        final_audit=audit,
    )
    comparison = [
        SupportComparison(
            hypothesis_id=item.hypothesis_id,
            baseline_support=item.final_posterior,
            new_evidence_support=item.final_posterior,
            delta=0.0,
        )
        for item in base.bayesian.posteriors
        if item.hypothesis_id
        in {hypothesis.id for hypothesis in base.hypothesis_space.hypotheses}
    ]
    mechanism_trace = MechanismTraceResult(
        stages=[
            MechanismStage(
                stage_id="stage_background",
                sequence_index=1,
                label="Background erosion",
                description="The corpus reports earlier legitimacy erosion.",
                approximate_date="1789",
                stage_type="precondition",
                status="observed",
                evidence_ids=["evi_background_00"],
                prediction_ids=["pred_h1_01"],
                hypothesis_ids=["h1", "h2"],
            ),
            MechanismStage(
                stage_id="stage_maneuver",
                sequence_index=2,
                label="Coup maneuver",
                description="The corpus reports a proximate coup maneuver.",
                approximate_date="1799",
                stage_type="implementation",
                status="observed",
                evidence_ids=["evi_proximate_00"],
                prediction_ids=["pred_h2_01"],
                hypothesis_ids=["h1", "h2"],
            ),
        ],
        edges=[
            MechanismEdgeAssessment(
                edge_id="edge_background_maneuver",
                source_stage_id="stage_background",
                target_stage_id="stage_maneuver",
                relationship="Background erosion preceded the coup maneuver.",
                status="observed_sequence",
                evidence_ids=["evi_background_00", "evi_proximate_00"],
                hypothesis_ids=["h1", "h2"],
                reasoning="The fixture establishes temporal order but not unique causal leverage.",
            )
        ],
        established_summary="The corpus establishes background erosion before a proximate maneuver.",
        unresolved_summary="Whether background erosion caused the maneuver remains unresolved.",
    )
    evaluation = HeldOutEvaluationResult(
        evaluation_id="eval_fixture",
        session_id=session.session_id,
        completed_at=datetime.now(timezone.utc).isoformat(),
        baseline_result_sha256=session.baseline.result_sha256,
        frozen_hypothesis_space_sha256=session.baseline.hypothesis_space_sha256,
        admitted_source_ids=[source.admitted_source_id],
        evaluation_corpus_path="evaluation_corpus.txt",
        evaluation_corpus_sha256="a" * 64,
        report_path="report.html",
        model="test-model",
        extraction=base.extraction,
        hypothesis_space=base.hypothesis_space,
        partition_audit=base.partition_audit,
        testing=base.testing,
        mechanism_trace=mechanism_trace,
        mechanism_audit_resolution=_make_mechanism_audit_resolution(
            mechanism_trace
        ),
        discriminator_audit_resolution=resolution,
        absence=base.absence,
        bayesian=base.bayesian,
        synthesis=base.synthesis,
        diagnostic_matrix=compute_diagnostic_matrix(
            base.testing,
            base.hypothesis_space,
            base.partition_audit,
        ),
        support_comparison=comparison,
        limitations=["Corpus-conditional result only."],
    )
    directory = tmp_path / "evaluation"
    directory.mkdir()
    store._write_evaluation_artifacts(
        directory,
        evaluation,
        PriorSpecification.uniform(
            [item.id for item in base.hypothesis_space.hypotheses]
        ),
        admitted_session,
        [source],
    )

    report = (directory / "report.html").read_text(encoding="utf-8")
    assert (directory / "result.json").exists()
    assert "Interpretation boundary" in report
    assert "Evidence-by-hypothesis matrix" in report
    assert "Temporal mechanism DAG" in report
    assert "observed sequence" in report
    assert "Candidate &lt;script&gt;alert(1)&lt;/script&gt;" in report
    assert "<script>alert(1)</script>" not in report
    assert 'href="javascript:' not in report
    assert 'class="source-table"' in report
    assert 'data-label="Review judgment"' in report
    assert ".source-table thead{display:none}" in report


@pytest.mark.plans(10)
def test_fallback_extraction_requires_hash_bound_source_body_selection(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    start_quote = "LETTER XXIII. Revolution of the nineteenth of Brumaire."
    end_quote = "Print Return to top Share this historical source"
    raw = (
        "site scripts and navigation "
        + start_quote
        + " "
        + ("Substantive eyewitness account of the legislative sequence. " * 8)
        + end_quote
        + " footer navigation and advertising"
    )
    candidate = _add_candidate(store, session, text=raw)
    candidate.extraction_method = "fallback_strip"
    store._save(session)

    with pytest.raises(AcquisitionSessionError, match="requires exact start and end"):
        _admit(store, session, candidate)

    updated = store.review_candidate(
        session.session_id,
        CandidateReviewRequest(
            candidate_id=candidate.candidate_id,
            decision="admit",
            criteria=ReviewCriteria(
                source_class="near-contemporaneous eyewitness account",
                provenance_fit="adjacent",
                authenticity_notes="The edition and named author are inspectable.",
                duplication_assessment="novel",
                legibility_notes="The selected source body is complete and legible.",
            ),
            rationale="The account is source-relevant despite not being a deputy memoir.",
            selection_basis_acknowledged=True,
            text_selection=EvidenceTextSelection(
                start_quote=start_quote,
                end_quote=end_quote,
                rationale="The exact quotes exclude website transport boilerplate only.",
            ),
        ),
    )

    admitted = updated.admissions[0]
    admitted_text = (tmp_path / admitted.text_path).read_text(encoding="utf-8")
    assert admitted_text.startswith(start_quote)
    assert end_quote not in admitted_text
    assert EvidenceTextSelection.model_fields["end_quote"].description is not None
    assert "delimiter itself is excluded" in (
        EvidenceTextSelection.model_fields["end_quote"].description or ""
    )
    assert "site scripts" not in admitted_text
    assert "footer navigation" not in admitted_text
    assert admitted.raw_extracted_text_sha256 == candidate.extracted_text_sha256
    assert admitted.text_sha256 == hashlib.sha256(admitted_text.encode()).hexdigest()


@pytest.mark.plans(10)
def test_active_jobs_block_overlapping_session_mutations(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    session.status = "retrieving"
    store._save(session)

    with pytest.raises(AcquisitionSessionError, match="while session is retrieving"):
        _admit(store, session, candidate)
    with pytest.raises(AcquisitionSessionError, match="while session is retrieving"):
        store.evaluate(session.session_id)
    with pytest.raises(AcquisitionSessionError, match="while session is retrieving"):
        store.retrieve_action(
            session.session_id,
            action_id=session.plan.targets[0].target_id,
            providers=["exa"],
        )


@pytest.mark.plans(10)
def test_background_failure_reaches_durable_terminal_state(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    session.status = "retrieving"
    store._save(session)

    failed = store.record_background_failure(
        session.session_id,
        operation="retrieval",
        error=RuntimeError("provider unavailable"),
    )

    assert failed.status == "retrieval_failed"
    assert failed.retrieval_error == "RuntimeError: provider unavailable"
    assert (
        store.get_session(session.session_id).retrieval_error == failed.retrieval_error
    )


@pytest.mark.plans(10)
def test_concurrent_admission_has_exactly_one_winner(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    candidate = _add_candidate(store, session)
    barrier = threading.Barrier(3)
    outcomes = []

    def admit_once():
        barrier.wait()
        try:
            outcomes.append(("accepted", _admit(store, session, candidate)))
        except AcquisitionSessionError as exc:
            outcomes.append(("rejected", str(exc)))

    threads = [threading.Thread(target=admit_once) for _ in range(2)]
    for thread in threads:
        thread.start()
    barrier.wait()
    for thread in threads:
        thread.join(timeout=2)

    assert [kind for kind, _ in outcomes].count("accepted") == 1
    assert [kind for kind, _ in outcomes].count("rejected") == 1
    persisted = store.get_session(session.session_id)
    assert len(persisted.admissions) == 1
    assert len(persisted.reviews) == 1


@pytest.mark.plans(10)
def test_cross_attempt_duplicate_cannot_enter_evaluation_twice(tmp_path):
    store, session, _ = _store_with_session(tmp_path)
    first = _add_candidate(store, session)
    _admit(store, session, first)
    session = store.get_session(session.session_id)
    action = session.plan.targets[0]
    second_attempt = RetrievalAttempt(
        attempt_id="attempt_fixture_second",
        action_id=action.target_id,
        query=action.search_queries[0],
        providers=["exa"],
        top_k=1,
        started_at=datetime.now(timezone.utc).isoformat(),
        completed_at=datetime.now(timezone.utc).isoformat(),
        status="complete",
    )
    session.attempts.append(second_attempt)
    duplicate = store._candidate_from_record(
        session,
        second_attempt,
        _record(),
    )
    second_attempt.candidate_ids.append(duplicate.candidate_id)
    session.candidates.append(duplicate)
    session.status = "sources_admitted"
    store._save(session)

    with pytest.raises(AcquisitionSessionError, match="duplicates admitted source"):
        _admit(store, session, duplicate)

    persisted = store.get_session(session.session_id)
    assert len(persisted.admissions) == 1
    assert len(persisted.reviews) == 1
