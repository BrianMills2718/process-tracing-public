# Process Tracing Validation

This document owns the project's evidence-to-claim boundary. Read [`START_HERE.md`](START_HERE.md) and [`CURRENT_STATUS.md`](CURRENT_STATUS.md) for live execution state.

## Current posture

Engineering validity is strong; general methodological validity is not yet established. The next validation step is deliberately **not** a generic benchmark score or unconstrained expert rating. It is a published scholarly process-tracing reconstruction paired with substantially the same source material.

## What is strongly evidenced

- typed, tested research-stage contracts;
- exact source/span provenance and source-scope limitations;
- governed model/reasoning/trace/budget custody;
- deterministic hashes, integrity checks, comparative-update math, and exact replay;
- negative controls where structurally valid outputs were rejected for semantic defects;
- source-steppable report/workbench artifacts;
- Plan-046 bounded mechanism convergence on the retained Romania failure class.

Plan 046's Romania Terra Medium canary completed one discovery audit, one repair, and one closed-world verification in 3 semantic calls after mechanism construction. It froze 9 material defects and verified 9/9 resolved with no protected-stage regressions. This licenses a bounded convergence claim, not historical truth.

## External-control validation design

The preferred design for the current milestone is:

1. select a published process-tracing study with an openly obtainable underlying source corpus;
2. freeze a neutral causal question and corpus before evaluation;
3. seal the paper, abstract, author theory labels, annotations, and any answer-key notes;
4. run the system on sources only;
5. hash-bind the terminal blind result;
6. unseal the published study only after the hash exists;
7. compare the system's reconstruction to the scholar's reconstruction on predetermined dimensions.

The paper is an **external scholarly reconstruction control**, not uncontested historical truth.

### CONTROL-002

Current control: Murat Toman (2025), *Assessing CIA Intelligence on Türkiye During the Cuban Missile Crisis*.

Blind Corpus A is the CIA 112-document collection derivative, SHA-256 `cabcabf2c7f5ea5f7071d0452dd5b82baa38c9dc701170332cecc22a9a7e8c8e`.

Frozen comparison dimensions after blind completion:

- central mechanism/reconstruction recovery;
- temporal ordering;
- conditioning/context;
- rival/alternative explanations;
- material omissions;
- invented or overclaimed causal content;
- source criticism and source limitations;
- empirical versus interpretive classification;
- claim/uncertainty calibration;
- source→observation→inference traceability.

A second condition may later supply the paper's frozen causal proposition/observable implications while withholding evidentiary analysis. That separates discovery ability from theory-testing ability. It is not required before the first demo milestone.

## CONTROL-002 technical history

A1 failed at extraction chunk 21 after repeated malformed structured output. Investigation found a real Responses transport defect in the pinned `llm_client`: explicit `max_tokens` was discarded instead of translated to `max_output_tokens`. The minimal fix is `llm_client` commit `3da87cb10d38f66748668883f4ffdc669ce0d29f`, pinned by `process_tracing` commit `12acdb307c421d0c1a0aa113294362e6f31c6b48` on the validation branch.

Patched exact-chunk canaries demonstrated successful Sol and Terra structured responses, but route behavior remains stochastic enough to preserve bounded retries/failover.

A2 tested DeepSeek High across the full extraction corpus and was terminated by chunk 3 because repeated empty/invalid outputs and multi-minute stalls made it a poor operational route. This is route evidence, not a semantic invalidation of its chunk-21 artifact.

## What the first control can license

If CONTROL-002 is strong, it can support a bounded claim such as:

> On this frozen archival corpus, the method-constrained system independently reconstructed the major causal sequence and source-qualified argument found in a published process-tracing study, with inspectable differences and no answer-key exposure.

It cannot by itself license general PhD-level performance, universal historical truth, representative source adequacy, calibrated probabilities, or superiority across domains.

## What remains after the demo milestone

Broader research can later use additional published-paper/source-corpus controls, ablations, model/judge calibration, and representative user studies. Generic unstructured-LLM baselines may be useful as secondary evidence, but they do not replace the source-matched scholarly control.

## Numerical validity

Numerical evidence magnitudes remain experimental. Model-elicited likelihood/evidentiary values are not calibrated `P(E|H)` or probabilities that a hypothesis is historically true. Plan 043 remains deferred until a stronger numerical claim is needed.

## Claim ladder

| Level | Current disposition |
|---|---|
| Method-aware AI engineering / structured causal workflow | supported |
| Replayable source-grounded artifacts on selected cases | supported |
| Bounded mechanism-audit convergence on Romania failure class | supported |
| Alignment with a published same-source process-tracing reconstruction | **currently being tested in CONTROL-002** |
| General expert/PhD-level performance | unvalidated |
| Calibrated numerical inference | unvalidated |
| Production research service | unvalidated / out of current scope |

## Verification discipline

Preserve exact model, reasoning effort, trace, budget, corpus hash, runtime revision, and failed artifacts. Never open the sealed answer key before the blind terminal result is hashed. Do not reroll a blocked or indeterminate result merely to make the comparison look better.
