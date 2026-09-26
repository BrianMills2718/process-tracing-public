# Output Quality Rubric

This automated scorecard audits a generated process-tracing result and report.
It is not an independent academic argument grader. It separates two judgments that must not be
collapsed: (1) the critique of the analysis **given the accepted sources**, and
(2) the claim-scope caveat about whether those sources are enough for broader
publication-strength inference. It also records inference status from actual
stage exposure. Structural completeness cannot establish historical truth,
semantic plausibility, or PhD-level disciplinary quality.

## Scorecard Tracks

Every audit reports these bounded readouts:

- **Automated analysis-readiness score**: structural completeness, calibration,
  and report-visible safeguards conditional on the accepted source material.
- **Claim-scope readiness**: how far the resulting claims can travel beyond the
  accepted corpus. Unresolved source gaps lower this track, but they are not by
  themselves failures of the given-source critique.
- **Methodology contract coverage**: passed weighted machine-checkable
  invariants, reported as points rather than an academic grade.
- **Inference status**: theory-first, discovery/evaluation split, exploratory
  post-selection, or legacy/unclassified, derived from recorded exposure.
- **Independent academic argument grade** and **historical truth**: always `not
  assessed` by this script.

## Interpretation

A high automated score means the checked contracts passed and the artifact is
ready for the next named review. It does not mean the argument is correct or
excellent. A low score identifies a concrete contract, calibration, coverage,
or presentation blocker. Legacy `grade` fields remain temporarily in JSON for
benchmark compatibility but are deprecated and must not be presented as PhD or
academic grades.

## Rubric by Pipeline Output

| Category | Points | Full-credit standard |
|---|---:|---|
| Contract integrity | 10 | Extraction, hypotheses, raw testing vectors, exhaustive exact-quote discriminator candidates, judgments, effective vectors, and report artifacts are structurally consistent; no evidence, hypothesis, vector, or non-equal pairwise comparison is silently dropped. |
| Methodology integrity | 15 | The inference mode matches the claim. A confirmatory partition has complete pair coverage and valid evaluation provenance. A full-corpus exploratory run visibly identifies its complete neutralization and does not present unchanged weights as informative support. The mode-bound semantic audit, dependence lineage, exclusions, and raw/effective custody remain structurally intact. |
| Comparative-support discipline | 10 | Numerical Bayesian support is reserved for theory-first or genuine discovery/evaluation designs and is framed as comparative, not truth probability. A `supported` label requires an accepted target-favorable semantic comparison against every rival; numerical ratio magnitude alone neither licenses nor blocks it. |
| Temporal and causal proximity | 15 | The report gives a focal year, proximate/background evidence shares, background top-driver warnings, and a chronological event/evidence timeline before network interpretation. |
| Robustness and fragility | 15 | High-support fragile winners are not treated as settled results; sensitivity interval, rank stability, prior stability, and fragility warnings are visible. |
| Evidence weighting and dependence | 10 | Raw counts are distinguished from effective evidence; dependence clusters, weak-evidence accumulation, and source-lineage risks are visible. |
| Hypothesis discrimination | 10 | Broad or absorptive winners are flagged. Confirmatory rivals have prospective contrasts, while exploratory analyses may identify compatible/conjunctural relationships and candidate follow-up contrasts. Every non-equal comparison retains exact quote, source/span, rival context, inference mode, semantic basis, reviewer disposition, and raw/effective lineage rather than relying on shared compatibility or actual use alone. |
| Source-scope and absence calibration | 10 | Absence findings are tied to source genre and archive expectations; accepted source packets and packet-source coverage are visible in the report, and broad overview texts cannot support strong damaging absence claims without caveats. |
| Report usability and safety | 5 | HTML is safe, top-ranked hypotheses are visually connected to support, hidden isolated nodes are disclosed as not discarded, and corpus-conditional recommendations, evidence triage, and automated contract status are visible. |

## Readiness Caps

These caps override the surface score. Conditional caps concern invalid method
application or claims that outrun the accepted corpus. Claim-scope caps concern
how far even a valid conditional result may travel beyond that corpus.
Diagnostic strength is measured as the post-cap, relevance-discounted pairwise
LR spread for each evidence item (`max(LR) / min(LR)` across hypotheses), not as
one hypothesis's centered LR against the vector mean. This keeps the gate aligned
with Van Evera-style discrimination between rivals.
For a positive verdict, direction also matters: each declared rival must have at
least one corpus item with an effective likelihood ratio of 2 or greater in favor
of the target hypothesis. The stronger `strongly_supported` label additionally
requires one favorable decisive trace or two dependence-distinct favorable
moderate traces, plus the robustness, sensitivity, and residual checks.

Source-scope caps are claim-strength caps, not ordinary critique rows. They say
"do not generalize beyond the accepted corpus yet"; they should not be rendered
as if the given-source analysis failed merely because additional sources would
improve publication readiness. Packet-source coverage is different: if an
accepted packet source is not represented in extracted evidence, the audit does
not know that source material was actually used, so that remains a given-source
critique cap.

### Conditional Caps

| Cap | Trigger | Required improvement |
|---:|---|---|
| 59 | Accepted partition, provenance, no-double-use exclusions, an accepted exact-testing-hash discriminator audit, dependence lineage, or refinement transition is not demonstrated | Repair core integrity before interpreting support. |
| 89 | Core contracts pass but the report does not foreground rank or expose inference provenance | Show rank-first support plus prior, formulation, and exclusion provenance. |
| 88 | A valid source packet exists but synthesis retains stale single-source language | Regenerate synthesis against the actual packet. |
| 82 | Packet-source coverage is missing, unconfigured, or incomplete | Prove which accepted source materials reached extraction, or disposition absent sources as gaps. |
| 76 | Synthesis claims support although no item reaches moderate diagnostic strength | Return an indeterminate/weakened verdict or acquire a discriminator. |
| 84 | Synthesis claims `strongly_supported` without passing the hypothesis-specific robustness, sensitivity, residual, and diagnostic-strength contract | Calibrate downward, or add one favorable decisive trace or two favorable dependence-distinct moderate traces while resolving the other named blockers. |
| 59 | Any Bayesian result was computed from testing with a missing, stale, incomplete, or rejected independent discriminator audit | Discard the numerical result, repair/re-elicit the rejected splits, and rerun from the audit gate. |
| 82 | Synthesis claims support while material rival pairs lack independently accepted source-grounded discriminators | Keep those comparisons indeterminate or acquire the pre-specified opposite-prediction trace. |
| 84 | Multiple top drivers share a named source group without dependence treatment | Cluster them or explicitly establish observational independence. |
| 80 | Synthesis claims support with less than 20% outcome-proximate evidence | Keep the mechanism claim indeterminate or add final-window traces. |
| 82 | Synthesis claims support while background items are top drivers | Separate enabling conditions from mechanism evidence and require a proximate driver. |
| 86 | A supported verdict materially overstates its comparative support | Recalibrate the verdict and narrative. |
| 88 | A confident claim coexists with more than half of evidence unlinked in the graph | Triage every unlinked item so unused inventory cannot masquerade as support. |

### Claim-Scope Caps

| Cap | Trigger | Required improvement before broader claims |
|---:|---|---|
| 78 | Single-text limitation and no source packet | Define a packet with independent source groups, primary material, rival accounts, observability assumptions, and gaps. |
| 82 | Packet is thin or retains unresolved high-priority gaps/limitations | Extend or explicitly disposition the packet before publication-strength generalization. |

## Scope Limits

The scorecard does not grade academic argument quality or historical truth. A
limited corpus can still produce a contract-complete, calibrated indeterminate
analysis and a precise evidence-development agenda. Never raise a readiness
score by hiding limitations or converting comparative weights into certainty.

## Automated Contract Status

Each audit must say whether the output is optimal for the accepted-source
critique and separately whether claim-scope caps remain:

- `optimal_given_accepted_sources`: legacy machine-readable name meaning the
  checked accepted-source contracts have no active blocker. It does not mean
  the argument is academically optimal.
- `not_optimal` + `repair_report_or_model`: the JSON contains enough information,
  but the report/model presentation or synthesis needs correction.
- `not_optimal` + `design_stronger_conditional_tests`: the given-source analysis
  needs stronger discriminators, dependence review, or pre-specified tests.
- `claim_scope_acceptance_criteria`: source gaps or packet limitations that cap
  broader claims beyond the accepted corpus.

The HTML report must include an evidence triage table that classifies extracted
items as top drivers, displayed discriminators, background weak signals,
low-relevance items, near-neutral inventory, or tested-but-unlinked evidence.

## Iteration Protocol

1. Run `make audit-result RESULT=RESULT REPORT=REPORT`.
2. Read `source_material_context`, then read `conditional_caps` and
   `claim_scope_caps` separately.
3. Fix report-only failures first when the JSON already contains the needed
   information.
4. If a conditional cap reflects unsupported confidence, first calibrate the
   result to indeterminate. Acquire more evidence only when the next decision is
   to resolve the trace or broaden claim scope, not to inflate a conditional
  readiness score.
5. Rerun extraction, testing, Bayesian update, report generation, and the audit.
6. Stop automated contract repair when no conditional cap remains. Then run the
   named semantic/disciplinary review or continue into source acquisition as a separately named evidence-
   development loop when historical resolution or broader claims are the goal.
