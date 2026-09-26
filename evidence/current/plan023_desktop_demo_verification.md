---
doc_role: verification_evidence
authority: scoped
status: accepted
created: 2026-08-01
updated: 2026-08-03
plan: 023
---

# Plan 023 Desktop Demo Verification

## Bounded claim

One governed desktop landing page offers a real upload/configure/run/review
workspace and direct access to the accepted Plan 020 demo. The completed demo
also derives a ranked next-evidence agenda from the same exact accepted result.
This evidence does not claim a fresh live-provider analytical replay, source
retrieval, mobile readiness, historical truth, or adequacy beyond the admitted
corpus.

## Frozen lineage

| Artifact | Retained authority | SHA-256 |
|---|---|---|
| `result.json` | `~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/result.json` | `5fe6fbdd78bf4f9b24b4aba7e9f69295f6210ac6d04e270feab2c048d8835459` |
| `report.html` | `~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/report.html` | `c5c1a11cd336bf74bcf733d857c840305766abc0bd9d9893d672b22ab8c856aa` |
| `report_plan023.html` with node-link DAG | `~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/report_plan023.html`, generated from the unchanged accepted `result.json` | `37952c42a1fc98b28d8a048a36db8c0bae8484d2ea7e9f3f13482893af76bf64` |

The first browser pass copied these artifacts into an ignored branch-local
directory because the artifact server was repository-rooted. Canonical
reconciliation removed that custody defect: demo artifacts are now served from
the durable data root, and workbench uploads, runs, acquisition sessions, and
retrieval cache also default there. The original report remains frozen; the
governed Plan 023 report is reproducibly regenerated from the exact accepted
result by the current renderer.

### 2026-08-03 canonical custody recheck

On the reconciliation candidate, the governed server exposed the accepted demo
directly from the durable data root. Fresh Chromium 1234 at `1440x900` loaded
the root landing, reported no horizontal overflow, enabled the completed-demo
control, opened it by keyboard, and rendered the accepted report at the
absolute artifact URL. Browser console errors and failed requests were both
empty. The served report SHA-256 was
`4050812246ed308322a805d9661f7a0942be5be230ab9c6d5efdc3e955d52dc2`.
The inspected landing screenshot is retained at
`~/projects/data/process_tracing/ui-verification-20260803-landing.png`.

The full repository gate after the custody repair passes 769 tests with 3
skips, MyPy across 52 source files, 14/14 LLM-interface checks, Markdown links,
and generated-agent synchronization. Focused workbench, acquisition-session,
and launcher checks pass 50/50. This recheck proves the changed durable demo
read path and its browser entry; the prior full desktop flow evidence below
continues to own unchanged upload/configure/stage and graph-mode interactions.

### 2026-08-03 approved stakeholder UI repair

The approved UI review changed hierarchy and execution safety without changing
the accepted analysis bytes. The governed report now opens on the independently
reviewed 18-stage/18-transition mechanism; Process, Inference, and Full audit
remain available on the same canvas. The 158-claim reviewer assessment and full
mechanism audit are collapsed behind explicit disclosures, a compact section
navigation and report landmarks are present, and the interpretation guide now
follows rather than displaces the graph. The rendered document height fell from
approximately 23,600 pixels to 9,800 pixels at the required viewport.

The new-run form now keeps the aggregate run budget visible. Governed creation
persists the effective default model and requires a positive cap. Every staged
call receives a slash-delimited descendant trace and the run ID as its shared
`llm_client` budget scope. Before full execution, a native dialog shows the
effective model, 11 remaining stages, multi-call and retry exposure, configured
repair limits, and the `$0.30` aggregate admission cap. The dialog explicitly
states that the shared client blocks new calls at the cap while an already
in-flight provider call can settle above the remaining balance.

Fresh Chromium 1234 at `1440x900` exercised the accepted demo and a synthetic
new-run flow against an isolated disposable data root. It uploaded and persisted
the synthetic document, created and read back run
`run_20260803_213437_8ef5`, opened the confirmation with focus on Cancel, then
cancelled. Zero stage requests were dispatched; all analytical stages remained
unstarted; console, page, failed-request, and server error counts were zero. No
provider call occurred. Retained screenshots are under
`~/projects/data/process_tracing/ui-verification-20260803-stakeholder-repair/`.

The unchanged accepted result still passes 100/100 analysis readiness, 15/15
methodology coverage, 100/100 report-surface safety, and the declared 82/100
broader claim-scope cap. The full repository gate passes 769 tests with 3 skips,
MyPy across 52 source files, 14/14 LLM-interface compliance, Markdown links, and
generated-agent synchronization.

### 2026-08-03 accessible tooltip coverage

The workbench and governed report now explain unfamiliar actions, stage names,
model and budget controls, report disclosures, graph modes, graph filters, and
fit/zoom controls without changing their behavior. Workbench explanations use a
single reusable tooltip that opens on hover or keyboard focus, exposes the same
copy through `aria-description`, dismisses with Escape, and prevents incidental
pointer movement from replacing a keyboard-focused explanation. The report
uses Bootstrap's hover/focus tooltip behavior and closes any prior tooltip
before opening another.

Fresh Chromium 1234 at `1440x900` observed descriptions on all 82 workbench
buttons, inputs, selects, textareas, summaries, and stage-navigation items, and
all 41 report buttons, inputs, selects, textareas, and summaries. The flow
focused the landing action, budget field, Partition stage, Process graph mode,
and isolated-node filter; switched Process and Reviewed graph modes; dismissed
with Escape; and recorded zero console, page, and failed-request errors. No
provider call occurred. Screenshots and exact browser evidence are retained in
`~/projects/data/process_tracing/ui-verification-20260803-tooltips/`.

## Actual desktop observation

The governed runtime served `http://127.0.0.1:8502` and a fresh Playwright
Chromium context used viewport `1440x900`. The browser test exercised the
actual HTTP server, DOM, Bootstrap collapse behavior, workbench JavaScript, and
acquisition-session API.

Observed results:

- health and accepted report returned HTTP 200; `../CLAUDE.md` artifact
  traversal returned HTTP 400;
- the initial served report SHA-256 matched the frozen original report hash;
- report displayed all 18 ordered mechanism stages and the accepted 158-claim
  terminal review;
- secondary evidence topology expanded and rendered a nonblank network;
- keyboard `Enter` on `Source Evaluation` opened the real acquisition page;
- freezing the accepted result and canonical source packet created four ranked
  targets without retrieval or an LLM call;
- persisted session `acq_20260801_214820_5fe6fbdd_1e2eec` reloaded through the
  API with the exact frozen result SHA-256;
- report and workbench had no document-level horizontal overflow;
- browser console errors, page errors, and failed requests: zero.

### Stakeholder-corrected primary DAG

The initial report's primary mechanism view was a horizontally scrolling card
lane rather than a readable directed node-link graph. The corrected governed
report was exercised through the actual localhost artifact route in fresh
Chromium at `1440x900`:

- the adapter and rendered canvas contained exactly 18 stable stage nodes and 18
  stable directed transition edges from the accepted `MechanismTraceResult`;
- a deterministic three-row chronological layout kept every node label readable
  while retaining the long-range unresolved branch;
- the adapter and legend distinguish observed sequence, supported causation,
  contested causation, and unresolved transitions without relying on color
  alone; the accepted graph visibly exercised sequence, contested, and
  unresolved styles, while the supported style is covered by the adapter test;
- normal canvas clicks selected stage `s10` and contested edge `e10`, and the
  inspector exposed their exact evidence and assessment;
- fit and zoom controls worked, while the prior text timeline, edge table,
  independent audit, and secondary evidence topology remained reachable; and
- the browser produced no console errors, page errors, or failed requests.

The accepted `result.json` SHA-256 remains
`5fe6fbdd78bf4f9b24b4aba7e9f69295f6210ac6d04e270feab2c048d8835459`.
Only report presentation changed.

### Stakeholder-corrected root flow

The initial handoff left `/` on a historical static stage shell. Stakeholder
inspection correctly rejected that as neither a completed-run demo nor a clear
way to start a new run. The corrected root was re-exercised in a fresh Chromium
context at `1440x900`:

- the first screen offered exactly `Run your own analysis` and `Open completed
  demo`, with the new-run cost boundary and read-only demo lifecycle visible;
- the completed-demo action opened the accepted report and rendered all 18
  temporal stages; both landing choices activated with keyboard `Enter`;
- a synthetic `.pdf` upload returned HTTP 400 and displayed the validation
  error; this expected request failure was the only browser error signal during
  the negative case;
- a real `.txt` upload was uniquely persisted through `POST /api/uploads` with
  character count and SHA-256 visible;
- `Create Run` persisted the uploaded path, exploratory inference design,
  the then-current `0.30` budget field, and `extract` as the next stage;
- the UI then exposed `Run Full Analysis`, individual stage controls, terminal
  `Review & publish`, report opening, and run resume;
- returning Home restored the two-choice landing in the same browser context;
- after the expected negative upload was dispositioned, no unexplained console
  or page errors remained; and
- the landing and new-analysis workspace had no document-level horizontal
  overflow.

The browser did not click `Run Full Analysis`, because doing so would dispatch a
new paid LLM lineage rather than verify only the UI. The repository integration
test executes the same ordered run/stage/report API contract with controlled LLM
operators, including terminal claim review.

The four targets address: private planning/intent and coalition bargaining; an
independent h2-versus-residual discriminator; independent Council eyewitness
accounts; and independent corroboration for top-driver evidence.

## Contract and parity

| User action | Core/API owner | UI owner | Artifact/evidence | Result |
|---|---|---|---|---|
| Inspect accepted terminal analysis | artifact server | report link/artifact URL | frozen `report.html` | pass |
| Inspect temporal mechanism and source limits | report renderer | primary report sections | 18 reviewed stages, accepted audit | pass |
| Audit retained extracted relations | report renderer | secondary expandable topology | 156 nodes, 74 edges; isolated evidence retained | pass |
| Build next-evidence agenda | acquisition planner and session store | Source Evaluation / Freeze | four frozen targets | pass |
| Resume exact agenda | `GET /api/acquisition-sessions/<id>` | Session ID / Resume | result hash and target set retained | pass |
| Retrieve or admit new evidence | acquisition runtime | Search/review controls | intentionally not exercised | out of scope |
| Regenerate accepted analysis | governed LLM pipeline | stage controls | immutable accepted lineage | out of scope |
| Upload a new document | `POST /api/uploads` + typed validation | Run your own analysis | unique local text path + SHA-256 | pass |
| Configure/create a run | `POST /api/runs` + `TraceRunRequest` | New Run | persisted run and setup state | pass |
| Confirm aggregate cost exposure | shared `llm_client` budget scope + persisted run policy | Confirm full analysis dialog | effective model, remaining stages, repairs, aggregate cap | pass; cancellation dispatched zero stages |
| Execute a full new analysis | ordered stage run endpoints | Run Full Analysis | stage artifacts then accepted report | controlled integration pass; live provider not redispatched |

## Verification gates

- `tests/test_workbench.py`: 18 passed after the landing/upload correction.
- `make audit-result`: analysis readiness 100/100, methodology 15/15,
  report-surface safety 100/100, broader claim scope 82/100 because the declared
  source packet still has an unresolved high-priority private-correspondence
  gap.
- `make export-workbench` produced `pt_export_v2` with SHA-256
  `61600c2692360024b07a28d34bc3d722010344738ffd5415ec3480a3e742bbe5`.
- Full repository gate: 761 passed, 3 skipped; MyPy passed across 52 source
  files; LLM-interface compliance passed 14/14; Markdown links and generated
  agent synchronization passed. The `make check` wrapper itself overwrites
  `PYTHONPATH` with `.` and could not import the sibling `open_web_retrieval`
  source checkout, so the same commands were run directly with
  `open_web_retrieval/src` on `PYTHONPATH`.

## Preliminary S1-S12 disposition

S1-S10 pass under the exact frozen Plan 020 lineage and the 100/100 artifact
audit. S11 passes for retained lineage and inspectability; this plan deliberately
does not claim a fresh replay. S12 passes for the user-required desktop viewport:
the primary temporal account is readable, caveats remain adjacent to the
conclusion, the secondary topology remains inspectable, and report/agenda hashes
agree. Mobile is not assessed by explicit user direction.

## Reviewer starting state

From the canonical repository, start the governed server:

```bash
cd ~/projects/process_tracing
make workbench WORKBENCH_PORT=8501 \
  PYTHON=~/code/active/llm_client/.venv/bin/python \
  PYTHONPATH=~/code/active/open_web_retrieval/src
```

Open `http://127.0.0.1:8501/`, then:

1. Open the accepted report and read `Established within the accepted corpus`
   beside `Still contested or unresolved`.
2. Inspect the default 18-stage Reviewed mechanism; use Process, Inference, or
   Full audit only for extraction-level and update-level audit.
3. Open Source Evaluation, freeze four targets from the accepted result, and
   inspect why private correspondence is the highest-priority source gap. Use
   `~/projects/data/process_tracing/plan020-openrouter-luna-native-repair-20260731ao/result.json`
   as Completed result and
   `docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json` as Source packet.
