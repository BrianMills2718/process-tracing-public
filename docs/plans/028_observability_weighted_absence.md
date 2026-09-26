# Plan #028: Observability-Weighted Absence

**Status:** Complete — authentic accepted publication and desktop inspection passed
**Type:** implementation
**Priority:** Critical
**Blocked By:** None
**Blocks:** methodology-faithful failed-hoop inference; trace-production modeling

---

## Gap

**Current:** Pass 3b identifies missing predicted traces and asks whether the
accepted corpus could have carried them, but every finding remains qualitative.
This avoids equating source silence with world absence, yet it also discards
legitimate failed-hoop information when an admitted source was well positioned
to reveal a trace.

**Target:** In confirmatory-eligible designs, an independently audited silence
observation may update comparative support through a coherent likelihood vector
`P(source silence | H_i)` across every rival. Eligibility requires proof that the
pipeline looked for the trace, did not merely miss an extracted item, and names
at least one admitted source opportunity whose observability supports the
judgment. Raw semantic estimates remain immutable; deterministic code alone
performs the update and sensitivity calculation. Exploratory output remains
non-numerical.

**Why:** Academic process tracing treats failed hoop tests and the “dog that did
not bark” as potentially diagnostic, while making their force conditional on
the hypothesis, assumptions, source bias, and probability of observing the
trace. A blanket zero-update rule is therefore overly conservative; a unilateral
penalty or severity-to-number lookup would be methodologically incoherent.

---

## References Reviewed

- `CLAUDE.md` — source silence is not world absence; semantic work is LLM-first.
- `pt/schemas.py` — current qualitative `AbsenceEvaluation` contract.
- `pt/pass_absence.py` and `pt/prompts/pass3b_absence.yaml` — current source-scope
  conditioning and mechanical cap for unobservable traces.
- `pt/source_packet.py` — admitted source observability and known-gap contracts.
- `pt/bayesian.py` — deterministic coherent-vector update boundary.
- `docs/WHITEPAPER_optimal_automated_process_tracing.md` §6.6 — two-sided
  trace-production model and four missingness states.
- George Collier, [Understanding Process Tracing](https://www.cambridge.org/core/journals/ps-political-science-and-politics/article/understanding-process-tracing/183A057AD6A36783E678CB37440346D1) — test strength depends on assumptions and hypothesis specification; silence can be a clue.
- Andrew Bennett, [Disciplining Our Conjectures](https://www.cambridge.org/core/books/abs/process-tracing/disciplining-our-conjectures/15EC8729563ED558732E3867DC0C56D4) — Bayesian logic makes process-tracing assumptions explicit without exhausting the method.
- [Declaring and Diagnosing Research Designs](https://www.cambridge.org/core/journals/american-political-science-review/article/declaring-and-diagnosing-research-designs/3CB0C0BB0810AEF8FF65446B3E2E4926) — diagnostic observations have different ex-ante probabilities under rival causal processes.

---

## Adopted Contract

1. The observation is `source_silence`, never `world_absence`.
2. A candidate identifies one exact prediction, the complete query/extraction
   coverage checked, and one or more admitted source opportunities.
3. Each opportunity records source identity, trace-if-true observability,
   false-assertion risk, preservation/access limitations, and rationale. No
   genre lookup table assigns probabilities.
4. The estimator emits one positive raw silence-likelihood vector across the
   complete frozen rival set. It does not emit a target-hypothesis penalty.
5. An independent auditor reviews query completeness, partial observations,
   source opportunity, rival-relative direction, magnitude, and missingness
   state. `absent_from_extraction` and `absent_from_query` are pipeline failures;
   an unsupported source opportunity is qualitative/acquisition-only.
6. Deterministic integrity binds the accepted audit to the exact prediction,
   rivals, sources, corpus, raw vector, inference design, and testing hash.
7. Only accepted `source_silence` vectors enter confirmatory updating. Raw and
   no-absence counterfactual results remain visible; exploratory and
   post-selection modes expose qualitative appraisal only.
8. Multiple silences sharing a trace or observation channel must be modeled as
   one joint item or explicit dependence group; source count never multiplies
   weight by itself. Every accepted single-source silence is also inserted into
   that source's deterministic dependence group before updating.

## Smallest Useful Vertical

Implement one predeclared prediction with one admitted high-opportunity source
and one low-opportunity negative control. Pass if the first produces an audited
non-equal vector and a reconstructable support delta, while the second remains
qualitative with no numerical effect. Fail if a partial observed trace is called
absent, an unknown source is cited, a unilateral penalty is emitted, exploratory
percentages reappear, or any raw testing artifact mutates.

## Files Expected To Change

- `pt/schemas.py`, `pt/pass_absence.py`, and absence/audit prompt YAML
- new independent absence-audit pass and focused integrity helpers
- `pt/bayesian.py`, `pt/pipeline.py`, `pt/report.py`, and `pt/export.py`
- trace host/workbench stage contracts if the audit becomes a visible stage
- focused schema, absence, audit, update, pipeline, report/export, and workbench tests
- canonical architecture, validation, status, and roadmap after authentic observation

## Acceptance Criteria

- [x] Typed raw and audited silence-likelihood lineage is hash-bound and replayable.
- [x] High-opportunity silence can change confirmatory comparative support.
- [x] Low/unsupported opportunity, query failure, extraction failure, and partial observation cannot update.
- [x] No fixed severity, genre, or observability band is silently converted to a likelihood.
- [x] Dependence and no-absence sensitivity are visible.
- [x] Exploratory report/export remain non-numerical.
- [x] Focused deterministic and affected repository gates pass.
- [x] One fresh non-mocked source-packet run demonstrates the semantic vertical.
- [x] Documentation records cost, model route, hashes, effect, and non-claims.
- [x] Governed desktop inspection passes on a published or explicitly draft report.

## Non-Claims And Stop Conditions

This plan does not prove that a missing event never occurred, calibrate LLM
probabilities as frequencies, establish source completeness, or validate the
method across cases. Stop before numerical integration if the independent audit
cannot distinguish source silence from extraction/query failure, if the result
requires a fixed severity-to-LR mapping, or if dependence would double-count the
same missing trace.

### Slice A — Typed estimator/auditor seam

- [x] Add a rival-complete raw source-silence vector and explicit four-state
  missingness contract without changing legacy qualitative findings.
- [x] Separate provider-owned audit judgments from runtime-owned candidate hash
  and reviewer lineage.
- [x] Fail loud on stale/incomplete audits, partial observations, incomplete
  queries, unknown source opportunities, or incomplete rival vectors.
- [x] Convert only accepted candidates into ordinary coherent likelihood vectors
  consumable by deterministic updating.
- [x] Bind this seam into confirmatory pipeline orchestration and persistence.

**Observed locally:** the focused seam passes 13 tests. Its high-opportunity
fixture moves equal two-rival support from `0.50` to `0.166667` for the
failed-hoop hypothesis using the complete `{h1: 0.15, h2: 0.75}` silence vector.
Query failure, a partial observed trace, no admitted opportunity, a stale audit,
and an incomplete rival vector all fail before updating. The affected six-module
regression set passes 228 tests; MyPy passes 58 source files. No provider call
has run, so this slice is not yet live-validated.

### Slice B — Pipeline, resumable host, and public sensitivity

- [x] Admit numerical source silence only for theory-first or split designs with
  an accepted source actually covered by the frozen input.
- [x] Bind the audit to candidate bytes, the exact audited testing artifact,
  inference mode, rival/evidence sets, admitted source set, and reviewer route.
- [x] Reject reused observation-channel dependence groups until one joint
  likelihood vector is supplied.
- [x] Preserve unchanged positive testing, the absence-adjusted testing input,
  the audit resolution, and a no-absence Bayesian counterfactual.
- [x] Apply the same uncapped policy analysis in full-pipeline and resumable
  workbench execution.
- [x] Show accepted vectors and with/without-source-silence shifts in the report
  and V2 export while withholding them from exploratory output.

**Observed locally:** the affected absence, pipeline, schema, Bayesian, export,
workbench, and view-renderer set passes 294 tests. MyPy passes all 58 source
files; LLM-interface compliance covers 18/18 modules; Markdown link integrity
passes. The resumable-host fixture persists `absence_audit_resolution.json`,
`absence_adjusted_testing.json`, the embedded no-absence result, and a Bayesian
update trail containing the accepted source-silence datum. Changed testing,
changed inference design, shared observation channels, unsupported sources,
partial observations, and exploratory publication all fail or remain
nonnumeric as specified. No provider call has run for Slice B, so semantic
quality, cost, and browser presentation remain unobserved.

### Slice C — Authentic Luna Medium canary

- [x] Add a stable synthetic source-packet fixture with one certified-complete
  formal-action channel and one deliberately unavailable private channel.
- [x] Attempt the governed full pipeline and inspect the exact failed trace
  before changing the model or prompt contract.
- [x] Separate provider-owned absence output from runtime-owned audit, adjusted
  testing, and Bayesian artifacts.
- [x] Complete a successor semantic run through audited source-silence updating.
- [x] Inspect its explicitly draft or accepted report at the governed desktop viewport.

**First authentic attempt:** trace
`plan028-source-silence-canary-20260805` reached Pass 3b after successful Luna
Medium extraction and testing, then failed before generation because the
provider rejected the `AbsenceResult` response schema. Trace inspection showed
that the provider had incorrectly been asked to emit persisted runtime fields,
recursively pulling `TestingResult`, `BayesianResult`, and audit resolution into
the semantic response. Successful top-level calls cost `$0.0070266`; the failed
call has no reported usage or cost. `AbsenceResponse` now exposes only
`evaluations` and `source_silence_likelihoods` (5,279 schema bytes versus 29,633
for the persisted result). The 294-test affected gate and MyPy pass after this
repair. The failed run remains retained as transport-contract evidence; no
semantic source-silence judgment was produced.

**Second authentic attempt:** trace
`plan028-source-silence-canary-20260805-v2` proved the smaller absence schema no
longer failed at admission, but stopped earlier when the pre-existing
discriminator consistency repair remained incoherent for
`evi_rule_12_citation`. Root-trace successful calls cost `$0.00793008`; one
child transport attempt took 748 seconds before recovery. The retained first-run
discriminator artifact also revealed that extraction had described an inferred
nonmention as positive evidence and Pass 3 had already assigned it a likelihood
ratio. That would bypass or double-count Pass 3b. Extraction v1.6 now permits
only explicitly asserted non-occurrences as ordinary evidence; Testing v3.1
neutralizes inferred omission; discriminator audit v2.1 rejects it as a quote
custody mismatch. Completeness certification remains available to Pass 3b as
observation-opportunity evidence. That custody correction was exercised in the
successor run below.

**Successful semantic canary:** persisted run `run_20260806_131639_463f` used
`openrouter/openai/gpt-5.6-luna` at Medium reasoning under the exact governed
`llm_client` revision `052ba48bebf6a7a93d44ceac2b1cd1a22f527034` and a `$5`
aggregate admission cap. The first replay exposed a prompt contradiction: the
absence pass treated an exhaustive-list certification as partial observation of
the omitted trace. Pass 3b v1.2 now distinguishes target-trace evidence from
observation-opportunity evidence and explicitly checks every complete or
exhaustive admitted source before returning.

The corrected semantic pass produced one high-opportunity candidate for the
missing formal-delegation sequence and one qualitative private-source control.
The candidate checked all 18 extracted evidence IDs, cited
`source_a_complete_minutes`, reported no partial observation, used dependence
group `formal-delegation-motion-in-certified-minutes`, and supplied the complete
vector `{h1: 0.03, h2: 0.96, h3: 0.97}`. The independent Luna Medium audit
accepted it with candidate hash
`ec83cddae9d1ddd6cc2348e10ced5e58aee3f2255e4ba0f012d81a7b36cedb87`,
testing hash
`745eab8e8307b39e57441ff8c165a3f9a312679638f5a278dbea0cd064ba851f`,
and audit-context hash
`4e1922261796792cfdf4c7f16426216ce358d0e62b01d64ba82be9ae0c8122cc`.
It kept the unavailable private-bargain trace qualitative and non-damaging.

Authentic observation also found that the accepted synthetic silence initially
sat outside deterministic source pooling. The integration now attaches every
accepted single-source silence row to its grounded source-dependence group and
fails loud for a multi-source candidate until a typed joint-source dependence
contract exists. After conservative same-source pooling, comparative support
changed from `h1=0.075625, h2=0.072660, h3=0.695378,
H0_residual=0.156337` without source silence to `h1=0.022547,
h2=0.114160, h3=0.739370, H0_residual=0.123923` with source silence.
This is a source-conditional sensitivity result, not a truth probability or a
claim that formal delegation was absent from the world.

The full root trace recorded 85 successful LLM calls, 1,365,500 tokens, no LLM
errors, and `$0.206216905` total cost. Most calls belonged to the pre-existing
terminal claim-review last mile. Mechanism audit passed after conservative
corrections and synthesis completed, but terminal publication remained blocked
after one bounded repair because six mechanism constraints were still material.
An explicitly unreviewed `report.draft.html` was generated from the preserved
pre-review result; its HTML contains the accepted vector and the with/without
source-silence table. No browser runtime was available in this environment, so
governed 1440×900 visual inspection and accepted publication remain open. This
does not invalidate the completed Plan 028 semantic vertical.

**Post-run report remediation:** the preserved authentic canary was regenerated
through the corrected report renderer and inspected in Chromium at 1440×900.
The executive summary now links directly to the accepted source-silence
sensitivity; the expanded section exposes the 0.98 trace-if-true observability,
0.01 false-assertion probability, opportunity rationale and limitations,
dependence group, Luna reviewer route, audit reasoning, and bound hashes. Full
hypothesis and prediction labels wrap without hard truncation. The page had no
document-level horizontal overflow, console errors, failed requests, or graph
regression. The synthesis prompt now distinguishes the positive-evidence
diagnostic matrix from accepted source-silence discrimination and forbids
laundering an omission conclusion through the extraction item that established
source opportunity. Focused deterministic tests pass; a fresh provider rerun of
that prompt wording remains terminal verification rather than a prerequisite
for this browser presentation checkpoint.

**Fresh accepted publication canary:** persisted run
`run_20260806_143900_6d99` reran the complete governed pipeline with
`openrouter/openai/gpt-5.6-luna` at Medium reasoning, runtime
`052ba48bebf6a7a93d44ceac2b1cd1a22f527034`, and a `$5` aggregate admission
cap. The independent absence audit accepted
`absence_h1_formal_delegation` with vector `{h1: 0.03, h2: 0.86, h3: 0.94}`
and candidate hash
`101a633b88628cfac92097987bef58ff311927b02dc0725eec45876775189a46`.
Comparative support moved from `h1=0.123077, h2=0.090940, h3=0.597572,
H0=0.188411` without source silence to `h1=0.048317, h2=0.112686,
h3=0.683994, H0=0.155003` with it.

The canary exposed terminal-review reliability defects rather than an inference
failure: synthesis evidence lists could reverse the accepted likelihood
direction; Luna repeatedly invented wrapper paths, one-based terminal indices,
and wrong artifact labels; whole-section regeneration introduced new prose
claims; and a prose patch copied reviewer diagnosis despite an explicit prompt
rule. Likelihood-direction reconciliation now uses the accepted matrix.
Artifact locators are restored only for unique exact or bounded structural
matches. Later synthesis-only repair rounds use the existing hash-bound prose
patcher, and deterministic validation rejects verbatim reviewer diagnosis.
Unsupported claims are deleted without replacement. Rejected intermediate
review and repair artifacts remain preserved beside the accepted lineage.

The final independent review accepted all 67 atomic claims. The result hash is
`f3316aecdb2de29da64d73ee46e5192a646d5f9d5cea95525591f783350de23a`
and the report hash is
`874359b607a1e3b2f5d6a3ae703c5f0b32e16ca9e5e5eba59846ad45d89daae4`.
The complete trace contains 147 successful logical call rows, five internal
retries, 5,148,526 tokens, and `$0.665927835` settled cost; central claim
inventory/review accounted for 125 calls and about `$0.602`, making terminal
audit batching the dominant efficiency concern. `audit_result_quality.py`
reports 100/100 automated readiness, 15/15 methodology coverage, and 100/100
report-surface safety; broader claim scope remains capped at 82/100 by the
declared packet limits. Fresh 1440×900 Chromium opened the source-silence and
assumption disclosures with no overflow, console, page, or request errors.
This completes the single synthetic case boundary, not representative
calibration or a general claim about archival source silence.
