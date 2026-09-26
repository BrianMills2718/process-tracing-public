# Plan 015 Evidence - Deputy-Side Discriminator Acquisition

## Decision

Plan 015 is a valid negative result. It acquired a relevant, dependence-distinct
source, but neither live held-out evaluation completed every mandatory audit.
The source is retained in the acquisition ledger and is not promoted into the
canonical Brumaire corpus.

## Source And Provenance

- Source: official Council of Five Hundred proceedings for 19 Brumaire, signed
  under Lucien Bonaparte's presidency and reproduced in a same-year political
  anthology.
- Catalog route: `https://www.e-rara.ch/zuz/content/structure/8591569`.
- Exact fetched object:
  `https://www.e-rara.ch/download/ftpack/plain/8591569`.
- Independent bibliographic checks: BnF record `cb32843342b` and Google Books
  scan `n2pLAAAAcAAJ`.
- Raw extracted work SHA-256:
  `342ab668c2613340f120a96a42621d6f07db08ef997dea870f5add72fb47dd34`.
- Selected 77,854-character proceeding SHA-256:
  `cebb5dfa4aebfef750568875d4720717f44cdb9cc2ac938eb2596e62c3e1f305`.
- Selected body starts at the unique Council of Five Hundred heading and ends
  before the separately headed Council of Ancients proceeding.
- Source class: contemporaneous official legislative proceeding, not a neutral
  transcript or an inspected original Imprimerie nationale facsimile. It is
  strong for the published procedural sequence and weak for private intent,
  disputed headcounts, and partisan descriptions of violence.

The first direct fetch exposed an `open_web_retrieval` defect: `text/plain`
content entered an HTML fallback that reordered and dropped OCR text. The
upstream fix decodes plain text directly and is commit `68ae81c` on
`fix/plain-text-extraction`; its full suite passed with 177 tests. The admitted
source was fetched after that correction.

## Frozen Test

The Plan 014 hypotheses and partition remained unchanged. The focal contrast
was:

- `h1`: a civilian elite had a detailed pre-coup redesign and used Bonaparte as
  armed guarantor; versus
- `h3`: viable republican alternatives closed during the crisis and the final
  settlement retained material late improvisation.

The proceeding directly observes transfer, oath and quorum claims, chamber
collapse, armed evacuation, evening reassembly, executive vacancy arguments,
rejection of the `patrie en danger` route, and article-by-article adoption of
the provisional consular settlement. It does not directly observe pre-18
Brumaire private drafting, bargains, financing, or command planning.

## Live Held-Out Runs

### Generic comprehensive extraction

- Session: `acq_20260723_120207_bd29d569_8334e7`.
- Evaluation: `eval_464b80a938e9`.
- Model: `codex/gpt-5.4`.
- 189 evidence items, ten matrix batches, 38 semantic calls, and 6,499.3
  seconds cumulative model latency.
- Largest prompt: 596,266 characters.
- Terminal discriminator audit accepted its surviving candidates.
- Mechanism gate blocked after repair separated armed clearing but omitted the
  directly observed special-commission channel and retained an overbroad
  settlement-control stage.

### Prediction-focused extraction

- Session: `acq_20260723_140603_bd29d569_544b75`.
- Evaluation: `eval_7c14a896fa47`.
- Model: `codex/gpt-5.4`.
- 156 evidence items, eight matrix batches, 38 semantic calls, and 6,183.0
  seconds cumulative model latency.
- Largest prompt: 493,735 characters.
- All 13 inventory calls received the complete chunk, frozen hypotheses,
  predictions, acquisition target, and non-evidentiary source scope.
- The terminal discriminator audit accepted six candidates after deterministic
  rejection enforcement.
- Three mechanism audits and two explicitly requested repairs were inspected.
  Each repair addressed the prior material finding. The terminal critic then
  required the unresolved prior-planning node to be split into constitutional
  blueprint and operational control, so the run failed loud with
  `MechanismAuditBlockedError`.

The focused replay reduced evidence count by 17.5%, matrix calls by 20%, the
largest prompt by 17.2%, and cumulative latency by 4.9%. This is a useful
relevance contract, not a sufficient scaling intervention.

## Trace Review

The recorded trace inventory, prompt sizes, errors, and structured completion
status were inspected in `~/projects/data/llm_observability.db` for:

- every extraction inventory and grounding repair;
- structure and edge consolidation;
- all likelihood-matrix and lineage calls;
- discriminator audit and terminal enforcement;
- absence evaluation;
- mechanism production, both repairs, and all three audits.

The exact discriminator and mechanism artifacts were reviewed semantically.
All 13 extraction inventories received the frozen focus and source scope,
completed without a provider/schema error, and emitted no source URL,
researcher class, or work-ID metadata. This inspection supports the bounded
scaling and no-promotion decision; it does not certify every extracted
historical proposition. The failure was a substantive audit stop, not
transport, parsing, or silent fallback.

## Adversarial Review

**Target:** whether this source can support canonical promotion.
**Stage:** corpus-conditional pilot.
**Decision:** promote, revise, or stop.
**Non-goals:** historical ground truth, publication certification, and
document-preprocessing implementation.
**Stopping rule:** stop when the source decision and next blocking contract are
clear.

Findings:

1. **Blocker, observed:** neither held-out run completed the mandatory mechanism
   gate, so no support delta or final report is valid for promotion.
2. **Blocker, observed:** prompt-only focus leaves very large consolidation and
   downstream contexts. A third unchanged replay is not justified.
3. **Blocker, observed:** mechanism repair lacks cumulative convergence
   semantics; increasing attempts produced serial stage-splitting objections.

Verdict: retain the source and retrieval capability, retain focused extraction
as a bounded methodological improvement, do not promote the source, and move
the next large-document slice to the typed `onto-canon6` span boundary plus a
cumulative mechanism-repair contract.

## Verification Scope

The negative live E2E requirement is satisfied by the two real runs above. A
canonical live rerun and `make audit-result` were intentionally skipped because
promotion was not justified. Deterministic repository checks and pre-landing
review produced:

- Plan 015 required tests: `6 passed`.
- Focused acquisition/extraction suite: `71 passed`.
- Full repository gate: `607 passed`, `2 skipped`, six expected warnings.
- Mypy: clean across 48 source files.
- Real LLM compliance: `14/14`.
- Markdown links, documentation coupling, plan blockers, Plan 015 validation,
  and generated `AGENTS.md`: clean.
- Pre-landing review: no critical code finding; one missing retrieval-failure
  regression was added and passed.

The upstream plain-text extraction correction passed 177
`open_web_retrieval` tests and was fast-forwarded into its parent
`feat/search-result-preview` branch at commit `68ae81c`. Six unrelated
pre-existing Ruff findings and seven unrelated pre-existing mypy findings in
that repository remain outside this slice.
