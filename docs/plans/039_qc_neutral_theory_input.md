---
plan_id: "process_tracing#39"
dependencies: []
dependencies_reviewed: "2026-09-15"
---
# Plan #039: QC Neutral Theory To Case Evidence

**Status:** Bounded vertical observed; publication blocked
**Type:** implementation
**Priority:** High
**Blocked By:** None
**Blocks:** an evidence-tested QC-theory-to-Process-Tracing vertical

---

## Gap

**Current:** Process Tracing accepts free-text theory material, but it had no
typed, hash-bound consumer seam for Qualitative Coding's isolated neutral theory
candidate. The earlier Brumaire round trip replayed a completed Process Tracing
result and therefore did not establish the forward direction.

**Target:** Consume the exact three-proposition QC Brumaire candidate before
corpus exposure, preserve its reviewed wording and condition–mechanism–outcome
roles, compile it deterministically into Process Tracing theory material, admit
the reviewed frozen hypotheses without regeneration, and observe one authentic
method-owned appraisal against case evidence.

**Why:** This is the smallest real demonstration that a reusable semantic theory
object can become method-owned analytical input without QC performing Process
Tracing or Process Tracing adopting QC's workflow model.

## Authority And Boundaries

- Producer: `BrianMills2718/qc` at
  `d921baaf6f2b661e68d24aa243ee05da7fbe1823`.
- Consumer: this repository's native Pydantic contract and theory-first
  hypothesis-generation stage.
- Scope: the pinned Brumaire fixture and its three `explains_through`
  propositions only.
- Non-claims: no general theory compiler, schema adoption, independent
  confirmation from reused case material, causal verdict, held-out evaluation,
  or replacement of Plan 038.
- Plan 038 remains the repository's active multi-case critical path. This is a
  bounded user-directed cross-project seam.

## Files Affected

- `pt/theory_input.py` (create)
- `pt/cli.py` (modify)
- `input_text/theories/qc_brumaire_neutral_theory_v1.json` (create)
- `tests/test_theory_input.py` (create)
- `docs/plans/CLAUDE.md` (modify)
- `docs/plans/039_qc_neutral_theory_input.md` (create)

## Contract And Failure Behavior

The bounded adapter requires exactly `h1`, `h2`, and `h3`; reviewed wording;
the `explains_through` relation; and distinct `condition`, `mechanism`, and
`outcome` references. It fails closed on producer/hash drift, missing or extra
propositions, unsupported components, causalized predicates, changed roles, or
unknown concepts. The compiler makes no semantic choice and emits a receipt
binding the input bytes, neutral theory, compiled material, producer revision,
research question, and proposition identities.

`--prepare-hypotheses-only` accepts only the typed contract and rejects a corpus
input, exposes an empty evidence view, makes the method-owned hypothesis-
generation call, writes the receipt and hypothesis space, and stops. Full-
pipeline use is accepted only in `theory_first` mode. The bounded frozen input
pins the exact preparation trace, model, theory receipt, compiled material, and
hypothesis hashes. Because the historical corpus helped produce the upstream
theory, its evidence is retained for mechanism and source-gap appraisal but is
neutralized from comparative updating as `same_case_theory_reuse`.

## Slice A — Typed intake and pre-corpus hypotheses

Status: complete checkpoint.

### Authentic Observation

Run directory:
`$PT_DATA_ROOT/qc-neutral-theory-intake-20260811e`

| Item | Observed value |
|---|---|
| Trace | `qc-neutral-theory-intake-20260811e` |
| Model | `openrouter/openai/gpt-5.6-luna`, medium reasoning |
| Calls / errors | 1 / 0 |
| Tokens / cost / latency | 4,083 / `$0.000755` / 11.354 seconds |
| Input-contract SHA-256 | `d037711de72f27bab9bb80226865d7a9862f8c14fd1de8fb5d01dc306d82738b` |
| Compiled-material SHA-256 | `ccbfad9f4f978bf5688aa0a9224ff073a980edfdecf5d48d86676b00b335eb44` |
| Receipt-file SHA-256 | `54b42826fcd5050fd91c25a5aec8a82ccefa2ba0a6fbbcd15ab9f00a7a9ae274` |
| Hypothesis-space SHA-256 | `766e83923e665966d015657def3f64a13d42a6c77992e9f3f96d96546ca2099e` |

The method generated three whole-story hypotheses matching the three supplied
lenses: civilian elite coordination, Napoleon-centered coercive agency, and
contingent procedural path closure. Each hypothesis records
`generation_evidence_ids: []`.

### Acceptance Evidence

- [x] Correct fixture compiles with preserved roles and authoritative wording.
- [x] Hash drift, causalization, and role reversal fail closed.
- [x] CLI passes the exact compiled material, research question, and
  `theory_first` design to the pipeline boundary.
- [x] Preparation mode exposes zero evidence and uses the exact root trace.
- [x] One authentic traced model call produced three evidence-free hypotheses.
- [x] Focused tests and Ruff pass.

## Slice B — Admit reviewed hypotheses and test against case evidence

Status: bounded authentic observation complete; terminal publication gate
blocked and no rerun is claimed.

The typed frozen-input path admits the exact Slice A hypothesis space without a
hypothesis-generation call. It fails closed on hypothesis or receipt drift,
conflicting exposure provenance, review/refinement attempts, partition repair,
or ambiguous `--from-result` reuse. The result and V2 export contracts preserve
the exact `same_case_theory_reuse` reason; the older V1 export refuses it.

### Authentic Observation

Run directory:
`$PT_DATA_ROOT/qc-neutral-theory-case-appraisal-20260811a`

| Item | Observed value |
|---|---|
| Code | `9712c146aec18a8bdf1823431d52f0101cb47ae3` |
| Runtime | `llm_client@052ba48bebf6a7a93d44ceac2b1cd1a22f527034` |
| Trace / model | `qc-neutral-theory-case-appraisal-20260811a`; Luna Medium |
| Calls / provider errors / retries | 78 / 0 / 0 |
| Tokens / settled cost / summed call latency | 2,217,737 / `$0.32026885` / 725.941 seconds |
| Case coverage | 86 extracted evidence items; 7/7 packet sources |
| Comparative update | 86/86 items neutralized as same-case reuse; 0 accepted discriminators |
| Partition | 3 rival pairs; adequate without repair |
| Mechanism appraisal | 8 stages, 7 edges; all 7 edges conservatively weakened by audit |
| Terminal outcome | blocked: three mechanism statements exceeded their exact source support |

The terminal review blocked:

1. calling a proposed executive commission “consular” when the cited passage
   established only an executive commission;
2. claiming that Sieyes's search caused and temporally preceded later
   negotiations and coalition selection; and
3. claiming that coalition negotiations preceded the conspiracy meetings when
   the admitted evidence did not establish that full ordering.

This is a method-owned result, not a failed theory-input seam. The frozen rivals
survived partition review, the full case corpus was appraised, and the software
correctly refused both independent confirmation and publication of overstated
mechanism prose. No `result.json` or report was published. The run retains the
partition, mechanism, audit, and per-target terminal-review artifacts.

### Acceptance Evidence

- [x] Frozen hypotheses are hash-bound to the exact Slice A contract and output.
- [x] The full pipeline bypasses hypothesis regeneration.
- [x] Same-case evidence is visible for qualitative appraisal but contributes no
  comparative likelihood update or verdict.
- [x] V2 preserves the exact exclusion reason and V1 fails closed.
- [x] One authentic Luna Medium run reached partition, testing, mechanism,
  synthesis, and terminal claim review.
- [x] Terminal overclaims blocked publication rather than being silently shown.
- [ ] Independent confirmation remains unavailable because this is reused
  Brumaire material, not a new case or independently selected corpus.

The live failure also exposed one operational gap: the CLI retained per-target
terminal-review files but not the aggregate blocked review. The implementation
now writes `central_claim_review.json` before raising on a blocked publication
gate, so a future blocked run preserves the complete diagnosis without weakening
the gate. This correction was added after the authentic run and is not claimed
as evidence from that run.
