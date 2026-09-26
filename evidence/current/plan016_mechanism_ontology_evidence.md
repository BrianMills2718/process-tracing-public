# Plan 016 Evidence - Mechanism Ontology And Repair Convergence

## Decision

Plan 016 Slice A is complete. Every mechanism stage now denotes an
accepted-corpus observation, missing traces remain edges or evidence needs, and
replacement DAGs receive a deterministic cumulative ledger containing both
material findings and previously accepted observed-stage content. Replacement
critics must judge every exact constraint, and deterministic integrity verifies
complete coverage, candidate references, and retained grounding before
acceptance. The
`onto-canon6` consumer remains a gated successor.

This is corpus-conditional execution evidence. It does not establish historical
truth, publication readiness, or a universal PhD-quality score.

## Failure Reconstructed

Plan 015's terminal candidate represented an unobserved prior blueprint as an
evidence-free unresolved stage. Serial critics subdivided that missing trace.
The repair producer saw only the latest critique and could discard stages an
earlier critic had accepted.

The corrected ontology requires evidence on every stage. An unresolved stage
is an observed proposition with uncertain boundaries or interpretation.
Unobserved plans, predicted events, and missing transitions belong on
`unresolved_link.missing_test`, in advisory omissions, or in the acquisition
agenda.

## Deterministic Controls

- The dynamic producer schema requires at least one accepted evidence ID per
  stage; the final domain model independently enforces the same invariant.
- Every material stage judgment and material omission becomes a hash-bound
  `resolve_material_finding` constraint.
- Every critic-accepted stage in an attempt requiring replacement becomes a
  `preserve_accepted_stage` constraint carrying its exact observed content,
  evidence, and predictions.
- Every replacement receives the complete cumulative ledger.
- Every replacement critic receives the same ledger and must return exactly one
  `satisfied` or `unsatisfied` judgment per constraint, identifying the
  candidate stages/edges that represent it.
- Deterministic integrity rejects missing judgments, unknown candidate
  references, nominal satisfaction that loses cited evidence/predictions, and
  terminal unsatisfied constraints.
- Resolution integrity reconstructs the ledger from retained candidate bytes
  and critiques and rejects removal or mutation.
- A critic cannot call a stage absent when one candidate stage already contains
  all of its grounding evidence; it must request a typed stage revision/split.
- The report exposes the cumulative repair table.
- The report exposes terminal constraint-satisfaction judgments and their
  candidate mappings.

Focused mechanism and pipeline coverage passed with 128 tests. The final full
repository gate is recorded below.

## Full Live E2E

Command:

```bash
python -m pt input_text/source_packets/18_brumaire_source_packet.txt \
  --output-dir output/plan016_live_brumaire_mechanism_ontology \
  --model codex/gpt-5.4 \
  --prediction-audit-model codex/gpt-5.4 \
  --prediction-audit-attempts 1 \
  --mechanism-audit-model codex/gpt-5.4 \
  --mechanism-audit-attempts 1 \
  --theories input_text/theories/18_brumaire_rival_frameworks.txt \
  --source-packet docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json \
  --inference-design input_text/inference_designs/18_brumaire_theory_first.json \
  --trace-id plan016-live-brumaire-mechanism-ontology \
  --max-budget 5
```

The non-mocked run completed in 5,937.9 seconds with 27 successful semantic
calls and no recorded errors:

- 12 events and 97 evidence items from all seven packet sources;
- three theory-first rivals and three accepted pair contracts;
- 30 final dependence groups covering 97/97 evidence items;
- two independent discriminator audits, with nine rejected rows compressed
  below 2x after the single configured re-elicitation;
- seven evidenced mechanism stages and eight forward edges;
- one independent mechanism audit, accepted with no material findings; and
- `result.json` plus `report.html`.

Fresh current-code integrity validation passed for the exact mechanism and
audit artifacts. The candidate and critic hashes agree; the distinct final hash
matches the deterministic trace reconstructed from that candidate plus the
critic-authorized summaries. The report includes the cumulative repair surface
and correctly reports no constraints for this no-repair run.

`make audit-result` reported automated analysis readiness 100/100,
methodology-contract coverage 15/15, and broader claim-scope readiness 82/100.
It explicitly did not assess independent academic argument quality or
historical truth. The cap comes from the unresolved high-priority private
correspondence gap.

## Live Adversarial Repair Replays

A fresh exact-schema mechanism run produced a real material `o1` finding. Its
replacement received the typed ledger but discarded previously accepted
chamber-clearing and late-night legalization content; the terminal critic
blocked. This disproved the first implementation and led to accepted-stage
preservation constraints.

Replaying the exact retained `o1` candidate and real critique through the
corrected producer yielded:

- eight input constraints: one material repair and seven accepted-stage
  preservation constraints;
- eight evidenced replacement stages;
- zero evidence-free stages; and
- every preserved evidence ID retained.

The next critic initially mislabeled an already represented ratification trace
as an omitted stage. A deterministic grounding-overlap control was added.
Against the same candidate, a fresh non-mocked critic produced no material
omission and instead issued the proper typed material-stage judgment against
`s8`. This remains an honest bounded block: preservation and ontology now work,
but one replacement is not guaranteed to settle every defensible granularity
question.

## Post-Merge Adversarial Audit And Correction

A post-merge execution probe disproved the stronger preservation claim in the
first completion. The resolver accepted a two-attempt fixture with five intact
ledger constraints after the replacement silently dropped preserved evidence
`e1`. The defect was architectural: only the producer received the ledger, the
terminal critic did not, and integrity reconstructed ledger presence without
checking satisfaction.

The correction adds typed `MechanismRepairConstraintJudgment` records to every
replacement critique. The independent critic receives the complete ledger,
reviews every constraint exactly once, and maps satisfaction to candidate
stages/edges. Deterministic code verifies exact coverage, known references, and
retention of all cited evidence/predictions on those objects. `unsatisfied`
remains a material finding under the existing bounded retry stop.

The live non-mocked correction run is retained at
`output/plan016_constraint_satisfaction_live/`:

- real Brumaire extraction, frozen rivals, testing, discriminator audit, and
  source-scope context were reused from the canonical Plan 016 result;
- a structurally valid seven-stage candidate deliberately combined troop
  expulsion with the distinct late-night legalization session;
- the first `codex/gpt-5.4` critic required material revision of `s6`;
- the replacement producer received one material constraint plus six
  accepted-stage preservation constraints;
- the terminal critic covered all seven exact constraints, judged all seven
  satisfied, and mapped the material split to replacement stages `s6`/`s7` and
  edge `e6`;
- deterministic integrity accepted an eight-stage replacement and applied one
  critic-authorized edge weakening;
- synthesis was regenerated from the repaired DAG, producing a fresh
  `result.json` and `report.html`; and
- `make audit-result` reported 100/100 automated readiness, 15/15 methodology
  coverage, and 82/100 broader claim scope while explicitly leaving academic
  argument quality and historical truth unassessed.

The exact recorded `llm_client` traces are:

- call `14855330`,
  `plan016-constraint-satisfaction-live-mechanism-audit-1`, 209.797 seconds;
- call `14855379`,
  `plan016-constraint-satisfaction-live-mechanism-repair-1`, 186.498 seconds;
- call `14855392`,
  `plan016-constraint-satisfaction-live-mechanism-audit-2`, 167.201 seconds;
  and
- call `14858815`,
  `plan016-constraint-satisfaction-live-synthesis`, 130.866 seconds.

The correction is committed as `25e7383`. The live calls executed against the
same critic prompt, schema, and orchestration in that commit. The final
target-specific grounding tightening changed only deterministic validation
(stage constraints can no longer borrow evidence from edges, or vice versa);
the retained live result was revalidated successfully under `25e7383`.

Full-trace inspection confirmed that the first critic received the conflated
candidate and required `stage:s6` revision; the replacement prompt contained
the material demand plus six preservation instructions; the terminal critic
prompt contained all seven exact IDs and its response covered all seven; and
the synthesis prompt contained the repaired `s6`/`s7` split. The exact
candidate, audit lineage, report, result, and run log are retained together.

The prompt-length concern is primarily data, not instruction prose. After the
constraint-satisfaction correction, mechanism producer and critic templates are
4,295 and 6,731 characters. The
full live producer/critic messages were 189,109/154,283 characters; the
eight-constraint preservation replay producer was 199,589 characters. Accepted
stage preservation added a bounded roughly 5% to that producer message, while
the corpus and typed inference artifacts remain the dominant scaling target.

## Segment Boundary

At reviewed `onto-canon6` commit `5b5b3631`, producer-owned
`AtomicSourceDocumentV1`, `DocumentSegmentationPlanV1`, and bounded window
orchestration exist on
`handoff/plan0145-preprocessing-v13-20260723`, not `origin/main`. Supported
adapters cover PDF, structured document maps, and Slack event graphs; no
source-faithful plain-text route currently produces the admitted Brumaire OCR
text. Process tracing therefore does not duplicate preprocessing or treat
segments as evidence. The successor remains gated on upstream selection and a
plain-text producer.

## Remaining Concerns

- The canonical full-corpus run remains slow and prompt-heavy; segmentation is
  still required before another 77,854-character held-out replay.
- Constraint-aware preservation now blocks unreviewed or ungrounded regression,
  but semantic satisfaction remains an independent LLM judgment rather than
  historical ground truth, and one retry need not resolve every defensible new
  granularity concern.
- Pre-correction repaired artifacts lack typed constraint-satisfaction
  judgments and therefore fail current cached/exported integrity checks. They
  remain historical evidence, not resumable accepted results; recovery requires
  rerunning from the admitted source corpus.
- The secondary evidence network still has many isolated but explicitly
  triaged evidence nodes. The primary mechanism DAG is connected; these two
  surfaces must not be conflated.
- Cross-case calibration is still needed before generalizing mechanism-critic
  behavior or claiming publication-strength analysis.

## Verification

- Focused final suite: 132 passed.
- Full repository gate after documentation reconciliation: 622 passed, 2
  skipped, six expected warnings; mypy,
  real-LLM compliance, Markdown links, and generated-governance sync passed.
- Plan validator and required-test map: passed with 128 mapped tests.
- Live full E2E and output audit: passed as described above.
- Exact-schema producer, material repair, preservation replay, and corrected
  critic controls: executed with real `codex/gpt-5.4` calls.
- Post-merge constraint-satisfaction repair path: accepted after two live
  audits with 7/7 terminal constraint judgments and fresh synthesis/report.
