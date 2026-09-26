# Process Tracing — Theory, Goals, and the Inference-Core Rebuild

**Canonical agent-facing orientation for this repository.**

*Version 1.4 - 2026-08-13*

> **Purpose & audience.** This is the single statement of *what this system is, the
> theory it implements, the conceptual model it operates on, what has been rebuilt,
> and the honest state of what is built*. It is for the coding agents (and humans)
> who work on this repo. It **complements**, and does not replace:
> - `CLAUDE.md` — operational (commands, file map, model/config notes).
> - `docs/WHITEPAPER_optimal_automated_process_tracing.md` — the **methodology
>   optimum** (the *why* and the full probabilistic design; cost-unconstrained
>   north-star). When you need depth on *any* concept below, that paper is the source.
> - `docs/BUILDPLAN_pragmatic_process_tracing.md` — the **80/20 build** and
>   compromise record.
> - `docs/INITIATIVE_ROADMAP.md` and `docs/CURRENT_STATUS.md` — the current
>   initiative direction, critical path, mutable status, and demo decision.
> - `docs/research/PROCESS_TRACING_SOTA_REVIEW_2026.md` — the external frontier
>   map. The historical SOTA+ recovery operating model is retained in the
>   external archive wiki.
> - `docs/SOTA_PLUS_TARGET_ARCHITECTURE.md` — the end-goal design-plan
>   architecture for the intended SOTA+ system, including future boundaries and
>   contracts that are not fully implemented yet.
>
> When this doc and the code disagree about *current capability*, trust the code +
> the ledger in §6. When they disagree about *intent*, trust this doc and the white paper.

---

## 1. What this project is (one paragraph)

Automated Van-Evera-style **process tracing** is the first concrete slice of a broader mixed-methods research system: read historical/source material, develop or test causal explanations, audit diagnostic evidence, and integrate the resulting traces with cross-case / quantitative causal designs. The LLM is the **engine of a methodology-aware pipeline** (extract → hypothesize with provenance → appraise rival relationships → test → audit → synthesize), with humans as research directors, validators, and accountability anchors rather than the assumed bottleneck for every within-case causal judgment. Confirmatory designs may output **comparative explanatory support over an explicitly specified, accepted mutually exclusive rival set**. Exploratory and abductive designs instead output candidate mechanisms, relationships among explanations, and follow-up tests without pretending that discovery is independent confirmation. Neither is an absolute probability of truth, a causal-effect size, or a counterfactual. The bet: expert process-tracing work can be automated to PhD / think-tank / academic quality when within-case causal inference is decomposed into structured, inspectable operations and coupled to deterministic math, adversarial audits, provenance, sensitivity analysis, quantitative integration, active source design, and explicit trace-production modeling.

The project therefore rejects the default claim that humans are inherently better or less biased at process-tracing interpretation. Human judgment is useful, but not privileged as ground truth. Quality comes from architecture: explicit contracts, role separation, independent critique, reproducible traces, calibration tests, agentic assistant labor routed through governed coding harnesses, and iterative process tracing ↔ quantitative feedback.

Methodological fidelity is not imitation of human labor limits. Human
process-tracing practices are retained when they provide inferential value;
AI-native exhaustive checking, sensitivity analysis, iteration, and provenance
inspection are added when they preserve raw evidence and judgment, expose their
assumptions, avoid arbitrary epistemic rules, and can be evaluated against a
falsifiable quality or usefulness readout.

## 2. Conceptual model (the contracts the rebuild must honor)

Each item points to the white-paper section with the full treatment.

- **Mode and estimand (WP §5).** Calibrated confirmatory single-text inference may target posterior odds over a mutually exclusive `{H₁ … H_k}`. The current implementation instead reports experimental normalized comparative evidentiary support because its LLM-generated magnitudes are not calibrated as `P(E | H)`. `H₀` is numerically eligible only with a predictive mixture; the current flat residual is an open-world warning. Exploratory/abductive output is mechanism and rival appraisal plus follow-up tests, not a normalized posterior. None is an identified effect/necessity/sufficiency/counterfactual.
- **Abductive quantification remains open.** The current fully neutralized
  exploratory weights are not informative, but that does not make discovery
  evidence worthless. A future post-selection-aware within-corpus fit estimand
  must be separately named and validated rather than borrowing confirmatory
  posterior semantics.
- **Two models, never conflated (WP §4).** The **substantive causal model** (events → events) is distinct from the **trace-production model** (events → the evidence we observe: solicited, recorded, survived, extracted — *and* a false-positive channel for claims asserted though false). `P(E|H)` decomposes across both.
- **Scores are a coherent vector; calibration is separate (WP §6.2.1).** Per evidence item or cluster, elicit one positive vector across all hypotheses and **derive** pairwise ratios so reciprocity/transitivity hold by construction. Never elicit independent pairwise ratios. Legacy schema names say likelihood; pending Plan 043 the public quantity is a relative evidentiary score. The optimum expresses calibrated likelihoods as bands with joint propagation; the current pipeline reports experimental support sensitivity and rank stability.
- **Semantic discrimination requires role separation.** Mathematical coherence does not show that a quote is more expected under one rival than another. Deterministic code materializes every non-equal evidence-by-rival comparison with the exact accepted-corpus quote, raw vector, inference mode, and available prediction provenance. An independently prompted reviewer classifies the substantive basis and accepts or rejects each comparison. Raw judgments remain immutable; a separately hashed effective vector carries only the connected components supported by accepted comparisons into updating. This is conditional corpus-method application, not source criticism or historical ground truth.
- **The auditor is a *qualitative* critic (WP §6.3).** A graph's topology cannot compute a likelihood. The single-text critic emits categories + direction (`confound` / `too-strong` / `void` / `confirm`); the **estimator re-elicits** the magnitude. True likelihood *derivation* from a parameterized graph belongs to the **cross-case** path only.
- **Dependence on an evidence graph (WP §6.5).** Conditional dependence (not shared ancestry alone) decides clustering; lineage collapses, same-event-independent-channels partially pool, per-hypothesis.
- **Absence = source-silence (WP §6.6).** The datum is `P(source omits E | H)` weighted by observability, never "prove world-absence."
- **Input provenance (WP §5.2).** Do not represent one observation twice as independent information. Exposure changes whether a claim is discovery, abduction, or independent confirmation; it does not erase the observation's analytic value.
- **Contract coverage is not argument quality or evidentiary resolution.** The automated scorecard asks whether machine-checkable method contracts were applied to the accepted material. A calibrated indeterminate result can clear those checks while still identifying evidence needed to resolve the trace. Disciplinary argument quality, historical truth, and publication-strength source scope remain separate claims.
- **Pure math stays deterministic.** Bayesian updating, normalization, band propagation, sensitivity = pure Python in `pt/bayesian.py`, no LLM (per `CLAUDE.md` exception).

## 3. Rebuild scope: what was rebuilt vs reused

The project completed an in-place rebuild of the single-text inference core and
reused/extended the rest. This was not a repo restart.

| Area | Decision | Notes |
|---|---|---|
| `pt/pass_test.py` + `pass3_test.yaml` (likelihood elicitation) | **REBUILT** | per-evidence likelihood **vector** across hypotheses, replacing per-hypothesis two-way `P(E\|H)` vs `P(E\|¬H)` |
| `pt/pass_discriminator_audit.py` + prompt (semantic gate) | **NEW GUARDRAIL** | independently reviews every non-equal pairwise comparison against the exact quote, rival context, inference mode, and available prediction provenance; rejected comparisons remain in raw custody but are neutral in the separately audited effective vector |
| `pt/bayesian.py` (update/sensitivity) | **REBUILT** | consumes vectors; log-space support update; residual `H0`; dependence pooling; researcher priors + prior-sensitivity |
| likelihood-related parts of `pt/schemas.py` | **REBUILT / PARTIAL** | vector schema and dependence-cluster schema implemented; full elicited bands and critic outputs deferred |
| evidence graph / dependence | **PARTIAL** | LLM-supplied dependence clusters with scalar partial pooling; per-hypothesis redundancy deferred |
| qualitative critic pass | **IMPLEMENTED / PARTIAL** | structural critic plus optional `--critic-model`; independence and formal ablation validation remain incomplete |
| `pt/llm.py` | **REBUILT (small)** | delegates to `llm_client.call_llm_structured` (validated Pydantic, routed model calls) |
| `pt/pass_extract.py`, `pt/pass_hypothesize.py`, `pt/pass_partition*.py` | **REUSE + EXTEND** | hypotheses carry direct formulation provenance; Pass 2.5 is a mandatory bounded repair/re-audit gate before testing |
| cross-case path (`pass_binarize`, `cq_bridge`, `multi_pipeline`) | **REUSE** | this *is* the white paper's formal path; already aligned |
| `pt/report.py` | **REUSE + ADAPT** | renders rank-first bounded support, inference provenance/exclusions, methodology-contract coverage, evidence-development needs, source scope, timeline, and temporal causal network |
| `pt/verdict_calibration.py` | **NEW GUARDRAIL** | deterministic post-synthesis guard downgrades status labels that overstate computed comparative support |
| agentic assistant harness | **PARTIAL** | source-packet drafting and retained workbench actions run through governed `llm_client` paths; broader multi-case assistant evaluation and complete UI/API parity remain unvalidated |
| source-packet contract / source-design engine | **IMPLEMENTED / PARTIAL** | typed packet ingestion, deterministic source coverage, acquisition planning/retrieval/admission, and held-out evaluation exist as bounded capabilities; one current-version integrated workflow and general source-adequacy validation remain open |
| harness, Makefile, `tests/`, prompt loading | **REUSE** | infrastructure |

Rule of thumb for future work: extend where the remaining gaps are methodological
(source scope, hypothesis partition, dependence, trace production, validation);
do not reintroduce the old pseudo-Bayesian design (two-way LRs, hidden uniform
priors, independent multiplication, or "posterior probability" labels).

## 4. Invariants (non-negotiable; violating one is a bug)

1. **LLM-first for semantics** (per `CLAUDE.md`): no keyword/rule-based evidence classification; all semantic judgments via LLM structured output.
2. **All LLM and agent calls go through `llm_client`.** Structured pipeline calls go via `pt/llm.py`; workspace-agent assistant calls go through a narrow process-tracing wrapper over `llm_client` `execution_mode="workspace_agent"` with `task=/trace_id=/max_budget=`. No direct provider SDK calls, Codex CLI calls, Claude Code CLI calls, or assistant subprocess glue in this repo.
3. **The schema is the contract.** Every LLM boundary returns a validated Pydantic model; required fields are required.
4. **Coherent scores only.** Pairwise ratios are *derived from a vector*, never independently elicited; coherence must not be described as calibration.
5. **Mode-honest output.** Only a valid mutually exclusive confirmatory partition receives normalized comparative support. Exploratory output reports mechanism/rival appraisal and follow-up tests, never probability of truth.
6. **Fail loud.** Raise on LLM/parse/bridge failure; no silent None/0/[]; no `except: pass`.
7. **Exposure is explicit.** Every hypothesis and prior declares provenance. The current implementation keeps exposed corpus inputs visible but neutralizes them before updating; if that consumes the full corpus, the numerical result is non-informative and must not be presented as an informative posterior.
8. **Math is deterministic and unit-tested.** No LLM in `bayesian.py`.
9. **Cross-case ≠ single-text.** No single analysis is scored by both engines; the cross-case (CausalQueries) path owns identified counterfactual/population estimands.

## 5. Claim discipline (what we may and may not say)

When describing outputs (reports, commits, user text):
- Say **"normalized comparative evidentiary support over the listed hypotheses,"** never "posterior odds" or "probability that H is true" until Plan 043 licenses probability semantics for a bounded scope.
- Never claim an **identified causal effect, counterfactual, or necessity/sufficiency** from a single text.
- Distinguish **implemented / partial / planned** (see §6); do not let a named stage imply a demonstrated capability.
- Report **rank-stability and sensitivity**, not the third decimal of a point estimate.
- Separate **automated contract coverage given the accepted corpus** from disciplinary argument quality, evidentiary resolution, broader source scope, and historical truth. An honestly underdetermining corpus should produce an indeterminate conclusion, not a manufactured discriminator.

## 6. Proven-vs-planned ledger (condensed; full table in WP §9)

**Implemented (rebuild plus report-audit work):**
- LLM boundary on `llm_client.call_llm_structured` (live smoke ✓).
- **Coherent likelihood vectors** — per-evidence vector across hypotheses, geomean-derived
  per-hyp LRs, joint normalization (Slice 3; live-validated on french_revolution.txt ✓).
- **Typed researcher priors + prior-sensitivity** — CLI `--priors` requires method, weights, rationale, and provenance; `PriorSensitivity` tests the ranking.
- **Residual hypothesis** — `H0_residual` is included in the default pipeline update.
- **Dependence clustering** — Pass 3 producer output requires typed lineage and `bayesian.py` partially pools clusters before updating.
- **Confirmatory partition integrity** — complete pair coverage, bounded repair, re-audit, and fail-before-Pass-3 behavior for the current normalized path; typed non-exclusive rival relationships remain unimplemented.
- **Independent realized-discriminator integrity** — complete deterministic candidate coverage, exact quote/source/span context, typed accepted/rejected judgments, bounded re-elicitation, exact testing-hash binding, and fail-before-Bayes behavior.
- **Post-selection/prior provenance guards** — generation/prior evidence is visible, currently neutralized, and rejected on cached-artifact corruption. Mode-aware exploratory reporting and already-observed modeling remain unimplemented.
- **Support sensitivity range + rank-stability + prior-stability** surfaced in a rank-first, whole-percent report headline.
- **Truth-in-labeling** — report says "comparative support," not "posterior probability," and keeps exact arithmetic in the audit trail.
- **Source provenance** — `source_text_sha256` prevents `--from-result` reuse with a different input text.
- **Report audit** — `make audit-result` and the HTML report expose caps,
  recommendations, evidence triage, and optimality status.
- **Temporal network** — report network uses fixed temporal coordinates and toggles
  top drivers, background drivers, additional links, temporal conflicts, and isolated nodes.
- Reused & intact: extraction, hypothesis generation, Van Evera classification, mechanical
  robustness, sensitivity, cross-case CausalQueries bridge, report shell, harness/tests.

**Partial:** full-corpus exploratory mode neutralizes every update-bearing item
but still renders a numerical support surface; absence is qualitative-only
(observability grading deferred); typed relationships among non-exclusive rivals
are absent; the predeclared-contrast gate and interpretive/LR caps remain
stronger than ordinary academic practice and lack representative calibration;
dependence pooling uses a scalar per cluster rather than per-hypothesis
redundancy; support ranges are sensitivity ranges, not full elicited likelihood
bands with Monte Carlo propagation; Van Evera labels are carried per cell but
`prediction_classifications` is not yet repopulated by the new pass.

**Planned / deferred (per active plans):** Plan 027 completed exploratory
mode honesty and raw-versus-policy custody. Plan 043 now owns likelihood-score
calibration, contamination probes, partition sensitivity, hypothesis-specific
dependence, contextual source criticism, evidence-selection custody,
mechanism-edge alternatives, rerun reproducibility, and the two-stratum
validity gate. Later work includes agentic assistant tasks beyond source-packet drafting, including source-design
expansion, benchmark repair, and report critique through `llm_client`
Codex/Claude Code backends; full band *elicitation* + joint Monte-Carlo
propagation; formal critic/auditor ablation; first-class trace-production model;
per-hypothesis dependence; cross-cluster shared-error sampling; source-design
engine completion with high-priority missing-source resolution; formal
validation benchmark; and a tighter within-case -> cross-case causal-model
bridge.
These are optimum-scope or next-roadmap work; the current build approximates or defers them.

**Not claimed:** no methodological validation (the WP §8 auditor ablation) has been run. This is
an *auditable inference architecture*, not a *validated* one.

## 7. Implementation sequence

The historical slice order is preserved in
`docs/BUILDPLAN_pragmatic_process_tracing.md`; the current state is:

1. **Done:** truth-in-labeling, `llm_client` boundary, coherent likelihood vectors,
   typed prior/generation provenance, partition gate and repair, independent
   exact-quote discriminator gate, no-double-use exclusions,
   no-op refinement preservation, residual `H0`, scalar dependence pooling,
   sensitivity/prior stability, corpus-conditional report audit, and temporal network presentation.
2. **Current:** [Plan 027](plans/027_methodology_faithful_ai_augmented_inference.md)
   — mode-honest public output, raw likelihood and threshold custody, and
   provenance-aware discriminator audit without universal `0.4`, `2x`, `5:1`,
   or `20:1` epistemic authority.
3. **Next:** observability-weighted absence and typed nonexclusive rival
   relationships, followed by stronger source-lineage/per-hypothesis dependence
   and first-class trace-production modeling.
4. **Validation:** auditor/dependence ablations and a frozen benchmark are still
   required before claiming demonstrated PhD-level methodological validity.

## 8. How to verify (the loop that keeps us honest)

- **Deterministic:** unit tests for every `bayesian.py` change (coherence of
  derived ratios; residual behavior; prior-sensitivity; dependence pooling;
  planted-duplicate non-double-counting). `make check` after each slice.
- **Behavioral (LLM contract):** any change to a pipeline stage, prompt, schema, report, audit, or agent behavior requires a fresh non-mocked end-to-end run on a real source-packet case before it is done. Inspect the exact full trace, partition attempts, provenance, exclusions, likelihood reasoning, every discriminator candidate/judgment and re-elicitation, dependence lineage, calibration, and generated artifacts.
- **Headline empirical question (later):** does the critic/auditor actually improve inference vs. narrative-only (WP §8 ablation)? That is what graduates this from "auditable" to "validated."
- **SOTA+ gate:** every non-trivial slice must name the external SOTA frontier it
  advances, the capability-ladder row it moves, and the benchmark/failure mode it
  tests. Use the initiative roadmap and relevant active bounded plan as the
  operating model.
- **Agentic assistant gate:** any Codex/Claude Code assistant task must run
  through `llm_client`, emit a typed artifact, and preserve `task`, `trace_id`,
  `max_budget`, backend, working directory, and provenance in a testable place.
