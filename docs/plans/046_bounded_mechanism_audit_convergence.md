---
doc_role: implementation_plan
authority: accepted
status: complete
created: 2026-09-07
completed: 2026-09-08
---

# Plan 046 — Bounded Mechanism Audit Convergence

## Outcome

Plan 046 is complete. It introduced and live-validated an opt-in finite
mechanism-audit protocol that prevents automatic recursive rediscovery/repair.

The plan does **not** switch the normal pipeline/host route by itself. Normal
route integration is a separate follow-up because existing consumers expect the
legacy `MechanismAuditResolution` lineage.

## Problem

The legacy mechanism audit protocol could fail to converge even on a small
corpus:

```text
audit entire DAG
 -> repair
 -> re-audit entire DAG
 -> discover/reinterpret additional defects
 -> add more preservation constraints
 -> repair again
 -> ...
```

This created two observed problems:

1. **call amplification** — model calls/tokens grew without a stable acceptance
   target;
2. **constraint accretion** — repair instructions accumulated while the critic
   remained free to move the defect boundary.

The design implicitly treated a stochastic LLM critic as a deterministic
validator with a stable objective function.

## Implemented Decision

The Plan 046 path is finite:

```text
candidate C0
 -> DISCOVERY_AUDIT(C0) = frozen defect inventory D0
 -> if D0 empty: apply permitted conservative corrections -> ACCEPT
 -> else REPAIR(C0, D0) = C1
 -> CLOSED_WORLD_VERIFY(C1, D0)
 -> all D0 resolved + protected content preserved: ACCEPT
 -> otherwise: BLOCK
```

The verifier cannot introduce a new defect ID and cannot request another repair
cycle. It does not return the outcome word; code derives `accepted`/`blocked`
from its judgments. If its answer fails validation, the audit blocks with the
repair kept for lineage (Plan 050, 2026-09-25). Provider/schema retries
inside one call are not extra repairs: the targeted repair's composition rules
are part of its response validation, so its bounded retries may return a broken
rule to the model, but the frozen defect list and the one-repair limit do not
change.
The one discovery audit likewise gets one validation correction
(`DISCOVERY_VALIDATION_REPAIRS`, Plan 050): a response that fails the
critique's integrity rules (for example an unknown evidence ID) was never a
critique, and one that is still invalid blocks the audit.
The verifier is also shown every stage and edge the repair added or changed,
and an accepting answer must cite each one in a resolved defect or preserved
protected stage — the same rule the published-record gate applies afterwards
(PT-CONTRACT-005), now enforced where the model can still correct it.
A terminal claim-review round that flags mechanism prose on the bounded route
runs one more bounded cycle on the accepted trace, with the flagged claims as
external constraints (PT-PORT-017). It is bounded by `--terminal-repair-attempts`.

Normal semantic-call ceiling after mechanism construction:

- one discovery audit;
- at most one repair;
- one closed-world verification.

A future fresh-eyes audit may be added only as a terminal diagnostic; it must not
restart automatic repair.

## Implemented Invariants

### Frozen defect identity

The first open-world critique is projected into stable frozen defect records.
Stage revisions, material omissions, required edge weakenings, and exact prior
repair constraints remain bound to their evidence/prediction/context basis.

### Closed-world verification

Verification must cover the exact frozen defect list once, preserve the protected
accepted-stage list, and reference only objects that exist in the repaired DAG.
Extra model-created defect IDs fail deterministic validation.

### Preservation as verification

Previously accepted stage propositions are protected and verified after repair
instead of generating an indefinitely growing prose preservation history.

### Fail-closed terminal state

If the single repair does not satisfy the frozen contract, the result is
`blocked`. No blind semantic repair cycle starts automatically.

### Code-owned custody

Hashes, schema versions, final status, ID membership, and lifecycle are owned by
deterministic code rather than model-authored metadata.

## Transport Fixes Discovered During Implementation

### Provider schema state explosion

The mechanism producer's provider-facing response schema repeated the complete
source evidence, hypothesis, and prediction ID universes as nested enums.
Larger real corpora caused Gemini to reject the schema before semantic reasoning
with a "too many states" structured-output error.

Plan 046 simplified the provider transport to plain string references while
retaining exact membership checks in deterministic
`require_mechanism_trace_integrity()` validation. This removes redundant
provider grammar complexity without weakening the artifact contract.

### Verifier metadata ownership

An early verifier response asked the model to emit fixed schema-version, hash,
and status fields. A live call invented `schema_version="1.0.0"`, failing
validation despite otherwise useful semantic output.

The final design asks the model only for semantic defect/preservation judgments;
code attaches inventory hash, repaired-trace hash, schema version, and terminal
status.

### Governed trace ancestry

Child call trace IDs use slash-delimited ancestry so they comply with
`llm_client` budget-scope governance.

## Main Implementation Surfaces

- `pt/bounded_mechanism_audit.py`
- `pt/pass_mechanism_repair_verify.py`
- `pt/prompts/pass_mechanism_repair_verify.yaml`
- compact response-schema changes in `pt/pass_mechanism.py`
- focused verifier/orchestration regression tests
- `scripts/run_plan046_bounded_mechanism_canary.py`

The legacy resolver remains present for normal-route compatibility/rollback.

## Test Evidence

Before merge, the focused mechanism/audit/patch/pipeline gate passed 203 tests
on the Windows development environment. Repository pre-commit gates also
reported:

- mypy clean for changed source;
- doc-code coupling clean;
- module reachability 350/350, 100% measured live lines.

## Live Judge Evidence

Judge choice proved material.

### Weak-judge negative control

`gemini/gemini-2.5-flash-lite` accepted the retained unrepaired Romania
candidate in one audit call even though stronger retained audits had found
material defects. This is retained false-certification evidence: convergence by
a weak judge is not success.

### GLM probe

GLM-5.2 High reached the audit task but failed strict typed validation on short
`recommendation="advisory"` values in the observed probe. It was not used as the
terminal Plan 046 judge.

### Terra Medium strong-judge canary

The retained four-document Romania run was selected because its prior normal
lineage made 55 model calls, used 1,691,728 tokens, and still blocked at the
mechanism boundary after repair.

A fresh bounded run using `gpt-5.6-terra` at Medium reasoning through governed
`llm_client` completed:

| Stage | Tokens | Cost |
|---|---:|---:|
| discovery audit | 49,939 | $0.0675654 |
| one repair | 70,551 | $0.2411470 |
| closed-world verifier | 41,533 | $0.1139200 |
| **total** | **162,023** | **$0.4226320** |

Observed terminal result:

- semantic calls after construction: **3**;
- frozen defects: **9**;
- verified resolved: **9/9**;
- unresolved: **0**;
- protected-stage regressions: **0**;
- terminal status: **accepted**.

This satisfies the plan's primary convergence acceptance boundary on the
retained failure class.

## Interpretation

The original non-convergence was not caused by one issue. Live work identified
three interacting failure classes:

1. recursive open-world re-audit after repair;
2. judge sensitivity / false certification; and
3. over-complex provider/correction response contracts.

Plan 046 directly addresses (1) and the observed transport parts of (3), and
makes (2) explicit as a validation concern rather than hiding it behind a typed
`accepted` field.

## Acceptance Criteria — Final Disposition

- [x] open-world mechanism defect discovery occurs once per bounded cycle;
- [x] defect inventory is frozen before repair;
- [x] at most one full semantic repair occurs;
- [x] verifier cannot create new defect IDs;
- [x] unresolved verification terminates blocked rather than repairing again;
- [x] protected accepted-stage content is explicitly checked;
- [x] provider-facing mechanism schema is compact enough for the tested real
      corpus while deterministic ID validation remains;
- [x] real retained failure-case canary converges within the call ceiling;
- [x] judge sensitivity is retained as explicit validation evidence;
- [x] legacy normal-route behavior remains available for rollback.

## Non-Goals / Follow-Up Boundary

Plan 046 does not solve:

- discriminator call amplification;
- rival/hypothesis partition quality;
- numerical calibration;
- general judge validity;
- general process-tracing quality validation; or
- normal pipeline/host artifact compatibility for bounded routing.

The next implementation boundary is a **default-off normal-route integration and
compatibility plan**, followed by a normal-entrypoint Romania canary. Do not
extend Plan 046 into another recursive audit feature.