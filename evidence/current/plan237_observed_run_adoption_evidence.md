# Plan 237 Observed LLM Run Adoption Evidence

**Date:** 2026-07-28  
**Scope:** executable-level lifecycle observability for frozen central-claim
review; no source, hypothesis, evidence, numerical result, mechanism, or
synthesis change.

## Contract Delivered

- Governed runtime pin:
  `68949c9427ae4e2249aa2d6bc51949739385c275`.
- Executable: `scripts/review_central_claims.py`.
- Outer custody begins before result-path, numeric-policy, runtime, target, and
  frozen-result validation.
- Runtime sets `LLM_CLIENT_REQUIRE_OBSERVED_RUN=1` for this audited executable.
- Every inventory/review call is a slash descendant of the outer root.
- Provenance remains a domain artifact; the shared SQLite ledger is lifecycle
  authority.

## Deterministic Verification

- Bound-runtime full Process Tracing suite: 697 passed, 3 skipped.
- Focused runtime, central-review, LLM-boundary, and observability suite after
  the final pin: 45 passed, 1 skipped.
- Ruff: passed for all changed Python files.
- MyPy: passed for the changed Process Tracing source files.
- Project Meta scanner: zero provider-bypass violations and zero project-level
  `observed_run_adoption` findings. This measured signal does not prove that
  other Process Tracing executable classes are wrapped.
- Pre-call subprocess control: a missing result records
  `failed_before_call_start`, phase `input_validation`, zero linked calls, exact
  runtime revision, model, and reasoning effort.

## First Live Probe And Repair

Trace `plan237-observed-run-luna-medium-20260728T212700Z` used:

- frozen result:
  `output/e2e/plan020-council-prompt-scoped-codex-20260724T113500Z/result.json`;
- target: `stage_stg_1_precondition`;
- model: `openrouter/openai/gpt-5.6-luna`;
- reasoning effort: `medium`;
- per-call budget ceiling: `$0.20`;
- timeout: 300 seconds; outer retries: zero.

The call reached `provider_dispatched` and a native-schema attempt, then
OpenRouter returned HTTP 404 because none of three available endpoints accepted
the requested parameter combination. Outer terminalization then exposed an
older shared SQLite CHECK constraint that still allowed only
`failed_before_call` / `failed_during_call`. The inserted run remains `running`
as truthful interrupted evidence.

The defect was repaired in `llm_client` PR #127, merge commit
`68949c9427ae4e2249aa2d6bc51949739385c275`. Its transaction preserves every
row, maps only the two legacy statuses, verifies copied row count, and fails
loud on ambiguous migration state. Shared-client verification: 105 focused
observed-run/persistence tests passed; the broad suite passed 1,956 tests with
47 skips and two unrelated baseline/environment failures.

## Final Non-Mocked Receipt

Trace `plan237-observed-run-luna-medium-rerun-20260728T215700Z` reran the same
frozen target and controls through the repaired release.

| Evidence | Observed value |
|---|---|
| outer run ID | `run_9dd9e8d8783c4d86b0d0e2c1b046d426` |
| outer status | `failed_after_call_start` |
| error phase | `central_claim_review` |
| linked calls | 1 |
| runtime revision | `68949c9427ae4e2249aa2d6bc51949739385c275` |
| child trace | `.../central_claim_review/stage_stg_1_precondition/inventory` |
| lifecycle | `started -> provider_dispatched -> provider_error -> retry_exhausted -> failed` |
| structured attempt | ordinal 0, `native_schema`, `execution_failed`, `NotFoundError` |
| diagnostic attribution | `gateway_or_provider_confirmed`, HTTP 404 |
| actual cost | null; no completion occurred |

The outer row ended normally despite the propagated application exception. The
shared table now enforces `failed_before_call_start` and
`failed_after_call_start`; the legacy constraint and temporary migration table
are absent.

## Interpretation

This is a successful non-mocked observability integration receipt and a failed
Luna route probe. It proves initiation, lineage, dispatch, attempt, timeout
policy, terminal chronology, and attribution are queryable. It does **not** show
that Luna medium is weak or strong for Process Tracing because no model output
was produced. A future Luna quality test requires a certified route that accepts
the exact structured-output and reasoning controls.

## Coordination Limitation

The Process Tracing claim wrapper failed before claim creation because its
vendored shim imports the removed `enforced_planning.coordination_claims`
symbol. Work proceeded in an isolated linked worktree based on durable recovery
commit `410cc2b5d8f9d9cddaadb2d7e9023a7d0f9890ed`; the original dirty checkout was
not staged, switched, reset, or modified.
