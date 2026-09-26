# Plan 008 Corpus-Conditional Methodology Integrity Evidence

> **Superseded 2026-07-22 by Plan 009 audit.** The live run remains valuable
> trace evidence, but its methodology-certification claim is invalid. Pass 2 saw
> the complete extraction while exclusions depended on model-authored IDs, and
> the refinement producer returned predictions inside `sharpen_mechanism` that
> the applier silently discarded. The prior `100/100` was a structural
> scorecard result that did not test these boundaries; it is not an academic or
> PhD grade. Under the current contract this artifact is
> `legacy_unclassified`, `exploratory_post_selection`, and capped as incomplete.

## Claim

This record now supports only a historical implementation claim: the recorded
Plan 008 pipeline ran end to end and exposed the listed artifacts and trace
behavior. It does not support methodology certification, historical truth,
publication-strength source coverage, or broad generalization across cases.

## Fresh Live Runs

The canonical completed run used:

```bash
python -m pt input_text/source_packets/18_brumaire_source_packet.txt \
  --output-dir output/plan008_brumaire_20260721_live_z \
  --model gpt-5.6-terra \
  --partition-repair-model gpt-5.6 \
  --grounding-repair-model gpt-5.6 \
  --prediction-audit-model gpt-5.6 \
  --prediction-audit-attempts 2 \
  --theories input_text/theories/18_brumaire_rival_frameworks.txt \
  --source-packet docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json \
  --refine --max-budget 2.5 \
  --trace-id plan008-brumaire-live-z
```

An earlier otherwise identical run, `plan008-brumaire-live-y`, used a `$1.00`
maximum and failed loud at final refined synthesis after observed cumulative
cost reached `$1.0035`. It retained partition, discriminator, and refinement
sidecars but no resumable base result. This is negative evidence for concern
C-020; it was not relabeled as a successful run.

## Observed Trace

The completed trace occupies bounded `llm_calls.id` rows `13907928` through
`13909869` in `~/projects/data/llm_observability.db` for trace prefix
`plan008-brumaire-live-z`:

| Measure | Observed value |
|---|---:|
| Structured calls | 22 |
| Prompt tokens | 414,891 |
| Completion tokens | 73,841 |
| Total tokens | 488,732 |
| Observed cost | $2.216670 |
| Summed call latency | 598.136 seconds |
| Errors | 0 |
| Retries | 0 |

Full prompts and responses were inspected for all calls. The critical rows were:

- `13909828`: initial hypotheses h1/h2/h3;
- `13909830`: partition rejection of h1 versus h3;
- `13909832`: repair to h2 versus h4 while preserving structural instability
  as background inside h4;
- `13909834`: repaired partition accepted;
- `13909839`: base exact-quote audit rejected the Murat candidate;
- `13909842`: base Pass 3 re-elicitation flattened 6x to 1.4x and removed its
  prediction links;
- `13909848` and `13909851`: refinement and accepted refined partition audit;
- `13909855`: refined audit rejected the Lefebvre candidate;
- `13909859`: refined re-elicitation flattened 2x to 1.3x and removed its links.

The audit system prompt and each candidate prompt explicitly fixed the accepted
corpus, prohibited source-quality criticism, and rejected actual actor use as
proof of counterfactual necessity or non-substitutability. Responses matched the
persisted attempts and testing hashes.

## Behavioral Result

- Source coverage: 6/6 accepted sources, 72 evidence items, no unassigned item.
- Final rival partition: h2 personalist military conversion versus h4
  crisis-driven elite preemption with Bonaparte substitutable.
- Dependence handling: 14 clusters covering 47 items.
- Final semantic candidates: zero after two independently rejected candidates
  and bounded re-elicitation; all four attempts remain visible.
- Comparative ranking: h4 `0.477494` fragile, residual `0.314872`, h2
  `0.207635` fragile; rank unstable and prior-sensitive.
- Calibrated verdicts: h4 `indeterminate`; h2 `weakened`.
- Interpretation: coercive completion is observed, but the corpus does not
  identify Bonaparte's unique indispensability or prove a pre-fixed civilian
  design. The result recommends the opposite-prediction traces needed next.

The result therefore demonstrates honest corpus-conditional uncertainty rather
than manufacturing positive support from a weak ordinal lead.

## Historical Artifact And Invalidated Scorecard Output

| Artifact | SHA-256 |
|---|---|
| `result.json` | `ca7ba40d2dc31d45fd165b385de1612c79310d458c3b03849aa6c47f28f0aecf` |
| `report.html` | `1983b0abf8cbe77201ad4bdfd56da5a2ad266c1d54b39c1861de6a2154e3bbe5` |
| `pt_export_v1.json` | `072da99658551e79c869218de467a30fc697728dd3371b465b739854f7983c9b` |

The Plan 008 revision of `scripts/audit_result_quality.py` reported the following
values. They are retained only as historical output and are invalidated by the
exposure and refinement defects described above:

- Given-source grade: **A (100/100)**.
- Claim-scope grade: **B (82/100)**.
- Methodology integrity: **15/15**.
- Report surface: **100/100**.
- Claim-scope cap: unresolved high-priority private-correspondence gap.

The export reports methodology status `verified` and preserves the exact audit
attempts and hashes. The report was regenerated deterministically from the live
`result.json` after presentation fixes; no LLM output was altered.

## Browser Verification

The canonical host ran at `http://127.0.0.1:8502` via `python -m pt.workbench`.
Puppeteer exercised the actual host and live report:

| Criterion | Executed observation | Result |
|---|---|---|
| API parity | Real run creation persisted a run ID; an out-of-order Hypothesize action returned `stage 'hypothesize' requires completed extract stage` | PASS |
| No fixture leakage | Real mode hid every demo stage surface, showed `Not run`, and exposed no Brumaire fixture count before execution | PASS |
| Audit interpretation | Final state and all four audit/re-elicitation attempts rendered without claiming no LLM judgment occurred | PASS |
| Process graph | Canvas nonblank; full left-to-right dated DAG; 34 causal edges and one retained temporal/order warning | PASS |
| Inference graph | Three connected evidence nodes and both hypotheses rendered in a separate bipartite DAG | PASS |
| Isolated evidence | Full-audit mode and inventory retain isolated items; default hiding is labeled as a readability filter | PASS |
| Responsive layout | Workbench and live report had no document-level horizontal overflow at 375x812 and 1280x900 | PASS |
| Accessibility depth | Sidebar items gained button roles, tab stops, and Enter/Space activation; controls retained accessible labels/tooltips | PASS for PoC scope |
| Runtime | Intended external assets loaded; canvas pixel sampling was nonblank; exercised actions produced no unexplained UI error | PASS |

## Adversarial Review

**Charter:** PoC methodology decision; determine whether this result can support
the bounded given-corpus claim and merge the integrity slice. Review budget was
three blocker groups, with broader historical truth, source acquisition, and
cross-case calibration out of scope.

Observed blockers were fixed and replayed:

1. The inference graph collapsed onto one horizontal line. A separate readable
   evidence-to-hypothesis layout now renders both hypotheses and all visible
   driver nodes.
2. Cycles in extracted process relations caused an all-or-nothing layout
   fallback. The renderer now constructs a maximal acyclic temporal graph and
   retains rejected backward/cycle edges as explicit warnings.
3. The given-source critique told users to audit source quality. It now audits
   exact anchoring, temporal proximity, dependence, and rival-contrast bearing;
   source expansion remains in the separately labeled claim-scope section.

No unresolved validity blocker remains for the bounded PoC decision. The review
verdict is **proceed**.

## Residual Concerns

- C-020: costly failed runs need resumable stage checkpoints before pilot use.
- C-021: source genre and claim type need a two-dimensional weighting policy
  before publication-strength inference.
- C-022: base/refined trace suffixes should be disambiguated without breaking
  cumulative budget accounting.
- C-023: resolved 2026-07-22. The disconnected React/FastAPI prototype was
  reviewed and moved to the private archive with disposition
  `candidate-for-resurrection`; `pt.workbench` remains canonical.
- Cross-case/planted-case calibration and multi-model reviewer aggregation
  remain later validation work; they are not prerequisites for this honest
  indeterminate single-corpus readout.

## Verification Commands

```bash
PYTHONPATH=. pytest -q tests/test_pipeline_integration.py tests/test_view_renderer.py tests/test_workbench.py
PYTHONPATH=. python scripts/audit_result_quality.py \
  output/plan008_brumaire_20260721_live_z/result.json \
  --report output/plan008_brumaire_20260721_live_z/report.html
make check
```

Terminal deterministic result: `496 passed, 2 skipped`; mypy, LLM compliance,
Markdown links, architecture/doc checks, and AGENTS synchronization passed.
