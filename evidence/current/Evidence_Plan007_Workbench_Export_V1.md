# Evidence — Plan 007 Workbench Export V1

**Observed:** 2026-07-15  
**Producer commit:** `ec9dc6249893d68ed2f736a52b47f2c73a06c360`
**Model:** `openrouter/openai/gpt-5.4-mini`  
**Trace ID:** `9b4d2380`

## Bounded claim

Process Tracing can project a real `ProcessTracingResult` into the strict,
versioned `pt_export_v1` artifact without exposing its raw likelihood matrix as
the public contract or relabeling comparative support as truth probability.
This evidence does not establish downstream workbench integration or general
methodological validity.

## Fresh run

```bash
PYTHONPATH=. .venv/bin/python -m pt \
  input_text/source_packets/18_brumaire_source_packet.txt \
  --output-dir output/plan007_brumaire_export_20260715 \
  --source-packet docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json \
  --research-question "Why did the French Revolution culminate in Napoleon Bonaparte's 18 Brumaire coup and the Consulate rather than a stable parliamentary republic, a revived Jacobin-dominated republic, or a royalist restoration?" \
  --theories input_text/theories/18_brumaire_rival_frameworks.txt \
  --refine \
  --model openrouter/openai/gpt-5.4-mini \
  --max-budget 1.0

make export-workbench \
  RESULT=output/plan007_brumaire_export_20260715/result.json \
  REPORT=output/plan007_brumaire_export_20260715/report.html \
  EXPORT_OUTPUT=output/plan007_brumaire_export_20260715/pt_export_v1.json

make audit-result \
  RESULT=output/plan007_brumaire_export_20260715/result.json \
  REPORT=output/plan007_brumaire_export_20260715/report.html \
  FOCAL_YEAR=1799
```

The pipeline completed in 270.9 seconds. It extracted 67 evidence records,
represented all six declared packet sources, and produced seven exported
hypotheses/support rows: six declared rivals plus the explicit residual.

## Exact artifacts

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `result.json` | `4d34665fdd43b1fdbfb99b2edb7d33e2e9a50690678f5367c5dd1077224c61a1` | 241,414 |
| `report.html` | `4a58215aa0f2cc7a14fa4a2f7bc49f366693ebe1c6ef91ddbfc044782254c343` | 679,735 |
| `pt_export_v1.json` | `b86c8f540305ba3282a395251afbf355fd78e9e6f7f8893ab728f28216677a1b` | 78,466 |
| `partition.json` | `194ea3a60d0e6b6dc40f1124718baa8646ff0a87327b237a3bc97d85f2b3f37c` | 5,756 |
| `refinement.json` | `1ce080aca35a875f6ca9c0a791f7f46af1c0ca0f4d786221a0dc23c408c863ba` | 584 |

Generated run artifacts remain ignored local output. The committed trace gate
at `evidence/current/plan007_workbench_export_trace_gate.json` retains the ten
recorded LLM calls, exact message/response hashes and contents, independent
source grounding, and the passing corruption negative control.

## Verification result

- `396 passed, 2 skipped`; the two warnings are the expected partition-review
  warning exercised by integration tests.
- Focused export/source suite: `18 passed`.
- Markdown links, LLM-client compliance, AGENTS synchronization, and
  `git diff --check` passed.
- Trace gate: all ten recorded stages passed structured-output, recorded-error,
  and source-context checks; its grounding detector also failed correctly when
  each independent source anchor was corrupted.
- Artifact audit: given-source grade `B (82/100)` and claim-scope grade
  `B (82/100)`.
- `make check` remains unreliable for the already documented `ISSUE-002`
  interpreter/mypy reasons. The plan used its explicitly authorized repo-local
  verification path rather than claiming that gate passed.

## Material caveats preserved by the export

- The hypothesis partition is `needs_review`; all six declared hypotheses were
  flagged as overlapping or absorptive.
- Two rival pairs (`h2`↔`h4`, `h2`↔`h5`) lack discriminators.
- One high-priority source gap remains unresolved: private correspondence among
  the principal conspirators.
- The leading comparative-support weight is fragile and remains a provisional
  within-case ranking, not a probability that the hypothesis is true.
