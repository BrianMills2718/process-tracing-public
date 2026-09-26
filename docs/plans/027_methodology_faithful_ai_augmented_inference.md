# Plan #027: Methodology-Faithful, AI-Augmented Inference

**Status:** Complete — Slices A-D implemented and technically verified; stakeholder review pending
**Type:** implementation
**Priority:** Critical
**Blocked By:** None
**Blocks:** trustworthy inference demo; observability-weighted absence; typed rival relationships; representative validation

---

## Gap

**Current:** The default `exploratory_full_corpus` workflow exposes all extracted
evidence during hypothesis formulation, then neutralizes every exposed item but
still renders normalized comparative weights. In the retained Russian run this
produced unchanged `0.25` weights that looked like a substantive finding. The
active Bayesian path also applies a hard relevance floor (`0.4`), an
evidence-type cap (`5:1`), a general item cap (`20:1`), and deterministic
compression below `2x` when a split lacks a direct predeclared prediction link.
Those values are inspectable, but they are not established constants of
academic process tracing.

**Target:** Public output is governed by inference design. The current
full-corpus exploratory path reports theory development, mechanism and rival
appraisal, provenance, uncertainty, and follow-up tests without promoting its
fully neutralized weights as evidence. Confirmatory-eligible runs retain the
current numerical comparative-support estimand while exposing raw likelihood
judgment, every deterministic transformation, and conclusion sensitivity. This
plan does not declare abductive within-case learning non-quantifiable; any
future post-selection-aware abductive fit readout must be typed, separately
named, and validated rather than borrowing confirmatory percentage semantics.
AI is used to broaden audit coverage and sensitivity analysis, not to
manufacture substitute epistemology.

**Why:** The current public readout can turn a correct provenance safeguard into
misleading numerical theater. Hidden hard thresholds can also erase a weak item,
truncate a genuinely diagnostic item, or manufacture apparent methodological
authority. Until those two boundaries are repaired, another stakeholder
inference demo would test presentation of an invalid claim rather than the
quality of the method.

---

## References Reviewed

- `pt/schemas.py:518` - typed `InferenceDesign` and current exposure modes.
- `pt/schemas.py:845` - positive, unbounded raw relative-likelihood values.
- `pt/schemas.py:887` - relevance field embeds the `0.4` hard-floor policy.
- `pt/pass_hypothesize.py:286` - full-corpus formulation records every visible
  item as generation evidence.
- `pt/pass_test.py:47` and `pt/pass_test.py:850-910` - `1.99` compression and the
  universal direct-prediction license.
- `pt/bayesian.py:39-42` and `pt/bayesian.py:73-108` - `20:1`, `5:1`, and `0.4`
  transformations applied before updating.
- `pt/pipeline.py:667-673` - the pipeline already distinguishes exploratory from
  confirmatory-eligible inference status.
- `pt/report.py`, `pt/export.py`, and `pt/templates/workbench.html` - current
  analyst-facing numerical surfaces and default exploratory configuration.
- `docs/WHITEPAPER_optimal_automated_process_tracing.md:701` - conservatism audit.
- Andrew Bennett, [Process Tracing for Program Evaluation](https://www.cambridge.org/core/books/case-for-case-studies/process-tracing-for-program-evaluation/3282EBD903031583252019931E5C3BB9) - deduction and induction may coexist; a
  hypothesis developed in a case may be tested against distinct evidence in the
  same case; not all good process tracing is conclusive.
- David Collier, [Understanding Process Tracing](https://www.cambridge.org/core/journals/ps-political-science-and-politics/article/understanding-process-tracing/183A057AD6A36783E678CB37440346D1) - process tracing supports description,
  hypothesis discovery and assessment, mechanism analysis, and combinations of
  diagnostic tests.
- Tasha Fairfield and Andrew Charman, [Social Inquiry and Bayesian Inference](https://www.cambridge.org/core/books/social-inquiry-and-bayesian-inference/37CA66789B304A57466461FD2C2E91DC) - explicit Bayesian analysis is an iterative
  aid to qualitative inference, not a source of universal numeric cutoffs.

The historical trace label
`plan027-stage-s1-zero-retry-20260725T224500Z` did not have an accompanying Plan
027 authority and does not reserve this plan number.

---

## Decisions Adopted

1. **Research design governs the public estimand.** `inference_status` is not a
   caveat attached to one universal report; it selects the kind of result the
   report may present.
2. **Discovery evidence is not void.** It remains valid for developing and
   appraising explanations and can sometimes be highly diagnostic. It is not
   mislabeled independent confirmation. Distinct later evidence from the same
   case may support an explicitly frozen follow-up update when its exposure
   lineage is clear. A future abductive quantitative estimand remains an open
   design question, not a prohibition.
3. **Raw judgment is preserved.** Deterministic policy never overwrites the raw
   likelihood vector. Adjusted values are derived artifacts with named reasons.
4. **No fixed value becomes methodology by repetition.** Numerical stability,
   workload selection, display categories, and inferential eligibility are
   separate policy classes. Only the last class can block an inference, and it
   requires methodological or empirical justification.
5. **AI-native expansion is welcome when testable.** Prefer exhaustive all-pair
   audit and broad sensitivity sweeps over a cutoff introduced only to reduce
   human labor. Measure added cost and error detection; retain a cheaper path if
   exhaustive review has no useful return.

---

## Files Expected To Change

- `pt/schemas.py`
- `pt/bayesian.py`
- `pt/pass_test.py`
- `pt/pass_discriminator_audit.py`
- `pt/pipeline.py`
- `pt/report.py`
- `pt/export.py`
- `pt/templates/workbench.html`
- relevant prompt YAML only if the discriminator audit contract changes
- focused tests for schemas, Bayesian math, testing/audit, report, export,
  pipeline, and workbench
- canonical methodology and validation documentation after behavior is observed

---

## Implementation Sequence

### Slice A - Mode-honest public readout

1. [x] Define one typed public-readout eligibility contract derived from
   `InferenceDesign`, recorded exposure, partition state, and evaluation role.
   Do not infer eligibility independently in report, export, and workbench code.
2. [x] For `exploratory_post_selection`, retain the internal neutral update only as
   audit/debug lineage. Suppress normalized support, rank, support-strength
   labels, and hypothesis verdicts from report and public export.
3. [x] Replace the exploratory headline with candidate explanations, observed and
   unresolved mechanism links, rival relationships that can be stated under the
   current schema, formulation provenance, claim limits, and discriminating
   follow-up observations.
4. [x] Keep theory-first and genuine discovery/evaluation-split output numerical,
   subject to its existing partition and evaluation controls.
5. [x] Make the workbench default and confirmation explain the product consequence:
   exploration produces an appraisal, not percentages. Continuing a persisted
   run must preserve this configuration.
6. [ ] Record a typed design decision for a later abductive/within-corpus fit
   readout: what it estimates, how post-selection is represented, and why it is
   not the current confirmatory `HypothesisPosterior`. Do not implement that
   larger estimand merely to complete this slice.

**Pass/fail vertical:** replay the retained Russian result through the changed
presentation and export code. Pass only if no public percentage or posterior-
style verdict remains and the evidence/mechanism agenda is still usable. The
frozen result bytes must not change.

**Observed 2026-08-05:** Passed. `InferenceReadoutPolicy` is the shared report,
export, and stage-view contract. The retained Russian result stayed byte-identical
at `ed065ff0...5193`; the separate `report_plan027.html` is
`a5556f8b...3fde`, and its bound v2 export is `c886d73f...8cb7` with zero
comparative-support rows and zero verdicts. Fresh 1440x900 Chromium opened the
workbench and both reference reports with no console/page errors: the Russian
report exposes candidate explanations, provenance, mechanism, and follow-up
tests with the inference view disabled, while the French confirmatory control
retains rank, support, Bayesian detail, and its enabled inference view. Focused
affected-surface verification passed 177 tests. The ordinary full suite could
not collect because the host lacks the pinned `open_web_retrieval` dependency;
this is an environment limitation, not a test failure. No provider call ran.

### Slice B - Threshold custody and sensitivity

1. [x] Create one named threshold/policy registry for every active constant that can
   change evidence contribution or headline interpretation. Record value,
   policy class, rationale, owner, and whether it is binding in the artifact.
2. [x] Remove the `0.4` hard relevance floor. Apply relevance continuously on the
   log scale, so only exact zero is neutral, and expose raw relevance plus its
   contribution effect.
3. [x] Remove the evidence-type-specific `5:1` cap from headline inference. Source
   type alone cannot determine diagnostic strength.
4. [x] Compute an uncapped finite-log update from the preserved raw vectors. Retain
   `5:1` and `20:1` only as named legacy stress scenarios, not privileged truth,
   and show whether rank, verdict, or strength language changes across them.
5. [ ] Separate diagnostic prose categories such as weak/moderate/strong from
   inferential gates. If a display label uses a cutoff, label it a display
   convention and ensure it cannot determine the update or verdict.

   Slice C removed the universal `2x` admission consequence for ordinary positive
   support. This item remains open because the strongest-verdict contract still
   uses fixed `0.70`/`0.50`/`0.20` posterior/sensitivity/residual floors plus one
   decisive or two moderate traces. Slice D should test whether those rules add
   value or merely recreate arbitrary conservatism under another name.

**Pass/fail vertical:** regenerate the accepted Brumaire presentation from its
frozen result and demonstrate raw, legacy-policy, and sensitivity lineage. Pass
only if the report states whether any headline conclusion is cap-dependent and
the accepted result bytes remain unchanged.

**Observed 2026-08-05:** Passed. The accepted result remains byte-identical at
`5fe6fbdd...5459`. The separate report and V2 export expose the binding uncapped,
continuous-relevance policy, per-item raw-to-effective lineage, cap-only stress
scenarios, and a reconstruction of the complete former `0.4` floor plus
`5:1/20:1` rules. The caps alone do not change Brumaire's current ranking; the
former floor swaps `h3` and `h1` below the unchanged `h2` leader and produces a
maximum support shift of `0.011203`. Persisted verdict prose is withheld because
it was reviewed against the old calculation. Focused verification passes 296
tests, the runnable repository suite passes 803 tests with 3 skips, and MyPy
passes 57 modules. The separate report and bound V2 export hash to
`b4db6d5b...3ef9` and `1f8770fb...eb96`. Fresh 1440x900 Chromium exercised the
four Brumaire graph modes and the Russian exploratory control with no overflow,
console, page, or request errors. No provider call was dispatched for this
deterministic replay. Item 5 was sequenced with Slice C because the then-current
`2x` discriminator eligibility still affected verdict calibration; Slice C
subsequently removed that coupling.

### Slice C - Mode-scoped semantic discrimination

1. [x] Stop treating a direct predeclared opposed prediction as universal
   eligibility for a diagnostic likelihood difference. Preserve it as strong
   confirmatory provenance.
2. [x] Extend the independent audit to classify the basis of each claimed
   difference: predeclared prediction, distinct same-case observation,
   inductively discovered clue, trace-production expectation, shared
   compatibility, or unsupported assertion.
3. [x] Prefer exhaustive review of every non-equal evidence-by-rival comparison.
   Because this is AI labor, first measure cost and incremental findings on a
   frozen case. If batching is needed, it must preserve complete pair coverage
   and failure locality rather than select only ratios over an arbitrary cutoff.
4. [x] Reject or re-elicit unsupported likelihood reasoning. Do not compress an
   otherwise preserved raw vector to `1.99`; record the rejected raw judgment
   and construct a separately audited effective vector.
5. [x] Bind the final audit to exact evidence, rival set, vector, and inference mode,
   rerun deterministic updating, and invalidate any terminal claim review whose
   dependencies changed. Fresh synthesis and terminal review belong to Slice D.

**Pass/fail vertical:** a fixture with a legitimate inductive discriminator and
one shared-compatibility pseudo-discriminator must preserve the first and reject
the second without relying on a `2x` eligibility threshold.

**Observed Slice C calibration (2026-08-05):** the frozen Brumaire raw testing
artifact contained 217 non-equal comparisons across 82 evidence rows and three
hypotheses. Luna Medium exhaustively reviewed them in 19 complete-row batches;
three transitively inconsistent rows were re-reviewed in one additional focused
call. The final coherent audit accepted 6 comparisons and rejected 211, including
132 classified as shared compatibility. Settled call-row cost was `$0.0535455`.
The raw testing hash remained `86b15ba6...273c1`; the separate effective artifact
hashes to `3c26ee70...d5a72`. Replaying current uncapped/continuous updating on the
effective graph changes the ranking from `h2, residual, h1, h3` to
`h2, h3, residual, h1` and compresses headline support to `0.2578, 0.2514,
0.2499, 0.2409`. Persisted synthesis and terminal review are therefore stale and
remain withheld; this calibration is not a republished historical conclusion.
The runnable deterministic suite passes 804 tests with 3 skips; the host-wide
collection remains unavailable only because `open_web_retrieval` is absent from
the available environment. MyPy reports no project issues across 57 source files
when external imports are ignored after their environment-level absence is recorded.

### Slice D - Integrated observation and documentation

1. [x] Run focused deterministic checks after each slice and the repository's
   ordinary complete gate at integration.
2. [x] Run one fresh non-mocked source-packet case through the complete pipeline, as
   required for any changed report/audit/schema behavior. Retain exact model,
   trace, cost, inference design, and artifact hashes.
3. [x] Inspect the analyst-facing report and workbench at the governed desktop
   boundary. Confirm report/export/UI parity and no numerical leakage in
   exploratory mode.
4. [x] Update architecture, validation, current status, and this plan with observed
   rather than intended behavior. Do not claim completion from fixtures alone.

**Observed Slice D run (2026-08-05/06):** Fresh workbench run
`run_20260806_010451_de86` used the bounded 18 Brumaire source packet and
theory-first rival material with `openrouter/openai/gpt-5.6-luna`, Medium base
reasoning, and High only for the terminal independent mechanism audit. The
governed shared-client revision was
`052ba48bebf6a7a93d44ceac2b1cd1a22f527034`; the aggregate admission cap was
`$5.00`, and the hard timeout was 900 seconds. The run completed and published
after two preserved terminal repair rounds. The second round received the
cumulative seven exact repair directives; every one of 23 frozen upstream field
hashes remained unchanged.

The initial exhaustive discriminator audit accepted 27 of 221 non-equal
comparisons. Subsequent hypothesis refinement made two post-selection changes,
so the final artifact correctly records `exploratory_post_selection`, identifies
all 82 evidence rows as formulation-visible, and neutralizes them for
confirmatory updating. The public report/export therefore expose no comparative
support rows or hypothesis verdicts. The final publication review accepted
115/115 atomic claims across 32 targets. `result.json`, `report.html`, and
`pt_export_v2.json` hash to `d9bcfa25...7b782`, `70467f50...a2b1`, and
`996a8d0f...ab5c`; bytes served through the workbench matched disk.

The trace contains 273 successful logical calls, four client retries, zero
terminal error records, and `$3.429925145` settled cost. Medium was adequate for
the exhaustive comparison audit. High found useful terminal mechanism defects
but also produced several malformed or empty structured responses that the
shared client recovered by bounded retry. This is route-specific operational
evidence, not a general model-quality result.

The authentic continuation exposed two host defects and supplied their
regression case: a persisted blocked mechanism audit was incorrectly reloaded as
accepted state, and a single terminal repair could not recover when revised
prose introduced a new blocked claim. Continuation now archives the blocked
audit, reuses the exact candidate, and re-audits it. Up to three configured
repair rounds are separately persisted, resumable from their exact baselines,
and receive a deduplicated cumulative directive ledger. Three is an operational
spend/iteration safety limit, not an epistemic rule; exhaustion preserves every
round and fails loud rather than discarding work.

Fresh 1440x900 Chromium opened the grouped analysis card and published report,
confirmed the exploratory appraisal/post-selection labels, non-numerical
readout, and 115/115 review result, and recorded zero console, page, request, or
HTTP errors. The runnable repository suite passes 806 tests with 3 skips; the
host-wide target still cannot collect `tests/test_acquisition_session.py`
because `open_web_retrieval` is absent. MyPy passes 57 source files, real-LLM
compliance passes 17/17 interfaces, Markdown links pass, and `AGENTS.md` is in
sync.

---

## Required Tests

### New or Updated Focused Tests

| Area | Required behavior |
|---|---|
| Inference readout | Exploratory status forbids public comparative support; confirmatory-eligible status permits it. |
| Report | Russian-style all-exposed result contains no support percentages/rank/verdict, but retains provenance, mechanism, and follow-up tests. |
| Export | Public export represents exploratory support as unavailable rather than four equal substantive weights. |
| Workbench | Mode explanation, confirmation, resume, and completed-report routing preserve the frozen design. |
| Bayesian math | Relevance is continuous; exact zero is neutral; no evidence-type cap silently binds; raw finite-log update is reproducible. |
| Sensitivity | Legacy `5:1` and `20:1` scenarios are reconstructable and cap-dependent conclusions are flagged. |
| Discriminator audit | Legitimate inductive reasoning can pass; shared compatibility fails; no `1.99` overwrite of raw values occurs. |
| Artifact integrity | Frozen input/result hashes are unchanged by presentation replay. |

### Integration Gates

- Focused pytest modules for every changed boundary.
- Full deterministic repository gate.
- MyPy on changed typed surfaces.
- Markdown links and generated `AGENTS.md` synchronization.
- One fresh non-mocked end-to-end case with complete trace inspection.
- Fresh desktop browser inspection of both exploratory and confirmatory output.

---

## Acceptance Criteria

- [x] Slice A's Russian diagnostic replay is mode-honest without result mutation.
- [x] Slice B exposes raw and sensitivity lineage and removes silent `0.4`/`5:1`
      binding from headline inference.
- [x] Slice C replaces universal predeclaration/`2x` eligibility with audited,
      provenance-aware semantic reasoning.
- [x] Confirmatory Brumaire-style output remains readable and reconstructable for Slice A.
- [x] Public report, export, and workbench agree on inference availability for Slice A.
- [x] Focused and runnable deterministic gates pass; the optional acquisition
      module remains uncollectable in this host environment.
- [x] One fresh non-mocked case and browser observation pass.
- [x] Canonical docs record observed behavior and remaining limitations.

---

## Risks And Stop Conditions

- **Schema compatibility:** making comparative support optional in the public
  export can break consumers. Version the boundary or provide an explicit
  unavailable variant; do not encode absence as equal weights.
- **Overcorrection:** suppressing meaningless neutral percentages must not turn
  into a claim that same-case discovery evidence has no inferential value.
  Preserve the open abductive-estimand decision and do not describe
  qualitative-only exploration as the academic optimum.
- **Audit cost:** all-pair review may materially increase calls. Measure before
  generalizing. Cost is a product constraint, not a reason to mislabel a cutoff
  as epistemology.
- **Unbounded model confidence:** uncapped does not mean unexamined. Preserve raw
  values, run stress scenarios, and keep source/trace-production critique. Stop
  if the report cannot make policy dependence intelligible.
- **Scope growth:** observability-weighted absence and typed nonexclusive rivals
  are next goals. Stop this plan once the mode and threshold boundary is
  truthful; do not absorb the full SOTA+ roadmap.
- **No semantic progress after three increments:** if mode repair, threshold
  custody, and audit redesign do not improve the stable examples, reassess the
  likelihood-update architecture before adding another guardrail.

---

## Recommendations Pending User Confirmation Before Implementation

1. Keep `exploratory_full_corpus` as the upload default, but make “exploratory
   appraisal—no percentages” explicit before dispatch. **Recommended: yes.**
2. Use uncapped raw finite-log calculation as the primary confirmatory estimate,
   with `5:1` and `20:1` retained only as legacy sensitivity scenarios.
   **Recommended: yes.**
3. Spend additional AI calls on exhaustive non-equal pair audit rather than
   selecting only `>=2x` comparisons. **Recommended: calibrate on one frozen case,
   then adopt if incremental findings justify cost.**
4. Preserve current accepted artifacts as historical evidence and regenerate
   presentation only. **Recommended: yes.**
