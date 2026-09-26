---
plan_id: "process_tracing#51"
dependencies: []
dependencies_reviewed: "2026-09-24"
---
# Plan #051: Bounded Terminal Claim Repair In The Normal Route

**Status:** Complete (2026-09-24). Slice A merged in PR #197. The canary accepted after one round. `make check` still has 7 failures that predate this plan; see Acceptance Criteria.
**Type:** implementation
**Priority:** Critical
**Blocked By:** None
**Blocks:** Plan 047 (the CONTROL-002 blind run enables central claim review; without this plan it can end `blocked_publication` after most of its budget is spent)

---

## Decision And Order

Brian, 2026-09-24, approved adding a bounded repair at the central-claim-review
gate before the CONTROL-002 blind run. The ordered path is now:

1. **this plan:** bounded terminal claim repair in the normal route;
2. **Plan 050:** targeted mechanism repair, then Plan 046's bounded audit in the normal route;
3. **Plan 049:** CONTROL-002 bounded Luna recovery;
4. **Plan 047:** CONTROL-002 blind run, hash freeze, Toman comparison;
5. **Plan 048:** source-steppable demo UI.

This plan goes first because it is mostly wiring of code that already exists,
and because a real blocked result from 2026-09-23 is on disk as its canary.

**What would show this order was wrong:** the PsychosisBank canary below needs
more than two repair rounds, or a round re-reviews targets that were entailed
and unchanged (carry-forward not applying). Then stop, record the blocker here,
and return to Plan 050 first.

---

## Gap

**Current:** The normal pipeline route (`pt/pipeline.py:2134-2148`, used by
`pt/cli.py` and by the Mixed Methods Workbench) has **no repair at the
central-claim-review gate**. A blocked review writes
`result_blocked_prepublication.json` and raises. On 2026-09-23 the
PsychosisBank run ended there: 56 claims, 51 grounded, 1 fabricated
(`stage_s4_c1`, "AdminView creation received NIH FAIR grant funding"), 2
substantive overstatements, 2 composite.

**The repair already exists, on two other routes.** Reviewed 2026-09-24:

- `pt/pass_terminal_prose_patch.py` (2026-08-04): hash-bound rewrite of only
  the prose targets named by failed claims (stage descriptions, edge
  reasoning/relationship, verdict reasoning, comparative analysis, narrative
  paragraphs).
- `pt/frozen_terminal_repair.py` — `run_frozen_terminal_repair(...,
  surgical_synthesis_repair=True, initial_review=review)`: builds the repair
  plan from the failed claims (`build_terminal_repair_plan`), applies the prose
  patch, re-runs the review with **carry-forward**.
- `pt/pass_central_claim_review.py:1736-1800` — carry-forward: a target whose
  text, evidence, and dependencies are unchanged and whose prior claims were
  all entailed is reused (`judgment_origin: carried_forward`) instead of being
  re-judged. Live evidence that it works: Haitian calibration 2026-08-05,
  `terminal_final_v6b`: 44 carried, 3 fresh, `accepted`.
- `pt/trace_host.py:1710-1912` — the hosted route runs this as a loop of at
  most `terminal_repair_attempts` rounds (default 1, max 3), passing the
  blocked review as `initial_review` each round.
- `scripts/repair_frozen_terminal.py` — standalone operator entrypoint.

**Why the Brumaire repair did not converge (the real history of this gate).**
`~/projects/data/process_tracing/runs/18-brumaire-refresh-20260818-repaired-round{B..Q2}`
holds 28 rounds over 2026-08-18 → 08-20. Read on 2026-09-24:

- 26 of 28 rounds ran with `initial_review: None`. Every review target
  (27 of them) was judged fresh, every round. The two rounds that passed an
  initial review had a changed mechanism trace, so nothing qualified to carry.
- In 13 of 15 rounds that produced a review, targets that had **passed the
  previous round and were not touched by the patch** came back blocked
  (1 to 11 per round; e.g. round N blocked `comparative` and `verdict_h3`,
  both accepted in round M and not in N's directives).
- The script's own guard comment records the cost: 13 back-to-back rounds at
  full review price, about $42 in one hour.

So the gate's non-convergence was the same shape Plan 046 fixed for the
mechanism audit: an open-world re-review after each repair, with a reviewer
that judges unchanged text differently from run to run. The closed-world
mechanism (carry-forward) existed but was not used. Round Q2 finally accepted
after seven directives and a fresh full review.

**Target:**
- **A. Normal-route repair loop.** After a blocked review, `run_pipeline`
  runs at most `terminal_repair_attempts` rounds (default 1; CLI flag
  `--terminal-repair-attempts`, 0 disables). Each round: build the plan from
  the failed claims, surgical synthesis-only prose patch (no mechanism
  regeneration, no re-synthesis), re-review with the blocked review as
  `initial_review`. Carry-forward is mandatory on the normal route, not
  optional: a round in which an unchanged, previously entailed target is
  judged fresh fails deterministic validation. After the last round, a
  still-blocked review ends exactly as today (`result_blocked_prepublication.json`,
  raise). The loop is shared with `pt/trace_host.py`, not a second copy.
- **B. Canary.** Replay the retained 2026-09-23 PsychosisBank blocked result
  (Workbench `examples/runs/psychosisbank-synthesis-20260923/pt-generated/result_blocked_prepublication.json`)
  through the new loop with one round. Expected: five targets patched,
  the other 51 carried, terminal `accepted` or `blocked` with the failed
  claims named. Record calls, tokens, cost, and `judgment_origin` counts.
- **C. CONTROL-002 default.** Plan 047's A3 contract sets
  `terminal_repair_attempts: 1` on the normal route.

**Why:** Without this, the blind run has a known way to fail that measures
nothing about the analysis. With it, the gate has the same shape as the
mechanism audit after Plan 046: one open-world judgment, frozen; one bounded
repair; closed-world re-check; accept or block.

**Known limitation, not fixed here:** the reviewer's instability on unchanged
text is hidden by carry-forward, not removed. Whichever way the first judgment
lands is kept. Plan 046 recorded the same limit ("judge sensitivity") for the
mechanism audit. Plan 047's external comparison is where it gets measured.

---

## References Reviewed

- `pt/pipeline.py:2074-2148` — review call and blocked-publication exit
- `pt/frozen_terminal_repair.py:168-212,358-640` — plan builder, surgical repair, re-review, blocked raise
- `pt/pass_terminal_prose_patch.py:175-350` — target selection, apply, run
- `pt/pass_central_claim_review.py:1583-1800` — `target_ids`, `carry_forward`, manifest `judgment_origin`
- `pt/trace_host.py:1700-1912` — hosted loop, `terminal_repair_attempts`, `initial_review=review`
- `scripts/repair_frozen_terminal.py:30-80` — full-review cost guard and the $42 incident note
- `docs/plans/021_frozen_terminal_claim_block_repair.md`, `022_*`, `024_*` — origin of the terminal-only repair
- Brumaire rounds B..Q2 (`terminal_repair_provenance.json`, `central_claim_review.json`) — evidence above
- Workbench `examples/runs/psychosisbank-synthesis-20260923/pt-generated/` — canary input

## Files Affected

Expected; confirm when implementing:

- `pt/pipeline.py` (modify: repair loop after blocked review; `terminal_repair_attempts` parameter)
- `pt/cli.py` (modify: `--terminal-repair-attempts`)
- `pt/trace_host.py` (modify: call the shared loop instead of its inline copy)
- a small shared module for the loop if extraction from `trace_host` needs one (create)
- `pt/pass_central_claim_review.py` (modify: deterministic check that qualifying targets were carried)
- `tests/` (create: loop bounds, carry-forward enforcement negative test, blocked exit unchanged, CLI flag)
- `docs/plans/047_*` A3 contract (modify: `terminal_repair_attempts: 1`)

## Plan

### Slice A — shared bounded loop on the normal route

1. Lift the round loop out of `pt/trace_host.py` into one function that takes
   the in-memory `ProcessTracingResult`, the blocked review, `attempts`, and
   the model/trace settings, and returns the final review plus per-round
   artifacts. `trace_host` calls it; behaviour there is unchanged.
2. Call it from `run_pipeline` when the review is blocked and
   `terminal_repair_attempts > 0`. Synthesis-only surgical repair; mechanism
   trace and audit resolution are carried unchanged.
3. Enforce carry-forward: after each re-review, every target that is unchanged
   and was entailed before must have `judgment_origin == "carried_forward"`;
   otherwise raise with the target IDs. A negative test feeds a review with a
   fresh judgment on such a target and proves the raise.
4. Keep the blocked exit identical after the last round.

### Slice A — as built (2026-09-24)

- `pt/frozen_terminal_repair.py::run_bounded_terminal_claim_repair` is the
  in-memory loop: at most `attempts` rounds, each one
  `build_terminal_repair_plan` → `run_frozen_terminal_repair(...,
  surgical_synthesis_repair=True, initial_review=<previous round's review>)`.
  A still-blocked round now raises the typed `TerminalRepairBlocked` (a
  `ValueError` subclass carrying the patched candidate and its review), so the
  next round starts from exactly that state without reading disk. Any other
  round failure stops the loop and is returned as `failure`, keeping one
  blocked exit.
- `run_pipeline(terminal_repair_attempts=1)` and CLI
  `--terminal-repair-attempts` (default 1) call it after a blocked review.
  Round artifacts: `terminal_repair_<n>/`, plus
  `central_claim_review_initial.json`; `central_claim_review.json` holds the
  final review. `0` leaves the old path untouched (the existing blocked-exit
  test now runs with `terminal_repair_attempts=0`).
- Carry-forward is enforced inside `run_central_claim_review` itself
  (`require_carry_forward_applied`), so every route that re-reviews with a
  baseline gets it, including `trace_host`. A target whose text is unchanged,
  whose prior claims were all entailed, and whose cited inputs are
  byte-identical must come back `carried_forward`, or the review raises with
  the target IDs. Negative test:
  `test_re_review_rejects_fresh_judgment_on_unchanged_entailed_target`
  (replays the Brumaire shape: a round directory already holding fresh
  judgments). Verified to fail with the check disabled.
- **Deviation from step 1:** `trace_host` keeps its own disk-resumable loop.
  It resumes rounds from persisted artifacts and uses full-DAG replacement
  with cumulative directives when a round names mechanism targets; moving it
  onto the in-memory loop would change hosted behaviour, which step 1 forbids.
  Both routes share the round core (`build_terminal_repair_plan`,
  `run_frozen_terminal_repair`) and the carry-forward enforcement, so the
  property that failed at Brumaire cannot drift between them. The first
  acceptance criterion is met in that form.

### Slice B — canary

1. Replay the PsychosisBank blocked result with one round. Record the round's
   calls, tokens, cost, patched targets, carried count, terminal status.
2. If blocked: name the still-failing claims; do not add a round.

### Slice B — result (2026-09-24)

The review was accepted after one round. Evidence:
[`docs/evaluations/plan051_psychosisbank_canary/`](../evaluations/plan051_psychosisbank_canary/README.md).
Exactly the 3 targets named by failed claims changed: `stage_s4`,
`edge_relationship_e2`, and `edge_relationship_e4`. The other 18 of 21 were
carried forward, not re-judged. The round made 7 recorded model calls, used
28,849 tokens, and cost $0.0087 on Luna. Each rewrite narrows the sentence to
what the reviewer said the evidence supports. The earlier estimate of "5
patched / 51 carried" counted claims, not targets. The wrong-if condition in
Decision And Order (more than two rounds, or carry-forward failing to apply)
did not occur.

### Slice C — contract

1. Set `terminal_repair_attempts: 1` in Plan 047's A3 contract and note the
   loop's call ceiling (per round: one patch call, plus fresh review of the
   patched targets only — about two calls per patched target).

## Acceptance Criteria

- [x] `run_pipeline` runs the shared loop after a blocked review; `trace_host` shares the round core and carry enforcement (see "as built": its resumable loop is kept deliberately).
- [x] A round that re-judges an unchanged, previously entailed target fails deterministic validation (negative test).
- [x] Round count never exceeds `terminal_repair_attempts`; the blocked exit after the last round has the current shape (same file, same message prefix, repair failure appended when one occurred).
- [x] PsychosisBank canary: patched targets are exactly those named by failed claims; `carried_forward` count equals the number of unchanged previously entailed targets; terminal status and cost recorded here.
- [x] `--terminal-repair-attempts 0` reproduces today's behaviour exactly.
- [x] Plan 047 A3 contract updated.
- [ ] `make check` passes. Not met, for reasons outside this plan (tracked as PT-TEST-001 in `docs/CONCERNS.md`). (2026-09-24: the new and touched tests pass and mypy is clean; the full suite has 7 failures that fail identically on unchanged master: 4 preregistration-drift checks after PR #178 edited preregistered plan headers, 3 tests using model names the approved-model allowlist rejects.)

## Nonclaims

This plan does not make the reviewer stable, does not change what counts as a
blocking severity, and does not repair the rival-partition gate (the other
2026-09-23 blocker; whether a repair ran there is a caller setting,
`--partition-repair-attempts`, which the Workbench appears to have set to 0 —
a Workbench-side check, not this plan). It does not touch the mechanism audit
(Plan 050).
