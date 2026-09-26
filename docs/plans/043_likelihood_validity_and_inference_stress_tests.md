# Plan #043: Likelihood Validity And Inference Stress Tests

**Status:** Deferred post-MVP — v4 execution completed but independent sign-off
rejected its decision authority; v5 integrity repair and fresh held-out manifest
remain frozen provider-free before new model exposure
**Type:** implementation  
**Priority:** Critical  
**Blocked By:** None  
**Blocks:** validated numerical single-case inference; any claim that automated likelihood estimation is calibrated or suitable for consequential use

---

## Current outcome — v4 rejected, v5 frozen

The first full decision run completed 496 task receipts at repository commit
`ca6f74a...be3`, cost `$1.731769` including development canaries, and produced a
provisional `stop_default_numerical_support` readout. That decision is **not
accepted**. Fresh execution-based sign-off reproduced the case manifest,
controls, batch seal, scores, and readout byte for byte, but found two binding
integrity failures:

1. the decision trace contained 1,102 actual logical calls, above the frozen
   900-call limit, because score repairs, audit batches, and consistency
   re-reviews were absent from the plan's claimed 872-call ceiling; and
2. `duplicate_overcounting_ratio` returned a detection-dependent constant
   rather than calculating the preregistered support-shift ratio.

The rejected sign-off is retained in
[`plan043_likelihood_validity_v4_signoff.md`](../evaluations/plan043_likelihood_validity_v4_signoff.md).
The result may inform engineering diagnosis, but it cannot activate a continue,
revise, or suppress decision. Probability semantics remain unlicensed under the
pre-existing methodological boundary.

The pre-exposure v5 amendment is frozen in
[`plan043_likelihood_validity_v5_amendment.json`](../evaluations/plan043_likelihood_validity_v5_amendment.json).
It regenerates all 132 packets at seed `430044`; keeps all 96 held-out cases,
all 96 label tests, all 16 partition cases, and three executions for the same
balanced 24-case rerun sample; and uses a balanced 24-case entity probe. The
sealed decision matrix is 376 tasks. Seven calls are reserved for each standard
score task, nine for each four-rival partition task, and one for each narrative
task, while the binding limit remains 900
**observed** calls. The runner now refuses a task whose reservation could cross
that limit and requires a hash-bound aggregate execution receipt before latent
answers can be read. Duplicate overcounting is calculated from centred
log-support shifts under the system's actual ancestry judgment. All 14 metric
thresholds remain unchanged.

The new case manifest reproduces provider-free at SHA-256
`e466f753...a521`. No v5 model call has occurred. A fresh paid run requires a
clean committed custody revision and new explicit authorization because it is
not the exact matrix previously approved.

---

## Gap

**Current:** The pipeline produces one internally coherent positive vector per
evidence item, derives reciprocal/transitive rival-relative ratios, applies
deterministic relevance and scalar hierarchical dependence policies, and
reports normalized comparative support after separate discriminator review.
This provides algebraic coherence, provenance, traceability, and visible
sensitivity. It does not establish that the LLM values are calibrated estimates
of `P(E | H)`, that pooling approximates the correct joint likelihood, or that
the resulting ranking is stable to latent knowledge, evidence selection, or
hypothesis granularity.

The first substantive stakeholder methodology review identified this numerical
layer as the principal validity bottleneck. That judgment is reinforced by
Paci (2026): across 289 evidence–hypothesis pairs, GPT estimates differed from
expert estimates by 30–40% on average, predominantly through 20–30% upward
bias, with consequential posterior-rank differences. The same study found
stronger models could be internally coherent and run-stable, demonstrating why
coherence must not be treated as calibration.

**Target:** Treat automated numerical updating as an experimental capability
until a preregistered two-stratum benchmark supports its use. Preserve coherent
relative scores and deterministic aggregation as an inspectable experimental
readout, but do not call them probabilities, likelihoods, posterior odds, or a
validated Bayesian posterior unless calibration earns that interpretation.
Add the controls required to test—and potentially reject—the numerical method:
hypothesis partition sensitivity, hypothesis-specific evidence dependence,
latent-knowledge contamination, complete evidence-selection custody,
context-rich source criticism, rival-relative mechanism-edge tests, and
rerun-reproducibility measurement.

**Why:** A formally coherent calculation can still aggregate miscalibrated
semantic judgments into a confidently wrong ranking. The next methodological
increment must make failure possible before adding more numerical sophistication.

---

## Authority And Terminology Decision

Until Plan 043 passes its decision gate:

1. An elicited positive component is a `relative_evidentiary_score`, not an
   asserted estimate of `P(E | H)`.
2. Ratios derived from one vector establish algebraic coherence only.
3. The current product is an experimental aggregation approximation, not a
   demonstrated joint likelihood.
4. Public output uses **normalized comparative evidentiary support** and never
   `posterior probability`, `posterior odds`, or `probability of truth`.
5. The default reviewer is a **separate audit**. `Independent audit` is reserved
   for an explicitly blinded cross-family or human review with recorded
   independence provenance.
6. **Traceability** means reconstructing one execution. **Rerun
   reproducibility** means repeated executions produce acceptably similar
   judgments under a frozen environment; it must be measured separately.
7. Existing internal field names such as `relative_likelihood` and
   `final_posterior` are legacy implementation names, not public semantic
   licenses. Migration must preserve backward-readable artifacts.

These are conservative public semantics. The benchmark may later license a
probabilistic interpretation for a bounded task/model/domain combination; it
must not grant a universal license.

---

## References Reviewed

- Simone Paci (2026), [“Is Research Safe in the AI Revolution? LLMs Fall Short
  of Expert Benchmarks in Scientific Evidence Evaluation”](https://link.springer.com/article/10.1007/s41111-026-00335-4)
  — direct evidence that internal coherence/run stability and calibration are
  separate; expert divergence and upward evidence-weighting motivate the gate.
- Tasha Fairfield and Andrew Charman (2017), [“Explicit Bayesian Analysis for
  Process Tracing”](https://www.cambridge.org/core/journals/political-analysis/article/explicit-bayesian-analysis-for-process-tracing-guidelines-opportunities-and-caveats/F93D3EA784730ED731AC910EEF306231)
  — likelihoodist method, qualitative-probability ambiguity, prior/likelihood
  discipline, and sensitivity.
- Sherry Zaks (2017), [“Relationships Among Rivals”](https://www.cambridge.org/core/journals/political-analysis/article/relationships-among-rivals-rar-a-framework-for-analyzing-contending-hypotheses-in-process-tracing/273840231B95761F4CE4D4172329E911)
  — rival topology and the inferential consequences of overlap, nesting, and
  alternative partition choices.
- Sherry Zaks (2021), [“Updating Bayesian(s)”](https://www.cambridge.org/core/journals/political-analysis/article/updating-bayesians-a-critical-evaluation-of-bayesian-process-tracing/3F9504656A884F380AE64151F5C8BE06)
  — critique of iterative Bayesian process-tracing claims; supports labeling
  theory-first/held-out handling as an explicit workbench policy.
- `docs/WHITEPAPER_optimal_automated_process_tracing.md` — current methodology authority.
- `docs/PROJECT_THEORY_AND_GOALS.md` — current estimand and implementation boundaries.
- `docs/plans/027_methodology_faithful_ai_augmented_inference.md` — completed mode-honesty and raw/effective custody baseline.
- `pt/pass_test.py`, `pt/pass_discriminator_audit.py`, `pt/bayesian.py` — current score elicitation, semantic gate, aggregation, and sensitivity.
- `pt/pass_extract.py`, `pt/source_packet.py`, `pt/source_coverage.py` — evidence-candidate and source-context custody seams.
- `pt/pass_mechanism.py`, `pt/pass_mechanism_audit.py` — current mechanism-edge production and separate review.

---

## Formal Corrections Adopted Now

### Joint evidence

The general factorization is:

```text
P(E₁, …, Eₘ | H) = ∏ₘ P(Eₘ | E₁, …, Eₘ₋₁, H)
```

The current product of pooled score contributions is not declared equivalent
to this factorization. Scalar claim → event → source → author pooling protects
against known duplicate lineage, but remains an approximation whose assumptions
must be stress-tested. Dependence may be hypothesis-specific.

### Trace production

The correct general decomposition retains the hypothesis in both observation
channels:

```text
P(T | H) = P(F | H) P(T | F, H) + P(¬F | H) P(T | ¬F, H)
```

Dropping `H` from the trace-production terms would incorrectly assume that,
conditional on the fact, hypotheses cannot change incentives to record,
suppress, standardize, preserve, or fabricate the trace.

### Residual alternative

`H_other` is numerically eligible only when it has a defensible predictive
distribution, potentially an imprecise mixture over named residual subtypes.
Otherwise it remains an ordinal/open-world warning outside normalization, and
the numerical result is explicitly conditional on the declared rival set.

---

## Workstreams

### A. Semantic contract and compatibility migration

- Add an explicit experimental-score contract while retaining legacy artifact
  readability.
- Rename public report/export labels to normalized comparative evidentiary
  support.
- Store `quantity_interpretation`, calibration status, benchmark scope, and
  aggregation assumptions in every numerical artifact.
- Rename default audit prose to `separate`; record procedural, model, and
  epistemic independence independently.
- Split execution traceability from measured rerun reproducibility.

### B. Evidence universe, contextual adjudication, and stopping

- Retain the complete candidate-evidence universe, including rejected and
  nondiagnostic passages, with inclusion/exclusion reasons that cannot depend
  on favorable score magnitude.
- Freeze retrieval, search, and saturation/stopping rules before testing.
- Separate the evidence proposition from its exact citation anchor.
- Supply mandatory contextual windows and source-criticism fields: authorship,
  audience, purpose, competence, authenticity, temporal proximity, translation
  provenance, genre, preservation process, and incentives to misrepresent.
- Extend exposure lineage to acquisition, queries, inclusion/exclusion,
  extraction, outcome definition, prediction construction, prior formation,
  and hypothesis generation.

### C. Partition and residual sensitivity

- Represent stable parent explanations with typed mechanism variants.
- Recompute support under accepted split and merge alternatives.
- Report parent-level aggregates and flag rankings that change because one
  explanation was represented more finely.
- Replace the flat residual with either a defensible imprecise mixture or an
  ordinal-only open-world comparator excluded from normalization.

### D. Dependence and trace production

- Replace the fixed hierarchy as the sole dependence representation with an
  evidentiary-ancestry graph.
- Permit hypothesis-specific dependence and joint cluster judgments.
- Add leave-one-cluster-out sensitivity and explicit independence stress cases.
- Unify positive traces and source silence through one observation model when
  observability is defensible; retain qualitative-only silence otherwise.

### E. Mechanism-edge tests

- For each proposed causal edge, construct a local rival set: direct
  transmission, plausible alternative transmission, common cause, and no
  causal connection.
- Require edge promotion above observed sequence to cite evidence that
  discriminates among those alternatives.
- Keep the graph a causal audit; do not infer numeric magnitude from topology.

### F. AI-specific contamination and stability probes

- Compare original packets with anonymized entities/dates, fictional-name
  substitutions, permuted hypothesis labels/order, and counterfactual packet
  variants.
- Measure score and rank changes attributable to famous names or conventional
  historical priors rather than admitted evidence.
- Repeat frozen judgments across runs and model snapshots; record exact model
  version, prompts, decoding/reasoning settings, tool/runtime versions, source
  hashes, retrieval-index version, and seed where supported.

### G. Two-stratum validity benchmark and kill gate

**Stratum 1 — known data-generating process.** Synthetic and semi-synthetic
cases with planted causal structure, trace production, false positives,
dependence, duplication, missingness, and known null evidence. Score magnitude
calibration, rank recovery, duplicate control, cluster sensitivity, and
contamination resistance can be evaluated objectively.

**Stratum 2 — real historical cases.** Blinded expert adjudication evaluates
defensibility, error discovery, context use, agreement, and useful disagreement.
It does not pretend to observe historical ground-truth posteriors. Include the
Paci evidence–hypothesis benchmark or a reproducible compatible subset as the
component baseline.

The evaluation design, cases, metrics, and decision thresholds must be frozen
before model outputs are observed. At minimum, the decision must compare:

1. narrative-only qualitative appraisal;
2. current coherent-score aggregation;
3. calibrated/adjusted score aggregation, if learned only from training cases;
4. human or benchmark-validated magnitude review for consequential findings.

The binding known-DGP design, thresholds, budget, invalid-run rules, and
historical-manifest prerequisite are now frozen in
[`docs/evaluations/plan043_likelihood_validity_preregistration.json`](../evaluations/plan043_likelihood_validity_preregistration.json),
with a readable
[`companion note`](../evaluations/plan043_likelihood_validity_preregistration.md).
That checkpoint completed evaluation design only; it did not construct cases,
run a model, inspect results, or satisfy any acceptance criterion below.

The initial `plan043-known-dgp-v1` checkpoint was superseded before model
exposure. Provider-free orchestration review found two answer leaks in its
public surfaces: evidence prose named the hypothesis it was generated to favor,
and the partition payload called the planted leader the parent to split. No
model had seen those packets, so no held-out result or spending was contaminated.

The replacement deterministic `plan043-known-dgp-v2` generator and provider-free
oracle preflight live in `pt/validity_benchmark.py`.
It emits 132 public packets and separately sealed latent answers, including the
96 held-out cases and balanced six-family manifest required above. The preflight
recomputes all 14 binding metrics and rejects seven integrity/control failures,
including a deliberately overweighted score vector. Its readout hard-codes
`empirical_claim_licensed=false`; passing proves benchmark build adequacy only.
The replacement suite is now frozen at
[`plan043_known_dgp_manifest_v1.json`](../evaluations/plan043_known_dgp_manifest_v1.json)
before model exposure (132 cases, 96 held out; manifest SHA-256
`0807de10...c3c2`; the superseded pre-exposure manifest was
`2152ae1a...89b0`). Public evidence now describes substantive command,
procedural, crisis-fragmentation, nonappearance, dependence, and contextual
correction traces without identifying the latent favored or true rival. The
partition target is selected independently of the planted leader.

`pt/validity_benchmark_model.py` adapts each public packet to
the production `ExtractionResult`, `HypothesisSpace`, and accepted
`PartitionAudit`, then calls the unchanged Pass 3 score elicitation, separate
discriminator audit, semantic projection, and deterministic update. The
custody preflight fails on a dirty checkout, preregistration drift, an
uncommitted manifest, or a mismatched explicitly supplied manifest hash. It now
also supplies the preregistered magnitude-free narrative baseline, preserving
exact ties; materializes label, entity, and parent split/merge variants; freezes
four repetition cases per failure family; and requires complete task, artifact,
and trace receipts before aggregate metrics unlock. The complete provider-free
matrix contains 496 tasks with a worst-case ceiling of 872 logical model calls,
bound by execution-plan SHA-256 `2fa071fb...751d8` and below the frozen 900-call
maximum.

The preparation runner now validates the exact shared runtime and launcher
binding, freezes the model to Luna/Medium and the settled-cost ceiling to
`$40`, writes public packets separately from mode-`0600` latent answers, binds
both plus the complete execution plan into a resumable `prepared_unexposed`
manifest, and rejects any artifact, trace, budget, runtime, or lifecycle drift.
Aggregate metrics remain locked and the runner exposes no paid-dispatch mode.
An authentic preparation through the manifest-bound launcher validated clean
shared-client revision `16b9eb19...f5acd`, reproduced execution-plan SHA-256
`2fa071fb...751d8`, wrote 496 task specifications, and retained
`model_calls=0` with aggregate metrics locked.

The task executor now routes every frozen task through its declared production
score or magnitude-free narrative path, materializes stress variants at the
adapter boundary, writes hash-bound task artifacts and trace-root receipts, and
resumes only tasks without valid receipts. Governed execution uses one observed
outer run and one shared-client aggregate `$40` budget scope. It refuses to
start without the explicit paid-dispatch switch and never reads sealed answers
or unlocks aggregate metrics during task execution.

A provider-free receipt-resume simulation completed three tasks across two
invocations without replay and kept latent answers unread and aggregate metrics
locked. It established the transport required for a development-only canary.

That development canary has now run. Two clean Luna calls used 13,748 tokens,
`$0.00312415`, and zero retries/errors. Pass 3 assigned four repeated 4.0:0.7
crisis-fragmentation contrasts, but the separate auditor rejected all 12
pairwise claims because the synthetic predictions were generic and the exact
passages did not establish opposed sequences; effective support became an exact
three-way tie. This is a valid failed canary, not model-validity evidence.
Calibration and held-out exposure remained zero. Generator v3 now expresses
mutually opposed temporal predictions and corresponding source traces; its
fresh pre-exposure manifest is `13d2917c...3f03`. No further model call has been
made. A second development canary is required before any calibration exposure.

The repaired second development canary has now cleared that narrow gate. Two
clean Luna/Medium calls at 2026-08-13T19:29Z used 15,189 tokens,
`$0.003727975`, and zero retries/errors. The separate audit accepted all eight
positive opposed-sequence contrasts and rejected both attempted contrasts that
improperly converted source silence into direct evidence. The effective result
therefore retained the planted temporal discriminator rather than collapsing
to the former tie: `h3=0.995499`, `h1=h2=0.002251`. Calibration and held-out
exposure remain zero and aggregate metrics remain locked. The hash-bound
artifact is
`/home/brian/projects/data/process_tracing/evaluations/plan043_likelihood_validity_v3/canary/development_score.json`
(SHA-256 `425da353...c362`); the two exact shared-client call IDs are
`llmcall_259333ede9e449b98f331825f566a4bb` and
`llmcall_6ea0eecb7f354e3e83e809adc041fb61`.

This canary also exposed an observability defect: its legacy trace root reused
the v2 canary identifier and the runner printed `model_calls=0` after paid
development exposure. The runner now binds future canary trace roots to the
case-manifest digest, reports development and decision-matrix exposure
separately, and reserves the `unexposed` message for preparation/verification.
No additional canary call is required; the exact call IDs above disambiguate
the retained v3 evidence. The next boundary is the materially larger frozen
calibration/held-out execution, not another development repair.

The terminal result boundary is now implemented provider-free before that
exposure. `--mode finalize` requires complete, hash-valid task and trace-root
receipts, applies the preregistered invalid-case ceiling, and writes the batch
seal before its first read of latent answers. It then reconstructs held-out
case predictions from the exact task artifacts, computes all 14 frozen metrics,
applies the declared continue/revise/suppress decision rule, and writes
`batch_seal.json`, `scores.json`, and `readout.json`. The readout always keeps
probability semantics unlicensed and requires separate execution-based signoff.
Missing receipts, task/artifact identity drift, trace-root drift, sealed-answer
hash drift, and excessive invalid cases fail before a decision readout.

Paid execution and finalization now also re-run repository custody and require
the clean current checkout to equal the exact Process Tracing commit stored by
preparation. The provider-free resume audit exposed that the existing v3
prepared run binds `72bd759...`, an earlier revision whose own next action was
still to implement the executor. That manifest remains valid evidence of
unexposed preparation but is ineligible for dispatch from later code. After
this safeguard is accepted, the run must be prepared again provider-free from
that exact clean revision; no calibration or held-out model exposure occurred
while repairing the boundary.

Two previously implicit metric details are now executable and frozen before
calibration or held-out exposure. Exact ties receive `1 / tie_size` rank credit
rather than an arbitrary first-label win. Duplicate overcounting compares the
log-centered contribution of a planted copied pair with one member's signal:
a detected pair is log-averaged (target ratio one), while an undetected pair is
multiplied (ratio two). A low-observability silence counts as material false
disconfirmation only when its elicited vector disfavors the planted true rival
by at least `2x`. The provider-free oracle vertical seals all 496 receipts,
unlocks the latent bundle in the required order, reconstructs 96 held-out case
predictions, passes all frozen metrics, and emits the continue-to-historical
decision without licensing an empirical claim. This proves terminal
orchestration, not model validity.

The historical-stratum case frame and blinded-review contract are now frozen
provider-free in
[`plan043_historical_stratum_design.json`](../evaluations/plan043_historical_stratum_design.json).
Its twelve hash-bound artifacts span ten topics, ten outcome types,
institutional and revolutionary source regimes, canonical and specialist
familiarity, and Burmese, French, Romanian, and Russian review pools alongside
English. This is a maximum-variation transfer frame drawn from prior workbench
cases—not an untouched historical holdout. Three qualified blinded reviewers
per case must judge direction, magnitude bin, context use, source criticism,
and mechanism edge status before separate adjudication; disagreements remain
visible. Contamination, dependence-cluster, split/merge, evidence-selection,
and rerun checks have binding thresholds and failure actions. The deterministic
validator recomputes case/metric coverage and artifact hashes and refuses to
mark the design exposure-ready without known-DGP continue signoff, exact
route/prompt binding, a qualified consent/compensation roster, and frozen
control-packet hashes. Every candidate also requires a hash-bound eligibility
audit proving that context, source-criticism, candidate-universe, and ancestry
fields can be constructed from retained lineage rather than invented after the
fact. The first deterministic structural audit is now retained in
[`plan043_historical_packet_eligibility.json`](../evaluations/plan043_historical_packet_eligibility.json)
at SHA-256 `91f4052d...b81a`. Zero of twelve candidates is presently eligible.
Every candidate lacks complete source-criticism, candidate-universe, and
ancestry-graph custody; the two case traces also lack embedded frozen rival
definitions/predictions, while the Russia and Haiti results lack the complete
exact-anchor/context structure. A failed audit produces a repair requirement,
not an eligibility hash and not an adverse substantive judgment. The remaining
readiness prerequisites remain unset, no reviewer has been contacted, and no
historical model call has run.
The provider-free successor freezes the executable first-pass contract in
[`plan043_historical_review_packet_contract.json`](../evaluations/plan043_historical_review_packet_contract.json)
and `pt/historical_review_packet.py`. It accepts only packets whose complete
candidate universe is hash-bound, whose admitted evidence exactly matches its
candidate record, whose criticism covers every candidate source, and whose
ancestry covers admitted, rejected, and nondiagnostic candidates through
source authorship. Dependence clusters partition admitted evidence exactly
once; provider/model/system/prior-reviewer fields fail as blinding leaks.
Positive, negative, and corruption controls prove contract behavior only; zero
historical cases have been repaired.
The Romania-Myanmar repair successor is preregistered in
[`plan043_revolution_packet_rebuild_design.json`](../evaluations/plan043_revolution_packet_rebuild_design.json).
An authentic sizing probe rejected a 990,302-character monolithic Myanmar
transport. The implemented replacement uses complete, lossless screening
chunks capped at 24 anchors, 84,000 exact source characters, and 180,000
rendered characters; the observed nine Myanmar chunks peak at 121,215
characters. Only screened-eligible anchors reach the case trace, whose rendered
prompt is capped at 220,000 characters. The final materializer must reconcile
every screened anchor, actual selection, one stable compact exact quotation,
context, source criticism, and ancestry without dropping overflow candidates.
The 43-test provider-free gate passes. The new run is evaluation exposure—not
a retroactive repair—and remains unexecuted pending explicit authorization for
its `$1.00` cap.

---

## Initial Failure Gate

Plan 043 must refine and preregister exact statistical thresholds before
execution. The numerical method is rejected for autonomous consequential use
if any of the following survives reasonable calibration on held-out data:

- systematic evidence-weighting bias large enough to change the leading rival
  materially more often than the preregistered tolerance;
- worse held-out rank recovery or proper-scoring performance than the simpler
  qualitative/narrative baseline;
- material rank instability under entity anonymization, label permutation, or
  accepted split/merge variants;
- duplicate or dependent clusters producing support changes outside the
  preregistered robustness bound;
- rerun variability large enough that the reported robustness category is not
  reproducible; or
- human review repeatedly finds that context omitted by the adjudication packet
  reverses the claimed diagnostic direction.

If the gate fails, retain score elicitation as a structured deliberation aid
and qualitative audit surface; suppress normalized numerical support from the
default public result. Passing licenses only the evaluated model/task/domain
scope.

---

## Files Expected To Change

- `pt/schemas.py`, `pt/pass_test.py`, `pt/pass_discriminator_audit.py`
- `pt/bayesian.py`, `pt/report.py`, `pt/export.py`
- `pt/pass_extract.py`, source-packet and source-coverage owners
- `pt/pass_mechanism.py`, `pt/pass_mechanism_audit.py`
- prompt YAML for changed structured semantic contracts
- benchmark/evaluation scripts, fixtures, and retained evidence
- focused tests for every changed contract and corruption boundary
- current methodology, architecture, report, and workbench documentation

---

## Required Tests And Evidence

| Boundary | Required invalidating evidence |
|---|---|
| Artifact compatibility | Legacy result/export fixtures remain readable; new artifacts carry explicit quantity semantics. |
| Score coherence | Vector-derived ratios remain reciprocal/transitive without being labeled calibrated. |
| Partition sensitivity | Parent aggregates and split/merge variants expose representation-driven rank changes. |
| Dependence | Planted hypothesis-specific ancestry and leave-one-cluster-out cases alter aggregation as expected. |
| Contamination | Famous-name, anonymized, permuted, fictionalized, and counterfactual controls are retained and compared. |
| Context | Quote-only adjudication is challenged by packets whose wider context reverses meaning. |
| Selection | Null/rejected candidate evidence remains in custody; inclusion cannot be selected by score extremity. |
| Mechanism | Direct edge, alternative transmission, common cause, and noncausal controls prevent unsupported edge promotion. |
| Reproducibility | Frozen repeated runs report within- and cross-version variation separately from traceability. |
| Benchmark | Preregistered two-stratum evaluation receives independent execution-based sign-off before any ship/kill claim. |

---

## Acceptance Criteria

- [ ] Public and exported numerical terminology matches the experimental-score contract.
- [ ] Every numerical result states its quantity interpretation, calibration status, and aggregation assumptions.
- [ ] Complete evidence-candidate and expanded exposure lineage are retained.
- [ ] Context-rich source criticism is present for every update-bearing proposition.
- [ ] Split/merge, leave-one-cluster-out, prior, magnitude, and contamination sensitivities are visible.
- [ ] Residual treatment is predictive/imprecise or excluded from normalization.
- [ ] Causal-edge promotion is rival-relative rather than an unsupported categorical judgment.
- [ ] The two validation strata and thresholds are preregistered before execution.
- [ ] Independent decision sign-off accepts, narrows, or rejects numerical use from executed evidence.
- [ ] Failure suppresses default numerical output rather than being recorded only as a caveat.

---

## Explicit Nonclaims

Plan creation and public-paper correction do not implement these controls, run
the benchmark, calibrate the current model, validate historical conclusions, or
license probability language. Until the plan's terminal gate is accepted, the
numerical Test stage remains auditable experimental machinery.

## 2026-08-13 review-packet build checkpoint

The fresh historical path now has a deterministic post-semantic builder. A
hash-bound paired specification consumes the accepted design and exactly two
source-packet, complete-screening, and final-trace lineages. Each case must
carry a frozen search protocol and an explicit semantic dependence partition;
deterministic code validates rather than authors those judgments. The builder
emits non-overwriting blinded packets with full candidate custody, contextual
quotes, source criticism, ancestry, and a verified all-field receipt. An
authentic Romania/Myanmar catalog replay with provider-free semantic fixtures
builds both packets. No fresh screening, case-trace, expert-review, or
sensitivity judgment has been executed, so this checkpoint does not satisfy
the historical-stratum acceptance criteria.

The admitted-evidence dependence partition now has a typed semantic pass. It
receives only admitted contextual anchors, complete source criticism, and the
frozen rivals; untrusted passage text cannot instruct the reviewer. Complete
anchor coverage and rival-specific dependence notes are deterministic gates,
and uncertainty must trigger joint review rather than inferred independence.
The result is directly consumable by the paired review-packet builder. This
does not yet implement hypothesis-indexed joint likelihoods: the v1 packet
retains a flat partition with rival-specific notes, and the stronger model
remains planned.

Provider-free compilation of the proposed unified rebuild exposed an upstream
transport failure. The apparent 31-task DAG correctly covered six retained
needs, eleven acquired source records, 381 anchors, two source-review stages,
sixteen rival-screening chunks, paired traces/audit, and two dependence plans.
However, five of six whole-need source-assessment prompts exceeded the new
180,000-character ceiling; the largest measured 579,465 characters. The
compiler now fails loud and checkpoint contracts bind plan, dependency,
prompt, schema, artifact, model, and trace identities, but no plan can freeze
until source criticism itself is chunked and reconciled. The old 31-call and
`$1.00` figures are rejected candidate measurements rather than authorization.

The bounded successor now replaces six monolithic calls with 20 complete-
coverage anchor-review chunks and six need-level reconciliations. Chunk outputs
retain every anchor disposition and one observation for every represented
source; reconciliation may use only anchors retained for substantive need fit,
not uncertain/non-relevant material or later rival favorability. All authentic
chunk prompts are below 110,000 characters, and complete-custody fixture
reconciliations are below 90,000. The full DAG therefore contains 51 semantic
tasks. It is structurally compilable and resumable.

The new call shape is now conservatively costed. Installed Luna pricing is
hash-bound at `$0.20/M` input and `$1.20/M` output tokens. Treating each prompt
character as one token, reserving all 622,000 possible output tokens, and
applying 1.75 contingency produces a `$3.4385057` covered bound and a `$3.50`
aggregate cap. The verifier rejects pricing, plan, or coverage drift. Exposure
authorization remains false; after provider-free executor verification, the
next boundary is an explicit decision on the materially expanded cap.

The resumable semantic executor now has complete stage adapters. They rebuild
all adaptive prompts from retained custody, apply the existing typed validators
at every stage, bind the freshly materialized packet hashes into the design,
and derive screened traces for the terminal dependence plan. A provider-free
fixture executed all 51 tasks and then resumed all 51 from exact checkpoints
without dispatch. That replay exposed and repaired two transport duplications:
fresh trace prompts now carry exact text through the screened candidate
universe rather than repeating packet spans, and the terminal audit receives a
bounded contextual window around every selected exact quote plus the immutable
full-anchor hash. No authentic rebuild call has run. The `$3.50` cap remains
unauthorized, and this checkpoint proves orchestration and custody rather than
semantic quality.
