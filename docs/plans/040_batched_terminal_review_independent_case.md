---
plan_id: "process_tracing#40"
dependencies: []
dependencies_reviewed: "2026-09-15"
---
# Plan 040 — Faster terminal review and one independent theory test

**Status:** Complete — Slice A and Slice B executed; exact-P5 runtime recorded in `4d31c83`.

## Outcome

Move the theory-to-method vertical from same-evidence appraisal to one efficient,
independent case test without weakening the terminal source-entailment gate.

## Slice A — terminal-review elapsed time

- Preserve one inventory and one judgment per immutable final-prose target.
- Run independent targets concurrently with a bounded worker count.
- Preserve target-local checkpoints, exact prompt/input hashes, deterministic
  target order, resume behavior, and fail-loud publication blocking.
- The default command uses four workers; direct API callers remain sequential
  unless they request concurrency.

Pass when provider-free tests demonstrate concurrent execution, stable output
ordering, exact integrity replay, and zero new calls on resume. Stop if accepted
or blocked judgments change because of scheduling.

**Observed:** the focused central-review and pipeline suite passes 154 tests.
The concurrency control exercises more than one target simultaneously, returns
targets in canonical order, reproduces the exact integrity manifest, and resumes
with zero calls. A sequential aggregate-budget scope fails before dispatch when
more than one review worker is requested.

The exact-P5 run exercised 18 terminal-review targets with 38 provider calls,
including validation repairs. The calls contained 234.4 seconds of summed
provider latency but completed in 103.1 seconds of wall time. Batching therefore
reduced elapsed review time by more than half for this run; it did not reduce the
number or dollar cost of the semantic judgments. The whole run used 56 calls,
completed in 496.8 seconds, and cost $0.2414252.

## Slice B — independent case

Freeze a candidate explanation before admitting a named, time-bounded case and
new source packet. The theory-generating Open Science interviews may define the
proposition and predicted observations but must not update comparative support.
Process Tracing owns rival discrimination and the returned appraisal.

Pass when one authentic run either produces a source-bounded method-owned
appraisal or truthfully withholds one because the independent packet is
insufficient. Do not turn public policy pages into evidence of an undocumented
researcher's private deliberation.

### Frozen transfer

- QC source revision: `d921baaf6f2b661e68d24aa243ee05da7fbe1823`.
- Proposition identity: `P5` / `p5-v1`.
- QC input artifact SHA-256:
  `52e5a5bef8575b3b006c61bda6e2947858ff1c5d27a16c6fed9319130a5e0ce2`.
- Frozen hypothesis artifact SHA-256:
  `93bbfe776a47011a41acef5f3fbe0d6daf8ae4dcb146a06f737ce88a79320767`.
- Frozen hypothesis-space SHA-256:
  `c7887a941917be4648374231feaca4998994bddde63a1870de120d0ba965f101`.
- Source-packet SHA-256:
  `dc33be62aed976033d2ad5bf6a22456819649cfd7f02fab6857306d5165e2d8b`.
- Case corpus SHA-256:
  `c258e028ba796ca11f803856f5b5201f1fca1df3503c4137d7dc624fb7483a0a`.
- Executed `llm_client` revision:
  `052ba48bebf6a7a93d44ceac2b1cd1a22f527034`. Plan 038's later runtime
  revision merged while this lane was executing; the result and trace retain
  the exact clean manifest-bound runtime actually used.

The case was selected after an analyst scan of public source availability. It
is therefore a source-selected feasibility case, not a blinded or preregistered
validation case. The corpus is an analyst-prepared digest of three independently
obtained public sources, with exact raw-source hashes retained outside the
repository. It is not a complete collection of project records and contains no
QC interview passages.

### Authentic result

The first provider run exposed a transfer defect before landing: its
`authoritative_statement` was a normalized summary rather than QC's exact
reviewed P5 wording. That run remains immutable diagnostic evidence and is not
counted as the exact-P5 result. The corrected contract preserves the full
reviewed sentence, analytic process, alternative strategies, and both explicit
boundary conditions from the pinned QC revision.

The replacement run extracted 24 evidence items and retained the three
pre-specified rivals.
The public record establishes identified sharing barriers, a documented menu of
disclosure responses, TalkBank design responses, 2023 AdminView funding, and a
current graduated policy that places PsychosisBank under controlled access.

It does **not** establish the decisive P5 mechanism: that project participants
weighed those burdens and risks and consequently selected the controlled-access
strategy. The independent discriminator audit neutralized all 24 proposed
comparative likelihood rows. Two of three rival pairs had no realized
discriminator, so the nominal H1 lead (`0.279`) is not a supported verdict. The
mechanism audit classified the burden-to-response link as contested and two
later links as unresolved. The missing test is dated PsychosisBank decision
records, consent or ethics determinations, policy-change history, and
contemporaneous accounts that can distinguish case-specific deliberation from
direct rules or prior routine.

The terminal claim review assessed 58 atomic final claims and blocked
publication because one sentence said conditional controls preceded 2023
AdminView funding, while the sources establish the controls and funding date
separately but not that order. This is the accepted outcome of the slice: the
method truthfully withheld a theory verdict and returned the exact evidence
acquisition need.

The exact run persisted a complete
`result_blocked_prepublication.json` alongside the terminal review before
raising the publication-blocking error. The full withheld analysis, source
coverage, mechanism trace, uncertainty, and terminal decision are therefore
inspectable without weakening the publication gate.
