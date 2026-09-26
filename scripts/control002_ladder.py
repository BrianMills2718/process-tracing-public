#!/usr/bin/env python3
"""Plan 049 CONTROL-002 cheap scale ladder: document subsets and gate metrics.

This is the maintained successor to the frozen CONTROL-002 A1/A2/A3 runners,
which stay in the control data root as historical evidence and are never
invoked. The ladder runs the normal pipeline entrypoint (``make run``) on a
small subset of Corpus A and measures what Plan 049 gates on.

Subcommands:

``list``
    Print the numbered documents recovered from the frozen corpus page markers.
``prepare``
    Write an exact page subset for selected documents plus a hash manifest.
``metrics``
    Read the run's LLM calls and budget reservations from the shared
    observability store and the run's ``result.json``; write gate metrics.

Document numbering comes from each page's leading ``N.`` / ``N. (Continued)``
line in the CIA collection. It is used only to choose which exact pages enter a
ladder rung; the model-facing text of each page is copied byte-for-byte.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CONTROL_ROOT = Path.home() / "projects/data/process_tracing/control_002_cuban_jupiter"
CORPUS_PATH = CONTROL_ROOT / "raw/corpus_a_cia/CIA_112_documents_model_facing_pages_23-354.txt"
CORPUS_SHA256 = "cabcabf2c7f5ea5f7071d0452dd5b82baa38c9dc701170332cecc22a9a7e8c8e"
RESEARCH_QUESTION = (
    "How did U.S. intelligence assessments and allied reactions shape "
    "decision-making over the Jupiter missiles in Türkiye and Italy during the "
    "Cuban Missile Crisis and its aftermath?"
)
LUNA_MODEL = "openrouter/openai/gpt-5.6-luna"

# Declared Plan 049 stop thresholds (slice D step 4).
MAX_ANCHOR_EXCLUSION_RATE = 0.20
MAX_PROMPT_CEILING_FRACTION = 0.50
MAX_PER_DOCUMENT_GROWTH = 2.0

PAGE_MARKER = re.compile(r"^===== SOURCE_PDF_PAGE_(\d{4}) =====\n", re.MULTILINE)
DOC_START = re.compile(r"^(\d{1,3})\.\s*\(\s*[Cc]ontinu\s*ed\s*\)|^(\d{1,3})\.\s+\S")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_corpus(path: Path = CORPUS_PATH) -> str:
    data = path.read_bytes()
    observed = _sha256(data)
    if observed != CORPUS_SHA256:
        raise SystemExit(
            f"frozen Corpus A hash mismatch: expected {CORPUS_SHA256}, observed {observed}"
        )
    return data.decode("utf-8")


def split_pages(corpus: str) -> list[tuple[int, str]]:
    """Return (page number, exact page block including its marker line)."""

    matches = list(PAGE_MARKER.finditer(corpus))
    if not matches:
        raise SystemExit("corpus has no SOURCE_PDF_PAGE markers")
    pages = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(corpus)
        pages.append((int(match.group(1)), corpus[match.start() : end]))
    return pages


def documents(corpus: str) -> dict[int, list[tuple[int, str]]]:
    """Group pages by the collection's own leading document number."""

    grouped: dict[int, list[tuple[int, str]]] = {}
    current: int | None = None
    for page_number, block in split_pages(corpus):
        body = PAGE_MARKER.sub("", block, count=1)
        first = next((line.strip() for line in body.splitlines() if line.strip()), "")
        match = DOC_START.match(first)
        if match:
            current = int(match.group(1) or match.group(2))
        if current is None:
            continue
        grouped.setdefault(current, []).append((page_number, block))
    return grouped


def command_list(_: argparse.Namespace) -> int:
    for number, pages in sorted(documents(load_corpus()).items()):
        size = sum(len(block) for _, block in pages)
        first_page = pages[0][1].splitlines()[1:3]
        print(f"{number:3d}  pages={len(pages):2d}  chars={size:6d}  {' '.join(first_page)[:70]}")
    return 0


def command_prepare(args: argparse.Namespace) -> int:
    corpus = load_corpus()
    grouped = documents(corpus)
    requested = [int(item) for item in args.documents.split(",") if item.strip()]
    if not 1 <= len(requested) <= 5:
        raise SystemExit("Plan 049 ladder rungs take one to five documents")
    missing = [number for number in requested if number not in grouped]
    if missing:
        raise SystemExit(f"unknown document numbers: {missing}")
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    blocks = [block for number in requested for _, block in grouped[number]]
    subset = "".join(blocks)
    subset_path = output_dir / "corpus_subset.txt"
    subset_path.write_text(subset, encoding="utf-8")
    manifest = {
        "schema_version": "control002-ladder-subset/v1",
        "plan": "Plan #49",
        "corpus_path": str(CORPUS_PATH),
        "corpus_sha256": CORPUS_SHA256,
        "research_question": RESEARCH_QUESTION,
        "documents": [
            {
                "document_number": number,
                "pages": [page for page, _ in grouped[number]],
                "chars": sum(len(block) for _, block in grouped[number]),
            }
            for number in requested
        ],
        "subset_path": str(subset_path),
        "subset_sha256": _sha256(subset.encode("utf-8")),
        "subset_chars": len(subset),
        "answer_key_excluded": True,
        "corpus_b_excluded": True,
    }
    (output_dir / "subset_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))
    return 0


def _db() -> Any:
    import llm_client.io_log as io_log

    database = io_log._get_db()
    if database is None:
        raise SystemExit("llm_client observability store is unavailable")
    return database


def command_metrics(args: argparse.Namespace) -> int:
    from pt.llm import task_max_prompt_tokens

    scope = args.trace_id
    run_dir = Path(args.run_dir).expanduser()
    database = _db()
    call_rows = database.execute(
        "SELECT id, trace_id, task, model, prompt_tokens, completion_tokens, cost, "
        "error, messages FROM llm_calls WHERE trace_id = ? OR trace_id LIKE ? ORDER BY id",
        (scope, f"{scope}/%"),
    ).fetchall()
    reservation_rows = database.execute(
        "SELECT call_trace_id, reserved_microusd, status, settled_cost_microusd "
        "FROM budget_reservations WHERE scope_trace_id = ?",
        (scope,),
    ).fetchall()
    if not call_rows:
        raise SystemExit(f"no LLM calls recorded under trace scope {scope!r}")

    by_task: dict[str, dict[str, Any]] = {}
    models: set[str] = set()
    errors = 0
    for (
        _call_id,
        _trace,
        task,
        model,
        prompt_tokens,
        completion_tokens,
        cost,
        error,
        messages,
    ) in call_rows:
        models.add(str(model))
        entry = by_task.setdefault(
            str(task),
            {
                "calls": 0,
                "errors": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "cost_usd": 0.0,
                "max_prompt_tokens_observed": 0,
                "max_prompt_chars_observed": 0,
                "prompt_ceiling_tokens": task_max_prompt_tokens(str(task)),
            },
        )
        entry["calls"] += 1
        if error is not None:
            entry["errors"] += 1
            errors += 1
        entry["prompt_tokens"] += int(prompt_tokens or 0)
        entry["completion_tokens"] += int(completion_tokens or 0)
        entry["cost_usd"] += float(cost or 0.0)
        entry["max_prompt_tokens_observed"] = max(
            entry["max_prompt_tokens_observed"], int(prompt_tokens or 0)
        )
        entry["max_prompt_chars_observed"] = max(
            entry["max_prompt_chars_observed"], len(messages or "")
        )
    for entry in by_task.values():
        entry["max_prompt_ceiling_fraction"] = (
            entry["max_prompt_tokens_observed"] / entry["prompt_ceiling_tokens"]
        )

    reservations = [
        {
            "call_trace_id": call_trace,
            "reserved_usd": reserved / 1_000_000,
            "status": status,
            "settled_usd": (settled or 0) / 1_000_000,
        }
        for call_trace, reserved, status, settled in reservation_rows
    ]
    unsafe_forecasts = [
        item for item in reservations if item["settled_usd"] > item["reserved_usd"]
    ]

    result_path = run_dir / "result.json"
    extraction_summary: dict[str, Any] = {"result_json_present": result_path.is_file()}
    if result_path.is_file():
        result = json.loads(result_path.read_text(encoding="utf-8"))
        extraction = result.get("extraction") or {}
        retained = len(extraction.get("evidence", [])) + len(
            extraction.get("hypotheses_in_text", [])
        )
        excluded = len(extraction.get("source_anchor_exclusions", []))
        extraction_summary.update(
            retained_grounded_items=retained,
            excluded_grounded_items=excluded,
            anchor_exclusion_rate=(
                excluded / (retained + excluded) if retained + excluded else 0.0
            ),
            accepted_nodes=sum(
                len(extraction.get(key, []))
                for key in ("actors", "events", "mechanisms", "evidence")
            ),
            causal_edges=len(extraction.get("causal_edges", [])),
        )
    else:
        checkpoints = sorted((run_dir / "extraction_checkpoints").glob("inventory-*.json"))
        excluded = retained = 0
        for checkpoint in checkpoints:
            inventory = json.loads(checkpoint.read_text(encoding="utf-8")).get(
                "inventory", {}
            )
            retained += len(inventory.get("evidence", [])) + len(
                inventory.get("hypotheses_in_text", [])
            )
            excluded += len(inventory.get("source_anchor_exclusions", []))
        extraction_summary.update(
            checkpoint_inventories=len(checkpoints),
            retained_grounded_items=retained,
            excluded_grounded_items=excluded,
            anchor_exclusion_rate=(
                excluded / (retained + excluded) if retained + excluded else 0.0
            ),
        )

    documents_count = int(args.documents_count)
    total_cost = sum(entry["cost_usd"] for entry in by_task.values())
    total_calls = sum(entry["calls"] for entry in by_task.values())
    edge = by_task.get("process_tracing.extract_edges")
    gates = {
        "result_json_written": extraction_summary["result_json_present"],
        "luna_only_no_fallback": models == {LUNA_MODEL}
        or models == {LUNA_MODEL.removeprefix("openrouter/")},
        "zero_anchor_repair_calls": "process_tracing.source_anchor_repair" not in by_task,
        "anchor_exclusion_rate_within_threshold": extraction_summary[
            "anchor_exclusion_rate"
        ]
        <= MAX_ANCHOR_EXCLUSION_RATE,
        "prompts_below_half_ceiling": all(
            entry["max_prompt_ceiling_fraction"] < MAX_PROMPT_CEILING_FRACTION
            for entry in by_task.values()
        ),
        "forecast_never_below_actual": not unsafe_forecasts,
        "within_explicit_budget": total_cost <= float(args.budget),
    }
    metrics: dict[str, Any] = {
        "schema_version": "control002-ladder-metrics/v1",
        "trace_scope": scope,
        "run_dir": str(run_dir),
        "documents": documents_count,
        "explicit_budget_usd": float(args.budget),
        "models": sorted(models),
        "total_calls": total_calls,
        "failed_calls": errors,
        "calls_per_document": total_calls / documents_count,
        "total_cost_usd": total_cost,
        "cost_per_document_usd": total_cost / documents_count,
        "prompt_tokens_total": sum(e["prompt_tokens"] for e in by_task.values()),
        "completion_tokens_total": sum(e["completion_tokens"] for e in by_task.values()),
        "by_task": by_task,
        "forecast_reservations": {
            "count": len(reservations),
            "reserved_usd_total": sum(item["reserved_usd"] for item in reservations),
            "settled_usd_total": sum(item["settled_usd"] for item in reservations),
            "unsafe": unsafe_forecasts,
            "statuses": sorted({item["status"] for item in reservations}),
        },
        "extraction": extraction_summary,
        "edge_prompt_tokens": edge["max_prompt_tokens_observed"] if edge else None,
        "thresholds": {
            "max_anchor_exclusion_rate": MAX_ANCHOR_EXCLUSION_RATE,
            "max_prompt_ceiling_fraction": MAX_PROMPT_CEILING_FRACTION,
            "max_per_document_growth": MAX_PER_DOCUMENT_GROWTH,
        },
        "gates": gates,
    }
    if args.baseline:
        baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        growth = {
            "calls_per_document": metrics["calls_per_document"]
            / baseline["calls_per_document"],
            "cost_per_document": metrics["cost_per_document_usd"]
            / baseline["cost_per_document_usd"],
        }
        baseline_nodes = baseline["extraction"].get("accepted_nodes")
        nodes = extraction_summary.get("accepted_nodes")
        if edge and baseline.get("edge_prompt_tokens") and baseline_nodes and nodes:
            growth["edge_prompt_tokens_per_accepted_node"] = (
                metrics["edge_prompt_tokens"] / nodes
            ) / (baseline["edge_prompt_tokens"] / baseline_nodes)
        metrics["growth_vs_baseline"] = growth
        gates["no_superlinear_growth"] = all(
            value <= MAX_PER_DOCUMENT_GROWTH for value in growth.values()
        )
    metrics["passed"] = all(gates.values())
    output = Path(args.output).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: metrics[key] for key in ("gates", "passed")}, indent=2))
    return 0 if metrics["passed"] else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--documents", required=True, help="Comma-separated document numbers (1-5)")
    prepare.add_argument("--output-dir", required=True)
    metrics = commands.add_parser("metrics")
    metrics.add_argument("--trace-id", required=True, help="Run trace ID (the budget scope)")
    metrics.add_argument("--run-dir", required=True)
    metrics.add_argument("--documents-count", required=True, type=int)
    metrics.add_argument("--budget", required=True, type=float)
    metrics.add_argument("--baseline", default=None, help="Metrics JSON of the previous rung")
    metrics.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    handlers = {
        "list": command_list,
        "prepare": command_prepare,
        "metrics": command_metrics,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
