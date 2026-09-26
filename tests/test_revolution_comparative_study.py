from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pt.revolution_comparative_study import (
    ComparativeStudyContractError,
    build_comparison_design,
    compact_trace_transport,
    load_accepted_case_traces,
    materialize_comparative_study,
    validate_audit,
    validate_proposal,
)
from pt.revolution_source_development import sha256_json
from pt.schemas_study import (
    CaseLocalConstructView,
    CaseTraceSurfaceRef,
    ComparativeClaim,
    ComparativeClaimAuditItem,
    ComparativeEvidenceTarget,
    ComparativeObservation,
    ComparativeStudyAudit,
    ComparativeStudyProposal,
    ConfigurationComparison,
    ConstructHarmonization,
    HarmonizationAuditItem,
    ObservationAuditItem,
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


CASE_TRACE_ROOT = Path(
    str(REVOLUTION_STUDY_ROOT) + "/"
    "case_traces/plan041_slice_c_v1"
)
MANIFEST_SHA256 = "9751e12c471b252141fd49150b6d3f5641e10d75c5d6941f31c0a1879310d174"
TRACE_SHA256S = {
    "case_10ab0a304e6c740a3a19": "fdc35f5b28c854b7ad72bb4c54fe78f2ce379460b51490a27892be30564127db",
    "case_0dd48cb9920ee1627483": "09df4e3c9fb30deb8d5b815125e4259de34f41845f99b544c07d1f258a161239",
}
SOURCE_MANIFEST_SHA256 = "739876771bca32004348942ed384cfe1af3b87fdde7add50a986450748069d77"


def _inputs():
    manifest, accepted_design, traces = load_accepted_case_traces(
        CASE_TRACE_ROOT,
        expected_manifest_sha256=MANIFEST_SHA256,
        expected_trace_sha256s=TRACE_SHA256S,
    )
    design = build_comparison_design(
        manifest=manifest,
        accepted_design=accepted_design,
        traces=traces,
        manifest_sha256=MANIFEST_SHA256,
        source_packet_manifest_sha256=SOURCE_MANIFEST_SHA256,
    )
    return manifest, accepted_design, traces, design


def _stage_ref(trace, index: int = 0) -> CaseTraceSurfaceRef:
    stage = trace.stages[index]
    return CaseTraceSurfaceRef(
        case_id=trace.case_id,
        surface_kind="stage",
        surface_id=stage.stage_id,
        evidence_anchor_ids=[stage.evidence_refs[0].anchor_id],
    )


def _proposal():
    _manifest, accepted_design, traces, design = _inputs()
    case_refs = [_stage_ref(trace) for trace in traces]
    harmonizations = [
        ConstructHarmonization(
            harmonization_id=f"{construct.construct_id}_harmonization",
            construct_id=construct.construct_id,
            case_views=[
                CaseLocalConstructView(
                    case_id=trace.case_id,
                    local_definition=f"Bounded local meaning for {construct.construct_id} in {trace.case_id}.",
                    temporal_boundary=trace.stages[0].timing,
                    source_opportunity=trace.source_regime_assessment,
                    surface_refs=[_stage_ref(trace)],
                )
                for trace in traces
            ],
            disposition="equivalent",
            rationale="Both cases expose a bounded event family while preserving local meaning.",
            retained_differences=["The source regimes and institutional contexts differ."],
            allowed_comparative_use="Permit only a bounded descriptive contrast.",
        )
        for construct in design.constructs
    ]
    observation = ComparativeObservation(
        observation_id="mobilization_response_contrast",
        construct_ids=["mobilization_response"],
        observation_kind="difference",
        case_trace_refs=case_refs,
        observation="Both traces order mobilization before a visible coercive response, with different reported command configurations.",
        rival_implication="The contrast bears on rupture and cohesion without ranking whole explanations.",
        source_limit="The cases omit different producer perspectives and do not share a common clock.",
    )
    proposal = ComparativeStudyProposal(
        schema_version="revolution-comparative-study-proposal/v1",
        proposal_id="bounded_pair_proposal",
        design_sha256="0" * 64,
        harmonizations=harmonizations,
        observations=[observation],
        configuration_comparison=ConfigurationComparison(
            comparison_id="coercive_configuration_comparison",
            observation_ids=[observation.observation_id],
            similarities=["Both records show mobilization followed by coercive response."],
            differences=["The reported command configurations and endpoints differ."],
            sequence_comparison="Only relative within-case order is compared.",
            component_relationship_comparison="Rupture and cohesion remain related to coordination rather than normalized against it.",
            alternative_interpretations=["Visible sequence may not identify the causal link."],
            causal_language_limit="The pair cannot establish necessity or sufficiency.",
        ),
        claims=[
            ComparativeClaim(
                claim_id="bounded_sequence_claim",
                claim_kind="sequence_implication",
                claim="The retained records support a bounded contrast in command sequence.",
                observation_ids=[observation.observation_id],
                confidence="bounded_supported",
                scope="Only the two accepted case corpora and episode windows.",
                limiting_conditions=["Asymmetric producer perspectives remain missing."],
            )
        ],
        source_asymmetry_summary="Romania lacks a direct challenger work; Myanmar lacks a direct incumbent work.",
        comparative_summary="A descriptive configuration contrast is possible, but a causal effect is not.",
        evidence_target=ComparativeEvidenceTarget(
            target_id="myanmar_command_record_target",
            case_id="case_0dd48cb9920ee1627483",
            target_kind="edge",
            target_trace_id="mobilization_to_response_sequence",
            requested_source_role="incumbent_official",
            evidence_needed="Contemporaneous internal orders and command communications.",
            expected_inferential_value="Could distinguish strategic withdrawal from command rupture.",
            decision_it_could_change="Could change the comparability and interpretation of command configuration.",
            availability_nonclaim="This target does not assert that such records are available or decisive.",
        ),
        non_claims=["No population or historical-truth claim is made."],
    )
    return accepted_design, traces, design, validate_proposal(
        proposal, design=design, accepted_design=accepted_design, traces=traces
    )


def test_load_and_compact_exact_plan041_traces():
    _manifest, accepted_design, traces, design = _inputs()
    assert design.accepted_case_trace_sha256s == TRACE_SHA256S
    transport = compact_trace_transport(design=accepted_design, traces=traces)
    anchors = [(item["case_id"], item["anchor_id"]) for item in transport["evidence_catalog"]]
    assert len(anchors) == len(set(anchors))
    assert len(transport["case_traces"]) == 2


def test_loader_rejects_accepted_trace_file_drift(tmp_path: Path):
    copied = tmp_path / "case_traces"
    shutil.copytree(CASE_TRACE_ROOT, copied)
    trace_path = next((copied / "cases").glob("*/case_trace.json"))
    payload = json.loads(trace_path.read_text(encoding="utf-8"))
    payload["outcome_summary"] += " drift"
    trace_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ComparativeStudyContractError, match="trace file drift"):
        load_accepted_case_traces(
            copied,
            expected_manifest_sha256=MANIFEST_SHA256,
            expected_trace_sha256s=TRACE_SHA256S,
        )


def test_proposal_rejects_unknown_exact_anchor():
    accepted_design, traces, design, proposal = _proposal()
    bad_ref = proposal.observations[0].case_trace_refs[0].model_copy(
        update={"evidence_anchor_ids": ["invented_anchor"]}
    )
    bad_observation = proposal.observations[0].model_copy(
        update={"case_trace_refs": [bad_ref, *proposal.observations[0].case_trace_refs[1:]]}
    )
    bad = proposal.model_copy(update={"observations": [bad_observation]})
    with pytest.raises(ComparativeStudyContractError, match="unknown anchor"):
        validate_proposal(bad, design=design, accepted_design=accepted_design, traces=traces)


def test_audit_rejects_comparability_or_confidence_strengthening():
    _accepted_design, _traces, _design, proposal = _proposal()
    audits = [
        HarmonizationAuditItem(
            target_id=item.harmonization_id,
            disposition="retain",
            rationale="Grounded.",
        )
        for item in proposal.harmonizations
    ]
    audits[0] = HarmonizationAuditItem(
        target_id=audits[0].target_id,
        disposition="weaken",
        weakened_disposition="equivalent",
        rationale="Invalid same-level weakening.",
    )
    audit = ComparativeStudyAudit(
        schema_version="revolution-comparative-study-audit/v1",
        audit_id="comparison_audit",
        proposal_sha256="0" * 64,
        harmonization_audits=audits,
        observation_audits=[
            ObservationAuditItem(target_id=item.observation_id, disposition="retain", rationale="Grounded.")
            for item in proposal.observations
        ],
        claim_audits=[
            ComparativeClaimAuditItem(target_id=item.claim_id, disposition="retain", rationale="Bounded.")
            for item in proposal.claims
        ],
        configuration_audit="Bounded.",
        source_asymmetry_audit="Visible.",
        evidence_target_audit="Valid.",
        disposition="accepted_with_corrections",
        rationale="Correction requested.",
    )
    with pytest.raises(ComparativeStudyContractError, match="upgrade or preserve"):
        validate_audit(audit, proposal=proposal)


def test_conservative_audit_materializes_source_limited_study():
    _accepted_design, traces, design, proposal = _proposal()
    harmonization_audits = [
        HarmonizationAuditItem(
            target_id=item.harmonization_id,
            disposition="weaken" if index == 0 else "retain",
            weakened_disposition="partially_comparable" if index == 0 else None,
            rationale="Retain the local command and source differences.",
        )
        for index, item in enumerate(proposal.harmonizations)
    ]
    audit = ComparativeStudyAudit(
        schema_version="revolution-comparative-study-audit/v1",
        audit_id="comparison_audit",
        proposal_sha256="0" * 64,
        harmonization_audits=harmonization_audits,
        observation_audits=[
            ObservationAuditItem(target_id=item.observation_id, disposition="retain", rationale="Grounded.")
            for item in proposal.observations
        ],
        claim_audits=[
            ComparativeClaimAuditItem(
                target_id=item.claim_id,
                disposition="weaken",
                weakened_confidence="tentative",
                rationale="Sequence does not establish causation.",
            )
            for item in proposal.claims
        ],
        configuration_audit="The comparison preserves sequence versus causation.",
        source_asymmetry_audit="Both missing producer perspectives remain visible.",
        evidence_target_audit="The target names a real edge and does not assert availability.",
        disposition="accepted_with_corrections",
        rationale="Conservative corrections leave a coherent bounded comparison.",
    )
    audit = validate_audit(audit, proposal=proposal)
    study = materialize_comparative_study(
        design=design, proposal=proposal, audit=audit, traces=traces
    )
    assert study.lifecycle == "source_limited"
    assert study.harmonizations[0].disposition == "partially_comparable"
    assert study.claims[0].confidence == "tentative"
    assert study.proposal_sha256 == sha256_json(proposal)
