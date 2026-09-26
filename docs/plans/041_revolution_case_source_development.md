# Plan #041: Comparable Revolution Source Development And Case Traces

**Status:** Complete — Slices A-D accepted and merged
**Type:** implementation
**Priority:** Critical
**Blocked By:** None
**Blocks:** typed `ComparativeStudy`, the causal-comparison portion of the
professor walkthrough, and any mixed-method revolution-study handoff

---

## Outcome

Turn the accepted Plan 038 `8888 Uprising`/`Romanian Revolution` selection from
a discovery-stage contrast into two independently inspectable, source-developed
within-case traces. The first authentic vertical develops the same pivotal
question in both cases: whether the incumbent coercive command remained
cohesive or ruptured, and when that state changed relative to mobilization and
authority transfer.

The plan preserves one shared theory-relative expectation and common analytical
constructs while allowing the two cases to have different record systems,
source genres, languages, gaps, and attainable evidentiary strength. It does
not manufacture comparability by imposing equal source counts or identical
documents.

Contributor disposition: accepted on 2026-08-12. The user approved exact design
commit `87a77e1bf8cb314720fde0f6174e61c42bbbfb37`, merged to canonical `master`
as `1b03f0ebc7fd0a02a4f8d953e5fdc7d5c0234247`. This adopts the boundaries,
three-call paired canary, and source-role rules below; it does not itself accept
the implementation result or license later `ComparativeStudy` claims.

## Gap And Claim Boundary

**Current:** Plan 038 freezes an independently reviewed, outcome-varying pair,
the shared `coercive_rupture_sequence` expectation, six case-specific source
needs, and exact discovery provenance. Both selected cases remain
`requires_source_development`. Their Wikipedia pages are orientation and source
leads, not confirmatory case evidence. The repository has useful source-packet,
retrieval, review, admission, and held-out-evaluation components, but the
existing `AcquisitionSession` begins from a completed single-case result. It
does not own pre-trace source development for a selected comparative case, and
no native `CaseTrace` or paired source-development manifest exists.

**Target:** Two immutable case source packets whose sources and limitations are
reviewed against a shared comparative source design, followed by two
source-bounded within-case `CaseTrace` artifacts. Every admitted claim resolves
to exact source bytes and an explicit source assessment. The pair can then enter
concept harmonization and structured comparison without averaging case-level
support or hiding asymmetric source quality.

**Licensed claim after completion:** for each selected case, the system has
applied the declared research design to the admitted source corpus and produced
an auditable, corpus-conditional account of the coercive-command sequence,
rivals, mechanism links, conflicts, and unresolved evidence needs.

**Non-claims:** completion does not establish historical truth,
representativeness, case independence, a causal effect of coercive rupture, a
general theory of revolution, equal source quality across cases, or eligibility
for QCA, CausalQueries, or statistical estimation.

## Design Mode

- Request mode: contributor-authorized successor design and implementation plan.
- Design depth: Standard; persistent source custody and high-fan-out case/study
  contracts make an inline prototype insufficient.
- Execution profile: pilot.
- Overlays: source custody, runtime state, LLM, methodology, and UI for the
  final reviewer path.
- Landscape disposition: `linked`. Reuse the current source packet,
  acquisition-session, study-schema, governed `llm_client`, and workbench seams;
  extend them where pre-trace comparative source development is absent.

## References Reviewed

- docs/GOAL.md - Plan 041 traces as the accepted foundation for the current Plan 042 comparison goal
- docs/INITIATIVE_ROADMAP.md - within-case-before-comparison sequence and professor walkthrough
- docs/SOTA_PLUS_TARGET_ARCHITECTURE.md - target source assessment, rival relationship, case revision, and comparative-study ownership
- docs/WHITEPAPER_optimal_automated_process_tracing.md - source criticism, trace production, rival-relative inference, and selective quantification
- docs/plans/038_revolution_discovery_corpus.md - accepted selection, source agenda, limitations, and artifact lineage
- pt/schemas_study.py - strict study, case, corpus, and selected-set contracts
- pt/source_packet.py - current source packet contract
- pt/source_design.py - current iterative source-design state
- pt/source_acquisition.py - current target planning and open-web retrieval seam
- pt/acquisition_session.py - current immutable candidate custody, review, admission, and resume seam
- pt/pipeline.py - current within-case execution boundary
- pt/schemas.py - current within-case result contracts
- pt/export.py - current public artifact boundary
- pt/workbench.py - accepted study API boundary
- pt/templates/workbench.html - accepted study-to-case professor path
- /home/brian/projects/data/process_tracing/revolution_study/v1/selection/plan038_slice_d_v4/selected_set.json - accepted selected set at SHA-256 `7ce411a4cb647d26308c56a3c096f535df52c018e1bdcd97420fada90bcccd10`

## Files Affected

- pt/schemas_study.py (modify)
- pt/revolution_source_development.py (create)
- pt/prompts/revolution_source_assessment.yaml (create)
- pt/prompts/revolution_source_pair_review.yaml (create)
- pt/prompts/revolution_source_packet_review.yaml (create)
- scripts/run_revolution_source_canary.py (create)
- scripts/run_revolution_source_packets.py (create)
- pt/workbench.py (modify)
- pt/templates/workbench.html (modify)
- tests/test_revolution_source_development.py (create)
- tests/test_workbench.py (modify)
- docs/GOAL.md (modify)
- docs/CURRENT_STATUS.md (modify)
- docs/INITIATIVE_ROADMAP.md (modify)
- docs/plans/CLAUDE.md (modify)

## Scope Reconciliation

If implementation inspection finds a different current capability owner, the
plan must reconcile the declared path before writing rather than create a
parallel implementation.

## Target Artifact

The human-reviewable result is not a source count or a generated bibliography.
It is a study view from which a researcher can:

1. open either selected case;
2. see the same focal expectation and analytical questions;
3. inspect the admitted source packet and each source's standpoint,
   observability, incentives, access, survival, translation, and dependence;
4. resolve one pivotal trace to exact retained source text;
5. see conflicts, absences, and unobservable questions without forced closure;
6. inspect the case's rival relationships and temporal mechanism; and
7. return to the pair and understand what can and cannot yet be compared.

The negative case is successful when source development honestly concludes
that coercive cohesion is unresolved or under-observed. The design must not
reward a confident finding over a well-supported limitation.

## Boundaries And Ownership

| Boundary | Owns | Must not own |
|---|---|---|
| Comparative source design | Shared constructs, episode-relative questions, source-criticism dimensions, asymmetry policy, stopping logic | Historical answers or equal-source quotas |
| Case source plan | Case boundary, frozen needs, candidate source classes, expected trace production, search history, need disposition | Treating retrieved metadata or Wikipedia orientation as admitted evidence |
| Source custody | Retrieval locator, response/edition identity, raw and normalized bytes or lawful locator-only record, hashes, extraction receipt | Authenticity or causal interpretation |
| Source assessment | Semantic judgment of provenance fit, authenticity limits, standpoint, incentives, access, retrospective bias, strategic silence, survival/selection, translation, dependence, relevant spans, and disposition | Altering retained bytes or claiming corpus completeness |
| Case packet assembly | Admitted sources, exact assessment bindings, unresolved gaps, corpus hash, claim limits | Silently substituting sources or resolving disagreement |
| Within-case trace | Research mode, typed rival relationships, observable implications, evidence appraisal, mechanism, optional local comparative support, revisions | Cross-case normalization or population inference |
| Comparative successor | Harmonization, configurations, scope, source asymmetry, cross-case conclusions | Re-running or overwriting within-case judgments |

## Contract Delta

Implementation must extend the native Pydantic contracts with equivalent
responsibilities. Exact names may change to reuse an existing owner, but the
responsibilities may not collapse into prose or the legacy multi-document
binary matrix.

| Contract | Required responsibility |
|---|---|
| `ComparativeSourceDesign` | Selected-set hash, shared expectation, common constructs and questions, case IDs/windows, admissible source roles, source-regime asymmetry policy, common criticism dimensions, stopping policy, non-claims |
| `CaseSourcePlan` | One case definition, inherited agenda needs, expected trace production, candidate source classes, inclusion/exclusion rules, search and disposition lifecycle |
| `AcquiredSource` | Stable identity, exact locator/edition, retrieval time and method, raw/normalized custody or lawful locator-only disposition, hashes, language/translation lineage, license/access limits |
| `SourceAssessment` | Source-to-need fit, authenticity and access limits, producer standpoint and incentives, retrospective/strategic-silence/survival risks, independence/dependence, exact relevant spans, decision and rationale |
| `CaseSourcePacket` | Hash-bound admitted sources and assessments, need dispositions, conflict ledger, observability limits, corpus assembly, packet lifecycle |
| `RivalRelationshipGraph` | Case-local claims and typed `mutually_exclusive`, `compatible`, `complementary`, `conjunctural`, `sequential`, `nested`, or `equifinal` relationships with rationale and local contrasts |
| `CaseTrace` | Case/source/design hashes, research mode, observable implications, evidence appraisals, accepted mechanism, unresolved transitions, optional numerical appraisal eligibility, claim limits, execution lineage |
| `CaseTraceRevision` | Immutable predecessor, changed inputs, affected stages, retained/recomputed artifacts, decision ledger |
| `RevolutionCaseSourceManifest` | Pair-level lifecycle, exact artifact hashes, routes/costs, failures, checkpoints, and resume identity |

Strict study/source contracts reject unknown fields. Public projections are
versioned separately. Human-readable reports and workbench cards render typed
state; they are not the persistence authority.

## Domain Rules

1. The accepted selected-set hash, case IDs, case windows, provisional outcomes,
   and shared expectation are immutable inputs. A changed case boundary or
   outcome creates a new selected-set revision and invalidates dependent source
   designs; it is never patched in place.
2. Wikipedia remains `discovery_orientation`. It may provide leads and boundary
   checks but cannot be promoted merely because it was already acquired.
3. Comparability attaches to questions and constructs, not source symmetry.
   Source classes may differ when record systems differ; the asymmetry and its
   implications must remain visible.
4. There is no fixed source quota. A need stops only when its inferential
   question is answered to the packet's declared claim level, truthfully
   dispositioned as partial/unavailable/accepted limit, or invalidated by a
   revised design.
5. Each case plan must represent or explicitly disposition four analytical
   source roles: incumbent/official, challenger/participant, external observer,
   and scholarly/historiographical interpretation. These roles may be served by
   different genres or remain unavailable; they are not a document-count quota.
6. Retrieval results are candidates, not evidence. Admission requires retained
   source text or a lawful locator-only record, exact custody, a source
   assessment, and an explicit decision.
7. Conflicting sources remain separate assessed objects. Deterministic code may
   detect identity/hash collisions but may not resolve historical disagreement.
8. Source absence is diagnostic only when the exact source-production process
   was positioned to record the trace and the admitted corpus is complete for
   that channel. Otherwise it remains a gap or qualitative observation.
9. Each pivotal trace retains source/work/author dependence. Translation,
   republication, common archival origin, or repeated retrospective narration
   never becomes independent corroboration by presentation alone.
10. Compatible and conjunctural mechanisms are not forced onto a probability
   simplex. Numerical comparative support is permitted only for a local,
   explicitly closed, mutually exclusive rival comparison whose evidence and
   observation assumptions pass the existing audits.
11. A case may finish `source_limited` or `indeterminate`. If a selected case is
    untraceable, the system exposes the limitation; substituting a finalist
    requires a versioned return to case selection with rationale.
12. Cross-case comparison consumes immutable `CaseTrace` references. It cannot
    average within-case support weights or weaken a case's claim limits.

## State And Failure Semantics

```text
selected
  -> source_design_frozen
  -> retrieving
  -> review_ready
  -> source_packet_ready | source_limited | blocked
  -> tracing
  -> trace_draft
  -> trace_accepted | trace_blocked
```

- A retrieval or extraction failure preserves its candidate, exact error, and
  retry target; it never emits an empty success.
- Hash, selected-set, packet, prompt, model-route, or schema drift fails before
  semantic dispatch or requires an explicit revision.
- A late LLM or audit failure retains accepted source custody, assessments,
  stage checkpoints, and a directly inspectable `draft` or `blocked` result.
- Retry resumes only the failed candidate, assessment, or trace stage under the
  same stable identity. An alternative model/provider is visible and requires
  an already authorized fallback policy.
- When source bytes cannot legally be retained, the packet records the exact
  citation/locator, access conditions, checked hash when available, and a
  `locator_only` reproducibility limit. It must not pretend to offer byte replay.
- Deletion of a superseded draft may occur only after its immutable replacement
  and lineage are retained. Accepted sources and decisions are not silently
  garbage-collected.

## First Authentic Vertical

### Slice A — paired coercive-command source canary

**Epistemic state:** `fully_specifiable_now`.

Freeze one `ComparativeSourceDesign` and two `CaseSourcePlan` objects from the
accepted selected set. For both `ro_security_cohesion` and
`mm_security_cohesion`:

1. perform source search and deterministic acquisition with complete query,
   result, retrieval, edition, extraction, and hash custody;
2. admit a small source bundle only after typed source criticism identifies the
   record producer, access and incentives, retrospective/strategic-silence and
   survival risks, independence, exact relevant spans, and source-to-need fit;
3. independently review the two case assessments together for construct
   equivalence, unsupported symmetry, missing counter-perspectives, and source-
   regime asymmetry; and
4. render the paired packets and review outcome from the exact persisted
   artifacts in the existing revolution-study path.

The vertical succeeds if each case produces either (a) an admitted,
provenance-complete source bundle that supports a bounded judgment about
cohesion/rupture and timing, or (b) an inspectable `source_limited` result that
shows why the same question cannot yet be answered. It is disproved if the
system admits a discovery lead as evidence, loses exact source custody, treats
different constructs as equivalent, hides a material conflict/asymmetry, or
requires manual inspection of unbound prose to reconstruct the decision.

#### Slice A observed result — 2026-08-12

Slice A passed its stated success condition at implementation revision
`3db2c09289f0fce1578e3bc64f533ac08272632a`. The governed OpenRouter
`openai/gpt-5.6-luna` Medium run completed exactly three structured calls with
zero recorded call errors: two source assessments and one independent paired
review. It consumed 301,977 tokens and cost `$0.031090565`; observed run
`run_d0a9441b440244b1b6e68038f3b403c1` and trace
`plan041-revolution-source-canary-v1` bind the retained result.

Both cases completed `source_limited`, not failed. Romania's two admitted works
support a bounded 21–22 December shift from repression and confused
coordination toward observable non-fire, withdrawal, refusal, and command
rupture, while retaining contradictory orders and later inter-unit violence.
Burma's two admitted works support visible withdrawal, later coordinated lethal
repression, and some reported servicemen participation, but do not establish
senior command fracture, refusal, or internal calculations. The independent
review accepted both findings with limits and judged construct equivalence
adequate while explicitly retaining the stronger Romanian command chronology
and the weaker Burmese internal-command observability.

The exact manifest is retained under
`data://revolution_study/v1/source_development/plan041_slice_a_v1/manifest.json`
at SHA-256 `24026bf29496d7c71e1ed1a80be1f10c6cd671a8a1d481a4a7eb24302e567f93`.
The existing revolution-study page and read-only API now expose both bounded
findings, four assessed works, complete source criticism, exact relevant
passages, comparison limits, next actions, and the authentic run receipt.
Focused source and workbench checks pass, and governed Chromium at 1440×1000
and 820×1000 rendered the exact accepted artifacts with no horizontal overflow,
console errors, or failed requests. This is technical execution evidence;
professor comprehension and usefulness remain unobserved until stakeholder
review.

**Positive fixture:** two assessed source records—one per case—bind exact spans
to the same coercive-command construct while retaining distinct source risks.

**Negative controls:** selected-set digest drift fails before retrieval; a
Wikipedia-only candidate remains orientation-only; a duplicate edition retains
common-work dependence; and a source with no relevant exact span cannot be
admitted for this need.

### External-call budget for Slice A

```yaml
calls:
  source_assessment: 2  # one integrated typed assessment per case bundle
  independent_pair_review: 1
  total_semantic_calls: 3
serial_depth_and_parallelism:
  depth: 2
  width: 2  # case assessments may run together; pair review waits for both
context_bound:
  action: render the exact two assessment payloads and review payload, record bytes/tokens, and stop before dispatch if the configured route cannot carry them
cost_and_latency:
  action: use the current governed Luna/Medium route and price receipt to project the three-call canary immediately before dispatch; set the aggregate admission cap from that measured projection and the user's standing spend authority, not a fabricated source-count multiplier
completion_evidence:
  canary: three successful traced structured calls, parsed through the real contracts, with exact prompts, schemas, route, reasoning, tokens, cost, latency, and hashes retained
  full_live: paired source packets and independent review render through the real study UI/API
retry_repair_fallback:
  policy: use only the shared client's current bounded retry/structured-repair policy; retain every attempt and never switch route invisibly
checkpoint_and_resume:
  identity: selected-set hash + comparative-source-design hash + case-source-plan hash + acquired-source hashes + prompt/schema/model configuration
  retained_partial: each acquired source and accepted case assessment survives a later assessment or pair-review failure
```

Retrieval calls are separately metered by the selected
`open_web_retrieval` provider and cached by exact query/fetch identity. No
search provider is currently configured in the shell used to design this plan;
implementation must preflight the sanctioned runtime or use exact reviewed
direct locators. That is a runtime prerequisite, not permission to add an ad
hoc downloader or bypass source custody.

## Later Planning Horizon

### Slice B — complete both source packets

**Epistemic state:** `fully_specifiable_now` after Slice A's accepted
source-regime readout.

Expand to the remaining Plan 038 needs: official chronology for both cases,
Romanian external observation, and Burmese challenger organization. Reuse the
Slice A contracts and custody path. The case-specific branch may use different
source genres while preserving common questions and assessment dimensions.
In addition to the six inherited needs, each case plan must explicitly
disposition the shared incumbent/official, challenger/participant, external-
observer, and scholarly/historiographical roles so a missing perspective cannot
disappear merely because Plan 038's first agenda was asymmetric.
Stop only after every high-priority need has an explicit disposition and every
material packet claim has adequate opportunity, provenance, conflict, and
dependence accounting. Slice A's readout determines payload partitioning,
translation treatment, route exposure, and whether specialist access is a
blocking dependency.

#### Slice B execution boundary

Slice B consumes Slice A without mutating it. It writes a separate
`plan041_slice_b_v1` manifest whose inputs include the exact Slice A manifest
and packet hashes. The completed artifact contains all three inherited needs
per case, a complete four-role disposition, a case-level source-regime summary,
and one independent paired completeness review. Source count is an observation,
not a stopping rule.

The four remaining needs are fixed by the accepted Plan 038 selected set:

| Case | Need | Minimum question preserved |
|---|---|---|
| Romanian Revolution | `ro_chronology` | What dated mobilization, coercive, rupture, incumbent-removal, and successor-authority events can the retained records support, with disagreements visible? |
| Romanian Revolution | `ro_external_context` | What did distinct external observers report about control, elite alignment, pressure, and endpoint authority? |
| 8888 Uprising | `mm_chronology` | What did incumbent and military records claim about mobilization, suppression, and endpoint authority, and where do accounts conflict? |
| 8888 Uprising | `mm_challenger_organization` | What authority, institutional alternative, and coordination capacity did contemporaneous organizers or participants articulate during the bounded episode? |

For each need, the researcher-reviewed source plan records direct locators,
expected trace production, role, work/dependence identity, language and
translation lineage, known access limits, and why each candidate can answer the
question. Acquisition and source assessment reuse the Slice A custody and
criticism contracts. A need may finish `source_ready` or `source_limited`; an
unavailable role receives a typed disposition and evidence-development action
rather than a fabricated source or inferred absence.

The pair-level reviewer receives the four new effective assessments plus the
accepted Slice A packet summaries and source criticisms, not the entire raw
corpus. It decides whether all six inherited needs and all four roles are
explicitly dispositioned, whether source/work dependence is retained, whether
claim limits reflect source opportunity and access, and whether asymmetry still
permits each case to enter Slice C. It may accept either packet as
`trace_ready`, retain it as `source_limited`, or block it for a named missing
high-priority boundary. It cannot produce a mechanism, rival verdict, or
cross-case causal conclusion.

#### External-call budget for Slice B

```yaml
calls:
  remaining_need_assessment: 4  # one integrated typed assessment per inherited need
  independent_packet_completeness_review: 1
  total_semantic_calls: 5
serial_depth_and_parallelism:
  depth: 2
  width: 4  # need assessments may run together; packet review waits for all four
context_bound:
  assessment: each call receives only one need plan and its exact acquired-source anchors
  review: receives effective assessments, accepted Slice A summaries/criticisms, role dispositions, and hashes; raw full texts remain behind exact span bindings
  preflight: render and measure every exact prompt/schema before paid dispatch; split one oversized need by stable source work only if the governed route cannot carry it
cost_and_latency:
  projection: use Slice A's observed $0.031090565 / 301,977-token receipt plus the measured Slice B prompt tokens immediately before dispatch
  cap: set one aggregate run cap from the measured five-call projection and retained repair exposure; do not infer cost or stopping from document count
completion_evidence:
  canary: one representative new-need call parses through the real contract on the governed Luna/Medium route
  full_live: four successful or truthfully blocked need assessments plus one independent completeness review, all retained in one exact manifest
retry_repair_fallback:
  policy: use only the shared client's bounded structured retry/repair contract; never switch model or provider invisibly
checkpoint_and_resume:
  identity: selected-set hash + Slice A manifest/packet hashes + Slice B plans + acquired-source hashes + prompt/schema/model configuration
  retained_partial: every acquired source and completed need assessment survives a later call or review failure; resume only the missing boundary
```

The simplest credible alternative—one whole-case call per case—was rejected for
this slice because Slice A already observed a 153,995-token Burmese assessment
with only two works. Need-bounded calls reduce context coupling while keeping
source criticism integrated rather than multiplying into per-source critic
chains. The fifth call earns its place through independent packet-completeness
and symmetry review; deterministic code owns hash, role-coverage, lifecycle,
and checkpoint validation.

#### Slice B observed result — 2026-08-12

Slice B passed its stated success condition. The accepted manifest at
`data://revolution_study/v1/source_development/plan041_slice_b_v1/manifest.json`
has SHA-256 `739876771bca32004348942ed384cfe1af3b87fdde7add50a986450748069d77`
and binds selected-set SHA-256 `7ce411a4...bcccd10`, accepted Slice A manifest
SHA-256 `24026bf...567f93`, every retained source byte, and both complete packet
hashes. The composed packets contain eleven source records representing ten
distinct works across all six inherited needs. Romania has six works and
explicitly retains its missing challenger-produced perspective; Myanmar has
four works and explicitly retains its missing incumbent-produced perspective.
All six needs are usable for bounded, source-conditional tracing and remain
honestly `source_limited`.

The governed `openrouter/openai/gpt-5.6-luna` Medium execution completed five
semantic decisions with zero LLM errors, 221,290 tokens, and `$0.032847625`
observed cost. Original trace `plan041-revolution-source-packets-v1`, observed
run `run_cf1100734f7e4103a48907c5b9c31b07`, retained all five model responses.
A too-strict local validator then rejected the reviewer's permitted weakening
of an already-limited finding. After the validator was corrected, exact resume
reused only that completed fifth response—without a sixth model call—under
recovery trace `plan041-revolution-source-packets-recovery-v1`, observed run
`run_00c7d763fe26434cab9818d95f789684`. Source revision
`6fbd446af4402e7daa655e00095df3d180421455` and finalization revision
`60fd2aa3ebc9837264629f6d5a62d63c42abe213` remain distinct in the manifest.

The v2 revolution-study API and existing professor page now compose Slice A
and Slice B into two complete three-need packets, show all four source-role
dispositions per case, render reviewer-corrected findings, expose exact spans
and full source criticism, and retain the original/recovery receipt. This
licenses Slice C to consume the immutable packets. It does not license a
mechanism, rival verdict, cross-case causal conclusion, or historical-truth
claim.

### Slice C — build independently inspectable `CaseTrace[]`

**Epistemic state:** `conditional` on accepted case packets.

Freeze the case research modes, observable implications, and typed rival
relationships before evidence appraisal. The default is mechanism-focused or
explaining-outcome analysis with qualitative, source-grounded appraisal of
compatible components. Reuse the current extraction, exact-source audit,
mechanism, claim-review, and report components. Enable normalized numerical
support only for a defensible local mutually exclusive partition; otherwise the
trace must remain non-simplex and cannot inherit the legacy whole-story
partition by convenience.

This slice produces two immutable `CaseTrace` artifacts and proves one exact
source-to-evidence-to-mechanism path per case. Its full model-call graph, cap,
and replay plan must be measured from the accepted packets before paid dispatch.

#### Slice C adopted execution design — 2026-08-12

Slice C uses one shared pre-evidence design and two independent within-case
appraisals. It does not run the legacy closed-partition pipeline and does not
convert compatible causal components into normalized posterior shares.

```yaml
immutable_inputs:
  slice_b_manifest_sha256: 739876771bca32004348942ed384cfe1af3b87fdde7add50a986450748069d77
  selected_set_sha256: 7ce411a4cb647d26308c56a3c096f535df52c018e1bdcd97420fada90bcccd10
  case_count: 2
research_mode: mechanism_focused_explaining_outcome
appraisal_mode: qualitative_non_simplex
model_route: openrouter/openai/gpt-5.6-luna
reasoning_effort: medium
semantic_calls:
  - id: shared_design_proposal
    evidence_access: none
    output: frozen rival set, complete pair-relationship coverage, observable implications, trace-production expectations, and case applicability
  - id: independent_design_audit
    evidence_access: none
    output: accepted or corrected pre-evidence design with complete rival, relationship, and implication coverage
  - id: romania_case_trace
    evidence_access: exact accepted Romania packet only
    output: qualitative implication appraisals and a bounded temporal mechanism
  - id: myanmar_case_trace
    evidence_access: exact accepted Myanmar packet only
    output: qualitative implication appraisals and a bounded temporal mechanism
  - id: paired_terminal_audit
    evidence_access: both accepted packets and both candidate traces
    output: exhaustive, conservative case-specific audit; correction may retain, remove, or weaken but cannot add evidence or strengthen a causal status
independence:
  design_freeze: both design calls finish before either case packet is exposed to a semantic call
  case_isolation: each case producer sees only its own packet and the accepted shared design
  terminal_review: the reviewer sees both proposals to audit symmetry and source-regime asymmetry, but emits no cross-case causal conclusion
deterministic_owners:
  - upstream hash and lifecycle validation
  - complete unordered rival-pair coverage and identifier integrity
  - exact source/span/source-assessment binding
  - conservative audit correction and immutable artifact hashes
  - checkpoint/resume and exact cost/latency receipts
preflight: validate and measure every immutable input and response schema before dispatch; render, measure, hash, and checkpoint each exact adaptive prompt immediately before its call because later prompts depend on accepted earlier outputs
checkpoint_and_resume:
  identity: accepted Slice B manifest and packet hashes + accepted design hash + prompt/schema/model configuration
  retained_partial: each validated design, trace proposal, and terminal audit survives later failure; exact resume dispatches only a missing semantic boundary
  changed_contract: a prompt or schema change is a corrected continuation linked to the failed trace, never an exact replay
```

The rival graph covers every unordered pair in the frozen rival set and can
assign more than one relationship type where warranted: `mutually_exclusive`,
`compatible`, `complementary`, `conjunctural`, `sequential`, `nested`, or
`equifinal`. Sequential and nested claims carry explicit direction. Observable
implications state the expected trace, its production process, a counterfactual
observation, timing, source roles, and case applicability before source content
is appraised.

Each case producer may label a frozen implication `observed_consistent`,
`observed_inconsistent`, `shared_trace`, `contested`, `unresolved`, or
`not_observable_in_packet`. Every material appraisal, stage, and edge binds to
exact admitted span IDs and the governing source assessment. A missing source
role or unavailable trace remains a source limit, not evidence of world
absence. The accepted mechanism distinguishes observed sequence, supported
causal links, contested causal links, and unresolved links. The terminal audit
must cover every appraisal, stage, and edge. It may conservatively correct a
proposal but cannot introduce a new span, stage, implication, or stronger edge.

The success condition is two immutable accepted or honestly source-limited
`CaseTrace` artifacts plus a five-call receipt. A blocked terminal audit retains
both candidate traces and all completed boundaries for exact resume. Slice C
does not produce prose reports, normalized rival weights, a `ComparativeStudy`,
or a cross-case causal claim.

#### Slice C accepted outcome — 2026-08-12

The governed Luna/Medium vertical completed with two immutable,
`source_limited` `CaseTrace` artifacts. The accepted design contains four
nonexclusive causal components, complete coverage of all six unordered rival
pairs, and four pre-evidence observable implications. Each case trace contains
four qualitative appraisals, three temporal stages, and three mechanism edges.
The paired terminal audit was `accepted_with_corrections`: it weakened one
Romania appraisal and one Myanmar appraisal plus one Myanmar stage, while
adding no evidence or stronger causal status.

The first Romania proposal was analytically usable but failed deterministic
binding because a globally unique anchor was paired with a redundant wrong
need ID. The corrected contract selects only the packet-global anchor ID; code
materializes its need, source, work, exact text, hash, and assessment. Because
the prompt and schema changed, `llm_client` correctly rejected exact replay.
The retained continuation is therefore labeled
`corrected_missing_boundary`, linked to the failed trace, and not represented
as an exact resume.

The accepted topology remains five semantic decisions. Including the retained
failed proposal, provider exposure was six calls, 269,324 tokens, and
`$0.04422735`. Both stored trace hashes recompute exactly from the accepted
design, packets, proposals, and conservative terminal audit; every retained
exact-text hash also replays. Canonical code landed in PR 80 at merge commit
`baa3786b3cc8ae5e9a74a7f91c8212d1eed85cce`. The artifact manifest is
`process_tracing/revolution_study/v1/case_traces/plan041_slice_c_v1/manifest.json`
under the Process Tracing data root.

### Slice D — expose the case-trace professor journey

**Epistemic state:** `accepted`; the two immutable source-limited traces are
available through the existing study page and read-only API.

Extend the existing study page rather than creating another demo. The selected
case card opens the packet, relationships, exact evidence, mechanism, limits,
acquisition agenda, and reproducibility record. The pair view shows shared
constructs and source asymmetries but makes no comparative causal conclusion.
Focused API parity, desktop browser, and no-dead-end journey checks must pass on
the exact accepted artifacts.

#### Slice D accepted outcome — 2026-08-12

PR 82 merged the hash-bound Slice C design, paired audit, run receipt, and both
accepted traces into the existing revolution-study API and professor-facing
page at canonical merge `1ecc6e46c8f55ba9be9141aaeda7ea8dcbf4d400`.
The page now places the bounded findings immediately after the research
question, preserves typed nonexclusive rivals and the no-cross-case boundary,
and lets the reader open each evidence test, mechanism stage/edge, exact source
passage, claim limit, next-evidence item, and immutable JSON artifact without
starting another analysis. Progressive disclosure keeps the pair scannable
while retaining complete step-down.

Focused verification passed 30 workbench tests, typed checking of the changed
backend, generated-JavaScript syntax validation, and an authentic Chromium
walkthrough at 1440x900 and 780x900. The journey exercised the landing-page
entry, both native keyboard disclosures, exact CaseTrace API, a preserved
source-packet control, and an invalid-artifact 404 with no console, page,
network, server-log, or horizontal-overflow error. This establishes bounded
technical execution, not professor comprehension or a comparative causal
conclusion.

### Successor boundary — typed `ComparativeStudy`

Plan 041 stops after independently inspectable `CaseTrace[]`. Concept
harmonization, configuration/sequence comparison, cross-case conclusions,
external-validity reasoning, and mixed-method eligibility belong to a separate
`ComparativeStudy` plan. That successor may begin only when the case traces are
immutable and the source asymmetry is explicit.

## Acceptance Criteria

- [x] The accepted selected-set hash and both case definitions bind every
  downstream source and trace artifact.
- [x] A shared comparative source design and two case source plans are frozen
  before live candidate review or semantic source assessment.
- [x] The paired coercive-command canary completes with exact custody and either
  an admitted bounded bundle or an honest `source_limited` result for each case.
- [x] Every admitted source has an assessment covering provenance fit,
  authenticity limits, standpoint/incentives, access, retrospective bias,
  strategic silence, survival/selection, translation, dependence, exact spans,
  and disposition.
- [x] No Wikipedia orientation source is silently promoted and no arbitrary
  equal-source quota or fixed stopping count is introduced.
- [x] All six inherited source needs and the shared official, challenger,
  external-observer, and scholarly/historiographical roles have explicit final
  dispositions; gaps and conflicts remain visible in packet claim limits.
- [x] Both case traces carry typed rival relationships and avoid normalized
  whole-story support when the explanations are compatible or conjunctural.
- [x] Every pivotal case-trace claim resolves to exact admitted source text and
  source assessment; exact hashes, routes, costs, decisions, and revisions
  replay.
- [x] The workbench/API exposes exact source packets and both case traces
  through the same revolution-study path; focused desktop and 780px journey,
  API-parity, keyboard, negative-route, console, and network checks pass.
- [x] Failures preserve usable `draft` or `blocked` artifacts and resume from
  the last validated expensive boundary.
- [x] No `ComparativeStudy`, population, effect, representativeness, or general
  historical-truth claim is made by this plan.

## Required Verification

| Boundary | Cheapest invalidating check | Authentic evidence |
|---|---|---|
| Contracts | Round-trip valid paired fixture; reject hash drift, missing span, duplicate identity, and invalid lifecycle | Exact accepted selected-set loads into both case plans |
| Custody | Re-fetch/replay raw or lawful locator-only records; fail on byte/edition drift | One real retained source bundle per case or a truthful source-limited receipt |
| Source criticism | Complete typed assessment coverage and exact-span binding | Two case assessment calls plus one independent paired review on the governed route |
| Case traces | Recompute artifact hashes and resolve pivotal claims to source spans | One full non-mocked trace per accepted packet, with accepted audits or explicit blocked status |
| UI/API | Exact artifact-byte and schema parity | Governed desktop walkthrough from study to both cases and back |

## Required Tests

### New Tests (TDD)

| Test File | Test Function | What It Verifies |
|---|---|---|
| `tests/test_revolution_source_development.py` | `test_slice_b_freezes_exact_four_remaining_needs_and_preserves_work_dependence` | Slice B freezes only the inherited needs and keeps multiple records of one work dependent. |
| `tests/test_revolution_source_development.py` | `test_slice_b_rejects_upstream_manifest_drift` | Accepted Slice A drift fails before reuse or dispatch. |
| `tests/test_revolution_source_development.py` | `test_packet_review_binds_all_needs_record_kinds_and_source_role_custody` | Independent review covers every need and all four source roles without inventing custody. |
| `tests/test_revolution_source_development.py` | `test_complete_packets_compose_slice_a_without_mutation` | Two complete packets compose accepted Slice A plus four new needs without altering upstream artifacts. |
| `tests/test_revolution_source_development.py` | `test_packet_review_prompt_uses_summaries_not_exact_source_spans` | Review transport stays bounded while exact passages remain hash-addressable behind the packet. |
| `tests/test_revolution_source_development.py` | `test_completed_packet_manifest_allows_clean_or_exact_resume_lineage` | Completed manifests accept either one clean run or a paired exact-resume receipt, never partial recovery lineage. |

### Existing Tests (Must Pass)

| Test Pattern | Why |
|---|---|
| `tests/test_revolution_source_development.py` | Existing source custody, admission, exact-span, and dependence controls remain valid. |
| `tests/test_workbench.py` | Existing workbench behavior plus exact source-packet/API parity remain valid. |

## Concerns And Decision Rules

| Concern | Decision rule |
|---|---|
| Burmese security records may be inaccessible or highly mediated | Preserve the same question, expose source limitation, and use assessed adjacent perspectives only at their actual claim level; do not replace the case silently. |
| Romanian successor accounts may retrospectively narrate a clean defection sequence | Require source-production and standpoint criticism, preserve conflicting chronology, and avoid treating later institutional authority as proof of earlier command rupture. |
| Translation can create false exactness or dependence | Bind original and translation/edition lineage where available; record translator and work identity; do not count translations of one work as corroboration. |
| The current acquisition engine begins from a prior result | Extend its custody/review components behind a pre-trace case-source session; do not create an untracked parallel downloader or fake baseline result. |
| Typed rival relationships can be mistaken for a cross-case result | Keep the accepted relationship graph inside the shared pre-evidence design; only Plan 042 may harmonize case-local meanings or emit a bounded comparison. |
| Three-call canary becomes a per-source critic chain | Keep source criticism integrated by case bundle and use deterministic completeness checks; add calls only when a distinct semantic decision or independence benefit is demonstrated. |

## Next Action

Plan 041 is complete. Proceed through
[Plan 042](042_revolution_comparative_study.md) to harmonize the two immutable
traces, record equivalent/partially-comparable/non-comparable constructs, and
produce one bounded structured comparison that may explicitly withhold a
causal conclusion. Do not reopen the accepted packets or traces merely to make
the comparison cleaner.
