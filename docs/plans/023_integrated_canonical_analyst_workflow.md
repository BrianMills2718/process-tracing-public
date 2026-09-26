---
doc_role: active_authority
authority: scoped
status: complete
created: 2026-07-25
updated: 2026-08-04
---

# Plan 023 - Integrated Canonical Analyst Workflow

**Status:** Complete; corrected landing and runnable desktop workspace (f039478); frontmatter status corrected 2026-09-15 from stale `ready` after the Plan #289 validator reported conflicting_status
**Type:** implementation  
**Class:** representative vertical  
**Profile:** Pilot UI over one accepted frozen lineage
**Priority:** Critical  
**Blocked By:** None; accepted Plan 020 artifact and clean exact runtime are available
**Blocks:** Milestone A corpus-conditional SOTA candidate review

## Operator Contract

1. Plan 020 is complete. Do not issue another LLM call or rerun an accepted
   analytical stage for this plan.
2. Preserve the canonical actor and job: a causal researcher inspects and
   evaluates a corpus-bounded process trace stage by stage.
3. Use the exact accepted Plan 020 result/report and canonical source packet.
   Do not add sources or substitute another result.
4. The accepted lineage is the demo target. A fresh full pipeline would add
   cost and semantic variance without proving the remaining D4 UI boundary.
5. Every implementation slice ends with a real non-mocked observation of
   the changed boundary, followed by review, critique, cleanup, and status
   reconciliation.
6. A browser screenshot, HTTP 200, or passing mocked workbench test cannot prove
   the analyst workflow.
7. Stop on any semantic block. Do not patch generated JSON/HTML or skip a stage.

## Outcome

A causal researcher opens one landing page and can either upload/configure a new
document for actual stage execution and result review, or open the accepted
Brumaire report as a completed French Revolution demo. The completed analysis
still supports temporal-mechanism, claim-limit, and next-evidence inspection.

The result may remain substantively indeterminate. Success means that the
workflow makes that indeterminacy, its evidentiary reasons, and the next
information needs precise and auditable.

This plan does **not** fetch or admit a new source. Given-corpus SOTA ends at a
reviewed acquisition agenda. Actual retrieval/admission and held-out rerun remain
O3 work after the corpus-conditional demo unless the user separately expands
scope.

## Next-Version Milestone

This plan produces **Milestone A**, the first reviewable SOTA candidate. Its
mandatory control is:

- **D4 - Integrated human inspection:** one real non-mocked desktop workflow
  serves the exact accepted result/report and derives the agenda shown in the
  workbench; the user can trace central claims, inspect the temporal DAG, and
  see corpus limits and unresolved evidence needs.

Milestone A also receives the S1-S12 rubric review. X1-X10 remain committed
next-version Milestone B work after the user reviews Milestone A; they are not
completion criteria for this plan.

## Canonical Scenario

| Field | Required behavior |
|---|---|
| Actor | Causal researcher reviewing why the Directory culminated in 18 Brumaire rather than the frozen rivals. |
| Starting state | Exact accepted Plan 020 result/report, canonical source packet, and clean governed workbench. |
| Actions | Open report; inspect terminal report/DAG and claim review; expand secondary evidence topology; build agenda; inspect target rationale. |
| Final visible result | Accepted result/report, temporal DAG, restrained comparative support, source/dependence limits, central-claim lineage, and ranked agenda. |
| Ambiguity case | No rival-relative comparison accepted by semantic audit: the UI shows indeterminate rivals and the evidence needed to distinguish them. |
| Negative case | A blocked stage, stale audit, unknown ID, runtime mismatch, or unsupported terminal claim prevents publication and remains inspectable. |
| Non-claim | Historical truth, adequate source coverage, autonomous retrieval, or general PhD-level performance. |

## Target Outcome Artifact

Plan 020's accepted artifact is both the reviewed terminal reference and the
immutable analytical input for this plan. Record its result/report digests and
review status as `accepted`; every UI/API projection must preserve these
semantic properties:

- same research question, admitted corpus, source scope, and inference design;
- complete rival partition and discriminator audit;
- no positive verdict unsupported by accepted discrimination;
- source-level dependence and no double use;
- forward connected temporal DAG with observed stages and calibrated edges;
- no Plan 020/021 unsupported final labels or `stage_s2` qualification;
- correct LR and prior-sensitivity interpretation;
- exhaustive accepted central-claim review;
- concrete acquisition targets derived from unresolved inference.

Any change to the accepted source packet, question, or inference design
invalidates this target and requires roadmap review.

## Canonical Input Manifest

Resolve and freeze this table during activation. Do not substitute a convenient
text file for the segmented Council source.

| Input | Required identity |
|---|---|
| Source packet | `docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json` |
| Inference design | `input_text/inference_designs/18_brumaire_theory_first.json`; theory material digest must remain `17718b96cc12dcc0556277aeb0160a7bc22aa32905635ebac8bfa5176a330c03`. |
| Rival framework | `input_text/theories/18_brumaire_rival_frameworks.txt` |
| Segmented source identity | producer revision `75963cc4fdb0208e0108947e6b156a8d9895b648`; source document ID `srcdoc1_22cfda31505143b237f82a48`; content SHA-256 `cebb5dfa4aebfef750568875d4720717f44cdb9cc2ac938eb2596e62c3e1f305`; segmentation plan ID `segplan1_d2b783cd439784640079d0ca`; 55 atoms and seven work units. |
| Source/plan JSON paths | Recover the exact Plan 017 producer artifacts or regenerate them byte-identically from the pinned producer revision. Record paths and canonical digests before any LLM call. If unavailable or non-identical, stop; do not reconstruct them from extracted evidence. |
| Terminal reference | Accepted Plan 020 `result.json` and `report.html` digests. |
| Runtime/model | No model call. Governed workbench reads the accepted OpenRouter Luna lineage without changing it. |

## Boundaries And Responsibilities

**Question:** how does one accepted analytical lineage reach the researcher?  
**Abstraction:** runtime and presentation ownership.  
**Arrow:** a typed artifact, command, or reviewed action crosses a boundary.

```mermaid
flowchart LR
    U[Researcher browser] -->|create/run/inspect| W[Workbench HTTP/API]
    W -->|ordered stage command| H[TraceHostStore]
    SP[Source packet + corpus] --> H
    H -->|semantic tasks| LC[Governed llm_client runtime]
    LC -->|typed responses + traces| H
    H -->|stage artifacts| FS[Run artifact store]
    FS -->|typed JSON| W
    FS -->|accepted result| RP[Report renderer]
    FS -->|unresolved inference| AG[Agenda builder]
    RP -->|report + temporal DAG| U
    AG -->|ranked targets + rationale| U
```

| Boundary | Owns | Must not own |
|---|---|---|
| Workbench UI | Commands, stage explanations, visual projections, error display | Analytical state or hidden browser-only edits |
| Workbench HTTP/API | Typed action parity and artifact retrieval | Semantic inference |
| `TraceHostStore` | Stage order, persistence, resumability, exact artifact lineage | Provider routing policy or historical truth |
| `llm_client` | Model dispatch, schema decode, lifecycle, trace, cost | PT methodology |
| PT stages | Source-bounded semantic artifacts | UI state |
| Report renderer | Faithful projection of accepted result | New ranking, filtering, or causal interpretation |
| Agenda builder | Deterministic ranking over unresolved typed targets | Fetching/admitting evidence in this plan |

## Stage Contract

Each row must be executable through both the API and UI. The UI must explain
purpose and show a visual or structured projection suited to the artifact.

| Stage | Consumes | Produces | Required visual/review surface | Blocking invariant |
|---|---|---|---|---|
| Source setup | input, source packet, inference design | frozen run metadata | source inventory, coverage/gaps, corpus-exposure design | exact source and packet digests |
| Extract | source work units + frozen design | evidence/events/actors/edges | source-linked evidence timeline/table, not a decorative graph | exact spans and producer lineage |
| Hypothesize | research design and permitted generation view | rivals + predictions | rival/prediction matrix | generation exposure retained |
| Partition audit | frozen rivals | accepted partition history | pairwise contrast table and unresolved warnings | every pair covered before testing |
| Test | evidence + predictions | complete likelihood vectors/dependence | evidence-by-hypothesis matrix and dependence funnel | every eligible row complete |
| Discriminator audit | proposed splits + exact spans | accepted/rejected split lineage | pairwise diagnostic table | no stale or rejected split enters update |
| Absence | predictions + corpus scope | absence findings | predicted-but-unobserved table | not a Bayesian input |
| Bayesian update | tested vectors + dependence + priors | comparative support/sensitivity | restrained comparison chart with caveats | deterministic recomputation matches |
| Mechanism | accepted upstream artifacts | temporal DAG | layered left-to-right temporal DAG; no isolated nodes | observed stages, forward edges, connected graph |
| Mechanism audit | candidate DAG + exact source context | accepted resolution | stage/edge judgments and repair lineage | exact final hash accepted |
| Synthesis | accepted DAG + numerical artifacts | narrative/verdicts | claim-linked narrative and sensitivity explanation | no new premise |
| Central review | exact terminal spans + sources/artifacts | publication decision | exhaustive claim ledger with statuses and citations | all targets accepted |
| Agenda | unresolved rival/edge/source gaps | ranked targets | target, expected observation, discrimination payoff, provenance | every target maps to live unresolved inference |

## Runtime State Flow

```mermaid
stateDiagram-v2
    [*] --> ready
    ready --> running: execute next permitted stage
    running --> blocked: typed runtime/schema/semantic failure
    running --> reviewable: stage artifact persisted
    reviewable --> running: execute next stage
    reviewable --> complete: central review accepted and report persisted
    blocked --> running: explicit resume after owning defect is fixed
    complete --> agenda_ready: build deterministic agenda
    agenda_ready --> [*]
```

Rules:

1. A stage enters `reviewable` only after its complete typed artifact is
   atomically persisted.
2. `blocked` retains the exact error, trace ID, partial artifacts, and permitted
   resume stage.
3. Resumption cannot silently rerun accepted upstream stages.
4. Only accepted terminal review can create `result.json` and `report.html`
   without a visible draft/blocked marker.
5. Building an agenda cannot change the accepted result.

## UI Requirements

The workbench is an operational research tool, not a landing page.

- Keep stage navigation compact and persistent.
- Show current state, elapsed time, exact model route, trace ID, and failure
  state without requiring terminal access.
- Use familiar icons for run, retry/resume, inspect, download, and open report;
  tooltips explain unfamiliar actions.
- Each stage has a concise `purpose`, `consumes`, `produces`, and two or three
  audit questions drawn from `StageGuide`.
- Do not expose large raw JSON as the default view. Provide a structured visual
  first and a raw artifact inspector/download second.
- Temporal DAG layout is deterministic and layered by sequence index. A force
  layout is not permitted for the primary causal view.
- Isolated stages are both a validation error and a visual failure.
- Evidence nodes not participating in the temporal DAG remain available in the
  evidence table/secondary view; they must not be discarded to make the graph
  look connected.
- "Top driver", "background driver", "additional evidence link", and
  "temporal conflict" may appear only if their deterministic definitions and a
  concrete example are visible in the method guide. Remove labels that lack a
  stable contract.
- Comparative support is never labeled probability or confidence.
- Source coverage and claim limits stay visible near conclusions.
- Errors state the failed boundary and retained next action, not a generic
  provider message.
- At 1440 x 900, the report and workbench must not overlap, hide controls, or
  create document-level horizontal overflow. Mobile is explicitly out of scope.

## Files In Scope

Expected paths:

- `pt/trace_host.py`
- `pt/workbench.py`
- `pt/templates/workbench.html`
- `pt/report.py`
- agenda/source-acquisition projection modules already used by
  `make source-acquisition`
- `tests/test_workbench.py`
- `tests/test_pipeline_integration.py`
- `tests/e2e/test_real_e2e.py`
- focused report/agenda tests
- `docs/CURRENT_STATUS.md`
- `docs/INITIATIVE_ROADMAP.md`
- `docs/VALIDATION.md`
- `docs/plans/CLAUDE.md`
- `docs/plans/sota_plus_concern_register.md`
- `evidence/current/`

Do not add source retrieval/admission, cross-case analysis, qualitative coding,
authentication, multi-user state, or deployment infrastructure.

## Slice 1 - Contract And Parity Audit

**Purpose:** prove the current host already exposes the complete intended
workflow and identify only the missing boundaries.

### Steps

1. Freeze Plan 020 target digests and this plan's exact source/input paths.
2. Enumerate `TraceRunRequest`, stage IDs, `StageGuide`, stage artifacts,
   `/api/*` routes, UI actions, report fields, and agenda fields.
3. Build a parity table in the retained evidence note:
   `action`, `core function`, `API route`, `UI control`, `artifact`,
   `current evidence`, `gap`.
4. Exercise the server against an existing accepted local artifact with no LLM
   calls. Confirm every declared route returns the expected typed shape.
5. Inspect the accepted report and agenda flow at 1440 x 900.
6. Classify gaps:
   - `blocking`: prevents the canonical scenario or changes meaning;
   - `polish`: improves presentation but does not block;
   - `deferred`: outside this plan.
7. Update this plan's exact implementation list before editing code.

### Live non-mocked E2E

Start the governed workbench on an unused port:

```bash
make runtime-check
PORT=8502  # first verify this port is unused; increment if necessary
make workbench WORKBENCH_PORT="${PORT}"
```

Use the actual HTTP server and browser. A local accepted artifact is allowed in
this slice because the uncertainty is host/report parity, not model behavior.

### Acceptance

- Every canonical action has a core/API/UI/artifact owner or a named blocking
  gap.
- Primary temporal view is confirmed layered or scheduled for correction.
- No new broad UI design or stage architecture is invented.
- Findings are reviewed and the scope list is updated before Slice 2.

## Slice 2 - Close Blocking Host And Visual Gaps

Implement only gaps that block the scenario.

Likely checks, to verify rather than assume:

1. Terminal central-review stage is available and publication-blocking through
   UI and API.
2. Stage errors retain exact traces and support resume from the owning stage.
3. Agenda can be built from the accepted run and opened from the final stage.
4. Temporal DAG is layered by `sequence_index`, not force-directed.
5. Every stage and edge links to its exact evidence and audit status.
6. Evidence excluded from the DAG remains inspectable rather than deleted.
7. Method terms have concise definitions/tooltips and one concrete example.

### Tests

- API/UI stage parity.
- Stage-order and blocked-state negative controls.
- Accepted-terminal-only publication.
- Agenda target lineage to unresolved discriminator/edge.
- Temporal layout ordering and no isolated stage nodes.
- Unknown/dangling evidence link failure.
- Existing accepted artifact renders with exact result hash.
- Desktop DOM has no overflowing key controls.

### Live non-mocked E2E

After each coherent UI/core increment:

1. Start the actual governed workbench.
2. Open the exact accepted Plan 020 artifact or a real retained run through the
   actual API.
3. Exercise the changed control in the browser.
4. Capture desktop screenshots.
5. Inspect console/network errors and verify the displayed artifact hash.
6. Critique the screen against the canonical scenario, then clean up before the
   next increment.

### Acceptance

- All blocking parity/visual gaps close.
- Focused tests pass.
- Actual browser behavior matches API and artifact state.
- No feature outside the canonical scenario was added.

## Slice 3 - Accepted-Lineage Desktop Walkthrough

**Purpose:** prove the remaining user-visible boundary without regenerating an
already accepted analysis.

### Execution

1. Copy or link the exact accepted result/report into a workbench-readable local
   demo path without changing either byte sequence.
2. Start the governed workbench and verify health, artifact serving, and path
   traversal rejection.
3. In a fresh 1440 x 900 browser context:
   - open the served report;
   - confirm the accepted terminal review, 18-stage mechanism, source limits,
     and secondary evidence topology;
   - navigate to Source Evaluation using the keyboard;
   - freeze four ranked targets from the accepted result and canonical packet;
   - reload the persisted agenda session through the API.
4. Compare the served report digest and agenda baseline digest to the frozen
   Plan 020 values.
5. Record browser console, failed-request, overflow, screenshot, and server-log
   evidence. Do not retrieve a source.

### Acceptance

- The served report and agenda session bind to the exact frozen hashes.
- The report shows 18 reviewed stages and 158 accepted claims; the complete
  process/inference network expands without a blank canvas.
- The actual UI/API creates and reloads four ranked targets with no LLM call.
- No manual semantic edit or out-of-band artifact repair occurred.

## Slice 4 - Structural, Methodological, And Visual Acceptance

Run:

```bash
RUN_DIR="${PT_DATA_ROOT:-$HOME/projects/data/process_tracing}/workbench/runs/<exact-run-id>"
make audit-result RESULT="${RUN_DIR}/result.json" REPORT="${RUN_DIR}/report.html"
make export-workbench \
  RESULT="${RUN_DIR}/result.json" \
  REPORT="${RUN_DIR}/report.html" \
  EXPORT_OUTPUT="${RUN_DIR}/pt_export_v2.json"
make check
```

Then perform browser verification at:

- desktop: 1440 x 900;
- report temporal DAG expanded;
- secondary evidence network expanded;
- source/evidence details opened;
- central-claim review opened;
- agenda target rationale opened.

Verify:

- no overlap, truncation, blank canvas, hidden stage, or console error;
- temporal direction is visually dominant;
- all mechanism nodes participate in the causal DAG;
- isolated evidence remains in the evidence surface;
- labels and legends match contracts;
- report/workbench/export result hashes agree;
- CDN failure does not hide the primary analysis. If external assets still
  block reliable review, vendor them in this slice because C-041 directly
  affects the demo.

Run an isolated adversarial reread against S1-S12 in the roadmap. This pass is
non-independent unless performed by a separate reviewer; label it honestly.

### Acceptance

- Every S1-S12 row has preliminary `pass` or justified source-limited
  `not_assessable`; no `fail`.
- Browser evidence covers the required desktop viewport and critical interactions.
- Exact artifacts, commands, traces, screenshots, and limitations are retained.

## Slice 5 - Cleanup, Freeze, And Stakeholder Starting State

1. Remove debug code, stale generated candidates, and temporary run aliases.
2. Preserve one canonical run directory; record exact commit and artifact
   digests.
3. Provide a stable reviewer command and exact paths for the canonical result;
   do not hardcode a machine-specific absolute path into the application.
4. Write a concise reviewer starting state:
   - action 1: inspect source scope and rivals;
   - action 2: inspect temporal DAG and central claims;
   - action 3: inspect why the result is indeterminate and the top acquisition
     target.
5. Update roadmap, status, validation, plan index, concern register, and current
   wiki projection without duplicating their authority.
6. Close Plans 017, 019, and 020 only if their exact completion criteria are now
   evidenced. Do not mark them complete by implication.
7. Freeze the target digest for the later SOTA verification packet.

## Completion Criteria

- [x] Plan 020 target artifact is accepted and frozen.
- [x] Core/API/UI/artifact parity table has no blocking gap.
- [x] Blocking host and temporal-layout defects are fixed and browser-observed.
- [x] Exact accepted result/report and derived agenda lineage are retained.
- [x] Central claim review accepted every terminal span.
- [x] Report and workbench preserve temporal order, evidence visibility, and
      source limits at the required desktop size.
- [x] `audit-result`, export integrity, and the equivalent full repository gate
      pass; the evidence note records the `make check` sibling-import wrapper
      deviation.
- [x] Preliminary S1-S12 review has no blocking failure.
- [x] Canonical starting state and stakeholder walkthrough are ready.
- [x] Documentation and plan statuses match observed evidence.

## Stakeholder Correction - Product Entry

The first D4 handoff exposed the accepted report and agenda but left the root URL
on a historical static stage shell. That technically verified path did not make
the two product jobs clear and was not a usable landing experience.

The corrected root contract is:

1. **Run your own analysis:** upload `.txt`, `.md`, or `.text`; configure
   inference, models, audits, timeout, refinement, and required aggregate budget
   admission cap;
   create/resume a persisted run; execute all required stages or one stage at a
   time; review outputs; publish only after terminal claim review accepts.
2. **Completed demo:** open the accepted 18 Brumaire report directly. Do not
   route this choice through the historical mock stage walkthrough.

Correction evidence requires the real HTTP server and a fresh 1440 x 900
browser context to exercise both choices, rejected and accepted uploads,
persisted setup state, completed-demo hash identity, keyboard access, and
console/network behavior. Live paid LLM execution is not repeated merely to
verify navigation; the ordered full-run API path uses existing execution-backed
tests and remains explicitly unclaimed as a new provider certification.

- [x] Root landing exposes both user jobs with truthful lifecycle/cost language.
- [x] Typed upload API rejects unsafe inputs and uniquely persists accepted text.
- [x] New-run UI preserves settings, ordered full execution, stage inspection,
      terminal publication review, report opening, and resume controls.
- [x] Completed demo opens the exact frozen accepted report directly.
- [x] Fresh desktop browser verification covers both paths and a validation
      failure without unexplained browser or request errors.

## Stakeholder Correction - Primary DAG Visualization

The first completed report labeled a horizontally scrolling series of stage
cards as the temporal mechanism DAG. Although the cards and edge table retained
the typed data, the primary view did not present a readable directed node-link
graph.

The corrected report renderer maps the unchanged accepted
`MechanismTraceResult` to one stable node per stage and one stable directed edge
per audited transition. A deterministic three-row chronological layout keeps
the dense 18-stage case readable; edge color, weight, and dash style distinguish
sequence, supported, contested, and unresolved transitions. Normal node and
edge selection exposes exact dates, evidence, predictions, rivals, reasoning,
and missing tests. Fit/zoom controls, a legend, the prior text timeline, the
edge table, and the secondary evidence topology remain available.

- [x] Graph adapter preserves all typed stage and edge IDs exactly once.
- [x] The accepted result hash remains unchanged; only governed report
      presentation is regenerated.
- [x] Fresh 1440 x 900 Chromium verification observes 18 nodes, 18 edges,
      normal node and edge inspection, fit/zoom, the contested edge, readable
      dense layout, and no console, page, or request errors.
- [x] Deterministic artifact audit remains 100/100 for analysis readiness and
      report-surface safety, with broader claim scope still capped at 82/100.

## Stakeholder Correction - Integrated Graph Hierarchy

The initial DAG correction made the independently audited 18-stage mechanism
readable but demoted the richer 156-node causal-process and inference graph to a
collapsed secondary section. That was a product regression: the reviewed graph
answers whether specific stage-to-stage claims survived independent audit, while
the richer graph is still required to inspect the complete extracted process,
actors, evidence, mechanisms, hypotheses, and update links.

The report retains the rich graph and adds the independently audited mechanism
as a namespaced mode on the same canvas. After stakeholder UI review, Reviewed
mechanism is the initial decision view; Process, Inference, and Full audit
retain their existing controls,
filters, inspector, focus, zoom, and fit behavior. A visible provenance boundary
states that extracted process edges are not independently audited causal claims;
Reviewed mechanism alone displays the audited stage/transition projection. The
detailed mechanism graph, text timeline, transition ledger, and independent
audit remain below as evidence step-down.

- [x] Reviewed mechanism is the initial mode; Process still renders 55 nodes/57
      extracted causal edges from the unchanged 156-node/74-edge rich graph.
- [x] Inference renders 8 nodes/9 update links without internally visible causal
      edges; Full audit restores exactly 156 nodes/74 extraction-inference edges.
- [x] Reviewed mechanism renders exactly 18 namespaced stages/18 transitions;
      switching back to every prior mode restores its exact state.
- [x] Wrapped reviewed-stage labels and explicit status styling remain readable
      at 1440 x 900; no console, page, or request errors occur.
- [x] Accepted `result.json` remains byte-identical at SHA-256
      `5fe6fbdd78bf4f9b24b4aba7e9f69295f6210ac6d04e270feab2c048d8835459`;
      presentation-only report SHA-256 is
      `37952c42a1fc98b28d8a048a36db8c0bae8484d2ea7e9f3f13482893af76bf64`.
- [x] Full gate passes 769 tests with 3 skips, MyPy across 52 files, 14/14
      LLM-interface compliance, Markdown links, generated-agent synchronization,
      and 100/100 report-surface safety.

## Stakeholder Correction - Stage-Specific Reasoning Policy

The new-run contract retains one base reasoning effort and one optional
mechanism-audit override. Initial mechanism production, bounded DAG replacement,
extraction, testing, synthesis, terminal replacement production, and terminal
claim review use the base effort; only independent mechanism audits use the
override. Both values are typed, persisted, returned through the run API, and
stated in the paid-run confirmation before dispatch. The desktop default is
Medium production with High independent audit. This split was narrowed after
High repeatedly returned empty or invalid structured mechanism replacements
while Medium produced typed candidates.

- [x] A no-override run preserves the prior one-policy behavior.
- [x] Focus help explains the override and the confirmation states both
      effective efforts before dispatch.
- [x] Fresh 1440 x 900 Chromium exercised the earlier setup, focus help, confirmation,
      cancellation, and direct root refresh without console or request errors.
- [x] Historical governed Veldoran run `run_20260804_015824_98a9` recorded 65 Medium calls
      and exactly three High calls: two mechanism-producer invocations and one
      mechanism-audit invocation. Observed cost was `$0.131907675`.
- [x] The mechanism audit accepted after one audit and one conservative
      correction. Synthesis completed, but terminal review rejected unsupported
      synthesized claims, so the run remains `observed_unaccepted` with no
      published result or report. The reviewer was not rerolled.
- [x] Focused phase-routing tests now prove the current policy enters High for
      audit, returns to Medium for a material DAG replacement, and re-enters
      High for re-audit. The full deterministic gate passes 776 tests with 3
      skips.
- [x] Fresh 1440 x 900 Chromium exercised the current audit-only label, visible
      focus tooltip, persisted run setup, explicit Medium-producer/High-audit
      preflight, cancel path, and direct root refresh against candidate commit
      `a50933a`. It dispatched zero stage requests and recorded no console or
      network errors.
- [x] Governed successor `run_20260804_154959_a970` exercised the narrowed
      policy end to end through synthesis: initial and replacement mechanism
      producers used Medium and every independent mechanism audit used High.
      The first bounded replacement cleared the material omission and passed
      re-audit. A later terminal replacement retained one forbidden edge
      qualification, so publication remained blocked for semantic rather than
      routing or structured-output reasons.

## Stakeholder Correction - One Bounded Terminal Repair

The workbench now offers one typed terminal repair after a blocked central
review. It converts every rejected claim into an explicit directive, freezes
all upstream analytical artifacts, permits one mechanism replacement, requires
an independent mechanism audit, regenerates synthesis, and reruns exhaustive
central review. `result.json` and `report.html` remain impossible until that
final review accepts every claim. The UI exposes the `0` or `1` replacement
limit, explains the frozen-upstream boundary, and states the effective
Medium/High policy before dispatch.

- [x] Deterministic positive and negative orchestration tests cover the typed
      repair plan, immutable upstream boundary, one-attempt limit, phase effort
      sequence, checkpoint persistence, accepted publication path, and blocked
      no-publication path.
- [x] Governed Veldoran run `run_20260804_015824_98a9` converted 16 rejected
      claims into 16 directives. Medium produced the only terminal candidate;
      High independently accepted its mechanism audit on the third technical
      response; Medium regenerated synthesis and completed the final review.
- [x] Final review reduced the failure set from 16 to 6 but remained blocked:
      five unresolved/absence claims exceeded the accepted evidence and one
      verdict sentence asserted two unsupported gates. No result or report was
      published.
- [x] A resume probe returned the same terminal block in under one second with
      the run's LLM-call count unchanged at 115, proving that the persisted
      candidate and review cannot be silently rerolled.
- [x] Full gate passes 773 tests with 3 skips, MyPy across 52 files, 14/14
      LLM-interface compliance, Markdown links, and generated-agent sync.
- [ ] Successful terminal-repair publication remains uncertified; this live
      run establishes safe bounded failure and partial semantic improvement,
      not a successful repair capability.

## Stakeholder Correction - Reviewer Diagnosis Is Not Final Prose

The first bounded repair mislabeled reviewer reasoning such as “the evidence
does not establish X” as an accepted proposition. That let a producer and its
mechanism auditor preserve a paraphrased absence claim that the final reviewer
then rejected. Typed-plan rendering now treats reviewer reasoning as
instruction-only scope guidance. The producer must delete the forbidden claim,
not copy the diagnosis or replace it with a new claim about what the corpus
lacks. Terminal synthesis also translates eligibility instructions into exact
retained artifact facts and does not expose hidden “gate” abstractions.

- [x] Legacy single-constraint audit wording and its frozen hash remain
      unchanged; the corrected semantics apply only to typed terminal plans.
- [x] Focused tests cover instruction-only rendering, deletion semantics,
      mechanism absence-language guidance, and the prohibition on final-prose
      gate names. Full gate passes 774 tests with 3 skips, MyPy across 52 files,
      14/14 LLM-interface compliance, Markdown links, and generated-agent sync.
- [x] Fresh governed run `run_20260804_044514_334e` completed the full lineage
      and one bounded repair under Medium base / High mechanism-audit policy.
      Its initial review rejected 10 claims; final review rejected 4. All three
      mechanism-target failures and the hidden-gate phrase were eliminated.
- [x] The remaining four claims are synthesis-owned: one comparative absence,
      one unsupported stage count, one inferred lack of an operational account,
      and one causal overstatement. No `result.json` or `report.html` exists.
- [x] The run retained 118 calls at `$0.206780175`; a one-second resume retained
      the same call count and terminal block.
- [ ] Successful terminal-repair publication remains uncertified. Do not spend
      another prompt-only rerun on this candidate; a successor must add a
      deterministic synthesis-prose boundary or redesign the retained final
      prose contract.

## Stakeholder Correction - Concise Evidence-Bound Synthesis

The four remaining Veldoran failures exposed a conflict inside the final
synthesis contract: strict entailment rules were paired with mandatory prose
length, comparative superlatives, surprise language, absence discussion, and a
causal ending. Prompt v1.7 removes those incentives and makes prose depth
conditional on exact typed artifacts. The JSON shape is unchanged, while its
field descriptions no longer reintroduce hidden paragraph quotas or advocacy
language.

- [x] Comparative analysis may state indeterminacy once when the diagnostic
      matrix contains no realized discriminator; it may not nominate a closest
      or strongest item to fill space.
- [x] Narrative stage counts, weighting effects, absences, counterarguments,
      and causal links are conditional on their exact source artifact and typed
      status.
- [x] Limitations and further tests may not infer missing evidence beyond typed
      absence, source-scope, sensitivity, prediction, and unresolved-link
      records.
- [x] Focused regression checks cover the removed prose minimums and the exact
      absence, superlative, indeterminacy, and edge-status boundaries.
- [x] Full deterministic gate passes 776 tests with 3 skips, MyPy across 52
      files, 14/14 LLM-interface compliance, Markdown links, and generated-agent
      synchronization.
- [x] Governed run `run_20260804_151638_e407` exercised the candidate revision
      through extraction, partitioning, testing, absence, updating, initial
      mechanism production, and initial independent mechanism audit. The audit
      required one material stage repair.
- [ ] Luna returned empty native structured content on all four bounded DAG
      replacement attempts, so the run failed before synthesis after 10
      recorded logical calls costing `$0.028376285`. No result or report was
      published.
- [x] Successor `run_20260804_154959_a970` reached synthesis with the approved
      Medium-producer/High-audit split. Its compact narrative omitted the prior
      unsupported stage count, rhetorical superlative, and causal ending.
      Exhaustive review still rejected 10 of 71 atomic claims: six mechanism
      claims and four synthesis claims. Terminal mechanism replacement met nine
      of ten constraints, but its audit rejected one retained uncited edge
      qualification before repaired synthesis. The 58 logical calls, four
      retries, and `$0.11003253` produced no result or report. Successful
      publication and held-out generalization remain uncertified.
- [x] Candidate `0dcbacd` adds audit-authored replacement reasoning for an
      unsupported edge without requiring a status change. The full gate passes
      779 tests with 3 skips, and the historical accepted-result positive
      control remains 100/100 and 15/15.
- [x] Development run `run_20260804_164644_3b49` published after all 58 central
      claims passed; its audit is 100/100 and 15/15. Pre-registered held-out run
      `run_20260804_170226_57d9` failed before synthesis when its one allowed
      mechanism replacement and validation repair each duplicated an evidence
      ID. It published no result or report, so the unchanged evaluation gate
      blocks merge. A fresh execution-based verifier signed off that bounded
      no-merge decision; it does not support a broader quality or
      generalization claim.
- [x] Candidate `7add0bf` deterministically removes only repeated IDs within one
      mechanism reference list, preserves first-seen order, and records raw and
      normalized candidates. The full gate passes 780 tests with 3 skips.
      Fresh Chinese Revolution run `run_20260804_173016_4762` did not reach the
      repaired boundary: its 214-item Pass 3 lineage exhausted two repairs while
      reintroducing evidence excluded by full-corpus exposure. It failed before
      update or publication, so the separately pre-registered gate still blocks
      merge. A fresh execution-based verifier reproduced the three invalid
      lineage attempts and signed off the bounded no-merge decision.
- [x] Candidate `7807388` applies evidence exclusions before dependence
      source/hierarchy validation; the full gate passes 781 tests with 3 skips,
      and all three saved Chinese lineage responses replay successfully. Final
      Haitian run `run_20260804_180031_ce65` live-verified the repair on 233
      excluded items and passed mechanism replacement validation, but its High
      re-audit found two new material unsupported stage statements. It published
      no result or report. The frozen successor stop rule and this plan's
      two-increment stop condition now require roadmap reassessment. A fresh
      execution-based verifier reproduced both the deterministic exclusion gain
      and semantic publication block and signed off this stop decision.

## Stop Conditions

Stop and return to the roadmap if:

- Plan 020's accepted target changes;
- serving or agenda construction requires manual semantic artifact repair;
- the accepted result hash or original-report provenance does not match the
  frozen Plan 020 lineage;
- UI and API point at different artifact lineages;
- agenda targets cannot be tied to unresolved inference;
- satisfying the workflow requires source acquisition, multi-case machinery,
  deployment, or broad workbench redesign;
- two implementation increments pass locally without advancing the integrated
  scenario.

## Completion Claim

Completion licenses: a researcher can inspect the accepted corpus-bounded
Brumaire report and derive its evidence-development agenda through one governed
desktop workflow, and the artifact is ready for Milestone A stakeholder review
under S1-S12. It does not itself license a fresh replay, mobile readiness,
SOTA+, historical truth, autonomous retrieval, or generalization beyond the
corpus.
