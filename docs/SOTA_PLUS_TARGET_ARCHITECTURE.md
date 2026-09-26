---
status: active
owner: process-tracing
updated: 2026-08-16
---

# SOTA+ Target Architecture

This is the target architecture authority, not the current roadmap. See
[`INITIATIVE_ROADMAP.md`](INITIATIVE_ROADMAP.md) for capability sequencing and
[`CURRENT_STATUS.md`](CURRENT_STATUS.md) for observed implementation status.

This document is the end-state design-plan architecture artifact for the
repository's intended SOTA+ methodology. It does not claim that every component
here is implemented. Its purpose is to make the target boundaries, contracts,
data flow, and open exploratory surfaces explicit so the slice roadmap can
converge on a known design rather than drifting by local fixes.

Implemented through Plan 012: ordered claim/event/source/author dependence
pooling, explicit author/work metadata inputs, a connected forward temporal
mechanism DAG with status-bearing edges, and an independent candidate-bound
mechanism stage/edge audit with deterministic conservative correction. Still target-state rather than
validated: calibration or model averaging of dependence strengths,
hypothesis-specific redundancy, multi-source generalization, and benchmarked
disciplinary comparison.

Use [ARCHITECTURE.md](/home/brian/projects/process_tracing/docs/ARCHITECTURE.md)
for the current implemented system. Use this document for the end-goal
architecture.

## Frame

Goal: exceed current state of the art in process tracing by combining the best
qualitative and quantitative machinery into one auditable system: active source
design, source-aware extraction, rival-hypothesis governance, coherent Bayesian
updating, explicit trace-production modeling, adversarial critique, frozen
benchmark validation, and a gated bridge to cross-case causal models.

Constraints:

- Single-case outputs remain comparative explanatory support, not identified
  effect sizes or truth probabilities.
- Every inferential transformation must remain inspectable through typed
  artifacts, report surfaces, or the interactive host.
- LLMs perform semantic labor; deterministic code owns schemas, validation,
  bookkeeping, updates, gates, and benchmark accounting.
- Missing source classes and unresolved trace-production ambiguity cap claims
  until acquired, dispositioned, or accepted as limits.
- Cross-case quantitative inference is allowed only through explicit
  eligibility gates and a separate estimand contract.

### MVP realization boundary

This architecture is deliberately broader than the current MVP. Delivery
sequence, maturity, critical path, and promotion decisions belong to
[`INITIATIVE_ROADMAP.md`](INITIATIVE_ROADMAP.md); this section prevents target
components from becoming accidental MVP requirements.

The professor-reviewable MVP realizes the smallest authentic composition:

```text
accepted study and selected cases
  -> two source-developed immutable CaseTrace artifacts
  -> one bounded ComparativeStudy
  -> one exact study-to-case-to-source-to-mechanism-to-comparison journey
  -> one unresolved inference expressed as a targeted acquisition action
```

It may reuse the existing bounded acquisition-session implementation, but it
does not require automatic source admission, generalized incremental
recomputation, every research mode, formal cross-case estimation, a
representative validation suite, or external-product operations. Those target
capabilities remain conditional on authentic traces, a real mixed-method
consumer, a general quality claim, or an external-user exposure decision.

Target contracts should therefore be introduced only when an active slice or
named downstream consumer needs them. The architecture fixes responsibility and
methodological invariants early—especially `CaseTrace`/`ComparativeStudy`
separation, provenance, estimands, and eligibility—but does not require all
fields, adapters, sensitivity sweeps, or operational controls to be built in
advance. An honest source-limited or non-comparable result is a successful MVP
outcome when the artifacts explain why stronger inference is unavailable.

The accepted MVP also includes one bounded bring-your-own-corpus vertical:
several text, Markdown, or embedded-text PDF documents about one case become an
immutable corpus receipt, one honest inference design, one durable governed
run, and a source-steppable result. It does not add arbitrary mixed-corpus case
segmentation, OCR, or multi-case project automation to the MVP.

### Future CorpusProject architecture

The target-state intake is a versioned research project rather than a bag of
files or one ever-growing prompt:

```text
CorpusProject
  -> CaseCorpusRevision[]
       -> SourceDocumentRevision[]
       -> ResearchDesign
       -> FullCaseStudy
       -> accepted comparative projection
  -> ComparativeStudy (only over accepted projections)
```

`SourceDocumentRevision` owns original bytes, extracted text, extraction
adapter/version, exact page/section locators, source metadata, context windows,
duplicate/derivation relationships, and retention state. `CaseCorpusRevision`
owns one bounded case, admitted/excluded documents, corpus digest, source
criticism, inference-exposure roles, and supersession lineage. `CorpusProject`
owns project membership and comparison intent; it does not itself turn
documents into comparable cases.

Future adapters may add Word, HTML, OCR, image, and remote-source ingestion,
but every adapter must preserve an exact locator into retained source bytes or
declare that exact anchoring is unavailable. Source-gap retrieval is
proposal/review/admission: retrieval never silently changes an accepted corpus
or reuses discovery material as independent confirmation. Multi-case synthesis
begins only after each case satisfies the shared full-case contract and exports
an accepted projection.

The target runtime uses keyed exact-target audit manifests, semantically
coherent chunks, deterministic merge/coverage checks, and focused repair of
only missing or rejected targets. Large producer objects may be divided by
analytic stage when representative executions demonstrate a context or
consistency failure; field-by-field call explosion is not the default.

External-product promotion adds authenticated users, per-project access,
provider/data disclosure, quotas, cancellation, retention/deletion, isolated
storage, job scheduling, health/restart, and incident behavior. The invited
professor pilot activates only the bounded spend, input, session, disclosure,
and deletion controls required by its actual exposure.

## Study-Level Architecture

The target product is not one ever-larger single-case pipeline. It is a
composition of independently inspectable case traces inside an explicit study
design:

```mermaid
flowchart LR
  Q[Study question and outcome ontology] --> S[CaseSelectionDesign]
  S --> C1[CaseDefinition A]
  S --> C2[CaseDefinition B]
  S --> CN[CaseDefinition N]
  C1 --> T1[CaseTrace A]
  C2 --> T2[CaseTrace B]
  CN --> TN[CaseTrace N]
  T1 --> H[Concept harmonization and structured comparison]
  T2 --> H
  TN --> H
  H --> CS[ComparativeStudy]
  CS --> MM[Eligibility-gated mixed-method handoff]
  MM --> F[Cross-case findings and scope questions]
  F --> C1
  F --> C2
  F --> CN
```

`CaseTrace` remains the source-grounded within-case result. `ComparativeStudy`
owns case selection, concept equivalence, comparison logic, scope conditions,
and cross-case conclusions. A mixed-method consumer receives neither raw prose
nor a generic confidence score; it receives typed measurements/configurations,
their source lineage, uncertainty, eligibility, and the within-case findings
that justify them.

### Revolution-study corpus layers

| Layer | Purpose | Permitted claim |
|---|---|---|
| Version-pinned revolution Wikipedia corpus | Broad discovery, candidate-case inventory, shared-vocabulary stress test, source leads | Comparative theory-building over the admitted secondary summaries |
| Selected case source packets | Case-specific source criticism and within-case causal inference | Corpus-conditional case explanation at the declared design strength |
| Positive, negative, near-miss, and deviant case set | Test configurations, sequencing, scope, and selection claims | Bounded comparative inference over the selected cases |
| Eligibility-gated structured projection | QCA, CausalQueries, statistical, or other formal analysis | Only the named estimand under the projection's measurement and selection assumptions |

Wikipedia is therefore an excellent ingestion and theory-building substrate but
not a shortcut around source design, negative-case selection, or archival and
scholarly evidence.

Borrow-vs-build summary:

| Capability | Decision | Rationale |
|---|---|---|
| LLM structured calls and agent harness | Borrow `llm_client` | Shared observability, typed structured output, governed workspace-agent tasks. |
| Web retrieval and extraction | Borrow `open_web_retrieval` | Search/fetch/extract failures surface through typed outputs. |
| Bayesian update and benchmark bookkeeping | Build locally | Core process-tracing and validation logic is domain-specific. |
| Cross-case causal model engine | Borrow `CausalQueries`-style tooling behind explicit adapters | The formal mixed-method bridge should reuse established causal-model software. |
| Interactive host and report surfaces | Build locally | They must expose repo-specific artifacts and methodological caveats. |

## Modality Split

| Surface | Mode | Contract |
|---|---|---|
| Source-design schema and acquisition disposition types | Deductive | Typed source-design and acquisition artifacts. |
| Partition artifact, stage schemas, benchmark scorecards | Deductive | Pydantic models and deterministic validators. |
| Bayesian update, dependence pooling, benchmark bookkeeping | Deductive | Pure Python contracts with regression tests. |
| Cross-case eligibility and bridge payload | Deductive | Typed handoff into causal-model adapters. |
| Trace-production feature set | Hybrid | Core fields are specifiable now; which features materially improve inference needs benchmark readouts. |
| Structural critic utility | Exploratory | Requires frozen-case ablations, not prompt confidence. |
| End-state benchmark thresholds | Exploratory | Must be discovered from frozen cases and hostile review. |

## Composable Method Primitives

These are target contract candidates. Names may change during bounded design,
but their responsibilities must not be collapsed into one opaque report or one
revolution-specific schema.

| Primitive | Owns | Composes into |
|---|---|---|
| `StudyQuestion` | Outcome ontology, population/scope ambition, research question, intended estimand | `CaseSelectionDesign`, `ComparativeStudy` |
| `CaseSelectionDesign` | Positive/negative/near-miss/deviant logic, inclusion universe, selection limitations | `CaseDefinition[]`, external-validity claims |
| `CaseDefinition` | Case boundary, focal outcome, temporal window, source universe, inference mode | `SourceDesign`, `ResearchDesign`, `CaseTrace` |
| `ResearchDesign` | Theory-testing, theory-building, explaining-outcome, or mechanism-focused rules; discovery/evaluation exposure | Valid stage sequence and claim policy |
| `RivalRelationshipGraph` | Mutually exclusive, compatible, complementary, conjunctural, sequential, nested, and equifinal relations | Prediction ownership, valid comparisons, configuration construction |
| `ObservableImplicationSet` | Prospective predictions, counterfactuals, trace-production expectations, inductive additions and provenance | Acquisition, evidence appraisal, discriminator audit |
| `SourceAssessment` | Authenticity, producer, standpoint, incentives, access, survival, translation, solicitation, completeness, and known gaps | `TraceProductionModel`, claim limits |
| `EvidenceAppraisal` | Exact claim/anchor, relevance, rival-relative diagnostic import, test interpretation, dependence lineage | Qualitative findings and optional numerical update |
| `ObservationModel` | Optional `P(observation | explanation, source process)` assumptions, ranges, provenance, calibration basis | Sensitivity analysis; never mandatory for every item |
| `MechanismModel` | Stages, actors, enabling conditions, triggers, actions, feedback, conjunctures, pathways, scope conditions, unresolved transitions | Case explanation and cross-case mechanism comparison |
| `AnalystDecision` | Accept/reject/edit/override, rationale, author, time, affected hashes, supersession | Immutable decision ledger and reproducible revision |
| `AcquisitionDecision` | Evidence need, candidate source class, expected inferential value, cost, disposition, stopping logic | Source-development loop |
| `CaseTraceRevision` | Immutable case artifact plus predecessor, delta, and affected-stage lineage | Living analysis without full replay |
| `ComparativeStudy` | Harmonized concepts, case-trace references, configurations, sequences, comparative conclusions and limitations | Typological theory and mixed-method handoff |
| `MixedMethodHandoff` | Estimand, variable/configuration mapping, measurement uncertainty, provenance, eligibility and nonclaims | QCA/CausalQueries/statistical consumers |
| `ValidationSuite` | Frozen cases, failure classes, expert judgments, controls, ablations, transfer boundaries | Bounded SOTA/SOTA+ claims |
| `StudyRunManifest` | Study/case/stage lifecycle, costs, routes, caches, failures and resumability | Reliable multi-case operation |

The future mixed-method workbench composes these contracts. Process Tracing
continues to own within-case diagnostic and mechanism semantics; the workbench
owns cross-method orchestration and presentation; quantitative tools own their
estimands and calculations.

## Concrete Methodological Semantics

### Selective Bayesian appraisal, not universal quantification

“Defensible observation models” does not mean that historians must discover
objective frequencies for every quotation. It means that numerical updating is
optional and the observation process is explicit enough for its assumptions to
be challenged.

Example: a revolutionary cabinet's standardized stenographic minutes normally
record every adopted deployment order, the relevant meeting is present, and
the archive is demonstrably complete. Let:

- `H1`: the cabinet adopted an army-deployment order at that meeting;
- `H2`: no such order was adopted;
- `E`: no deployment order appears in the complete minutes.

An analyst might elicit ranges such as `P(E | H1)=0.02..0.15` and
`P(E | H2)=0.70..0.95`, grounded in the record-creation protocol and its
completeness. Sensitivity then shows how strongly the silence favors `H2` and
where the conclusion flips. If the only source were a selective memoir, those
probabilities would not be defensible: the system should retain the silence as
a qualitative source gap or weak clue and perform no numerical update.

For ordinary positive evidence, the same rule applies. Most evidence can remain
qualitatively classified and source-grounded; explicit likelihoods are useful
for pivotal discriminators when the researcher can justify rival-relative
expectations. Empirical calibration is desirable where comparable record
systems or expert-coded reference cases exist, but it is not a prerequisite
invented to make normal process tracing look statistical.

### Nonexclusive rival relationships

Consider three component explanations for revolutionary transformation:

- `Hf`: fiscal-military crisis weakens the state;
- `He`: elite conflict blocks reform and produces regime deadlock;
- `Hm`: mass mobilization converts the elite/state crisis into regime change.

These are not naturally three mutually exclusive stories. `Hf` may enable
`He`; `He` may mediate the effect of `Hf`; and `Hm` may be a downstream trigger
that is insufficient without the first two. Evidence that fiscal crisis caused
the Estates-General to be called supports `Hf`, but should not mechanically
reduce support for `He` or `Hm`. Evidence that privileged elites defeated
reform supports `He` and the `Hf -> He` sequence. Evidence of later popular
mobilization supports `Hm` as a transformation mechanism, not as the cause of
the original fiscal crisis.

A normalized three-share output would falsely make complementary mechanisms
compete. `RivalRelationshipGraph` instead records relations such as
`enables`, `mediates`, `sequential`, or `conjunctural`. The system can then:

1. appraise each component and relationship against its own implications;
2. compare genuinely rival claims locally, such as “elite blockage was
   necessary” versus “the state bypassed elite opposition”;
3. construct and compare whole configurations only where the configurations
   are mutually exclusive enough for that comparison; and
4. preserve equifinal pathways when different cases reach similar outcomes by
   different sequences.

This implements academic rival analysis without forcing every causal factor
onto one probability simplex.

## AI-Native Extensions Beyond Human Labor Constraints

The target architecture explicitly retains the following extensions. Each must
emit a typed artifact, preserve raw inputs/judgments, and have a falsifiable
quality or decision-impact readout:

1. Generate a wide rival set, then independently challenge omissions,
   absorption, framing, and relationship typing.
2. Build a corpus-wide claim-source-contradiction graph with exact provenance
   and unresolved disagreement.
3. Audit every material claim and rival-relative comparison while reporting
   coverage, disagreement, and decision impact.
4. Sweep priors, likelihood ranges, dependence assumptions, model routes,
   source exclusions, hypothesis order, and rival specifications.
5. Rank missing evidence by expected inferential value, acquisition cost, and
   the exact conclusion or mechanism edge it could change.
6. Maintain living analyses through immutable incremental revisions when new
   sources, cases, or cross-case findings arrive.
7. Separate proposal, source criticism, challenge, and adjudication across
   independent contexts or model roles and retain their disagreements.
8. Detect framing effects through blinded labels, hypothesis reordering,
   alternative case descriptions, and source-order perturbations.
9. Generate and compare multiple plausible mechanism structures rather than
   prematurely committing to one DAG.
10. Produce a reproducible research compendium containing admitted sources,
    design decisions, prompts, schemas, model routes, judgments, audits, costs,
    hashes, revisions, and mixed-method handoffs.

Exhaustiveness is a capability, not automatically the default policy. The
system should retain high-assurance exhaustive modes and measure whether added
review changes decisions; cheaper staged modes may be used when they preserve
declared coverage and failure visibility.

## Boundary Diagram

```mermaid
flowchart LR
  subgraph External["External dependencies"]
    LLM["llm_client providers"]
    Web["open_web_retrieval"]
    Agent["Codex / Claude Code via llm_client"]
    Browser["Human browser"]
    CQ["CausalQueries / QCA / statistical tooling"]
  end

  subgraph System["process_tracing SOTA+ target"]
    Corpus["Input corpus + assembled source texts"]
    Design["Source-design engine\nscope, observability, gaps, acquisition"]
    Assist["Assistant labor layer\nsource design, critique, benchmark repair"]
    Extract["Extraction + provenance\npt.pass_extract"]
    Partition["Hypothesis partition gate\nrivals, residual, discriminators"]
    Test["Diagnostic testing\nlikelihood vectors + test matrix"]
    Discriminator["Independent discriminator audit\nexact quote + rival prediction contrast"]
    Mechanism["Temporal mechanism producer\nconnected forward candidate DAG"]
    MechanismAudit["Independent mechanism audit\ncomplete candidate-bound review"]
    TraceProd["Trace-production model\nsolicitation, recording, survival, translation"]
    Depend["Dependence / lineage model\ncluster + redundancy logic"]
    Update["Deterministic Bayesian update\nsupport, sensitivity, priors"]
    Critic["Structural critic\nadversarial challenge + re-elicitation"]
    Synth["Synthesis + report + host"]
    Bench["Frozen benchmark runner\nscorecards + ablations"]
    Bridge["Cross-case eligibility + bridge\nwithin-case -> causal model"]
    Artifacts["Typed artifacts\nJSON, HTML, benchmark outputs"]
  end

  Agent -->|"workspace_agent tasks"| Assist
  Assist -->|"SourceDesignDraft / CritiqueArtifact"| Design
  Corpus -->|"source text"| Extract
  Design -->|"source scope + observability contract"| Extract
  Design -->|"acquisition targets"| Web
  Web -->|"retrieved candidate sources"| Design
  Extract -->|"ExtractionResult"| Partition
  Partition -->|"HypothesisPartition"| Test
  Extract -->|"evidence + provenance"| Test
  Extract -->|"source metadata"| TraceProd
  TraceProd -->|"trace-production features"| Test
  Test -->|"TestingResult + accepted contrasts"| Discriminator
  Update -->|"accepted trace state"| Mechanism
  Mechanism -->|"candidate DAG"| MechanismAudit
  Extract -->|"accepted corpus + frozen rivals"| MechanismAudit
  MechanismAudit -->|"reconstructible final DAG + audit resolution"| Synth
  Discriminator -->|"rejected split + repair instruction"| Test
  Discriminator -->|"accepted hash-bound audit"| Depend
  Depend -->|"clustered testing inputs"| Update
  Update -->|"BayesianResult"| Critic
  Critic -->|"challenge findings"| Test
  Update -->|"comparative support"| Synth
  Design -->|"source gaps + dispositions"| Synth
  Synth -->|"report + host views"| Browser
  Synth -->|"ProcessTracingResult"| Artifacts
  Artifacts -->|"benchmark fixture inputs"| Bench
  Bench -->|"scorecards + failure localization"| Artifacts
  Artifacts -->|"eligible within-case outputs"| Bridge
  Bridge -->|"causal-model payload"| CQ
  CQ -->|"cross-case findings"| Bridge
  Bridge -->|"feedback traces + constraints"| Design
```

## Domain Model Diagram

```mermaid
classDiagram
  class SourceDesign {
    case_name
    research_question
    focal_window
    source_candidates
    source_gaps
    acquisition_targets
    source_gap_dispositions
    pre_specified_tests
  }
  class SourceCandidate {
    source_id
    source_group
    source_kind
    expected_observability
    reliability_note
    trace_production_risks
  }
  class AcquisitionTarget {
    target_id
    kind
    priority_score
    evidence_need
    stop_rule
  }
  class HypothesisPartition {
    research_question
    focal_outcome
    focal_window
    hypotheses
    residual
    discriminators
    caps
  }
  class Evidence {
    id
    description
    source_text
    source_id
    evidence_type
    approximate_date
  }
  class TraceProductionProfile {
    evidence_id
    producer_type
    assertion_context
    translation_risk
    survivorship_risk
    solicitation_risk
  }
  class EvidenceLikelihood {
    evidence_id
    hypothesis_likelihoods
    relevance
    justification
  }
  class TraceDependenceModel {
    level_order
    groups
  }
  class TraceDependenceGroup {
    level
    evidence_ids
    lineage_reason
    dependence_strength
  }
  class MechanismTraceResult {
    stages
    edges
    established_summary
    unresolved_summary
  }
  class MechanismAuditAttempt {
    reviewer_model
    candidate_mechanism_trace
    candidate_mechanism_trace_sha256
    critique
  }
  class MechanismAuditResolution {
    status
    attempts
    corrections
    final_mechanism_trace_sha256
  }
  class DiscriminatorAuditResolution {
    status
    testing_sha256
    candidates
    judgments
    reviewer_model
    attempts
  }
  class CriticFinding {
    finding_id
    evidence_id
    hypothesis_id
    category
    direction
    rationale
  }
  class BenchmarkCase {
    case_id
    fixture_paths
    expected_failures
    score_caps
  }
  class BenchmarkScorecard {
    case_id
    metrics
    failures
    dispositions
  }
  class CrossCaseBridgePayload {
    case_id
    variable_map
    eligibility
    within_case_findings
  }
  class ProcessTracingResult {
    extraction
    partition
    testing
    discriminator_audit_resolution
    mechanism_trace
    mechanism_audit_resolution
    trace_production
    bayesian
    synthesis
    source_design
  }

  SourceDesign "1" --> "1..*" SourceCandidate
  SourceDesign "1" --> "0..*" AcquisitionTarget
  SourceDesign "1" --> "1" HypothesisPartition
  ProcessTracingResult "1" --> "0..*" Evidence
  ProcessTracingResult "1" --> "0..*" TraceProductionProfile
  ProcessTracingResult "1" --> "0..*" EvidenceLikelihood
  ProcessTracingResult "1" --> "0..*" EvidenceCluster
  ProcessTracingResult "1" --> "0..1" MechanismTraceResult
  ProcessTracingResult "1" --> "0..1" MechanismAuditResolution
  MechanismAuditResolution "1" --> "1..*" MechanismAuditAttempt
  MechanismAuditAttempt "1" --> "1" MechanismTraceResult
  ProcessTracingResult "1" --> "0..1" DiscriminatorAuditResolution
  ProcessTracingResult "1" --> "0..*" CriticFinding
  ProcessTracingResult "1" --> "1" SourceDesign
  BenchmarkCase "1" --> "1" BenchmarkScorecard
  ProcessTracingResult "0..*" --> "0..*" CrossCaseBridgePayload
```

## Data-Flow And Contract Diagram

```mermaid
sequenceDiagram
  autonumber
  participant U as User / Agent
  participant D as Source-design engine
  participant W as open_web_retrieval
  participant E as Extraction / partition / testing
  participant A as Independent discriminator auditor
  participant T as Trace-production model
  participant B as Bayesian update
  participant M as Mechanism producer
  participant G as Independent mechanism auditor
  participant C as Structural critic
  participant S as Synthesis / report / host
  participant K as Benchmark runner
  participant X as Cross-case bridge
  participant Q as CausalQueries adapter

  U->>D: create or refine SourceDesign
  D-->>U: SourceDesign
  U->>W: retrieve acquisition targets
  W-->>D: candidate sources + extraction metadata
  D->>E: source scope contract + corpus
  E-->>D: ExtractionResult + HypothesisPartition + TestingDraft
  E->>T: evidence provenance + source metadata
  T-->>E: TraceProductionProfile[]
  E->>A: every non-equal comparison + exact quote + raw vector + mode
  A-->>E: basis-tagged judgments + hash-bound raw/effective resolution
  E->>B: immutable raw TestingResult + audited effective TestingResult + partition + priors
  alt invalid partition, audit, vector, or cluster contract
    B-->>U: fail loud with typed validation error
  else valid testing state
    B-->>C: BayesianResult
    C-->>E: CriticFinding[] requiring challenge or re-elicitation
    E->>A: revised TestingResult; invalidate prior audit
    A-->>B: newly accepted hash-bound audit + revised testing
    B-->>M: BayesianResult + accepted trace state
    M-->>G: connected candidate MechanismTraceResult
    G-->>M: complete hash-bound stage/edge critique
    alt material mechanism omission and attempts remain
      M->>G: replacement DAG + new candidate hash
      G-->>M: fresh complete critique
    else unresolved material omission
      G-->>U: fail loud before synthesis
    end
    M-->>S: reconstructible final DAG + accepted audit resolution
    S-->>U: ProcessTracingResult + report.html + host views
  end

  U->>K: run frozen benchmark suite
  K->>S: replay case artifacts
  K-->>U: BenchmarkScorecard[]

  U->>X: request cross-case bridge
  X->>S: read ProcessTracingResult
  alt eligibility gate fails
    X-->>U: blocked CrossCaseBridgePayload with reasons
  else eligible
    X->>Q: CrossCaseBridgePayload
    Q-->>X: cross-case findings
    X-->>D: feedback constraints and new source-design questions
  end
```

## Typed Contracts

| Boundary | Input | Output | Failure behavior |
|---|---|---|---|
| Source-design engine | corpus metadata, prior artifacts, acquisition hits | `SourceDesign` | fail loud on unresolved path, invalid disposition, or malformed retrieval summary |
| Extraction / partition gate | source text, `SourceDesign`, theories, prior artifacts | `ExtractionResult`, `HypothesisPartition` | fail loud on malformed LLM output, incomplete pair coverage, invalid prediction ownership, or a pair with no opposed prediction; preserve shared-factor concerns as warnings when decisive claims remain discriminable |
| Trace-production model | `ExtractionResult`, `SourceDesign` | `TraceProductionProfile[]` | fail loud on unknown evidence ids or missing provenance fields |
| Testing boundary | extraction, partition, trace-production profiles | `TestingResult` | fail loud on incomplete likelihood vectors or invalid diagnostic matrix |
| Bounded likelihood matrix | evidence, complete rival set, row/cell budget | exact recomposed vectors plus corpus-wide classifications and lineage | all hypotheses remain in every chunk; omissions, duplicates, partial vectors, or invalid recomposition fail loudly |
| Independent discriminator audit | raw `TestingResult`, exact evidence anchors, inference mode, and available prediction provenance | hash-bound `DiscriminatorAuditResolution` plus separate effective `TestingResult` | every non-equal comparison is covered; judgments carry an explicit semantic basis; raw vectors never change; accepted-comparison graph components preserve exact within-component log ratios while unsupported components remain neutral; incoherent dispositions fail loud |
| Dependence pooling / update | hierarchical `TestingResult`, priors | `BayesianResult` with per-level effective counts | validation rejects overlap, non-nesting, source-membership mismatch, unknown evidence, count increases, or malformed priors |
| Temporal mechanism assessment | extraction, rivals, accepted testing and discriminator audit | connected forward `MechanismTraceResult` | reject unknown IDs, backward/self edges, isolated stages, unsupported asserted links, unresolved links without a missing test, or rivals absent from all edges |
| Independent mechanism audit | retained candidate DAG, accepted corpus, frozen rivals/predictions, accepted discriminator audit | hash-bound `MechanismAuditResolution` and deterministic final DAG | reject incomplete/unknown judgments, stale or unbound candidates, strengthening, unknown citations, unauthorized final mutations, or omitted directly observed content; endpoint/prediction-only gaps remain advisory |
| Structural critic | `ProcessTracingResult` subset | `CriticFinding[]` | fail loud on unsupported references; any numeric change must occur through re-elicitation, not direct mutation |
| Benchmark runner | frozen case fixtures, pipeline outputs | `BenchmarkScorecard[]` | fail loud on missing fixture, missing expected failure map, or stale score schema |
| Cross-case bridge | eligible `ProcessTracingResult` set | `CrossCaseBridgePayload` | blocked when variation, measurement, or comparability gates fail |
| Interactive host | run state + typed artifacts | host JSON state + HTML views | fail loud on mixed-run artifact state or missing prerequisite stage outputs |
| Professor corpus intake | several admitted documents, one case/question, optional pre-corpus theory | immutable `CorpusReceipt`, assembled source-marked text, minimal honest `SourcePacket`, persisted theory material, and `TraceRunRequest` | reject unsupported/unreadable input, missing question, duplicate ambiguity, mixed-case declaration, size/cost admission failure, or source-identity drift before model dispatch |
| Corpus project (target) | versioned case corpora, source-document revisions, research designs, accepted case projections | `CorpusProject` plus separately versioned `ComparativeStudy` | never infer case comparability from co-upload; block cross-case synthesis on unaccepted case projection, source/case drift, missing access lineage, or silent corpus mutation |

## Backward Runtime Pass

Final runtime payload for the end-state host and report layer:

```json
{
  "ok": true,
  "run": "Trace run state",
  "stage_artifacts": "typed artifact summaries and paths",
  "comparative_support": "BayesianResult summary",
  "source_design_status": "open gaps, dispositions, acquisition targets",
  "critic_findings": "active adversarial challenges",
  "benchmark_context": "latest relevant frozen-case score summary"
}
```

Selector and orchestrator responsibilities:

- choose which stage can run next based on artifact prerequisites;
- choose which missing source classes to pursue next based on inferential payoff;
- decide whether a case is eligible for cross-case bridge export;
- decide whether a benchmark failure points to code, prompt, source scope, or
  methodological cap.

Evidence the selector reads:

- `SourceDesign.source_gaps`
- `SourceDesign.source_gap_dispositions`
- `AcquisitionTarget.priority_score`
- `HypothesisPartition.discriminators`
- `TraceProductionProfile`
- `BayesianResult.sensitivity`
- `HypothesisPosterior.top_drivers`
- `CriticFinding`
- `BenchmarkScorecard.failures`
- `CrossCaseBridgePayload.eligibility`

Offline compiler and prior outputs:

- assembled corpus and source-design artifacts
- prior pipeline run artifacts for the case
- frozen benchmark fixtures and expected failure catalogs
- cross-case variable maps and eligibility rules
- open web retrieval cache and acquired source sidecars

Open surfaces that remain exploratory:

- which trace-production features produce stable benchmark gains;
- how strong the structural critic must be before it materially improves
  inference rather than generating noise;
- what frozen benchmark thresholds justify PhD-review-ready claims;
- how much source expansion is enough before remaining uncertainty is a limit
  rather than a defect.

## Relationship To Current Architecture

- [ARCHITECTURE.md](/home/brian/projects/process_tracing/docs/ARCHITECTURE.md)
  is the current implemented system boundary.
- This document is the target architecture the slice roadmap should converge
  toward.
- If a future slice changes the target, update this document first and then
  refresh the execution plan.
