# Plan 020 Terminal Audit Constraint Evidence

Status: verified correction controls with retained unaccepted live output
Observed: 2026-07-29
Authority: `docs/plans/020_corpus_entailed_mechanism_and_synthesis.md`

## What Changed

- The exact frozen terminal constraint is converted into an attempt-zero,
  hash-bound `enforce_terminal_constraint` and reaches the mechanism producer,
  every independent audit attempt, replacement context, and final lineage
  reconstruction.
- A directly observed omission with accepted-corpus evidence must be material.
- A frozen terminal DAG cannot accept a `partially_observed` or `unresolved`
  stage; uncertainty remains on edges, missing tests, or the unresolved summary.
- The frozen-terminal executable starts a durable `ObservedRun` before input
  validation and records phase, runtime/config identity, child traces, and
  terminal state.

## Retained Controls

| Fixture | SHA-256 | Expected disposition |
|---|---|---|
| `tests/fixtures/plan025_false_acceptance_critique.json` | `ed4cfeae9cb958a605a2830c0b7ed16212f518a32df8f66eb5948f4c81509fa9` | Reject advisory directly observed omission. |
| `tests/fixtures/plan020_live_unaccepted_mechanism.json` | `b7186f228f8cb4619510b135804d33f341f95271140ab2ae1a230466a77c20f3` | Reject accepted non-observed terminal stage. |
| `tests/fixtures/plan020_live_unaccepted_audit.json` | `f71c1d5194214f7d6c8d60c64e865d1e91132653ffea78b1eeb7f280eb162611` | Preserve the exact live critic response used by the negative control. |

Focused terminal verification passed 48 tests. After the producer-prompt
contract was added, the mechanism/terminal group passed 62 tests. The final
repository gate passed 710 tests with 3 skips, MyPy across 52 source files,
14/14 LLM-interface checks, Markdown links, and generated-agent synchronization.

## Live Observation

- Root trace: `plan020-terminal-audit-20260729T154900Z`
- Observed run: `run_18ffb0d4b46445f89942bef360432c25`
- Route: `openrouter/deepseek/deepseek-v4-flash`, high reasoning
- Hard budget: `$0.30`; requested timeout: 900 seconds
- Terminal state: `failed_after_call_start`; three linked calls
- Mechanism call: 72.444 seconds, `$0.01032537`
- Mechanism repair call: about 263.3 seconds, `$0.00996954`
- Mechanism audit logical call: 570.349 seconds, `$0.017674076`, two validation retries

The exact constraint reached the critic and was judged satisfied. The returned
candidate nevertheless retained stage `s3` as `unresolved` while its description
asserted chamber events, Barras's resignation, attack, shielding, and evacuation
as observed. The stage omitted the dedicated Barras-resignation evidence ID, and
the critic described that inaccuracy as minor while recommending an unapplied
prose revision. The strengthened deterministic gate now rejects this response.

The outer run then exposed a separate implementation defect in final
reconstruction: the external context was omitted from one
`apply_mechanism_critique` call, producing a constraint-coverage mismatch. That
context propagation is fixed and covered by regression tests. No synthesis,
central review, `result.json`, or `report.html` was produced.

## Decision

This slice closes deterministic controls D1 and D2. It does not close D3, accept
the live candidate, establish DeepSeek semantic sufficiency, or open the demo
gate. No provider outage or hard 300-second timeout is inferred: the slow audit
call remained observable and eventually returned.

## Post-Merge Structural Blocker

Trace `plan020-terminal-rerun-20260729T172227Z` ran from merge commit
`ed8cacd1b3db40fe94bbbfce72e27fd0bde7d124` with the same DeepSeek route, high
reasoning, `$0.30` hard budget, and 900-second requested timeout. Observed run
`run_04d1cb1f371c4b60b7a05e316baa5ee8` ended `failed_after_call_start` with one
linked call.

The provider responded normally after 135.74 seconds. Local Pydantic parsing
then rejected `edges.2.relationship="led to"` and
`edges.3.relationship="enabled"` because each was shorter than eight
characters. Lifecycle was `started -> provider_dispatched -> provider_response
-> parse_or_validation_failed -> retry_exhausted -> failed`; no transport
timeout or provider error occurred.

That threshold had no methodological role. The response and durable schemas now
require non-empty relationship text, while blank text still fails. All evidence,
edge-status, reasoning, missing-test, DAG, and critic gates remain unchanged.
Focused verification passed 64 tests; the full corrected gate passed 712 tests
with 3 skips, MyPy, 14/14 LLM-interface checks, links, and AGENTS sync. The
failed call produced no mechanism, synthesis, review, result, or report.

## Authorized Replacement Outcome

- Root trace: `plan020-terminal-rerun-v2-20260729T173008Z`
- Observed run: `run_f7f9c134373c4f3b9bc72ac522837dcd`
- Source result SHA-256: `ad49ca02b0baec8aa52d641ba71b093d0d9562c6a0037c44434f190ff97208e6`
- Constraint SHA-256: `69b0397b3f7af711ab5af357f0a171b20c236be266494a4211c450be77dd3aa3`
- Route: `openrouter/deepseek/deepseek-v4-flash`, high reasoning
- Runtime revision: `68949c9427ae4e2249aa2d6bc51949739385c275`
- Terminal state: `MechanismAuditBlockedError`; no synthesis, central review,
  result, or report
- Retained artifacts: `mechanism_trace.json`,
  `mechanism_audit_resolution.json`, `terminal_repair_provenance.json`, and
  `terminal_repair_failure.json`

The mechanism call completed in 145.2 seconds. The audit logical call completed
in 661.0 seconds after two structured validation repairs. Attempt zero failed
only because four stage recommendations were the concise string `accepted`
under an arbitrary eight-character minimum. Attempt one proposed an omission
without evidence, a frozen prediction, or a missing test and was correctly
rejected. The terminal response passed structure and made no material stage or
omission finding.

The terminal critic accepted all four observed stages and recommended exactly
one conservative correction: weaken `e1` from `contested_causal_link` to
`unresolved_link` and attach its concrete missing test concerning direct traces
of prior civilian coordination. It nevertheless marked the external constraint
unsatisfied because it compared the constraint with the raw candidate before
its own correction. The bounded gate therefore stopped as designed.

The corrected critic contract now evaluates external terminal constraints after
its own typed, deterministically applicable edge weakenings. It cannot use this
rule to add, remove, split, or rewrite graph content. Stage recommendations now
require nonblank text rather than a cosmetic length. Focused verification passes
64 tests; the full repository gate passes 714 tests with 3 skips, MyPy, 14/14
LLM-interface checks, links, and AGENTS sync. This deterministic correction has
not received a new live replay, and the current plan does not authorize one.

## User-Authorized Revalidation

The user opened one revalidation after the post-correction gate landed. Input
custody remained exact:

- frozen result SHA-256: `ad49ca02b0baec8aa52d641ba71b093d0d9562c6a0037c44434f190ff97208e6`
- constraint SHA-256: `69b0397b3f7af711ab5af357f0a171b20c236be266494a4211c450be77dd3aa3`
- governed `llm_client`: `68949c9427ae4e2249aa2d6bc51949739385c275`
- model: `openrouter/deepseek/deepseek-v4-flash`, high reasoning
- per-call budget: `$0.30`; requested timeout: 900 seconds

The first trace, `plan020-terminal-revalidation-20260729T181449Z`, was
interrupted after provider dispatch. Its process is dead, its final lifecycle
state is `interrupted_or_abandoned`, and it produced no provider response or
semantic artifact.

The managed replacement trace,
`plan020-terminal-revalidation-v3-20260729T190625Z`, is bound to observed run
`run_d2ac81598722437c8fc0848881a230d9`. OpenRouter selected Morph. The provider
returned HTTP 502 after 85.7 seconds because its engine shut down during
generation. The response used `finish_reason=error`, which the installed
LiteLLM version rejected while converting the provider response. Lifecycle is
`started -> provider_dispatched -> heartbeats -> provider_error ->
retry_exhausted -> failed`; the outer run is `failed_after_call_start`.

No mechanism, independent audit, synthesis, central review, `result.json`, or
`report.html` was produced. The incomplete response is not evidence about the
corrected methodology or DeepSeek's analytical sufficiency. No further retry or
model switch occurred.

Artifact-custody correction: the prior replacement's ignored JSON artifacts
were removed with its linked worktree, contrary to the earlier claim that those
local files remained retained. Its durable database traces and committed
evidence summary remain. The current sanitized failure record is stored under
canonical `output/e2e/plan020-terminal-revalidation-20260729/`, outside the
disposable worktree. The raw exception, which contains provider response
headers, is retained mode `0600` in private local state outside the served
artifact tree.

## 2026-07-30 Alternate-Model And Retry Evidence

Fresh typed probes under pinned `llm_client` revision `68949c9` established:

- Luna medium: run `run_9d40b3b873f9425799ad64a935cf65fb` failed before
  content because no OpenRouter endpoint accepted the requested structured
  parameters.
- OpenRouter Terra medium: run `run_7424cd6bb81046339ea3e41227e83363`
  completed a typed probe in 1.3 seconds.
- direct Terra medium: run `run_ac1f00bfcb32443ca8f9716374345f35`
  failed with OpenAI `insufficient_quota`.
- Sol medium: run `run_e8b14e7ccc994f18847550109c28f3fe` failed before
  content because no OpenRouter endpoint accepted the requested structured
  parameters.

Trace `plan020-terra-medium-revalidation-20260729T222633Z`, observed run
`run_8f46584b875f4d99a50eb7bc9a76ca86`, preserved the unchanged frozen result
and constraint digests. Terra returned one valid candidate and one valid audit.
The audit satisfied the exact terminal constraint but required `stage_s5` to
split Orangery reconvening/referral from the later commission report and
article-by-article settlement adoption. It also weakened `edge_e3` and
`edge_e5` to observed sequence. This is a plausible methodological correction,
not a route failure, and the candidate remains `observed_unaccepted`.

Trace `plan020-terra-medium-repair-enabled-20260729T235130Z`, observed run
`run_b80c277c5b1d4355855c88cfea02c3ed`, configured two retries and one DAG
repair. Initial mechanism, initial audit, and replacement mechanism completed.
The repaired audit then received one provider dispatch and a remote disconnect.
Lifecycle is `started -> provider_dispatched -> heartbeat -> provider_error ->
retry_exhausted -> failed`; no attempt 1 or 2 dispatch exists. Therefore the
Process Tracing retry value was propagated, but the shared client's error
classification prevented effective retry.

Recovery commit `56c3ccc` is a tested candidate branch, not canonical. It adds
explicit terminal retry and DAG-repair budgets plus per-attempt candidate/audit
checkpoints. Its full gate passes 724 tests with 3 skips. It has no successful
live terminal `result.json` or `report.html` and is not accepted for merge or
demo promotion.
