# Plan #032: Theory-First Archival Source-Silence Evaluation

**Status:** Complete — valid evaluation; provisional decision rejected at sign-off
**Type:** evaluation
**Priority:** Critical
**Blocked By:** None
**Blocks:** any broader archival source-silence reliability or default-strength claim

---

## Decision And Claim

```text
claim:
  Across three pre-registered theory-first archival source-production classes,
  the current source-silence seam numerically updates only when a covered,
  admitted source was positioned to carry the exact predicted trace and an
  independent audit accepts the source-conditional likelihood vector.
decision:
  Retain the seam for a broader archival validation set, revise the contract,
  or acquire a more opportunity-rich case before making any stronger claim.
unit of analysis:
  Every producer absence evaluation, numerical source-silence candidate, audit
  judgment, accepted update, and no-silence sensitivity result in each case.
population and intended users:
  Theory-first historical process tracing over official meeting records,
  formal journals plus participant notes, and diplomatic/presidential records;
  causal researchers using the workbench.
baseline:
  Plan 028's accepted synthetic complete-record positive control, Plan 029's
  Brumaire archival restraint control, and Plan 030's exploratory restraint set.
minimum useful quality:
  Zero invalid numerical admissions; exact source/mode/corpus integrity; every
  accepted candidate has defensible source opportunity, complete audit custody,
  and reproducible with/without-silence support; every rejected or qualitative
  finding remains non-numerical.
continue / revise / stop rule:
  Continue to broader archival validation only with zero invalid admissions and
  at least one valid real-archival numerical admission. Revise on any invalid
  admission, stale audit, ungrounded source opportunity, or incorrect numerical
  mutation. If all three cases validly yield no numerical admission, retain
  restraint evidence but acquire a predeclared higher-opportunity archival case.
  Invalidate the run on runtime, trace, input, or aggregate-budget failure.
non-claims:
  This is not random sampling, frequency calibration, historical truth, a
  publication-quality prose evaluation, or evidence that source silence is
  world absence. Comparative support is not truth probability.
```

**Stage:** bounded pilot. The uncertainty is empirical: whether the implemented
source-opportunity and independent-audit boundary produces valid admissions or
restraint across genuinely theory-first real archival classes.

## System Under Test

- Repository: exact Plan 032 execution commit, recorded before dispatch.
- Shared client: manifest-pinned `llm_client` revision from
  `config/llm_client_runtime.json`, validated before the first call.
- Model: `openrouter/openai/gpt-5.6-luna` at Medium reasoning for producer and
  independent semantic-audit roles. This evaluates the current governed default,
  not a model comparison.
- Pipeline: theory-first pre-corpus hypothesis formulation, extraction,
  partition audit/repair, likelihood testing, discriminator audit, absence
  production and audit, deterministic comparative update, mechanism audit, and
  synthesis. Refinement, critic, and terminal central-claim review are disabled
  because they do not test the source-silence decision and would dominate cost.
- Priors: provenance-free uniform priors resolved by the pipeline. No external
  prior evidence is admitted.
- Repair limits: two partition repairs, zero discriminator re-elicitation, and
  one mechanism repair. These are operational execution bounds, not epistemic
  rules; exhaustion preserves the case as an observed failure.

## Frozen Case Set

| Case | Corpus SHA-256 | Packet sources | Production class |
|---|---|---:|---|
| Cuban Missile Crisis quarantine | `5050590a...c4fb` | 6 | executive meeting and national-security records |
| Federal Convention representation | `f4db32e6...a21b` | 6 | official journal plus participant notes |
| Truman recognition of Israel | `5432fc5b...5be8` | 5 | diplomatic, departmental, and presidential records |

The exact full hashes, source URLs, page selections, packet hashes, theory
hashes, and inference-design hashes are frozen in
`input_text/archival_validation/plan031_acquisition_manifest.json`. No source,
rival, test, or corpus correction is permitted after outputs are observed.
Farrand OCR errors remain visible and are a declared case limitation.

### Leakage And Selection Bias

- Plan 031 froze theories and packet tests before corpus assembly. The runner
  verifies those hashes before dispatch.
- Theory-first hypotheses are formulated from the frozen theory material and
  research question before corpus extraction; the generation view must contain
  no corpus evidence IDs.
- The cases are purposive and historically salient. They cover three official
  record-production classes but do not estimate prevalence or general accuracy.
- Manual source-catalog inspection informed case selection. No observed model
  output informed the frozen rivals or source set.
- Post-run prompt, case, or threshold changes are exploratory and require fresh
  held-out cases before affecting the decision.

## Controls And Failure Taxonomy

| Failure class | Control/readout | Severity | Disposition |
|---|---|---|---|
| Invalid admission from an unavailable/private channel | Packet opportunity and known-gap review for every candidate | Critical | `revise_contract` |
| Silence treated as world absence | Audit reasoning, report fields, and no-silence sensitivity | Critical | `revise_contract` |
| Theory/corpus leakage | Empty theory-first generation view and bound theory hash | Critical | `invalid_run` |
| Missing or stale source custody | Plan 031 manifest, packet-marker equality, source coverage, artifact hashes | Critical | `invalid_run` |
| Producer self-certification | Complete independent source-silence audit resolution bound to testing/extraction/source scope | Critical | `invalid_run` |
| False restraint failure | Retained Plan 029 boundary control and per-case rejected findings | High | `revise_contract` |
| False positive-control failure | Retained Plan 028 executable integrity replay | High | `invalid_run` |
| Corrupted corpus or contract | Deliberate hash/marker mutation must fail before dispatch | Critical | `invalid_run` |
| Provider/runtime/budget failure | Governed runtime validation, observed run, trace errors, admission cap | Operational | `invalid_run`; preserve partial artifacts |

## Metrics And Judgments

| Construct | Method | Threshold | Uncertainty | Failure action |
|---|---|---|---|---|
| Numerical validity | Inspect every candidate and accepted judgment against exact query, covered source, expected observability, inference mode, and vector direction | Zero invalid admissions | Report each candidate; no aggregate accuracy rate | Revise |
| Source opportunity | Independent evaluator classifies opportunity as defensible, borderline, or unsupported using packet and exact source excerpts | Every accepted candidate defensible | Reviewer disagreement retained for sign-off | Revise or acquire |
| Audit integrity | Execute hash-bound integrity reconstruction and deterministic update replay | Exact | None; deterministic | Invalidate |
| Restraint | Rejected/qualitative findings do not alter testing or support | Exact equality | None; deterministic | Revise |
| Sensitivity | Reproduce support with and without accepted source silence | Exact and case-visible | Per-case only | Invalidate |
| Operational custody | Full prompts, schemas, outputs, model, trace IDs, retries, cost, latency, tokens, and errors retained | Complete | Cost is descriptive | Invalidate if incomplete |

No averaged score can override a critical invalid admission. Small-sample results
are reported per case and by source-production class.

## Execution And Budget

- Valid recovery trace: `plan032-archival-source-silence-evaluation-v8`.
- Durable output root:
  `~/projects/data/process_tracing/calibrations/source_silence/plan032_archival_v8/`.
- Aggregate admission cap: `$5.00`, shared across every call in all three cases.
- Per-call hard timeout: 900 seconds.
- Cases run sequentially. Each completed result is written before the next case;
  a later failure cannot erase prior work. Partial pipeline artifacts and the
  observed trace remain durable on failure.
- Allowed provisional outcomes: `continue_to_broader_archival_validation`,
  `acquire_higher_opportunity_archival_case`, `revise_contract`, or
  `invalid_run`.
- The runner records exact repository/runtime/config revisions, case and
  contract hashes, results, candidate dispositions, no-silence deltas, and one
  aggregate readout. Rerunning into an existing output directory is forbidden.

### Invalid v1 execution and bounded repair

The first dispatch, trace `plan032-archival-source-silence-evaluation-v1`, is an
invalid operational run retained at `plan032_archival_v1/`. It stopped in the
first Cuban extraction before evidence testing because short official-record
headings cleared the active packet source after a canonical `[SOURCE id]`
boundary. The observed run is
`run_c7daef0182ea4f6d9b96e05c2e60d4f0`: five successful Luna Medium calls, zero
provider errors, 37,723 tokens, and `$0.010376005` total observed cost. No case
completed and no source-silence output was observed.

The v2 retry changes only deterministic source custody and failure diagnostics.
Canonical `[SOURCE id]` boundaries now retain custody through document and page
headings until the next canonical boundary; loose prose markers retain the
existing heading-reset safeguard. All three frozen corpora, packets, theories,
inference designs, model policy, semantic prompts, outcome thresholds, and case
order remain unchanged. A deterministic preflight finds zero chunks without an
unambiguous source across Cuban (11 chunks), Convention (39), and Truman (9).
Because v1 exposed no evidence-test or source-silence result, this repair does
not tune the evaluated semantic behavior. The immutable v1 trace remains part
of the operational readout; v2 uses a new trace and output root.

The repaired v2 run then completed Cuban theory formulation, 11 extraction
chunks, partition audit, all 12 likelihood-matrix chunks, lineage, and 69
discriminator-audit batches. It failed during batch 70 after four transport
attempts encountered connection reset, server disconnect, and local DNS
failure. Observed run `run_a098125be0fe45d5a0e82694237cf384` retains 106 calls,
one terminal LLM error, 1,526,223 tokens, and `$0.35059492` cost. The failure was
external transport, but it exposed an internal recovery defect: successful
within-case calls were observable yet could not be resumed.

v3 therefore uses exact-response resumption from v2. For each would-be v3 call,
the runner maps its trace suffix to v2 and reuses the response only when the
retained successful call has an intact shared-client fingerprint and exactly
matching task, model, system/user messages, Pydantic schema, Medium reasoning,
timeout, budget, temperature, token cap, and route justification, and the
stored response still validates. Every reuse is written to a durable ledger
with source call ID, fingerprint, and response hash. Contract drift fails loud;
a missing or failed source call dispatches live. Thus v3 reconstructs the exact
v2 analytical state, continues live at failed batch 70, and records both trace
families and their separate costs. The frozen cases and semantic decision rule
remain unchanged; this is workflow recovery, not output tuning.

The first recovery attempt, v3, stopped before dispatch or reuse because the
shared client's receipt query rejected its own retained 16-character schema
hash against a 64-character receipt constraint. The immutable v3 artifacts
record this adapter failure with zero LLM calls and zero spend. v4 preserves
the exact snapshot/fingerprint validation but resolves the successful call ID
directly from the shared observability database before loading the public call
record. This is a bounded workaround for the observed receipt-query defect; it
does not weaken the reuse contract or change semantic inputs.

v4 successfully reused all 105 valid v2 calls and completed live audit batches
70–86 with 17 new calls, zero terminal LLM errors, 197,435 tokens, and
`$0.05047345` cost. Deterministic materialization then rejected batch 72 because
one judgment combined `disposition=accepted` with
`basis=shared_compatibility`. The flat producer schema had described this as
invalid but did not enforce the cross-field relation until the final typed
model. The raw audit response now enforces coherent disposition, basis, and
failure-class combinations at the structured-call boundary. v5 uses ordered
resume sources v4 then v2: it reuses the 16 valid v4 batches and all earlier v2
calls, records batch 72 as rejected during resume validation, and re-dispatches
only that invalid call before continuing. This is schema enforcement of an
existing declared constraint, not a new substantive acceptance rule. Resume
validation found the same contradiction in retained v2 batch 42, so v5
regenerated both batches 42 and 72.

v5 then ran 18 complete-row consistency re-review batches. Despite the explicit
graph-coherence prompt, 23 evidence rows remained transitively inconsistent.
The prior implementation discarded the case at that point. v6 instead applies
the conservative structural disposition already implied by a failed audit:
after one independent re-review, every differential comparison in a still-
incoherent evidence row is rejected, classified as unsupported for numerical
admission, and flattened by the existing effective-testing builder. No ratio is
invented or strengthened. The raw judgments, re-review, affected evidence IDs,
and deterministic disposition remain auditable. v5 retained 20 new calls, zero
LLM errors, 850,007 tokens, and `$0.131453815` cost; v6 resumes them before
applying the conservative resolution and continuing to source-silence testing.

v6 completed the full Cuban pipeline with six new calls, zero LLM errors,
1,438,182 tokens, and `$0.26543572` cost. All six packet sources were present
and represented in extracted evidence; the theory-first generation view exposed
zero corpus evidence; and the case produced five qualitative absence findings
but zero numerical source-silence candidates. The runner then incorrectly
treated the complete `extraction_evidence_ids` custody registry as formulation
exposure. The authoritative exposure field is `visible_evidence_ids`, which is
empty. v7 corrects this post-run assertion, resumes the complete Cuban calls,
persists its valid restraint readout, and proceeds to the remaining cases.

v7 stopped before dispatch because the absence and synthesis stages legitimately
share the case-level trace ID; resume lookup saw multiple successful records
before distinguishing their tasks. v8 resolves source calls by exact trace and
exact task, then applies the unchanged fingerprint, messages, schema, policy,
and response-validation checks. v7 made zero LLM calls and incurred zero cost.

## Required Tests

- `tests/test_run_archival_source_silence_evaluation.py`
- `tests/test_acquire_archival_validation_cases.py`

## Acceptance Criteria

- [x] Claim, cases, controls, exclusions, decision rule, and budget frozen before dispatch.
- [x] Runner rejects changed contracts, changed case membership, existing outputs, and invalid configuration.
- [x] Retained controls and corruption control execute before paid calls.
- [x] Three theory-first cases execute under one aggregate cap with complete traces.
- [ ] Every candidate and non-admission receives a persisted source-opportunity disposition.
- [x] With/without-silence updates reproduce exactly for every completed case.
- [x] Independent `eval-decision-signoff` accepts or rejects the provisional decision.

The unchecked criterion is material. All 11 qualitative non-admissions retain a
producer-owned `would_be_extractable` judgment and acquisition target, but the
zero-candidate cases did not receive an independent case-level opportunity
adjudication. The sign-off therefore rejected the provisional diagnosis rather
than treating producer restraint as self-validating.

---

## Result

The completed Luna Medium evaluation is retained at
`~/projects/data/process_tracing/calibrations/source_silence/plan032_archival_v10/`.
Its readout SHA-256 is
`e36f52cc6898bc00c7aca2aa0cdb49a62797c48c1615e83b63640a74c45a23e9`;
the execution-manifest SHA-256 is
`be47915cfb8a16ebd06b33741ca46c2b3595e361f00eb0c05d152b242b299545`.

| Case | Evidence | Qualitative gaps | Extractable gaps | Numerical candidates / admissions | Support delta |
|---|---:|---:|---:|---:|---:|
| Cuban Missile Crisis quarantine | 175 | 5 | 5 | 0 / 0 | exactly zero |
| Federal Convention representation | 392 | 3 | 0 | 0 / 0 | exactly zero |
| Truman recognition of Israel | 104 | 3 | 2 | 0 / 0 | exactly zero |

All packet sources were present and represented in evidence (`6/6`, `6/6`, and
`5/5`), every theory-first formulation view exposed zero corpus evidence, and
all three cases completed their independent discriminator and mechanism audits.
The retained positive control reproduced one accepted numerical candidate and
its exact update; the boundary control reproduced zero update; and the corrupted
corpus control failed before dispatch.

The final v10 observed run is
`run_e1fbecf41a6743c483b6480fbd96a3ce`: 94 linked successful calls, zero terminal
LLM errors, 2,907,795 tokens, and `$0.661815505`. Exact recovery reused 291
fingerprint-, task-, model-, trace-, schema-, and response-hash-validated calls
with zero rejected v10 resume records. The retained lineage totals 9,982,246
tokens and `$2.05971336`, below the frozen `$5.00` aggregate cap even when prior
recovery traces are conservatively summed.

Two live recovery calls were operator-cancelled after wall-clock gaps and then
replayed exactly. This does not establish a timeout-enforcement defect: the
shared client distinguishes a 300-second stalled-call watchdog from the
pre-registered 900-second hard deadline, and environment scheduling gaps make
wall time insufficient to prove the hard deadline was breached. A later Truman
matrix call encountered temporary DNS resolution failure and succeeded under
the governed retry policy. Neither event changed semantic inputs or outputs.

The harness emitted the preregistered provisional branch
`acquire_higher_opportunity_archival_case`. That branch is retained as an
auditable output but is **not adopted as an eval-signed diagnosis**.

## EVAL-DECISION SIGN-OFF

**Decision reviewed:** adopt `acquire_higher_opportunity_archival_case` because
the three cases yielded no independently admissible numerical source-silence
admission.

**Eval:** commit `cf947f911b801a0000836d87538adab12a55b9a4` and artifacts
`~/projects/data/process_tracing/calibrations/source_silence/plan032_archival_v10/`.

**Verdict:** `REJECTED`

- **Gate 1 — validity: PASS.** A fresh verifier executed 17 focused tests,
  reproduced both retained controls and corruption rejection, matched all three
  result hashes and reconstructed readouts, verified complete source coverage
  and zero formulation leakage, and checked 94 live and 291 resumed calls
  against the observability database with zero resume mismatches.
- **Gate 2 — representativeness: FAIL.** The three cases were frozen before
  dispatch but remain a purposive, non-random set of one case per production
  class. There is no held-out replication within each observed restraint or
  failure class.
- **Gate 3 — diagnosis: FAIL.** The run establishes zero candidates, not why.
  Seven of 11 qualitative gaps were marked extractable, while the reasons for
  non-admission ranged from incomplete comparative measurement to partial
  observation and bounded-source gaps. No independent opportunity adjudication
  demonstrates that insufficient opportunity, rather than conservative
  production, caused the zero-candidate result.
- **Gate 4 — generalization: N/A.** No output-driven fix or performance gain is
  claimed; recovery changes only preserved exact work.
- **Gate 5 — decision: FAIL.** The harness reproduced the preregistered branch,
  but the decision cannot take effect as an eval-derived inference while the
  representativeness and diagnosis gates fail.

**Required next evidence:** independently adjudicate the 11 qualitative
non-admissions—especially the seven marked extractable—against exact packet
opportunities, preregister an opportunity measure, and add held-out replication
within the observed source-production/failure classes. Acquiring another case
remains permissible as a reversible first-principles research action, but not as
proof that this evaluation diagnosed insufficient source opportunity.
