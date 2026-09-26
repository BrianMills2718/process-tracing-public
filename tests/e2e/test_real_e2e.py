"""Non-mocked full-pipeline acceptance test."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from pt.pass_discriminator_audit import require_discriminator_audit_integrity
from pt.pass_mechanism_audit import require_mechanism_audit_integrity
from pt.schemas import ProcessTracingResult


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = Path(__file__).with_name("fixtures")
SEGMENTED_FIXTURE_DIR = PROJECT_ROOT / "tests" / "fixtures" / "segmented_source_v1"
SEGMENTATION_PRODUCER_REVISION = "75963cc4fdb0208e0108947e6b156a8d9895b648"


@pytest.mark.external
def test_real_llm_pipeline_produces_audited_result_and_report() -> None:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    trace_id = f"completion-gate-{timestamp}"
    output_dir = PROJECT_ROOT / "output" / "e2e" / trace_id
    model = os.getenv("PT_REAL_E2E_MODEL", "openrouter/openai/gpt-5.6-luna")
    reasoning_effort = os.getenv("PT_REASONING_EFFORT", "medium")
    model_justification = os.getenv(
        "PT_MODEL_JUSTIFICATION",
        "Use the reviewed model route for the live process-tracing completion gate.",
    )
    llm_timeout = os.getenv("PT_LLM_TIMEOUT", "300")
    command = [
        sys.executable,
        "-m",
        "pt",
        str(PROJECT_ROOT / "input_text/benchmark/confound_planted.txt"),
        "--output-dir",
        str(output_dir),
        "--model",
        model,
        "--theories",
        str(FIXTURE_DIR / "veldora_rival_theories.txt"),
        "--inference-design",
        str(FIXTURE_DIR / "theory_first.json"),
        "--research-question",
        "What causal process best explains the collapse of the Veldoran regime in 1847?",
        "--segmented-source-document",
        str(SEGMENTED_FIXTURE_DIR / "source_document.json"),
        "--segmentation-plan",
        str(SEGMENTED_FIXTURE_DIR / "segmentation_plan.json"),
        "--segmentation-producer-revision",
        SEGMENTATION_PRODUCER_REVISION,
        "--prediction-audit-attempts",
        "1",
        "--trace-id",
        trace_id,
        "--reasoning-effort",
        reasoning_effort,
        "--model-justification",
        model_justification,
        "--llm-timeout",
        llm_timeout,
    ]
    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=int(os.getenv("PT_REAL_E2E_CASE_TIMEOUT_SECONDS", "6900")),
        check=False,
    )

    assert result.returncode == 0, (
        f"Live pipeline failed. Artifacts: {output_dir}\n"
        f"STDOUT:\n{result.stdout[-6000:]}\nSTDERR:\n{result.stderr[-6000:]}"
    )
    result_path = output_dir / "result.json"
    report_path = output_dir / "report.html"
    assert result_path.is_file()
    assert report_path.is_file()

    parsed = ProcessTracingResult.model_validate(
        json.loads(result_path.read_text(encoding="utf-8"))
    )
    assert parsed.partition_audit is not None
    assert parsed.mechanism_trace is not None
    require_discriminator_audit_integrity(
        parsed.discriminator_audit_resolution,
        parsed.extraction,
        parsed.hypothesis_space,
        parsed.partition_audit,
        parsed.testing,
    )
    require_mechanism_audit_integrity(
        parsed.mechanism_audit_resolution,
        parsed.mechanism_trace,
        parsed.extraction,
        parsed.hypothesis_space,
    )
    assert parsed.inference_status == "confirmatory_eligible_theory_first"
    assert parsed.segmented_source is not None
    assert parsed.segmented_source.producer_revision == SEGMENTATION_PRODUCER_REVISION
    assert parsed.segmented_source.atom_count == len(parsed.extraction.source_spans)
    assert parsed.llm_client_runtime is not None
    assert parsed.llm_client_runtime.expected_revision == parsed.llm_client_runtime.actual_revision
    assert parsed.llm_client_runtime.tracked_worktree_clean is True
    assert parsed.llm_timeout_seconds == int(llm_timeout)
    assert len(parsed.hypothesis_space.hypotheses) >= 2
    assert len(parsed.extraction.evidence) >= 1
    assert "Process Tracing" in report_path.read_text(encoding="utf-8")
    assert "Source Transport" in report_path.read_text(encoding="utf-8")
    print(f"Live E2E artifacts: {output_dir}")
