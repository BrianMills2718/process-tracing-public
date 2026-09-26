# Process Tracing Architecture

Initiative outcomes and sequencing live in
[`INITIATIVE_ROADMAP.md`](INITIATIVE_ROADMAP.md); mutable observed status lives
in [`CURRENT_STATUS.md`](CURRENT_STATUS.md). This document owns architecture,
boundaries, contracts, schemas, data flow, and runtime reasoning.

This document is the active design-plan architecture artifact for the current
SOTA+ process-tracing system. It records the deductive surfaces that can be
specified now and the exploratory surfaces that must remain instrumented until
validated across cases.

For the intended end-state architecture, including the full source-design
engine, trace-production model, benchmark runner, and within-case -> cross-case
bridge, see
[SOTA_PLUS_TARGET_ARCHITECTURE.md](SOTA_PLUS_TARGET_ARCHITECTURE.md).

## Frame

Goal: automate expert process tracing at PhD / think-tank / academic quality by
turning within-case causal inference into structured, auditable operations:
source-packet design, extraction, rival hypothesis generation, diagnostic
testing, deterministic support updating, report audit, and iterative source
acquisition.

Constraints:

- Confirmatory single-case output is comparative support over a mutually
  exclusive listed hypothesis set, not an identified effect or probability of
  truth. Full-corpus exploratory output should be mechanism/rival appraisal and
  follow-up tests; its neutral internal update is audit lineage and is not a
  public comparative-support estimand.
- `InferenceReadoutPolicy`, derived once from the system-owned
  `inference_status`, governs report, public export, and workbench stage views.
  Confirmatory-eligible modes may expose normalized support, rank, sensitivity,
  and posterior-calibrated verdicts. `exploratory_post_selection` exposes
  candidate explanations, formulation provenance, reviewed mechanism, evidence
  appraisal, limits, and next tests without those comparative fields. Legacy v1
  export behavior remains frozen for compatibility; v2 is the mode-honest seam.
- LLMs perform semantic interpretation through structured `llm_client` calls.
- Deterministic code owns validation, math, source coverage, report generation,
  audit caps, and local workbench actions.
- The LLM estimator proposes raw likelihood vectors but cannot certify their
  semantic discrimination. A separately prompted, mode-scoped reviewer classifies
  every non-equal evidence-by-rival comparison. Predeclared opposed predictions are
  strong provenance, not universal eligibility. Unsupported comparisons are projected
  to equality in a separate effective vector; raw vectors are never overwritten.
- The mechanism producer proposes a corpus-conditional DAG but cannot certify
  its semantic adequacy. A separate reviewer covers every stage and edge.
  Deterministic code requires evidence for every stage, permits only conservative
  correction, and binds audit/repair state to exact candidate hashes. The legacy
  normal route retains cumulative repair lineage for compatibility; Plan 046 adds
  a finite opt-in discovery -> frozen-defect repair -> closed-world verification
  path that must be integrated through an explicit compatibility boundary before
  it becomes the default.
- Missing high-value source classes cap claim scope until acquired, explicitly
  accepted as limits, or dispositioned as unavailable.
- The local workbench is an action surface over artifacts. Baseline
  `result.json`, source packets, and append-only acquisition-session artifacts
  remain the source of truth; browser state is never authoritative.

Borrow-vs-build summary:

| Capability | Decision | Rationale |
|---|---|---|
| LLM structured calls | Borrow exact-manifest `llm_client` | Shared deadline, budget, explicit reasoning/model policy, trace, and schema governance; governed execution rejects a stale or tracked-dirty import. |
| Web retrieval | Borrow `open_web_retrieval` | Search/fetch/extract failures surface through typed results. |
| Document preprocessing | Borrow selected `onto-canon6` v1 artifacts | Atomization, structural segmentation, and exact-text provenance belong to the producer; `pt.segmented_source` consumes strict serialized contracts at a pinned revision without importing producer internals. |
| Bayesian update | Build locally | Process-tracing likelihood-vector math is core domain logic. |
| HTML report | Build locally | The report must expose this method's caveats, source caps, and diagnostics. |
| Workbench server | Build locally, small | It wraps local artifacts and exposes agent-drivable JSON endpoints. |

## Current Mechanism-Audit Routing

Two mechanism-audit orchestration paths currently coexist deliberately:

| Path | Code | Current use | Semantics |
|---|---|---|---|
| Legacy normal route | `pt.mechanism_repair.resolve_mechanism_audit` | `pt.pipeline`, `pt.trace_host`, stored-run compatibility | Open-world critic may be re-entered after full replacement within configured repair bounds; durable consumers expect `MechanismAuditResolution`. |
| Plan 046 bounded route | `pt.bounded_mechanism_audit.resolve_bounded_mechanism_audit` | opt-in canary/evaluation | One discovery audit, frozen defect inventory, at most one repair, then closed-world verification; terminal `accepted` or `blocked`. The repair's composition rules run as response validation, so a broken rule is returned to the model within the call's bounded retries; the discovery audit gets one validation correction, and a still-invalid critique blocks. An accepting verifier must cite every added or changed object (`unjudged_bounded_repair_objects`). Terminal claim-review rounds that flag mechanism prose re-enter this route with the flagged claims as constraints (`run_frozen_terminal_repair(mechanism_audit_route="bounded")`). A repair or verifier that still fails after its retries ends `blocked`, with the inventory and repair written for lineage. |

The bounded path is the preferred **target orchestration** because the retained
Romania failure class demonstrated that repeated open-world re-audit can amplify
calls without a stable acceptance target. A Terra Medium canary completed the
bounded path in three semantic calls after construction and verified 9/9 frozen
defects resolved.

It is not yet the default because existing synthesis/report/host/resume consumers
are bound to the legacy durable audit artifact. The next integration must be
default-off, preserve legacy rollback, and either project the bounded result into
a compatibility-safe durable lineage or explicitly version every consumer. Do
not bypass that contract by swapping resolver return types in place.

## Modality Split

| Surface | Mode | Contract |
|---|---|---|
| Pipeline stage schemas | Deductive | Pydantic models in `pt/schemas.py`. |
| Source packet and source coverage | Deductive | Pydantic models in `pt/source_packet.py` and deterministic marker coverage. |
| Segmented source transport | Deductive | Strict V1 replay and cross-contract validation in `pt/segmented_source.py`; atoms and work units are lineage, not evidence. |
| Theory-first extraction focus | Hybrid | Rivals and predictions freeze before corpus exposure; deterministic orchestration projects the accepted structured space into every extraction unit, while semantic relevance remains an LLM judgment. |
| Historical date normalization | Hybrid | Source-native date strings remain visible and grounded; extraction may add a Gregorian/CE `normalized_year`, and deterministic audit/layout code uses it with legacy fallback. |
| Bayesian update and sensitivity | Deductive | Pure functions in `pt/bayesian.py`; no LLM. |
| Dependence hierarchy | Hybrid | Fixed claim -> event -> source -> author order, source-ID completion, nesting validation, and pooling math are deterministic; semantic group assignment and scalar strengths are reviewable LLM judgments. |
| Temporal mechanism DAG | Hybrid | Forward-only topology, ID integrity, connectivity, and evidentiary-status requirements are deterministic; a producer proposes stage/edge interpretation and an independent critic reviews complete candidate bytes before deterministic conservative correction. |
| Workbench API | Deductive | `/api/runs`, `/api/acquisition-sessions`, and `/artifact` over typed artifacts. |
| Acquisition lineage and admission | Deductive | `AcquisitionSession` freezes baseline hashes and retains attempts, full candidates, reviews, selected source bodies, and admitted-only corpus hashes. |
| Source adequacy | Exploratory | Admission establishes reviewable provenance and corpus membership, not completeness, authenticity, or random sampling. |
| Hypothesis partition quality | Hybrid | Pair coverage, prediction ownership, and presence of an opposed prediction are deterministic gates; semantic overlap or causal-role concerns remain advisory when a pair is operationally discriminable. |
| Realized discriminator validity | Hybrid | Candidate coverage, quote/span identity, rival context, testing hash, and gate behavior are deterministic; whether the quote is genuinely differential is independently reviewed by an LLM and retained for inspection. |
| Methodological validation | Exploratory | Requires frozen cases, ablations, and independent review before strong claims. |

## Boundary Diagram

```mermaid
flowchart LR
  subgraph External["External dependencies"]
    LLM["llm_client providers"]
    Web["open_web_retrieval"]
    Preprocess["onto-canon6\nselected producer contract"]
    Agent["Codex / Claude Code via llm_client"]
    Browser["Human browser"]
  end

  subgraph System["process_tracing repository"]
    Input["Input corpus\ntext files"]
    Packet["Source packet\nSourcePacket"]
    Assistant["Assistant harness\npt.assistant"]
    Pipeline["Inference pipeline\npt.pipeline + pass_*"]
    Discriminator["Independent discriminator gate\npt.pass_discriminator_audit"]
    Mechanism["Temporal mechanism pass\npt.pass_mechanism"]
    MechanismAudit["Independent mechanism gate\npt.pass_mechanism_audit"]
    Math["Deterministic math\npt.bayesian"]
    Coverage["Source coverage\npt.source_coverage"]
    Report["Report + audit\npt.report / audit_result_quality"]
    Acquisition["Acquisition session\npt.acquisition_session"]
    Workbench["Local workbench\npt.workbench"]
    Artifacts["Artifacts\nresults, reports, sessions, sources"]
  end

  Agent -->|"workspace_agent request"| Assistant
  Assistant -->|"SourcePacketDraft"| Packet
  Input -->|"source text"| Pipeline
  Preprocess -->|"digest-bound atoms + segmentation plan"| Pipeline
  Packet -->|"source scope contract"| Pipeline
  Pipeline -->|"structured prompts"| LLM
  Pipeline -->|"TestingResult + accepted contrasts"| Discriminator
  Discriminator -->|"exact-quote structured review"| LLM
  Discriminator -->|"accepted, hash-bound resolution"| Pipeline
  Pipeline -->|"audited TestingResult"| Math
  Pipeline -->|"ExtractionResult + SourcePacket"| Coverage
  Math -->|"BayesianResult"| Pipeline
  Pipeline -->|"accepted trace state"| Mechanism
  Mechanism -->|"structured stage/edge assessment"| LLM
  Mechanism -->|"candidate MechanismTraceResult"| MechanismAudit
  Pipeline -->|"accepted corpus + frozen rivals"| MechanismAudit
  MechanismAudit -->|"complete candidate-bound review"| LLM
  MechanismAudit -->|"final DAG + reconstructible resolution"| Pipeline
  Coverage -->|"SourceCoverageReport"| Pipeline
  Pipeline -->|"ProcessTracingResult"| Artifacts
  Artifacts -->|"result.json"| Report
  Report -->|"report.html"| Artifacts
  Artifacts -->|"freeze result + packet"| Acquisition
  Acquisition -->|"ranked actions + durable session"| Workbench
  Workbench -->|"queued SearchQuery"| Web
  Web -->|"full source records + failures"| Acquisition
  Browser -->|"review, admit, evaluate"| Workbench
  Workbench -->|"validated transitions"| Acquisition
  Acquisition -->|"selected source corpus"| Pipeline
  Acquisition -->|"session + evaluation artifacts"| Artifacts
  Workbench -->|"/artifact?path=report.html"| Browser
```

Boundary notes:

- `llm_client` and `open_web_retrieval` are dependencies, not local
  implementations. Governed CLI and host execution validate the imported
  `llm_client` Git revision and tracked-worktree state against
  `config/llm_client_runtime.json`; accepted provenance and the per-call hard
  deadline are retained in `ProcessTracingResult`. The canonical launcher
  provisions a detached worktree under `~/.local/share/process_tracing` and
  places it first on `PYTHONPATH`; shared environments and source branches are
  not modified.
- Retrieval never mutates the baseline source packet or baseline corpus.
  Explicit review may materialize a new, hash-bound evaluation corpus from
  selected text of admitted candidates; this corpus is evaluated separately
  against the frozen rival set.
- `report.html` is a view. `result.json` and typed source packets are the
  durable contracts.
- `DiscriminatorAuditResolution` is bound to the exact `TestingResult` hash.
  A missing, stale, incomplete, or rejected resolution blocks reuse, export
  certification, absence evaluation, and Bayesian updating.
- `MechanismAuditResolution` retains every candidate DAG, canonical hash,
  reviewer model, and critique. A missing, stale, incomplete, strengthened, or
  non-reconstructible resolution blocks synthesis, reuse, and export readiness.
  Material omission is limited to directly observed distinct content absent
  from the graph; endpoint/prediction gaps remain advisory, and missing causal
  explanation on an existing path is represented by an unresolved edge.

## Domain Model Diagram

```mermaid
classDiagram
  class SourcePacket {
    case_name
    research_question
    source_candidates
    known_gaps
    source_gap_dispositions
    pre_specified_tests
  }
  class SourceCandidate {
    source_id
    author_or_originator
    work_id
    source_group
    source_kind
    text_markers
    expected_observability
  }
  class SourceGap {
    missing_source_class
    priority
    expected_location
  }
  class SourceGapDisposition {
    status
    expected_trace
    claim_implications
    search_actions
  }
  class SourceDesignState {
    iteration
    acquisition_actions
    retrieved_candidates
    review_log
  }
  class AcquisitionAction {
    action_id
    target_id
    status
    target_source_class
    stop_rule
  }
  class RetrievedCandidate {
    candidate_id
    action_id
    retrieved_status
  }
  class ReviewDecision {
    candidate_id
    action_id
    decision
    rationale
  }
  class ProcessTracingResult {
    source_text_sha256
    extraction
    hypothesis_space
    testing
    discriminator_audit_resolution
    mechanism_trace
    mechanism_audit_resolution
    absence
    bayesian
    synthesis
    source_packet
    source_coverage
  }
  class Evidence {
    id
    description
    source_text
    evidence_type
    approximate_date
  }
  class Hypothesis {
    id
    description
    causal_mechanism
    observable_predictions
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
    group_id
    level
    evidence_ids
    reason
    dependence_strength
  }
  class MechanismTraceResult {
    stages
    edges
    established_summary
    unresolved_summary
  }
  class MechanismStage {
    stage_id
    sequence_index
    status
    evidence_ids
    prediction_ids
  }
  class MechanismEdgeAssessment {
    source_stage_id
    target_stage_id
    status
    evidence_ids
    missing_test
  }
  class MechanismAuditResolution {
    status
    attempts
    corrections
    final_mechanism_trace_sha256
    final_critique
  }
  class MechanismAuditAttempt {
    attempt
    action
    reviewer_model
    candidate_mechanism_trace
    candidate_mechanism_trace_sha256
    critique
  }
  class DiscriminatorCandidate {
    candidate_id
    evidence_id
    exact_source_text
    source_id
    source_span_id
    rival_pair
    raw_likelihood_ratio
    accepted_prediction_contrasts
  }
  class DiscriminatorJudgment {
    disposition
    failure_class
    reasoning
    repair_instruction
  }
  class DiscriminatorAudit {
    testing_sha256
    reviewer_model
    candidates
    judgments
    decision_blockers
  }
  class DiscriminatorAuditResolution {
    status
    attempts
    final_audit
  }
  class BayesianResult {
    posteriors
    ranking
    sensitivity
    prior_sensitivity
  }
  class SourceCoverageReport {
    sources_with_evidence
    assigned_evidence_count
    missing_source_ids
  }
  class AcquisitionPlan {
    case_name
    rationale
    targets
  }
  class AcquisitionTarget {
    kind
    priority_score
    evidence_need
    search_queries
    stop_rule
  }
  class RetrievalHit {
    provider
    url
    title
    extracted
    text_char_count
  }
  class AcquisitionSession {
    session_id
    status
    baseline
    plan
    attempts
    candidates
    reviews
    admissions
    evaluation
  }
  class FrozenBaseline {
    result_sha256
    hypothesis_space_sha256
    partition_audit
    baseline_support
  }
  class RetrievedSourceRecord {
    candidate_id
    attempt_id
    requested_url
    final_url
    provider
    carried_from_session_id
    carried_from_candidate_id
    extracted_text_sha256
    extracted_text
    extraction_method
  }
  class CandidateReview {
    candidate_id
    decision
    criteria
    rationale
    text_selection
  }
  class AdmittedSource {
    admitted_source_id
    candidate_id
    text_path
    text_sha256
    raw_extracted_text_sha256
  }
  class HeldOutEvaluation {
    status_label
    frozen_hypothesis_space_sha256
    admitted_source_ids
    evaluation_corpus_sha256
    support_comparison
  }
  class RetrievalAttempt {
    attempt_id
    origin
    action_id
    query
    source_session_id
    source_attempt_id
    status
  }

  SourcePacket "1" --> "1..*" SourceCandidate
  SourcePacket "1" --> "0..*" SourceGap
  SourcePacket "1" --> "0..*" SourceGapDisposition
  SourcePacket "1" --> "0..1" SourceDesignState
  SourceDesignState "1" --> "0..*" AcquisitionAction
  SourceDesignState "1" --> "0..*" RetrievedCandidate
  SourceDesignState "1" --> "0..*" ReviewDecision
  ProcessTracingResult "1" --> "0..*" Evidence
  ProcessTracingResult "1" --> "1..*" Hypothesis
  ProcessTracingResult "1" --> "0..*" EvidenceLikelihood
  ProcessTracingResult "1" --> "0..1" TraceDependenceModel
  TraceDependenceModel "1" --> "0..*" TraceDependenceGroup
  ProcessTracingResult "1" --> "0..1" MechanismTraceResult
  ProcessTracingResult "1" --> "0..1" MechanismAuditResolution
  MechanismTraceResult "1" --> "2..*" MechanismStage
  MechanismTraceResult "1" --> "1..*" MechanismEdgeAssessment
  MechanismAuditResolution "1" --> "1..*" MechanismAuditAttempt
  MechanismAuditAttempt "1" --> "1" MechanismTraceResult
  ProcessTracingResult "1" --> "0..1" DiscriminatorAuditResolution
  DiscriminatorAuditResolution "1" --> "1..*" DiscriminatorAudit
  DiscriminatorAudit "1" --> "0..*" DiscriminatorCandidate
  DiscriminatorAudit "1" --> "0..*" DiscriminatorJudgment
  ProcessTracingResult "1" --> "1" BayesianResult
  ProcessTracingResult "1" --> "0..1" SourceCoverageReport
  AcquisitionPlan "1" --> "1..*" AcquisitionTarget
  AcquisitionTarget "0..*" --> "0..*" RetrievalHit
  SourceCoverageReport "1" --> "1..*" SourceCandidate
  AcquisitionTarget "0..*" --> "0..*" Hypothesis
  AcquisitionSession "1" --> "1" FrozenBaseline
  AcquisitionSession "1" --> "0..*" RetrievalAttempt
  RetrievalAttempt "1" --> "0..*" RetrievedSourceRecord
  AcquisitionSession "1" --> "0..*" RetrievedSourceRecord
  RetrievedSourceRecord "1" --> "0..*" CandidateReview
  CandidateReview "0..1" --> "0..1" AdmittedSource
  AcquisitionSession "1" --> "0..1" HeldOutEvaluation
  AdmittedSource "1..*" --> "0..1" HeldOutEvaluation
```

Domain-model notes:

- `EvidenceLikelihood` is a vector across hypotheses for one evidence item.
  Pairwise support ratios are derived from that vector. Matrix calls may be
  row-chunked by a deterministic cell budget, but every chunk retains the full
  hypothesis set and recomposition requires exact evidence coverage.
- `LikelihoodPolicySpec` names the deterministic transformation from each raw
  vector to the headline update. The binding policy centers the raw vector and
  applies relevance continuously on the log scale; exact zero is neutral and
  neither source type nor a fixed pairwise cap truncates headline inference.
  `BayesianResult.likelihood_lineage` preserves raw, centered, and effective
  values per item. The former `20:1`, source-type `5:1/20:1`, and combined
  `0.4`-floor policy remain nonbinding sensitivity scenarios.
- A legacy confirmatory artifact is replayable without mutation. If the current
  policy changes any support or rank, V2/report output withholds its persisted
  verdict and strength prose until fresh synthesis and terminal review; it does
  not silently carry prose reviewed against another calculation.
- Every non-equal raw pairwise likelihood becomes a `DiscriminatorCandidate`.
  Its exact quote, rivals, raw values, optional prediction provenance, and inference
  mode are materialized by code rather than selected by the reviewer. Deterministic
  batches preserve complete coverage and failure locality.
- An accepted audit is not transferable across testing artifacts. Any Pass 3
  repair or material refinement changes the hash and requires a new audit.
- Fresh testing artifacts use ordered claim/event/source/author dependence.
  Groups are disjoint within each level and nested across levels; deterministic
  source-ID completion prevents one document from masquerading as independent
  evidence. Scalar strengths remain assumptions exposed for review.
- `MechanismTraceResult` is the primary causal representation. Its graph is
  forward-only and connected, but edge status, not visual position, determines
  whether a transition is merely sequential, supported, contested, or unresolved.
- `MechanismAuditResolution` is the semantic acceptance lineage. Consumers
  independently hash each retained candidate, validate complete stage/edge
  coverage, and rebuild the final DAG from the terminal critique. A producer's
  `status="accepted"` field is never sufficient.
- `SourceGapDisposition` can partially mitigate a gap without resolving it.
  Partial mitigation still leaves the high-priority gap unresolved for
  claim-scope grading.
- `SourceDesignState` is the mutable iteration artifact. Acquisition candidates
  remain candidates until reviewed, and review decisions update gap
  dispositions without auto-promoting a retrieval hit into evidence.
- `RetrievalHit` is not evidence. Plan 010's canonical path retains a full
  `RetrievedSourceRecord`, requires a candidate-bound review, and admits only a
  hash-verified selected source body into a separate evaluation corpus.
- A candidate carried from an earlier session remains bound to the original
  live retrieval attempt. The target session records a new attempt with origin
  `carried_forward`, source session/attempt IDs, and an identical frozen
  baseline hash; the candidate separately records its source candidate ID. The
  ledger never labels reuse as a fresh web fetch.
- `HeldOutEvaluation` is labelled
  `targeted_selection_reviewed_evaluation`: it is stronger than same-corpus
  reuse but is not random-sample confirmation or historical truth.

## Inference Gate Flow

The diagram below describes the **legacy-compatible normal route currently used
by `pt.pipeline`**. The Plan 046 bounded branch replaces the material-repair
subsequence with `discovery -> frozen defects -> one repair -> closed-world
verification`; see **Current Mechanism-Audit Routing** above.

```mermaid
sequenceDiagram
  autonumber
  participant P as pt.pipeline
  participant E as Pass 3 estimator
  participant M as Candidate materializer
  participant A as Independent auditor
  participant B as pt.bayesian
  participant T as pt.pass_mechanism
  participant C as Independent mechanism critic

  P->>E: extraction + accepted partition + exclusions
  loop bounded row/cell chunks, all hypotheses retained
    E-->>P: complete evidence likelihood vectors
  end
  P->>E: corpus-wide prediction classification + lineage
  E-->>P: classifications + hierarchical dependence groups
  P->>P: exact matrix recomposition and lineage validation
  P->>P: require exactly one classification per frozen prediction
  P->>M: testing + exact evidence + accepted contrasts
  M-->>P: every non-equal evidence-by-rival comparison
  P->>A: complete batches with exact quote, source/span, rivals, raw vector, mode, and optional predictions
  A-->>P: typed basis plus accepted/rejected judgment for every candidate
  P->>P: retain raw TestingResult; project rejected/equal relations into a coherent effective vector
  alt audit coverage, hash, mode, and projection are coherent
    P->>B: audited effective TestingResult + typed prior
    B-->>P: BayesianResult
    P->>T: extraction + rivals + testing + accepted audit
    T-->>P: connected forward candidate MechanismTraceResult
    P->>P: validate complete discriminator lineage; derive compact hash-bound decision view
    P->>C: exact candidate + accepted corpus + frozen predictions + compact decision view
    C-->>P: complete hash-bound stage/edge judgments
    P->>P: reconstruct final DAG; weaken only
    alt material observed correction
      P->>P: derive cumulative hash-bound repair constraints
      P->>T: complete repair ledger as bounded replacement context
      T-->>P: replacement candidate
      P->>C: fresh candidate, hash, and complete repair ledger
      C-->>P: stage/edge review plus one judgment per constraint
      P->>P: validate exact constraint coverage, object references, and grounding
      P-->>P: unsatisfied constraint remains material
    end
  else optional generative attempts explicitly configured
    P->>E: rejection class, reasoning, and repair instruction
    E-->>P: re-elicited TestingResult
    P->>M: rematerialize candidates and bind new hash
  else judgments cannot form a coherent effective vector
    P-->>P: fail loud before updating
  end
```

The reviewer judges only whether the supplied quote is differentially expected
under the accepted rivals, conditional on the accepted corpus. It does not
grade source quality, demand outside sources, rewrite the partition, or decide
historical truth. Deterministic code owns candidate enumeration and identity;
the reviewer cannot omit inconvenient candidates or alter their quote/context.
The complete discriminator resolution remains the durable provenance authority.
The mechanism critic receives a canonical-hash-bound projection containing
terminal accepted discriminators and every prior rejection decision; corpus,
rival, and prediction prose is supplied once in its owning prompt section.
Every mechanism stage denotes a proposition observed in the accepted corpus
and therefore cites evidence. `unresolved` stage status means the proposition
is observed but its boundaries or interpretation remain uncertain; a private
plan, predicted event, or missing transition is represented as an unresolved
edge and concrete missing test, not as a stage. Each material critic finding
becomes a deterministic `MechanismRepairConstraint`; later producer calls
receive the complete ledger plus preservation constraints for every previously
accepted observed stage. A material stage omission cannot reuse grounding
already contained by one candidate stage; the critic must request a typed
revision or split of that represented stage instead. Resolution integrity
reconstructs the ledger from all retained candidates and critiques. A
replacement audit receives that complete ledger and emits exactly one
`MechanismRepairConstraintJudgment` per constraint. Each satisfied judgment
identifies the candidate stages or edges that semantically represent the
required content; deterministic code verifies those objects exist and retain
the constraint's evidence and predictions. Missing judgments, false grounding
references, and `unsatisfied` dispositions cannot produce acceptance.

## Data-Flow And Contract Diagram

```mermaid
sequenceDiagram
  autonumber
  participant U as User / Agent
  participant W as pt.workbench
  participant D as AcquisitionSessionStore
  participant R as Frozen result.json
  participant P as SourcePacket
  participant O as open_web_retrieval
  participant L as llm_client
  participant S as Artifact store

  U->>W: POST /api/acquisition-sessions
  W->>D: create_session(result path, packet path)
  D->>R: validate and hash exact baseline
  D->>P: validate question and build agenda
  D->>S: persist frozen session.json
  W-->>U: session + ranked target panel

  U->>W: POST /api/acquisition-sessions/{id}/retrieve
  W-->>U: queued
  W->>D: background retrieve_action
  D->>O: bounded provider query + fetch + extract
  O-->>D: every full record / typed failure
  D->>S: atomic session update
  U->>W: GET /api/acquisition-sessions/{id} until terminal
  W-->>U: candidates, provenance, full text, errors

  opt Preserve an earlier retained live candidate
    U->>W: POST /api/acquisition-sessions/{id}/candidates/carry-forward
    W->>D: source session ID + source candidate ID
    D->>D: require identical frozen result and hypothesis hashes
    D->>S: carried-forward attempt + immutable source lineage
    W-->>U: target-session candidate explicitly labelled carried_forward
  end

  U->>W: POST /api/acquisition-sessions/{id}/reviews
  W->>D: candidate-bound criteria + rationale + boundaries
  D->>S: append review; materialize admitted source
  W-->>U: admitted-source set

  U->>W: POST /api/acquisition-sessions/{id}/evaluate
  W-->>U: queued
  W->>D: background evaluate admitted-only corpus
  D->>D: recheck baseline and corpus hashes
  D->>L: structured extraction/testing/audit/mechanism/synthesis
  L-->>D: traced typed stages or loud failure
  D->>S: terminal evaluation or failure
  U->>W: GET /api/acquisition-sessions/{id} until terminal
  W-->>U: targeted-selection result + limitations
```

Typed contracts:

| Boundary | Input | Output | Failure behavior |
|---|---|---|---|
| `python -m pt` | source text, explicit reasoning/model policy, exact clean shared-client binding, optional `SourcePacket`, theories, priors | `ProcessTracingResult` with runtime provenance and hard deadline, `report.html` | fail before the first LLM call on stale/dirty dependency, missing policy, short text, invalid source packet, malformed LLM output, or invalid likelihood matrix |
| LLM pass boundary | prompt + Pydantic schema + run-scoped effort, justification, budget, timeout, and trace | Pydantic model from `pt/schemas.py` | fail loud through the selected shared-client hard deadline; no silent fallbacks |
| Pass 3 matrix orchestration | evidence, complete accepted rival set, cell/row bounds | exact recomposed likelihood matrix plus corpus-wide classifications/lineage | any chunk omits a hypothesis, exceeds its assigned rows, duplicates/omits evidence, or fails structured validation |
| Discriminator audit gate | exact raw `TestingResult`, extraction, accepted partition, inference mode | hash-bound `DiscriminatorAuditResolution` with exhaustive judgments and separate effective `TestingResult` | optional bounded re-elicitation is explicit; missing/stale coverage, mode mismatch, raw mutation, or incoherent accepted/rejected relations fail before absence/Bayes |
| Hierarchical dependence and Bayesian update | `TestingResult`, grounded source IDs, hypothesis IDs, priors | `BayesianResult` with claim/event/source/author effective-count summary | validation rejects missing vectors, unknown evidence, source mismatch, same-level overlap, cross-level non-nesting, malformed strengths, or any effective-count increase |
| Temporal mechanism assessment | extraction, rivals, testing, accepted discriminator audit | connected forward `MechanismTraceResult` whose every stage cites accepted evidence | unknown IDs, evidence-free stages of any status, isolated stages, backward/self edges, ungrounded asserted links, unresolved links without a missing test, or uncovered rivals fail loud |
| Independent mechanism audit | exact candidate DAG, extraction, frozen rivals/predictions, accepted discriminator audit; legacy replacement context or Plan 046 frozen defect inventory depending on route | legacy route: hash-bound `MechanismAuditResolution`; bounded route: discovery critique + frozen inventory + repaired candidate + closed-world verification | both paths fail on stale/unknown/strengthened content; bounded verification additionally rejects extra defect IDs, unresolved frozen defects, or protected-stage regression and never starts a second repair cycle |
| Frozen terminal publication repair | frozen pre-review result or prior round baseline, exact blocked central review, cumulative typed repair directives, and configured round limit | one separately persisted directory per round containing baseline, plan, candidate, independent audit, synthesis, and exhaustive final review; accepted round publishes without changing upstream evidence/testing/support | blocked partial audits are archived and re-audited against the preserved candidate; continuation resumes the latest complete round; exhausted rounds fail loud while retaining all work; the current maximum of three rounds is an operational safety bound, not an inferential rule |
| Segmented-document adapter | producer-owned `AtomicSourceDocumentV1` plus `DocumentSegmentationPlanV1` at an explicitly selected `onto-canon6` revision | strict `SegmentedSourceBundleV1`, exact-text `ExtractionWorkUnitV1` records, atom-backed source spans, and retained result summary | unavailable/unselected producer contract, digest mismatch, identity mismatch, omitted/duplicate/reordered atoms, rewritten text, unknown dependencies, schema drift, or input mismatch fails before extraction; segments and atoms never add evidence weight |
| Source coverage | `SourcePacket`, input text, `ExtractionResult` | `SourceCoverageReport` | unconfigured/missing/input-only sources become explicit coverage states |
| Audit | `ProcessTracingResult`, `report.html` | scorecard dict/text | claim-scope caps remain when unresolved source gaps exist |
| Workbench plan | `result_path`, `source_packet_path`, `max_targets` | JSON `{ok, plan}` | 400 JSON error when artifacts cannot load or validate |
| Workbench enrich | acquisition request + provider credentials | JSON `{ok, plan, retrieval, output_path}` | partial retrieval is recorded per hit; missing providers fail as JSON error |
| Acquisition session | baseline result + packet + target bound | strict `AcquisitionSession` with frozen hashes | missing/mismatched artifacts or inadequate partition fail before retrieval |
| Queued retrieval | session + declared action + provider bounds | immediate queued receipt; durable attempts and full candidates via GET | overlap rejected; worker failure becomes `retrieval_failed` with durable error |
| Candidate carry-forward | target session + prior source session/candidate IDs | copied candidate under a `carried_forward` attempt with immutable source lineage | baseline mismatch, unknown source, duplicate import, or terminal target session rejected |
| Candidate review | existing candidate + criteria + rationale + optional exact text boundaries | append-only review and optional `AdmittedSource` | fabricated candidate, missing acknowledgment, empty/noisy unbounded extraction, or duplicate admission rejected |
| Targeted evaluation | frozen session + admitted source IDs + model controls | queued receipt; `HeldOutEvaluationResult` via GET/artifact | zero admission, undispositioned retained candidate, changed baseline/corpus, incomplete prediction classifications, stage failure, or overlap fails loudly and persists terminal status |

## Backward Runtime Pass

Canonical acquisition create response:

```json
{
  "ok": true,
  "session": "AcquisitionSession with frozen baseline, plan, and empty ledgers"
}
```

Selector:

- `build_acquisition_plan()` ranks acquisition targets using current trace
  uncertainty: unresolved source gaps, damaging absences, sensitivity, and
  top-driver corroboration needs.

Evidence the selector reads:

- `SourcePacket.known_gaps`
- `SourcePacket.source_gap_dispositions`
- `AbsenceResult.evaluations`
- `BayesianResult.ranking`
- `BayesianResult.sensitivity`
- `BayesianResult.prior_sensitivity`
- `HypothesisPosterior.top_drivers`
- `ExtractionResult.evidence`

Offline or prior compiler outputs:

- prior pipeline run producing `result.json`
- source packet JSON with source classes, gaps, and dispositions
- report HTML as human review view
- optional `open_web_retrieval` cache under `output/open_web_cache`

Admission and inference rule:

- Search output remains a candidate. A review can admit a hash-bound selected
  source body only into the session's new-evidence corpus. Evaluation reuses the
  exact frozen hypotheses with a declared uniform reassessment prior and cannot
  exceed `targeted_selection_reviewed_evaluation`.
- Every retained candidate must be dispositioned before evaluation. Once a
  session is evaluated, retrieval, carry-forward, review, and reevaluation are
  terminally closed; a new evidence iteration starts a new frozen session.
- `/api/acquisition-plan` and `/api/enrich` remain compatibility endpoints for
  the old planning sidecar. They are not the canonical reviewed-evidence path.

## Current Cleanup Findings

Active architecture now has the three design-plan diagrams. Remaining cleanup
is intentionally not folded into this document:

- Plan 003 still has directional future slices that need per-slice refresh at
  gate time.
- Archive-era docs under `~/archive/process_tracing/` should not be treated as
  active architecture.
- Legacy phase docs describe older dashboard ambitions and are historical unless
  linked from the active plan.
