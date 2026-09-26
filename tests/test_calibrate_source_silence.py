"""Deterministic controls for the isolated source-silence calibration runner."""

import importlib.util
from pathlib import Path

import pytest


_SCRIPT = Path(__file__).parents[1] / "scripts" / "calibrate_source_silence.py"
_SPEC = importlib.util.spec_from_file_location("calibrate_source_silence", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
calibration = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(calibration)


def test_covered_sources_require_both_input_and_extraction_coverage():
    raw = {
        "source_coverage": {
            "items": [
                {
                    "source_id": "covered",
                    "covered_in_input": True,
                    "covered_in_evidence": True,
                },
                {
                    "source_id": "input_only",
                    "covered_in_input": True,
                    "covered_in_evidence": False,
                },
            ]
        }
    }

    assert calibration._covered_source_ids(raw, ["covered", "input_only"]) == [
        "covered"
    ]


def test_unknown_covered_source_fails_before_semantic_dispatch():
    raw = {
        "source_coverage": {
            "items": [
                {
                    "source_id": "not_in_packet",
                    "covered_in_input": True,
                    "covered_in_evidence": True,
                }
            ]
        }
    }

    with pytest.raises(ValueError, match="outside the packet"):
        calibration._covered_source_ids(raw, ["source_a"])


@pytest.mark.parametrize(
    "coverage",
    [None, {}, {"items": []}, {"items": [{"source_id": "source_a"}]}],
)
def test_missing_or_empty_coverage_fails_loud(coverage):
    raw = {} if coverage is None else {"source_coverage": coverage}

    with pytest.raises(ValueError, match="source coverage|covered admitted"):
        calibration._covered_source_ids(raw, ["source_a"])


def test_artifact_writer_is_stable_and_newline_terminated(tmp_path):
    target = tmp_path / "artifact.json"

    calibration._write(target, {"b": 2, "a": 1})

    assert target.read_text(encoding="utf-8") == '{\n  "b": 2,\n  "a": 1\n}\n'
