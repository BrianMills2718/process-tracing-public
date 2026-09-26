# Plan 051 Slice B canary — PsychosisBank terminal claim repair (2026-09-24)

One bounded repair round against the real blocked result of the 2026-09-23
PsychosisBank run. That run ended at the central claim review. The
normal route had no repair at that gate then.

- **Input:** `mixed_methods_workbench` commit `c640b50`,
  `examples/runs/psychosisbank-synthesis-20260923/pt-generated/result_blocked_prepublication.json`
  (sha256 `7f857437b1be5636c528f96ca10c0b231be14fc578d8bdcbf13a7b689615c725`).
- **Route:** `scripts/repair_frozen_terminal.py` under the manifest-bound runtime,
  with `--surgical-synthesis-repair`, `--initial-review` set to the blocked review,
  and the constraint `terminal_repair_plan.json` produced by
  `build_terminal_repair_plan`. That is exactly one round of
  `run_bounded_terminal_claim_repair`. Model `openrouter/openai/gpt-5.6-luna`,
  reasoning effort medium, budget cap $5, trace `plan051-canary-psychosisbank-r1`,
  observed run `run_64d427f7a1a34766b548bf7eeaaae948`.
- **Full artifacts** (plus `report.html` and per-target review checkpoints):
  `~/projects/data/process_tracing/plan051-canary-psychosisbank-20260924/`.

## Result

The review was **accepted after one round**. The result is publishable
(`result.json`, sha256 in `terminal_repair_completion.json`).

| Measure | Value |
|---|---|
| Blocking claims before | 3 (1 fabricated, 2 substantive overstatements) across 3 targets |
| Targets whose text changed | 3: `stage_s4`, `edge_relationship_e2`, `edge_relationship_e4` (exactly the targets named by failed claims) |
| Targets carried forward, not re-judged | 18 of 21 |
| Targets judged fresh | 3 (the patched ones) |
| Model calls recorded | 7 (1 prose patch, 3 inventory, 3 review); plus 1 schema-validation retry inside the patch call |
| Tokens | 28,849 |
| Cost | $0.0087 |
| Claims after | 53 grounded, 3 composite (non-blocking), 0 blocking |

For comparison, the 2026-08-18 Brumaire incident spent about $42 in one hour
on rounds that re-reviewed every target from scratch.

## What changed in the prose

Each rewrite narrows the sentence to what the reviewer said the evidence
supports. None adds a new claim.

| Target | Before | After | Reviewer's objection |
|---|---|---|---|
| `stage_s4` | AdminView creation received NIH FAIR grant funding. | Funding was reported in 2023. | The evidence reports only that AdminView was funded in 2023. It does not establish creation, NIH, or FAIR grant funding. |
| `edge_relationship_e2` | barriers were followed by proposed consent and governance responses | Barriers and proposed consent and governance responses were documented. | The evidence supports both barriers and responses, but not that the responses followed the barriers. |
| `edge_relationship_e4` | funding preceded the documented access architecture | Funding supported formatting and curation. | The evidence supports funding for formatting and curation, but not the claimed ordering. |

## Limits

- One case and one round. This shows the loop can converge on a real
  blocked result. It does not show convergence is typical.
- Carry-forward keeps whichever way the first judgment landed. Reviewer
  instability is hidden, not measured. The external comparison in Plan 047
  is where accuracy is measured.
- Narrowing honestly removes unsupported ordering claims from two mechanism
  edges. The mechanism reads weaker as a result, which is the correct outcome
  when the source does not support the ordering.
