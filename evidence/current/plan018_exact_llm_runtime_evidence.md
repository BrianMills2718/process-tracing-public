# Plan 018 Exact LLM Runtime Evidence

## Decision

Plan 018 is complete for the current Git-backed local execution contract.
Governed CLI and interactive-host runs now fail before an LLM call unless the
imported `llm_client` matches the exact clean revision selected in
`config/llm_client_runtime.json`. Explicit reasoning effort, model
justification, budget, timeout, and trace controls are run-scoped.

This does not certify DeepSeek V4 Flash for extraction or full-pipeline use.

## Deterministic Evidence

- Focused runtime, LLM-boundary, CLI, pipeline, schema, and host tests: 138
  passed, 1 skipped.
- Full `make check`: 655 passed, 3 skipped; mypy passed for 50 source files;
  LLM compliance, Markdown links, and AGENTS synchronization passed.
- Exact clean fixture accepted with complete provenance.
- Wrong revision and tracked-dirty fixture both failed closed.
- Ambient editable import `b63cba1` failed against required revision
  `07b168ffc10ab28834d8571fdf48aa9b775d57bc` before execution.

## Live Non-Mocked E2E

- Trace: `plan018-governed-cli-gemini25flash-20260724T073000Z`
- Corpus: `input_text/benchmark/confound_planted.txt`
- Model: `gemini/gemini-2.5-flash`
- Runtime revision: `07b168ffc10ab28834d8571fdf48aa9b775d57bc`
- Reasoning effort: `high`
- Hard deadline: 300 seconds per structured call
- Runtime: 440.2 seconds
- Result:
  `output/e2e/plan018-governed-cli-gemini25flash-20260724T073000Z/result.json`
- Report:
  `output/e2e/plan018-governed-cli-gemini25flash-20260724T073000Z/report.html`

The command did not set `LLM_CLIENT_TIMEOUT_POLICY`; the governed CLI activated
it. The run completed all 10 semantic tasks and produced the canonical JSON and
HTML. It encountered one provider 503 and two 429 cooldowns, then recovered
through the shared retry/cooldown policy.

Every successful trace snapshot retained:

- `request.control.reasoning_effort = high`;
- `request.control.timeout = 300`; and
- the nonempty model justification in `request.kwargs`.

`result.json` retained matching expected/actual revisions, the imported file,
Git root, clean tracked-worktree state, manifest digest, and
`llm_timeout_seconds = 300`.

## Artifact Audit

- Corpus-conditional readiness: 82/100
- Broader claim-scope readiness: 78/100
- Methodology contract coverage: 15/15
- Report surface: 100/100

The caps are expected properties of the small accepted corpus: no source
packet, one rival pair without an accepted discriminator, and limited
outcome-proximate evidence. They do not invalidate the runtime migration.

## Mandatory Completion Gate

The repository completion script then ran a second live E2E with the exact
runtime and the serialized segmented-source fixture:

- trace: `completion-gate-20260724T074446Z`;
- model: `openrouter/google/gemini-3.1-pro-preview`;
- live E2E: passed in 497.52 seconds;
- complete gate: 654 unit tests passed, smoke E2E passed, live E2E passed,
  and doc coupling passed;
- corpus-conditional readiness: 100/100;
- broader claim-scope readiness: 78/100;
- methodology contract coverage: 15/15.

Its result retained the exact clean runtime revision, 300-second deadline,
segmented producer revision `75963cc4fdb0208e0108947e6b156a8d9895b648`,
and confirmatory-eligible theory-first exposure status.

Two prior completion-gate attempts failed loudly for external reasons: direct
Gemini exhausted its free-tier quota, and the first OpenRouter attempt
disconnected during the initial call. A small OpenRouter structured probe
passed before the successful unchanged retry. Failed attempts are retained as
provider evidence, not counted as completion.

## Interrupted Controls

An all-GPT-5.4 exact-bound run completed theory freezing, both extraction
calls, and partition audit before manual interruption during diagnostic
testing because the route was too slow for this migration proof. An earlier
launch was stopped immediately after the shared client reported that a
shell-requested timeout was banned. Neither interrupted run is treated as E2E
completion evidence; the latter exposed and motivated the typed timeout fix.

## Residual Risk

The current manifest assumes a Git worktree. A packaged or deployed build will
need immutable build provenance rather than Git status. Updating the selected
client revision is a reviewed behavioral change requiring deterministic gates
and a fresh live trace.
