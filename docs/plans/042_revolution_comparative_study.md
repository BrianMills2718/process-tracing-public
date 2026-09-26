# Plan #042: Bounded Revolution Comparative Study

**Status:** Complete — source-limited comparison accepted and technically verified
**Type:** implementation  
**Priority:** Critical  
**Blocked By:** None; Plan 041 is complete  
**Blocks:** no current implementation work; stakeholder professor observation
and any later eligibility-gated mixed-method revolution-study handoff remain separate

---

## Outcome

Turn the immutable Romanian Revolution and 8888 Uprising `CaseTrace` artifacts
into one professor-reviewable `ComparativeStudy`. The comparison must say which
concepts, observations, and temporal relationships are genuinely comparable,
which are only partially comparable, and which cannot be compared given the
case definitions and asymmetric records. It may identify bounded similarities,
differences, configurations, sequences, and discriminating evidence needs; it
must be able to withhold any stronger causal conclusion.

The actor is a causal researcher. The recurring job is structured, transparent
comparison after within-case inference—not averaging case scores or coding a
Wikipedia table. The canonical result is one read-only study view in the
existing workbench that moves from the research question to both immutable
traces, a typed comparison, the strongest remaining evidence target, and exact
reproducibility custody.

## Design Mode And Authority

- Request mode: contributor-authorized roadmap reconciliation and successor
  design after Plan 041 completion.
- Design depth: Standard; this is a high-fan-out methodological contract later
  consumed by the workbench and potentially by mixed-method tools.
- Execution profile: pilot.
- Overlays: methodology, LLM, runtime state, and UI.
- Landscape disposition: `extend`. Consume `CaseTrace` and the accepted study
  seams in `pt/schemas_study.py`; do not create a parallel comparison pipeline
  or reuse the legacy normalized multi-document route.
- Authority: `docs/INITIATIVE_ROADMAP.md` selects the multi-case MVP;
  `docs/WHITEPAPER_optimal_automated_process_tracing.md` and
  `docs/SOTA_PLUS_TARGET_ARCHITECTURE.md` govern the methodological boundary;
  this plan owns only the first two-case comparative artifact.

## Immutable Inputs

| Input | Identity |
|---|---|
| Selected case set | SHA-256 `7ce411a4cb647d26308c56a3c096f535df52c018e1bdcd97420fada90bcccd10` |
| Source-packet manifest | SHA-256 `739876771bca32004348942ed384cfe1af3b87fdde7add50a986450748069d77` |
| Romania CaseTrace | semantic SHA-256 `fdc35f5b28c854b7ad72bb4c54fe78f2ce379460b51490a27892be30564127db` |
| Myanmar CaseTrace | semantic SHA-256 `09df4e3c9fb30deb8d5b815125e4259de34f41845f99b544c07d1f258a161239` |
| Shared pre-evidence design | Exact accepted Plan 041 Slice C design reference and hash in its manifest |

Input drift fails before semantic dispatch. Plan 042 never mutates an accepted
case trace, source assessment, passage, case boundary, or provisional outcome.

## Research Boundary

Process tracing remains within-case. Plan 042 compares the products of two
within-case inquiries under one explicit theory-relative design:

```text
immutable CaseTrace[]
  -> case-local construct/timing/source views
  -> typed harmonization judgments
  -> configuration and sequence comparison
  -> bounded comparative claims + non-claims
  -> unresolved discriminator ranked for possible acquisition
```

This is analogous to structured, focused comparison and comparative
theory-building. Statistical language such as “confounder” is not silently
substituted for qualitative causal structure. Alternative explanations remain
typed as compatible, complementary, conjunctural, sequential, nested,
equifinal, or mutually exclusive. A common event label is not automatically a
common measurement, and a common source genre is not automatically independent
corroboration.

## Domain Contracts

The smallest durable contract adds these typed objects to the existing study
schema owner:

| Object | Required content |
|---|---|
| `ComparativeStudyDesign` | Input hashes, comparison question, unit and temporal-boundary compatibility, selected constructs, permitted claim types, and explicit non-claims |
| `ConstructHarmonization` | Case-local definitions and evidence references; disposition `equivalent`, `partially_comparable`, or `not_comparable`; rationale; retained differences; allowed comparative use |
| `ComparativeObservation` | Named construct or sequence, case-local values/statuses, source-opportunity difference, relationship to rivals, and exact step-down references |
| `ConfigurationComparison` | Case-local component configuration and order, similarities/differences, necessary/sufficient-language prohibition unless separately established, and alternative interpretations |
| `ComparativeClaim` | Claim text, claim kind, supporting and limiting observations, scope, confidence expressed qualitatively, and exact case-trace/evidence references |
| `ComparativeEvidenceTarget` | One unresolved implication or edge, expected inferential value, required producer/source role, case applicability, and decision it could change |
| `ComparativeStudyAudit` | Exhaustive coverage of harmonizations, observations, and claims; false-equivalence and source-asymmetry checks; conservative correction lineage |
| `ComparativeStudy` | Immutable inputs, accepted design, harmonizations, comparison, claims/non-claims, source asymmetry, evidence target, audit, execution receipt, lifecycle, and hashes |

### Rules

1. Every cross-case row steps down to both case-local definitions and evidence;
   no opaque aggregate owns a claim.
2. `not_comparable` is a successful disposition, not a missing field.
3. `partially_comparable` records the retained difference and limits the exact
   operations and prose allowed.
4. Source-count or support-score equality cannot establish measurement
   equivalence, independence, or causal similarity.
5. Within-case appraisals are never averaged, summed, or normalized across
   cases. Numerical cross-case inference is absent from this two-case plan.
6. Sequence comparison retains relative timing uncertainty and case-local
   temporal boundaries. It cannot manufacture a common clock.
7. A comparative claim may describe observed configuration/sequence contrasts
   and theory implications at the accepted corpus boundary. It cannot assert a
   population effect, necessity, sufficiency, representativeness, or historical
   truth.
8. Source asymmetry travels into every affected observation and claim. Missing
   producer perspectives remain limits, not negative evidence.
9. The terminal audit may retain, remove, or weaken a proposal. It cannot add
   evidence, upgrade comparability, strengthen causal language, or mutate a
   case trace.
10. If no defensible causal contrast survives, the accepted output says so and
    retains the useful harmonization map and evidence target.

## First Authentic Vertical

Compare only the shared coercive-command pathway already central to both
traces: mobilization and coercive response; command cohesion, non-fire,
withdrawal, refusal, defection, or rupture; and the relationship of those
events to authority transfer or incumbent survival.

The first vertical must produce:

1. a deterministic input/custody preflight;
2. one typed comparison proposal covering construct harmonization,
   configuration/sequence observations, possible bounded claims, and one
   decision-relevant evidence target;
3. one independent terminal audit with complete coverage and conservative
   correction; and
4. one immutable `accepted`, `source_limited`, or `blocked` artifact rendered
   in the existing revolution-study page and read-only API.

This two-call topology is the simplest credible design: the proposal integrates
the mutually dependent semantic fields; deterministic code owns identity,
coverage, reference resolution, and conservative-correction rules; the second
call earns its cost through independent false-equivalence and overclaim review.
Additional per-row critics are prohibited unless a reproduced failure shows
that the integrated audit cannot protect a named decision.

### External call budget

| Field | Bound |
|---|---|
| Calls | 2 accepted semantic decisions: comparison proposal and independent audit |
| Route | Governed default `openrouter/openai/gpt-5.6-luna`, Medium reasoning; no silent fallback |
| Serial depth | 2; the audit consumes the validated proposal. No parallel fan-out. |
| Context bound | Render and measure the exact two trace views, schema, and prompts before dispatch against the configured route limit. If oversized, compact only duplicated prose while retaining every typed field and hash reference; changed transport is a corrected continuation, not exact replay. |
| Cost/latency | Measure the exact preflight and retain settled trace telemetry. Use the user-approved run cap configured at dispatch; do not invent a tighter epistemic cap. |
| Retry/repair | Shared-client bounded structured repair only. Exhaustion retains `blocked` proposal/audit state; no invisible route or model change. |
| Checkpoint/resume | Identity is all immutable input hashes plus prompt/schema/model/runtime revision. Persist the validated proposal before audit. Exact resume calls only an unchanged missing boundary. |
| Completion evidence | One live non-mocked end-to-end run, recomputed artifact hashes, complete audit coverage, exact API parity, and the professor-page comparison journey. |

## Success, Disproof, And Failure Behavior

### Acceptance

- [x] All immutable Plan 041 inputs replay before dispatch and bind the output.
- [x] Every selected construct receives exactly one explicit harmonization
  disposition with both case-local definitions and evidence paths.
- [x] The comparison preserves typed rival relationships, source asymmetry,
  sequence uncertainty, and case-local claim limits.
- [x] Every material observation and claim resolves to both accepted traces and
  ultimately to exact admitted source text and source assessments.
- [x] No within-case support is averaged or normalized and no population,
  effect, necessity, sufficiency, representativeness, or historical-truth claim
  is emitted.
- [x] One independent audit covers every harmonization, observation, and claim
  and can only retain, remove, or weaken it.
- [x] One strongest unresolved evidence target names the exact decision it may
  change; it is an agenda item, not an automatic open-web acquisition.
- [x] The existing workbench/API renders the accepted comparison with a
  no-dead-end path back to each case, exact evidence, source packet, and
  reproducibility record.
- [x] Focused contract/corruption tests and one authentic Luna/Medium and
  Chromium vertical pass on the exact accepted artifacts.

The design is disproved or must narrow if it can populate comparison rows only
by discarding case-local definitions, treating source regimes as equivalent,
or converting compatible mechanisms into rival shares. In that event, accept
a limited/non-comparable result and promote the evidence target—not a forced
causal conclusion.

A late provider, schema, or audit failure preserves the validated proposal and
all upstream CaseTrace artifacts. The workbench may show a `blocked` comparison
with the exact failed boundary and resume event, but never labels it accepted.

## Non-Goals

- Adding more cases, changing the selected pair, or reacquiring sources.
- Generating a universal theory of revolution from two cases.
- QCA, CausalQueries, regression, effect estimation, or cross-case Bayesian
  aggregation.
- Proving necessity or sufficiency from outcome variation in one pair.
- Automated open-web retrieval. The output names one candidate acquisition
  target; execution belongs to the later living-evidence slice.
- Building a new demo, report generator, generalized comparison platform, or
  hardened external service.
- Professor comprehension as an agent-certified claim. Technical execution is
  verified first; the actual professor walkthrough supplies stakeholder
  observation.

## Verification

| Boundary | Cheapest invalidating check | Authentic evidence |
|---|---|---|
| Contracts | Round-trip valid comparison; reject input drift, duplicate/missing harmonization, unknown trace/evidence ref, and invalid lifecycle | Exact Plan 041 artifacts load unchanged |
| Method | Reject false equivalence, averaged support, strengthened audit correction, unsupported necessity/sufficiency, and source-silence-as-absence | One live proposal plus independent audit |
| Replay | Recompute semantic/artifact hashes and exact resume identity | Governed trace, route, tokens, cost, latency, revisions, and checkpoints |
| API/UI | Exact typed payload parity and invalid-ID 404 | Existing landing → study → comparison → both traces/evidence → reproducibility at 1440x900; 780px checks only for the responsive behavior already touched |

## Planning Horizon

1. **Complete:** the coercive-command `ComparativeStudy` vertical above is
   accepted as source-limited and exposed through the existing workbench.
2. **Conditional:** if stakeholder review favors extending the MVP and the
   accepted evidence target has a public or supplied source opportunity that
   could change a named appraisal/edge/claim, Plan 043
   may execute one reviewed acquisition-and-incremental-recompute loop.
3. **Conditional:** only an accepted `ComparativeStudy` with a defensible
   estimand and eligibility decision can activate a mixed-method handoff.
4. **Deliberately deferred:** more cases, representative validation, general
   SOTA claims, collaboration features, and external-product hardening.

## Concerns And Decision Rules

| Concern | Decision rule |
|---|---|
| Two outcome-varying cases tempt a most-similar/different-systems causal claim | Describe the theory-relative pair and observed contrasts only; do not claim controls, effects, necessity, or sufficiency. |
| “Command rupture” differs across institutional contexts | Preserve local definitions and use partial/non-comparability where the observable content or level differs. |
| Romanian and Myanmar sources omit opposite producer perspectives | Carry the asymmetry into affected rows and claims; do not interpret missing voices as absent events. |
| The model writes a polished narrative beyond the typed record | Public prose must be rendered from accepted typed claims and limits; terminal audit blocks or weakens unsupported prose-level implications. |
| A single evidence target appears definitive | State expected inferential value and the decision it could change, not guaranteed resolution or open-web availability. |
| The comparison becomes another long multi-pass pipeline | Keep two semantic decisions; add a boundary only after a reproduced decision-protecting need. |

## Next Action

Rehearse the frozen professor journey and collect stakeholder comprehension and
methodological feedback. Do not execute the proposed acquisition target merely
because it exists. A later Plan 043 is conditional on that feedback and on a
reviewed public or supplied source opportunity that could change the named
Romanian command-to-authority inference.

## Completion Evidence

- PR 84 merged the implementation to `master` at
  `c43f765a7e2fe56a0d7f805ced66aad330e8958e`.
- The governed Luna/Medium run completed two semantic calls with zero LLM
  errors, 95,180 tokens, 54.1 seconds total model latency, and observed cost
  `$0.015861425`. The retained run is
  `run_ac8e18d48e0e4b6dafaf4863486cfbf0`; trace ID is
  `plan042-revolution-comparative-study-v1`.
- The terminal audit accepted all four harmonizations, five comparative
  observations, and five bounded claims. Every construct was retained as
  `partially_comparable`; no cross-case score or forced causal winner was
  produced.
- Manifest SHA-256 is
  `89b273ad3ea8a02bd3db2206bf91444fd304cbf16388253fd07e6da7028ca6bb`;
  the accepted study file SHA-256 is
  `2d474ae8ea3f9aac9279e21527eb27beb9d195cfa8516620075d2dfa21af2378`.
- Thirty-seven focused comparison/workbench tests, focused MyPy, and JavaScript
  syntax checks pass. Fresh Chromium at 1440x900 and 780x900 exercised the
  landing-to-comparison journey, keyboard evidence step-down into both traces,
  source-packet and exact-JSON actions, responsive layout, and invalid artifact
  route with no horizontal overflow, browser console warning/error, failed
  request, or unexpected response.
- Browser evidence is retained under
  `~/projects/data/process_tracing/verification/plan042_8472553/`. This is
  technical execution evidence, not professor comprehension or historical
  validation.
