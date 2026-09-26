# Plan 010 Targeted Source Evaluation Evidence

## Bounded Claim

The implemented workflow can freeze a process-tracing result before search,
retain live retrieval provenance and failures, require source-design review,
assemble an admitted-only corpus, and evaluate the unchanged rival set through
the normal structured pipeline. The completed result is a
`targeted_selection_reviewed_evaluation` conditional on one reviewed source
body. It does not establish historical truth, corpus completeness, random
confirmation, or publication-strength PhD argument quality.

## Live Acquisition

The canonical session is `acq_20260722_211147_f8d17f55_e9d957`; the final
evaluation is `eval_ad30960de7b5`. It freezes baseline result SHA-256
`f8d17f556a4142bfc50534e5382e862ef23473995a4f88306606275b422c0173`.

The useful source was first fetched live through Exa in source session
`acq_20260722_195512_f8d17f55_465624`, attempt
`attempt_960341d89c7d`, candidate `candidate_757a68eb472b0396fd41`.
Because later live search results changed, the final session used the explicit
carry-forward contract. Candidate `candidate_aa7c1655034543b2bec9` records the
source session, source attempt, and source candidate and is labelled
`carried_forward`, not newly fetched.

A separate live depth probe, `acq_20260722_202915_f8d17f55_bee244`, executed
all three declared query variants for both leading acquisition targets: six
attempts retained 18 candidates. Review found baseline duplicates, extraction
failures, or secondary material that did not satisfy the target. No candidate
was admitted. This is informative failed-search evidence, not a hidden success.

The admitted item is Helen Maria Williams's published Letter XXIII account of
18/19 Brumaire, reproduced by Fondation Napoleon. Review classified it as an
adjacent near-contemporaneous eyewitness account: Williams reports Saint-Cloud
events but was not an independent deputy and was favorable to Bonaparte. An
independent edition/transcription check remains pending.

Fallback extraction required exact structural boundaries:

- start: `LETTER XXIII. Revolution of the 19th of Brumaire.`
- end: `LETTER XXIV. Subject continued.`
- raw extraction SHA-256:
  `a5d443355604d76b2b299ae27408bc314511427cf5f8929320514c318e5b3c6d`
- admitted body SHA-256:
  `3e29e5d1fcf2d374107fff172f912a1ce691e59412681f3db4e8944b81c232db`

The boundary follows the document's letter structure and removes website
transport text and the sequel letter without selecting passages by hypothesis
direction.

## Corrected Live Result

| Measure | Observed result |
| --- | --- |
| Admitted sources | 1 source / 1 author / 1 narrated event lineage |
| Extracted evidence | 74 items; all attributed to `source_aa7c1655034543b2bec9` |
| Frozen predictions | 6; all classified exactly once under the correct owner |
| Dependence clusters | 23 items at rho 0.75; 25 at 0.78; 26 at 0.80 |
| Effective observations | Approximately 3.820 total under the design-effect approximation |
| Independent discriminator audit | Attempt 1 rejected both proposed 2x candidates; re-elicitation produced none |
| h1 | 0.225902; sensitivity 0.180647-0.277158; fragile; weakened |
| h2 | 0.453889; sensitivity 0.392864-0.514490; fragile; indeterminate |
| Residual | 0.320210; sensitivity 0.283484-0.359308 |
| Unresolved rival contrasts | h1 versus h2 has no accepted source-grounded 2x discriminator |

The dependence update uses
`k_eff = k / (1 + (k - 1) * rho)`. The previous implementation reversed the
design-effect direction and materially inflated correlated evidence; unit
controls and report parity now bind the corrected helper. The remaining flat
clusters do not model shared author/source/event dependence across clusters, so
the result remains explicitly fragile.

## Trace Inspection

All ten `llm_calls` rows for trace prefix `eval_ad30960de7b5` were inspected in
`~/projects/data/llm_observability.db`, including full prompts and structured
responses:

| Call ID | Stage | Latency |
| ---: | --- | ---: |
| 14383606 | extraction inventory 2 | 116.454 s |
| 14383637 | extraction inventory 3 | 123.280 s |
| 14384082 | extraction inventory 4 | 113.227 s |
| 14384106 | extraction structure | 63.009 s |
| 14386017 | extraction edges | 97.899 s |
| 14386114 | initial testing | 313.332 s |
| 14386131 | discriminator audit attempt 1 | 50.199 s |
| 14386388 | testing re-elicitation | 281.547 s |
| 14386391 | absence evaluation | 31.083 s |
| 14386625 | synthesis | 70.876 s |

Every call used model `codex`, finished with `stop`, had no recorded error, and
returned the expected structured shape. Initial and repaired testing both
contained 74 complete likelihood vectors, three disjoint clusters, and all six
prediction classifications. Audit attempt 1 returned two complete rejection
judgments; attempt 2 had no eligible candidates.

The Codex execution path recorded full content and latency but null token usage,
zero recorded cost, and no structured-attempt event rows. Cost is therefore
unknown, not zero. Several prompts repeated the full corpus and were roughly
0.5-0.84 million characters. Usage capture and prompt compaction are required
before repeated pilot-scale operation.

## Negative Controls And Repairs

Live operation found three defects that deterministic-only development had not
shown:

1. Fallback extraction included website transport text. Exact unique
   source-body boundaries and separate raw/admitted hashes now gate admission.
2. The original dependence formula let high-correlation clusters retain nearly
   raw item counts. The shared design-effect helper now decreases effective
   count monotonically as dependence rises.
3. Evaluation `eval_587fb4e6f810` omitted all six prediction classifications
   after discriminator re-elicitation. Runtime validation and the auditor now
   share a complete prediction-coverage check. That retained artifact scores
   F / 59; the corrected artifact scores A / 100.
4. Multi-query browser polling could stop between attempts, and queued jobs had
   a pre-start mutation window. Polling now waits for terminal session status;
   the server rejects carry, review, retrieval, or evaluation overlap.
5. Record-level parsing did not prove the complete session ledger was
   internally consistent. Cross-object lineage now validates on reload and on
   every atomic save; a corrupted candidate/attempt link fails deterministically.

The scores are structural contract audits only. Both audit outputs explicitly
report independent academic argument quality and historical truth as
`not_assessed`.

## Browser And API Verification

The canonical workbench ran at `http://127.0.0.1:8504`. Fresh Chromium contexts
loaded the evaluated session and standalone report at 1440x1000 and 390x844.

| Criterion | Observed result |
| --- | --- |
| HTTP and readback | Workbench, session API, result artifact, and report returned 200 |
| Result | Two frozen-hypothesis rows and the exact bounded status label rendered |
| Report completeness | 10 sections and all 6 prediction entries rendered |
| Responsive behavior | Document width equaled viewport width at both sizes; wide analytic tables scroll inside bounded wrappers |
| Source provenance on mobile | The long admitted-source row renders as labelled stacked fields rather than an inaccessible blank-height table |
| Review resumption | The saved disposition, rationale, criteria, boundary selection, and acknowledgment reappear; evaluated controls are disabled |
| Runtime | No console errors, page exceptions, or failed requests after the report received an inline empty favicon |

Visual snapshots are retained in ignored runtime output under
`output/plan010_browser/`: `workbench_result_desktop.png`,
`workbench_result_mobile.png`, `report_summary_desktop.png`, and
`report_summary_mobile.png`.

## Artifact Identity

| Artifact | SHA-256 |
| --- | --- |
| `session.json` | `d5907a7e0a6df92e384f4a4ac8a7a7a0c55994ddf18e90b23402109febda72f7` |
| `result.json` | `2ed45b1efe277d05d57f8bf9021a15c3e9ad4e9cf45ad0155a2067510a3fae8c` |
| `report.html` | `218b4a9677902d98e9a63d362f6832425da6f46357857782c133106a64a0b82c` |
| `evaluation_corpus.txt` | `8de02aea96ca56baae74b89fd73c8c5f6f1ac455edb36329a15958ea32c4219c` |
| Negative-control `result.json` | `0abc2a05f698cd373d53cc5ab79edc35c7a62f7c773148e79126f2c11d20b99d` |

## Residual Concerns

- The source is adjacent to, not a direct match for, the top correspondence and
  independent-deputy targets.
- One favorable published memoir cannot identify Bonaparte's unique necessity,
  pre-coup civilian design, or post-coup counterfactual office allocation.
- Cross-cluster author/source/event dependence is not yet modeled.
- Search was targeted and admission content-reviewed; selection is inspectable
  but not random.
- Source authenticity and transcription were reviewed from publisher context,
  not independently established.
- The next evidence iteration should prioritize direct pre-coup correspondence,
  independent deputy records, constitutional drafts, and post-coup allocation
  records rather than rerunning the same corpus.

## Verification Commands

```bash
PYTHONPATH=. python scripts/audit_result_quality.py \
  output/acquisition_sessions/acq_20260722_211147_f8d17f55_e9d957/evaluations/eval_ad30960de7b5/result.json \
  --report output/acquisition_sessions/acq_20260722_211147_f8d17f55_e9d957/evaluations/eval_ad30960de7b5/report.html
PYTHONPATH=. pytest -q tests/test_acquisition_session.py tests/test_workbench.py
make check
```
