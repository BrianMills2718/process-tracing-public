"""Terminal source-span entailment review for final process-tracing claims."""

from __future__ import annotations

import hashlib
import json
import logging
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from contextvars import copy_context
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from collections.abc import Mapping, Sequence
from typing import Any, Literal, cast
from uuid import uuid4

from llm_client import render_prompt
from pydantic import BaseModel, ConfigDict, Field, create_model

from pt.llm import call_llm
from pt.pass_common import PROMPTS_DIR, optional_model_kwargs
from pt.schemas import (
    NON_BLOCKING_CLAIM_SEVERITIES,
    AbsenceResult,
    ArtifactLocator,
    BayesianResult,
    CentralClaimEntailment,
    CentralClaimEntailmentForMechanism,
    CentralClaimEntailmentForSynthesis,
    CentralClaimEntailmentReview,
    CentralClaimEntailmentReviewForMechanism,
    CentralClaimEntailmentReviewForSynthesis,
    CentralClaimInventory,
    CentralClaimReviewManifest,
    CentralClaimReviewTargetManifest,
    CentralClaimSupport,
    CentralClaimSupportForMechanism,
    CentralClaimSupportForSynthesis,
    DiagnosticMatrix,
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisSpace,
    MechanismTraceResult,
    SynthesisResult,
    TestingResult,
)

logger = logging.getLogger(__name__)
CENTRAL_CLAIM_REVIEW_BATCH_SIZE = 8


@dataclass(frozen=True)
class CentralClaimReviewBaseline:
    """Previously reviewed result boundary eligible for deterministic reuse."""

    review: CentralClaimEntailmentReview
    extraction: ExtractionResult
    mechanism_trace: MechanismTraceResult
    synthesis: SynthesisResult
    hypothesis_space: HypothesisSpace | None = None
    absence: AbsenceResult | None = None
    testing: TestingResult | None = None
    bayesian: BayesianResult | None = None
    diagnostic_matrix: DiagnosticMatrix | None = None
    discriminator_audit_resolution: DiscriminatorAuditResolution | None = None


class CentralClaimResumeCall(BaseModel):
    """One exact provider call still required by a terminal-review resume."""

    model_config = ConfigDict(extra="forbid")

    task: Literal[
        "process_tracing.central_claim_inventory",
        "process_tracing.central_claim_review",
    ]
    target_id: str
    batch_index: int | None = None
    prompt_bytes: int = Field(ge=1)
    checkpoint_path: str


class CentralClaimResumeTarget(BaseModel):
    """Validated checkpoint state for one final-prose target."""

    model_config = ConfigDict(extra="forbid")

    target_id: str
    source_field: str
    inventory_status: Literal["reusable", "missing", "invalid"]
    review_status: Literal["reusable", "missing", "blocked_by_inventory", "invalid"]
    review_batch_count: int | None = Field(default=None, ge=1)
    reusable_review_batches: list[int] = Field(default_factory=list)
    missing_review_batches: list[int] = Field(default_factory=list)
    error: str | None = None


class CentralClaimResumePlan(BaseModel):
    """Provider-free ledger of retained work and exact remaining calls."""

    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["v6"] = "v6"
    total_targets: int = Field(ge=1)
    reusable_inventories: int = Field(ge=0)
    reusable_reviews: int = Field(ge=0)
    invalid_checkpoints: int = Field(ge=0)
    calls: list[CentralClaimResumeCall]
    targets: list[CentralClaimResumeTarget]

    @property
    def ready_to_run(self) -> bool:
        """Whether no incompatible checkpoint needs operator disposition."""

        return self.invalid_checkpoints == 0


class _CentralClaimInventoryItemPayload(BaseModel):
    """LLM-owned decomposition; code derives duplicate text and offsets."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    target_id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    source_field: Literal[
        "mechanism_established",
        "mechanism_unresolved",
        "verdict_reasoning",
        "comparative_analysis",
        "analytical_narrative",
    ]
    covered_text: str = Field(min_length=12)


class _CentralClaimInventoryPayload(BaseModel):
    """Minimal provider payload for atomic claim decomposition."""

    model_config = ConfigDict(extra="forbid")

    claims: list[_CentralClaimInventoryItemPayload] = Field(min_length=1)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _canonical_sha256(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _prompt_sha256(name: str) -> str:
    return hashlib.sha256((PROMPTS_DIR / name).read_bytes()).hexdigest()


def _literal_enum(values: set[str]) -> Any:
    """Build an LLM-facing enum from the frozen evidence-ID universe."""

    if not values:
        raise ValueError("central claim review requires at least one evidence ID")
    return Literal.__getitem__(tuple(sorted(values)))


def _response_model_for_target(
    target: dict[str, str],
    *,
    known_evidence_ids: set[str] | None = None,
) -> type[CentralClaimEntailmentReview]:
    """Return an LLM schema that cannot express target-artifact self-support."""

    if target["source_field"] in {
        "verdict_reasoning",
        "comparative_analysis",
        "analytical_narrative",
    }:
        claim_base: type[CentralClaimEntailmentReview] = CentralClaimEntailmentReviewForSynthesis
        item_base: type[CentralClaimEntailment] = CentralClaimEntailmentForSynthesis
        support_base: type[CentralClaimSupport] = CentralClaimSupportForSynthesis
    else:
        claim_base = CentralClaimEntailmentReviewForMechanism
        item_base = CentralClaimEntailmentForMechanism
        support_base = CentralClaimSupportForMechanism
    if known_evidence_ids is None:
        return claim_base

    evidence_id_type = _literal_enum(known_evidence_ids)
    evidence_ids: Any = list.__class_getitem__(evidence_id_type)
    support_item = create_model(
        f"{support_base.__name__}BoundEvidenceIds",
        __base__=support_base,
        evidence_ids=(
            evidence_ids,
            Field(default_factory=list),
        ),
    )
    support_item.model_rebuild(_types_namespace={"ArtifactLocator": ArtifactLocator})
    supports: Any = list.__class_getitem__(support_item)
    claim_item = create_model(
        f"{item_base.__name__}BoundEvidenceIds",
        __base__=item_base,
        supports=(supports, Field(default_factory=list)),
    )
    claim_item.model_rebuild(
        _types_namespace={
            "ArtifactLocator": ArtifactLocator,
            support_item.__name__: support_item,
        }
    )
    claims: Any = list.__class_getitem__(claim_item)
    review_model = create_model(
        f"{claim_base.__name__}BoundEvidenceIds",
        __base__=claim_base,
        claims=(claims, Field(min_length=1)),
    )
    review_model.model_rebuild(
        _types_namespace={
            "ArtifactLocator": ArtifactLocator,
            claim_item.__name__: claim_item,
        }
    )
    return cast(
        type[CentralClaimEntailmentReview],
        review_model,
    )


def _review_targets(
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
    *,
    contract_version: Literal["v4", "v5", "v6"] = "v6",
) -> list[dict[str, str]]:
    """Project final prose into a finite, auditable set of atomic review targets."""

    targets = [
        {"target_id": f"stage_{stage.stage_id}", "source_field": "mechanism_established", "text": stage.description}
        for stage in mechanism_trace.stages
    ]
    targets.extend(
        {"target_id": f"edge_{edge.edge_id}", "source_field": "mechanism_unresolved", "text": edge.reasoning}
        for edge in mechanism_trace.edges
    )
    if contract_version == "v6":
        targets.extend(
            {
                "target_id": f"edge_relationship_{edge.edge_id}",
                "source_field": "mechanism_unresolved",
                "text": edge.relationship,
            }
            for edge in mechanism_trace.edges
        )
    targets.extend(
        {"target_id": f"verdict_{verdict.hypothesis_id}", "source_field": "verdict_reasoning", "text": verdict.reasoning}
        for verdict in synthesis.verdicts
    )
    targets.append({"target_id": "comparative", "source_field": "comparative_analysis", "text": synthesis.comparative_analysis})
    for index, paragraph in enumerate(synthesis.analytical_narrative.split("\n\n"), start=1):
        if paragraph.strip():
            targets.append({"target_id": f"narrative_{index}", "source_field": "analytical_narrative", "text": paragraph.strip()})
    return targets


def _require_inventory(inventory: CentralClaimInventory, target: dict[str, str]) -> None:
    """Bind an LLM claim inventory to one immutable final-prose target."""

    if any(item.target_id != target["target_id"] for item in inventory.claims):
        raise ValueError("central claim inventory contains a claim for the wrong target")
    if any(item.source_field != target["source_field"] for item in inventory.claims):
        raise ValueError("central claim inventory contains a claim for the wrong source field")
    normalized = [" ".join(item.claim_text.split()).casefold() for item in inventory.claims]
    if len(normalized) != len(set(normalized)):
        raise ValueError("central claim inventory duplicates an atomic claim")
    ids = [item.claim_id for item in inventory.claims]
    if len(ids) != len(set(ids)):
        raise ValueError("central claim inventory duplicates claim IDs")
    spans = sorted(
        (
            (item.target_start, item.target_end, item.claim_id, item.covered_text)
            for item in inventory.claims
        ),
        key=lambda span: (span[0], span[1]),
    )
    cursor = 0
    target_text = target["text"]
    for start, end, claim_id, covered_text in spans:
        if end > len(target_text) or start >= end:
            raise ValueError(f"central claim inventory has an invalid target span: {claim_id}")
        if covered_text != target_text[start:end]:
            raise ValueError(
                f"central claim inventory does not preserve the exact target span: {claim_id}"
            )
        if start < cursor:
            raise ValueError(f"central claim inventory has overlapping target spans: {claim_id}")
        if any(not character.isspace() for character in target_text[cursor:start]):
            raise ValueError("central claim inventory leaves target text uncovered")
        cursor = end
    if any(not character.isspace() for character in target_text[cursor:]):
        raise ValueError("central claim inventory leaves target text uncovered")


def _align_inventory_spans(
    inventory: CentralClaimInventory,
    target: dict[str, str],
) -> CentralClaimInventory:
    """Derive exact offsets from model-selected verbatim spans."""

    target_text = target["text"]
    cursor = 0
    aligned = []
    punctuation_gaps = []
    for claim in inventory.claims:
        start = target_text.find(claim.covered_text, cursor)
        if start < 0:
            raise ValueError(
                "central claim inventory covered_text is not an exact "
                f"remaining target substring: {claim.claim_id}"
            )
        gap = target_text[cursor:start]
        if any(character.isalnum() for character in gap):
            raise ValueError(
                "central claim inventory leaves target text uncovered before "
                f"{claim.claim_id}"
            )
        if gap and not gap.isspace():
            punctuation_gaps.append(gap)
        end = start + len(claim.covered_text)
        aligned.append(
            claim.model_copy(
                update={
                    "claim_text": claim.covered_text,
                    "target_start": start,
                    "target_end": end,
                }
            )
        )
        cursor = end
    trailing_gap = target_text[cursor:]
    if any(character.isalnum() for character in trailing_gap):
        raise ValueError("central claim inventory leaves target text uncovered")
    if trailing_gap and not trailing_gap.isspace():
        punctuation_gaps.append(trailing_gap)
    if punctuation_gaps:
        logger.warning(
            "CENTRAL_CLAIM_INVENTORY_PUNCTUATION_GAP_RESTORED gaps=%d",
            len(punctuation_gaps),
        )
    return inventory.model_copy(update={"claims": aligned})


def _inventory_input_sha256(target: dict[str, str]) -> str:
    """Bind an inventory checkpoint to its target and exact inventory contract."""

    payload = {
        "prompt_sha256": _prompt_sha256("pass_central_claim_inventory.yaml"),
        "target": target,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _batch_input_sha256(
    target: dict[str, str],
    inventory: CentralClaimInventory,
    evidence: list[dict[str, Any]],
    analysis_artifacts: dict[str, Any],
    known_evidence_ids: set[str],
    *,
    contract_version: Literal["v4", "v5", "v6"] = "v6",
) -> str:
    """Bind a persisted target judgment to the exact terminal review input."""

    payload = {
        "prompt_sha256": _prompt_sha256("pass_central_claim_review.yaml"),
        "target": target,
        "inventory": inventory.model_dump(mode="json"),
        "evidence": evidence,
        "analysis_artifacts": analysis_artifacts,
        "response_schema": _response_schema_for_target(
            target,
            known_evidence_ids,
            contract_version=contract_version,
        ),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _response_schema_for_target(
    target: dict[str, str],
    known_evidence_ids: set[str],
    *,
    contract_version: Literal["v4", "v5", "v6"],
) -> dict[str, Any]:
    """Reconstruct the exact provider schema used by one review contract."""

    schema = _response_model_for_target(
        target,
        known_evidence_ids=known_evidence_ids,
    ).model_json_schema()
    if contract_version == "v6":
        return schema
    definitions = schema.get("$defs", {})
    target_manifest = definitions.get("CentralClaimReviewTargetManifest")
    review_manifest = definitions.get("CentralClaimReviewManifest")
    if not isinstance(target_manifest, dict) or not isinstance(review_manifest, dict):
        raise ValueError("cannot reconstruct central-claim v4 response schema")
    properties = target_manifest.get("properties")
    manifest_properties = review_manifest.get("properties")
    if not isinstance(properties, dict) or not isinstance(manifest_properties, dict):
        raise ValueError("cannot reconstruct central-claim v4 manifest schema")
    if contract_version == "v5":
        manifest_properties["contract_version"] = {
            "enum": ["v4", "v5"],
            "title": "Contract Version",
            "type": "string",
        }
        return schema
    for field in (
        "judgment_origin",
        "dependency_sha256",
        "source_review_sha256",
        "source_review_input_sha256",
    ):
        properties.pop(field, None)
    manifest_properties["contract_version"] = {
        "const": "v4",
        "title": "Contract Version",
        "type": "string",
    }
    return schema


def _load_completed_inventory(
    path: Path,
    *,
    target: dict[str, str],
    input_sha256: str,
) -> CentralClaimInventory | None:
    """Load a compatible inventory checkpoint, failing loud on input drift."""

    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid persisted central-claim inventory: {path}") from exc
    if payload.get("input_sha256") != input_sha256:
        raise ValueError(f"persisted central-claim inventory does not match current input: {path}")
    inventory = CentralClaimInventory.model_validate(payload.get("inventory"))
    _require_inventory(inventory, target)
    return inventory


def _write_completed_inventory(
    path: Path,
    *,
    input_sha256: str,
    inventory: CentralClaimInventory,
) -> None:
    """Persist one validated inventory before its provenance judgment runs."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"input_sha256": input_sha256, "inventory": inventory.model_dump(mode="json")},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _load_completed_target(
    path: Path,
    *,
    target: dict[str, str],
    input_sha256: str,
    inventory: CentralClaimInventory,
    analysis_artifacts: dict[str, Any],
    known_evidence_ids: set[str],
) -> CentralClaimEntailmentReview | None:
    """Return one compatible persisted target review, failing loud on drift."""

    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid persisted central-claim target review: {path}") from exc
    if payload.get("input_sha256") != input_sha256:
        raise ValueError(
            "persisted central-claim target review does not match current input: "
            f"{path}"
        )
    review = CentralClaimEntailmentReview.model_validate(payload.get("review"))
    _require_target_claims(
        review,
        target,
        analysis_artifacts,
        inventory=inventory,
        known_evidence_ids=known_evidence_ids,
    )
    return review


def _write_completed_target(
    path: Path,
    *,
    input_sha256: str,
    review: CentralClaimEntailmentReview,
    judgment_origin: Literal["fresh", "carried_forward"] = "fresh",
    dependency_sha256: str | None = None,
    source_review_sha256: str | None = None,
    source_review_input_sha256: str | None = None,
) -> None:
    """Persist one terminal judgment before any later target is dispatched."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "input_sha256": input_sha256,
                "review": review.model_dump(mode="json"),
                "judgment_origin": judgment_origin,
                "dependency_sha256": dependency_sha256,
                "source_review_sha256": source_review_sha256,
                "source_review_input_sha256": source_review_input_sha256,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _completed_target_lineage(
    path: Path,
) -> tuple[Literal["fresh", "carried_forward"], str | None, str | None, str | None]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid persisted central-claim target review: {path}") from exc
    origin = payload.get("judgment_origin", "fresh")
    if origin not in {"fresh", "carried_forward"}:
        raise ValueError(f"invalid persisted central-claim judgment origin: {path}")
    hashes = (
        payload.get("dependency_sha256"),
        payload.get("source_review_sha256"),
        payload.get("source_review_input_sha256"),
    )
    if any(value is not None and (not isinstance(value, str) or len(value) != 64) for value in hashes):
        raise ValueError(f"invalid persisted central-claim lineage hash: {path}")
    if origin == "carried_forward" and any(value is None for value in hashes):
        raise ValueError(f"incomplete persisted central-claim carry-forward lineage: {path}")
    return cast(
        tuple[Literal["fresh", "carried_forward"], str | None, str | None, str | None],
        (origin, *hashes),
    )


def _restore_inventory_claim_identity(
    review: CentralClaimEntailmentReview,
    inventory: CentralClaimInventory,
) -> CentralClaimEntailmentReview:
    """Restore immutable claim identity from the deterministic inventory.

    The reviewer owns only entailment judgments. IDs, target routing, source
    fields, and exact final-prose spans originate in the frozen inventory and
    must survive provider Unicode normalization unchanged.
    """
    expected = {item.claim_id: item for item in inventory.claims}
    actual_ids = [claim.claim_id for claim in review.claims]
    if len(actual_ids) != len(set(actual_ids)) or set(actual_ids) != set(expected):
        # Preserve the strict downstream diagnostic for missing, duplicate, or
        # unknown IDs; only a complete ID match licenses identity restoration.
        return review

    restored_claims = []
    restored_ids = []
    for claim in review.claims:
        item = expected[claim.claim_id]
        immutable = {
            "claim_text": item.claim_text,
            "target_id": item.target_id,
            "source_field": item.source_field,
        }
        if any(getattr(claim, key) != value for key, value in immutable.items()):
            restored_ids.append(claim.claim_id)
        restored_claims.append(claim.model_copy(update=immutable))

    if restored_ids:
        logger.warning(
            "CENTRAL_CLAIM_IDENTITY_RESTORED claim_ids=%s reason=provider_echo_normalization",
            ",".join(sorted(restored_ids)),
        )
    return review.model_copy(update={"claims": restored_claims})


def _require_target_claims(
    review: CentralClaimEntailmentReview,
    target: dict[str, str],
    analysis_artifacts: dict[str, Any] | None = None,
    *,
    inventory: CentralClaimInventory | None = None,
    known_evidence_ids: set[str] | None = None,
) -> None:
    """Require distinct atomic claims scoped only to one deterministic prose unit."""

    if any(claim.target_id != target["target_id"] for claim in review.claims):
        actual_ids = [claim.target_id for claim in review.claims]
        raise ValueError(
            "central claim review contains a claim for the wrong target: "
            f"expected={target['target_id']}, actual={actual_ids}"
        )
    normalized_claims = [" ".join(claim.claim_text.split()).casefold() for claim in review.claims]
    if len(normalized_claims) != len(set(normalized_claims)):
        raise ValueError("central claim review duplicates an atomic claim within one target")
    if inventory is not None:
        expected = {
            item.claim_id: (item.claim_text, item.target_id, item.source_field)
            for item in inventory.claims
        }
        actual = {
            claim.claim_id: (claim.claim_text, claim.target_id, claim.source_field)
            for claim in review.claims
        }
        if actual != expected:
            raise ValueError(
                "central claim review must return every inventory claim exactly once without rewriting it"
            )
    self_support_artifact = {
        "mechanism_established": "mechanism_trace",
        "mechanism_unresolved": "mechanism_trace",
        "verdict_reasoning": "synthesis",
        "comparative_analysis": "synthesis",
        "analytical_narrative": "synthesis",
    }[target["source_field"]]
    if any(
        self_support_artifact in claim.artifact_refs
        for claim in review.claims
    ):
        raise ValueError(
            "central claim review uses the target artifact as its own support: "
            f"target={target['target_id']}, artifact={self_support_artifact}"
        )
    if analysis_artifacts is None:
        analysis_artifacts = {}
    for claim in review.claims:
        for support in claim.supports:
            if support.basis == "source_evidence":
                if known_evidence_ids is None:
                    continue
                unknown_evidence_ids = set(support.evidence_ids) - known_evidence_ids
                if unknown_evidence_ids:
                    raise ValueError(
                        "central claim references unknown evidence IDs: "
                        f"{sorted(unknown_evidence_ids)}"
                    )
                continue
            locator_refs = {
                locator.artifact_ref for locator in support.artifact_locators
            }
            if locator_refs != set(support.artifact_refs):
                raise ValueError("pipeline-artifact refs must exactly match locator refs")
            for locator in support.artifact_locators:
                _resolve_artifact_locator(locator, analysis_artifacts)


def _without_redundant_final_discriminator_audit(
    discriminator_audit_resolution: dict[str, Any],
) -> dict[str, Any]:
    """Drop final_audit when it exactly duplicates the last attempt's audit.

    ``final_audit`` is a convenience pointer to the terminal attempt's own
    ``audit`` object; on this contract they are always identical once the
    resolution is accepted. Sending both copies roughly doubled every
    reviewer call that could see this artifact (measured on the 18 Brumaire
    result: this single field was ~1.08MB of a ~2.28MB, ~570K-token
    artifact). Only the exact-duplicate case is trimmed - if the two ever
    diverge (a resolution shape this contract does not currently produce),
    ``final_audit`` is left in place rather than risk dropping real content.
    """

    attempts = discriminator_audit_resolution.get("attempts")
    final_audit = discriminator_audit_resolution.get("final_audit")
    if not attempts or final_audit != attempts[-1].get("audit"):
        return discriminator_audit_resolution
    return {
        key: value
        for key, value in discriminator_audit_resolution.items()
        if key != "final_audit"
    }


def _without_verbose_discriminator_candidates(
    discriminator_audit_resolution: dict[str, Any],
) -> dict[str, Any]:
    """Drop the raw per-candidate discriminator list before it reaches a reviewer call.

    ``candidates`` is the per-evidence-per-rival-pair raw comparison record -
    219 entries, ~866KB on the 18 Brumaire result, the single largest
    remaining piece of this artifact once ``final_audit``'s duplicate is
    gone (roughly 60% of what a reviewer call otherwise receives). Its
    conclusions are already captured concisely in ``decision_blockers`` and
    ``summary``, which the reviewer still receives in full.

    The original justification here said no claim had ever cited a locator
    into ``discriminator_audit_resolution`` at all. That holds for this
    report, but not beyond it, and the trim it justifies is global. Across
    every stored ``process_tracing.central_claim_review`` response there are
    13 such citations, from 8 plan020 runs on 2026-07-26 and 2026-07-30:
    ``/final_audit/accepted_count`` (4), ``/final_audit/candidates`` (3),
    ``/final_audit/decision_blockers`` (2), ``/final_audit/summary``,
    ``/final_audit/candidates/0``, ``/status``, and
    ``/attempts/0/audit/judgments/0``.

    Four of those cite ``candidates`` directly, so this trim does remove
    something a reviewer has previously cited - on a different report than
    the one it was measured against. That is an accepted trade rather than a
    free win: the per-candidate record costs roughly 866KB to support four
    citations, and ``decision_blockers`` plus ``summary`` carry the same
    conclusions. Revisit it if a report starts needing candidate-level
    evidence, and prefer restoring the artifact on demand over widening what
    every call receives by default.
    """

    def _drop_candidates(audit: Any) -> Any:
        if isinstance(audit, dict) and "candidates" in audit:
            return {key: value for key, value in audit.items() if key != "candidates"}
        return audit

    attempts = discriminator_audit_resolution.get("attempts")
    result = discriminator_audit_resolution
    if attempts:
        result = {
            **result,
            "attempts": [
                {**attempt, "audit": _drop_candidates(attempt.get("audit"))}
                for attempt in attempts
            ],
        }
    if "final_audit" in result:
        result = {**result, "final_audit": _drop_candidates(result["final_audit"])}
    return result


def _without_verbose_discriminator_judgments(
    discriminator_audit_resolution: dict[str, Any],
) -> dict[str, Any]:
    """Drop the per-candidate discriminator judgment reasoning before it reaches a reviewer call.

    ``judgments`` is the same cardinality as ``candidates`` - one accepted or
    rejected verdict, with its own free-text ``reasoning`` (and, when
    rejected, a ``repair_instruction``), per evidence-by-rival-pair
    comparison. On the 18 Brumaire result it is 142KB per attempt, the
    largest remaining field once ``candidates`` is gone - larger than
    ``decision_blockers`` (61KB) and ``summary`` (6KB) combined, which
    already carry the aggregate conclusions a reviewer needs.

    Measured across 78 stored ``process_tracing.central_claim_review``
    responses that postdate the ``candidates`` trim (439 pipeline-artifact
    locators total), ``discriminator_audit_resolution`` draws exactly 2
    citations and both are ``/status``. Neither ``attempts`` nor
    ``effective_testing`` is ever cited. This mirrors the trade already
    accepted for ``candidates``: a single historical citation into
    ``/attempts/0/audit/judgments/0`` exists (same 2026-07-26/07-30 plan020
    batch that justified keeping candidates trimming conservative), so this
    is not a bet that nothing has ever pointed here - it is the same accepted
    trade, extended to the field that turned out to cost more once
    ``candidates`` was already gone. Revisit if a report starts needing
    candidate-level judgment reasoning, and prefer restoring on demand over
    widening what every call receives by default.
    """

    def _drop_judgments(audit: Any) -> Any:
        if isinstance(audit, dict) and "judgments" in audit:
            return {key: value for key, value in audit.items() if key != "judgments"}
        return audit

    attempts = discriminator_audit_resolution.get("attempts")
    result = discriminator_audit_resolution
    if attempts:
        result = {
            **result,
            "attempts": [
                {**attempt, "audit": _drop_judgments(attempt.get("audit"))}
                for attempt in attempts
            ],
        }
    if "final_audit" in result:
        result = {**result, "final_audit": _drop_judgments(result["final_audit"])}
    return result


def _without_duplicate_effective_testing(
    discriminator_audit_resolution: dict[str, Any],
    testing: Any,
) -> dict[str, Any]:
    """Drop effective_testing when the sibling ``testing`` artifact is identical.

    ``discriminator_audit_resolution.effective_testing`` is the testing result
    the audit ran against. On this contract it is normally the same object the
    reviewer already receives as the top-level ``testing`` artifact, so the
    reviewer gets two byte-identical copies in one prompt. Measured across the
    74 large stored ``process_tracing.central_claim_review`` calls that
    postdate the ``final_audit`` trim, the two were exactly equal in 53 and
    carried ~152KB each.

    This is the same class of trim as
    :func:`_without_redundant_final_discriminator_audit` and carries the same
    guarantee: nothing the reviewer can read is removed, because the surviving
    copy holds the identical value. It is not a bet about what the reviewer
    needs. Only the exact-duplicate case is trimmed - if the audit ever ran
    against a different testing result, both are kept rather than hide the
    divergence.

    The duplication also actively misleads: stored reviews cite pointers like
    ``/effective_testing/evidence_likelihoods/24`` under ``artifact_ref:
    testing``, a path that exists in neither artifact as addressed.
    ``_canonicalize_artifact_locators`` repairs such a locator onto the
    surviving ``testing`` copy, which is the value the claim meant.
    """

    if testing is None or "effective_testing" not in discriminator_audit_resolution:
        return discriminator_audit_resolution
    if discriminator_audit_resolution["effective_testing"] != testing:
        return discriminator_audit_resolution
    return {
        key: value
        for key, value in discriminator_audit_resolution.items()
        if key != "effective_testing"
    }


def _review_artifacts_for_target(
    target: dict[str, str],
    analysis_artifacts: dict[str, Any],
) -> dict[str, Any]:
    """Provide only upstream computational artifacts usable by this target type.

    ``hypothesis_space`` is deliberately absent. Measured across every stored
    ``process_tracing.central_claim_review`` response (414 responses carrying
    596 pipeline-artifact locators, spanning both the 18 Brumaire report and
    the plan020 runs), it was cited exactly zero times, and the reviewer prompt
    never names it, so the reviewer was never in a position to cite it. It is
    still built by ``_analysis_artifacts`` for other consumers; this only stops
    shipping it to a reviewer that has never used it.

    Validation resolves locators against this same filtered mapping, so an
    artifact withheld here is also one the reviewer cannot be faulted for
    omitting. Removing an artifact from this set is therefore safe exactly when
    the reviewer has no established use for it, and is not safe merely because
    the artifact is large.
    """

    if target["source_field"] in {"mechanism_established", "mechanism_unresolved"}:
        return {}
    permitted = {
        "absence",
        "testing",
        "bayesian",
        "diagnostic_matrix",
        "discriminator_audit_resolution",
        "mechanism_trace",
    }
    selected = {
        name: value
        for name, value in analysis_artifacts.items()
        if name in permitted
    }
    if "discriminator_audit_resolution" in selected:
        selected["discriminator_audit_resolution"] = (
            _without_duplicate_effective_testing(
                _without_verbose_discriminator_judgments(
                    _without_verbose_discriminator_candidates(
                        _without_redundant_final_discriminator_audit(
                            selected["discriminator_audit_resolution"]
                        )
                    )
                ),
                selected.get("testing"),
            )
        )
    return selected


def _analysis_artifacts(
    *,
    hypothesis_space: HypothesisSpace | None,
    absence: AbsenceResult | None,
    testing: TestingResult | None,
    bayesian: BayesianResult | None,
    diagnostic_matrix: DiagnosticMatrix | None,
    discriminator_audit_resolution: DiscriminatorAuditResolution | None,
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
) -> dict[str, Any]:
    artifacts = {
        name: value.model_dump(mode="json")
        for name, value in {
            "hypothesis_space": hypothesis_space,
            "absence": absence,
            "testing": testing,
            "bayesian": bayesian,
            "diagnostic_matrix": diagnostic_matrix,
            "discriminator_audit_resolution": discriminator_audit_resolution,
            "mechanism_trace": mechanism_trace,
            "synthesis": synthesis,
        }.items()
        if value is not None
    }
    # BayesianResult gained policy-custody fields after the v4 terminal-review
    # contract. Omit only their empty compatibility defaults so a frozen result
    # continues to reproduce the exact artifact bytes the reviewer saw. Fresh
    # results set these fields explicitly and bind the review to them.
    bayesian_artifact = artifacts.get("bayesian")
    if isinstance(bayesian_artifact, dict):
        if bayesian_artifact.get("likelihood_policy") is None:
            bayesian_artifact.pop("likelihood_policy", None)
        if not bayesian_artifact.get("likelihood_lineage"):
            bayesian_artifact.pop("likelihood_lineage", None)
        if bayesian_artifact.get("policy_sensitivity") is None:
            bayesian_artifact.pop("policy_sensitivity", None)
    return artifacts


def inspect_central_claim_review_resume(
    extraction: ExtractionResult,
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
    *,
    output_dir: str | Path,
    hypothesis_space: HypothesisSpace | None = None,
    absence: AbsenceResult | None = None,
    testing: TestingResult | None = None,
    bayesian: BayesianResult | None = None,
    diagnostic_matrix: DiagnosticMatrix | None = None,
    discriminator_audit_resolution: DiscriminatorAuditResolution | None = None,
) -> CentralClaimResumePlan:
    """Inspect v6 checkpoints and render remaining prompts without calling an LLM.

    A present checkpoint that fails its production hash/schema/domain validator is
    reported as invalid and never converted into an automatic retry. Missing
    inventories make their later review batch count unknowable until the inventory
    exists, so only the exact next inventory call is rendered for those targets.
    """

    targets = _review_targets(mechanism_trace, synthesis, contract_version="v6")
    batch_dir = Path(output_dir) / "central_claim_review" / "v6"
    analysis_artifacts = _analysis_artifacts(
        hypothesis_space=hypothesis_space,
        absence=absence,
        testing=testing,
        bayesian=bayesian,
        diagnostic_matrix=diagnostic_matrix,
        discriminator_audit_resolution=discriminator_audit_resolution,
        mechanism_trace=mechanism_trace,
        synthesis=synthesis,
    )
    evidence = [item.model_dump(mode="json") for item in extraction.evidence]
    known_evidence_ids = {item.id for item in extraction.evidence}
    calls: list[CentralClaimResumeCall] = []
    statuses: list[CentralClaimResumeTarget] = []

    for target in targets:
        target_id = target["target_id"]
        inventory_path = batch_dir / "inventories" / f"{target_id}.json"
        inventory_sha256 = _inventory_input_sha256(target)
        try:
            inventory = _load_completed_inventory(
                inventory_path,
                target=target,
                input_sha256=inventory_sha256,
            )
        except ValueError as exc:
            statuses.append(
                CentralClaimResumeTarget(
                    target_id=target_id,
                    source_field=target["source_field"],
                    inventory_status="invalid",
                    review_status="blocked_by_inventory",
                    error=str(exc),
                )
            )
            continue
        if inventory is None:
            prompt = render_prompt(
                PROMPTS_DIR / "pass_central_claim_inventory.yaml",
                target_json=json.dumps(target, indent=2),
            )[0]["content"]
            calls.append(
                CentralClaimResumeCall(
                    task="process_tracing.central_claim_inventory",
                    target_id=target_id,
                    prompt_bytes=len(prompt.encode("utf-8")),
                    checkpoint_path=str(inventory_path),
                )
            )
            statuses.append(
                CentralClaimResumeTarget(
                    target_id=target_id,
                    source_field=target["source_field"],
                    inventory_status="missing",
                    review_status="blocked_by_inventory",
                )
            )
            continue

        review_artifacts = _review_artifacts_for_target(target, analysis_artifacts)
        target_path = batch_dir / f"{target_id}.json"
        full_input_sha256 = _batch_input_sha256(
            target,
            inventory,
            evidence,
            review_artifacts,
            known_evidence_ids,
        )
        try:
            review = _load_completed_target(
                target_path,
                target=target,
                input_sha256=full_input_sha256,
                inventory=inventory,
                analysis_artifacts=review_artifacts,
                known_evidence_ids=known_evidence_ids,
            )
        except ValueError as exc:
            statuses.append(
                CentralClaimResumeTarget(
                    target_id=target_id,
                    source_field=target["source_field"],
                    inventory_status="reusable",
                    review_status="invalid",
                    error=str(exc),
                )
            )
            continue
        if review is not None:
            statuses.append(
                CentralClaimResumeTarget(
                    target_id=target_id,
                    source_field=target["source_field"],
                    inventory_status="reusable",
                    review_status="reusable",
                    review_batch_count=1,
                    reusable_review_batches=[1],
                )
            )
            continue

        inventory_batches = [
            inventory.model_copy(
                update={
                    "claims": inventory.claims[
                        start : start + CENTRAL_CLAIM_REVIEW_BATCH_SIZE
                    ]
                },
                deep=True,
            )
            for start in range(
                0,
                len(inventory.claims),
                CENTRAL_CLAIM_REVIEW_BATCH_SIZE,
            )
        ]
        reusable_batches: list[int] = []
        missing_batches: list[int] = []
        invalid_error: str | None = None
        for batch_index, batch_inventory in enumerate(inventory_batches, start=1):
            batch_path = (
                batch_dir / "batches" / target_id / f"{batch_index:03d}.json"
                if len(inventory_batches) > 1
                else target_path
            )
            batch_input_sha256 = _batch_input_sha256(
                target,
                batch_inventory,
                evidence,
                review_artifacts,
                known_evidence_ids,
            )
            try:
                batch_review = _load_completed_target(
                    batch_path,
                    target=target,
                    input_sha256=batch_input_sha256,
                    inventory=batch_inventory,
                    analysis_artifacts=review_artifacts,
                    known_evidence_ids=known_evidence_ids,
                )
            except ValueError as exc:
                invalid_error = str(exc)
                continue
            if batch_review is not None:
                reusable_batches.append(batch_index)
                continue
            missing_batches.append(batch_index)
            prompt = render_prompt(
                PROMPTS_DIR / "pass_central_claim_review.yaml",
                evidence_json=json.dumps(evidence, indent=2),
                analysis_artifacts_json=json.dumps(review_artifacts, indent=2),
                target_json=json.dumps(target, indent=2),
                claim_inventory_json=json.dumps(
                    batch_inventory.model_dump(mode="json"), indent=2
                ),
            )[0]["content"]
            calls.append(
                CentralClaimResumeCall(
                    task="process_tracing.central_claim_review",
                    target_id=target_id,
                    batch_index=batch_index,
                    prompt_bytes=len(prompt.encode("utf-8")),
                    checkpoint_path=str(batch_path),
                )
            )
        statuses.append(
            CentralClaimResumeTarget(
                target_id=target_id,
                source_field=target["source_field"],
                inventory_status="reusable",
                review_status=(
                    "invalid"
                    if invalid_error is not None
                    else "reusable"
                    if not missing_batches
                    else "missing"
                ),
                review_batch_count=len(inventory_batches),
                reusable_review_batches=reusable_batches,
                missing_review_batches=missing_batches,
                error=invalid_error,
            )
        )

    return CentralClaimResumePlan(
        total_targets=len(targets),
        reusable_inventories=sum(
            status.inventory_status == "reusable" for status in statuses
        ),
        reusable_reviews=sum(
            status.review_status == "reusable" for status in statuses
        ),
        invalid_checkpoints=sum(
            status.inventory_status == "invalid" or status.review_status == "invalid"
            for status in statuses
        ),
        calls=calls,
        targets=statuses,
    )


def _resolve_artifact_locator(
    locator: ArtifactLocator,
    analysis_artifacts: dict[str, Any],
) -> Any:
    artifact = analysis_artifacts.get(locator.artifact_ref)
    if artifact is None:
        raise ValueError(f"artifact locator names unavailable artifact: {locator.artifact_ref}")
    current: Any = artifact
    tokens = locator.json_pointer.removeprefix("/").split("/")
    if tokens == [""]:
        return current
    for token in tokens:
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            if not token.isdigit() or int(token) >= len(current):
                raise ValueError(_artifact_locator_error(locator, artifact))
            current = current[int(token)]
        elif isinstance(current, dict) and token in current:
            current = current[token]
        else:
            raise ValueError(_artifact_locator_error(locator, artifact))
    return current


def _artifact_locator_error(locator: ArtifactLocator, artifact: Any) -> str:
    """Explain a bad pointer with exact same-field candidates for bounded repair."""

    requested_tokens = locator.json_pointer.removeprefix("/").split("/")
    requested_leaf = requested_tokens[-1] if requested_tokens else ""
    candidates = _artifact_leaf_pointers(artifact, requested_leaf)
    suffix = (
        f"; valid pointers ending in /{requested_leaf}: {candidates}"
        if candidates
        else ""
    )
    return f"artifact locator does not resolve: {locator.json_pointer}{suffix}"


def _artifact_leaf_pointers(artifact: Any, requested_leaf: str) -> list[str]:
    """Enumerate bounded exact pointers ending in one requested field name."""

    candidates: list[str] = []

    def walk(value: Any, tokens: list[str]) -> None:
        if len(candidates) >= 20:
            return
        if isinstance(value, dict):
            for key, child in value.items():
                escaped = str(key).replace("~", "~0").replace("/", "~1")
                walk(child, [*tokens, escaped])
            return
        if isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, [*tokens, str(index)])
            return
        if tokens and tokens[-1] == requested_leaf:
            candidates.append("/" + "/".join(tokens))

    walk(artifact, [])
    return candidates


def _nearest_structural_pointer(
    locator: ArtifactLocator,
    artifact: Any,
) -> str | None:
    """Return one unambiguous same-field path after a wrapper-only model error."""

    wrapper_stripped = _artifact_name_prefixed_pointer(locator, artifact)
    if wrapper_stripped is not None:
        return wrapper_stripped

    one_based = _terminal_one_based_pointer(locator, artifact)
    if one_based is not None:
        return one_based

    reasoning_parent = _missing_reasoning_parent_pointer(locator, artifact)
    if reasoning_parent is not None:
        return reasoning_parent

    requested = locator.json_pointer.removeprefix("/").split("/")
    if not requested:
        return None
    candidates = _artifact_leaf_pointers(artifact, requested[-1])
    scored: list[tuple[int, str]] = []
    for candidate in candidates:
        tokens = candidate.removeprefix("/").split("/")
        suffix_length = 0
        for left, right in zip(reversed(requested), reversed(tokens)):
            if left != right:
                break
            suffix_length += 1
        scored.append((suffix_length, candidate))
    if not scored:
        return None
    best_score = max(score for score, _candidate in scored)
    best = [candidate for score, candidate in scored if score == best_score]
    if best_score < 2 or len(best) != 1:
        return None
    return best[0]


def _artifact_name_prefixed_pointer(
    locator: ArtifactLocator,
    artifact: Any,
) -> str | None:
    """Strip a leading path segment that repeats the artifact's own name.

    Reviewers often write ``/absence/source_silence_likelihoods`` for artifact
    ``absence``. The suffix-scoring repair below needs two matching trailing
    segments, so a top-level field with one segment was never restored and the
    whole review failed (Plan 049 CIA canary, 2026-09-24). The stripped path
    is accepted only if it resolves exactly.
    """

    requested = locator.json_pointer.removeprefix("/").split("/")
    if len(requested) < 2 or requested[0] != locator.artifact_ref:
        return None
    candidate = "/" + "/".join(requested[1:])
    try:
        _resolve_artifact_locator(
            locator.model_copy(update={"json_pointer": candidate}),
            {locator.artifact_ref: artifact},
        )
    except ValueError:
        return None
    return candidate


def _missing_reasoning_parent_pointer(
    locator: ArtifactLocator,
    artifact: Any,
) -> str | None:
    """Cite an exact object when a reviewer assumes it has a reasoning field."""

    requested = locator.json_pointer.removeprefix("/").split("/")
    if len(requested) < 2 or requested[-1] != "reasoning":
        return None
    parent_tokens = requested[:-1]
    current = artifact
    for raw_token in parent_tokens:
        token = raw_token.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            if not token.isdigit() or int(token) >= len(current):
                return None
            current = current[int(token)]
        elif isinstance(current, dict) and token in current:
            current = current[token]
        else:
            return None
    if not isinstance(current, dict) or not current or "reasoning" in current:
        return None
    return "/" + "/".join(parent_tokens)


def _terminal_one_based_pointer(
    locator: ArtifactLocator,
    artifact: Any,
) -> str | None:
    """Correct one out-of-range final-item index when the full path then resolves."""

    requested = locator.json_pointer.removeprefix("/").split("/")
    current = artifact
    repaired = list(requested)
    correction_count = 0
    for position, raw_token in enumerate(requested):
        token = raw_token.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            if not token.isdigit():
                return None
            index = int(token)
            if index >= len(current):
                if index != len(current) or not current or correction_count:
                    return None
                index = len(current) - 1
                repaired[position] = str(index)
                correction_count += 1
            current = current[index]
        elif isinstance(current, dict) and token in current:
            current = current[token]
        else:
            return None
    if correction_count != 1:
        return None
    return "/" + "/".join(repaired)


def _canonicalize_artifact_locators(
    review: CentralClaimEntailmentReview,
    analysis_artifacts: dict[str, Any],
) -> CentralClaimEntailmentReview:
    """Repair only unambiguous wrapper-only locator errors before persistence."""

    claims: list[CentralClaimEntailment] = []
    for claim in review.claims:
        supports = [
            _canonicalize_support_locators(claim.claim_id, support, analysis_artifacts)
            for support in claim.supports
        ]
        claims.append(claim.model_copy(update={"supports": supports}))
    return review.model_copy(update={"claims": claims})


def _canonicalize_support_locators(
    claim_id: str,
    support: CentralClaimSupport,
    analysis_artifacts: dict[str, Any],
) -> CentralClaimSupport:
    """Canonicalize one support record's locators, leaving evidence support alone."""

    if support.basis != "pipeline_artifact":
        return support
    locators: list[ArtifactLocator] = []
    for locator in support.artifact_locators:
        artifact = analysis_artifacts.get(locator.artifact_ref)
        if artifact is None:
            replacement_ref = _unique_artifact_ref_for_pointer(
                locator,
                analysis_artifacts,
            )
            if replacement_ref is None:
                locators.append(locator)
                continue
            print(
                "CENTRAL_CLAIM_ARTIFACT_REF_RESTORED "
                f"claim_id={claim_id} from={locator.artifact_ref} "
                f"to={replacement_ref} pointer={locator.json_pointer} "
                "reason=unique_exact_pointer"
            )
            locator = locator.model_copy(update={"artifact_ref": replacement_ref})
            artifact = analysis_artifacts[replacement_ref]
        try:
            _resolve_artifact_locator(locator, analysis_artifacts)
        except ValueError:
            replacement_ref = _unique_artifact_ref_for_pointer(
                locator,
                analysis_artifacts,
            )
            if replacement_ref is not None:
                print(
                    "CENTRAL_CLAIM_ARTIFACT_REF_RESTORED "
                    f"claim_id={claim_id} from={locator.artifact_ref} "
                    f"to={replacement_ref} pointer={locator.json_pointer} "
                    "reason=unique_exact_pointer"
                )
                locator = locator.model_copy(update={"artifact_ref": replacement_ref})
                locators.append(locator)
                continue
            replacement = _nearest_structural_pointer(locator, artifact)
            if replacement is None:
                locators.append(locator)
                continue
            print(
                "CENTRAL_CLAIM_LOCATOR_RESTORED "
                f"claim_id={claim_id} from={locator.json_pointer} "
                f"to={replacement} reason=unambiguous_structural_suffix"
            )
            locator = locator.model_copy(update={"json_pointer": replacement})
        locators.append(locator)
    artifact_refs = list(dict.fromkeys(item.artifact_ref for item in locators))
    return support.model_copy(
        update={"artifact_refs": artifact_refs, "artifact_locators": locators}
    )


def _unique_artifact_ref_for_pointer(
    locator: ArtifactLocator,
    analysis_artifacts: dict[str, Any],
) -> str | None:
    """Find a uniquely matching artifact when only the reference label is wrong."""

    matches: list[str] = []
    for artifact_ref in analysis_artifacts:
        if artifact_ref == locator.artifact_ref:
            continue
        candidate = locator.model_copy(update={"artifact_ref": artifact_ref})
        try:
            _resolve_artifact_locator(candidate, analysis_artifacts)
        except ValueError:
            continue
        matches.append(artifact_ref)
    return matches[0] if len(matches) == 1 else None


def _target_dependency_sha256(
    target: dict[str, str],
    inventory: CentralClaimInventory,
    review: CentralClaimEntailmentReview,
    evidence: list[dict[str, Any]],
    analysis_artifacts: dict[str, Any],
    known_evidence_ids: set[str],
    *,
    contract_version: Literal["v4", "v5", "v6"] = "v6",
) -> str:
    """Hash only inputs that an accepted target judgment actually cites.

    The entire accepted evidence corpus remains a dependency so newly introduced
    source material cannot be ignored. Pipeline artifacts are narrowed to the
    exact typed locators selected by the independent reviewer.
    """

    _require_target_claims(
        review,
        target,
        analysis_artifacts,
        inventory=inventory,
        known_evidence_ids=known_evidence_ids,
    )
    claim_dependencies = []
    for claim in sorted(review.claims, key=lambda item: item.claim_id):
        locators = [
            {
                "artifact_ref": locator.artifact_ref,
                "json_pointer": locator.json_pointer,
                "value": _resolve_artifact_locator(locator, analysis_artifacts),
            }
            for locator in sorted(
                claim.artifact_locators,
                key=lambda item: (item.artifact_ref, item.json_pointer),
            )
        ]
        claim_dependencies.append(
            {
                "claim_id": claim.claim_id,
                "severity": claim.severity,
                "support_bases": sorted(claim.support_bases),
                "evidence_ids": sorted(claim.evidence_ids),
                "artifact_locators": locators,
            }
        )
    return _canonical_sha256(
        {
            "inventory_prompt_sha256": _prompt_sha256(
                "pass_central_claim_inventory.yaml"
            ),
            "review_prompt_sha256": _prompt_sha256(
                "pass_central_claim_review.yaml"
            ),
            "target": target,
            "inventory": inventory.model_dump(mode="json"),
            "evidence": evidence,
            "response_schema": _response_schema_for_target(
                target,
                known_evidence_ids,
                contract_version=contract_version,
            ),
            "claim_dependencies": claim_dependencies,
        }
    )


def require_central_claim_review_integrity(
    review: CentralClaimEntailmentReview,
    extraction: ExtractionResult,
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
    *,
    hypothesis_space: HypothesisSpace | None = None,
    absence: AbsenceResult | None = None,
    testing: TestingResult | None = None,
    bayesian: BayesianResult | None = None,
    diagnostic_matrix: DiagnosticMatrix | None = None,
    discriminator_audit_resolution: DiscriminatorAuditResolution | None = None,
) -> None:
    """Recompute terminal-review bindings before a result is published or reused."""

    manifest = review.manifest
    if manifest is None:
        raise ValueError("terminal central-claim review has no replayable manifest")
    if manifest.inventory_prompt_sha256 != _prompt_sha256("pass_central_claim_inventory.yaml"):
        raise ValueError("terminal central-claim inventory prompt hash does not match current contract")
    if manifest.review_prompt_sha256 != _prompt_sha256("pass_central_claim_review.yaml"):
        raise ValueError("terminal central-claim review prompt hash does not match current contract")
    targets = _review_targets(
        mechanism_trace,
        synthesis,
        contract_version=manifest.contract_version,
    )
    entries = {entry.target_id: entry for entry in manifest.targets}
    if len(entries) != len(manifest.targets) or set(entries) != {target["target_id"] for target in targets}:
        raise ValueError("terminal central-claim manifest does not cover every final-prose target")
    analysis_artifacts = _analysis_artifacts(
        hypothesis_space=hypothesis_space,
        absence=absence,
        testing=testing,
        bayesian=bayesian,
        diagnostic_matrix=diagnostic_matrix,
        discriminator_audit_resolution=discriminator_audit_resolution,
        mechanism_trace=mechanism_trace,
        synthesis=synthesis,
    )
    known_evidence_ids = {item.id for item in extraction.evidence}
    expected_claims: list[CentralClaimEntailment] = []
    for target in targets:
        entry = entries[target["target_id"]]
        if entry.source_field != target["source_field"] or entry.target_text_sha256 != _sha256_text(target["text"]):
            raise ValueError("terminal central-claim manifest target binding does not match final prose")
        if entry.inventory_input_sha256 != _inventory_input_sha256(target):
            raise ValueError("terminal central-claim inventory binding does not match final prose")
        _require_inventory(entry.inventory, target)
        review_artifacts = _review_artifacts_for_target(target, analysis_artifacts)
        if entry.review_input_sha256 != _batch_input_sha256(
            target,
            entry.inventory,
            [item.model_dump(mode="json") for item in extraction.evidence],
            review_artifacts,
            known_evidence_ids,
            contract_version=manifest.contract_version,
        ):
            raise ValueError("terminal central-claim review binding does not match final inputs")
        target_claims = [claim for claim in review.claims if claim.target_id == target["target_id"]]
        if not target_claims:
            raise ValueError("terminal central-claim review does not cover every final-prose target")
        target_status: Literal["accepted", "blocked"] = "blocked" if any(
            claim.disposition in {"overstated", "unsupported"} for claim in target_claims
        ) else "accepted"
        target_review = CentralClaimEntailmentReview(
            status=target_status,
            claims=target_claims,
            overall_assessment="Terminal target review reconstructed from the published manifest.",
        )
        _require_target_claims(
            target_review,
            target,
            review_artifacts,
            inventory=entry.inventory,
            known_evidence_ids=known_evidence_ids,
        )
        if manifest.contract_version == "v5":
            dependency_sha256 = _target_dependency_sha256(
                target,
                entry.inventory,
                target_review,
                [item.model_dump(mode="json") for item in extraction.evidence],
                review_artifacts,
                known_evidence_ids,
                contract_version=manifest.contract_version,
            )
            if entry.dependency_sha256 != dependency_sha256:
                raise ValueError(
                    "terminal central-claim target dependency hash does not match current inputs"
                )
        expected_claims.extend(target_claims)
    expected_keys = {
        (claim.target_id, claim.claim_id)
        for claim in expected_claims
    }
    actual_keys = {
        (claim.target_id, claim.claim_id)
        for claim in review.claims
    }
    if expected_keys != actual_keys:
        raise ValueError("terminal central-claim review contains claims outside its manifest targets")


def require_carry_forward_applied(
    carry_candidates: Mapping[str, object],
    manifest_targets: Sequence[CentralClaimReviewTargetManifest],
) -> None:
    """Reject a re-review that judged afresh any target eligible for carry-forward.

    A target is eligible when its text is unchanged, every prior claim on it was
    entailed, and every input its accepted judgment cited is byte-identical.
    Re-judging such a target lets reviewer variance re-block text that already
    passed and that no repair touched, which is how 26 of 28 Brumaire terminal
    repair rounds (2026-08-18..20) failed to converge.
    """

    origin_by_target = {
        entry.target_id: entry.judgment_origin for entry in manifest_targets
    }
    rejudged = sorted(
        target_id
        for target_id in carry_candidates
        if origin_by_target.get(target_id, "carried_forward") != "carried_forward"
    )
    if rejudged:
        raise ValueError(
            "central claim re-review judged afresh unchanged, previously entailed "
            "targets that must be carried forward: " + ", ".join(rejudged)
        )


def run_central_claim_review(
    extraction: ExtractionResult,
    mechanism_trace: MechanismTraceResult,
    synthesis: SynthesisResult,
    *,
    hypothesis_space: HypothesisSpace | None = None,
    absence: AbsenceResult | None = None,
    model: str | None = None,
    trace_id: str | None = None,
    output_dir: str | Path | None = None,
    target_ids: set[str] | None = None,
    num_retries: int | None = None,
    testing: TestingResult | None = None,
    bayesian: BayesianResult | None = None,
    diagnostic_matrix: DiagnosticMatrix | None = None,
    discriminator_audit_resolution: DiscriminatorAuditResolution | None = None,
    carry_forward: CentralClaimReviewBaseline | None = None,
    conflicting_reviews: tuple[CentralClaimReviewBaseline, ...] = (),
    workers: int = 1,
    validation_repair_attempts: int = 1,
) -> CentralClaimEntailmentReview:
    """Audit atomic final claims, persisting compatible target results for resume."""

    targets = _review_targets(mechanism_trace, synthesis, contract_version="v6")
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise ValueError("workers must be a positive integer")
    if num_retries is not None and (
        isinstance(num_retries, bool)
        or not isinstance(num_retries, int)
        or num_retries < 0
    ):
        raise ValueError("num_retries must be a non-negative integer or None")
    if (
        isinstance(validation_repair_attempts, bool)
        or not isinstance(validation_repair_attempts, int)
        or validation_repair_attempts < 0
    ):
        raise ValueError("validation_repair_attempts must be a non-negative integer")
    if target_ids is not None:
        available_ids = {target["target_id"] for target in targets}
        unknown_ids = target_ids - available_ids
        if unknown_ids:
            raise ValueError(f"unknown central-claim target IDs: {sorted(unknown_ids)}")
        targets = [target for target in targets if target["target_id"] in target_ids]
    if workers > 1 and len(targets) > 1:
        results: dict[str, CentralClaimEntailmentReview] = {}
        futures: dict[Future[CentralClaimEntailmentReview], str] = {}
        run_target = partial(
            run_central_claim_review,
            extraction,
            mechanism_trace,
            synthesis,
            hypothesis_space=hypothesis_space,
            absence=absence,
            model=model,
            trace_id=trace_id,
            output_dir=output_dir,
            num_retries=num_retries,
            testing=testing,
            bayesian=bayesian,
            diagnostic_matrix=diagnostic_matrix,
            discriminator_audit_resolution=discriminator_audit_resolution,
            carry_forward=carry_forward,
            conflicting_reviews=conflicting_reviews,
            workers=1,
            validation_repair_attempts=validation_repair_attempts,
        )
        executor = ThreadPoolExecutor(
            max_workers=min(workers, len(targets)),
            thread_name_prefix="central-claim-review",
        )
        try:
            for target in targets:
                target_id = target["target_id"]
                context = copy_context()
                future = executor.submit(
                    context.run,
                    run_target,
                    target_ids={target_id},
                )
                futures[future] = target_id
            for future in as_completed(futures):
                results[futures[future]] = future.result()
        except Exception:
            for future in futures:
                future.cancel()
            raise
        finally:
            executor.shutdown(wait=True, cancel_futures=True)

        ordered = [results[target["target_id"]] for target in targets]
        manifests = [result.manifest for result in ordered]
        if any(manifest is None for manifest in manifests):
            raise ValueError(
                "parallel central-claim review produced a result without a manifest"
            )
        claims = [claim for result in ordered for claim in result.claims]
        return CentralClaimEntailmentReview(
            status=(
                "blocked"
                if any(
                    claim.disposition in {"overstated", "unsupported"}
                    for claim in claims
                )
                else "accepted"
            ),
            claims=claims,
            overall_assessment=" ".join(
                result.overall_assessment for result in ordered
            ),
            manifest=CentralClaimReviewManifest(
                contract_version="v6",
                inventory_prompt_sha256=_prompt_sha256(
                    "pass_central_claim_inventory.yaml"
                ),
                review_prompt_sha256=_prompt_sha256(
                    "pass_central_claim_review.yaml"
                ),
                targets=[
                    entry
                    for manifest in manifests
                    if manifest is not None
                    for entry in manifest.targets
                ],
            ),
        )
    run_id = trace_id or uuid4().hex[:8]
    batch_dir = Path(output_dir) / "central_claim_review" / "v6" if output_dir else None
    analysis_artifacts = _analysis_artifacts(
        hypothesis_space=hypothesis_space,
        absence=absence,
        testing=testing,
        bayesian=bayesian,
        diagnostic_matrix=diagnostic_matrix,
        discriminator_audit_resolution=discriminator_audit_resolution,
        mechanism_trace=mechanism_trace,
        synthesis=synthesis,
    )
    claims = []
    assessments = []
    manifest_targets = []
    evidence = [item.model_dump(mode="json") for item in extraction.evidence]
    known_evidence_ids = {item.id for item in extraction.evidence}
    carry_candidates: dict[
        str,
        tuple[
            CentralClaimInventory,
            CentralClaimEntailmentReview,
            str,
            str,
            str,
        ],
    ] = {}
    if carry_forward is not None:
        require_central_claim_review_integrity(
            carry_forward.review,
            carry_forward.extraction,
            carry_forward.mechanism_trace,
            carry_forward.synthesis,
            hypothesis_space=carry_forward.hypothesis_space,
            absence=carry_forward.absence,
            testing=carry_forward.testing,
            bayesian=carry_forward.bayesian,
            diagnostic_matrix=carry_forward.diagnostic_matrix,
            discriminator_audit_resolution=(
                carry_forward.discriminator_audit_resolution
            ),
        )
        prior_manifest = carry_forward.review.manifest
        if prior_manifest is None:  # pragma: no cover - enforced above
            raise ValueError("carry-forward central review has no manifest")
        prior_entries = {entry.target_id: entry for entry in prior_manifest.targets}
        prior_targets = {
            target["target_id"]: target
            for target in _review_targets(
                carry_forward.mechanism_trace,
                carry_forward.synthesis,
                contract_version=prior_manifest.contract_version,
            )
        }
        prior_artifacts = _analysis_artifacts(
            hypothesis_space=carry_forward.hypothesis_space,
            absence=carry_forward.absence,
            testing=carry_forward.testing,
            bayesian=carry_forward.bayesian,
            diagnostic_matrix=carry_forward.diagnostic_matrix,
            discriminator_audit_resolution=(
                carry_forward.discriminator_audit_resolution
            ),
            mechanism_trace=carry_forward.mechanism_trace,
            synthesis=carry_forward.synthesis,
        )
        prior_evidence = [
            item.model_dump(mode="json") for item in carry_forward.extraction.evidence
        ]
        prior_known_evidence_ids = {
            item.id for item in carry_forward.extraction.evidence
        }
        carry_source_review_sha256 = _canonical_sha256(
            carry_forward.review.model_dump(mode="json")
        )
        for target in targets:
            target_id = target["target_id"]
            prior_target = prior_targets.get(target_id)
            entry = prior_entries.get(target_id)
            if prior_target != target or entry is None:
                continue
            prior_claims = [
                claim
                for claim in carry_forward.review.claims
                if claim.target_id == target_id
            ]
            if not prior_claims or any(
                claim.disposition != "entailed" for claim in prior_claims
            ):
                continue
            prior_target_review = CentralClaimEntailmentReview(
                status="accepted",
                claims=prior_claims,
                overall_assessment=(
                    "Accepted target judgment carried from the hash-bound prior review."
                ),
            )
            prior_review_artifacts = _review_artifacts_for_target(
                prior_target,
                prior_artifacts,
            )
            current_review_artifacts = _review_artifacts_for_target(
                target,
                analysis_artifacts,
            )
            prior_dependency_sha256 = _target_dependency_sha256(
                prior_target,
                entry.inventory,
                prior_target_review,
                prior_evidence,
                prior_review_artifacts,
                prior_known_evidence_ids,
            )
            current_dependency_sha256 = _target_dependency_sha256(
                target,
                entry.inventory,
                prior_target_review,
                evidence,
                current_review_artifacts,
                known_evidence_ids,
            )
            if prior_dependency_sha256 == current_dependency_sha256:
                carry_candidates[target_id] = (
                    entry.inventory,
                    prior_target_review,
                    current_dependency_sha256,
                    carry_source_review_sha256,
                    entry.review_input_sha256,
                )
    for conflict in conflicting_reviews:
        require_central_claim_review_integrity(
            conflict.review,
            conflict.extraction,
            conflict.mechanism_trace,
            conflict.synthesis,
            hypothesis_space=conflict.hypothesis_space,
            absence=conflict.absence,
            testing=conflict.testing,
            bayesian=conflict.bayesian,
            diagnostic_matrix=conflict.diagnostic_matrix,
            discriminator_audit_resolution=(
                conflict.discriminator_audit_resolution
            ),
        )
        conflict_manifest = conflict.review.manifest
        if conflict_manifest is None:  # pragma: no cover - enforced above
            raise ValueError("conflicting central review has no manifest")
        conflict_entries = {
            entry.target_id: entry for entry in conflict_manifest.targets
        }
        conflict_targets = {
            target["target_id"]: target
            for target in _review_targets(
                conflict.mechanism_trace,
                conflict.synthesis,
                contract_version=conflict_manifest.contract_version,
            )
        }
        conflict_artifacts = _analysis_artifacts(
            hypothesis_space=conflict.hypothesis_space,
            absence=conflict.absence,
            testing=conflict.testing,
            bayesian=conflict.bayesian,
            diagnostic_matrix=conflict.diagnostic_matrix,
            discriminator_audit_resolution=(
                conflict.discriminator_audit_resolution
            ),
            mechanism_trace=conflict.mechanism_trace,
            synthesis=conflict.synthesis,
        )
        conflict_evidence = [
            item.model_dump(mode="json") for item in conflict.extraction.evidence
        ]
        conflict_evidence_ids = {item.id for item in conflict.extraction.evidence}
        for target in targets:
            target_id = target["target_id"]
            conflict_target = conflict_targets.get(target_id)
            entry = conflict_entries.get(target_id)
            if conflict_target != target or entry is None:
                continue
            target_claims = [
                claim
                for claim in conflict.review.claims
                if claim.target_id == target_id
            ]
            if not target_claims or all(
                claim.disposition == "entailed" for claim in target_claims
            ):
                continue
            target_review = CentralClaimEntailmentReview(
                status="blocked",
                claims=target_claims,
                overall_assessment=(
                    "Conflicting hash-bound judgment blocks deterministic carry-forward."
                ),
            )
            prior_dependency_sha256 = _target_dependency_sha256(
                conflict_target,
                entry.inventory,
                target_review,
                conflict_evidence,
                _review_artifacts_for_target(
                    conflict_target,
                    conflict_artifacts,
                ),
                conflict_evidence_ids,
            )
            current_dependency_sha256 = _target_dependency_sha256(
                target,
                entry.inventory,
                target_review,
                evidence,
                _review_artifacts_for_target(target, analysis_artifacts),
                known_evidence_ids,
            )
            if prior_dependency_sha256 == current_dependency_sha256:
                carry_candidates.pop(target_id, None)

    for target in targets:
        inventory_sha256 = _inventory_input_sha256(target)
        inventory_path = batch_dir / "inventories" / f"{target['target_id']}.json" if batch_dir else None
        carry_candidate = carry_candidates.get(target["target_id"])
        inventory = (
            _load_completed_inventory(
                inventory_path,
                target=target,
                input_sha256=inventory_sha256,
            )
            if inventory_path
            else None
        )
        if inventory is None and carry_candidate is not None:
            inventory = carry_candidate[0]
            _require_inventory(inventory, target)
            if inventory_path:
                _write_completed_inventory(
                    inventory_path,
                    input_sha256=inventory_sha256,
                    inventory=inventory,
                )
        if inventory is None:
            inventory_prompt = render_prompt(
                PROMPTS_DIR / "pass_central_claim_inventory.yaml",
                target_json=json.dumps(target, indent=2),
            )[0]["content"]
            base_inventory_prompt = inventory_prompt
            inventory_kwargs: dict[str, Any] = {}
            if model:
                inventory_kwargs["model"] = model
            if num_retries is not None:
                inventory_kwargs["num_retries"] = num_retries
            for validation_attempt in range(1 + validation_repair_attempts):
                inventory_response = call_llm(
                    inventory_prompt,
                    _CentralClaimInventoryPayload,
                    task="process_tracing.central_claim_inventory",
                    trace_id=(
                        f"{run_id}/{target['target_id']}/inventory"
                        if validation_attempt == 0
                        else (
                            f"{run_id}/{target['target_id']}/inventory-"
                            f"validation-repair{validation_attempt}"
                        )
                    ),
                    **inventory_kwargs,
                )
                candidate = inventory_response.model_dump(mode="json")
                try:
                    inventory = CentralClaimInventory.model_validate(
                        {
                            "claims": [
                                {
                                    "claim_id": item["claim_id"],
                                    "target_id": item["target_id"],
                                    "source_field": item["source_field"],
                                    "covered_text": item["covered_text"],
                                    "claim_text": item["covered_text"],
                                    "target_start": 0,
                                    "target_end": len(item["covered_text"]),
                                }
                                for item in candidate["claims"]
                            ]
                        }
                    )
                    inventory = _align_inventory_spans(inventory, target)
                    _require_inventory(inventory, target)
                    break
                except ValueError as exc:
                    if inventory_path:
                        validation_path = inventory_path.with_name(
                            f"{inventory_path.stem}.validation_attempt_"
                            f"{validation_attempt + 1:02d}.json"
                        )
                        validation_path.parent.mkdir(parents=True, exist_ok=True)
                        validation_path.write_text(
                            json.dumps(
                                {
                                    "attempt": validation_attempt + 1,
                                    "status": "domain_validation_failed",
                                    "error_type": type(exc).__name__,
                                    "error": str(exc),
                                    "candidate": candidate,
                                },
                                indent=2,
                            )
                            + "\n",
                            encoding="utf-8",
                        )
                    if validation_attempt >= validation_repair_attempts:
                        raise
                    inventory_prompt = (
                        base_inventory_prompt
                        + "\n\n## Validation repair required\n"
                        + "The previous response passed the provider's native "
                        + "JSON Schema boundary but failed this domain validation:\n"
                        + str(exc)
                        + "\n\n## Previous schema-valid inventory\n"
                        + json.dumps(candidate, indent=2)
                        + "\n\nReturn the complete corrected inventory for the "
                        + "same target. Preserve every valid claim span and repair "
                        + "only the coverage or alignment defect."
                    )
            if inventory is None:
                raise RuntimeError(
                    "central-claim inventory validation ended without a result"
                )
            if inventory_path:
                _write_completed_inventory(
                    inventory_path,
                    input_sha256=inventory_sha256,
                    inventory=inventory,
                )
        review_artifacts = _review_artifacts_for_target(target, analysis_artifacts)
        input_sha256 = _batch_input_sha256(
            target,
            inventory,
            evidence,
            review_artifacts,
            known_evidence_ids,
        )
        target_path = batch_dir / f"{target['target_id']}.json" if batch_dir else None
        review = (
            _load_completed_target(
                target_path,
                target=target,
                input_sha256=input_sha256,
                inventory=inventory,
                analysis_artifacts=review_artifacts,
                known_evidence_ids=known_evidence_ids,
            )
            if target_path
            else None
        )
        judgment_origin: Literal["fresh", "carried_forward"] = "fresh"
        dependency_sha256: str | None = None
        source_review_sha256: str | None = None
        source_review_input_sha256: str | None = None
        if review is not None and target_path is not None:
            (
                judgment_origin,
                dependency_sha256,
                source_review_sha256,
                source_review_input_sha256,
            ) = _completed_target_lineage(target_path)
        if review is None and carry_candidate is not None:
            review = carry_candidate[1]
            judgment_origin = "carried_forward"
            dependency_sha256 = carry_candidate[2]
            source_review_sha256 = carry_candidate[3]
            source_review_input_sha256 = carry_candidate[4]
            if target_path:
                _write_completed_target(
                    target_path,
                    input_sha256=input_sha256,
                    review=review,
                    judgment_origin=judgment_origin,
                    dependency_sha256=dependency_sha256,
                    source_review_sha256=source_review_sha256,
                    source_review_input_sha256=source_review_input_sha256,
                )
        if review is None:
            inventory_batches = [
                inventory.model_copy(
                    update={
                        "claims": inventory.claims[
                            start : start + CENTRAL_CLAIM_REVIEW_BATCH_SIZE
                        ]
                    },
                    deep=True,
                )
                for start in range(
                    0,
                    len(inventory.claims),
                    CENTRAL_CLAIM_REVIEW_BATCH_SIZE,
                )
            ]
            batch_reviews: list[CentralClaimEntailmentReview] = []
            for batch_index, batch_inventory in enumerate(inventory_batches, start=1):
                batch_input_sha256 = _batch_input_sha256(
                    target,
                    batch_inventory,
                    evidence,
                    review_artifacts,
                    known_evidence_ids,
                )
                batch_path = (
                    batch_dir
                    / "batches"
                    / target["target_id"]
                    / f"{batch_index:03d}.json"
                    if batch_dir and len(inventory_batches) > 1
                    else target_path
                )
                batch_review = (
                    _load_completed_target(
                        batch_path,
                        target=target,
                        input_sha256=batch_input_sha256,
                        inventory=batch_inventory,
                        analysis_artifacts=review_artifacts,
                        known_evidence_ids=known_evidence_ids,
                    )
                    if batch_path
                    else None
                )
                if batch_review is None:
                    prompt = render_prompt(
                        PROMPTS_DIR / "pass_central_claim_review.yaml",
                        evidence_json=json.dumps(evidence, indent=2),
                        analysis_artifacts_json=json.dumps(
                            review_artifacts, indent=2
                        ),
                        target_json=json.dumps(target, indent=2),
                        claim_inventory_json=json.dumps(
                            batch_inventory.model_dump(mode="json"), indent=2
                        ),
                    )[0]["content"]
                    kwargs: dict[str, Any] = optional_model_kwargs(model)
                    if num_retries is not None:
                        kwargs["num_retries"] = num_retries
                    base_prompt = prompt
                    batch_trace_id = (
                        f"{run_id}/{target['target_id']}/review"
                        if len(inventory_batches) == 1
                        else (
                            f"{run_id}/{target['target_id']}/"
                            f"review-{batch_index:03d}"
                        )
                    )
                    for validation_attempt in range(1 + validation_repair_attempts):
                        response = call_llm(
                            prompt,
                            _response_model_for_target(
                                target,
                                known_evidence_ids=known_evidence_ids,
                            ),
                            task="process_tracing.central_claim_review",
                            trace_id=(
                                batch_trace_id
                                if validation_attempt == 0
                                else (
                                    f"{batch_trace_id}-validation-repair"
                                    f"{validation_attempt}"
                                )
                            ),
                            **kwargs,
                        )
                        try:
                            raw_response = response.model_dump()
                            raw_response["status"] = (
                                "blocked"
                                if any(
                                    claim.get("severity") not in NON_BLOCKING_CLAIM_SEVERITIES
                                    for claim in raw_response.get("claims", [])
                                )
                                else "accepted"
                            )
                            batch_review = _restore_inventory_claim_identity(
                                CentralClaimEntailmentReview.model_validate(
                                    raw_response
                                ),
                                batch_inventory,
                            )
                            batch_review = _canonicalize_artifact_locators(
                                batch_review,
                                review_artifacts,
                            )
                            _require_target_claims(
                                batch_review,
                                target,
                                review_artifacts,
                                inventory=batch_inventory,
                                known_evidence_ids=known_evidence_ids,
                            )
                            break
                        except ValueError as exc:
                            candidate = response.model_dump(mode="json")
                            if batch_path:
                                validation_path = batch_path.with_name(
                                    f"{batch_path.stem}.validation_attempt_"
                                    f"{validation_attempt + 1:02d}.json"
                                )
                                validation_path.parent.mkdir(
                                    parents=True, exist_ok=True
                                )
                                validation_path.write_text(
                                    json.dumps(
                                        {
                                            "attempt": validation_attempt + 1,
                                            "status": "domain_validation_failed",
                                            "error_type": type(exc).__name__,
                                            "error": str(exc),
                                            "candidate": candidate,
                                        },
                                        indent=2,
                                    )
                                    + "\n",
                                    encoding="utf-8",
                                )
                            if validation_attempt >= validation_repair_attempts:
                                raise
                            prompt = (
                                base_prompt
                                + "\n\n## Validation repair required\n"
                                + "The previous response passed the provider's "
                                + "native JSON Schema boundary but failed this "
                                + "domain validation:\n"
                                + str(exc)
                                + "\n\n## Previous schema-valid review\n"
                                + json.dumps(candidate, indent=2)
                                + "\n\nReturn the complete corrected review for "
                                + "the same claim inventory. Preserve every valid "
                                + "judgment and support reference; repair only the "
                                + "invalid content and do not return a partial patch."
                            )
                    if batch_review is None:
                        raise RuntimeError(
                            "central-claim review validation ended without a result"
                        )
                    if batch_path:
                        _write_completed_target(
                            batch_path,
                            input_sha256=batch_input_sha256,
                            review=batch_review,
                        )
                batch_reviews.append(batch_review)
            review = CentralClaimEntailmentReview.model_validate(
                {
                    "status": (
                        "blocked"
                        if any(
                            claim.disposition in {"overstated", "unsupported"}
                            for batch_review in batch_reviews
                            for claim in batch_review.claims
                        )
                        else "accepted"
                    ),
                    "claims": [
                        claim.model_dump(mode="json")
                        for batch_review in batch_reviews
                        for claim in batch_review.claims
                    ],
                    "overall_assessment": " ".join(
                        batch_review.overall_assessment
                        for batch_review in batch_reviews
                    ),
                }
            )
            _require_target_claims(
                review,
                target,
                review_artifacts,
                inventory=inventory,
                known_evidence_ids=known_evidence_ids,
            )
            if target_path:
                dependency_sha256 = _target_dependency_sha256(
                    target,
                    inventory,
                    review,
                    evidence,
                    review_artifacts,
                    known_evidence_ids,
                )
                _write_completed_target(
                    target_path,
                    input_sha256=input_sha256,
                    review=review,
                    dependency_sha256=dependency_sha256,
                )
        if dependency_sha256 is None:
            dependency_sha256 = _target_dependency_sha256(
                target,
                inventory,
                review,
                evidence,
                review_artifacts,
                known_evidence_ids,
            )
        claims.extend(review.claims)
        assessments.append(review.overall_assessment)
        manifest_targets.append(
            CentralClaimReviewTargetManifest(
                target_id=target["target_id"],
                source_field=cast(
                    Literal[
                        "mechanism_established",
                        "mechanism_unresolved",
                        "verdict_reasoning",
                        "comparative_analysis",
                        "analytical_narrative",
                    ],
                    target["source_field"],
                ),
                target_text_sha256=_sha256_text(target["text"]),
                inventory_input_sha256=inventory_sha256,
                review_input_sha256=input_sha256,
                inventory=inventory,
                judgment_origin=judgment_origin,
                dependency_sha256=dependency_sha256,
                source_review_sha256=source_review_sha256,
                source_review_input_sha256=source_review_input_sha256,
            )
        )

    require_carry_forward_applied(carry_candidates, manifest_targets)
    status: Literal["accepted", "blocked"] = "blocked" if any(
        claim.disposition in {"overstated", "unsupported"} for claim in claims
    ) else "accepted"
    return CentralClaimEntailmentReview(
        status=status,
        claims=claims,
        overall_assessment=" ".join(assessments),
        manifest=CentralClaimReviewManifest(
            contract_version="v6",
            inventory_prompt_sha256=_prompt_sha256("pass_central_claim_inventory.yaml"),
            review_prompt_sha256=_prompt_sha256("pass_central_claim_review.yaml"),
            targets=manifest_targets,
        ),
    )
