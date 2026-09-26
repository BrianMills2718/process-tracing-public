> **Public snapshot.** This repository is a single-commit public copy of a private development repository (`process_tracing` at `f3b339d`, 2026-09-26). Development history is kept private; some internal planning documents and data were removed.

# Automated Process Tracing

An AI-assisted research system for rigorous, auditable process tracing. It turns
a bounded source corpus into explicit causal questions, rival explanations,
source-grounded evidence tests, qualified temporal mechanisms, uncertainty, and
inspectable research artifacts.

This is **process-tracing methodology infrastructure**, not generic qualitative
coding and not an LLM summarizer. Historical domains in the repository are
benchmark/testbed families for the method.

> Fresh agent? Read [`docs/START_HERE.md`](docs/START_HERE.md) before changing
> code or interpreting old plan files.

## Current State

The repository has a mature source-to-report pipeline, exact source/provenance
contracts, independent discriminator and mechanism review, deterministic
support/sensitivity logic, durable governed `llm_client` execution, a
workbench/report surface, and retained single- and multi-case research programs.

The current engineering focus is **bounded semantic convergence**. Plan 046 is
merged and adds an opt-in mechanism-audit protocol:

```text
candidate
  -> one discovery audit
  -> frozen defect inventory
  -> at most one repair
  -> closed-world verification
  -> accepted | blocked
```

A Terra Medium canary on the retained four-document Romania failure class
completed the bounded path in 3 semantic calls after mechanism construction,
162,023 tokens, and $0.422632, resolving 9/9 frozen defects with no protected-
stage regression.

The bounded path is **not yet the normal default route**, and its single repair
still regenerates the whole mechanism rather than only what the frozen defects
name. [Plan 051](docs/plans/051_bounded_terminal_claim_repair_normal_route.md) is complete: the normal
route now repairs a blocked claim review with bounded surgical rounds. The current task is [Plan 050](docs/plans/050_targeted_repair_and_normal_route_bounded_audit.md):
targeted repair, then a reversible feature-flag/compatibility
integration into `pt.pipeline` and `pt.trace_host` with the legacy resolver kept as
rollback. See [`docs/START_HERE.md`](docs/START_HERE.md) for the full order.

## What The Pipeline Does

Depending on inference design, the single-case system can:

1. ingest source text with explicit source identity/provenance;
2. extract source-grounded actors, events, mechanisms, causal relations, and
   evidence;
3. specify or generate rival explanations and observable implications;
4. audit the rival space before stronger diagnostic claims;
5. elicit complete evidence-by-hypothesis appraisals and dependence lineage;
6. independently review proposed discriminating evidence against exact quotes;
7. evaluate source silence/absence only under explicit observability rules;
8. compute deterministic comparative-support and sensitivity diagnostics;
9. construct a forward temporal mechanism DAG with typed causal status;
10. independently audit mechanism stages/edges and, on the bounded path, repair
    at most once against a frozen defect set;
11. synthesize qualified conclusions, alternatives, limitations, and next tests;
12. render typed artifacts and a source-steppable report/workbench view.

A run may legitimately end `blocked`, `source_limited`, or `indeterminate`.
Failure to manufacture a decisive answer is not a pipeline defect.

## Inference Modes

The repository distinguishes research-design exposure rather than treating all
runs as clean confirmation.

- **Theory-first:** rivals/predictions are frozen before corpus evaluation.
- **Discovery/evaluation split:** different source sets own formulation and
  evaluation roles.
- **Exploratory full corpus:** the corpus helps formulate explanations; exposed
  evidence cannot then be presented as independent confirmation.

Numerical comparative support is experimental and design-dependent. Do not
interpret model-elicited likelihood magnitudes as calibrated probabilities that
a historical hypothesis is true.

## Quick Start

Python 3.12 and its standard `venv` module are required.

```bash
make bootstrap
make runtime-check
make check
```

Run through the governed runtime:

```bash
make run \
  INPUT=input_text/revolutions/french_revolution.txt \
  RUN_OUTPUT_DIR=~/projects/data/process_tracing/runs/example \
  PT_ARGS='--research-question "Why did the bounded outcome occur?"'
```

The runtime launcher validates the exact pinned `llm_client` worktree before
semantic execution. Keep API keys in the workspace secret mechanism; never put
secret values in commands, docs, fixtures, or committed configuration.

Useful controls include:

- `--research-question <text>` — freeze the outcome/question;
- `--inference-design <json>` — declare exposure mode;
- `--theories <path>` — pre-corpus theory material for theory-first designs;
- `--source-packet <json>` — bind source scope/custody;
- `--priors <json>` — typed prior specification;
- `--prediction-audit-model <model>` — independent discriminator judge;
- `--mechanism-audit-model <model>` — independent mechanism judge where the
  entrypoint exposes that option;
- `--max-budget <dollars>` — governed budget boundary;
- `--trace-id <id>` — stable observability lineage.

Durable evidence-producing runs should write under
`~/projects/data/process_tracing/`, not only an ignored checkout directory.

## Plan 046 Canary

The finite mechanism-audit path has a dedicated opt-in runner:

```bash
python scripts/run_plan046_bounded_mechanism_canary.py --help
```

Use it for bounded-audit regression/evaluation, not as evidence that the default
pipeline has already migrated.

Current canary evidence favors `gpt-5.6-terra` at Medium reasoning for the
mechanism judge role. A weak judge can converge by falsely accepting a bad DAG;
model/role choice must therefore be treated as part of method validation.

## Architecture At A Glance

```text
pt/
  source_packet.py                 source scope and custody
  source_coverage.py               deterministic source/evidence coverage
  schemas.py                       typed domain contracts
  llm.py                           governed semantic boundary via llm_client
  pass_extract.py                  source-grounded extraction
  pass_hypothesize.py              rival generation / theory materialization
  pass_partition.py                rival-space review
  pass_test.py                     evidence appraisal matrix
  pass_discriminator_audit.py      exact-quote discrimination review
  pass_absence.py                  source-silence / absence analysis
  bayesian.py                      deterministic comparative support/sensitivity
  pass_mechanism.py                temporal mechanism DAG producer
  pass_mechanism_audit.py          open-world mechanism critic
  pass_mechanism_repair_verify.py  closed-world frozen-defect verifier
  bounded_mechanism_audit.py       finite Plan 046 orchestration
  pass_synthesize.py               qualified analysis
  pipeline.py                      normal single-case orchestrator
  trace_host.py                    durable staged execution host
  workbench.py                     researcher/operator UI/API
  report.py                        human-readable report surface
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full contracts and
[`docs/SOTA_PLUS_TARGET_ARCHITECTURE.md`](docs/SOTA_PLUS_TARGET_ARCHITECTURE.md)
for target/end-state ideas.

## Research Testbeds

The repository deliberately retains diverse positive and negative evidence:

- **18 Brumaire / French Directory** — accepted source-entailment and theory-first
  lineage exemplar;
- **Romania professor corpus** — mechanism-convergence regression target;
- **ten-case revolution program** — multi-case/full-study/comparison testbed;
- **Portugal unfamiliar corpus** — exploratory neutralization, partition, and
  provider-failure evidence;
- **Russia exploratory case** — formulation/test circularity and mode-honesty
  negative control;
- **formal-record/source-silence cases** — absence/observability controls;
- **Council/Haitian lineages** — semantic-audit and terminal-review failure
  classes.

Do not hardcode production semantics around these cases.

## Validation Posture

Strong current evidence exists for engineering discipline, provenance,
replayability, negative controls, fail-closed behavior, and bounded mechanism
convergence on a retained real-case failure class.

Still missing for a general SOTA/PhD-quality claim:

- frozen multi-case expert/blinded benchmark;
- comparison with a strong unstructured-LLM baseline;
- ablations showing which methodological controls add value;
- stable judge false-positive/false-negative measurement;
- cross-case hypothesis/rival quality evidence;
- calibrated source-production/dependence models; and
- calibrated numerical likelihood magnitude.

See [`docs/VALIDATION.md`](docs/VALIDATION.md).

## Documentation Map

Read current state in this order:

1. [`docs/START_HERE.md`](docs/START_HERE.md) — canonical orientation and next
   bounded task.
2. [`docs/GOAL.md`](docs/GOAL.md) — current research/engineering objective.
3. [`docs/CURRENT_STATUS.md`](docs/CURRENT_STATUS.md) — current observed state.
4. [`docs/INITIATIVE_ROADMAP.md`](docs/INITIATIVE_ROADMAP.md) — outcome sequence
   and promotion gates.
5. [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — implemented boundaries.
6. [`docs/VALIDATION.md`](docs/VALIDATION.md) — evidence and claim ceiling.
7. [`docs/CONCERNS.md`](docs/CONCERNS.md) — unresolved project-level risks.
8. [`docs/plans/AGENTS.md`](docs/plans/AGENTS.md) — plan lifecycle/index.

Completed plan files are historical evidence, not current roadmap authority.

## Tests And Quality Gates

```bash
make check
```

The repository also has focused plan/contract tests, mypy checks, doc-code
coupling checks, reachability ratchets, Markdown-link validation, generated-agent
synchronization, and governed live canaries where a semantic boundary requires
behavioral evidence.

## Claim Discipline

Use the project today as evidence for method-aware AI engineering, computational
social-science workflow design, structured LLM systems, causal-research
provenance, and audit-oriented research automation.

Do **not** describe it as a validated autonomous historian, a calibrated causal
probability engine, a representative estimator of historical effects, or a
production intelligence platform.