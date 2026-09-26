---
doc_role: active_authority
authority: scoped
status: complete
created: 2026-07-25
---

# Plan 026 - Terminal Chain Retry Bound

**Status:** Complete
**Type:** deterministic recovery control
**Predecessor:** Plan 025 central-review empty-content exhaustion
**Outcome:** a terminal-only runner can set one explicit shared-client retry
budget for every LLM subcall, with a zero-retry mode that fails after the first
provider/parse failure and does not alter the frozen Council inputs.

## Boundary

Plan 025 set `num_retries=0` only on mechanism production. Its downstream
mechanism audit, synthesis, and central claim inventory/review calls retained
their ordinary client defaults. This plan changes policy propagation and tests
only. It does not dispatch a model call, alter prompts, corpus, evidence,
hypotheses, numerical values, the terminal DAG, or the central-review judgment
rules.

```mermaid
flowchart LR
  C[Terminal CLI retry budget] --> M[mechanism producer]
  C --> A[mechanism audit]
  C --> S[synthesis]
  C --> I[claim inventory]
  C --> R[claim judgment]
  M --> G[terminal gates]
  A --> G
  S --> G
  I --> G
  R --> G
```

## Contract

- The CLI and frozen-terminal runner own `terminal_num_retries`.
- Every terminal LLM boundary receives that exact value.
- `0` means one project-level dispatch per logical subcall; any error is
  retained and raised. It does not claim to override an opaque provider's own
  request handling.
- Ordinary non-terminal pipeline defaults are unchanged.
- Tests must capture each downstream call's argument and cover an injected
  central-inventory failure without a second project-level dispatch.

## Acceptance

1. The frozen-terminal API and CLI reject negative retry budgets.
2. Focused tests prove exact propagation to producer, audit, synthesis,
   inventory, and judgment calls.
3. A zero-retry injected failure records one attempted call and fails loudly.
4. Existing normal-pipeline retry behavior remains covered and unchanged.
5. No live model call occurs in this plan.

## Next Decision

After deterministic acceptance, run one isolated `stage_s1` central-inventory
capability probe with retry budget zero. A future full terminal chain needs
separate authorization and must use its observed probe result.

## Observed Outcome

The frozen-terminal runner now owns `terminal_num_retries` (CLI default `0`)
and forwards it to mechanism production, mechanism audit, mechanism-repair
production if reached, synthesis, central-claim inventory, and central-claim
judgment. The terminal path also fixes local mechanism-critic validation repair
at zero. Ordinary pipeline defaults are unchanged.

Focused acceptance evidence: `83 passed`. Governed validation: `709 passed,
3 skipped`, clean mypy, and 100% LLM-interface compliance. The Markdown-link
stage of `make check` remains blocked only by the inherited dangling links from
Plan 006 to removed historical Plans 002/003. No model was dispatched.

**Historical implementation checkpoint:** `5ef2492` on
`plan022-terminal-integration`. This commit was never merged into `master`, so
the earlier Complete status was incorrect.

## 2026-07-30 Recovery Evidence

Recovery commit `56c3ccc`, merged through PR #17 at canonical commit `4ee2fa9`,
ports the
retry contract onto the later hash-bound terminal-constraint implementation,
separates the LLM-call retry budget from the DAG-repair budget, and checkpoints
each candidate and completed audit before a later call can fail. The final
integration gate passes 732 tests with 3 skips, MyPy, LLM-interface compliance,
Markdown links, and generated-agent synchronization.

Live Terra trace `plan020-terra-medium-repair-enabled-20260729T235130Z`
configured `terminal_num_retries=2`. Its repaired-audit call received one
provider dispatch and then a remote disconnect classified as terminal
`APIError`; the shared client recorded `retry_exhausted` without attempts 1 or
2. This proves project-side propagation but not effective retry for that error
class. No valid terminal `result.json` or `report.html` exists, so the canonical
recovery capability must not be treated as accepted Plan 026 closure.

## 2026-07-30 Live Certification

Shared-client revisions `d0e550a` and `0d60ee2` are now pinned through the
governed runtime. Trace
`plan020-terra-medium-derived-offsets-v1-20260730T021856Z` reproduced the exact
remote-disconnect message that previously stopped after attempt zero. The call
was classified transient, retained ordinal zero, and redispatched successfully
at ordinal one. Later rate-limit responses also exercised bounded redispatch.

The retry behavior is therefore live-certified. Plan 026 remains open because
the same run exhausted external OpenRouter credit during central claim review
before a terminal result/report could be published. Hash-validated resume is
implemented and tested, but the ignored checkout directory that held the
accepted mechanism, audit, synthesis, and completed target reviews was
subsequently lost. Exact resume now requires recovery of provider-retained
generation content or those original files; any replacement run must write its
checkpoints under a preserved data root outside the repository checkout.

## 2026-07-31 Codex-Subscription Luna Recovery

The governed runtime now pins shared-client revision
`327304cffcbf022fe5ac09c5c05e645c931b75af` and routes
`codex/gpt-5.6-luna` through the authenticated Codex CLI with read-only
sandboxing, no approvals, no MCP servers, and no provider fallback. A direct
typed probe and the retained full analytical lineage completed with
`subscription_included` billing and zero marginal cost.

The first full Luna run reached terminal review after an accepted 11-stage,
12-edge mechanism. Codex rejected the review schema because `uniqueItems` is
not supported. Uniqueness is now enforced only by client-side Pydantic
validators, and the same retained lineage resumed through all 55 live terminal
calls without repeating upstream inference. Final aggregation then exposed
that per-target inventories legitimately reuse local claim IDs; aggregate
identity is now `(target_id, claim_id)`. The full repository gate passes 737
tests with 3 skips, MyPy across 52 files, 14/14 LLM-interface checks, Markdown
links, and generated-agent synchronization.

All retained bytes now live under
`~/projects/data/process_tracing/plan020-luna-medium-patched-20260731T100000Z/`,
including `result_unaccepted.json`, the blocked aggregate review, mechanism
lineage, and 56 target checkpoint files. The review contains 110 atomic claims
and blocks eight claims across seven targets. This is semantic failure evidence,
not retry, authentication, transport, or schema failure. Plan 026 therefore
remains open only for an accepted terminal result/report; the fastest next
action is one typed multi-target terminal-only repair over this frozen lineage,
not another full analytical run.

## Pre-registered Luna Multi-target Terminal Repair

**Claim:** one typed terminal-only replacement can remove the seven rejected
target statements while preserving every upstream and numerical field in the
frozen Luna result. **Decision:** an accepted mechanism audit, central review,
publishability check, and immutable-field comparison advance the lineage to
artifact/UI review; any material audit finding, rejected claim, lifecycle
failure, or upstream drift stops the attempt and keeps the demo gate closed.

- Unit and population: the single preserved 18 Brumaire demo lineage at
  `result_unaccepted.json`; this is a qualitative capability probe, not a
  representative or comparative model evaluation.
- Baseline digest:
  `c5b8f8d32415d7ae9f160f6f885f753fe3eb9d80ea053c9c3032c99b89e89ebd`.
- System under test: the committed multi-target terminal-repair runner,
  authenticated `codex/gpt-5.6-luna`, runtime revision
  `327304cffcbf022fe5ac09c5c05e645c931b75af`, medium reasoning, and the exact
  seven-directive repair plan.
- Primary criterion: terminal `result.json` and `report.html` exist and pass
  `require_publishable_result`; every central claim is `entailed`.
- Integrity criteria: five mechanism directives appear in the independent
  audit ledger, two synthesis directives reach only synthesis, all 22 frozen
  upstream field hashes match, and no fallback route executes.
- Controls: the canonical baseline and plan load as the positive preflight;
  duplicate directives, synthesis-only plans, unsupported schema keywords,
  same-target duplicate claim IDs, and immutable-field mutation are retained
  executable negative controls.
- Budget and stopping rule: one mechanism candidate, no automatic DAG
  replacement, at most one shared-client retry per logical terminal subcall,
  and a $1 per-call hard ceiling that remains subscription-included in observed
  Luna evidence. A semantic block is final for this attempt.
- Artifacts: write only under
  `~/projects/data/process_tracing/plan020-luna-multitarget-terminal-repair-20260731/`
  with a durable observed run and child traces.
- Non-claims: historical truth, generalization beyond this lineage, model
  superiority, representative quality, and demo readiness before independent
  execution-based sign-off.

## First Multi-target Outcome And Independent Sign-off

Trace `plan020-luna-multitarget-terminal-repair-20260731`, observed run
`run_5f54a83d7d69497eb0dd7ddbd8006c01`, completed exactly one Luna mechanism
candidate and one independent audit on commit `0f204a4`. Both calls completed
without retry, fallback, or error using subscription-included billing at zero
marginal cost. The audit rejected the 13-stage candidate: it conflated executive
containment with Barras's resignation, omitted the directly observed military
mobilization/perimeter and republican-restoration proclamation, and found one
external constraint mistyped as a transition even though its accepted
personalist-reshaping proposition belongs in an observed stage. Four of the
other original mechanism constraints passed.

A fresh execution-based verifier reproduced 64 focused tests, nine explicit
negative controls, the exact two-call lifecycle, baseline and constraint
digests, all 22 immutable hashes, and the canonical candidate/audit hash. Its
verdict was `SIGNED-OFF` for rejecting the attempt as demo-ready and permitting
only a newly pre-registered successor that corrects the constraint type and
includes all three material audit findings. No synthesis, central review,
`result.json`, or `report.html` was produced.

## Pre-registered Evidence-bound Successor

**Claim and decision:** one successor plan containing all prior blocks plus the
complete signed-off audit diagnosis can produce an accepted terminal artifact
without changing frozen upstream state. Acceptance advances to artifact and UI
review; any material audit finding, rejected claim, lifecycle failure, or hash
drift stops this successor and keeps the demo gate closed.

- Constraint artifact:
  `020_luna_multi_target_terminal_repair_v2.json`, SHA-256
  `e0241452ccaf4036a3e222de4e14faa9de614bb292f6ab298924e3e290f6fe21`.
- Typed boundary: ten directives; eight mechanism directives carry exact
  evidence/prediction IDs into the independent audit ledger, while two
  synthesis directives remain prose-only.
- Corrected class mechanism: personalist reshaping is a stage constraint with
  a semantic target, not a requirement that a newly generated DAG reuse old
  edge `e2`.
- Complete material findings: split containment from resignation; retain a
  mobilization/perimeter stage; retain a republican-restoration proclamation
  stage without treating public framing as independent causal proof.
- Execution bound: one candidate, one independent audit, zero automatic DAG
  replacements, at most one shared-client retry per logical subcall, and the
  same authenticated Luna/runtime/baseline contract. Output goes to a fresh
  preserved data directory.
- Non-claims remain unchanged: this is one non-representative demo-lineage
  probe, not generalization, model superiority, historical truth, or a ship
  decision.

## Successor Runtime Outcome

The successor was dispatched on clean commit `cf73f23` with the exact
pre-registered constraint digest. Trace
`plan020-luna-multitarget-terminal-repair-v2-20260731`, observed run
`run_5bd9d835ba1e4da496e3804af5dfd65b`, failed during its first mechanism call
before any model response or semantic artifact. Codex CLI reported that the
ChatGPT subscription usage limit had been reached and gave “Aug 6th, 2026 11:19
AM” as the next attempt time. The durable run records one started and failed
child lifecycle, zero completed `llm_calls`, no candidate, and no fallback.

This run is infrastructure-invalid for semantic evaluation. It does not consume
the successor's one-candidate budget and does not change the signed-off v1
diagnosis. Exact resume requires the same committed code, baseline SHA-256
`c5b8f8d32415d7ae9f160f6f885f753fe3eb9d80ea053c9c3032c99b89e89ebd`,
constraint SHA-256
`e0241452ccaf4036a3e222de4e14faa9de614bb292f6ab298924e3e290f6fe21`, model,
reasoning, and bounds after subscription capacity returns, writing to a fresh
preserved output directory. Until then the demo gate remains closed for runtime
availability, not for a new methodological finding.

## 2026-08-03 Closeout Reconciliation

The later preserved OpenRouter Luna lineage at
`~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/`
supplies the live terminal `result.json` and `report.html` that this recovery
plan previously lacked. Its accepted mechanism audit, synthesis, and 158/158
entailed atomic claims share one frozen lineage. The retry/checkpoint mechanism
was already live-certified, so the retained terminal outcome closes Plan 026
without another provider call. Earlier blocked successor outcomes above remain
valid historical evidence for their exact routes and timestamps.
