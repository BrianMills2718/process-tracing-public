# Plan 009 Inference Validity And Workbench Parity Evidence

## Bounded Claim

The observed theory-first run applied the repository's process-tracing contracts
to the accepted corpus with system-recorded exposure, complete same-corpus
refinement lineage, neutralized post-selection evidence, and explicit claim
limits. This does not establish historical truth, corpus completeness,
publication readiness, or cross-case generality.

## Live Run

The canonical non-mocked browser-driven run is
`run_20260722_143842_d4b1`, served by `python -m pt.workbench` at
`http://127.0.0.1:8503`.

| Observation | Result |
| --- | --- |
| Analysis / audit models | `gpt-5.6-terra` / `gpt-5.6` |
| Inference design | `theory_first`; theory SHA-256 persisted |
| Budget | `$2.50` maximum; `$2.2594` observed across 20 calls |
| Extraction | 18 events, 70 initial evidence items, 13 mechanisms |
| Rival formulation | 2 generated hypotheses; zero extracted evidence visible |
| Refinement | 1 new evidence item, 1 spurious edge removed, 2 hypothesis refinements |
| Final exposure status | `exploratory_post_selection` |
| Final update | h1, h2, and residual tied at `0.333333`; all 71 corpus items excluded from updating |
| Structural readiness | 100/100; methodology integrity 15/15 |
| Claim scope | 82/100 because high-priority private correspondence remains unavailable |
| Academic argument / truth | `not_assessed` / `not_assessed` |

The first live refinement attempt exposed a host-parity defect: the host omitted
the source-packet IDs and grounding-repair model when calling `run_refine`, so a
new exact quote could not be bound to its source. The host now forwards both
values, a focused regression test asserts them, and the resumed normal UI flow
completed with `evi_ref_01.source_id=source_f_bourrienne_memoirs`.

Final pre-landing review also closed a setup-parity gap: both CLI and host now
reject accepted source packets unless every candidate has a non-empty, unique
stable `source_id`. The host rejects the packet before creating a run directory.
The same review moved strict-extra validation onto the actual host request model
and verified that refinement can remove generation-visible evidence without
erasing exposure history or leaving dangling causal-edge support references.

## Trace Inspection

All 20 rows for trace prefix `run_20260722_143842_d4b1` were read from
`~/projects/data/llm_observability.db`, including full messages and responses.
The bounded call IDs are `14010599`, `14011187`, `14013084`, `14013088`,
`14013091`, `14013095`, `14013097`, `14013099`, `14013101`, `14013118`,
`14013442`, `14016307`, `14016342`, `14016366`, `14016384`, `14019035`,
`14019041`, `14019072`, `14019079`, and `14019094`.

- Every response parsed as the declared structured JSON shape; errors, retries,
  and validation errors were all zero.
- Hypothesis call `14013097` received the pinned research question, declared
  theory lenses, and `System-bounded hypothesis-generation evidence: []`. It
  received no extraction evidence IDs and returned only generated hypotheses;
  exposure IDs were subsequently assigned by the system.
- The initial testing call received all 70 extracted evidence items. The final
  testing call received the refined set of 71 items.
- Both refinement prompts contained allowed source IDs, enumerated source spans,
  extraction, hypotheses, Bayesian state, absence findings, and synthesis. The
  persisted transition binds the new quote to the source packet.
- The final synthesis received the neutralized one-third update and returned two
  indeterminate verdicts, matching deterministic persisted calibration.
- The focused negative probe submitted theory-first configuration without theory
  material through the normal UI and received `Theory-first inference requires a
  theory material path.` No run was created.

## Browser And API Evidence

Puppeteer drove normal UI controls against the real host, resumed the persisted
run after a browser/server interruption, exercised invalid input, opened the
generated report, switched Process, Inference, and Full audit graph modes, and
captured desktop and 390x844 mobile views.

| Criterion | Executed result |
| --- | --- |
| Host API | `/api/health` and persisted-run readback returned success |
| Resume | Visible Resume control restored the exact complete run |
| Configuration parity | Corpus, packet, theory, research question, inference mode, priors, models, attempts, budget, and refinement controls present |
| Process graph | Deterministic left-to-right temporal DAG rendered; canvas colored-pixel bounds `[68,100,1272,620]` |
| Inference graph | Correctly showed only h1/h2 and explicitly stated that no support edges were eligible; retained evidence remained available in audit/inventory views |
| Responsive | No document-level horizontal overflow at 1440x1100 or 390x844 |
| Runtime | No browser console errors, failed requests, or unexplained host errors |

Screenshots are retained under ignored runtime output at
`output/plan009_browser/`, including `report_desktop_final.png`,
`report_network_process_desktop_v2.png`,
`report_network_inference_final.png`, `report_mobile_v2.png`,
`workbench_complete_desktop_v2.png`, and
`workbench_config_mobile_final.png`.

## Artifact Identity

| Artifact | SHA-256 |
| --- | --- |
| `result.json` | `f8d17f556a4142bfc50534e5382e862ef23473995a4f88306606275b422c0173` |
| `report.html` | `89de40ef3797106baa47daa24903bdff12e7868e825a702e6b30209a880c06af` |
| `pt_export_v2.json` | `9c874f52ceba8fd791ae3b6d8688a21b320ad00d4ee8060bf68c6abf940cc270` |
| `audit.json` | `ef24a0336ae705e4fd9bfebd5f70c788c670e173f203f6ffef5b83392cf5677c` |

## Verification

Focused tests cover strict refinement variants, exposure invariants, source
rewrites, per-run budgets, V2 export, host configuration forwarding, and the
persisted running state. With the project venv active,
`make check` completed with 517 tests passed, 2 skipped, mypy clean across 43
source files, 100% real-LLM compliance, valid Markdown links, and synchronized
`AGENTS.md`. The seven warnings were expected outputs from partition-blocking
negative controls.
