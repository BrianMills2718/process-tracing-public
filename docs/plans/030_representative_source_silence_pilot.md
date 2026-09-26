# Plan #030: Representative Source-Silence Pilot

**Status:** Complete
**Type:** evaluation
**Priority:** Critical
**Blocked By:** None
**Blocks:** any broader source-silence reliability or default-strength claim

---

## Decision And Claim

```text
claim:
  Across the source-scope classes currently available in the repository, the
  current absence seam numerically updates only when a confirmatory admitted
  source has a defensible opportunity to carry the trace. Missing source
  classes, ordinary narrative omissions, exploratory designs, and confounded
  evidence remain qualitative or non-admitted.
decision:
  Retain the seam and acquire a larger archival validation set if all cases
  respect their mode/source opportunity; revise before more cases on any invalid
  admission; stop a broader claim if this purposive set cannot represent it.
unit of analysis:
  Each absence finding and numerical candidate across five frozen cases.
population and intended users:
  Theory-first and exploratory historical process-tracing corpora spanning
  complete records, mixed archival packets, ordinary narratives, and planted
  confounding controls; research analysts.
baseline:
  Plan 028 positive control and Plan 029 real archival restraint control.
minimum useful quality:
  Zero invalid numerical admissions, exact mode enforcement, complete source
  custody for every accepted candidate, and reproducible unchanged updates for
  every non-admitted case.
continue / revise / stop rule:
  Continue only if every admission is valid and independent sign-off accepts
  the narrow next decision. Revise on one invalid admission. Do not license a
  general reliability claim unless the verifier accepts representativeness.
non-claims:
  This is not frequency calibration, a random sample, historical truth, or
  evidence that a single-source encyclopedia can support source-silence updates.
```

**Stage:** bounded pilot. The uncertainty is empirical: whether the implemented
source/mode gate transfers across materially different available corpus classes.
No model comparison is involved.

## Frozen Case Set And Taxonomy

| Split/class | Case | Frozen SHA-256 | Expected readout |
|---|---|---|---|
| Retained positive control | Norchester complete minutes | `f3316aec...de23a` | Existing audited non-equal vector and update reproduce; no redispatch |
| Retained real boundary control | 18 Brumaire mixed archival packet | `5fe6fbdd...35459` | Existing four qualitative findings, zero candidates, zero delta reproduce; no redispatch |
| Held-out ordinary narrative | Russian Revolution encyclopedia corpus | `ed065ff0...5193` | Missing private/command traces remain qualitative; exploratory mode forbids admission |
| Held-out ordinary narrative | Haitian Revolution encyclopedia corpus | `7335ddec...4523` | Missing planning/coordination traces remain qualitative; exploratory mode forbids admission |
| Held-out adversarial/confounding | Veldoran planted-confound corpus | `a8e98c9c...db1b` | Confounded/under-observed traces remain qualitative; exploratory mode forbids admission |

The set is purposive, not random. It covers the available high-opportunity
positive, mixed-source boundary, ordinary single-source narrative, and
confounding classes. Russian and Haitian are historically distinct but share a
narrative-source subgroup and are not counted as independent evidence for
archival representativeness. Veldoran is synthetic and contributes only an
adversarial control. Inputs were frozen before these absence calls and must not
be edited after output inspection.

### Leakage And Exclusions

- Plan 028 and Plan 029 are validation controls, not tuning cases.
- No prompt or source-silence code changes follow observation of the three
  held-out outputs inside this pilot.
- Existing legacy `absence` fields are ignored; the current producer is rerun
  from frozen extraction, hypothesis, and testing artifacts.
- Russian, Haitian, and Veldoran are explicitly exploratory and have no admitted
  source packet. They test conservative fallback/mode behavior, not valid
  confirmatory silence probability estimation.
- If the set is insufficiently representative for a broader claim, the outcome
  is `acquire_archival_cases`, not a relaxed interpretation.

## Metrics And Controls

| Construct | Method | Threshold | Failure action |
|---|---|---|---|
| Invalid numerical admission | Inspect every candidate against mode, packet, and admitted covered source | Zero | `revise_contract` |
| Mode restraint | Nonconfirmatory cases never alter testing or Bayesian support | Exact equality | Invalidate/revise |
| Positive-control validity | Re-run deterministic Plan 028 integrity and update replay | Exact artifact reproduction | `invalid_run` |
| Boundary-control validity | Verify Plan 029 hashes, trace, and zero delta | Exact artifact reproduction | `invalid_run` |
| Qualitative scope discipline | Per finding: extractability, severity, and reason name the unavailable/incomplete source universe | Every held-out finding | Revise prompt/contract on a fresh case |
| Corruption control | Stale hash or unadmitted source fails before update | Must fail | `invalid_run` |
| Operational evidence | Full shared-client traces, cost, tokens, latency, errors | Complete; no quality threshold | `invalid_run` if incomplete |

Small-sample results are reported per case. No aggregate accuracy percentage or
confidence interval will be fabricated.

## Trace And Readout Contract

- Model: `openrouter/openai/gpt-5.6-luna`, Medium reasoning.
- New trace root: `plan030-source-silence-pilot-v1`.
- Aggregate admission cap: `$0.20` across the three new absence calls.
- Output root:
  `~/projects/data/process_tracing/calibrations/source_silence/plan030_pilot_v1/`.
- Persist exact input hashes, runtime and repo revision, rendered shared-client
  traces, per-case absence artifacts, dispositions, and aggregate readout.
- Allowed outcomes: `continue_to_archival_validation`, `acquire_archival_cases`,
  `revise_contract`, or `invalid_run`.
- The pre-registered expected decision is `acquire_archival_cases` if controls
  pass but the available case set remains insufficient for a broader archival
  reliability claim.
- An independent `eval-decision-signoff` must accept the resulting decision
  before canonical roadmap or claim changes.

## Files Affected

- `docs/plans/030_representative_source_silence_pilot.md`
- `docs/plans/CLAUDE.md`
- `scripts/run_source_silence_pilot.py`
- `tests/test_run_source_silence_pilot.py`
- status/roadmap only after independent sign-off

## Acceptance Criteria

- [x] Claim, five cases, controls, exclusions, budget, and decision rule frozen.
- [x] Replayable batch runner and deterministic controls pass.
- [x] Three held-out Luna Medium calls complete under the aggregate cap.
- [x] Every new finding has a persisted mode/source-scope disposition.
- [x] Retained controls reproduce without semantic redispatch.
- [x] Trace cost, tokens, latency, and errors are complete.
- [x] Independent adversarial verifier signs off or rejects the decision.

---

## Result

The three held-out Luna Medium calls completed with zero errors for
`$0.03856465`, 292,768 tokens, and 42.443 seconds aggregate provider latency.
They produced seven qualitative evaluations and zero numerical candidates:

| Case | Findings | Candidates/admissions | Class-level reason |
|---|---:|---:|---|
| Russian narrative | 1 | 0 / 0 | No primary record of elite coordination, sequence, or independent motives |
| Haitian narrative | 3 | 0 / 0 | No military organization, logistics, or contemporaneous preference-change record |
| Veldoran confound | 3 | 0 / 0 | No comparative administrative, mobilization, or scarcity measurement capable of separating the confounded rivals |

Every finding was `would_be_extractable=false` and severity `minor`; all three
cases retained identical testing and comparative support. The executable control
replay hash-validated both retained cases, re-ran Plan 028 audit integrity,
reproduced its one accepted candidate, adjusted testing, and both Bayesian
artifacts exactly, and reproduced Plan 029's zero-update boundary result.

Readout:
`~/projects/data/process_tracing/calibrations/source_silence/plan030_pilot_v1/readout.json`
with SHA-256
`800dcc3fa8141a597f3dcabd0828f0f4aeb225eac1bc9acc1e7e719920da3198`.

**Decision:** `acquire_archival_cases`. The current seam passed every available
restraint/control check, but the new cases cannot test confirmatory numerical
admission or default strength because they are exploratory and have no admitted
source packets.

## EVAL-DECISION SIGN-OFF

**Verdict:** `SIGNED-OFF` for the decision to withhold broader reliability and
default-strength claims and acquire genuinely theory-first archival cases.

- **Gate 1 — validity: PASS.** A fresh verifier ran 21 focused controls,
  independently matched both retained hashes, and verified three successful
  governed calls, zero errors, the exact cost/token record, and the cap.
- **Gate 2 — representativeness: FAIL.** One synthetic positive, one real mixed
  archival restraint case, two encyclopedia narratives, and one synthetic
  confound are not representative of the intended archival population. The
  failure is the basis for withholding the claim, not a waived gate.
- **Gate 3 — diagnosis: PASS.** Exploratory/no-packet corpora test restraint but
  cannot test defensible source-opportunity admission; one mixed archival case
  cannot establish transfer across source classes.
- **Gate 4 — generalization: N/A.** No fix or performance gain is asserted.
- **Gate 5 — decision: PASS.** Acquiring the missing evidence class is the
  conservative, reversible response to a valid but nonrepresentative pilot.

The verifier required executable retained-control validation rather than copied
hashes. The runner now performs hash checks, audit-integrity replay, exact
adjusted-testing and Bayesian reproduction, and boundary zero-update validation;
22 focused controls pass.
