---
status: current
owner: process-tracing
updated: 2026-07-22
plan: 012
---

# Plan 012 Evidence - Independent Mechanism Audit

## Certified Claim

Plan 012 prevents a fresh mechanism producer from certifying its own temporal
DAG. A separate structured LLM role reviews every stage and edge against the
accepted corpus, binds its judgment to the exact candidate hash, and can only
retain or weaken an edge. A directly observed material omission triggers
bounded full-DAG replacement and re-audit; unresolved material findings block
synthesis.

This certifies application of that contract to the supplied corpus. It does not
certify historical truth, completeness beyond the corpus, calibrated
disciplinary inter-rater reliability, or causal identification from temporal
order alone.

## Deterministic Evidence

- Final `PATH=/home/brian/projects/.venv/bin:$PATH make check`: 588 tests
  passed, two skipped, mypy passed for 48 source files, all 14/14 semantic
  passes used the governed LLM interface, Markdown links passed, and generated
  `AGENTS.md` synchronization passed.
- Positive controls cover complete acceptance and deterministic weakening.
- Negative/corruption controls cover missing, duplicate, and unknown judgment
  IDs; stale candidate hashes; forbidden edge strengthening; missing tests for
  unresolved edges; ungrounded or unknown-ID material stage revisions;
  endpoint-only findings mislabeled material; and terminal material omissions
  with no repair budget.
- Reconstruction controls prove that every attempt retains the exact candidate
  DAG, candidate hash, reviewer model, critique, and terminal correction
  lineage.
- Fresh result, export, report, acquisition, held-out evaluation, pipeline, and
  staged-host paths require an accepted final-hash resolution. Legacy results
  remain parseable but cannot pass fresh methodology readiness.

## Live Iteration And Failure Evidence

The first distinct-model capability probe failed loudly because the critic
returned a redundant `disposition=weaken` label with an unchanged substantive
status. The contract was corrected so the model supplies the substantive
`recommended_status`; deterministic code derives accept/weaken and still
forbids strengthening. The second probe succeeded.

The first full cross-model run,
`output/plan012_live_brumaire_crossmodel_v1`, also failed loudly. The critic
treated an unobserved decision point between existing stages as a material
omitted transition; after replacement it downgraded that concern but invented
a new material omission grounded only in endpoint and prediction evidence.
This exposed a methodology defect rather than a prompt-format defect.

The omission ontology was then made explicit:

- `directly_observed`: may be material only with accepted evidence IDs;
- `endpoint_only`: advisory acquisition finding;
- `prediction_only`: advisory prospective test;
- an unobserved causal bridge between existing stages must weaken that edge to
  `unresolved_link`, not create a material omitted graph element.

A focused live ontology probe,
`plan012-omission-ontology-probe-v1`, then returned three advisory findings and
no material omission.

## Successful Live Non-Mocked Run

Command:

```bash
PATH=/home/brian/projects/.venv/bin:$PATH PYTHONPATH=. python -m pt \
  input_text/source_packets/18_brumaire_source_packet.txt \
  --output-dir output/plan012_live_brumaire_crossmodel_v2 \
  --model gpt-5.4-mini \
  --mechanism-audit-model claude-haiku-4-5 \
  --theories input_text/theories/18_brumaire_rival_frameworks.txt \
  --source-packet docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json \
  --inference-design input_text/inference_designs/18_brumaire_theory_first.json \
  --trace-id plan012-live-brumaire-crossmodel-v2 \
  --max-budget 5
```

The 786.9-second run completed through normal `llm_client` paths with:

- 87 grounded evidence items across all six accepted source groups;
- three frozen hypotheses;
- seven temporally ordered mechanism stages and six terminal edges;
- one independent audit attempt by `claude-haiku-4-5`;
- all seven stages accepted;
- edges `e1`-`e5` accepted at their candidate status;
- edge `e6` deterministically weakened from `supported_causal_link` to
  `unresolved_link` because settlement and later legitimation are observed but
  the intervening mechanism is not directly traced; and
- three advisory omissions: the H3 crisis-closure contrast
  (`endpoint_only`), personalist conversion (`prediction_only`), and Lucien's
  brokerage role (`endpoint_only`).

The terminal candidate hash is
`91f8e7141ac1a73d13d6b191825611e8bdeb1ae95233333b98d29c3785c80ebf`;
the corrected final hash is
`b77513c3b11398f265acb519401ae3eadaa87492b0ea5aec643fae03eabea28a`.

Artifacts:

- `result.json`:
  `sha256:0c3ed21ad7408d421695f47ae0b8849a4a58d287e6647379d7d2ff688479c840`
- `report.html`:
  `sha256:3b53d4b81b1c8adda42a1357169a8fde52b4d09b67f8103b8b39b381651f4984`
- `mechanism_audit_resolution.json`:
  `sha256:2c57a7a0549dcdb5cb5534888b3e0b8cb0d20566238b5e227c5b37b2ef4cb677`

## Trace Inspection

The complete recorded inputs and outputs were inspected at the producer,
critic, resolver, and synthesis seams. Relevant terminal call records:

| Boundary | Call ID | Model | Recorded result |
| --- | ---: | --- | --- |
| mechanism candidate | 14570152 | `gpt-5.4-mini` | structured candidate; deterministic validation repair followed |
| mechanism repair 1 | 14570154 | `gpt-5.4-mini` | replacement still required one structural repair |
| mechanism repair 2 | 14570823 | `gpt-5.4-mini` | accepted seven-stage candidate |
| independent audit | 14572062 | `claude-haiku-4-5` | 248,394 prompt tokens; 6,251 completion tokens; one edge weakening; no error |
| synthesis | 14572068 | `gpt-5.4-mini` | consumed corrected DAG; no error |

The critic input contained the exact accepted corpus, frozen rivals and
predictions, accepted discriminator resolution, candidate DAG, and candidate
hash. The response covered every stage and edge exactly once. Synthesis
received the corrected DAG and retained an indeterminate, fragile comparison:
`h1=0.270810`, `h2=0.265933`, residual `0.248969`, and `h3=0.214288`.

The mechanism producer needed structured validation repair for duplicate or
underspecified fields. Those attempts are visible and fail-loud; they are not
independent semantic audit attempts. OpenRouter route-metadata lookup 404s
persisted, so recorded behavioral traces and token counts are usable but cost
must not be inferred as zero.

## Result And Browser Evidence

`make audit-result` reports:

- conditional analysis readiness: `100/100`;
- methodology contract coverage: `15/15`;
- report-surface score: `100/100`;
- broader claim-scope readiness: `82/100`;
- independent academic argument grade: not assessed; and
- historical truth: not assessed.

The claim-scope cap remains the unresolved high-priority absence of direct
private correspondence among principal conspirators.

Playwright verified the report and workbench at 1440x1000 and 390x844:

- accepted audit, candidate/final hashes, one correction, grounding labels, and
  all five audit tables were present;
- the report contained seven ordered stages and did not eagerly initialize the
  collapsed secondary evidence network;
- desktop and mobile had no page-level horizontal overflow after hash wrapping;
- the workbench audit had five visual tables and no console/page errors; and
- final screenshots were inspected at
  `output/plan012_live_brumaire_crossmodel_v2/ui/`.

Chromium DOM/contract checks passed, but screenshot capture failed even on a
blank page in the installed Chromium environment. The same Playwright checks
and screenshots completed in bundled Firefox; this is recorded as an
environment limitation, not silently reported as Chromium screenshot evidence.

The report also exposed a real CDN stall. External scripts now follow report
content, vis-network is pinned to jsDelivr, and the collapsed secondary network
initializes only when opened. C-041 retains the remaining standalone-export
risk.

## Adversarial Disposition

No blocker remains for the bounded Plan 012 claim. The live critic changed the
substantive output in the conservative direction, demonstrating that the stage
is not a decorative self-certification pass.

Remaining concerns:

- C-030: the 248,394-token critic prompt is too large for repeated pilot-scale
  operation and needs compact hash-bound context without losing citation access.
- C-033/C-036: dependence strengths and cross-classified trace production
  remain publication-strength methodology work.
- C-039: provider route/cost metadata remains incomplete.
- C-041: the report is not yet a fully standalone offline artifact.
- A second materially different corpus is still needed before calibrating
  critic precision, recall, or disciplinary agreement.

## Acceptance Disposition

R1-R10 in Plan 012 are satisfied for the corpus-conditional pilot claim. Plan
012 is complete. The next methodology slice should reduce prompt scale and run
the frozen critic contract on a materially different case before any general
SOTA+ or publication-strength claim.
