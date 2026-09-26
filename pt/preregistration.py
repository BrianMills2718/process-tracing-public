"""Compare a preregistered plan document against its current state.

A preregistration commits the *design* of a study before it runs: the
hypotheses, the case selection, the thresholds, the stop rules. The guard that
enforces it originally compared whole file bytes against the preregistration
commit, which is the strictest possible reading and, in practice, the wrong
one: a plan document also carries lifecycle bookkeeping. Ticking a checklist
box, moving ``**Status:**`` from ``Preregistered`` to ``Acquisition accepted``,
or adding a readout section once the work lands all changed those bytes, so
every plan tripped its own guard the moment it progressed.

That is worse than it sounds. A guard that always fires after normal work
teaches everyone to ignore it, and an ignored integrity check protects nothing.
Plans 034 and 037 had both been red since the day they closed.

What is frozen, and what is not
-------------------------------

Frozen, compared exactly:

* every section that existed at the preregistration commit, by ``##`` heading -
  its body must match, and it may not be deleted or renamed;
* every non-plan artifact - work graphs, source packets, theory files,
  inference designs - which stays a byte-for-byte comparison elsewhere, because
  nothing about their lifecycle legitimately edits them.

Not frozen:

* the ``**Status:**`` line, which exists to change;
* checklist box state, ``[ ]`` versus ``[x]``, for the same reason;
* sections added after preregistration, such as an acquisition readout, which
  record what happened rather than altering what was promised.

Deliberately, the direction of the exemption is one-way: new sections may be
added, but a preregistered section may not be edited, deleted, or renamed.
Rewriting a hypothesis, loosening a stop rule, or dropping an inconvenient
criterion all still fail, which is the behaviour the guard exists for. Nothing
here makes a preregistration weaker as a scientific commitment; it stops
bookkeeping from being mistaken for one.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

# The plan header metadata block. These fields describe where a plan sits in the
# workflow, not what it promises, and every one of them is meant to move as work
# progresses. They are enumerated rather than pattern-matched so that exempting a
# new field stays a deliberate decision.
LIFECYCLE_HEADER_FIELDS = (
    "**Status:**",
    "**Priority:**",
    "**Blocked By:**",
    "**Blocks:**",
)
STATUS_PREFIX = "**Status:**"
_CHECKBOX = re.compile(r"^(\s*[-*] )\[[ xX]\]")
_SECTION = "## "


# Keys the workspace dependency tooling (project-meta Plan #289) writes into a
# leading YAML block. They record how plans relate, not what a plan commits to,
# so adding or updating them is not drift. Any other key keeps the block in the
# compared preamble.
DEPENDENCY_FRONTMATTER_KEYS = frozenset(
    {"plan_id", "dependencies", "dependency_evidence", "dependencies_reviewed"}
)
_FRONTMATTER_KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):")


def _without_dependency_frontmatter(text: str) -> str:
    """Drop a leading ``---`` block whose top-level keys are all dependency metadata."""

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return text
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return text
    keys = {
        match.group(1)
        for line in lines[1:end]
        if (match := _FRONTMATTER_KEY.match(line))
    }
    if not keys or not keys <= DEPENDENCY_FRONTMATTER_KEYS:
        return text
    return "\n".join(lines[end + 1:])


class PreregistrationDriftError(ValueError):
    """A preregistered section was edited, deleted, or renamed."""


def _normalize(line: str) -> str:
    """Blank out the parts of a line whose whole purpose is to change."""

    for field in LIFECYCLE_HEADER_FIELDS:
        if line.startswith(field):
            return f"{field} <lifecycle>"
    return _CHECKBOX.sub(r"\1[ ]", line)


def plan_sections(text: str) -> dict[str, str]:
    """Split a plan document into ``## heading`` to normalized body."""

    sections: dict[str, str] = {}
    heading = "<preamble>"
    body: list[str] = []
    for raw in _without_dependency_frontmatter(text).splitlines():
        if raw.startswith(_SECTION):
            sections[heading] = "\n".join(body).strip("\n")
            heading = raw[len(_SECTION):].strip()
            body = []
        else:
            body.append(_normalize(raw))
    sections[heading] = "\n".join(body).strip("\n")
    return sections


@dataclass(frozen=True)
class PlanDrift:
    """What changed in a plan document since its preregistration."""

    removed: tuple[str, ...]
    modified: tuple[str, ...]
    added: tuple[str, ...]

    @property
    def violates_preregistration(self) -> bool:
        """Only removal or modification of a preregistered section counts."""

        return bool(self.removed or self.modified)


def compare_plan_document(frozen_text: str, current_text: str) -> PlanDrift:
    """Report how a plan document changed relative to its preregistration."""

    frozen = plan_sections(frozen_text)
    current = plan_sections(current_text)
    removed = tuple(h for h in frozen if h not in current)
    modified = tuple(h for h in frozen if h in current and frozen[h] != current[h])
    added = tuple(h for h in current if h not in frozen)
    return PlanDrift(removed=removed, modified=modified, added=added)


def assert_plan_document_preregistered(
    frozen_text: str,
    current_text: str,
    *,
    relative_path: str,
) -> PlanDrift:
    """Raise when a preregistered section of a plan document changed.

    Returns the drift so callers can record which sections were added after
    preregistration, which is provenance worth keeping rather than noise.
    """

    drift = compare_plan_document(frozen_text, current_text)
    if not drift.violates_preregistration:
        return drift

    problems = []
    if drift.removed:
        problems.append(f"removed or renamed sections {list(drift.removed)}")
    if drift.modified:
        problems.append(f"edited sections {list(drift.modified)}")
    raise PreregistrationDriftError(
        f"preregistered contract drift: {relative_path}: " + "; ".join(problems)
    )


# Execution-state fields on a work unit. A work graph records both what was
# promised - unit scope, dependencies, acceptance criteria - and how far it has
# got. Only the latter is allowed to move, and it is enumerated rather than
# pattern-matched so that adding a new mutable field is a deliberate decision
# somebody has to make here.
WORK_UNIT_LIFECYCLE_FIELDS = frozenset(
    {"status", "updated_at", "record_version", "claimability"}
)


# Readiness carries its own execution state. ``approvals`` is handled
# separately: sign-offs accumulate as work is reviewed, so the list may grow,
# but an entry that was already recorded may not be removed or rewritten.
READINESS_LIFECYCLE_FIELDS = frozenset({"status"})
APPROVALS_FIELD = "approvals"


def _strip_unit(unit: Any) -> Any:
    if not isinstance(unit, dict):
        return unit
    stripped = {
        key: value
        for key, value in unit.items()
        if key not in WORK_UNIT_LIFECYCLE_FIELDS
    }
    readiness = stripped.get("readiness")
    if isinstance(readiness, dict):
        stripped["readiness"] = {
            key: value
            for key, value in readiness.items()
            if key not in READINESS_LIFECYCLE_FIELDS and key != APPROVALS_FIELD
        }
    return stripped


def _unit_approvals(graph: Any) -> list[list[Any]]:
    """Approval lists per unit, in order, for an append-only comparison."""

    if not isinstance(graph, dict) or not isinstance(graph.get("units"), list):
        return []
    out: list[list[Any]] = []
    for unit in graph["units"]:
        readiness = unit.get("readiness") if isinstance(unit, dict) else None
        approvals = readiness.get(APPROVALS_FIELD) if isinstance(readiness, dict) else None
        out.append(list(approvals) if isinstance(approvals, list) else [])
    return out


def _without_unit_lifecycle(graph: Any) -> Any:
    """Strip execution state so a work graph compares on what it promised."""

    if not isinstance(graph, dict):
        return graph
    units = graph.get("units")
    if not isinstance(units, list):
        return graph
    return {**graph, "units": [_strip_unit(unit) for unit in units]}


def assert_work_graph_preregistered(
    frozen_bytes: bytes,
    current_bytes: bytes,
    *,
    relative_path: str,
) -> None:
    """Raise when a work graph changed in anything but execution state.

    Unparseable JSON falls back to an exact byte comparison rather than being
    waved through: a graph that cannot be read is not a graph that can be
    shown to be unchanged.
    """

    try:
        frozen = json.loads(frozen_bytes.decode("utf-8"))
        current = json.loads(current_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        if frozen_bytes != current_bytes:
            raise PreregistrationDriftError(
                f"preregistered contract drift: {relative_path} (unparseable JSON)"
            ) from None
        return
    if _without_unit_lifecycle(frozen) != _without_unit_lifecycle(current):
        raise PreregistrationDriftError(
            f"preregistered contract drift: {relative_path}: work graph changed "
            "in something other than unit execution state"
        )
    # Sign-offs may accumulate; one already recorded may not be removed or
    # rewritten, so the frozen list must remain a prefix of the current one.
    for index, (was, now) in enumerate(
        zip(_unit_approvals(frozen), _unit_approvals(current))
    ):
        if now[: len(was)] != was:
            raise PreregistrationDriftError(
                f"preregistered contract drift: {relative_path}: unit {index} "
                f"approvals were altered rather than appended to "
                f"({was!r} is not a prefix of {now!r})"
            )


def is_work_graph(relative_path: str) -> bool:
    """Whether a preregistered path is a work graph with unit execution state."""

    return relative_path.endswith(".work-graph.json")


def is_plan_document(relative_path: str) -> bool:
    """Whether a preregistered path is a lifecycle-bearing plan document.

    Everything else - work graphs, source packets, theory files, inference
    designs - keeps an exact byte comparison. Only the plan narrative has a
    lifecycle that legitimately edits it in place.
    """

    return relative_path.startswith("docs/plans/") and relative_path.endswith(".md")
