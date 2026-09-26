---
plan_id: "process_tracing#45"
dependencies: ["process_tracing#44"]
dependency_evidence:
  "process_tracing#44": "**Blocked By:** Plan 044's existing full-case and hosted research vertical"
dependencies_reviewed: "2026-09-15"
---
# Plan 045: Human-Reviewable Case Determinations

**Status:** In Progress — typed review/API/UI vertical browser-observed; unfamiliar-professor comprehension pending
**Type:** implementation
**Priority:** Critical
**Blocked By:** Plan 044's existing full-case and hosted research vertical
**Blocks:** Professor comprehension review and defensible-use MVP sign-off

---

## Gap

**Current:** The full-case contracts already retain most of the material a
human needs to audit an AI determination: statuses, exact evidence anchors,
alternative readings, source criticism, causal-edge alternatives, unresolved
transitions, claim ceilings, fragility, and next evidence. The workbench's
full-case route, however, primarily exposes an `Inspect full study JSON` action.
This makes the evidence technically available but not easy to review in a
professor-facing journey.

The review must also preserve the distinction between substantive analysis and
procedural validation. An accepted audit means the artifact satisfies its
contract; it does not establish historical truth or calibrated numerical
validity.

**Target:** A professor can open a completed case and answer, without reading
raw JSON: what question was tested, what was concluded, which evidence supports
it, what the strongest alternative is, what remains uncertain, what could
change the judgment, and what the system explicitly does not claim.

**Why:** Human review is the remaining MVP comprehension gate. The product's
value depends on making AI judgments inspectable and contestable, not merely
well-typed internally.

---

## Scope and non-goals

### In scope

- a versioned human-review projection over `FullCaseStudy/v1`;
- small contract additions where an existing review concept is missing;
- a narrative case-review surface with progressive evidence disclosure;
- filters for contested, unresolved, and unsupported-or-unanchored items;
- a compact professor walkthrough mode;
- technical and comprehension acceptance evidence;
- a paste-ready fresh-session handoff.

### Not in scope

- exposing private model chain-of-thought;
- recalibrating LLM likelihood/evidentiary scores (Plan 043 remains post-MVP);
- redesigning the five-stage methodology;
- changing frozen case selection, source packets, or accepted case lineage;
- turning an audit pass into a claim of historical truth;
- a general document-management, account, or annotation platform.

---

## Review contract

Every displayed determination must be expressible through the same five-part
review grammar:

1. **Determination** — what status or conclusion is recorded?
2. **Basis** — which evidence proposition, interpretation, and exact anchors support it?
3. **Alternative** — what is the strongest rival or alternative reading?
4. **Uncertainty** — what is contested, unresolved, source-limited, or fragile?
5. **Change condition** — what missing discriminator or new evidence could change it?

This is a structured analytic justification, not a request for hidden reasoning
traces. The projection must not invent explanations that are absent from the
typed study artifact.

### Required projection sections

- frozen question, outcome boundary, and boundary consequence;
- overall conclusion, leading rivals, strongest surviving alternative, and claim ceiling;
- the eight common question answers;
- rival appraisals and relationship appraisals;
- evidence tests with status, proposition, rival-relative interpretation,
  strongest alternative, source criticism, missing discriminator, and anchors;
- mechanism stages and edges, including alternative transmission, common cause
  or no-link reasoning, and missing tests;
- unresolved transitions, fragility, source/dependence limits, and explicit nonclaims;
- next-evidence agenda and the decision each item could change;
- separate procedural audit disposition, rationale, and receipt metadata.

### Minimal schema additions

Add only fields that express existing review obligations rather than a generic
free-text reasoning field:

- relationship-level `evidence_anchor_ids`;
- relationship-level source limit or uncertainty field;
- normalized review status where a relationship currently has only a narrative
  disposition;
- explicit `change_condition` where an existing `missing_discriminator` or
  equivalent is not available.

Existing fields remain authoritative for question answers, rival appraisals,
evidence tests, stages, edges, source criticism, conclusions, and next evidence.
Backward-compatible defaults are required for older accepted artifacts.

---

## User experience

The primary case view is one narrative surface, not a set of equal-weight tabs.
Raw JSON remains an advanced provenance action.

### 1. Review header

Show in the first viewport:

- case name and frozen question;
- frozen outcome coding and boundary consequence;
- one-sentence qualified conclusion;
- fragility/uncertainty wording;
- audit status;
- a concise “does not establish” statement.

### 2. Determination cards

For each major question, display status, answer, evidence anchors, strongest
alternative, limits, and change condition. Source passages and source criticism
open inline or in a clearly labeled detail panel.

### 3. Rival comparison

For each rival, show disposition, supporting/weakening findings, strongest
challenge, source limit, and unresolved issues. Preserve the distinction between
weakened, unresolved, not testable, and merely not distinguished.

### 4. Causal trace

Render the mechanism as a readable stage-to-stage sequence. Every stage and edge
must show its status, anchors, rival-relative interpretation, alternative
transmission/common-cause explanation, and missing test.

### 5. Uncertainty and research agenda

Collect unresolved transitions, contested findings, dependence/source limits,
fragility, claim ceiling, highest-value next evidence, and explicit nonclaims in
one review section.

### 6. Audit receipt

Keep audit disposition, failed/passed checks, repair history, model/version,
artifact hashes, and reproducibility details visibly separate from substantive
interpretation.

### Review controls

- show only contested and unresolved items;
- show items without exact anchors;
- expand all alternatives;
- open source context;
- copy a concise review summary.

The default view must already be understandable without these controls.

### Professor walkthrough mode

Provide a compact guided route:

1. question and boundary;
2. conclusion;
3. strongest rival;
4. one evidence test;
5. causal trace;
6. uncertainty and next evidence.

This route is a presentation aid, not a different analytical result.

---

## Implementation slices

### Slice A — Freeze the review projection and fixtures

**State:** fully specifiable now

Define the typed projection and add positive, legacy-compatible, missing-anchor,
and malformed fixtures. Prove that every displayed determination can be traced
back to the source study artifact.

### Slice B — Add minimal contract fields

**State:** fully specifiable now

Add relationship anchors/limits and normalized change-condition coverage only
where the current contracts lack an existing equivalent. Preserve older artifacts
through explicit defaults and fail closed on contradictory values.

### Slice C — Build the API projection

**State:** fully specifiable now

Expose a versioned human-review payload from the existing full-case API seam.
Keep raw study JSON and procedural receipt metadata available as advanced detail,
but do not make consumers reconstruct the review model themselves.

### Slice D — Render the narrative case review

**State:** fully specifiable now

Replace the primary full-case JSON action with the structured review surface.
Implement progressive source-context disclosure, status styling, and the
contested/unresolved/unanchored filters.

### Slice E — Add professor walkthrough mode

**State:** fully specifiable now

Implement the six-step compact route and a copyable review summary. It must
deep-link into the same case-review sections rather than fork the data model.

### Slice F — Verify technical behavior and comprehension

**State:** exploration_required for human comprehension

Run focused contract/API/template tests and one fresh-browser walkthrough. Then
give an unfamiliar professor only the canonical entry point and ask:

- What is this artifact?
- What did it conclude?
- What supports that conclusion?
- What is the strongest alternative?
- What remains uncertain?
- What could change the result?

Do not coach the reviewer before collecting the first answers.

---

## Acceptance and disproof

The plan passes only if:

- no raw JSON is required for the six core review questions;
- every substantive determination exposes status, basis, alternative,
  uncertainty/limits, and evidence or a truthful not-testable explanation;
- every positive or contested claim reaches an exact anchor and contextual
  source criticism in at most two user actions;
- causal sequence is visibly distinguished from supported causation;
- audit acceptance is visibly distinct from historical validity;
- unavailable or missing evidence is presented as a limitation, not silently
  converted into support;
- the professor can identify the next review action and recognize completion;
- a fresh reviewer can restate the product and its central limitation without
  insider vocabulary.

Disproof includes any invented rationale, an unanchored positive claim shown as
supported, a raw-JSON-only path, a UI that makes compact and depth-complete
cases appear equivalent, or a reviewer who reasonably interprets comparative
support as probability of historical truth.

---

## Files and authorities

Expected implementation surfaces:

- `pt/revolution_full_case.py` — full-case source contract;
- `pt/revolution_full_case_projection.py` — projection contract;
- `pt/workbench.py` — API/view-model seam;
- `pt/templates/workbench.html` — narrative review and walkthrough UI;
- `tests/test_revolution_full_case.py` — contract and validation coverage;
- `tests/test_workbench.py` — API/view-model coverage;
- `tests/test_revolution_full_case_projection.py` — projection fixtures;
- `docs/CURRENT_STATUS.md` — update only after observed implementation evidence;
- `docs/plans/CLAUDE.md` — plan index and lifecycle status.

The canonical ten-case methodology remains Plan 044. Plan 043 remains the
authority for deferred numerical validity and calibration claims.

---

## Notes and future versions

The MVP can be human-reviewable without calibrated probabilities. Public wording
must continue to use comparative evidentiary support/experimental scores and
qualified uncertainty. Future versions may add contextual-window requirements,
contamination tests, dependence graphs, split/merge sensitivity, probabilistic
source silence, and benchmark-based calibration; those are not silently implied
by this plan.
