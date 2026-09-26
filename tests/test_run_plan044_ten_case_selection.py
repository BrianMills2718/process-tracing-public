from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
from pathlib import Path

from revolution_corpus import requires_revolution_corpus
from pt.revolution_ncase_selection import (
    artifact_sha256,
    render_preoutcome_matrix_prompt,
    transport_matrix_for_sizing,
    transport_proposal_for_sizing,
)


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "run_plan044", ROOT / "scripts/run_plan044_ten_case_selection.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@requires_revolution_corpus
def test_prepare_mode_writes_only_provider_free_inputs(tmp_path: Path) -> None:
    args = argparse.Namespace(
        mode="prepare",
        case_inventory=MODULE.DEFAULT_CASE_INVENTORY_PATH,
        output_dir=tmp_path,
        authorize_paid_dispatch=False,
    )
    assert MODULE.run(args) == 0
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    plan = json.loads((tmp_path / "execution_plan.json").read_text(encoding="utf-8"))
    assert manifest["maximum_semantic_call_count"] == 4
    assert manifest["conditional_semantic_call"] == "selection_repair"
    assert manifest["paid_exposure_authorized"] is False
    assert plan["paid_exposure_authorized"] is False
    assert not (tmp_path / "preoutcome_matrix.json").exists()
    assert (tmp_path / "preoutcome_matrix_prompt.txt").exists()


@requires_revolution_corpus
def test_run_mode_requires_explicit_paid_dispatch(tmp_path: Path) -> None:
    args = argparse.Namespace(
        mode="run",
        case_inventory=MODULE.DEFAULT_CASE_INVENTORY_PATH,
        output_dir=tmp_path,
        authorize_paid_dispatch=False,
    )
    try:
        MODULE.run(args)
    except ValueError as exc:
        assert "--authorize-paid-dispatch" in str(exc)
    else:
        raise AssertionError("run mode dispatched without explicit authorization")


@requires_revolution_corpus
def test_exact_prior_matrix_checkpoint_imports_without_semantic_replay(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    target = tmp_path / "target"
    source.mkdir()
    target.mkdir()
    design, packet, cases, *_ = MODULE._inputs(MODULE.DEFAULT_CASE_INVENTORY_PATH)
    prompt = render_preoutcome_matrix_prompt(
        design=design, packet=packet, cases=cases
    )
    matrix = transport_matrix_for_sizing(design=design, packet=packet)
    MODULE._checkpoint(
        source,
        task_id="preoutcome_matrix",
        input_sha256="1" * 64,
        prompt=prompt,
        artifact=matrix,
    )
    (source / "preoutcome_matrix_prompt.txt").write_text(prompt, encoding="utf-8")
    imported = MODULE._import_matrix_checkpoint(
        source,
        target,
        input_sha256="2" * 64,
        prompt=prompt,
    )
    assert artifact_sha256(imported) == artifact_sha256(matrix)
    receipt = json.loads(
        (target / "preoutcome_matrix_resume.json").read_text(encoding="utf-8")
    )
    assert receipt["reuse_basis"] == "exact_prompt_and_artifact_checkpoint_match"
    assert receipt["source_input_sha256"] == "1" * 64


@requires_revolution_corpus
def test_exact_repair_response_recovers_only_from_matching_prompt_trace(
    tmp_path: Path,
) -> None:
    design, packet, cases, *_ = MODULE._inputs(MODULE.DEFAULT_CASE_INVENTORY_PATH)
    matrix = transport_matrix_for_sizing(design=design, packet=packet)
    proposal = transport_proposal_for_sizing(
        design=design, packet=packet, matrix=matrix
    )
    prompt = "exact bounded repair prompt"
    database_path = tmp_path / "observability.db"
    with sqlite3.connect(database_path) as database:
        database.execute(
            "CREATE TABLE llm_calls (id INTEGER PRIMARY KEY, task TEXT, "
            "model TEXT, messages TEXT, response TEXT, error TEXT, trace_id TEXT)"
        )
        database.execute(
            "INSERT INTO llm_calls(task, model, messages, response, error, trace_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                "process_tracing.revolution_ten_case_selection_repair",
                MODULE.MODEL,
                json.dumps(
                    [
                        {"role": "system", "content": "bounded system"},
                        {"role": "user", "content": prompt},
                    ]
                ),
                proposal.model_dump_json(),
                None,
                "exact-repair-trace",
            ),
        )
    recovered = MODULE._import_repair_from_observability(
        database_path,
        trace_id="exact-repair-trace",
        prompt=prompt,
        matrix=matrix,
    )
    assert artifact_sha256(recovered) == artifact_sha256(proposal)
