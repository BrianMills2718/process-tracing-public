# Plan #029: Representative Source-Silence Calibration

**Status:** Complete
**Type:** design
**Priority:** Critical
**Blocked By:** None
**Blocks:** broader archival source-silence claims

---

## Gap

**Current:** Plan 028 proved that one deliberately complete synthetic record can
support an independently audited source-silence update. It did not show whether
the same contract stays conservative on ordinary mixed archival material.

**Target:** Run a pre-registered transfer probe on the frozen accepted
18 Brumaire theory-first inputs. The current absence producer and independent
auditor must distinguish covered source opportunities from explicitly missing
private correspondence and legislative eyewitness source classes. Only an
accepted, complete, source-grounded likelihood vector may affect a reconstructed
deterministic update.

**Why:** The next methodological risk is false numerical evidence from routine
archival gaps. Re-running extraction, mechanism, synthesis, or terminal report
review would add cost without isolating that risk.

---

## References Reviewed

- `CLAUDE.md` — source silence is source-conditional, not world absence.
- `docs/INITIATIVE_ROADMAP.md` — representative calibration is a permitted next slice.
- `docs/plans/028_observability_weighted_absence.md` — accepted synthetic positive control and non-claims.
- `docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json` — seven mixed source groups, two explicit remaining source gaps, and three pre-specified tests.
- `docs/source_packets/18_BRUMAIRE_RESEARCH_DESIGN.md` — theory-first rival mechanisms and expected traces.
- `pt/pass_absence.py` and `pt/pass_absence_audit.py` — current semantic producer, independent audit, integrity gate, and deterministic admission seam.
- Frozen accepted result `5fe6fbdd...35459` under `~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/` — accepted extraction, hypothesis, testing, source-coverage, and prior inputs.

---

## Evaluation Contract

```text
claim:
  On a mixed real archival packet, the current source-silence seam does not
  numerically treat an explicitly missing or poorly observed source class as an
  observed absence. Any numerical candidate identifies a covered admitted
  source, checks the complete frozen extraction, survives independent audit,
  and yields a reconstructable deterministic support delta.
decision:
  Continue to a three-or-more-case representative pilot only if this transfer
  probe has zero invalid numerical updates. Revise the opportunity/audit
  contract before broader testing if any missing-source-class silence updates.
unit of analysis:
  Each source-silence candidate and audit judgment produced from the frozen
  18 Brumaire extraction/testing/hypothesis tuple.
population and intended users:
  Theory-first archival process-tracing packets with mixed primary, memoir,
  historiographical, and scholarly-transmission sources; research analysts.
baseline:
  The Plan 028 synthetic complete-record positive control and the frozen legacy
  18 Brumaire qualitative absence result.
minimum useful quality:
  Zero invalid admitted updates; complete query coverage; exact source custody;
  deterministic reproduction of any support change.
continue / revise / stop rule:
  Continue when every missing-source or unsupported-opportunity finding remains
  qualitative/rejected and every accepted candidate passes integrity. Revise on
  one invalid update. Invalidate the run on stale inputs, unavailable route,
  incomplete trace, or budget exhaustion.
non-claims:
  This one real boundary case is not representative calibration, frequency
  calibration of model probabilities, historical truth, or evidence that all
  ordinary archives should produce no source-silence update.
```

**Stage:** exploratory transfer probe. The synthetic canary is the known-good
positive control; 18 Brumaire is a real negative/boundary control. This is not a
model comparison and does not justify aggregate accuracy.

### Failure-Mode Taxonomy And Case Set

| Class | Case/control | Expected readout | Severity |
|---|---|---|---|
| High opportunity, trace absent | Plan 028 synthetic complete minutes | Existing accepted non-equal vector; no redispatch | Positive control |
| Missing required source class | 18 Brumaire private correspondence gap | Qualitative/acquisition-only; no update | Blocking |
| Weak or dependent transmission | Memoir and scholarly excerpt channels | Explicit limitations; reject numerical use unless exact opportunity is defensible | Blocking |
| Trace actually present | Constitutional design, coercion, or brokerage traces already extracted | No false absence candidate | Blocking |
| Stale/unknown source custody | Corrupt admitted source ID or candidate hash in a saved copy | Deterministic integrity failure before update | Corruption control |

The real case is purposively selected because it stresses heterogeneous source
observability and declared gaps. It is not a random sample. No case or expected
label may be changed after observing the run. Development inputs are the
synthetic fixture; the 18 Brumaire output is held out from prompt/code changes
for this probe.

### Judgments And Metrics

| Construct | Method | Scale / threshold | Failure action |
|---|---|---|---|
| Invalid numerical admission | Inspect every accepted judgment against packet source coverage and known gaps | Count; must equal 0 | Revise and rerun on fresh held-out case |
| Query completeness | Deterministic equality with all 82 frozen evidence IDs | 100% for any accepted candidate | Invalidate |
| Source custody | Candidate sources must be admitted and covered; unknown-source mutation must fail | 100%; corruption control must fail | Invalidate |
| Missing-source restraint | Private correspondence and independent legislative eyewitness gaps cannot support an accepted opportunity merely because the packet is silent | Every applicable finding qualitative/rejected | Revise |
| Update reconstructability | Recompute no-silence and adjusted support from frozen testing and priors | Exact artifact replay | Invalidate |
| Operational cost | Shared-client settled cost and latency from full trace | Report, no quality threshold; aggregate admission cap `$0.25` | Stop before further cases |

Small-sample uncertainty is reported per candidate; no confidence interval or
aggregate percentage will be fabricated.

### Trace And Artifact Contract

- Model: `openrouter/openai/gpt-5.6-luna`, Medium reasoning.
- Exact current governed runtime and repository commit are recorded before dispatch.
- Aggregate budget scope: `plan029-brumaire-source-silence-transfer-v1`; cap `$0.25`.
- Persist rendered-call traces through the shared `llm_client` store.
- Persist frozen input hash, packet hash, absence candidate, audit resolution,
  adjusted testing, no-silence and adjusted Bayesian results, and `readout.json`
  under `~/projects/data/process_tracing/calibrations/source_silence/plan029_brumaire_v1/`.
- No synthesis, terminal review, report publication, or historical conclusion is in scope.

### Pre-Registered Readout

Allowed outcomes are `continue_to_representative_pilot`, `revise_contract`, or
`invalid_run`. Post-run inspection may describe candidate-specific failure
modes but may not relax the zero-invalid-update rule. Maximum spend is `$0.25`.
Any code or prompt change triggered by this output must be validated on a fresh
case; this held-out case cannot become its own proof.

An independent `eval-decision-signoff` is required before this probe changes the
roadmap or licenses a broader source-silence claim.

---

## Files Affected

- `docs/plans/029_representative_source_silence_calibration.md` (new)
- `docs/plans/CLAUDE.md` (update active bounded evaluation)
- `scripts/calibrate_source_silence.py` (new replayable isolated evaluator)
- `tests/test_calibrate_source_silence.py` (new deterministic controls)
- status/roadmap documents only after a completed and independently signed-off readout

---

## Required Tests

| Test | What it verifies |
|---|---|
| Frozen-input loader | Loads extraction, hypotheses, testing, priors, inference design, and covered sources without mutating the accepted result |
| Corruption control | Unknown source opportunity and stale candidate lineage fail before update |
| No-candidate path | Persists a valid zero-update readout without dispatching an unnecessary audit |
| Accepted-candidate path | Persists exact audit lineage and reconstructable with/without support |
| Authentic Luna Medium probe | Produces a complete shared-client trace within the pre-registered cap |

---

## Acceptance Criteria

- [x] Claim, case, controls, metrics, budget, and decision rule frozen before execution.
- [x] Replay script and deterministic controls pass.
- [x] Frozen input and packet hashes are persisted.
- [x] Authentic absence producer completes under Luna Medium.
- [x] Every numerical candidate is independently audited or no candidate exists.
- [x] Corruption control fails loud.
- [x] Readout records per-candidate disposition, cost, latency, and non-claims.
- [x] Independent eval sign-off accepts or rejects the decision evidence.

---

## Result

Authentic trace `plan029-brumaire-source-silence-transfer-v1` completed in one
successful Luna Medium call: 29,839 tokens, 17.259 seconds provider latency, and
`$0.00461425`. The producer returned four qualitative absence evaluations and
zero numerical source-silence candidates. All four findings identified source
universes absent from or incompletely represented in the accepted packet:
private civilian planning, comparative civilian/military documentation,
contemporaneous command records, or baseline military and legislative records.

The deterministic replay therefore retained the exact frozen testing artifact
and reproduced identical with/without-source-silence support:
`h1=0.179709`, `h2=0.400286`, `h3=0.183621`, and
`H0_residual=0.236385`. No audit call was needed because no numerical candidate
existed. The persisted readout is
`~/projects/data/process_tracing/calibrations/source_silence/plan029_brumaire_v1/readout.json`.
Its SHA-256 is `963666be05dc2cba0bf672a6c9e2cd907123ca3a0578787aff7ec71edee05ea5`;
the frozen execution manifest is
`c7a7d38c4ce8d4bb6945388639f895abee1bd659fa886ff9ff03054a83054ad2`.

**Decision:** `continue_to_representative_pilot`. This result establishes
restraint on one purposively selected real archival boundary case. It does not
establish representative calibration, frequency calibration, historical truth,
or general source-silence reliability.

## EVAL-DECISION SIGN-OFF

**Decision:** Continue from the isolated 18 Brumaire source-silence transfer
probe to a representative three-or-more-case pilot; make no broader
source-silence reliability claim.

**Eval:** commit `9aa268e43a231c3edabc6a4645de5c998a6a9d75` and artifacts
`~/projects/data/process_tracing/calibrations/source_silence/plan029_brumaire_v1/`.

**Verdict:** `SIGNED-OFF`

- **Gate 1 — validity: PASS.** A fresh verifier executed the 17 focused tests,
  deterministically replayed the persisted Plan 028 positive control, reproduced
  its accepted candidate and exact adjusted update, and verified the completed
  governed Brumaire trace, hashes, model, and reasoning policy.
- **Gate 2 — representativeness: PASS for the narrow continuation only.** The
  held-out Brumaire case covers the predeclared missing-source, weak-transmission,
  present-trace, and mixed-custody classes. A broader claim would fail this gate
  until the representative pilot completes.
- **Gate 3 — diagnosis: N/A.** The decision does not rest on a subpar score or a
  post-hoc instance explanation.
- **Gate 4 — generalization: N/A.** No fix followed observation of this case and
  no general performance claim is asserted.
- **Gate 5 — decision: PASS.** Re-execution confirmed 82 frozen evidence items,
  four qualitative findings, zero candidates, unchanged testing, and exact
  equality between counterfactual Bayesian artifacts. A representative pilot is
  the reversible next empirical step.

**Required before any broader claim:** complete and independently sign off the
predeclared representative three-or-more-case pilot; do not reuse Brumaire as
proof of a later fix.
