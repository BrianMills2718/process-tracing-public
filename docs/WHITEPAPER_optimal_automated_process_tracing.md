# A Bayesian Audit Architecture for Automated Process Tracing

### Externalized LLM Likelihoods, Trace-Production Models, and Local Causal-Graph Audits for Single-Text Historical Inference

**Status:** Draft methodology white paper — **v10** (the *optimum* paper: quality-only, cost unconstrained)
**Scope:** Single-text and cross-case causal inference from historical narrative
**Audience:** Methodologists, computational social scientists, and engineers building automated causal-inference pipelines

---

## What changed in v10

1. **Coherence is not calibration (§5, §6.2.1, §8).** The quality-optimal
   estimand remains Bayesian, but the reference implementation's current
   LLM-generated magnitudes are treated as experimental relative evidentiary
   scores until empirical calibration licenses `P(E | H)` semantics. Paci
   (2026) is added as direct evidence that internally coherent and run-stable
   model judgments may still overweight evidence and change rival rankings.
2. **Joint-likelihood and residual honesty (§5.1, §6.5).** Scalar hierarchical
   pooling is explicitly an approximation, not a demonstrated factorization of
   the joint likelihood. A residual alternative is numerically eligible only
   with a predictive mixture or imprecise model; otherwise it is ordinal-only
   and excluded from normalization.
3. **Successor validity gate.** Plan 043 makes contamination, split/merge,
   hypothesis-specific dependence, contextual source criticism, evidence
   selection, mechanism-edge alternatives, and rerun reproducibility explicit
   prerequisites for a validated numerical claim.

---

## What changed in v9

1. **Methodological fidelity, not labor imitation (§9.1, §10).** Human
   process-tracing practices remain the reference when they carry inferential
   value. AI may exceed human limits on exhaustive audit, iteration,
   sensitivity, and provenance inspection when the extension preserves raw
   judgment, exposes assumptions, and has a falsifiable readout.
2. **Threshold custody (§9.1).** The hard `0.4` relevance floor joins the `2x`,
   `5:1`, and `20:1` rules in the conservatism audit. These values are
   implementation policies requiring calibration, not academic constants.
3. **Active correction packet.** Plan 027 sequences mode-honest output,
   raw-versus-policy sensitivity, and mode-scoped semantic discrimination before
   observability-weighted absence and typed nonexclusive rivals.

---

## What changed in v8

1. **Discovery is not contamination (§5.2).** The paper now distinguishes
   exploratory/theory-building, abductive, and confirmatory uses of evidence.
   Exposure blocks a claim of independent confirmation; it does not make an
   observation epistemically worthless.
2. **Rival relationships are mode-dependent (§5.1).** A mutually exclusive,
   exhaustive partition is required for normalized Bayesian shares, not for all
   academic process tracing. Compatible and conjunctural mechanisms remain valid
   exploratory objects when their relationships are explicit.
3. **Conservatism audit (§9.1).** Blanket exploratory neutralization,
   qualitative-only absence, predeclared-contrast licensing, evidence-type caps,
   and fixed LR caps are recorded as implementation limitations rather than
   academic requirements.

---

## What changed in v7

v7 fixes the coherence defects and adds the validity refinements from a fifth review. Headline: the single-text auditor is honestly recast as a *qualitative* critic, since a graph's topology cannot compute a likelihood.

1. **DAG auditor recast as a qualitative structural critic (§6.3) — headline.** A graph without parameters cannot *derive* `P(E|H)`. The single-text critic now outputs categories (`confound`/`too-strong`/`void`/`confirm`) and *directions*; the **estimator re-elicits** the magnitude. True likelihood-derivation is reserved for the parameterized cross-case path (§7).
2. **`H₀` claim corrected (§6.8).** With `H₀` ordinal-only and unassessed, the example no longer claims "leaders don't beat the residual" — only that the residual is *not ruled out*; the table is explicitly a posterior over `{H₁,H₂,H₃}` only.
3. **Two-sided missingness formula (§6.6).** Corrected `P(omit E|H)` so the fact-false branch isn't assumed to be silent (consistent with §4's false-positive channel).
4. **"No contradiction surface" reworded (§6.1).** The *paths* aren't mixed on one case; the intra-path audit deliberately *does* create a contradiction surface.
5. **"Convergence" redefined (§6.7)** as convergence of audit *state* (incl. `irreducibly-widened`), not numerical agreement.
6. **Adversarial review degated (§6.3).** All-cluster adversarial review is the optimum; top-driver-only is a pragmatic compromise. Human experts are one useful review source, not the definition of rigor.
7. **Post-selection & prior-provenance guards (§5.2, new).** Controls for hypotheses generated from the same text, and for priors formed from evidence later counted in the likelihood — "a quantity may enter the calculation once."
8. **Cross-cluster shared error terms (§6.2.1).** Joint sampling extended across clusters (shared latent errors for model family, genre, archive process, trace-production assumption) so shared mistakes don't cancel artificially.
9. **Uncertainty over competing trace-production *structures* (§4).** Carry rival trace-production graphs via model-averaging instead of picking one discount.

## What changed in v6

v6 fixes the internal-coherence defects and adds the validity refinements from a fourth review (run with the optimum-seeking prompt).

1. **`H₀` coherence (§6.8) — the headline fix.** v5's worked example gave the residual hypothesis prior mass *and* a posterior interval without any residual likelihood, contradicting §5.1 and leaving normalization underdetermined. v6 takes the §5.1 ordinal-only fallback in the example: `H₀` holds reserve prior mass, is excluded from the numeric posterior, and the table is reported *conditional on* `{H₁,H₂,H₃}`.
2. **Two-sided trace-production model (§4).** `P(E|H)` now includes a **false-positive channel** (`observe E | fact false`) — propaganda, formula, hallucination — so well-preserved-but-dubious sources no longer inflate LRs.
3. **Joint (not independent) vector sampling (§6.2.1).** The default Monte Carlo samples the likelihood *vector* jointly with elicited correlation among rival hypotheses; independent draws manufactured artificial rank reversals/certainty.
4. **Partial dependence is per-hypothesis, not a scalar (§6.5).** Replaced the single `0<ρ<1` discount with a per-hypothesis redundancy vector / joint likelihood, since two reports can be redundant under one hypothesis and independent under another.
5. **Source-silence vs. world-absence (§6.6).** The disconfirming datum is `P(source omits E | H)` (weighted by observability), not a requirement to first prove the event did not occur; corrected the eligibility rule.
6. **Audit-outcome propagation (§6.3).** Void/qualitative-only audits and irreducible disagreements now propagate into the final likelihood (widen / mark qualitative-only / exclude), so a failed audit cannot pass through as audited precision.
7. **Worked vector table (§6.8) and §8.3 wording** aligned to the formalism (explicit neutral reference cell; "audit-coverage rule" not "audit triggers").

## What changed in v5

v5 makes the paper's purpose explicit: it describes the **quality-optimal architecture with compute cost treated as unconstrained**, and deliberately removes the pragmatic compromises that were biasing the optimum. Pragmatic cost-quality tradeoffs are a *separate, later* document and are kept out so as not to contaminate the north-star.

1. **Cost removed as a design constraint.** The §6 objective is now "maximize inferential validity, cost unconstrained" (was "per unit of model-call cost"); the abstract, validation cost-metric, and falsification thresholds (§8.2) no longer treat cost as a quality criterion — cost is *recorded* to inform the future pragmatic design only.
2. **Audit everything (§6.7).** Top-driver *gating* is recast as a cost compromise and removed from the optimum: the optimum audits **every** evidence cluster. Selective triggering is noted only as the boundary to the pragmatic design.
3. **Incoherence as a reliability signal (§6.2.1).** New: the optimum elicits redundant pairwise comparisons alongside the coherent vector and uses any incoherence as a *confidence flag* (widen band, route to auditor) while the final number still comes from the vector. Distinguishes intra-judgment incoherence (a reliability signal) from inter-model disagreement (evidence). *(Contributed by the author.)*
4. **Diversity is the independence lever (§6.3).** With cost unconstrained, the optimum spends compute on **maximally diverse model families and information sources** for estimator/modeler/critic; same-model agreement is treated as near-worthless.

## What changed in v4

v4 addresses a third adversarial review (graded v3 "B+ / A− border"), whose central objection was a coherence gap in the multi-hypothesis likelihood layer.

1. **Coherent likelihood-vector elicitation (§6.2.1).** The headline fix. Independently-elicited pairwise likelihood-ratio bands can violate reciprocity and transitivity for ≥3 hypotheses — pseudo-quantification in disguise. v4 elicits one **relative-log-likelihood vector** per evidence cluster and *derives* pairwise ratios from it, so coherence holds by construction.
2. **H₀ as an explicit mixture, or ordinal-only (§5.1).** The residual hypothesis is no longer treated as one clean generative model; it is a weighted mixture over named subtypes, or marked ordinal-only when underspecified.
3. **Sharper dependence rule (§6.5).** "Shared ancestor → collapse" is replaced by a *conditional-dependence* test with partial-dependence handling (lineage collapses; same-event independent channels are only down-weighted; extractor artifacts and genre templates are routed to extraction-audit / trace-production).
4. **Cap/floor sensitivity (§6.2.1).** Rankings are reported across an `LR_CAP`/`LR_FLOOR` grid so apparent conservatism isn't a hidden artifact of an arbitrary cap.
5. **Concrete falsification thresholds (§8.2).** The X/Y/Z/C placeholders are replaced with provisional numbers (F1 ≥ 0.15; duplicate ratio ∈ [0.8, 1.25]; rank accuracy within 0.05; cost ≤ 3×).
6. **Adversarial faithful-abstraction certification (§6.3).** A separate critic — not the graph-builder — certifies the translation, so the contract is not a self-issued rubber stamp.
7. **Epistemic-risk note (§11).** A dedicated ethics section remains out of scope per author direction, but the *validity-relevant* risks (false neutrality, source asymmetry, epistemic monoculture, automation bias) are recorded as live threats.

## What changed in v3.1

Minor revision applying transferable lessons from a review of a sibling project. This remains a **planning/architecture document** (no empirical results claimed) and intentionally omits an ethics/threat section as out of scope.

1. **Implementation-status table (§9).** Per-capability honest status — Implemented / Partial / Planned — so no named stage is mistaken for a demonstrated capability.
2. **Construct-language pass (§6).** Distinguishes auditability of *process* vs. of *interpretation* vs. *validity* of interpretation, and states explicitly that the architecture buys the first two, not the third (which §8 must earn).

## What changed in v3

v3 responds to a second adversarial review (which graded v2 B+ and asked for "revise and resubmit"). It pins down the parts that were named but not operational:

1. **Formal likelihood-band semantics (§6.2.1).** Bands are now defined as LR intervals with a stated propagation model (log-uniform Monte Carlo → posterior-odds distribution), plus conservative interval-arithmetic and ordinal-only fallbacks. Open-ended bands are bounded by the implementation's LR floor/cap.
2. **Hypothesis-partition validity (§5.1).** Rules for mutual exclusivity, exhaustiveness via an explicit residual hypothesis, nesting, conjunctural causes, granularity, and split/merge — closing the "gerrymandered menu" hole.
3. **Formal evidence graph (§6.5).** Node/edge schema, an operational clustering rule, and a worked duplicate-evidence example.
4. **Validation metrics and falsification thresholds (§8).** Scoring rules, an operationally-identical baseline, benchmark-construction cautions, a cost metric, and provisional pass/fail thresholds.
5. **One complete worked run (§6.8).** Three hypotheses + residual, priors, bands, dependence graph, trace-production adjustment, a posterior interval, a reconciler log, and a sensitivity conclusion.
6. **Adversarial objections folded in:** procedural/model/**epistemic** independence distinction (§6.3); a faithful-abstraction "translation contract" the auditor must certify before comparing numbers (§6.3); cluster-/volume-aware audit triggers so correlated weak evidence is not missed (§6.7); **observability bands** for absence so negative evidence is not toothless (§6.6); a narrowed feasibility claim (§10); and "ritualized Bayesianism" countered by proper scoring + protocol preregistration (§8).

## What changed in v2

v2 revises v1 in response to adversarial review. The headline changes:

1. **Demoted overclaims.** v1 said the two traditions "are the same Bayesian inference differing in one place" and described the architecture as "optimal feasible." Both are unjustified. v2 reframes the relationship as *degree of externalization* and the architecture as a *principled approximation* with a stated (if informal) objective.
2. **Added a formal estimand (§5).** v1 slid between "posterior over explanations" and "infer causal structure." v2 fixes the single-text target precisely: posterior odds over mutually-exclusive explanatory hypotheses — **not** identified causal effects or a learned causal structure.
3. **Separated event-causation from evidence-generation (§4).** v1 treated every likelihood judgment as a *causal-mechanism* judgment. `P(E|H)` is about how the *evidence* was produced. v2 introduces a **trace-production model** distinct from the substantive causal model, and reworks the worked example accordingly.
4. **Separated priors from likelihoods (§6.2).** v1's worked example let a prior on a variable change a likelihood, then "resolved toward" a number — a category error. v2 adds a **likelihood-comparability requirement** and a reconciler that never fixes a prior by nudging a likelihood.
5. **Specified the reconciler as a protocol (§6.4)** with a constrained action table, replacing v1's discretionary "diagnose and adjust."
6. **Likelihood bands instead of false-precise points (§6.2); an explicit missingness model (§6.6); a validation section with the auditor ablation as the headline test (§8).**
7. **Scoped out** the upstream extraction layer and the full validation protocol as companion work (§9), and trimmed implementation-roadmap material to keep methodology and engineering registers separate.

The durable contribution is **architectural**, not a philosophical unification: use narrative likelihoods as the primary single-text engine, force their implicit models into explicit form, and audit only the posterior-moving evidence with local causal graphs.

---

## Abstract

Automated systems that read a historical text and output "what caused this" tend to fail in one of two ways: confident prose with no inferential discipline, or a rigid formal model that discards the textual richness that makes historical evidence informative. Both failures stem from misreading the relationship between the two traditions of Bayesian process tracing — the *narrative / likelihoodist* tradition (Fairfield & Charman) and the *formal / model-based* tradition (Humphreys & Jacobs). They can both be represented as Bayesian updating, but they differ in how they define hypotheses, encode mechanisms, represent dependence, and generate likelihoods. The operationally decisive difference for automation is the **degree to which the causal model behind the likelihood is externalized** — written down, made criticizable, and used to enforce coherence and detect dependence.

A holistic likelihood judgment typically rests on an *implicit* model. But that model is not only a model of historical causation; `P(evidence | hypothesis)` is fundamentally about **how the evidence was produced** — solicited, recorded, preserved, observed — and conflating the two is a recurring error. We therefore keep two models distinct: the **substantive causal model** (events causing events) and the **trace-production model** (events producing the evidence now available).

This paper specifies the **quality-optimal architecture** — the design that maximizes *inferential validity* (auditability, dependence handling, calibrated sensitivity) treating **compute cost as unconstrained**. It is the north-star, not a build plan: pragmatic cost-quality compromises are a separate, later concern and are deliberately excluded so as not to bias the optimum. ("Quality-optimal" is a design aspiration toward the intractable Bayesian optimum of §7, not a claim of *proven* optimality, which only validation can establish.) The broader goal is automated mixed-methods causal research at PhD / think-tank / academic quality: process tracing supplies source-grounded mechanisms and diagnostic evidence; quantitative and cross-case methods supply identified estimands when the data structure supports them; and the system iterates between the two rather than treating them as separate workflows. The architecture is **task-routed**: for a single text, a narrative likelihood engine whose estimates carry externalized reasoning and are stated as likelihood bands; **every** evidence cluster audited by an independently-constructed local causal graph, with disagreements resolved by a **constrained reconciliation protocol** rather than averaging; and, for many comparable cases, the formal model (CausalQueries) as the source of truth for *identified* counterfactual and population estimands. Van Evera's diagnostic tests are retained as a legible labeling layer over the likelihoods. We state the estimand precisely, bound the architecture's claims by what the data can identify, and specify how one would test whether it works.

---

## 1. The problem

Given a historical text, we want to infer which of several competing explanations the evidence supports, how strongly, and how robustly. "Automated process tracing" attempts this end to end: extract evidence and hypotheses, test each hypothesis against the evidence, update beliefs, synthesize a verdict.

Two failure modes recur:

1. **Pseudo-quantification.** The system emits "posterior probabilities" from machinery that is not a coherent probability model — typically per-evidence likelihood ratios multiplied under an unstated independence assumption, then renormalized to look like a distribution.
2. **Over-formalization.** The system forces the problem into a rigid causal graph over binary variables, discarding the discriminating texture of the evidence and committing to a structure the text does not warrant.

This paper aims at a design that avoids both, *and is honest about what it cannot deliver*. The honesty is methodological, not anthropocentric: it does not assume humans are intrinsically better qualitative analysts or less biased. It assumes that qualitative expertise must be decomposed into auditable operations — source criticism, hypothesis construction, diagnostic testing, trace-production modeling, rival explanation testing, and synthesis — so agents can execute, contest, validate, and scale those operations.

---

## 2. Background: two traditions of Bayesian process tracing

**Narrative / likelihoodist (Fairfield & Charman 2017, 2022).** The analyst specifies mutually-exclusive hypotheses, assigns explicit prior odds from background knowledge, and for each piece of evidence assesses a *likelihood ratio* — how expected the evidence is under one hypothesis versus another — then updates by Bayes' rule in odds space and conducts sensitivity analysis over priors and likelihoods. Hypotheses are holistic explanations; no formal graph is required. Van Evera's diagnostic tests describe the *shape* of these ratios.

**Formal / model-based (Humphreys & Jacobs 2015, 2023; the `CausalQueries` R package).** The analyst declares a causal DAG over (typically binary) nodes, places priors over *causal types* (how each node responds to its parents), and updates beliefs about those types from observed node values. Each hypothesis is a *query* against this one model. Within-case process tracing and cross-case inference are unified, and conditional dependence among evidence is handled structurally via d-separation.

The traditions differ in more than arithmetic: in **what counts as a hypothesis** (an intensional, mechanism-specific story versus an extensional query over outcomes), in what counts as evidence, in how measurement error is represented, and in whether causal claims are defined by historically-specific mechanisms or by behavior across possible cases. These are real differences. What unifies them is only that both are *representable* as Bayesian updating.

---

## 3. The operational lever: how much of the model is externalized

All process tracing here is Bayes' rule:

```
P(H | evidence) ∝ P(H) · P(evidence | H)
```

The traditions can be placed on a single axis by asking **how the likelihood `P(evidence | H)` is obtained**:

- **Narrative:** assessed **directly**, as a holistic judgment, with the underlying model left implicit.
- **Formal:** **derived** by propagating through an explicit causal graph with specified parameters.

A worked contrast. Take **H₁** = "fiscal crisis was the primary cause of the Revolution" and **E** = "the 1789 *cahiers de doléances* overwhelmingly complained about taxes, not philosophy."

- *Narrative.* The analyst reasons "if fiscal crisis were the driver, grievances would track what hurts people → taxes" and writes a likelihood. The number is an **input**.
- *Formal.* The analyst introduces nodes, a structure (`F → G`, `F → R`), and parameters, and the likelihood is an **output** of the model. "H₁" becomes a query about the `F → R` relationship.

### 3.1 The implicit model — and what it actually contains

A direct likelihood judgment usually rests on an implicit model. But it is a mistake — v1's mistake — to assume that model is always a model of *historical causation*. A likelihood judgment can rest on a causal mechanism, an empirical regularity, source criticism, a semantic cue, or survival/selection bias in the archive. Several of these are about **how the evidence came to exist and be observed**, not about how one historical event caused another.

This matters because `P(E|H)` is, by definition, a statement about the **evidence-generation process**. "The *cahiers* complained about taxes" may be likely under fiscal-crisis causation — *or* because tax grievances were administratively solicited, locally formulaic, and more documentable than ideological commitments. An audit that checks only the event-causation story will audit the wrong thing.

> **Claim (corrected from v1):** a holistic likelihood judgment rests on an implicit model, but that model spans both *event causation* and *evidence generation*. Externalizing only the former is insufficient.

### 3.2 Van Evera tests are a labeling layer

Hoop / smoking-gun / doubly-decisive / straw-in-the-wind are labels for regions of the likelihood ratio, independent of how the likelihood was obtained (hoop: `P(E|H)` high; smoking-gun: `P(E|¬H)` low; doubly-decisive: both; straw-in-the-wind: weak both ways). They are a presentation layer, not a third method.

---

## 4. Two models you must not conflate

The single most consequential design commitment in v2: keep two models explicitly separate.

1. **Substantive causal model** — how historical events produced other historical events (`fiscal crisis → state breakdown → revolution`).
2. **Trace-production model** — how those events (and institutions, archives, and analysts) produced the **evidence now observed** (`fiscal distress → grievances → administrative solicitation of grievances → document survival → extraction by the pipeline → observed proposition`).

`P(E|H)` decomposes across both — and the trace-production model must be **two-sided**: evidence can be produced when the latent fact is *true* (recording, survival, observation) **or when it is false** (rumor, propaganda, bureaucratic formula, mistranslation, retrospective rationalization, extractor hallucination). The full decomposition is therefore a measurement model with both a hit channel and a false-positive channel:

```
P(observed E | H) = P(fact | H)   · P(observe E | fact true,  H)     ← cause operated, and it was recorded/survived/observed
                  + P(¬fact | H)  · P(observe E | fact false, H)     ← the claim was produced although the fact did not hold
```

The second term is what stops a well-preserved but dubious source from inflating the likelihood ratio: a trace that exists *because someone had reason to assert it* (propaganda, formula) should not count as if it existed *because the event happened*. Omitting the false-positive channel biases LRs upward exactly for the sources most likely to mislead.

Most automated systems (v1 included) collapse all of this, attributing `P(E|H)` to the causal story alone. The decomposition is what lets the architecture distinguish three different reasons a trace is present: "the cause operated and was recorded," "the record-production process over-represents it," and "the claim was asserted though false."

**Carry competing trace-production *structures*, do not pick one.** Often several trace-production stories are *jointly plausible*: fiscal grievances dominate the *cahiers* because fiscal distress was genuinely causal, **or** because administrative solicitation made fiscal complaints especially recordable. These imply different likelihood directions. A reconciler that selects *one* diagnosis and adjusts a single band manufactures a falsely crisp posterior. The optimum instead **carries the rival trace-production structures forward** — averaging over them (preserving, not collapsing, their disagreement) so that *structural* uncertainty about how the record was made appears in the final posterior interval, exactly as model-averaging over causal structures (§7) handles uncertainty about how events unfolded. When two trace-production structures point in opposite directions and cannot be adjudicated, that item's band widens rather than resolving to one discount.

---

## 5. The estimand

A methodology paper that criticizes pseudo-quantification must say exactly what quantity it infers.

**Single-text estimand.** A posterior distribution (equivalently, posterior odds) over a **finite set of mutually-exclusive explanatory hypotheses** `{H₁ … H_k}`, each an *intensional* causal claim (a specified mechanism). The reported outputs are: the posterior odds/ranking, a robustness signal, and sensitivity ranges. This is **comparative explanatory support**, not an identified causal quantity.

That is the target estimand, not a semantic entitlement conferred by positive
numbers. Until elicited components are empirically calibrated for the relevant
task, model, and domain, the reference implementation treats them as
`relative_evidentiary_score` values and reports **normalized comparative
evidentiary support**. A single vector makes derived ratios algebraically
coherent; it does not establish that its components are proportional to
`P(E | H)`. Probability/likelihood and posterior-odds language returns only for
a scope that passes the Plan 043 validity gate.

**Methodological quality conditional on a corpus is a different claim from evidentiary resolution.** A pipeline can apply this estimand, provenance controls, and calibration correctly and conclude that the accepted corpus does not distinguish the rivals. That is a methodologically successful indeterminate result, not a failed analysis. Conversely, a polished confident conclusion from weak, dependent, or temporally remote traces is not rescued by a high normalized support value. Evaluation must therefore report at least two tracks: application of the method given the accepted corpus, and the source/evidence scope required for stronger historical claims.

What the single-text estimand is **not**:

- not an identified average causal effect;
- not a data-identified probability of necessity or sufficiency;
- not a learned causal structure (the structure, where used, is an *audit instrument*, not an inferential target).

Concretely, "fiscal crisis caused the Revolution" is operationalized as "`H_fiscal` carries higher posterior odds than its rivals given the evidence and stated priors." It is **not** a counterfactual probability. The looser readings — necessity, sufficiency, INUS membership, probability-raising, main-cause-relative-to-X, one node in a conjunctural package — are distinct claims; the single-text path commits only to *comparative support among the specified hypotheses*.

**Cross-case estimand.** Identified population estimands (e.g., probability of causation, average effects) via the formal model, **conditional on comparability holding** (§7).

### 5.1 Hypothesis-partition validity

A posterior over a badly-constructed hypothesis set can be perfectly coherent and substantively meaningless. Because the numerical estimand is *conditional on the partition*, the partition is itself an object that must be audited. The following rules govern a **normalized confirmatory comparison**, not every form of process tracing:

1. **Mutual exclusivity.** Hypotheses must be competing *complete* explanatory stories, not overlapping factors. The pipeline's existing self-check — "if H_A is decisive, does that make H_B unnecessary or false?" — is the operational test; a "no" means the two are not exclusive and must be merged.
2. **Exhaustiveness via an explicit residual.** The set always includes a residual hypothesis **H₀ = "none of the specified stories (other cause, or a genuinely conjunctural combination)."** Without it, the posterior is conditional on a closed menu and silently assumes the truth is on the list. H₀ carries real prior mass. **But H₀ is not a normal hypothesis** — it is a heterogeneous catch-all (foreign-conspiracy, fiscal+ideology-jointly, …), each subtype with very different evidence expectations, so a single clean `P(E|H₀)` is not well defined. It must be handled as a **mixture**:

   ```
   P(E | H₀) = Σ_r P(E | R_r) · P(R_r | H₀)
   ```

   over named residual subtypes `R_r` (at least the salient conjunctural combinations are enumerated and given mixture weights). When the internal mixture is too underspecified to assign weights honestly, H₀ is marked **ordinal-only**: it functions as a floor/"is the leading story even beating *something unspecified*?" check and is excluded from the numeric posterior-odds report rather than given a fabricated likelihood.
3. **Nesting and conjunction.** Conjunctural explanations ("fiscal crisis caused elite fragmentation, which let ideology mobilize") are *not* mutually exclusive with their components and must not sit alongside them as if they were. A conjunctural story is admitted only as **its own distinct hypothesis** with the component factors removed from the menu, or it is deferred to the formal model (§7), which represents composition natively. The single-text partition is a set of *mutually-exclusive whole stories*, never a mix of factors and combinations-of-factors.
4. **Granularity.** All hypotheses share a comparable mechanism grain; one richly specified story tested against vague rivals biases the comparison toward the rivals (more ways to be "consistent").
5. **Split/merge discipline.** Merge when exclusivity fails (rule 1); split when a single "hypothesis" bundles separable mechanisms that the evidence can discriminate.

These rules are enforced at the **partition-audit** step, which is frozen before the testing pass. The reference pipeline uses a mandatory deterministic gate over the typed semantic audit, bounded repair, and re-audit; optional human review cannot waive the gate. A gerrymandered menu is the easiest way to game posterior odds; making the partition an accepted, versioned artifact is the defense.

That gate must not be generalized into a definition of process tracing itself.
Mutually exclusive explanations are uncommon in social research, and process
tracers also study individual, interacting, conjunctural, and compatible
mechanisms. Those objects can be compared qualitatively or represented in a
model that encodes their relationship, but they cannot honestly be normalized
as if each were a mutually exclusive share of one closed menu.

### 5.2 Input provenance: exposure changes the claim, not the existence of evidence

Freezing the partition (§5.1) is necessary but not sufficient. Two subtler dependencies must be represented because, in an automated pipeline, the hypotheses *and* the priors are typically produced from the very text later analyzed as evidence. The error is claiming independent confirmation or multiplying dependent information, not learning from a case one has examined.

**Post-selection in hypothesis generation.** If the system reads a tax-heavy narrative, *generates* `H₁ = fiscal-primary` *because* of that content, and then describes the same content as independent confirmation, the claim is inflated: the menu was not exogenous. But exposure is not annihilation. Academic process tracing legitimately uses evidence to discover mechanisms and hypotheses, and an unexpected clue may itself be highly diagnostic. The required correction is to distinguish the inferential claim:

- **Exploratory/theory-building:** use the corpus to discover and appraise candidate mechanisms, while labeling the result exploratory and avoiding a clean confirmatory posterior.
- **Abductive iteration:** record the clue that generated the hypothesis, derive further rival-relative implications, and seek additional evidence within the same case. Same-case evidence can be confirmatory when it is distinct from the generating clue; a new case is not inherently required.
- **Confirmatory/theory-testing:** freeze rivals and observable implications before evaluation, or use a genuine discovery/evaluation source split, and permit numerical updating on the evaluation evidence.

The optimum conditions on the **hypothesis-generation procedure** and represents selection uncertainty. It does not automatically force every item the researcher has seen to `LR = 1`.

**Prior/likelihood double-counting via shared provenance.** Separating priors from likelihoods *formally* (§6.2) does not prevent the **same sources** from informing both. If a researcher sets a high prior on fiscal-primary because the historiography already leans on the *cahiers*, and the pipeline then updates again on the *cahiers*, that evidence is counted twice. The optimum runs a **prior-provenance audit**: record which sources informed the prior, check overlap against the evidence clusters, and for any overlap either (i) exclude that material from the likelihood, (ii) move it wholly into the prior, or (iii) model it explicitly as already-observed. A prior is only "independent of the evidence" if its provenance has been checked to be so.

The governing principle is narrower: **do not represent one observation twice as independent information.** Partition freezing, exposure recording, and prior-provenance auditing make the dependency visible. The reference implementation records direct `generation_evidence_ids`, a typed `PriorSpecification`, and deterministic `EvidenceExclusion` rows. It currently assigns every exposed item an equal likelihood vector and zero relevance. That is a safe confirmatory fallback, but in full-corpus exploratory mode it collapses the update to the prior and creates an epistemological black hole. Such a run may still produce useful mechanism discovery and rival appraisal, but its numerical weights are non-informative by construction. Mode-aware exploratory reporting, explicit already-observed modeling, same-case follow-up evidence, and uncertainty over alternative admissible partitions remain targets rather than implemented capabilities.

---

## 6. The architecture

The objective is to **maximize inferential validity** — auditability, dependence-handling, calibrated sensitivity — relative to the naive baseline of multiplying LLM-elicited likelihoods, with **compute cost treated as unconstrained**. This section specifies the quality-optimal design; wherever a choice trades quality for cost or simplicity, the optimum takes quality and the compromise is deferred to a separate pragmatic design. The components below each serve that objective.

**What "auditability" does and does not mean here.** Three things must not be conflated:

1. **Auditability of process** — logs, schemas, provenance, stage dependencies (can we see *what the system did*?);
2. **Auditability of interpretation** — can a third party trace, contest, and reproduce a *specific analytic claim*?
3. **Validity of interpretation** — are the resulting likelihoods and ranking *substantively defensible*?

This architecture directly buys (1) and most of (2): every likelihood carries externalized reasoning, dependence is on an explicit graph, the auditor logs translation losses, and the reconciler logs its actions. It does **not** by itself buy (3). Validity of interpretation is an *empirical* property that only the validation protocol (§8) can establish; the architecture makes invalid interpretations **visible and contestable**, not impossible. Where this paper uses words like "audit," "coherence," or "robustness," they denote process/interpretation affordances, not demonstrated substantive validity.

### 6.1 Route the source of likelihoods by task

- **Single rich text → narrative-primary.** Likelihoods that drive updating are assessed directly (texture preserved), but every estimate carries externalized reasoning covering *both* the causal and the trace-production rationale. Updating is genuine multi-hypothesis Bayes with researcher-settable priors.
- **Many comparable cases → formal (CausalQueries).** Binarization is appropriate (shared variables across cases), structural dependence-handling pays off, and counterfactual/population estimands are identified. Source of truth for cross-case numbers.

No single analysis's *final answer* is jointly sourced from both the narrative and the formal-cross-case engines — the two **paths** are not mixed on one case. (This is distinct from the *intra*-path audit of §6.3, which deliberately creates a contradiction surface between the narrative estimate and a structural critique of it; that disagreement is the audit signal, by design.)

### 6.2 Likelihood elicitation: bands, comparability, priors ≠ likelihoods

**Bands, not false-precise points.** LLM-elicited continuous values (`0.85` vs `0.80`) imply a precision the elicitation cannot support. Likelihoods are elicited as **bands**, and sensitivity is run over bands:

| Label | Likelihood ratio range |
|---|---|
| Strongly disconfirming | `< 0.2` |
| Moderately disconfirming | `0.2 – 0.5` |
| Weak / uninformative | `0.5 – 2` |
| Moderately confirming | `2 – 5` |
| Strongly confirming | `> 5` |

(Interval-valued continuous likelihoods are an acceptable alternative; the requirement is that uncertainty be represented and propagated, not that values be discrete.)

**Multi-hypothesis, not two-way.** Likelihoods are elicited comparatively across the full hypothesis set, not as pairwise `H` vs `¬H` (which becomes incoherent when "¬H" is a blob of rival hypotheses).

**Likelihood-comparability requirement (new in v2).** Whenever a narrative estimate and a formal-model estimate are to be compared (§6.3), they must:

- condition on the **same hypothesis event**,
- refer to the **same evidence event**, and
- separate uncertainty about *hypothesis truth* (which belongs in the prior over `H`) from uncertainty about *evidence production* (which belongs in the trace-production term).

Without this, disagreement between the two is *definitional, not diagnostic* — see the reworked example below.

**Priors are researcher inputs.** A uniform prior is a defensible *reference* choice only when justified; priors are an explicit input, and sensitivity ranges over them.

#### 6.2.1 Coherent likelihood-vector elicitation and band propagation

**The coherence trap (and why we do not elicit pairwise LRs).** A tempting design elicits a pairwise likelihood-ratio band `LR_m(i,j) = P(E_m|H_i)/P(E_m|H_j)` for each hypothesis pair independently. For three or more hypotheses this is *incoherent*: independently elicited pairwise ratios need not satisfy reciprocity (`LR(i,j) = 1/LR(j,i)`) or transitivity (`LR(1,2)·LR(2,3) = LR(1,3)`). An LLM can easily emit `LR(1,2)=5, LR(2,3)=5, LR(1,3)=2`, which **no single probability model can realize** — the exact pseudo-quantification this paper opposes, merely better-dressed.

**The fix: elicit one likelihood *vector* per evidence cluster, derive ratios from it.** For each (clustered, §6.5) evidence item `m`, the primitive elicited is a vector of **relative log-likelihoods** across all `k` hypotheses, anchored to a reference hypothesis `H_ref`:

```
η_{m,i} = log P(E_m | H_i) − log P(E_m | H_ref)      (η_{m,ref} = 0)
```

Each `η_{m,i}` is given as a **band** (an interval on the log scale; the LR bands of §6.2 are the elicitation UI, but they are read as bands on `η` relative to the reference). Pairwise ratios are then **derived**, never elicited:

```
LR_m(i,j) = exp(η_{m,i} − η_{m,j})
```

so reciprocity and transitivity hold *by construction*. The posterior odds is the standard multi-hypothesis update over the vector:

```
O_ij^post = O_ij^prior · ∏_m exp( η_{m,i} − η_{m,j} )
          = (P(H_i)/P(H_j)) · ∏_m ( P(E_m|H_i) / P(E_m|H_j) )
```

Open-ended bands are bounded by the implementation's floor and cap (`LR_FLOOR = 0.05`, `LR_CAP = 20` → `η ∈ [log 0.05, log 20]` relative to the reference). For a **dependent cluster**, a single joint vector is elicited (§6.5), not a product of member vectors — this is where double-counting is blocked mechanically.

**Coherence is necessary but not semantic validation.** A perfectly coherent
vector can still encode a category mistake. For example, a source may show that
an actor commanded or implemented an operation while both accepted rivals
predict that actor's participation; that trace does not by itself identify the
actor's indispensability, non-substitutability, or primacy. The numerical
estimator therefore cannot certify its own claimed discriminators. Before any
non-equal comparison enters the update, deterministic code must materialize the
exact accepted-corpus quote, source/span identity, rival mechanisms, raw vector,
inference mode, and any available prediction provenance. A separately prompted
semantic reviewer then assigns a basis and accepts or rejects the comparison. It
judges differential expectation conditional on the accepted corpus; it does not
criticize source coverage, import outside facts, or decide historical truth.

The audit is complete rather than sampled: every non-equal pairwise comparison
is reviewed, each judgment is typed, and the result is bound to the exact raw
testing artifact and inference mode. Rejection never overwrites the elicited
matrix. A separate effective artifact preserves exact log-ratios only within
connected components licensed by accepted comparisons and neutralizes unsupported
components. The auditor must be graph-consistent across each complete row; one
focused consistency review is permitted before failure. This gate is stronger
than self-critique, while remaining an auditable judgment rather than a
ground-truth oracle.

**Propagation modes**, in decreasing strength of assumption:

| Mode | Assumption | Output | Use |
|---|---|---|---|
| **Joint Monte Carlo (default)** | the **vector** `η_m = (η_{m,i})_i` is sampled jointly, with elicited correlation among components | a posterior-odds *distribution* → median + central interval, and **rank-stability** = fraction of draws preserving each pairwise order | the standard report |
| **Interval arithmetic** | none beyond the band endpoints | guaranteed posterior-odds **bounds** (worst/best case) | conservative robustness check |
| **Ordinal-only** | bands carry order, not magnitude | a **dominance** relation over hypotheses, no numbers | when even interval endpoints are indefensible |

**Why joint, not independent, sampling — within *and* across clusters.** Drawing each `η_{m,i}` independently within its band is wrong by default: likelihood judgments for *rival* hypotheses are correlated — evidence that weakens both fiscal-primary and ideology-primary relative to elite-primary should move those two together. Independent draws manufacture artificial rank reversals (and, elsewhere, artificial certainty), so the headline rank-stability metric would reflect a *sampling artifact* rather than epistemic uncertainty. The optimum therefore elicits (or audits) a **joint** distribution over the vector — at minimum a correlation structure among components — and samples that.

The same correlation exists **across clusters**, and ignoring it is the more dangerous error. Many clusters share a *common* source of uncertainty — one model family, one source genre, one archive process, or one trace-production assumption (e.g., "royal solicitation strongly over-produced fiscal language" feeds *every* fiscal-grievance cluster at once). If clusters are sampled independently, those shared errors cancel or diversify artificially and the posterior interval looks far tighter than the real epistemic risk. The optimum therefore introduces **shared latent error terms** — common random variables for model family, genre, archive process, and each named trace-production assumption — on which the per-cluster vectors load, so uncertainty moves *jointly* wherever the underlying mistake would be common. Where a correlation (within- or cross-cluster) is itself uncertain, it is stress-tested (sample under independence *and* under strong positive correlation) and any conclusion that flips is flagged. The log-uniform-within-band shape remains a declared stipulation, and the cap/floor grid below still applies.

The headline single-text output is **a posterior-odds interval per hypothesis plus a rank-stability fraction**, never a single "posterior probability."

This headline describes the calibrated quality-optimal target. Pending that
calibration, the reference implementation's headline is an experimental
comparative-support range plus rank stability, with its aggregation assumptions
and calibration status displayed.

**Redundant elicitation: incoherence as a reliability signal.** Deriving ratios from a single vector *guarantees* the final numbers are coherent — but it also throws away a diagnostic. So the optimum **also** elicits a few independent pairwise comparisons for the same item and checks them against the vector. The distinction matters and is worth stating precisely:

- A disagreement between the **estimator and the critic** (§6.3) is an *inter-source* disagreement — the critic raises a structural objection to the estimate — and is *evidence* that the estimate may be wrong, to be surfaced and diagnosed.
- An **incoherence within one source's pairwise judgments** (e.g. it says fiscal is 4× ideology, ideology 0.5× elite, fiscal 5× elite — impossible) is an *intra-judgment inconsistency*. The contradiction carries no truth to recover; you do not "resolve" it by averaging. **But its mere presence is information about reliability:** a model that contradicts itself on an item is reasoning unreliably about that item.

The optimum therefore uses incoherence not as evidence but as a **confidence flag**: where elicited pairwise comparisons cannot be reconciled to the vector, widen that item's band and route it to the auditor; the *final* likelihood still comes only from the coherent vector. This buys both a number that cannot be incoherent and a signal that flags the items most likely to be wrong.

**The thresholds are themselves priors — so test them.** The band edges, the log-uniform-within-band assumption, and especially the floor/cap are stipulations, not neutral facts; a cap of 20 vs. 100 can flip rankings when strong evidence appears. The protocol therefore reports rankings under a grid `LR_CAP ∈ {10, 20, 50, 100}`, `LR_FLOOR ∈ {0.01, 0.05, 0.1}`, and flags any conclusion that is not stable across it. Apparent conservatism that is merely an artifact of a low cap must be visible as such.

### 6.3 The DAG as a *qualitative* auditor (it critiques the likelihood; it does not compute it)

**A graph's topology cannot produce a likelihood magnitude.** A DAG without conditional-probability tables, causal-type priors, and measurement parameters encodes *structure*, not numbers — it can reveal that a pathway is missing (`solicitation → grievance-content`) but it cannot, by itself, say the corrected band is `2–5` rather than `0.5–2`. So in the single-text path the auditor is **not** a second likelihood-generating engine. It is a **qualitative structural critic** whose outputs are categorical and directional:

| Critic output | Meaning |
|---|---|
| `confound` | a trace-production or causal pathway the estimate ignored (with its *direction* of bias) |
| `too-strong` / `too-weak` | the band over- or under-states the evidence, directionally |
| `void` | the local graph is not a faithful abstraction (§ translation contract) → not auditable |
| `confirm` | no structural objection |

**Magnitudes are never read off the graph.** When the critic flags `confound` or `too-strong`, the *number* is produced by the **estimator re-eliciting the likelihood vector** (§6.2.1) now that the missing consideration is on the table — not by the graph computing it. The graph supplies the *reason*; the holistic estimator supplies the *magnitude*. (True likelihood **derivation** from a parameterized graph belongs to the **cross-case path** of §7, where causal-type priors and CPTs exist; optionally, when a single case admits a small, clearly parameterizable local model, the critic may also emit a rough structural likelihood as a *second opinion* — but that is the exception, available only when the parameters are defensible, never the default.)

So the "disagreement" the audit surfaces is between the narrative band and a **structural critique** of it — a reason the band may be wrong — not a clash of two numbers. That is still a genuine, useful contradiction surface; it just isn't a second computation.

Because the estimator, critic, and reconciler may all be instances of the same base model reading the same text, their independence is limited; agreement is **support, not proof**. The audit is therefore framed as **structured second-pass criticism**, and independence is engineered, not assumed:

- different model families where available;
- **blinded roles** — the critic does not see the estimator's number;
- randomized elicitation order; evidence-redaction probes;
- adversarial review across all clusters (in the optimum), performed by independent critic/reconciler roles and, where useful, human experts; rationing review to top-driver/contested items is a *pragmatic compromise*, not part of the north-star;
- retained disagreement logs for reproducibility.

**Three grades of independence — and we mostly buy the weakest.** Independence is not one thing:

Accordingly, the default implementation label should be **separate audit**.
Reserve **independent audit** for a review whose blinding and cross-family or
human independence are explicitly recorded. Likewise, distinguish
**traceability**—reconstructing one exact execution—from **rerun
reproducibility**, which requires measured stability across repeated frozen
runs and remains vulnerable to model, retrieval-index, and tool-version drift.

| Grade | Means | What it rules out | Achieved here? |
|---|---|---|---|
| Procedural | different prompts, blinded roles, randomized order | prompt-leak, anchoring | **yes** |
| Model | different model families | family-specific quirks | sometimes (when a second family is available) |
| Epistemic | different information / differently-trained priors | shared training-data artifacts, shared historiographic stereotypes | **rarely** |

Only **epistemic** independence makes agreement strong evidence. If every model has absorbed the same "fiscal-crisis → French Revolution" trope, blinded agents can agree from a shared cultural prior, not from the evidence. **This is where unconstrained cost actually cashes out into quality.** The single highest-value lever in the optimum is not more passes of one model — it is *diversity of source*: run the estimator and critic (and the cross-case modeler) on **maximally different model families**, trained on different corpora, and where possible give them **different information** (e.g., one works only from primary-source excerpts, another from the full text), plus expert spot-checks that can be human or agentic. Same-model agreement is treated as **near-worthless** (it removes procedural error only); cross-family, cross-information agreement is what counts. Because compute is not a constraint here, the optimum spends it on independence — diverse models, source partitions, critic roles, and validation probes — rather than on repetition.

**Faithful-abstraction (translation) contract.** Before any number is compared, the auditor must certify that its local graph is a *faithful abstraction* of the narrative object — otherwise the audit silently changes the claim being audited. The auditor logs, for each translation:

| Narrative object | DAG representation | Logged loss check |
|---|---|---|
| mechanism | nodes + edges | which mechanism steps were dropped? |
| evidence proposition | observation node | what semantic detail was compressed? |
| trace process | measurement / survival nodes | what source-selection assumptions were *added*? |
| hypothesis | graph query | did the claim change in translation? |

If the translation loss is material (e.g., the query no longer expresses the same hypothesis), the comparison is **void** and reported as "not auditable at this granularity," not as agreement or disagreement.

**Audit outcomes must propagate into the posterior, not just the log.** A void or qualitative-only audit, and an irreducible estimator/critic disagreement (§6.4), each carries an epistemic consequence that the *final* likelihood must reflect — otherwise a failed audit disappears into a log while the number still looks fully audited. The propagation rule:

| Audit outcome | Effect on the item's final likelihood vector |
|---|---|
| Confirmed (critic raises no objection) | use the (possibly reconciler-adjusted) vector as-is |
| Reconciled (diagnosis applied) | use the corrected vector; log the diagnosis |
| Irreducible disagreement | **widen** the band to span both estimates; rank-stability then reflects the unresolved uncertainty |
| Void (translation not faithful) | mark the item **qualitative-only** — excluded from numeric updating, surfaced in the narrative |

So the headline posterior interval always encodes the *evidential status* of each item; non-auditability widens or removes, it never silently passes through as precision.

**The certification must be adversarial, not self-issued.** If the same agent builds the graph and certifies its own faithfulness, the contract is a rubber stamp. So the graph-builder produces the abstraction, and a **separate critic** (different role, ideally different model family) enumerates the four loss types above and rates each *material* or *immaterial*; only then does the reconciler rule the comparison valid, void, or qualitative-only. Self-certification is not permitted.

> **Comparability illustration.** Suppose a *parameterized structural second-opinion* is available (the optional case of §6.3). The estimator, conditioning on `F=1` (fiscal crisis occurred and is the driver), reads "grievances would be fiscal → **strongly confirming**." If the structural model instead *marginalizes over* `P(F=1)`, it returns a weaker number. **Naively comparing the two looks like disagreement — but it is *definitional*, not diagnostic:** they condition on different propositions. The comparability requirement (condition both on `F=1`; keep `P(F=1)` uncertainty in the prior, not the likelihood) makes the spurious gap vanish. The *genuine* objection the critic should raise is qualitative and structural: fiscal grievances may be over-represented in the *cahiers* because they were administratively solicited — a `confound` flag whose direction is "inflates `H₁`," prompting the estimator to **re-elicit** a lower band. That trace-production correction, not a prior on `F`, is the documented adjustment.

### 6.4 The reconciler is a protocol, not a discretion

The reconciler's power is constrained to a fixed action space, so it cannot launder arbitrary judgment into a number:

| Diagnosis | Permitted action |
|---|---|
| Missing mechanism/node in graph | Revise graph; recompute the formal likelihood |
| Unsupported narrative link | Lower the likelihood **band**; cite the missing evidence |
| Evidence dependence | Cluster the evidence; recompute a **joint** likelihood (§6.5) |
| Trace-production mismatch | Adjust the **trace-production** term explicitly; leave the causal term |
| Prior mismatch | Separate prior from likelihood; **adjust the prior, never the likelihood** |
| Irreducible disagreement | Preserve an interval / model-averaged uncertainty; do not collapse |

The reconciler emits an adjusted **band** plus the named diagnosis and action; "split the difference" is not in its action space.

### 6.5 Dependence handling via an evidence graph

The naive engine's characteristic error is multiplying likelihoods of dependent evidence (five reports of one fact counted as five). Dependence has distinct types requiring distinct treatment:

The product rule used by a valid joint model is conditional:

```text
P(E₁, …, Eₘ | H) = ∏ₘ P(Eₘ | E₁, …, Eₘ₋₁, H)
```

A product of marginal item judgments assumes conditional independence. The
reference implementation's scalar claim → event → source → author pooling is a
transparent approximation that reduces obvious duplicate lineage; it is not
mathematically equivalent to the general factorization, and dependence may
differ by hypothesis. The optimum therefore requires hypothesis-specific
ancestry, joint cluster judgments where necessary, and leave-one-cluster-out
sensitivity.

| Dependence type | Example | Treatment |
|---|---|---|
| Common source | Five articles cite one speech | Collapse / downweight |
| Common cause | Many grievances from one fiscal shock | Model as mediated evidence |
| Sequential | One event leaves a later trace | Temporal ordering |
| Selection / survival | Only certain documents survive | Trace-production / missingness model |
| Interpretive | One extractor produces overlapping claims | Audit the extraction stage |

Naming the types is not enough; the hard part is *deciding when two items are dependent and how much to downweight*. That requires an **evidence graph** distinct from the causal event graph.

**Schema.** Node types: `Event`, `Institution`, `ArchiveProcess`, `Source`, `Document`, `Extractor`, `Claim`, `ExtractedProposition`. Edge types:

```
Event        → Claim                  (the event gives rise to a claim)
Institution  → Source                 (who produced the source)
ArchiveProcess → Document             (survival / preservation)
Source       → Document → Claim       (a document carries claims)
Extractor    → ExtractedProposition   (the pipeline's reading)
Claim        → ExtractedProposition   (what the proposition is about)
```

**Operational dependence rule — shared ancestry is necessary, not sufficient.** Naively "share an ancestor → collapse" over-collapses: a newspaper transcript, a participant's diary, and a police report of the *same speech* share the originating event yet remain largely *conditionally independent* observation channels and should not be merged into one. The test is **conditional dependence given the hypothesis** — does proposition B still carry new information once we condition on A and on `H`? — and the action depends on *why* they are similar:

| Shared ancestor | Conditional dependence | Treatment |
|---|---|---|
| Same `Document` / `Source` lineage (copies, wire, transcript) | near-total | **collapse** to one joint vector (§6.2.1) |
| Same originating `Event`, **independent channels** | partial | **partial pooling**, not collapse — elicit one *joint* likelihood vector for the set that interpolates between "independent" (member vectors add) and "fully redundant" (one vector). The degree of redundancy is **per-hypothesis**, not a single scalar: two reports can be near-duplicates under `H₁` yet near-independent under `H₂` (see note) |
| Same `Extractor` artifact (overlapping spans) | spurious | **audit the extraction stage**; not historical evidence at all |
| Same genre / `Institution` template (solicited, formulaic) | systematic | **trace-production discount** (§4), applied to each item |

Only the first row fully collapses; the rest are handled without discarding genuine independent information.

**Why dependence is a vector, not a scalar.** It is tempting to model partial dependence as one discount `0 < ρ < 1` on a cluster's combined log-likelihood. That is wrong in general: redundancy is *hypothesis-specific*. Two grievance reports may be near-duplicates under "fiscal-primary" (both are the same solicited fiscal complaint) yet carry near-independent information under "elite-primary" (each names different actors). A single scalar cannot represent `ρ_{H₁} ≠ ρ_{H₂}`, so it over- or under-counts depending on the hypothesis. The optimum therefore represents partial dependence as a **per-hypothesis joint likelihood vector** for the set — equivalently a redundancy vector `(ρ_i)` rather than a scalar — and the reconciler elicits/audits it as such. Dependence decisions and the per-hypothesis redundancy are logged for audit.

**Worked duplicate example.** A reported ministerial speech generates: (a) five newspaper articles, three of which copy the same wire report and two of which rely on the same official transcript; (b) a memoir recalling the speech 30 years later; (c) a police report on public reaction. The evidence graph yields:

- the three wire-copying articles + two transcript-based articles share the parent `Document = official transcript/wire` → **one cluster**, one joint band (≈ the band of a single independent report, not five);
- the memoir has a distinct path (`Event → Claim`, decades later, high distortion) → **separate** item, with a trace-production discount for recall decay;
- the police report observes *reaction*, not the speech content → a **different `Claim`** → independent item.

Result: five "sources" collapse to **three** evidentially-distinct contributions, and the speech is not counted five times. Clustering decisions are logged for audit.

### 6.6 Missingness model (absence of evidence)

Hoop tests turn on expected-but-absent evidence, which is dangerous to automate because "not in the supplied text" ≠ "did not occur." The architecture distinguishes four states:

| State | Meaning |
|---|---|
| Absent from world | the event/trace did not exist |
| Absent from source | the source omits it |
| Absent from extraction | the pipeline failed to detect it |
| Absent from query | the pipeline never looked |

**The datum is source-silence, not world-absence.** A common error is to demand proof that the event *did not occur* before an absence can disconfirm. That is wrong in Bayesian terms: what we actually observe is that *the source is silent*, and the correct likelihood is `P(source omits E | H)` — a source's silence can disconfirm `H` without anyone first establishing world-absence. The omission likelihood must factor through the **two-sided** trace-production model of §4 (a fact can be present-and-omitted, *or* absent-yet-asserted), so it has **both** a fact-true and a fact-false branch:

```
P(omit E | H) = P(F | H) · P(omit E | F true,  H)      (occurred but not recorded/surfaced)
              + P(¬F | H) · P(omit E | F false, H)      (did not occur, and was not falsely asserted either)
```

The second term is *not* simply `P(¬F | H)`: even when the fact is false, a false claim is sometimes produced (the §4 false-positive channel), so `P(omit E | F false) < 1`. `H` is disconfirmed when it predicts the source *would* carry E had it occurred — i.e. when **observability** `P(source carries E | F true)` is high, so the first term's omission probability is small and the silence is informative — *and* when false assertion is unlikely, so silence is not merely the absence of propaganda. Disconfirmation is graduated by that observability:

| Observability if true | Treatment of the silence |
|---|---|
| low | qualitative note only (no update) |
| moderate | weak disconfirmation |
| high | quantitative hoop-test penalty |
| near-certain | strong disconfirmation |

The four-state distinction governs *eligibility*: **"absent from source" is the legitimate datum** (with observability supplying its weight); "absent from extraction" and "absent from query" are pipeline failures and must be excluded; and one must never *launder* source-silence into the stronger claim "absent from world" — the inference stays a statement about the record, weighted by observability. (The reference implementation currently takes the most conservative stance — its absence pass is qualitative-only and does not feed the Bayesian update, §9 — i.e. all observability treated as "low"; graduating it per the table above is a defined next step.)

### 6.7 Audit coverage (the optimum audits everything)

Because cost is unconstrained here, the quality-optimal policy is simple: **audit every evidence cluster** with the full triangulation (estimator + critic + reconciler), iterated until the **audit *state*** stabilizes. Convergence here means a settled *state* — `confirmed`, `corrected`, `void`, `qualitative-only`, or `irreducibly-widened` — **not** numerical agreement of estimates. Forcing numerical convergence would destroy the irreducible-disagreement signal that §6.3–§6.4 deliberately preserve (a genuine clash resolves to a *wider band*, and that is a terminal, converged state). There is no quality reason to skip any item; selective auditing can only lose information.

This is deliberately *not* a gating scheme. (Selective triggering — auditing only high-`|log(LR)|` items, or only high-volume/repeated-motif clusters, or only reconciler-flagged items — is a **cost compromise**, and as such belongs to the separate pragmatic design, not to this optimum. It is noted here only to mark the boundary: when cost must be bounded, those are the highest-value clusters to audit first; the optimum simply audits all.)

### 6.8 A complete worked run (illustrative)

This miniature run exercises every component. Numbers are illustrative, chosen to show the *mechanics and the honest conclusion*, not to settle the historiography.

**Step 1 — Partition (§5.1).** Mutually-exclusive whole stories plus a residual:

- `H₁` fiscal crisis was the primary driver
- `H₂` ideological radicalization was the primary driver
- `H₃` elite fragmentation was the primary driver
- `H₀` residual: none of these / a genuinely conjunctural combination

The exclusivity self-check passes (each is a distinct *primary* driver); the conjunctural story "fiscal → elite fragmentation → ideological mobilization" is **not** added alongside `H₁₋₃` — it is absorbed into `H₀` (or deferred to the formal model), per rule 3.

**Step 2 — Priors (researcher-set, justified).** Longstanding debate, no consensus → spread, with real mass on the residual: `P(H₁)=0.30, P(H₂)=0.25, P(H₃)=0.25, H₀=0.20`.

**Step 3 — Evidence and the evidence graph (§6.5).**

- `E₁` *cahiers de doléances* dominated by fiscal grievances
- `E₂` regional administrative grievance summaries, also fiscal-dominated — **but produced by the same 1788–89 royal solicitation** as `E₁`
- `E₃` surviving provincial elite correspondence showing coordination breakdown

Graph: `E₁, E₂` share parent `ArchiveProcess/Institution = royal solicitation of grievances` → **cluster C = {E₁, E₂}**, one joint band. `E₃` is independent.

**Step 4 — Likelihood vectors, with trace-production adjustment (§4, §6.2.1).** Each row is the item's **relative-likelihood vector**, expressed against a fixed reference hypothesis whose entry is exactly neutral (`η = 0`, i.e. `1`); pairwise LRs are *derived* from the vector. We take **`H₂` as the reference** for both items. Naively, cluster C reads *strongly confirming* for `H₁`; the trace-production model intervenes (grievances were *solicited through fiscal-administrative channels*, so fiscal content is over-represented), discounting C's `H₁` entry to **2–5×** the reference. C contributes **one** vector, not `(>5)×(>5)`.

| Item | `H₁` (rel. to ref) | `H₂` (reference) | `H₃` (rel. to ref) |
|---|---|---|---|
| Cluster C (fiscal grievances, solicited) | `2–5` | `1` (ref) | `0.5–2` |
| `E₃` (elite correspondence) | `0.5–2` | `1` (ref) | `2–5` |

(Because every cell is relative to the same reference, the derived `LR(H₁,H₃) = LR(H₁,H₂)/LR(H₃,H₂)` is automatically consistent — the incoherence trap of §6.2.1 cannot occur.)

**Step 5 — Reconciler log (§6.4).**

```
audit C:
  estimator vector (ref H2): H1 STRONGLY confirming (>5)
  critic (qualitative): flags pathway `solicitation -> grievance-content`
         output = `confound`, direction = inflates H1   (no number computed)
  reconciler: diagnosis = trace-production confound (not a prior issue)
         action  = re-elicit C's vector accounting for solicitation
  estimator (re-elicited): H1 now MODERATELY confirming (2-5 rel. to ref)
  critic: E1,E2 share parent `royal solicitation` -> dependence
         action  = treat {E1,E2} as ONE joint vector (no product)
  translation check: query "primary driver = fiscal" preserved -> audit valid
```

Note the division of labor (§6.3): the critic supplies the *reason* (`confound`, direction); the **estimator re-elicits the magnitude**. No band is read off the graph.

*(Under the optimum every cluster is audited (§6.7); the log above shows only cluster C for brevity — `E₃` is audited identically.)*

**Step 6 — Posterior (joint Monte Carlo over the vectors; §6.2.1).** We did **not** enumerate `H₀`'s residual subtypes, so per §5.1 we take the **ordinal-only fallback**: `H₀` keeps its prior reserve mass (0.20) but is **excluded from the numeric posterior**, which is reported *conditional on* `{H₁, H₂, H₃}`. (The full optimum would instead give `H₀` a mixture likelihood and include it; we take the honest fallback because we specified no mixture.) Updating the conditional priors by C and `E₃`:

| Hypothesis | Posterior (conditional on `{H₁,H₂,H₃}`) |
|---|---|
| `H₁` fiscal | ~0.40 – 0.56 |
| `H₃` elite | ~0.33 – 0.49 |
| `H₂` ideology | ~0.09 – 0.18 |

`H₀` (reserve mass 0.20) is **unassessed by the numeric posterior**: since we specified neither a mixture likelihood nor an ordinal dominance relation for it, we can make *no* comparison between the leaders and `H₀`. The only supported statement is that the residual is **not ruled out** — *not* the stronger (and here unsupported) claim that the leaders fail to beat it. The table is a posterior over `{H₁,H₂,H₃}` only, not over the full exhaustive partition.

**Rank-stability:** `H₁ > H₂` holds in ~96% of joint draws; `H₁ > H₃` in only ~57% — and because the vector is sampled *jointly* (§6.2.1), that 57% reflects genuine epistemic closeness, not an independent-sampling artifact.

**Step 7 — Sensitivity / conclusion.** Varying cluster C across its full plausible band (weak ↔ strongly-confirming) and the priors over their stated ranges: the conclusion **"`H₂` (ideology-primary) is disfavored"** is robust; the ordering **`H₁` vs `H₃`** is *not* — they are not distinguishable from this evidence. The honest report is therefore: *"the evidence favors a fiscal or elite-fragmentation primary driver over an ideology-primary one, but does not discriminate between fiscal and elite; residual mass remains for a conjunctural account."* Note what the trace-production step bought: without it, the un-discounted, un-clustered fiscal grievances would have produced a spuriously decisive `H₁`.

---

## 7. Identifiability and comparability boundaries

**Single-case identifiability.** A quantified counterfactual or population effect from a single case is, informationally, the slope of a line from one point: the data does not contain it. A formal DAG *can* run on a single case (Humphreys & Jacobs' original within-case use), yielding coherent updating and dependence-handling, but its single-case counterfactuals are **prior-dominated**. Identified counterfactual/population quantities require **many cases with variation**. This is an information limit, not a method preference, and it is why §5 forbids the single-text path from claiming them.

**Cross-case comparability.** The formal path is legitimate only when cases are genuinely comparable. Binarizing "fiscal crisis" across Bourbon France, late-Qing China, and Weimar Germany as a common `F=1` can manufacture false comparability and reproduce the very pseudo-quantification this paper criticizes. Cross-case eligibility therefore requires: common variable definitions; comparable measurement/trace-production regimes; sufficient variation in treatment and outcome; a defensible case-selection rule; an explicit missing-data model; and sensitivity to alternative codings. (The reference implementation already exhibits this failure mode when running uniformly "successful" cases against a fixed model, which collapses to all-`1`s and leaves nothing to estimate — a documented limitation, §9.)

---

## 8. Validation: how we would know it works

The architecture's central empirical claim is that **the local causal-graph audit improves coherence and dependence-handling over a narrative-only baseline**. That is testable, and the paper commits to testing it. A minimal protocol:

| Design | What it tests |
|---|---|
| **Auditor ablation** (headline) | Does the DAG audit improve results vs. narrative-only? |
| Synthetic cases with known structure | Does the system recover known dependencies and rankings? |
| Calibration on band assignments | Do likelihood bands behave sensibly across many items? |
| Paraphrase robustness | Do conclusions survive rewording of the source? |
| Source-contamination test | Are repeated/copied reports correctly *not* double-counted? |
| Missing-evidence test | Is absence handled cautiously (no over-disconfirmation)? |
| Expert agreement (with caution) | Agreement with expert process tracers or expert-agent panels, noting that neither human nor model agreement is ground truth |

The objective in §6 (auditability, dependence-handling, calibrated sensitivity — cost unconstrained) is what these designs operationalize. Calibration against *truth* is hard for unique historical events; the protocol therefore leans on synthetic recovery, ablation, and internal-coherence tests, with expert agreement as a secondary, bias-aware check.

Validation therefore has two strata. Synthetic and semi-synthetic cases expose
a known data-generating process and permit objective tests of magnitude
calibration, rank recovery, duplication, dependence, trace production, and
missingness. Real historical cases use blinded expert adjudication to test
defensibility, contextual adequacy, error discovery, agreement, and useful
disagreement—not an imaginary gold-standard historical posterior. Paci (2026)
is the required component baseline: its finding of substantial expert distance,
predominantly upward evidence-weighting, and changed posterior rankings despite
coherent/run-stable outputs makes automated likelihood estimation experimental
until a preregistered held-out benchmark passes.

The reference implementation has now attempted, but has not completed, a valid
known-DGP decision. Its first full run produced a provisional stop readout, but
a fresh verifier rejected decision authority: the trace contained 1,102 actual
logical calls against the preregistered limit of 900, and the implemented
duplicate-overcounting metric used a detection constant rather than its frozen
support-shift estimand. Reproducibility of an invalid execution is not validity;
the provisional scores therefore remain diagnostic engineering evidence only.
They do not license either continued numerical use or default suppression.

A pre-exposure repair regenerates the 132 packets and all 96 held-out cases,
computes duplicate overcounting from actual centred log-support shifts, enforces
the call limit against observed repair and consistency calls, and requires a
hash-bound aggregate execution receipt before latent answers unlock. It retains
all 14 thresholds and the balanced 24-case three-run reproducibility sample.
No repaired-run model call has occurred, so the numerical layer remains
experimental under the same public claim ceiling.

The historical stratum freezes a maximum-variation frame of twelve
existing source-auditable cases across ten topics and ten outcome types, with
four non-English review pools. It requires three qualified blinded reviewers
per case, retained disagreement before separate adjudication, candidate-universe
custody, and explicit contamination, dependence-cluster, split/merge,
selection, and rerun probes. That frame is deliberately *not* called an
untouched historical holdout: it is drawn from cases already used during
workbench development, so it tests adversarial transfer and expert
contestability. Exposure remains blocked until the known-DGP decision receives
independent continue signoff, the exact current route and prompts are bound,
the reviewer roster/consent/compensation records are complete, and control
packets are hash-frozen. Each candidate case must also pass a hash-bound packet
eligibility audit; missing context, source-criticism, candidate-universe, or
ancestry lineage cannot be invented merely to fill the review template. The
first structural custody audit found zero of twelve candidates eligible: all
twelve lack the complete source-criticism record, explicit
admitted/rejected/nondiagnostic candidate universe, and ancestry graph plus
clusters required by the review contract. This is a packet-construction
failure, not evidence that the underlying historical analyses are false or
useless. Future versions must retain those surfaces at acquisition and
extraction time; a later reviewer-facing packet may not manufacture them from
the final report.
The reference implementation now enforces that boundary with a strict blinded-
packet schema: the entire candidate universe is hash-bound; source criticism
covers every candidate source; admitted evidence is identical to admitted
candidates; ancestry includes rejected and nondiagnostic candidates rather
than only favorable evidence; admitted evidence is partitioned exactly once
into dependence clusters; and provider, model, system judgment, and prior
reviewer fields are forbidden during first-pass review. Synthetic positive and
corruption controls establish fail-closed contract behavior, not historical
packet adequacy or empirical validity.

The implementation consequence is a two-step selection record rather than one
unbounded prompt. Deterministic catalogs are screened in complete bounded
chunks as eligible, rejected, or nondiagnostic; every candidate remains in the
artifact. Only eligible anchors enter the synthesis-sized trace call, where
each receives a final admitted or nondiagnostic disposition. Admission must
equal actual use across evidence appraisals, stages, and edges. Each admitted
anchor also retains one compact exact quotation (at most 600 characters)
inside a larger contextual passage. If screening or trace transport exceeds a
frozen bound, execution stops for a preregistered redesign; it may not silently
rank or drop candidates to fit a context window. This architecture is
implemented and structurally tested, but its fresh historical execution and
semantic validity remain future empirical gates.

The deterministic handoff into expert review is also implemented. A paired
build specification binds the accepted design and each case's exact source
packet, screening artifact, and final trace by file hash. It must additionally
supply the frozen search/inclusion/stopping protocol and a semantic dependence
partition of all admitted anchors; code validates that partition but does not
invent it from source identity. Materialization creates full source criticism,
exact admitted evidence with contextual windows, complete candidate custody,
and candidate-to-span-to-source-to-author ancestry, then seals every packet
field in a verified receipt. Provider/model/prompt and earlier-review metadata
are not accepted by this interface. Provider-free replay proves this handoff,
not the quality of the still-unexecuted semantic judgments or expert review.

Dependence partitioning is not delegated to a source-ID rule. A dedicated
post-trace semantic pass sees only admitted anchors, retained source criticism,
ancestry inputs, and the frozen rivals. It must cover every admitted anchor
exactly once, state possible dependence under every rival, and default to joint
review when independence is not established. Deterministic validation rejects
missing anchors, extra anchors, duplicated membership, or incomplete rival
coverage before the partition reaches the review packet. This is a more honest
flat-cluster approximation; the packet does not yet encode a distinct joint
likelihood or cluster topology for each rival, which remains a future version
rather than an implemented claim.

The same bounded-transport rule applies upstream to source criticism. A first
complete execution-plan compiler enumerated 31 semantic tasks over the six
retained source needs, but authentic preflight found whole-need source-
assessment prompts as large as 579,465 characters. That candidate plan is
rejected: later bounded rival screening cannot repair an earlier monolithic
source judgment. The next implementation must chunk anchor-level source review
and separately reconcile one complete source judgment and need-level finding,
with exact coverage and consistency checks. Until that redesign is frozen, the
31-call estimate and `$1.00` ceiling are diagnostic measurements, not an
authorized or executable historical protocol.

The replacement uses two levels. First, 20 bounded calls disposition all 381
anchors for substantive relevance to their frozen source need and record
source-specific contextual observations; they may not select for support of a
later rival. Second, one reconciliation per need receives complete chunk
custody and only the anchors marked for assessment, then produces the existing
complete source-criticism and bounded-need contract. Deterministic validation
forbids promotion of uncertain or non-relevant anchors and still requires all
acquired sources. Authentic provider-free prompts remain below 110,000
characters for chunks and 90,000 for fixture reconciliations. The resulting
execution DAG has 51 semantic tasks. Live retention that overflows
reconciliation must stop for redesign rather than drop material.

The reference executor implements every stage adapter and has completed a
provider-free 51-task execution plus exact checkpoint resume. Fresh trace
prompts avoid duplicating admitted text already present in the screened
candidate universe. The terminal audit receives each selected exact quote in a
bounded contextual window, with the immutable full-anchor hash retained for
custody, rather than retransmitting every full admitted passage. These are
transport and auditability properties, not evidence that the model's semantic
judgments are valid; no authentic rebuild dispatch has yet been authorized.

The 51-task ceiling is now costed from the installed shared-runtime pricing
contract, not a public marketing table. A deliberately pessimistic bound
counts one input token per rendered character for every exact or adaptive
prompt ceiling, reserves the full structured-output allowance for every task,
and adds a 1.75 contingency. At `$0.20/M` input and `$1.20/M` output, the base
bound is `$1.9648604`, the covered bound is `$3.4385057`, and the frozen
aggregate admission cap is `$3.50`. Pricing drift or plan drift fails before
dispatch. The cap limits exposure; it does not itself authorize it.

### 8.1 Scoring rules and a comparable baseline

A test menu is not a validation design without metrics, a baseline, and thresholds.

| Quantity | Scoring rule |
|---|---|
| Rank accuracy (which hypothesis the evidence favors) | Kendall's τ / top-1 accuracy vs. ground-truth ordering on synthetic cases |
| Probabilistic calibration | log score and Brier score on band-implied posteriors |
| Dependence detection | precision/recall of the evidence-graph clustering vs. injected duplicates |
| Duplicate overcounting | ratio of posterior shift from a planted copied report to that from an independent one (target ≈ 1) |
| Absence handling | false-disconfirmation rate on planted observability-low absences (target ≈ 0) |
| Cost (recorded, not optimized) | model calls, tokens, wall-time, expert-review minutes — measured to inform the *later* pragmatic design, **not** a quality criterion here |

**Baseline.** "Narrative-only" must be the **operationally identical pipeline with the audit and evidence-graph clustering removed** — same extraction, same priors, same bands — so the ablation isolates the audit's contribution and nothing else.

**Benchmark construction caution.** Synthetic cases generated from the same assumptions the model uses are too easy and inflate results; generators must be **held-out / adversarial** (different causal structures, planted dependence and survival bias). Expert-coded historical cases supply external validity but **expert agreement is not ground truth** — inter-annotator variation is measured and reported, not assumed away.

### 8.2 Falsification thresholds (provisional)

The architecture must be able to fail, and "fail" must be numeric now, not deferred to future authors. Provisional thresholds (debatable, but binding once preregistered):

> The auditor **passes** only if, relative to the narrative-only baseline, it (i) improves dependence-detection **F1 by ≥ 0.15**; (ii) brings the duplicate-overcounting ratio **within [0.8, 1.25]** of 1.0; and (iii) holds posterior-rank accuracy **no worse than baseline by more than 0.05** on synthetic cases. Failing any of (i)–(iii) **falsifies** the central claim that the audit improves inference. Cost is **recorded but is not a pass/fail criterion** in this quality-optimal framing; the cost-vs-quality tradeoff (e.g. whether the audit is worth its expense, and whether to gate it) is decided later, in the pragmatic design.

### 8.3 Against "ritualized Bayesianism"

Bands, graphs, reconciliation tables, and robustness ranges can become an elaborate ritual that still launders opaque judgment. The antidote is not more architecture; it is **proper scoring** (calibration + discrimination measured against held-out outcomes) and **protocol preregistration**: the hypothesis partition (§5.1), priors, band scheme, audit-coverage rule (all clusters, §6.7), and scoring rules are frozen *before* the testing pass (the `--review` checkpoint is the freeze point). Architecture without scoring is decoration; the validation protocol is what makes the architecture answerable.

---

## 9. Scope boundaries and companion work

To keep this a methodology paper rather than a research program, two areas are **scoped out** of the core and named as companion work:

- **Upstream extraction validity.** This paper begins after evidence and candidate hypotheses are extracted, yet automated process tracing often fails earlier — segmentation, event extraction, coreference, chronology, and source characterization. Bayes' rule cannot rescue a bad evidence representation. The reference pipeline now gates candidate-hypothesis partition quality, but extraction validity and coverage still need companion validation beyond that gate.
- **Validation execution and expert adjudication.** The known-DGP generator,
  execution harness, terminal metric readout, and historical case-frame/review
  contract now exist. The paid calibration/held-out run, reviewer recruitment
  and compensation, control-packet freeze, blinded historical adjudication, and
  independent decision signoffs remain a separate empirical effort.

**Relationship to the reference implementation (implementation status).** This is a planning/architecture document, not a results paper: it describes a *target* architecture, and the companion pipeline realizes some of it today. To avoid letting a named stage stand in for a demonstrated capability, the table below states honest status — **Implemented** (in the codebase, exercised by tests), **Partial** (present but not in the form the methodology specifies), or **Planned** (designed here, not built). It claims *engineering/architectural* status only; substantive analytic validity is the separate, not-yet-executed question of §8.

| Capability (§) | Status | Where / form today | Gap to methodology target |
|---|---|---|---|
| Bayesian likelihood updating (§3) | **Partial** | `pt/bayesian.py`, log-space comparative support update | full elicited bands, trace-production model, and benchmark validation still absent |
| Hypothesis partition gate (§5.1) | **Implemented / Partial** | typed semantic audit, deterministic complete-pair gate, bounded repair/re-audit, fail-before-Pass-3 behavior | the mutually exclusive partition is appropriate for normalized confirmatory comparison but is currently imposed on exploratory mechanism-building; rival-relationship typing and uncertainty over multiple admissible partitions are absent |
| Selection/prior provenance (§5.2) | **Partial** | `generation_evidence_ids`, typed `PriorSpecification`, deterministic visible neutral exclusions, cached-artifact integrity checks | full-corpus neutralization makes exploratory numerical updates non-informative; mode-aware exploratory reporting, source-level selection uncertainty, same-case follow-up tests, and explicit already-observed modeling remain absent |
| Van Evera diagnostic classification (§3.2) | **Implemented** | per-cell `diagnostic_type` in `EvidenceLikelihood` | `prediction_classifications` not yet repopulated as a separate prediction-level table |
| Mechanical robustness signal (§6) | **Implemented** | `pt/bayesian._compute_robustness` | — |
| Sensitivity over likelihoods (§6.5) | **Partial** | `pt/bayesian._run_sensitivity` perturbs top drivers | no cap/floor grid or full band propagation |
| Sensitivity over priors (§6.2) | **Implemented** | `PriorSensitivity` in `pt/bayesian.py` | no full prior-distribution propagation |
| Researcher-settable priors (§5, §6.2) | **Implemented / Partial** | CLI typed `PriorSpecification` with weights, rationale, corpus evidence IDs, and external refs | base-rate elicitation/validation workflow not built |
| Likelihood bands + propagation (§6.2.1) | **Planned** | continuous point LRs plus sensitivity ranges, capped/relevance-discounted | elicited bands and log-uniform MC propagation |
| Multi-hypothesis comparative likelihoods (§6.2) | **Implemented** | `pt/pass_test.py` elicits one vector across all hypotheses per evidence item | full band semantics remain planned |
| Independent realized-discriminator gate (§6.2.1) | **Implemented / Partial** | `pt/pass_discriminator_audit.py` deterministically enumerates every non-equal comparison, supplies exact quote/rival/mode context to a separate structured reviewer, records semantic basis, and binds immutable raw plus separately projected effective testing hashes | cross-model diversity is configurable rather than guaranteed; one frozen case is calibrated, while fresh integrated multi-case validation remains pending |
| Estimand discipline & residual `H₀` (§5, §5.1) | **Partial** | `include_residual=True` in pipeline; output labels support not truth probability | residual is flat/uninformative, not a modeled mixture over residual subtypes |
| Externalized causal-**and-trace** reasoning (§4) | **Partial** | per-evaluation `justification` text | trace-production reasoning not separated from causal |
| Trace-production model (§4) | **Planned** | — | not represented |
| Evidence graph + dependence clustering (§6.5) | **Partial** | LLM-supplied clusters with required typed lineage and scalar partial pooling | no per-hypothesis redundancy, source-lineage graph, or joint cluster bands |
| Triangulation auditor + translation contract (§6.3) | **Partial** | structural critic can trigger estimator re-elicitation; optional distinct critic model | independent translation-loss contract, reconciler, and representative ablation remain incomplete |
| Reconciler protocol (§6.4) | **Planned** | — | constrained action table |
| Audit coverage = all clusters (§6.7) | **Planned** | `top_drivers`, evidence triage, and report audit exist | optimum audits every evidence cluster with an independent critic |
| Missingness model w/ observability bands (§6.6) | **Partial** | qualitative-only absence pass (`pass_absence`), excluded from updating | observability grading |
| Cross-case formal estimation (§7) | **Implemented** | `pt.multi` + `cq_bridge` → CausalQueries | — |
| Cross-case eligibility criteria (§7) | **Planned** | documented all-`1`s failure mode | enforced comparability checks |
| Validation protocol / auditor ablation (§8) | **Partial** | preregistered 132-case known-DGP suite; first full run independently rejected for call-custody and metric-contract failures; repaired fresh 376-task matrix and execution receipt frozen before exposure; twelve-case historical frame and blinded-review contract frozen | valid repaired execution and sign-off, reviewer roster and control packets, and historical adjudication remain unexecuted |

The Implemented rows establish **software integrity and the scaffolding**; they do **not** establish analytic validity, which §8 exists to earn. The Planned/Partial rows are intended for **staged adoption**; engineering sequencing is deliberately left to a separate implementation note.

### 9.1 Conservatism audit of the reference implementation

Several current controls are stricter than ordinary academic process tracing.
They should be retained as visible safeguards while being narrowed to the
inferential mode and failure they actually protect:

| Current control | Valid concern | Where it overreaches | Target correction |
|---|---|---|---|
| Neutralize every formulation-visible item | Do not call discovery evidence independent confirmation | A full-corpus exploratory run cannot learn anything numerically | Exploratory mechanism/rival appraisal without confirmatory percentages; freeze hypotheses and use distinct follow-up evidence for later updating |
| Exclude every absence finding from Bayes | Do not equate missing text with a missing event | Highly observable source silence can be a legitimate failed hoop test | Model source observability and false-positive trace production; update only eligible silence |
| Require a predeclared direct opposed-prediction link for every `>=2x` split | Prevent shared compatibility from masquerading as discrimination | Diagnostic inductive clues and trace-production expectations can be legitimate even when not predeclared | Audit rival-relative likelihood reasoning and discovery provenance; make predeclaration a confirmatory-strength advantage, not universal eligibility |
| Require mutually exclusive whole stories | Needed for normalized posterior shares | Academic rivals and mechanisms are often compatible, conjunctural, or sequential | Type rival relationships; reserve simplex normalization for mutually exclusive partitions |
| Force every item with relevance below `0.4` to neutral | Prevent weakly related material from accumulating | A discontinuous floor erases rather than discounts evidence, and `0.4` has no universal methodological status | Apply continuous relevance weighting, retain exact zero as neutral, and test conclusion sensitivity to relevance judgment |
| Cap all `interpretive` evidence at `5:1` and all items at `20:1` | Limit brittle model overconfidence | Evidence type alone does not determine probative value, and fixed caps may suppress genuine smoking-gun evidence | Use source- and trace-production-specific bands plus cap/floor sensitivity; report when rankings depend on the cap |

The design rule is therefore: preserve the raw elicited vector; represent every
deterministic transformation as a named derived policy; and never promote a
workload cutoff, display convention, or numerical guard to an inferential gate
without methodological or empirical warrant. Because AI changes the labor
constraint, exhaustive review should be tested before adopting a selection
threshold whose only purpose is to save analyst effort.

Suppressing the reference implementation's fully neutralized exploratory
percentages is not a claim that abductive evidence is numerically meaningless.
A future abductive or within-corpus comparative-fit estimand may be valuable,
especially when it models selection and preserves the evidence that generated
the explanation. It must be named and validated separately rather than
presented through confirmatory posterior semantics.

---

## 10. Why an LLM changes what is feasible

Classical process tracing could not externalize reasoning, run blinded parallel estimators, and reconcile them *at scale*; the labor was prohibitive, so analysts left the model implicit (narrative) or paid full formalization once (formal). Language models change the **cost structure**, not (by themselves) the reliability. The precise claim:

> LLMs reduce the marginal cost of producing structured, inspectable likelihood and trace-production rationales, and of running blinded parallel estimation and protocol-constrained reconciliation. **Whether those rationales improve inferential reliability is an empirical question, answered only by the auditor-ablation protocol (§8), not by the affordances themselves.**

"Feasible" here means *technically and economically* feasible. Epistemic reliability (§6.3) and institutional auditability are claims the validation protocol must earn, not consequences of using an LLM. §7 bounds the ambition regardless of cost.

The admission test for an AI-native extension is not whether a human analyst
would normally do it manually. It is whether the extension targets a real
methodological failure mode, preserves evidence and judgment lineage, exposes
its assumptions, and improves a predeclared quality or usefulness readout enough
to justify its complexity and cost.

---

## 11. Limitations

- **Correlated model errors** can make blinded agents agree while both wrong; agreement is support, not proof (§6.3).
- **Reconciler scope.** Even constrained, the action table encodes judgment; its choices are logged for audit, not presumed correct.
- **Single-case counterfactuals remain prior-dominated** and are excluded from the single-text estimand (§5, §7).
- **Trace-production models are themselves assumptions, and may be near-speculative.** In many cases the record-production process (how much was lost, censored, standardized, copied, selectively preserved) is poorly known. Visibility does not make a bad assumption good. The discipline is to mark each trace-production term as *estimated* vs. *speculative*; when speculative, widen the band (§6.2.1) or fall back to qualitative treatment rather than assert a discount.
- **Epistemic independence is rarely achieved** (§6.3). The audit mostly removes procedural error; it is weak against shared training-data priors and historiographic stereotypes. Treat audit agreement accordingly.
- **Cost is unmodeled by design.** This paper specifies the quality-optimum and treats compute as free; the (real) expense of auditing every cluster on diverse model families is intentionally not addressed here and is the central question of the deferred pragmatic design.
- **"Optimum" is an aspiration, not a proof.** This is the *quality-optimal feasible architecture* targeting the intractable Bayesian optimum of §7 (a coherent joint posterior averaged over causal structures); it is not a *proven* optimum, and empirical optimality awaits the validation of §8.

**Epistemic risks (validity-relevant, distinct from a deferred ethics review).** A dedicated ethics/threat-model section is out of scope for this planning document, but several risks bear directly on *validity* and are recorded here:

- **False neutrality.** Bayesian formalism can lend a partisan or stereotyped narrative the appearance of objective support; the posterior is only as neutral as the partition (§5.1), priors, and likelihood reasoning behind it.
- **Source asymmetry.** Archives over-represent state actors and literate elites; absent a trace-production correction (§4), the system mistakes *who got recorded* for *what mattered*.
- **Epistemic monoculture.** Because LLMs share historiographic priors (§6.3), the whole pipeline — estimator, critic, reconciler — can converge on a received interpretation; audit agreement is not corroboration.
- **Automation bias.** Users may over-trust a ranked posterior with an interval more than its evidential basis warrants; reporting rank-stability and band/cap sensitivity (§6.2.1) is partly intended to counter this.

These are flagged as live threats, not solved problems; a full threat model is deferred, not denied.

---

## 12. Summary

**Thesis.** Confirmatory single-text historical inference may report **comparative posterior support over an explicitly partitioned set of mutually-exclusive explanatory hypotheses** — not identified causal effects. Exploratory and abductive process tracing instead develops and appraises mechanisms, relationships among rivals, and follow-up tests without pretending that discovery is independent confirmation. Because a likelihood judgment confounds *event causation* with *evidence production*, automated systems should externalize **both** the substantive causal model and the trace-production model, propagate likelihood uncertainty as **bands/intervals** with declared semantics, and audit the posterior-sensitive and dependence-sensitive evidence through a **local causal graph whose translation losses are logged** and whose disagreements are resolved by a **constrained protocol**, never by averaging.

The choice was never narrative *versus* formal. Both are Bayes' rule; they differ in how hypotheses, mechanisms, and dependence are represented, and — operationally — in how much of the model behind the likelihood is externalized. A "direct" likelihood is an undocumented model spanning both historical causation and evidence generation, and conflating those two is a core error. No single text can identify counterfactual or population quantities, so those are reserved for the multi-case path where the data support them. Language models lower the *cost* of externalization and audit; they do not, by themselves, establish reliability — that is what the validation protocol (§8) exists to earn. Identifiability bounds the claims; preregistered scoring keeps the architecture from becoming ritual; and the headline empirical question — does the audit beat narrative-only — is left testable, and falsifiable, by design.

---

## References

- Bennett, A. (2022). *Process Tracing for Program Evaluation.* In *The Case for Case Studies.* Cambridge University Press. https://www.cambridge.org/core/books/case-for-case-studies/process-tracing-for-program-evaluation/3282EBD903031583252019931E5C3BB9
- Collier, D. (2011). *Understanding Process Tracing.* PS: Political Science & Politics 44(4). https://doi.org/10.1017/S1049096511001429
- Fairfield, T., & Charman, A. (2017). *Explicit Bayesian Analysis for Process Tracing: Guidelines, Opportunities, and Caveats.* Political Analysis 25(3). https://eprints.lse.ac.uk/69203/2/Fairfield_Explicit%20bayesian%20analysis_author_2017%20LSERO.pdf
- Fairfield, T., & Charman, A. (2022). *Social Inquiry and Bayesian Inference: Rethinking Qualitative Research.* Cambridge University Press.
- Humphreys, M., & Jacobs, A. (2015). *Mixing Methods: A Bayesian Approach.* American Political Science Review 109(4).
- Humphreys, M., & Jacobs, A. (2023). *Integrated Inferences: Causal Models for Qualitative and Mixed-Method Research.* Cambridge University Press. https://macartan.github.io/integrated_inferences/
- *CausalQueries: Make, Update, and Query Binary Causal Models* (R package). https://cran.r-project.org/package=CausalQueries — Guide: https://macartan.github.io/causalmodels/process-tracing.html
- Van Evera, S. (1997). *Guide to Methods for Students of Political Science.* Cornell University Press.
- Jaynes, E. T. (2003). *Probability Theory: The Logic of Science.* Cambridge University Press.
- Mahoney, J. (2012). *The Logic of Process Tracing Tests in the Social Sciences.* Sociological Methods & Research 41(4). (INUS conditions and necessity/sufficiency in process tracing.)
- Paci, S. (2026). *Is Research Safe in the AI Revolution? LLMs Fall Short of Expert Benchmarks in Scientific Evidence Evaluation.* Chinese Political Science Review. https://doi.org/10.1007/s41111-026-00335-4
- Zaks, S. (2017). *Relationships Among Rivals: A Framework for Analyzing Contending Hypotheses in Process Tracing.* Political Analysis 25(3). https://doi.org/10.1017/pan.2017.12
- Zaks, S. (2021). *Updating Bayesian(s): A Critical Evaluation of Bayesian Process Tracing.* Political Analysis 29(1). https://doi.org/10.1017/pan.2020.10
- Gneiting, T., & Raftery, A. E. (2007). *Strictly Proper Scoring Rules, Prediction, and Estimation.* Journal of the American Statistical Association 102(477). (Log and Brier scores; calibration vs. discrimination.)
- *Two fully specified Bayes factors for hypothesis testing and sensitivity analysis in process tracing* (2026). arXiv. https://arxiv.org/html/2606.16683
