---
doc_role: active_authority
authority: scoped
status: complete
created: 2026-07-25
---

# Plan 025 - Unresolved-Stage Contract Replay

**Status:** Complete; retained candidate is `observed_unaccepted`  
**Type:** successor recovery slice  
**Predecessors:** Plan 022 structural-blocked replay; Plan 024 unavailable Luna route  
**Outcome:** one new DeepSeek mechanism replay using a response schema that
cannot express the observed invalid unresolved stage.

## Change Boundary

Plan 022's provider response was native-schema valid but domain-invalid because
`status="unresolved"` permitted an empty `prediction_ids` list. Plan 025 uses
a status-discriminated LLM-facing stage union: unresolved stages require at
least one closed-ID prediction; observed and partially observed stages retain
their existing shape. The prompt repeats that rule. No corpus, evidence,
hypothesis, prediction, testing, prior, Bayesian, or source-packet value may
change.

```mermaid
flowchart LR
    B[Frozen Council baseline] --> P[Digest + immutable preflight]
    P --> M[One DeepSeek mechanism call]
    M -->|schema/DAG valid| A[Audit -> synthesis -> claim review]
    M -->|invalid| X[Retain terminal blocker]
    A -->|all gates pass| R[Accepted result/report]
    A -->|any gate fails| X
```

## One-Shot Contract

- Route: `openrouter/deepseek/deepseek-v4-flash`, `reasoning_effort=high`.
- Budget: `$0.20`, 300-second deadline, `num_retries=0`, and
  `validation_repair_attempts=0`.
- Input hashes must match Plan 022 exactly.
- A new output directory and trace ID are mandatory.
- The runtime must remain at the pinned clean revision.
- Any mechanism failure stops this plan. No silent validation repair, provider
  retry, model fallback, or alternate route is allowed.

## Acceptance

The lone replay is accepted only if the mechanism response validates, the DAG
and independent audit accept, synthesis and exhaustive central review accept,
immutable hashes match, and `result.json` plus `report.html` are retained.
Otherwise record the typed terminal state and return to the roadmap.

## Observed Outcome

The frozen-input preflight passed and the one corrected DeepSeek mechanism call
completed on `2026-07-25`. Its response validated against the new
status-discriminated stage schema; the independent mechanism audit and
synthesis also completed. No `result.json` or `report.html` was written. Later
adversarial inspection invalidated the semantic acceptance: `s2` is marked
`unresolved` even though its description reports observed concertation, a
distinct directly observed omission was treated as advisory, and the exact
terminal constraint reached the producer but not the independent audit.

The central claim review then failed at its first `stage_s1` source-claim
inventory. Four provider responses returned empty native-schema structured
content and the governed client exhausted its retry chain. The terminal runner
wrote `terminal_repair_failure.json` with `LLMError` / empty structured
content. That runtime failure is real, but it is not the only blocker: the
retained mechanism/audit pair is semantically unaccepted and cannot be promoted
even if central review later completes.

The execution also disproved a plan assumption: passing `num_retries=0` to the
mechanism producer did not constrain downstream audit and central-review calls.
Those calls used the shared client's default retry policy. A successor must
make the logical-call retry policy explicit for every terminal subcall before
another terminal chain is authorized.

The later trace named `plan027-stage-s1-zero-retry-20260725T224500Z` used the
older Plan 017 result digest and returned no review judgment. It proves only a
bounded timeout path, not review of this candidate.

**Evidence:**
`worktrees/plan022-terminal-integration/output/e2e/plan025-terminal-recovery-20260725T221249Z/`;
mechanism trace `plan025-terminal-recovery-20260725T221249Z-mechanism`;
central inventory trace
`plan025-terminal-recovery-20260725T221249Z-central-review-stage_s1-inventory`.
