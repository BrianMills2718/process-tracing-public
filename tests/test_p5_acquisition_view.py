"""Focused checks for the bounded P5 pre-run acquisition vertical."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from pt.p5_acquisition_view import (
    DEFAULT_FIXTURE,
    P5AcquisitionViewError,
    load_p5_acquisition_view,
)
from pt.workbench import make_handler


def _mutated_fixture(tmp_path, mutation):
    payload = json.loads(DEFAULT_FIXTURE.read_text(encoding="utf-8"))
    mutation(payload)
    path = tmp_path / "fixture.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_p5_agenda_preserves_the_pinned_qc_boundary():
    view = load_p5_acquisition_view()

    assert view.source.revision == "562660a4885f4087de0a511576a08d9663ea1095"
    assert (view.proposition.proposition_id, view.proposition.proposition_version_id) == (
        "P5",
        "p5-v1",
    )
    assert [case.participant_id for case in view.cases] == ["A18", "A23", "A21"]
    assert sum(len(case.evidence) for case in view.cases) == 5
    assert view.analyst_gate.status == "analyst_case_selection_required"
    assert view.analyst_gate.retrieval_allowed is False
    assert view.analyst_gate.process_tracing_inference_allowed is False


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value["source"].update({"revision": "0" * 40}),
        lambda value: value["cases"][0]["evidence"][0].update(
            {"text_sha256": "0" * 64}
        ),
        lambda value: value["cases"].append(value["cases"][0]),
        lambda value: value["cases"][1]["evidence"].append(
            value["cases"][0]["evidence"][0]
        ),
        lambda value: value["analyst_gate"].update({"retrieval_allowed": True}),
    ],
)
def test_p5_agenda_rejects_identity_hash_and_gate_corruption(tmp_path, mutation):
    with pytest.raises(P5AcquisitionViewError):
        load_p5_acquisition_view(_mutated_fixture(tmp_path, mutation))


def test_workbench_exposes_p5_agenda_without_replacing_existing_acquisition():
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urllib.request.urlopen(base_url, timeout=5) as response:
            html = response.read().decode("utf-8")
        assert "What evidence would test this explanation?" in html
        assert "Evidence needed next" in html
        assert "They do not independently confirm the explanation" in html
        assert "I have a project to investigate" in html
        assert "I do not have a project yet—show me the evidence plan" in html
        assert "The anonymized interview corpus does not reveal enough" in html
        assert "Pre-run cross-method vertical" not in html
        assert "From P5 to a case-specific evidence agenda" not in html
        assert "/api/p5-acquisition-intake" in html
        assert 'id="acq-freeze-btn"' in html
        assert "Post-result source evaluation" in html

        with urllib.request.urlopen(
            f"{base_url}/api/p5-acquisition-intake", timeout=5
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        assert payload["intake"]["proposition"]["proposition_id"] == "P5"
        assert payload["intake"]["analyst_gate"]["retrieval_allowed"] is False
    finally:
        server.shutdown()
        server.server_close()
