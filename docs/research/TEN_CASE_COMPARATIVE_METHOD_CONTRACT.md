# Ten-Case Revolution Comparative Method Contract

**Status:** Accepted by the contributor on 2026-08-16
**Maturity:** Professor-reviewable MVP / pilot  
**Owner:** Plan 044  
**Applies to:** the accepted ten-case revolution study and its five focused
comparison blocks  
**Does not apply to:** population-effect estimation, QCA, CausalQueries, or the
post-MVP numerical-validity program

## Decision

The terminal comparison will use comparative process tracing in two explicit
layers:

1. Each selected episode receives a complete, historically specific within-case
   analysis. Its local rivals, evidence tests, mechanism, conclusion, and source
   limits remain authoritative for that case.
2. Each completed analysis emits a small, versioned comparative projection that
   answers common questions and maps case-local findings into shared constructs.
   Only those projections enter the five focused comparison blocks.

The cross-case layer does not compare or average case-local numerical support.
It compares source-grounded configurations, sequences, failed transitions,
scope conditions, and alternative interpretations. A cross-case observation
must step through its projection to a named full-case finding and then to exact
admitted evidence.

This is a structured, focused, mechanism-oriented comparison. It is not a
representative sample, an effect estimate, a test of necessity or sufficiency,
or a universal theory of revolution.

## Why this contract is needed

The current `revolution-ncase-comparative-study/v1` implementation consumes
compact preliminary `CaseTrace` artifacts. Those artifacts were designed to
make an early source-limited comparison inspectable; they are not substitutes
for completed full case studies. Running ten deeper cases before fixing the
consumer contract risks producing ten strong but mutually incompatible reports.

The replacement seam preserves two kinds of validity at once:

- **within-case validity:** local rivals, meanings, chronology, and source
  criticism are not flattened into a universal template;
- **comparative validity:** every relevant case answers the same general
  questions using declared constructs and comparable status values.

The design follows the core logic of structured, focused comparison and
comparative process tracing: reconstruct and test each case first, then compare
mechanisms and periodization under common questions. The AI-native extension is
exhaustive provenance, typed comparability decisions, deterministic coverage
checks, alternative harmonizations, and qualitative sensitivity sweeps.

## Methodological position

### Established method retained

- Purposive case selection is tied to theoretical roles rather than fame,
  convenience, or representativeness.
- The same general questions are asked of every case while case-specific
  questions remain available.
- Mechanisms are reconstructed within cases before they are compared.
- Context, chronology, critical junctures, path dependence, and source regimes
  remain part of the explanation rather than nuisance variation.
- Rival relationships may be competing, compatible, nested, sequential, or
  conjunctural; they are not forced into one ten-case simplex.
- Deviant, negative, near-miss, and construct-boundary cases can revise scope
  and concepts rather than merely count against a favored explanation.

### AI-native extension

- Every matrix cell resolves to a typed case finding and exact evidence.
- The system searches all completed projections for counterexamples and
  unresolved cases, not only examples favorable to the proposed synthesis.
- Construct harmonizations and dependence judgments are explicit artifacts.
- Every material claim is rerun under predeclared case, cluster, construct,
  boundary, and explanation-partition sensitivities.
- A separate audit may retain, weaken, remove, or block each observation and
  claim. The word **independent** is reserved for a genuinely blinded human or
  cross-family review.

### Claim ceiling

At MVP the result is **structured comparative theory-building over ten
purposively selected, source-conditional cases**. It may identify recurring or
contrasting pathways and propose scope conditions. It may not claim prevalence,
average causal effects, calibrated probabilities, necessity, sufficiency,
historical truth, or validated methodological superiority.

## Units and lineage

```text
admitted case corpus
  -> FullCaseStudy/v1
  -> FullCaseComparativeProjection/v1
  -> focused block matrix and synthesis
  -> cross-block synthesis
  -> separate claim-by-claim audit
  -> terminal ComparativeStudy/v2
```

`FullCaseStudy/v1` is the complete case-level inquiry. The projection is a
lossy, comparison-specific view, never a replacement. It is valid only when it
hash-binds the accepted full case, its source packet, the comparison protocol,
and the exact projection producer/audit lineage.

The terminal comparison must fail closed if:

- any substantive case lacks an accepted full study or projection;
- a projection is bound to a different protocol revision;
- a cited case finding or evidence anchor cannot be resolved;
- a construct value lacks a comparability disposition;
- a claim cites a case outside its focused block;
- a construct-boundary-only case is used as ordinary outcome evidence; or
- required sensitivity or audit dispositions are absent.

## Common questions asked of every case

The full study may ask additional case-specific questions. Its comparative
projection must answer these eight questions using only accepted case findings:

| ID | Common question | Required output |
| --- | --- | --- |
| `cq_outcome` | What changed in de facto and de jure governing authority by the frozen endpoint? | Outcome components, timing, status, and boundary uncertainty. |
| `cq_mobilization` | Who mobilized, through which organizations and coalitions, at what reach and durability? | Actors, organizational vehicles, scale limits, and sequence position. |
| `cq_coercion` | What orders and coercive behavior are observed, including compliance, fragmentation, defection, withdrawal, or restoration? | Separate orders, behavior, inferred alignment, and unresolved command links. |
| `cq_elites` | How did incumbent, reform, military, administrative, and challenger elites align, split, bargain, or recombine? | Observed alignments and the evidence needed to infer consequential fracture. |
| `cq_external` | What external coercion, support, restraint, diffusion, or observation entered domestic calculations, and when? | A traced transmission path or an explicit unresolved/absent-from-corpus status. |
| `cq_sequence` | Which sequence connects challenge to transformation, restoration, or another endpoint, and where does the causal chain break? | Typed stages and edges plus the critical unresolved or contested transition. |
| `cq_rivals` | Which local explanations survive the case evidence, how are they related, and what alternative reading remains strongest? | Rival-relative qualitative disposition without forced cross-case normalization. |
| `cq_limits` | Which source, construct, temporal, or dependence limits could change the comparative interpretation? | Coverage, source criticism, boundary alternatives, and next evidence. |

An answer state is one of `observed`, `contested`, `unresolved`,
`not_observed_in_corpus`, or `not_applicable`. `Not observed in corpus` is never
silently converted into real-world absence.

## Shared construct vocabulary

Constructs are parent concepts, not globally identical measurements. Each case
must state its local manifestation and whether comparison is warranted.

| Construct ID | Parent definition | Required distinctions |
| --- | --- | --- |
| `authority_displacement` | Loss or transfer of the incumbent's effective or legal governing authority within the boundary. | De facto/de jure; temporary/durable; personal leadership/state apparatus. |
| `challenger_organization` | Capacity to coordinate mobilization, demands, action, and an alternative authority claim. | Public claim/operational control; central/local; spontaneous/organized. |
| `mass_mobilization` | Sustained collective participation that materially enters the episode sequence. | Reach, duration, social coalition, and evidence limits. |
| `coercive_apparatus_alignment` | Alignment and behavior of military, police, security, militia, or external coercive forces. | Orders/behavior; cohesion/fragmentation; defection/withdrawal/nonintervention. |
| `elite_alignment` | Alignment, fracture, bargaining, or recombination among incumbent and alternative political elites. | Rhetorical dissent/operational break; individual/organizational behavior. |
| `external_constraint_or_support` | External action, restraint, intervention, or diffusion that enters a domestic mechanism. | Observation/causal transmission; direct/indirect; permissive/coercive. |
| `institutional_substitution` | Creation, capture, preservation, or restoration of institutions capable of exercising authority. | Announced/operational; provisional/consolidated; old/new personnel and rules. |
| `information_diffusion` | Transmission of information or demonstration effects relevant to actor beliefs or coordination. | Exposure alone/traced domestic uptake; common context/direct diffusion. |
| `restoration_or_closure` | A sequence that contains or closes the challenge without satisfying the transformation outcome. | Repression, concession, demobilization, military restoration, or electoral closure. |

Each construct entry must contain:

- `construct_id` and `common_question_ids`;
- a case-local definition and temporal interval;
- `status` from the common answer states;
- a short source-conditional finding;
- full-case finding references and exact evidence-anchor references;
- rival relevance and mechanism-stage/edge references;
- `comparability`: `comparable`, `partially_comparable`,
  `construct_boundary_only`, or `not_comparable`;
- the rationale for that disposition; and
- source and interpretation limits.

No deterministic code may infer a construct status from keywords, document
counts, case outcome, or case identity.

## Cross-case explanation families

The terminal comparison evaluates the following parent-level readings. They
are candidate, nonexclusive explanations, not a universal rival simplex:

| ID | Candidate reading | Observable comparative implication |
| --- | --- | --- |
| `xf_coercive_alignment` | Transformation depends on a consequential change in coercive-apparatus alignment; restoration follows maintained or reconstituted coercive capacity. | The timing and operational effect of defection, withdrawal, noncompliance, reengagement, or external coercion should distinguish pathways. |
| `xf_elite_authority_fracture` | Incumbent elite fracture and formation of a viable replacement authority convert crisis into displacement. | Operational breaks and authority transfer should precede or mediate transformation, not merely accompany it rhetorically. |
| `xf_organizational_conversion` | Mobilization produces transformation when challengers convert participation into durable coordination and alternative authority. | Similar mobilization with weaker conversion should terminate in fragmentation, concession, demobilization, or restoration. |
| `xf_external_constraint` | External intervention, restraint, or geopolitical change alters domestic coercive or elite calculations. | A dated external-to-domestic transmission mechanism should appear before the consequential decision; diplomatic observation alone is insufficient. |
| `xf_conjunctural_sequence` | No single factor is adequate; configurations and ordering among mobilization, elite alignment, coercion, and institutional substitution distinguish pathways. | Similar ingredients should yield different endpoints when their order, activation conditions, or missing transition differs. |
| `xf_boundary_or_source_artifact` | Some apparent contrast is produced by case boundaries, construct non-equivalence, or source-regime asymmetry. | A claim should weaken or disappear under a reasonable boundary, harmonization, or coverage alternative. |

Relationships among explanation families must be typed as `competing`,
`compatible`, `nested`, `sequential`, or `conjunctural`. Claims are reported at
the stable parent level; any split into variants must also report the aggregated
parent disposition.

Because the team has already seen preliminary case traces and a preliminary
comparison, this freeze is not a pristine preregistration. It is an exposed,
prospective protocol for the deeper case analyses. The final MVP therefore
remains structured theory-building, not held-out confirmatory testing.

## Versioned projection contract

`FullCaseComparativeProjection/v1` contains the following required sections:

| Section | Required content |
| --- | --- |
| `identity` | Schema version, study/case IDs, episode name, accepted full-case semantic hash, source-packet hash, protocol hash, producer/audit lineage. |
| `boundary_and_outcome` | Frozen dates, unit, outcome components, component statuses, alternative boundary, and outcome-coding audit. |
| `common_question_answers` | Exactly one answer to each of the eight common questions with finding and evidence references. |
| `local_rival_summary` | Local rival IDs, labels, typed relationships, qualitative dispositions, strongest surviving alternative, and nonclaims. |
| `construct_entries` | One or more entries for each construct required by the case's focused blocks; omitted constructs receive an explicit reason. |
| `mechanism_projection` | Ordered local stages and edges mapped to shared mechanism functions without replacing the full case DAG. |
| `source_and_context_limits` | Coverage, context criticism, dependence, translation, mediation, and evidence-universe limits relevant to comparison. |
| `block_eligibility` | Disposition and rationale for every block naming the case. |
| `sensitivity_inputs` | Reasonable boundary, construct, rival-partition, and source-coverage alternatives available to the terminal comparison. |
| `next_evidence` | Prioritized evidence targets and the exact local or cross-case decision each could change. |

Required projection invariants:

1. Every semantic statement cites at least one full-case finding reference.
2. Every observed or contested construct cites at least one exact admitted
   evidence anchor; unresolved findings may cite the tested gap.
3. A projection cannot strengthen a full-case finding or causal edge.
4. Case-local numerical support, if present, is excluded from cross-case
   transport.
5. Full-case alternatives and nonclaims survive projection.
6. The projection records all focused blocks that consume the case and cannot
   silently add another case or block.
7. A `construct_boundary_only` case can test definitions and scope but cannot
   count as ordinary outcome evidence.

Compatibility policy: `CaseTrace/v1` and the preliminary
`revolution-ncase-comparative-study/v1` remain immutable historical artifacts.
The terminal consumer requires `FullCaseComparativeProjection/v1` and emits
`revolution-ncase-comparative-study/v2`; there is no implicit adapter from the
preliminary trace.

## Focused-block protocol

The accepted five blocks remain the only primary comparison units.

| Block | Primary purpose | Required constructs | Special rule |
| --- | --- | --- | --- |
| `anchor_opposite_pathway` | Trace the Romania–Myanmar opposite endpoints through mobilization, coercive response, elite alignment, and authority sequence. | Mobilization, coercive alignment, elite alignment, institutional substitution, restoration/closure. | Contrast pathways; do not treat the pair as an effect estimate or assume matched-case equivalence. |
| `russia_sequence` | Compare 1905 and February 1917 as an inherited same-polity sequence. | Challenger organization, mobilization, coercive alignment, elite alignment, institutional substitution. | Treat shared actors, organizations, institutions, and historiography as dependence, not replication. |
| `late_cold_war_contrasts` | Compare domestic alignment, external coercion/restraint, diffusion, and restoration/displacement. | Coercive alignment, elite alignment, external constraint/support, information diffusion, institutional substitution. | Trace concrete diffusion and external-to-domestic transmission before making a causal claim. |
| `transformation_and_boundary_scope` | Compare alternative transformation pathways while testing outcome and unit boundaries. | Authority displacement, organizational conversion, institutional substitution, external constraint/support. | May 1968 remains construct-boundary-only unless an explicit sensitivity variant justifies a different role. |
| `nontransformation_deviance` | Explain variation among serious challenges that did not satisfy the transformation endpoint. | Restoration/closure, coercive alignment, challenger organization, elite alignment, external constraint/support. | Do not collapse repression, concession, demobilization, and external restoration into one failure category. |

Each block produces:

- a cases-by-construct matrix;
- cases-by-mechanism-function sequences;
- within-block explanation-family dispositions;
- at least one strongest counterexample or unresolved case;
- alternative interpretations;
- a dependence assessment;
- source-asymmetry and construct-equivalence limits;
- block-scoped claims and nonclaims; and
- decision-linked next evidence.

Matrix cells use `observed`, `contested`, `unresolved`,
`not_observed_in_corpus`, or `not_applicable`. They never use a case-level
support percentage.

## Dependence protocol

The terminal design represents dependence as a graph rather than a prose-only
warning. Nodes are cases, source works, source families, actors, organizations,
and external events where relevant. Edges use:

- `same_polity_history`;
- `overlapping_episode_or_actor`;
- `diffusion_or_emulation`;
- `shared_external_actor`;
- `shared_source_work`;
- `shared_historiography_or_archive`;
- `translation_or_republication_lineage`; or
- `other_plausible_dependence`.

Every edge records evidence, time, implication, confidence, and whether it is
observed, plausible-unresolved, or rejected. Recurrence among dependent cases
cannot be described as independent replication. Shared-source recurrence is
one evidentiary lineage until additional source production is established.

## Mandatory qualitative sensitivity suite

Sensitivity asks whether the wording or disposition of a claim changes; it does
not manufacture a numerical robustness score.

| Sensitivity | Primary variant | Required readout |
| --- | --- | --- |
| Case exclusion | Remove each substantive case from every block it enters. | Claim persists, weakens, disappears, or reverses; identify the pivotal case. |
| Dependence cluster exclusion | Remove each declared dependence cluster, including the Russia sequence and relevant late-Cold-War clusters. | Whether recurrence survives outside the cluster. |
| Construct harmonization | Apply at least one defensible narrower or broader coding for every claim-critical construct. | Which cells and claims change and why. |
| Outcome/boundary | Apply the declared alternative boundary for long or ambiguous cases; keep May 1968 boundary-only as the primary analysis. | Whether pathway or block eligibility changes. |
| Explanation split/merge | Split plausible variants, then re-aggregate at the stable explanation-family parent. | Whether the parent-level disposition changes merely because granularity changed. |
| Source coverage | Reassess claims using only cells whose relevant source roles meet the declared minimum, while retaining excluded cases as visible gaps. | Whether a pattern depends on unusually weak or asymmetric source coverage. |
| Strongest alternative | Re-read every claim under its strongest surviving alternative interpretation. | Retain, qualify, remove, or mark unresolved. |

The terminal report exposes a compact sensitivity table for every material
claim. A claim that disappears under one reasonable variant is `tentative` or
`unresolved`, never `bounded_supported` without an explicit rationale.

## Separate audit contract

The synthesis producer cannot certify its own comparison. A separate audit
receives the frozen protocol, all projections, matrices, proposed observations,
claims, alternatives, and sensitivity readouts. It adjudicates every:

- projection-to-full-case reference;
- matrix cell used by an observation;
- observation used by a claim;
- construct-equivalence decision;
- dependence treatment;
- explanation-family relationship;
- sensitivity disposition;
- construct-boundary use; and
- causal-language and scope statement.

Audit dispositions are `retain`, `weaken`, `remove`, or `block`. Deterministic
code verifies reference, hash, case/block coverage, and disposition completeness;
semantic judgments remain model- or human-produced. A default same-family
review is labeled **separate audit**. **Independent audit** requires recorded
blinding plus a different model family or human reviewer.

## Provider-free contract probe: Romania and Myanmar

This probe tests whether the proposed seam can represent one transformation and
one non-transformation without flattening their local uncertainty. It uses the
existing preliminary traces only. It does not upgrade either case, test the
final explanation families, or supply terminal cross-case evidence.

| Projection surface | Romania preliminary mapping | Myanmar preliminary mapping |
| --- | --- | --- |
| Outcome | Contested authority rupture and provisional replacement within 14–30 December 1989; complete institutional replacement is not established. | Military takeover and reported army control by 21 September 1988; the transition mechanism remains unresolved. |
| Coercive alignment | `contested`: reported non-fire, withdrawal, refusal, and command rupture; do not infer unified defection. | `contested`: visible withdrawal followed by coercive reengagement; do not infer cohesion merely from operational success. |
| Challenger organization | `contested`: public and edited records suggest coordination and authority claims, but direct challenger production is missing. | `contested`: public alternative-authority demands and a general strike committee are reported, but participant coverage is narrow and mediated. |
| Institutional substitution / closure | `contested`: National Salvation Front authority claims and provisional reorganization require records connecting rupture to consolidation. | `observed` endpoint, unresolved cause: military-dominated authority dissolved prior institutions and restored control. |
| Critical mechanism break | Whether command rupture caused or enabled the authority transfer. | Whether withdrawal, coercive reengagement, and challenger coordination explain the military endpoint. |
| Exact step-down examples | `anchor_ro_scurtu_revolution_2010_0008`, `anchor_ro_scurtu_revolution_2010_0011`, and the accepted endpoint anchors. | `anchor_mm_burma_press_summary_september_1988_0014`, `anchor_mm_burma_press_summary_august_1988_0013`, and `anchor_mm_usdos_human_rights_1988_0001`. |
| Source limit | Retrospective and mediated evidence, propagandistic incumbent publication, missing direct challenger production and complete command records. | Missing incumbent and command records, dependent press compilation, selective external reporting, and one translated/republished challenger speech. |

### Probe result

The contract can represent the anchor contrast without asserting that Romania
shows unified coercive defection or that Myanmar shows proven coercive cohesion.
It also preserves different source regimes and exposes the unresolved transition
in each case. The probe therefore supports implementing the projection seam.
It does **not** establish that the two cases are complete or that the proposed
cross-case explanation families are correct.

## Execution horizon after adoption

### Slice 1 — provider-free contract implementation

Implement `FullCaseComparativeProjection/v1`, deterministic validators, the
Romania/Myanmar contract fixtures, and a terminal consumer that rejects
`CaseTrace/v1` as a completed input.

Acceptance:

- the positive fixtures validate and preserve exact case/evidence lineage;
- a preliminary `CaseTrace` supplied directly to the terminal consumer fails
  loudly;
- construct-boundary misuse, missing common questions, unresolved references,
  strengthened causal status, and case/block drift fail deterministically; and
- no model call or paid execution occurs.

### Slice 2 — first authentic full-case pair

Run one transformation and one non-transformation through the full case contract
and projection seam. Romania and Myanmar are the stable product example unless
source readiness makes another accepted anchor materially better.

Acceptance:

- both cases are independently inspectable at the 18-Brumaire depth standard;
- both projections pass structural and separate semantic audit;
- the anchor block can be synthesized entirely from projections and stepped
  back to exact evidence; and
- the result reveals whether the common questions or constructs need one final
  revision before scale.

This is the paid canary. Its exact call graph, route, context, cost, latency,
checkpoint, and resume bounds must be measured before the remaining eight cases.

### Slice 3 — cohort execution and terminal comparison

Execute the remaining cases in bounded cohorts, stopping after each cohort only
for a demonstrated contract failure or material source gap. After ten accepted
projections exist, run the five blocks, the sensitivity suite, separate audit,
and professor-facing comparison.

The paid batch remains deferred until Slice 1 is implemented and the canary
budget is explicitly authorized. No numerical-calibration work re-enters the
MVP critical path.

## Acceptance and disproof

The contributor accepted this exact design on 2026-08-16. It is ready for
provider-free implementation; that acceptance does not authorize a paid case
execution.

The design is disproved or must be revised if the provider-free fixtures cannot
preserve case-specific meaning, if the first authentic pair cannot answer the
common questions without inventing evidence, or if comparison still requires
reading untyped case narratives outside the projection to make a material
claim.

The contributor's methodological review supplies adoption. Schema and fixture
checks can establish structural completeness, but not that the constructs and
questions will work well on authentic full-case outputs; the first real pair is
the disproof-oriented canary.

## References

- Bo Bengtsson and Hannu Ruonavaara, “Comparative Process Tracing: Making
  Historical Comparison Structured and Focused,” *Philosophy of the Social
  Sciences* 47(1), 2017, https://doi.org/10.1177/0048393116658549.
- Alexander L. George and Andrew Bennett, *Case Studies and Theory Development
  in the Social Sciences*, MIT Press, 2005.
- Jason Seawright and John Gerring, “Case Selection Techniques in Case Study
  Research,” *Political Research Quarterly* 61(2), 2008,
  https://doi.org/10.1177/1065912907313077.
- Evan S. Lieberman, “Nested Analysis as a Mixed-Method Strategy for Comparative
  Research,” *American Political Science Review* 99(3), 2005,
  https://doi.org/10.1017/S0003055405051762. Nested analysis is an important
  alternative, not a claim licensed by this purposive ten-case MVP.
- Sherry Zaks, “Relationships Among Rivals (RAR): A Framework for Analyzing
  Contending Hypotheses in Process Tracing,” *Political Analysis*,
  https://doi.org/10.1017/pan.2017.12.
