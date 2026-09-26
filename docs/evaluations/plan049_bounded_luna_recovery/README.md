# Plan 049 evidence — CONTROL-002 bounded Luna recovery

Date: 2026-09-25. Branch `plan049/bounded-luna-recovery`.

**Outcome so far:** slices A–C are built and tested without a provider. Slice D
(the paid one-document canary and the 2–5-document scale check) is **stopped
before any spend**: the shared `llm_client` refused the first call because the
`process_tracing` project has already spent $3.01 of its $2.00 monthly
allowance for September. Raising that allowance is a human decision. Nothing
in this note claims a canary passed.

## What changed (slices A–C)

| Plan requirement | As built |
|---|---|
| Typed span identity | Each extracted evidence item and text hypothesis returns `source_span_id`, typed as an enum of the chunk's admissible span IDs, beside its quote. An unknown or missing ID fails schema validation. |
| Quote checked in the selected span | Code checks the quote inside the span the model picked (typography/whitespace-normalized, then scan-noise tolerant, see below). The same words in two spans are fine. |
| No implicit repair fan-out | An item whose quote is not in its selected span is withheld as a `SourceAnchorExclusion` (`reason: quote_not_in_selected_span`). Extraction makes no second call. `run_extract` no longer takes a repair model; `--grounding-repair-model` applies to refinement only. |
| Compact edge transport | The edge inventory carries descriptions, the short quote, and span/source IDs — never the span body — at every size. It fails before dispatch when it exceeds the edge task's prompt ceiling. |
| Prompt ceilings | `pt/llm.py` `TASK_MAX_PROMPT_TOKENS`: inventory 32k, structure 150k, edges 60k tokens; every other task 200k (≈19% of the ~1.05M-token Luna/DeepSeek context). |
| Forecast admission | Every `call_llm` forwards `max_prompt_tokens` and `budget_reservation="forecast"`. The shared client prices (prompt ceiling × input price + output cap × output price) × attempts and rejects the call before dispatch when settled spend plus that reservation would cross the run budget. Normal CLI runs reserve per call in `reserved_concurrent` mode instead of a flat quarter of the budget. |
| Runtime pin | `config/llm_client_runtime.json` → `d54f9294663c7d85b50afd86d4446e48bb262c57`. See "Pin choice". |
| Zero fallbacks | Root `llm_client_fallbacks.json` declares `fallbacks: []`. `make check` runs `llm_client.model_policy_audit . --fallback-inventory --strict` through the pinned runtime. `validate_model_route` rejects any MiniMax model, even through `PT_EXPERIMENTAL_MODEL_ALLOWLIST`. |
| Frozen runners | Unchanged. `runner/HISTORICAL_DO_NOT_RUN.md` in the CONTROL-002 data root marks them historical; a test asserts no maintained file or Makefile target names them. |
| Ladder tooling | `scripts/control002_ladder.py` (`list`, `prepare`, `metrics`) builds exact page subsets of frozen Corpus A and computes the slice-D gates from the observability store. |

### Ported from the 2026-09-24 session

A previous session built an unmerged version of this plan on
`worktrees/plan049-luna-recovery` (never pushed; now backed up as
`origin/wip/unpushed/plan049-luna-recovery-20260924`). Two of its findings came
from live CIA runs and are ported here with their tests:

1. **Scan-noise-tolerant quote location** (its commit `244fc85`). OCR puts
   punctuation inside words and swaps letters. A quote of at least 12
   letters/digits matches on letters and digits alone; one of at least 20 may
   also differ by one edit per 20. The persisted quote is the exact span slice.
   Measured effect on its document-57 runs: 29 of 48 items excluded with
   exact matching (run r2) versus 0 of 39 with the tolerant match (run r3).
   The two runs are separate model responses, so this is an observation, not
   a controlled comparison.
2. **Central-claim locator fix** (its commit `0a5679b`): a reviewer locator such
   as `/absence/source_silence_likelihoods` that repeats the artifact name is
   restored when the stripped path resolves exactly. Its run r1 failed on
   exactly this.

## Pin choice

The plan names `bf921c37`. The pin is `d54f929` instead, because:

- both contain `execution/budget_forecast.py` and `fallback_policy.py`, and the
  full test suite gave the same result on both before the scan-tolerance port (1,500 passed; the same 7
  known failures, below);
- `d54f929` is the revision the 2026-09-24 Luna runs used: 152 calls under
  `plan049-*` traces, none failed, forecast never below actual;
- neither contains the `3da87cb` Responses-API output-cap fix (`3da87cb` was a
  fix branch, not merged). That fix matters only for bare OpenAI model names;
  every approved Process Tracing route is `openrouter/…`, which uses Chat
  Completions.

## Provider-free evidence (ran)

Command (from the worktree, pinned runtime first on the path):

```bash
PYTHONPATH=".:tests:$HOME/.local/share/process_tracing/llm_client/d54f9294663c7d85b50afd86d4446e48bb262c57" \
  .venv/bin/python -m pytest tests -q
```

Result after rebasing on master `986d79e` (which fixed the previously known
preregistration-drift and placeholder-model failures): 1,519 passed, 4 skipped,
0 failed.

Plan 049 tests (all pass):

| Required test | Test |
|---|---|
| Typed span ID required; unknown ID fails | `test_extraction_requires_an_admissible_typed_span_id` |
| Valid span + contained quote materializes without repair | `test_fresh_extraction_binds_the_selected_span`, `test_fresh_packet_extraction_materializes_exact_span_and_known_source` |
| Malformed pair excluded with zero extra calls | `test_malformed_quote_is_excluded_with_zero_additional_llm_calls`, `test_exclusion_persists_and_withholds_ungrounded_structure` |
| Duplicate quote in two spans valid when one is selected | `test_duplicate_quote_in_two_spans_is_valid_when_one_span_is_selected` |
| Edge inventory has no `source_text`; fails before dispatch above cap | `test_edge_inventory_never_carries_a_source_body`, `test_oversized_edge_prompt_fails_before_the_edge_call` |
| Edge prompt growth linear in node metadata | `test_edge_inventory_grows_with_node_metadata_not_source_body_size` (a 300× larger source body leaves the inventory byte-identical; doubling items doubles it) |
| Fallback inventory empty, strict audit passes | `test_repository_declares_zero_model_fallbacks`, `test_strict_fallback_inventory_passes_with_zero_sites` |
| MiniMax rejected | `test_minimax_is_rejected_even_through_the_experimental_allowlist`, `test_maintained_source_selects_no_minimax_route` |
| Forecast blocks over-budget call before provider | `test_call_that_would_cross_remaining_budget_is_rejected_before_dispatch` (real `pt.llm` → real pinned `llm_client`; only the provider function is replaced and asserted never called) |
| Forecast settles actual cost, releases capacity | `test_forecast_reservation_settles_actual_cost_and_releases_capacity` (durable reservation row: reserved = priced forecast, settled = observed $0.0031) |
| Oversized prompt rejected before provider | `test_oversized_prompt_is_rejected_before_dispatch` |
| Stopped run keeps exact-resume eligibility | `test_edge_call_rejection_preserves_completed_inventory_checkpoints` (a rejected edge call leaves both inventory checkpoints; the rerun repays neither) |
| Scan-noise tolerance | five `test_scan_tolerant_*` / `test_materialized_scan_quote_*` tests on verbatim document-57 text |

Non-vacuity check: with `budget_reservation` forced to `0.0` in `call_llm`, the
three admission tests fail.

Strict fallback inventory receipt:

```text
$ .venv/bin/python scripts/runtime/llm_client_runtime.py run llm_client.model_policy_audit . --fallback-inventory --strict
FALLBACK INVENTORY OK: no fallback sites or declarations
```

## Slice D — stopped before spend

Canary subset (document 60, McCone memorandum for the file, 19 October 1962,
pages 159–162, 9,155 characters, two extraction chunks):

```bash
.venv/bin/python scripts/control002_ladder.py prepare --documents 60 \
  --output-dir ~/projects/data/process_tracing/control_002_cuban_jupiter/runs/plan049-canary-doc60-20260925
# subset_sha256 c352d94624038d017250c415f430697edbdc6e96fbd704ed6ef30bedffc46fab
make run INPUT=<run>/corpus_subset.txt RUN_OUTPUT_DIR=<run> \
  PIPELINE_MODEL=openrouter/openai/gpt-5.6-luna MAX_BUDGET=0.75 REASONING_EFFORT=medium \
  PT_ARGS="--research-question '<frozen CONTROL-002 question>' --trace-id plan049-canary-doc60-20260925 \
    --mechanism-audit-route bounded --terminal-repair-attempts 1 --partition-repair-attempts 2 \
    --prediction-audit-attempts 0 --central-claim-review-workers 1"
```

Result: the first extraction call was refused before dispatch:

```text
LLM structured call failed: Project 'process_tracing' has spent $2.9459 of its
$2.00 monthly allowance. Further spend needs a human decision: raise it with
LLM_CLIENT_PROJECT_MONTHLY_BUDGET, or set it to 0 to disable the monthly cap.
```

Observability: zero `llm_calls` rows under `plan049-canary-doc60-20260925`;
September `process_tracing` spend is $3.01 across 798 calls, most of it Plan 050
Romania and PsychosisBank runs. Console log:
`control_002_cuban_jupiter/runs/plan049-canary-doc60-20260925.console.log`.

The $2 default comes from `DEFAULT_PROJECT_MONTHLY_BUDGET_USD` in the pinned
`llm_client`. The same cap will also stop Plan 047's blind run, whose budget is
$8.48.

Live spend by this session: **$0.00**.

## Prior-session live traces (2026-09-24, unmerged code)

These are authentic Luna runs of the earlier implementation, not of this
branch. They are recorded because they measured the same seams. Metrics files
in this directory were computed with `control002_ladder.py metrics` against the
shared observability store (prompt-ceiling fractions use this branch's
ceilings).

| Trace | Docs | Calls | Cost | Excluded / kept items | Edge prompt tokens | Terminal |
|---|---|---|---|---|---|---|
| `plan049-canary-cia-doc57` | 1 (doc 57) | 54 | $0.238 | 10 / 35 | 5,235 | failed: claim-review locator bug (now fixed) |
| `plan049-canary-cia-doc57-r2` | 1 | 82 | $0.273 | 29 / 19 | 3,909 | blocked: central claim review after one repair |
| `plan049-canary-cia-doc57-r3` | 1 | 10 | $0.049 | 0 / 39 | 6,824 | blocked: partition gate |
| `plan049-scale-cia-3doc` | 3 (docs 54, 57, 60) | 6 | $0.038 | 1 / 94 | 13,226 | process ended mid-extraction, no error logged |

What they show:

- zero `source_anchor_repair` calls in all four; one model (Luna) only;
- every settled cost was below its forecast reservation;
- no prompt reached 25% of this branch's ceilings; the edge prompt for three
  documents was 13,226 tokens against a 60,000 ceiling;
- the partition audit in r3 rejected the frozen CONTROL-002 research question
  itself: "research question is not a singular, discriminating causal
  question". That is a Plan 047 design issue, not a transport defect, and it
  will recur on any subset until the question or the gate is addressed.

## Acceptance status

| Criterion | Status | Evidence |
|---|---|---|
| No implicit anchor-repair call | met | provider-free tests above; zero repair calls in four live prior-session traces |
| Edge prompt growth linear in node metadata | met (deterministic measurement) | `test_edge_inventory_grows_with_node_metadata_not_source_body_size`; live 1→3-document edge prompts 6.8k→13.2k tokens on the earlier code |
| Zero declared fallbacks, strict inventory passes | met | receipt above; `make check` step |
| Over-budget worst case rejected before dispatch, resumable | met | admission and checkpoint-resume tests above |
| One authentic one-document Luna canary passes | **not met — blocked** | project monthly cap; $0 spent |
| Bounded 2–5-document scale check passes or stops with a measured blocker | **not met — blocked** | not started; depends on the canary |
| Plan 047 records this repair as successor; Plan 048 stays blocked | met | Plan 047 "Runtime custody" and its Plan 049 amendment; Plan 048 status "Planned / blocked" |
