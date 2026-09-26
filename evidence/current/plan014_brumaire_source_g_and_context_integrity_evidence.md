# Plan 014 Evidence - Brumaire Source G and Context Integrity

## Source Acquisition

- Authoritative Napoleonica correspondence catalog checked for 30 September
  through 9 November 1799: five Napoleon letters, none to Sieyes, Lucien,
  Murat, Roederer, or Talleyrand, and no entries from 1 through 9 November.
- Scholarly source acquired:
  `https://doi.org/10.4000/ahrf.13360`.
- Correct admitted excerpt:
  2,502 characters, SHA-256
  `0e257718bd65bbe32ea16f73993f2ec1cecfccc292b027790cb08afbabdbc61f`.
- Corrected held-out session:
  `acq_20260723_090745_dec4c545_186223`.
- Corrected held-out evaluation:
  `eval_a1150704faa7`.

The held-out result treated all material as one scholarly transmission chain,
retained the closing qualification that Boulay said Sieyes was mistaken, and
left all three rivals fragile. Initial 2x candidates were repaired; no moderate
candidate remained in the terminal held-out audit.

## Correctness Fixes

The audit found and corrected:

1. source scope absent from discriminator audit and synthesis;
2. source scope absent from temporal mechanism production and critique;
3. synthesis output not guaranteed to disclose its source-scope boundary;
4. exact source quotes, rival mechanisms, and evidence repeated per
   discriminator candidate;
5. full discriminator history repeated in the mechanism producer;
6. rejected-candidate payloads repeated in Pass 3 repair;
7. repeated extraction `source_text` in synthesis;
8. invalid control characters accepted in mechanism model text; and
9. an operator review that mistakenly used evidentiary text as an exclusive
   end delimiter. The selection contract is now explicit and the source was
   readmitted with a following unique delimiter; and
10. exact-quote registry identity based only on quote text, which could conflate
    identical wording from distinct source spans. Registry identity now includes
    quote text, source ID, and span ID, with a regression control.

## Prompt Measurements

| Context | Before | After | Reduction |
|---|---:|---:|---:|
| Held-out discriminator candidate payload | 32,147 chars | 16,408 chars | 48.96% |
| Mechanism discriminator context | 66,173 chars | 7,664 chars | 88.42% |
| Live held-out mechanism prompt | 103,083 chars | 36,647 chars | 64.45% |
| Live held-out repair prompt | 167,048 chars | 96,920 chars | 41.98% |
| Canonical synthesis prompt | 352,851 chars | 307,867 chars | 12.75% |

Exact quote registry probes found `Talleyrand et moi` and
`On me dit, mon cher ami` once each in the held-out auditor prompt.

## Canonical Live E2E

Command:

```bash
python -m pt input_text/source_packets/18_brumaire_source_packet.txt \
  --output-dir output/plan014_live_brumaire_source_g \
  --model codex/gpt-5.4 \
  --prediction-audit-model codex/gpt-5.4 \
  --prediction-audit-attempts 1 \
  --mechanism-audit-model codex/gpt-5.4 \
  --mechanism-audit-attempts 1 \
  --theories input_text/theories/18_brumaire_rival_frameworks.txt \
  --source-packet docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json \
  --inference-design input_text/inference_designs/18_brumaire_theory_first.json \
  --trace-id plan014-live-brumaire-source-g \
  --max-budget 5
```

The non-mocked run completed in 5,193.1 seconds:

- 18 events and 99 evidence items;
- all seven packet sources represented;
- three hypotheses and three accepted rival-pair contracts;
- 27 terminal dependence groups covering 99/99 items;
- discriminator attempts: `30 (13 accepted/17 rejected)` ->
  `5 (3 accepted/2 rejected)` -> terminal enforcement and three unchanged
  acceptances;
- three absence findings, none damaging;
- seven temporal stages and seven forward edges;
- mechanism audit accepted in one attempt;
- h1 comparative support `0.276037`, residual `0.249511`, h3 `0.238823`,
  h2 `0.235629`;
- h1 `indeterminate`, h2/h3 `weakened`, all fragile; and
- unstable leading rank.

Final artifacts:

- `output/plan014_live_brumaire_source_g/result.json`
  SHA-256 `bd29d569dfe56217b5eaad31391ec21e8a00efbb826d8eab231756f3671aa623`.
- `output/plan014_live_brumaire_source_g/report.html`
  SHA-256 `9ce7ea4c1d954608bcf650aab23a79555669c832dc2100a71ed486cec526b16f`.
- compact synthesis trace:
  `plan014-live-brumaire-source-g-synthesis-compact`, call `14690897`.
- normalized repair trace:
  `plan014-normalized-repair-live`, call `14690894`.

## Automated Audit

`make audit-result` reported:

- automated analysis readiness: `100/100`;
- broader claim-scope readiness: `82/100`;
- methodology contract coverage: `15/15`;
- historical truth: not assessed;
- independent academic argument grade: not assessed;
- source coverage: `7/7`; and
- optimality: `optimal_given_accepted_sources`.

The 100 score is not a claim of perfect historical analysis or unqualified PhD
quality. The high-priority direct-correspondence gap remains partially
mitigated, and `h1` versus `h3` has no accepted-corpus discriminator.

## Adversarial Review

Target: Source G promotion and canonical seven-source readout.
Stage: corpus-conditional pilot.
Next decision: whether another public-source iteration is useful or direct
archive/deputy-side acquisition is required.
Review budget: three blockers, five later concerns.
Non-goals: historical ground truth and publication certification.
Stopping rule: stop when promotion and next acquisition mode are decidable.

Findings:

- **Resolved blocker, observed:** Source-level provenance did not reach every
  semantic stage, and synthesis could overstate transcribed excerpts. Source
  scope now reaches testing, discriminator audit, absence, mechanism producer,
  mechanism critic, and synthesis; deterministic output disclosure is concise.
- **Resolved blocker, observed:** the initial admitted span omitted the
  end delimiter by contract, but the review had used evidentiary text as that
  delimiter. The contract now says end-exclusive, and the corrected source
  retains the complete Boulay qualification.
- **No remaining promotion blocker:** Source G adds bounded brokerage evidence
  and archive locators. Dependence, temporal ambiguity, and lack of facsimile
  are visible and prevent it from closing the direct-correspondence gap.

Experiment improvements:

- acquire inspected `29 AP`/`284 AP`/`215 AP`/`176 AP`/`400 AP` material; and
- acquire independent Council of Five Hundred eyewitness or proceeding records.

Important later:

- calibrate hierarchical dependence strengths and cross-classified lineage;
- further compact full-corpus synthesis/mechanism contexts before multi-case
  scale; and
- consume a future `onto-canon6` typed chunk/span manifest without treating
  chunks as independent evidence.

Verdict: proceed with bounded Source G promotion and direct-source acquisition;
do not claim publication-strength resolution.

## Final Verification

- Focused affected suite: `176 passed`, six expected warnings.
- Full repository gate: `601 passed`, `2 skipped`, six expected warnings.
- Mypy: clean across 48 source files.
- Real LLM compliance: `14/14`.
- Markdown links: valid.
- Generated `AGENTS.md`: synchronized with canonical governance.
- Source-packet JSON: valid.
- Canonical `result.json` and `report.html`: hashes match the values above.
- Pre-landing review: one provenance collision auto-fixed; no unresolved
  critical or informational code finding remains.
