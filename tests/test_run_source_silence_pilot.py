"""Deterministic controls for the Plan 030 batch runner."""

import importlib.util
from pathlib import Path

import pytest


_SCRIPT = Path(__file__).parents[1] / "scripts" / "run_source_silence_pilot.py"
_SPEC = importlib.util.spec_from_file_location("run_source_silence_pilot", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
pilot = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pilot)


def test_case_parser_requires_explicit_stable_id():
    assert pilot._parse_case("russian=/tmp/result.json") == (
        "russian",
        Path("/tmp/result.json"),
    )
    with pytest.raises(Exception, match="CASE_ID"):
        pilot._parse_case("/tmp/result.json")
    with pytest.raises(Exception, match="case ID"):
        pilot._parse_case("bad/id=/tmp/result.json")


def test_nonconfirmatory_gate_rejects_theory_first(monkeypatch):
    class Design:
        mode = "theory_first"

    class Result:
        inference_design = Design()
        inference_status = "confirmatory_eligible_theory_first"
        prior_specification = object()
        source_packet = None
        source_coverage = None

    with pytest.raises(ValueError, match="exploratory_full_corpus"):
        pilot._validate_nonconfirmatory(Result(), "case")


def test_nonconfirmatory_gate_rejects_admitted_source_scope():
    class Design:
        mode = "exploratory_full_corpus"

    class Result:
        inference_design = Design()
        inference_status = "exploratory_post_selection"
        prior_specification = object()
        source_packet = object()
        source_coverage = None

    with pytest.raises(ValueError, match="admitted source scope"):
        pilot._validate_nonconfirmatory(Result(), "case")


def test_artifact_writer_is_newline_terminated(tmp_path):
    target = tmp_path / "artifact.json"
    pilot._write(target, {"status": "ok"})
    assert target.read_text(encoding="utf-8") == '{\n  "status": "ok"\n}\n'


def test_retained_control_validation_fails_on_hash_drift(tmp_path):
    files = []
    for name in ("positive.json", "packet.json", "boundary.json", "readout.json"):
        path = tmp_path / name
        path.write_text("{}\n", encoding="utf-8")
        files.append(path)

    with pytest.raises(ValueError, match="hash mismatch"):
        pilot.validate_retained_controls(
            positive_result_path=files[0],
            positive_packet_path=files[1],
            boundary_result_path=files[2],
            boundary_readout_path=files[3],
        )
