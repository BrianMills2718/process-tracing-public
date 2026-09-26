"""Replay the normal route's bounded terminal claim repair on a saved blocked result.

Usage (through the governed runtime):
    python3 scripts/runtime/llm_client_runtime.py run scripts.replay_terminal_claim_repair \
        <run_dir with result_blocked_prepublication.json> <output_dir> <trace_id> [attempts]

Runs ``run_bounded_terminal_claim_repair`` on the bounded mechanism route (Luna
Medium, $2 budget scope), then, if the review is accepted, the published-record
check ``require_mechanism_audit_integrity``. Writes ``summary.json``.
"""

import json
import sys
from pathlib import Path

from pt.frozen_terminal_repair import run_bounded_terminal_claim_repair
from pt.llm import llm_run_config
from pt.pass_mechanism_audit import require_mechanism_audit_integrity
from pt.schemas import ProcessTracingResult

run_dir, out_dir, trace_id = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
attempts = int(sys.argv[4]) if len(sys.argv) > 4 else 1
out_dir.mkdir(parents=True, exist_ok=True)
result = ProcessTracingResult.model_validate_json(
    (run_dir / "result_blocked_prepublication.json").read_text(encoding="utf-8")
)
review = result.central_claim_review
assert review is not None and review.status == "blocked"
with llm_run_config(
    max_budget=2.0,
    budget_scope_trace_id=trace_id,
    reasoning_effort="medium",
    model_justification="Plan 050 PT-PORT-017 audited mechanism-prose repair replay",
    llm_timeout=300,
):
    outcome = run_bounded_terminal_claim_repair(
        result,
        review,
        attempts=attempts,
        model="openrouter/openai/gpt-5.6-luna",
        trace_id=f"{trace_id}/run",
        output_dir=out_dir,
        mechanism_audit_route="bounded",
    )
summary = {
    "rounds_run": outcome.rounds_run,
    "failure": outcome.failure,
    "review_status": outcome.review.status,
    "flagged_after": [
        (c.target_id, c.severity)
        for c in outcome.review.claims
        if c.severity != "grounded"
    ],
}
if outcome.review.status == "accepted":
    final = outcome.result
    require_mechanism_audit_integrity(
        final.mechanism_audit_resolution, final.mechanism_trace, final.extraction, final.hypothesis_space
    )
    summary["published_record_check"] = "passed"
    (out_dir / "result.json").write_text(final.model_dump_json(indent=2), encoding="utf-8")
(out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2))
