"""CLI entry point for process tracing pipeline."""

from __future__ import annotations

import argparse
import json
import os
import sys


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Van Evera process tracing: multi-pass LLM pipeline"
    )
    parser.add_argument(
        "input",
        nargs="?",
        help=(
            "Path to input text file. Omit when using "
            "--prepare-hypotheses-only."
        ),
    )
    parser.add_argument("--output-dir", "-o", default=None, help="Output directory (default: output/<basename>)")
    parser.add_argument("--json-only", action="store_true", help="Output JSON only, skip HTML report")
    parser.add_argument(
        "--model",
        "-m",
        default=None,
        help="LLM model override (OpenRouter Luna and DeepSeek V4 Flash are approved)",
    )
    parser.add_argument("--extraction-model", default=None, help="Optional model used only for Pass 1 inventory, consolidation, edge production, and default quote-anchor repair; defaults to --model")
    parser.add_argument("--review", action="store_true", help="Pause after hypothesis generation for human review")
    parser.add_argument("--partition-review", action="store_true", help="Pause after a blocked Pass 2.5 audit for hypothesis editing; the edited partition is re-audited before testing")
    parser.add_argument("--partition-repair-attempts", type=int, default=2, help="Maximum automated hypothesis-partition repairs before failing (default: 2; use 0 to inspect a fail-loud audit without repair)")
    parser.add_argument("--partition-repair-model", default=None, help="Optional stronger or independent model used only to rewrite blocked partitions; the main model re-audits every rewrite")
    parser.add_argument("--grounding-repair-model", default=None, help="Optional model used only for one focused exact-quote anchor repair during refinement; defaults to --model. Extraction never repairs anchors (Plan 049).")
    parser.add_argument("--prediction-audit-model", default=None, help="Model for the independent exact-quote discriminator audit; defaults to the partition-repair model, critic model, then analyst model")
    parser.add_argument("--prediction-audit-attempts", type=int, default=0, help="Optional full Pass 3 re-elicitations after discriminator rejection (default: 0; independent-audit enforcement is deterministic)")
    parser.add_argument("--mechanism-audit-model", default=None, help="Model for the independent mechanism stage/edge audit; defaults to the prediction-audit, critic, partition-repair, then analyst model")
    parser.add_argument("--mechanism-audit-attempts", type=int, default=1, help="Maximum full-DAG replacements after a material mechanism omission (default: 1; edge weakenings are deterministic)")
    parser.add_argument(
        "--mechanism-audit-route",
        choices=("legacy", "bounded"),
        default="legacy",
        help=(
            "Mechanism audit protocol (default: legacy). 'bounded' runs one discovery "
            "audit, at most one targeted repair of only the flagged stages and links, "
            "and one closed-world verification; --mechanism-audit-attempts does not apply."
        ),
    )
    parser.add_argument(
        "--terminal-repair-attempts",
        type=int,
        default=1,
        help=(
            "Maximum surgical prose-patch rounds after the final claim review blocks "
            "publication (default: 1). Each round rewrites only the flagged prose and "
            "keeps every unchanged, previously accepted judgment. 0 stops at the first block."
        ),
    )
    parser.add_argument(
        "--central-claim-review-workers",
        type=int,
        default=1,
        help=(
            "Terminal-review targets processed sequentially by default (default: 1). Each target keeps "
            "its own checkpoint and source-bounded judgment."
        ),
    )
    parser.add_argument("--theories", default=None, help="Path to text file with theoretical frameworks for hypothesis generation")
    parser.add_argument(
        "--qualitative-handoff",
        default=None,
        help=(
            "Path to a qualitative_coding process-tracing handoff. Admits only "
            "anchored synthesis findings as explicitly same-case hypothesis context."
        ),
    )
    parser.add_argument(
        "--theory-contract",
        default=None,
        help=(
            "Path to a supported typed theory-input contract. Mutually exclusive "
            "with --theories."
        ),
    )
    parser.add_argument(
        "--prepare-hypotheses-only",
        action="store_true",
        help=(
            "Consume --theory-contract before corpus exposure, make one hypothesis-"
            "generation call, persist the receipt and hypothesis space, then stop."
        ),
    )
    parser.add_argument(
        "--frozen-hypotheses",
        default=None,
        help=(
            "Path to a typed pre-corpus hypothesis artifact bound to "
            "--theory-contract. Bypasses hypothesis regeneration."
        ),
    )
    parser.add_argument("--research-question", default=None, help="Pin the research question (the outcome to explain). Makes runs reproducible; when omitted the LLM selects it.")
    parser.add_argument("--refine", action="store_true", help="Run analytical refinement; re-run passes 3+ only when the typed delta changes inferential state")
    parser.add_argument("--from-result", default=None, help="Path to existing result.json; reuses passes 1-5 and runs refinement, subject to source, partition, discriminator-audit, and mechanism-audit integrity checks")
    parser.add_argument("--source-packet", default=None, help="Path to source-packet JSON or assistant source-packet artifact. Pins research question and source-scope metadata.")
    parser.add_argument("--segmented-source-document", default=None, help="Path to an upstream AtomicSourceDocumentV1 JSON file; requires --segmentation-plan and --segmentation-producer-revision.")
    parser.add_argument("--segmentation-plan", default=None, help="Path to an upstream DocumentSegmentationPlanV1 JSON file; requires --segmented-source-document and --segmentation-producer-revision.")
    parser.add_argument("--segmentation-producer-revision", default=None, help="Exact 40-character upstream Git revision that produced the segmented-source contracts.")
    parser.add_argument("--priors", default=None, help="Path to typed prior-specification JSON with method, weights, rationale, and provenance. Default: uniform.")
    parser.add_argument("--inference-design", default=None, help="Path to typed inference-design JSON. Default: exploratory full-corpus exposure.")
    parser.add_argument("--critic", action="store_true", default=False, help="Run structural critic pass (Pass 3.7) after diagnostic matrix. Writes result_base.json and critic_delta.json (ablation pair: result_base.json pre-critic vs result.json post-critic). Re-elicits Pass 3 when high-severity findings are present.")
    parser.add_argument("--critic-model", default=None, help="LLM model for the critic pass (Pass 3.7). Defaults to --model. Use a distinct model for independent critique (avoids same-model rationalization). Requires --critic.")
    parser.add_argument("--max-budget", type=float, default=None, help="Aggregate LLM budget cap for the whole run in dollars (default: PT_MAX_BUDGET or 1.0)")
    parser.add_argument("--reasoning-effort", default=os.getenv("PT_REASONING_EFFORT"), help="Explicit llm_client reasoning effort applied to every model in the run (or PT_REASONING_EFFORT).")
    parser.add_argument("--model-justification", default=os.getenv("PT_MODEL_JUSTIFICATION"), help="Durable reason for the selected model route(s), required for governed runs (or PT_MODEL_JUSTIFICATION).")
    parser.add_argument("--llm-timeout", type=int, default=int(os.getenv("PT_LLM_TIMEOUT", "300")), help="Shared-client hard deadline per structured call in seconds (default: PT_LLM_TIMEOUT or 300).")
    parser.add_argument("--trace-id", default=None, help="Stable observability trace ID for every LLM call in this run. Default: generated automatically.")
    args = parser.parse_args()

    if args.critic_model and not args.critic:
        print("Error: --critic-model requires --critic", file=sys.stderr)
        sys.exit(1)

    if args.partition_repair_attempts < 0:
        print("Error: --partition-repair-attempts must be >= 0", file=sys.stderr)
        sys.exit(1)

    if args.prediction_audit_attempts < 0:
        print("Error: --prediction-audit-attempts must be >= 0", file=sys.stderr)
        sys.exit(1)
    if args.mechanism_audit_attempts < 0:
        print("Error: --mechanism-audit-attempts must be >= 0", file=sys.stderr)
        sys.exit(1)
    if args.terminal_repair_attempts < 0:
        print("Error: --terminal-repair-attempts must be >= 0", file=sys.stderr)
        sys.exit(1)
    if args.central_claim_review_workers < 1:
        print("Error: --central-claim-review-workers must be >= 1", file=sys.stderr)
        sys.exit(1)
    segmented_args = (
        args.segmented_source_document,
        args.segmentation_plan,
        args.segmentation_producer_revision,
    )
    hypothesis_context_options = (
        args.theories,
        args.qualitative_handoff,
        args.theory_contract,
    )
    if sum(option is not None for option in hypothesis_context_options) > 1:
        print(
            "Error: --theories, --qualitative-handoff, and --theory-contract "
            "are mutually exclusive",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.qualitative_handoff and not args.research_question:
        print(
            "Error: --qualitative-handoff requires --research-question; the "
            "post-coding artifact does not own the causal question",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.qualitative_handoff and args.from_result:
        print(
            "Error: --qualitative-handoff cannot be combined with --from-result",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.prepare_hypotheses_only and not args.theory_contract:
        print(
            "Error: --prepare-hypotheses-only requires --theory-contract",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.prepare_hypotheses_only and args.input:
        print(
            "Error: --prepare-hypotheses-only does not accept a corpus input",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.frozen_hypotheses and not args.theory_contract:
        print("Error: --frozen-hypotheses requires --theory-contract", file=sys.stderr)
        sys.exit(1)
    if args.frozen_hypotheses and args.prepare_hypotheses_only:
        print(
            "Error: --frozen-hypotheses cannot be combined with "
            "--prepare-hypotheses-only",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.frozen_hypotheses and args.from_result:
        print(
            "Error: --frozen-hypotheses cannot be combined with --from-result",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.frozen_hypotheses and any(
        (args.review, args.partition_review, args.refine)
    ):
        print(
            "Error: frozen hypotheses cannot be combined with hypothesis review, "
            "partition review, or refinement",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.frozen_hypotheses:
        args.partition_repair_attempts = 0
    if not args.prepare_hypotheses_only and not args.input:
        print("Error: input text file is required", file=sys.stderr)
        sys.exit(1)
    if args.prepare_hypotheses_only and any(
        (
            args.from_result,
            args.source_packet,
            args.qualitative_handoff,
            args.priors,
            args.inference_design,
            args.refine,
            args.review,
            args.partition_review,
            args.critic,
            *segmented_args,
        )
    ):
        print(
            "Error: --prepare-hypotheses-only is a pre-corpus intake and cannot "
            "run evidence, review, refinement, or inference options",
            file=sys.stderr,
        )
        sys.exit(1)

    if args.trace_id is not None and not args.trace_id.strip():
        print("Error: --trace-id must not be blank", file=sys.stderr)
        sys.exit(1)
    if not args.reasoning_effort or not args.reasoning_effort.strip():
        print(
            "Error: --reasoning-effort (or PT_REASONING_EFFORT) is required",
            file=sys.stderr,
        )
        sys.exit(1)
    if not args.model_justification or not args.model_justification.strip():
        print(
            "Error: --model-justification (or PT_MODEL_JUSTIFICATION) is required",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.llm_timeout <= 0:
        print("Error: --llm-timeout must be greater than 0", file=sys.stderr)
        sys.exit(1)

    if any(segmented_args) and not all(segmented_args):
        print(
            "Error: --segmented-source-document, --segmentation-plan, and "
            "--segmentation-producer-revision must be provided together",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.from_result and any(segmented_args):
        print(
            "Error: segmented-source options cannot be combined with --from-result",
            file=sys.stderr,
        )
        sys.exit(1)

    if args.max_budget is not None:
        if args.max_budget <= 0:
            print("Error: --max-budget must be greater than 0", file=sys.stderr)
            sys.exit(1)
        os.environ["PT_MAX_BUDGET"] = str(args.max_budget)

    text = ""
    if args.input:
        if not os.path.isfile(args.input):
            print(f"Error: file not found: {args.input}", file=sys.stderr)
            sys.exit(1)

        with open(args.input, "r", encoding="utf-8") as f:
            text = f.read()

        if not text.strip():
            print("Error: input file is empty", file=sys.stderr)
            sys.exit(1)

        print(f"Input: {args.input} ({len(text)} chars)")

    # Determine output directory
    basename_source = args.input or args.theory_contract
    assert basename_source is not None
    basename = os.path.splitext(os.path.basename(basename_source))[0]
    output_dir = args.output_dir or os.path.join("output", basename)
    os.makedirs(output_dir, exist_ok=True)

    os.environ["LLM_CLIENT_TIMEOUT_POLICY"] = "allow"

    from pt.pipeline import run_pipeline
    from pt.report import generate_report
    from pt.runtime_binding import RuntimeBindingError, validate_llm_client_runtime
    from pt.schemas import (
        ExtractionResult,
        InferenceDesign,
        PriorSpecification,
        ProcessTracingResult,
    )
    from pt.segmented_source import load_segmented_source_bundle
    from pt.source_packet import (
        QualitativeHandoffError,
        SourcePacketError,
        load_qualitative_handoff,
        load_source_packet,
    )

    try:
        llm_client_runtime = validate_llm_client_runtime()
    except RuntimeBindingError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    print(
        "LLM runtime: "
        f"{llm_client_runtime.actual_revision[:12]} "
        f"from {llm_client_runtime.imported_file}"
    )

    # Load plain-text theories or compile the supported typed theory contract.
    theories = None
    theory_input_receipt = None
    qualitative_handoff_receipt = None
    frozen_hypothesis_receipt = None
    if args.theories:
        if not os.path.isfile(args.theories):
            print(f"Error: theories file not found: {args.theories}", file=sys.stderr)
            sys.exit(1)
        with open(args.theories, "r", encoding="utf-8") as f:
            theories = f.read().strip()
        if not theories:
            print("Error: theories file is empty", file=sys.stderr)
            sys.exit(1)
        print(f"Theories: {args.theories} ({len(theories)} chars)")
    elif args.qualitative_handoff:
        try:
            qualitative_handoff_receipt = load_qualitative_handoff(
                args.qualitative_handoff
            )
        except QualitativeHandoffError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        theories = qualitative_handoff_receipt.compiled_material
        receipt_path = os.path.join(output_dir, "qualitative_handoff_receipt.json")
        with open(receipt_path, "w", encoding="utf-8") as f:
            json.dump(
                qualitative_handoff_receipt.model_dump(mode="json"),
                f,
                indent=2,
            )
        material_path = os.path.join(output_dir, "qualitative_handoff_context.txt")
        with open(material_path, "w", encoding="utf-8") as f:
            f.write(theories)
        print(
            f"Qualitative handoff: {args.qualitative_handoff} "
            f"({len(qualitative_handoff_receipt.selected_claim_ids)} anchored "
            "synthesis claims; same-case reuse)"
        )
    elif args.theory_contract:
        from pt.theory_input import load_qc_theory_input

        if not os.path.isfile(args.theory_contract):
            print(f"Error: theory contract not found: {args.theory_contract}", file=sys.stderr)
            sys.exit(1)
        try:
            theory_input_receipt = load_qc_theory_input(args.theory_contract)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Error: invalid theory contract: {exc}", file=sys.stderr)
            sys.exit(1)
        theories = theory_input_receipt.compiled_material
        if args.research_question and (
            args.research_question.strip() != theory_input_receipt.research_question
        ):
            print(
                "Error: --research-question conflicts with the typed theory contract",
                file=sys.stderr,
            )
            sys.exit(1)
        args.research_question = theory_input_receipt.research_question
        receipt_path = os.path.join(output_dir, "theory_input_receipt.json")
        with open(receipt_path, "w", encoding="utf-8") as f:
            json.dump(theory_input_receipt.model_dump(mode="json"), f, indent=2)
        material_path = os.path.join(output_dir, "theory_material.txt")
        with open(material_path, "w", encoding="utf-8") as f:
            f.write(theories)
        print(
            f"Theory contract: {args.theory_contract} "
            f"({len(theory_input_receipt.proposition_ids)} propositions, "
            f"compiled {theory_input_receipt.compiled_material_sha256[:12]})"
        )

    if args.frozen_hypotheses:
        from pt.theory_input import load_frozen_hypothesis_input

        assert theory_input_receipt is not None
        if not os.path.isfile(args.frozen_hypotheses):
            print(
                f"Error: frozen hypothesis file not found: {args.frozen_hypotheses}",
                file=sys.stderr,
            )
            sys.exit(1)
        try:
            frozen_hypothesis_receipt = load_frozen_hypothesis_input(
                args.frozen_hypotheses,
                theory_receipt=theory_input_receipt,
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Error: invalid frozen hypotheses: {exc}", file=sys.stderr)
            sys.exit(1)
        frozen_receipt_path = os.path.join(
            output_dir,
            "frozen_hypothesis_receipt.json",
        )
        with open(frozen_receipt_path, "w", encoding="utf-8") as f:
            json.dump(
                frozen_hypothesis_receipt.model_dump(mode="json"),
                f,
                indent=2,
            )
        print(
            f"Frozen hypotheses: {args.frozen_hypotheses} "
            f"({len(frozen_hypothesis_receipt.hypothesis_ids)} hypotheses, "
            f"{frozen_hypothesis_receipt.theory_evidence_relationship})"
        )

    if args.prepare_hypotheses_only:
        from pt.llm import llm_run_config
        from pt.pass_hypothesize import (
            build_hypothesis_generation_view,
            run_hypothesize,
        )

        assert theory_input_receipt is not None
        assert theories is not None
        empty_extraction = ExtractionResult(
            summary="No corpus evidence exposed during theory-input preparation."
        )
        design = InferenceDesign(
            mode="theory_first",
            theory_material_sha256=theory_input_receipt.compiled_material_sha256,
            rationale=(
                "The typed QC theory input is compiled and hypotheses are formulated "
                "before corpus evidence is exposed."
            ),
        )
        with llm_run_config(
            max_budget=args.max_budget,
            budget_scope_trace_id=args.trace_id,
            reasoning_effort=args.reasoning_effort,
            model_justification=args.model_justification,
            llm_timeout=args.llm_timeout,
        ):
            hypothesis_space = run_hypothesize(
                empty_extraction,
                model=args.model,
                theories=theories,
                research_question=theory_input_receipt.research_question,
                generation_view=build_hypothesis_generation_view(
                    empty_extraction,
                    design,
                ),
                trace_id=args.trace_id,
            )
        hypotheses_path = os.path.join(output_dir, "hypothesis_space.json")
        with open(hypotheses_path, "w", encoding="utf-8") as f:
            json.dump(hypothesis_space.model_dump(mode="json"), f, indent=2)
        print(
            f"Prepared {len(hypothesis_space.hypotheses)} hypotheses with zero "
            f"visible evidence items: {hypotheses_path}"
        )
        return

    # Load existing result if --from-result
    from_result = None
    if args.from_result:
        if not os.path.isfile(args.from_result):
            print(f"Error: result file not found: {args.from_result}", file=sys.stderr)
            sys.exit(1)
        with open(args.from_result, "r", encoding="utf-8") as f:
            from_result = ProcessTracingResult.model_validate(json.load(f))
        print(f"Loaded result: {args.from_result}")

    source_packet = None
    if args.source_packet:
        if args.from_result:
            print("Error: --source-packet cannot be combined with --from-result", file=sys.stderr)
            sys.exit(1)
        try:
            source_packet = load_source_packet(args.source_packet)
        except SourcePacketError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        print(
            f"Source packet: {args.source_packet} "
            f"({len(source_packet.source_candidates)} sources, "
            f"{len(source_packet.known_gaps)} known gaps)"
        )

    # Load researcher priors if provided
    prior_specification = None
    if args.priors:
        if args.from_result:
            print("Error: --priors cannot be combined with --from-result", file=sys.stderr)
            sys.exit(1)
        if not os.path.isfile(args.priors):
            print(f"Error: priors file not found: {args.priors}", file=sys.stderr)
            sys.exit(1)
        try:
            with open(args.priors, "r", encoding="utf-8") as f:
                prior_specification = PriorSpecification.model_validate(json.load(f))
        except (ValueError, json.JSONDecodeError) as exc:
            print(
                "Error: priors file must be a typed prior specification "
                f"(method, weights, rationale, evidence_ids, external_source_refs): {exc}",
                file=sys.stderr,
            )
            sys.exit(1)
        print(
            f"Priors: {args.priors} "
            f"({prior_specification.method}, {len(prior_specification.weights)} hypotheses)"
        )

    segmented_source = None
    if args.segmented_source_document:
        try:
            segmented_source = load_segmented_source_bundle(
                args.segmented_source_document,
                args.segmentation_plan,
                producer_revision=args.segmentation_producer_revision,
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Error: invalid segmented source: {exc}", file=sys.stderr)
            sys.exit(1)
        print(
            "Segmented source: "
            f"{segmented_source.source_document.source_document_id}, "
            f"{len(segmented_source.work_units)} work unit(s), "
            f"producer {segmented_source.producer_revision[:12]}"
        )

    inference_design = None
    if args.inference_design:
        if args.from_result:
            print("Error: --inference-design cannot be combined with --from-result", file=sys.stderr)
            sys.exit(1)
        if not os.path.isfile(args.inference_design):
            print(f"Error: inference design file not found: {args.inference_design}", file=sys.stderr)
            sys.exit(1)
        try:
            with open(args.inference_design, "r", encoding="utf-8") as f:
                inference_design = InferenceDesign.model_validate(json.load(f))
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"Error: invalid inference design: {exc}", file=sys.stderr)
            sys.exit(1)
        print(f"Inference design: {args.inference_design} ({inference_design.mode})")
    if theory_input_receipt is not None:
        if inference_design is None:
            inference_design = InferenceDesign(
                mode="theory_first",
                theory_evidence_relationship=(
                    frozen_hypothesis_receipt.theory_evidence_relationship
                    if frozen_hypothesis_receipt is not None
                    else "independent"
                ),
                rationale=(
                    "The typed QC theory input is compiled before corpus evidence "
                    "is exposed. Same-case reuse is declared separately and blocks "
                    "independent confirmation when present."
                ),
            )
        elif inference_design.mode != "theory_first":
            print(
                "Error: typed theory contracts require a theory_first inference design",
                file=sys.stderr,
            )
            sys.exit(1)
        elif (
            frozen_hypothesis_receipt is not None
            and inference_design.theory_evidence_relationship
            != frozen_hypothesis_receipt.theory_evidence_relationship
        ):
            print(
                "Error: inference design conflicts with frozen hypothesis "
                "evidence provenance",
                file=sys.stderr,
            )
            sys.exit(1)
    if qualitative_handoff_receipt is not None:
        if inference_design is None:
            inference_design = InferenceDesign(
                mode="exploratory_full_corpus",
                theory_evidence_relationship="same_case_reuse",
                rationale=(
                    "Anchored qualitative findings were produced from the same "
                    "corpus and are admitted only as exploratory hypothesis context."
                ),
            )
        elif (
            inference_design.mode != "exploratory_full_corpus"
            or inference_design.theory_evidence_relationship != "same_case_reuse"
        ):
            print(
                "Error: qualitative handoffs require an exploratory_full_corpus "
                "inference design with same_case_reuse provenance",
                file=sys.stderr,
            )
            sys.exit(1)

    result = run_pipeline(
        text, model=args.model, extraction_model=args.extraction_model,
        review=args.review,
        partition_review=args.partition_review,
        partition_repair_attempts=args.partition_repair_attempts,
        partition_repair_model=args.partition_repair_model,
        grounding_repair_model=args.grounding_repair_model,
        prediction_audit_model=args.prediction_audit_model,
        prediction_audit_attempts=args.prediction_audit_attempts,
        mechanism_audit_model=args.mechanism_audit_model,
        mechanism_audit_attempts=args.mechanism_audit_attempts,
        output_dir=output_dir,
        theories=theories, research_question=args.research_question,
        frozen_hypothesis_space=(
            frozen_hypothesis_receipt.hypothesis_space
            if frozen_hypothesis_receipt is not None
            else None
        ),
        refine=args.refine, from_result=from_result,
        source_packet=source_packet,
        source_packet_path=args.source_packet,
        segmented_source=segmented_source,
        prior_specification=prior_specification,
        inference_design=inference_design,
        max_budget=args.max_budget,
        reasoning_effort=args.reasoning_effort,
        model_justification=args.model_justification,
        llm_client_runtime=llm_client_runtime,
        llm_timeout=args.llm_timeout,
        trace_id=args.trace_id,
        critic=args.critic,
        critic_model=args.critic_model,
        central_claim_review=True,
        central_claim_review_workers=args.central_claim_review_workers,
        terminal_repair_attempts=args.terminal_repair_attempts,
        mechanism_audit_route=args.mechanism_audit_route,
    )

    # Write JSON
    json_path = os.path.join(output_dir, "result.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(result.model_dump(), f, indent=2)
    print(f"JSON: {json_path}")

    # Write HTML only after the terminal claim-review result is present.
    if not args.json_only:
        from pt.report import require_publishable_result

        require_publishable_result(result)
        html_path = os.path.join(output_dir, "report.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(generate_report(result))
        print(f"HTML: {html_path}")


if __name__ == "__main__":
    main()
