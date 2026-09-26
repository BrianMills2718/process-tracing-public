# DeepSeek V4 Flash Process-Tracing Probe

## Decision

DeepSeek V4 Flash is **not certified as a blanket model for the process-tracing
pipeline**. It is directly runnable and promising for bounded structured
extraction, but the live vertical run exposed both methodological and
operational failures before diagnostic testing completed.

This decision is corpus- and architecture-conditional. It does not claim that
the model is generally incapable of process tracing.

## Configuration

- Route: `openrouter/deepseek/deepseek-v4-flash`
- Capability trace:
  `deepseek-v4-flash-pt-capability-20260724T042634Z`
- Vertical trace:
  `deepseek-v4-flash-pt-e2e-20260724T042716Z`
- Corpus: `input_text/benchmark/confound_planted.txt`
- Theory lenses: `tests/e2e/fixtures/veldora_rival_theories.txt`
- Inference design: `tests/e2e/fixtures/theory_first.json`
- Comparison result:
  `output/e2e/plan017-source-pooling-probe-20260724T021838Z/result.json`
- Segmented-source producer revision:
  `75963cc4fdb0208e0108947e6b156a8d9895b648`

The vertical test assigned DeepSeek V4 Flash to every model role. The
pre-registered sufficiency gate required a complete non-mocked run, no
provider/schema fallback, accepted partition/discriminator/mechanism gates,
calibrated synthesis, and a passing methodology audit.

## Capability Result

The direct structured-output probe returned the requested typed object in
10.8 seconds through `native_schema`, with no cache hit, retry, fallback,
validation error, or provider error.

This certifies only direct execution of a small native-schema contract. It does
not certify analytical quality or pipeline composition.

## Vertical Result

Four live calls completed:

| Task | Model latency (s) | Cost (USD) | Result |
|---|---:|---:|---|
| Hypothesis formulation | 33.217 | 0.000767 | Structurally valid |
| Extraction inventory | 40.879 | 0.001427 | Structurally valid |
| Evidence edges | 61.016 | 0.001772 | Structurally valid |
| Partition audit | 95.287 | 0.000646 | Gate passed |
| **Total completed** | **230.399** | **0.004613** | 4 calls |

The four calls had zero retries, validation errors, cache hits, or recorded
provider errors. They used 14,336 prompt tokens and 12,011 completion tokens.

The next call, diagnostic testing over 13 evidence items and three hypotheses,
did not return after more than 15 minutes. The run was stopped. The traceback
showed the process blocked while reading the OpenRouter response body, not in
local schema validation. No terminal diagnostic record, `result.json`, or
`report.html` exists for this run.

The client also warned that its requested 180-second call timeout was disabled
by policy. That configuration amplified the operational failure but does not
explain the independent analytical defects below.

## Analytical Audit

### Unsupported hypothesis particulars

The theory-first stage had not seen the corpus and should have operationalized
the supplied theory lenses without inventing case facts. DeepSeek introduced:

- a severe harvest failure specifically in **1846**;
- a **10,000+ participant** protest threshold;
- a requirement for fiscal deficits over **at least 2–3 years**; and
- detailed event sequences, such as orders to fire and seizure of buildings,
  that were not supplied by the theory lenses.

These details can create false disconfirmation or confirmation. The GPT-5.4
comparison expressed timing, sequence, actor-reason, and quantitative
predictions without fabricating case-specific dates or arbitrary thresholds.

### Internally inconsistent partition judgment

The partition summary stated that H3 could absorb H1 and H2 as channels and
called this an absorptive risk. The corresponding pairwise records encoded
`absorptive_concern: false`. A structurally valid object therefore disagreed
with its own substantive rationale at a methodology gate.

### Extraction granularity

DeepSeek extracted 13 evidence items versus 18 in the GPT-5.4 comparison. Much
of the difference was reasonable consolidation, but some consolidation crossed
claims that should remain separately auditable:

- Arkov's rejection of separation and his fortnight timing claim became one
  item;
- inability to determine direction and perfect confounding became one item;
- the October transfer and the joint-pressure antecedent became one item; and
- the general statement that defecting commanders cited both pressures was not
  retained as its own evidence item.

The extraction is useful, but it does not yet demonstrate the atomic coverage
needed for downstream dependence and discriminator auditing.

## Bounded Conclusion

Observed strengths:

- exact configured route is callable;
- native structured output works;
- early-stage calls were inexpensive;
- extraction remained quote-grounded; and
- the model composed through extraction, edge generation, and a partition
  response without schema repair.

Disqualifying evidence for blanket use:

- unsupported particulars contaminated the frozen theory-first design;
- a gate's typed flags contradicted its prose reasoning;
- evidence was under-segmented for the downstream audit contract; and
- the first diagnostic matrix call failed to terminate within a practical
  bound.

## Role-Specific Hybrid Test

Trace:
`deepseek-v4-flash-extraction-hybrid-20260724T051006Z`

Artifacts:

- `output/e2e/deepseek-v4-flash-extraction-hybrid-20260724T051006Z/result.json`
- `output/e2e/deepseek-v4-flash-extraction-hybrid-20260724T051006Z/report.html`

The hybrid used DeepSeek V4 Flash only for extraction inventory and edge
production. GPT-5.4 handled frozen hypothesis formulation, partition review,
diagnostic testing, discriminator audit, absence, mechanism production and
audit, and synthesis.

The run completed live in 1,248.3 seconds:

- 2 DeepSeek calls completed in 48.539 seconds of recorded model latency for
  $0.003348, with no retries or validation errors;
- 8 GPT-5.4 calls completed in 1,047.716 seconds of recorded model latency,
  with no retries or validation errors;
- all 11 extracted evidence items were vectorized in five dependence groups;
- the discriminator audit rejected and deterministically compressed four
  overstrong rows;
- H3 remained a fragile comparative leader at 0.412, close to the GPT-5.4
  reference's 0.397;
- one of three rival pairs had no accepted discriminator;
- the mechanism audit accepted a five-stage, five-edge DAG after weakening two
  edges; and
- the artifact audit scored 82/100 corpus-conditional readiness, 78/100 broader
  claim scope, and 15/15 methodology contract coverage.

### Hybrid extraction audit

The hybrid extracted 11 items versus 18 in the GPT-5.4 reference. It preserved
most substantive content, but failed the predeclared atomic coverage gate:

- it merged the historiographical rivalry and simultaneous-hardship
  observations;
- it merged Arkov's compound-event judgment, rejection of separation, and
  fortnight timing claim;
- it merged joint pressure before the outcome with the perfect-confounding
  conclusion;
- it omitted the explicit claim that causal direction cannot be determined;
  and
- it omitted the general observation that commanders who switched allegiance
  cited both pressures, although the Terlov and Messin particulars remained.

Downstream GPT-5.4 controls prevented these defects from producing an
overconfident result, but downstream calibration does not restore omitted or
non-atomic source observations.

### Atomic extraction retry

The extraction prompt's atomicity language was tightened provisionally and a
fresh live extraction-only retry was launched:
`deepseek-v4-flash-atomic-extraction-20260724T053412Z`.

The first inventory call did not return after more than 600 seconds. The process
had explicitly set:

- `LLM_CLIENT_TIMEOUT_POLICY=allow`;
- `LLM_CLIENT_DEFAULT_STRUCTURED_TIMEOUT=600`; and
- `LLM_CLIENT_SAFETY_TIMEOUT=600`.

The declared deadline did not interrupt the synchronous OpenRouter response-body
read. The probe was stopped manually.

Revision audit then showed that the process virtual environment imported the
editable `llm_client` checkout at commit `b63cba1`. That branch predates merged
Plan 109 and does not contain `_run_sync_with_deadline`; the failure therefore
does not describe current `llm_client` main.

Current `llm_client` main was frozen at clean revision
`07b168ffc10ab28834d8571fdf48aa9b775d57bc` and imported from:

`/home/brian/projects/llm_client/worktrees/verify-plan109-process-tracing-20260724`

Two live controls followed:

1. trace `llm-client-plan109-deepseek-live-20260724T060440Z` called the exact
   DeepSeek route with a one-second deadline and no retries; it returned
   `structured provider attempt exceeded 1s client deadline` in 1.012 seconds;
2. trace
   `deepseek-v4-flash-atomic-extraction-bound-07b168f-20260724T060832Z`
   reran the atomic extraction with a 180-second deadline and no retries; it
   terminated automatically at the deadline with the same typed error.

The provisional atomicity rule in the second probe was injected at runtime and
was not retained in production because no model output or completed E2E
validated it.

This corrects the original diagnosis: current shared-client main enforces the
caller-visible synchronous deadline. The remaining operational defect is that
process tracing consumes a mutable editable dependency without binding the
runtime revision. Independently, DeepSeek still failed extraction liveness
twice under the atomic prompt.

## Certification Decision

DeepSeek V4 Flash remains:

- **certified runnable** for small native-schema calls;
- **observed capable** of producing useful bounded extraction;
- **not certified** for the complete process-tracing pipeline; and
- **not certified** for unattended Pass 1 extraction, because the completed
  hybrid missed the atomic coverage gate and the immediate retry failed
  liveness.

`--extraction-model` remains an explicit opt-in research control. It must not
become the default route.

Before reconsidering extraction certification:

1. bind process-tracing runs to an exact clean `llm_client` revision containing
   the live-certified hard deadline rather than the ambient editable checkout;
2. define and validate a general atomic evidence contract;
3. rerun the planted Veldora extraction with no material omissions;
4. complete the full hybrid E2E after any prompt change; and
5. confirm the result on a second, independently structured corpus.

This remains a role-certification test, not a broad model tournament.
