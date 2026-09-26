---
doc_role: active_authority
authority: scoped
status: complete
created: 2026-07-25
---

# Plan 022 - Schema-Valid Frozen Terminal Recovery

**Status:** Complete; one-shot replay retained a structural failure  
**Type:** implementation  
**Class:** direct blocker  
**Profile:** PoC with LLM and runtime-state overlays  
**Priority:** Critical  
**Supersedes:** Plan 021 as executable direction; Plan 021 remains failure evidence  
**Blocked By:** The one authorized replay returned a domain-invalid unresolved stage; no second producer dispatch is authorized.  
**Blocks:** Plan 020 closeout, Plan 023, and the corpus-conditional SOTA gate

## Operator Contract

This plan is intentionally explicit for an implementation agent that should not
make architectural decisions implicitly.

1. Work only in a claimed linked worktree.
2. Execute one slice at a time. Update this plan and `docs/CURRENT_STATUS.md`
   after each slice before continuing.
3. Do not make a live LLM call during Slice 1.
4. Do not change the corpus, evidence, hypotheses, predictions, testing,
   discriminator audit, dependence groups, priors, Bayesian values, or source
   packet.
5. Do not retry a failed live call unless a later step in this plan explicitly
   authorizes it. For the one mechanism-producer dispatch, this means both
   `llm_client` transport retries and local schema-validation repair calls are
   zero; it must result in exactly one `call_llm` invocation.
6. Do not accept a report because it renders or passes `audit-result`. Every
   terminal semantic gate and the manual source-span review must pass.
7. If a stop condition fires, retain the exact artifacts, mark the slice
   blocked, and return to the roadmap. Do not improvise another repair.

## Outcome

Given the exact frozen Council baseline and the retained Plan 021 V2 structured
response failure, produce one current, schema-valid terminal result in which:

- a complete temporal mechanism DAG is accepted by the independent mechanism
  audit;
- synthesis is generated only from that accepted DAG and frozen numerical
  state;
- exhaustive central-claim review accepts every exact mechanism and synthesis
  span;
- the Plan 021 `stage_s2` unsupported qualification is absent as an observed
  proposition and appears, if still relevant, only as an unresolved edge or
  concrete missing test; and
- all fields outside the declared terminal seam retain their baseline hashes.

The target artifacts are `result.json`, `report.html`, terminal provenance,
complete `llm_client` trace/attempt evidence, and an immutable-field comparison.
The non-claim is historical truth, source adequacy, unattended repair
convergence, or general DeepSeek sufficiency.

## Exact Inputs

Resolve these paths before editing. If any path or digest cannot be established,
stop and update current status.

| Input | Required identity |
|---|---|
| Frozen baseline | `output/e2e/plan017-council-segmented-20260723T222736Z/result.json`; SHA-256 `ad49ca02b0baec8aa52d641ba71b093d0d9562c6a0037c44434f190ff97208e6`. |
| Repair constraint | `docs/plans/021_council_terminal_repair_constraint.json`; SHA-256 `69b0397b3f7af711ab5af357f0a171b20c236be266494a4211c450be77dd3aa3`. |
| Failed trace | `plan021-council-terminal-repair-v2-20260725T150000Z-mechanism`. |
| Failure artifacts | `output/e2e/plan021-council-terminal-repair-v2-20260725T150000Z/`. |
| Runtime | Exact revision in `config/llm_client_runtime.json`, proven by `make runtime-check`. |
| Model route | `openrouter/deepseek/deepseek-v4-flash`; no other route is authorized. |

## Target Traceability

| Target field/behavior | Required source/state | Owning operation | Contract/schema | Acceptance check |
|---|---|---|---|---|
| Complete mechanism payload | Retained failed response plus dynamic ID universe | mechanism producer | dynamic response model -> `MechanismTraceResult` | Every required field is present and validates; unknown IDs and extras fail. |
| Forward connected temporal DAG | Valid mechanism payload | deterministic integrity validator | `MechanismStage`, `MechanismEdgeAssessment` | Contiguous sequence, forward edges, no isolated stages, every hypothesis represented. |
| Corpus-bounded stage/edge meaning | Frozen evidence and predictions | independent mechanism audit | `MechanismAuditResolution` | Accepted final hash; no material or unsatisfied constraint. |
| Corrected `stage_s2` | Plan 020 V7 finding and frozen source evidence | producer + critic | `TerminalRepairConstraint` | No blocked qualification or paraphrase appears as observed fact. |
| Corpus-bounded synthesis | Accepted DAG and frozen deterministic artifacts | synthesizer | `SynthesisResult` | Correct LR/prior sensitivity direction and no imported historical premise. |
| Exhaustive terminal provenance | Exact mechanism and synthesis strings | inventory + central reviewer | `CentralClaimEntailmentReview` | Every non-whitespace span appears exactly once; all targets accepted. |
| Frozen upstream state | Baseline immutable hashes | terminal runner | `FrozenTerminalBaseline` | Byte/canonical hashes match for every immutable field. |

## Boundary Diagram

**Question:** where may this plan change state?  
**Abstraction:** terminal artifact ownership.  
**Arrow:** validated data or an explicit failure record crosses a boundary.

```mermaid
flowchart LR
    F[Retained failed response + validation issues] --> D[Failure classifier]
    B[Frozen Council baseline + field hashes] --> R[Terminal runner]
    D --> C[Corrected mechanism response contract]
    C --> T[Deterministic contract fixtures]
    T -->|pass| L[One authorized DeepSeek call]
    T -->|fail| X[Stop with local blocker]
    L -->|schema valid| V[DAG integrity validator]
    L -->|same structural class fails| X
    V --> A[Independent mechanism audit]
    A -->|accepted| S[Synthesis]
    A -->|material| X
    S --> Q[Exhaustive central-claim review]
    Q -->|accepted| O[Result + report + provenance]
    Q -->|blocked| X
    O --> H[Immutable-field comparison]
    H -->|exact| P[Plan 022 pass]
    H -->|drift| X
```

## Domain Rules

1. Missing structured fields are a contract failure, not evidence that the
   historical analysis is wrong.
2. A deterministic adapter may add only values that are semantically empty and
   explicitly defaulted by the canonical domain schema, such as an empty ID list
   or `null` optional date. It may never invent text, IDs, status, relationship,
   reasoning, summaries, endpoints, sequence, or evidence grounding.
3. Fields required for meaning must remain required in the LLM-facing schema.
4. Producer schemas forbid extras. Consumers may ignore future extras only at a
   separate durable consumption boundary; that rule does not weaken this
   producer.
5. The terminal runner may replace only `mechanism_trace`,
   `mechanism_audit_resolution`, `synthesis`, `central_claim_review`, and
   run-specific runtime/provenance fields already declared mutable.
6. A valid DAG is necessary but insufficient. The independent audit and
   exhaustive claim review remain blocking.
7. One new mechanism-producer dispatch is authorized after deterministic
   preflight. If it validates, one no-repair mechanism audit, one synthesis, and
   the bounded central-review calls may run in sequence. Each downstream call
   must use its declared retry bound and cannot reopen an accepted upstream
   stage.
8. A second mechanism-producer dispatch requires a new roadmap decision.

## Data Flow And Failure States

```mermaid
sequenceDiagram
    participant O as Operator
    participant Q as llm_client observability
    participant F as Failure fixture
    participant M as Mechanism producer
    participant V as PT validators
    participant A as Mechanism auditor
    participant S as Synthesizer
    participant C as Central reviewer
    O->>Q: query exact failed trace and selected structured attempt
    Q-->>O: raw/reference payload + complete validation issue paths
    O->>F: freeze minimal schema-failure regression
    F->>V: run positive/corruption contract tests
    V-->>O: pass or local blocker
    O->>M: one no-retry live request
    M-->>V: response or typed failure
    alt schema and DAG valid
        V->>A: candidate + frozen source context
        A->>S: accepted final DAG
        S->>C: exact terminal prose
        C-->>O: accepted result or blocking claim
    else same structural failure or invalid DAG
        V-->>O: retained failure; stop
    end
```

The terminal run must end in exactly one typed state:

| State | Meaning | Next action |
|---|---|---|
| `accepted` | Every terminal and drift gate passed. | Activate Plan 023. |
| `structural_blocked` | Provider response still cannot satisfy the response contract. | Stop; propose staged mechanism generation in a successor design. |
| `semantic_blocked` | Valid DAG failed mechanism or claim audit. | Stop; preserve exact finding and return to roadmap. |
| `runtime_blocked` | No semantically assessable response due to provider/client failure. | Stop; diagnose from retained trace, not model conjecture. |
| `drift_blocked` | A protected upstream field changed. | Stop immediately; repair the runner before any new LLM call. |

## Files In Scope

Expected files; do not expand this list without recording why in this plan.

- `pt/pass_mechanism.py`
- `pt/frozen_terminal_repair.py`
- `pt/prompts/pass_mechanism_trace.yaml`
- `scripts/repair_frozen_terminal.py`
- `tests/test_mechanism_trace.py`
- `tests/test_frozen_terminal_repair.py`
- `tests/fixtures/` for a minimized retained structural-failure fixture
- `docs/CURRENT_STATUS.md`
- `docs/plans/CLAUDE.md`
- `docs/plans/sota_plus_concern_register.md`
- `evidence/current/` for the completed live readout

Do not edit Bayesian, testing, extraction, source packet, or acquisition logic.

## Slice 1 - Retained-Failure Forensics

**Purpose:** identify the exact seven missing field paths and classify each
field before choosing a correction.

### Steps

1. Capture `git status --short` and coordination claims.
2. Run `make runtime-check`.
3. Query the exact trace through the governed `llm_client` runtime:

   ```bash
   python scripts/runtime/llm_client_runtime.py run llm_client traces \
     --trace-id plan021-council-terminal-repair-v2-20260725T150000Z-mechanism \
     --format json
   ```

4. Use the typed structured-attempt query API from the bound runtime to obtain
   the selected response reference/raw payload and all validation issue paths.
   Do not query SQLite with ad hoc assumptions if a typed query exists.
5. Write a minimized fixture containing only the structure needed to reproduce
   the same validation paths. Preserve hashes/references to the raw retained
   artifact; do not copy secrets or unrelated source text into the fixture.
6. Create a table in this plan's evidence note with columns:
   `field_path`, `received_value_or_absence`, `domain_required?`,
   `safe_default?`, `chosen_correction`, `reason`.
7. Add a test proving the current contract rejects the retained malformed
   payload for the exact expected paths.

### Decision rule

- If the seven exact field paths cannot be recovered from retained
  observability, stop as `runtime_blocked`. Improve failure projection before
  any new call.
- If any absent field requires semantic invention, keep it required and improve
  the response schema/prompt. Do not default it.
- If every absent field is explicitly optional/defaulted in the canonical
  domain model, implement a narrow structural normalization before canonical
  validation and prove it cannot populate semantic fields.
- If the payload reveals truncation or a materially incomplete graph rather
  than a seven-field omission, do not patch it. Activate the staged-generation
  contingency through a successor roadmap decision.

### Acceptance

- Exact missing paths and retained response identity are known.
- One regression test reproduces the observed failure.
- Every absent field has an explicit domain classification.
- No production behavior and no live provider state changed.

## Slice 2 - Contract Correction And Both-Sign Fixtures

**Purpose:** make the observed structural failure impossible or safely
normalizable without weakening semantic requirements.

### Steps

1. Change the smallest owning response contract in `pt/pass_mechanism.py`.
2. Keep dynamic `Literal` enums for every accepted evidence, prediction, and
   hypothesis ID.
3. Make semantically mandatory fields structurally required in the JSON schema.
4. If safe defaults are used, enumerate the exact permitted field paths in code;
   reject all other omissions.
5. Render a concise prompt reminder matching the schema. It must name the four
   required top-level fields (`stages`, `edges`, `established_summary`, and
   `unresolved_summary`) and state that legacy extraction fields (`events`,
   `mechanisms`, and `grounded_causal_edges`) are not valid response fields.
   Do not duplicate the full schema or add historical examples from Brumaire.
6. Add a terminal-only `validation_repair_attempts=0` (or equivalently named)
   parameter to `run_mechanism_trace`; retain the current bounded default for
   ordinary pipeline calls. Pass zero from the frozen-terminal runner. Reject a
   negative or Boolean value and prove a malformed response triggers exactly
   one `call_llm` invocation.
7. Add tests:
   - retained malformed payload follows the chosen correction path;
   - valid complete payload parses;
   - unknown ID fails;
   - extra field fails;
   - missing semantic text/status/endpoint/summary fails;
   - a defaulted field cannot add evidence, hypotheses, or predictions;
   - disconnected, backward, duplicate-index, and isolated DAGs fail;
   - terminal immutable drift fails before LLM dispatch.
7. Run focused tests and inspect the rendered schema.

### Commands

```bash
pytest tests/test_mechanism_trace.py tests/test_frozen_terminal_repair.py -q
python - <<'PY'
from pt.pass_mechanism import _response_model
# Use the existing test fixture constructors; print required field names only.
PY
```

Replace the inline inspection with a repository-native helper if one exists.
Do not commit a one-off script solely for printing schema.

### Acceptance

- Both-sign fixtures prove valid acceptance and corruption rejection.
- The exact Plan 021 failure class is covered.
- No domain invariant, ID closure, or `extra="forbid"` rule was weakened.
- An isolated code review finds no deterministic semantic invention.

## Slice 3 - Dry Run And Immutable Batch Freeze

**Purpose:** prove the exact live command can only change the terminal seam.

### Steps

1. Load the frozen baseline and constraint without an LLM call.
2. Record input SHA-256 values and all immutable field hashes.
3. Run the terminal CLI preflight/dry-run path. Add `--dry-run` only if the
   current CLI lacks a no-dispatch preflight; it must stop before `call_llm`.
4. Freeze the implementation batch: exact clean commit, runtime revision,
   model, reasoning effort, timeout, budget, input hashes, constraint hash, and
   command.
5. Run focused tests and `make check`.
6. Adversarially review the diff for:
   - broader repair budget;
   - hidden retry;
   - corpus-specific semantic code;
   - relaxed evidence/ID constraints;
   - silent fallback;
   - mutable upstream fields.

### Acceptance

- Preflight proves zero provider calls.
- `make check` passes, or unrelated pre-existing failures are recorded with
  evidence that focused changed-boundary checks pass.
- The exact live command and one-shot budget are frozen.
- Any code change after this point invalidates the batch and requires repeating
  this slice.

## Slice 4 - One Live DeepSeek Terminal Replay

**Purpose:** produce the accepted terminal artifact or a precise new blocker.

### Preconditions

- Slices 1-3 pass.
- Worktree and governed runtime are clean at their frozen revisions.
- Secret environment is loaded through the named interface without printing
  values.
- Output directory does not exist.

### Command shape

Use a new unique trace ID and output directory:

```bash
UTC="$(date -u +%Y%m%dT%H%M%SZ)"
RUN_DIR="output/e2e/plan022-terminal-recovery-${UTC}"
python scripts/runtime/llm_client_runtime.py run scripts.repair_frozen_terminal \
  --result output/e2e/plan017-council-segmented-20260723T222736Z/result.json \
  --constraint docs/plans/021_council_terminal_repair_constraint.json \
  --output-dir "${RUN_DIR}" \
  --trace-id "plan022-terminal-recovery-${UTC}" \
  --model openrouter/deepseek/deepseek-v4-flash \
  --reasoning-effort high \
  --model-justification "Canonical corpus-bounded terminal recovery route." \
  --llm-timeout 300 \
  --max-budget 0.2
```

Before execution, verify the actual module invocation accepted by the runtime
launcher. Do not alter semantics merely to make the command fit.

### Rules

- `num_retries=0` for the mechanism producer.
- No supervisor termination before the configured attempt deadline plus a small
  process-flush allowance unless observability proves the process is no longer
  making progress.
- Do not issue another provider call after any failure.
- Inspect the complete trace timeline and structured-attempt history before
  classifying the result.

### Acceptance

- Mechanism response is schema-valid and DAG-valid.
- Independent audit accepts the exact final DAG hash with all constraints
  satisfied.
- Synthesis completes.
- Every central claim target is inventoried and accepted.
- `require_publishable_result` passes.
- Immutable field hashes match.
- Result/report/provenance/completion artifacts and exact trace are retained.

Any failure produces one of the typed terminal states above and stops the plan.

## Slice 5 - Manual Review, Cleanup, And Handoff

1. Review every mechanism stage and edge against cited source spans and source
   standpoint.
2. Review every synthesis claim, LR-direction statement, and sensitivity
   statement against the exact deterministic artifacts.
3. Open `report.html`; verify temporal order, no isolated stages, causal-status
   labels, source links, and visible claim limits.
4. Run:

   ```bash
   make audit-result RESULT="${RUN_DIR}/result.json" REPORT="${RUN_DIR}/report.html"
   make check
   ```

5. Record observed cost from `llm_observability.db`; never estimate it.
6. Remove temporary debug code and unreferenced fixtures. Keep the minimized
   regression fixture and claim-specific evidence.
7. Update `docs/CURRENT_STATUS.md`, this plan, the plan index, roadmap evidence,
   validation posture, and concern register.
8. If accepted, activate Plan 023. If blocked, leave Plan 023 blocked and record
   the exact successor decision required.

## Observed Live Execution

**Run:** `plan022-terminal-recovery-20260725T213053Z` on 2026-07-25.

The exact frozen baseline and constraint passed no-dispatch preflight with the
pinned hashes and governed `llm_client` revision. The authorized mechanism
request used `openrouter/deepseek/deepseek-v4-flash`, `reasoning_effort=high`,
a 300-second deadline, `$0.20` maximum budget, `num_retries=0`, and
`validation_repair_attempts=0`.

The provider completed one native-schema attempt in 150.842 seconds for
observed cost `$0.006751962`. The selected receipt is logical call
`llmcall_fa48b07acc5d48f7b6240e453b81fcc5`, raw SHA-256
`a8031950c3e3c5f1f931bc25dfdc6a03534742ad186bf7861ed7c488cbe1ac23`, and
receipt digest `09a816b2f8abedbe3ece5e58c9a03c092d3a8410a4690347aa3fdf1730369d57`.
There was exactly one structured attempt and no recovery decision.

The response passed the dynamic producer schema but failed
`MechanismTraceResult` before DAG audit: unresolved `stage_s2` had no
`prediction_ids`, violating the canonical rule that an unresolved observed
stage must map to at least one prediction. The terminal state is therefore
`structural_blocked`; no mechanism audit, synthesis, central-claim review,
result, or report exists. Retained artifacts are in
`worktrees/plan022-terminal-integration/output/e2e/plan022-terminal-recovery-20260725T213053Z/`:
the provenance hash is `3c940e6ae2fa6f59aa3c63e44a6c6e2dc2b2550a80b9b9b4d05de24a598c2736`
and failure-record hash is `45fba7c1a283c429442205b25350403da19bf5985b5890301301bdcd6deae4c5`.

**Required successor:** make the LLM-facing mechanism-stage schema structurally
require at least one closed-ID `prediction_id` when `status="unresolved"`, add
the matching prompt rule and both-sign regression tests, then authorize a new
one-shot replay through a new roadmap decision. Do not reuse this plan's
dispatch budget.

## Completion Criteria

All boxes are mandatory:

- [ ] Retained structural failure is reproducible with exact missing paths.
- [ ] Correction is contract-level and covered by positive/corruption fixtures.
- [ ] One live no-retry DeepSeek mechanism call produced a valid DAG.
- [ ] Independent mechanism audit accepted the final hash.
- [ ] Synthesis and exhaustive central-claim review accepted.
- [ ] Frozen upstream and numerical hashes are unchanged.
- [ ] Exact live trace, cost, result, report, and provenance are retained.
- [ ] Manual source-span, numerical-direction, and report/DAG review passed.
- [ ] `make audit-result` and `make check` passed or truthful unrelated baseline
      failures are recorded.
- [ ] Current status and concern dispositions are updated.

## Disproof And Stop Conditions

Stop and return to the roadmap when any of these occurs:

- exact validation issues or retained response identity cannot be recovered;
- the observed response is materially truncated or semantically incomplete;
- the same structural failure recurs after the contract correction;
- a valid candidate fails the mechanism or central-claim audit;
- any immutable field drifts;
- success requires a second live dispatch, corpus-specific code, relaxed
  grounding, deterministic prose repair, or a larger semantic repair budget.

The likely successor for repeated structural failure is a separately designed
two-stage mechanism producer: first a closed-ID observed-stage inventory, then
closed-stage forward edges and summaries, followed by deterministic composition
into the unchanged `MechanismTraceResult`. That architecture is not authorized
inside this plan because the retained failure must first show it is necessary.

## Completion Claim

Completion licenses only: the frozen Council terminal state can be recovered
from the observed structural-output failure through an explicit, tested
contract and one bounded DeepSeek dispatch, while preserving all upstream
inference and passing independent semantic review. It does not license SOTA,
SOTA+, historical truth, or general automatic repair convergence.
