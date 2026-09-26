# Plan 050 — Romania replay and normal-entrypoint rerun (2026-09-25)

The Plan 046 Romania case was thought to exist only on the offline desktop. A
four-document Romania run is on this laptop:

- run: `~/projects/data/process_tracing/workbench/runs/run_20260817_025806_0fea/`
  (Romanian Revolution, December 1989; 4 sources; Luna, medium effort;
  mechanism audit `blocked` after the legacy repair, attempt 2)
- corpus: `~/projects/data/process_tracing/workbench/uploads/corpora/corpus_43e569eaf5864eaf82581604/`

Both were used read-only. Brian authorized these two live runs on 2026-09-25.

**Is it the same run Plan 046 used? Not confirmed.** Plan 046 names no run
ID. It describes "the retained four-document Romania run" that made 55 calls,
used 1,691,728 tokens and blocked at the mechanism boundary after repair. This
run matches on case, source count and where it stopped. The call and token
counts could not be checked: the local trace database
(`~/projects/data/llm_observability.db`) starts on 2026-09-11, and the
desktop's copy is not reachable. It is recorded here as "the laptop's
retained four-document Romania run". No other Romania run exists under
`workbench/runs/`.

## Run 1 — replay through the bounded path

- **Inputs** (sha256): `mechanism_trace_candidate.json`
  `c14f9bc4a53a98859e1d34a6a58d32889f3d2ee8655ee4fd7c7cb92b54585030`
  (identical to `mechanism_candidate_attempt_1.json`),
  `mechanism_audit_attempt_1.json`
  `9d679254e921de62a0d0bc001dac29a642de3b56d456f47649f4beff7578cea2`
  (reviewer: Luna), plus the run's saved extraction, hypotheses, partition,
  testing and discriminator files.
- **Command** (run twice, trace ids `-r1` and `-r2`, separate output dirs):

  ```bash
  python3 scripts/runtime/llm_client_runtime.py run scripts.run_plan046_bounded_mechanism_canary \
    ~/projects/data/process_tracing/workbench/runs/run_20260817_025806_0fea \
    --mode retained-first-audit --model openrouter/openai/gpt-5.6-luna \
    --trace-id plan050-romania-replay-20260925-r1 --max-budget 1 \
    --output-dir ~/projects/data/process_tracing/plan050-romania-replay-20260925
  ```

  Reasoning effort is fixed at medium inside the script. llm_client runtime
  `3da87cb10d38f66748668883f4ffdc669ce0d29f`.

**Frozen defects** (computed by `freeze_mechanism_defects` on the saved first
audit, no model call): 11 — 4 stage revisions (s1, s3, s4, s6), 3 transition
revisions (e1_2, e4_5, e5_6), 4 missing elements (elite replacement failure,
post-flight armed conflict, military facilitation, regional integration). 2
protected stages (s2, s5). The audit's s1 recommendation asks for a *split*,
which the targeted schema has no operation for (the "wrong if" condition in
Plan 050, Slice A).

**Result: failed before verification, twice.** Both repair calls were
rejected by schema validation, so no repaired trace and no verifier call
exist.

| Attempt | Calls | Cost | Error |
|---|---|---|---|
| r1 | 1 repair | $0.0106 | 2 errors: `edge_revisions[0,1].edge.hypothesis_ids` — "List should have at least 1 item" |
| r2 | 1 repair | $0.0054 | 11 errors, same field, on 3 edge revisions and on 8 edges of 4 stage insertions |

Token counts are not recorded for these failed calls in the trace database.
The repair call runs with `num_retries=0`, as in the Brumaire replay.

**Cause (read from the responses, not tested with a fix):**
`MechanismEdgeAssessment.hypothesis_ids` requires at least one hypothesis
(`pt/schemas.py`), and the targeted-repair prompt never says so. Luna leaves
it empty on `observed_sequence` edges, which is where the audit asks it to
weaken transitions to. The Brumaire replay did not hit this; Romania hit it on
both samples. A third identical attempt would give no new information, so it
was not run.

**Follow-up the same day: two fixes, three more replays (r3–r5).** The
cause above was then tested with a fix.

| Attempt | Code/prompt at the time | Calls | Cost | Outcome |
|---|---|---|---|---|
| r3 | prompt rule: every returned edge lists at least one hypothesis; revised edges keep theirs | 1 repair | $0.0100 | Schema passed. Rejected by code: `inserted stage s_regional_integration follows unknown stage s_military_facilitation` (a second new stage anchored on the first) |
| r4 | code: a new stage may follow another new stage from the same repair; anchor loops are rejected | 1 repair | $0.0103 | Rejected by code: the edge between the two consecutive new stages was supplied twice (once with each) |
| r5 | prompt: supply the edge between consecutive new stages once, with the later stage | 1 repair + 1 verify | $0.0232 | **Repair applied and passed every deterministic check**: 4 stage revisions, 3 edge revisions, 4 stage insertions (three consecutive, after s5), all edges carrying hypothesis IDs. The verifier call then failed schema validation: it returned `overall_assessment: "blocked"`, which must be at least 12 characters. No verdict exists. |

Outputs: `~/projects/data/process_tracing/plan050-romania-replay-{r3-hypids,r4-chained,r5-chained}-20260925/`
(`targeted_repair.json` in r5). Costs from `llm_observability.db`
(`llm_calls`, trace ids `plan050-romania-replay-20260925-r3…r5`). Tests:
`tests/test_mechanism_targeted_repair.py` (prompt contract; consecutive
insertion accepted; anchor loop and unknown anchor rejected — the two
insertion tests fail on the pre-fix code). The s1 *split* recommendation was
handled as a stage revision; whether that resolves it is the verifier's call,
which has not happened. Tuning stopped here rather than iterate further on
one stochastic sample.

**Checking-call fix, then r6–r7.** The verifier prompt told the model to
"return `accepted` … otherwise return `blocked`", but its response has no
outcome field (code derives the outcome), so r5's model put "blocked" into
`overall_assessment`. The prompt now says code decides the outcome and
`overall_assessment` is 1–3 sentences. Separately, in the normal route a
malformed verifier response used to escape unhandled and lose the repair; it
now blocks the audit with the repair and inventory written to disk
(`verification_failure`), like a rejected repair.

| Attempt | Calls | Cost | Outcome |
|---|---|---|---|
| r6 | 1 repair | $0.0046 | Rejected by code: the repair inserted 1 of the 4 missing stages and silently skipped the other three (`targeted repair leaves frozen defects unresolved`). Model non-compliance; the rule already exists. |
| r7 | 1 repair + 1 verify | $0.0190 | **Terminal verdict: `blocked`, 7/11 defects resolved, both protected stages (s2, s5) preserved.** All 3 transition revisions and all 4 missing stages resolved. The 4 unresolved defects are the stage revisions on s1, s3, s4 and s6; the verifier says each is still a composite that must be split (e.g. "s4 still combines Ceaușescu's flight with the subsequent state vacuum"). |

r7 is the Slice A *wrong-if* case: the targeted schema has no split
operation, so the model can only rewrite a composite stage, never divide it.
Per Plan 050 the fix is to add a split operation, not to fall back to full
regeneration. Outputs:
`~/projects/data/process_tracing/plan050-romania-replay-{r6,r7}-verifier-20260925/`
(r7: `summary.json`, `verification.json`, `targeted_repair.json`).

**Split operation, then r8–r9.** Added `stage_splits`: one flagged
composite stage becomes two or more consecutive parts. The first part keeps
the stage ID, so transitions into it are unchanged; code moves transitions
out of it to leave from the last part. The model supplies one edge per
consecutive pair of parts (`observed_sequence`/`unresolved_link` only).

| Attempt | Calls | Cost | Outcome |
|---|---|---|---|
| r8 | 1 repair | $0.0116 | **All 4 composite stages split** (s1, s3, s4, s6), plus 3 edge revisions and 4 insertions. Rejected by code: the edge joining two consecutive new stages was supplied with both, as two *different* claims (different evidence and reasoning) under one ID. Keeping one copy would drop evidence, so the rejection stands. |
| r9 | 1 repair | $0.0075 | Again all 4 splits used. Rejected by the trace integrity check: new stage `s2b_elite_replacement_failure` cites a prediction without listing that prediction's hypothesis. |

**Pattern across r1–r9.** The split closed the Slice A wrong-if gap: the
model now expresses every Romania defect. What still fails is compliance:
the one repair call breaks a *different* deterministic rule on most samples
(empty hypothesis lists, anchoring, duplicate edge, skipped defects,
prediction owners), and with exactly one attempt and no feedback, any one
slip ends the run. Only r7 got a verdict. The remaining lever is a design
choice for Plan 046's call ceiling: let the one repair see a deterministic
rejection once and correct it (+1 call), or keep one attempt and accept a
high rate of `blocked` on large inventories (11 defects here, 5 on Brumaire).

**Composition rules as validation, then r10: accepted.** The targeted
repair's composition rules (coverage, anchors, edge IDs, integrity) now run
as a validator on the model's response, so a broken rule is a validation
error that the shared client returns verbatim to the model inside the same
retry budget as a schema error. The normal route already allows
`MAX_RETRIES` (3) for the repair call; the replay script's
`--repair-num-retries` defaults to 0 and r10 used 1. The bounded route now
also blocks with lineage when the repair's retries run out (`LLMError`), not
only on a plain rule rejection.

| Attempt | Requests | Cost | Outcome |
|---|---|---|---|
| r10 | repair ×2 (first rejected: "mechanism trace contains disconnected stages"; retried with that text), verify ×1 | $0.0271 (repair $0.0131, verify $0.0140, as recorded) | **`accepted`: 11/11 defects resolved, both protected stages (s2, s5) preserved.** 4 splits (s1, s3, s4, s6), 4 insertions, 3 edge revisions; 14 stages. |

Run: `--repair-num-retries 1 --verifier-num-retries 1`, output
`~/projects/data/process_tracing/plan050-romania-replay-r10-rules-20260925/`.
One sample; the earlier runs show the per-sample slip rate is high, so the
retry is what made this pass, not a change in the model.

**Regenerated Terra baseline on this machine (fresh mode).** Plan 046's
Terra canary ran elsewhere (it is not in this laptop's `llm_observability.db`,
and the desktop was unreachable over SSH on 2026-09-25), so the baseline was
regenerated with the same model and effort: `--mode fresh --model
openrouter/openai/gpt-5.6-terra` (experimental allowlist, Medium effort),
`--repair-num-retries 1 --verifier-num-retries 1`.

- Fresh discovery audit froze **9 defects** (Plan 046 also froze 9): 4
  transition revisions, 3 missing stages, 2 stage revisions; 4 protected
  stages (s2, s3, s5, s6).
- Terminal: **`blocked`, 8/9 resolved**, all 4 protected stages preserved, 3
  semantic calls, $0.3831 (discovery $0.1603, repair $0.1081, verify $0.1147).
- The unresolved defect is s4 again: "Retain flight and state nonfunctioning
  as separate observed propositions". Terra split s1 with `stage_splits` but
  only *revised* s4, and the verifier caught it. Which operation a defect
  needs is currently prose in the requirement; see Plan 050 notes.

Output: `~/projects/data/process_tracing/plan050-romania-fresh-terra-20260925/`.

**Normal entrypoint, single-outcome research question (2026-09-25).** The
original question bundles two outcomes ("displacement of Ceaușescu *and*
provisional reorganization of political authority"); the partition auditor
rejected it three times as "not a singular, discriminating causal question",
and the automated partition repair cannot change a user-supplied question.
The reruns use "Why did the December 1989 challenge in Romania culminate in
the displacement of Ceaușescu?" with a copy of the source packet carrying the
same question (the CLI refuses a mismatch). Same corpus, inference design,
Luna Medium, `--mechanism-audit-route bounded`.

| Run | Calls | Cost | Outcome |
|---|---|---|---|
| singleq | 33 | $0.2765 | Partition accepted. Discovery audit cited an unknown evidence ID → crashed (no validation correction on the bounded route). Fixed: one discovery validation correction, then block. |
| r2 | 36 | $0.2966 | Discovery, repair and verification all ran; verification accepted. The published-record gate (PT-CONTRACT-005) then refused: an inserted edge was not cited by any verifier judgment. Fixed: the verifier is shown every added/changed object and an accepting answer must cite each (validation error otherwise). |
| r3 | 35 | $0.3014 | Blocked cleanly: every verifier retry cited `stage:s1`-style labels copied from the prompt's listing. Fixed: list plain IDs by kind. |
| r4 | 90 | $1.3764 | **Mechanism audit `accepted` on the normal route.** Run blocked later at the central claim review (76/82 claims grounded; 4 flagged claims are mechanism edge relationships, 1 comparative, 1 narrative). The terminal prose repair correctly refused the mechanism targets (PR #203 guard). Remaining gap: an audited repair path for mechanism prose flagged by the terminal review (PT-PORT-017). |

Outputs: `~/projects/data/process_tracing/plan050-romania-normal-singleq{,-r2,-r3,-r4}-20260925/`.

**Audited repair of flagged mechanism prose (PT-PORT-017), replayed on r4.**
On the bounded route, a claim-review round that flags stage or transition
prose now re-audits the accepted trace through the bounded protocol, with the
flagged claims as external constraints (frozen as defects if the audit judges
them unsatisfied), regenerates synthesis, and re-reviews with carry-forward.
Replayed on r4's saved blocked result with
`scripts/replay_terminal_claim_repair.py` (1 round, Luna Medium):
44 calls, $0.8106.

- The round ran without error. Its bounded audit was **accepted**: 9 constraints,
  7 judged already satisfied, 2 frozen and repaired, verification accepted.
- The original blockers cleared: the `edge_relationship_e2` overstatement and
  the comparative overstatement are no longer flagged.
- Still `blocked`: the repair split stage s6 and two of its **new** edges were
  judged `substantive_overstatement`. The other 9 flags are `composite_claim`,
  which does not block. A second round would target exactly those two; the
  default is 1 round, and live runs are now stopped by `llm_client`'s
  project monthly budget (see Plan 049).

Output: `~/projects/data/process_tracing/plan050-romania-terminal-mechanism-repair-r2-20260925/`.

**Compared with Plan 046's Romania result:**

| Measure | Plan 046 (fresh, Terra medium) | This replay (retained Luna audit, Luna medium) |
|---|---|---|
| Calls after construction | 3 (audit, repair, verifier) | 1 per attempt (repair only; failed) |
| Frozen defects | 9 | 11 |
| Resolved | 9/9 | not reached |
| Protected-stage regressions | 0 | not reached (no repaired trace) |
| Cost | $0.4226 | $0.0160 across both attempts |

The two are not the same test: Plan 046 ran a fresh discovery audit with a
different model, so its 9 defects are not these 11. Plan 046's own defect
kinds remain unknown here.

## Run 2 — rerun through the normal entrypoint

- **Command** (trace id `plan050-romania-normal-20260925`):

  ```bash
  C=~/projects/data/process_tracing/workbench/uploads/corpora/corpus_43e569eaf5864eaf82581604
  O=~/projects/data/process_tracing/plan050-romania-normal-20260925
  python3 scripts/runtime/llm_client_runtime.py run pt $C/assembled_corpus.txt \
    --output-dir $O --model openrouter/openai/gpt-5.6-luna \
    --mechanism-audit-route bounded \
    --research-question "$(cat $O/inputs/research_question.txt)" \
    --source-packet $C/source_packet.json \
    --inference-design $O/inputs/inference_design.json \
    --max-budget 2 --reasoning-effort medium \
    --model-justification "..." --trace-id plan050-romania-normal-20260925
  ```

  The research question and the `exploratory_full_corpus` inference design
  were copied from the original `run_config.json`. No theories file (none was
  used originally). Other settings are CLI defaults, which match the original
  where they apply (partition repair 2, prediction-audit attempts 0, terminal
  repair 1, per-call deadline 300 s). The original's
  `mechanism_reasoning_effort: high` has no CLI flag, so it was not
  reproduced.

**Result: blocked at the hypothesis partition gate (Pass 2.5), before
testing.** Exit code 1, with this error:

```
pt.pass_partition.PartitionBlockedError: Hypothesis partition blocked before Pass 3: research question is not a singular, discriminating causal question
```

| Partition attempt | Hypotheses | Research question adequate | Blockers |
|---|---|---|---|
| initial audit | 3 | no | question not singular; h1/h3 no valid contrast; h3 needs split/merge |
| automated repair 1 | 2 | no | question not singular |
| automated repair 2 | 2 | no | question not singular |

The repairs cleared the hypothesis blockers; the final audit calls the two
hypotheses "genuinely rival". The only remaining blocker is the research
question itself, which the run pins and the repair cannot change. The
original 2026-08-17 run judged the same question adequate (`overall_quality:
adequate`, no blockers). This is Known Blocker 1 in Plan 050 (rival
partition).

- **Calls:** 26 — 18 extraction inventory and grounding-repair calls, then
  structure, edges, one call under the bare run trace (hypothesis generation,
  by order), 3 partition audits and 2 partition repairs; none errored.
- **Tokens:** 673,831. **Cost:** $0.227 of the $2 cap.
- **Artifacts:** `partition.json`, `partition_resolution.json`,
  extraction checkpoints, `run.log`. No `result.json` or
  `result_blocked_prepublication.json` was written.

The mechanism audit, the bounded route and the PR #203 integrity gate were
**never reached**, so this run says nothing about them. `pt.export` and
`check_runs.py` were not run: there is no result file to load.

## Limits

- Identity with Plan 046's run is unconfirmed (see top).
- One sample of each partition audit. Whether this question passes the gate is
  a judge draw here: it passed on 2026-08-17 and failed three times today.
- The replay failure cause is read from the model's responses; no fix was
  made or tested in this change.

Output directories:
`~/projects/data/process_tracing/plan050-romania-replay-20260925/`,
`~/projects/data/process_tracing/plan050-romania-replay-r2-20260925/`,
`~/projects/data/process_tracing/plan050-romania-normal-20260925/`.
