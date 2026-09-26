# Fresh-session handoff: human-reviewable case determinations

Paste the text below into a fresh session in `/home/brian/code`.

---

You are continuing work on `/home/brian/projects/process_tracing`.

## Primary objective

Implement Plan 045: make the AI determinations in completed revolution cases
easy for a professor to review. The goal is not to expose hidden model
chain-of-thought. The goal is a typed, source-steppable analytic review:

1. What was determined?
2. What evidence and reasoning support it?
3. What is the strongest alternative?
4. What remains uncertain or source-limited?
5. What evidence could change the judgment?

The canonical plan is:

`/home/brian/projects/process_tracing/docs/plans/045_human_reviewable_case_determinations.md`

Read that plan completely before changing code.

## Governing context

- Repository authority: `/home/brian/projects/process_tracing/CLAUDE.md`
- Current mutable status: `docs/CURRENT_STATUS.md`
- Ten-case research vertical: `docs/plans/044_ten_case_revolution_mvp.md`
- Deferred numerical-validity authority: `docs/plans/043_likelihood_validity_and_inference_stress_tests.md`
- Do not describe comparative support as probability of historical truth.
- Preserve exact source anchors, claim ceilings, source limits, and explicit nonclaims.
- Do not make calibration a prerequisite for this reviewability slice; it is post-MVP.

## Current observed product gap

The backend full-case contract already contains most review material: question
answers, rival appraisals, evidence tests, stages, causal edges, source
criticism, conclusion, fragility, claim ceiling, unresolved transitions, and next
evidence. The workbench currently makes the detailed full case primarily
available through `Inspect full study JSON`, so the information is technically
present but not easy to review.

Relevant implementation surfaces:

- `pt/revolution_full_case.py`
- `pt/revolution_full_case_projection.py`
- `pt/workbench.py`
- `pt/templates/workbench.html`
- `tests/test_revolution_full_case.py`
- `tests/test_workbench.py`
- `tests/test_revolution_full_case_projection.py`

## Required product shape

Use one narrative review page, not a set of equal-weight tabs. The first
viewport must show the frozen question, outcome boundary, qualified conclusion,
uncertainty/fragility, audit status, and what the result does not establish.

Then progressively disclose:

- determination cards with status, answer, exact anchors, strongest alternative,
  limits, and change condition;
- rival comparison with disposition and strongest challenge;
- stage-to-stage causal trace distinguishing observed sequence from supported
  causation;
- edge-level alternative transmission/common-cause reasoning and missing tests;
- uncertainty, source/dependence limits, next evidence, and explicit nonclaims;
- separate procedural audit receipt.

Raw JSON may remain an advanced provenance action but cannot be the primary
review path.

## Minimal contract additions

Do not add a generic free-text reasoning field. Add only fields that are missing
from existing typed concepts, likely:

- relationship-level evidence anchors;
- relationship-level source limit/uncertainty;
- normalized relationship review status where necessary;
- explicit change condition where no existing missing-discriminator field applies.

Older accepted artifacts must remain readable through explicit compatibility
defaults. The projection must never invent reasoning absent from the source
artifact.

## Execution order

1. Inspect `git status --short`, active claims, and the exact plan.
2. Freeze projection contract and fixtures.
3. Add only the minimal schema fields required by the plan.
4. Add a versioned API/view-model projection.
5. Render the narrative case review and progressive source-context disclosure.
6. Add contested/unresolved/unanchored filters and professor walkthrough mode.
7. Run focused tests, then a fresh-browser technical walkthrough.
8. Update `docs/CURRENT_STATUS.md` only with observed evidence.
9. Produce a fresh reviewer handoff and request an unfamiliar-professor
   comprehension check; do not coach the reviewer first.

## Acceptance test

From a fresh browser state, a professor must be able to answer without raw JSON:

- What question was tested?
- What did the system conclude?
- Which evidence supports it?
- What is the strongest alternative?
- What remains uncertain?
- What evidence would change the result?
- What does the system explicitly refuse to claim?

Technical and human-comprehension results must be reported separately. An audit
pass is not historical validation.

## Important current-state caution

Do not assume that every catalogued case is equally depth-complete merely from
the catalog. Use the current depth fields and durable artifacts. Keep compact,
blocked, and depth-complete statuses truthful in the UI.

## First action

Read Plan 045, inspect the current full-case projection/API/template code, and
write the smallest valid projection fixture before implementing UI changes.

---
