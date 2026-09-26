# Plan 017 Segmented Source Evidence

## Scope

Plan 017 consumes exact OntoCanon plain-text atom and segmentation contracts,
freezes theory-first rivals before corpus exposure, extracts over producer-owned
work units, preserves source-native dates with an optional normalized year, and
retains source-document lineage for deterministic dependence pooling.

Producer revision:
`75963cc4fdb0208e0108947e6b156a8d9895b648`.

## Deterministic Verification

`make check` passed on 2026-07-24:

- 647 tests passed and 3 external tests skipped;
- mypy passed for 49 source files;
- real-LLM compliance passed for 14/14 interfaces;
- Markdown links and generated `AGENTS.md` sync passed.

Corruption tests reject source/plan identity, digest, ordering, coverage,
dependency, extra-field, and producer-revision drift before model use.

## Live Probe

Trace: `plan017-source-pooling-probe-20260724T021838Z`

Artifacts:

- `output/e2e/plan017-source-pooling-probe-20260724T021838Z/result.json`
- `output/e2e/plan017-source-pooling-probe-20260724T021838Z/report.html`

Observed:

- 12 real `codex/gpt-5.4` calls, zero provider errors, retries, or validation
  errors;
- hypotheses froze before extraction and the extraction prompt carried all
  rivals/predictions plus the transport-metadata warning;
- 18/18 evidence items retained the exact producer source-document ID;
- one deterministic source group covered 18/18 items at dependence strength
  0.9;
- top comparative support was 0.397, versus 0.764 before source-document
  pooling, with all raw evidence retained;
- one material DAG omission triggered one replacement; the second independent
  audit accepted seven stages and seven edges, weakened one edge, and explicitly
  satisfied all seven cumulative repair constraints;
- no evidence description or source text contained focus, segment, atom, or
  producer-revision metadata.

Artifact audit: 82/100 corpus-conditional analysis readiness, 78/100 broader
claim scope, and 15/15 methodology contract coverage. The score is capped
because one rival pair lacks a realized discriminator and no source packet
supports claims beyond the supplied text; historical truth and independent
academic argument quality are not assessed.

## Full Council Negative Replay

Trace: `plan017-council-focused-20260724T005004Z`

The exact 77,854-character source reconstructed from 55 atoms and seven work
units. Focused extraction produced 110 evidence items versus 138 in the first
segmented baseline (20.3% fewer). The run failed loud before synthesis after
one mechanism replacement left an exact cumulative prediction-grounding
constraint unsatisfied.

The trace also exposed a source-lineage defect: segmented evidence had null
`source_id`, only 70/110 items entered semantic dependence groups, and
sub-threshold likelihood shifts accumulated to 0.990 despite no accepted
discriminator for the sole rival pair. This defect is fixed and live-verified
by the probe above; the failed Council artifact is negative evidence, not a
passing result.

Large global prompts remain: structure 327,487 characters, absence 283,788,
mechanism production 157,158, and mechanism audit 108,359-117,299. Plan 017
does not claim to solve downstream context scaling.

## Remaining Gate

Run one corrected full Council replay. Completion requires:

1. all evidence carries the producer source-document ID;
2. deterministic source grouping covers every active evidence item;
3. no unsupported near-certain aggregation appears;
4. mechanism repair either passes within the one-replacement budget or fails
   loud with retained evidence;
5. full trace inspection and artifact audit pass;
6. Plan 017 is not described as the final context-scaling solution.
