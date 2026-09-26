---
status: current
owner: process-tracing
updated: 2026-07-22
plan: 013
---

# Plan 013 Evidence - Compact Mechanism Critic Context

## Certified Claim

The mechanism critic no longer receives a complete repeated discriminator
resolution. Deterministic code validates that full authority against current
extraction, partition, and testing state, hashes its canonical bytes, and
derives a typed context containing:

- every terminal accepted discriminator with exact evidence, rival,
  prediction, likelihood-ratio, contrast, and judgment references;
- every prior rejected judgment with attempt, testing hash, failure class,
  reasoning, and repair guidance; and
- attempt counts and reviewer lineage.

The complete `DiscriminatorAuditResolution` remains unchanged in the result and
staged artifacts. This evidence certifies the compact serialization and its
application to the supplied Brumaire corpus. It does not certify historical
truth, corpus completeness, or cross-case critic calibration.

## Executed Revision

- Branch: `plan013-compact-mechanism-critic-context`
- Implementation commit: `593df55070bd50312b8ac5e54fa5895edbd56ae5`
- Input authority:
  `output/plan012_live_brumaire_crossmodel_v2/result.json`
- Candidate mechanism hash:
  `91f8e7141ac1a73d13d6b191825611e8bdeb1ae95233333b98d29c3785c80ebf`
- Complete discriminator-resolution hash:
  `b8650d8bc20b14aaae1de21540edc8337c610b00c28008a70a9605c554565a3b`

## Deterministic Evidence

The retained Plan 012 artifact produced:

| Readout | Complete | Compact | Result |
| --- | ---: | ---: | --- |
| discriminator context characters | 421,320 | 33,306 | 92.09% reduction |
| terminal accepted identities | 10 | 10 | exact set equality |
| prior rejected identities | 23 | 23 | exact set equality |
| complete user prompt characters | 491,693 | 104,157 | 78.82% reduction |
| provider-compatible token estimate | 248,394 recorded previously | 26,928 | 89.16% reduction |

The token figure for Plan 013 is a local tokenizer estimate, not provider
accounting. The agent-SDK observability row retained complete input/output but
left aggregate token columns null; C-039 owns that accounting defect.

Tests cover:

- byte-stable canonical projection;
- exact accepted and rejection lineage;
- repeated rejection identities across distinct attempts;
- omission of repeated source, hypothesis, mechanism, and prediction prose;
- stale testing lineage rejected before any LLM call;
- compact context and authority hash present in the rendered prompt;
- terminal accepted entries as the sole operative discriminator whitelist; and
- normal pipeline, report, and staged-host paths.

Final `make check` result:

- 593 tests passed, two skipped;
- mypy passed for 48 source files;
- all 14 semantic modules use the governed LLM interface;
- Markdown links passed; and
- generated `AGENTS.md` synchronization passed.

## Live Provider Evidence

The first attempt used the historical Plan 012 model alias
`claude-haiku-4-5`. It reached OpenRouter but failed before inference:

- trace:
  `plan013-live-brumaire-compact-crossmodel-mechanism-audit-1`;
- call ID: `14593907`;
- result: HTTP 402, insufficient account credits for the 12,000-token output
  allowance; and
- disposition: capability failure only, not a semantic result.

A real structured route probe then verified `claude-code/opus`:

- trace: `plan013-claude-code-route-probe`;
- call ID: `14594909`;
- execution path: `agent_sdk`;
- response: schema-valid `status=ready`; and
- billing mode: subscription included.

## Successful Non-Mocked Changed-Slice E2E

The exact Plan 012 candidate, accepted corpus, frozen rivals, partition,
testing artifact, and discriminator resolution were replayed through
`_resolve_mechanism_audit`. This exercises the changed prompt boundary, real
independent model, structured validation, deterministic correction, result
construction, and report rendering.

- Output:
  `output/plan013_live_brumaire_compact_crossmodel`
- Critic: `claude-code/opus`
- Repair model if needed: `codex/gpt-5.4` (not invoked)
- Trace:
  `plan013-live-brumaire-compact-crossmodel-agent-mechanism-audit-1`
- Call ID: `14595457`
- Execution path: `agent_sdk`
- Latency: 130.324 seconds recorded by `llm_client`
- LLM attempts: one
- Validation repairs: zero
- Full-DAG replacement attempts: zero

The response:

- matched the exact candidate hash;
- covered all seven stages and six edges exactly once;
- accepted `e1` through `e5`;
- weakened `e6` from `supported_causal_link` to `observed_sequence`;
- produced one advisory, directly observed recommendation to split the initial
  consular settlement from later Year VIII personalist drafting; and
- cited only known evidence, hypothesis, and prediction IDs.

The `e6` correction is methodologically coherent given the packet: later
legitimation is observed after the settlement, but the corpus does not trace
the settlement as producing the later legitimating actions. `observed_sequence`
therefore states what is established without upgrading sequence to causation.

## Trace Inspection

The exact retained input has:

| Section | Characters |
| --- | ---: |
| candidate DAG | 10,989 |
| extracted events/mechanisms/relations | 15,832 |
| accepted-corpus evidence | 36,177 |
| frozen rivals/predictions | 3,861 |
| compact discriminator context | 33,357 including heading/spacing |
| complete user message | 104,157 |

Local token counters for Anthropic-compatible and GPT tokenization both report
approximately 27,000 input tokens. The trace stores 112,418 serialized message
characters and a 9,201-character structured response. Aggregate agent-SDK
token fields are null, so no exact provider token or cost claim is made.

The final resolution passed `require_mechanism_audit_integrity`. Result auditing
reported:

- conditional analysis readiness: 100/100;
- methodology coverage: 15/15;
- report-surface score: 100/100; and
- broader claim-scope readiness: 82/100.

The remaining cap is the accepted source packet's unresolved high-priority gap
for private correspondence among principal conspirators.

## Artifact Hashes

- `result.json`:
  `dec4c54554ee424f5d36ba12054fc9d6449f8aec9aac004f0664703bf42b0822`
- `report.html`:
  `6309fef5952e4b71eb3cd4115d036e81b1511f5f2492e2e91400fbd46ca9159f`
- `mechanism_audit_resolution.json`:
  `8a7916e504349a4d90ca11c3fd850df5a2185cebfb9250c24207eb4be578a10d`
- `mechanism_trace.json`:
  `5d0ff254c915f9c4f124753181de79460817702103b930e9111e0bd3899c72dd`

## Adversarial Disposition

No blocker remains for Plan 013's compact-context claim. During review, a
proposed duplicate-rejection error was removed because repeated judgments
across attempts are legitimate lineage. The prompt was also tightened so only
terminal accepted entries are operative; earlier accepted rows removed by
coherent likelihood repair cannot ground supported mechanism edges.

Open concerns:

- C-039: exact route/cost/token persistence remains incomplete.
- C-033/C-036: dependence calibration remains publication-strength work.
- C-041: the report still depends on external CDN assets.
- The independent mechanism critic still needs a materially different live
  corpus before any cross-case calibration claim.

## Acceptance Disposition

R1-R9 in Plan 013 are satisfied for the corpus-conditional pilot claim, with
the live token threshold supported by a deterministic tokenizer estimate
rather than provider-accounting fields. Plan 013 is complete.
