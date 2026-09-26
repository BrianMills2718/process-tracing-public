---
plan_id: "process_tracing#47"
dependencies: ["process_tracing#49", "process_tracing#50", "process_tracing#51"]
dependency_evidence:
  "process_tracing#49": "**Blocked By:** Plan 049"
  "process_tracing#50": "**Blocked By:** Plan 049, Plan 050 and Plan 051"
  "process_tracing#51": "**Blocked By:** Plan 049, Plan 050 and Plan 051"
dependencies_reviewed: "2026-09-24"
---
# Plan #047: External Control Validation And Demo Freeze

**Status:** Blocked by Plan 050 (targeted repair + normal-route bounded audit) and Plan 049 (bounded Luna recovery)
**Type:** design / evaluation
**Priority:** High
**Blocked By:** Plan 049, Plan 050 and Plan 051
**Blocks:** Plan 048

---

## Gap

**Current:** The process-tracing backend is mature and Plan 046 demonstrated bounded mechanism-audit convergence, but the project still lacks a terminal blind comparison against a published process-tracing study using substantially the same primary-source material. CONTROL-002 A1 exposed a runtime transport defect; A2 showed DeepSeek High is not a stable full-corpus extraction route.

**Target:** Produce one terminal blind CONTROL-002 artifact on the fixed runtime, hash-freeze it before answer-key access, compare it to the held-out Toman paper on a preregistered rubric, and make a binary demo decision: freeze backend for UI or open one bounded corrective plan for demonstrated defects.

**Why:** This is the shortest evidence path from a sophisticated engineering prototype to a credible research demo. Generic benchmarks or expert ratings without a source-matched scholarly control do not satisfy the current validation requirement.

---

## Frozen control

Control ID: `CONTROL-002 — Cuban Missile Crisis / Jupiter Missiles`.

Research question:

> How did U.S. intelligence assessments and allied reactions shape decision-making over the Jupiter missiles in Türkiye and Italy during the Cuban Missile Crisis and its aftermath?

Control root:

`/home/brian/projects/data/process_tracing/control_002_cuban_jupiter/`

Corpus A text:

`raw/corpus_a_cia/CIA_112_documents_model_facing_pages_23-354.txt`

SHA-256: `cabcabf2c7f5ea5f7071d0452dd5b82baa38c9dc701170332cecc22a9a7e8c8e`.

Held-out answer key:

`answer_key/Toman_2025_Assessing_CIA_Intelligence_Turkiye_Cuban_Missile_Crisis.pdf`

**Do not open/read the answer key or its extracted text before a terminal blind result hash exists.** Corpus-B FRUS/NSA extensions are also excluded from blind Run A.

---

## Runtime custody

The A3 contract below is retained as historical custody evidence and is not an
active execution route. A3 exposed prompt amplification, missing pending-call
budget reservation, and an undeclared manual MiniMax fallback. Plan 049 is the
adopted successor: it moves the maintained path to Luna with zero fallback,
typed span identity, compact edge transport, and forecast admission before this
plan resumes. Do not invoke the frozen A3 runner.

A1 process revision: `5a150db5af38a87631386c19551fb215eb7a04dc`.

A1 `llm_client`: `5bd59bb9172cfbd72e483b87f8a1f11b54cdae29`.

Minimal runtime fix: `3da87cb10d38f66748668883f4ffdc669ce0d29f` — direct descendant of A1 runtime; forwards caller output ceilings to Responses API `max_output_tokens`.

Validation branch/pin: `process_tracing` `12acdb307c421d0c1a0aa113294362e6f31c6b48`.

Do not substitute current unrelated `llm_client` main for this control.

Run A3 from an exact clean checkout/worktree at `12acdb307c421d0c1a0aa113294362e6f31c6b48`. The documentation handoff commit that contains this plan is intentionally later than the frozen execution revision and must not be substituted into the run manifest.

---

### Plan 049 amendment to the next A3 run (2026-09-25)

The A3 configuration below records the attempts as run. The next blind run
replaces it, following Plan 049:

- model: `openrouter/openai/gpt-5.6-luna` at medium effort for every stage; no
  fallback model (the repository declares an empty `llm_client_fallbacks.json`
  and `pt/llm.py` rejects MiniMax);
- no grounding-repair model: an extraction item whose quote is not inside its
  selected span is withheld, with no second call;
- `llm_client`: `d54f9294663c7d85b50afd86d4446e48bb262c57` (pre-dispatch
  forecast budget admission and fallback inventory);
- every call reserves its worst-case cost before dispatch, using the per-task
  prompt ceilings in `pt/llm.py`;
- entrypoint: `make run` on a subset or the full corpus, measured with
  `scripts/control002_ladder.py`; the frozen A-series runners are not invoked.

Two things must be settled before dispatch:

- **Monthly allowance.** The shared client caps each project at $2 of model
  spend per calendar month unless `LLM_CLIENT_PROJECT_MONTHLY_BUDGET` is raised.
  September spend was already $3.01 on 2026-09-25, and this run's cap is
  $8.48, so the setting must be raised first.
- **Research question.** On 2026-09-24 the partition audit blocked a
  one-document Luna canary because the frozen question "is not a singular,
  discriminating causal question" (trace `plan049-canary-cia-doc57-r3`). A
  blind run on the same question will likely stop at the same gate.

## Prior blind attempts

### A1 — retained technical failure

- Terra Medium;
- reached extraction chunk 21;
- repeated invalid JSON after normal retries and exact-resume recovery;
- paid spend `$1.500366`;
- successful-call tokens `288,418`;
- answer key remained sealed.

A1 established a transport/reliability defect; it is not a failed historical reconstruction because the pipeline never reached a substantive terminal result.

### A2 — retained route experiment

- fixed runtime;
- DeepSeek V4 Flash High extraction;
- MiniMax M3 grounding repair;
- chunks 1–2 completed, but repeated empty/invalid responses and multi-minute stalls appeared by chunk 3;
- intentionally terminated rather than consume the control budget;
- cost `$0.022022281604`, tokens `58,505`;
- termination record: `runs/control002-blindA2-20260908/termination_record.json`.

A2 does not justify a DeepSeek full-corpus route even though its isolated chunk-21 semantic artifact was strong.

Remaining original blind allowance: `$8.477611718396`.

---

## Plan

1. Freeze and dispatch A3 under the exact runtime/corpus/budget contract below.
2. Preserve a durable terminal blind artifact and hash it before any answer-key access.
3. Unseal Toman only after the blind freeze gate and complete the scholarly comparison rubric.
4. Freeze the backend for Plan 048 if the comparison is reasonably strong; otherwise open exactly one bounded corrective plan for demonstrated defects.

---

## A3 execution contract

### Primary configuration

- `process_tracing`: `12acdb307c421d0c1a0aa113294362e6f31c6b48`;
- `llm_client`: `3da87cb10d38f66748668883f4ffdc669ce0d29f`;
- main model: `gpt-5.6-terra`;
- reasoning effort: `medium`;
- extraction primary: Terra Medium;
- grounding repair: `openrouter/minimax/minimax-m3`;
- aggregate remaining blind cap: `$8.477611718396`;
- partition repairs: 2;
- prediction audit attempts: 0;
- mechanism audit route: `bounded` (Plan 050: one discovery audit, at most one targeted repair of only the frozen defects, one closed-world verification; `mechanism_audit_attempts` does not apply);
- central-claim review: enabled, 1 worker;
- terminal claim repair: `terminal_repair_attempts: 1` on the normal route (Plan 051; surgical prose patch of only the flagged targets, carry-forward enforced). Call ceiling per round: one patch call, plus an inventory call and a review call for each patched target. The PsychosisBank canary took 7 calls and $0.0087 for 3 patched targets;
- optional critic/refinement: disabled;
- no web/source acquisition.

### Failure handling

1. Use normal `llm_client` retries first.
2. If the host/process dies, exact-resume completed semantic calls; never repay them when replay custody can prove equivalence.
3. If one extraction call terminally exhausts retries, allow **one bounded stage-specific MiniMax fallback for that exact extraction task** rather than changing the whole run route. Preserve the failed primary call in lineage.
4. If the same boundary repeatedly fails without new information, terminate and record the failure; do not start an open-ended provider/model benchmark.
5. Budget exhaustion, `blocked`, `indeterminate`, or `source_limited` are legitimate terminal outcomes.

A3 must not silently alter the corpus, research question, answer-key exposure, inference mode, or budget.

---

## Blind freeze gate

Before any answer-key access:

- terminal `result.json` exists or a durable terminal failure record exists;
- hash `result.json` and report if produced;
- record runtime revisions, config hash, runner hash, corpus hash, cost, calls, tokens, and terminal status;
- copy/freeze the comparison rubric below into the control manifest;
- verify Toman/Corpus B were not read by the model-facing runner.

Only after this gate may the answer key be opened.

---

## Scholarly comparison rubric

Compare scholar and system on:

1. central causal reconstruction/mechanism;
2. temporal ordering;
3. conditioning/context;
4. intelligence assessments versus policy/alliance-management effects;
5. Italian versus Turkish divergence where evidenced;
6. rivals/alternative explanations;
7. material omissions;
8. inventions/unsupported causal claims;
9. source criticism and source limitations;
10. empirical versus interpretive classification;
11. uncertainty/claim calibration;
12. source→observation→inference traceability.

Do not score phrase similarity. The goal is causal-reconstruction correspondence and disciplined difference, not imitation of the paper's wording.

---

## Demo acceptance decision

### Freeze backend and proceed to Plan 048 when

- the run terminates within the remaining bound;
- the system recovers the major causal sequence/mechanism at a level reasonably comparable to the published reconstruction;
- there are no uncontrolled material inventions that undermine the argument;
- major divergences are explainable by corpus scope, legitimate interpretation, or explicit uncertainty;
- source drill-down can reconstruct the material inference chain; and
- remaining weaknesses are refinement/backlog issues rather than architecture blockers.

### Open one bounded corrective plan instead when

- the system misses the central mechanism/chronology;
- material causal conclusions are not source-grounded;
- rival/partition structure forces a demonstrably wrong inference;
- recursive non-convergence reappears on the normal route; or
- the final artifact cannot support source-steppable inspection.

No broad redesign based on aesthetics or hypothetical future cases.

---

## Required verification

Before/after any repo change required by this plan:

```bash
make runtime-check
make check
```

For control execution, preserve exact hashes and run evidence under the CONTROL-002 data root.

---

## Acceptance criteria

- [ ] A3 config/runner/corpus/runtime are hash-frozen before dispatch.
- [ ] Blind run reaches a durable terminal state under the remaining budget.
- [ ] Terminal result is hashed before answer-key access.
- [ ] Toman answer key is opened only after the blind freeze gate.
- [ ] Scholar-vs-system rubric is completed and retained.
- [ ] Demo decision is explicit: backend freeze → Plan 048, or one bounded corrective plan.
- [ ] Active docs are updated with the observed result, not optimistic intent.
