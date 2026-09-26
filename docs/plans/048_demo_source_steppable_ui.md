---
plan_id: "process_tracing#48"
dependencies: ["process_tracing#47", "process_tracing#49"]
dependency_evidence:
  "process_tracing#47": "**Blocked By:** Plan 047 terminal scholarly comparison"
  "process_tracing#49": "**Blocks:** Plan 047 scholarly comparison and Plan 048 demo"
dependencies_reviewed: "2026-09-15"
---
# Plan #048: Demo Source-Steppable UI

**Status:** Planned / blocked
**Type:** implementation
**Priority:** High after Plan 047
**Blocked By:** Plan 047 terminal scholarly comparison
**Blocks:** v1 demo milestone

---

## Gap

**Current:** The repository already has `report.html`, a workbench/trace host, source anchors, mechanism graphs, staged artifacts, and researcher-facing surfaces. The system is powerful but the demo journey exposes too much internal machinery and does not yet make the causal argument immediately legible.

**Target:** A minimal, polished, source-steppable demo that lets a new user understand the question, rivals, evidence, mechanism, uncertainty, and conclusion, and navigate every material claim back to its source passage.

**Why:** Once the backend passes the external scholarly control, usability—not more causal architecture—is the main blocker to a compelling demonstration.

---

## Non-goals

- no new inference methodology;
- no new audit layer;
- no new backend service unless the existing workbench cannot expose a required artifact;
- no generic QDA/codebook features;
- no production authentication/multi-user platform;
- no numerical-probability dashboard;
- no visual redesign that obscures blocked/indeterminate/source-limited outcomes.

---

## References to reuse

- existing `report.html` renderer and source anchors;
- `pt.trace_host` / current workbench server;
- Plans 005, 023, 044, and 045 for retained researcher-flow/UI evidence;
- `pt_export_v2.json` where a stable consumer projection is required;
- CONTROL-002 terminal artifact from Plan 047 as the primary demo fixture.

Do not build a parallel frontend stack before inspecting these surfaces.

---

## Minimum demo journey

The default view should answer six questions quickly:

1. **What are we trying to explain?** Research question, case/window, source scope, terminal status.
2. **What are the serious explanations?** Rival cards with short causal propositions and relationships.
3. **What evidence matters?** Ranked/organized evidence ledger showing support, weakening, nondiagnostic status, source identity, and caveats.
4. **What happened through time?** Mechanism/timeline view separating observed sequence, supported causation, contested causation, and unresolved links.
5. **What is the conclusion?** Qualified synthesis, strongest surviving alternative, source/claim limits, unresolved contradictions.
6. **Why should I trust a claim?** One-click path from any material conclusion/mechanism edge/evidence item to exact source text and provenance.

Internal audit details should be available on demand, not dominate the default journey.

---

## UX requirements

- use plain-language labels before schema names;
- never display experimental comparative support as probability of truth;
- make `blocked`, `indeterminate`, and `source_limited` visually first-class;
- keep model/provider/cost details available in an audit panel rather than headline UI;
- show source-quality/coverage warnings adjacent to conclusions they limit;
- preserve exact IDs/hashes behind the UI for reproducibility;
- support a clean read-only demo mode from a frozen result artifact;
- load CONTROL-002 without requiring live model calls.

---

## Plan

1. Inventory existing workbench/report components against the minimum demo journey.
2. Implement the smallest read-only source-steppable CONTROL-002 experience by reusing existing surfaces.
3. Add negative-state and source-drill-down tests, then run a fresh-reader walkthrough.
4. Freeze the demo path and update reviewer documentation.

---

## Implementation sequence

1. Inventory current workbench/report components against the six-question journey.
2. Delete/hide redundant demo surfaces before creating new ones.
3. Build the minimum read-only CONTROL-002 journey using existing artifacts.
4. Add direct source drill-down from evidence, mechanism edges, and synthesis claims.
5. Add a compact audit/details drawer for model, cost, runtime, coverage, hashes, and unresolved gates.
6. Verify blocked/indeterminate fixture rendering as a negative-control UX.
7. Run a fresh-reader walkthrough: the user should explain the causal argument and identify its strongest source limitation without reading repository docs.
8. Freeze screenshots/demo instructions and update reviewer walkthrough.

---

## Likely files affected

Determine exact ownership after the component inventory. Prefer existing workbench/report modules and tests. Do not touch inference modules unless a required display field is genuinely absent from the existing artifact/export contract.

---

## Required tests

- read-only frozen result loads without model calls;
- source drill-down resolves exact evidence/source anchors;
- qualified mechanism edge types render distinctly;
- source/claim limits cannot be hidden by missing optional UI data;
- blocked/indeterminate/source-limited results render honestly;
- experimental numerical support is not labeled probability/truth confidence;
- existing report/workbench tests remain green.

---

## Acceptance criteria

- [ ] CONTROL-002 terminal result is the primary demo fixture.
- [ ] A new user can move question → rivals → evidence → mechanism → synthesis → source without repository knowledge.
- [ ] Every material displayed claim has source/provenance drill-down or is explicitly labeled interpretive/unresolved.
- [ ] Source limitations and strongest alternative are visible without opening an audit/debug view.
- [ ] No live LLM call is required for the demo.
- [ ] Negative terminal states are understandable and not visually treated as errors to rerun.
- [ ] Full relevant UI/report/workbench tests pass.
- [ ] `REVIEWER_WALKTHROUGH.md` contains a short reproducible demo path.
