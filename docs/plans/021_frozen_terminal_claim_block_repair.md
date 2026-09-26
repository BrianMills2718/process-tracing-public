---
doc_role: active_authority
authority: scoped
status: complete
created: 2026-07-25
---

# Plan 021 - Frozen Terminal Claim-Block Repair

**Status:** Complete; bounded replay retained as non-accepted evidence  
**Type:** bounded methodology remediation  
**Profile:** PoC with LLM and runtime-state overlays  
**Priority:** Critical  
**Blocked By:** Plan 020's retained `stage_s2` review  
**Blocks:** Plan 020 completion and current-version canonical demo

**Successor:** [Plan 022](022_schema_valid_terminal_recovery.md) owns the exact
structural-output diagnosis and any newly authorized live dispatch. This plan
remains immutable failure evidence and must not be resumed directly.

## Outcome

Given the frozen accepted Council result and Plan 020's retained `stage_s2`
central-claim block, produce a new terminal artifact where the observed stage
states only the source-supported reported concertation, the unresolved scope of
prior civilian agreement is represented as an unresolved mechanism question,
and every upstream artifact and numerical result remains byte-identical.

The reviewer-facing target is a corrected `result.json` and `report.html` whose
`stage_s2` no longer claims that the scope of civilian agreement is unclear,
plus a replayable mechanism audit, synthesis, and exact-ID central-claim review.
The non-claim is historical truth or a newly discovered source fact.

## Trigger And Boundary

Plan 020's V7 live review accepted the span "Actors later reported an
advance-concerted constitutional movement," but blocked "but the scope of prior
civilian agreement is unclear." The source reports concertation but does not
directly establish that second negative characterization. Plan 020's one
mechanism-replacement budget was consumed before this later central-review
finding; this successor plan is the explicit authorization for one further
terminal-only repair.

```mermaid
flowchart LR
    F[Frozen accepted result] --> V[Verify frozen upstream hashes]
    V --> P[Terminal mechanism producer]
    P --> A[Independent mechanism audit]
    A -->|accepted| S[Terminal synthesis]
    S --> C[Exact-ID claim review]
    C -->|all accepted| O[Corrected result and report]
    A -->|material finding| X[Fail loud]
    C -->|blocked claim| X
    V -->|any upstream or numerical drift| X
```

| Boundary | Owns | Must not do |
| --- | --- | --- |
| Frozen-result loader | Exact extraction, hypotheses, tests, dependence, Bayesian values, source scope | Re-extract, re-hypothesize, re-test, or recalculate support |
| Terminal repair runner | One full replacement mechanism, audit, synthesis, artifacts | Patch prose or evidence IDs deterministically |
| Mechanism producer | Complete source-bounded DAG under the retained block constraint | Certify itself or add facts |
| Independent auditor | Complete stage/edge/constraint judgment | Change candidate graph |
| Central reviewer | Claim-level source/artifact entailment under dynamic IDs | Repair rejected wording |

## Contract And Data Flow

```mermaid
sequenceDiagram
    participant R as Frozen result
    participant T as Terminal repair runner
    participant M as Mechanism LLM
    participant A as Independent auditor
    participant S as Synthesis LLM
    participant C as Claim reviewer
    R->>T: accepted upstream + hashes
    T->>T: verify immutable upstream fields
    T->>M: exact corpus + required stage_s2 constraint
    M-->>T: complete replacement DAG
    T->>A: candidate DAG + frozen context
    A-->>T: accepted audit or material finding
    T->>S: accepted DAG + frozen numerical artifacts
    S-->>T: synthesis
    T->>C: every terminal claim + dynamic evidence-ID schema
    C-->>T: accepted or blocked dispositions
    T-->>R: corrected terminal projection only
```

| Artifact / field | Input source | Rule | Acceptance |
| --- | --- | --- | --- |
| Extraction through Bayesian result | Frozen `result.json` | Exact model dumps and canonical hashes must match | Drift validator rejects any difference |
| `stage_s2` | Replacement mechanism | May state reported concertation; may not state that civilian-agreement scope is unclear | Exact-ID claim review accepts all stage spans |
| Uncertainty about prior civilian agreement | Unresolved edge or missing-test field | Must be expressed as unresolved evidence need, not observed fact | Independent audit accepts status and grounding |
| Final synthesis | Accepted replacement DAG + frozen numerical artifacts | May not introduce new historical premises or change numerical interpretation | Exact-ID/artifact review accepts every span |

## Files Affected

- `scripts/repair_frozen_terminal.py` (new terminal-only replay CLI)
- `pt/frozen_terminal_repair.py` (new typed loader, drift guard, orchestration)
- `tests/test_frozen_terminal_repair.py` (new positive, drift, and blocked-claim tests)
- `docs/CURRENT_STATUS.md`
- `docs/plans/CLAUDE.md`
- `docs/INITIATIVE_ROADMAP.md`
- `evidence/current/` (live run readout only)
- `docs/plans/021_council_terminal_repair_constraint.json` (frozen V7 repair input)

## Non-Goals

- No source acquisition, extraction, hypothesis, likelihood, prior, dependence,
  discriminator, or Bayesian update changes.
- No prose patching, evidence-ID substitution, or deterministic semantic repair.
- No automatic second repair after an audit or central-review block.
- No general terminal-editing subsystem or workbench redesign.

## Slices

### Slice 1 - Frozen terminal-repair contract

Implement typed loading and a drift guard that rejects every changed upstream
field. Add a dry-run fixture proving only mechanism, mechanism-audit lineage,
synthesis, central-review lineage, report, and runtime provenance may differ.

**Acceptance:** a corrupted testing or Bayesian field fails before an LLM call;
the representative frozen Council input loads with the exact immutable digest.

### Slice 2 - One explicit terminal replacement

Run the mechanism producer once with a typed repair constraint derived from the
V7 block, then the independent mechanism audit. Fail loud on any material audit
finding; do not loop.

**Acceptance:** terminal audit accepts the replacement and the new stage either
contains only the reported concertation or the run blocks with retained traces.

### Slice 3 - Synthesis and claim-level closeout

Synthesize from the accepted replacement and run the exact-ID central review
over every target. Render the corrected report and inspect the terminal DAG.

**Acceptance:** every target is accepted; no unknown evidence IDs; upstream and
numerical drift guard passes; live traces, report, and full `make check` pass.

## Required Tests

| Test | Verifies |
| --- | --- |
| Frozen-result drift rejection | A changed evidence, testing, or Bayesian field fails before any LLM dispatch |
| Allowed terminal projection | A replacement DAG/synthesis can change while immutable upstream hashes remain fixed |
| V7 constraint rendering | The producer receives the exact forbidden qualification and required uncertainty disposition |
| No automatic repair loop | One audit/claim block terminates with retained artifacts |
| Exact-ID central review | Dynamic schema rejects unknown IDs and complete replay accepts only valid IDs |
| Live Council replay | Real DeepSeek route produces an accepted complete terminal artifact or fails loud with retained trace |

## Observed Execution

The deterministic runner and frozen-input preflight passed: the Council
baseline exposed 22 immutable field hashes and all required terminal inputs.
The first live dispatch used the governed `openrouter/deepseek/deepseek-v4-flash`
route with a 300-second deadline. Its lifecycle ledger proves that attempt 0
started, was provider-dispatched, reached `timeout_observed` after 300 seconds,
and was classified for retry; attempt 1 then started. Supervisor termination at
345 seconds occurred during attempt 1, before any semantic artifact returned.

This proves the client-enforced *attempt* deadline, but exposes a mismatch with
this plan's one-shot semantic action: default retries lengthen the logical call.
The runner now passes `num_retries=0` to the mechanism producer, so its next
governed replay has exactly one provider attempt. Plan 124 in `llm_client` owns
the general opt-in logical retry-chain deadline; it is not required to make this
one-shot replay bounded. Evidence:
`output/e2e/plan021-council-terminal-repair-20260725T140000Z/`.

The V2 one-shot replay completed its sole attempt in 149.6 seconds. The client
received a provider response, but strict Pydantic validation rejected it for
seven missing required fields and recorded `recovery_decided=exhausted`; no
candidate DAG existed for audit. This consumes the plan's one-shot dispatch
without producing a semantic artifact. Another attempt requires a successor
plan that explicitly authorizes it and addresses the structural-output failure.
Evidence: `output/e2e/plan021-council-terminal-repair-v2-20260725T150000Z/`.

## Completion Claim

Completion licenses only this: for the frozen Council corpus, the system can
perform one explicitly authorized terminal-only repair after a later claim-level
block without reopening upstream inference, and can demonstrate whether the
corrected terminal artifact is corpus-entailed. It does not license historical
truth, general PhD-level performance, or general automatic repair convergence.
