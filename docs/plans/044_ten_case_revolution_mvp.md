---
plan_id: "process_tracing#44"
dependencies: []
dependencies_reviewed: "2026-09-15"
---
# Plan 044: Ten-Case Revolution MVP

**Status:** In progress — technical MVP deployed; representative professor review remains
**Type:** implementation
**Priority:** Critical
**Blocked By:** None
**Blocks:** N-case trace contracts, source development, cross-case UI, MVP review

---

## Gap

**Current:** Plans 038, 041, and 042 provide an accepted two-case Romania–Myanmar
study. They do not establish a defensible ten-case selection, and several durable
trace, comparison, API, and UI contracts assume exactly two cases.

**Target:** A professor-reviewable research program containing ten full
within-case process-tracing studies at the analytical depth and inspectability
of the accepted 18 Brumaire analysis, followed by a separate SOTA+ cross-case
synthesis that consumes those completed studies. The accepted source packets,
source-limited traces, and five-block comparison remain foundations; they are
not themselves the terminal ten-case result. The professor can also launch a
real multi-document analysis of one bounded case through a simple
bring-your-own-corpus path.

**Why:** Ten complete cases can expose pathway variation, failed challenges, scope
conditions, dependence, and construct boundaries that a single pair cannot.
The set remains purposive and mechanism-oriented; it is not a representative
sample and does not license prevalence, average-effect, necessity, or
sufficiency claims.

## Corrected MVP Contract

Stakeholder review on 2026-08-14 exposed a material contract error: the plan
treated a compact `CaseTrace` as though it were the intended completed unit of
analysis. A `CaseTrace` is now explicitly an intermediate projection. Each
selected case must additionally expose a full causal question, rival set,
observable implications, admitted/rejected/nondiagnostic evidence universe,
rival-relative tests, qualified mechanism, conclusion and alternative reading,
uncertainty, exact source step-down, and decision-linked next-evidence agenda.

The selected French Revolution case now has its own source-limited full study
for the broad 1789–1799 question. The accepted theory-first 18 Brumaire report
remains a separate target-depth reference for one endpoint inquiry; it does not
substitute for, or supply evidence to, the broader selected case.

The public study and the technical workbench also have separate navigation
contracts. Research readers see program overview → individual case studies →
cross-case synthesis → methodology → progressively disclosed evidence.
Operators see analysis setup → run progress → source evaluation → stages →
diagnostics and receipts. Neither navigation surface mixes the other role's
primary actions.

The approved professor-run extension keeps that separation. It reuses the
technical execution engine but presents a research intake: one causal question,
several documents about one case, and optional theory or rival material. It is
not an automatic mixed-corpus case selector or a shortcut around full within-
case analysis.

## Professor Bring-Your-Own-Corpus Design (accepted 2026-08-16)

### Current-to-target delta

The current workbench persists one `.txt`, `.md`, or `.text` upload and creates
one durable `TraceRun` from one `input_path`. It can already checkpoint stages,
resume, enforce an aggregate budget, and render reports. PDF extraction exists
in `pt.acquisition_session` but is not connected to document upload. Theory,
source-packet, and prior inputs are exposed as local filesystem paths, which a
remote professor cannot provide.

The MVP target is one first-class corpus receipt compiled from several admitted
documents. The professor never supplies a server path. The intake persists or
extracts each document, assigns stable source identity, records exact custody,
assembles the source-marked analysis text and minimal honest source packet, and
passes those artifacts to the existing `TraceRunRequest`/`TraceHostStore` seam.

### Canonical example

Input: two or three documents about one bounded historical or policy episode,
including at least one embedded-text PDF; one causal question; optional pasted
theory/rival material.

Action: upload, inspect the corpus receipt, select **Explore this corpus** or
**Test specified explanations**, accept the provider/cost preflight, start the
run, leave the page, and reopen it.

Inspectable result: a research-oriented progress view and a source-steppable
`draft`, `blocked`, or `accepted` report retaining document/page identity,
question, inference mode, execution trace, cost, claim limits, and exact resume
boundary.

Non-claim: successful execution does not establish corpus completeness,
historical truth, calibrated numerical support, arbitrary-document support,
automatic multi-case design, or production service maturity.

### Contracts and rules

- `CorpusReceipt/v1` is code-owned custody, not an LLM judgment. It records the
  corpus/run identity; original filename and media type; original and extracted
  SHA-256; extraction method/version; available page or section boundaries or
  an explicitly document-level boundary; inclusion, exclusion, and duplicate
  disposition; stable source id; assembled-corpus marker; and total admitted
  size.
- The assembled text retains unambiguous source and page markers. The generated
  minimal source packet labels unknown author, kind, date, reliability, and
  observability fields as unassessed rather than asking a deterministic rule to
  infer them.
- Exploratory mode exposes the admitted corpus to rival formulation and must
  suppress any implication of independent confirmation. Theory-first mode
  persists user-pasted theory/rival material before corpus exposure and binds
  the exact theory digest into the run.
- The browser exposes no filesystem path, model route, retry count, or raw
  schema in the primary journey. Those remain in advanced technical details.
- One corpus represents one bounded case. Mixed-case ambiguity blocks intake
  with guidance to create separate case analyses.
- Supported MVP inputs are text, Markdown, and PDFs with extractable embedded
  text. Empty/unreadable or scanned PDFs fail visibly; OCR is next-version work.
- Aggregate size, page, cost, and latency boundaries are selected from the
  authentic vertical's measured payload and route evidence rather than invented
  in advance.
- Every completed expensive stage is checkpointed. A late semantic gate changes
  status to `blocked` and names the exact resume event; it does not erase useful
  upstream output or silently rerun the whole corpus.
- Because an invited external researcher can submit data and cause paid calls,
  the hosted pilot must disclose provider transmission, prohibit confidential
  uploads, enforce a server-side aggregate spending cap, restrict the shared
  session to the intended reviewer, and provide explicit run/corpus deletion.

### Next-version `CorpusProject` boundary

The future design promotes the one-run receipt into a versioned project with
multiple independently accepted case corpora. It adds heterogeneous
PDF/Word/HTML/OCR adapters; editable source metadata and criticism; page- and
paragraph-context anchors; document/version/deduplication graphs; consent-based
gap retrieval and admission; per-user access, quota, retention, and cancellation;
keyed exact-target audit contracts with semantic chunk/resume; and the explicit
composition `case corpus -> full within-case study -> accepted projection ->
audited cross-case synthesis`. None of those capabilities may be implied by the
bounded MVP intake.

### First vertical and reset boundary

The next visible slice extends the existing upload/run consumer path for the
canonical two-or-three-document example. It includes corpus custody, plain-
language mode selection, corpus receipt rendering, one durable run creation,
leave/reopen progress, and source identity in the final or blocked artifact.
Focused contract/API/browser checks precede one representative paid canary and
one full live non-mocked E2E. The exact call count, context size, completion
latency, and settled cost are measurement outputs; no paid dispatch or public
deployment is implied by this design approval.

If the slice requires a new analysis engine, broad account system, automatic
multi-case segmentation, OCR program, or generalized document platform before
the authentic example can run, stop and return to the existing trace-host seam.
If a late gate blocks, preserve the result and repair/resume only the failed
decision rather than restarting the full run.

The proposed implementation-ready bridge between those two analytical levels
is specified in
[`TEN_CASE_COMPARATIVE_METHOD_CONTRACT.md`](../research/TEN_CASE_COMPARATIVE_METHOD_CONTRACT.md).
It defines the eight common case questions, shared construct vocabulary,
parent-level cross-case explanation families, versioned full-case projection,
five-block consumer rules, qualitative dependence and sensitivity suite, and
separate-audit semantics. Its provider-free Romania/Myanmar probe shows that the
projection can preserve opposite outcomes and case-specific uncertainty without
mistaking either preliminary trace for a completed case. The contributor
accepted the exact contract on 2026-08-16; no paid case execution is authorized
by the document alone.

---

## References Reviewed

- `CLAUDE.md` - repository execution and verification policy.
- `input_text/revolution_study/study_design_v1.json` - frozen study question,
  discovery contract, and outcome ontology.
- `pt/revolution_selection.py` - accepted pair-selection transport, audit, and
  materialization boundary.
- `pt/schemas_study.py` - pair-specific durable selection and trace contracts.
- `docs/plans/038_revolution_discovery_corpus.md` - accepted 1,963-case inventory
  and selection lineage.
- `docs/plans/041_revolution_case_source_development.md` - source-developed
  Romania and Myanmar traces.
- `docs/plans/042_revolution_comparative_study.md` - bounded two-case comparison
  and professor journey.
- Humphreys and Jacobs, *Integrated Inferences*, “Case Selection” - selection is
  question- and model-dependent rather than governed by one generic rule.
- Gerring, “Case Selection for Case-Study Analysis” - canonical case-role
  vocabulary and risks of mixing logics without declaring them.
- “Selecting Cases for Comparative Sequential Analysis” - mechanism- and
  sequence-oriented staged selection for scope and equifinality.
- Bengtsson and Ruonavaara, “Comparative Process Tracing” - reconstruct and
  analyze each case's mechanisms and periodization before structured comparison.
- George and Bennett, *Case Studies and Theory Development in the Social
  Sciences* - structured, focused comparison and typological theory.
- Lieberman, “Nested Analysis as a Mixed-Method Strategy” - relevant mixed-method
  alternative, not a claim licensed by the present purposive set.
- Zaks, “Relationships Among Rivals” - rival relationships can change inference
  and must remain visible.

---

## Files Affected

First increment:

- `input_text/revolution_study/ten_case_selection_design_v2.json` (create)
- `input_text/revolution_study/ten_case_finalists_v2.json` (create)
- `pt/revolution_ncase_selection.py` (create)
- `pt/prompts/revolution_ncase_preoutcome_matrix.yaml` (create)
- `pt/prompts/revolution_ncase_selection.yaml` (create)
- `scripts/compile_plan044_ten_case_selection.py` (create)
- `scripts/compile_plan044_selection_execution.py` (create)
- `scripts/run_plan044_ten_case_selection.py` (create)
- `tests/test_revolution_ncase_selection.py` (create)
- `docs/plans/CLAUDE.md` (modify)

Successor increments will declare their exact contract, source, API, and UI
surfaces before mutation.

N-case adoption increment:

- `input_text/revolution_study/ten_case_study_adoption_v1.json` freezes the
  accepted v6 selection digest, authentic inventory, inherited Romania/Myanmar
  trace lineage, and the France/Hungary source-development cohort.
- `pt/revolution_ncase_study.py` owns the versioned aggregate study contract and
  compiler. It references immutable case-local v1 traces without rebinding them
  to the ten-case selection, translates focused blocks from selection refs to
  case IDs, and records per-case development readiness.
- `tests/test_revolution_ncase_study.py` proves the exact authentic vertical and
  fails closed on selection drift.

The aggregate is the N-case seam. It does not replace `CaseTrace/v1`, force one
ten-case rival simplex, or treat all 45 unordered pairs as comparisons. Future
source and trace cohorts produce immutable case-local artifacts; focused blocks
consume only the cases and constructs their questions require.

Romania and Myanmar now exercise the full analytical seam rather than only the
preliminary trace seam. The accepted canary at
`~/projects/data/process_tracing/revolution_study/v1/full_case_canaries/plan044_romania_myanmar_v17`
contains one source-limited `FullCaseStudy/v1` and one separately audited,
accepted `FullCaseComparativeProjection/v1` for each opposite-outcome case.
Romania's terminal audits retain all 34 full-case and 44 projection surfaces;
Myanmar's retain all 33 full-case and 47 projection surfaces after a targeted
two-surface repair and repair-only re-audit. The complete lineage used 19 model
calls, reported zero model errors, and settled at `$0.09694495` under the
approved aggregate `$1.50` cap. This validates the executable workflow and its
source-bounded guardrails; it is not a human validity judgment or a cross-case
causal result.

The next-evidence acquisition bridge is now executable for those completed
cases. `FullCaseAcquisitionAgenda/v1` binds each target to the exact accepted
full-case, projection, and source-packet digests, then delegates search/fetch to
the existing `open_web_retrieval` seam. `FullCaseAcquisitionCandidateReceipt/v1`
records every hit or query failure as `review_required`, fixes admitted sources
at zero, and requires source criticism, custody review, explicit packet
admission, and a full-case rerun before inference can change. A provider-free
exercise compiled all four Romanian and five Myanmar targets. A bounded live
Tavily exercise returned two candidates for each Romanian target after a mixed-
capability query bug was corrected; the candidate set included both potentially
useful archive leads and unsuitable/adjacent results, confirming that retrieval
must remain discovery rather than evidence admission.

The same increment pins `llm_client` revision `c2f3693...cb381f`, whose indexed
rooted trace summaries replace repeated full scans of the 27 GB observability
database. The fresh runtime-bound canary at
`plan044_runtime_indexed_v18` retained three authentic calls across two blocked
attempts for `$0.021427905`; its full budget-scope receipt summarized in 0.00852
seconds. The runtime/observability boundary therefore passed, but the analytical
canary did not: one audit omitted a required surface, and a second valid audit
blocked an edge that the current target-only repair schema cannot repair. This
is a visible full-case repair-coverage gap, not a successful terminal case run,
and further stochastic retries were stopped.

The v23 successor closes that repair gap and supersedes v18 as the current
runtime proof. Full-case repairs now cover every auditable question, rival,
relationship, test, stage, edge, and source-criticism surface while preserving
code-owned identities and requiring separate re-audit. Projection catalogs now
carry exact full-case source-limit and next-evidence lineage; projection audits
receive the frozen study context needed to judge mandatory sensitivity and
block-role surfaces without mistaking them for historical evidence. Code also
binds input and repair hashes instead of asking the model to reproduce
provenance. The clean v23 run completed both opposite-outcome cases in one
attempt with 14 model calls, 486,894 tokens, zero model errors, and
`$0.073695655`. Both full cases are `source_limited_complete`; both projections
are accepted; all four terminal semantic hashes recompute; and each case exports
five decision-linked acquisition targets. This establishes two of ten completed
full cases and an executable common pipeline, not a terminal cross-case result
or expert validation of the historical judgments.

The France-Hungary successor generalized the same runner to frozen source/trace
cohorts, preserved larger admitted packets rather than truncating evidence, and
supported two bounded full-case repair/re-audit rounds. Hungary's v29 projection
audit omitted one mandatory surface; the v24-v29 lineage and its
`$0.099083255` cost remain preserved as superseded execution history. The v31
targeted continuation accepted Hungary without rerunning France. Later bounded
cohorts completed the two Russian cases, East Germany and Velvet, and Iran and
May 1968. The terminal registry now binds all ten accepted projections. Its
two-call comparison and separate audit produced five focused blocks, four
retained qualified claims, five evidence targets, and one removed overstatement
at `$0.034711425` with no model errors. This is the current source-limited
comparative result, not a representative sample, effect estimate, calibrated
probability, or historical truth claim.

France-Hungary source-cohort increment:

- `input_text/revolution_study/france_hungary_source_cohort_v1.json` freezes one
  focal source need per case, four represented analytical roles, direct
  institutional locators, edition and translation lineage, expected trace
  production, source risks, and stopping rules before retrieval.
- `input_text/revolution_study/france_hungary_source_cohort_correction_v1.json`
  preserves the observed empty Founders Online retrieval and hash-binds the
  role-preserving replacement with a retrievable Gouverneur Morris diary
  excerpt; the original frozen candidate remains visible in the base contract.
- `pt/revolution_ncase_source_development.py` binds the cohort to the exact
  accepted N-case study and inventory, then emits the existing
  `ComparativeSourceDesign/v1` and `CaseSourcePlan/v1` contracts rather than a
  parallel source or trace format.
- `scripts/run_plan044_source_cohort.py` uses the existing
  `open_web_retrieval` custody seam, retains Plan 044 trace identity, supports
  receipt-bound restart after partial acquisition, and prepares the existing
  three-call assessment/review manifest without dispatching a model.
- `tests/test_revolution_ncase_source_development.py` proves exact N-case,
  inventory-boundary, role, source-limit, and locator lineage.

This first bundle is a reviewable candidate universe, not an assertion of
corpus completeness. Source assessment may require additional works before a
case is trace-ready, particularly across the French Revolution's long phase
boundary and the Hungarian revolution's multilingual intervention record.

France-Hungary packet-completion increment:

- The authentic three-call cohort review completed at revision `4561bd7` with
  zero model errors and retained both cases honestly as `source_limited`. It
  admitted all eight works, accepted the paired source review with limits, used
  238,307 tokens, and cost `$0.02534089` under trace
  `plan044-france-hungary-source-cohort-v1`.
- `input_text/revolution_study/france_hungary_source_packet_completion_v1.json`
  freezes the two observed missing needs per case before retrieval: French
  institutional phase transitions and the Brumaire endpoint; Hungarian domestic
  authority fracture and the intervention/restoration endpoint. Eleven targeted
  works cover those needs without treating document count as a stopping rule.
- The first authentic completion retrieval failed before content custody because
  the Perpignan legal archive presented an unverifiable TLS chain.
  `france_hungary_source_packet_correction_v1.json` preserves that failure and
  hash-binds a role- and work-preserving replacement: the same 1791 Constitution
  from the Élysée page with explicit French National Archives lineage.
- `NCaseSourcePacketSpecification` and
  `freeze_ncase_source_packet_completion` bind the supplement to the exact
  terminal source manifest, accepted N-case study, selection, inventory, and
  inherited comparative source design. The existing complete-packet and
  five-call review contracts remain the execution seam.
- `scripts/run_revolution_source_packets.py` now accepts that N-case-bound input
  while preserving the accepted Plan 041 route. Paid execution must match the
  trace ID frozen in the prepared manifest.
- The authentic five-call completion run finished under trace
  `plan044-france-hungary-source-packets-v1` with zero model errors, 435,418
  tokens, and `$0.09629956` settled cost. Independent review accepted both
  complete packets with limits. France retains ten distinct works and Hungary
  nine; both remain honestly `source_limited`, so the next trace may test only
  the bounded opening/transition/endpoint claims carried by those packets.
- `scripts/run_revolution_case_traces.py` now accepts any exact terminal
  two-case source-packet manifest while preserving its Plan 041 defaults. The
  prepared Plan 044 trace cohort binds source-manifest SHA-256
  `a2298c16...00dc`, trace ID
  `plan044-france-hungary-case-traces-v1`, the two complete packet hashes, and
  the existing five-call design → audit → isolated traces → terminal-audit
  workflow without dispatching a model during preparation.
- The completed trace lineage preserves the original run and two corrected
  continuations. The original France proposal supplied fresh-mode-only quote
  and candidate-disposition fields in legacy admitted-span mode; code now
  discards those unused fields without changing anchor selection or semantic
  judgments. The final terminal audit accepted both traces with conservative
  corrections. Across all attempts, custody records seven provider calls,
  393,937 tokens, `$0.051309595`, and zero hidden retries.
- France now has five implication appraisals, three stages, and two
  observed-sequence edges; Hungary has five appraisals, four stages, and three
  contested causal links. Both remain `source_limited` and expose exact source
  anchors plus targeted next evidence.
- `plan044_adoption_v2/study.json` adopts the exact new trace manifest and case
  hashes alongside the immutable Romania/Myanmar traces. The ten-case aggregate
  therefore distinguishes four inspectable traces from six selected cases whose
  sources are still pending.
- The existing workbench now opens on the ten-case study, shows the five–five
  design and all ten cases before the earlier two-case foundation, and lets a
  researcher open any of the four exact source-grounded traces inline. The same
  surfaces are available at `/api/revolution-study/ncase` and
  `/api/revolution-study/ncase/cases/{case_id}`.

---

## Plan

### Steps

1. Freeze the bounded research purpose, outcome-independent eligibility rules,
   theoretical roles, focused comparison blocks, non-claims, reserves, and
   replacement rules.
2. Compile a twenty-finalist selector packet from the authentic Plan 038
   inventory through a strict whitelist that excludes explicit outcome fields,
   while exposing reviewed identity/boundary context separately and acknowledging
   that this context can reveal endpoints.
3. Obtain a pre-outcome eligibility and comparability matrix, freeze it, then
   join the separately retained outcome ledger and select five transformations
   and five non-transformations.
4. Independently review outcome-driven eligibility, fame/source convenience,
   post-hoc theory, dependence, construct drift, and split/merge sensitivity.
5. Version pair-specific durable contracts for N-case traces and structured
   comparison blocks without mutating the accepted v1 pair.
6. Develop sources and traces in cohorts, beginning with France and Hungary,
   while keeping Romania and Myanmar as the stable end-to-end example.
7. Treat every compact source-limited `CaseTrace` as an intermediate research
   projection rather than a completed case study.
8. Attach the accepted theory-first 18 Brumaire endpoint analysis to the French
   selection as a non-completing depth reference and expose the scope mismatch.
9. Accept and implement `FullCaseComparativeProjection/v1`, including the
   common-question, construct, lineage, dependence, and sensitivity fields
   required by the terminal comparison. The terminal consumer must reject a
   preliminary `CaseTrace/v1` as a completed input.
10. Implement the nonnumerical `FullCaseStudy/v1` producer and separate-audit
    contract over the frozen preliminary design, trace, and complete source
    packet; require eight common questions, exhaustive rival and implication
    coverage, typed causal edges, contextual source criticism, exact anchors,
    and decision-linked next evidence.
11. Exercise the implemented seam on one full transformation and one full
   non-transformation before scaling to the remaining cases.
12. Execute all ten selected cases against the same full-case acceptance contract.
13. Re-run the bounded five-block comparison over those ten completed studies
    without averaging case-level scores.
14. Separate the public research interface from the technical execution
    workbench and keep evidence/provenance behind progressive disclosure.
15. Run human plausibility review and the representative professor journey;
    bind readiness to the exact revision and authentic model route.
16. Defer representative numerical calibration and stronger contamination
    tests to post-MVP; keep numerical updating explicitly experimental.
17. Compile several uploaded documents about one bounded case into an immutable
    source-aware corpus receipt and minimal honest source packet.
18. Expose the two plain-language inference modes, provider/cost preflight, and
    durable background progress through the professor-facing path while keeping
    technical controls separate.
19. Exercise upload-to-report with a small authentic corpus, one real governed
    model route, leave/reopen behavior, and exact source drill-down before asking
    the professor to use it.
20. Retain heterogeneous ingestion, OCR, automatic multi-case projects,
    consent-based retrieval, and multi-user service controls as the documented
    next-version `CorpusProject` frontier.

### MVP prompt-behavior sanity check (diagnostic, numerical promotion withheld)

The bounded nine-scenario smoke contract in
[`plan044_prompt_sanity_check_v1.json`](../evaluations/plan044_prompt_sanity_check_v1.json).
It exercises the production Test and separate-audit path on deliberately obvious
support, contradiction, ambiguity, conflicting-record, duplicate, label, entity,
context, and low-observability-silence failures. It reports every scenario
individually and has no accuracy percentage, calibration estimand, historical
gold standard, or general validity claim.

The ten tasks executed, but the retained original full-run receipt predates the
later unique-trace and model-call custody repair and therefore cannot support a
formal smoke PASS. Direct review found plausible behavior on the other eight
scenarios. The critical label-permutation scenario did not preserve the same
leader or tie set; a fresh five-call retry retained the baseline command lead
but conservatively flattened the permuted result to an exact three-way tie.
Under the frozen rule, numerical comparative support is withheld from the MVP
headline. The raw/effective score and audit artifacts remain inspectable, and
representative calibration remains deferred to Plan 043.

### Russia sequence source cohort (completed lineage)

The next reversible source-development cohort is frozen in
[`russia_sequence_source_cohort_design_v1.json`](../../input_text/revolution_study/russia_sequence_source_cohort_design_v1.json).
It pairs the accepted February 1917 and 1905 Russian episodes to complete the
same-polity temporal block. Eight verified candidate locators cover incumbent,
challenger, external-observer, and scholarly roles, but remain candidates rather
than admitted evidence. The design makes cross-episode organizational,
institutional, historiographical, and archival dependence part of the inquiry.

The backward-compatible structural increment is implemented. Its v2 successor specification
binds the exact accepted N-case study and selection, appends one ordered cohort,
requires a typed `same_polity_dependent_sequence` treatment, rejects overlapping
case membership and digest drift, and preserves every inherited/developed trace
binding and completed manifest byte-for-byte. Six focused adoption tests pass.
That provider-free intermediate composition yielded two ordered cohorts and
left the Russian cases source-frozen. The later terminal four-cohort adoption
supersedes it as the canonical study: both Russian cases now have inspectable
source-limited traces, while the dependent-sequence treatment and immutable
earlier trace lineage remain binding.

---

## Required Tests

### New Tests (TDD)

| Test File | Test Function | What It Verifies |
|-----------|---------------|------------------|
| `tests/test_revolution_ncase_selection.py` | `test_provider_free_packet_has_twenty_exact_outcome_field_blinded_cases` | Twenty exact candidates resolve to the frozen inventory and source custody. |
| same | `test_frozen_design_declares_roles_replacements_and_bounded_claims` | The ten-case target, role logic, replacement policy, and MVP/post-MVP boundary are explicit. |
| same | `test_selector_payload_omits_outcome_written_case_fields` | Pre-outcome transport contains only whitelisted case fields. |
| same | `test_selector_payload_fails_closed_on_case_field_drift` | Outcome or other inventory fields cannot silently enter selector transport. |

### Existing Tests (Must Pass For This Increment)

| Test Pattern | Why |
|--------------|-----|
| `tests/test_revolution_selection.py` | Accepted two-case selection remains unchanged. |
| `tests/test_revolution_corpus.py` | Source and inventory custody assumptions remain valid. |

---

## Acceptance Criteria

- [x] Frozen ten-case methodological design exists and validates strictly.
- [x] Exactly twenty unique finalists resolve to the authentic 1,963-case inventory.
- [x] Selector cards exclude explicit outcome fields; reviewed identity/boundary
  context is exposed separately with an explicit endpoint-exposure limitation.
- [x] The contract states that visible identities still permit background-knowledge
  and fame contamination.
- [x] The design rejects fame or source abundance as a sufficient selection basis.
- [x] Five-five outcome balance is framed as a contrast design, not a population estimate.
- [x] Numerical calibration is explicitly post-MVP rather than silently claimed.
- [x] Exact eligibility, selection, and separate-audit schemas and prompts compile
  provider-free under a conservative $0.50 admission cap.
- [x] A clean-revision, budget-scoped, checkpoint-resumable authentic runner fails
  closed without explicit paid dispatch and materializes a typed selected set.
- [x] Pre-outcome semantic matrix and independent review are accepted.
- [x] Ten cases and ranked reserves are frozen.
- [x] The exact selection and existing anchor traces reconcile through a
  versioned N-case aggregate without mutating v1 pair lineage.
- [x] France and Hungary are frozen as the first source-development execution
  cohort, not asserted to be an independent matched pair.
- [x] N-case selection, ten source packets, ten preliminary source-limited
  traces, and a preliminary five-block comparison are complete.
- [x] Public research navigation is separated from technical workbench navigation
  on the canonical Mac Mini route at revision `4985205`.
- [x] The French Revolution selection exposes the accepted 18 Brumaire analysis
  as an explicit target-depth reference without counting the selected case done.
- [x] The exact comparative-method contract has contributor acceptance.
- [x] The provider-free `FullCaseComparativeProjection/v1` structural seam is
  implemented and its terminal loader rejects preliminary `CaseTrace/v1` inputs.
- [x] The provider-free `FullCaseStudy/v1` producer and separate-audit prompts,
  typed contract, evidence-custody validators, and projection catalog export
  pass against the real Romania and Myanmar packets without model execution.
- [x] The Romania/Myanmar authentic canary completed with exact checkpoint and
  audit lineage: 19 calls across the retained attempts, zero model errors, and
  `$0.09694495` settled cost under the approved aggregate `$1.50` cap.
- [x] One full transformation and one full non-transformation pass the projection
  seam before the remaining paid case cohort runs.
- [x] All ten selected cases satisfy the full-case acceptance contract.
- [x] The cross-case synthesis has been rerun and separately audited over ten
  completed full-case projections.
- [x] Exact-revision technical readiness passes for the corrected public journey;
  the public Chromium flow, API contract, missing-dependency rejection, image
  binding, and rollback tag are retained in the Plan 044 deployment receipt.
- [ ] Representative researcher journey passes without insider coaching.
- [x] Multiple supported documents about one bounded case produce one immutable
  corpus receipt, stable source identities, and one durable governed run.
- [x] Exploratory and theory-first intake modes preserve their distinct exposure
  and claim semantics without requiring server-local paths.
- [x] A representative authentic corpus run can be left and reopened, retains
  `draft`/`blocked`/`accepted` state, and steps at least one finding into the
  exact source document and an honest page/section locator when supplied by the
  source format, otherwise a stable contextual span.
- [x] The hosted professor path discloses provider transmission and cost custody,
  enforces its server-side cap, restricts the invited session, and exposes
  explicit deletion before external review.

---

## Notes

“Eligibility-first” is deliberate terminology. The selector does not receive the
inventory's explicit provisional outcome, outcome rationale, uncertainty, or
selection roles. It does receive episode names, dates, and reviewed boundary and
inclusion rationales because the source-starved first authentic matrix showed that
titles and custody IDs alone could not support plausible eligibility judgments.
Those rationales can reveal endpoints, so the design does not claim genuine outcome
blinding or protection from pretrained model knowledge.

The current twenty are finalists, not the final sample. Paris Commune, Tiananmen,
May 1968, the 2009 Iranian protests, and elite-led transitions are retained partly
because they can reveal construct-boundary failures; inclusion in the finalist
packet does not prejudge their eligibility for the final ten.
