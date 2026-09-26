# Plan 050 Slice B — normal-entrypoint canary on PsychosisBank (2026-09-24)

Two full runs of `python -m pt` (the normal command-line entrypoint) with
`--mechanism-audit-route bounded`. Both used the three-document PsychosisBank
case from the Mixed Methods Workbench
(`examples/runs/psychosisbank-synthesis-20260923/case_corpus.txt`), Luna at
medium effort, and a $2 cap each. Claim repair (Plan 051) ran at its
default of one round. The Plan 046 Romania case, which the plan names,
could not be used: its files exist only on the desktop, which is offline.

| Run | How theory was supplied | Mechanism audit | Final claim check | Published | Calls | Cost |
|---|---|---|---|---|---|---|
| `theory_first/` | `--theory-contract qc_theory_input.json` (hypotheses fixed before the corpus, as the 2026-09-23 run did) | discovery found no material defect, so the plain one-attempt record was written | blocked on 2 targets, then accepted after one repair round (13 carried, 2 fresh) | yes | 52 | $0.174 |
| `exploratory/` | `--theories theory_material.txt` (hypotheses shaped with the corpus visible, so all evidence was correctly excluded from scoring) | 2 frozen defects (1 stage revision, 1 missing stage) → one targeted repair → verifier accepted: 2/2 resolved, 3/3 protected stages preserved | blocked on 3 targets, then accepted after one repair round (18 carried, 3 fresh) | yes | 65 | $0.261 |

The existing export tool (`python -m pt.export ... --schema-version v2`)
loaded both results, but labelled both exports `legacy_incomplete`: its
mechanism audit integrity check failed on each. The claim repair (Plan 051)
had rewritten mechanism prose after the audit accepted (edges e4 and e5 in
the exploratory run, stage s1 in the theory-first run), so the published
trace was not the one the audit judged. This is PT-CONTRACT-005 in
`docs/CONCERNS.md`; since the fix, such a run blocks instead of publishing.
The mechanism audit records themselves (`mechanism_trace.json` with
`mechanism_audit_resolution.json`) pass the check. Full artifacts:
`~/projects/data/process_tracing/plan050-normal-route-psychosisbank-20260924/` and
`...-theoryfirst-20260924/`.

For comparison, the 2026-09-23 Workbench run of the same case ended blocked
at the claim check after 60 calls and $0.15.

## Limits

- Both runs end in a four-way tie between the hypotheses. The 2026-09-23 run
  did too. It is a property of this small case, not of the new routes.
- In the theory-first run, the bounded route took its no-defect path. The
  repair path on the normal entrypoint is shown by the exploratory run and
  by the Brumaire replay (`../plan050_brumaire_targeted_repair/`).
