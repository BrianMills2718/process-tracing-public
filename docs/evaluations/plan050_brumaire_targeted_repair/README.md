# Plan 050 Slice A — Brumaire targeted mechanism repair replay (2026-09-24)

This replays the saved first mechanism audit of the 18 Brumaire run through
the Plan 050 targeted repair and the Plan 046 closed-world verifier. That
Brumaire run is the case where full mechanism regeneration ran six times on
2026-08-18 without converging. The Plan 046 Romania baseline could not be
used: its files exist only on the desktop, which has been offline since
2026-09-19.

- **Inputs:** `~/projects/data/process_tracing/runs/18-brumaire-refresh-20260818/`
  - `mechanism_candidate_attempt_1.json` sha256 `36ce88e093ab93de7aed61b214f4794b6d74aaedf0854c3dffc617037322cd56`
  - `mechanism_audit_attempt_1.json` sha256 `893576e711e43435eb5792f7fd9c5451c78b7813f70387edb30f9f69c4e3163e`
  - `result_blocked_prepublication.json` sha256 `200955bb9191a82974f6479ed6fda41aec7645ab7a750b32411d40d0bab7c5c9`
    (extraction, hypotheses, partition, testing, discriminator)
- **Route:** `scripts/run_plan046_bounded_mechanism_canary.py --mode
  retained-first-audit` under the manifest-bound runtime, model
  `openrouter/openai/gpt-5.6-luna`, reasoning effort medium, budget cap $1,
  traces `plan050-targeted-brumaire-r1` and `plan050-targeted-brumaire-r2`.

## Result

**Accepted.** All five frozen defects were verified resolved, and all seven
protected stages were verified preserved.

| Measure | Value |
|---|---|
| Frozen defects | 5: four transition revisions, one missing stage |
| Operations returned | 4 edge revisions, 1 stage insertion (with 2 connecting edges), 0 other changes |
| Protected stages | 7, carried forward byte-identical apart from their position number; verifier: 7/7 preserved |
| Model calls on the accepted path | 1 repair + 1 verifier; the verifier needed one schema retry |
| Tokens, accepted path | 42,368 |
| Cost, accepted path | $0.0168 |
| Cost including the discarded first attempt | $0.0246 |

The first attempt (`-r1`) failed schema validation. The prompt asked the
model for a placeholder stage position, and it returned 0. The fix removed
position numbers from what the model writes, since code assigns them. The
second attempt's repair passed every code check. Its first verifier call then
failed on a too-short text field, and a retry succeeded. The saved repair was
re-applied, not regenerated.

## What changed

- **Inserted stage** after the first stage: Bonaparte's military prestige and
  public acclaim. It is linked by `observed_sequence` edges in and out. That
  matches the audit's requirement to add a bounded precondition without
  inferring that the resource determined the outcome.
- **Transitions** e3 and e4 were weakened to `observed_sequence`, and e6 to
  `unresolved_link`. e2 was kept as `contested_causal_link`, with reasoning
  that no longer claims more than the sources record.

## Limits

- One case and one repair. It shows the targeted path converging on the
  historical failure case. It does not show a convergence rate.
- The verifier is a model judge. Plan 046 showed that a weak judge can
  falsely certify, and Luna has not been calibrated here.
- The comparison against Plan 046's Romania run (3 calls, 9/9 resolved)
  still needs the Romania files.
