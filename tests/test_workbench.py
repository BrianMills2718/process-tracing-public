"""Tests for the local process-tracing workbench server."""

from __future__ import annotations

import base64
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_pipeline_integration import (
    _make_accepted_discriminator_resolution,
    _make_audit_stress_result,
    _make_mechanism_audit_resolution,
    _make_mechanism_trace,
    _make_source_packet,
)

from pt import trace_host
from pt.pass_absence_audit import (
    source_silence_audit_context_sha256,
    source_silence_candidate_sha256,
    source_silence_extraction_sha256,
    source_silence_source_scope_sha256,
    source_silence_testing_sha256,
)
from pt.pass_test import _apply_evidence_exclusions
from pt.schemas import (
    AbsenceResult,
    CentralClaimEntailmentReview,
    LLMClientRuntimeBinding,
    PartitionAttempt,
    PartitionAudit,
    PartitionResolution,
    PredictionContrast,
    ProcessTracingResult,
    RivalPairAudit,
    SilenceHypothesisLikelihood,
    SourceSilenceAuditJudgment,
    SourceSilenceAuditResolution,
    SourceSilenceLikelihood,
    SourceSilenceOpportunity,
)
from pt.workbench import (
    EXPECTED_REVOLUTION_SELECTED_SET_SHA256,
    DocumentUploadRequest,
    accepted_analysis_descriptors,
    build_app_payload,
    load_revolution_case_trace_view,
    load_revolution_comparative_study_view,
    load_revolution_case_depth_references,
    load_revolution_ncase_comparative_study,
    load_revolution_ncase_study,
    load_revolution_ncase_trace,
    load_revolution_source_development_view,
    load_revolution_study_view,
    make_handler,
    persist_uploaded_document,
)

from tests.revolution_corpus import requires_data_root  # noqa: F401



@pytest.fixture(autouse=True)
def isolate_workbench_runtime_roots(tmp_path, monkeypatch):
    """Keep every server test out of the user-visible durable data root."""

    from pt import workbench

    monkeypatch.setattr(workbench, "UPLOAD_ROOT", tmp_path / "workbench" / "uploads")
    monkeypatch.setattr(workbench, "RUN_ROOT", tmp_path / "workbench" / "runs")
    monkeypatch.setattr(
        workbench,
        "ACQUISITION_ROOT",
        tmp_path / "workbench" / "acquisition_sessions",
    )
    monkeypatch.setattr(
        workbench,
        "RETRIEVAL_CACHE_ROOT",
        tmp_path / "workbench" / "open_web_cache",
    )


def _stub_partition(*_a, **_k) -> PartitionAudit:
    return PartitionAudit(
        research_question_adequate=True,
        rival_pairs=[
            RivalPairAudit(
                h1_id="h1",
                h2_id="h2",
                overlap_concern=False,
                complementary_concern=False,
                absorptive_concern=False,
                prediction_contrasts=[
                    PredictionContrast(
                        h1_prediction_id="pred_h1_01",
                        h2_prediction_id="pred_h2_01",
                        contrast_dimension="mechanism",
                        reasoning="The fixture predictions imply opposed traces.",
                    )
                ],
                discriminator_count=2,
                concern_detail="",
            )
        ],
        hypotheses_flagged=[],
        overall_quality="adequate",
        summary="Stub partition audit for tests.",
    )


def _stub_partition_resolution(_extraction, hypothesis_space, **kwargs):
    audit = _stub_partition(hypothesis_space)
    resolution = PartitionResolution(
        status="accepted",
        attempts=[
            PartitionAttempt(
                attempt=1,
                action=str(kwargs.get("initial_action") or "initial_audit"),
                hypothesis_space=hypothesis_space.model_copy(deep=True),
                audit=audit,
            )
        ],
        final_audit=audit,
    )
    return hypothesis_space, audit, resolution


def _stub_discriminator_resolution(
    extraction,
    hypothesis_space,
    partition_audit,
    testing,
    **_kwargs,
):
    return testing, _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )


def _stub_hypothesize(result):
    def run(_extraction, **kwargs):
        space = result.hypothesis_space.model_copy(deep=True)
        visible_ids = kwargs["generation_view"].visible_evidence_ids
        for hypothesis in space.hypotheses:
            hypothesis.generation_evidence_ids = list(visible_ids)
            if not visible_ids:
                hypothesis.source = "generated"
        return space

    return run


def _stub_central_claim_review(*_args, **_kwargs) -> CentralClaimEntailmentReview:
    return CentralClaimEntailmentReview.model_validate(
        {
            "status": "accepted",
            "claims": [
                {
                    "claim_id": "claim_1",
                    "target_id": "stage_1",
                    "claim_text": "The source records the observed stage.",
                    "source_field": "mechanism_established",
                    "disposition": "entailed",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["e1"],
                    "reasoning": "The accepted fixture evidence directly records this stage.",
                }
            ],
            "overall_assessment": "The fixture terminal claim is accepted for host workflow testing.",
        }
    )


def _stub_test(result):
    def run(_extraction, hypothesis_space, _partition_audit, **kwargs):
        return _apply_evidence_exclusions(
            result.testing.model_copy(deep=True),
            hypothesis_space,
            kwargs.get("prior_evidence_ids") or [],
            kwargs.get("post_selection_evidence_ids") or [],
        )

    return run


def _stub_mechanism_audit(candidate, *_args, **_kwargs):
    resolution = _make_mechanism_audit_resolution(candidate)
    output_dir = _kwargs.get("output_dir")
    if output_dir:
        root = Path(str(output_dir))
        (root / "mechanism_trace.json").write_text(
            candidate.model_dump_json(indent=2), encoding="utf-8"
        )
        (root / "mechanism_audit_resolution.json").write_text(
            resolution.model_dump_json(indent=2), encoding="utf-8"
        )
    return candidate, resolution


def _stub_mechanism_trace(extraction, hypothesis_space, *_args, **_kwargs):
    """Return a connected fixture rebound to the staged run's actual IDs."""

    trace = _make_mechanism_trace()
    evidence_ids = [item.id for item in extraction.evidence]
    hypothesis_ids = [item.id for item in hypothesis_space.hypotheses]
    prediction_ids = [
        prediction.id
        for hypothesis in hypothesis_space.hypotheses
        for prediction in hypothesis.observable_predictions
    ]
    for stage in trace.stages:
        stage.evidence_ids = evidence_ids[:2] or []
        stage.hypothesis_ids = hypothesis_ids
        if stage.prediction_ids:
            stage.prediction_ids = prediction_ids[:1]
    for edge in trace.edges:
        edge.evidence_ids = evidence_ids[:2] or []
        edge.hypothesis_ids = hypothesis_ids
    return trace


def _write_artifacts(tmp_path):
    result = _make_audit_stress_result()
    packet = _make_source_packet()
    result.source_packet = packet.to_summary("packet.json")
    result_path = tmp_path / "result.json"
    packet_path = tmp_path / "packet.json"
    result_path.write_text(result.model_dump_json(), encoding="utf-8")
    packet_path.write_text(packet.model_dump_json(), encoding="utf-8")
    return result_path, packet_path


def _write_run_inputs(tmp_path):
    input_path = tmp_path / "input.txt"
    input_path.write_text(" ".join(["substantive"] * 400), encoding="utf-8")
    packet = _make_source_packet()
    packet_path = tmp_path / "packet.json"
    packet_path.write_text(packet.model_dump_json(), encoding="utf-8")
    theories_path = tmp_path / "theories.txt"
    theories_path.write_text(
        "Factional politics and constitutional design", encoding="utf-8"
    )
    return input_path, packet_path, theories_path


@pytest.mark.plans(3)
def test_workbench_payload_builds_acquisition_plan(tmp_path):
    result_path, packet_path = _write_artifacts(tmp_path)

    payload = build_app_payload(
        result_path=str(result_path),
        source_packet_path=str(packet_path),
        max_targets=2,
        retrieve=False,
    )

    assert payload["plan"]["targets"][0]["kind"] == "source_gap"
    assert len(payload["plan"]["targets"]) == 2
    assert "retrieval" not in payload


@pytest.mark.plans(3)
@requires_data_root
def test_workbench_http_exposes_button_and_json_endpoint(tmp_path):
    result_path, packet_path = _write_artifacts(tmp_path)
    # Use a tracked HTML artifact so the test is reproducible in clean worktrees.
    report_path = "pt/templates/workbench.html"
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urllib.request.urlopen(base_url, timeout=5) as response:
            html = response.read().decode("utf-8")
        head_request = urllib.request.Request(base_url, method="HEAD")
        with urllib.request.urlopen(head_request, timeout=5) as response:
            assert response.status == HTTPStatus.OK
            assert int(response.headers["Content-Length"]) == len(html.encode("utf-8"))
        assert "matrix-output" in html
        assert "Start a source-based causal inquiry" in html
        assert "These four decisions define the research design" in html
        assert 'type="file" multiple' in html
        assert "/api/corpora" in html
        assert "/api/corpus-runs" in html
        assert "I confirm these documents concern one bounded case" in html
        assert "Do not upload confidential" in html
        assert "startResearcherAnalysis" in html
        assert "body.researcher-view-active .sidebar{display:none}" in html
        assert "Run preflight:" in html
        assert "/background" in html
        assert "Read the methodology" in html
        assert "Completed ten-case comparative study · source-limited" in html
        assert "Open the ten-case study" in html
        assert 'id="page-revolution-study"' in html
        assert "function renderRevolutionStudy(study, ncase, ncaseComparison, depthReferences, fullCaseStudies)" in html
        assert "function renderNCaseOverview(ncase, comparison, depthReferences, fullCaseStudies)" in html
        assert "body.study-view-active .sidebar{display:none}" in html
        assert "Process Tracing Research" in html
        assert "Audited cross-case synthesis" in html
        assert "Ten full studies behind the comparison" in html
        assert "Technical workbench" in html
        assert "Evidence-anchor contract" in html
        assert 'class="card legacy-foundation"' in html
        assert "optional background, not part of the ten-case result" in html
        assert "const WORKBENCH_BASE_PATH = window.location.pathname === '/'" in html
        assert "function workbenchFetch(input, options = {})" in html
        assert "return window.fetch(workbenchPath(input), {...options, headers})" in html
        assert "fetch('/api/" not in html
        assert "fetch(`/api/" not in html
        assert "/api/revolution-study" in html
        assert "function renderSourceDevelopment(sourceDevelopment)" in html
        assert "function renderCaseTraces(caseTraces)" in html
        assert "function renderComparativeStudy(comparison, caseTraces)" in html
        assert "function revealTraceSurface(event)" in html
        assert "Beginning of the accepted source anchor; this retained contextual extraction can include page framing." in html
        assert ".map(renderTraceEvidence)" not in html
        assert ".map(ref => renderTraceEvidence(ref))" in html
        assert "Show the full retained source anchor" in html
        assert "Inspect source criticism" in html
        assert "Two bounded explanations, not a winner-take-all score" in html
        assert "View exact CaseTrace" in html
        assert "Proposed next evidence—not retrieved" in html
        assert "Typed comparison separately audited and accepted" in html
        assert "What source-limited means" in html
        assert "View complete packet" in html
        assert "Discovery/orientation source only" in html
        assert 'id="page-methodology"' in html
        assert "Automated, source-auditable process tracing" in html
        assert 'class="method-paper"' in html
        assert "This is not an automatic truth machine" in html
        assert "Research design, estimand, and rival explanations" in html
        assert "body.methodology-view-active .sidebar{display:none}" in html
        assert "Two models behind every observation" in html
        assert "Three meanings of auditability" in html
        assert "Against ritualized Bayesianism" in html
        assert "Present implementation and methodological frontier" in html
        assert 'class="method-status target"' in html
        assert "Numerical validity status: experimental" in html
        assert "algebraically coherent relative evidentiary scores" in html
        assert "P(E₁,…,Eₘ | H)" in html
        assert "Plan 043" in html
        assert "Paci's 2026 benchmark" in html
        assert "common discovery corpus" in html
        methodology_html = html[
            html.index('<div id="page-methodology"') : html.index(
                '<div id="page-overview"'
            )
        ]
        assert "The ten-case revolution design" in methodology_html
        assert "1,963 provisional episodes" in methodology_html
        assert "Anchor opposite pathway" in methodology_html
        assert "Russian sequence" in methodology_html
        assert "Late Cold War contrasts" in methodology_html
        assert "Transformation and boundary scope" in methodology_html
        assert "Non-transformation deviance" in methodology_html
        assert "May 1968 is used only to test the construct boundary" in methodology_html
        assert "What crosses the case boundary" in methodology_html
        assert "MVP prompt-behavior smoke" in methodology_html
        assert "Numerical support is therefore withheld from the MVP headline" in methodology_html
        assert "retained scores remain inspectable and do not establish calibration" in methodology_html
        assert "Experimental diagnostic—not an MVP conclusion" in html
        assert "Experimental relative-score vector" in html
        assert "Normalized comparative evidentiary support" in html
        assert "LR vector per evidence item" not in html
        assert "Posterior distribution, sensitivity bands" not in html
        assert "function openMethodology()" in html
        assert "_workbenchQuery.get('page') === 'methodology'" in html
        assert "#methodology-title:focus{outline:0}" in html
        assert "function workbenchPath(input)" in html
        assert "openWorkbenchRoute('${escapeHtml(fullCaseStudy.api_path)}')" in html
        assert "See how a causal explanation holds up against the evidence" in html
        assert "Other ways to explore" in html
        assert "Open the flagship analysis" in html
        assert "Theory-first · source-steppable report" in html
        assert "makeAcceptedWalkthrough" in html
        assert "source-steppable report" in html
        assert "Your analyses" in html
        assert "Open report" in html
        assert "/api/accepted-analyses" in html
        assert "/api/analyses?limit=12" in html
        assert "/api/uploads" in html
        assert "runFullAnalysis" in html
        assert "page-central_claim_review" in html
        assert "await _stageApi('setup')" not in html
        assert "remainingStages" in html
        assert "/api/runs" in html
        assert "support-output" in html
        assert "openReport" in html
        assert "initializeWorkbenchSurfaces" in html
        assert "body.real-mode .demo-stage-surface:not(.real-active)" in html
        assert "renderRealStageArtifact" in html
        assert "historical_fixture_model" in html
        assert "historical_fixture_cost_usd" in html
        assert "<td>model</td><td>gemini/gemini-2.5-flash</td>" not in html
        assert "real-source-packet" in html
        assert "real-inference-mode" in html
        assert "real-prior-path" in html
        assert "real-max-budget" in html
        assert 'placeholder="openrouter/openai/gpt-5.6-luna"' in html
        assert "Run budget admission cap" in html
        assert 'id="real-mechanism-reasoning-effort"' in html
        assert "Mechanism audit reasoning override" in html
        assert "Applies only to independent mechanism audits" in html
        assert 'id="real-terminal-repair-attempts"' in html
        assert 'id="preflight-reasoning"' in html
        assert (
            "mechanism_reasoning_effort: _fieldValue('real-mechanism-reasoning-effort')"
            in html
        )
        assert "terminal_repair_attempts: terminalRepairAttempts" in html
        assert 'id="run-preflight"' in html
        assert "confirmFullRun(data.run, remainingStages)" in html
        assert "Technical stage reference" in html
        assert "Run progress" in html
        assert "Open the accepted analysis" in html
        assert "if (main) main.scrollTop = 0" in html
        assert "real-resume-run-id" in html
        assert "real-analysis-title" in html
        assert "Run history" in html
        assert "resumeRun" in html
        assert "pt-invite-token" in html
        assert "X-PT-Invite-Token" in html
        assert "Delete this run and unshared uploaded corpus" in html
        assert "function deleteResearchRun()" in html
        assert "function importInviteFragment()" in html
        assert "window.addEventListener('hashchange', () =>" in html
        assert 'id="hosted-cap-value"' in html
        assert "function loadHostedConfig()" in html
        assert 'id="hosted-model-status"' in html
        assert "model_execution_available" in html
        assert "hosted_default_model" in html
        assert 'id="research-feedback-dialog"' in html
        assert 'id="invited-review-guide"' in html
        assert "Review the argument, its evidence, and where its claims stop." in html
        assert "Begin the review" in html
        assert "function openResearcherFeedback(" in html
        assert "function submitResearcherFeedback(" in html
        assert "function downloadResearchReviewBundle()" in html
        assert "server-side cap of $1.00" not in html
        assert "if (sessionStorage.getItem('pt-invite-token'))" in html
        assert "document.getElementById('user-analysis-library').hidden = true" in html
        assert "document.getElementById('user-analysis-library').hidden = false" in html
        assert "document.getElementById('invited-review-guide').hidden = true" in html
        assert "reviewGuide.hidden = false" in html
        assert "if (runCard) runCard.hidden = true" in html
        assert (
            "Analysis stopped at ${data.run.current_stage.replaceAll('_', ' ')}" in html
        )
        assert "Retained pilot attempt stopped at" in html
        assert "const readOnlyAttempt = !data.run.deletion_allowed" in html
        assert "status.scrollIntoView({block:'start'})" in html
        assert "stageButton.style.display = readOnlyAttempt ? 'none' : ''" in html
        assert "setRealStageState(stage.stage_id, 'failed', 'stopped')" in html
        assert "page-acquisition" in html
        assert "/api/acquisition-sessions" in html
        assert "ranked next-evidence needs" in html
        assert "Result SHA-256" in html
        assert "session.baseline.result_sha256" in html
        assert "selection_basis_acknowledged" in html
        assert "Targeted source acquisition and frozen-hypothesis evaluation" in html
        assert 'id="acq-top-k"' in html
        assert 'id="acq-queries-per-action"' in html
        assert 'id="acq-carry-session"' in html
        assert 'id="acq-carry-candidate"' in html
        assert "function carryAcquisitionCandidate()" in html
        assert "top_k:Number.parseInt(_fieldValue('acq-top-k'), 10)" in html
        assert (
            "queries_per_action:Number.parseInt(_fieldValue('acq-queries-per-action'), 10)"
            in html
        )
        assert "function safeExternalUrl(value)" in html
        assert "latestReviewByCandidate" in html
        assert "payload.session.status !== 'retrieving'" in html
        assert "A material same-corpus change forces exploratory" in html
        assert "item.setAttribute('role', 'button')" in html
        assert 'id="ui-tooltip"' in html
        assert "initializeWorkbenchTooltips()" in html
        assert "aria-description" in html
        assert "document.addEventListener('focusin'" in html
        assert "if (event.key === 'Escape') hideTooltip()" in html
        assert "Review the effective route and aggregate budget admission cap" in html
        assert "Optional focal causal question" in html
        assert "Reload the durable acquisition session named above" in html
        assert ".catch(()=>{})" not in html

        with urllib.request.urlopen(f"{base_url}/api/demo", timeout=5) as response:
            demo_payload = json.loads(response.read().decode("utf-8"))
        assert demo_payload["ok"] is True
        assert demo_payload["demo"]["title"] == (
            "What best explains Napoleon's 18 Brumaire coup?"
        )
        assert "Three rival explanations were frozen" in demo_payload["demo"][
            "description"
        ]
        assert "fragile comparative lead" in demo_payload["demo"]["description"]

        with urllib.request.urlopen(
            f"{base_url}/api/accepted-analyses", timeout=5
        ) as response:
            accepted_payload = json.loads(response.read().decode("utf-8"))
        assert accepted_payload["ok"] is True
        assert [item["analysis_id"] for item in accepted_payload["analyses"]] == [
            "french-revolution-18-brumaire",
            "russian-revolution-february-1917",
        ]
        assert [item["example_status"] for item in accepted_payload["analyses"]] == [
            "accepted_confirmatory",
            "diagnostic_exploratory",
        ]
        french = accepted_payload["analyses"][0]
        walkthrough = french["walkthrough"]
        assert walkthrough["heading"] == "From question to a qualified conclusion"
        assert len(walkthrough["steps"]) == 6
        assert [step["label"] for step in walkthrough["steps"]] == [
            "1 · Question",
            "2 · Design",
            "3 · Evidence",
            "4 · Finding",
            "5 · Uncertainty",
            "6 · Next evidence",
        ]
        assert "formal verdict remains indeterminate and fragile" in walkthrough[
            "steps"
        ][3]["summary"]
        assert "Nine of 18 mechanism links" in walkthrough["steps"][4]["summary"]
        assert accepted_payload["analyses"][1]["walkthrough"] is None

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study", timeout=15
        ) as response:
            study_payload = json.loads(response.read().decode("utf-8"))
        assert study_payload["ok"] is True
        study = study_payload["study"]
        assert study["status"] == "comparative_study_complete"
        assert study["schema_version"] == "revolution-study-workbench-view/v2"
        assert study["selected_set_sha256"] == (EXPECTED_REVOLUTION_SELECTED_SET_SHA256)
        assert study["counts"] == {
            "frozen_sources": 5235,
            "candidates": 3150,
            "provisional_cases": 1963,
            "included_candidates": 1963,
            "duplicate_candidates": 283,
            "excluded_candidates": 321,
            "pending_candidates": 583,
            "revolutionary_transformations": 219,
            "non_transformations": 1306,
            "indeterminate_cases": 438,
            "selected_cases": 2,
            "selected_source_revisions": 5,
            "source_development_needs": 6,
            "selection_eligible_cases": 1460,
            "outcome_conflict_cases": 47,
            "declared_overlap_cases": 47,
        }
        assert [item["case"]["episode_name"] for item in study["selected_cases"]] == [
            "8888 Uprising",
            "Romanian Revolution",
        ]
        assert all(
            source["discovery_only"] is True
            for item in study["selected_cases"]
            for source in item["discovery_sources"]
        )
        assert len(study["finalists"]) == 8
        assert [item["artifact_id"] for item in study["artifacts"]] == [
            "study_design",
            "corpus_manifest",
            "case_inventory",
            "selection_catalog",
            "selected_set",
        ]
        assert all("/home/brian" not in item["path"] for item in study["artifacts"])
        source_development = study["source_development"]
        assert source_development["status"] == "source_limited"
        assert source_development["pair_disposition"] == "accepted_with_limits"
        assert len(source_development["cases"]) == 2
        assert all(len(case["needs"]) == 3 for case in source_development["cases"])
        assert all(
            len(case["source_role_dispositions"]) == 4
            for case in source_development["cases"]
        )
        assert {
            need["need_id"]
            for case in source_development["cases"]
            for need in case["needs"]
        } == {
            "ro_chronology",
            "ro_security_cohesion",
            "ro_external_context",
            "mm_chronology",
            "mm_security_cohesion",
            "mm_challenger_organization",
        }
        assert all(
            need["bounded_finding"] == need["review"]["corrected_bounded_finding"]
            for case in source_development["cases"]
            for need in case["needs"]
        )
        burma = next(
            case
            for case in source_development["cases"]
            if case["episode_name"] == "8888 Uprising"
        )
        chronology = next(
            need for need in burma["needs"] if need["need_id"] == "mm_chronology"
        )
        assert len(chronology["sources"]) == 2
        assert len({item["source"]["work_id"] for item in chronology["sources"]}) == 1
        assert all(
            source["relevant_spans"]
            for case in source_development["cases"]
            for need in case["needs"]
            for source in need["sources"]
        )
        assert source_development["run_receipt"] == {
            "observed_run_id": "run_00c7d763fe26434cab9818d95f789684",
            "observed_run_status": "completed",
            "source_observed_run_id": "run_cf1100734f7e4103a48907c5b9c31b07",
            "source_observed_run_status": "failed_after_call_start",
            "trace_id": "plan041-revolution-source-packets-v1",
            "execution_trace_id": "plan041-revolution-source-packets-recovery-v1",
            "source_revision": "6fbd446af4402e7daa655e00095df3d180421455",
            "revision": "60fd2aa3ebc9837264629f6d5a62d63c42abe213",
            "model": "openrouter/openai/gpt-5.6-luna",
            "reasoning_effort": "medium",
            "semantic_call_count": 5,
            "reused_call_count": 1,
            "total_tokens": 221290,
            "total_cost_usd": 0.032847625,
            "llm_errors": 0,
        }
        case_traces = study["case_traces"]
        assert case_traces["status"] == "source_limited"
        assert case_traces["pair_disposition"] == "accepted_with_corrections"
        assert len(case_traces["design"]["rivals"]) == 4
        assert len(case_traces["design"]["relationships"]) == 6
        assert len(case_traces["design"]["observable_implications"]) == 4
        assert [item["episode_name"] for item in case_traces["cases"]] == [
            "Romanian Revolution",
            "8888 Uprising",
        ]
        assert all(
            item["trace"]["lifecycle"] == "source_limited"
            for item in case_traces["cases"]
        )
        assert all(
            len(item["trace"]["evidence_appraisals"]) == 4
            and len(item["trace"]["stages"]) == 3
            and len(item["trace"]["edges"]) == 3
            for item in case_traces["cases"]
        )
        assert case_traces["run_receipt"] == {
            "model": "openrouter/openai/gpt-5.6-luna",
            "reasoning_effort": "medium",
            "semantic_call_count": 5,
            "provider_call_count_total": 6,
            "evidence_trace_ids": [
                "plan041-revolution-case-traces-v1",
                "plan041-revolution-case-traces-recovery-v1",
            ],
            "source_revision": "e7ebb08dd095bb873bd9afc14aa1941260e2dd1d",
            "finalization_revision": "7392508d64fb17025e7f03c1881264c6f8ce604b",
            "total_tokens": 269324,
            "total_cost_usd": 0.04422735,
            "recovery_mode": "corrected_missing_boundary",
            "completed_at": "2026-08-12T21:58:16.078335+00:00",
        }
        comparative_study = study["comparative_study"]
        assert comparative_study["status"] == "source_limited"
        assert comparative_study["audit"]["disposition"] == "accepted"
        assert len(comparative_study["study"]["harmonizations"]) == 4
        assert {
            item["disposition"]
            for item in comparative_study["study"]["harmonizations"]
        } == {"partially_comparable"}
        assert len(comparative_study["study"]["observations"]) == 5
        assert len(comparative_study["study"]["claims"]) == 5
        assert comparative_study["run_receipt"]["semantic_call_count"] == 2
        assert comparative_study["run_receipt"]["total_cost_usd"] == pytest.approx(
            0.015861425
        )
        assert [item["artifact_id"] for item in comparative_study["artifacts"]] == [
            "manifest",
            "comparison_design",
            "proposal",
            "terminal_audit",
            "comparative_study",
        ]
        assert all(
            "/home/brian" not in item["path"]
            for item in comparative_study["artifacts"]
        )

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/ncase", timeout=15
        ) as response:
            ncase_payload = json.loads(response.read().decode("utf-8"))
        assert ncase_payload["ok"] is True
        assert "Completed ten-case comparative study" in html
        assert "All ten selected cases remain preliminary" not in html
        assert "Review this case determination" in html
        assert "Copy concise review summary" in html
        assert "readableSourceText(context.exact_text)" in html
        assert "Without exact anchors" in html
        ncase = ncase_payload["study"]
        ncase_comparison = ncase_payload["comparison"]
        depth_references = ncase_payload["depth_references"]
        assert len(ncase["cases"]) == 10
        assert len(depth_references) == 1
        assert depth_references[0]["case_id"] == "case_829e1f5a806ecf64cd5d"
        assert depth_references[0]["lifecycle"] == "target_depth_reference"
        assert depth_references[0]["hypothesis_count"] == 3
        assert depth_references[0]["observable_prediction_count"] == 9
        assert depth_references[0]["evidence_record_count"] == 82
        assert depth_references[0]["source_group_count"] == 7
        full_case_studies = ncase_payload["full_case_studies"]
        assert len(full_case_studies) == 10
        assert {item["case_id"] for item in full_case_studies} == {
            item["case_id"] for item in ncase["cases"]
        }
        assert {item["lifecycle"] for item in full_case_studies} == {
            "source_limited_complete"
        }
        assert {
            item["api_path"] for item in full_case_studies
        } == {
            f"/api/revolution-study/ncase/full-cases/{item['case_id']}"
            for item in full_case_studies
        }
        with urllib.request.urlopen(
            f"{base_url}{full_case_studies[0]['api_path']}", timeout=15
        ) as response:
            full_case_payload = json.loads(response.read().decode("utf-8"))
        assert full_case_payload["ok"] is True
        assert full_case_payload["study"]["case_id"] == full_case_studies[0]["case_id"]
        assert (
            full_case_payload["full_case"]["proposal"]["case_id"]
            == full_case_studies[0]["case_id"]
        )
        review = full_case_payload["review"]
        assert review["schema_version"] == "full-case-review-view/v1"
        assert review["case_id"] == full_case_studies[0]["case_id"]
        assert review["full_case_file_sha256"] == full_case_studies[0]["full_case_sha256"]
        assert review["audit_receipt"]["status"] == "accepted"
        assert review["nonclaims"]
        assert review["source_context_status"] == "resolved"
        assert review["source_contexts"]
        assert {
            anchor
            for item in review["question_answers"]
            for anchor in item["evidence_anchor_ids"]
        } <= {item["anchor_id"] for item in review["source_contexts"]}
        assert "change_condition" not in full_case_payload["full_case"]["proposal"][
            "question_answers"
        ][0]
        assert (
            sum(
                bool(item["inherited_trace"] or item["developed_trace"])
                for item in ncase["cases"]
            )
            == 10
        )
        assert ncase["next_action"] == "run_bounded_cross_case_comparison"
        assert ncase["lifecycle"] == "case_tracing_complete"
        assert [item["cohort_id"] for item in ncase["source_cohorts"]] == [
            "france_hungary_source_cohort_v1",
            "russia_1905_february_1917_source_cohort_v1",
            "east_germany_velvet_source_cohort_v1",
            "iran_may1968_boundary_source_cohort_v1",
        ]
        russia_ids = {
            "case_79dc55f30d6425331536",
            "case_6102c81eae146d4f1bf2",
        }
        assert {
            item["development_status"]
            for item in ncase["cases"]
            if item["case_id"] in russia_ids
        } == {"source_limited_trace"}
        final_boundary_ids = {
            "case_c9a372ce5364d2c9f184",
            "case_00adb6a1581564863393",
        }
        assert {
            item["development_status"]
            for item in ncase["cases"]
            if item["case_id"] in final_boundary_ids
        } == {"source_limited_trace"}
        assert {
            item["readiness"] for item in ncase["comparison_blocks"]
        } == {"trace_inspectable"}
        assert ncase_comparison["lifecycle"] == "source_limited"
        assert len(ncase_comparison["blocks"]) == 5
        assert ncase_comparison["schema_version"] == (
            "revolution-terminal-comparative-study/v2"
        )
        assert len(ncase_comparison["claims"]) == 4
        may_roles = [
            item["comparative_role"]
            for block in ncase_comparison["blocks"]
            for item in block["case_dispositions"]
            if item["case_id"] == "case_00adb6a1581564863393"
        ]
        assert may_roles == ["construct_boundary_only"]
        east_germany_velvet_ids = {
            "case_0924a7811344e3cedeeb",
            "case_414625cdf018aed83266",
        }
        assert {
            item["development_status"]
            for item in ncase["cases"]
            if item["case_id"] in east_germany_velvet_ids
        } == {"source_limited_trace"}

        france_id = "case_829e1f5a806ecf64cd5d"
        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/ncase/cases/{france_id}", timeout=15
        ) as response:
            france_payload = json.loads(response.read().decode("utf-8"))
        assert france_payload["ok"] is True
        assert france_payload["case"]["episode_name"] == "French Revolution"
        assert france_payload["case"]["trace"]["lifecycle"] == "source_limited"
        assert france_payload["case"]["depth_reference"]["analysis_id"] == (
            "french-revolution-18-brumaire"
        )
        assert len(france_payload["case"]["trace"]["stages"]) == 3
        assert len(france_payload["design"]["observable_implications"]) == 5
        source_criticism = france_payload["case"]["source_criticism"]
        assert source_criticism
        assert {
            "audience",
            "purpose",
            "competence",
            "authenticity_limit",
            "temporal_proximity",
            "translation_limit",
            "incentives",
            "preservation",
            "dependence_assessment",
        } <= set(source_criticism[0])

        romania_id = "case_10ab0a304e6c740a3a19"
        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/ncase/cases/{romania_id}", timeout=15
        ) as response:
            romania_payload = json.loads(response.read().decode("utf-8"))
        assert romania_payload["ok"] is True
        assert romania_payload["case"]["episode_name"] == "Romanian Revolution"
        assert romania_payload["case"]["depth_reference"] is None
        assert any(
            item["audience"] == "Not recorded in the accepted source assessment."
            for item in romania_payload["case"]["source_criticism"]
        )

        russia_1905_id = "case_79dc55f30d6425331536"
        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/ncase/cases/{russia_1905_id}",
            timeout=15,
        ) as response:
            russia_payload = json.loads(response.read().decode("utf-8"))
        assert russia_payload["ok"] is True
        assert russia_payload["case"]["episode_name"] == "Russian Revolution of 1905"
        assert russia_payload["case"]["trace"]["lifecycle"] == "source_limited"
        assert len(russia_payload["case"]["trace"]["stages"]) == 5

        velvet_id = "case_414625cdf018aed83266"
        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/ncase/cases/{velvet_id}", timeout=15
        ) as response:
            velvet_payload = json.loads(response.read().decode("utf-8"))
        assert velvet_payload["ok"] is True
        assert velvet_payload["case"]["episode_name"] == "Velvet Revolution"
        assert velvet_payload["case"]["trace"]["lifecycle"] == "source_limited"
        assert len(velvet_payload["case"]["trace"]["stages"]) == 5

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/source-development", timeout=15
        ) as response:
            source_payload = json.loads(response.read().decode("utf-8"))
        assert source_payload["ok"] is True
        assert source_payload["source_development"] == source_development

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/case-traces", timeout=15
        ) as response:
            trace_payload = json.loads(response.read().decode("utf-8"))
        assert trace_payload["ok"] is True
        assert trace_payload["case_traces"] == case_traces

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/comparative-study", timeout=15
        ) as response:
            comparison_payload = json.loads(response.read().decode("utf-8"))
        assert comparison_payload["ok"] is True
        assert comparison_payload["comparative_study"] == comparative_study

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/comparative-study/artifacts/comparative_study",
            timeout=15,
        ) as response:
            exact_comparison_payload = json.loads(response.read().decode("utf-8"))
        assert exact_comparison_payload["artifact"] == comparative_study["study"]

        with pytest.raises(urllib.error.HTTPError) as invalid_artifact:
            urllib.request.urlopen(
                f"{base_url}/api/revolution-study/comparative-study/artifacts/not_real",
                timeout=15,
            )
        assert invalid_artifact.value.code == HTTPStatus.NOT_FOUND

        with urllib.request.urlopen(f"{base_url}/favicon.ico", timeout=15) as response:
            assert response.status == HTTPStatus.NO_CONTENT
            assert response.read() == b""

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/source-development/artifacts/packet_review",
            timeout=15,
        ) as response:
            source_review_payload = json.loads(response.read().decode("utf-8"))
        assert source_review_payload["artifact"]["pair_disposition"] == (
            "accepted_with_limits"
        )

        source_case = source_development["cases"][0]
        with urllib.request.urlopen(
            f"{base_url}{source_case['packet_api_path']}", timeout=15
        ) as response:
            case_packet_payload = json.loads(response.read().decode("utf-8"))
        assert case_packet_payload["artifact"]["case_id"] == source_case["case_id"]
        assert len(case_packet_payload["artifact"]["need_packets"]) == 3
        assert case_packet_payload["artifact"]["trace_readiness"] == (
            source_case["trace_readiness"]
        )

        trace_case = case_traces["cases"][0]
        with urllib.request.urlopen(
            f"{base_url}{trace_case['trace_api_path']}", timeout=15
        ) as response:
            exact_trace_payload = json.loads(response.read().decode("utf-8"))
        assert exact_trace_payload["artifact"] == trace_case["trace"]

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/case-traces/artifacts/terminal_audit",
            timeout=15,
        ) as response:
            terminal_audit_payload = json.loads(response.read().decode("utf-8"))
        assert terminal_audit_payload["artifact"]["pair_disposition"] == (
            "accepted_with_corrections"
        )

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/artifacts/study_design", timeout=15
        ) as response:
            design_payload = json.loads(response.read().decode("utf-8"))
        assert design_payload["artifact"]["question"] == study["question"]

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/artifacts/corpus_manifest", timeout=15
        ) as response:
            manifest_payload = json.loads(response.read().decode("utf-8"))
        assert (
            len(manifest_payload["artifact"]["sources"])
            == study["counts"]["frozen_sources"]
        )

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/artifacts/case_inventory", timeout=15
        ) as response:
            inventory_payload = json.loads(response.read().decode("utf-8"))
        assert (
            inventory_payload["artifact"]["case_count"]
            == study["counts"]["provisional_cases"]
        )

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/artifacts/selection_catalog",
            timeout=15,
        ) as response:
            catalog_payload = json.loads(response.read().decode("utf-8"))
        assert (
            catalog_payload["artifact"]["eligible_case_count"]
            == study["counts"]["selection_eligible_cases"]
        )
        assert (
            catalog_payload["artifact"]["outcome_conflict_case_count"]
            == study["counts"]["outcome_conflict_cases"]
        )
        assert (
            catalog_payload["artifact"]["declared_overlap_case_count"]
            == study["counts"]["declared_overlap_cases"]
        )

        with urllib.request.urlopen(
            f"{base_url}/api/revolution-study/artifacts/selected_set", timeout=15
        ) as response:
            selected_payload = json.loads(response.read().decode("utf-8"))
        assert selected_payload["ok"] is True
        assert selected_payload["artifact"]["selected_case_ids"] == [
            "case_0dd48cb9920ee1627483",
            "case_10ab0a304e6c740a3a19",
        ]

        with pytest.raises(urllib.error.HTTPError) as private_repo_artifact:
            urllib.request.urlopen(
                f"{base_url}/artifact?path={urllib.parse.quote(report_path)}",
                timeout=5,
            )
        assert private_repo_artifact.value.code == HTTPStatus.BAD_REQUEST

        body = json.dumps(
            {
                "result_path": str(result_path),
                "source_packet_path": str(packet_path),
                "max_targets": 1,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{base_url}/api/acquisition-plan",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        assert payload["plan"]["targets"][0]["target_id"] == "acq_gap_1"
    finally:
        server.shutdown()
        server.server_close()


@requires_data_root
def test_revolution_study_loader_rejects_selected_set_digest_drift(monkeypatch):
    import pt.workbench as workbench

    monkeypatch.setattr(
        workbench,
        "EXPECTED_REVOLUTION_SELECTED_SET_SHA256",
        "0" * 64,
    )

    with pytest.raises(
        ValueError, match="accepted revolution selected set SHA-256 mismatch"
    ):
        load_revolution_study_view()


def test_revolution_source_development_missing_state_is_truthful(
    tmp_path, monkeypatch
):
    import pt.workbench as workbench

    monkeypatch.setattr(workbench, "REVOLUTION_SOURCE_DEVELOPMENT_ROOT", tmp_path)

    view = load_revolution_source_development_view()

    assert view.status == "not_available"
    assert view.cases == []
    assert view.run_receipt is None


@requires_data_root
def test_revolution_comparative_study_replays_accepted_lineage():
    view = load_revolution_comparative_study_view()

    assert view.status == "source_limited"
    assert view.study is not None
    assert view.audit is not None
    assert view.audit.disposition == "accepted"
    assert view.run_receipt is not None
    assert view.run_receipt.semantic_call_count == 2
    assert view.run_receipt.llm_errors == 0


@requires_data_root
def test_revolution_ncase_comparative_study_replays_accepted_lineage():
    study = load_revolution_ncase_comparative_study()
    assert study.lifecycle == "source_limited"
    assert len(study.blocks) == 5
    assert study.design.construct_boundary_only_case_ids == [
        "case_00adb6a1581564863393"
    ]


@requires_data_root
def test_revolution_depth_reference_remains_separate_from_selected_french_case():
    studies = load_revolution_case_depth_references()

    assert len(studies) == 1
    study = studies[0]
    assert study.case_id == "case_829e1f5a806ecf64cd5d"
    assert study.episode_name == "French Revolution"
    assert study.lifecycle == "target_depth_reference"
    assert study.hypothesis_count == 3
    assert study.observable_prediction_count == 9
    assert study.evidence_record_count == 82
    assert study.source_group_count == 7
    assert study.mechanism_stage_count == 18
    assert study.mechanism_edge_count == 18
    assert "does not answer" in study.scope_note
    assert "now has its own completed" in study.scope_note
    assert len(study.export_sha256) == 64


@requires_data_root
def test_revolution_comparative_study_rejects_artifact_digest_drift(
    tmp_path, monkeypatch
):
    import shutil

    import pt.workbench as workbench

    copied_root = tmp_path / "comparative-study"
    shutil.copytree(workbench.REVOLUTION_COMPARATIVE_STUDY_ROOT, copied_root)
    (copied_root / "comparative_study.json").write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(workbench, "REVOLUTION_COMPARATIVE_STUDY_ROOT", copied_root)

    with pytest.raises(ValueError, match="accepted comparative study SHA-256 mismatch"):
        load_revolution_comparative_study_view()


@requires_data_root
def test_revolution_source_development_rejects_artifact_digest_drift(
    tmp_path, monkeypatch
):
    import shutil

    import pt.workbench as workbench

    copied_root = tmp_path / "source-development"
    shutil.copytree(workbench.REVOLUTION_SOURCE_DEVELOPMENT_ROOT, copied_root)
    copied_canary = tmp_path / "source-canary"
    shutil.copytree(workbench.REVOLUTION_SOURCE_CANARY_ROOT, copied_canary)
    manifest_path = copied_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["slice_a_manifest"]["path"] = str(copied_canary / "manifest.json")
    for item in manifest["slice_a_packets"]:
        item["packet"]["path"] = str(
            copied_canary
            / next(
                case["packet"]["path"]
                for case in json.loads(
                    (copied_canary / "manifest.json").read_text(encoding="utf-8")
                )["cases"]
                if case["case_id"] == item["case_id"]
            )
        )
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    design_path = copied_root / "comparative_source_design.json"
    design_path.write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(
        workbench, "REVOLUTION_SOURCE_DEVELOPMENT_ROOT", copied_root
    )
    monkeypatch.setattr(workbench, "REVOLUTION_SOURCE_CANARY_ROOT", copied_canary)

    with pytest.raises(ValueError, match="comparative source design SHA-256 mismatch"):
        load_revolution_source_development_view()


def test_uploaded_document_is_validated_and_uniquely_persisted(tmp_path, monkeypatch):
    import pt.workbench as workbench

    monkeypatch.setattr(workbench, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(workbench, "UPLOAD_ROOT", tmp_path / "uploads")
    request = DocumentUploadRequest(
        filename="my source.md",
        content="# Evidence\nA bounded causal account.",
    )

    first = persist_uploaded_document(request)
    second = persist_uploaded_document(request)

    assert first.path != second.path
    assert first.filename == "my source.md"
    assert first.characters == len(request.content)
    assert len(first.sha256) == 64
    assert (tmp_path / first.path).read_text(encoding="utf-8") == request.content


def test_artifact_path_allows_durable_data_and_rejects_other_roots(
    tmp_path, monkeypatch
):
    import pt.workbench as workbench

    repo_root = tmp_path / "repo"
    data_root = tmp_path / "data"
    demo_root = data_root / "demo"
    russian_demo_root = data_root / "russian-demo"
    run_root = data_root / "runs"
    acquisition_root = data_root / "acquisition"
    repo_root.mkdir()
    demo_root.mkdir(parents=True)
    russian_demo_root.mkdir()
    run_root.mkdir()
    acquisition_root.mkdir()
    monkeypatch.setattr(workbench, "REPO_ROOT", repo_root)
    monkeypatch.setattr(workbench, "DATA_ROOT", data_root)
    monkeypatch.setattr(workbench, "DEMO_ROOT", demo_root)
    monkeypatch.setattr(workbench, "RUSSIAN_DEMO_ROOT", russian_demo_root)
    monkeypatch.setattr(workbench, "RUN_ROOT", run_root)
    monkeypatch.setattr(workbench, "ACQUISITION_ROOT", acquisition_root)

    assert workbench._resolve_artifact_path(demo_root / "result.json") == (
        demo_root / "result.json"
    )
    assert workbench._resolve_artifact_path(russian_demo_root / "report.html") == (
        russian_demo_root / "report.html"
    )
    with pytest.raises(ValueError, match="outside allowed roots"):
        workbench._resolve_artifact_path(data_root / "private" / "result.json")


def test_accepted_analysis_descriptors_hash_only_installed_artifacts(
    tmp_path, monkeypatch
):
    import pt.workbench as workbench

    french_root = tmp_path / "french"
    russian_root = tmp_path / "russian"
    french_root.mkdir()
    russian_root.mkdir()
    (french_root / "result.json").write_text("{}", encoding="utf-8")
    (french_root / "report.html").write_text("<h1>French</h1>", encoding="utf-8")
    monkeypatch.setattr(workbench, "DEMO_ROOT", french_root)
    monkeypatch.setattr(workbench, "DEFAULT_RESULT", str(french_root / "result.json"))
    monkeypatch.setattr(workbench, "DEFAULT_REPORT", str(french_root / "report.html"))
    monkeypatch.setattr(workbench, "RUSSIAN_DEMO_ROOT", russian_root)

    analyses = accepted_analysis_descriptors()

    assert analyses[0].available is True
    assert analyses[0].example_status == "accepted_confirmatory"
    assert len(analyses[0].result_sha256 or "") == 64
    assert analyses[1].available is False
    assert analyses[1].example_status == "diagnostic_exploratory"
    assert analyses[1].result_sha256 is None


def test_recent_runs_endpoint_returns_updated_runs_in_reverse_order(
    tmp_path, monkeypatch
):
    import pt.workbench as workbench

    run_root = tmp_path / "runs"
    run_root.mkdir()
    for suffix, updated_at in (
        ("old", "2026-08-01T00:00:00Z"),
        ("new", "2026-08-02T00:00:00Z"),
    ):
        run_dir = run_root / f"run_{suffix}"
        run_dir.mkdir()
        (run_dir / "run.json").write_text(
            json.dumps(
                {
                    "run_id": f"run_{suffix}",
                    "case_name": f"case_{suffix}",
                    "input_path": "input.txt",
                    "output_dir": str(run_dir),
                    "status": "ready",
                    "current_stage": "extract",
                    "created_at": updated_at,
                    "updated_at": updated_at,
                }
            ),
            encoding="utf-8",
        )
    monkeypatch.setattr(workbench, "RUN_ROOT", run_root)
    server = ThreadingHTTPServer(("127.0.0.1", 0), workbench.make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base_url = f"http://127.0.0.1:{server.server_address[1]}"
        with urllib.request.urlopen(
            f"{base_url}/api/runs?limit=1", timeout=5
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        assert [run["run_id"] for run in payload["runs"]] == ["run_new"]
        assert set(payload["runs"][0]) == {
            "run_id",
            "case_name",
            "status",
            "current_stage",
            "created_at",
            "updated_at",
            "result_path",
            "report_path",
        }
    finally:
        server.shutdown()
        server.server_close()


def test_analysis_endpoint_groups_runs_and_excludes_test_records(tmp_path, monkeypatch):
    from pt import workbench

    run_root = tmp_path / "grouped-runs"
    run_root.mkdir()
    records = [
        {
            "run_id": "run_first",
            "analysis_id": "analysis_french",
            "analysis_title": "18 Brumaire",
            "run_origin": "user",
            "case_name": "18 Brumaire",
            "input_path": "input_text/french.txt",
            "output_dir": str(run_root / "run_first"),
            "status": "complete",
            "current_stage": "complete",
            "created_at": "2026-08-01T00:00:00Z",
            "updated_at": "2026-08-01T01:00:00Z",
            "result_path": "result.json",
            "report_path": "report.html",
        },
        {
            "run_id": "run_retry",
            "analysis_id": "analysis_french",
            "analysis_title": "18 Brumaire",
            "run_origin": "user",
            "case_name": "18 Brumaire",
            "input_path": "input_text/french.txt",
            "output_dir": str(run_root / "run_retry"),
            "status": "ready",
            "current_stage": "mechanism",
            "created_at": "2026-08-02T00:00:00Z",
            "updated_at": "2026-08-02T01:00:00Z",
        },
        {
            "run_id": "run_test",
            "analysis_id": "analysis_test",
            "analysis_title": "input",
            "run_origin": "test",
            "case_name": "input",
            "input_path": "/tmp/input.txt",
            "output_dir": str(run_root / "run_test"),
            "status": "ready",
            "current_stage": "extract",
            "created_at": "2026-08-03T00:00:00Z",
            "updated_at": "2026-08-03T01:00:00Z",
        },
        {
            "run_id": "run_legacy_pytest",
            "case_name": "input",
            "input_path": "/tmp/pytest-of-brian/pytest-1/input.txt",
            "output_dir": str(run_root / "run_legacy_pytest"),
            "status": "ready",
            "current_stage": "extract",
            "created_at": "2026-08-04T00:00:00Z",
            "updated_at": "2026-08-04T01:00:00Z",
        },
        {
            "run_id": "run_legacy_benchmark",
            "case_name": "confound_planted",
            "input_path": "input_text/benchmark/confound_planted.txt",
            "output_dir": str(run_root / "run_legacy_benchmark"),
            "status": "complete",
            "current_stage": "complete",
            "created_at": "2026-08-04T02:00:00Z",
            "updated_at": "2026-08-04T02:00:00Z",
        },
    ]
    for record in records:
        run_dir = run_root / record["run_id"]
        run_dir.mkdir()
        (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")
    for index in range(105):
        run_dir = run_root / f"run_noise_{index:03d}"
        run_dir.mkdir()
        (run_dir / "run.json").write_text(
            json.dumps(
                {
                    "run_id": run_dir.name,
                    "analysis_id": f"analysis_noise_{index:03d}",
                    "analysis_title": "input",
                    "run_origin": "test",
                    "case_name": "input",
                    "input_path": "/tmp/input.txt",
                    "output_dir": str(run_dir),
                    "status": "ready",
                    "current_stage": "extract",
                    "created_at": f"2026-08-05T00:{index % 60:02d}:00Z",
                    "updated_at": f"2026-08-05T00:{index % 60:02d}:00Z",
                }
            ),
            encoding="utf-8",
        )
    monkeypatch.setattr(workbench, "RUN_ROOT", run_root)
    server = ThreadingHTTPServer(("127.0.0.1", 0), workbench.make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base_url = f"http://127.0.0.1:{server.server_address[1]}"
        with urllib.request.urlopen(
            f"{base_url}/api/analyses?limit=12", timeout=5
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        assert len(payload["analyses"]) == 1
        analysis = payload["analyses"][0]
        assert analysis["analysis_id"] == "analysis_french"
        assert analysis["title"] == "18 Brumaire"
        assert analysis["status"] == "in_progress"
        assert analysis["latest_run_id"] == "run_retry"
        assert analysis["run_count"] == 2
        assert [run["run_id"] for run in analysis["runs"]] == [
            "run_retry",
            "run_first",
        ]
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("filename", ["../source.txt", "source.pdf", "source"])
def test_uploaded_document_rejects_unsafe_or_unsupported_filename(filename):
    with pytest.raises(ValueError):
        DocumentUploadRequest(filename=filename, content="Evidence")


def test_uploaded_document_rejects_empty_or_binary_content():
    with pytest.raises(ValueError):
        DocumentUploadRequest(filename="source.txt", content="   ")
    with pytest.raises(ValueError):
        DocumentUploadRequest(filename="source.txt", content="bad\x00data")


def test_corpus_api_creates_path_free_receipt_and_bound_run(tmp_path, monkeypatch):
    import pt.workbench as workbench

    monkeypatch.setattr(workbench, "UPLOAD_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(workbench, "RUN_ROOT", tmp_path / "runs")
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), workbench.make_handler(run_root=tmp_path / "runs")
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        corpus_request = urllib.request.Request(
            f"{base_url}/api/corpora",
            data=json.dumps(
                {
                    "case_name": "Bounded cabinet crisis",
                    "research_question": "Why did the cabinet transfer power peacefully?",
                    "inference_mode": "exploratory_full_corpus",
                    "case_scope_confirmed": True,
                    "documents": [
                        {
                            "filename": "minutes.txt",
                            "content_base64": base64.b64encode(
                                b"The cabinet accepted a negotiated transfer."
                            ).decode("ascii"),
                        },
                        {
                            "filename": "memo.md",
                            "content_base64": base64.b64encode(
                                b"A military memorandum records restraint."
                            ).decode("ascii"),
                        },
                    ],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(corpus_request, timeout=5) as response:
            corpus_payload = json.loads(response.read().decode("utf-8"))
        assert corpus_payload["ok"] is True
        assert corpus_payload["corpus"]["admitted_source_count"] == 2
        assert "path" not in json.dumps(corpus_payload["corpus"])

        run_request = urllib.request.Request(
            f"{base_url}/api/corpus-runs",
            data=json.dumps(
                {
                    "corpus_id": corpus_payload["corpus"]["corpus_id"],
                    "analysis_title": "Cabinet transfer",
                    "max_budget": 0.30,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(run_request, timeout=5) as response:
            run_payload = json.loads(response.read().decode("utf-8"))
        assert run_payload["ok"] is True
        assert run_payload["run"]["case_name"] == "Bounded cabinet crisis"
        assert run_payload["run"]["inference_design"]["mode"] == (
            "exploratory_full_corpus"
        )
        assert run_payload["run"]["research_status"] == "draft"
        assert run_payload["run"]["semantic_block"] is False
        assert "input_path" not in run_payload["run"]
        assert "source_packet_path" not in run_payload["run"]
        run_id = run_payload["run"]["run_id"]
        receipt = tmp_path / "runs" / run_id / "corpus_receipt.json"
        assert receipt.is_file()

        over_cap_request = urllib.request.Request(
            f"{base_url}/api/corpus-runs",
            data=json.dumps(
                {
                    "corpus_id": corpus_payload["corpus"]["corpus_id"],
                    "analysis_title": "Over-cap retry",
                    "max_budget": 1.01,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(over_cap_request, timeout=5)
        assert error.value.code == HTTPStatus.BAD_REQUEST
        error_payload = json.loads(error.value.read().decode("utf-8"))
        assert "exceeds the hosted run cap" in error_payload["error"]

        run_record_path = tmp_path / "runs" / run_id / "run.json"
        failed_record = json.loads(run_record_path.read_text(encoding="utf-8"))
        failed_record["status"] = "failed"
        failed_record["current_stage"] = "extract"
        extract_stage = next(
            item for item in failed_record["stages"] if item["stage_id"] == "extract"
        )
        extract_stage["status"] = "failed"
        extract_stage["error"] = "retained authentic failure"
        generic_failure = workbench.browser_run_payload(
            trace_host.TraceRun.model_validate(failed_record)
        )
        assert generic_failure["research_status"] == "needs_attention"
        assert generic_failure["semantic_block"] is False
        extract_stage["error"] = (
            "MechanismAuditBlockedError: material mechanism findings remain"
        )
        semantic_block = workbench.browser_run_payload(
            trace_host.TraceRun.model_validate(failed_record)
        )
        assert semantic_block["research_status"] == "blocked"
        assert semantic_block["semantic_block"] is True
        run_record_path.write_text(json.dumps(failed_record), encoding="utf-8")
        blocked_retry_request = urllib.request.Request(
            f"{base_url}/api/runs/{run_id}/background",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as blocked_retry:
            urllib.request.urlopen(blocked_retry_request, timeout=5)
        assert blocked_retry.value.code == HTTPStatus.BAD_REQUEST
        blocked_retry_payload = json.loads(blocked_retry.value.read().decode("utf-8"))
        assert "semantically blocked" in blocked_retry_payload["error"]
        extract_stage["error"] = "retained authentic failure"
        run_record_path.write_text(json.dumps(failed_record), encoding="utf-8")
        observed_forces = []

        def provider_free_stage(self, current_run_id, stage_id, *, force=False):
            assert current_run_id == run_id
            current = self.get_run(current_run_id)
            observed_forces.append(force)
            assert force is (current.status == "failed")
            stage = self._get_stage(current, stage_id)
            stage.status = "complete"
            stage.summary = f"{stage_id} checkpoint retained"
            self._advance_run_state(current, stage_id)
            self._save_run(current)
            return {"ok": True, "run": self._serialize_run(current)}

        monkeypatch.setattr(
            workbench.TraceHostStore, "run_stage", provider_free_stage
        )
        background_request = urllib.request.Request(
            f"{base_url}/api/runs/{run_id}/background",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(background_request, timeout=5) as response:
            background_payload = json.loads(response.read().decode("utf-8"))
        assert background_payload["ok"] is True
        assert background_payload["status"] in {"queued", "complete"}
        assert "input_path" not in background_payload["run"]

        deadline = time.monotonic() + 3
        while True:
            with urllib.request.urlopen(f"{base_url}/api/runs/{run_id}", timeout=5) as response:
                resumed = json.loads(response.read().decode("utf-8"))
            if resumed["run"]["status"] == "complete":
                break
            assert time.monotonic() < deadline
            time.sleep(0.01)
        assert "input_path" not in resumed["run"]
        assert resumed["run"]["run_id"] == run_id
        assert observed_forces[0] is True
        assert all(force is False for force in observed_forces[1:])
        assert all(
            stage["status"] in {"complete", "skipped"}
            for stage in resumed["run"]["stages"]
        )
    finally:
        server.shutdown()
        server.server_close()


def test_hosted_invite_restricts_private_routes_and_deletes_exact_corpus(
    tmp_path, monkeypatch
):
    import pt.workbench as workbench

    monkeypatch.setattr(workbench, "UPLOAD_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(workbench, "RUN_ROOT", tmp_path / "runs")
    token = "reviewer-secret"
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        workbench.make_handler(
            run_root=tmp_path / "runs",
            hosted_invite_token=token,
            model_execution_available=True,
            feedback_root=tmp_path / "feedback",
        ),
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    def json_request(path, *, method="GET", payload=None, authorized=True):
        headers = {}
        if authorized:
            headers["X-PT-Invite-Token"] = token
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            base_url + path, data=data, headers=headers, method=method
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))

    try:
        health = json_request("/api/health", authorized=False)
        assert health["ok"] is True
        assert health["hosted_max_run_budget"] == 1.0
        assert health["model_execution_available"] is True
        with pytest.raises(urllib.error.HTTPError) as unauthorized:
            json_request("/api/analyses", authorized=False)
        assert unauthorized.value.code == HTTPStatus.UNAUTHORIZED

        corpus_body = {
            "case_name": "Bounded cabinet crisis",
            "research_question": "Why did the cabinet transfer authority?",
            "inference_mode": "exploratory_full_corpus",
            "case_scope_confirmed": True,
            "documents": [
                {
                    "filename": "minutes.txt",
                    "content_base64": base64.b64encode(
                        b"The cabinet accepted a negotiated transfer."
                    ).decode("ascii"),
                }
            ],
        }
        with pytest.raises(urllib.error.HTTPError) as unauthorized_post:
            json_request(
                "/api/corpora",
                method="POST",
                payload=corpus_body,
                authorized=False,
            )
        assert unauthorized_post.value.code == HTTPStatus.UNAUTHORIZED

        corpus = json_request("/api/corpora", method="POST", payload=corpus_body)[
            "corpus"
        ]
        run = json_request(
            "/api/corpus-runs",
            method="POST",
            payload={
                "corpus_id": corpus["corpus_id"],
                "analysis_title": "Cabinet transfer",
                "max_budget": 0.30,
            },
        )["run"]
        run_dir = tmp_path / "runs" / run["run_id"]
        corpus_dir = tmp_path / "uploads" / "corpora" / corpus["corpus_id"]
        assert run_dir.is_dir()
        assert corpus_dir.is_dir()
        assert run["deletion_allowed"] is True

        review_response = json_request(
            "/api/researcher-feedback",
            method="POST",
            payload={
                "target_type": "single_case_run",
                "run_id": run["run_id"],
                "overall_assessment": "promising_with_revisions",
                "strongest_part": "The corpus receipt makes the source boundary clear.",
                "primary_objection": "No semantic stage has been run yet.",
                "requested_change": "Run the source-grounded stages and preserve any block.",
            },
        )
        review_id = review_response["review"]["review_id"]
        bundle = json_request(review_response["bundle_api_path"])["bundle"]
        assert bundle["review"]["review_id"] == review_id
        assert bundle["target_snapshot"]["run"]["run_id"] == run["run_id"]
        assert bundle["target_snapshot"]["corpus"]["corpus_id"] == corpus["corpus_id"]
        assert (
            bundle["reproducibility"]["target_snapshot_sha256"]
            == bundle["review"]["target_snapshot_sha256"]
        )
        with pytest.raises(urllib.error.HTTPError) as unauthorized_bundle:
            json_request(review_response["bundle_api_path"], authorized=False)
        assert unauthorized_bundle.value.code == HTTPStatus.UNAUTHORIZED

        deleted = json_request(
            f"/api/runs/{run['run_id']}", method="DELETE"
        )
        assert deleted["run_deleted"] is True
        assert deleted["corpus_deleted"] is True
        assert deleted["corpus_id"] == corpus["corpus_id"]
        assert not run_dir.exists()
        assert not corpus_dir.exists()
    finally:
        server.shutdown()
        server.server_close()


def test_hosted_model_execution_fails_closed_without_disabling_inspection(tmp_path):
    import pt.workbench as workbench

    token = "reviewer-secret"
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        workbench.make_handler(
            run_root=tmp_path / "runs",
            hosted_invite_token=token,
            model_execution_available=False,
            feedback_root=tmp_path / "feedback",
        ),
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urllib.request.urlopen(f"{base_url}/api/health", timeout=5) as response:
            health = json.loads(response.read().decode("utf-8"))
        assert health["ok"] is True
        assert health["model_execution_available"] is False
        assert health["hosted_default_model"] == workbench.HOSTED_DEFAULT_MODEL

        request = urllib.request.Request(
            f"{base_url}/api/runs",
            data=b"{}",
            headers={
                "X-PT-Invite-Token": token,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as unavailable:
            urllib.request.urlopen(request, timeout=5)
        assert unavailable.value.code == HTTPStatus.BAD_REQUEST
        error = json.loads(unavailable.value.read().decode("utf-8"))["error"]
        assert "temporarily unavailable" in error
        assert not list((tmp_path / "runs").glob("run_*"))
    finally:
        server.shutdown()
        server.server_close()


def test_hosted_model_execution_requires_selected_route_credential(monkeypatch):
    import pt.workbench as workbench

    for name in (
        "OPENROUTER_API_KEY",
        "OPENROUTER_API_KEY_2",
        "OPENROUTER_API_KEYS",
        "OPENAI_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PT_HOSTED_MODEL_EXECUTION_ENABLED", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "configured-direct-key")

    assert workbench._hosted_model_execution_available(
        invite_token="reviewer-secret", model="gpt-5.6"
    )
    assert not workbench._hosted_model_execution_available(
        invite_token="reviewer-secret",
        model="openrouter/openai/gpt-5.6-luna",
    )


def test_hosted_protected_run_is_visible_but_cannot_be_rerun_or_deleted(
    tmp_path, monkeypatch
):
    import pt.workbench as workbench

    upload_root = tmp_path / "uploads"
    run_root = tmp_path / "runs"
    monkeypatch.setattr(workbench, "UPLOAD_ROOT", upload_root)
    monkeypatch.setattr(workbench, "RUN_ROOT", run_root)
    corpus = workbench.persist_corpus(
        workbench.CorpusIntakeRequest.model_validate(
            {
                "case_name": "Installed demonstration",
                "research_question": "Why did the transfer occur?",
                "inference_mode": "exploratory_full_corpus",
                "case_scope_confirmed": True,
                "documents": [
                    {
                        "filename": "minutes.txt",
                        "content_base64": base64.b64encode(
                            b"The cabinet accepted a negotiated transfer."
                        ).decode("ascii"),
                    }
                ],
            }
        ),
        corpus_root=upload_root / "corpora",
    )
    store = trace_host.TraceHostStore(workbench.REPO_ROOT, output_root=run_root)
    run = store.create_run(
        workbench.CorpusRunRequest.model_validate(
            {
                "corpus_id": corpus.receipt.corpus_id,
                "analysis_title": "Installed demonstration",
                "max_budget": 0.30,
            }
        ).to_trace_request(corpus)
    )
    token = "reviewer-secret"
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        workbench.make_handler(
            run_root=run_root,
            hosted_invite_token=token,
            protected_run_ids={run.run_id},
            model_execution_available=True,
        ),
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    def request(path, *, method="GET"):
        return urllib.request.urlopen(
            urllib.request.Request(
                base_url + path,
                data=b"{}" if method == "POST" else None,
                headers={
                    "X-PT-Invite-Token": token,
                    "Content-Type": "application/json",
                },
                method=method,
            ),
            timeout=5,
        )

    try:
        with request(f"/api/runs/{run.run_id}") as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["run"]["deletion_allowed"] is False

        with pytest.raises(urllib.error.HTTPError) as rerun_error:
            request(f"/api/runs/{run.run_id}/background", method="POST")
        assert rerun_error.value.code == HTTPStatus.BAD_REQUEST
        assert "read-only" in json.loads(
            rerun_error.value.read().decode("utf-8")
        )["error"]

        with pytest.raises(urllib.error.HTTPError) as delete_error:
            request(f"/api/runs/{run.run_id}", method="DELETE")
        assert delete_error.value.code == HTTPStatus.BAD_REQUEST
        assert "read-only" in json.loads(
            delete_error.value.read().decode("utf-8")
        )["error"]
        assert (run_root / run.run_id / "run.json").is_file()
        assert (upload_root / "corpora" / corpus.receipt.corpus_id).is_dir()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.plans(10)
def test_retrieval_endpoint_queues_and_rejects_overlap(monkeypatch):
    import pt.workbench as workbench

    class FakeSession:
        def __init__(self):
            self.session_id = "acq_test"
            self.status = "frozen"
            self.admissions = []
            self.plan = SimpleNamespace(
                targets=[SimpleNamespace(target_id="acq_gap_1")]
            )

        def model_dump(self):
            return {
                "session_id": self.session_id,
                "status": self.status,
                "attempts": [],
                "candidates": [],
                "reviews": [],
                "admissions": [],
            }

    class FakeAcquisitionStore:
        instances = []

        def __init__(self, *_args, **_kwargs):
            self.session = FakeSession()
            self.started = threading.Event()
            self.release = threading.Event()
            self.__class__.instances.append(self)

        def get_session(self, session_id):
            assert session_id == self.session.session_id
            return self.session

        def retrieve_action(self, session_id, **_kwargs):
            assert session_id == self.session.session_id
            self.session.status = "retrieving"
            self.started.set()
            assert self.release.wait(timeout=5)
            self.session.status = "review_ready"
            return self.session

        def record_background_failure(self, *_args, **_kwargs):
            self.session.status = "retrieval_failed"
            return self.session

    monkeypatch.setattr(workbench, "AcquisitionSessionStore", FakeAcquisitionStore)
    server = ThreadingHTTPServer(("127.0.0.1", 0), workbench.make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    request_body = json.dumps({"action_id": "acq_gap_1"}).encode()

    try:
        started_at = time.monotonic()
        request = urllib.request.Request(
            f"{base_url}/api/acquisition-sessions/acq_test/retrieve",
            data=request_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=2) as response:
            payload = json.loads(response.read())
        assert time.monotonic() - started_at < 1
        assert payload == {
            "ok": True,
            "session_id": "acq_test",
            "status": "queued",
        }

        store = FakeAcquisitionStore.instances[0]
        assert store.started.wait(timeout=2)
        overlap = urllib.request.Request(
            f"{base_url}/api/acquisition-sessions/acq_test/retrieve",
            data=request_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(overlap, timeout=2)
        error_payload = json.loads(exc_info.value.read())
        assert exc_info.value.code == 400
        assert "already running" in error_payload["error"]

        carry = urllib.request.Request(
            f"{base_url}/api/acquisition-sessions/acq_test/candidates/carry-forward",
            data=json.dumps(
                {
                    "source_session_id": "acq_source",
                    "source_candidate_id": "candidate_source",
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as carry_exc_info:
            urllib.request.urlopen(carry, timeout=2)
        carry_error_payload = json.loads(carry_exc_info.value.read())
        assert carry_exc_info.value.code == 400
        assert "retrieval is already running" in carry_error_payload["error"]

        review = urllib.request.Request(
            f"{base_url}/api/acquisition-sessions/acq_test/reviews",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as review_exc_info:
            urllib.request.urlopen(review, timeout=2)
        review_error_payload = json.loads(review_exc_info.value.read())
        assert review_exc_info.value.code == 400
        assert "retrieval is already running" in review_error_payload["error"]

        store.session.admissions = [SimpleNamespace(admitted_source_id="source_1")]
        evaluation = urllib.request.Request(
            f"{base_url}/api/acquisition-sessions/acq_test/evaluate",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as eval_exc_info:
            urllib.request.urlopen(evaluation, timeout=2)
        eval_error_payload = json.loads(eval_exc_info.value.read())
        assert eval_exc_info.value.code == 400
        assert "retrieval is already running" in eval_error_payload["error"]

        store.release.set()
        deadline = time.monotonic() + 2
        while store.session.status != "review_ready" and time.monotonic() < deadline:
            time.sleep(0.01)
        assert store.session.status == "review_ready"

        store.session.status = "evaluated"
        with pytest.raises(urllib.error.HTTPError) as completed_eval_exc:
            urllib.request.urlopen(evaluation, timeout=2)
        completed_eval_payload = json.loads(completed_eval_exc.value.read())
        assert completed_eval_exc.value.code == 400
        assert "already been evaluated" in completed_eval_payload["error"]
    finally:
        FakeAcquisitionStore.instances[0].release.set()
        server.shutdown()
        server.server_close()


@pytest.mark.plans(10)
def test_evaluation_endpoint_defaults_audit_reelicitation_to_zero(monkeypatch):
    import pt.workbench as workbench

    class FakeSession:
        session_id = "acq_test"
        status = "review_ready"
        admissions = [SimpleNamespace(admitted_source_id="source_1")]

    class FakeAcquisitionStore:
        instances = []

        def __init__(self, *_args, **_kwargs):
            self.session = FakeSession()
            self.called = threading.Event()
            self.kwargs = None
            self.__class__.instances.append(self)

        def get_session(self, session_id):
            assert session_id == self.session.session_id
            return self.session

        def evaluate(self, session_id, **kwargs):
            assert session_id == self.session.session_id
            self.kwargs = kwargs
            self.called.set()

        def record_background_failure(self, *_args, **_kwargs):
            raise AssertionError("valid evaluation request must not fail")

    monkeypatch.setattr(workbench, "AcquisitionSessionStore", FakeAcquisitionStore)
    server = ThreadingHTTPServer(("127.0.0.1", 0), workbench.make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    def post(payload):
        request = urllib.request.Request(
            f"{base_url}/api/acquisition-sessions/acq_test/evaluate",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return urllib.request.urlopen(request, timeout=2)

    try:
        with pytest.raises(urllib.error.HTTPError) as invalid:
            post({"discriminator_audit_attempts": -1})
        assert invalid.value.code == 400
        assert "must be >= 0" in json.loads(invalid.value.read())["error"]

        with post({}) as response:
            payload = json.loads(response.read())
        assert payload == {
            "ok": True,
            "session_id": "acq_test",
            "status": "queued",
        }
        store = FakeAcquisitionStore.instances[0]
        assert store.called.wait(timeout=2)
        assert store.kwargs["discriminator_audit_attempts"] == 0
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.plans(5)
def test_host_persists_every_material_run_control(tmp_path):
    from pt.schemas import InferenceDesign, PriorSpecification
    from pt.trace_host import TraceHostStore, TraceRunRequest

    input_path, packet_path, theories_path = _write_run_inputs(tmp_path)
    prior_path = tmp_path / "prior.json"
    prior_path.write_text(
        PriorSpecification(
            method="researcher",
            weights={"h1": 2.0, "h2": 1.0},
            rationale="Declared fixture prior.",
        ).model_dump_json(),
        encoding="utf-8",
    )
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            analysis_id="analysis_18_brumaire",
            analysis_title="18 Brumaire",
            run_origin="user",
            source_packet_path=str(packet_path),
            theories_path=str(theories_path),
            prior_specification_path=str(prior_path),
            inference_design=InferenceDesign(
                mode="theory_first",
                rationale="Theory material precedes corpus exposure.",
            ),
            model="analyst-model",
            prediction_audit_model="audit-model",
            prediction_audit_attempts=3,
            partition_repair_model="partition-model",
            partition_repair_attempts=4,
            grounding_repair_model="grounding-model",
            refine=False,
            max_budget=0.75,
            reasoning_effort="high",
            mechanism_reasoning_effort="medium",
            terminal_repair_attempts=1,
            model_justification="Use reviewed routes for the staged analysis.",
            llm_timeout=45,
        )
    )

    assert run.inference_design.mode == "theory_first"
    assert run.analysis_id == "analysis_18_brumaire"
    assert run.analysis_title == "18 Brumaire"
    assert run.run_origin == "user"
    assert run.inference_design.theory_material_sha256 is not None
    assert run.prior_specification_path == "prior.json"
    assert run.prediction_audit_attempts == 3
    assert run.partition_repair_attempts == 4
    assert run.max_budget == 0.75
    assert run.reasoning_effort == "high"
    assert run.mechanism_reasoning_effort == "medium"
    assert run.terminal_repair_attempts == 1
    assert run.model_justification == "Use reviewed routes for the staged analysis."
    assert run.llm_timeout == 45
    assert run.refine is False
    persisted = json.loads(
        (tmp_path / "runs" / run.run_id / "run_config.json").read_text(encoding="utf-8")
    )
    assert persisted["inference_design"]["theory_material_sha256"]
    assert persisted["analysis_id"] == "analysis_18_brumaire"
    assert persisted["analysis_title"] == "18 Brumaire"
    assert persisted["grounding_repair_model"] == "grounding-model"
    assert persisted["reasoning_effort"] == "high"
    assert persisted["mechanism_reasoning_effort"] == "medium"
    assert persisted["terminal_repair_attempts"] == 1
    assert (
        persisted["model_justification"]
        == "Use reviewed routes for the staged analysis."
    )
    assert persisted["llm_timeout"] == 45


def test_governed_host_requires_policy_and_retains_runtime_binding(
    tmp_path,
    monkeypatch,
):
    from pt.trace_host import TraceHostError, TraceHostStore, TraceRunRequest

    input_path, _, _ = _write_run_inputs(tmp_path)
    binding = LLMClientRuntimeBinding(
        package="llm_client",
        expected_revision="a" * 40,
        actual_revision="a" * 40,
        imported_file="/tmp/llm_client/__init__.py",
        git_root="/tmp/llm_client",
        tracked_worktree_clean=True,
        manifest_path="/tmp/runtime.json",
        manifest_sha256="b" * 64,
    )
    monkeypatch.setattr(
        "pt.trace_host.validate_llm_client_runtime",
        lambda: binding,
    )
    store = TraceHostStore(
        repo_root=tmp_path,
        output_root=tmp_path / "runs",
        enforce_runtime_binding=True,
    )

    with pytest.raises(TraceHostError, match="reasoning_effort"):
        store.create_run(TraceRunRequest(input_path=str(input_path), refine=False))

    with pytest.raises(TraceHostError, match="aggregate max_budget"):
        store.create_run(
            TraceRunRequest(
                input_path=str(input_path),
                refine=False,
                reasoning_effort="high",
                model_justification="Use the reviewed model for this causal analysis.",
            )
        )

    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            refine=False,
            max_budget=0.30,
            reasoning_effort="high",
            model_justification="Use the reviewed model for this causal analysis.",
        )
    )

    assert run.llm_client_runtime == binding
    assert run.max_budget == 0.30
    assert run.model == "openrouter/openai/gpt-5.6-luna"


@pytest.mark.parametrize(
    ("invalidity", "message"),
    [
        ("missing", "requires a stable source_id"),
        ("duplicate", "source_ids must be unique"),
    ],
)
def test_host_rejects_source_packets_without_stable_unique_ids(
    tmp_path,
    invalidity,
    message,
):
    from pt.trace_host import TraceHostError, TraceHostStore, TraceRunRequest

    input_path, packet_path, _ = _write_run_inputs(tmp_path)
    packet = _make_source_packet()
    if invalidity == "missing":
        packet.source_candidates[0].source_id = None
    else:
        packet.source_candidates[1].source_id = packet.source_candidates[0].source_id
    packet_path.write_text(packet.model_dump_json(), encoding="utf-8")
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")

    with pytest.raises(TraceHostError, match=message):
        store.create_run(
            TraceRunRequest(
                input_path=str(input_path),
                source_packet_path=str(packet_path),
                refine=False,
            )
        )

    assert not list((tmp_path / "runs").iterdir())


def test_host_request_rejects_unknown_configuration_fields():
    from pydantic import ValidationError

    from pt.trace_host import TraceRunRequest

    with pytest.raises(ValidationError, match="extra_forbidden"):
        TraceRunRequest.model_validate(
            {
                "input_path": "input.txt",
                "prediction_audit_atempts": 3,
            }
        )


def test_host_update_persists_audited_source_silence_sensitivity(
    tmp_path, monkeypatch
):
    from pt.schemas import InferenceDesign
    from pt.trace_host import TraceHostStore, TraceRunRequest

    input_path, packet_path, theories_path = _write_run_inputs(tmp_path)
    input_path.write_text(
        "Source A. " + input_path.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    result = _make_audit_stress_result()
    candidate = SourceSilenceLikelihood(
        finding_id="absence_formal_trace",
        hypothesis_id="h2",
        prediction_id="pred_h2_02",
        missingness_state="source_silence",
        query_evidence_ids_checked=[item.id for item in result.extraction.evidence],
        source_opportunities=[
            SourceSilenceOpportunity(
                source_id="source_a",
                trace_if_true_observability=0.9,
                false_assertion_probability=0.05,
                reasoning="The admitted public record systematically names formal acts.",
            )
        ],
        hypothesis_likelihoods=[
            SilenceHypothesisLikelihood(
                hypothesis_id="h1",
                source_silence_probability=0.8,
                reasoning="The institutional rival does not require the missing trace.",
            ),
            SilenceHypothesisLikelihood(
                hypothesis_id="h2",
                source_silence_probability=0.2,
                reasoning="The agency rival strongly predicts the missing formal trace.",
            ),
        ],
        dependence_group="formal-trace:source_a",
    )
    absence = AbsenceResult(source_silence_likelihoods=[candidate])
    source_scope_context = _make_source_packet().to_prompt_context()
    extraction_sha256 = source_silence_extraction_sha256(result.extraction)
    source_scope_sha256 = source_silence_source_scope_sha256(source_scope_context)
    resolution = SourceSilenceAuditResolution(
        candidate_sha256=source_silence_candidate_sha256(absence),
        testing_sha256=source_silence_testing_sha256(result.testing),
        extraction_sha256=extraction_sha256,
        source_scope_sha256=source_scope_sha256,
        audit_context_sha256=source_silence_audit_context_sha256(
            absence,
            testing=result.testing,
            extraction_sha256=extraction_sha256,
            source_scope_sha256=source_scope_sha256,
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=[item.id for item in result.extraction.evidence],
            source_ids=["source_a"],
        ),
        inference_mode="theory_first",
        hypothesis_ids=["h1", "h2"],
        evidence_ids=[item.id for item in result.extraction.evidence],
        admitted_source_ids=["source_a"],
        reviewer_model="independent-reviewer",
        judgments=[
            SourceSilenceAuditJudgment(
                finding_id=candidate.finding_id,
                accepted=True,
                missingness_state="source_silence",
                query_complete=True,
                source_opportunity_supported=True,
                vector_direction_supported=True,
                vector_magnitude_supported=True,
                reasoning="The complete vector and admitted observation channel are supported.",
            )
        ],
    )

    monkeypatch.setattr(trace_host, "run_extract", lambda *a, **k: result.extraction)
    monkeypatch.setattr(trace_host, "run_hypothesize", _stub_hypothesize(result))
    monkeypatch.setattr(trace_host, "_resolve_partition", _stub_partition_resolution)
    monkeypatch.setattr(trace_host, "run_test", _stub_test(result))
    monkeypatch.setattr(
        trace_host,
        "_resolve_discriminator_audit",
        _stub_discriminator_resolution,
    )
    monkeypatch.setattr(trace_host, "run_absence", lambda *a, **k: absence)
    audit_calls: list[dict[str, object]] = []

    def stub_absence_audit(*_args, **kwargs):
        audit_calls.append(kwargs)
        return resolution

    monkeypatch.setattr(
        trace_host,
        "run_source_silence_audit",
        stub_absence_audit,
    )

    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            source_packet_path=str(packet_path),
            theories_path=str(theories_path),
            inference_design=InferenceDesign(
                mode="theory_first",
                rationale="Rivals and their traces were specified before corpus exposure.",
            ),
            refine=False,
        )
    )
    for stage_id in (
        "extract",
        "hypothesize",
        "partition",
        "test",
        "discriminator_audit",
        "absence",
        "update",
    ):
        store.run_stage(run.run_id, stage_id)

    output_dir = tmp_path / "runs" / run.run_id
    persisted_absence = AbsenceResult.model_validate_json(
        (output_dir / "absence.json").read_text(encoding="utf-8")
    )
    bayesian = trace_host.BayesianResult.model_validate_json(
        (output_dir / "bayesian.json").read_text(encoding="utf-8")
    )

    assert len(audit_calls) == 1
    assert audit_calls[0]["source_ids"] == ["source_a"]
    assert (output_dir / "absence_audit_resolution.json").is_file()
    assert (output_dir / "absence_adjusted_testing.json").is_file()
    assert persisted_absence.no_absence_bayesian is not None
    assert persisted_absence.absence_adjusted_testing is not None
    assert any(
        update.evidence_id == "source_silence:absence_formal_trace"
        for posterior in bayesian.posteriors
        for update in posterior.updates
    )


@pytest.mark.plans(5)
def test_refine_stage_saves_pre_refine_artifacts(tmp_path, monkeypatch):
    """Refine stage must copy pre-refinement artifacts to pre_refine/ before overwriting."""
    from pt.schemas import RefinementResult
    from pt.trace_host import TraceHostStore, TraceRunRequest

    input_path, packet_path, theories_path = _write_run_inputs(tmp_path)
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    result = _make_audit_stress_result()
    stub_refinement = RefinementResult(analyst_notes="stub")
    refine_kwargs: dict[str, object] = {}

    monkeypatch.setattr(trace_host, "run_extract", lambda *a, **k: result.extraction)
    monkeypatch.setattr(trace_host, "run_hypothesize", _stub_hypothesize(result))
    monkeypatch.setattr(trace_host, "_resolve_partition", _stub_partition_resolution)
    monkeypatch.setattr(trace_host, "run_test", _stub_test(result))
    monkeypatch.setattr(
        trace_host,
        "_resolve_discriminator_audit",
        _stub_discriminator_resolution,
    )
    monkeypatch.setattr(trace_host, "run_absence", lambda *a, **k: result.absence)
    monkeypatch.setattr(
        trace_host, "run_bayesian_policy_analysis", lambda *a, **k: result.bayesian
    )
    monkeypatch.setattr(trace_host, "run_mechanism_trace", _stub_mechanism_trace)
    monkeypatch.setattr(trace_host, "resolve_mechanism_audit", _stub_mechanism_audit)
    monkeypatch.setattr(trace_host, "run_synthesize", lambda *a, **k: result.synthesis)
    monkeypatch.setattr(
        trace_host, "run_central_claim_review", _stub_central_claim_review
    )
    monkeypatch.setattr(trace_host, "require_publishable_result", lambda _result: None)
    monkeypatch.setattr(
        trace_host, "generate_report", lambda _result: "<html>report</html>"
    )

    def stub_refine(*_args, **kwargs):
        refine_kwargs.update(kwargs)
        return stub_refinement

    monkeypatch.setattr(trace_host, "run_refine", stub_refine)

    def fail_if_applied(*_args, **_kwargs):
        raise AssertionError("advisory-only refinement must not be applied")

    monkeypatch.setattr(trace_host, "apply_refinement", fail_if_applied)
    monkeypatch.setattr(
        trace_host, "generate_report", lambda *a, **k: "<html>report</html>"
    )

    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            source_packet_path=str(packet_path),
            grounding_repair_model="grounding-repair-model",
            refine=True,
        )
    )
    run_id = run.run_id
    for stage_id in [
        "extract",
        "hypothesize",
        "partition",
        "test",
        "discriminator_audit",
        "absence",
        "update",
        "mechanism",
        "mechanism_audit",
        "synthesize",
    ]:
        store.run_stage(run_id, stage_id)

    assert not (tmp_path / "runs" / run_id / "result.json").exists()
    assert not (tmp_path / "runs" / run_id / "report.html").exists()
    store.run_stage(run_id, "refine")
    store.run_stage(run_id, "central_claim_review")

    pre_refine_dir = tmp_path / "runs" / run_id / "pre_refine"
    assert pre_refine_dir.is_dir(), (
        "pre_refine/ directory must be created by refine stage"
    )
    for name in (
        "extraction.json",
        "hypothesis_space.json",
        "testing.json",
        "discriminator_audit_resolution.json",
        "absence.json",
        "bayesian.json",
        "mechanism_trace.json",
        "mechanism_audit_resolution.json",
        "synthesis.json",
    ):
        assert (pre_refine_dir / name).is_file(), (
            f"pre_refine/{name} must be saved before overwrite"
        )
    final_result = ProcessTracingResult.model_validate_json(
        (tmp_path / "runs" / run_id / "result.json").read_text(encoding="utf-8")
    )
    assert final_result.refinement_status == "no_changes"
    assert final_result.is_refined is False
    assert final_result.central_claim_review is not None
    assert (tmp_path / "runs" / run_id / "central_claim_review.json").is_file()
    assert (tmp_path / "runs" / run_id / "report.html").is_file()
    assert refine_kwargs["repair_model"] == "grounding-repair-model"
    assert refine_kwargs["source_packet_ids"] == [
        source.source_id for source in _make_source_packet().source_candidates
    ]


def test_terminal_claim_review_blocks_publication_when_not_accepted(
    tmp_path, monkeypatch
):
    """A blocked terminal review must leave no published result or report."""
    from pt.trace_host import TraceHostError, TraceHostStore, TraceRunRequest

    input_path, _, _ = _write_run_inputs(tmp_path)
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            refine=False,
            terminal_repair_attempts=0,
        )
    )
    output_dir = tmp_path / "runs" / run.run_id
    pre_review_result = _make_audit_stress_result()
    pre_review_result.mechanism_trace = _make_mechanism_trace()
    store._write_json(  # Populate the terminal-stage input without rerunning prior stages.
        output_dir / "pre_review_result.json",
        pre_review_result.model_dump(),
    )
    for stage in run.stages:
        if stage.stage_id not in {"central_claim_review", "refine"}:
            stage.status = "complete"
    store._save_run(run)

    monkeypatch.setattr(
        trace_host,
        "run_central_claim_review",
        lambda *_args, **_kwargs: CentralClaimEntailmentReview.model_validate(
            {
                "status": "blocked",
                "claims": [
                    {
                        "claim_id": "claim_1",
                        "target_id": "stage_1",
                        "claim_text": "The source records the observed stage.",
                        "source_field": "mechanism_established",
                        "disposition": "unsupported",
                        "support_basis": "source_evidence",
                        "evidence_ids": ["e1"],
                        "reasoning": "The accepted evidence does not entail this claim.",
                    }
                ],
                "overall_assessment": "A final claim is unsupported by the accepted corpus.",
            }
        ),
    )

    with pytest.raises(TraceHostError, match="blocked publication"):
        store.run_stage(run.run_id, "central_claim_review")

    assert not (output_dir / "result.json").exists()
    assert not (output_dir / "report.html").exists()
    assert store.get_run(run.run_id).status == "failed"


def test_terminal_claim_review_runs_one_bounded_repair_before_publication(
    tmp_path,
    monkeypatch,
):
    from pt.frozen_terminal_repair import TerminalRepairOutcome
    from pt.trace_host import TraceHostStore, TraceRunRequest

    input_path, _, _ = _write_run_inputs(tmp_path)
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            refine=False,
            reasoning_effort="medium",
            mechanism_reasoning_effort="high",
            terminal_repair_attempts=1,
        )
    )
    output_dir = tmp_path / "runs" / run.run_id
    pre_review_result = _make_audit_stress_result()
    mechanism_trace = _make_mechanism_trace()
    pre_review_result.mechanism_trace = mechanism_trace
    pre_review_result.mechanism_audit_resolution = _make_mechanism_audit_resolution(
        mechanism_trace
    )
    pre_review_result.discriminator_audit_resolution = (
        _make_accepted_discriminator_resolution(
            pre_review_result.extraction,
            pre_review_result.hypothesis_space,
            pre_review_result.testing,
            pre_review_result.partition_audit,
        )
    )
    store._write_json(
        output_dir / "pre_review_result.json",
        pre_review_result.model_dump(),
    )
    for stage in run.stages:
        if stage.stage_id not in {"central_claim_review", "refine"}:
            stage.status = "complete"
    store._save_run(run)

    blocked_review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_1",
                    "target_id": "stage_stage_crisis",
                    "claim_text": "The source establishes a unique fiscal cause.",
                    "source_field": "mechanism_established",
                    "disposition": "overstated",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["evi_debt"],
                    "reasoning": "The evidence establishes sequence but not unique fiscal causation.",
                }
            ],
            "overall_assessment": "One terminal mechanism claim exceeds the fixture evidence.",
        }
    )
    accepted_review = _stub_central_claim_review()
    captured: dict[str, object] = {}
    reasoning_efforts: list[str | None] = []

    @contextmanager
    def capture_llm_run_config(**kwargs):
        reasoning_efforts.append(kwargs.get("reasoning_effort"))
        yield

    monkeypatch.setattr(trace_host, "llm_run_config", capture_llm_run_config)

    monkeypatch.setattr(
        trace_host,
        "run_central_claim_review",
        lambda *_args, **_kwargs: blocked_review,
    )

    def fake_terminal_repair(baseline, plan, **kwargs):
        captured["plan"] = plan
        captured["initial_review"] = kwargs["initial_review"]
        captured["terminal_num_retries"] = kwargs["terminal_num_retries"]
        captured["phase_context_factory"] = kwargs["phase_context_factory"]
        for phase in (
            "mechanism",
            "mechanism_audit",
            "synthesis",
            "central_claim_review",
        ):
            with kwargs["phase_context_factory"](phase):
                pass
        repaired = baseline.result.model_copy(deep=True)
        repaired.central_claim_review = accepted_review
        repaired.terminal_repair_initial_review = kwargs["initial_review"]
        repaired.terminal_repair_plan = plan
        return TerminalRepairOutcome(result=repaired, constraint=plan)

    monkeypatch.setattr(trace_host, "run_frozen_terminal_repair", fake_terminal_repair)
    monkeypatch.setattr(trace_host, "require_publishable_result", lambda _result: None)
    monkeypatch.setattr(
        trace_host, "generate_report", lambda _result: "<html>report</html>"
    )

    response = store.run_stage(run.run_id, "central_claim_review")

    assert response["stage"]["status"] == "complete"
    assert captured["initial_review"] is blocked_review
    assert captured["terminal_num_retries"] == 3
    assert reasoning_efforts == ["medium", "medium", "high", "medium", "medium"]
    plan = captured["plan"]
    assert len(plan.directives) == 1
    assert plan.directives[0].target_kind == "stage"
    assert (output_dir / "central_claim_review_initial.json").is_file()
    assert (output_dir / "terminal_repair_plan.json").is_file()
    assert (output_dir / "result.json").is_file()
    assert (output_dir / "report.html").is_file()
    published = ProcessTracingResult.model_validate_json(
        (output_dir / "result.json").read_text(encoding="utf-8")
    )
    assert published.terminal_repair_initial_review == blocked_review
    assert published.terminal_repair_plan == plan


def test_terminal_claim_review_reaudits_a_persisted_blocked_repair(
    tmp_path,
    monkeypatch,
):
    """Continuing a failed terminal stage must reuse the candidate, not the block."""
    from pt.frozen_terminal_repair import TerminalRepairOutcome
    from pt.trace_host import TraceHostStore, TraceRunRequest

    input_path, _, _ = _write_run_inputs(tmp_path)
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            refine=False,
            terminal_repair_attempts=1,
        )
    )
    output_dir = tmp_path / "runs" / run.run_id
    pre_review_result = _make_audit_stress_result()
    mechanism_trace = _make_mechanism_trace()
    pre_review_result.mechanism_trace = mechanism_trace
    pre_review_result.mechanism_audit_resolution = _make_mechanism_audit_resolution(
        mechanism_trace
    )
    pre_review_result.discriminator_audit_resolution = (
        _make_accepted_discriminator_resolution(
            pre_review_result.extraction,
            pre_review_result.hypothesis_space,
            pre_review_result.testing,
            pre_review_result.partition_audit,
        )
    )
    store._write_json(
        output_dir / "pre_review_result.json",
        pre_review_result.model_dump(),
    )
    for stage in run.stages:
        if stage.stage_id not in {"central_claim_review", "refine"}:
            stage.status = "complete"
    store._save_run(run)

    blocked_review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_1",
                    "target_id": "edge_1",
                    "claim_text": "The edge establishes a unique cause.",
                    "source_field": "mechanism_established",
                    "disposition": "overstated",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["e1"],
                    "reasoning": "The evidence establishes sequence but not uniqueness.",
                }
            ],
            "overall_assessment": "One terminal transition claim remains overstated.",
        }
    )
    monkeypatch.setattr(
        trace_host,
        "run_central_claim_review",
        lambda *_args, **_kwargs: blocked_review,
    )

    repair_dir = output_dir / "terminal_repair"
    repair_dir.mkdir()
    (repair_dir / "mechanism_trace.json").write_text(
        mechanism_trace.model_dump_json(indent=2), encoding="utf-8"
    )
    blocked_audit = _make_mechanism_audit_resolution(mechanism_trace).model_copy(
        update={"status": "blocked"}
    )
    blocked_bytes = blocked_audit.model_dump_json(indent=2).encode("utf-8")
    (repair_dir / "mechanism_audit_resolution.json").write_bytes(blocked_bytes)

    accepted_review = _stub_central_claim_review()
    captured: dict[str, object] = {}

    def fake_terminal_repair(baseline, plan, **kwargs):
        captured.update(kwargs)
        repaired = baseline.result.model_copy(deep=True)
        repaired.central_claim_review = accepted_review
        repaired.terminal_repair_initial_review = kwargs["initial_review"]
        repaired.terminal_repair_plan = plan
        return TerminalRepairOutcome(result=repaired, constraint=plan)

    monkeypatch.setattr(trace_host, "run_frozen_terminal_repair", fake_terminal_repair)
    monkeypatch.setattr(trace_host, "require_publishable_result", lambda _result: None)
    monkeypatch.setattr(
        trace_host, "generate_report", lambda _result: "<html>report</html>"
    )

    response = store.run_stage(run.run_id, "central_claim_review")

    assert response["stage"]["status"] == "complete"
    assert captured["mechanism_candidate"] == mechanism_trace
    assert captured["mechanism_audit_resolution"] is None
    assert (
        repair_dir / "mechanism_audit_resolution_blocked_1.json"
    ).read_bytes() == blocked_bytes


def test_terminal_claim_review_continues_from_a_completed_blocked_round(
    tmp_path,
    monkeypatch,
):
    """A later repair round starts from the prior repaired result, not upstream."""
    from pt.frozen_terminal_repair import TerminalRepairOutcome
    from pt.trace_host import TraceHostStore, TraceRunRequest

    input_path, _, _ = _write_run_inputs(tmp_path)
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            refine=False,
            terminal_repair_attempts=3,
        )
    )
    output_dir = tmp_path / "runs" / run.run_id
    pre_review_result = _make_audit_stress_result()
    repaired_trace = _make_mechanism_trace()
    pre_review_result.mechanism_trace = repaired_trace
    pre_review_result.mechanism_audit_resolution = _make_mechanism_audit_resolution(
        repaired_trace
    )
    pre_review_result.discriminator_audit_resolution = (
        _make_accepted_discriminator_resolution(
            pre_review_result.extraction,
            pre_review_result.hypothesis_space,
            pre_review_result.testing,
            pre_review_result.partition_audit,
        )
    )
    store._write_json(
        output_dir / "pre_review_result.json",
        pre_review_result.model_dump(),
    )
    for stage in run.stages:
        if stage.stage_id not in {"central_claim_review", "refine"}:
            stage.status = "complete"
    store._save_run(run)

    first_review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_1",
                    "target_id": "stage_prior_claim",
                    "claim_text": "The first candidate claimed an endorsed commission.",
                    "source_field": "mechanism_established",
                    "disposition": "overstated",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["evi_debt"],
                    "reasoning": "The evidence records only a proposal.",
                }
            ],
            "overall_assessment": "The first candidate contains one overstatement.",
        }
    )
    second_review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_2",
                    "target_id": "stage_stage_crisis",
                    "claim_text": "The revised stage still overstates the evidence.",
                    "source_field": "mechanism_established",
                    "disposition": "overstated",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["evi_debt"],
                    "reasoning": "The accepted evidence supports only the narrower event.",
                }
            ],
            "overall_assessment": "The first repaired result retains one overstatement.",
        }
    )
    final_review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_3",
                    "target_id": "edge_repaired_again",
                    "claim_text": "The second repair introduced a new sequence claim.",
                    "source_field": "mechanism_unresolved",
                    "disposition": "unsupported",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["evi_debt"],
                    "reasoning": "The evidence does not establish that sequence.",
                }
            ],
            "overall_assessment": "The second repaired result retains one unsupported sequence.",
        }
    )
    first_round = output_dir / "terminal_repair"
    first_round.mkdir()
    first_plan = trace_host.build_terminal_repair_plan(first_review)
    store._write_json(
        first_round / "terminal_repair_plan.json",
        first_plan.model_dump(),
    )
    store._write_json(first_round / "mechanism_trace.json", repaired_trace.model_dump())
    store._write_json(
        first_round / "mechanism_audit_resolution.json",
        _make_mechanism_audit_resolution(repaired_trace).model_dump(),
    )
    store._write_json(
        first_round / "synthesis.json", pre_review_result.synthesis.model_dump()
    )
    store._write_json(
        first_round / "central_claim_review.json", second_review.model_dump()
    )
    second_round = output_dir / "terminal_repair_2"
    second_round.mkdir()
    second_plan = trace_host.TerminalRepairPlan(
        directives=[
            *first_plan.directives,
            *trace_host.build_terminal_repair_plan(second_review).directives,
        ]
    )
    store._write_json(
        second_round / "terminal_repair_plan.json", second_plan.model_dump()
    )
    store._write_json(
        second_round / "mechanism_trace.json", repaired_trace.model_dump()
    )
    store._write_json(
        second_round / "mechanism_audit_resolution.json",
        _make_mechanism_audit_resolution(repaired_trace).model_dump(),
    )
    store._write_json(
        second_round / "synthesis.json", pre_review_result.synthesis.model_dump()
    )
    store._write_json(
        second_round / "central_claim_review.json", final_review.model_dump()
    )

    def unexpected_initial_review(*_args, **_kwargs):
        raise AssertionError("completed first-round review must be resumed")

    monkeypatch.setattr(
        trace_host, "run_central_claim_review", unexpected_initial_review
    )
    accepted_review = _stub_central_claim_review()
    captured: dict[str, object] = {}

    def fake_terminal_repair(baseline, plan, **kwargs):
        captured["baseline"] = baseline
        captured["plan"] = plan
        captured.update(kwargs)
        repaired = baseline.result.model_copy(deep=True)
        repaired.central_claim_review = accepted_review
        repaired.terminal_repair_initial_review = kwargs["initial_review"]
        repaired.terminal_repair_plan = plan
        return TerminalRepairOutcome(result=repaired, constraint=plan)

    monkeypatch.setattr(trace_host, "run_frozen_terminal_repair", fake_terminal_repair)
    monkeypatch.setattr(trace_host, "require_publishable_result", lambda _result: None)
    monkeypatch.setattr(
        trace_host, "generate_report", lambda _result: "<html>report</html>"
    )

    response = store.run_stage(run.run_id, "central_claim_review")

    assert response["stage"]["status"] == "complete"
    assert captured["baseline"].result.mechanism_trace == repaired_trace
    assert captured["initial_review"] == final_review
    assert Path(captured["output_dir"]).name == "terminal_repair_3"
    assert (output_dir / "terminal_repair_3" / "baseline_result.json").is_file()
    assert len(captured["plan"].directives) == 3
    assert captured["plan"].directives[0].forbidden_statement == (
        "The first candidate claimed an endorsed commission."
    )
    assert captured["plan"].directives[1].forbidden_statement == (
        "The revised stage still overstates the evidence."
    )
    assert captured["plan"].directives[2].forbidden_statement == (
        "The second repair introduced a new sequence claim."
    )


@pytest.mark.plans(3)
def test_workbench_http_supports_stage_by_stage_runs(tmp_path, monkeypatch):
    input_path, packet_path, theories_path = _write_run_inputs(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    monkeypatch.setattr(
        trace_host,
        "run_extract",
        lambda *a, **k: _make_audit_stress_result().extraction,
    )
    result = _make_audit_stress_result()
    monkeypatch.setattr(trace_host, "run_hypothesize", _stub_hypothesize(result))
    monkeypatch.setattr(trace_host, "_resolve_partition", _stub_partition_resolution)
    monkeypatch.setattr(trace_host, "run_test", _stub_test(result))
    monkeypatch.setattr(
        trace_host,
        "_resolve_discriminator_audit",
        _stub_discriminator_resolution,
    )
    monkeypatch.setattr(
        trace_host, "run_absence", lambda *a, **k: _make_audit_stress_result().absence
    )
    monkeypatch.setattr(
        trace_host,
        "run_bayesian_policy_analysis",
        lambda *a, **k: _make_audit_stress_result().bayesian,
    )
    monkeypatch.setattr(trace_host, "run_mechanism_trace", _stub_mechanism_trace)
    monkeypatch.setattr(trace_host, "resolve_mechanism_audit", _stub_mechanism_audit)
    monkeypatch.setattr(
        trace_host,
        "run_synthesize",
        lambda *a, **k: _make_audit_stress_result().synthesis,
    )
    monkeypatch.setattr(
        trace_host, "run_central_claim_review", _stub_central_claim_review
    )
    monkeypatch.setattr(trace_host, "require_publishable_result", lambda _result: None)
    monkeypatch.setattr(
        trace_host, "generate_report", lambda _result: "<html>report</html>"
    )

    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        body = json.dumps(
            {
                "input_path": str(input_path),
                "source_packet_path": str(packet_path),
                "theories_path": str(theories_path),
                "refine": False,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{base_url}/api/runs",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        run_id = payload["run"]["run_id"]
        assert payload["run"]["current_stage"] == "extract"

        for stage_id in [
            "extract",
            "hypothesize",
            "partition",
            "test",
            "discriminator_audit",
            "absence",
            "update",
            "mechanism",
            "mechanism_audit",
            "synthesize",
            "central_claim_review",
        ]:
            stage_request = urllib.request.Request(
                f"{base_url}/api/runs/{run_id}/stages/{stage_id}/run",
                data=json.dumps({"force": False}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(stage_request, timeout=5) as response:
                stage_payload = json.loads(response.read().decode("utf-8"))
            assert stage_payload["ok"] is True

        with urllib.request.urlopen(
            f"{base_url}/api/runs/{run_id}", timeout=5
        ) as response:
            run_payload = json.loads(response.read().decode("utf-8"))

        assert run_payload["ok"] is True
        assert run_payload["run"]["result_path"].endswith("result.json")
        assert run_payload["run"]["report_path"].endswith("report.html")
        assert run_payload["run"]["stages"][1]["status"] == "complete"
    finally:
        server.shutdown()
        server.server_close()


def test_run_stage_persists_running_state_before_execution(tmp_path, monkeypatch):
    from pt.trace_host import StageArtifact, TraceHostStore, TraceRunRequest

    input_path, packet_path, _ = _write_run_inputs(tmp_path)
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            source_packet_path=str(packet_path),
            refine=False,
            max_budget=0.42,
        )
    )
    captured_policy = {}

    class _PolicyContext:
        def __enter__(self):
            return None

        def __exit__(self, *_args):
            return False

    def capture_policy(**kwargs):
        captured_policy.update(kwargs)
        return _PolicyContext()

    monkeypatch.setattr(trace_host, "llm_run_config", capture_policy)

    def inspect_persisted_state(_run, stage_id):
        persisted = store.get_run(run.run_id)
        assert persisted.status == "running"
        assert persisted.current_stage == stage_id
        assert (
            next(
                stage for stage in persisted.stages if stage.stage_id == stage_id
            ).status
            == "running"
        )
        artifact_path = tmp_path / "runs" / run.run_id / "extraction.json"
        artifact_path.write_text("{}", encoding="utf-8")
        return StageArtifact(
            artifact_id="extract-fixture",
            stage_id=stage_id,
            schema_name="ExtractionResult",
            path=str(artifact_path),
            summary="fixture",
        )

    monkeypatch.setattr(store, "_execute_stage", inspect_persisted_state)
    response = store.run_stage(run.run_id, "extract")

    assert response["stage"]["status"] == "complete"
    assert response["run"]["status"] == "ready"
    assert captured_policy["max_budget"] == 0.42
    assert captured_policy["budget_scope_trace_id"] == run.run_id


def test_run_stage_uses_base_effort_until_phase_specific_audit_context(
    tmp_path,
    monkeypatch,
):
    from pt.trace_host import StageArtifact, TraceHostStore, TraceRunRequest

    input_path, packet_path, _ = _write_run_inputs(tmp_path)
    store = TraceHostStore(repo_root=tmp_path, output_root=tmp_path / "runs")
    run = store.create_run(
        TraceRunRequest(
            input_path=str(input_path),
            source_packet_path=str(packet_path),
            refine=False,
            reasoning_effort="medium",
            mechanism_reasoning_effort="high",
        )
    )
    captured_efforts = []

    class _PolicyContext:
        def __enter__(self):
            return None

        def __exit__(self, *_args):
            return False

    def capture_policy(**kwargs):
        captured_efforts.append(kwargs["reasoning_effort"])
        return _PolicyContext()

    def complete_stage(_run, stage_id):
        artifact_path = tmp_path / "runs" / run.run_id / f"{stage_id}.json"
        artifact_path.write_text("{}", encoding="utf-8")
        return StageArtifact(
            artifact_id=f"{stage_id}-fixture",
            stage_id=stage_id,
            schema_name="Fixture",
            path=str(artifact_path),
            summary="fixture",
        )

    monkeypatch.setattr(trace_host, "llm_run_config", capture_policy)
    monkeypatch.setattr(store, "_execute_stage", complete_stage)
    for stage_id in (
        "extract",
        "hypothesize",
        "partition",
        "test",
        "discriminator_audit",
        "absence",
        "update",
        "mechanism",
        "mechanism_audit",
    ):
        store.run_stage(run.run_id, stage_id)

    assert captured_efforts == [
        "medium",
        "medium",
        "medium",
        "medium",
        "medium",
        "medium",
        "medium",
        "medium",
        "medium",
    ]
