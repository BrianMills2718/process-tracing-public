---
status: current
owner: process-tracing
updated: 2026-07-22
plan: 011
---

# Plan 011 Evidence - Hierarchical Dependence And Mechanism DAG

## Certified Claim

Plan 011 implements and composes three bounded capabilities:

1. cell-bounded all-rival likelihood elicitation with exact deterministic
   recomposition;
2. ordered claim, event, source, and author dependence pooling; and
3. a typed forward temporal mechanism DAG that distinguishes observed sequence,
   supported causation, contestation, and unresolved links.

The live scorecard grades application of the declared methodology to the
accepted six-source corpus `A/100`. Broader historical/publication claim scope
remains `B/82` because direct correspondence among the principal conspirators
is still absent. Neither score certifies historical truth or substitutes for an
independent disciplinary review of the argument.

## Deterministic Evidence

- Final `PATH=/home/brian/projects/.venv/bin:$PATH make check`: 573 tests
  passed, two skipped, mypy passed for 47 source files, real-LLM compliance was
  8/8, Markdown links passed, and generated `AGENTS.md` synchronization passed.
- The only earlier aggregate-check failure was a shell-path mismatch that
  selected a global `mypy` without the installed `types-PyYAML` package; the
  governed project environment contains both packages and the final gate proves
  the branch itself is clean.
- Focused hierarchical-auditor regression passes and proves that the scorecard
  reads fresh `dependence_model.groups` rather than only the legacy flat
  `dependence_clusters` projection.
- Matrix controls prove the 60-cell/30-row bound, all-hypothesis vectors,
  exact evidence coverage after recomposition, and separate corpus-wide lineage.
- Negative controls cover unknown/duplicate vectors, malformed hierarchy,
  partial overlap, cycles/backward edges, dangling IDs, unsupported mechanism
  edges, stale discriminator hashes, and rejected terminal candidates.

## Live Non-Mocked Run

Command:

```bash
PYTHONPATH=. /home/brian/projects/.venv/bin/python -m pt \
  input_text/source_packets/18_brumaire_source_packet.txt \
  --output-dir output/plan011_live_brumaire_gpt54mini_v13 \
  --model gpt-5.4-mini \
  --theories input_text/theories/18_brumaire_rival_frameworks.txt \
  --source-packet docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json \
  --inference-design input_text/inference_designs/18_brumaire_theory_first.json \
  --trace-id plan011-live-brumaire-gpt54mini-v13 \
  --max-budget 5
```

The run completed normally in 644 seconds through `llm_client`. It produced:

- 82 grounded evidence items and exact coverage of all six packet sources;
- three frozen hypotheses, nine prediction classifications, and 82 complete
  likelihood vectors;
- 23 validated dependence groups in the fixed
  claim -> event -> source -> author order;
- an initial independent audit of 52 discriminator candidates, conservative
  compression of rejected rows, and a final hash-bound audit with 14/14 accepted
  candidates;
- two absence evaluations, neither treated as Bayesian input;
- six ordered mechanism stages and five forward edges: one observed sequence,
  two supported causal links, and two contested causal links; and
- ranking `h2`, `h1`, `H0_residual`, `h3`, with `h2=0.407335` and fragile,
  rank-unstable support.

Artifacts:

- `output/plan011_live_brumaire_gpt54mini_v13/result.json`
  (`sha256:54eb25f620a09efff658e6a7305384e545e3b336b3274bbc89177c9104ba3009`)
- `output/plan011_live_brumaire_gpt54mini_v13/report.html`
  (`sha256:b26ff5f0704f7e35e30e1e516ac909e9a5327eaac876c30ebbb4abb814403b49`)

## Trace Inspection

Inspection profile: full recorded inputs/outputs at each semantic seam; no new
certification LLM call. Every v13 call below ended with `finish_reason=stop` and
no semantic-call error:

| Boundary | Call IDs | Recorded evidence |
| --- | --- | --- |
| source-aware extraction | 14522740-14522759 | packet chunks and source IDs enter inventory/grounding; typed evidence exits |
| hypothesis formation and partition | 14522761-14522763 | extracted corpus and theory-first rivals enter; accepted pairwise contrasts exit |
| bounded testing matrix | 14522766, 14524663, 14524667-14524680 | each call retains all hypotheses and the corpus index; assigned rows exit as complete vectors |
| corpus-wide lineage | 14524684 | complete evidence/source index enters; classifications and dependence groups exit |
| independent discriminator audit | 14524687 | exact quotes, spans, rival mechanisms, and accepted prediction contrasts enter; 52 typed judgments exit |
| absence and mechanism | 14524689, 14524691 | accepted testing state enters; qualitative absences and six-stage/five-edge DAG exit |
| synthesis | 14526589 | Bayesian, diagnostic, mechanism, and source-scope artifacts enter; calibrated narrative/verdicts exit |

Negative live control: call `14468634` used the earlier monolithic Pass 3 path.
Its 102,997-character prompt produced truncated JSON and failed at response
character 92,866. The five bounded v13 matrix batches and separate lineage call
all completed, directly supporting the scale correction.

## Report And Browser Evidence

- `scripts/audit_result_quality.py` returns conditional methodology readiness
  `A/100`, claim-scope readiness `B/82`, and
  `optimal_given_accepted_sources`.
- The report presents the temporal mechanism DAG before the secondary
  force-layout extraction topology and states that left-to-right order is
  necessary but insufficient for causation.
- Playwright DOM/runtime checks at 1440x1000 and 390x844 found six stages, five
  edge rows, primary-before-secondary ordering, no page-level horizontal
  overflow, and no workbench console/page/request errors.
- The desktop lane now fits all six ordered stages at 1440 pixels; mobile stacks
  the stages and rotates connectors vertically. Headless Chromium screenshots
  were inspected at desktop and mobile widths.
- The workbench health endpoint returned HTTP 200, mechanism-page navigation
  activated correctly, and the default discriminator re-elicitation control is
  visibly `0`.

## Adversarial Disposition

No Plan 011 blocker remains for merging this bounded pilot slice. The report is
reviewable and conservative given the accepted corpus, but the following are
not solved and are not hidden by the score:

- C-020: costly stages are not resumable after a network or budget interruption.
- C-033: scalar dependence strengths are declared assumptions, not calibrated
  trace-production parameters and not hypothesis-specific.
- C-034: mechanism edge semantics remain corpus-conditional LLM judgments; an
  independent edge critic is still needed.
- C-036: real claim/event and source/author factors are cross-classified; the
  current source-scoped laminar approximation is not the end-state model.
- C-039: OpenRouter post-call metadata lookups returned 404, leaving route/cost
  metadata incomplete even though analysis responses and traces were recorded.
- Direct conspirator correspondence remains the highest-value source expansion
  before any publication-strength historical claim.

## Acceptance Disposition

R1-R13 in Plan 011 are satisfied for the bounded pilot claim. Public export
promotion and claims of general methodological superiority remain gated on a
second materially different live corpus, independent mechanism-edge critique,
and the deferred dependence calibration/cross-classification work.
