#!/usr/bin/env python3
"""Validate the frozen Plan 043 likelihood-validity preregistration."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTRACT = ROOT / "docs/evaluations/plan043_likelihood_validity_preregistration.json"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class Split(StrictModel):
    cases: int = Field(gt=0)
    use: str = Field(min_length=1)


class CaseSplits(StrictModel):
    development: Split
    calibration: Split
    held_out: Split


class Family(StrictModel):
    id: str = Field(min_length=1)
    cases: int = Field(gt=0)


class CaseSet(StrictModel):
    splits: CaseSplits
    held_out_families: list[Family] = Field(min_length=6)
    leakage_controls: list[str] = Field(min_length=5)

    @model_validator(mode="after")
    def family_total_matches_held_out(self) -> "CaseSet":
        if sum(item.cases for item in self.held_out_families) != self.splits.held_out.cases:
            raise ValueError("held-out family counts must equal the held-out split")
        if len({item.id for item in self.held_out_families}) != len(self.held_out_families):
            raise ValueError("held-out family IDs must be unique")
        return self


class PassRule(StrictModel):
    operator: Literal["<=", ">=", "between"]
    value: float | None = None
    min: float | None = None
    max: float | None = None

    @model_validator(mode="after")
    def operands_match_operator(self) -> "PassRule":
        if self.operator == "between":
            if self.min is None or self.max is None or self.min >= self.max:
                raise ValueError("between rules require ordered min and max")
        elif self.value is None:
            raise ValueError(f"{self.operator} rules require value")
        return self


class Metric(StrictModel):
    id: str = Field(min_length=1)
    construct_name: str = Field(alias="construct", min_length=1)
    aggregation: str = Field(min_length=1)
    pass_: PassRule = Field(alias="pass")
    critical: bool


class Execution(StrictModel):
    balanced_repetitions: int = Field(ge=3)
    full_repetition_cases: int = Field(gt=0)
    max_logical_model_calls: int = Field(gt=0)
    max_settled_cost_usd: float = Field(gt=0)
    max_wall_clock_hours: float = Field(gt=0)
    build_adequacy_preflight: list[str] = Field(min_length=6)
    invalid_run_conditions: list[str] = Field(min_length=6)
    missing_data_rule: str = Field(min_length=1)
    stopping_rule: str = Field(min_length=1)


class HistoricalStratum(StrictModel):
    status: Literal["design_frozen_case_manifest_required_before_execution"]
    minimum_cases: int = Field(ge=12)
    minimum_blinded_reviewers_per_case: int = Field(ge=3)
    sampling_dimensions: list[str] = Field(min_length=5)
    required_amendment: str = Field(min_length=1)


class Signoff(StrictModel):
    required_skill: Literal["eval-decision-signoff"]
    required_before: str = Field(min_length=1)
    signoff_must_reexecute: list[str] = Field(min_length=4)


class Preregistration(StrictModel):
    schema_version: Literal["plan043-likelihood-validity-preregistration-v1"]
    status: Literal["frozen_before_execution"]
    frozen_on: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    decision: dict[str, Any]
    system_under_test: dict[str, Any]
    baselines: list[dict[str, Any]] = Field(min_length=3)
    case_set: CaseSet
    execution: Execution
    metrics: list[Metric] = Field(min_length=14)
    controls: dict[str, Any]
    decision_rules: dict[str, str]
    historical_stratum: HistoricalStratum
    artifact_layout: dict[str, Any]
    signoff: Signoff

    @model_validator(mode="after")
    def enforce_binding_gate(self) -> "Preregistration":
        metric_ids = [metric.id for metric in self.metrics]
        if len(metric_ids) != len(set(metric_ids)):
            raise ValueError("metric IDs must be unique")
        if not all(metric.critical for metric in self.metrics):
            raise ValueError("v1 decision metrics must all remain critical")
        required = {
            "median_absolute_log_ratio_error", "extremity_bias",
            "held_out_top_rank_accuracy", "narrative_increment",
            "normalized_brier_improvement", "dependence_detection_f1_increment",
            "duplicate_overcounting_ratio", "label_permutation_equivariance",
            "entity_anonymization_stability", "partition_parent_rank_stability",
            "context_reversal_accuracy", "low_observability_false_disconfirmation",
            "rerun_top_rank_agreement", "rerun_jensen_shannon_divergence",
        }
        if set(metric_ids) != required:
            raise ValueError("the v1 metric set may not drift")
        thresholds = {metric.id: metric.pass_ for metric in self.metrics}
        if not math.isclose(thresholds["median_absolute_log_ratio_error"].value or -1, math.log(2)):
            raise ValueError("magnitude gate must remain factor-of-two log error")
        if thresholds["held_out_top_rank_accuracy"].value != 0.8:
            raise ValueError("top-rank gate must remain 0.80")
        if thresholds["narrative_increment"].value != 0.05:
            raise ValueError("narrative increment must remain 0.05")
        if "stop_default_numerical_support" not in self.decision_rules:
            raise ValueError("a binding numerical stop rule is required")
        return self


def load_contract(path: Path = DEFAULT_CONTRACT) -> Preregistration:
    return Preregistration.model_validate_json(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_CONTRACT)
    args = parser.parse_args()
    contract = load_contract(args.path)
    print(
        "Plan 043 preregistration valid: "
        f"{contract.case_set.splits.held_out.cases} held-out cases, "
        f"{len(contract.metrics)} binding metrics, "
        f"${contract.execution.max_settled_cost_usd:.2f} maximum settled cost."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
