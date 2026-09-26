# Process Tracing Ontology

This document defines the current analytic objects used by the `pt` pipeline and
the report network. It is a reading contract for analysts and agents, not a
historical implementation plan. Superseded phase notes live in
`~/archive/process_tracing/raw/repo-archive-2026-06-24/`.

**Last verified:** 2026-09-25 — adds `SourceAnchorExclusion` (Plan 049:
typed span selection, deterministic exclusion, no anchor-repair call).
Previously verified 2026-08-20 — documents the graduated `ClaimSeverity` scale,
`CentralClaimSupport` multi-support provenance, and which tiers are derived
rather than judged
central-claim-review validator plumbing (deriving `status` from severities
instead of trusting the model's own summary field); no analytic object listed
below was added, renamed, or reinterpreted.

## Core Claim

The ontology separates four things that are easy to conflate:

- **Substantive process:** actors, events, mechanisms, and causal edges in the
  historical case.
- **Trace/evidence record:** source-grounded evidence items and missing predicted
  traces.
- **Hypothesis space:** rival causal explanations and observable predictions.
- **Inference layer:** likelihood vectors, dependence clusters, priors,
  comparative support, robustness, and synthesis verdicts.

A confirmatory report may contain comparative support over a mutually exclusive
listed hypothesis set plus the residual hypothesis. An exploratory report
instead appraises mechanisms and relationships among explanations and proposes
follow-up tests. Neither is an absolute probability of truth, an identified
causal effect, or a counterfactual estimate.

## Objects

| Object | Code contract | Meaning |
|---|---|---|
| Actor | `Actor` | A person, organization, institution, or group mentioned in the source. Actors explain agency and constraints but do not by themselves count as evidence. |
| Event | `Event` | A dated or approximately dated occurrence in the process sequence. Events can be causes, intermediates, outcomes, or contextual conditions. |
| Mechanism | `Mechanism` | A proposed causal process connecting causes to outcomes. Mechanisms should explain how or why a cause produces an effect. |
| Causal edge | `CausalEdge` | An extracted directional relationship between two extracted objects. It is a substantive-process claim, not an evidence weight. |
| Evidence | `Evidence` | A quoted or closely paraphrased trace from the input text. Evidence can be empirical or interpretive and must preserve source text. |
| Source-anchor exclusion | `SourceAnchorExclusion` | An extraction suggestion withheld from analysis because its exact quote is not in the immutable source span it selected (`reason: quote_not_in_selected_span`, Plan 049). Extraction producers select `source_span_id` structurally; nothing repairs the anchor with another model call, so an exclusion is a visible loss, not a silent fix. Legacy artifacts carry `repair_failed_unique_anchor`. |
| Hypothesis | `Hypothesis` | A causal explanation with a mechanism and observable predictions. Confirmatory hypotheses normalized in one Bayesian comparison must be mutually exclusive; exploratory explanations may be compatible, conjunctural, overlapping, or sequential when that relationship is explicit. |
| Prediction | `Prediction` | A trace we would expect to observe if a hypothesis were true. Predictions feed diagnostic testing and absence checks. |
| Evidence likelihood | `EvidenceLikelihood` | One evidence item's relative likelihood vector across all hypotheses. This is the central testing object. |
| Dependence cluster | `EvidenceCluster` | Evidence items that are not conditionally independent because they share source lineage, event origin, mechanism, or sub-narrative. |
| Absence evaluation | `AbsenceEvaluation` | A qualitative finding that a predicted trace is missing from the source. This is source silence, not proof that the event never occurred. |
| Bayesian posterior | `HypothesisPosterior` | Comparative support after deterministic updating, including update trail, top drivers, and robustness. |
| Mechanism audit record | `MechanismAuditResolution` | The independent audit lineage bound to the final mechanism trace. The legacy route records every audit attempt and ends with a critique of the final trace that has no material findings. On the bounded route (Plan 050), when discovery finds material defects, the record keeps only that discovery audit plus an optional `bounded_repair` record. |
| Bounded repair record | `MechanismBoundedRepairLineage` | The frozen defect list (`FrozenMechanismDefectInventory`), the one targeted repair (`TargetedMechanismRepair`: operations on those defects only — revise a stage or edge, insert a stage or transition, or split a composite stage into consecutive parts with `TargetedStageSplit`, whose first part keeps the stage ID and whose last part inherits the stage's outgoing transitions), and the closed-world verification (`MechanismRepairVerification`). Acceptance means every frozen defect was judged resolved and every protected stage preserved. It does not mean a fresh open-world audit of the repaired trace; that recursion is what failed to converge. |
| Synthesis verdict | `HypothesisVerdict` | Narrative conclusion for each hypothesis, calibrated against comparative support and caveats. |
| Central claim | `CentralClaimEntailment` | One atomic proposition taken from final prose, with a graduated `severity` and the provenance it rests on. Terminal review judges these, not whole passages. |
| Claim support | `CentralClaimSupport` | One provenance record backing a *part* of a claim, naming its `basis` and quoting what it `covers`. A claim may carry several: a sentence joining an observed premise to a computed conclusion rests on two kinds of support, and forcing it to declare one left the other half looking uncited. |

## Claim Severity

`ClaimSeverity` grades how far one central claim diverges from the support it
cites. It is graduated rather than binary because a binary judge gives an
unremarkable adjective and an invented causal link the same verdict, which
blocked runs over wording.

| Tier | Blocks acceptance | Meaning |
|---|---|---|
| `grounded` | no | Stated by, or straightforwardly entailed by, the cited support. |
| `stylistic_gloss` | no | Descriptive or intensifying wording not verbatim in the source but consistent with it. An absent adjective is not by itself a defect. |
| `unattributed_computed_claim` | no | A correct computed result whose artifact attribution is missing. **Derived, not judged** — see below. |
| `composite_claim` | no | Elements are individually supported but the claim asserts their conjunction, or fuses parts needing different support regimes. The defect is decomposition, not prose. |
| `substantive_overstatement` | yes | Asserts a fact, relationship, or comparative conclusion the cited support does not establish. |
| `fabricated` | yes | Contradicts the support, or has no basis in it. |

Two subsets matter. `NON_BLOCKING_CLAIM_SEVERITIES` is the band that does not
fail a run; `disposition` is a derived binary view of `severity` kept for
readers that predate the scale.

`JudgedClaimSeverity` is what the reviewer may return, and it deliberately
excludes `DERIVED_CLAIM_SEVERITIES`. `unattributed_computed_claim` asks whether
a computed result names the artifact it came from, while the same reviewer is
required to *supply* that attribution — so once it emits a locator the tier
cannot honestly describe its own output. Measured over two identical reviews,
every claim it tagged that way carried a resolving locator and was
indistinguishable from claims it tagged `grounded`; eight of eleven claims
changed tier between the runs. Whether a locator resolves is checked
deterministically, so the tier is assigned by code and withheld from the
reviewer.

The vocabulary is shared with `llm_client`'s `claim_verification_severity`
rubric. `tests/test_central_claim_severity.py` reads that rubric from the exact
revision pinned in `config/llm_client_runtime.json` and asserts both sides name
the same tiers and withhold the same ones, so the two cannot drift apart.

## Inference Semantics

**Likelihood vectors.** Pass 3 asks for one vector per evidence item across all
hypotheses. Pairwise likelihood ratios are derived from that vector, so
reciprocity and transitivity hold by construction.

**Relevance gating.** Evidence below the relevance gate is forced uninformative.
Evidence above the gate is discounted on the log scale according to relevance.
Interpretive evidence is capped more tightly than empirical evidence.

**Dependence pooling.** Dependence clusters are partially pooled before Bayesian
updating. A fully redundant cluster acts like one observation; a partially
redundant cluster contributes more than one but less than the raw count.

**Residual hypothesis.** The update includes `H0_residual`, an explicit "none of
the listed explanations" competitor. It prevents the system from being forced to
crown a listed story when the hypothesis menu is incomplete.

**Support.** Reported support is normalized comparative support across the
hypothesis set used in the update. Read it with robustness, sensitivity range,
prior stability, and source-scope caveats.

## Report Network Semantics

The interactive network is an analyst-facing projection of the ontology, not the
complete result. The full evidentiary record remains in `result.json`, the
diagnostic matrix, and the Evidence Inventory.

| Network element | Meaning |
|---|---|
| Event nodes | Extracted dated process events. They are placed in left-to-right temporal order when dates are available. |
| Evidence nodes | Source-grounded traces. They are placed by `approximate_date` when available. |
| Hypothesis nodes | Rival explanations. They sit downstream of the dated trace sequence because they are claims being evaluated, not historical events. |
| Actor and mechanism nodes | Extracted agency/context objects. They are hidden by default to reduce clutter but can be toggled on. |
| Causal edges | Extracted substantive process relationships, shown left-to-right when temporally consistent. |
| Top-driver links | Evidence-hypothesis links for the evidence items with the largest absolute log-likelihood impact on a hypothesis after caps and gating. These are shown by default because they explain the largest updates. |
| Background-driver links | Top-driver links where the evidence is far upstream of the outcome window. They may have evidentiary value, but the report warns that they are background context unless paired with proximate mechanism traces. |
| Additional evidence links | Other displayed evidence-hypothesis links that clear the visual LR threshold but are not top drivers. They are hidden by default and available by toggle. |
| Temporal conflicts | Extracted causal edges that point backward in the dated layout. They are hidden by default and shown by toggle because they require analyst review. |
| Isolated nodes | Nodes with no currently visible edge. They are not discarded; they are hidden only by the initial view. The Evidence Inventory preserves the full list. |

## Concrete Example

Suppose the source says a military-backed coup annulled elections in 1797, and
the hypotheses are:

- `h1`: institutional weakness caused collapse.
- `h2`: ideological polarization caused collapse.
- `h3`: military coercion caused collapse.

The evidence item is represented once as `Evidence`. Pass 3 gives it a likelihood
vector, for example `{h1: 4, h2: 2, h3: 9}`. The Bayesian layer derives each
hypothesis's LR from that shared vector, applies caps/relevance, pools it with
dependent evidence if needed, and updates comparative support. If the item has
one of the largest absolute log-LR impacts for `h3`, the report draws a top-driver
link from the evidence node to `h3`. If the evidence is decades before the focal
outcome, it becomes a background-driver link: still evidentiary, but not enough
by itself to establish the proximate mechanism.

## Current Limitations

- The network is a projection, not the inference engine. The Bayesian update is
  in `pt/bayesian.py`; the graph makes the update inspectable.
- Dependence clustering uses a scalar dependence strength per cluster. Per-
  hypothesis redundancy and full trace-production model averaging remain future
  methodology work.
- Absence findings are qualitative. Observability-weighted missingness does not
  yet enter the Bayesian update.
- A limited source corpus can produce an optimal exploratory report but still be
  capped below PhD-review-ready causal identification.
