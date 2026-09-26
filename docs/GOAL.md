---
doc_role: active_goal
authority: canonical_for_current_goal
status: active
created: 2026-08-14
updated: 2026-09-24
supersedes: professor-reviewable-process-tracing-mvp-as-primary-goal
---

# Current Goal — Validate, Freeze, Demo

## Mission

Finish the existing Process Tracing system as a credible **v1 experimental research prototype**. The project already contains the core methodology and substantial engineering machinery. The current goal is not to add breadth; it is to prove that the system can converge, reconstruct a real published process-tracing case from the underlying sources, and present the result in a source-steppable interface.

## Demo-ready milestone

For the present milestone, "done" means all three are true:

1. **bounded convergence** — automatic audit/repair cannot recurse without bound and a real run terminates honestly **through the normal entrypoint**, with a repair that changes only what the frozen defects name;
2. **external scholarly control** — a blind reconstruction from a frozen primary-source corpus is compared against a published process-tracing study using substantially the same source material;
3. **source-steppable UI/UX** — a user can understand the causal argument and navigate every material claim back to its evidence and source limitations.

This is a demo/research-prototype completion boundary, not a claim of general historical truth or universal PhD-level performance.

## Current priority

Brian, 2026-09-24: finish Process Tracing before any further two-pillar synthesis-demo work. In order:

1. [Plan 051](plans/051_bounded_terminal_claim_repair_normal_route.md): bounded terminal claim repair in the normal route (approved and completed 2026-09-24);
2. [Plan 050](plans/050_targeted_repair_and_normal_route_bounded_audit.md): targeted mechanism repair, then Plan 046's bounded audit in the normal route;
3. [Plan 049](plans/049_control002_bounded_luna_recovery.md): CONTROL-002 bounded Luna recovery;
4. [Plan 047](plans/047_external_control_validation_and_demo_freeze.md): run to a terminal scholar-vs-system comparison;
5. if the result is reasonably strong, impose an architecture freeze and execute [Plan 048](plans/048_demo_source_steppable_ui.md).

Do not spend the current milestone on broad model/provider benchmarking, generic expert-scoring exercises, new audit layers, numerical calibration, or unrelated method expansion.

## What is already good enough to stop redesigning

The system already exposes the research acts that matter:

- bounded case/question/outcome;
- explicit rival explanations and predictions;
- source-grounded evidence and source criticism;
- diagnostic appraisal and dependence handling;
- temporal mechanism with qualified links;
- alternative explanations and uncertainty;
- source-steppable synthesis and unresolved-evidence agenda;
- deterministic custody of IDs, hashes, budgets, lineage, and integrity.

Plan 046 provides a finite mechanism-audit protocol. The Romania canary demonstrated convergence on the historical runaway-review failure class. Its repair still regenerates the whole mechanism, and it runs only on an opt-in path; Plan 050 fixes both before the external control, rather than waiting for the control to prove them necessary. The central-claim-review gate has the same shape of problem on the normal route: no repair at all, and a history (Brumaire, 2026-08-18 to 08-20, 28 rounds) of open-world re-review flipping judgments on untouched prose while the closed-world carry-forward sat unused. Plan 051 wires the existing surgical repair and carry-forward into the normal route with a round ceiling.

## Validation standard for this milestone

The preferred control is not a generic benchmark score. It is:

1. a published scholarly process-tracing reconstruction;
2. an openly obtainable primary-source corpus substantially overlapping the paper's evidence base;
3. a blind source-only system reconstruction;
4. a frozen comparison of central mechanism, chronology, conditioning, rivals, omissions, inventions, source criticism, claim calibration, and source→observation→inference traceability.

The paper is an external scholarly reconstruction control, not historical truth.

## Backend freeze rule

After CONTROL-002, change the backend only for defects that are:

- demonstrated by the external comparison;
- required to make the run terminate reliably; or
- required to expose trustworthy artifacts to the demo UI.

Everything else becomes post-v1 work.

## UI objective

The demo UI should make the method legible, not expose every internal schema. A researcher should be able to see:

- the question and terminal status;
- rival explanations;
- key evidence and what it supports/weakens;
- source provenance/quality caveats;
- mechanism chronology and unresolved links;
- strongest surviving alternative;
- final qualified synthesis;
- unresolved evidence needs;
- exact source drill-down for every material claim.

Reuse the existing workbench/report implementation where possible.

## Post-v1 research backlog

After the demo milestone, important but non-blocking research includes typed non-exclusive rival relationships, research-question repair separation, numerical calibration, source-production/dependence calibration, broader judge calibration, additional external controls, and representative user studies.

## Non-claims

The v1 milestone does not establish universal model superiority, calibrated probabilities of historical truth, representative source adequacy, population effects, general autonomous-historian performance, or production-service readiness.
