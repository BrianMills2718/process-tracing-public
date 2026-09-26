# docs

Maintained documentation for `process_tracing`.

## Active Top-Level Docs

- `INITIATIVE_ROADMAP.md` - canonical initiative outcomes, capability map,
  dependencies, critical path, claim ladder, and reset conditions.
- `CURRENT_STATUS.md` - canonical mutable status, live observations, active
  blockers, and current demo decision.
- `PROJECT_THEORY_AND_GOALS.md` - durable project thesis and goal rationale;
  current status and sequencing live in the roadmap/status pair.
- `WHITEPAPER_optimal_automated_process_tracing.md` - quality-optimal
  methodology paper.
- `BUILDPLAN_pragmatic_process_tracing.md` - pragmatic implementation plan and
  compromise record.
- `OUTPUT_QUALITY_RUBRIC.md` - grading rubric for generated `result.json` and
  `report.html` outputs.
- `ontology.md` - current analytic ontology and report-network semantics.
- `FUTURE_WORK.md` - superseded roadmap pointer retained to prevent stale use.
- `REVIEWER_WALKTHROUGH.md` - portfolio/reviewer orientation.
- `ARCHIVE_POLICY.md` - current policy for moving retired material out of
  `~/projects/` and maintaining OKF wiki logs.
- `EVIDENCE_POLICY.md` - current policy for keeping active evidence notes small
  and moving historical evidence to `~/archive/process_tracing/`.
- `DESIGN_PLAN_COMPLIANCE_AUDIT.md` - current audit of design-plan requirements,
  including required diagrams, contracts, runtime pass, and forward gates.
- `research/PROCESS_TRACING_SOTA_REVIEW_2026.md` - external SOTA map for
  process tracing, mixed methods, and LLM-assisted qualitative/causal work.

## Route By Question

- active implementation planning -> `plans/`
- SOTA/literature/research synthesis -> `research/`
- active deterministic verification -> `../tests/` via `make check`
- active implementation evidence -> `../evidence/current/`
- historical manual verification helpers ->
  `~/archive/process_tracing/raw/repo-historical-surfaces-2026-06-24/docs/testing/`
- historical validation benchmarks and checks ->
  `~/archive/process_tracing/raw/repo-historical-surfaces-2026-06-24/docs/validation/`
- historical evidence records ->
  `~/archive/process_tracing/raw/repo-historical-evidence-2026-06-24/`
- legacy sprint/status reports and superseded architecture analyses ->
  `~/archive/process_tracing/`

## Working Rules

- Keep this parent file at routing level only.
- Do not duplicate initiative status or sequencing outside
  `INITIATIVE_ROADMAP.md` and `CURRENT_STATUS.md`.
- Historical or superseded material belongs in `~/archive/process_tracing/`, not
  in new top-level docs files.
- Do not add a new top-level Markdown file unless it becomes one of the active
  docs listed above.
- When changing pipeline behavior, update the closest methodological or
  validation doc rather than adding loose status notes here.
