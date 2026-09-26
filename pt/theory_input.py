"""Bounded QC neutral-theory input for Process Tracing.

This is a fixture-led adapter, not a universal theory schema. It accepts the
current QC neutral candidate only when each proposition is an explicit
condition–mechanism–outcome relation. Unsupported components fail closed.
"""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pt.schemas import HypothesisSpace, TheoryEvidenceRelationship


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SemanticTerm(_StrictModel):
    namespace: str = Field(min_length=1)
    term: str = Field(min_length=1)


class Vocabulary(_StrictModel):
    namespace: str = Field(min_length=1)
    terms: list[str] = Field(min_length=1)


class Concept(_StrictModel):
    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    definition: str | None = None
    kind: SemanticTerm
    aliases: list[str] = Field(default_factory=list)


class ComponentLink(_StrictModel):
    role: SemanticTerm
    component_ref: str = Field(min_length=1)
    order: int | None = None


class ReferenceComponent(_StrictModel):
    id: str = Field(min_length=1)
    component_type: Literal["reference"]
    referent_ref: str = Field(min_length=1)
    referent_kind: Literal["concept"]
    proposition_denotation: None = None
    theory_version_ref: None = None
    label: str = Field(min_length=1)


class RelationComponent(_StrictModel):
    id: str = Field(min_length=1)
    component_type: Literal["relation"]
    predicate: SemanticTerm
    relation_family: SemanticTerm
    participants: list[ComponentLink] = Field(min_length=3, max_length=3)
    temporal_form: SemanticTerm
    polarity: SemanticTerm | None = None
    modality: SemanticTerm


TheoryInputComponent = Annotated[
    ReferenceComponent | RelationComponent,
    Field(discriminator="component_type"),
]


class Proposition(_StrictModel):
    id: str = Field(min_length=1)
    authoritative_statement: str = Field(min_length=1)
    root_component_ref: str = Field(min_length=1)
    epistemic_status: SemanticTerm
    components: list[TheoryInputComponent] = Field(min_length=4, max_length=4)
    scope_refs: list[str] = Field(min_length=1)
    provenance_refs: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_process_tracing_shape(self) -> "Proposition":
        by_id = {component.id: component for component in self.components}
        if len(by_id) != len(self.components):
            raise ValueError(f"proposition {self.id!r} repeats a component id")
        root = by_id.get(self.root_component_ref)
        if not isinstance(root, RelationComponent):
            raise ValueError(f"proposition {self.id!r} requires a relation root")
        if (root.predicate.namespace, root.predicate.term) != (
            "brumaire",
            "explains_through",
        ):
            raise ValueError("bounded adapter only accepts brumaire:explains_through")
        if (root.relation_family.namespace, root.relation_family.term) != (
            "core",
            "explanatory",
        ):
            raise ValueError("bounded adapter only accepts explanatory relations")
        if (self.epistemic_status.namespace, self.epistemic_status.term) != (
            "core",
            "pre_test_hypothesis",
        ):
            raise ValueError("bounded adapter requires pre-test hypotheses")
        roles = [(link.role.namespace, link.role.term) for link in root.participants]
        if roles != [
            ("core", "condition"),
            ("core", "mechanism"),
            ("core", "outcome"),
        ]:
            raise ValueError(
                "bounded adapter requires condition, mechanism, outcome roles in order"
            )
        for link in root.participants:
            if not isinstance(by_id.get(link.component_ref), ReferenceComponent):
                raise ValueError(f"role {link.role.term!r} must target a reference")
        return self

    def role_labels(self) -> dict[str, str]:
        by_id = {component.id: component for component in self.components}
        root = by_id[self.root_component_ref]
        assert isinstance(root, RelationComponent)
        return {
            link.role.term: _reference_label(by_id[link.component_ref])
            for link in root.participants
        }


def _reference_label(component: TheoryInputComponent) -> str:
    if not isinstance(component, ReferenceComponent):
        raise TypeError("role target is not a reference component")
    return component.label


class NeutralTheoryVersion(_StrictModel):
    id: Literal["brumaire-rivals-pretest-v1"]
    theory_id: Literal["brumaire-rival-explanations"]
    version: Literal["1"]
    status: Literal["draft"]
    vocabularies: list[Vocabulary] = Field(min_length=1)
    authoritative_sources: list[str] = Field(min_length=1)
    concepts: list[Concept] = Field(min_length=1)
    propositions: list[Proposition] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def validate_fixture_identity(self) -> "NeutralTheoryVersion":
        if [item.id for item in self.propositions] != ["h1", "h2", "h3"]:
            raise ValueError("bounded Brumaire input requires h1, h2, and h3")
        concept_ids = {item.id for item in self.concepts}
        if len(concept_ids) != len(self.concepts):
            raise ValueError("bounded Brumaire input repeats a concept id")
        for proposition in self.propositions:
            if set(proposition.scope_refs) - concept_ids:
                raise ValueError("proposition scope references an unknown concept")
            for component in proposition.components:
                if (
                    isinstance(component, ReferenceComponent)
                    and component.referent_ref not in concept_ids
                ):
                    raise ValueError("reference component targets an unknown concept")
        return self


class TheoryInputProducer(_StrictModel):
    repository: Literal["BrianMills2718/qc"]
    revision: Literal["d921baaf6f2b661e68d24aa243ee05da7fbe1823"]
    source_route: Literal["/public/theory/brumaire-roundtrip/data"]
    source_read_schema_version: Literal["brumaire-theory-roundtrip-read/1"]


class QCTheoryInput(_StrictModel):
    schema_version: Literal["qc-neutral-theory-input/1"]
    producer: TheoryInputProducer
    neutral_theory_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    research_question: str = Field(min_length=1)
    allowed_use: Literal["process_tracing_theory_first_hypothesis_generation"]
    excluded_inferences: list[str] = Field(min_length=1)
    neutral_theory: NeutralTheoryVersion

    @model_validator(mode="after")
    def validate_neutral_theory_hash(self) -> "QCTheoryInput":
        actual = sha256(_canonical_json(self.neutral_theory).encode()).hexdigest()
        if actual != self.neutral_theory_sha256:
            raise ValueError("neutral theory hash does not match the typed payload")
        return self


class TheoryInputReceipt(_StrictModel):
    schema_version: Literal["pt-theory-input-receipt/1"] = "pt-theory-input-receipt/1"
    input_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    producer_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    neutral_theory_id: str = Field(min_length=1)
    neutral_theory_version: str = Field(min_length=1)
    neutral_theory_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    research_question: str = Field(min_length=1)
    proposition_ids: list[str] = Field(min_length=1)
    compiled_material_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    compiled_material: str = Field(min_length=1)


class FrozenHypothesisInput(_StrictModel):
    """Exact pre-corpus hypothesis output admitted for one bounded case replay."""

    schema_version: Literal["pt-frozen-hypothesis-input/1"]
    source_trace_id: Literal["qc-neutral-theory-intake-20260811e"]
    source_model: Literal["openrouter/openai/gpt-5.6-luna"]
    theory_input_contract_sha256: Literal[
        "d037711de72f27bab9bb80226865d7a9862f8c14fd1de8fb5d01dc306d82738b"
    ]
    theory_input_receipt_sha256: Literal[
        "54b42826fcd5050fd91c25a5aec8a82ccefa2ba0a6fbbcd15ab9f00a7a9ae274"
    ]
    compiled_material_sha256: Literal[
        "ccbfad9f4f978bf5688aa0a9224ff073a980edfdecf5d48d86676b00b335eb44"
    ]
    source_hypothesis_space_sha256: Literal[
        "766e83923e665966d015657def3f64a13d42a6c77992e9f3f96d96546ca2099e"
    ]
    canonical_hypothesis_space_sha256: Literal[
        "be5d1fbf87156760dfec9a6bcbf51cb127f7a1d80853b6e6b6b94daa1eef4011"
    ]
    theory_evidence_relationship: Literal["same_case_reuse"]
    allowed_use: Literal["bounded_process_tracing_case_appraisal"]
    excluded_inferences: list[str] = Field(min_length=1)
    hypothesis_space: HypothesisSpace

    @model_validator(mode="after")
    def validate_frozen_hypotheses(self) -> "FrozenHypothesisInput":
        actual = sha256(_canonical_json(self.hypothesis_space).encode()).hexdigest()
        if actual != self.canonical_hypothesis_space_sha256:
            raise ValueError("canonical hypothesis-space hash does not match")
        if [item.id for item in self.hypothesis_space.hypotheses] != [
            "h1",
            "h2",
            "h3",
        ]:
            raise ValueError("bounded Brumaire hypothesis input requires h1, h2, and h3")
        for hypothesis in self.hypothesis_space.hypotheses:
            if hypothesis.source != "generated":
                raise ValueError("frozen pre-corpus hypotheses must be generated")
            if hypothesis.generation_evidence_ids:
                raise ValueError("frozen pre-corpus hypotheses must expose zero evidence")
        return self


class P5TheoryInputProducer(_StrictModel):
    repository: Literal["BrianMills2718/qc"]
    revision: Literal["d921baaf6f2b661e68d24aa243ee05da7fbe1823"]
    source_route: Literal["/public/example/data/theory-model"]
    proposition_id: Literal["P5"]
    proposition_version_id: Literal["p5-v1"]


class P5Mechanism(_StrictModel):
    actor: Literal["Researchers"]
    predicate: Literal["weighs_in_disclosure_decision"]
    considerations: Literal["Labour, risk, timing, and exposure"]


class P5Proposition(_StrictModel):
    id: Literal["P5"]
    version_id: Literal["p5-v1"]
    authoritative_statement: Literal[
        "Where cleaning, anonymization, repository curation, permissions, priority "
        "concerns, criticism, and publication pressure remain individualized, "
        "researchers may favor delayed, restricted, or minimum-compliance disclosure "
        "even while valuing openness."
    ]
    relation_type: Literal["processual"]
    temporal_form: Literal["transition"]
    epistemic_status: Literal["mechanism_hypothesis"]
    modality: Literal["possible"]
    condition: Literal[
        "Cleaning, anonymization, repository curation, permissions, priority concerns, "
        "criticism, and publication pressure remain individualized."
    ]
    reviewed_process_or_response: Literal[
        "Researchers calculate labour, risk, timing, and exposure in disclosure decisions."
    ]
    mechanism: P5Mechanism
    strategies: list[
        Literal[
            "delayed_disclosure",
            "restricted_disclosure",
            "minimum_compliance",
        ]
    ] = Field(min_length=3, max_length=3)
    strategy_force: Literal["inclusive_alternative"]
    boundary: Literal[
        "Researchers may still value openness while choosing a restrictive "
        "disclosure strategy."
    ]
    boundary_conditions: list[
        Literal[
            "Support, mandates, and established workflows can reduce the individualized burden.",
            "The form of risk differs for sensitive, copyrighted, and long-labour datasets.",
        ]
    ] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def validate_strategy_identity(self) -> "P5Proposition":
        if self.strategies != [
            "delayed_disclosure",
            "restricted_disclosure",
            "minimum_compliance",
        ]:
            raise ValueError("P5 strategies must preserve their reviewed order and identity")
        if self.boundary_conditions != [
            "Support, mandates, and established workflows can reduce the individualized burden.",
            "The form of risk differs for sensitive, copyrighted, and long-labour datasets.",
        ]:
            raise ValueError("P5 boundary conditions must preserve reviewed order and identity")
        return self


class QCP5TheoryInput(_StrictModel):
    """One exact QC proposition prepared for a bounded independent-case appraisal."""

    schema_version: Literal["qc-p5-process-tracing-input/1"]
    producer: P5TheoryInputProducer
    proposition_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    research_question: str = Field(min_length=1)
    observation_unit: Literal["One research project's disclosure decision over time."]
    allowed_use: Literal["bounded_independent_case_process_appraisal"]
    selection_disclosure: Literal[
        "The proposition and rival families predate this case packet; the case was "
        "selected after an analyst scan of public source availability."
    ]
    excluded_inferences: list[str] = Field(min_length=1)
    proposition: P5Proposition
    observable_implications: list[str] = Field(min_length=3, max_length=3)
    rival_explanations: list[str] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def validate_proposition_hash(self) -> "QCP5TheoryInput":
        actual = sha256(_canonical_json(self.proposition).encode()).hexdigest()
        if actual != self.proposition_sha256:
            raise ValueError("P5 proposition hash does not match the typed payload")
        return self


class IndependentFrozenHypothesisInput(_StrictModel):
    """Reviewed P5-derived rivals frozen before automated case extraction."""

    schema_version: Literal["pt-frozen-hypothesis-input/2"]
    source_trace_id: Literal["qc-p5-psychosisbank-freeze-20260811a"]
    source_model: Literal["deterministic-reviewed-design"]
    theory_input_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    theory_input_receipt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    compiled_material_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    canonical_hypothesis_space_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    theory_evidence_relationship: Literal["independent"]
    allowed_use: Literal["bounded_process_tracing_case_appraisal"]
    selection_disclosure: Literal[
        "The proposition and rival families predate this case packet; the case was "
        "selected after an analyst scan of public source availability."
    ]
    excluded_inferences: list[str] = Field(min_length=1)
    hypothesis_space: HypothesisSpace

    @model_validator(mode="after")
    def validate_frozen_hypotheses(self) -> "IndependentFrozenHypothesisInput":
        actual = sha256(_canonical_json(self.hypothesis_space).encode()).hexdigest()
        if actual != self.canonical_hypothesis_space_sha256:
            raise ValueError("canonical hypothesis-space hash does not match")
        if [item.id for item in self.hypothesis_space.hypotheses] != [
            "h1",
            "h2",
            "h3",
        ]:
            raise ValueError("bounded P5 hypothesis input requires h1, h2, and h3")
        for hypothesis in self.hypothesis_space.hypotheses:
            if hypothesis.source != "generated":
                raise ValueError("frozen pre-corpus hypotheses must be generated")
            if hypothesis.generation_evidence_ids:
                raise ValueError("frozen pre-corpus hypotheses must expose zero evidence")
        return self


class FrozenHypothesisReceipt(_StrictModel):
    schema_version: Literal["pt-frozen-hypothesis-receipt/1"] = (
        "pt-frozen-hypothesis-receipt/1"
    )
    frozen_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    theory_input_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    compiled_material_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_trace_id: str = Field(min_length=1)
    source_model: str = Field(min_length=1)
    theory_evidence_relationship: TheoryEvidenceRelationship
    research_question: str = Field(min_length=1)
    hypothesis_ids: list[str] = Field(min_length=3, max_length=3)
    canonical_hypothesis_space_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    hypothesis_space: HypothesisSpace


def _canonical_json(model: BaseModel) -> str:
    return json.dumps(
        model.model_dump(mode="json"),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def compile_qc_theory_input(contract: QCTheoryInput, raw_bytes: bytes) -> TheoryInputReceipt:
    """Compile the supported neutral propositions into PT theory material."""

    sections = [
        "# Reviewed theory propositions supplied before corpus exposure",
        "",
        f"Neutral theory: {contract.neutral_theory.theory_id} "
        f"version {contract.neutral_theory.version}",
        f"Research question: {contract.research_question}",
        "",
        "Treat each proposition as a candidate explanatory lens, not as source evidence. "
        "Preserve its reviewed wording and condition–mechanism–outcome roles. Build "
        "distinguishable whole-story rivals without treating these propositions as "
        "already confirmed.",
    ]
    for proposition in contract.neutral_theory.propositions:
        roles = proposition.role_labels()
        sections.extend(
            [
                "",
                f"## Proposition {proposition.id}",
                f"Reviewed wording: {proposition.authoritative_statement}",
                f"Condition: {roles['condition']}",
                f"Mechanism: {roles['mechanism']}",
                f"Outcome: {roles['outcome']}",
            ]
        )
    material = "\n".join(sections).strip()
    return TheoryInputReceipt(
        input_contract_sha256=sha256(raw_bytes).hexdigest(),
        producer_revision=contract.producer.revision,
        neutral_theory_id=contract.neutral_theory.theory_id,
        neutral_theory_version=contract.neutral_theory.version,
        neutral_theory_sha256=contract.neutral_theory_sha256,
        research_question=contract.research_question,
        proposition_ids=[item.id for item in contract.neutral_theory.propositions],
        compiled_material_sha256=sha256(material.encode()).hexdigest(),
        compiled_material=material,
    )


def compile_qc_p5_theory_input(
    contract: QCP5TheoryInput,
    raw_bytes: bytes,
) -> TheoryInputReceipt:
    """Compile the reviewed P5 process structure without inventing case evidence."""

    proposition = contract.proposition
    strategies = ", ".join(item.replace("_", " ") for item in proposition.strategies)
    implications = "\n".join(
        f"- {item}" for item in contract.observable_implications
    )
    rivals = "\n".join(f"- {item}" for item in contract.rival_explanations)
    material = "\n".join(
        [
            "# Reviewed QC proposition supplied before automated case extraction",
            "",
            f"Proposition: {proposition.id} / {proposition.version_id}",
            f"Reviewed wording: {proposition.authoritative_statement}",
            f"Research question: {contract.research_question}",
            f"Observation unit: {contract.observation_unit}",
            "",
            f"Condition: {proposition.condition}",
            f"Reviewed analytic process: {proposition.reviewed_process_or_response}",
            (
                "Mechanism: Researchers weigh labour, risk, timing, and exposure "
                "in a disclosure decision."
            ),
            f"Possible strategies: {strategies}",
            f"Boundary: {proposition.boundary}",
            "Additional reviewed boundaries:",
            *(f"- {item}" for item in proposition.boundary_conditions),
            "",
            "Observable implications inherited from the reviewed QC design:",
            implications,
            "",
            "Rival explanations inherited from the reviewed QC design:",
            rivals,
            "",
            "Selection disclosure: " + contract.selection_disclosure,
            (
                "Treat P5 as a candidate process explanation, not as evidence. Preserve "
                "the burden/risk -> deliberative weighing -> disclosure-strategy sequence, "
                "compare it with whole-story rivals, and do not treat source availability "
                "or case selection as confirmation."
            ),
        ]
    ).strip()
    return TheoryInputReceipt(
        input_contract_sha256=sha256(raw_bytes).hexdigest(),
        producer_revision=contract.producer.revision,
        neutral_theory_id="open-science-theory",
        neutral_theory_version=proposition.version_id,
        neutral_theory_sha256=contract.proposition_sha256,
        research_question=contract.research_question,
        proposition_ids=[proposition.id],
        compiled_material_sha256=sha256(material.encode()).hexdigest(),
        compiled_material=material,
    )


def load_qc_theory_input(path: str | Path) -> TheoryInputReceipt:
    """Load and compile one explicitly supported QC theory-input fixture."""

    source = Path(path)
    raw_bytes = source.read_bytes()
    payload = json.loads(raw_bytes)
    schema_version = payload.get("schema_version")
    if schema_version == "qc-neutral-theory-input/1":
        contract = QCTheoryInput.model_validate(payload)
        return compile_qc_theory_input(contract, raw_bytes)
    if schema_version == "qc-p5-process-tracing-input/1":
        p5_contract = QCP5TheoryInput.model_validate(payload)
        return compile_qc_p5_theory_input(p5_contract, raw_bytes)
    raise ValueError(f"unsupported QC theory-input schema: {schema_version!r}")


def load_frozen_hypothesis_input(
    path: str | Path,
    *,
    theory_receipt: TheoryInputReceipt,
) -> FrozenHypothesisReceipt:
    """Load one exact hypothesis space and bind it to its theory-input receipt."""

    source = Path(path)
    raw_bytes = source.read_bytes()
    payload = json.loads(raw_bytes)
    schema_version = payload.get("schema_version")
    if schema_version == "pt-frozen-hypothesis-input/1":
        contract: FrozenHypothesisInput | IndependentFrozenHypothesisInput = (
            FrozenHypothesisInput.model_validate(payload)
        )
    elif schema_version == "pt-frozen-hypothesis-input/2":
        contract = IndependentFrozenHypothesisInput.model_validate(payload)
        expected_receipt_sha256 = sha256(
            _canonical_json(theory_receipt).encode()
        ).hexdigest()
        if contract.theory_input_receipt_sha256 != expected_receipt_sha256:
            raise ValueError("frozen hypotheses target a different theory-input receipt")
    else:
        raise ValueError(f"unsupported frozen-hypothesis schema: {schema_version!r}")
    if contract.theory_input_contract_sha256 != theory_receipt.input_contract_sha256:
        raise ValueError("frozen hypotheses target a different theory-input contract")
    if contract.compiled_material_sha256 != theory_receipt.compiled_material_sha256:
        raise ValueError("frozen hypotheses target different compiled theory material")
    if contract.hypothesis_space.research_question != theory_receipt.research_question:
        raise ValueError("frozen hypotheses target a different research question")
    return FrozenHypothesisReceipt(
        frozen_contract_sha256=sha256(raw_bytes).hexdigest(),
        theory_input_contract_sha256=contract.theory_input_contract_sha256,
        compiled_material_sha256=contract.compiled_material_sha256,
        source_trace_id=contract.source_trace_id,
        source_model=contract.source_model,
        theory_evidence_relationship=contract.theory_evidence_relationship,
        research_question=contract.hypothesis_space.research_question,
        hypothesis_ids=[item.id for item in contract.hypothesis_space.hypotheses],
        canonical_hypothesis_space_sha256=(
            contract.canonical_hypothesis_space_sha256
        ),
        hypothesis_space=contract.hypothesis_space,
    )
