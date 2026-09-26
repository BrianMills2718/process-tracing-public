---
plan_id: "process_tracing#17"
dependencies: ["process_tracing#20"]
dependency_evidence:
  "process_tracing#20": "**Blocks:** Plan 017 completion and the current-version canonical demo"
dependencies_reviewed: "2026-09-15"
---
# Plan 017 - Segmented Source Consumer

**Status:** In Progress — consumer built and deterministically verified (2026-09-25 audit); open: one cheap live rerun and the full Council replay (large paid run, not scheduled in the current Plan 051→048 order)
**Type:** cross-repository implementation
**Priority:** Critical
**Blocked By:** None; exact producer branch selected below
**Blocks:** bounded live replay of the 77,854-character Council source

## Gap

**Current:** `run_extract` creates anonymous internal character chunks. It
preserves exact quotes within those chunks, but cannot prove which upstream
document atom or reviewed transport segment owned the text. Process Tracing
Plan 016 specified the boundary but did not implement it.

OntoCanon Plan 0165 now exposes a source-faithful plain-text producer on
`origin/feat/plan0165-plain-text-source-adapter` at reviewed commit
`75963cc4fdb0208e0108947e6b156a8d9895b648`. Its structural producer is
observed, not semantically accepted, and OntoCanon mainline integration remains
blocked by unrelated repository failures reproduced on clean main.

**Target:** Validate serialized `AtomicSourceDocumentV1` and
`DocumentSegmentationPlanV1` without importing OntoCanon Python internals,
compile complete immutable `ExtractionWorkUnitV1` records, and run extraction
over those units while preserving source, segment, atom, and digest lineage.
For theory-first runs, freeze rivals and observable predictions before corpus
exposure, then use that frozen specification to bound extraction relevance.
Preserve source-native historical dates while recording a separate normalized
Gregorian/CE year for deterministic temporal comparison.

**Why:** Bounded prompts are useful only if source custody survives. Segments,
atoms, and repeated context are transport metadata, not independent evidence;
the consumer must fail before an LLM call when that distinction cannot be
proved.

## References Reviewed

- Archived Plan 016
  (`~/archive/process_tracing/20260724_125159/docs/plans/016_mechanism_ontology_and_segment_bridge.md`)
  - historical upstream gate,
  corruption controls, and no-evidence-inflation rule. Current execution
  authority remains this plan plus Plans 019 and 020.
- `pt/pass_extract.py` - current anonymous chunking, source-span grounding, and
  cross-chunk consolidation.
- `pt/pipeline.py` and `pt/cli.py` - orchestration and input boundary.
- `pt/schemas.py` - source-span and extraction integrity contracts.
- OntoCanon
  `src/onto_canon6/document_map/document_segmentation_v1.py` at `75963cc4` -
  exact producer schemas and canonical digest algorithm.
- OntoCanon
  `docs/runs/2026-07-23_plan0165_plain_text_source_adapter.md` - exact Council
  source proof and explicit nonclaims.
- `CLAUDE.md` - LLM-first, live E2E, and evidence-ownership rules.

## Pre-Made Decisions

1. The boundary is serialized JSON pinned to an exact producer revision.
2. Consumer models are strict (`extra="forbid"`) and replay producer digests.
3. The source document, not the segmentation plan, owns source truth.
4. Work-unit text must equal the ordered atom projection named by its segment.
5. `dependency_atom_ids` provide context lineage only and never enter primary
   coverage or evidence quantity.
6. Segment IDs and atom IDs stay in extraction lineage records; they are not
   added to the causal `Evidence` ontology.
7. Internal fallback chunking remains available for plain-text CLI input.
8. Theory-first hypotheses and predictions are frozen before any corpus text is
   exposed; the resulting specification narrows relevance but cannot authorize
   favorable selection.
9. Source-native date wording remains authoritative. An LLM-produced
   `normalized_year` is ordering metadata, never a replacement quote or new
   evidentiary fact; unresolved conversions remain null.

## Architecture Impact

| Surface | Impact |
|---|---|
| Boundary | New strict JSON consumer for two OntoCanon V1 contracts |
| Contract | New `SegmentedSourceBundleV1` and `ExtractionWorkUnitV1` |
| Data flow | Optional producer-owned work units into Pass 1 |
| CLI | Add source-document and segmentation-plan options as a pair |
| Evidence ontology | Causal evidence unchanged; optional temporal normalization metadata added |
| Source packet | Unchanged; research design metadata remains separate |

## Boundaries

```mermaid
flowchart LR
    TXT[Exact source text] --> OC[OntoCanon producer]
    OC --> ASD[AtomicSourceDocumentV1 JSON]
    OC --> DSP[DocumentSegmentationPlanV1 JSON]
    ASD --> VAL[PT strict replay validator]
    DSP --> VAL
    VAL --> WU[ExtractionWorkUnitV1]
    TH[Theories + research question] --> HF[Freeze rivals + predictions]
    HF --> FOCUS[Compact extraction focus]
    FOCUS --> EX[Pass 1 extraction]
    WU --> EX
    EX --> PT[Normal PT inference pipeline]
    SP[SourcePacket research design] --> PT
```

| Owner | Owns | Does not own |
|---|---|---|
| OntoCanon | source atoms, locators, partition, producer digests | PT evidence or causal claims |
| Process Tracing adapter | validation and extraction work-unit projection | re-segmentation or semantic acceptance |
| Process Tracing inference | causal evidence, rivals, tests, updates, DAG | source preprocessing |

## Contracts And Schemas

```mermaid
classDiagram
    class SegmentedSourceBundleV1 {
      producer_revision
      source_document
      segmentation_plan
      work_units
    }
    class AtomicSourceDocumentV1 {
      source_document_id
      source_content_sha256
      source_digest
      atoms
    }
    class DocumentSegmentationPlanV1 {
      plan_id
      source_document_id
      source_digest
      plan_digest
      segments
    }
    class ExtractionWorkUnitV1 {
      work_unit_id
      source_document_id
      source_digest
      segment_id
      atom_ids
      dependency_atom_ids
      exact_text
      text_sha256
    }
    class Evidence {
      approximate_date_source_terms
      normalized_year_Gregorian_CE
      source_span_id
      source_quote
    }
    SegmentedSourceBundleV1 --> AtomicSourceDocumentV1
    SegmentedSourceBundleV1 --> DocumentSegmentationPlanV1
    SegmentedSourceBundleV1 --> ExtractionWorkUnitV1
    ExtractionWorkUnitV1 --> Evidence
```

Cross-contract invariants:

- source document and plan identity/digest match;
- atom ordinals and locators are contiguous and reconstruct the source digest;
- atom text and canonical document digest replay;
- segment ordinals and primary atom partition are complete, ordered, unique;
- segment text and canonical plan digest replay;
- each work unit is a deterministic projection of one segment and its named
  primary atoms.
- `Evidence.approximate_date` preserves source terms while `normalized_year`
  provides an optional Gregorian/CE comparison key; legacy Gregorian date
  strings remain valid through deterministic fallback.

## Runtime Data Flow

```mermaid
sequenceDiagram
    participant C as CLI
    participant V as Bundle validator
    participant H as Hypothesis freezer
    participant E as Pass 1
    participant L as LLM
    C->>V: source_document.json + segmentation_plan.json
    V->>V: strict schemas and canonical digests
    V->>V: cross-contract coverage and text replay
    C->>H: theory + research question, no corpus
    H->>L: formulate rivals and predictions
    L-->>H: frozen structured hypothesis space
    H->>E: compact prediction-bounded focus
    V->>E: ordered ExtractionWorkUnitV1 records
    loop each bounded unit
      E->>L: exact unit source spans plus scope
      L-->>E: structured grounded inventory + normalized temporal metadata
    end
    E->>E: deterministic namespace and consolidation
```

## Files Affected

- `pt/segmented_source.py` - strict consumer and work-unit compiler.
- `pt/pass_extract.py` - optional producer-owned work-unit extraction.
- `pt/pipeline.py` - carry validated work units into Pass 1.
- `pt/cli.py` - paired segmented-source options.
- `tests/fixtures/segmented_source_v1/` - exact upstream-produced small fixture.
- `tests/test_segmented_source.py` - contract and corruption tests.
- `tests/test_pipeline_integration.py` - work-unit orchestration coverage.
- `tests/e2e/test_real_e2e.py` - live segmented-source case.
- `docs/ARCHITECTURE.md`, `docs/plans/CLAUDE.md`, and concern register.

## Plan

1. Import a small exact upstream-produced fixture and implement all corruption
   controls before runtime wiring.
2. Compile deterministic extraction work units with complete lineage.
3. Teach Pass 1 to consume those units without changing evidence semantics.
4. Add paired CLI and pipeline boundaries.
5. Run focused tests, `make check`, and a live non-mocked segmented E2E.
6. Audit the full trace for prompt bounds, coverage, lineage, and no
   metadata-derived evidence.
7. Compare the focused Council replay with the first segmented replay: require
   a material reduction in irrelevant inventory/downstream context without
   losing frozen-rival or direct-trace coverage.

## Required Tests

| Test | Verifies |
|---|---|
| valid upstream fixture | exact source/plan/work-unit replay |
| source digest corruption | fails before consumer use |
| plan/source identity corruption | fails before consumer use |
| omitted atom | incomplete partition rejected |
| duplicate atom | reuse rejected |
| reordered atom | order mismatch rejected |
| changed atom or segment text | text and canonical digests rejected |
| unknown dependency atom | context lineage rejected |
| extra field | schema drift fails closed |
| pipeline work-unit test | Pass 1 receives exact ordered units |
| theory-first ordering test | rivals freeze before extraction and focus reaches every unit |
| historical-date normalization | source-native date is retained while audit/layout use normalized year |
| live segmented E2E | real LLM run, report, audit, and trace inspection |

## Acceptance Criteria

Audited 2026-09-25 on `master` at `2b55281`; each line names the check that
was run. Earlier history is in `evidence/current/plan017_segmented_source_evidence.md`.

- [x] Corruption-first fixture tests pass.
  Evidence: `pytest tests/test_segmented_source.py` -> 15 passed (source
  digest, plan/source identity, omitted/duplicated/reordered atom, changed atom
  and segment text, unknown dependency atom, extra field, pipeline drift).
- [x] Every source character and primary atom has exactly one owner.
  Evidence: `test_every_source_character_and_primary_atom_has_exactly_one_owner`
  (added 2026-09-25) counts one owning atom per source character and one work
  unit per primary atom; the validators reject gaps, overlap, and reuse.
- [x] Every work unit retains producer revision, document, plan, segment, atom,
  and content-digest lineage.
  Evidence: `test_work_units_retain_complete_lineage` (added 2026-09-25).
- [x] No segment, atom, or dependency count becomes evidence quantity.
  Evidence: `test_segment_atom_and_dependency_counts_do_not_become_evidence_quantity`
  (added 2026-09-25) runs `run_extract` over two segments, five atoms, and one
  context dependency with the LLM boundary stubbed to return one observation:
  the result holds exactly that one evidence item, and the dependency atom is
  never offered to the second unit as a citable span.
- [x] Plain-text fallback behavior remains green.
  Evidence: `pytest tests/test_extraction_quality.py -k chunk` -> 5 passed
  (paragraph chunking, oversized paragraph, consolidation, checkpoint resume).
- [x] `make check` passes.
  Evidence: 2026-09-25, `make check` on the rebased audit branch: 1531 passed, 4 skipped; mypy clean; all checks passed (the 7 former master failures were fixed in PR #210).
- [ ] A live non-mocked segmented run produces `result.json`, `report.html`, a
  passing result audit, and inspected full traces.
  Not yet. The 2026-07-24 probe recorded in the evidence note passed, but its
  artifacts no longer exist. A fresh run on 2026-09-25
  (`tests/e2e/test_real_e2e.py --run-external` through the runtime launcher,
  `openrouter/openai/gpt-5.6-luna` medium, 61 calls, $0.159; artifacts copied to
  `~/projects/data/process_tracing/runs/plan017-live-segmented-20260925T230811Z/`)
  finished the pipeline with the segmented lineage intact (5 atoms, 1 work
  unit, producer `75963cc4`), but failed the result-integrity replay. After one
  Pass 3 re-elicitation, `result.json` stored the *initial* raw testing while
  the accepted discriminator audit was bound to the re-elicited one, so
  `make audit-result` capped it at 59 ("core methodology integrity is not
  demonstrated"). This was a general pipeline defect, not a segmentation one.
  It is fixed in `pt/pipeline.py`, where the resolver now returns the raw
  testing its final audit reviewed. The regression test
  `test_reelicited_result_carries_the_raw_testing_its_final_audit_reviewed`
  fails without the fix and passes with it. Remaining: one live rerun (about
  $0.16) to confirm the audit now passes end to end.
- [ ] The full Council replay retains lineage for every pre-corpus rival; any
  partition merge or rewrite remains corpus-blind and is recorded. It has no
  unknown evidence span, transport-metadata evidence, or unclassified safely
  normalizable focal-period date.
  Not attempted in this audit. It needs a full paid replay of the
  77,854-character Council source. The only replay on record (2026-07-24,
  evidence note) failed loud before synthesis.
- [ ] Focused extraction materially reduces irrelevant inventory and maximum
  downstream prompt size relative to the first segmented replay; any retained
  high-volume context is justified stage by stage rather than hidden by a
  nominal pass score.
  Not met. The 2026-07-24 focused replay cut evidence items by 20.3% (110 vs
  138), but downstream prompts stayed large (structure 327,487 characters), and
  that run did not complete. This needs the same corrected Council replay.

## Uncertainty And Concern Register

| Concern | Consequence | Required evidence |
|---|---|---|
| Selected producer is not merged | contract can drift | pin exact revision and fixture digests |
| Provider-free windows are not semantic | false causal units | label transport only; retain normal LLM extraction |
| Context atoms may repeat | evidence inflation | exclude dependency atoms from primary ownership/counts |
| Cross-segment duplicate claims | duplicated evidence | deterministic consolidation and source-span lineage |
| Frozen focus induces favorable selection | biased evidence inventory | require all rivals/predictions in focus and retain contrary/trace-production items |
| Historical calendars evade deterministic proximity checks | false background/unknown grading | retain source wording plus LLM-normalized year, null on uncertainty |
| Large live replay cost | partial verification | bounded exact source, explicit budget, fail-loud retained run |

## Stop Conditions

1. Stop before any LLM call on digest, identity, coverage, ordering, or text
   mismatch.
2. Stop if runtime wiring requires copying OntoCanon semantic propositions.
3. Stop if segments or atoms would be represented as causal evidence.
4. Stop and retain a negative live run if bounded extraction or later
   methodology gates fail; do not hide failure by increasing retries.
