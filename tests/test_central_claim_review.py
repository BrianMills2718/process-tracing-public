from typing import get_args
"""Deterministic contract tests for terminal central-claim review."""

import json
import threading
import time

import pytest

from pt.pass_central_claim_review import (
    _align_inventory_spans,
    _analysis_artifacts,
    _batch_input_sha256,
    _canonicalize_artifact_locators,
    _CentralClaimInventoryPayload,
    CentralClaimReviewBaseline,
    _require_inventory,
    _require_target_claims,
    _response_model_for_target,
    _restore_inventory_claim_identity,
    _review_artifacts_for_target,
    _review_targets,
    require_central_claim_review_integrity,
    run_central_claim_review,
)
from pt.schemas import (
    CentralClaimSupport,
    ClaimSeverity,
    DERIVED_CLAIM_SEVERITIES,
    JudgedClaimSeverity,
    CentralClaimEntailment,
    CentralClaimEntailmentReview,
    CentralClaimInventory,
    Evidence,
    ExtractionResult,
    HypothesisVerdict,
    MechanismEdgeAssessment,
    MechanismStage,
    MechanismTraceResult,
    SynthesisResult,
)


def _extraction():
    return ExtractionResult(
        evidence=[
            Evidence(
                id="e1",
                description="A legal move occurred.",
                source_text="The source records the legal move.",
                source_id="s1",
            ),
            Evidence(
                id="e2",
                description="A decree followed.",
                source_text="The source records the resulting decree.",
                source_id="s1",
            ),
        ],
        actors=[],
        events=[],
        causal_edges=[],
        summary="Two source-bounded observations are available.",
    )


def _trace() -> MechanismTraceResult:
    return MechanismTraceResult(
        stages=[
            MechanismStage(stage_id="stage_1", sequence_index=1, label="Observed move", description="The source records a legal move.", approximate_date="1799", stage_type="initiation", status="observed", evidence_ids=["e1"], prediction_ids=[], hypothesis_ids=["h1"]),
            MechanismStage(stage_id="stage_2", sequence_index=2, label="Observed result", description="The source records the resulting decree.", approximate_date="1799", stage_type="outcome", status="observed", evidence_ids=["e2"], prediction_ids=[], hypothesis_ids=["h1"]),
        ],
        edges=[MechanismEdgeAssessment(edge_id="edge_1", source_stage_id="stage_1", target_stage_id="stage_2", relationship="preceded the recorded decree", status="observed_sequence", evidence_ids=["e1", "e2"], hypothesis_ids=["h1"], reasoning="The source establishes sequence, not causation.")],
        established_summary="The source records a legal move followed by a decree.",
        unresolved_summary="The source does not establish the cause of the decree.",
    )


def _synthesis() -> SynthesisResult:
    return SynthesisResult(
        verdicts=[HypothesisVerdict(hypothesis_id="h1", status="indeterminate", key_evidence_for=["e1"], key_evidence_against=["e2"], reasoning="The evidence leaves h1 indeterminate.", steelman="A defender can still cite the legal move.")],
        comparative_analysis="The accepted corpus does not distinguish the rival explanations.",
        analytical_narrative="The source records sequence without proving causation.\n\nFurther evidence is required to identify the mechanism.",
        rank_stability="not_assessed",
        limitations=["Only a narrow corpus is available."],
        suggested_further_tests=["Find a contemporaneous operational record."],
    )


def _target_from_prompt(prompt: str, heading: str) -> dict:
    return json.loads(prompt.split(heading, 1)[1].split("\n\n##", 1)[0])


def _inventory_for(target: dict) -> CentralClaimInventory:
    return CentralClaimInventory.model_validate(
        {
            "claims": [
                {
                    "claim_id": f"claim_{target['target_id']}",
                    "target_id": target["target_id"],
                    "claim_text": target["text"],
                    "source_field": target["source_field"],
                    "target_start": 0,
                    "target_end": len(target["text"]),
                    "covered_text": target["text"],
                }
            ]
        }
    )


def _review_for(target: dict) -> CentralClaimEntailmentReview:
    return CentralClaimEntailmentReview.model_validate(
        {
            "status": "accepted",
            "claims": [
                {
                    "claim_id": f"claim_{target['target_id']}",
                    "target_id": target["target_id"],
                    "claim_text": target["text"],
                    "source_field": target["source_field"],
                    "disposition": "entailed",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["e1"],
                    "reasoning": "The source directly supports this narrow proposition.",
                }
            ],
            "overall_assessment": "The target is entailed by the cited evidence.",
        }
    )


def test_targets_are_atomic_and_cover_final_mechanism_and_synthesis():
    targets = _review_targets(_trace(), _synthesis())
    assert [target["target_id"] for target in targets] == [
        "stage_stage_1", "stage_stage_2", "edge_edge_1",
        "edge_relationship_edge_1", "verdict_h1", "comparative",
        "narrative_1", "narrative_2",
    ]
    assert all(target["text"] for target in targets)


def test_review_accepts_six_distinct_allowed_evidence_ids():
    evidence_ids = [f"e{index}" for index in range(1, 7)]
    response_model = _response_model_for_target(
        {
            "target_id": "stage_stage_1",
            "source_field": "mechanism_established",
            "text": "The source records six parts of the legal settlement.",
        },
        known_evidence_ids=set(evidence_ids),
    )
    payload = {
        "status": "accepted",
        "claims": [
            {
                "claim_id": "claim_1",
                "target_id": "stage_stage_1",
                "claim_text": "The source records six parts of the legal settlement.",
                "source_field": "mechanism_established",
                "disposition": "entailed",
                "support_basis": "source_evidence",
                "evidence_ids": evidence_ids,
                "reasoning": "The six accepted observations jointly support every stated part.",
            }
        ],
        "overall_assessment": "Every part is supported by an accepted source observation.",
    }

    review = response_model.model_validate(payload)

    assert review.claims[0].evidence_ids == evidence_ids
    support_schema = response_model.model_json_schema()["$defs"][
        "CentralClaimSupportForMechanismBoundEvidenceIds"
    ]
    assert "maxItems" not in support_schema["properties"]["evidence_ids"]


def test_review_rejects_duplicate_evidence_ids_without_a_cardinality_cap():
    claim = {
        "claim_id": "claim_1",
        "target_id": "stage_stage_1",
        "claim_text": "The source records the legal move.",
        "source_field": "mechanism_established",
        "disposition": "entailed",
        "support_basis": "source_evidence",
        "evidence_ids": ["e1", "e1"],
        "reasoning": "The cited source directly records the legal move.",
    }

    with pytest.raises(ValueError, match="duplicates evidence IDs"):
        CentralClaimEntailmentReview.model_validate(
            {
                "status": "accepted",
                "claims": [claim],
                "overall_assessment": "Duplicate evidence references remain invalid.",
            }
        )


def test_review_preserves_blocked_disposition_when_citations_are_incomplete():
    review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_1",
                    "target_id": "stage_stage_1",
                    "claim_text": "The source records six parts of the legal settlement.",
                    "source_field": "mechanism_established",
                    "disposition": "overstated",
                    "support_basis": "source_evidence",
                    "evidence_ids": [f"e{index}" for index in range(1, 6)],
                    "reasoning": "One stated part lacks a directly supporting accepted observation.",
                }
            ],
            "overall_assessment": "The claim remains blocked because one proposition lacks support.",
        }
    )

    assert review.status == "blocked"
    assert review.claims[0].disposition == "overstated"


def test_review_accepts_six_unique_artifact_locators_and_rejects_duplicates():
    locators = [
        {"artifact_ref": "testing", "json_pointer": f"/rows/{index}"}
        for index in range(6)
    ]
    payload = {
        "status": "accepted",
        "claims": [
            {
                "claim_id": "claim_testing",
                "target_id": "comparative",
                "claim_text": "Six supplied testing rows jointly support the comparison.",
                "source_field": "comparative_analysis",
                "disposition": "entailed",
                "support_basis": "pipeline_artifact",
                "artifact_refs": ["testing"],
                "artifact_locators": locators,
                "reasoning": "Each cited testing row contributes one required comparison component.",
            }
        ],
        "overall_assessment": "The comparison resolves to six exact upstream artifact locations.",
    }
    review = CentralClaimEntailmentReview.model_validate(payload)

    _require_target_claims(
        review,
        {
            "target_id": "comparative",
            "source_field": "comparative_analysis",
            "text": "Six supplied testing rows jointly support the comparison.",
        },
        analysis_artifacts={"testing": {"rows": list(range(6))}},
    )
    assert len(review.claims[0].artifact_locators) == 6

    payload["claims"][0]["artifact_locators"] = [locators[0], locators[0]]
    with pytest.raises(ValueError, match="duplicates artifact locators"):
        CentralClaimEntailmentReview.model_validate(payload)


def test_central_claim_schema_leaves_reference_constraints_to_client_validation():
    properties = CentralClaimSupport.model_json_schema()["properties"]

    for field in ("evidence_ids", "artifact_locators", "artifact_refs"):
        assert "maxItems" not in properties[field]
        assert "uniqueItems" not in properties[field]


def test_synthesis_review_receives_absence_and_testing_but_not_hypothesis_space():
    """The reviewer gets artifacts it uses, and never its own synthesis output.

    ``hypothesis_space`` is excluded: across every stored central-claim-review
    response (414 responses, 596 pipeline-artifact locators, both the 18
    Brumaire report and the plan020 runs) it was cited zero times, and the
    reviewer prompt never names it. ``synthesis`` is excluded because citing
    its own output as supporting evidence would be circular.
    """

    artifacts = {
        "hypothesis_space": {"hypotheses": []},
        "absence": {"evaluations": []},
        "testing": {"evidence_likelihoods": []},
        "synthesis": {"comparative_analysis": "self support is forbidden"},
    }

    permitted = _review_artifacts_for_target(
        {
            "target_id": "comparative",
            "source_field": "comparative_analysis",
            "text": "The supplied hypotheses make different predictions.",
        },
        artifacts,
    )

    assert set(permitted) == {"absence", "testing"}
    assert "hypothesis_space" not in permitted
    assert "synthesis" not in permitted
    response_schema = _response_model_for_target(
        {
            "target_id": "comparative",
            "source_field": "comparative_analysis",
            "text": "The supplied hypotheses make different predictions.",
        }
    ).model_json_schema()
    assert "hypothesis_space" in json.dumps(response_schema)
    assert "absence" in json.dumps(response_schema)


TARGET_VERDICT = {
    "target_id": "verdict_h1",
    "source_field": "verdict_reasoning",
    "text": "h1 is weakened by the record.",
}


def test_review_artifacts_drop_effective_testing_duplicating_testing():
    """The audit's effective_testing is normally the same object the reviewer
    already receives as `testing`, so the prompt carried two byte-identical
    copies - equal in 53 of the 74 large stored calls that postdate the
    final_audit trim, ~152KB each. Dropping the copy must leave the surviving
    `testing` artifact untouched."""

    testing = {"evidence_likelihoods": [{"id": "E1", "value": 0.4}]}
    permitted = _review_artifacts_for_target(
        TARGET_VERDICT,
        {
            "testing": testing,
            "discriminator_audit_resolution": {
                "status": "accepted",
                "effective_testing": {"evidence_likelihoods": [{"id": "E1", "value": 0.4}]},
            },
        },
    )

    assert "effective_testing" not in permitted["discriminator_audit_resolution"]
    assert permitted["discriminator_audit_resolution"]["status"] == "accepted"
    assert permitted["testing"] == testing


def test_review_artifacts_keep_effective_testing_when_it_diverges():
    """Only the exact duplicate is trimmed. A divergent effective_testing is
    real content the audit actually ran against, and hiding it would make the
    two look consistent when they are not."""

    permitted = _review_artifacts_for_target(
        TARGET_VERDICT,
        {
            "testing": {"evidence_likelihoods": [{"id": "E1", "value": 0.4}]},
            "discriminator_audit_resolution": {
                "status": "accepted",
                "effective_testing": {"evidence_likelihoods": [{"id": "E1", "value": 0.9}]},
            },
        },
    )

    assert permitted["discriminator_audit_resolution"]["effective_testing"] == {
        "evidence_likelihoods": [{"id": "E1", "value": 0.9}]
    }


def test_review_artifacts_keep_effective_testing_when_testing_absent():
    """Nothing survives to carry the value, so the copy is the only copy."""

    permitted = _review_artifacts_for_target(
        TARGET_VERDICT,
        {
            "discriminator_audit_resolution": {
                "status": "accepted",
                "effective_testing": {"evidence_likelihoods": []},
            },
        },
    )

    assert "effective_testing" in permitted["discriminator_audit_resolution"]


def test_review_artifacts_drop_redundant_final_discriminator_audit():
    """final_audit duplicating the terminal attempt inflated every non-mechanism
    review call - measured at ~570K prompt tokens on the 18 Brumaire result,
    almost entirely this one duplicated field. Trimming it must not lose the
    terminal audit content itself."""

    duplicate_audit = {"summary": "s1"}
    artifacts = {
        "discriminator_audit_resolution": {
            "status": "accepted",
            "attempts": [{"attempt": 1, "audit": duplicate_audit}],
            "final_audit": duplicate_audit,
        },
    }

    permitted = _review_artifacts_for_target(
        {
            "target_id": "verdict_h1",
            "source_field": "verdict_reasoning",
            "text": "h1 is weakened by the record.",
        },
        artifacts,
    )

    resolution = permitted["discriminator_audit_resolution"]
    assert "final_audit" not in resolution
    assert resolution["attempts"][-1]["audit"] == duplicate_audit


def test_review_artifacts_keep_final_discriminator_audit_when_it_diverges():
    """Only the exact-duplicate case drops final_audit entirely; a resolution
    shape where final_audit and the terminal attempt's audit differ must
    keep both objects (candidates still stripped from each, per the
    verbose-candidates test below)."""

    artifacts = {
        "discriminator_audit_resolution": {
            "status": "accepted",
            "attempts": [{"attempt": 1, "audit": {"candidates": ["c1"], "summary": "s1"}}],
            "final_audit": {"candidates": ["c1", "c2"], "summary": "s2"},
        },
    }

    permitted = _review_artifacts_for_target(
        {
            "target_id": "verdict_h1",
            "source_field": "verdict_reasoning",
            "text": "h1 is weakened by the record.",
        },
        artifacts,
    )

    resolution = permitted["discriminator_audit_resolution"]
    assert resolution["final_audit"] == {"summary": "s2"}


def test_review_artifacts_drop_verbose_discriminator_candidates():
    """The raw per-candidate discriminator list is the single largest
    remaining piece of this artifact (measured ~866KB of ~1.4MB on the 18
    Brumaire result, after the final_audit dedup above). Its conclusions
    are already captured in decision_blockers and summary, which must
    survive; only candidates is dropped, from every attempt."""

    artifacts = {
        "discriminator_audit_resolution": {
            "status": "accepted",
            "attempts": [
                {
                    "attempt": 1,
                    "audit": {
                        "candidates": ["c1", "c2"],
                        "decision_blockers": ["disc_001: ..."],
                        "summary": "All comparisons rejected.",
                    },
                },
            ],
        },
    }

    permitted = _review_artifacts_for_target(
        {
            "target_id": "verdict_h1",
            "source_field": "verdict_reasoning",
            "text": "h1 is weakened by the record.",
        },
        artifacts,
    )

    audit = permitted["discriminator_audit_resolution"]["attempts"][-1]["audit"]
    assert "candidates" not in audit
    assert audit["decision_blockers"] == ["disc_001: ..."]
    assert audit["summary"] == "All comparisons rejected."


def test_review_artifacts_drop_verbose_discriminator_judgments():
    """The per-candidate judgment reasoning is the largest remaining piece of
    this artifact once candidates is gone (measured ~142KB per attempt on the
    18 Brumaire result, vs ~61KB decision_blockers + ~6KB summary). Its
    conclusions are already captured in decision_blockers and summary, which
    must survive; only judgments is dropped, from every attempt and from
    final_audit."""

    artifacts = {
        "discriminator_audit_resolution": {
            "status": "accepted",
            "attempts": [
                {
                    "attempt": 1,
                    "audit": {
                        "judgments": [{"candidate_id": "disc_001", "disposition": "rejected"}],
                        "decision_blockers": ["disc_001: ..."],
                        "summary": "All comparisons rejected.",
                    },
                },
            ],
        },
    }

    permitted = _review_artifacts_for_target(
        {
            "target_id": "verdict_h1",
            "source_field": "verdict_reasoning",
            "text": "h1 is weakened by the record.",
        },
        artifacts,
    )

    audit = permitted["discriminator_audit_resolution"]["attempts"][-1]["audit"]
    assert "judgments" not in audit
    assert audit["decision_blockers"] == ["disc_001: ..."]
    assert audit["summary"] == "All comparisons rejected."


def test_review_artifacts_leave_mechanism_targets_untouched_by_discriminator_trim():
    """A mechanism-kind target never sees any analysis artifact at all -
    the discriminator trimming must not accidentally change that."""

    artifacts = {
        "discriminator_audit_resolution": {
            "status": "accepted",
            "attempts": [{"attempt": 1, "audit": {"candidates": ["c1"]}}],
        },
    }

    permitted = _review_artifacts_for_target(
        {
            "target_id": "stage_s1",
            "source_field": "mechanism_established",
            "text": "The Directory faced stresses.",
        },
        artifacts,
    )

    assert permitted == {}


def _review_prompt() -> str:
    return open("pt/prompts/pass_central_claim_review.yaml", encoding="utf-8").read().lower()


def test_prompt_orders_constant_context_before_per_target_context():
    """Varying blocks must trail constant ones so the cached prefix survives.

    `evidence_json` and `analysis_artifacts_json` are identical across every
    target in a run and carry ~99.9% of the bytes; `target_json` and
    `claim_inventory_json` change per target. Any varying block placed ahead of
    the artifacts invalidates the provider cache for the whole payload.
    """
    prompt = open("pt/prompts/pass_central_claim_review.yaml", encoding="utf-8").read()
    positions = {
        name: prompt.index("{{ %s }}" % name)
        for name in (
            "evidence_json",
            "analysis_artifacts_json",
            "claim_inventory_json",
            "target_json",
        )
    }
    assert positions["evidence_json"] < positions["analysis_artifacts_json"]
    assert positions["analysis_artifacts_json"] < positions["claim_inventory_json"]
    assert positions["analysis_artifacts_json"] < positions["target_json"]


def test_review_contract_explicitly_rejects_loaded_historical_language():
    prompt = _review_prompt()
    assert "do not repair prose or add facts" in prompt
    assert "20+ characters" in prompt
    assert "need not repeat exact artifact wording" in prompt
    assert "`artifact_locators`" in prompt
    assert "`artifact_locator` for" not in prompt
    assert "`evidence_ids` field is a closed set" in prompt
    assert "only exact `id` strings" in prompt
    assert "never invent, normalize, abbreviate" in prompt
    assert "or infer an evidence id" in prompt
    assert "there is no arbitrary citation maximum" in prompt
    assert "at most five evidence" not in prompt


def test_review_contract_offers_every_judged_tier_and_no_derived_one():
    """The reviewer must see exactly the tiers it is allowed to return.

    `unattributed_computed_claim` is derived from whether a locator resolves,
    not judged, so offering it invites the reviewer to guess at a question the
    code answers.
    """
    prompt = _review_prompt()
    for tier in get_args(JudgedClaimSeverity):
        assert f"`{tier}`" in prompt, tier
    for tier in DERIVED_CLAIM_SEVERITIES:
        assert f"`{tier}`" not in prompt, tier
    assert "least severe tier that honestly describes the divergence" in prompt


def test_review_contract_no_longer_escalates_every_qualifier():
    """The instructions that made ordinary wording a hard failure are gone.

    The v1 contract told the judge to treat every adjective and adverb as a
    proposition needing direct support, and to mark evaluative or intensified
    language `overstated` rather than harmless style. Those two sentences are
    the direct cause of stylistic-only findings blocking acceptance, which is
    what `stylistic_gloss` exists to absorb.
    """
    prompt = _review_prompt()
    assert "every substantive verb, adjective, adverb, and causal predicate" not in prompt
    assert "do not treat evaluative, emotive, metaphorical, or intensified language as harmless style" not in prompt
    assert "an absent adjective is not by itself" in prompt


def test_review_contract_requires_one_support_entry_per_kind_of_support():
    """A claim joining an observation to a computed result records both.

    Forcing one support regime onto such a claim is what let byte-identical
    verdict prose be judged entailed in one round and overstated in the next.
    """
    prompt = _review_prompt()
    assert "two support entries, not a choice between them" in prompt
    assert "`covers`" in prompt
    assert "one `supports` entry per part" in prompt


def _inventory_prompt() -> str:
    return open("pt/prompts/pass_central_claim_inventory.yaml", encoding="utf-8").read().lower()


def test_inventory_contract_prevents_undersized_residual_spans():
    prompt = _inventory_prompt()
    assert "at least 12 characters" in prompt
    assert "never isolate a conjunction, qualifier, punctuation fragment" in prompt
    assert "entire target as one claim" in prompt


def test_inventory_contract_splits_where_the_support_regime_changes():
    """A sentence fusing an observation and a computed result is two claims.

    `claim_text` must equal `covered_text`, which forbids rewriting a
    proposition but has never forbidden splitting one: the boundary just has to
    fall on a contiguous span. Nothing previously told the inventory *where* to
    place it, so it decomposed by sentence and handed the reviewer a claim
    needing two kinds of support at once.
    """
    prompt = _inventory_prompt()
    assert "split wherever the *kind of support* a proposition would need changes" in prompt
    assert "they are separate propositions" in prompt
    assert "decomposition rule, not an evaluation" in prompt


def test_inventory_split_rule_preserves_punctuation_at_the_boundary():
    """The split must not drop the comma it splits on.

    `_require_inventory` rejects an inventory that leaves any non-whitespace
    character uncovered, so a split that discards the separating comma or the
    final period fails validation and burns a repair attempt on every
    mixed-support target. Observed on a real inventory call before the prompt
    showed where the punctuation goes.
    """
    prompt = _inventory_prompt()
    assert "keep the separating comma on the left span and the conjunction" in prompt
    assert "never drop the comma that" in prompt
    assert '"x has favorable traces,"' in prompt


def test_inventory_split_rule_yields_to_the_minimum_span_rule():
    """The split must not manufacture the fragments the minimum length forbids."""
    prompt = _inventory_prompt()
    assert "if one" in prompt and "side would be a bare fragment, leave them joined" in prompt


def test_the_observed_fused_verdict_span_is_splittable_under_the_contract():
    """The real claim behind this rule satisfies every inventory constraint.

    `verdict_h1_c1` from the 18-brumaire runs fused an observed premise with a
    computed comparison and flipped verdict between rounds. Splitting it at the
    conjunction is legal: two contiguous spans, both well over the minimum,
    jointly exhaustive.
    """
    text = (
        "The civilian-revision account has favorable planning and "
        "institutional-design traces, but comparative support is below its "
        "prior and the positive matrix does not establish a sufficiently "
        "discriminating, accepted advantage over rivals."
    )
    boundary = text.index("but ")
    first, second = text[:boundary], text[boundary:]

    assert first + second == text
    assert len(first.rstrip()) >= 12
    assert len(second) >= 12
    assert "traces" in first and "prior" in second


def test_inventory_offsets_are_derived_from_exact_model_selected_text():
    target = {
        "target_id": "stage_s1",
        "source_field": "mechanism_established",
        "text": "Exact immutable target text.",
    }
    inventory = _inventory_for(target)
    inventory.claims[0].target_end = 999

    aligned = _align_inventory_spans(inventory, target)

    assert aligned.claims[0].target_start == 0
    assert aligned.claims[0].target_end == len(target["text"])
    _require_inventory(aligned, target)


def test_llm_inventory_schema_excludes_system_derived_duplicate_fields():
    schema = json.dumps(_CentralClaimInventoryPayload.model_json_schema())

    assert "claim_text" not in schema
    assert "target_start" not in schema
    assert "target_end" not in schema


def test_review_persists_each_atomic_target_and_resumes_without_new_calls(
    monkeypatch: pytest.MonkeyPatch, tmp_path
):
    calls = []

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs
        calls.append(trace_id)
        if task == "process_tracing.central_claim_inventory":
            assert response_model is _CentralClaimInventoryPayload
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    first = run_central_claim_review(
        _extraction(), _trace(), _synthesis(), trace_id="batch", output_dir=tmp_path
    )
    assert first.status == "accepted"
    assert first.manifest is not None
    assert first.manifest.contract_version == "v6"
    assert len(calls) == 2 * len(_review_targets(_trace(), _synthesis()))
    assert all(trace_id.startswith("batch/") for trace_id in calls)
    assert (tmp_path / "central_claim_review" / "v6" / "stage_stage_1.json").is_file()

    resumed = run_central_claim_review(
        _extraction(), _trace(), _synthesis(), trace_id="batch", output_dir=tmp_path
    )
    assert resumed.status == "accepted"
    assert len(calls) == 2 * len(_review_targets(_trace(), _synthesis()))
    require_central_claim_review_integrity(
        resumed,
        _extraction(),
        _trace(),
        _synthesis(),
    )


def test_run_recomputes_status_when_the_model_contradicts_its_own_severities(
    monkeypatch: pytest.MonkeyPatch, tmp_path
):
    """Reproduces the live crash: model emits status="blocked" while every
    claim in the same response carries a non-blocking severity. The raw
    provider response is internally inconsistent — this must not crash the
    run; the assembled review's status must be recomputed from the claims,
    not trusted from the model's own summary field.
    """

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs
        target = _target_from_prompt(
            prompt,
            "## Target\n" if task == "process_tracing.central_claim_inventory" else "## Final-prose target\n",
        )
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(target)
        return response_model.model_validate(
            {
                "status": "blocked",
                "claims": [
                    {
                        "claim_id": f"claim_{target['target_id']}",
                        "target_id": target["target_id"],
                        "claim_text": target["text"],
                        "source_field": target["source_field"],
                        "severity": "stylistic_gloss",
                        "supports": [
                            {
                                "basis": "source_evidence",
                                "covers": target["text"],
                                "evidence_ids": ["e1"],
                            }
                        ],
                        "reasoning": "Wording is embellished but the claim rests on the cited source.",
                    }
                ],
                "overall_assessment": "Only a stylistic gloss, not a substantive problem.",
            }
        )

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    review = run_central_claim_review(
        _extraction(),
        _trace(),
        _synthesis(),
        trace_id="status-mismatch",
        output_dir=tmp_path,
        target_ids={"stage_stage_1"},
    )

    assert review.claims[0].severity == "stylistic_gloss"
    assert review.status == "accepted"


def test_parallel_review_preserves_target_order_and_checkpoint_semantics(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    lock = threading.Lock()
    active = 0
    peak_active = 0

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del response_model, trace_id, kwargs
        nonlocal active, peak_active
        with lock:
            active += 1
            peak_active = max(peak_active, active)
        try:
            time.sleep(0.01)
            if task == "process_tracing.central_claim_inventory":
                return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
            return _review_for(
                _target_from_prompt(prompt, "## Final-prose target\n")
            )
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    review = run_central_claim_review(
        _extraction(),
        _trace(),
        _synthesis(),
        trace_id="parallel",
        output_dir=tmp_path,
        workers=4,
    )

    expected_target_ids = [
        target["target_id"] for target in _review_targets(_trace(), _synthesis())
    ]
    assert peak_active > 1
    assert review.status == "accepted"
    assert review.manifest is not None
    assert [
        entry.target_id for entry in review.manifest.targets
    ] == expected_target_ids
    assert [claim.target_id for claim in review.claims] == expected_target_ids
    require_central_claim_review_integrity(
        review,
        _extraction(),
        _trace(),
        _synthesis(),
    )

    def unexpected_call(*args, **kwargs):
        raise AssertionError("completed parallel target should resume from checkpoint")

    monkeypatch.setattr(
        "pt.pass_central_claim_review.call_llm",
        unexpected_call,
    )
    resumed = run_central_claim_review(
        _extraction(),
        _trace(),
        _synthesis(),
        trace_id="parallel",
        output_dir=tmp_path,
        workers=4,
    )
    assert resumed == review


def test_parallel_review_rejects_invalid_worker_count() -> None:
    with pytest.raises(ValueError, match="workers must be a positive integer"):
        run_central_claim_review(
            _extraction(),
            _trace(),
            _synthesis(),
            workers=0,
        )


def test_integrity_reconstructs_legacy_v4_provider_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del trace_id, kwargs
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    current = run_central_claim_review(_extraction(), _trace(), _synthesis())
    payload = current.model_dump(mode="json")
    payload["manifest"]["contract_version"] = "v4"
    targets = {
        target["target_id"]: target
        for target in _review_targets(
            _trace(), _synthesis(), contract_version="v4"
        )
    }
    payload["claims"] = [
        claim for claim in payload["claims"] if claim["target_id"] in targets
    ]
    payload["manifest"]["targets"] = [
        entry
        for entry in payload["manifest"]["targets"]
        if entry["target_id"] in targets
    ]
    artifacts = _analysis_artifacts(
        hypothesis_space=None,
        absence=None,
        testing=None,
        bayesian=None,
        diagnostic_matrix=None,
        discriminator_audit_resolution=None,
        mechanism_trace=_trace(),
        synthesis=_synthesis(),
    )
    evidence = [item.model_dump(mode="json") for item in _extraction().evidence]
    known_evidence_ids = {item.id for item in _extraction().evidence}
    for entry in payload["manifest"]["targets"]:
        target = targets[entry["target_id"]]
        inventory = CentralClaimInventory.model_validate(entry["inventory"])
        entry["review_input_sha256"] = _batch_input_sha256(
            target,
            inventory,
            evidence,
            _review_artifacts_for_target(target, artifacts),
            known_evidence_ids,
            contract_version="v4",
        )
        for field in (
            "judgment_origin",
            "dependency_sha256",
            "source_review_sha256",
            "source_review_input_sha256",
        ):
            entry.pop(field, None)
    legacy = CentralClaimEntailmentReview.model_validate(payload)

    require_central_claim_review_integrity(
        legacy,
        _extraction(),
        _trace(),
        _synthesis(),
    )


def test_review_carries_only_hash_identical_accepted_target_dependencies(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    calls: list[str] = []

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs
        calls.append(trace_id)
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    prior = run_central_claim_review(
        _extraction(),
        _trace(),
        _synthesis(),
        trace_id="prior",
        output_dir=tmp_path / "prior",
    )
    baseline_calls = len(calls)
    calls.clear()
    changed_trace = _trace().model_copy(deep=True)
    changed_trace.edges[0].reasoning = (
        "The source records the ordering while leaving causation unresolved."
    )

    baseline = CentralClaimReviewBaseline(
        review=prior,
        extraction=_extraction(),
        mechanism_trace=_trace(),
        synthesis=_synthesis(),
    )
    current = run_central_claim_review(
        _extraction(),
        changed_trace,
        _synthesis(),
        trace_id="current",
        output_dir=tmp_path / "current",
        carry_forward=baseline,
    )

    assert baseline_calls == 2 * len(_review_targets(_trace(), _synthesis()))
    assert calls == [
        "current/edge_edge_1/inventory",
        "current/edge_edge_1/review",
    ]
    assert current.manifest is not None
    origins = {
        entry.target_id: entry.judgment_origin
        for entry in current.manifest.targets
    }
    assert origins["edge_edge_1"] == "fresh"
    assert all(
        origin == "carried_forward"
        for target_id, origin in origins.items()
        if target_id != "edge_edge_1"
    )
    require_central_claim_review_integrity(
        current,
        _extraction(),
        changed_trace,
        _synthesis(),
    )
    calls.clear()
    resumed = run_central_claim_review(
        _extraction(),
        changed_trace,
        _synthesis(),
        trace_id="current",
        output_dir=tmp_path / "current",
        carry_forward=baseline,
    )
    assert calls == []
    assert resumed.manifest is not None
    assert {
        entry.target_id: entry.judgment_origin
        for entry in resumed.manifest.targets
    } == origins


def test_re_review_rejects_fresh_judgment_on_unchanged_entailed_target(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """Plan 051: re-judging text that passed and was not touched must fail loudly."""

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs, trace_id
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    prior = run_central_claim_review(
        _extraction(), _trace(), _synthesis(), output_dir=tmp_path / "prior"
    )
    changed_trace = _trace().model_copy(deep=True)
    changed_trace.edges[0].reasoning = (
        "The source records the ordering while leaving causation unresolved."
    )
    # A round that re-reviews without carry-forward (the 2026-08-18..20 Brumaire
    # shape) leaves fresh judgments on every target, including untouched ones.
    run_central_claim_review(
        _extraction(), changed_trace, _synthesis(), output_dir=tmp_path / "round"
    )

    with pytest.raises(ValueError, match="must be carried forward") as raised:
        run_central_claim_review(
            _extraction(),
            changed_trace,
            _synthesis(),
            output_dir=tmp_path / "round",
            carry_forward=CentralClaimReviewBaseline(
                review=prior,
                extraction=_extraction(),
                mechanism_trace=_trace(),
                synthesis=_synthesis(),
            ),
        )
    untouched = sorted(
        target["target_id"]
        for target in _review_targets(_trace(), _synthesis())
        if target["target_id"] != "edge_edge_1"
    )
    assert untouched
    assert str(raised.value).endswith(", ".join(untouched))


def test_review_does_not_carry_targets_when_frozen_evidence_changes(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    calls: list[str] = []

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs
        calls.append(trace_id)
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    prior = run_central_claim_review(
        _extraction(), _trace(), _synthesis(), output_dir=tmp_path / "prior"
    )
    calls.clear()
    changed_extraction = _extraction().model_copy(deep=True)
    changed_extraction.evidence[0].source_text = "A materially changed source span."

    current = run_central_claim_review(
        changed_extraction,
        _trace(),
        _synthesis(),
        trace_id="changed-evidence",
        output_dir=tmp_path / "current",
        carry_forward=CentralClaimReviewBaseline(
            review=prior,
            extraction=_extraction(),
            mechanism_trace=_trace(),
            synthesis=_synthesis(),
        ),
    )

    assert len(calls) == 2 * len(_review_targets(_trace(), _synthesis()))
    assert current.manifest is not None
    assert all(
        entry.judgment_origin == "fresh" for entry in current.manifest.targets
    )


def test_conflicting_applicable_review_vetoes_older_accepted_carry_forward(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    calls: list[str] = []

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs
        calls.append(trace_id)
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    prior = run_central_claim_review(
        _extraction(), _trace(), _synthesis(), output_dir=tmp_path / "prior"
    )
    payload = prior.model_dump(mode="json")
    for claim in payload["claims"]:
        if claim["target_id"] == "edge_edge_1":
            claim["severity"] = "substantive_overstatement"
            claim["reasoning"] = (
                "A later applicable reviewer found this exact proposition overstated."
            )
    payload["status"] = "blocked"
    conflict_review = CentralClaimEntailmentReview.model_validate(payload)
    accepted_baseline = CentralClaimReviewBaseline(
        review=prior,
        extraction=_extraction(),
        mechanism_trace=_trace(),
        synthesis=_synthesis(),
    )
    conflict_baseline = CentralClaimReviewBaseline(
        review=conflict_review,
        extraction=_extraction(),
        mechanism_trace=_trace(),
        synthesis=_synthesis(),
    )
    calls.clear()

    current = run_central_claim_review(
        _extraction(),
        _trace(),
        _synthesis(),
        trace_id="conflict",
        output_dir=tmp_path / "current",
        carry_forward=accepted_baseline,
        conflicting_reviews=(conflict_baseline,),
    )

    assert calls == [
        "conflict/edge_edge_1/inventory",
        "conflict/edge_edge_1/review",
    ]
    assert current.manifest is not None
    origins = {
        entry.target_id: entry.judgment_origin
        for entry in current.manifest.targets
    }
    assert origins["edge_edge_1"] == "fresh"
    assert all(
        origin == "carried_forward"
        for target_id, origin in origins.items()
        if target_id != "edge_edge_1"
    )


def test_large_target_resumes_from_completed_claim_batch(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    review_calls: list[str] = []
    fail_second_batch = True

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        nonlocal fail_second_batch
        del kwargs
        target = _target_from_prompt(
            prompt,
            "## Target\n"
            if task == "process_tracing.central_claim_inventory"
            else "## Final-prose target\n",
        )
        midpoint = len(target["text"]) // 2
        if task == "process_tracing.central_claim_inventory":
            return response_model.model_validate(
                {
                    "claims": [
                        {
                            "claim_id": f"{target['target_id']}_a",
                            "target_id": target["target_id"],
                            "source_field": target["source_field"],
                            "covered_text": target["text"][:midpoint],
                        },
                        {
                            "claim_id": f"{target['target_id']}_b",
                            "target_id": target["target_id"],
                            "source_field": target["source_field"],
                            "covered_text": target["text"][midpoint:],
                        },
                    ]
                }
            )
        review_calls.append(trace_id)
        if fail_second_batch and trace_id.endswith("review-002"):
            raise RuntimeError("provider failed on second claim batch")
        inventory = json.loads(
            prompt.split("## Required atomic-claim inventory\n", 1)[1].split(
                "\n\n##", 1
            )[0]
        )
        return response_model.model_validate(
            {
                "status": "blocked",
                "claims": [
                    {
                        "claim_id": claim["claim_id"],
                        "target_id": target["target_id"],
                        "claim_text": claim["covered_text"],
                        "source_field": target["source_field"],
                        "disposition": "unsupported",
                        "support_basis": "pipeline_artifact",
                        "artifact_refs": [],
                        "artifact_locators": [],
                        "reasoning": "This test judgment intentionally lacks support.",
                    }
                    for claim in inventory["claims"]
                ],
                "overall_assessment": "The test claim is unsupported.",
            }
        )

    monkeypatch.setattr(
        "pt.pass_central_claim_review.CENTRAL_CLAIM_REVIEW_BATCH_SIZE", 1
    )
    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    with pytest.raises(RuntimeError, match="second claim batch"):
        run_central_claim_review(
            _extraction(),
            _trace(),
            _synthesis(),
            trace_id="split",
            output_dir=tmp_path,
            target_ids={"comparative"},
        )

    batch_one = (
        tmp_path
        / "central_claim_review"
        / "v6"
        / "batches"
        / "comparative"
        / "001.json"
    )
    assert batch_one.is_file()
    fail_second_batch = False
    resumed = run_central_claim_review(
        _extraction(),
        _trace(),
        _synthesis(),
        trace_id="split",
        output_dir=tmp_path,
        target_ids={"comparative"},
    )

    assert resumed.status == "blocked"
    assert len(resumed.claims) == 2
    assert review_calls == [
        "split/comparative/review-001",
        "split/comparative/review-002",
        "split/comparative/review-002",
    ]


def test_manifest_rejects_incomplete_accepted_review(monkeypatch: pytest.MonkeyPatch):
    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del response_model, trace_id, kwargs
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    review = run_central_claim_review(_extraction(), _trace(), _synthesis())
    review.claims = review.claims[:1]
    with pytest.raises(ValueError, match="does not cover every final-prose target"):
        require_central_claim_review_integrity(
            review,
            _extraction(),
            _trace(),
            _synthesis(),
        )


def test_review_rejects_stale_persisted_target_input(monkeypatch: pytest.MonkeyPatch, tmp_path):
    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del response_model, trace_id, kwargs
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    run_central_claim_review(_extraction(), _trace(), _synthesis(), output_dir=tmp_path)
    persisted = tmp_path / "central_claim_review" / "v6" / "stage_stage_1.json"
    payload = json.loads(persisted.read_text())
    payload["input_sha256"] = "0" * 64
    persisted.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="does not match current input"):
        run_central_claim_review(_extraction(), _trace(), _synthesis(), output_dir=tmp_path)


def test_review_cache_key_changes_when_prompt_contract_changes(monkeypatch: pytest.MonkeyPatch, tmp_path):
    calls = []

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del response_model, kwargs
        calls.append(trace_id)
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    run_central_claim_review(_extraction(), _trace(), _synthesis(), output_dir=tmp_path, target_ids={"stage_stage_1"})
    monkeypatch.setattr("pt.pass_central_claim_review.PROMPTS_DIR", tmp_path)
    (tmp_path / "pass_central_claim_review.yaml").write_text("changed", encoding="utf-8")
    (tmp_path / "pass_central_claim_inventory.yaml").write_text("unchanged", encoding="utf-8")
    with pytest.raises(ValueError, match="does not match current input"):
        run_central_claim_review(_extraction(), _trace(), _synthesis(), output_dir=tmp_path, target_ids={"stage_stage_1"})


def test_review_rejects_duplicate_atomic_claims_for_one_target(monkeypatch: pytest.MonkeyPatch):
    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del response_model, trace_id, kwargs
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        target = _target_from_prompt(prompt, "## Final-prose target\n")
        claim = {"claim_id": "claim_a", "target_id": target["target_id"], "claim_text": target["text"], "source_field": target["source_field"], "disposition": "entailed", "support_basis": "source_evidence", "evidence_ids": ["e1"], "reasoning": "The source directly supports this narrow proposition."}
        duplicate = {**claim, "claim_id": "claim_b"}
        return CentralClaimEntailmentReview.model_validate(
            {"status": "accepted", "claims": [claim, duplicate], "overall_assessment": "Both claims appear entailed by the cited evidence."}
        )

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    with pytest.raises(ValueError, match="duplicates an atomic claim"):
        run_central_claim_review(_extraction(), _trace(), _synthesis())


def test_aggregate_review_scopes_claim_ids_to_their_targets():
    shared = {
        "claim_id": "claim_1",
        "claim_text": "The source directly records this bounded proposition.",
        "source_field": "mechanism_established",
        "disposition": "entailed",
        "support_basis": "source_evidence",
        "evidence_ids": ["e1"],
        "reasoning": "The cited source observation directly supports the proposition.",
    }
    review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "accepted",
            "claims": [
                {**shared, "target_id": "stage_s1"},
                {**shared, "target_id": "stage_s2"},
            ],
            "overall_assessment": "Both target-scoped claims are independently supported.",
        }
    )

    assert len(review.claims) == 2


def test_aggregate_review_rejects_duplicate_claim_id_within_one_target():
    claim = {
        "claim_id": "claim_1",
        "target_id": "stage_s1",
        "claim_text": "The source directly records this bounded proposition.",
        "source_field": "mechanism_established",
        "disposition": "entailed",
        "support_basis": "source_evidence",
        "evidence_ids": ["e1"],
        "reasoning": "The cited source observation directly supports the proposition.",
    }
    with pytest.raises(ValueError, match="duplicates target-scoped claim IDs"):
        CentralClaimEntailmentReview.model_validate(
            {
                "status": "accepted",
                "claims": [claim, claim],
                "overall_assessment": "The repeated target-scoped claim is invalid.",
            }
        )


def test_review_rejects_invalid_retry_override():
    with pytest.raises(ValueError, match="num_retries"):
        run_central_claim_review(_extraction(), _trace(), _synthesis(), num_retries=-1)


def test_review_passes_retry_override_to_inventory_and_judgment(monkeypatch: pytest.MonkeyPatch):
    observed: list[tuple[str, int | None]] = []

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del response_model, trace_id
        observed.append((task, kwargs.get("num_retries")))
        if task == "process_tracing.central_claim_inventory":
            return _inventory_for(_target_from_prompt(prompt, "## Target\n"))
        return _review_for(_target_from_prompt(prompt, "## Final-prose target\n"))

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)
    run_central_claim_review(
        _extraction(),
        _trace(),
        _synthesis(),
        target_ids={"stage_stage_1"},
        num_retries=1,
    )
    assert observed == [
        ("process_tracing.central_claim_inventory", 1),
        ("process_tracing.central_claim_review", 1),
    ]


def test_inventory_domain_repair_preserves_invalid_candidate(
    monkeypatch: pytest.MonkeyPatch, tmp_path
):
    inventory_traces: list[str] = []

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        del kwargs
        target = _target_from_prompt(
            prompt,
            "## Target\n"
            if task == "process_tracing.central_claim_inventory"
            else "## Final-prose target\n",
        )
        if task == "process_tracing.central_claim_inventory":
            inventory_traces.append(trace_id)
            if len(inventory_traces) == 1:
                return response_model.model_validate(
                    {
                        "claims": [
                            {
                                "claim_id": "claim_stage_stage_1",
                                "target_id": "stage_stage_1",
                                "source_field": "mechanism_established",
                                "covered_text": "The source records",
                            }
                        ]
                    }
                )
            assert "Previous schema-valid inventory" in prompt
            return _inventory_for(target)
        return _review_for(target)

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", fake_call)

    review = run_central_claim_review(
        _extraction(),
        _trace(),
        _synthesis(),
        target_ids={"stage_stage_1"},
        trace_id="inventory-repair",
        output_dir=tmp_path,
    )

    assert review.status == "accepted"
    assert inventory_traces == [
        "inventory-repair/stage_stage_1/inventory",
        "inventory-repair/stage_stage_1/inventory-validation-repair1",
    ]
    validation_artifact = (
        tmp_path
        / "central_claim_review"
        / "v6"
        / "inventories"
        / "stage_stage_1.validation_attempt_01.json"
    )
    payload = json.loads(validation_artifact.read_text())
    assert payload["candidate"]["claims"][0]["covered_text"] == "The source records"
    assert payload["status"] == "domain_validation_failed"


def test_review_accepts_pipeline_artifact_support_without_evidence_ids():
    review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "accepted",
            "claims": [
                {
                    "claim_id": "claim_bayesian",
                    "target_id": "verdict_h1",
                    "claim_text": "The final posterior remains below the stated prior.",
                    "source_field": "verdict_reasoning",
                    "disposition": "entailed",
                    "support_basis": "pipeline_artifact",
                    "artifact_refs": ["bayesian"],
                    "artifact_locators": [{"artifact_ref": "bayesian", "json_pointer": "/posteriors/0"}],
                    "reasoning": "The supplied Bayesian result records the prior and posterior values.",
                }
            ],
            "overall_assessment": "The numerical statement matches the supplied Bayesian result.",
        }
    )
    assert review.claims[0].artifact_refs == ["bayesian"]


def test_review_accepts_pipeline_artifact_support_with_upstream_evidence_ids():
    review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "accepted",
            "claims": [
                {
                    "claim_id": "claim_bayesian_with_input",
                    "target_id": "verdict_h1",
                    "claim_text": "The final posterior remains below the stated prior.",
                    "source_field": "verdict_reasoning",
                    "disposition": "entailed",
                    "support_basis": "pipeline_artifact",
                    "evidence_ids": ["e1"],
                    "artifact_refs": ["bayesian"],
                    "artifact_locators": [{"artifact_ref": "bayesian", "json_pointer": "/posteriors/0"}],
                    "reasoning": "The Bayesian result records the statistic and e1 is an input observation.",
                }
            ],
            "overall_assessment": "The numerical statement matches the supplied Bayesian result.",
        }
    )
    assert review.claims[0].evidence_ids == ["e1"]


def test_review_rejects_circular_synthesis_support_for_a_verdict():
    review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "accepted",
            "claims": [
                {
                    "claim_id": "claim_circular",
                    "target_id": "verdict_h1",
                    "claim_text": "The final posterior remains below the stated prior.",
                    "source_field": "verdict_reasoning",
                    "disposition": "entailed",
                    "support_basis": "pipeline_artifact",
                    "artifact_refs": ["synthesis"],
                    "artifact_locators": [{"artifact_ref": "synthesis", "json_pointer": "/verdicts/0"}],
                    "reasoning": "The conclusion appears in the synthesis verdict itself.",
                }
            ],
            "overall_assessment": "The verdict is accepted by reference to its own prose.",
        }
    )
    with pytest.raises(ValueError, match="own support"):
        _require_target_claims(
            review,
            {
                "target_id": "verdict_h1",
                "source_field": "verdict_reasoning",
                "text": "The final posterior remains below the stated prior.",
            },
        )


def test_review_rejects_nonresolving_pipeline_artifact_locator():
    review = CentralClaimEntailmentReview.model_validate(
        {"status": "accepted", "claims": [{"claim_id": "claim_pointer", "target_id": "verdict_h1", "claim_text": "The final posterior remains below the stated prior.", "source_field": "verdict_reasoning", "disposition": "entailed", "support_basis": "pipeline_artifact", "artifact_refs": ["bayesian"], "artifact_locators": [{"artifact_ref": "bayesian", "json_pointer": "/missing"}], "reasoning": "The stated pointer should resolve in the supplied Bayesian artifact."}], "overall_assessment": "The numerical statement matches the supplied Bayesian result."}
    )
    with pytest.raises(ValueError, match="does not resolve"):
        _require_target_claims(review, {"target_id": "verdict_h1", "source_field": "verdict_reasoning", "text": "x"}, {"bayesian": {}})


def test_nonresolving_locator_reports_exact_same_field_candidates():
    review = CentralClaimEntailmentReview.model_validate(
        {"status": "accepted", "claims": [{"claim_id": "claim_pointer", "target_id": "verdict_h1", "claim_text": "The source-silence probability is low under h1.", "source_field": "verdict_reasoning", "disposition": "entailed", "support_basis": "pipeline_artifact", "artifact_refs": ["absence"], "artifact_locators": [{"artifact_ref": "absence", "json_pointer": "/source_silence_likelihoods/0/source_silence_probability"}], "reasoning": "The accepted source-silence vector supplies the exact probability."}], "overall_assessment": "The numerical statement follows from the accepted absence artifact."}
    )
    artifacts = {
        "absence": {
            "source_silence_likelihoods": [
                {
                    "hypothesis_likelihoods": [
                        {"source_silence_probability": 0.03}
                    ]
                }
            ]
        }
    }

    with pytest.raises(ValueError) as exc_info:
        _require_target_claims(
            review,
            {"target_id": "verdict_h1", "source_field": "verdict_reasoning", "text": "x"},
            artifacts,
        )

    assert (
        "/source_silence_likelihoods/0/hypothesis_likelihoods/0/"
        "source_silence_probability"
    ) in str(exc_info.value)


def test_locator_canonicalization_removes_only_unambiguous_extra_wrapper():
    review = CentralClaimEntailmentReview.model_validate(
        {"status": "accepted", "claims": [{"claim_id": "claim_pointer", "target_id": "verdict_h1", "claim_text": "The source-silence finding was accepted.", "source_field": "verdict_reasoning", "disposition": "entailed", "support_basis": "pipeline_artifact", "artifact_refs": ["absence"], "artifact_locators": [{"artifact_ref": "absence", "json_pointer": "/evaluations/source_silence_audit_resolution/judgments/0/accepted"}], "reasoning": "The independent audit accepted the exact source-silence finding."}], "overall_assessment": "The acceptance statement follows from the audit artifact."}
    )
    artifacts = {
        "absence": {
            "source_silence_audit_resolution": {
                "judgments": [{"accepted": True}]
            }
        }
    }

    repaired = _canonicalize_artifact_locators(review, artifacts)

    assert repaired.claims[0].artifact_locators[0].json_pointer == (
        "/source_silence_audit_resolution/judgments/0/accepted"
    )
    _require_target_claims(
        repaired,
        {"target_id": "verdict_h1", "source_field": "verdict_reasoning", "text": "x"},
        artifacts,
    )


def test_locator_canonicalization_strips_artifact_name_prefix_on_top_level_field():
    """Replays the Plan 049 CIA canary failure: an empty top-level list cited
    as /absence/source_silence_likelihoods (and a diagnostic-matrix field
    written the same way) must resolve after stripping the artifact name."""

    review = CentralClaimEntailmentReview.model_validate(
        {"status": "accepted", "claims": [{"claim_id": "verdict_h7_c3", "target_id": "verdict_h7", "claim_text": "No source-silence finding entered the update.", "source_field": "verdict_reasoning", "disposition": "entailed", "support_basis": "pipeline_artifact", "artifact_refs": ["absence", "diagnostic_matrix"], "artifact_locators": [{"artifact_ref": "absence", "json_pointer": "/absence/source_silence_likelihoods"}, {"artifact_ref": "diagnostic_matrix", "json_pointer": "/diagnostic_matrix/rival_pair_diagnostics/0/discriminators"}], "reasoning": "The absence artifact records no source-silence candidates."}], "overall_assessment": "The statement follows from the absence artifact."}
    )
    artifacts = {
        "absence": {"evaluations": [], "source_silence_likelihoods": []},
        "diagnostic_matrix": {"rival_pair_diagnostics": [{"discriminators": []}]},
    }

    repaired = _canonicalize_artifact_locators(review, artifacts)

    assert [item.json_pointer for item in repaired.claims[0].artifact_locators] == [
        "/source_silence_likelihoods",
        "/rival_pair_diagnostics/0/discriminators",
    ]
    _require_target_claims(
        repaired,
        {"target_id": "verdict_h7", "source_field": "verdict_reasoning", "text": "x"},
        artifacts,
    )


def test_locator_canonicalization_keeps_prefix_when_stripped_path_does_not_resolve():
    review = CentralClaimEntailmentReview.model_validate(
        {"status": "accepted", "claims": [{"claim_id": "c1", "target_id": "verdict_h1", "claim_text": "A field that does not exist.", "source_field": "verdict_reasoning", "disposition": "entailed", "support_basis": "pipeline_artifact", "artifact_refs": ["absence"], "artifact_locators": [{"artifact_ref": "absence", "json_pointer": "/absence/no_such_field"}], "reasoning": "Invented pointer."}], "overall_assessment": "Invented pointer must still fail."}
    )
    artifacts = {"absence": {"source_silence_likelihoods": []}}

    repaired = _canonicalize_artifact_locators(review, artifacts)

    with pytest.raises(ValueError, match="does not resolve"):
        _require_target_claims(
            repaired,
            {"target_id": "verdict_h1", "source_field": "verdict_reasoning", "text": "x"},
            artifacts,
        )


def test_locator_canonicalization_corrects_terminal_one_based_list_index():
    review = CentralClaimEntailmentReview.model_validate(
        {"status": "accepted", "claims": [{"claim_id": "claim_pointer", "target_id": "comparative", "claim_text": "The appended source-silence row is not ordinary positive evidence.", "source_field": "comparative_analysis", "disposition": "entailed", "support_basis": "pipeline_artifact", "artifact_refs": ["absence"], "artifact_locators": [{"artifact_ref": "absence", "json_pointer": "/absence_adjusted_testing/evidence_likelihoods/2/evidence_id"}], "reasoning": "The final adjusted-testing row is the separately audited source-silence item."}], "overall_assessment": "The distinction follows from the adjusted testing artifact."}
    )
    artifacts = {
        "absence": {
            "absence_adjusted_testing": {
                "evidence_likelihoods": [
                    {"evidence_id": "ordinary_evidence"},
                    {"evidence_id": "source_silence:absence_h1"},
                ]
            }
        }
    }

    repaired = _canonicalize_artifact_locators(review, artifacts)

    assert repaired.claims[0].artifact_locators[0].json_pointer == (
        "/absence_adjusted_testing/evidence_likelihoods/1/evidence_id"
    )
    _require_target_claims(
        repaired,
        {"target_id": "comparative", "source_field": "comparative_analysis", "text": "x"},
        artifacts,
    )


def test_locator_canonicalization_cites_object_for_missing_reasoning_field():
    review = CentralClaimEntailmentReview.model_validate(
        {"status": "accepted", "claims": [{"claim_id": "claim_pointer", "target_id": "comparative", "claim_text": "The item is a source-silence finding.", "source_field": "comparative_analysis", "disposition": "entailed", "support_basis": "pipeline_artifact", "artifact_refs": ["absence"], "artifact_locators": [{"artifact_ref": "absence", "json_pointer": "/source_silence_likelihoods/0/reasoning"}], "reasoning": "The source-silence object contains the typed finding and its nested rationale."}], "overall_assessment": "The classification follows from the source-silence object."}
    )
    artifacts = {
        "absence": {
            "source_silence_likelihoods": [
                {"missingness_state": "observed_silence", "source_opportunities": []}
            ]
        }
    }

    repaired = _canonicalize_artifact_locators(review, artifacts)

    assert repaired.claims[0].artifact_locators[0].json_pointer == (
        "/source_silence_likelihoods/0"
    )
    _require_target_claims(
        repaired,
        {"target_id": "comparative", "source_field": "comparative_analysis", "text": "x"},
        artifacts,
    )


def test_locator_canonicalization_corrects_unique_artifact_reference():
    review = CentralClaimEntailmentReview.model_validate(
        {"status": "accepted", "claims": [{"claim_id": "claim_pointer", "target_id": "narrative_1", "claim_text": "Without the source-silence finding, h3 has posterior 0.598.", "source_field": "analytical_narrative", "disposition": "entailed", "support_basis": "pipeline_artifact", "artifact_refs": ["hypothesis_space"], "artifact_locators": [{"artifact_ref": "hypothesis_space", "json_pointer": "/no_absence_bayesian/posteriors/2/final_posterior"}], "reasoning": "The no-absence posterior supplies the rounded value."}], "overall_assessment": "The value follows from the no-absence Bayesian result."}
    )
    artifacts = {
        "hypothesis_space": {"hypotheses": []},
        "absence": {
            "no_absence_bayesian": {
                "posteriors": [{}, {}, {"final_posterior": 0.597572}]
            }
        },
    }

    repaired = _canonicalize_artifact_locators(review, artifacts)

    assert repaired.claims[0].artifact_refs == ["absence"]
    assert repaired.claims[0].artifact_locators[0].artifact_ref == "absence"
    _require_target_claims(
        repaired,
        {"target_id": "narrative_1", "source_field": "analytical_narrative", "text": "x"},
        artifacts,
    )


def test_review_requires_exact_inventory_coverage_without_rewriting():
    target = {
        "target_id": "verdict_h1",
        "source_field": "verdict_reasoning",
        "text": "The corpus records an action and the posterior changes.",
    }
    inventory = CentralClaimInventory.model_validate(
        {
            "claims": [
                {
                    "claim_id": "historical",
                    "target_id": "verdict_h1",
                    "claim_text": target["text"][:28],
                    "source_field": "verdict_reasoning",
                    "target_start": 0,
                    "target_end": 28,
                    "covered_text": target["text"][:28],
                },
                {
                    "claim_id": "numerical",
                    "target_id": "verdict_h1",
                    "claim_text": target["text"][28:],
                    "source_field": "verdict_reasoning",
                    "target_start": 28,
                    "target_end": len(target["text"]),
                    "covered_text": target["text"][28:],
                },
            ]
        }
    )
    review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "accepted",
            "claims": [
                {
                    "claim_id": "historical",
                    "target_id": "verdict_h1",
                    "claim_text": target["text"][:28],
                    "source_field": "verdict_reasoning",
                    "disposition": "entailed",
                    "support_basis": "source_evidence",
                    "evidence_ids": ["e1"],
                    "reasoning": "The accepted evidence directly records the action.",
                }
            ],
            "overall_assessment": "The single reviewed claim is source-supported.",
        }
    )
    with pytest.raises(ValueError, match="every inventory claim exactly once"):
        _require_target_claims(review, target, inventory=inventory)


def test_inventory_rejects_uncovered_target_text():
    target = {
        "target_id": "stage_1",
        "source_field": "mechanism_established",
        "text": "The order was violated and factionalized.",
    }
    inventory = CentralClaimInventory.model_validate(
        {"claims": [{"claim_id": "one", "target_id": "stage_1", "claim_text": target["text"][:22], "source_field": "mechanism_established", "target_start": 0, "target_end": 22, "covered_text": target["text"][:22]}]}
    )
    with pytest.raises(ValueError, match="leaves target text uncovered"):
        _require_inventory(inventory, target)


def test_inventory_rejects_claim_text_that_substitutes_for_covered_final_prose():
    target = {
        "target_id": "stage_1",
        "source_field": "mechanism_established",
        "text": "The order was violated.",
    }
    with pytest.raises(ValueError, match="claim_text must exactly equal covered_text"):
        CentralClaimInventory.model_validate(
            {"claims": [{"claim_id": "one", "target_id": "stage_1", "claim_text": "A foreign invasion occurred.", "source_field": "mechanism_established", "target_start": 0, "target_end": len(target["text"]), "covered_text": target["text"]}]}
        )


def test_review_restores_inventory_owned_claim_text_after_provider_normalization():
    target = {
        "target_id": "stage_1",
        "source_field": "mechanism_established",
        "text": "Talleyrand secured Barras\u2019s resignation.",
    }
    inventory = CentralClaimInventory.model_validate(
        {
            "claims": [
                {
                    "claim_id": "claim_stage_1",
                    "target_id": "stage_1",
                    "claim_text": target["text"],
                    "source_field": "mechanism_established",
                    "target_start": 0,
                    "target_end": len(target["text"]),
                    "covered_text": target["text"],
                }
            ]
        }
    )
    review = _review_for(target)
    review.claims[0].claim_text = "Talleyrand secured Barras\u0019s resignation."

    restored = _restore_inventory_claim_identity(review, inventory)

    assert restored.claims[0].claim_text == target["text"]


def test_inventory_alignment_allows_and_reports_punctuation_only_gaps(caplog):
    target = {
        "target_id": "edge_e10",
        "source_field": "mechanism_unresolved",
        "text": "Resistance occurred, though rival hypotheses differ.",
    }
    inventory = CentralClaimInventory.model_validate(
        {
            "claims": [
                {
                    "claim_id": "edge_e10_c1",
                    "target_id": "edge_e10",
                    "claim_text": "Resistance occurred",
                    "source_field": "mechanism_unresolved",
                    "target_start": 0,
                    "target_end": 18,
                    "covered_text": "Resistance occurred",
                },
                {
                    "claim_id": "edge_e10_c2",
                    "target_id": "edge_e10",
                    "claim_text": " though rival hypotheses differ.",
                    "source_field": "mechanism_unresolved",
                    "target_start": 0,
                    "target_end": 49,
                    "covered_text": " though rival hypotheses differ.",
                },
            ]
        }
    )

    aligned = _align_inventory_spans(inventory, target)

    assert [item.target_start for item in aligned.claims] == [0, 20]
    assert "PUNCTUATION_GAP_RESTORED" in caplog.text


def test_synthesis_review_receives_testing_and_discriminator_artifacts():
    artifacts = _review_artifacts_for_target(
        {"target_id": "verdict_h1", "source_field": "verdict_reasoning", "text": "x"},
        {"testing": {"rows": []}, "discriminator_audit_resolution": {"accepted": True}, "synthesis": {"ignore": True}},
    )
    assert artifacts == {
        "testing": {"rows": []},
        "discriminator_audit_resolution": {"accepted": True},
    }


def test_review_rejects_unknown_evidence_ids():
    review = _review_for(
        {"target_id": "stage_1", "source_field": "mechanism_established", "text": "The source records a legal move."}
    )
    review.claims[0].supports[0].evidence_ids = ["invented"]
    with pytest.raises(ValueError, match="unknown evidence IDs"):
        _require_target_claims(
            review,
            {"target_id": "stage_1", "source_field": "mechanism_established", "text": "The source records a legal move."},
            known_evidence_ids={"e1"},
        )


def test_review_response_schema_rejects_unknown_evidence_ids_before_semantic_validation():
    response_model = _response_model_for_target(
        {
            "target_id": "stage_stage_1",
            "source_field": "mechanism_established",
            "text": "The source records a legal move.",
        },
        known_evidence_ids={"e1", "e2"},
    )
    response = _review_for(
        {
            "target_id": "stage_stage_1",
            "source_field": "mechanism_established",
            "text": "The source records a legal move.",
        }
    ).model_dump(mode="json")
    response["claims"][0]["supports"][0]["evidence_ids"] = ["invented"]
    with pytest.raises(ValueError, match="Input should be 'e1' or 'e2'"):
        response_model.model_validate(response)


def test_synthesis_target_schema_excludes_synthesis_self_support():
    schema = _response_model_for_target(
        {"target_id": "verdict_h1", "source_field": "verdict_reasoning", "text": "x"}
    ).model_json_schema()
    support_schema = schema["$defs"]["CentralClaimSupportForSynthesis"]
    assert "synthesis" not in support_schema["properties"]["artifact_refs"]["items"]["enum"]
    assert {"testing", "discriminator_audit_resolution"} <= set(
        support_schema["properties"]["artifact_refs"]["items"]["enum"]
    )
    assert "uniqueItems" not in support_schema["properties"]["artifact_refs"]


def test_bound_target_schema_uses_only_codex_supported_array_keywords():
    schema = _response_model_for_target(
        {
            "target_id": "stage_stage_1",
            "source_field": "mechanism_established",
            "text": "x",
        },
        known_evidence_ids={"e1", "e2"},
    ).model_json_schema()

    def assert_no_unique_items(value):
        if isinstance(value, dict):
            assert "uniqueItems" not in value
            for child in value.values():
                assert_no_unique_items(child)
        elif isinstance(value, list):
            for child in value:
                assert_no_unique_items(child)

    assert_no_unique_items(schema)


def test_mechanism_target_schema_allows_only_source_evidence():
    schema = _response_model_for_target(
        {"target_id": "stage_stage_1", "source_field": "mechanism_established", "text": "x"}
    ).model_json_schema()
    support_schema = schema["$defs"]["CentralClaimSupportForMechanism"]
    assert support_schema["properties"]["basis"]["const"] == "source_evidence"
    assert support_schema["properties"]["artifact_refs"]["maxItems"] == 0
