"""Where this project's research data lives, resolved in exactly one place.

The corpus is produced by long, expensive pipeline runs and is deliberately not
committed. Its location is therefore configuration, not a constant - but it had
been written down 26 times: seven near-identical inline resolutions of
``PT_DATA_ROOT`` (``pt/workbench.py``, four ``scripts/`` entry points,
``tests/revolution_corpus.py``, one test module) and nineteen literal
``/home/brian/projects/data/process_tracing/...`` paths that resolve on exactly
one machine.

The literals are why CI cannot currently tell a real break from an absent
corpus. On any runner they raise a contract error naming a path that was never
going to exist, which reads identically to the pipeline rejecting bad data.
Thirteen of the twenty-nine failures in the process_tracing CI job are that one
mistake, and a previous pass fixed the same class for a different set of
modules - ``tests/revolution_corpus.py`` records 166 failures and 32 errors
removed that way. Fixing it a third time in a third place is what this module
exists to stop.

``PT_DATA_ROOT`` is kept as the environment variable because several entry
points already honoured it; this reuses that convention rather than inventing a
second one, and defaults to the same location as before through ``Path.home()``
rather than a personal absolute path.
"""

from __future__ import annotations

import os
from pathlib import Path

DATA_ROOT_ENV = "PT_DATA_ROOT"


def data_root() -> Path:
    """Root of the research data tree, honouring ``PT_DATA_ROOT``.

    Resolved on every call rather than captured at import, so a test or an
    entry point can point a subprocess at a fixture tree without depending on
    module import order.
    """

    override = os.environ.get(DATA_ROOT_ENV)
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / "projects" / "data" / "process_tracing").resolve()


def revolution_study_root() -> Path:
    """Root of the revolution-study corpus, the largest consumer of the above."""

    return data_root() / "revolution_study" / "v1"
