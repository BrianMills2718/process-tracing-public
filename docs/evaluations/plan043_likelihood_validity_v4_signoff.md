# Plan 043 known-DGP v4 decision sign-off

**Evaluated decision:** `stop_default_numerical_support`  
**Evaluation root:** `/home/brian/projects/data/process_tracing/evaluations/plan043_likelihood_validity_v4`  
**Repository commit:** `ca6f74a12df233661383fdca86aa7b5336e92be3`  
**Verifier disposition:** **REJECTED**

The v4 readout is reproducible but not decision-valid. A fresh verifier
recomputed the frozen manifest and provider-free controls, reran finalization on
a copied evaluation directory, and reproduced `batch_seal.json`, `scores.json`,
and `readout.json` byte for byte. Those checks reproduce the proposed stop
decision; they do not authorize it.

## Binding rejection reasons

1. The decision run made **1,102 actual logical model calls**, exceeding both
   the preregistered maximum of 900 and the execution plan's claimed ceiling of
   872. The 496 planned task roots were all present, but 160 tasks exceeded
   their declared ceiling because structural repair, audit batching, and
   consistency calls were omitted from plan accounting. There were 231 excess
   calls; observed calls per task ranged from one to six.
2. `duplicate_overcounting_ratio` does not implement its preregistered
   estimand. The contract specifies the support shift from a planted dependent
   copy divided by the shift from a matched independent item. The evaluated
   implementation returned `1.0` when a planted pair was recognized and `2.0`
   otherwise, without calculating either support shift.

The decision-run trace used one model route and runtime/config binding, cost
`$1.724917`, and ran from `2026-08-14T05:37:08Z` through
`2026-08-14T09:32:27Z`; cost and duration were within their limits. The one
failed label-permutation task was handled correctly: its entire held-out case
was invalidated, all four case tasks were excluded, and 95 held-out cases
remained. These facts do not cure the two binding integrity failures.

## Gate results

| Gate | Result | Evidence |
| --- | --- | --- |
| 1 · Evaluation validity | **Fail** | Actual call cap breached; duplicate metric contract mismatch. |
| 2 · Representativeness | Pass | Six equally represented held-out failure families; balanced latent rivals; 95 valid cases after one whole-case invalidation. |
| 3 · Diagnosis | Pass, with duplicate-metric qualification | Cross-case failures in ancestry detection, label/entity stability, rerun stability, and numerical increment over narrative. The duplicate ratio itself is not trustworthy. |
| 4 · Generalization after a fix | Not applicable | No post-result fix was evaluated. |
| 5 · Decision authority | **Fail** | A reproducible readout from an integrity-invalid run cannot activate the stop rule. |

## Consequence

Plan 043 v4 is retained as invalid diagnostic evidence only. It cannot license
`stop_default_numerical_support`, `continue_to_historical_stratum`, or a public
validity claim. Probability semantics remain unlicensed under the pre-existing
methodological boundary.

Before another decision:

1. count and enforce actual model calls, including repairs and consistency
   calls, before finalization;
2. persist a hash-bound aggregate execution receipt with actual calls, cost,
   start/end time, task-root coverage, and observed-run identity;
3. implement the duplicate support-shift ratio or freeze an explicit
   pre-exposure amendment;
4. create a fresh held-out manifest and execute it under the repaired contract;
5. obtain a new independent execution-based sign-off.

