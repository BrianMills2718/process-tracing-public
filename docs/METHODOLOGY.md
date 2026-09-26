# Process Tracing Methodology

Wiki home: http://localhost:8088/index.php/Project_Wiki

## Goals And Constraints

Goal: make process tracing agent-drivable and auditable without turning it into
generic summarization or false-precise causal scoring.

Architecture artifact: `docs/ARCHITECTURE.md` is the active design-plan
architecture reference. It contains the required boundary, domain-model, and
typed data-flow diagrams for the deductive parts of the system.

The system should help an analyst:

- define a causal question and rival hypotheses
- extract source-grounded observations
- test evidence against all hypotheses in one coherent likelihood-vector frame
- represent absence of expected evidence separately from positive evidence
- update comparative support through deterministic math
- inspect caveats, source-scope gaps, dependence risks, and report quality
- turn the most decision-relevant source gap into a reviewable retrieval,
  admission, and frozen-hypothesis evaluation loop

Constraints:

- Single-text output is comparative support over the listed hypotheses, not an
  identified causal effect or probability of truth.
- The LLM handles semantic judgments; deterministic code handles math,
  calibration, report generation, and checks.
- The project must stay generalist. Dataset-specific historical rules are a
  bug.
- Validation claims must stay below the current evidence. Architecture and
  auditability are demonstrated; PhD-level methodological validity is not yet.

## Borrow-Vs-Build

| Area | Borrowed | Built Locally | Rationale |
|---|---|---|---|
| Process-tracing theory | Van Evera-style diagnostic tests; Fairfield and Charman-style Bayesian process tracing | Pipeline stages that make hypotheses, diagnostic evidence, absence checks, and support updates explicit | Existing theory gives the method; local code makes it executable and auditable. |
| Mixed-methods causal inference | Humphreys/Jacobs and `CausalQueries` as the cross-case/formal-model path | Bridge from source-text process evidence into structured causal objects | Existing tools do not automate source reading or source-grounded evidence construction. |
| LLM engineering | Shared `llm_client`, structured output, prompt templates, cost/trace discipline | Process-tracing-specific schemas, prompts, and quality gates | Shared infra supplies governance; local code owns the analytic domain. |
| Report validation | Structural contract checks and claim-readiness caps | `make audit-result`, HTML methodology review, output-quality scorecard | The automated check does not grade disciplinary argument quality or historical truth. |
| Agentic research labor | Codex/Claude Code style workspace agents through `llm_client` | Typed source-packet and future critique tasks | Direct agent subprocesses would bypass observability and budget control. |
| Open-web acquisition | `open_web_retrieval` search, fetch, extraction, and provenance | Frozen acquisition sessions, review/admission rules, source-body selection, and evaluation status | Retrieval infrastructure is borrowed; inferential lineage remains process-tracing domain logic. |

## Targeted Source Evaluation

The iterative loop is: freeze the current result and rival set, retrieve for a
declared evidence need, inspect every full candidate, review source fit and
provenance without selecting for favorable findings, admit a hash-bound source
body, and reassess the frozen hypotheses using only newly admitted text.

Live search ranking is not stable enough to assume that a useful retained hit
will reappear. A candidate may therefore be carried into another session only
when the exact frozen baseline matches. The new ledger records both source
session/candidate IDs and the origin `carried_forward`; this preserves the
original live retrieval without misrepresenting reuse as another fetch.

The output label is `targeted_selection_reviewed_evaluation`. It is a genuine
new-corpus test relative to the baseline exposure, but search and admission are
hypothesis-directed and content-reviewed. It therefore cannot be described as
random confirmation, corpus-complete evidence, or a probability of historical
truth. A uniform reassessment prior prevents the baseline posterior from being
silently counted again; sequential Bayesian accumulation requires a separate
dependence and prior-lineage design.

Search does not resolve a source gap. Admission establishes only that a named,
provenance-reviewed source body entered the evaluation corpus. Gap resolution
and stronger claim scope require explicit post-evaluation source-design
disposition, including remaining class mismatch, authenticity, duplication,
and coverage limits.

Dependence pooling applies an ordered trace-production hierarchy: repeated
claims within narrated events, events within source documents, and source
documents within authors or record-producing bodies. At each level it uses the
design-effect count `k_eff = k / (1 + (k - 1) * rho)` and passes only the reduced
effective count to the next level. Groups must be disjoint within a level and
nested across levels; deterministic source-ID membership completes the source
level, while semantic claim, event, and author grouping uses explicit packet
metadata where available. The declared `rho` values are conservative modeling
assumptions, not estimated correlations. Per-hypothesis redundancy and
trace-production model averaging remain explicit limits.

Likelihood elicitation remains vector-valued across the complete rival set, but
large evidence matrices are divided by a deterministic row-and-cell budget.
Every chunk contains all hypotheses; deterministic recomposition rejects a
missing, duplicate, or incomplete evidence vector. A separate corpus-wide call
classifies every frozen prediction and elicits dependence lineage, avoiding an
unbounded monolithic response without changing the comparative estimand.

After testing and updating, a separate mechanism pass emits a typed temporal
DAG. Stages are ordered and grounded in evidence or declared unresolved. Every
forward transition is labeled `observed_sequence`, `supported_causal_link`,
`contested_causal_link`, or `unresolved_link`; unresolved links must name the
missing test. Temporal order constrains the graph but never upgrades sequence
to causation. Synthesis and reports lead with this edge-level assessment, while
global hypothesis support remains a secondary corpus-conditional ranking.
A second semantic role then reviews every stage and edge against the exact
accepted corpus. Each attempt retains the candidate DAG, its canonical hash,
reviewer model, complete judgments, and omission findings. Deterministic code
can apply only conservative weakenings and reconstructs the final DAG from the
terminal critique. A material omitted stage or transition triggers bounded
full-DAG replacement and fresh review; unresolved material findings block
synthesis. This verifies application of the mechanism method given the corpus,
not historical truth or corpus completeness.
Material omission is deliberately narrower than “a useful trace is missing”:
accepted evidence must directly observe a distinct stage or transition absent
from the DAG. Endpoint-only evidence and frozen predictions generate advisory
source-acquisition needs. When stages are already connected but the producing
trace is absent, the existing edge becomes unresolved and names the missing
test rather than spawning a fictitious event.

Testing output must classify every frozen observable prediction exactly once
under its owning hypothesis. Pydantic shape validity alone is insufficient:
deterministic cross-object validation rejects missing, duplicate, extra, or
misowned classifications and allows only bounded model repair. The independent
discriminator gate then audits every non-equal evidence-by-rival comparison; an
unreviewed omission cannot silently pass into Bayesian updating. Each judgment
identifies its semantic basis, including predeclared prediction, inductive clue,
trace-production expectation, shared compatibility, or unsupported assertion.
The elicited raw matrix remains immutable. Deterministic projection builds a
separately hashed effective matrix: exact log-ratios are retained within connected
components supported by accepted comparisons, while unsupported components are
neutral. Graph-inconsistent dispositions fail loud and receive one complete-row
consistency review rather than a threshold-tuning repair.

The automated scorecard has two scopes. Its conditional grade assesses contract
integrity and application of the declared methodology to the accepted corpus.
Its claim-scope grade applies source-design caps to broader historical or
publication-strength claims. Neither score is an independent disciplinary grade
of the argument nor a probability that the historical conclusion is true.

## ADR Map

| ADR | Decision | Why It Matters |
|---|---|---|
| `docs/adr/0001_process_tracing_methodology_spine.md` | Present and govern this project as an auditable process-tracing methodology system, not generic qualitative coding. | Keeps portfolio narrative, implementation priorities, and validation claims aligned. |

## Modality Assessment

| Surface | Mode | Treatment |
|---|---|---|
| Pipeline schemas and boundary contracts | Deductive / plan-first | Pydantic models define stage outputs; invalid structured output fails loudly. |
| Bayesian support update and sensitivity | Deductive / plan-first | Deterministic, unit-tested Python; no LLM judgment in math. |
| Truth-in-labeling and report provenance | Deductive / plan-first | Reports must say comparative support, show source hashes, expose source packets and audit caveats. |
| Source scope and source acquisition | Exploratory / ladder | Use source packets and coverage readouts to reveal source gaps before pretending corpus adequacy. |
| Hypothesis partition quality | Hybrid | Structural blockers are specifiable; thresholds and case-specific repair rules require benchmark readouts. |
| Dependence and trace-production modeling | Hybrid | Ordered claim/event/source/author pooling, a typed temporal mechanism DAG, and an independent reconstructible stage/edge audit are implemented; correlation calibration, per-hypothesis redundancy, and model averaging remain exploratory. |
| Methodological validation | Exploratory / ladder | Needs frozen cases, adversarial review, ablations, and human/benchmark comparison before promotion to gates. |

## Failure Modes

| Failure | Detection | Response |
|---|---|---|
| False probability language | Report or docs call support "truth probability" | Reword to comparative support over the listed hypothesis set. |
| Post-selection presented as confirmatory | Pass 2 or material refinement saw evidence later used numerically | Record actual exposure, neutralize every exposed item, and label the run exploratory unless theory-first or source-role separation remains intact. |
| Broad absorptive winner | One hypothesis explains everything and a rival pair has no owned, concrete opposed prediction | Split/merge hypotheses and add pairwise discriminators. Shared background factors are advisory, not fatal, when decisive necessity, sufficiency, sequence, control, or counterfactual predictions conflict. |
| Source-scope overclaim | Report treats overview text as publication-strength evidence | Add or repair source packet; cap claims until source coverage is adequate. |
| LLM semantic shortcut | Code uses keywords/rules for evidence classification | Replace with structured LLM boundary or deterministic non-semantic check. |
| Dependent evidence overconfidence | Top support comes from repeated claims, one event, source, author, or work lineage | Inspect the four-level funnel, vary declared dependence strengths, and collect genuinely independent evidence. |
| Sequence mistaken for mechanism | A dated arrow is narrated as causal without edge-level support | Preserve `observed_sequence` or `unresolved_link`; name the missing trace and cap synthesis language. |
| Mechanism producer self-certifies | The same semantic output defines a DAG and is consumed as adequate | Require the Pass 4.6 candidate-bound audit; weaken unsupported edges, replace materially incomplete DAGs, and block unresolved cases. |
| Rejected discriminator survives effectively | An independently rejected quote still separates rivals in the effective comparison graph without an accepted path | Fail before updating; preserve the raw row and reconstruct the effective row only from coherent accepted components. |
| Monolithic matrix truncation | A large corpus requires one oversized structured response | Keep every hypothesis in each cell-bounded row chunk, recompose deterministically, and elicit corpus-wide lineage separately. |
| Polished report hides weak evidence | HTML looks good while audit caps remain | Treat audit caps as binding; collect/design evidence rather than polish prose. |

## Promotion Rule

Exploratory instruments become governed contracts only after they produce stable
readouts across more than one case. Promotion requires:

1. a typed artifact or schema,
2. a deterministic or live-gated check,
3. a report/audit surface that makes failures visible,
4. concern-register triage, and
5. removal or quarantine of temporary scaffolding.

Until then, the project should say "instrumented" or "partial," not
"validated."
