# PR 26 Evaluation-Decision Sign-Off

**Decision:** Do not merge PR 26 yet. Retain it as a candidate because governed
run `run_20260804_154959_a970` did not satisfy the repository publication gate,
even though its synthesis prose was more compact.

**Evaluated revision:** `fc6bfd8`

**Verdict:** `REJECTED`

## Gate Evidence

| Gate | Result | Fresh verification |
|---|---|---|
| Validity | Fail | `make check` could not start because `.venv/bin/python` is absent from the worktree and no installed Python exposes the required pytest, Pydantic, and MyPy environment. Read-only inspection did reproduce 58 recorded calls, `$0.11003253`, no recorded call errors, completed synthesis, failed central review on `mrc_38d3359888fb08c28a272ace`, and absent `result.json`/`report.html`; that is tested-path evidence, not a known-good publication positive control. |
| Representativeness | Fail | SHA-256 inspection showed this run, `run_20260804_151638_e407`, and `input_text/benchmark/confound_planted.txt` use the same fixture (`b19d2799...70753be`). There is no held-out case for the terminal-repair failure class. |
| Diagnosis | Pass | Artifact inspection reproduced the retained `edge_e8.reasoning` qualification and the audit's exact unsatisfied constraint. Code inspection showed that accepted same-status edge reasoning is copied unchanged while deterministic critique application replaces reasoning only when weakening edge status. The bounded terminal path has no second replacement-DAG attempt. This is an accepted-status prose-revision boundary, not an isolated score. |
| Generalization | Fail | No held-out same-class live run or regression comparison exists. Both governed candidate runs use the same fixture. |
| Decision | Pass | The narrow no-merge decision follows the publication rule: central review failed and neither `result.json` nor `report.html` exists. It does not claim that the prompt is broadly better or worse. |

## Required Evidence Before Merge

Restore or identify the exact executable deterministic environment and rerun
`make check`; execute a known-good publication positive control; and use a
held-out same-class case before any semantic-improvement or generalization claim
drives merge. This rejected sign-off does not authorize merging. The saved
publication failure independently keeps the candidate unmergeable.

## Successor Evaluation Pre-Registration

Frozen before any successor LLM dispatch on candidate `72b6ec6`.

**Claim:** The independent mechanism auditor can now remove unsupported edge
reasoning through a typed `replacement_reasoning` field even when the accepted
edge status remains unchanged, without weakening the publication gate or
regressing an accepted result.

**Decision:** Merge PR 26 only if the exact deterministic build, known-good
publication control, development reproduction, held-out case, and independent
evaluation sign-off all pass. Any failed publication gate blocks merge; its
threshold will not be relaxed after inspection.

**Unit of analysis:** One complete governed source-bounded process-tracing run.
The intended population is single-case historical analysis that may require one
bounded terminal repair. This two-case PoC does not establish broad historical
validity, model superiority, or production-scale generalization.

### Frozen Cases And Controls

| Role | Input or artifact | Frozen expectation |
|---|---|---|
| Build adequacy | Candidate `72b6ec6` | `make check` passes. |
| Negative control | Focused same-status and terminal-constraint tests in `tests/test_mechanism_audit.py` | The typed replacement changes reasoning without changing status; an unsatisfied or mutated constraint still blocks. |
| Known-good positive control | `~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/result.json` and `report.html` | Current `make audit-result` accepts the already-published lineage. No LLM call. |
| Development reproduction | `input_text/benchmark/confound_planted.txt`, SHA-256 `b19d2799...70753be` | The governed Luna run publishes `result.json` and `report.html`; central review has zero rejected claims; if same-status edge prose needs revision, the exact audit-authored replacement appears in the retained correction lineage. |
| Held-out same-class case | `input_text/american_revolution/american_revolution.txt`, SHA-256 `ba7ec11e...5743b2` | A fresh governed Luna run publishes `result.json` and `report.html` with zero rejected central claims. This file was selected and hash-frozen without reading its content during this repair. |

Both live cases use `openrouter/openai/gpt-5.6-luna`, Medium base reasoning,
High independent mechanism audits, one mechanism replacement, one terminal
replacement, no discriminator re-elicitation, no refinement, a 300-second call
deadline, and a `$0.30` aggregate admission cap per run. The development
research question remains: “Did elite defection triggered by fiscal crisis or
popular mobilization primarily cause the collapse of the Veldoran regime in
1847?” The held-out question is: “Why did the American colonies achieve
independence from Great Britain?”

### Readout And Stop Rules

1. Stop before paid execution if build adequacy, negative controls, runtime
   binding, or the known-good positive control fails.
2. Run the development reproduction first. If it fails the repaired
   same-status prose boundary, exhausts its bounded repair, or does not publish,
   stop and revise; do not spend the held-out case.
3. If development passes, run the held-out case exactly once. Any missing
   component, budget exhaustion, provider failure, rejected central claim, or
   absent result/report makes the case invalid or failed and blocks merge.
4. Record exact prompts, schemas, raw/parsed outputs, trace IDs, retries, cost,
   timing, errors, stage artifacts, and source provenance through `llm_client`
   and the governed run directory. Reproduce the decision from saved artifacts.
5. Before merge, give these artifacts to a fresh verifier under
   `eval-decision-signoff`; self-attestation cannot authorize the decision.

### Pre-Dispatch Amendment

The first known-good positive-control execution on `72b6ec6` failed before any
successor LLM dispatch: the implementation also replaced `missing_test` on an
accepted same-status edge, so the historical accepted DAG no longer
reconstructed byte-for-byte. That behavior was outside the stated claim. Commit
`0dcbacd` narrows the applier to preserve existing missing tests on accepted
edges and permits only the typed reasoning replacement at unchanged status. A
new regression test covers the preserved field. The full gate now passes 779
tests with 3 skips, and the same known-good control again reports 100/100,
15/15, `core_ok=true`, and no issues. The case set, thresholds, model policy,
budget, and stop rules above are unchanged. Live evaluation is frozen at
`0dcbacd` plus this documentation-only amendment.

## Successor Evaluation Readout

The development reproduction passed. Governed run
`run_20260804_164644_3b49` published `result.json` and `report.html`; exhaustive
central review accepted all 58 claims. `make audit-result` reports 100/100
automated readiness, 15/15 methodology coverage, `core_ok=true`, 100/100 report
safety, and no issues. The run recorded 43 logical calls, one provider retry,
and `$0.063532135`; 42 calls used Medium and the independent mechanism audit
used High. That audit accepted in one attempt, weakened two edges, and returned
typed publication-ready replacement reasoning for both corrections.

The held-out case failed and therefore blocks merge. Governed run
`run_20260804_170226_57d9` used the distinct pre-registered American Revolution
source. Its two bounded partition repairs produced an adequate two-rival
partition; testing covered all 100 extracted evidence items after one matrix
validation repair. The High mechanism audit then required revision of one
conflated stage and insertion of two directly observed omitted stages. The
single allowed Medium DAG replacement failed client validation because edge
`e2` duplicated an evidence ID. Its one validation-repair response then failed
because stage `s3` duplicated `c04_evi_committee_membership_exclusion`. Neither
candidate entered the audit lineage. The run stopped at `mechanism_audit` with
no synthesis, `result.json`, or `report.html` after 25 logical calls, one
provider retry, and `$0.126776455`; 24 calls used Medium and one used High.

The pre-registered threshold is unchanged: a held-out run without a published
result and report is a failed case. No semantic-improvement or generalization
claim is licensed, and PR 26 remains unmergeable pending independent sign-off.

## Successor Independent Sign-Off

A fresh verifier independently reran the deterministic build, focused mechanism
tests, known-good audit, and both saved-run audits without making paid calls or
changing artifacts. It **SIGNED OFF** the bounded decision: do not merge PR 26
yet, but retain the candidate code. The verifier confirmed that the distinct
held-out case legitimately reached a material High audit, then failed the typed
boundary because the one replacement duplicated an edge evidence ID and its
validation repair duplicated the same evidence ID in a stage. No candidate
crossed Pydantic validation or entered synthesis.

All five decision gates passed for that conservative conclusion. This sign-off
supports only “held-out publication is not yet demonstrated”; it does not
authorize a broader quality, kill, production-readiness, or generalization
claim. Before merge, the duplicate-ID replacement class must be repaired and a
separately pre-registered representative held-out run must publish valid
`result.json` and `report.html` under unchanged gates.

The readout's 25 logical-call and `$0.126776455` total includes the malformed
audit response and successful provider retry. The verifier's narrower settled
request query counted 24 calls and `$0.12032766`; this accounting-scope
difference does not affect the gate or failure diagnosis.

## Duplicate-Reference Successor Pre-Registration

Frozen before any successor LLM dispatch on candidate `7add0bf`.

**Claim:** Order-preserving deterministic normalization removes only redundant
repetitions inside mechanism reference-ID lists, retains the raw and normalized
candidates for audit, and prevents that structural defect from consuming the
single semantic replacement attempt without weakening any semantic, grounding,
constraint-ledger, or DAG validation.

**Decision:** Merge PR 26 only if the exact deterministic build, known-good
publication control, fresh representative held-out publication, saved-trace
reproduction, and independent evaluation sign-off all pass. The earlier failed
American Revolution case will not be rerun or reclassified.

**Unit and scope:** One complete governed source-bounded process-tracing run.
This is an exploratory real-input probe of one structural failure class, not a
claim of broad historical validity, model superiority, or production-scale
generalization.

### Frozen Controls And Case

| Role | Input or artifact | Frozen expectation |
|---|---|---|
| Build adequacy | Candidate `7add0bf` | `make check` passes. |
| Positive control | `~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/result.json` and `report.html` | Current `make audit-result` remains 100/100, 15/15, `core_ok=true`, with no issues. No LLM call. |
| Negative control | `tests/test_mechanism_trace.py` duplicate-reference and invalid-DAG cases | A repeated ID is removed once in first-seen order with a raw/normalized audit artifact; duplicate transitions, unknown IDs, and other invalid structures still fail. |
| Fresh held-out case | `input_text/revolutions/chinese_revolution.txt`, SHA-256 `3b5a7e879c831446088f8187e4a0845fab9ca78da142723b52b89ba017523af5`, 52,058 bytes | A governed run publishes `result.json` and `report.html`; central review has zero rejected claims. The file was selected and hash-frozen by name, size, and absence from retained run metadata without reading its contents during repair. |

The held-out research question is: “Why did the Chinese Revolution culminate
in Communist victory in 1949?” The route remains
`openrouter/openai/gpt-5.6-luna`, Medium base and producer reasoning, High
independent mechanism audit, one mechanism replacement, one validation repair
inside that replacement, one terminal replacement, no discriminator
re-elicitation, no refinement, a 300-second call deadline, and a `$0.30`
aggregate admission cap.

### Readout And Stop Rules

1. Stop before paid execution if the exact runtime binding, build, focused
   negative controls, or known-good positive control fails.
2. Run the fresh held-out case exactly once. Missing components, exhausted
   budgets, provider unavailability, unresolved validation, rejected central
   claims, or absent result/report make the case invalid or failed and block
   merge.
3. A deterministic duplicate normalization is acceptable only when the saved
   artifact proves that each removed value was an identical repetition within
   one reference list and that first-seen order and every distinct ID remained
   unchanged. Any other automatic mutation invalidates the run.
4. Capture exact prompts, schemas, raw/parsed outputs, trace IDs, retries, cost,
   timing, errors, stage artifacts, source provenance, and normalization records
   through `llm_client` and the governed run directory. Reproduce the decision
   from saved artifacts.
5. Do not tune the prompt, case, question, thresholds, repair counts, or budget
   after dispatch. Any successor requires a new case and pre-registration.
6. Before merge, a fresh verifier must apply `eval-decision-signoff` to the
   complete evidence. Self-attestation cannot authorize merge.

## Duplicate-Reference Successor Readout

The deterministic repair passed the exact frozen controls. Candidate `7add0bf`
passed `make check` with 780 tests and 3 skips, MyPy, LLM-interface compliance,
Markdown links, and AGENTS sync. All 22 focused mechanism tests passed. The
known-good published-result control remained 100/100 automated readiness,
15/15 methodology coverage, `core_ok=true`, and issue-free.

The first launch of governed run `run_20260804_173016_4762` stopped at the local
model allowlist before any provider call. The observability database confirmed
zero calls and zero cost. The same frozen run then resumed after setting the
documented `PT_EXPERIMENTAL_MODEL_ALLOWLIST` to the already pre-registered Luna
route; no case, prompt, budget, repair count, or code changed.

The fresh held-out case failed before it reached the repaired mechanism
boundary. Extraction completed with 29 events, 214 evidence items, and 19
mechanisms; hypothesis generation produced three rivals, and partitioning
accepted all three rival pairs. Pass 3 then completed its 11 fixed matrix
batches but failed dependence-lineage validation. Each of the initial candidate
and two allowed repairs placed evidence already excluded by the exploratory
full-corpus exposure design back into the dependence model. The terminal
candidate still contained 17 excluded evidence IDs, so the testing stage failed
loud. Discriminator audit, update, mechanism, mechanism audit, synthesis,
central review, `result.json`, and `report.html` were never produced.

The run recorded 29 logical Medium calls, one provider-format retry, zero call
errors, and `$0.177258745`. It used no High audit call because mechanism review
was never reached. No deterministic duplicate-reference normalization was
needed or exercised live, so the new failure does not falsify that focused unit
behavior; it does fail the pre-registered representative publication gate.
The Chinese case will not be rerun, the repair budget will not be enlarged, and
PR 26 remains unmergeable pending independent sign-off.

## Duplicate-Reference Successor Independent Sign-Off

A fresh verifier **SIGNED OFF** the bounded decision to retain candidate
`7add0bf` without merging PR 26. It independently reran the 780-test build,
focused negative controls, and known-good audit; verified the frozen input hash
and pre-dispatch chronology; and reproduced the saved failure from observability
responses. All 214 extracted evidence IDs were formulation-exposed and
therefore excluded from updating, while the three bounded dependence-lineage
candidates included 31, 68, and finally 17 excluded IDs. None were unknown IDs.

All five integrity gates passed for the conservative decision. The fresh case
never reached mechanism tracing, so it supplies no live generalization evidence
for duplicate-reference normalization. Before merge, the excluded-evidence
dependence-lineage failure requires a separate repair and a newly pre-registered
representative case must reach the mechanism boundary, pass terminal review,
and publish valid `result.json` and `report.html` under unchanged gates. The
sign-off does not authorize merging or any broader quality claim.

## Exclusion-Ordering Successor Pre-Registration

Frozen before any successor LLM dispatch on candidate `7807388`.

**Claim:** Applying the no-double-use exclusion plan before fresh dependence
source/hierarchy validation prevents excluded group membership from consuming
semantic repair attempts, while retaining every eligible member in order and
continuing to reject unknown IDs, invalid active hierarchies, and corrupted
cached artifacts.

**Decision:** Merge PR 26 only if the exact deterministic build, known-good
publication control, one final fresh representative held-out publication, saved
trace reproduction, and independent evaluation sign-off all pass. The American,
Chinese, and development cases will not be rerun. If this case fails, stop the
boundary-by-boundary successor loop and return to initiative-level roadmap
reassessment rather than immediately patching another failure.

**Unit and non-claims:** One governed source-bounded process-tracing run. This
is a final exploratory integration probe after two focused structural repairs;
it cannot establish broad historical validity, model superiority, production
scale, or an academic-quality argument grade.

### Frozen Controls And Case

| Role | Input or artifact | Frozen expectation |
|---|---|---|
| Build adequacy | Candidate `7807388` | `make check` passes. |
| Positive control | `~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/result.json` and `report.html` | Current `make audit-result` remains 100/100, 15/15, `core_ok=true`, with no issues. No LLM call. |
| Negative controls | `tests/test_pipeline_integration.py` exclusion/hierarchy cases and `tests/test_mechanism_trace.py` duplicate-reference cases | Full-corpus excluded lineage completes without a repair; active invalid structures and cached excluded membership still fail; duplicate normalization remains audited. |
| Saved-response replay | Three Chinese lineage responses in `llm_observability.db` | Their 47, 68, and 17 excluded memberships normalize to zero eligible memberships without provider calls. |
| Final fresh held-out | `input_text/revolutions/haitian_revolution.txt`, SHA-256 `585a2829f5bb348aed9c696ca38220c3fb8e990366906218fe59597e86813678`, 62,340 bytes | A governed run publishes `result.json` and `report.html`; central review has zero rejected claims. The file was selected and frozen by name, size, hash, and absence from retained run metadata without reading its content during repair. |

The research question is: “Why did the Haitian Revolution succeed in ending
French colonial rule?” The route remains `openrouter/openai/gpt-5.6-luna`,
Medium base and producer reasoning, High independent mechanism audit, one
mechanism replacement, one validation repair inside that replacement, one
terminal replacement, no discriminator re-elicitation, no refinement, a
300-second call deadline, and a `$0.30` aggregate admission cap.

### Frozen Readout And Stop Rules

1. Stop before paid execution if runtime binding, build, negative controls,
   saved-response replay, or the known-good positive control fails.
2. Execute the Haitian case exactly once. Missing components, exhausted budget,
   provider unavailability, unresolved validation, rejected central claims, or
   absent result/report make the case invalid or failed and block merge.
3. Preserve exact prompts, schemas, raw/parsed outputs, trace IDs, retries, cost,
   timing, errors, stage artifacts, source provenance, and deterministic
   normalization records through `llm_client` and the governed run directory.
4. Do not alter the case, question, code, thresholds, route, budget, or repair
   counts after dispatch. No previously failed held-out case may be resumed.
5. A fresh verifier must apply `eval-decision-signoff` before any merge decision.
6. Any failure ends this successor sequence and triggers roadmap reassessment;
   it does not authorize another immediate paid repair-and-rerun cycle.

## Exclusion-Ordering Successor Readout

The deterministic controls passed on behavioral revision `7807388`: `make
check` reported 781 tests passed and 3 skipped with MyPy and repository
validators clean; four focused negative controls passed; all three saved Chinese
lineage responses normalized to zero eligible groups; and the known-good
published result remained 100/100, 15/15, `core_ok=true`, and issue-free.

Final held-out run `run_20260804_180031_ce65` exercised the repaired boundary on
the distinct Haitian Revolution source. Extraction produced 27 events, 233
evidence items, and 22 mechanisms. Three rivals and all three rival pairs passed
partitioning. Testing completed all 12 matrix batches, then correctly reduced
the full-corpus lineage to zero dependence groups with all 233 items excluded
from updating and no lineage repair. Discriminator audit, absence, deterministic
update, and the initial Medium mechanism candidate all completed.

The first High mechanism audit required revision of an unsupported profitability
description and insertion of two directly observed omitted stages. The single
Medium replacement passed domain validation without a duplicate-reference
repair and satisfied every inherited constraint. Its High re-audit nevertheless
required material revision of two new statements: `s6` overgeneralized a
geographically limited slavery instruction and reversed which force withdrew
after siege shortages; `s7` attributed acceptance of surrender arrangements to
Christophe without cited evidence. The bounded mechanism replacement was spent,
so the run failed loud at mechanism audit. Synthesis, central review,
`result.json`, and `report.html` were not produced.

The run recorded 38 logical calls, one successful transient provider retry,
zero recorded call errors, and `$0.29018875`. The pre-registered publication
gate failed. No case will be rerun and no immediate successor patch is
authorized; this sequence now returns to roadmap reassessment pending fresh
independent sign-off.

## Exclusion-Ordering Successor Independent Sign-Off

A fresh verifier **SIGNED OFF** the bounded decision to retain behavioral
revision `7807388` without merging PR 26, end the immediate repair-and-rerun
sequence, and return to initiative-level roadmap reassessment. It independently
reran the full build, seven focused controls, known-good audit, runtime check,
saved Chinese response replay, input hash/provenance checks, and Haitian
artifact validation.

The verifier confirmed that the exclusion-ordering fix generalized only within
its deterministic boundary: all 233 Haitian evidence items were exact neutral
exclusions, zero dependence groups survived, and no lineage repair was called.
It also reproduced the terminal mechanism failure and confirmed the candidate
and critique hashes agree. All five integrity gates passed for the conservative
decision. This sign-off does not authorize merging, another immediate paid
successor, production readiness, broad historical validity, model superiority,
or academic-quality claims.
