---
plan_id: "process_tracing#49"
dependencies: []
dependencies_reviewed: "2026-09-15"
---
# Plan #049: CONTROL-002 Bounded Luna Recovery

**Status:** In progress — slices A–C built and tested (2026-09-25); slice D blocked before spend by the `process_tracing` $2 monthly `llm_client` allowance ([evidence](../evaluations/plan049_bounded_luna_recovery/README.md))
**Type:** implementation / evaluation repair
**Priority:** Critical
**Blocked By:** None — `llm_client` Plan 376 merged at
`bf921c37b8f40c7dd78d24957be93613a6b96252`
**Blocks:** Plan 047 scholarly comparison and Plan 048 demo

---

## Outcome

CONTROL-002 can resume on Luna through cheap, staged cases whose prompt size,
call count, fallback policy, and worst-case admitted spend are visible before
dispatch. The 112-document corpus is ineligible until the same path passes a
one-document authentic canary and a bounded multi-document scale check.

The stable example is one CIA document: extraction must select typed source-span
IDs in its first response, must not issue a second LLM call merely to repair an
anchor, and must construct edges from a deduplicated inventory below its prompt
ceiling.

## Observed failure

CONTROL-002 A3 did not enter a review-convergence loop. It made 262 calls and
spent $10.6797 because two earlier defects multiplied work before hypothesis
review:

1. 659 of 1,458 extracted items failed quote-to-span resolution, producing 184
   anchor-repair calls. The prompt showed stable span IDs but explicitly told
   the model not to return them, forcing code to rediscover identity from copied
   prose.
2. The edge request serialized repeated full source bodies for every evidence
   item. Its Terra prompt reached 893,694 input tokens and cost $3.632 by itself;
   80.3% of the source-text payload was duplicated.

The cumulative budget check admitted that edge call because it checked settled
prior spend but reserved $0 for the pending call. The call began near $7.05 and
then crossed the run's $10 ceiling. A runner-local exception handler also issued
a fresh MiniMax call, so the shared client saw it as a new primary call rather
than fallback lineage.

## Decisions

1. **Luna only, no model fallback.** The repository declares an empty fallback
   registry. Historical MiniMax calls remain evidence but cannot be selected by
   current code or runner configuration.
2. **Return identity structurally.** Extraction responses return one admissible
   `source_span_id` beside each exact quote. Validation checks the quote inside
   that selected immutable span instead of recovering span identity by searching
   every span.
3. **No automatic paid anchor-repair fan-out.** The default path excludes an
   item whose selected span/quote pair fails deterministic validation. Any
   future LLM repair is a separately declared, explicitly bounded mode—not an
   implicit per-chunk continuation.
4. **Deduplicate before edge construction.** Edge prompts carry descriptions,
   source IDs, and source-span IDs, never a repeated full source body per
   evidence item. A hard prompt ceiling fails before provider dispatch; an
   oversized compact inventory requires hierarchical batching rather than a
   larger one-shot request.
5. **Reserve worst-case call spend before dispatch.** Shared `llm_client`, not a
   frozen runner, owns a conservative reservation based on requested model,
   estimated prompt tokens, and output ceiling. Insufficient remaining budget
   leaves the run resumable before the call. Unknown pricing fails closed.
6. **Scale by demonstrated gates.** Provider-free fixture, one authentic
   document, then a small multi-document case. The 112-document corpus requires
   explicit evidence that observed prompt/call/cost growth stays within the
   declared envelope.

Rejected alternatives:

- Raising the edge threshold alone still permits a very large paid call and
  does not remove duplicated payload.
- Retaining MiniMax as a recovery model hides model-choice drift and repeats the
  manual-fallback failure.
- Rerunning all 112 documents to “see if it works” is rejected because the
  defects are reproducible on deterministic and one-document cases.

## Plan

### Implementation slices

#### A. Shared admission control

Adopt the typed forecast reservation merged in `llm_client` at
`bf921c37b8f40c7dd78d24957be93613a6b96252`. Admission uses the
same serialized prompt measured by `max_prompt_tokens`, records estimated input,
requested output, price source, and reserved USD, and settles actual observed
cost afterward. It must reject a call that could exceed the remaining trace
budget before provider dispatch and preserve the prior run for exact resume.

#### B. Process Tracing extraction and edge transport

- bind response `source_span_id` fields to the admissible span enum;
- validate quote membership within the selected span;
- make deterministic exclusion the default malformed-anchor outcome;
- remove repeated `source_text` from every edge inventory regardless of size;
- set task-specific prompt ceilings substantially below a model context window;
- pass forecast-reservation controls through `pt.llm`;
- upgrade the pinned shared runtime to the merged fallback/admission revisions.

#### C. Fallback inventory and runner policy

- add root `llm_client_fallbacks.json` with `fallbacks: []`;
- run the shared strict fallback inventory in repository checks;
- reject MiniMax and any undeclared fallback-shaped site in maintained source;
- do not modify the frozen A1/A2/A3 evidence runners; mark them historical and
  ensure no active entrypoint invokes them.

#### D. Cheap scale ladder

1. Provider-free response fixture: one malformed and one valid span selection;
   zero repair calls, invalid item excluded, compact edge prompt under cap.
2. One authentic CIA document on Luna with a small explicit budget and retained
   trace/call snapshot.
3. Two-to-five documents only if step 2 passes. Record prompt tokens, output
   tokens, calls per document, anchor-exclusion rate, and forecast versus actual
   cost.
4. Stop for review if any metric grows superlinearly, forecast error is unsafe,
   exclusions exceed the declared threshold, or a prompt reaches 50% of its cap.

No 112-document run is authorized by this plan. That is a separate decision
after the scale evidence exists.

## Required tests

- typed source-span ID is required and unknown IDs fail schema validation;
- a valid selected span plus contained quote materializes without repair;
- malformed quote/span pairs are excluded with zero additional LLM calls;
- duplicate quote text in two spans is valid when the response selects one span;
- edge inventory contains no `source_text` and fails before dispatch above cap;
- Process Tracing fallback inventory is empty and strict audit passes;
- MiniMax is rejected by maintained Process Tracing model policy;
- forecast reservation blocks an over-budget call before provider invocation;
- forecast reservation settles actual cost and releases unused capacity;
- stopped runs preserve exact-resume eligibility;
- authentic canary uses Luna, one document, no fallback, and bounded spend.

## Acceptance criteria

- [x] Deterministic extraction produces no implicit anchor-repair call.
      (Provider-free tests; zero repair calls in four live 2026-09-24 traces.)
- [x] Edge prompt growth is measured and approximately linear in accepted node
      metadata, not repeated source-body size. (Deterministic measurement: a
      300× larger source body leaves the inventory unchanged; doubling items
      doubles it. Live measurement on this branch is still owed with slice D.)
- [x] Every maintained fallback site is declared; this repository declares and
      passes with zero fallbacks. (Strict inventory receipt; `make check` step.)
- [x] A worst-case call that would cross the remaining run budget is rejected
      before provider dispatch with a resumable trace. (Real `pt.llm` → pinned
      `llm_client` tests with the provider asserted never called; checkpoint
      resume test.)
- [ ] One authentic one-document Luna canary passes within its explicit budget.
      Blocked 2026-09-25: the first call was refused before dispatch by the
      project monthly allowance ($3.01 of $2.00 spent in September); $0 spent.
- [ ] A bounded multi-document scale check either passes its growth gates or
      stops with a concrete measured blocker. Not started; follows the canary.
- [x] Plan 047 records this repair as its successor; Plan 048 remains blocked
      until a terminal scholarly comparison exists.

## Non-goals

- no answer-key access before the existing blind-freeze gate;
- no 112-document replay;
- no new model comparison or fallback model;
- no broad inference-method redesign;
- no claim that a one-document canary establishes full-corpus quality.

## As built (2026-09-25)

- Extraction returns a typed `source_span_id`; a quote not in its selected span
  (after scan-noise-tolerant matching, ported from the 2026-09-24 document-57
  runs) is withheld as `SourceAnchorExclusion(reason="quote_not_in_selected_span")`
  with no second call. `run_extract` takes no repair model.
- The edge inventory carries descriptions, the short quote, and span/source IDs
  only, and fails before dispatch above the 60k-token edge ceiling.
- `pt.llm` sends per-task `max_prompt_tokens` and `budget_reservation="forecast"`
  on every call.
- Runtime pin `d54f929…` rather than `bf921c37…`: both carry forecast admission
  and the fallback inventory; `d54f929` is the revision the 2026-09-24 Luna
  runs used. See the evidence note for why the unmerged `3da87cb` output-cap
  fix does not affect approved routes.
- Root `llm_client_fallbacks.json` declares zero fallbacks; `make check` runs
  the strict inventory; MiniMax is prohibited in `pt/llm.py`.
- `scripts/control002_ladder.py` prepares exact Corpus-A document subsets and
  computes the slice-D gates (declared thresholds: exclusion rate ≤ 20%, every
  prompt < 50% of its ceiling, per-document growth ≤ 2×, forecast ≥ actual).
- Frozen runners unchanged; marked historical in the data root.

**Resume slice D** once the monthly allowance is raised: run the document-60
canary exactly as recorded in the evidence note (`--max-budget 0.75`), then
`control002_ladder.py metrics`, then a 3-document rung with `--baseline`. The
live partition audit already rejected the frozen research question as not
singular on document 57 (2026-09-24); expect that gate to block a canary before
testing, which is a legitimate terminal outcome for this plan's transport
question but a design issue Plan 047 must settle before its blind run.

## Execution unit

Implementation is owned by `P049-U01` in
`49_control002_bounded_luna_recovery.work-graph.json`. The graph intentionally
uses an unpadded numeric prefix because the enforced-planning claim contract
normalizes `Plan #049` to plan number `49`.
