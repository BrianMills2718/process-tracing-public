from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from pt.schemas import EvidenceCluster, EvidenceLikelihood, HypothesisLikelihood, TestingResult
from pt.validity_benchmark import oracle_predictions
from pt.validity_benchmark_model import TaskReceipt


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "run_plan043_model_benchmark.py"
)
SPEC = importlib.util.spec_from_file_location("plan043_model_benchmark", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def runtime_binding() -> SimpleNamespace:
    return SimpleNamespace(
        actual_revision="a" * 40,
        manifest_sha256="b" * 64,
        model_dump=lambda mode: {
            "actual_revision": "a" * 40,
            "manifest_sha256": "b" * 64,
        },
    )


def test_parse_args_rejects_trace_and_budget_drift(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="trace ID is frozen"):
        MODULE.parse_args(["--output-dir", str(tmp_path), "--trace-id", "changed"])
    with pytest.raises(ValueError, match="settled cost is frozen"):
        MODULE.parse_args(
            ["--output-dir", str(tmp_path), "--max-settled-cost", "40.01"]
        )


def test_launcher_binding_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PT_LLM_CLIENT_RUNTIME_REVISION", raising=False)
    monkeypatch.delenv("PT_LLM_CLIENT_CONFIG_SHA256", raising=False)
    with pytest.raises(RuntimeError, match="launcher runtime revision"):
        MODULE.validate_launcher_binding(runtime_binding())


def test_prepare_writes_separate_hash_bound_unexposed_artifacts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(MODULE, "require_paid_execution_custody", return_value={"repository_commit": "c" * 40}),
        patch.object(MODULE, "validate_llm_client_runtime", return_value=runtime_binding()),
    ):
        manifest = MODULE.prepare_run(target, repo_root=tmp_path)

    assert manifest["lifecycle"] == "prepared_unexposed"
    assert manifest["model_calls"] == 0
    assert manifest["aggregate_metrics_locked"] is True
    assert manifest["task_count"] == 376
    assert manifest["planned_worst_case_logical_calls"] == 2088
    assert manifest["actual_logical_call_limit"] == 900
    assert (target / "public_packets.json").is_file()
    assert (target / "sealed/sealed_answers.json").is_file()
    assert (target / "execution_plan.json").is_file()
    assert MODULE.validate_resume_directory(target) == manifest


def test_resume_rejects_artifact_corruption(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(MODULE, "require_paid_execution_custody", return_value={"repository_commit": "c" * 40}),
        patch.object(MODULE, "validate_llm_client_runtime", return_value=runtime_binding()),
    ):
        MODULE.prepare_run(target, repo_root=tmp_path)
    payload = json.loads((target / "public_packets.json").read_text(encoding="utf-8"))
    payload["cases"][0]["research_question"] += " changed"
    (target / "public_packets.json").write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="artifact hash drift"):
        MODULE.validate_resume_directory(target)


def test_execution_checkout_must_match_prepared_repository_custody(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    prepared_custody = {
        "repository_commit": "c" * 40,
        "preregistration_commit": "d" * 40,
        "case_manifest_sha256": MODULE.EXPECTED_MANIFEST_SHA256,
    }
    with (
        patch.object(
            MODULE,
            "require_paid_execution_custody",
            return_value=prepared_custody,
        ),
        patch.object(
            MODULE, "validate_llm_client_runtime", return_value=runtime_binding()
        ),
    ):
        MODULE.prepare_run(target, repo_root=tmp_path)

    with patch.object(
        MODULE,
        "require_paid_execution_custody",
        return_value=prepared_custody,
    ):
        assert MODULE.validate_execution_checkout(
            target, repo_root=tmp_path
        ) == prepared_custody

    with patch.object(
        MODULE,
        "require_paid_execution_custody",
        return_value={**prepared_custody, "repository_commit": "e" * 40},
    ):
        with pytest.raises(ValueError, match="executable revision drift"):
            MODULE.validate_execution_checkout(target, repo_root=tmp_path)


def test_prepare_rejects_existing_output_before_mutation(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="already exists"):
        MODULE.prepare_run(tmp_path, repo_root=tmp_path)


def test_execute_requires_explicit_paid_authorization(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="authorize-paid-dispatch"):
        MODULE.execute_pending_tasks(
            tmp_path, authorize_paid_dispatch=False, max_tasks=1
        )
    with pytest.raises(ValueError, match="authorize-paid-dispatch"):
        MODULE.main(["--mode", "execute", "--output-dir", str(tmp_path)])


def test_development_canary_has_manifest_bound_trace_and_honest_exposure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(MODULE, "require_paid_execution_custody", return_value={"repository_commit": "c" * 40}),
        patch.object(MODULE, "validate_llm_client_runtime", return_value=runtime_binding()),
    ):
        manifest = MODULE.prepare_run(target, repo_root=tmp_path)

    def fake_execute(task, case, *, model, root_trace_id):
        return {
            "trace_root": f"{root_trace_id}/tasks/{task.task_id}",
            "ranking": {"top_hypothesis_ids": ["h1"]},
        }

    with patch.object(MODULE, "execute_frozen_task", side_effect=fake_execute):
        receipt = MODULE.execute_development_canary(target)

    assert f"manifest-{manifest['case_manifest_sha256'][:12]}" in receipt["trace_root"]
    assert receipt["development_canary_model_call_bound"] == 7
    assert receipt["decision_matrix_model_calls"] == 0
    assert receipt["calibration_cases_exposed"] == 0
    assert receipt["held_out_cases_exposed"] == 0


def test_executor_resumes_by_receipt_without_reading_sealed_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(MODULE, "require_paid_execution_custody", return_value={"repository_commit": "c" * 40}),
        patch.object(MODULE, "validate_llm_client_runtime", return_value=runtime_binding()),
    ):
        MODULE.prepare_run(target, repo_root=tmp_path)

    def fake_execute(task, case, *, model, root_trace_id):
        return {
            "schema_version": "plan043-task-artifact-v1",
            "task": task.model_dump(mode="json"),
            "trace_root": f"{root_trace_id}/tasks/{task.task_id}",
            "ranking": {
                "case_id": case.case_id,
                "method": task.method,
                "support": {"h1": 0.0, "h2": 0.0, "h3": 0.0},
                "top_hypothesis_ids": ["h1", "h2", "h3"],
            },
            "score_path": None,
        }

    with patch.object(MODULE, "execute_frozen_task", side_effect=fake_execute) as execute:
        first = MODULE.execute_pending_tasks(
            target, authorize_paid_dispatch=True, max_tasks=2
        )
        second = MODULE.execute_pending_tasks(
            target, authorize_paid_dispatch=True, max_tasks=1
        )

    assert first == {
        "executed_this_invocation": 2,
        "completed_task_count": 2,
        "remaining_task_count": 374,
        "aggregate_metrics_locked": True,
        "sealed_answers_read": False,
    }
    assert second["completed_task_count"] == 3
    assert second["remaining_task_count"] == 373
    assert execute.call_count == 3
    assert len(MODULE.completed_receipts(target)) == 3
    manifest = MODULE.validate_resume_directory(target)
    executed_tasks = MODULE.load_execution_plan(target).tasks[:3]
    assert manifest["lifecycle"] == "execution_in_progress"
    assert manifest["model_calls"] is None
    assert manifest["decision_matrix_exposure_status"] == "in_progress"
    assert manifest["decision_matrix_attempted_task_ids"] == [
        task.task_id for task in executed_tasks
    ]
    assert manifest["decision_matrix_terminal_task_ids"] == [
        task.task_id for task in executed_tasks
    ]
    assert manifest["attempted_worst_case_call_bound"] == sum(
        task.logical_call_ceiling for task in executed_tasks
    )


def test_executor_marks_attempt_before_failed_dispatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(
            MODULE,
            "require_paid_execution_custody",
            return_value={"repository_commit": "c" * 40},
        ),
        patch.object(
            MODULE, "validate_llm_client_runtime", return_value=runtime_binding()
        ),
    ):
        MODULE.prepare_run(target, repo_root=tmp_path)

    with patch.object(
        MODULE, "execute_frozen_task", side_effect=RuntimeError("provider failed")
    ):
        with pytest.raises(RuntimeError, match="provider failed"):
            MODULE.execute_pending_tasks(
                target, authorize_paid_dispatch=True, max_tasks=1
            )

    manifest = MODULE.validate_resume_directory(target)
    first_task = MODULE.load_execution_plan(target).tasks[0]
    assert manifest["lifecycle"] == "execution_in_progress"
    assert manifest["model_calls"] is None
    assert manifest["decision_matrix_attempted_task_ids"] == [first_task.task_id]
    assert manifest["decision_matrix_terminal_task_ids"] == [first_task.task_id]
    receipt = MODULE.completed_receipts(target)[first_task.task_id]
    assert receipt.status == "failed"
    assert receipt.error is not None and "provider failed" in receipt.error


def test_executor_refuses_task_that_could_breach_actual_call_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(
            MODULE,
            "require_paid_execution_custody",
            return_value={"repository_commit": "c" * 40},
        ),
        patch.object(
            MODULE, "validate_llm_client_runtime", return_value=runtime_binding()
        ),
    ):
        MODULE.prepare_run(target, repo_root=tmp_path)

    with (
        patch.object(MODULE, "execute_frozen_task") as execute,
        pytest.raises(RuntimeError, match="could breach"),
    ):
        MODULE.execute_pending_tasks(
            target,
            authorize_paid_dispatch=True,
            max_tasks=1,
            observed_call_count=lambda: 894,
        )

    execute.assert_not_called()
    manifest = MODULE.validate_resume_directory(target)
    assert manifest["decision_matrix_attempted_task_ids"] == []


def test_execution_receipt_rejects_actual_call_limit_breach(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(
            MODULE,
            "require_paid_execution_custody",
            return_value={"repository_commit": "c" * 40},
        ),
        patch.object(
            MODULE, "validate_llm_client_runtime", return_value=runtime_binding()
        ),
    ):
        MODULE.prepare_run(target, repo_root=tmp_path)
    MODULE.register_observed_run(target, "run_limit_fixture")
    receipt = MODULE.build_execution_receipt(
        target,
        summary={
            "first_timestamp": "2026-08-14T00:00:00+00:00",
            "last_timestamp": "2026-08-14T01:00:00+00:00",
            "llm_calls": 901,
            "llm_errors": 0,
            "total_cost": 1.0,
            "total_tokens": 100,
            "matched_trace_ids": [],
            "timeline": [{"kind": "llm_call", "model": MODULE.LUNA_MODEL}],
        },
        observed_runs=[
            {
                "run_id": "run_limit_fixture",
                "root_trace_id": MODULE.TRACE_ID,
                "project": "process_tracing",
                "operation": "plan043_likelihood_validity_benchmark",
                "runtime_revision": "a" * 40,
                "config_sha256": f"sha256:{'b' * 64}",
                "requested_model": MODULE.LUNA_MODEL,
                "reasoning_effort": MODULE.REASONING_EFFORT,
            }
        ],
    )

    assert receipt["actual_call_limit_passed"] is False


def test_finalize_fails_before_latent_read_when_receipts_are_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(MODULE, "require_paid_execution_custody", return_value={"repository_commit": "c" * 40}),
        patch.object(MODULE, "validate_llm_client_runtime", return_value=runtime_binding()),
    ):
        MODULE.prepare_run(target, repo_root=tmp_path)
    sealed_path = target / "sealed/sealed_answers.json"
    original_read_text = Path.read_text

    def guarded_read_text(path: Path, *args, **kwargs):
        if path == sealed_path:
            raise AssertionError("latent answers were read before complete receipt seal")
        return original_read_text(path, *args, **kwargs)

    with patch.object(Path, "read_text", guarded_read_text):
        with pytest.raises(ValueError, match="complete execution-task receipt coverage"):
            MODULE.finalize_run(target)


def test_completed_receipts_rejects_trace_root_drift(tmp_path: Path) -> None:
    task_id = "case:coherent_score:base:r1"
    artifact_path = tmp_path / "task_artifacts" / MODULE.safe_task_filename(task_id)
    MODULE.write_json(artifact_path, {"trace_root": "trace/actual"})
    receipt = TaskReceipt(
        task_id=task_id,
        status="succeeded",
        trace_ids=["trace/different"],
        artifact_sha256=MODULE.sha256_bytes(artifact_path.read_bytes()),
    )
    MODULE.write_json(
        tmp_path / "task_receipts" / MODULE.safe_task_filename(task_id),
        receipt.model_dump(mode="json"),
    )
    with pytest.raises(ValueError, match="task trace receipt drift"):
        MODULE.completed_receipts(tmp_path)


def test_finalize_seals_then_builds_oracle_backed_empirical_readout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PT_LLM_CLIENT_RUNTIME_REVISION", "a" * 40)
    monkeypatch.setenv("PT_LLM_CLIENT_CONFIG_SHA256", f"sha256:{'b' * 64}")
    target = tmp_path / "run"
    with (
        patch.object(MODULE, "require_paid_execution_custody", return_value={"repository_commit": "c" * 40}),
        patch.object(MODULE, "validate_llm_client_runtime", return_value=runtime_binding()),
    ):
        MODULE.prepare_run(target, repo_root=tmp_path)

    bundle = MODULE.generate_bundle()
    prediction_by_id = {item.case_id: item for item in oracle_predictions(bundle)}
    latent_by_id = {item.case_id: item for item in bundle.latent_cases}
    plan = MODULE.load_execution_plan(target)
    for index, task in enumerate(plan.tasks, 1):
        prediction = prediction_by_id.get(task.case_id)
        if prediction is None:
            latent = latent_by_id[task.case_id]
            support = {"h1": 1 / 3, "h2": 1 / 3, "h3": 1 / 3}
            top_ids = sorted(key for key, value in support.items() if value == max(support.values()))
        else:
            support = prediction.normalized_support
            top_ids = prediction.top_hypothesis_ids
            if task.method == "narrative_only":
                top_ids = prediction.narrative_top_hypothesis_ids
                support = {key: float(key in top_ids) for key in ("h1", "h2", "h3")}
        score_path = None
        if task.method == "coherent_score":
            latent = latent_by_id[task.case_id]
            clusters = [
                EvidenceCluster(
                    evidence_ids=list(pair),
                    reason="Frozen planted shared ancestry in oracle fixture.",
                    lineage_type="duplicate",
                    dependence_strength=1.0,
                )
                for pair in latent.planted_ancestry_pairs
            ]
            testing = TestingResult(
                evidence_likelihoods=[
                    EvidenceLikelihood(
                        evidence_id=item.evidence_id,
                        hypothesis_likelihoods=[
                            HypothesisLikelihood(
                                hypothesis_id=hypothesis_id,
                                relative_likelihood=value,
                                diagnostic_type="straw_in_the_wind",
                            )
                            for hypothesis_id, value in item.likelihoods.items()
                        ],
                        relevance=1.0,
                        justification="Oracle fixture retains the sealed generated vector.",
                    )
                    for item in latent.evidence
                ],
                dependence_clusters=clusters,
            )
            score_path = {
                "raw_testing": testing.model_dump(mode="json"),
                "discriminator_audit": {},
                "effective_testing": testing.model_dump(mode="json"),
                "changed_evidence_ids": [],
                "bayesian": {},
            }
        artifact = {
            "schema_version": "plan043-task-artifact-v1",
            "task": task.model_dump(mode="json"),
            "trace_root": f"oracle/{task.task_id}",
            "ranking": {
                "case_id": task.case_id,
                "method": task.method,
                "support": support,
                "top_hypothesis_ids": top_ids,
            },
            "score_path": score_path,
        }
        artifact_path = target / "task_artifacts" / MODULE.safe_task_filename(task.task_id)
        MODULE.write_json(artifact_path, artifact)
        receipt = TaskReceipt(
            task_id=task.task_id,
            status="succeeded",
            trace_ids=[f"oracle/{task.task_id}"],
            artifact_sha256=MODULE.sha256_bytes(artifact_path.read_bytes()),
        )
        MODULE.write_json(
            target / "task_receipts" / MODULE.safe_task_filename(task.task_id),
            receipt.model_dump(mode="json"),
        )

    MODULE.update_execution_custody(target, plan=plan)
    run_id = "run_oracle_fixture"
    MODULE.register_observed_run(target, run_id)
    execution_summary = {
        "first_timestamp": "2026-08-14T00:00:00+00:00",
        "last_timestamp": "2026-08-14T01:00:00+00:00",
        "llm_calls": len(plan.tasks),
        "llm_errors": 0,
        "total_cost": 1.0,
        "total_tokens": 10_000,
        "matched_trace_ids": [
            f"{MODULE.TRACE_ID}/tasks/{task.task_id}/oracle"
            for task in plan.tasks
        ],
        "timeline": [
            {
                "kind": "llm_call",
                "model": MODULE.LUNA_MODEL,
            }
        ],
    }
    observed_run = {
        "run_id": run_id,
        "root_trace_id": MODULE.TRACE_ID,
        "project": "process_tracing",
        "operation": "plan043_likelihood_validity_benchmark",
        "runtime_revision": "a" * 40,
        "config_sha256": f"sha256:{'b' * 64}",
        "requested_model": MODULE.LUNA_MODEL,
        "reasoning_effort": MODULE.REASONING_EFFORT,
    }
    execution_receipt = MODULE.build_execution_receipt(
        target,
        summary=execution_summary,
        observed_runs=[observed_run],
    )
    execution_receipt_path = target / "execution_receipt.json"
    MODULE.write_json(execution_receipt_path, execution_receipt)
    run_manifest_path = target / "run_manifest.json"
    run_manifest = json.loads(run_manifest_path.read_text(encoding="utf-8"))
    run_manifest["execution_receipt_sha256"] = MODULE.sha256_bytes(
        execution_receipt_path.read_bytes()
    )
    MODULE.write_json(run_manifest_path, run_manifest)
    result = MODULE.finalize_run(target)
    assert result["batch_seal"]["task_count"] == 376
    assert result["sealed_answers_read"] is True
    assert result["readout"]["decision"] == "continue_to_historical_stratum"
    assert result["readout"]["all_critical_metrics_passed"] is True
    assert result["readout"]["probability_semantics_licensed"] is False
    assert (target / "batch_seal.json").is_file()
    assert (target / "scores.json").is_file()
    assert (target / "readout.json").is_file()
    finalized_manifest = json.loads(run_manifest_path.read_text(encoding="utf-8"))
    assert finalized_manifest["lifecycle"] == "finalized_pending_signoff"
    assert finalized_manifest["aggregate_metrics_locked"] is False
    assert finalized_manifest["model_calls"] == len(plan.tasks)
