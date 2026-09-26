---
plan_id: "process_tracing#50"
dependencies: []
dependencies_reviewed: "2026-09-24"
---
# Plan #050: Targeted Mechanism Repair And Normal-Route Bounded Audit

**Status:** In Progress. Slices A and B are built and proven on local real cases (2026-09-24). The Romania comparison is still open. A four-document Romania run was found on the laptop on 2026-09-25 (identity with Plan 046's run unconfirmed) and both Romania runs were made; neither met its criterion. The bounded replay failed schema validation twice in the targeted repair (edges returned with no hypothesis IDs), and the normal-entrypoint rerun blocked at the partition gate before the mechanism audit ([evidence](../evaluations/plan050_romania/README.md)).

**2026-09-25, PR #203 (PT-CONTRACT-005):** the two PsychosisBank substitute runs below would now **block** rather than publish. After the audit accepted, the Plan 051 terminal claim repair rewrote audited mechanism prose (edges e4 and e5, and stage s1) without re-audit. The integrity gate now runs on every fresh run and rejects that. A normal-route run whose claim review flags mechanism prose will block until an audited mechanism-prose repair path exists (PT-PORT-017, partly reopened). The Romania rerun was meant to be the first live run under the new gate; on 2026-09-25 it blocked at the partition gate first, so the gate is still unexercised live.
**Type:** implementation
**Priority:** Critical
**Blocked By:** None
**Blocks:** Plan 047 (CONTROL-002 blind run uses the normal route this plan fixes)

---

## Decision And Order

Brian, 2026-09-24: finish Process Tracing before any further two-pillar
synthesis-demo work (the demo goal is paused in portfolio
`wiki/plans/v16-two-pillar-portfolio.md`). The ordered path is:

1. **Plan 051:** bounded terminal claim repair in the normal route (approved 2026-09-24, after the review recorded under "Known blockers" below);
2. **this plan, slice A:** targeted repair;
3. **this plan, slice B:** Plan 046's bounded audit in the normal route;
4. **Plan 049:** CONTROL-002 bounded Luna recovery;
5. **Plan 047:** CONTROL-002 blind run, hash freeze, Toman comparison;
6. **Plan 048:** source-steppable demo UI.

This reverses the earlier rule, in START_HERE, GOAL, ROADMAP and AGENTS.md,
that normal-route integration waits until CONTROL-002 proves it is needed. That
rule would run the external validation on a route whose self-correction is
known to be the legacy recursive path.

**What would show this order was wrong:** slice A or B consumes more than two
bounded attempts on the same failure without new information. At that point,
return to the prior order (049 → 047 on the legacy route) and record the
blocker here.

---

## Gap

**Current:** Plan 046's bounded path (one discovery audit, frozen defect
inventory, at most one repair, closed-world verification, then `accepted` or
`blocked`) exists only as an opt-in module
(`pt/bounded_mechanism_audit.py`). The normal pipeline/host route still uses
the legacy consumer (`pt/mechanism_repair.py`). Inside the bounded path, the
"repair" is **not** targeted: `pt/bounded_mechanism_audit.py:125-137` re-runs
the full mechanism-construction pass (`run_mechanism_trace`) with the frozen
defect inventory as `critic_context`. It does not receive the prior candidate.
Every stage can therefore change, including stages that already passed. The
closed-world verifier *detects* regressions of protected stages and blocks,
but nothing *prevents* them. Historical evidence (project-meta `learnings.md`,
the process_tracing entry at line 1414; run directories
`18-brumaire-refresh-20260818-repaired-round{B,C,D,E,E2..E6}`) records full
regeneration failing six consecutive times on one overstated edge, each
attempt introducing new overstatements elsewhere, while a direct correction to
the accepted trace converged in two.

**The repository already has targeted repair — on the legacy route only.**
Reviewed 2026-09-24:

- `pt/pass_mechanism_patch.py` (2026-08-04): hash-bound rewrite of only the
  rejected stage descriptions, with its own patch critic.
- `pt/pass_mechanism_graph_patch.py` (2026-08-04): bounded mixed patch — one
  rejected stage plus one directly observed missing transition.
- `pt/mechanism_repair.py:392-430`: the legacy loop tries the graph patch,
  then the description patch, and falls back to a full DAG replacement only
  when the critique contains a **stage omission**, a transition omission that
  is not directly observed, or an **unsatisfied constraint**.

Observed on the most recent real run (Mixed Methods Workbench, PsychosisBank,
2026-09-23, legacy route): discovery found one `material_revision_required`
stage and no omissions; the description patch applied; the second audit
accepted all six stages. Two attempts, three corrections, `accepted`.

Plan 046's bounded path dropped both patch routes and always does the full
rewrite. So the gap is narrower than "no targeted repair exists": the bounded
path does not use the targeted repair that exists, and neither route has a
targeted repair for the residual finding classes (stage omission, unsatisfied
constraint), which need an *insertion*, not a replacement of an existing ID.

**Target:**
- **A. Targeted repair in the bounded path.** Repair receives the prior
  candidate plus the frozen defect inventory. For frozen defects of kind
  `stage_revision` and `edge_revision`, and for directly observed transition
  omissions, the bounded path calls the existing patch modules (reused, not
  reimplemented) and carries forward every untouched item by code. For
  `omission` (stage) and `constraint` defects, add one bounded insertion
  repair that may add or reshape only the stages/transitions the defect names.
  Code rejects any response that touches a non-targeted ID; the model's word
  is not enough. Protected-stage preservation then holds by construction, and
  the verifier still checks it.
- **B. Normal route.** The bounded path runs in the normal pipeline/host
  entrypoint behind a default-off flag with durable artifact compatibility and
  a clean legacy rollback. It is then made the default for CONTROL-002.

**Why:** Plan 046 fixed the loop's cause (a critic that could move the defect
boundary), but not whether one repair succeeds. A full rewrite makes one-shot
success depend on the model reproducing every correct stage by chance. This
work must be done before the external control, so that CONTROL-002 measures
the system as intended.

**Baseline caveat:** the Plan 046 Romania canary artifacts (3 calls, 9/9
resolved) were produced on the Windows development checkout and are not
present on the WSL machine (`find` over
`~/projects/data/process_tracing` for the bounded-audit inventory/verification
files returned nothing on 2026-09-24). The kinds of those nine frozen defects
are therefore unknown here. Slice A must first locate or regenerate that
baseline; until then the "compare against Plan 046" step has no local input.
*Update 2026-09-25:* the canary outputs are still absent, but a retained
four-document Romania input run was found on this laptop
(`workbench/runs/run_20260817_025806_0fea`) and used for both Romania runs;
see [`plan050_romania`](../evaluations/plan050_romania/README.md).

---

## References Reviewed

- `pt/bounded_mechanism_audit.py:1-6,76-150` — bounded path; repair call at 125-137
- `pt/pass_mechanism.py:450-464` — `run_mechanism_trace` signature (no prior-candidate input)
- `pt/pass_mechanism_repair_verify.py` — frozen inventory, protected stages, closed-world verifier; defect kinds `stage_revision`, `edge_revision`, `omission`, `constraint` (lines 200-264)
- `pt/mechanism_repair.py:392-460` — legacy loop: graph patch → description patch → full replacement fallback
- `pt/pass_mechanism_patch.py:72-103`, `pt/pass_mechanism_graph_patch.py:51-100` — existing targeted-patch eligibility rules
- Workbench `examples/runs/psychosisbank-synthesis-20260923/pt-generated/mechanism_audit_attempt_{1,2}.json` — legacy route converging via description patch on a real case
- `docs/plans/046_bounded_mechanism_audit_convergence.md` — design, Romania canary (3 calls, 9/9), non-goals naming normal-route integration as the next boundary
- `PROJECT.md` "Current Next Slice" — default-off normal-route integration + normal-entrypoint Romania rerun
- project-meta `learnings.md:1414` — full-regeneration vs. direct-correction evidence

---

## Files Affected

Expected; confirm when implementing:

- `pt/bounded_mechanism_audit.py` (modify: targeted repair call and carry-forward)
- `pt/pass_mechanism_patch.py`, `pt/pass_mechanism_graph_patch.py` (reuse; adapt inputs to the frozen inventory if needed)
- a new bounded insertion-repair pass for stage-omission / constraint defects (create), with its prompt under `pt/prompts/`
- normal pipeline/host mechanism-audit consumer (modify: flag + compatibility)
- `tests/` focused tests for carry-forward, target scoping, flag, and rollback (create)

---

## Plan

### Slice A — targeted repair

0. Locate the Plan 046 Romania canary input and output on the Windows
   checkout, or regenerate the baseline on this machine. Record the kinds of
   its frozen defects; this decides how much of Slice A the existing patches
   already cover.
1. Route frozen defects by kind: `stage_revision`, `edge_revision`, and
   directly observed transition omissions go to the existing patch modules;
   stage omissions and constraints go to the new bounded insertion repair.
   One repair pass total; the mixed case runs each targeted step once inside
   that single repair.
2. The model returns replacements or insertions only for the targeted items.
   Code builds the repaired candidate by carrying forward every non-targeted
   item from the prior candidate, and rejects any response that touches
   non-targeted IDs.
3. Keep the one-repair ceiling and fail-closed `blocked` terminal state
   unchanged.
4. Replay the Romania failure case through the bounded path. Compare against
   the Plan 046 result: calls, defects resolved, and protected-stage
   regressions (which must be zero by construction).

### Slice A — as built (2026-09-24)

**Step 0: what real audits flag.** The Romania files exist only on the desktop,
which has been offline since 2026-09-19. The question step 0 was meant to answer
is which defect kinds real audits produce. That was answered from every saved
first audit on this machine, by running the bounded path's own
`freeze_mechanism_defects` on each saved candidate and audit pair:

| 88 saved first audits | Count |
|---|---|
| No defects | 31 |
| Only stage or transition revisions | 37 |
| Include a missing element (30 stages, 3 transitions) | 20 |

The existing patch modules cover the 37 revision-only audits. Nothing covers
the missing stages, which appear in about a third of the defective audits. 16
more audits were from repair rounds and carried constraint judgments. They
could not be frozen without their repair context, so they were not counted.

**Decision: one targeted call, not routing to the existing patch modules.**
Step 1 and the second acceptance criterion assumed revisions would be routed
to the existing modules. Building it showed they can't be combined inside one
repair. `pass_mechanism_patch` accepts only a stage-only critique.
`pass_mechanism_graph_patch` requires exactly a rejected stage plus an observed
transition omission and refuses stage omissions. Neither applies transition
weakenings or inserts stages. Chaining them would spend one call per module
and still leave missing stages to the full rewrite.
`pt/pass_mechanism_targeted_repair.py` is instead one hash-bound call. It
reuses those modules' evidence and hypothesis helpers and the audit's
never-strengthen table, and it returns operations only on frozen defects:
stage revision, edge revision, stage insertion, transition insertion. Code
composes the trace, carries every other stage and edge forward, renumbers only
stage positions, and rejects:

- unresolved or double-resolved defects;
- operations on objects no defect names;
- edge revisions stronger than the audit recommends;
- inserted causal claims (only `observed_sequence` or `unresolved_link`);
- insertions that drop their defect's evidence;
- evidence the model was not shown.

`pt/bounded_mechanism_audit.py` now calls it in place of
`run_mechanism_trace`. The legacy route still uses the old patch modules.
*Wrong if:* a replayed case needs a revision shape the targeted schema cannot
express (for example merge or split). That would show up as a verifier
`blocked` whose unresolved defect asks for deletion or merging. In that case,
add the operation here rather than routing back to full regeneration.
**This happened** on the Romania replay (r7, 2026-09-25): four composite
stages (s1, s3, s4, s6) each needed a split. `stage_splits` was added the
same day; in replays r8 and r9 the model used it for all four. Both runs were
then rejected for unrelated rule slips (a conflicting duplicate edge; a stage
missing a prediction's hypothesis), so no split had reached the verifier. With the composition rules run as
response validation (a broken rule is returned to the model within the
bounded retry budget), r10 was **accepted** with all four splits, 11/11.

**Replay (step 4, Brumaire instead of Romania):** the audit was accepted after
one repair. 5/5 defects were resolved (4 transition revisions and 1 missing
stage), and all 7 protected stages were preserved. The accepted path cost
$0.0168. Evidence:
[`docs/evaluations/plan050_brumaire_targeted_repair/`](../evaluations/plan050_brumaire_targeted_repair/README.md).

### Slice B — normal route

1. Add a default-off flag so the normal pipeline/host uses the bounded path,
   producing artifacts that existing consumers accept.
2. Rerun Romania through the **normal entrypoint** with the flag on.
3. Make the flag the CONTROL-002 default. Keep the legacy route selectable for
   rollback.

---

### Slice B — as built (2026-09-24)

- `run_pipeline(mechanism_audit_route="bounded")` and CLI
  `--mechanism-audit-route bounded` run the bounded protocol. The default stays
  `legacy`, which remains the rollback route. `mechanism_audit_attempts` does
  not apply to the bounded route.
- `pt.bounded_mechanism_audit.run_bounded_mechanism_audit_route` writes the
  files legacy consumers read (`mechanism_trace.json`,
  `mechanism_audit_resolution.json`) plus the bounded records (defect
  inventory, targeted repair, verification). A blocked verification or a
  rejected repair raises the legacy `MechanismAuditBlockedError` after
  persisting everything.
- **Consumer contract.** `MechanismAuditResolution` gains an optional
  `bounded_repair` record, which is omitted when empty so older saved results
  hash identically. `require_mechanism_audit_integrity` replays it: it
  re-freezes the defects from the discovery audit, re-applies the targeted
  repair, and requires an accepted verification bound to that exact trace.
  The route with no defects writes the plain legacy one-attempt record. The
  record types moved into `pt/schemas.py`, and the old modules re-export them.
- **Proof.** The real Brumaire record passes the integrity check, survives a
  JSON round trip, and a tampered untouched stage is caught. Two
  normal-entrypoint PsychosisBank runs both published, and the existing export
  tool loaded both
  ([evidence](../evaluations/plan050_normal_route_psychosisbank/README.md)).
- **CONTROL-002 default (step 3):** the Plan 047 A3 contract now sets
  `mechanism_audit_route: bounded`. The CONTROL-002 runner calls
  `run_pipeline` directly, so that is the route that matters for it.
- **Not wired:** the hosted route (`pt/trace_host.py`) still uses the legacy
  resolver. CONTROL-002 does not use it.

## Acceptance Criteria

- [x] Repair input includes the prior candidate; non-targeted items are carried forward by code, not regenerated.
- [x] ~~Revision-type defects are repaired by the existing patch modules~~. Superseded 2026-09-24 by the one-call decision under "Slice A — as built": the modules cannot be combined inside one repair. The targeted pass reuses their helpers, and no whole-trace rewrite path remains in the bounded audit.
- [x] Romania baseline located or regenerated on this machine, with its defect kinds recorded, before the comparison step is claimed. (2026-09-25, regenerated: a fresh Terra Medium audit on the retained run froze 9 defects — 4 transition revisions, 3 missing stages, 2 stage revisions — with 4 protected stages; the bounded path then ended `blocked` 8/9, s4's split done as a revision. Earlier the same day: a retained four-document Romania run was found on the laptop and its first Luna audit freezes to 11 defects: 4 stage revisions, 3 transition revisions, 4 missing elements; 2 protected stages. Not ticked: whether it is Plan 046's run is unconfirmed, and Plan 046's own 9 defects came from a fresh Terra audit whose kinds are still unknown.)
- [x] A response that edits a non-targeted item fails deterministic validation (negative tests in `tests/test_mechanism_targeted_repair.py`).
- [x] Romania replay through the bounded path: terminates within the Plan 046 call ceiling, with zero protected-stage regressions. (2026-09-25, replay r7: met — terminal `blocked` after 2 calls on the retained first audit, 7/11 resolved, 0 protected-stage regressions. Replay r10, after `stage_splits` and composition-rules-as-validation: **accepted**, 11/11 resolved, both protected stages preserved, one repair retry. History: first attempts were not met. Both attempts failed schema validation at the repair call, before verification: the model left `hypothesis_ids` empty on `observed_sequence` edges, which `MechanismEdgeAssessment` forbids and the targeted-repair prompt does not mention. Same day, after a prompt rule and support for consecutive inserted stages, replay r5 produced a repair that passed every deterministic check; the verifier call then failed schema validation (`overall_assessment` returned as "blocked"), The verifier prompt asked for an outcome word the response has no field for; fixed, and a malformed verifier answer now blocks with lineage instead of crashing. See `docs/evaluations/plan050_romania/README.md`.)
- [x] Normal entrypoint runs the bounded path behind a default-off flag; legacy route remains selectable.
- [ ] Romania rerun through the normal entrypoint with the flag on completes; artifacts load in existing consumers. (Substituted on 2026-09-24 by two PsychosisBank normal-entrypoint runs, which published and loaded in `pt.export` at the time. Under the PR #203 gate both would block, because they published mechanism prose that no audit had judged, so the substitution no longer satisfies this criterion. 2026-09-25: the Romania rerun ran on the laptop and blocked at the partition gate — "research question is not a singular, discriminating causal question" after 2 automated repairs — so it never reached the mechanism audit. With a single-outcome research question, run r4 reached an **accepted** bounded mechanism audit on the normal route and then blocked at the central claim review on mechanism edge prose, which needs an audited mechanism-prose repair (PT-PORT-017). That path now exists (bounded re-audit with the flagged claims as constraints); replayed on r4 it cleared the original blockers but its s6 split introduced two new overstated edges, so the review still blocked after 1 round. Still owed: a completing run, now also gated by the llm_client project monthly budget.)
- [x] `make check` passes. (2026-09-25: 1496 passed, mypy clean, all checks passed, after fixing 7 pre-existing failures — dependency frontmatter counted as preregistration drift, Plan 035 still using whole-file hashes, Plan 037's closed-evaluation test asserting live code, and tests with placeholder model names hiding a stale prompt-heading assertion.)

## Nonclaims

This plan does not validate rival/hypothesis quality, judge validity, or
numerical calibration, and does not address discriminator call amplification.
Plan 047 remains the external validation.

## Known blockers this plan does not touch

Reviewed 2026-09-24 against the most recent real runs. Both PsychosisBank
attempts on 2026-09-23 passed the mechanism audit and blocked elsewhere:

1. **Rival partition** (`pt/pipeline.py:305-362`): one attempt, no automated
   repair ran, `blocked` because the h2–h3 pair had no opposed prediction.
   Whether a repair runs depends on the caller's `partition_repair_attempts`.
2. **Central claim review** (`pt/pipeline.py:2134-2148`): 56 claims, 51
   grounded, 1 fabricated, 2 overstated, 2 composite → the run raises and
   writes `result_blocked_prepublication.json`. There is **no repair of any
   kind** at this gate; one fabricated sentence blocks the whole publication.
   CONTROL-002 A3 enables this review, so the blind run can end
   `blocked_publication` after most of its budget is spent.

Neither is in Plan 049 or Plan 047. They are recorded here so the "finish
Process Tracing" order is judged against what actually fails, not only the
mechanism loop. A bounded targeted repair at the claim-review gate (rewrite
only the flagged sentences against the frozen finding list, same pattern as
this plan) is now [Plan 051](051_bounded_terminal_claim_repair_normal_route.md),
approved 2026-09-24 and ordered ahead of this plan.
