"""Shared HTML-escaping helpers for hand-rolled report rendering.

Strips non-printing control characters from model-produced text before
escaping, so a stray control character can't survive into rendered HTML.
"""

from __future__ import annotations

import html
import re

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value: object) -> str:
    """Remove non-printing control characters before rendering model text."""
    return CONTROL_CHARS_RE.sub("", str(value))


def esc(value: object) -> str:
    return html.escape(clean_text(value))
