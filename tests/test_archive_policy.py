"""Tests for OKF archive/wiki policy boundaries."""

from __future__ import annotations

from pathlib import Path

import pytest


def test_current_repo_wiki_uses_okf_log_location():
    bundle = Path("process-tracing-current")

    assert (bundle / "AGENTS.md").is_file()
    assert (bundle / "wiki" / "index.md").is_file()
    assert (bundle / "wiki" / "log.md").is_file()
    assert not (bundle / "log.md").exists()


def test_archive_policy_moves_retired_material_outside_projects():
    text = Path("docs/ARCHIVE_POLICY.md").read_text(encoding="utf-8")

    assert "~/archive/process_tracing" in text
    assert "wiki/log.md" in text
    assert "must not search `~/archive/process_tracing` during normal implementation" in text


ARCHIVE_BUNDLE = Path.home() / "archive" / "process_tracing"


@pytest.mark.skipif(
    not ARCHIVE_BUNDLE.exists(),
    reason=(
        f"archive bundle not present at {ARCHIVE_BUNDLE}; it is a local "
        "retired-work tree that is not committed to the repository"
    ),
)
def test_archive_bundle_uses_okf_log_location():
    """The bundle's own layout, checked where it exists.

    This asserted on a literal /home/brian path, so on any other machine it
    failed rather than reporting that the bundle was absent - the same class
    of confusion as the hard-coded corpus paths. The policy document states
    the location as ``~/archive/process_tracing``, so that is what this
    resolves.
    """

    bundle = ARCHIVE_BUNDLE

    assert (bundle / "CLAUDE.md").is_file()
    assert (bundle / "wiki" / "index.md").is_file()
    assert (bundle / "wiki" / "log.md").is_file()
    assert not (bundle / "log.md").exists()
