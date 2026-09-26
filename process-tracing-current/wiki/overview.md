---
type: Overview
title: Process Tracing Current Repo Overview
description: Current-state synthesis of the active automated process tracing repo.
tags: [process-tracing, current-state, orientation]
created: 2026-06-24
updated: 2026-09-24
sources: [../../AGENTS.md, ../../docs/START_HERE.md, ../../docs/GOAL.md, ../../docs/INITIATIVE_ROADMAP.md, ../../docs/CURRENT_STATUS.md, ../../docs/ARCHITECTURE.md]
confidence: high
---

# Summary

The active repo implements an LLM-first process tracing pipeline that extracts
evidence, generates competing causal hypotheses, tests evidence against those
hypotheses, gates rival and discriminator quality, performs dependence-aware
deterministic comparative-support updating, audits a temporal mechanism DAG,
synthesizes an analytic narrative, and renders audit-oriented outputs.

The current goal is a credible **v1 experimental research prototype**: bounded
convergence, one external scholarly-control validation, and a source-steppable
demo UI ([`docs/GOAL.md`](../../docs/GOAL.md)). It is not generic qualitative
coding, and it makes no general PhD-level claim. The repo wiki is a compiled orientation layer for
that active system. It must be checked against active repo sources before any
implementation decision.

The current critical path (Brian, 2026-09-24) is Plan 050 (targeted mechanism
repair, then Plan 046's bounded audit in the normal route), then Plan 049
(CONTROL-002 bounded Luna recovery), then Plan 047 (blind CONTROL-002 run and
comparison with a published study), then Plan 048 (demo UI). The authoritative
order and next move live in [`docs/START_HERE.md`](../../docs/START_HERE.md);
this page only summarizes them.

# Current Orientation Links

- [Start Here](../../docs/START_HERE.md)
- [Goal](../../docs/GOAL.md)
- [Architecture Spine](/wiki/architecture/architecture-spine.md)
- [Initiative Roadmap](../../docs/INITIATIVE_ROADMAP.md)
- [Current Status](../../docs/CURRENT_STATUS.md)
- [SOTA+ Target Architecture](/wiki/architecture/sota-target-architecture.md)
- [Archive And Wiki Policy](/wiki/sources/archive-policy.md)
- [Evidence Policy](/wiki/sources/evidence-policy.md)
- [Design-Plan Compliance Audit](/wiki/sources/design-plan-compliance-audit.md)
- [Archive Migration Review 2026-06-24](/wiki/plans/archive-migration-review-2026-06-24.md)
- [Interactive Trace Execution Host](/wiki/plans/interactive-trace-execution-host.md)
- [Source Design Engine](/wiki/plans/source-design-engine.md)

# Current Decision

Continue, but freeze breadth: finish Plan 050, then CONTROL-002, before any
UI or new capability work. The portfolio synthesis demo that chained
qualitative coding into Process Tracing is paused until this path completes
(see [`docs/CURRENT_STATUS.md`](../../docs/CURRENT_STATUS.md)).

# Citations

[1] `../../AGENTS.md` and `../../docs/START_HERE.md`
[2] `../../docs/INITIATIVE_ROADMAP.md`
[3] `../../docs/CURRENT_STATUS.md`
[4] `../../docs/ARCHITECTURE.md`
