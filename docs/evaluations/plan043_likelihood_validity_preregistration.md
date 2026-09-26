# Plan 043 Likelihood-Validity Benchmark Preregistration

**Status:** frozen before execution  
**Machine-readable authority:**
[`plan043_likelihood_validity_preregistration.json`](plan043_likelihood_validity_preregistration.json)  
**Decision:** continue to blinded historical validation, revise on fresh
held-out cases, or remove normalized numerical support from the default product

## Claim and boundary

The benchmark tests whether, on held-out cases with a known data-generating
process, the current coherent-score pipeline estimates rival-relative
diagnostic strength accurately and robustly enough to improve grouped
hypothesis ranking over a magnitude-free narrative baseline.

It does not test historical truth. Passing does not establish general validity,
expert superiority, population causal effects, or probability semantics. It
licenses only continuation to the separately blinded historical stratum. The
public quantity remains **normalized comparative evidentiary support** until
both strata pass and receive independent execution-based sign-off.

## Systems and case set

Every comparison receives the same rivals, evidence, context, model route,
reasoning effort, and budget. The candidates are equal support, a
magnitude-free narrative judgment, the current coherent-score pipeline, and a
no-dependence-control ablation.

The known-DGP stratum contains 12 development, 24 calibration, and 96 held-out
three-rival cases. Only held-out cases drive the decision. Six equally weighted
families cover independent diagnostic evidence, null/weak evidence,
duplication/shared ancestry, hypothesis-specific dependence, trace
production/source silence, and context reversal/partition sensitivity. Latent
probabilities, ancestry, source process, expected ranking, and surface-order
randomization are generated and hashed before any model call. Each case samples
one latent true hypothesis uniformly, then samples evidence from its declared
conditional observation model; the retained label supports proper scoring
without appearing in model context.

Fictional entities are the default. Famous-name versions exist only as paired
contamination probes. Generator templates, seeds, latent answers, and
cross-split semantic near-duplicates are excluded from model context.

## Binding readout

The machine-readable contract freezes 14 critical metrics. Principal thresholds
include typical log-ratio error within a factor of two; grouped top-rank
accuracy of `0.80`; at least `0.05` improvement over narrative only; Brier
improvement of `0.02`; dependence F1 improvement of `0.15`; duplicate
overcounting within `[0.8, 1.25]`; permutation and parent split/merge stability
of `0.95`; anonymization and rerun stability of `0.90`; context-reversal
accuracy of `0.80`; low-observability false disconfirmation at most `0.10`;
and median rerun Jensen–Shannon divergence at most `0.02`.

Every case-level result and uncertainty interval remains visible. Aggregate
success cannot average away a failed contamination, context, partition, or
dependence gate.

The factor-of-two magnitude boundary is the largest typical error treated as
practically interpretable rather than numerically decorative. The `0.80`
absolute rank floor prevents a weak baseline from making a poor system look
good; the paired `0.05` increment requires numerical magnitude to add observable
value. Robustness gates are stricter because labels, names, duplication, or
partition choices should almost never determine the leading rival.

## Decisions

**Continue** only when every critical metric and integrity check passes and the
paired-bootstrap lower bound for improvement over narrative only is
nonnegative.

**Revise and rerun** when integrity and robustness controls pass but calibration
or incremental value misses. Revisions may inspect development and calibration
cases only; decision cases must be regenerated with new frozen seeds.

**Stop default numerical support** when an integrity failure survives rerun, a
contamination/context/partition/dependence gate fails, rank accuracy trails the
narrative baseline by more than `0.05`, or a revised method fails a second fresh
held-out evaluation. The qualitative evidence audit may remain.

## Historical stratum

Historical evaluation requires at least 12 cases and three blinded qualified
reviewers per case, sampled across topic, period, source regime, outcome type,
case familiarity, and at least two languages where qualified review exists.
Their judgments are comparison evidence, not ground-truth historical
posteriors. Exact cases, sources, reviewer qualifications, rubric, compensation,
and hashes must merge as a preregistered amendment before exposure.

## Execution custody

The known-DGP run is capped at 900 logical calls, `$40` settled cost, and eight
hours. Runtime, manifest, prompt/schema, provider, trace, or leakage drift
invalidates the run; more than five percent invalid held-out cases invalidates
the whole readout.

Before the first paid call, a synthetic dry run must prove that the generator,
common ranking contract, score and dependence outputs, metric recomputation,
and positive, negative, and corruption controls work. Missing required outputs
are a build-adequacy failure, not a low empirical score.

Before any consequential decision, a fresh verifier must recompute the
manifest, metrics, decision rule, and positive/corruption controls using
`eval-decision-signoff`.

This command validates the design; it does not execute the benchmark:

```bash
PYTHONPATH=. .venv/bin/python scripts/validate_plan043_preregistration.py
```

The generator and runner are the next implementation slice.
