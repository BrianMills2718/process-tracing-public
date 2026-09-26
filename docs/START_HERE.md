---
doc_role: canonical_orientation
authority: canonical
status: active
created: 2026-09-08
updated: 2026-09-24
---

# Start Here — Process Tracing

Read this file before changing the repository. The project is in a **finish-and-validate phase**, not a feature-development phase.

## What this project is

`process_tracing` is an experimental computational framework for rigorous within-case causal inference. It turns a bounded causal question and source corpus into explicit rivals, observable implications, diagnostic evidence, source criticism, temporal mechanisms, uncertainty, alternative explanations, and source-steppable claims.

LLMs own semantic judgment. Deterministic code owns IDs, hashes, provenance, validation, budgets, lineage, math, and fail-closed orchestration. All semantic calls go through `pt/llm.py` / governed `llm_client`.

## Where we are

The backend is already large and mature: roughly 69k physical lines in `pt/`, 43k test lines, and 162k tracked Python lines overall. Do **not** expand architecture without evidence that a missing capability blocks the external control or demo.

The two historical blockers were:

1. **non-convergence / call amplification** — tiny corpora could trigger hundreds of review calls and tens of millions of prompt tokens;
2. **lack of a clear source-steppable user experience** — the inference machinery existed, but the path from conclusion back to evidence was not yet demo-simple.

Plan 046 removed the *cause* of the first failure class on its bounded mechanism-audit path: one discovery audit, one frozen defect inventory, at most one repair, one closed-world verification, then `accepted` or `blocked`. The critic can no longer move the defect boundary. The Romania strong-judge canary completed in 3 semantic calls after mechanism construction, resolving 9/9 frozen defects with no protected-stage regressions.

Two gaps remain, and they are now on the critical path (Brian, 2026-09-24):

- **The repair is targeted.** Since Plan 050 Slice A the one repair returns operations on exactly the frozen defects (revise, insert, split a composite stage), and code carries every other stage and edge forward (`pt/pass_mechanism_targeted_repair.py`). Its composition rules run as response validation, so a broken rule goes back to the model within the call's bounded retry budget. The Romania replay (2026-09-25, r10) was accepted: 11/11 frozen defects resolved, both protected stages preserved. A discovery audit, repair or verifier that still fails validation after its bounded correction blocks the audit (repair and verifier failures keep their lineage on disk). On the normal route with a single-outcome question, Romania's mechanism audit was accepted (2026-09-25); the run then blocked at the central claim review on mechanism edge prose, which still has no audited repair path (PT-PORT-017). That path now exists (bounded re-audit with the flagged claims as constraints); on the Romania replay one round cleared the original blockers but introduced two new overstated edges.
- **The bounded path is opt-in.** The normal pipeline/host route still uses the legacy recursive mechanism-audit consumer.

- **The claim-review gate has no repair on the normal route.** A blocked central claim review ends the run (`pt/pipeline.py:2134-2148`); the surgical prose repair and carry-forward re-review exist only on the hosted route and a standalone script. Both 2026-09-23 PsychosisBank runs passed the mechanism audit and blocked at this gate or at rival partition.

[Plan 051](plans/051_bounded_terminal_claim_repair_normal_route.md) closes the claim-review gap first; [Plan 050](plans/050_targeted_repair_and_normal_route_bounded_audit.md) closes the mechanism-audit gaps. Both before CONTROL-002.

## Current critical path

The immediate target is **v1 demo readiness**, defined narrowly as:

> bounded convergence + one external scholarly-control validation + a clean source-steppable UI.

Ordered path (Brian, 2026-09-24):

```text
Plan 051  bounded terminal claim repair in the normal route (mostly wiring existing code)
  -> Plan 050  targeted mechanism repair, then bounded audit in the normal route
  -> Plan 049  CONTROL-002 bounded Luna recovery (cheap one-doc, then 2-5-doc ladder)
  -> Plan 047  CONTROL-002 blind run, hash freeze, Toman comparison
  -> Plan 048  source-steppable demo UI
```

[Plan 051](plans/051_bounded_terminal_claim_repair_normal_route.md) is complete (2026-09-24). The active execution plan is [Plan 050](plans/050_targeted_repair_and_normal_route_bounded_audit.md), then [Plan 049](plans/049_control002_bounded_luna_recovery.md); [Plan 047](plans/047_external_control_validation_and_demo_freeze.md) is blocked by both. The portfolio's two-pillar synthesis demo, which chained qualitative coding into Process Tracing, is paused until this path completes.

### CONTROL-002 — external scholarly control

Approved control: Murat Toman (2025), *Assessing CIA Intelligence on Türkiye During the Cuban Missile Crisis*. The published article is a held-out scholarly reconstruction; the blind model sees only the frozen primary-source corpus.

Frozen blind research question:

> How did U.S. intelligence assessments and allied reactions shape decision-making over the Jupiter missiles in Türkiye and Italy during the Cuban Missile Crisis and its aftermath?

Control root:

`/home/brian/projects/data/process_tracing/control_002_cuban_jupiter/`

Model-facing Corpus A:

`raw/corpus_a_cia/CIA_112_documents_model_facing_pages_23-354.txt`

SHA-256: `cabcabf2c7f5ea5f7071d0452dd5b82baa38c9dc701170332cecc22a9a7e8c8e`

The Toman answer key and Corpus-B FRUS/NSA extension remain sealed until a terminal blind result is hash-bound.

### Blind-run history

- **A1:** original Terra Medium run reached Pass-1 chunk 21, then repeatedly failed structured JSON. Paid blind spend: `$1.500366`. Preserve as technical failure evidence; do not reroll it into a success.
- Investigation found a real `llm_client` Responses transport defect: explicit `max_tokens` was dropped instead of forwarded as `max_output_tokens`. The minimal fix descends directly from the original runtime revision.
- Fixed `llm_client`: `3da87cb10d38f66748668883f4ffdc669ce0d29f`.
- `process_tracing` runtime-pin branch: `12acdb307c421d0c1a0aa113294362e6f31c6b48`.
- CONTROL-002 semantic execution should use an exact clean worktree/detached checkout at `12acdb3…`; later handoff documentation commits must not change the code revision recorded by the frozen runner.
- **A2 route experiment:** DeepSeek High extraction + MiniMax grounding repair. It completed chunks 1–2 but showed repeated empty/invalid responses and multi-minute stalls by chunk 3. Terminated intentionally. Cost `$0.022022281604`; preserve the termination record.
- Remaining blind-run allowance under the original `$10` cap: `$8.477611718396`.

## Exact next move

Plan 051 slice A is built (2026-09-24): `run_pipeline` and the CLI now repair a blocked claim review with at most `--terminal-repair-attempts` surgical rounds (default 1), and the claim reviewer refuses to re-judge unchanged, previously accepted text. Its canary on the retained 2026-09-23 PsychosisBank blocked result accepted after one round: 3 targets patched, 18 carried, $0.0087 ([evidence](evaluations/plan051_psychosisbank_canary/README.md)). Plan 050 slice A is built (2026-09-24): the bounded mechanism audit's one repair now changes only the frozen defects, including inserting missing stages, and code carries everything else forward. Replayed on the saved Brumaire audit, it was accepted in one repair: 5/5 defects resolved, 7/7 protected stages preserved, $0.017 ([evidence](evaluations/plan050_brumaire_targeted_repair/README.md)). The Romania comparison ran on 2026-09-25 on a Romania run found on the laptop and met neither criterion: the bounded replay failed schema validation in the targeted repair twice, and the normal-entrypoint rerun blocked at the partition gate before the mechanism audit ([evidence](evaluations/plan050_romania/README.md)). Plan 050 slice B is built too: `--mechanism-audit-route bounded` (default `legacy`) runs the bounded audit through the normal entrypoint. Two PsychosisBank runs published end to end ([evidence](evaluations/plan050_normal_route_psychosisbank/README.md)), and the CONTROL-002 contract now uses the bounded route. The Romania comparison is still owed. [Plan 049](plans/049_control002_bounded_luna_recovery.md) slices A–C are built (2026-09-25): extraction selects a typed span and never calls a model to repair an anchor, the edge prompt is always compact, every call reserves its worst-case cost before dispatch, and the repository declares zero fallbacks. Its paid canary is blocked before spend: the `process_tracing` project is over its $2 monthly `llm_client` allowance, and raising `LLM_CLIENT_PROJECT_MONTHLY_BUDGET` is Brian's call ([evidence](evaluations/plan049_bounded_luna_recovery/README.md)). Once raised, run the recorded document-60 canary.

After Plans 051, 050 and 049, run **A3** under Plan 047:

- fixed runtime above;
- Corpus A only;
- exact frozen research question;
- Terra Medium as the primary semantic/extraction route;
- MiniMax M3 as quote-anchor repair and bounded failover only if a specific extraction call exhausts normal retries;
- no optional critic/refinement;
- no answer-key access;
- no Corpus B;
- no web acquisition;
- preserve `blocked`, `indeterminate`, technical failure, and budget exhaustion as legitimate terminal outcomes.

If the host dies, exact-resume completed calls. Do not repay or silently reroll them. If one extraction call terminally fails, use a bounded stage-specific fallback rather than changing the whole corpus route.

When A3 terminates, hash `result.json` **before** opening the answer key. Then perform the frozen scholar-vs-system comparison in Plan 047. Only failures demonstrated by that comparison justify backend changes.

## Do not get distracted by

- broad provider benchmarking;
- generic expert scoring without a published-paper/source-material control;
- new audit layers;
- numerical/Bayesian calibration work;
- revolution-specific feature work;
- a UI rewrite before the terminal CONTROL-002 artifact exists.

## After the control

If the blind comparison is reasonably strong, freeze the backend as a v1 experimental research prototype and execute Plan 048. The UI should expose the research question, rivals, key evidence, support/weakening relationships, mechanism chronology, unresolved contradictions, source limitations, synthesis, and one-click source drill-down. Reuse the existing workbench/report surfaces rather than building a new product stack.

## Read in this order

1. this file;
2. [`GOAL.md`](GOAL.md);
3. [`CURRENT_STATUS.md`](CURRENT_STATUS.md);
4. [Plan 051](plans/051_bounded_terminal_claim_repair_normal_route.md), then [Plan 050](plans/050_targeted_repair_and_normal_route_bounded_audit.md), then [Plan 049](plans/049_control002_bounded_luna_recovery.md);
5. [Plan 047](plans/047_external_control_validation_and_demo_freeze.md);
6. [`VALIDATION.md`](VALIDATION.md);
7. [`CONCERNS.md`](CONCERNS.md);
8. [Plan 048](plans/048_demo_source_steppable_ui.md) only after Plan 047 reaches a terminal comparison.

## Operational commands

```bash
make bootstrap      # first time on a machine: creates .venv and provisions the pinned llm_client runtime
make runtime-check
make check
```

`make runtime-check` fails with `.venv/bin/python: No such file or directory` until `make bootstrap` has run (observed 2026-09-24 on the canonical checkout).

Use a claimed worktree for changes. Store durable run evidence under `~/projects/data/process_tracing/`. Preserve failed artifacts and exact hashes. Never open the sealed answer key before the blind result is finalized.

## Safe current claim

> Process Tracing is a provenance-first, method-aware AI causal-research system with substantial engineering evidence and a demonstrated bounded-convergence protocol. Its next claim boundary is external validation against a published scholarly process-tracing reconstruction using substantially the same primary-source corpus.
