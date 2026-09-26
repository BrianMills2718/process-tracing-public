# Process Tracing Agent Guide

This is the canonical agent guidance for work in this repository.

## LLM-First Architecture Policy (MANDATORY)

**CORE PRINCIPLE**: This system is **LLM-FIRST** with **ZERO TOLERANCE** for rule-based or keyword-based implementations.

**PROHIBITED**:
- Keyword matching for evidence classification
- Hardcoded probative value assignments
- Rule-based contradiction detection
- Any `if/elif` chains for semantic understanding
- Dataset-specific logic or historical period-specific rules
- Returning None/0/[] on LLM failure (must raise, fail-fast)
- Direct API calls bypassing `pt/llm.py` / `llm_client`

**REQUIRED**:
- LLM semantic analysis for ALL evidence-hypothesis relationships
- Structured Pydantic outputs for ALL LLM calls
- Generalist process tracing — no dataset-specific hardcoding
- Consistent `llm_client` routing for all LLM operations
- One declared default model, with explicit role-specific overrides permitted
  for extraction, repair, and independent audit. Every effective route and its
  justification must be retained in the run artifact.

**Exception**: Pure math (Bayesian updating, normalization, clamping) is deliberately NOT LLM — it lives in `pt/bayesian.py` with deterministic, testable functions.

---

## Project Overview

**Van Evera Process Tracing Pipeline** — a multi-pass LLM pipeline that performs systematic causal inference on historical texts using Stephen Van Evera's methodology.

### North Star

This project is automated process tracing and mixed-methods causal inference, not generic qualitative coding or thematic analysis. The ambition is to automate process-tracing research at PhD / think-tank / academic quality by making the labor-intensive parts of within-case causal inference explicit, structured, auditable, scalable, and interoperable with quantitative causal methods.

The working premise is that expert process-tracing tasks are not protected by an inherent human advantage. Humans are often slower, less reproducible, less exhaustive, and not automatically less biased. The quality target is achieved through architecture: structured prompts and schemas, provenance, adversarial critic roles, independence checks, sensitivity analysis, trace-production modeling, cross-case quantitative integration, and iterative process tracing ↔ quantitative feedback. Human review remains valuable as direction-setting, validation, and accountability, but it is not treated as the only source of methodological rigor or as a permanent bottleneck.

Preserve human process-tracing practices where they carry inferential value;
do not preserve human labor constraints. AI-native exhaustive review,
sensitivity sweeps, iteration, and provenance checks are encouraged when they
retain raw evidence and judgment, expose assumptions, avoid arbitrary epistemic
rules, and have a falsifiable quality or usefulness readout. The completed
mode-honesty baseline is [Plan 027](docs/plans/027_methodology_faithful_ai_augmented_inference.md).
[Plan 046](docs/plans/046_bounded_mechanism_audit_convergence.md) is complete and
owns the finite mechanism-audit foundation. Plan 043 is retained/deferred
validation work and does **not** currently license calibrated numerical claims.
The project is now in a finish-and-validate phase. Brian, 2026-09-24, set the order: [Plan 051](docs/plans/051_bounded_terminal_claim_repair_normal_route.md) (bounded terminal claim repair in the normal route; complete 2026-09-24) → [Plan 050](docs/plans/050_targeted_repair_and_normal_route_bounded_audit.md) (targeted mechanism repair, then Plan 046's bounded audit in the normal route) → [Plan 049](docs/plans/049_control002_bounded_luna_recovery.md) (CONTROL-002 bounded Luna recovery) → [Plan 047](docs/plans/047_external_control_validation_and_demo_freeze.md) (external scholarly-control validation) → [Plan 048](docs/plans/048_demo_source_steppable_ui.md) (demo UI). Do not put generic provider benchmarking or new audit architecture ahead of that path unless CONTROL-002 demonstrates they are blocking defects.

### Documentation Authority

Read current project state in this order:

1. `docs/START_HERE.md` is the canonical fresh-agent orientation and immediate
   next-task boundary.
2. `docs/GOAL.md` owns the current research/engineering objective.
3. `docs/CURRENT_STATUS.md` owns mutable observed state and current evidence.
4. `docs/INITIATIVE_ROADMAP.md` owns outcome sequencing and promotion gates.
5. `docs/plans/AGENTS.md` and the relevant active plan own bounded execution.
6. Architecture, methodology, validation, evidence, and concern records support
   the claim they name; completed plans are historical evidence, not roadmaps.

When a historical plan conflicts with these active authorities, use the active
authority unless the task is explicitly reconstructing historical state.

### Workbench Alignment

This repo is the causal/process-tracing engine for a future
`mixed_methods_workbench`, alongside `~/projects/qualitative_coding` as the
qualitative evidence engine. Preserve the boundary: this repo owns source
packets, source coverage, rival causal hypotheses, observable predictions,
diagnostic evidence testing, likelihood-vector elicitation, deterministic
comparative support updates, absence checks, trace-production/dependence
modeling, and process-tracing reports. Do **not** rebuild broad qualitative
coding, QDA export, or general codebook review here; instead consume qualitative
claims, patterns, source anchors, and candidate explanations through typed
contracts when the workbench bridge is ready.

**Estimand boundaries — must not blur across the workbench seam:**

- **Comparative support is an intra-case ranking, not a probability.** `HypothesisPosterior.final_posterior` is a comparative weight derived from within-case diagnostic tests — not a frequentist probability, not a Bayesian truth probability, and not equivalent to qualitative claim confidence. Any workbench synthesis that collapses it into a generic "confidence" or "support" score shared with QC claim strength is a methodological error. Display as "comparative support" with sensitivity range and robustness label (robust/fragile/moderate). Never display or export as "probability of truth."
- **Numerical inference is experimental pending Plan 043.** One positive vector
  per item establishes algebraic coherence, not calibration. Treat elicited
  components as `relative_evidentiary_score` semantics and public output as
  normalized comparative evidentiary support until a preregistered benchmark
  licenses a probability/likelihood interpretation for a bounded scope.
- **Automated contract coverage, academic argument quality, and evidentiary resolution are separate.** `make audit-result` checks machine-readable contracts and claim readiness; it does not award a PhD grade, assess historical truth, or independently judge the plausibility of the argument. An honestly indeterminate result may clear structural checks while still producing an evidence-development agenda.
- **Do not mistake discovery for independent confirmation.** Every run records a typed `InferenceDesign` and the exact `HypothesisGenerationView`; model self-report is never the authority. In theory-first and genuine discovery/evaluation-split designs, independent evaluation evidence may update comparative support. In exploratory or abductive work, evidence that helped generate a hypothesis remains legitimate for mechanism discovery and qualitative appraisal, but it cannot be presented as clean independent confirmation. The current implementation neutralizes every exposed item; when that consumes the full corpus, the resulting unchanged numerical weights are an implementation artifact and must not be presented as an informative posterior. Preserve exposure in the audit trail, label the analysis exploratory, and seek additional within-case evidence for confirmation rather than treating all previously seen evidence as epistemically void.
- **The partition is a confirmatory gate.** The current Pass 2.5 implementation requires a complete rival-pair audit and an owned opposed prediction for every pair before Pass 3. That remains binding for numerical comparative support. It must not be generalized into a rule that exploratory process tracing may consider only mutually exclusive whole stories; compatible, conjunctural, sequential, and nested explanations require typed relationships and non-simplex appraisal rather than forced normalization.
- **The estimator cannot certify its own discriminators.** The current Pass 3a implementation independently reviews every proposed pairwise split of at least 2x against the exact accepted-corpus quote, source/span identity, and accepted opposite-prediction contrast, then compresses rejected rows below the threshold. This is a visible conservative implementation policy, not a universal academic rule. Plan 027 replaces universal predeclaration/threshold eligibility with mode-scoped, provenance-aware audit while preserving the raw vector. Rephrasing a shared trace, actual use, or compatibility as necessity, indispensability, or substitutability remains invalid. Cached and exported confirmatory results require an accepted audit bound to the exact final `TestingResult` hash.
- **The mechanism producer cannot certify its own DAG.** Pass 4.6 independently reviews every proposed stage and edge against the accepted corpus and frozen predictions. The critique is bound to retained candidate-DAG bytes and a canonical hash. Deterministic code may accept or weaken an edge but never strengthen it. Only distinct, directly observed corpus content absent from the graph is a material omission; endpoint-only and prediction-only gaps remain advisory acquisition needs, while an unobserved causal break on an existing path must weaken that edge to unresolved. A mixed finding containing rejected stage descriptions plus directly observed missing transitions may use one hash-bound graph patch that replaces only those descriptions and appends only `observed_sequence` edges tied to the exact omission evidence; it cannot add stages or causal claims, and a focused independent audit must accept every changed surface and repair constraint. Pure structural omissions and findings outside that envelope trigger bounded full-DAG replacement and re-audit. Every repair audit receives the complete cumulative repair-and-preservation ledger and must judge every exact constraint satisfied or unsatisfied, citing the candidate stages/edges that represent it; deterministic integrity checks complete coverage and retained grounding. An unsatisfied constraint remains material and fails before synthesis when the bounded repair budget is exhausted. Fresh cached and exported results require an accepted resolution from which the exact final DAG, constraint-satisfaction lineage, and correction lineage can be reconstructed.
- **`Evidence` here is for causal diagnostic testing, not qualitative coding.** `Evidence.source_text` anchors a causal inference chain item and must quote or closely paraphrase the source. Do not add codebook fields, segment IDs, annotation categories, or thematic tags to `Evidence` — those belong in `qualitative_coding`. Coded passages and QC claims arrive through typed contracts only.
- **Source silence is not world absence.** Pass 3b may propose a complete rival-relative `P(source silence | H_i)` vector only for theory-first or held-out confirmatory inference when an admitted, covered source was positioned to carry the exact trace. An independent audit binds query completeness, partial observations, source opportunity, vector direction/magnitude, source scope, corpus, inference mode, and testing hash before deterministic updating. Accepted single-source silence joins that source's dependence group and exposes a no-silence counterfactual; missing source classes, unsupported opportunities, exploratory/post-selection runs, and unaudited candidates remain qualitative. Never translate severity or genre through a fixed LR table or describe source silence as proof of world absence.
- **Source coverage drives claim limits.** `SourceCoverageReport` is the primary signal for capping inference confidence in any workbench export. A PT run without a source packet, or with low coverage, must carry explicit `claim_limits`. Never strip coverage metadata to make results look stronger.

**Workbench export surface:**

The workbench must not import `pt.schemas` directly or parse `result.json` as a public contract. `result.json` is PT's internal artifact (raw LR values and log-space internals) and is free to evolve. Produce the strict, versioned `pt_export_v2.json` projection through `pt/export.py`, `python -m pt.export`, or `make export-workbench`. V2 preserves exact artifact hashes, source scope and claim limits, system-recorded hypothesis-generation exposure, inference status, accepted partition history, typed prior provenance, evidence exclusions, dependence lineage, comparative support, absence findings, verdicts, and diagnostic caveats. V1 is frozen for legacy consumers and cannot represent post-selection refinement exclusions. Exports label artifacts with missing controls `legacy_incomplete`; consumers must not interpret that status as methodology-certified. Raw likelihood values and Bayesian update internals stay in `result.json`. This licenses stable artifact consumption; it does not establish workbench integration, historical truth, or general methodological validity.

Given a text, the pipeline:
1. **Extracts** evidence, actors, events, mechanisms, causal edges
2. **Hypothesizes** competing causal configurations with observable predictions and formulation provenance
2.5. **Audits and gates** the complete rival partition, with bounded repair and re-audit
3. **Tests** evidence with one coherent evidence-by-hypothesis likelihood matrix while neutralizing upstream-used evidence
3a. **Independently audits discriminators** against exact quotes and accepted rival prediction contrasts; rejected splits are re-elicited or block the run before updating
3b. **Absence** evaluates what predicted evidence is missing from the text (failed hoop tests)
4. **Updates** comparative support via deterministic Bayesian math in log space
4.5. **Traces mechanisms** as a typed forward temporal DAG whose edges distinguish observed sequence, supported causation, contestation, and unresolved links
4.6. **Independently audits the mechanism DAG** with exact candidate lineage, complete stage/edge coverage, conservative correction, and bounded omission repair
5. **Synthesizes** a written analytical narrative with verdicts (informed by absence and the edge-level mechanism trace)
6. **Refines** (optional) re-reads source text with full context; preserves inference for an advisory/no-op delta and re-runs passes 3-5 only for a material state change

### Running the Pipeline

```bash
make bootstrap
make run \
  INPUT=input_text/revolutions/french_revolution.txt \
  RUN_OUTPUT_DIR=~/projects/data/process_tracing/runs/french_rev \
  PIPELINE_MODEL=openrouter/deepseek/deepseek-v4-flash
```

Output: `result.json` (full structured data) + `report.html` (Bootstrap + vis.js network graph).

Options:
- `--model <litellm-model-id>` — override the default model
- `--extraction-model <litellm-model-id>` — optionally route only Pass 1 inventory, consolidation, and edge production to another model. Extraction never repairs a quote anchor with a second call: each item selects a typed source span, and an item whose quote is not in that span is withheld as a recorded exclusion (Plan 049)
- `--grounding-repair-model <model>` — model for the one focused exact-quote anchor repair in refinement only (defaults to `--model`)
- `--theories <path>` — inject theoretical frameworks for hypothesis generation (see Theory Injection below)
- `--qualitative-handoff <path>` — consume a typed `qualitative_coding`
  process-tracing handoff as same-case exploratory hypothesis context; requires
  `--research-question` and retains a hash-bound intake receipt
- `--research-question <text>` — pin the outcome to explain instead of letting the LLM choose it
- `--source-packet <path>` — load a source-packet contract or assistant artifact; pins research question and source-scope metadata
- `--review` — pause after hypothesis generation (and after refinement) for human review/editing
- `--partition-repair-attempts <n>` — bounded automatic partition rewrites before fail-loud termination (default: 2)
- `--mechanism-audit-route legacy|bounded` — `bounded` runs one discovery audit, at most one targeted repair that changes only the flagged stages and links, and one closed-world verification; a failed verification blocks (default: legacy; Plan 050)
- `--terminal-repair-attempts <n>` — bounded surgical rewrites of only the flagged final prose after the central claim review blocks publication; unchanged accepted judgments are carried forward, never re-judged (default: 1; 0 stops at the first block; Plan 051)
- `--prediction-audit-model <model>` — model for independent exact-quote review of proposed moderate/decisive splits
- `--prediction-audit-attempts <n>` — optional full Pass 3 re-elicitation attempts after audit rejection (default: 0; deterministic independent-audit enforcement is the default correction)
- `--json-only` — skip HTML report generation
- `--refine` — run analytical refinement; re-run passes 3+ only for a material typed delta
- `--from-result <path>` — reuse an integrity-valid prior result exactly, then run refinement; implies `--refine`
- `--priors <path>` — typed prior JSON with `method`, complete positive `weights`, `rationale`, `evidence_ids`, and `external_source_refs`
- `--inference-design <path>` — typed theory-first, discovery/evaluation source split, or explicitly exploratory full-corpus exposure contract
- `--max-budget <dollars>` — aggregate LLM budget cap for the whole run
- `--reasoning-effort <effort>` — required explicit `llm_client` reasoning policy for every model in the run
- `--model-justification <text>` — required durable rationale for the selected route or routes
- `--llm-timeout <seconds>` — shared-client hard deadline per structured call (default: 300)

Governed CLI and workbench-server runs validate the imported `llm_client`
against `config/llm_client_runtime.json` before the first semantic call. The
expected and observed revision, imported file, clean tracked-worktree state,
manifest digest, and per-call deadline are retained in `result.json`.
`make runtime-provision` creates the exact detached runtime under
`~/.local/share/process_tracing`, outside `~/projects`; `make run`,
`make source-packet-draft`, and `make workbench` launch through it without
changing the shared environment or the source repository's active branch.

### Knowledge Surfaces And Archive Boundary

- Active repo orientation wiki: `process-tracing-current/` (OKF bundle with
  chronicle at `process-tracing-current/wiki/log.md`). Use it for current-state
  orientation, then verify against active code, tests, and docs before changing
  behavior.
- Archive wiki: `~/archive/process_tracing/` (OKF bundle with chronicle at
  `~/archive/process_tracing/wiki/log.md`). Do not search it during normal
  implementation; use it only for history, recovery, previous-attempt review, or
  explicit archive cleanup.
- Archive policy: `docs/ARCHIVE_POLICY.md`. Read it before moving retired
  material out of this repo or promoting archived material back into active docs,
  plans, code, or tests.

### Multi-Document Cross-Case Analysis

```bash
# Theory-driven: researcher provides the causal model
python -m pt.multi input_text/revolutions/*.txt \
    --causal-model models/skocpol_revolution.yaml \
    -o output/revolutions_cross

# Data-driven: LLM proposes model, researcher reviews
python -m pt.multi input_text/revolutions/*.txt \
    -o output/revolutions_cross --review

# Skip CausalQueries (just binarize)
python -m pt.multi input_text/revolutions/*.txt \
    --causal-model models/skocpol.yaml --skip-cq \
    -o output/revolutions_cross
```

Output: `multi_result.json` + `multi_report.html` (Bootstrap + vis.js DAG + binarization matrix).

Options:
- `--causal-model <path>` — YAML causal model (theory-driven). Without it, LLM proposes one (data-driven).
- `--skip-cq` — skip CausalQueries R bridge (just binarize, useful when R not installed)
- `--review` — pause at checkpoints (model proposal, hypothesis generation)
- Other options same as single-text pipeline (`--model`, `--theories`, `--json-only`)

**Dependencies**: R + CausalQueries package only needed for causal estimation. Pipeline works without R through binarization.

---

## Active Codebase: `pt/`

The maintained implementation is under `pt/`; use the code and
[architecture overview](README.md#architecture-at-a-glance) for current file roles.

### Inference-core rebuild (current)

The single-text testing/update core was rebuilt to be **coherent**. Canonical spec:
`docs/PROJECT_THEORY_AND_GOALS.md`; methodology: `docs/WHITEPAPER_optimal_automated_process_tracing.md`;
build plan: `docs/BUILDPLAN_pragmatic_process_tracing.md`; historical rebuild log:
`~/archive/process_tracing/raw/repo-archive-2026-06-24/docs/archive/development/REBUILD_SPRINT.md`.

- **Evidentiary-score vectors, not independent two-way ratios**: Pass 3 emits one positive vector across *all* hypotheses for each evidence item (`pt/schemas.py: EvidenceLikelihood`). Large matrices are divided by a deterministic row-and-cell budget; hypotheses are never split across calls, and exact evidence coverage is checked after recomposition. Legacy fields call these values `relative_likelihood`; pending Plan 043 they are interpreted publicly as relative evidentiary scores. Ratios derived through geometric centering are reciprocal and transitive by construction, but that algebraic coherence does not establish calibration as `P(E | H)`. Prediction classifications and dependence lineage are elicited in a separate corpus-wide call rather than repeated inside every matrix chunk.
- **Independent semantic discriminator gate**: vector coherence does not establish that a quote actually discriminates between rivals. Pass 3a materializes every >=2x pairwise split with the exact quote, source/span identity, rival mechanisms, direct prediction links, and accepted prediction contrast. A separate structured auditor must accept every candidate. Rejected rows are conservatively flattened below 2x by default, unchanged prior acceptances are rebound to the new testing hash, and Bayes cannot run unless the final candidate set is completely accepted. Optional generative re-elicitation is bounded and off by default.
- **Coherent joint update**: `pt/bayesian.py` uses a log-space softmax (`post_i = softmax(log prior_i + Σ log LR_i)`) — **order-invariant**, no per-step clamping. (Replaced the earlier per-hypothesis binary-odds-then-normalize, which was order-dependent.)
- **Pairwise LR cap = 20**: bounds a single item's max:min ratio across hypotheses (`LR_CAP`, each centered log-LR clamped to ±0.5·log 20). Does **not** bound aggregate overconfidence — see below.
- **Researcher priors + sensitivity**: CLI `--priors` accepts only a typed `PriorSpecification`; bare weight maps are rejected because they omit method and provenance. `PriorSensitivity` reports robustness to ±2× prior swings. The report foregrounds rank, whole-percent comparative support, support sensitivity ranges, and rank/prior stability; exact arithmetic remains in the audit trail.
- **Residual + hierarchical dependence pooling**: the update includes `H0_residual` by default and pools evidence in the fixed order claim -> event -> source -> author. Source membership is completed from grounded source IDs; same-level overlap and cross-level non-nesting fail loud. The report exposes every raw-to-effective reduction.
- **Temporal mechanism DAG**: a dedicated structured pass orders source-grounded stages and labels every forward edge as observed sequence, supported causal link, contested causal link, or unresolved link. Temporal order alone never certifies causation, and unresolved links require a concrete missing test.
- **Independent mechanism gate**: the mechanism producer's structurally valid DAG is only a candidate. A separate reviewer judges every stage and edge, records omissions and next tests, and cannot strengthen any edge. Stage-only material prose findings use one hash-bound description patch that must cover exactly the rejected stages while preserving all other stage fields, edges, and summaries; a focused independent audit rechecks the patched stages, incident edges, affected constraints, and unchanged summaries. The reproduced mixed case of rejected descriptions plus directly observed transition omissions uses a separate hash-bound graph patch: it may replace the exact descriptions and append one noncausal `observed_sequence` edge per omission, while every retained object and both summaries remain immutable. A focused audit rechecks patched stages, inserted edges, existing incident edges, and the complete repair ledger. Pure structural omissions, stage creation, and findings outside this envelope still use bounded full-DAG replacement. The reviewer supplies the substantive recommended statuses and semantic constraint judgments; code derives redundant edge labels, enforces exact constraint coverage and referenced grounding, and treats every unsatisfied constraint as material. Every audit attempt retains its candidate DAG, canonical hash, reviewer model, patch when applicable, and critique; deterministic integrity code reconstructs the final DAG from the terminal candidate and rejects stale, incomplete, mutated, or self-reported acceptance.
- **Current exposure enforcement**: hypothesis-generation and prior evidence is retained in `TestingResult` and currently neutralized before updating. Cached `--from-result` artifacts are rejected when exclusion coverage, vectors, or provenance are inconsistent. This preserves current artifact integrity while the mode contract is redesigned; it does not license an informative numerical readout when neutralization removes every update-bearing item.
- **Partition and refinement transition integrity**: Pass 2.5 is a mandatory decision gate with bounded repair and re-audit. `refinement_status` is `not_requested`, `no_changes`, or `applied`; no-op/advisory refinements preserve the exact existing testing, update, absence, and synthesis artifacts.
- **Known limitation (load-bearing)**: each dependence group still uses a declared scalar correlation rather than an estimated trace-production model, and redundancy is not yet hypothesis-specific. Treat the funnel as a transparent sensitivity assumption, not a measured parameter.

### Implemented Guardrails and Design Constraints

- **Live E2E required**: Deterministic mocked tests are necessary but never
  sufficient for implementation slices. Every slice that changes pipeline,
  prompt, schema, report, audit, or agent behavior must run a live non-mocked
  end-to-end command on a real process-tracing case, write `result.json` and
  `report.html`, run `make audit-result` on those artifacts, and record the
  command, output directory, model, audit grade, and failures/fixes in the slice
  evidence note before the slice can be considered complete.

- **Relevance gating**: Evidence with `relevance < 0.4` is forced to `LR = 1.0` (uninformative). Above 0.4, soft discount on the log scale of the centered LR.
- **Relevance = min(temporal, causal-domain)**: Not just "how recent" but "how on-topic for this hypothesis."
- **Discovery/confirmation provenance**: The system records every corpus item actually exposed to hypothesis generation; the model cannot narrow that list. Theory-first exposes zero extracted evidence and split mode requires disjoint packet-source roles. The current full-corpus implementation neutralizes the full corpus, so its numerical update is necessarily non-informative. Treat that output as exploratory mechanism and rival appraisal only. The target is not blanket decontamination: it is a mode-aware distinction between discovery, same-case follow-up evidence, and independent confirmation.
- **Anti-tautology**: Hypotheses must specify causal mechanisms, not describe outcomes.
- **Rival relationships**: Mutually exclusive whole stories are required only for a normalized Bayesian comparison over a closed hypothesis partition. Exploratory and mechanism-building process tracing may retain compatible, overlapping, conjunctural, or sequential mechanisms, but must represent their relationship explicitly and must not report them as competing shares of one probability simplex.
- **Prediction contrasts**: Predeclared opposed predictions are especially valuable in confirmatory testing, but they are not the only academically legitimate source of diagnostic leverage. Abductively discovered evidence and trace-production expectations may also distinguish explanations; provenance and rival-relative likelihood reasoning determine their weight.
- **Source fidelity**: Every evidence item must quote or closely paraphrase the input text. No hallucinated evidence.
- **Pairwise discrimination in confirmatory mode**: A normalized theory-testing comparison should specify prospective contrasts for its declared rivals. Exploratory work may instead identify candidate contrasts and unresolved rival relationships as outputs. Do not convert the absence of a predeclared contrast into a claim that all observed evidence is non-diagnostic.
- **Exact-quote discriminator review**: Actual participation, command, implementation, or compatibility with a mechanism does not by itself establish that the actor or mechanism was necessary, non-substitutable, or more expected under that hypothesis than an accepted rival. Every moderate/decisive split is reviewed by a role separate from the estimator and remains visible with its disposition and repair history.
- **Steelman verdicts**: Every hypothesis gets a mandatory steelman case, even if eliminated — ensures fair analysis.
- **Verdict calibration**: `pt/verdict_calibration.py` deterministically downgrades synthesis status labels that overstate computed comparative support. LLMs write reasoning and steelman cases; they do not get final authority to call a very-low-posterior hypothesis "supported".
- **Mechanical robustness**: Each hypothesis's posterior is mechanically classified as "robust" (driven by few decisive LRs with |log(LR)| > 1.6), "fragile" (driven by many weak LRs with |log(LR)| < 0.7), or "moderate". No LLM judgment involved.
- **Sensitivity analysis**: Per-hypothesis perturbation of top-N most influential LRs (plus rivals' top drivers) by ±50% on log-LR scale. Reports posterior ranges and rank stability under perturbation.
- **Multi-speaker awareness**: Debate/discussion texts get speaker-attributed evidence, disputed facts classified as interpretive, neutral research questions, and Rule F preventing systematic speaker favoritism in testing.
- **Retry logic**: Up to 3 retries with exponential backoff (jittered, capped 30s) for transient LLM failures (JSON parse, rate limits, timeouts).
- **Review checkpoint**: `--review` flag pauses after hypothesis generation for human review/editing before expensive testing pass.
- **Theory injection**: The hypothesis pass considers theory-derived rivals when they are plausible and distinguishable; it does not force a theory or agency quota. Optional `--theories <file>` supplies frameworks that must be considered, with collapsed/duplicate processes recorded in an existing hypothesis's theoretical basis rather than emitted as artificial rivals. Example: `input_text/theories/legitimacy_vacuum.txt`.
- **Absence-of-evidence**: After testing, one estimator evaluates all hypotheses for missing predicted evidence. Findings remain qualitative by default. A confirmatory-eligible, independently audited source-silence candidate may enter deterministic updating through a complete rival vector, exact observation-opportunity lineage, same-source dependence pooling, and visible with/without-silence sensitivity.
- **Analytical refinement (second reading)**: `--refine` triggers a re-read after the full pipeline and emits structurally exclusive typed operations. New evidence uses `evi_ref_`; merge suggestions, analyst notes, and missing-mechanism observations are advisory. Advisory/no-op deltas set `refinement_status="no_changes"` and preserve inference exactly. A material same-corpus delta sets `inference_status="exploratory_post_selection"`, records every exposed evidence ID, neutralizes those items in the rerun, and re-audits changed hypotheses before passes 3+. `--from-result` additionally requires valid inference-exposure lineage.

### Known Gaps vs. PhD-Level Analysis

1. **Evidentiary resolution may remain limited even when automated contract coverage is complete** — broad overview corpora may honestly leave rivals indeterminate. Keep that separate from methodological compliance and use the evidence-development agenda for acquisition.
2. **Dependence calibration is partial** — ordered claim/event/source/author pooling prevents independent counting across known lineage, but scalar strengths are assumptions; per-hypothesis redundancy and trace-production model averaging remain planned.
3. **Source-silence calibration remains partial** — audited, confirmatory-eligible source silence can update comparative support in one synthetic complete-record canary. A signed-off three-case formal-record evaluation now shows that five real units remain qualitative when opportunity or observability is not established, but it exercised no real numerical admission. Multi-source joint dependence, empirical probability calibration, and broader representative validation remain open.
4. **Cross-case estimation needs real variation** — CausalQueries requires comparable cases with variation in outcomes and covariates; all-positive/all-ones revolution corpora are not enough for effect estimation.
5. **Post-update critic independence is optional; discriminator and mechanism review are mandatory** — `--critic-model` can select a distinct model for the later structural critic, while Pass 3a and Pass 4.6 always run and record their reviewers. `--prediction-audit-model` and `--mechanism-audit-model` may select distinct models. Role separation is mandatory; cross-model separation reduces same-model blind spots but does not make either judgment ground truth.
6. **`missing_pathway` is overloaded** — it covers both an unsupported hypothesis and a specific unsupported causal edge. `target_type` disambiguates them, but a later schema may split the finding type.
7. **Mechanism edges remain corpus-conditional judgments** — the DAG makes sequence, support, contestation, and missing links explicit, but it does not establish historical truth or replace external source expansion and disciplinary comparison.
8. **Likelihood magnitude validity is unproven** — Paci (2026) reports
   substantial expert divergence and upward evidence-weighting despite coherent,
   run-stable LLM judgments. Plan 043 owns calibration, contamination,
   split/merge, dependence, context, selection, edge-test, and reproducibility
   gates. Until it passes, do not promote current scores to likelihood or
   posterior semantics.

---

## Strategic Position

1. **Text-in, analysis-out** — no manual model specification required
2. **Methodologically grounded** — Van Evera's process tracing (hoop/smoking gun/doubly decisive), not ad-hoc LLM reasoning
3. **Quantified and audited support** — comparative support, sensitivity ranges, robustness, evidence triage, and explicit academic caps
4. **Mixed-methods bridge** — single-text process tracing plus cross-case CausalQueries path, without pretending the two estimands are the same

### Prompt Quality Notes

The prompts in `pt/prompts/pass3_test.yaml` and `pt/prompts/pass2_hypothesize.yaml` are the most critical for output quality. They encode Van Evera's methodology and the anti-bias rules that prevent:
- Compound bias (many slightly-anti LRs crushing narrowly-correct hypotheses)
- Circular reasoning (hypothesis derived from interpretive evidence)
- Tautological hypotheses (descriptions masquerading as explanations)
- Overlap (hypotheses that predict the same evidence)

Changes to these prompts should be validated by running the pipeline on a text and comparing the output against the source material.

---

## Legacy Codebase (Removed 2026-02-15)

The old `core/` graph-based architecture, `universal_llm_kit/`, `tools/`, and all root-level debug scripts (`test_*.py`, `verify_*.py`) have been removed. They imported a non-existent `core/` module. The `tests/` directory was pruned to only files testing active `pt` code. Historical evidence records have been moved to `~/archive/process_tracing/raw/repo-historical-evidence-2026-06-24/`; active evidence in this repo is limited to Plan 003 notes under `evidence/current/`.

---

## Coding Philosophy

- **No lazy implementations**: Complete, working code — no stubs or placeholders
- **Fail-fast**: Surface errors immediately, no silent failures
- **Test before declaring done**: Verify with actual pipeline runs
- **LLM for semantics, math for math**: Bayesian updating is pure Python; everything else is LLM

---

## Test Inputs

Validated datasets in `input_text/`:
- `input_text/revolutions/french_revolution.txt` — Primary test text (Wikipedia, French Revolution)
- Additional texts in `input_text/` subdirectories

# important-instruction-reminders
Do what has been asked; nothing more, nothing less.
NEVER create files unless they're absolutely necessary for achieving your goal.
ALWAYS prefer editing an existing file to creating a new one.
NEVER proactively create documentation files (*.md) or README files. Only create documentation files if explicitly requested by the User.

## Commands

```bash
# Provision and verify the exact governed llm_client runtime
make bootstrap
make runtime-check

# Run the single-case pipeline through the governed runtime
make run \
  INPUT=input_text/your_text.txt \
  RUN_OUTPUT_DIR=~/projects/data/process_tracing/runs/your_run

# Run deterministic tests and repo validators
make check

# Multi-document analysis through the same exact runtime
python3 scripts/runtime/llm_client_runtime.py run pt.multi \
  input_text/case_a.txt input_text/case_b.txt \
  --output-dir ~/projects/data/process_tracing/runs/multi/
```

## Principles

- **Research ambition**: automate expert process tracing and mixed-methods causal research at PhD / think-tank / academic quality; do not frame the system as generic qualitative coding or merely augmenting human analysts.
- **LLM-First**: all semantic analysis uses LLM, never rule-based matching or keyword logic
- **Structured output**: all LLM calls return Pydantic models; `if/elif` chains for semantic understanding are prohibited
- **Fail loud**: raise on LLM failure, never return None/0/[] silently
- **Generalist**: no dataset-specific hardcoding; the pipeline must work on any historical text
- **Workbench boundary**: this repo is the causal/process-tracing engine for a future `mixed_methods_workbench`; do not rebuild broad qualitative coding or QDA review here, and consume `qualitative_coding` outputs only through typed contracts when that bridge is ready.

## Workflow

1. Provision/check the governed runtime, then pass text through `make run` (or
   the runtime launcher with `pt.multi` for cross-case work).
2. Pipeline runs: Extract → Hypothesize → partition audit → Test →
   discriminator audit → absence review → Bayesian update → mechanism DAG →
   mechanism audit → Synthesize → (optionally Refine).
3. Output: `result.json` (full data) + `report.html` (visual network)
4. Inspect the exact trace and review the report narrative, support semantics,
   temporal DAG, source limits, and evidence-development agenda.

## References

- `docs/START_HERE.md` — canonical fresh-agent orientation and immediate next task
- `docs/GOAL.md` — current research/engineering objective
- `docs/CURRENT_STATUS.md` — mutable observed state and evidence boundary
- `docs/INITIATIVE_ROADMAP.md` — outcome sequence and promotion gates
- `docs/ARCHITECTURE.md` — implemented boundaries, including legacy vs Plan 046 mechanism routing
- `docs/VALIDATION.md` — evidence-to-claim boundary
- `docs/plans/AGENTS.md` — bounded plan lifecycle/index
- `pt/` — active codebase (process tracing engine)
- `AGENTS.md` — canonical operating guidance
