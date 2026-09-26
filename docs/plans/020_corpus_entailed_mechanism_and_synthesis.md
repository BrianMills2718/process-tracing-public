---
doc_role: active_authority
authority: scoped
status: complete
created: 2026-07-24
updated: 2026-07-29
---

# Plan 020 - Corpus-Entailed Mechanism And Synthesis

**Status:** Complete
**Type:** bounded methodology remediation  
**Profile:** PoC with LLM and runtime-state overlays  
**Priority:** Critical  
**Blocked By:** None; frozen Plan 017 upstream artifacts and retained Plan 025 candidate exist  
**Blocks:** Plan 017 completion and the current-version canonical demo

## Outcome

Given the frozen accepted extraction, hypothesis, testing, discriminator, and
Bayesian artifacts from the full Council replay, produce one terminally accepted
temporal mechanism and synthesis in which every historical characterization is
entailed by the supplied corpus, causal status respects source dependence and
standpoint, and numerical interpretation states likelihood direction and both
sensitivity results correctly.

Target artifacts:

- `mechanism_trace.json`
- `mechanism_audit_resolution.json`
- corrected `result.json`
- corrected `report.html`
- exact live traces for replacement, terminal audit, and synthesis

## 2026-07-25 Adversarial Reset

The Plan 025 terminal candidate is not accepted. Its independent audit returned
`accepted`, but direct artifact review found three decision-invalidating gaps:

1. stage `s2` is typed `unresolved` while its description asserts the reported
   concertation itself is observed;
2. a distinct directly observed event omitted from the mechanism was treated as
   advisory rather than material; and
3. the exact terminal repair constraint reached the producer but not the
   independent audit, so the audit could not certify the constraint it was
   assumed to enforce.

The later trace named `plan027-stage-s1-zero-retry-20260725T224500Z` is not an
evaluation of that candidate. Its provenance binds the older Plan 017 result
digest, it ended without a judgment, and it establishes only the bounded
timeout path.

This plan therefore remains the sole outcome-owning packet. Plans 022, 024, and
025 are completed bounded attempts with non-accepted outcomes; Plan 026's
retry-control recovery implementation is now canonical, while its terminal
outcome remains open. At plan adoption, no
provider call was authorized until the following deterministic correction and
its negative controls passed; later user-authorized calls are recorded below:

```mermaid
flowchart LR
    B[Frozen result + exact repair constraint] --> P[Mechanism producer]
    P --> M[Persist candidate + input manifest]
    B --> A[Independent audit context]
    M --> A
    A -->|material omission or unsatisfied constraint| X[Retained blocked result]
    A -->|accepted| S[Persist synthesis + predecessor hashes]
    S --> C[Central claim review on same lineage]
    C -->|accepted| R[Publishable result/report]
    C -->|blocked| X
```

Required next slices:

1. Add a retained-candidate regression that reproduces the false acceptance;
   make directly observed omissions material and pass the exact repair
   constraint into the independent audit.
2. Prove that the mechanism, audit, synthesis, and central review used for
   promotion share the same input and predecessor hashes. Do not build a new
   general resumability subsystem for this demo.
3. Run focused and full deterministic checks, then one real non-mocked replay
   over the exact frozen terminal input. Manually inspect every accepted span
   and the rendered report before Plan 023 can activate.

This plan owns three of the four mandatory Milestone A controls:

- **D1 - Reproduced semantic rejection:** the exact Plan 025 failure is a
  negative control and cannot return `accepted`.
- **D2 - Constraint-complete independent audit:** producer and critic receive
  the same binding repair constraint; directly observed omissions are material.
- **D3 - Exact artifact lineage:** promoted terminal artifacts share the same
  frozen input and predecessor hashes.

Plan 023 owns **D4 - Integrated human inspection**. The broader X1-X10 controls
remain required for next-version Milestone B, not for Plan 020 completion.

## Gap

The current pipeline can produce a structurally complete terminal artifact that
still imports unsupported historical characterizations or misstates its own
deterministic numerical results. The target state is a terminal mechanism and
synthesis whose propositions are entailed by the frozen accepted corpus,
calibrated to source dependence and standpoint, and independently accepted
under the existing bounded repair policy.

### Reproduced Trigger

Manual review of
`plan017-council-final-bound-20260724T082141Z` found defects that the automated
100-point conditional score missed:

- unsupported “bayonet point,” “compliant,” and “rump” language;
- a reversed explanation of how down-weighting affected `h3`;
- local LR rank stability reported without the unstable prior sensitivity;
- “improvisation versus hijacking,” an unresolved interpretation, represented
  as an observed stage;
- motive and threat-to-force links accepted too confidently from one interested
  official transmission chain.

Subsequent live critics required a neutral post-clearance
reconvening/legalization stage and a separate provisional-Consulate outcome.
One replacement correctly split them but reintroduced loaded labels and failed
the exact cumulative constraint. The bounded gate blocked as designed.

## Research

Planning reviewed the exact full Council result and `llm_client` trace
`plan017-council-final-bound-20260724T082141Z`, the retained failed repair
artifacts, `pt/pass_mechanism.py`, `pt/pass_mechanism_audit.py`,
`pt/pass_synthesize.py`, their three prompt contracts, the relevant Pydantic
schemas, focused mechanism/methodology tests, Plans 012-017, and concern rows
C-034, C-043, C-049, and C-051. The selected design preserves the accepted
upstream state and repairs only the reproduced terminal semantic boundary.

## Files Affected

- `pt/pass_mechanism.py`
- `pt/pass_mechanism_audit.py`
- `pt/prompts/pass_mechanism_trace.yaml`
- `pt/prompts/pass_mechanism_audit.yaml`
- `pt/prompts/pass4_synthesize.yaml`
- `tests/test_mechanism_trace.py`
- `tests/test_mechanism_audit.py`
- `tests/test_methodology_integrity.py`
- `docs/CURRENT_STATUS.md`
- `evidence/current/`

## Non-Goals

- Do not change source text, evidence inventory, hypotheses, likelihoods,
  dependence groups, priors, or posterior values.
- Do not add sources or claim historical truth.
- Do not increase the one-replacement budget to manufacture convergence.
- Do not compare multiple unfinished model variants.
- Do not turn source genre or source-scope metadata into evidence.
- Do not build a universal claim-provenance subsystem, pseudonymization layer,
  or blinded evaluation harness before the bounded prompt/critic replay shows
  they are needed.

## Repair Strategy And Deferred Hardening

This plan tests the smallest credible explanation for the reproduced defect:
the producer and existing independent critic need a stricter corpus-entailment
contract. The frozen Council replay is the controlled probe because its source,
evidence, hypotheses, and numerical state do not change.

**Implement now:**

1. Strengthen producer, critic, and synthesis prompts: no factual detail,
   motive, institutional characterization, or coercive tactic may exceed the
   supplied corpus.
2. Require exact source-span citations for central mechanism stages, causal
   edges, and substantive narrative claims, not every sentence.
3. Have the existing critic classify those central claims as `entailed`,
   `overstated`, or `unsupported`; the final synthesis may retain only accepted
   claims or explicitly weaken a rejected one.
4. Render deterministic sensitivity facts separately and prohibit prose that
   reverses the effect of relevance discounting or conflates LR and prior
   sensitivity.

**Consider later, only if this controlled replay still fails or a validation
decision requires it:** a universal proposition ledger, source-only/blinded
critic mode with opaque IDs or pseudonymized entities, and broader planted
source-leakage evaluation. These are useful possible hardening features, not
assumed root-cause fixes or Plan 020 acceptance requirements.

## Target Traceability

| Target behavior | Required source/state | Owner | Contract | Acceptance |
|---|---|---|---|---|
| Only observed propositions become stages | Frozen evidence descriptions and exact quotes | mechanism producer + critic | `MechanismStage` | Every central stage cites evidence that directly entails its proposition. |
| Causal status respects standpoint | Source IDs, groups, genres, quotes | mechanism critic | `MechanismEdgeJudgment` | One-chain justificatory attribution is contested unless an operational trace produces the next stage. |
| Repair preserves accepted content | Initial candidate and hash-bound critique | deterministic repair ledger | `MechanismRepairConstraint` | Every exact constraint has one typed terminal judgment and required IDs remain on satisfying objects. |
| Synthesis adds no historical particulars | Accepted final DAG, evidence, testing, Bayesian result | synthesizer + existing critic | `SynthesisResult` | Central substantive claims cite accepted spans; manual review finds no imported weapon, tactic, actor disposition, or loaded institutional label. |
| Numerical interpretation is directional | Likelihood vectors, LR sensitivity, prior sensitivity | synthesizer + deterministic calibration | `BayesianResult`, `SynthesisResult` | Text agrees with LR signs and separately states both sensitivity results. |

## Boundaries

```mermaid
flowchart LR
    F[Frozen accepted upstream artifacts] --> P[Mechanism producer]
    P --> C[Independent mechanism critic]
    C -->|material finding| L[Hash-bound repair ledger]
    L --> P2[One complete replacement]
    P2 --> C2[Terminal independent audit]
    C2 -->|accepted + deterministic weakenings| D[Final mechanism DAG]
    C2 -->|material or unsatisfied| STOP[Fail loud]
    D --> S[Synthesis]
    F --> S
    S --> R[Corrected result + report]
```

| Boundary | Owns | Does not own |
|---|---|---|
| Frozen upstream artifact boundary | Exact evidence, rivals, testing, updates | New semantic selection or source acquisition |
| Mechanism producer | Candidate stages and edges under explicit constraints | Certifying its own candidate |
| Mechanism critic | Complete semantic judgments and constraint satisfaction | Replacing the graph or strengthening an edge |
| Deterministic applier | Validation, allowed weakenings, hash/ID coverage | Semantic reinterpretation |
| Synthesizer | Corpus-conditional explanation of accepted artifacts | New historical facts or changed numerical state |

## Domain Model And Rules

```mermaid
classDiagram
    class Evidence {
      id
      source_quote
      source_id
      source_group
      source_genre
    }
    class MechanismStage {
      status
      evidence_ids
      prediction_ids
    }
    class MechanismEdge {
      status
      evidence_ids
      missing_test
    }
    class MechanismCritique {
      stage_judgments
      edge_judgments
      constraint_judgments
    }
    class MechanismRepairConstraint {
      basis_sha256
      required_action
      evidence_ids
      prediction_ids
    }
    class SynthesisResult {
      verdicts
      analytical_narrative
      rank_stability
    }
    Evidence --> MechanismStage
    Evidence --> MechanismEdge
    MechanismCritique --> MechanismRepairConstraint
    MechanismRepairConstraint --> MechanismStage
    MechanismRepairConstraint --> MechanismEdge
    MechanismStage --> SynthesisResult
    MechanismEdge --> SynthesisResult
```

Rules:

1. An unresolved interpretation is an edge question or missing test, not a
   stage, unless evidence directly observes the proposition.
2. Repeated excerpts from one source group are one transmission chain, not
   independent causal corroboration.
3. Participant or official retrospective motive language normally licenses a
   contested interpretation, not supported causation.
4. Loaded labels and more-specific coercive tactics are forbidden unless
   supplied evidence entails them.
5. Replacement attempts must satisfy the complete cumulative ledger while
   preserving accepted observed propositions.
6. An unsatisfied constraint remains material; one-replacement exhaustion
   blocks synthesis.
7. LR perturbation rank stability and prior sensitivity are separate results.
8. The critic assesses central source-grounded claims, not every stylistic
   sentence; a rejected claim is removed or weakened to its supported level.

## Runtime Sequence

```mermaid
sequenceDiagram
    participant A as Frozen artifact loader
    participant P as Mechanism producer
    participant C as Mechanism critic
    participant D as Deterministic validator/applier
    participant S as Synthesizer
    A->>D: validate accepted upstream hashes and IDs
    D->>C: original candidate + exact evidence/source context
    C-->>D: hash-bound material findings
    D->>P: complete cumulative repair ledger
    P-->>D: complete replacement DAG
    D->>C: replacement + same ledger
    C-->>D: complete terminal judgments
    alt accepted
        D->>S: accepted final DAG + frozen upstream artifacts
        S-->>D: typed synthesis
        D-->>A: corrected result/report
    else material or unsatisfied
        D-->>A: retained blocked resolution and loud failure
    end
```

## Implementation State

Implemented during the reproduced failure investigation:

- mechanism producer and critic receive `source_group` and `source_genre`;
- producer and critic prompts distinguish source dependence and standpoint;
- both prompts require corpus-entailed historical/institutional language;
- synthesis prompt requires factual entailment, LR direction checks, and
  separate LR/prior sensitivity reporting;
- focused deterministic prompt/contract tests pass.

Observed in the bounded replay:

1. The retained valid initial critique was reused; no upstream extraction,
   hypotheses, evidence, or numerical update changed.
2. One historical live replacement, terminal audit, and synthesis ran under
   `codex/gpt-5.4`; its former acceptance is not current evidence for the
   governed DeepSeek candidate or completion.
3. The final mechanism distinguishes observed stages, contested causal links,
   and observed sequence; the final synthesis corrects the reproduced LR and
   prior-sensitivity prose.
4. The report no longer presents the unreviewed extraction summary after a
   reviewed mechanism exists.

Still required:

1. Run the implemented atomic central-claim review to complete every
   deterministic target using bounded DeepSeek batches. The earlier broad
   six-claim DeepSeek result is retained as an invalid-granularity probe.
2. Manually inspect every central claim against its quoted span and source
   standpoint, including frozen rival-prediction wording that is not a final
   finding.
3. Browser-review the accepted report/DAG and run the integrated suite before
   deciding whether the artifact is demo baseline quality.

### Later Central-Review Observation

The subsequent exact-ID central-review probe accepted `stage_s1`, then validly
blocked one `stage_s2` atomic claim: the frozen corpus supports a reported
advance-concerted constitutional movement but does not directly support the
claim that the scope of prior civilian agreement is unclear. This is a terminal
finding against the current mechanism wording, not a basis to add or substitute
evidence. The later bounded Plans 021-026 retained their own results. The
2026-07-25 adversarial reset returns ownership here: Plan 020 now requires
deterministic closure of the semantic acceptance and lineage gaps before
authorizing one new bounded replay.

### 2026-07-29 Constraint-Closure Slice

D1 and D2 now pass deterministic verification. The retained Plan 025 critique
cannot parse with a directly observed omission marked advisory. The frozen
terminal constraint is an attempt-zero, hash-bound audit constraint propagated
to the producer, every critic attempt, replacement context, and final lineage
reconstruction. Terminal producer and critic contracts allow only `observed`
stages; uncertainty remains on edges, missing tests, or the unresolved summary.

One bounded live DeepSeek replay ran as
`plan020-terminal-audit-20260729T154900Z` under durable observed run
`run_18ffb0d4b46445f89942bef360432c25`. The exact constraint reached the critic,
but the candidate retained an `unresolved` stage whose prose asserted several
events as observed, and the critic accepted it while recommending an unapplied
factual edit. The exact mechanism and audit responses are retained as negative
fixtures and now fail the strengthened terminal gate.

The run also exposed one local reconstruction bug: the external audit context
was omitted from the final deterministic critique application. That propagation
is fixed and covered. The run remains `observed_unaccepted`; it produced no
synthesis, central review, result, or report. D3 and Plan 020 completion remain
open. Full evidence is in
`evidence/current/plan020_terminal_audit_constraint_evidence.md`.

The first post-merge replacement execution,
`plan020-terminal-rerun-20260729T172227Z`, failed before producing a mechanism
artifact because the provider-facing schema required eight characters for an
edge relationship. DeepSeek returned `led to` and `enabled`, both concise but
semantically meaningful, in one normal provider response after 135.74 seconds.
The arbitrary minimum is replaced by a non-empty-text contract in both the
response and durable schemas. This is a local parser correction, not a weakened
causal gate: evidence, status, reasoning, missing-test, DAG, and critic controls
are unchanged. That correction authorized the replacement described below.

### 2026-07-29 Authorized Replacement Disposition

The permitted replacement ran as
`plan020-terminal-rerun-v2-20260729T173008Z` from merged commit `ee634aa` under
durable run `run_f7f9c134373c4f3b9bc72ac522837dcd`. It used the exact frozen
result digest `ad49ca02...08e6`, exact constraint digest `69b0397b...aa3`,
DeepSeek V4 Flash/high, a `$0.30` hard budget, and a 900-second requested
timeout. The provider completed the mechanism and audit calls; there was no
transport or provider failure.

The candidate retained only observed stages and the accepted attributed
concertation proposition. It nevertheless left edge `e1` as
`contested_causal_link` with no missing test. The critic correctly recommended
`unresolved_link` and supplied a concrete missing test, but judged the external
constraint against the raw candidate rather than the candidate after that
permitted deterministic weakening. The exact constraint therefore remained
`unsatisfied`, and the zero-repair terminal gate stopped before synthesis.

Two deterministic corrections now follow from the retained trace:

1. The critic judges `enforce_terminal_constraint` after its own permitted edge
   weakenings and missing-test additions. It may mark the constraint satisfied
   only when those typed corrections are sufficient; any required graph or
   prose rewrite remains unsatisfied.
2. Stage recommendations require nonblank text rather than eight characters.
   This avoids repair calls for concise commands such as `keep` or `accepted`
   without weakening any evidentiary or causal invariant.

Focused tests pass 64/64 and the full gate passes 714 tests with 3 skips, MyPy,
14/14 LLM-interface checks, Markdown links, and AGENTS synchronization. The live
result remains `observed_unaccepted`, the one-replacement budget is exhausted,
and this plan authorizes no further paid replay.

### 2026-07-29 User-Authorized Revalidation

The user subsequently authorized one exact revalidation of the corrected
critic/applier contract. The frozen result and terminal-constraint digests were
verified unchanged before dispatch.

Trace `plan020-terminal-revalidation-20260729T181449Z` was externally
interrupted 30 seconds after provider dispatch. Durable lifecycle classifies the
dead process as `interrupted_or_abandoned`; no provider response, parse,
validation, or candidate artifact exists. A detached replacement never started
and has no lifecycle row.

The managed infrastructure replacement ran as
`plan020-terminal-revalidation-v3-20260729T190625Z`, observed run
`run_d2ac81598722437c8fc0848881a230d9`. OpenRouter selected Morph for DeepSeek
V4 Flash. Morph returned HTTP 502 after 85.7 seconds with the explicit message
`Engine was shut down during generation` and `finish_reason=error`. LiteLLM
could not normalize that finish reason and raised `APIConnectionError`. The
outer run terminalized as `failed_after_call_start` with one linked failed call.

This is `runtime_blocked`, not an analytical rejection. The partial response is
not a valid mechanism candidate and cannot be parsed or promoted. Process
Tracing currently has no governed way to exclude Morph or select another
DeepSeek endpoint. No additional retry or model switch is authorized by this
observation.

### 2026-07-30 Alternate-Model Revalidation

The user authorized Luna medium and, if route behavior remained blocking, a
different model. Fresh typed probes found no compatible structured endpoint for
Luna medium or Sol medium under the pinned client's native-schema declaration;
direct Terra failed with OpenAI `insufficient_quota`. OpenRouter Terra medium
completed its typed probe.

Terra trace `plan020-terra-medium-revalidation-20260729T222633Z` produced a
valid mechanism and independent audit. The audit satisfied the exact terminal
constraint but required a material split between Orangery reconvening/referral
and later commission report/article-by-article adoption. It also weakened two
candidate causal links to observed sequence. This is `observed_unaccepted`, not
a route failure.

A repair-enabled replay,
`plan020-terra-medium-repair-enabled-20260729T235130Z`, completed the initial
mechanism, initial audit, and replacement mechanism. The repaired audit then
lost transport after one provider dispatch. Although two retries were
configured, the shared client classified the disconnect as terminal `APIError`
and made no retry dispatch. Recovery commit `56c3ccc` propagates explicit
retry/repair budgets and checkpoints each successful intermediate attempt; it
was subsequently merged through PR #17 at canonical commit `4ee2fa9`. No
result/report lineage has yet passed the live completion gate.

## Required Tests

| Test | Verifies |
|---|---|
| producer prompt contract | Source group/genre and entailment rules reach replacement |
| critic prompt contract | Same source chain and loaded labels cannot silently support causation |
| synthesis prompt contract | Entailment, LR direction, and dual sensitivity are explicit |
| central-claim negative controls | Plausible but absent details such as a weapon, compliant body, or loaded institutional label are rejected or weakened |
| existing mechanism corruption tests | Unknown IDs, missing constraints, strengthening, and ungrounded material findings fail |
| live bounded E2E | Real replacement → terminal audit → synthesis produces accepted artifacts or fails loud |
| manual trace review | Every relevant stage input/output and central claim is inspected |
| browser review | Accepted DAG and narrative render without hidden or disconnected causal content |

## Acceptance Criteria

- [x] Producer and critic receive source ID/group/genre metadata.
- [x] Producer, critic, and synthesis prompts state the new entailment rules.
- [x] Focused deterministic tests pass.
- [x] One real governed replacement satisfies every repair constraint, with
  the exact constraint independently audited.
- [x] Terminal critic has no material finding, advisory observed omission, or
  unsatisfied constraint.
- [x] Final DAG contains only evidence-observed stages and calibrated edges.
- [x] Synthesis corrects the reproduced unsupported particulars and separately
  reports LR rank stability and prior sensitivity.
- [x] Atomic central-claim target/compiler contract exists with exact-coverage,
  duplicate, and evidence-cap controls.
- [x] Every atomic target has a completed source-span/entailment disposition.
- [x] Manual repair inspection passes for the final rejected-to-accepted delta.
- [x] Corrected result/report deterministic audit passes; integrated browser
  review remains D4 under Plan 023.
- [x] Full `make check` passes before closeout.

## 2026-07-31 Accepted Closeout

OpenRouter Luna observed run `run_a10b8d3f94df4b838a6128f806683b4c`
completed the frozen terminal chain without changing upstream inference. The
independent mechanism audit accepted the exact final hash, and the terminal
review accepted all 158 atomic claims. The accepted artifacts are under
`~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/`;
`result.json` has SHA-256
`5fe6fbdd78bf4f9b24b4aba7e9f69295f6210ac6d04e270feab2c048d8835459`.
The deterministic audit reports 100/100 automated analysis readiness, 15/15
methodology coverage, and 100/100 report-surface safety. Its 82/100 broader
claim-scope score is an explicit source-packet cap, not a terminal defect.
The focused terminal suite passes 102 tests. Canonical reconciliation on
2026-08-03 ran the literal full gate with the declared external package path:
769 tests passed with 3 skips, MyPy passed across 52 source files, and the
LLM-interface, link, and generated-agent checks passed. The exact frozen result
and report also passed 100/100 automated analysis readiness, 15/15 methodology
coverage, and 100/100 report-surface safety under the reconciled validator.

## Stop Conditions

1. Stop after one replacement if any material finding or exact constraint
   remains unsatisfied.
2. Stop if a fix would change frozen upstream evidence or numerical state.
3. If the bounded replay still produces loaded labels after the strengthened
   prompt and scoped critic, preserve the failure and decide whether the
   deferred hardening features are warranted; do not silently expand this plan.
4. Preserve failed artifacts and traces as negative evidence.

## Claim On Completion

Completion licenses only this claim: the corrected pipeline can produce and
independently accept a corpus-entailed mechanism and synthesis over the frozen
Council artifacts under the declared one-replacement policy, with each central
final claim bound to a quoted source span and an entailment disposition. It does
not license historical truth, general PhD-level performance, or multi-source
adequacy.
