# Plan 043 v5 pre-exposure amendment

**Status:** frozen before v5 model exposure  
**Machine-readable authority:**
[`plan043_likelihood_validity_v5_amendment.json`](plan043_likelihood_validity_v5_amendment.json)

The v4 execution is invalid and has no decision authority. Its independent
sign-off found 1,102 actual logical calls against a 900-call cap and a
duplicate-overcounting implementation that returned detection constants rather
than the preregistered support-shift ratio.

This amendment changes only what those integrity findings require. It creates a
fresh generator version and seed, computes duplicate overcounting from actual
centred log-support shifts, counts repairs and consistency re-reviews, reserves
seven calls for a standard three-rival score task, nine for a four-rival
partition task, and one for a narrative task, and enforces the 900 actual-call
boundary both before dispatch and before latent-answer access.
An eighth provider-free build control uses a non-identical pair so the former
hardcoded `1.0`/`2.0` implementation cannot pass unnoticed.

The decision matrix retains all 96 held-out cases and all label-permutation
tests. Entity substitution uses a frozen balanced sample of 24 cases; partition
splits remain on all 16 cases in their designated failure family; rerun
reproducibility remains three executions on 24 cases. Calibration packets remain
available for development but are not redundantly dispatched in the sealed
decision matrix. The resulting matrix contains 376 tasks. This reduction
creates observed-call headroom without reducing the held-out base comparison or
the preregistered rerun sample.

All 14 thresholds, six failure families, 96-case decision sample, `$40` and
eight-hour limits, missing-data rule, answer sealing, and independent sign-off
requirement remain unchanged.
