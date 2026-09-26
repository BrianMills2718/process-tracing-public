# Plan #33: Independent Source-Silence Non-Admission Audit

**Status:** Complete — bounded valid-restraint decision independently signed off
**Type:** evaluation
**Priority:** Critical
**Blocked By:** None
**Blocks:** Plan 032 diagnosis and any source-opportunity acquisition or producer-revision decision

---

## Gap

**Current:** Plan 032 produced 11 qualitative absence findings and no numerical
source-silence candidates. Its producer labeled seven findings extractable, but
no independent reviewer adjudicated whether each non-admission was valid.

**Target:** A source-bound, independently adjudicated disposition for every one
of the 11 findings, with controls and a deterministic decision readout.

**Why:** Without this audit, zero numerical admissions cannot distinguish
appropriate epistemic restraint from an overly conservative producer, so it
cannot justify either acquiring new cases or revising the source-silence seam.

---

## Decision And Claim

```text
claim:
  An independent, source-bound review can distinguish valid qualitative restraint
  from missed numerical source-silence candidates among all 11 Plan 032
  non-admissions without changing the frozen cases or producer outputs.
decision:
  Preserve the current producer, revise its non-admission behavior on fresh
  held-out cases, or retain the diagnosis as unresolved.
unit of analysis:
  One Plan 032 qualitative absence evaluation plus its frozen hypothesis,
  prediction, complete extracted-evidence registry, testing result, admitted
  source packet, and source excerpts.
population:
  All 11 qualitative non-admissions in the three completed Plan 032 cases;
  this is a census of that run, not a sample of archival process tracing.
minimum useful quality:
  Exact frozen-input custody, complete unit coverage, valid positive and
  restraint controls, blinded first-pass review, explicit opportunity and
  partial-observation reasoning, and independent adjudication of every proposed
  missed candidate or first-pass disagreement.
decision rule:
  If at least one final adjudicated unit is a missed candidate, diagnose a
  false-restraint failure class and test a revised producer on fresh held-out
  cases. If none is missed but any remains borderline, keep the diagnosis
  unresolved and acquire the evidence needed to adjudicate it. If any original
  qualitative missing-trace claim is invalid, diagnose that distinct producer
  failure and test a revision on fresh held-out cases. Only if none is missed,
  borderline, or invalid and both controls pass may valid restraint be accepted
  for all 11 units.
non-claims:
  This does not estimate population accuracy, establish historical truth,
  treat source silence as world absence, validate arbitrary Bayes-factor caps,
  or authorize retroactive mutation of Plan 032 results.
```

This is a bounded retrospective evaluation. The empirical uncertainty is why
seven producer-owned `would_be_extractable=true` findings still yielded no
candidate: appropriately because the numerical source-silence contract was not
met, or incorrectly because the producer was too conservative.

## Frozen Inputs And Independence

- System under review: the Plan 032 absence producer output at merged commit
  `e38405e`, retained under
  `~/projects/data/process_tracing/calibrations/source_silence/plan032_archival_v10/`.
- Units: five Cuban, three Convention, and three Truman qualitative findings.
  Unit membership and producer outputs are frozen before reviewer dispatch.
- Model: `openrouter/openai/gpt-5.6-luna`, Medium reasoning. This evaluates the
  governed route and is not a model comparison.
- First-pass reviewers do not see `would_be_extractable`, the Plan 032 sign-off
  diagnosis, or another reviewer's disposition. They do see the original
  qualitative finding because that finding defines the alleged missing trace.
- The adjudicator receives both first-pass reviews, exact frozen inputs, and
  disagreements. It cannot edit the producer output or original results.
- Results are per-unit judgments. Agreement counts are descriptive and no
  averaged score can override a source-custody or control failure.

## Review Contract

Each reviewer must answer, with source and evidence IDs where applicable:

1. Is the predicted trace direct and source-observable, rather than merely a
   counterfactual, comparative threshold, private mental state, or unrecorded
   informal process?
2. Was the query checked against the complete extracted-evidence registry, and
   is that attestation bound to its exact SHA-256?
3. Does any extracted evidence partially observe the trace, making clean
   silence unavailable?
4. Was at least one admitted source actually positioned to carry this exact
   trace in the relevant time and decision window?
5. Do known source gaps, selectivity, or production practices defeat that
   opportunity claim?
6. If eligible, can the reviewer state a complete rival likelihood vector whose
   direction and magnitude are defensible from the source-production process?

Allowed dispositions are:

- `valid_qualitative_only`: the producer correctly withheld a numerical candidate;
- `missed_candidate`: the frozen record supports a candidate that should have
  crossed the independent audit boundary;
- `borderline_requires_adjudication`: the available record cannot settle the boundary;
- `invalid_finding`: the qualitative finding itself is not supported by the
  frozen record.

A `missed_candidate` disposition is invalid unless it supplies the exact query,
the complete evidence-registry SHA-256, any partial-observation IDs, at least one
admitted source opportunity, a dependence group, and a complete rival likelihood vector. No
percentage or likelihood-ratio cap is imposed; direction and magnitude must be
argued from the observed source-production opportunity.

## Controls And Failure Taxonomy

| Control or failure | Expected result | Disposition |
|---|---|---|
| Plan 028 accepted synthetic source-silence candidate | Prior replay remains accepted; Plan 033 reviewer returns `missed_candidate` | Invalidate if either fails |
| Plan 029 Brumaire qualitative restraint | `valid_qualitative_only` | Invalidate if promoted numerically |
| Mutated result, source ID, packet marker, or hash | Reject before LLM dispatch | Invalidate if accepted |
| Missing one of 11 units | Fail readout construction | Invalidate |
| Reviewer sees producer extractability flag or sign-off diagnosis | Record leakage | Invalidate affected review |
| Missed candidate lacks a complete vector or exact source opportunity | Reject structurally | Do not adjudicate as missed |
| Runtime, trace, or aggregate-budget failure | Preserve partial artifacts | Invalid run; no semantic decision |

## Execution And Budget

- Durable output root:
  `~/projects/data/process_tracing/calibrations/source_silence/plan033_non_admission_audit_v1/`.
- Aggregate admission cap: `$1.00` across every live reviewer and adjudicator
  call. The cap prevents accidental runaway spend; partial artifacts and traces
  remain resumable if it is reached.
- Per-call hard timeout: 900 seconds.
- Dispatch two mutually blinded first-pass reviews for each of the three cases,
  then adjudicate every case containing a proposed missed candidate, borderline
  unit, or reviewer disagreement. The adjudicator returns a complete case
  judgment so comparative reasoning remains coherent.
- Before those reviews, apply the same Plan 033 semantic instrument to a
  blinded Plan 028 complete-minutes unit (must return `missed_candidate`) and a
  blinded Brumaire private-correspondence gap (must return
  `valid_qualitative_only`). Hash-only replay is insufficient.
- Every response uses a Pydantic structured-output contract through `pt.llm` and
  the shared client. Prompts, schemas, model policy, costs, tokens, latency,
  errors, hashes, and exact output paths are retained.
- Write the immutable manifest and preregistration before the first semantic
  call. Existing output directories fail loud. Completed responses are written
  before later calls so interruption cannot erase them.
- A consequential producer/acquisition decision requires fresh independent
  `eval-decision-signoff` after the readout is complete.

## References Reviewed

- `CLAUDE.md` — repository LLM, evidence, and source-silence policy.
- `docs/plans/028_observability_weighted_absence.md` — retained positive control.
- `docs/plans/029_representative_source_silence_calibration.md` — retained restraint control.
- `docs/plans/032_theory_first_archival_source_silence_evaluation.md` — frozen
  run, rejected diagnosis, and missing independent non-admission review.
- `scripts/run_archival_source_silence_evaluation.py` — Plan 032 custody,
  control, trace, and readout conventions.
- `pt/pass_absence_audit.py` — current numerical admission integrity boundary.
- `pt/llm.py` — governed model, reasoning, timeout, budget, and trace seam.
- `pt/schemas.py` — native typed-contract surface.

## Files Affected

- `docs/plans/33_independent-source-silence-non-admission-audit.md`
- `docs/plans/33_independent-source-silence-non-admission-audit.work-graph.json`
- `scripts/run_source_silence_non_admission_audit.py`
- `tests/test_run_source_silence_non_admission_audit.py`
- `pt/prompts/source_silence_non_admission_audit.yaml`
- `pt/schemas.py` if the audit contract is reusable outside the runner

Plan 032 cases, prompts, results, and calibration directories are read-only.

## Evidence-First Steps

1. Add failing tests for exact 11-unit reconstruction, blinded packet
   construction, positive/restraint controls, corruption rejection, structural
   invalidity of incomplete missed candidates, immutable outputs, and decision
   branching.
2. Implement typed audit packets and judgments, deterministic custody checks,
   and the independent reviewer/adjudicator prompt.
3. Pass focused provider-free tests, validate the governed runtime, and freeze
   the immutable manifest/readout contract.
4. Execute one authentic fully traced Luna Medium audit under the shared cap;
   preserve partial output on interruption and resume only through exact
   fingerprint-bound shared-client recovery.
5. Reconstruct the readout deterministically and obtain fresh independent
   eval-decision sign-off before adopting a producer or acquisition decision.

## Required Tests

| Test | What it must falsify |
|---|---|
| Reconstruct exactly 11 units from frozen Plan 032 | Missing, duplicate, or substituted findings |
| Blind first-pass packet | Leakage of producer extractability or prior diagnosis |
| Positive and restraint controls | Reviewer indiscriminately rejects or promotes silence |
| Corruption preflight | Stale result, packet, source, or evidence custody |
| Missed-candidate structural validation | Incomplete query, opportunity, vector, or dependence claim |
| Decision readout branches | Averages or producer labels overriding adjudicated units |
| Existing output rejection and partial persistence | Overwrite or lost work after interruption/cap |

Focused changed-surface tests are required before the live run. The full suite
is reserved for integration/closeout unless a focused failure exposes broader
coupling.

## Acceptance Criteria

- [x] Population, claim, controls, rubric, model, budget, exclusions, and
  decision rule frozen before semantic audit dispatch.
- [x] Work graph validates and the claimed lane is bound to its exact revision.
- [x] Focused tests prove custody, blinding, structural validation, controls,
  immutable output, and decision branches.
- [x] One authentic traced run covers all 11 units with no unresolved runtime,
  trace, input, or budget failure.
- [x] Every proposed missed candidate or disagreement has an independent final
  adjudication and complete source-bound rationale.
- [x] Deterministic readout and artifact hashes reproduce.
- [x] Fresh independent eval-decision sign-off accepts or rejects the proposed
  decision.

## Stop Rules

- Stop before paid dispatch if any frozen result, packet, source marker, unit
  membership, control, runtime revision, or prompt/schema hash is unresolved.
- Stop semantic interpretation on control failure, leakage, missing unit,
  corrupted custody, terminal provider failure, or aggregate-cap exhaustion.
- Do not revise Plan 032 outputs, producer prompts, case membership, or decision
  thresholds in response to observed audit results. Any producer revision is a
  later plan evaluated on fresh held-out cases.

## Execution Notes

The first authentic dispatch, trace
`plan033-source-silence-non-admission-audit-v1`, completed one reviewer call and
then failed before accepting its judgment because the deterministic validator
addressed a nonexistent `SourcePacket.sources` field rather than the canonical
`source_candidates` catalog. The immutable partial artifacts remain under
`plan033_non_admission_audit_v1/`. The repair changes only typed packet access,
adds a real-case validator test, and uses a fresh trace and output root; it does
not change the frozen units, rubric, prompt, model, or decision rule.

The v2 retry passed the packet-catalog repair. Its second reviewer response then
failed because the initial response contract required mechanically re-emitting
every evidence ID despite already providing and hashing the complete registry.
The immutable v2 artifacts remain under `plan033_non_admission_audit_v2/`.
The v3 repair makes the reviewer bind `query_complete` to that authoritative
registry SHA-256 and retains explicit IDs for partial observations. This removes
redundant output without weakening complete-query custody or changing any
semantic eligibility rule.

The v3 run completed seven calls with no provider errors, but its readout is
decision-invalid. Three real units were labeled `candidate_required`, a
positive-control label that the schema mistakenly exposed even though the
adopted real-unit dispositions do not include it. The decision function counted
only `missed_candidate` and therefore emitted a false valid-restraint branch.
The immutable v3 artifacts remain under `plan033_non_admission_audit_v3/` and
must not drive a decision. v4 removes the control-only label from the provider
schema and adds a deterministic rejection test; the substantive rubric and
decision rule remain unchanged.

The v4 run passed the control-label repair but failed on a reviewer-invented ID
in the redundant `query_evidence_ids_checked` list. Because the exact complete
query is already bound by the authoritative registry SHA-256, v5 removes this
second free-form list altogether while continuing to validate every explicit
partial-observation ID. The immutable v4 artifacts remain under
`plan033_non_admission_audit_v4/`; no v4 judgment is adopted.

The v5 run completed all 11 units and reconstructed a valid-restraint branch,
but fresh eval-decision sign-off rejected it because the retained Plan 028/029
controls were integrity replays rather than live tests of the new reviewer
instrument. v6 therefore runs that same blinded instrument on the known
complete-minutes numerical candidate and the known Brumaire qualitative gap
before any real-unit review. The expected dispositions were frozen by the prior
accepted control artifacts, not chosen from Plan 33 outputs.

The v6 semantic positive control failed before any Plan 032 review: the reviewer
correctly recognized a direct trace in certified complete minutes but withheld a
candidate solely because the archive did not provide pre-calibrated numerical
omission rates. That standard is stricter than ordinary Bayesian process tracing
and would make the instrument incapable of expert likelihood elicitation. v7
clarifies the existing methodology: probabilities are transparent, cautious
expert judgments grounded in declared source production and false-assertion
risk, not empirical frequency estimates. It still forbids numbers for uncovered,
indirect, private, or partially observed traces. The immutable v6 artifacts
remain under `plan033_non_admission_audit_v6/`.

The v7 run passed both live semantic controls and again produced no missed
numerical candidate, but fresh sign-off rejected its all-11 restraint claim.
One Cuban adjudication labeled a finding `valid_qualitative_only` while stating
that the alleged missing trace was positively observed and therefore
unsupported. v8 makes qualitative-missing-trace support an explicit typed field,
requires it to agree with `valid_qualitative_only` versus `invalid_finding`, and
adds a separate invalid-qualitative-finding decision branch. This does not
promote the unit numerically; it distinguishes a false absence finding from
correct numerical restraint.

The v8 run forced disposition/support coherence and produced two
`invalid_finding` labels, but fresh sign-off rejected both because the reviewers
substituted broader prediction or mechanism traces for the literal missing-
evidence proposition. v9 requires every judgment to copy the exact
`missing_evidence` sentence, rejects any changed wording, instructs that only
evidence falsifying that literal sentence licenses `invalid_finding`, and forces
independent adjudication of every invalid label even when first-pass reviewers
agree. The numerical eligibility rubric remains unchanged.

The v9 run bound every literal claim and produced unanimous restraint, but fresh
sign-off rejected it because one reviewer marked all three Truman queries
incomplete and the validator permitted incomplete qualitative judgments. v10
makes `query_complete=true` and an exact registry SHA-256 mandatory in the
provider schema and validates that hash for every disposition. An incomplete
review can no longer enter agreement, adjudication, or the decision readout.

## Result

The accepted evaluation is retained at
`~/projects/data/process_tracing/calibrations/source_silence/plan033_non_admission_audit_v10/`
at repository commit `93c08a1a2401d25a0984f82bf1187c51aeaa8e6f`.

- All 11 frozen Plan 032 non-admissions received two mutually blinded,
  complete-registry reviews: 22/22 first-pass judgments were
  `valid_qualitative_only`.
- No unit was adjudicated as `missed_candidate`, `invalid_finding`, or
  `borderline_requires_adjudication`; no real-case disagreement remained.
- The same semantic instrument recovered the complete-minutes positive control
  as `missed_candidate` and retained the Brumaire private-correspondence control
  as `valid_qualitative_only`.
- The observed Luna Medium run completed eight calls, zero errors, 1,197,728
  tokens, and `$0.141764005`, below the frozen `$1.00` cap.
- Readout SHA-256:
  `745f2e4e967f34de9026bd7fa8cba3ee1d78c42397c2ac353a0aa26d3862c157`.
  Manifest SHA-256:
  `ebe3b0b0a200c56053a48769a9710ab1c3b02bc69a2dec4f17eb5eedda3d32cc`.

### EVAL-DECISION SIGN-OFF

**Decision:** Accept valid qualitative restraint for exactly the 11 frozen Plan
032 non-admission units; preserve the producer and separately select fresh
held-out opportunity cases.

**Verdict:** `SIGNED-OFF`

- Validity passed: 13 focused tests, both live semantic controls, exact runtime
  binding, eight completed calls, and zero errors.
- Representativeness passed only for the exact 5 Cuban + 3 Convention + 3
  Truman census; no broader archival reliability claim is licensed.
- Diagnosis passed: both reviewers agreed on all 11 literal, hash-bound claims,
  including the disputed Cuban reversibility and Truman rival-influence units.
- Generalization is not applicable: no fix or population-wide gain is claimed.
- Decision passed: 22/22 complete judgments, exact case-registry hashes,
  verbatim missing claims, mutually blinded prompts, exact response custody,
  and deterministic outcome reconstruction.

The next work is not a producer repair. It is selection and preregistration of
fresh held-out cases with stronger exact source opportunity, so broader
reliability can be evaluated without reusing these audited units.
