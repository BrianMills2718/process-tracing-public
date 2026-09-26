---
doc_role: active_authority
authority: canonical
status: active
created: 2026-07-24
updated: 2026-09-24
last_verified: 2026-09-24
---

# Process Tracing Current Status

Read [`START_HERE.md`](START_HERE.md) first. This file records current observed state; detailed chronology belongs in plans, run artifacts, and Git history.

## Executive status

**Overall:** mature research prototype, now in finish-and-validate mode.

**Backend size:** approximately 69,469 physical Python lines in `pt/`, 42,727 test lines, 32,358 script lines, and 161,740 tracked Python lines overall. Architecture expansion is now a liability unless external validation demonstrates a missing capability.

**Historical blocker:** recursive semantic review previously caused extreme amplification. One retained review path reached 581 calls / ~37.7M prompt tokens from a ~5.8k-token source. Plan 046 introduced a finite discovery→repair→verify mechanism path and the Romania Terra canary converged in 3 semantic calls after mechanism construction.

**Current critical path (Brian, 2026-09-24):** Plan 051 (bounded terminal claim repair in the normal route; complete 2026-09-24) → Plan 050 (targeted repair, then Plan 046's bounded audit in the normal route) → Plan 049 (CONTROL-002 bounded Luna recovery) → Plan 047 (external scholarly validation) → Plan 048 (demo UI). Plan 046's bounded repair re-runs the whole mechanism-construction pass without the prior candidate (`pt/bounded_mechanism_audit.py:125-137`), and the normal route still uses the legacy recursive consumer; both are fixed before CONTROL-002. The 2026-09-23 PsychosisBank run ended at the central-claim-review gate, where the normal route then had no repair. Plan 051 (2026-09-24) wired the hosted route's surgical repair and carry-forward into `run_pipeline`. Replaying that blocked result, one round repaired it.

**Recent external use (2026-09-23):** the portfolio synthesis goal ran Process Tracing from the Mixed Methods Workbench on a three-document PsychosisBank case. Both attempts blocked: one at the rival partition (`blocked_partition`), one at terminal claim review (`blocked_publication`, unsupported claims). Evidence: Workbench `examples/runs/psychosisbank-synthesis-20260923/connected_run_receipt.json`. A Brumaire PT packet was added (#192), but no PT run consumed it, because the upstream QC step was rejected. That demo goal is now paused.

## Public static replay

The accepted 18 Brumaire report is publicly available at
<https://brianmills.dev/process-tracing/> as Cloudflare Worker version
`f999d0fe-7200-4703-86b8-fd6db03439a4`. The live file is 743,806 bytes with
SHA-256 `b4db6d5bab9f23a389245814ac062cd9fc5d5267406bebae3c6e80d3cc803ef9`,
matching the report named by the accepted `pt_export_v2` provenance. The exact
release asset, provenance manifest, and Cloudflare configuration live under
`deploy/cloudflare/static-replay/`.

This restores a durable public proof without the Mac Mini. It does not expose
the interactive runner, execute new analysis, or supersede the current
CONTROL-002 validation and source-steppable UI critical path.

## CONTROL-002 status

Control: Cuban Missile Crisis / Jupiter missiles. Held-out paper: Murat Toman (2025), *Assessing CIA Intelligence on Türkiye During the Cuban Missile Crisis*.

Frozen research question:

> How did U.S. intelligence assessments and allied reactions shape decision-making over the Jupiter missiles in Türkiye and Italy during the Cuban Missile Crisis and its aftermath?

Frozen Corpus A is the CIA 112-document collection derivative, pages 23–354, SHA-256 `cabcabf2c7f5ea5f7071d0452dd5b82baa38c9dc701170332cecc22a9a7e8c8e`.

The paper and Corpus-B FRUS/NSA extension remain sealed for blind reconstruction.

### A1

Original Terra Medium blind run reached extraction chunk 21 and repeatedly failed structured JSON. Exact-resume preserved prior successful calls. Blind spend: `$1.500366`; successful-call tokens: `288,418`. A1 is retained as a technical failure, not silently converted into a success.

Investigation found that the pinned `llm_client` Responses adapter dropped caller `max_tokens` instead of forwarding it as Responses-native `max_output_tokens`.

Minimal fix commit, directly descended from the A1 runtime: `3da87cb10d38f66748668883f4ffdc669ce0d29f`.

`process_tracing` runtime-pin commit: `12acdb307c421d0c1a0aa113294362e6f31c6b48`.

Focused runtime validation: `llm_client` provider-kwargs 34/34 passed; `process_tracing` binding/launcher/LLM boundary 37 passed, 1 skipped. Patched Sol and Terra both demonstrated successful exact chunk-21 structured calls, although the direct Responses route remains stochastic enough that bounded retries/failover are still needed.

### Model canaries

Exact chunk-21 experiments showed:

- DeepSeek V4 Flash High produced a valid typed extraction for about `$0.00234`;
- MiniMax M3 produced valid typed extractions twice and reliably repaired quote anchors;
- DeepSeek extraction + MiniMax repair fully materialized with zero exclusions for about `$0.00591`;
- a source-bounded Sol comparison preferred the DeepSeek extraction to MiniMax on semantic fidelity;
- GLM-5.2 was not fairly tested because OpenRouter credit reservation rejected the request before inference.

These are route diagnostics, not general model rankings.

### A2

A2 tested DeepSeek High across the full extraction corpus with MiniMax grounding repair. Chunks 1–2 completed after retries, but repeated empty/invalid responses and multi-minute stalls appeared by chunk 3. The route was intentionally terminated rather than spending the whole control budget on provider instability.

A2 termination record:

`~/projects/data/process_tracing/control_002_cuban_jupiter/runs/control002-blindA2-20260908/termination_record.json`

Observed A2 spend: `$0.022022281604`; tokens: `58,505`.

Remaining original blind-run allowance: `$8.477611718396`.

## Immediate next work

**Plan 050 (2026-09-25):** the Romania replay ran the bounded path end to end for the first time: terminal `blocked`, 7/11 frozen defects resolved, both protected stages preserved, 2 semantic calls after the retained audit. The 4 unresolved defects each needed a stage split. After adding `stage_splits` and running the repair's composition rules as response validation (a broken rule is returned to the model within its bounded retries), replay r10 was **accepted**: 11/11 resolved, both protected stages preserved, $0.027. A regenerated Terra baseline (fresh audit, 9 defects) ended `blocked` 8/9. The first normal-entrypoint Romania run with a single-outcome research question passed the partition gate and reached the bounded audit, where the discovery audit cited an unknown evidence ID; that audit now gets one validation correction. `make check` passes (2026-09-25). A later rerun reached an **accepted** mechanism audit on the normal route and blocked at the central claim review on mechanism edge prose (PT-PORT-017, next). The audited mechanism-prose repair now exists; replayed on that result, one round cleared the original blockers and introduced two new overstated edges from its own stage split. Live runs are now stopped by `llm_client`'s project monthly budget ($2 default, $3.01 spent). Evidence: [`evaluations/plan050_romania/`](evaluations/plan050_romania/README.md).

[Plan 051](plans/051_bounded_terminal_claim_repair_normal_route.md) is complete: the bounded claim-repair loop runs on the normal route, and the claim reviewer enforces carry-forward. The PsychosisBank canary accepted after one round, patching 3 targets and carrying 18, for $0.0087 ([evidence](evaluations/plan051_psychosisbank_canary/README.md)). [Plan 050](plans/050_targeted_repair_and_normal_route_bounded_audit.md) is built. The targeted repair was accepted on the Brumaire replay. The bounded route runs through the normal entrypoint behind `--mechanism-audit-route bounded`, and two PsychosisBank runs published ([evidence](evaluations/plan050_normal_route_psychosisbank/README.md)). Only the Romania comparison is owed: the Romania comparison ran on 2026-09-25 on a Romania run found on the laptop and met neither criterion: the bounded replay failed schema validation in the targeted repair twice, and the normal-entrypoint rerun blocked at the partition gate before the mechanism audit ([evidence](evaluations/plan050_romania/README.md)). [Plan 049](plans/049_control002_bounded_luna_recovery.md) slices A–C are built (2026-09-25); its one-document canary was refused before dispatch by the project's $2 monthly `llm_client` allowance (September spend $3.01), so no Plan 049 live evidence exists on the merged code yet ([evidence](evaluations/plan049_bounded_luna_recovery/README.md)). [Plan 047](plans/047_external_control_validation_and_demo_freeze.md) owns A3 and the answer-key comparison once both are done.

Recommended A3 posture:

- Terra Medium primary for extraction and higher semantic stages;
- MiniMax M3 for quote-anchor repair;
- normal bounded retries;
- one bounded stage-specific MiniMax fallback only if a particular extraction call terminally exhausts retries;
- exact resume after host interruption;
- no answer key, Corpus B, web acquisition, optional critic, or refinement before blind terminal hash.

After terminal `result.json`, hash it and only then unseal Toman for the frozen comparison.

## Current method/engineering state

### Strongly evidenced

- typed source/evidence/hypothesis/testing/mechanism/result contracts;
- exact source/span provenance and source-scope caveats;
- governed model/reasoning/trace/budget custody;
- deterministic support math, sensitivity, hashes, and integrity checks;
- negative controls that preserve semantic failure;
- finite Plan-046 mechanism-audit protocol and strong Romania convergence canary;
- multi-document/workbench/report surfaces;
- exact-call resume machinery that prevents repaying completed semantic work.

### Still unvalidated

- external scholar alignment on CONTROL-002;
- general rival/hypothesis quality across cases;
- calibrated judge false-positive/false-negative behavior;
- source-production/dependence calibration;
- numerical likelihood calibration;
- representative user usability;
- general PhD-level or production claims.

## Current decision

**Continue, but freeze breadth.** The shortest path to a compelling demo is:

```text
Plan 051 bounded terminal claim repair on the normal route (complete 2026-09-24)
  -> Plan 050 targeted repair + normal-route bounded audit
  -> Plan 049 bounded Luna recovery
  -> CONTROL-002 terminal blind result
  -> hash freeze
  -> Toman comparison
  -> fix only demonstrated defects
  -> backend v1 freeze
  -> source-steppable demo UI
```

If CONTROL-002 is reasonably strong, the core prototype should be treated as complete enough for demo and iterative post-v1 research.
