---
plan_id: "process_tracing#31"
dependencies: []
dependencies_reviewed: "2026-09-15"
---
# Plan #031: Theory-First Archival Source-Silence Cases

**Status:** Complete — every criterion re-verified 2026-09-25; acquisition landed 2026-08-06 (`33397da`)
**Type:** evaluation design and source acquisition
**Priority:** Critical
**Blocked By:** None
**Blocks:** representative confirmatory source-silence evaluation

---

## Outcome And Boundary

Acquire three genuinely theory-first, public archival cases whose source
production systems offer different opportunities to observe predicted traces.
Freeze the research questions, rival mechanisms, predictions, admitted source
classes, and claim limits before assembling or exposing any case corpus to the
hypothesis-generation model.

This plan does not run the paid evaluation or license a reliability claim. It
creates a reproducible, hash-bound validation set for a later evaluation plan.
The cases are purposive rather than random and must be reported individually.

## Pre-Registered Cases

| Case | Outcome | Archival production class | Primary comparison |
|---|---|---|---|
| Cuban Missile Crisis, October 1962 | Kennedy's initial choice of naval quarantine rather than immediate air strike or invasion | Executive meeting memoranda and formal national-security records | escalation control vs military feasibility vs alliance/legal legitimacy |
| Federal Convention, July 1787 | Adoption of equal state representation in the Senate | Official journal plus independently authored participant notes | credible small-state resistance vs committee package bargain vs large-state coalition fragmentation/Union preservation |
| U.S. recognition of Israel, May 1948 | Immediate de facto recognition after statehood was declared | Diplomatic correspondence, departmental memoranda, and presidential papers published in FRUS | humanitarian/ideological commitment vs domestic political pressure vs strategic/institutional action |

The mechanisms are competing explanations of the most proximate decisive
choice, not necessarily mutually exclusive whole histories. The later
evaluation must preserve compatibility and conjunctural caveats and must not
interpret simplex comparative support as truth probability.

## Leakage Control

1. Commit this plan, each theory file, each inference-design contract, and each
   source packet before downloading or assembling evidence corpora.
2. Record that commit as `preregistration_commit` in the acquisition manifest.
3. The hypothesis-generation model receives the committed theory file and
   source-packet metadata but no case evidence until that boundary is frozen.
4. Acquisition code may select only the predeclared official documents or
   bounded pages needed to represent their source classes. Any added source or
   revised rival requires a new version and an explicit post-registration note.
5. Retain source URLs, fetched-byte hashes, extracted-text hashes, corpus hash,
   acquisition time, and extractor version. Fail on missing markers or an HTTP,
   parse, or hash error.

Manual case selection used high-level historical knowledge and source-catalog
inspection. That provenance is declared rather than represented as model-blind
case selection. The evidentiary text itself is excluded from hypothesis
formulation.

### Pre-Corpus Bibliographic Amendment 1

After the first preregistration commit (`4d132dcc948e8422026b1de1fba9d035c577f665`),
raw-file inspection established that Farrand Volume I ends on 13 July and
Volume II begins on 14 July. The frozen packet had assigned Journal and Madison
coverage only to Volume I, which would omit the decisive 16 July vote. Before
corpus assembly, add separate Volume II Journal and Madison source IDs and
narrow the original Volume I date labels to 2-13 July. This amendment is caused
by the edition's pagination, not observed support for any rival. Rival
mechanisms, predictions, tests, and the source-class design remain unchanged.

## Source-Silence Rules

- Silence can be numerical only for an admitted source actually positioned to
  record the exact predicted trace during the focal window.
- Formal journals can support absence claims about recorded motions and votes,
  not unrecorded motives or private caucuses.
- Meeting summaries can support absence claims about topics or positions the
  recorder was charged and situated to record, not exhaustive transcripts or
  private deliberation.
- FRUS provides an official, curated documentary record; its editorial scope
  improves opportunity for major policy decisions but does not establish
  complete access to private political contacts or undocumented motives.
- Cross-source dependence, retrospective reconstruction, selective note-taking,
  and editorial transmission remain explicit claim limits.

## Acquisition And Verification

- Acquire official U.S. Department of State FRUS HTML for the Cuban and Israel
  cases.
- Acquire Library of Congress Farrand volumes for the Convention case and
  extract only the predeclared July decision window and relevant recorder
  sections.
- Assemble plain-text corpora with stable, source-owned markers matching each
  packet.
- Validate all packets through `load_source_packet`, validate all inference
  designs through their typed schema, and require every configured source marker
  in the assembled corpus.
- Test reproducible parsing, manifest integrity, and fail-loud behavior with
  focused provider-free tests. Authentic LLM execution belongs to the successor
  evaluation, not acquisition.

## Required Tests

- `tests/test_acquire_archival_validation_cases.py`

## Acceptance Criteria

Re-verified 2026-09-25 on `master` at `2b55281` by running the check named on
each line.

- [x] Three theory-first cases and source-production classes selected.
  Evidence: the acquisition manifest's `contracts` holds exactly the Cuban,
  Convention, and Truman cases; each inference design validates through
  `pt.schemas.InferenceDesign` with mode `theory_first`.
- [x] Rival mechanisms and diagnostic tests specified before corpus assembly.
  Evidence: `git show --stat 4d132dc` (2026-08-06 09:51) adds the rival theory
  files, inference designs, and packets; `git ls-tree -r ebbc437 --
  input_text/archival_validation/` is empty; the corpora first appear in
  `33397da` (10:06).
- [x] Source packets state exact observability and incompleteness limits.
  Evidence: all three packets load through `pt.source_packet.load_source_packet`
  and carry `observability_notes`, `known_gaps`, and `limitations`.
- [x] Theory files, inference designs, and packets frozen in a pushed commit.
  Evidence: `git merge-base --is-ancestor 4d132dc origin/master` succeeds;
  `--verify-only` re-hashes packet, theory, and design against the manifest.
- [x] Bibliographic pagination amendment frozen before corpus assembly.
  Evidence: `ebbc437` (09:56) is an ancestor of `origin/master`, predates
  `33397da`, and is recorded as `bibliographic_amendment_commit`.
- [x] Official sources acquired with durable hashes and locators.
  Evidence: manifest `sources` records URL, raw file, raw SHA-256, and
  extracted SHA-256 for 6 Cuban, 6 Convention, and 5 Truman source records.
- [x] Three bounded corpora assembled with complete configured markers.
  Evidence: `python scripts/acquire_archival_validation_cases.py --verify-only`
  re-hashes all three corpora (hashes in the table below) and requires the
  packet source IDs as the exact, duplicate-free marker sequence.
- [x] Acquisition manifest binds outputs to the preregistration commit.
  Evidence: manifest `preregistration_commit` is `4d132dc…`, checked by
  `test_committed_corpora_match_frozen_contracts`.
- [x] Focused acquisition and contract checks pass.
  Evidence: `pytest tests/test_acquire_archival_validation_cases.py` -> 6 passed.

## Acquisition Result

The acquisition script fetched six Cuban-crisis FRUS documents, the two
Library of Congress Farrand volumes, the FRUS 1948 volume introduction, three
separately declared recognition documents, and the remaining documents in the
predeclared 254-270 decision window. It assembled three packet-marker-complete
corpora:

| Corpus | Characters | SHA-256 |
|---|---:|---|
| Cuban Missile Crisis | 73,561 | `5050590ac6c0301080ea2a0c558195d462cfa3f5d6cfc7fc2d1d8bbe7d19c4fb` |
| Federal Convention | 243,582 | `f4db32e620d5eff082426fc30377a5b466cefa4cf8c524f225c0fbd456e5a21b` |
| Truman recognition | 55,543 | `5432fc5b992e92658dd7605d85edf867724771f90404374f208f9b7bf5265be8` |

`input_text/archival_validation/plan031_acquisition_manifest.json` binds each
corpus to exact raw and extracted hashes, official locators, page selections,
the original preregistration, the pagination amendment, and the current packet,
theory, and inference-design hashes. Verification rejects changed contracts,
changed corpus bytes, missing or duplicate markers, and packet/corpus source-ID
drift.

The first live acquisition failed on FRUS Document 267 because a generic
200-character HTML floor exceeded that valid document's 187 extracted
characters. The floor was narrowed to an 80-character structural sanity check;
no document was skipped or substituted. Farrand text is extracted from the
Library of Congress PDF text layer and retains visible OCR errors. Page numbers
and raw PDF hashes remain available for audit, so later correction must be a
versioned transcription improvement rather than an invisible rewrite.
