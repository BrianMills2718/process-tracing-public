---
status: active
owner: process-tracing
updated: 2026-07-24
---

# Design-Plan Compliance Audit

This audit checks the active design artifacts against the current shared
`initiative-roadmap`, `bounded-design`, and UI planning procedures. The former
`design-plan` requirements are preserved as boundary, contract, schema,
data-flow, runtime-sequence, mockup, and verification expectations.

## Verdict

The initiative now has a canonical outcome roadmap with stakeholder outcomes,
capability and dependency maps, critical path, claim ladder, scale economics,
and reset conditions. `ARCHITECTURE.md` owns system-wide boundaries, contracts,
schemas, data flow, and backward runtime reasoning. Plans 010-020 provide
bounded designs for the current seams.

One requirement is enforced prospectively rather than retroactively:
significant future UI surfaces and cross-seam contract changes must include a
synthetic mockup and, for non-trivial contract work, a planning notebook or an
explicit waiver in the slice plan.

## Compliance Matrix

| Requirement | Status | Evidence |
| --- | --- | --- |
| Initiative outcomes and value path | Satisfied | `docs/INITIATIVE_ROADMAP.md#North-Star`, `#Backward-Value-Path`, `#Outcomes` |
| Capability/dependency/critical-path roadmap | Satisfied | `docs/INITIATIVE_ROADMAP.md#Capability-Map`, `#Dependency-Map`, `#Shortest-Critical-Path` |
| Frame goals and constraints | Satisfied | `docs/ARCHITECTURE.md#Frame`, `docs/PROJECT_THEORY_AND_GOALS.md` |
| Methodology/scope rationale | Satisfied | `docs/adr/0001_process_tracing_methodology_spine.md`, `docs/METHODOLOGY.md` |
| SOTA and borrow-vs-build | Satisfied | `docs/research/PROCESS_TRACING_SOTA_REVIEW_2026.md`, `docs/ARCHITECTURE.md#Frame` |
| Clean active artifact set | Satisfied | `docs/ARCHIVE_POLICY.md`, `docs/EVIDENCE_POLICY.md`, external archive wiki |
| Modality split | Satisfied | `docs/ARCHITECTURE.md#Modality-Split`, current roadmap and active-plan modality decisions |
| Boundary diagram | Satisfied and tested | `docs/ARCHITECTURE.md#Boundary-Diagram`, `tests/test_architecture_docs.py` |
| Domain model diagram | Satisfied and tested | `docs/ARCHITECTURE.md#Domain-Model-Diagram`, `tests/test_architecture_docs.py` |
| Data-flow / contract diagram | Satisfied and tested | `docs/ARCHITECTURE.md#Data-Flow-And-Contract-Diagram`, `tests/test_architecture_docs.py` |
| Typed contracts and failure semantics | Satisfied | `docs/ARCHITECTURE.md#Data-Flow-And-Contract-Diagram` contract table |
| Backward runtime pass | Satisfied and tested | `docs/ARCHITECTURE.md#Backward-Runtime-Pass`, `tests/test_architecture_docs.py` |
| Risk-ordered vertical slice roadmap | Satisfied | `docs/INITIATIVE_ROADMAP.md`, Plans 017-020 |
| Live concern register | Satisfied | `docs/plans/sota_plus_concern_register.md` |
| Audit and cleanup in done-when | Satisfied | Active-plan completion criteria and `docs/CURRENT_STATUS.md` |
| Synthetic mockups for UI/significant seams | Historical evidence retained externally | Archive transaction `~/archive/process_tracing/20260724_125555/` records the completed Plan 010-012 mockups; current significant seams require their own pre-implementation artifact or explicit waiver. |
| Notebook for non-trivial contract work | Explicit Plan 011-012 waivers | Each slice plan records why typed fixtures plus live staged-host execution are the more direct decision instrument |
| Post-implementation evidence and concern closure | Partial, truthfully open | Plans 011-18 have bounded evidence; Plans 019-020 and the canonical integrated demonstration remain open in `docs/CURRENT_STATUS.md` |

## Notes

The current architecture doc is intentionally a design-plan artifact, not a full
schema dump. The source of truth for executable schema remains the Pydantic
models in `pt/`, especially `pt/schemas.py`, `pt/source_packet.py`, and the
source acquisition/workbench contract surfaces.

The original workbench predates the explicit mockup/notebook gate. Later UI and
contract plans record mockups or decision-specific waivers. Plan 020 was created
after a live semantic defect was reproduced; it is a remediation plan, not a
claim that pre-implementation design preceded the defective implementation.
Future significant seams still require the applicable artifact before code.
