"""Fail-closed contract for blinded Plan 043 historical review packets.

The packet is deliberately separate from a pipeline ``result.json``.  It is a
review input whose completeness must be established before any expert sees a
system judgment.  Deterministic validators check custody and topology only;
they never supply historical semantics.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


SHA256_PATTERN = r"^[0-9a-f]{64}$"
Sha256 = Annotated[str, StringConstraints(pattern=SHA256_PATTERN)]


class ReviewPacketModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ReviewRival(ReviewPacketModel):
    rival_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    causal_claim: str = Field(min_length=1)
    scope_condition: str = Field(min_length=1)
    observable_prediction_ids: list[str] = Field(min_length=1)


class ReviewPrediction(ReviewPacketModel):
    prediction_id: str = Field(min_length=1)
    rival_ids: list[str] = Field(min_length=1)
    description: str = Field(min_length=1)
    expected_trace: str = Field(min_length=1)
    counterfactual_observation: str = Field(min_length=1)
    timing: str = Field(min_length=1)


class ReviewEvidence(ReviewPacketModel):
    evidence_id: str = Field(min_length=1)
    candidate_id: str = Field(min_length=1)
    proposition: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    span_id: str = Field(min_length=1)
    exact_quote: str = Field(min_length=1)
    exact_quote_sha256: Sha256
    contextual_text: str = Field(min_length=1)
    contextual_text_sha256: Sha256
    locator: str = Field(min_length=1)

    @model_validator(mode="after")
    def _verify_text_hashes_and_context(self) -> "ReviewEvidence":
        if hashlib.sha256(self.exact_quote.encode()).hexdigest() != self.exact_quote_sha256:
            raise ValueError("exact quote hash drift")
        if hashlib.sha256(self.contextual_text.encode()).hexdigest() != self.contextual_text_sha256:
            raise ValueError("contextual text hash drift")
        if self.exact_quote not in self.contextual_text:
            raise ValueError("citation anchor must occur inside its contextual window")
        return self


class SourceCriticism(ReviewPacketModel):
    source_id: str = Field(min_length=1)
    authorship: str = Field(min_length=1)
    audience: str = Field(min_length=1)
    purpose: str = Field(min_length=1)
    competence: str = Field(min_length=1)
    authenticity: str = Field(min_length=1)
    temporal_proximity: str = Field(min_length=1)
    translation_provenance: str = Field(min_length=1)
    genre: str = Field(min_length=1)
    preservation: str = Field(min_length=1)
    incentive_to_misrepresent: str = Field(min_length=1)


class CandidateEvidence(ReviewPacketModel):
    candidate_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    span_id: str = Field(min_length=1)
    disposition: Literal["admitted", "rejected", "nondiagnostic"]
    proposition: str = Field(min_length=1)
    exact_quote: str = Field(min_length=1)
    disposition_reason: str = Field(min_length=1)


class FrozenSearchProtocol(ReviewPacketModel):
    queries: list[str] = Field(min_length=1)
    inclusion_rules: list[str] = Field(min_length=1)
    exclusion_rules: list[str] = Field(min_length=1)
    stopping_rule: str = Field(min_length=1)
    candidate_universe_sha256: Sha256


class AncestryNode(ReviewPacketModel):
    node_id: str = Field(min_length=1)
    node_type: Literal["evidence", "span", "source", "author"]
    label: str = Field(min_length=1)


class AncestryEdge(ReviewPacketModel):
    from_node_id: str = Field(min_length=1)
    to_node_id: str = Field(min_length=1)
    edge_type: Literal["evidence_to_span", "span_to_source", "source_to_author"]


class EvidenceAncestryGraph(ReviewPacketModel):
    nodes: list[AncestryNode] = Field(min_length=4)
    edges: list[AncestryEdge] = Field(min_length=3)


class DependenceCluster(ReviewPacketModel):
    cluster_id: str = Field(min_length=1)
    evidence_ids: list[str] = Field(min_length=1)
    rationale: str = Field(min_length=1)
    joint_judgment_required: bool


class ReviewPacketSearchInput(ReviewPacketModel):
    """Frozen selection protocol supplied before packet materialization."""

    queries: list[str] = Field(min_length=1)
    inclusion_rules: list[str] = Field(min_length=1)
    exclusion_rules: list[str] = Field(min_length=1)
    stopping_rule: str = Field(min_length=1)


class ReviewDependenceClusterInput(ReviewPacketModel):
    """Explicit admitted-anchor partition; semantics are never inferred by code."""

    cluster_id: str = Field(min_length=1)
    anchor_ids: list[str] = Field(min_length=1)
    rationale: str = Field(min_length=1)
    joint_judgment_required: bool


def _canonical_sha256(value: object) -> str:
    payload = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def _receipt_payload(value: dict) -> dict:
    return {key: item for key, item in value.items() if key != "packet_receipt_sha256"}


class BlindedHistoricalReviewPacket(ReviewPacketModel):
    """Complete first-pass packet; provider and system judgments are forbidden."""

    schema_version: Literal["plan043-blinded-historical-review-packet/v1"]
    packet_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    artifact_sha256s: list[Sha256] = Field(min_length=1)
    frozen_question: str = Field(min_length=1)
    rivals: list[ReviewRival] = Field(min_length=2)
    predictions: list[ReviewPrediction] = Field(min_length=2)
    evidence: list[ReviewEvidence] = Field(min_length=1)
    source_criticism: list[SourceCriticism] = Field(min_length=1)
    candidate_universe: list[CandidateEvidence] = Field(min_length=3)
    search_protocol: FrozenSearchProtocol
    ancestry_graph: EvidenceAncestryGraph
    dependence_clusters: list[DependenceCluster] = Field(min_length=1)
    claim_limits: list[str] = Field(min_length=1)
    packet_receipt_sha256: Sha256

    @model_validator(mode="after")
    def _complete_blinded_packet(self) -> "BlindedHistoricalReviewPacket":
        def unique(values: list[str], label: str) -> set[str]:
            if len(values) != len(set(values)):
                raise ValueError(f"duplicate {label}")
            return set(values)

        rival_ids = unique([item.rival_id for item in self.rivals], "rival IDs")
        prediction_ids = unique([item.prediction_id for item in self.predictions], "prediction IDs")
        evidence_ids = unique([item.evidence_id for item in self.evidence], "evidence IDs")
        candidate_ids = unique([item.candidate_id for item in self.candidate_universe], "candidate IDs")
        source_ids = unique([item.source_id for item in self.source_criticism], "source criticism IDs")
        node_ids = unique([item.node_id for item in self.ancestry_graph.nodes], "ancestry node IDs")
        unique(self.artifact_sha256s, "artifact hashes")
        unique(self.claim_limits, "claim limits")

        predictions = {item.prediction_id: item for item in self.predictions}
        referenced_predictions = {
            prediction_id
            for rival in self.rivals
            for prediction_id in rival.observable_prediction_ids
        }
        if referenced_predictions != prediction_ids:
            raise ValueError("rival references unknown observable prediction")
        if any(
            rival.rival_id not in predictions[prediction_id].rival_ids
            for rival in self.rivals
            for prediction_id in rival.observable_prediction_ids
        ):
            raise ValueError("rival prediction does not predict that rival")
        if any(not set(item.rival_ids) <= rival_ids for item in self.predictions):
            raise ValueError("observable prediction references unknown rival")
        if set().union(*(set(item.rival_ids) for item in self.predictions)) != rival_ids:
            raise ValueError("observable predictions must cover every rival")

        dispositions = {item.disposition for item in self.candidate_universe}
        if dispositions != {"admitted", "rejected", "nondiagnostic"}:
            raise ValueError("candidate universe must retain admitted, rejected, and nondiagnostic items")
        admitted = {item.candidate_id for item in self.candidate_universe if item.disposition == "admitted"}
        if {item.candidate_id for item in self.evidence} != admitted:
            raise ValueError("review evidence must exactly match admitted candidates")
        if any(item.candidate_id not in candidate_ids for item in self.evidence):
            raise ValueError("evidence references unknown candidate")
        if {item.source_id for item in self.candidate_universe} != source_ids:
            raise ValueError("source criticism must cover the complete candidate universe")
        canonical_universe = json.dumps(
            [item.model_dump(mode="json") for item in self.candidate_universe],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        if hashlib.sha256(canonical_universe).hexdigest() != self.search_protocol.candidate_universe_sha256:
            raise ValueError("candidate universe hash drift")

        candidates = {item.candidate_id: item for item in self.candidate_universe}
        for item in self.evidence:
            candidate = candidates[item.candidate_id]
            if (item.source_id, item.span_id, item.exact_quote) != (
                candidate.source_id,
                candidate.span_id,
                candidate.exact_quote,
            ):
                raise ValueError("admitted evidence differs from its candidate record")

        nodes = {item.node_id: item.node_type for item in self.ancestry_graph.nodes}
        if any(edge.from_node_id not in node_ids or edge.to_node_id not in node_ids for edge in self.ancestry_graph.edges):
            raise ValueError("ancestry edge references unknown node")
        expected_types = {
            "evidence_to_span": ("evidence", "span"),
            "span_to_source": ("span", "source"),
            "source_to_author": ("source", "author"),
        }
        if any(expected_types[edge.edge_type] != (nodes[edge.from_node_id], nodes[edge.to_node_id]) for edge in self.ancestry_graph.edges):
            raise ValueError("ancestry edge type does not match endpoint types")
        edge_pairs = {(edge.from_node_id, edge.to_node_id, edge.edge_type) for edge in self.ancestry_graph.edges}
        if len(edge_pairs) != len(self.ancestry_graph.edges):
            raise ValueError("duplicate ancestry edge")
        for candidate in self.candidate_universe:
            span_node = f"span:{candidate.span_id}"
            source_node = f"source:{candidate.source_id}"
            if nodes.get(span_node) != "span" or nodes.get(source_node) != "source":
                raise ValueError("ancestry graph lacks candidate span/source nodes")
            if (span_node, source_node, "span_to_source") not in edge_pairs:
                raise ValueError("ancestry graph lacks candidate span-to-source path")
            if not any(edge.from_node_id == source_node and edge.edge_type == "source_to_author" for edge in self.ancestry_graph.edges):
                raise ValueError("ancestry graph lacks source-to-author path")
        for item in self.evidence:
            evidence_node = f"evidence:{item.evidence_id}"
            span_node = f"span:{item.span_id}"
            source_node = f"source:{item.source_id}"
            if nodes.get(evidence_node) != "evidence" or nodes.get(span_node) != "span" or nodes.get(source_node) != "source":
                raise ValueError("ancestry graph lacks typed evidence/span/source nodes")
            if (evidence_node, span_node, "evidence_to_span") not in edge_pairs or (span_node, source_node, "span_to_source") not in edge_pairs:
                raise ValueError("ancestry graph lacks evidence-to-source path")

        clustered = [evidence_id for cluster in self.dependence_clusters for evidence_id in cluster.evidence_ids]
        if len(clustered) != len(set(clustered)) or set(clustered) != evidence_ids:
            raise ValueError("dependence clusters must partition admitted evidence exactly once")
        expected_receipt = _canonical_sha256(
            _receipt_payload(self.model_dump(mode="json"))
        )
        if self.packet_receipt_sha256 != expected_receipt:
            raise ValueError("historical review packet receipt drift")
        return self


def _author_node_id(author: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", author.lower()).strip("_")[:36]
    digest = hashlib.sha256(author.encode()).hexdigest()[:12]
    return f"author:{slug or 'unknown'}_{digest}"


def materialize_blinded_historical_review_packet(
    *,
    packet_id: str,
    design: object,
    source_packet: object,
    screening: object,
    trace: object,
    search: ReviewPacketSearchInput,
    dependence_clusters: list[ReviewDependenceClusterInput],
) -> BlindedHistoricalReviewPacket:
    """Build one review packet from exact accepted upstream artifacts.

    The caller must supply the frozen search protocol and the semantic
    dependence partition. Code validates both but does not invent them.
    Provider, model, prompt, and prior-reviewer metadata are intentionally not
    accepted by this interface.
    """

    from pt.revolution_candidate_screening import CandidateScreeningArtifact
    from pt.revolution_source_development import sha256_json
    from pt.schemas_study import (
        AcquiredSource,
        CaseTrace,
        CaseTraceDesignProposal,
        CompleteCaseSourcePacket,
        SourceJudgment,
    )

    accepted_design = CaseTraceDesignProposal.model_validate(design)
    accepted_packet = CompleteCaseSourcePacket.model_validate(source_packet)
    accepted_screening = CandidateScreeningArtifact.model_validate(screening)
    accepted_trace = CaseTrace.model_validate(trace)
    case_id = accepted_packet.case_id
    if {
        accepted_screening.case_id,
        accepted_trace.case_id,
    } != {case_id}:
        raise ValueError("historical review inputs mix case identities")
    design_sha = sha256_json(accepted_design)
    packet_sha = sha256_json(accepted_packet)
    screening_sha = sha256_json(accepted_screening)
    trace_sha = sha256_json(accepted_trace)
    if accepted_screening.accepted_design_sha256 != design_sha:
        raise ValueError("screening design lineage drift")
    if accepted_screening.source_packet_sha256 != packet_sha:
        raise ValueError("screening source-packet lineage drift")
    if accepted_trace.accepted_design_sha256 != design_sha:
        raise ValueError("trace design lineage drift")
    if accepted_trace.source_packet_sha256 != packet_sha:
        raise ValueError("trace source-packet lineage drift")
    screening_records = {item.anchor_id: item for item in accepted_screening.records}
    trace_records = {item.anchor_id: item for item in accepted_trace.candidate_universe}
    if set(screening_records) != set(trace_records):
        raise ValueError("trace must retain the complete screened candidate universe")
    for anchor_id, record in trace_records.items():
        screened = screening_records[anchor_id]
        if (
            record.source_id,
            record.work_id,
            record.exact_text,
            record.exact_text_sha256,
        ) != (
            screened.source_id,
            screened.work_id,
            screened.exact_text,
            screened.exact_text_sha256,
        ):
            raise ValueError(f"candidate lineage drift: {anchor_id}")

    quote_by_anchor: dict[str, str] = {}
    evidence_refs = [
        ref
        for surfaces in (
            accepted_trace.evidence_appraisals,
            accepted_trace.stages,
            accepted_trace.edges,
        )
        for surface in surfaces
        for ref in surface.evidence_refs
    ]
    for ref in evidence_refs:
            if not ref.selected_quote:
                raise ValueError("fresh admitted evidence requires a compact exact quote")
            prior = quote_by_anchor.setdefault(ref.anchor_id, ref.selected_quote)
            if prior != ref.selected_quote:
                raise ValueError("admitted anchor compact quote drift across trace surfaces")
    admitted_ids = {
        item.anchor_id
        for item in accepted_trace.candidate_universe
        if item.disposition == "admitted"
    }
    if set(quote_by_anchor) != admitted_ids:
        raise ValueError("compact quotations must exactly cover admitted candidates")

    implications = accepted_design.observable_implications
    prediction_ids_by_rival: dict[str, list[str]] = {
        rival.rival_id: [] for rival in accepted_design.rivals
    }
    for implication in implications:
        for rival_id in implication.rival_ids:
            prediction_ids_by_rival[rival_id].append(implication.implication_id)
    rivals = [
        ReviewRival(
            rival_id=item.rival_id,
            label=item.label,
            causal_claim=item.causal_claim,
            scope_condition=item.scope_condition,
            observable_prediction_ids=prediction_ids_by_rival[item.rival_id],
        )
        for item in accepted_design.rivals
    ]
    predictions = [
        ReviewPrediction(
            prediction_id=item.implication_id,
            rival_ids=item.rival_ids,
            description=item.description,
            expected_trace=item.expected_trace,
            counterfactual_observation=item.counterfactual_observation,
            timing=item.timing,
        )
        for item in implications
    ]
    candidate_universe = [
        CandidateEvidence(
            candidate_id=item.anchor_id,
            source_id=item.source_id,
            span_id=item.anchor_id,
            disposition=item.disposition,
            proposition=item.proposition,
            exact_quote=quote_by_anchor.get(item.anchor_id, item.exact_text),
            disposition_reason=item.disposition_reason,
        )
        for item in accepted_trace.candidate_universe
    ]
    candidate_hash = hashlib.sha256(
        json.dumps(
            [item.model_dump(mode="json") for item in candidate_universe],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    evidence = [
        ReviewEvidence(
            evidence_id=item.anchor_id,
            candidate_id=item.anchor_id,
            proposition=item.proposition,
            source_id=item.source_id,
            span_id=item.anchor_id,
            exact_quote=quote_by_anchor[item.anchor_id],
            exact_quote_sha256=hashlib.sha256(
                quote_by_anchor[item.anchor_id].encode()
            ).hexdigest(),
            contextual_text=item.exact_text,
            contextual_text_sha256=item.exact_text_sha256,
            locator=item.locator,
        )
        for item in accepted_trace.candidate_universe
        if item.disposition == "admitted"
    ]

    sources: dict[str, AcquiredSource] = {}
    judgments: dict[str, SourceJudgment] = {}
    for need in accepted_packet.need_packets:
        for source in need.acquired_sources:
            prior_source = sources.setdefault(source.source_id, source)
            if prior_source != source:
                raise ValueError(f"source identity drift: {source.source_id}")
        for judgment in need.assessment.proposal.source_judgments:
            prior_judgment = judgments.setdefault(judgment.source_id, judgment)
            if prior_judgment != judgment:
                raise ValueError(f"source criticism drift: {judgment.source_id}")
    if set(sources) != {item.source_id for item in candidate_universe}:
        raise ValueError("source packet must cover every candidate source exactly")
    source_criticism = []
    nodes: list[AncestryNode] = []
    edges: list[AncestryEdge] = []
    author_nodes: set[str] = set()
    span_nodes: set[str] = set()
    for source_id in sorted(sources):
        source = sources[source_id]
        judgment = judgments[source_id]
        if any(
            value is None
            for value in (
                judgment.audience,
                judgment.purpose,
                judgment.competence,
                judgment.preservation,
                judgment.temporal_proximity,
            )
        ):
            raise ValueError(f"incomplete source criticism: {source_id}")
        assert judgment.audience is not None
        assert judgment.purpose is not None
        assert judgment.competence is not None
        assert judgment.preservation is not None
        assert judgment.temporal_proximity is not None
        source_criticism.append(
            SourceCriticism(
                source_id=source_id,
                authorship=source.author_or_originator,
                audience=judgment.audience,
                purpose=judgment.purpose,
                competence=judgment.competence,
                authenticity=judgment.authenticity_limit,
                temporal_proximity=judgment.temporal_proximity,
                translation_provenance=(
                    f"{source.translation_lineage} Assessment limit: "
                    f"{judgment.translation_limit}"
                ),
                genre=source.source_genre,
                preservation=judgment.preservation,
                incentive_to_misrepresent=judgment.incentives,
            )
        )
        author_node = _author_node_id(source.author_or_originator)
        source_node = f"source:{source_id}"
        if author_node not in author_nodes:
            nodes.append(
                AncestryNode(
                    node_id=author_node,
                    node_type="author",
                    label=source.author_or_originator,
                )
            )
            author_nodes.add(author_node)
        nodes.append(
            AncestryNode(node_id=source_node, node_type="source", label=source.title)
        )
        edges.append(
            AncestryEdge(
                from_node_id=source_node,
                to_node_id=author_node,
                edge_type="source_to_author",
            )
        )
    for item in candidate_universe:
        span_node = f"span:{item.span_id}"
        if span_node not in span_nodes:
            nodes.append(
                AncestryNode(
                    node_id=span_node,
                    node_type="span",
                    label=f"{item.source_id} · {trace_records[item.candidate_id].locator}",
                )
            )
            span_nodes.add(span_node)
            edges.append(
                AncestryEdge(
                    from_node_id=span_node,
                    to_node_id=f"source:{item.source_id}",
                    edge_type="span_to_source",
                )
            )
        if item.disposition == "admitted":
            evidence_node = f"evidence:{item.candidate_id}"
            nodes.append(
                AncestryNode(
                    node_id=evidence_node,
                    node_type="evidence",
                    label=item.proposition,
                )
            )
            edges.append(
                AncestryEdge(
                    from_node_id=evidence_node,
                    to_node_id=span_node,
                    edge_type="evidence_to_span",
                )
            )

    cluster_anchor_ids = [
        anchor_id for cluster in dependence_clusters for anchor_id in cluster.anchor_ids
    ]
    if len(cluster_anchor_ids) != len(set(cluster_anchor_ids)) or set(
        cluster_anchor_ids
    ) != admitted_ids:
        raise ValueError("dependence inputs must partition admitted anchors exactly once")
    clusters = [
        DependenceCluster(
            cluster_id=item.cluster_id,
            evidence_ids=item.anchor_ids,
            rationale=item.rationale,
            joint_judgment_required=item.joint_judgment_required,
        )
        for item in dependence_clusters
    ]
    payload = {
        "schema_version": "plan043-blinded-historical-review-packet/v1",
        "packet_id": packet_id,
        "case_id": case_id,
        "artifact_sha256s": [design_sha, packet_sha, screening_sha, trace_sha],
        "frozen_question": accepted_design.research_question,
        "rivals": [item.model_dump(mode="json") for item in rivals],
        "predictions": [item.model_dump(mode="json") for item in predictions],
        "evidence": [item.model_dump(mode="json") for item in evidence],
        "source_criticism": [
            item.model_dump(mode="json") for item in source_criticism
        ],
        "candidate_universe": [
            item.model_dump(mode="json") for item in candidate_universe
        ],
        "search_protocol": FrozenSearchProtocol(
            **search.model_dump(mode="json"),
            candidate_universe_sha256=candidate_hash,
        ).model_dump(mode="json"),
        "ancestry_graph": EvidenceAncestryGraph(
            nodes=nodes, edges=edges
        ).model_dump(mode="json"),
        "dependence_clusters": [item.model_dump(mode="json") for item in clusters],
        "claim_limits": list(
            dict.fromkeys(
                [
                    *accepted_trace.claim_limits,
                    "Blinded adjudication input; not a finding of historical truth.",
                ]
            )
        ),
    }
    payload["packet_receipt_sha256"] = _canonical_sha256(payload)
    return BlindedHistoricalReviewPacket.model_validate(payload)
