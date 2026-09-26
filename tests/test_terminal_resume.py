"""Provider-free tests for terminal central-claim resume inspection."""

import json
from contextlib import nullcontext
from types import SimpleNamespace

from pt.pass_central_claim_review import (
    CentralClaimResumePlan,
    _inventory_input_sha256,
    _review_targets,
    _write_completed_inventory,
    inspect_central_claim_review_resume,
)
from pt.schemas import (
    CentralClaimInventory,
    Evidence,
    ExtractionResult,
    HypothesisVerdict,
    MechanismEdgeAssessment,
    MechanismStage,
    MechanismTraceResult,
    SynthesisResult,
)


def _extraction() -> ExtractionResult:
    return ExtractionResult(
        evidence=[
            Evidence(
                id="e1",
                description="A legal move occurred.",
                source_text="The source records the legal move.",
                source_id="s1",
            )
        ],
        actors=[],
        events=[],
        causal_edges=[],
        summary="One source-bounded observation is available.",
    )


def _trace() -> MechanismTraceResult:
    return MechanismTraceResult(
        stages=[
            MechanismStage(
                stage_id="s1",
                sequence_index=1,
                label="Observed move",
                description="The source records a legal move.",
                approximate_date="1799",
                stage_type="initiation",
                status="observed",
                evidence_ids=["e1"],
                prediction_ids=[],
                hypothesis_ids=["h1"],
            ),
            MechanismStage(
                stage_id="s2",
                sequence_index=2,
                label="Observed result",
                description="The source records a resulting decree.",
                approximate_date="1799",
                stage_type="outcome",
                status="observed",
                evidence_ids=["e1"],
                prediction_ids=[],
                hypothesis_ids=["h1"],
            ),
        ],
        edges=[
            MechanismEdgeAssessment(
                edge_id="e1",
                source_stage_id="s1",
                target_stage_id="s2",
                relationship="preceded the recorded decree",
                status="observed_sequence",
                evidence_ids=["e1"],
                hypothesis_ids=["h1"],
                reasoning="The source establishes sequence, not causation.",
            )
        ],
        established_summary="The source records a legal move.",
        unresolved_summary="The cause is unresolved.",
    )


def _synthesis() -> SynthesisResult:
    return SynthesisResult(
        verdicts=[
            HypothesisVerdict(
                hypothesis_id="h1",
                status="indeterminate",
                key_evidence_for=["e1"],
                key_evidence_against=[],
                reasoning="The evidence leaves h1 indeterminate.",
                steelman="A defender can cite the legal move.",
            )
        ],
        comparative_analysis="The accepted corpus does not distinguish the rivals.",
        analytical_narrative="The source records sequence without proving causation.",
        rank_stability="not_assessed",
        limitations=["Only a narrow corpus is available."],
        suggested_further_tests=["Find a contemporaneous operational record."],
    )


def _inventory(target: dict[str, str]) -> CentralClaimInventory:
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


def test_preflight_renders_only_exact_next_calls_without_calling_llm(tmp_path, monkeypatch):
    def forbidden_call(*args, **kwargs):
        raise AssertionError("preflight must not call an LLM")

    monkeypatch.setattr("pt.pass_central_claim_review.call_llm", forbidden_call)
    targets = _review_targets(_trace(), _synthesis())
    retained = targets[0]
    inventory_path = (
        tmp_path
        / "central_claim_review"
        / "v6"
        / "inventories"
        / f"{retained['target_id']}.json"
    )
    _write_completed_inventory(
        inventory_path,
        input_sha256=_inventory_input_sha256(retained),
        inventory=_inventory(retained),
    )

    plan = inspect_central_claim_review_resume(
        _extraction(), _trace(), _synthesis(), output_dir=tmp_path
    )

    assert plan.ready_to_run
    assert plan.total_targets == len(targets)
    assert plan.reusable_inventories == 1
    assert plan.invalid_checkpoints == 0
    retained_calls = [call for call in plan.calls if call.target_id == retained["target_id"]]
    assert [(call.task, call.batch_index) for call in retained_calls] == [
        ("process_tracing.central_claim_review", 1)
    ]
    assert all(call.prompt_bytes > 0 for call in plan.calls)
    assert sum(
        call.task == "process_tracing.central_claim_inventory" for call in plan.calls
    ) == len(targets) - 1


def test_preflight_blocks_incompatible_checkpoint_without_scheduling_replacement(tmp_path):
    target = _review_targets(_trace(), _synthesis())[0]
    inventory_path = (
        tmp_path
        / "central_claim_review"
        / "v6"
        / "inventories"
        / f"{target['target_id']}.json"
    )
    inventory_path.parent.mkdir(parents=True)
    inventory_path.write_text(
        json.dumps(
            {
                "input_sha256": "wrong-input",
                "inventory": _inventory(target).model_dump(mode="json"),
            }
        ),
        encoding="utf-8",
    )

    plan = inspect_central_claim_review_resume(
        _extraction(), _trace(), _synthesis(), output_dir=tmp_path
    )

    status = next(item for item in plan.targets if item.target_id == target["target_id"])
    assert not plan.ready_to_run
    assert plan.invalid_checkpoints == 1
    assert status.inventory_status == "invalid"
    assert status.review_status == "blocked_by_inventory"
    assert not any(call.target_id == target["target_id"] for call in plan.calls)


def test_canary_executor_forces_single_attempt_sequential_terminal_only(monkeypatch, capsys):
    retained = SimpleNamespace(
        central_claim_review=None,
        mechanism_trace=_trace(),
        extraction=_extraction(),
        synthesis=_synthesis(),
        hypothesis_space=None,
        absence=None,
        audited_testing=None,
        bayesian=None,
        diagnostic_matrix=None,
        discriminator_audit_resolution=None,
    )
    plan = CentralClaimResumePlan(
        total_targets=1,
        reusable_inventories=0,
        reusable_reviews=0,
        invalid_checkpoints=0,
        calls=[],
        targets=[],
    )
    captured = {}

    monkeypatch.setattr("pt.terminal_resume._load_result", lambda path: retained)
    monkeypatch.setattr(
        "pt.terminal_resume.inspect_central_claim_review_resume",
        lambda *args, **kwargs: plan,
    )
    monkeypatch.setattr(
        "pt.terminal_resume.validate_reasoning_routes", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "pt.terminal_resume.llm_run_config", lambda **kwargs: nullcontext()
    )

    def fake_run(*args, **kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr("pt.terminal_resume.run_central_claim_review", fake_run)

    from pt.terminal_resume import main

    assert main(["retained.json", "--execute", "--target-id", "stage_s3"]) == 0
    assert captured["target_ids"] == {"stage_s3"}
    assert captured["num_retries"] == 0
    assert captured["validation_repair_attempts"] == 0
    assert captured["workers"] == 1
    assert json.loads(capsys.readouterr().out)["status"] == "canary_complete"
