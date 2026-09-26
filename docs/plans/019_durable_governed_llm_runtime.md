---
plan_id: "process_tracing#19"
dependencies: []
dependencies_reviewed: "2026-09-15"
---
# Plan 019 - Durable Governed LLM Runtime

**Status:** Complete (2026-09-25) — every acceptance criterion verified; launcher in daily use
**Type:** implementation
**Priority:** Critical
**Blocked By:** Plan 018
**Blocks:** repeatable live execution without modifying shared environments

## Gap

**Current:** Plan 018 rejects the ambient editable `llm_client` checkout
because it is stale. Live certification used a temporary exact detached
worktree, but removing that worktree leaves the documented command unusable
unless an operator reconstructs `PYTHONPATH` manually. The project-local
virtualenv is also stale: its `pytest` entry point names a deleted interpreter.

**Target:** A project-owned launcher provisions the manifest-selected client
revision into a durable user runtime outside `~/projects`, validates revision
and tracked cleanliness on every launch, and executes PT modules with the exact
runtime first on `PYTHONPATH`. Canonical Make targets use this launcher.

**Why:** Fail-closed governance must still provide a reproducible path to run.
Changing the shared environment or the unrelated client branch would create
cross-project coupling.

## References Reviewed

- `config/llm_client_runtime.json` and `pt/runtime_binding.py`
- `pt/__main__.py`, `pt/workbench.py`, and `pt/assistant.py`
- `Makefile` live execution targets
- Plan 018 live evidence and C-053/C-054
- `CLAUDE.md`

## Pre-Made Decisions

1. The durable runtime lives under
   `~/.local/share/process_tracing/llm_client/<revision>`, outside agent search.
2. It is a detached Git worktree from `LLM_CLIENT_SOURCE_REPO`, defaulting to
   `~/projects/llm_client`; no branch is changed.
3. Provisioning and launch both validate exact revision and tracked
   cleanliness.
4. The launcher uses `os.execvpe` so signals, exit status, and the real CLI
   process remain intact.
5. `PT_LLM_CLIENT_RUNTIME_ROOT` may relocate the durable store.

## Boundaries

```mermaid
flowchart LR
    M[Runtime manifest] --> L[Governed launcher]
    S[llm_client source Git repo] --> P[Provision detached worktree]
    P --> D[Durable user runtime]
    D --> L
    L -->|validated PYTHONPATH| PT[PT module]
    PT --> V[Plan 018 runtime validator]
    V --> C[llm_client calls]
```

## Contracts And Data Flow

```mermaid
sequenceDiagram
    participant O as Operator / Make
    participant L as Launcher
    participant G as Git
    participant D as Durable runtime
    participant P as PT process
    O->>L: provision
    L->>G: verify source contains manifest revision
    L->>G: worktree add --detach
    G-->>D: exact worktree
    O->>L: run module + args
    L->>D: verify HEAD and tracked cleanliness
    L->>P: exec with runtime + repo PYTHONPATH
    P->>P: Plan 018 import validation
```

Launcher contract:

| Command | Input | Output | Failure |
|---|---|---|---|
| `provision` | manifest, source repo, runtime root | exact detached worktree path | missing revision, conflicting path, dirty/mismatched worktree |
| `check` | manifest, runtime root | validated path | absent, stale, dirty, non-Git |
| `run` | module and arguments | replaced PT process | any failed check before import |

## Files Affected

- `scripts/runtime/llm_client_runtime.py`
- `tests/test_runtime_launcher.py`
- `Makefile`
- `CLAUDE.md`, `docs/ARCHITECTURE.md`, plan index, evidence

## Required Tests

| Test | Verifies |
|---|---|
| provision fixture | exact detached worktree is created |
| repeated provision | idempotent clean validation |
| wrong existing revision | fails closed |
| dirty existing runtime | fails closed |
| run environment | runtime and repo lead `PYTHONPATH` |

## Acceptance Criteria

Audited 2026-09-25 on `master` at `2b55281`; each line names the check that
was run.

- [x] Provisioning never changes the source checkout branch or tracked files.
  Evidence: `test_provision_is_exact_idempotent_and_does_not_move_source`
  asserts the source branch and `git status --porcelain` are unchanged.
- [x] Repeated provisioning is idempotent.
  Evidence: the same test provisions twice and gets the same validated path.
- [x] Missing, stale, or dirty runtime fails before PT import.
  Evidence: `test_validate_rejects_missing_runtime`,
  `test_validate_rejects_wrong_revision`, `test_validate_rejects_tracked_changes`,
  and `test_run_fails_before_exec_when_runtime_missing` (added 2026-09-25:
  `main(["run", ...])` returns 1 and never reaches `os.execvpe`).
  `pytest tests/test_runtime_launcher.py` -> 9 passed.
- [x] Canonical run, assistant, and workbench targets use the launcher.
  Evidence: `make -n run`, `make -n source-packet-draft` (assistant),
  `make -n workbench`, and `make -n source-packet-run` each expand to
  `scripts/runtime/llm_client_runtime.py run pt|pt.assistant|pt.workbench`.
- [x] A live structured probe runs through the durable launcher.
  Evidence: 2026-09-25, `llm_client_runtime.py check` returned
  `~/.local/share/process_tracing/llm_client/3da87cb…` (exit 0); a one-call
  `pt.llm.call_llm` probe launched with `llm_client_runtime.py run` imported
  `llm_client` from that path, received `PT_LLM_CLIENT_RUNTIME_REVISION=3da87cb…`,
  and returned a schema-valid response from `openrouter/openai/gpt-5.6-luna`
  (trace `process_tracing/plan019_probe/83df8296`, 0.8 s). The first attempt
  without `reasoning_effort` failed loud in `llm_client` policy, as intended.
- [x] `make check` passes.
  Evidence: 2026-09-25, `make check` on the rebased audit branch: 1531 passed, 4 skipped; mypy clean; all checks passed (the 7 former master failures were fixed in PR #210).

## Nonclaims

This provisions source execution for the current local Git contract. It is not
a package-release or deployment provenance system.

## Plan 237 Observed-Run Extension

The governed manifest now selects released `llm_client` revision
`68949c9427ae4e2249aa2d6bc51949739385c275`. The launcher passes that revision
and a `sha256:` manifest digest into child processes. The frozen central-review
executable starts strict outer-run custody before application validation and
uses slash-descendant call traces.

Deterministic verification passes 697 repository tests with 3 skips, plus 45
focused runtime/review tests with 1 skip. The first non-mocked Luna-medium probe
exposed a legacy shared-database status constraint; `llm_client` PR #127
repaired it with row-preserving migration coverage. The unchanged rerun then
retained `failed_after_call_start`, one linked call, `provider_dispatched`, one
native-schema attempt, and gateway/provider-confirmed HTTP 404 attribution.
This closes the observed-run integration receipt, not Plan 019's broader
integrated workflow closeout and not Luna model-quality certification.
