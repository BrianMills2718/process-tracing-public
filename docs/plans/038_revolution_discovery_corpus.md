# Plan #038: Revolution Discovery Corpus And Case-Selection Foundation

**Status:** Complete
**Type:** implementation
**Priority:** Critical
**Blocked By:** None
**Blocks:** authentic `CaseTrace[]` selection, `ComparativeStudy`, cross-case
eligibility, and the intended professor walkthrough

---

## Gap

**Current:** The single-case pipeline, workbench, source custody, audited
mechanism, and bounded export paths are real. Six revolution text files and a
legacy `pt.multi`/CausalQueries path exist, but they are convenience inputs and
an estimator seam—not a declared study. The repository has no canonical case
universe, outcome ontology, version-pinned corpus manifest, negative-case
selection record, or study-level provenance contract.

**Target:** A reproducible Wikipedia discovery corpus whose case universe has
both transformation and non-transformation outcome variation and separately
records theoretically justified failed-attempt, near-miss, negative, deviant,
and most-/least-likely selection roles; a frozen
`CaseSelectionDesign`; and a workbench corpus overview backed by the exact typed
manifest.

**Why:** Cross-case comparison is invalid when cases are selected only because
the outcome occurred, when superficially similar labels hide different units or
windows, or when common variables are manufactured from incomparable texts.
This plan creates the study foundation before spending on repeated full-pipeline
runs or invoking formal estimators.

## Decision And Claim

```text
claim:
  The frozen discovery corpus reproducibly represents the declared candidate
  universe and preserves enough outcome variation, source provenance, and
  uncertainty to select cases for comparative theory-building.
decision:
  Accept the corpus as the study's discovery and selection layer, revise its
  universe/ontology/acquisition contract, or block comparative work.
unit of analysis:
  One bounded revolutionary episode or theoretically relevant comparison
  episode, not one article and not one state for all time.
minimum useful quality:
  Exact page/revision custody; explicit inclusions and exclusions; no silent
  duplicate episodes; reviewable provisional outcome judgments; the outcome
  variation required by the declared design; explicit selection roles;
  reproducible UI/API inventory.
non-claims:
  No confirmatory historical inference, source adequacy, population effect,
  probability of revolutionary success, representative sampling claim, or
  general superiority over expert research.
```

Case counts and selection roles are consequences of the frozen universe,
outcome definition, and comparative design—not arbitrary quotas. “Deviant” is
a relationship to an emerging theoretical expectation, not an outcome status.
When the design requires variation or a comparison role for which no defensible
case exists, the intended comparison blocks and the design must be revised; the
gap is not filled with a convenient but incomparable episode.

## References Reviewed

- docs/INITIATIVE_ROADMAP.md - canonical multi-case outcome, staged revolution design, professor walkthrough, and capability state
- docs/SOTA_PLUS_TARGET_ARCHITECTURE.md - owning study-level composition and target typed primitives
- docs/WHITEPAPER_optimal_automated_process_tracing.md - comparability, variation, measurement, missingness, and selection requirements
- pt/schemas_multi.py - reusable legacy causal-model, binarization, and eligibility seams; does not own study design
- pt/multi_pipeline.py - reusable legacy caching and cross-case bridge seam; does not own corpus custody
- pt/source_packet.py - current source-provenance contract pattern
- pt/source_design.py - current source-design contract pattern
- pt/export.py - current downstream typed-contract pattern
- input_text/revolutions/ - existing convenience texts requiring manifest reconciliation
- CLAUDE.md - LLM-first, typed-contract, provenance, live-execution, and cross-case boundaries

## Files Affected

- pt/schemas_study.py (create)
- pt/revolution_corpus.py (create)
- scripts/build_revolution_corpus.py (create)
- input_text/revolution_study/ (create)
- pt/workbench.py (modify)
- pt/templates/workbench.html (modify)
- tests/test_revolution_corpus.py (create)
- tests/test_workbench.py (modify)
- docs/GOAL.md (modify)
- docs/INITIATIVE_ROADMAP.md (modify)
- docs/CURRENT_STATUS.md (modify)
- docs/plans/CLAUDE.md (modify)

## Scope Change Rule

Exact names may be adjusted at implementation start only to reuse an existing
capability owner. Responsibilities may not be collapsed into the legacy binary
estimator, and any changed path must be reconciled into this declared scope
before implementation.

## Contract Boundary

The first implementation must materialize native Pydantic equivalents of:

| Contract | Required responsibility |
|---|---|
| `StudyQuestion` | Research question, population/scope ambition, unit of analysis, outcome ontology, intended later comparison, non-claims |
| `CaseSelectionDesign` | Frozen discovery sources, inclusion/exclusion rules, required outcome variation, justified selection-role logic, temporal/geographic scope, selection limitations |
| `CaseDefinition` | Episode identity, boundaries, provisional outcome status, separate selection roles, relevant pages, selection rationale, uncertainty, exclusions/overlap |
| `CorpusSource` | Canonical URL/page ID, revision ID/timestamp, redirect lineage, attribution/license metadata, retrieval receipt, raw/plain hashes |
| `RevolutionCorpusManifest` | Design hashes, complete cases/sources, build revision, lifecycle, omissions, aggregate custody, validation status |
| `CaseOutcomeReview` | Exact source anchors, provisional outcome judgment, uncertainty, reviewer disposition, model/analyst provenance |

Article membership and outcome classification are different. Deterministic code
owns retrieval, identity, hashes, completeness, and variation checks. Structured
LLM/analyst review owns semantic episode boundaries and provisional outcome
judgments; no title/category/keyword rule may substitute for that judgment.

## Plan

### Slice A — Freeze the study and candidate-universe contract

1. [x] Define the research question, unit of analysis, temporal/geographic scope,
   transformation outcome, and provisional outcome statuses before semantic
   coding; define selection roles separately from outcomes.
2. [x] Declare the Wikipedia discovery surfaces and comparison-frame sources used
   to find transformation and non-transformation candidates and potential
   failed-attempt, near-miss, negative, deviant, or most-/least-likely roles.
3. [x] Specify inclusion, exclusion, duplicate-episode, split/merge, redirect,
   cross-article-overlap, and indeterminate-case behavior.
4. [x] Add typed contracts and corruption/round-trip tests.

Slice A is frozen in
`input_text/revolution_study/study_design_v1.json` at SHA-256
`bcf5a90aaad7edff1ccb99bdc1b59602f4a49ba10f0c5af5f57110f3184e7b27`.
Strict contracts in `pt/schemas_study.py` distinguish outcome status from
selection role and cover candidate dispositions, case boundaries, immutable
source custody, anchored independent review, manifest reference integrity, and
the selected-set variation gate. Ten focused tests pass. No pages were
acquired and no semantic model call was made in this slice.

### Slice B — Acquire and reproduce the version-pinned corpus

1. [x] Resolve canonical pages and immutable revision IDs through the MediaWiki
   interface; retain redirects and rejected/unavailable candidates.
2. [x] Store attributed raw and normalized text with exact hashes and retrieval
   receipts. Normalization must be deterministic and must not remove evidence
   needed to reconstruct a quote.
3. [x] Build the complete manifest without semantic LLM calls, replay every pinned
   page, and fail on revision/hash/coverage drift.
4. [x] Reconcile existing convenience texts by exact provenance/hash or label them
   `legacy_unpinned`; never silently overwrite them.

Slice B is frozen in
`input_text/revolution_study/corpus_v1_manifest.json` at SHA-256
`784c2a0aa08847bda0cc5d04212bd0541f10ef0bd5e1ff4de97eede9a1e9acd2`
and aggregate digest
`0e0762ee1ec47abad96e4b6efcbe4172b23bcedbc83f986b0231c99804f5a3af`.
The provider-free build retains 3,150 candidate records: 3,046 structural
table/list entries and 104 otherwise-unowned direct links. It pins 5,235 unique
canonical pages and 299,424,082 raw source bytes under the durable data root;
the separate lossless normalized copies make the local cache approximately
613 MB. All 5,235 immutable revisions replayed remotely and locally. The
manifest records 254 unavailable targets and 15 non-main-namespace targets
rather than dropping them. All six convenience texts resolve to canonical
pages but remain `legacy_unpinned` because their bytes lack an exact immutable
revision match; none was overwritten. The build and replay made zero semantic
LLM calls.

### Slice C — Adjudicate case boundaries and provisional outcomes

1. [x] Run a structured, source-bounded semantic pass over candidate episodes.
2. [x] Require exact anchors for episode boundary, focal outcome, temporal window,
   provisional outcome status, and any proposed selection role; permit
   `indeterminate` rather than forced coding.
3. [x] Independently review every directional classification and every
   inclusion/exclusion that changes outcome variation or design-required role
   coverage.
4. [x] Freeze raw producer judgment, review disposition, corrections, route,
   reasoning policy, cost, and hashes. A bounded aggregate admission cap is
   chosen only after Slice B reports corpus size and call partitioning.

The bounded Slice C canary and the source-bounded full-corpus adjudication are
complete. The implemented pass uses categorical `likely_episode`, `not_episode`,
and `ambiguous` judgments and keeps selection roles out of the LLM-facing
contract. Luna selects typed immutable anchor IDs, while deterministic code
materializes the exact source ID, locator, and verbatim text. This design was
adopted after two retained failed producer calls showed that stronger prompting
alone did not stop Luna from normalizing a date while presenting it as an exact
quote. Both failures stopped before review and remain inspectable as
`plan038_slice_c_v1` and `plan038_slice_c_v2`; their combined cost was
`$0.018852125`.

The accepted `plan038_slice_c_v3` canary structurally selected eight candidates
covering every observed discovery surface and candidate kind plus unavailable-
link, redirect-lineage, and source-sparse conditions. One producer call and one
separate hash-bound reviewer call completed on
`openrouter/openai/gpt-5.6-luna` at Medium reasoning. The reviewer covered all
eight candidates and accepted each without correction. The effective results
observed all three eligibility categories and all three provisional outcomes
(`revolutionary_transformation`, `non_transformation`, and `indeterminate`).
The calls used 149,193 traced tokens, cost `$0.021158875`, and had no recorded
LLM error. The producer and review canonical hashes are
`d5abdf54...a5c359` and `2d7db6e8...02f86`; the readout file SHA-256 is
`35d8888a...1c3b47`.

The reproducible transport partition hashes to
`a309e588...03a3e` and produces 342 producer batches plus 342 independent-
review batches for all 3,150 candidates. Linear scaling from the canary gives a
central cost projection of `$8.33130703125`; one maximum-size checkpoint batch
adds `$0.0317383125`, producing a proposed aggregate admission ceiling of
`$8.36304534375`. This is a measured engineering admission proposal, not a
methodological threshold and not authorization to run the full corpus. The
durable artifacts are under
`process_tracing/revolution_study/v1/adjudication_canary/plan038_slice_c_v3`.

The successor full runner freezes the same Luna Medium route, lineage cap,
accepted partition digest, prompt, transport policy, trace identity, and input
hashes. Non-prepare execution additionally
requires the explicit `--authorize-paid-dispatch` switch. Four batch workers
run concurrently, while each batch remains a serial producer -> independent-
review pair. The shared `llm_client` reserved-concurrent budget scope reserves
`$0.0317383125` for every in-flight call, so concurrency cannot admit work past
the aggregate ceiling. Each worker writes only its own atomic per-stage batch
checkpoints; one serialized coordinator owns shared progress and reports every
active batch. Checkpoints are validated before reuse. A bounded
`--max-batches-this-run` execution publishes a paused partial readout and can be
resumed with the same route and width. The explicit shared-client compare-and-
set operation raised the insufficient `$8.36304534375` scope to `$11.00`
without discarding settled cost or accepted checkpoints; ordinary calls still
cannot change the cap. The completed run materializes separate raw-producer,
raw-review, and effective ledgers. It cannot switch models or turn transport
batches into semantic overlap judgments.

Provider-free preparation covers all 3,150 candidates in the accepted 342+342
call plan and hashes the full input contract to
`22b02a97c41ae1bce322d6c54846dcfd258438e6c7b3b164fa91c4fa18998f3a`.
The deterministic structural linkage graph hashes to
`74bf1b6594bcc58e46985896d0505c1f09f54c82002c571576dffa001613c855`,
but its 1,795 components are not semantic identity clusters. Three discovery-
list sources alone co-occur with 1,320, 941, and 890 candidates; composing that
raw graph connects all 3,150 candidates and is therefore unusable as episode
identity evidence. The accepted reconciliation substrate excludes discovery-
list co-occurrence and uses exact reviewed episode names plus shared detailed
non-discovery sources only as high-recall review neighborhoods. This produces
272 bounded neighborhoods covering 646 likely-episode candidates, plus 1,600
singleton likely episodes. The largest neighborhood has five candidates, and
28 whole-neighborhood transport batches require 56 producer/reviewer calls.

The full lineage completed 342 producer and 342 independent-review checkpoints
for all 3,150 candidates. The effective ledger contains 2,246
`likely_episode`, 581 `ambiguous`, and 321 `not_episode` judgments; its outcome
counts are 242 `revolutionary_transformation`, 1,453 `non_transformation`, and
783 `indeterminate`. Review accepted 1,616 proposals unchanged, accepted 1,532
with corrections, and rejected two. These are model-produced candidate-triage
outputs, not validated historical truth or a final case inventory.

The cumulative trace retains 689 logical-call records: 685 successes, including
one successful pre-checkpoint call later replayed after an application-level
failure, and four terminal structured failures. The accepted artifact lineage
still consists of exactly 684 checkpointed producer/reviewer calls. Successful-
call telemetry records 78,927,066 tokens, 19,108,165 provider-cached tokens,
17,173.434 seconds of summed call latency, and `$6.28354902`. The four failed
logical calls each exhausted three provider attempts; provider-reported costs
recoverable from their retained exception custody add `$0.081136555`, for a
best retained total of `$6.364685575`. The historical runtime did not promote
those terminal-attempt costs into the call cost columns or settled budget scope,
so `$6.28354902` remains the governed historical ledger value rather than a
complete invoice. Shared-client PR 145 fixes terminal structured-attempt cost
settlement prospectively at revision
`16b9eb19ae6402c23271ee8384c0508dce0f5acd`; it does not rewrite the frozen
Slice C trace.
Seven observed executions used 5,010.264 active wall-clock seconds in aggregate,
about 3.43 times less than summed call latency. The terminal budget snapshot has
zero active reservations and `$4.71645` available under the `$11.00` ceiling.

#### Efficiency decision

The source corpus is already an immutable local cache: all 5,235 pinned pages
are retained once and packet construction performs no repeated Wikipedia
retrieval. The shared client also already provides an opt-in exact-response
cache and provider cache telemetry. Exact-response caching does not reduce the
684-call first pass because every producer packet is distinct and every review
also includes its distinct producer result. The retained Luna canary reported
zero cached tokens, and the DeepSeek comparison reported only 128 cached tokens
with no exact response-cache hit. The full lineage still had zero exact-response
cache hits because packets were unique, but OpenRouter reported 19,108,165
provider-cached tokens, 25.058% of the 76,254,253 prompt tokens. This is
descriptive telemetry, not an identified causal savings estimate because the
full packet mix differs from the canary.

The first no-semantics-change optimization is therefore bounded concurrency,
not another cache. It preserves all 684 calls, source exposure, typed outputs,
and independent-review coverage while reducing the critical path from 684
serial calls to at most four concurrent batch pairs. The 2026-08-12 current-list
projection was approximately `$6.94`; the best retained execution total is
`$6.364685575`. The `$11.00` raised cap was an admission ceiling rather than an
expected invoice. The historical cap was not a complete provider-billing
ceiling. New governed runs pinned to shared-client revision
`16b9eb19...f5acd` settle terminal attempt-ledger cost before releasing a
reserved-concurrent lease.

Shorter packets and selective escalation remain worthwhile experiments, but
they are semantic interventions: shortening can remove relevant source text,
and skipping or rerouting review changes review coverage. They must be compared
on a frozen representative sample with exact source-coverage, contract,
disagreement, retry, latency, and cost measures before changing this accepted
full-run contract. Their reusable records belong in the shared `llm_client`
model-experiment format; they are not silently folded into this execution.

#### Cross-batch identity reconciliation

The source-anchored reconciliation implementation merged in PR 68 and then ran
authentically at Process Tracing revision
`40ca04145b0cdf42f5d2f5e2d813c9f1ae198625` against the exact clean shared
client revision `16b9eb19ae6402c23271ee8384c0508dce0f5acd`. Its prompt treats
neighborhoods as review agendas rather than duplicate findings. Deterministic
code owns exact partitions, reciprocal representation of already-declared
undirected overlaps, and producer-hash binding; Luna Medium owns merge, split,
canonical-case, overlap, and accept/correct/reject judgments. The raw model
responses remain in the shared trace when deterministic code canonicalizes a
redundant field.

The canary deliberately combined one same-name cross-surface duplicate with a
five-candidate neighborhood containing four distinct revolts. A pre-dispatch
config-digest envelope defect spent nothing. The first producer then made
defensible identity decisions but represented one undirected overlap on only
one endpoint; its retained call cost `$0.001486675`. After reciprocal structural
canonicalization and a prompt clarification, the two-call canary completed. The
reviewer accepted the Integralist duplicate merge and conservatively removed a
Harith-rebellion/Abbasid-Revolution overlap while preserving them as distinct
episodes. The complete canary trace contains three calls, 25,265 tokens, and
`$0.004820225`, including the retained pre-repair producer.

The full run checkpointed eight producers and seven reviews before one reviewer
mistyped one character sequence in a supplied 64-character producer digest.
The substantive judgment was complete and source-bounded. Code now binds that
redundant digest by exact neighborhood identity while retaining the verbatim
model response; 48 focused reconciliation/corpus/adjudication tests pass, Ruff
passes the changed Python surfaces, isolated MyPy is clean, and YAML rendering
is valid. Resume reused every valid checkpoint and completed all 28 producers
plus all 28 independent reviews. The trace contains 57 successful calls—the
intended 56 plus the retained pre-fix review—1,270,838 tokens, zero LLM errors,
and `$0.209039795` total cost under a `$2.00` admission cap. Review accepted 254
neighborhoods unchanged, corrected 18, and rejected none.

The deterministic inventory replays byte-identically and hashes to
`0b8819d969dd642e45a23fe091a88921acc07ba11ab056eec18cdc2ae6ef229c`.
It accounts for all 3,150 candidates as 1,963 included cases, 283 duplicate
records, 321 exclusions, and 583 pending records (the 581 ambiguous triage
judgments plus two rejected triage records). The cases retain 219 provisional
`revolutionary_transformation`, 1,306 `non_transformation`, and 438
`indeterminate` outcomes. The 272 neighborhoods became 363 semantic case
groups; 213 groups merge two or more records, with maximum merge size five.
Four repeated exact case names remain, but direct audit confirms distinct
countries or centuries for three and competing inner/outer boundaries for the
December 2001 crisis.

This is an accepted discovery-level identity inventory, not a selected set or
validated historical census. Forty-seven merged groups contain conflicting
candidate-level outcome judgments. The independent reviewer changed several
canonical outcomes, but the final case surface does not yet expose that conflict
as a typed field. The 24 retained undirected overlap edges are structurally
symmetric, but direct audit shows the field currently mixes temporal or nested
overlap with broader sequential and material-dependence judgments. Slice D must
therefore exclude a case with unresolved merged-outcome conflict and must not
treat an overlap-linked pair as independent until a source-bounded case-level
review resolves the outcome and types the relationship. These are evidence-
resolution gates, not numeric quotas. Selection roles remain empty by design.

### Slice D — Select the first comparative case set

1. [x] Apply the frozen design to choose cases with the required transformation/
   non-transformation outcome variation and assign failed-attempt, near-miss,
   negative, deviant, or most-/least-likely roles only where justified; record
   selection without claiming random or population representativeness.
2. [x] Test whether outcome, mechanism candidates, source regimes, and relevant
   scope conditions actually vary. Block rather than binarize incomparable or
   all-positive data.
   Default selection eligibility excludes pending cases, unresolved outcome
   disagreement across merged candidate records, and case pairs whose overlap/
   dependence relationship has not been typed. A case-specific source-bounded
   review may resolve those conditions; deterministic code may not guess them.
3. [x] Emit a source-development agenda for each selected case and declare which
   cases require stronger primary/scholarly packets before confirmatory tracing.
4. [x] Freeze the selected-set digest that the successor `CaseTrace[]` and
   `ComparativeStudy` work must consume.

Slice D's governed semantic execution ran at Process Tracing revision
`75314134873bbaba9c42d1ef7b5380a5d7ae920f`; deterministic presentation binding
ran at `e859aba84e23d1451b3c597ac811b177c3ad229b`. The exact selected-set artifact is
`process_tracing/revolution_study/v1/selection/plan038_slice_d_v4/selected_set.json`
at SHA-256
`7ce411a4cb647d26308c56a3c096f535df52c018e1bdcd97420fada90bcccd10`.
It selects the 1988 `8888 Uprising` as the theory-relative negative case and
the 1989 `Romanian Revolution` as the positive case. Both cases are eligible,
have directional outcomes with no merged-candidate outcome conflict, retain no
declared pair overlap, and are treated only as a bounded theory-relative
contrast pending source/dependence review. The pair is not called
representative, independent, or a controlled most-similar design.

The producer stated a coercive-rupture expectation before assigning roles: a
broad challenge is more likely to replace governing institutions when mass
mobilization is followed by observable coercive or governing-elite rupture,
whereas sufficiently cohesive coercive and party elites should preserve the
incumbent order. The independent reviewer returned
`accepted_with_corrections`: it kept the pair, weakened the producer's
most-similar language, made the pre-outcome screen explicit, distinguished
roles from outcome synonyms, and retained eight serious transformation and
non-transformation finalists. This avoids the rejected v1 comparison between
the 1990 People's Movement and the policy-focused Guthi Bill protest, whose
contrast made challenge breadth nearly definitional.

Each selected case has three source-development needs. Romania requires an
official chronology, security-apparatus evidence, and external-observer
material; Burma/Myanmar requires an official chronology, security-apparatus
evidence, and challenger records. Each need retains its inferential question,
diagnostic value, source risks, priority, and stopping condition. Both cases
remain `requires_source_development`; no discovery article has been promoted
to a confirmatory source packet.

The accepted v4 execution used two governed OpenRouter Luna calls at Medium
reasoning, 927,565 traced tokens, zero terminal call errors, and
`$0.2367796`. Observed run
`run_8d93a6bc3b5e4dabbd741d31f5fe961c` completed against clean shared-client
revision `16b9eb19ae6402c23271ee8384c0508dce0f5acd`. Exact rematerialization
reproduces the catalog and selected-set digests byte for byte. The final
presentation-only materialization replaces internal transport references with
episode names; it makes no semantic call and does not change selected cases,
roles, source agendas, review disposition, or operational telemetry.

Three superseded transport/design attempts remain immutable evidence. V1
completed for `$0.02588682` but was rejected by direct methodology audit for
the policy-protest contrast. Three v2 producer calls cost `$0.03923093` and
failed before review because Luna repeatedly mistyped opaque case IDs. V3
proved the replacement short-reference transport semantically, but one
unordered pair was presented in the reverse field order; its retained provider
attempt reported `$0.1204329` before a rate-limited retry terminated. V4 uses
short unpadded references and deterministically canonicalizes semantically
unordered pair direction. The best retained total across all four lineages is
`$0.42233025`; only the v4 selected set is accepted.

### Slice E — Expose the real study in the workbench

1. Add a study/corpus entry showing the question, outcome definition,
   selection logic, outcome/role coverage, cases, exclusions, provenance, and
   limits.
2. Let a reviewer move from corpus → case definition → exact Wikipedia revision
   without presenting a discovery article as a completed case trace.
3. Provide read-only JSON parity for every displayed corpus artifact.
4. Rehearse the professor path at one representative desktop viewport and
   inspect browser, API, network, and server evidence.

Slice E is accepted. `GET /api/revolution-study` now joins the frozen study
design, 5,235-source manifest, 3,150-candidate/1,963-case inventory, canonical
selection catalog, and exact accepted selected set into one strict read-only
projection. Five artifact endpoints expose the validated JSON inputs directly.
The browser view presents the provisional outcome ontology, the 1,460-case
minimal eligibility screen, 47 outcome-conflict cases, 47 declared-overlap
cases, the two selected cases, five immutable discovery revisions, six source
needs, eight serious finalists, selection limits, and non-claims. It labels the
articles as discovery/orientation sources and the current lifecycle as
source-development pending rather than presenting either case as traced.

Focused workbench tests pass `28/28`, including exact UI/API values and a
selected-set digest-drift negative control. A governed-runtime Chromium journey
at `1440x1000` opened `/?page=revolution-study`, rendered both cases, all five
revision links, six source needs, eight finalists, and five exact JSON actions,
and returned the selected-set IDs through the read-only artifact API with HTTP
200, zero browser errors, and no horizontal overflow. A supplemental `390x844`
observation also had zero browser errors or overflow; mobile was not required
for acceptance. No LLM call or provider spend occurred in Slice E.

## Required Tests And Evidence

| Check | What it must invalidate |
|---|---|
| Contract validation/round trip | Unknown fields, duplicate IDs, invalid lifecycle, missing study/design hashes |
| Revision replay and corruption controls | Mutable latest-page retrieval, redirect drift, raw/plain hash drift, missing attribution |
| Universe completeness | Candidate silently omitted, inclusion/exclusion without reason, duplicate episode presented twice |
| Variation gate | All-positive/all-one outcome or a missing design-required comparison role passed to cross-case inference |
| Semantic custody | Unanchored or title-derived outcome label, forced certainty, producer overwriting raw judgment |
| Independent review coverage | Missing/stale review for a material case-boundary or directional outcome judgment |
| Legacy reconciliation | Convenience input silently promoted despite provenance/hash mismatch |
| API/UI parity | Displayed counts, cases, labels, hashes, or limitations differ from the manifest |
| Authentic semantic vertical | One governed, fully traced classification/review slice completes on the frozen corpus |
| Browser observation | Corpus overview and one case-provenance drill-down render without unexplained console/network/server errors or horizontal overflow |

Broad full-pipeline case runs, CausalQueries, and a general accessibility/browser
matrix are not Plan 038 acceptance. They belong to the successor comparative
vertical after this corpus and selected-set digest are accepted.

## Acceptance Criteria

- [x] Study question, unit, outcome ontology, scope, universe sources, selection
      rules, and non-claims are frozen before semantic classification.
- [x] The typed inventory accounts for every candidate, inclusion, exclusion,
      redirect, duplicate/overlap, and indeterminate decision.
- [x] Every admitted page has immutable revision and content custody and
      replays exactly.
- [x] The selected set has the outcome variation required by its comparative
      question; every failed-attempt, near-miss, negative, deviant, or
      most-/least-likely role is separate from outcome status and justified, or
      comparative work is explicitly blocked.
- [x] Every provisional semantic classification is source-anchored, uncertain
      where appropriate, and independently reviewed.
- [x] Existing convenience texts are reconciled or visibly legacy/unpinned.
- [x] A selected comparative case set and source-development agenda are frozen
      for the successor `CaseTrace[]` plan.
- [x] Workbench and JSON views render the same accepted manifest and limits.
- [x] Focused deterministic checks and one authentic traced semantic/browser
      vertical pass with retained cost, route, hashes, and limitations.

## Stop And Reset Conditions

- Stop before acquisition if the study unit or transformation outcome remains
  ambiguous enough to change inclusion materially.
- Reset the corpus revision if discovery sources or selection rules change
  after semantic exposure; do not relabel the same frozen evaluation as held
  out.
- Stop comparative progression if outcomes do not vary as the design requires,
  selection roles cannot be justified, concepts cannot be harmonized without
  erasing meaning, or source regimes make the selected cases non-comparable.
- Do not repair a semantic failure with revolution-specific keyword code.
- Do not run the full process-tracing pipeline at corpus scale merely to create
  activity; select cases and source needs first.

## Successor Boundary

Plan 038 ends with an accepted discovery corpus and selected-set digest. The
next packet must build case-specific source designs and immutable `CaseTrace[]`,
then implement structured mechanism/configuration comparison in a typed
`ComparativeStudy`. Formal QCA/CausalQueries/statistical handoff remains gated
behind explicit comparability, variation, measurement, missingness, and
selection review.
