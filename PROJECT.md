# Process Tracing Project Dossier

## Purpose

Process Tracing is an AI-assisted causal-research system for turning bounded
historical or source corpora into auditable process-tracing analysis: explicit
rivals, diagnostic evidence, source criticism, temporal mechanisms,
uncertainty, alternative explanations, and decision-relevant next evidence.

The core claim is not "LLM summarization." The project tests whether disciplined
methodological architecture can make AI-generated causal research more rigorous,
reproducible, inspectable, and scalable than unconstrained model analysis.

For current orientation, start with [`docs/START_HERE.md`](docs/START_HERE.md).

## Research Identity

The repository sits at the intersection of:

- computational social science;
- process-tracing methodology;
- AI/LLM systems engineering;
- source/provenance infrastructure; and
- analyst-facing causal reasoning.

Historical cases are benchmark/testbed families. The project is not primarily a
French Revolution or revolution-analysis application.

## What Is Implemented

Major bounded capabilities include:

- source packets, exact source identity, source criticism, and coverage;
- structured extraction with exact evidence anchors;
- rival generation and partition/relationship review;
- observable implications and evidence-by-hypothesis appraisal;
- independent exact-quote discriminator review;
- dependence-aware comparative-support diagnostics and sensitivity;
- absence/source-silence analysis under observability constraints;
- forward temporal mechanism DAGs with typed causal status;
- independent mechanism audit and Plan 046 finite repair verification;
- qualified synthesis and exhaustive/targeted claim review;
- targeted source-acquisition/review machinery;
- durable staged execution, resume/checkpointing, budgets, and trace custody;
- workbench/report/API inspection; and
- source-limited multi-case/full-case comparison testbeds.

All semantic LLM work must pass through the governed `llm_client` boundary.
Deterministic code owns IDs, hashes, provenance checks, budgets, math, graph
integrity, lifecycle, and fail-closed orchestration.

## Current Technical Result

Plan 046 is merged and establishes a finite mechanism-audit protocol:

```text
one discovery audit -> frozen defects -> one repair -> closed-world verify
```

A fresh Terra Medium replay on the retained four-document Romania failure case
completed in exactly three semantic calls after mechanism construction, using
162,023 tokens and $0.422632. The judge identified nine frozen defects; the
single repair completed; verification accepted 9/9 with zero unresolved defects
and zero protected-stage regressions.

This is meaningful convergence evidence. It does not validate the historical
interpretation as ground truth.

The bounded path is not yet the default normal pipeline/host route. Its next
step is feature-flagged compatibility integration with a clean legacy rollback.

## Current Research Claim

Safe present claim:

> The system implements an unusually explicit, source-grounded and auditable AI
> process-tracing workflow and has substantial live engineering/negative-control
> evidence, including a finite mechanism-audit protocol. Whether the full
> method reliably improves expert-level process-tracing quality across domains
> remains an empirical validation question.

The project should not lead with any single model, a single historical answer,
or a claim of autonomous historian performance.

## Methodological Spine

Read these active authorities:

1. `docs/START_HERE.md`
2. `docs/GOAL.md`
3. `docs/CURRENT_STATUS.md`
4. `docs/INITIATIVE_ROADMAP.md`
5. `docs/ARCHITECTURE.md`
6. `docs/VALIDATION.md`
7. `docs/CONCERNS.md`
8. `docs/research/PROCESS_TRACING_SOTA_REVIEW_2026.md`

The long-form method paper remains
`docs/WHITEPAPER_optimal_automated_process_tracing.md` and the target architecture
remains `docs/SOTA_PLUS_TARGET_ARCHITECTURE.md`.

## Validation Posture

Strong evidence exists for pipeline contracts, provenance, deterministic
integrity, fail-closed behavior, semantic negative controls, source-steppable
artifacts, and selected live canaries.

Still missing before a general SOTA/PhD-quality claim:

- frozen benchmark cases across different designs/source regimes;
- blinded or qualified expert review;
- comparison with a strong unstructured-LLM baseline;
- ablations showing which controls materially improve analysis;
- judge calibration and disagreement measurement;
- general hypothesis/rival-quality evidence; and
- calibrated numerical evidence magnitudes.

Plan 043 is retained validation infrastructure but does not currently license
calibrated likelihood/probability semantics.

## Benchmark Families

- 18 Brumaire / French Directory — accepted source-entailment lineage;
- Romania multi-document corpus — mechanism convergence regression;
- ten-case revolution program — full-case/cross-case scale testbed;
- Russia exploratory run — circularity and mode-honesty negative control;
- formal-record/source-silence cases — absence/observability controls;
- Council/Haitian lineages — retained audit/reviewer failure classes.

## Current Next Slice

[Plan 051](docs/plans/051_bounded_terminal_claim_repair_normal_route.md) is complete (2026-09-24):
`run_pipeline` repairs a blocked central-claim review with bounded surgical rounds
behind `terminal_repair_attempts` (default 1), with carry-forward enforced. It
accepted the retained 2026-09-23 PsychosisBank blocked result in one round. Now
[Plan 050](docs/plans/050_targeted_repair_and_normal_route_bounded_audit.md)
(Brian, 2026-09-24): first make the bounded repair change only what the frozen
defects name. Today it re-runs full mechanism construction without the prior
candidate. Then integrate Plan 046 into normal pipeline/host execution behind a
default-off feature flag, preserve legacy rollback, maintain durable artifact
compatibility, and rerun the Romania convergence test through the normal
entrypoint. CONTROL-002 (Plans 049 and 047) follows.

After that, prioritize a frozen baseline/expert benchmark rather than adding
more workflow breadth.

## Non-Claims

The project does not currently establish:

- historical truth;
- representative sampling or population causal effects;
- necessity or sufficiency across populations;
- calibrated probability of a historical hypothesis;
- general model superiority;
- general PhD-level automated inference; or
- production multi-user readiness.

## Evidence And Artifact Policy

Generated runs belong in durable project data roots such as
`~/projects/data/process_tracing/`. Failed and blocked runs are retained as
research evidence. Do not rely on ignored worktree-local outputs for canonical
claims.

Detailed chronology lives in numbered plans, retained evidence/data artifacts,
and Git history. Active authority files intentionally summarize rather than
reproduce that history.