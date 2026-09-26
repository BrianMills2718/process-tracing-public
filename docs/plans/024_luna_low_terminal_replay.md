---
doc_role: active_authority
authority: scoped
status: complete
created: 2026-07-25
---

# Plan 024 - Luna Low Terminal Replay

**Status:** Complete; bounded experiment retained an unavailable-route result  
**Type:** controlled successor experiment  
**Supersedes:** no Plan 022 evidence; it authorizes one separate model route  
**Blocks:** no accepted-artifact claim until its terminal gates pass

## Decision

The user authorized one bounded replay using
`openrouter/openai/gpt-5.6-luna` with `reasoning_effort=low`. This is not a
retry of Plan 022: that DeepSeek one-shot budget remains exhausted and its
structural-blocked result remains valid evidence.

## Frozen Contract

- Inputs: the Plan 022 baseline result and repair constraint, with their pinned
  SHA-256 values unchanged.
- Producer budgets: `num_retries=0` and `validation_repair_attempts=0`.
- Route: Luna allowlisted only for this process; the invocation records an
  experimental-model justification and `reasoning_effort=low`.
- Output: a new directory and trace ID. No prior output may be overwritten.
- Stop: one mechanism producer call only. If it fails structural, domain, DAG,
  audit, synthesis, claim-review, or immutable-drift gates, retain the exact
  trace and stop.

```mermaid
flowchart LR
    F[Frozen baseline + constraint] --> P[No-dispatch preflight]
    P --> L[One Luna-low mechanism call]
    L -->|valid| A[Audit, synthesis, claim review]
    L -->|invalid| B[Record terminal blocker]
    A -->|all gates pass| R[Accepted result + report]
    A -->|any gate fails| B
```

## Acceptance

The experiment establishes only whether this exact alternate route can recover
the frozen terminal seam under the same corpus and contracts. It does not
establish historical truth, model generality, or SOTA quality.

## Execution

1. Verify the exact runtime and frozen input hashes using `--preflight`.
2. Set `PT_EXPERIMENTAL_MODEL_ALLOWLIST=openrouter/openai/gpt-5.6-luna` only
   for the governed command.
3. Invoke the terminal runner with `--model openrouter/openai/gpt-5.6-luna`,
   `--reasoning-effort low`, a recorded model justification, 300-second timeout,
   and `$0.20` maximum budget.
4. Inspect full lifecycle and structured-attempt receipts before interpreting
   the result. Never issue a second Luna mechanism call under this plan.

## Observed Result

The preflight passed, but the one authorized Luna-low invocation is
`runtime_blocked`. Trace `plan024-luna-low-terminal-20260725T214227Z-mechanism`
recorded a logical call but never reached `provider_dispatched` or a structured
attempt. OpenRouter returned HTTP 404: no endpoint could handle the requested
parameters for `openai/gpt-5.6-luna`; its routing metadata named available
dated endpoints but selected none.

The governed lifecycle ended `InstructorRetryException -> RetryError` in about
four seconds. Although the project forwarded `num_retries=0`, the wrapped
instructor error recorded two internal generation entries for the same 404.
This does not constitute two model responses, but it means the outer retry
budget alone cannot prove exactly one provider HTTP request at this lower
layer. No Luna rerun is authorized. Retained failure artifact:
`worktrees/plan022-terminal-integration/output/e2e/plan024-luna-low-terminal-20260725T214227Z/terminal_repair_failure.json`.

The exact pinned `llm_client` runtime resolves Luna with
`structured_output=false` and tag `native-schema-route-unverified`. A separate
local `llm_client` worktree has newer, un-released metadata claiming native
schema certification; it is not the governed runtime and cannot authorize this
process-tracing route. The false registry claim was therefore not a viable
reason to attempt another call.

**Required successor:** certify a Luna route with the exact structured-output
and low-reasoning parameter contract before using it in process tracing; if the
route cannot be made single-request observable, do not use it for bounded
one-shot terminal recovery.
