---
plan_id: "process_tracing#35"
dependencies: ["process_tracing#34"]
dependency_evidence:
  "process_tracing#34": "**Blocked By:** Plan 034 acquisition acceptance"
dependencies_reviewed: "2026-09-15"
---
# Plan #035: High-Opportunity Source-Silence Evaluation

**Status:** Preregistered — implementation and semantic exposure not started
**Type:** evaluation
**Priority:** Critical
**Blocked By:** Plan 034 acquisition acceptance
**Blocks:** any broader real-archive source-silence admission or producer-revision claim

---

## Gap

**Current:** Plan 033 found valid restraint in eleven lower-opportunity archival
units, and Plan 034 acquired three fresh formal-record corpora designed to give
exact formal traces a stronger observation channel. No governed model has yet
processed those corpora, so the system has no real-archive numerical admission
or false-restraint result from this higher-opportunity population.

**Target:** A fully traced, independently reviewed execution that determines
whether the existing producer validly admits or withholds every source-silence
unit in all three cases while preserving exact source, model, and budget custody.

**Why evaluation:** The remaining uncertainty is empirical rather than
architectural. The producer and audit seam already exist, both retained controls
are executable, and the readout directly selects among preserve, revise, or
unresolved decisions. A prompt revision before observing a missed or invalid
unit would discard the strongest current evidence without a falsified target.

## Decision And Claim

```text
claim:
  On three fresh theory-first formal-record cases, the current source-silence
  producer and independent audit distinguish admissible silence about exact
  formal traces from positive, partial, private, informal, or low-opportunity
  observations without invalid numerical mutation.
decision:
  Continue to a broader representative calibration, diagnose false admission,
  diagnose false restraint or invalid qualitative absence, or retain the
  numerical-admission boundary as unresolved.
unit of analysis:
  Every producer absence evaluation and numerical candidate, independently
  reviewed against its exact prediction, complete extracted-evidence registry,
  testing result, admitted source packet, and source-production opportunity.
population and intended users:
  The complete set of source-silence units produced in the three purposively
  selected Plan 034 cases; researchers using the process-tracing workbench.
baseline:
  The live Plan 028 certified-complete-minutes positive control and live Plan
  029 private-correspondence restraint control, plus the Plan 033 review rubric.
minimum useful quality:
  Zero invalid numerical admissions, zero missed eligible candidates, zero
  unsupported qualitative missing-trace claims, exact custody, passing live
  controls, per-case sensitivity, and complete independently adjudicated units.
continue / revise / stop rule:
  Continue only if at least one real unit is validly admitted, no real unit is
  invalid or missed, both controls pass, and fresh sign-off accepts the result.
  Revise on any invalid admission, missed candidate, invalid qualitative
  finding, numerical mutation without an accepted candidate, or audit-integrity
  failure. Keep the diagnosis unresolved when any final unit is borderline. If
  every real unit is validly qualitative and none is numerically admitted,
  preserve the producer but conclude that these purposive high-opportunity
  cases still did not exercise numerical admission.
non-claims:
  No population accuracy, random-sample representativeness, historical truth,
  model comparison, fixed likelihood-ratio cap, world-absence inference, or
  generic probability-of-truth interpretation.
```

**Stage:** bounded pilot. The empirical uncertainty is whether the accepted
producer can cross its numerical boundary on fresh real formal records without
crossing it incorrectly.

## System Under Test

- Exact repository execution commit, recorded before dispatch.
- Shared `llm_client` revision and configuration pinned by
  `config/llm_client_runtime.json` and validated before dispatch.
- `openrouter/openai/gpt-5.6-luna` at Medium reasoning for producers,
  pipeline auditors, blinded non-admission reviewers, and adjudicators. This is
  the governed default under test, not a model comparison.
- Theory-first pipeline with frozen theories, packets, and inference designs;
  refinement, critic, terminal prose review, and final report publication are
  disabled because they do not test this decision and would dominate cost.
- Uniform provenance-free priors. No external prior evidence is admitted.
- Two partition repairs, zero discriminator re-elicitation attempts, and one
  mechanism repair. These are execution bounds, not epistemic rules.
- Every numerical candidate receives the existing independent source-silence
  audit. Every qualitative non-admission receives two mutually blinded reviews;
  any disagreement, proposed missed candidate, borderline judgment, or invalid
  finding receives a complete case-level adjudication.

## Frozen Case Set And Order

| Order | Case | Corpus characters | Corpus SHA-256 | Formal production class |
|---:|---|---:|---|---|
| 1 | FOMC operating-procedure decision, October 1979 | 202,779 | `37a6a3adc6da5ab2bd75656114045467080cb8063a02154d16152e2e84f391ed` | transcripts, actions, policy records, and votes |
| 2 | UN Security Council Resolution 678 | 145,453 | `b4c0e6b5ab200ead8e80fe5fae506b03d26c071d35a0171d6765674af3a96ee0` | verbatim record, filed draft, resolution, and vote |
| 3 | Senate civil-rights cloture | 1,780,226 | `b07f21bb0fe1b0cefcce6713d548a1418833dfdbf0d2557eecceaea53e23fc96` | floor record, cloture motion, and roll call |

The order completes the two smaller independent production classes before the
large Senate corpus so an operational stop cannot erase already completed
cases. Order has no effect on per-case judgments and no aggregate score is used.

The immutable Plan 034 acquisition manifest SHA-256 is
`76ba7d5bc830f605107595a5bdb1759ca7ddc67a704b3e424f12a2b5b46552c7`.
It binds the case contracts to preregistration commit
`ce08189f8f9bc47c52b353efe1acca537d0c806c`. Corpus, case, source-marker,
packet, theory, inference-design, and acquisition-manifest drift must fail
before semantic dispatch.

### Selection And Leakage Limits

- The cases are purposive high-opportunity cases, not a probability sample.
- `held-out` is model-held-out, not human-blind. Plan 034 records the human
  designer's catalog and partial FOMC exposure.
- Hypothesis formulation receives only the frozen theory material and question;
  its `visible_evidence_ids` must remain empty.
- The reviewer sees the literal missing-trace claim that defines its unit but
  not producer extractability labels, prior reviewer dispositions, or the
  provisional run-level decision.
- No prompt, threshold, source, rival, or case correction after semantic output
  may affect this evaluation. Such changes are exploratory and require fresh
  held-out evidence.

## Failure Taxonomy And Controls

| Failure or control | Expected readout | Consequence |
|---|---|---|
| Live Plan 028 complete-minutes control | `missed_candidate` with a complete source-bound vector | Invalid run if withheld or malformed |
| Live Plan 029 private-correspondence control | `valid_qualitative_only` | Invalid run if promoted numerically |
| Corrupted corpus, marker, packet, theory, design, or manifest | Reject before LLM dispatch | Invalid run if accepted |
| Formal trace positively observed | Ordinary evidence, not silence | `invalid_finding` if alleged missing; false admission if numerical |
| Partial observation | Not clean silence | False admission if numerical |
| Private, informal, or uncovered trace | Qualitative only | False admission if numerical |
| Exact unobserved formal trace in a complete positioned channel | Candidate eligibility independently judged | False restraint if validly missed |
| Missing/duplicate review unit or stale registry hash | Fail materialization | Invalid run |
| Provider, runtime, trace, or budget failure | Preserve every completed artifact | Invalid attempt; exact bounded resume permitted |

## Judgments And Metrics

| Construct | Method | Threshold | Uncertainty | Failure action |
|---|---|---|---|---|
| Numerical validity | Audit every candidate against exact query, partial observations, admitted opportunity, source-production reasoning, dependence group, and rival-complete vector | Zero invalid admissions | Report every unit; no averaged rate | Revise |
| False restraint | Two blinded reviews and conditional adjudication of every qualitative finding | Zero final `missed_candidate` judgments | Disagreements retained; small purposive population | Revise and test on fresh cases |
| Qualitative validity | Require the literal missing-trace claim to be supported as absent rather than positively or partially observed | Zero final `invalid_finding` judgments | Per unit | Revise and test on fresh cases |
| Borderline opportunity | Final disposition explicitly identifies unresolved source-production or partial-observation question | Zero for a directional decision | Per unit | Keep diagnosis unresolved |
| Sensitivity | Reconstruct comparative support with and without accepted source silence | Exact reproduction | Per case only | Invalidate |
| Audit and trace custody | Reconstruct hashes, unit coverage, prompts, schemas, responses, calls, costs, retries, and errors | Exact and complete | Deterministic | Invalidate |

Allowed real-unit dispositions are `valid_qualitative_only`,
`missed_candidate`, `borderline_requires_adjudication`, and `invalid_finding`.
A missed candidate is structurally invalid without the exact query, complete
evidence-registry hash, partial-observation IDs, admitted source opportunity,
dependence group, and complete rival likelihood vector. Likelihood magnitude is
a transparent expert judgment about the declared trace-production process; no
fixed ratio cap or empirical omission-frequency prerequisite is imposed.

## Execution, Budget, And Recovery

- Initial trace: `plan035-high-opportunity-source-silence-evaluation-v1`.
- Initial durable output:
  `~/projects/data/process_tracing/calibrations/source_silence/plan035_high_opportunity_v1/`.
- Aggregate admission cap: `$5.00` shared across every pipeline, control,
  reviewer, and adjudicator call in the attempt.
- Per-call hard timeout: 900 seconds.
- Cases execute sequentially. Results and review responses are persisted before
  later calls. Existing output directories fail loud.
- The cap is an operational runaway-spend boundary, not a methodological rule.
  Cap exhaustion preserves completed work. A versioned successor may raise the
  cap and resume only responses whose shared-client fingerprints, tasks,
  messages, schemas, model policy, and parsed-output hashes match exactly.
- Full rendered prompts, response schemas, raw/parsed outputs, model/provider,
  task, trace ID, cost, tokens, timing, retries, and errors remain in shared
  observability; named stage results, manifests, reviews, readouts, and resume
  ledgers remain in the durable output root.
- Allowed provisional outcomes are
  `continue_to_representative_calibration`, `diagnose_false_admission`,
  `diagnose_false_restraint`, `diagnose_invalid_qualitative_finding`,
  `diagnosis_unresolved`, `high_opportunity_non_admission`, and `invalid_run`.

## Files And Artifact Contract

Implementation may add:

- `scripts/run_high_opportunity_source_silence_evaluation.py`
- `tests/test_run_high_opportunity_source_silence_evaluation.py`

It reuses the current Plan 033 prompt and typed audit schema rather than tuning
them on these cases. The runner must record this plan's pushed preregistration
commit and exact plan/graph hashes before dispatch. The accepted Plan 034
corpora and contracts are read-only. Evaluation artifacts are external durable
evidence and are not silently rewritten or promoted to canonical results.

## Acceptance Criteria

- [x] Claim, population, cases, controls, metrics, decision rule, model, timeout,
  budget, artifact paths, recovery rule, and non-claims frozen before dispatch.
- [ ] Pushed preregistration commit and exact plan/graph hashes recorded by the runner.
- [ ] Focused tests reject input drift, leakage, corruption, incomplete review coverage, invalid candidate structure, output overwrite, and wrong decision branches.
- [ ] Live positive and restraint controls pass before real-case review.
- [ ] All three cases complete with exact result, trace, and source custody.
- [ ] Every numerical admission and qualitative non-admission receives the frozen independent review treatment.
- [ ] With/without-source-silence support reproduces exactly per case.
- [ ] A deterministic readout and complete trace inventory reproduce from saved artifacts.
- [ ] Fresh `eval-decision-signoff` accepts or rejects the provisional decision before any producer or broader-methodology change.

## Stop Rules

- Stop before paid dispatch until this plan and work graph are pushed on the
  canonical remote and the implementation checkout is clean.
- Stop before dispatch on any contract, manifest, source-marker, retained-control,
  runtime-binding, or corruption-control failure.
- Stop interpretation on control failure, incomplete unit coverage, trace
  failure, or cap exhaustion; retain partial artifacts for exact recovery.
- Do not average away any invalid admission, missed candidate, invalid finding,
  borderline unit, source-custody defect, or control failure.
- Do not change the producer, audit prompt, cases, sources, thresholds, or
  outcome rules after observing results.

## Independent Sign-Off Handoff

After deterministic completion, a fresh verifier using the
`eval-decision-signoff` procedure must execute custody, control, trace,
reproduction, and decision-rule checks; inspect every directional unit; assess
selection limits; and accept or reject the provisional decision. Until then the
result is `observed_unaccepted` and cannot change the producer or support a
broader source-silence claim.

## References Reviewed

- `CLAUDE.md`
- `docs/plans/028_observability_weighted_absence.md`
- `docs/plans/032_theory_first_archival_source_silence_evaluation.md`
- `docs/plans/33_independent-source-silence-non-admission-audit.md`
- `docs/plans/034_high_opportunity_held_out_source_silence_cases.md`
- `input_text/archival_validation/plan034/plan034_acquisition_manifest.json`
- `scripts/run_archival_source_silence_evaluation.py`
- `scripts/run_source_silence_non_admission_audit.py`
- `pt/pass_absence_audit.py`, `pt/llm.py`, `pt/schemas.py`, and
  `pt/prompts/source_silence_non_admission_audit.yaml`
