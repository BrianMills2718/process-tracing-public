"""Locate the revolution-study corpus, and skip cleanly when it is absent.

These tests read a research corpus that is produced by long, expensive pipeline
runs and is not committed to the repository. Historically each test module
hard-coded ``/home/brian/projects/data/process_tracing/...``, so on any machine
without that exact path - every CI runner, and any other contributor - the
modules failed at import or during fixtures rather than reporting that their
input was missing. That produced 166 failures and 32 errors in CI, which is
indistinguishable at a glance from 166 real defects and is why the job was
merged past repeatedly.

Two things are separated here deliberately:

* **Where the corpus lives** is configuration. ``PT_DATA_ROOT`` already served
  that role in several ``scripts/`` entry points; this reuses the same variable
  rather than inventing a second convention, and defaults to the same location
  as before via ``Path.home()`` instead of a personal absolute path.

* **Whether the corpus is present** decides skip versus run, and the condition
  is deliberately coarse: the corpus root must not exist at all. That means
  "this machine has no research data", which is a fact about the environment.
  Once the root exists every assertion runs exactly as before, and a missing
  file *inside* it stays a hard failure - a corrupt or partial corpus must not
  be able to quietly turn itself into a green run.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pt.data_root import data_root, revolution_study_root


DATA_ROOT = data_root()
REVOLUTION_STUDY_ROOT = revolution_study_root()

SKIP_REASON = (
    "revolution-study corpus not present at "
    f"{REVOLUTION_STUDY_ROOT} (set PT_DATA_ROOT to its location); "
    "these tests read pipeline outputs that are not committed to the repository"
)

requires_revolution_corpus = pytest.mark.skipif(
    not REVOLUTION_STUDY_ROOT.exists(),
    reason=SKIP_REASON,
)

requires_data_root = pytest.mark.skipif(
    not DATA_ROOT.exists(),
    reason=(
        f"process_tracing data root not present at {DATA_ROOT} "
        "(set PT_DATA_ROOT to its location)"
    ),
)
