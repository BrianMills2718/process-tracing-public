"""Pure math: coherent multi-hypothesis Bayesian updating via log-space softmax.

The testing pass elicits, per evidence item, a *likelihood vector* across all
hypotheses (relative likelihoods on a shared scale). For each item we derive a
per-hypothesis likelihood ratio against the vector's geometric mean:

    LR_{m,i} = relative_likelihood_{m,i} / geomean_j(relative_likelihood_{m,j})

The headline update preserves the uncapped centered likelihood vector and
relevance-discounts it continuously on the log scale. Historical 20:1 and
source-type-specific 5:1 caps are retained only as named sensitivity scenarios.
Because every LR for an item is derived from one vector, the pairwise ratios are
coherent by construction (reciprocity/transitivity hold).

The posterior is the joint multinomial update, computed in log space and
softmax-normalized so it is **order-invariant** (no per-step clamping):

    log w_i = log(prior_i) + Σ_m log(LR_{m,i});   posterior_i = softmax(log w)_i

No LLM here — deterministic and unit-tested (per the LLM-first exception).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from pt.inference_policy import (
    LEGACY_GENERAL_CAP_POLICY,
    LEGACY_FULL_POLICY,
    LEGACY_TYPE_CAP_POLICY,
    PRIMARY_POLICY,
)
from pt.schemas import (
    BayesianResult,
    DependenceLevelSummary,
    EvidenceLikelihood,
    EvidenceLikelihoodPolicyLineage,
    EvidenceUpdate,
    HypothesisPosterior,
    LikelihoodPolicyScenarioResult,
    LikelihoodPolicySensitivity,
    LikelihoodPolicySpec,
    ProcessTracingResult,
    PriorSensitivity,
    SensitivityEntry,
    TestingResult,
    TraceDependenceModel,
)

LR_CAP = 20.0  # legacy general-cap sensitivity scenario
INTERPRETIVE_LR_CAP = 5.0  # legacy source-type sensitivity scenario
RELEVANCE_GATE = 0.0  # compatibility alias: only exact zero is neutral
LEGACY_RELEVANCE_GATE = 0.4

RESIDUAL_ID = "H0_residual"  # explicit "none of the listed explanations" hypothesis

# Robustness thresholds
DECISIVE_LR_THRESHOLD = 1.6   # |log(LR)| > 1.6 means LR > 5.0 or < 0.2
WEAK_LR_THRESHOLD = 0.7       # |log(LR)| < 0.7 means LR between 0.5 and 2.0
DECISIVE_COUNT_FOR_ROBUST = 3  # Need at least this many decisive items

# Sensitivity
PERTURB_FACTOR = 0.5  # ±50% perturbation on log-LR
TOP_DRIVERS_COUNT = 5  # Number of most influential LRs to perturb


def hypothesis_ids_from_testing(testing: TestingResult) -> list[str]:
    """Union of hypothesis ids appearing in the likelihood vectors, first-seen order.

    Prefer passing the canonical hypothesis list to run_bayesian_update; this is a
    fallback when only the testing result is available.
    """
    seen: list[str] = []
    s: set[str] = set()
    for item in testing.evidence_likelihoods:
        for hl in item.hypothesis_likelihoods:
            if hl.hypothesis_id not in s:
                s.add(hl.hypothesis_id)
                seen.append(hl.hypothesis_id)
    return seen


def item_lrs(
    item: EvidenceLikelihood,
    hypothesis_ids: list[str],
    cap: float | None = None,
    *,
    apply_relevance: bool = True,
    relevance_floor: float = 0.0,
) -> dict[str, float]:
    """Per-hypothesis effective LR for one evidence item, derived from its vector.

    Each hypothesis's LR is its relative likelihood over the vector's geometric
    mean (so the LRs are centered, geomean 1). The headline path leaves the
    pairwise spread uncapped. A caller may supply a cap only for a named legacy
    sensitivity scenario. Relevance is an exponent on the centered LR, so exact
    zero is neutral and every positive value contributes continuously. A
    hypothesis absent from the vector contributes LR 1.0.
    """
    if not 0.0 <= relevance_floor <= 1.0:
        raise ValueError("relevance_floor must be between 0 and 1")
    if apply_relevance and item.relevance < relevance_floor:
        return {h: 1.0 for h in hypothesis_ids}
    half_log_cap = 0.5 * math.log(cap) if cap is not None else None
    by_id = {
        hl.hypothesis_id: max(hl.relative_likelihood, 1e-9)
        for hl in item.hypothesis_likelihoods
    }
    present = [by_id[h] for h in hypothesis_ids if h in by_id]
    if not present:
        return {h: 1.0 for h in hypothesis_ids}
    log_geo = sum(math.log(v) for v in present) / len(present)
    rel = item.relevance
    out: dict[str, float] = {}
    for h in hypothesis_ids:
        v = by_id.get(h)
        if v is None:
            out[h] = 1.0
            continue
        log_lr = math.log(v) - log_geo
        if half_log_cap is not None:
            log_lr = max(-half_log_cap, min(half_log_cap, log_lr))
        if apply_relevance:
            log_lr *= rel
        out[h] = math.exp(log_lr)
    return out


def lr_matrix(
    testing: TestingResult,
    hypothesis_ids: list[str],
    caps: dict[str, float] | None = None,
    *,
    default_cap: float | None = None,
    relevance_floor: float = 0.0,
) -> list[tuple[str, dict[str, float]]]:
    """Effective LRs for every (evidence item, hypothesis), in evidence order.

    ``caps`` and ``default_cap`` are used only for named legacy scenarios. The
    headline default is uncapped.
    """
    caps = caps or {}
    return [
        (
            item.evidence_id,
            item_lrs(
                item,
                hypothesis_ids,
                caps.get(item.evidence_id, default_cap),
                relevance_floor=relevance_floor,
            ),
        )
        for item in testing.evidence_likelihoods
    ]


def _pool_clusters(
    matrix: list[tuple[str, dict[str, float]]],
    clusters: list,
    hypothesis_ids: list[str],
) -> list[tuple[str, dict[str, float]]]:
    """Partially pool each dependence cluster into one effective observation.

    Conditionally-dependent evidence (same source/event/mechanism) carries
    overlapping information; treating its members as independent double-counts. Each
    cluster contributes an **effective count** of observations via the
    exchangeable-correlation design effect:

        k_eff = k / (1 + (k - 1) * dependence_strength)

    (dependence_strength=1 ⇒ k_eff=1, full collapse; =0 ⇒ k_eff=k, independence.)
    The cluster emits one row whose LR is the member geometric-mean raised to k_eff,
    so it contributes ``k_eff`` effective observations to the joint log-update.
    Items not in any cluster are unchanged; a cluster takes its first member's slot.

    Limitation: dependence_strength is a single scalar per cluster (same across
    hypotheses). Per-hypothesis redundancy (a cluster redundant under one hypothesis
    but informative under another) is a deferred refinement.
    """
    if not clusters:
        return matrix
    row_by_id = dict(matrix)
    member_to_cluster: dict[str, int] = {}
    for ci, c in enumerate(clusters):
        for eid in c.evidence_ids:
            member_to_cluster.setdefault(eid, ci)

    out: list[tuple[str, dict[str, float]]] = []
    emitted: set[int] = set()
    for eid, lrs in matrix:
        cidx = member_to_cluster.get(eid)
        if cidx is None:
            out.append((eid, lrs))
            continue
        if cidx in emitted:
            continue  # cluster already represented at its first member's position
        emitted.add(cidx)
        cluster = clusters[cidx]
        members = [m for m in cluster.evidence_ids if m in row_by_id]
        k = len(members)
        rho = getattr(cluster, "dependence_strength", 1.0)
        k_eff = effective_cluster_count(k, rho)
        combined = {
            h: math.exp(
                k_eff * (sum(math.log(max(row_by_id[m][h], 1e-300)) for m in members) / k)
            )
            for h in hypothesis_ids
        }
        out.append((members[0], combined))  # representative id = first member
    return out


@dataclass(frozen=True)
class _PooledUnit:
    evidence_ids: tuple[str, ...]
    lrs: dict[str, float]
    effective_count: float


def _pool_hierarchy(
    matrix: list[tuple[str, dict[str, float]]],
    model: TraceDependenceModel,
    hypothesis_ids: list[str],
    active_evidence_ids: set[str],
) -> tuple[
    list[tuple[str, dict[str, float]]],
    list[DependenceLevelSummary],
    dict[str, list[str]],
]:
    """Pool nested claim/event/source/author factors from narrow to broad."""

    units = [
        _PooledUnit(
            (evidence_id,),
            lrs,
            1.0 if evidence_id in active_evidence_ids else 0.0,
        )
        for evidence_id, lrs in matrix
    ]
    summaries: list[DependenceLevelSummary] = []
    for level in model.level_order:
        groups = [group for group in model.groups if group.level == level]
        input_count = sum(unit.effective_count for unit in units)
        group_by_evidence = {
            evidence_id: group
            for group in groups
            for evidence_id in group.evidence_ids
        }
        emitted: set[str] = set()
        next_units: list[_PooledUnit] = []
        for unit in units:
            matching = {
                group_by_evidence[evidence_id].group_id
                for evidence_id in unit.evidence_ids
                if evidence_id in group_by_evidence
            }
            if not matching:
                next_units.append(unit)
                continue
            if len(matching) != 1:
                raise ValueError(
                    f"pooled unit crosses {level} dependence groups: {sorted(matching)}"
                )
            group_id = next(iter(matching))
            if group_id in emitted:
                continue
            group = next(item for item in groups if item.group_id == group_id)
            group_ids = set(group.evidence_ids)
            selected = [
                candidate
                for candidate in units
                if set(candidate.evidence_ids).issubset(group_ids)
                and set(candidate.evidence_ids) & group_ids
            ]
            covered_ids = {
                evidence_id
                for candidate in selected
                for evidence_id in candidate.evidence_ids
            }
            if covered_ids != group_ids:
                raise ValueError(
                    f"dependence group {group.group_id} splits an existing pooled unit"
                )
            child_count = sum(candidate.effective_count for candidate in selected)
            effective_count = (
                effective_cluster_count(child_count, group.dependence_strength)
                if child_count >= 1.0
                else 0.0
            )
            evidence_ids = tuple(
                evidence_id
                for candidate in selected
                for evidence_id in candidate.evidence_ids
            )
            combined = {
                hypothesis_id: (
                    math.exp(
                        effective_count
                        * sum(
                            math.log(max(candidate.lrs[hypothesis_id], 1e-300))
                            for candidate in selected
                        )
                        / child_count
                    )
                    if child_count > 0.0
                    else 1.0
                )
                for hypothesis_id in hypothesis_ids
            }
            next_units.append(
                _PooledUnit(evidence_ids, combined, effective_count)
            )
            emitted.add(group_id)
        units = next_units
        output_count = sum(unit.effective_count for unit in units)
        if output_count > input_count + 1e-9:
            raise ValueError(
                f"{level} dependence pooling increased effective evidence "
                f"from {input_count} to {output_count}"
            )
        summaries.append(
            DependenceLevelSummary(
                level=level,
                input_effective_count=round(input_count, 6),
                output_effective_count=round(output_count, 6),
                group_count=len(groups),
            )
        )

    represented_units = [
        (
            unit,
            next(
                (
                    evidence_id
                    for evidence_id in unit.evidence_ids
                    if evidence_id in active_evidence_ids
                ),
                unit.evidence_ids[0],
            ),
        )
        for unit in units
    ]
    pooled_matrix = [
        (representative_id, unit.lrs)
        for unit, representative_id in represented_units
    ]
    members = {
        representative_id: list(unit.evidence_ids)
        for unit, representative_id in represented_units
    }
    return pooled_matrix, summaries, members


def effective_cluster_count(member_count: float, dependence_strength: float) -> float:
    """Return the design-effect-adjusted count for exchangeable dependence.

    This is a conservative scalar approximation for correlated log-likelihood
    contributions. It preserves the required endpoints while preventing a large,
    highly dependent cluster from retaining a linearly growing evidence count.
    """

    if not math.isfinite(member_count) or member_count < 1:
        raise ValueError("member_count must be at least 1")
    if not math.isfinite(dependence_strength) or not 0.0 <= dependence_strength <= 1.0:
        raise ValueError("dependence_strength must be finite and between 0 and 1")
    return member_count / (
        1.0 + (member_count - 1) * dependence_strength
    )


def _compute_robustness(individual_lrs: list[float]) -> str:
    """Classify a posterior as 'robust', 'fragile', or 'moderate' from its LR spread.

    Must be called with INDIVIDUAL (pre-pool) LRs — not cluster-pooled LRs.
    Cluster-pooled LRs are raised to k_eff power, which artificially inflates
    their |log(LR)| and biases robustness toward 'robust'.

    Robust: driven by a few decisive LRs (|log(LR)| > 1.6).
    Fragile: driven by many *informative-but-weak* LRs (0 < |log(LR)| < 0.7).
    Uninformative (LR≈1) items are excluded from the weak count.
    """
    if not individual_lrs:
        return "unknown"

    log_lrs = [abs(math.log(lr)) for lr in individual_lrs if lr > 0]
    if not log_lrs:
        return "unknown"

    n_decisive = sum(1 for ll in log_lrs if ll > DECISIVE_LR_THRESHOLD)
    n_weak = sum(1 for ll in log_lrs if 0.01 < ll < WEAK_LR_THRESHOLD)
    n_informative = sum(1 for ll in log_lrs if ll > 0.01)

    if n_informative == 0:
        return "unknown"

    decisive_impact = sum(ll for ll in log_lrs if ll > DECISIVE_LR_THRESHOLD)
    total_impact = sum(log_lrs)
    if total_impact < 0.01:
        return "unknown"

    decisive_fraction = decisive_impact / total_impact

    if n_decisive >= DECISIVE_COUNT_FOR_ROBUST and decisive_fraction > 0.5:
        return "robust"
    elif n_weak > n_decisive * 3 and decisive_fraction < 0.3:
        return "fragile"
    else:
        return "moderate"


def _top_drivers(updates: list[EvidenceUpdate], n: int = 3) -> list[str]:
    """Evidence IDs of the N most influential LR updates."""
    scored = [
        (abs(math.log(u.likelihood_ratio)) if u.likelihood_ratio > 0 else 0, u.evidence_id)
        for u in updates
        if u.likelihood_ratio > 0 and abs(math.log(u.likelihood_ratio)) > 0.01
    ]
    scored.sort(reverse=True)
    return [eid for _, eid in scored[:n]]


def _joint_posteriors(
    per_hyp_lrs: dict[str, list[float]],
    hypothesis_ids: list[str],
    prior_by_id: dict[str, float],
) -> dict[str, float]:
    """Coherent joint posterior via log-space softmax (order-invariant).

    log w_i = log(prior_i) + Σ_m log(LR_{m,i}); posterior_i = softmax(log w)_i.
    No per-step clamping, so the result depends only on the *set* of evidence, not
    its order — this is the actual multinomial update over the hypothesis set.
    """
    log_w = {
        h: math.log(max(prior_by_id[h], 1e-300))
        + sum(math.log(max(lr, 1e-300)) for lr in per_hyp_lrs[h])
        for h in hypothesis_ids
    }
    m = max(log_w.values())
    exps = {h: math.exp(log_w[h] - m) for h in hypothesis_ids}
    z = sum(exps.values())
    return {h: exps[h] / z for h in hypothesis_ids}


def run_bayesian_update(
    testing: TestingResult,
    hypothesis_ids: list[str] | None = None,
    priors: dict[str, float] | None = None,
    include_residual: bool = False,
    caps: dict[str, float] | None = None,
    default_cap: float | None = None,
    policy: LikelihoodPolicySpec | None = None,
    relevance_floor: float | None = None,
) -> BayesianResult:
    """Compute posteriors via a coherent joint multinomial update.

    Args:
        testing: per-evidence likelihood vectors.
        hypothesis_ids: the canonical hypothesis universe (so hypotheses with no
            discriminating evidence still receive a posterior = their prior).
            Falls back to the union found in the vectors.
        priors: optional researcher prior per the *listed* hypotheses (need not be
            normalized); defaults to uniform.
        include_residual: if True, add an explicit residual hypothesis
            (``RESIDUAL_ID``) to make the partition exhaustive. It carries reserve
            prior mass and a flat (uninformative) likelihood — it competes on prior
            alone, so a leading listed hypothesis must beat "an unspecified
            alternative". The system is never forced to crown a listed story.
    """
    if hypothesis_ids is None:
        hypothesis_ids = hypothesis_ids_from_testing(testing)
    listed_ids = list(hypothesis_ids)
    n = len(listed_ids)
    if n == 0:
        return BayesianResult(posteriors=[], ranking=[])

    if priors:
        # Fail loud: priors must cover exactly the LISTED hypotheses with positive,
        # finite weights — no silent zero-filling of omitted/unknown hypotheses.
        known = set(listed_ids)
        unknown = set(priors) - known
        missing = known - set(priors)
        if unknown:
            raise ValueError(f"priors reference unknown hypotheses: {sorted(unknown)}")
        if missing:
            raise ValueError(f"priors missing weights for hypotheses: {sorted(missing)}")
        for h, w in priors.items():
            if not math.isfinite(w) or w <= 0:
                raise ValueError(f"prior for '{h}' must be a positive finite weight, got {w}")
        weights = {h: float(priors[h]) for h in listed_ids}
    else:
        weights = {h: 1.0 for h in listed_ids}

    hypothesis_ids = listed_ids
    if include_residual:
        # Reserve a "typical hypothesis" worth of prior mass for the residual.
        weights[RESIDUAL_ID] = sum(weights.values()) / n
        hypothesis_ids = listed_ids + [RESIDUAL_ID]

    total_prior = sum(weights.values())
    prior_by_id = {h: weights[h] / total_prior for h in hypothesis_ids}

    # Partially pool dependence clusters so correlated evidence isn't double-counted.
    # Keep the individual (pre-pool) matrix for robustness classification — pooled LRs
    # are artificially large (raised to k_eff power), which biases robustness toward "robust".
    policy = (policy or PRIMARY_POLICY).model_copy(deep=True)
    applied_relevance_floor = (
        policy.relevance_floor if relevance_floor is None else relevance_floor
    )
    individual_matrix = lr_matrix(
        testing,
        hypothesis_ids,
        caps,
        default_cap=default_cap,
        relevance_floor=applied_relevance_floor,
    )
    effective_by_id = dict(individual_matrix)
    likelihood_lineage = []
    caps = caps or {}
    for item in testing.evidence_likelihoods:
        applied_cap = caps.get(item.evidence_id, default_cap)
        raw_relative = {
            cell.hypothesis_id: cell.relative_likelihood
            for cell in item.hypothesis_likelihoods
        }
        likelihood_lineage.append(
            EvidenceLikelihoodPolicyLineage(
                evidence_id=item.evidence_id,
                raw_relative_likelihoods=raw_relative,
                centered_raw_likelihood_ratios=item_lrs(
                    item,
                    hypothesis_ids,
                    apply_relevance=False,
                ),
                relevance=item.relevance,
                effective_likelihood_ratios=effective_by_id[item.evidence_id],
                applied_pairwise_cap=applied_cap,
                transformations=(
                    ["geometric_mean_centering"]
                    + ([f"pairwise_cap_{applied_cap:g}_to_1"] if applied_cap else [])
                    + (
                        [f"hard_relevance_floor_{applied_relevance_floor:g}"]
                        if applied_relevance_floor > 0.0
                        else []
                    )
                    + ["continuous_log_relevance_discount"]
                ),
            )
        )
    dependence_summary: list[DependenceLevelSummary] = []
    pooled_members: dict[str, list[str]] = {}
    if testing.dependence_model is not None:
        matrix, dependence_summary, pooled_members = _pool_hierarchy(
            individual_matrix,
            testing.dependence_model,
            hypothesis_ids,
            {
                item.evidence_id
                for item in testing.evidence_likelihoods
                if item.relevance >= applied_relevance_floor
                and item.relevance > 0.0
            },
        )
    else:
        matrix = _pool_clusters(
            individual_matrix,
            testing.dependence_clusters,
            hypothesis_ids,
        )
    prediction_ids_by_evidence = {
        item.evidence_id: sorted(
            {
                link.prediction_id
                for link in item.prediction_links
                if link.directness == "direct"
            }
        )
        for item in testing.evidence_likelihoods
    }
    for cluster in testing.dependence_clusters:
        members = [
            evidence_id
            for evidence_id in cluster.evidence_ids
            if evidence_id in prediction_ids_by_evidence
        ]
        if members:
            prediction_ids_by_evidence[members[0]] = sorted(
                {
                    prediction_id
                    for evidence_id in members
                    for prediction_id in prediction_ids_by_evidence[evidence_id]
                }
            )
    for representative_id, members in pooled_members.items():
        prediction_ids_by_evidence[representative_id] = sorted(
            {
                prediction_id
                for evidence_id in members
                for prediction_id in prediction_ids_by_evidence[evidence_id]
            }
        )

    # Per-hypothesis individual LRs for robustness (extracted once, before pooling).
    individual_lrs_by_hyp: dict[str, list[float]] = {
        h: [lrs[h] for _, lrs in individual_matrix] for h in hypothesis_ids
    }

    # Joint update: accumulate log weights and softmax-normalize after every item.
    # The trail records the *joint* (normalized) posterior of each hypothesis after
    # each evidence item, so it is order-invariant and the columns sum to 1.
    log_w = {h: math.log(max(prior_by_id[h], 1e-300)) for h in hypothesis_ids}

    def _softmax(weights: dict[str, float]) -> dict[str, float]:
        m = max(weights.values())
        exps = {h: math.exp(weights[h] - m) for h in hypothesis_ids}
        z = sum(exps.values())
        return {h: exps[h] / z for h in hypothesis_ids}

    prev_post = _softmax(log_w)  # = normalized prior
    trails: dict[str, list[EvidenceUpdate]] = {h: [] for h in hypothesis_ids}
    for evidence_id, lrs in matrix:
        for h in hypothesis_ids:
            log_w[h] += math.log(max(lrs[h], 1e-300))
        cur_post = _softmax(log_w)
        for h in hypothesis_ids:
            prediction_ids = prediction_ids_by_evidence.get(evidence_id, [])
            trails[h].append(EvidenceUpdate(
                evidence_id=evidence_id,
                prediction_id=(prediction_ids[0] if len(prediction_ids) == 1 else None),
                prediction_ids=prediction_ids,
                likelihood_ratio=round(lrs[h], 4),
                prior=round(prev_post[h], 6),
                posterior=round(cur_post[h], 6),
            ))
        prev_post = cur_post

    final_post = _softmax(log_w)
    posteriors = [
        HypothesisPosterior(
            hypothesis_id=h,
            prior=round(prior_by_id[h], 6),
            updates=trails[h],
            final_posterior=round(final_post[h], 6),
            robustness=_compute_robustness(individual_lrs_by_hyp[h]),
            top_drivers=_top_drivers(trails[h]),
        )
        for h in hypothesis_ids
    ]

    ranking = sorted(posteriors, key=lambda p: p.final_posterior, reverse=True)
    ranking_ids = [p.hypothesis_id for p in ranking]

    sensitivity = _run_sensitivity(matrix, hypothesis_ids, posteriors, prior_by_id)
    has_unique_leader = bool(ranking) and sum(
        math.isclose(
            item.final_posterior,
            ranking[0].final_posterior,
            rel_tol=1e-9,
            abs_tol=1e-9,
        )
        for item in ranking
    ) == 1
    prior_sens = (
        _prior_sensitivity(matrix, hypothesis_ids, prior_by_id, ranking_ids[0])
        if has_unique_leader
        else None
    )

    return BayesianResult(
        posteriors=posteriors,
        ranking=ranking_ids,
        sensitivity=sensitivity,
        prior_sensitivity=prior_sens,
        dependence_summary=dependence_summary,
        likelihood_policy=policy,
        likelihood_lineage=likelihood_lineage,
    )


def run_bayesian_policy_analysis(
    testing: TestingResult,
    hypothesis_ids: list[str] | None = None,
    priors: dict[str, float] | None = None,
    include_residual: bool = False,
    evidence_types: dict[str, str] | None = None,
) -> BayesianResult:
    """Run the headline update plus named legacy cap sensitivity scenarios."""

    primary = run_bayesian_update(
        testing,
        hypothesis_ids,
        priors,
        include_residual,
        policy=PRIMARY_POLICY,
    )
    canonical_ids = [
        item.hypothesis_id
        for item in primary.posteriors
        if item.hypothesis_id != RESIDUAL_ID
    ]
    scenario_inputs = [
        (LEGACY_GENERAL_CAP_POLICY, {}, LR_CAP, 0.0),
        (
            LEGACY_TYPE_CAP_POLICY,
            {
                evidence_id: INTERPRETIVE_LR_CAP
                for evidence_id, evidence_type in (evidence_types or {}).items()
                if evidence_type == "interpretive"
            },
            LR_CAP,
            0.0,
        ),
        (
            LEGACY_FULL_POLICY,
            {
                evidence_id: INTERPRETIVE_LR_CAP
                for evidence_id, evidence_type in (evidence_types or {}).items()
                if evidence_type == "interpretive"
            },
            LR_CAP,
            LEGACY_RELEVANCE_GATE,
        ),
    ]
    primary_support = {
        item.hypothesis_id: item.final_posterior for item in primary.posteriors
    }
    scenarios: list[LikelihoodPolicyScenarioResult] = []
    from pt.comparative_conclusion import comparative_conclusion

    for policy_spec, scenario_caps, default_cap, relevance_floor in scenario_inputs:
        result = run_bayesian_update(
            testing,
            canonical_ids,
            priors,
            include_residual,
            caps=scenario_caps,
            default_cap=default_cap,
            policy=policy_spec,
            relevance_floor=relevance_floor,
        )
        support = {
            item.hypothesis_id: item.final_posterior for item in result.posteriors
        }
        max_shift = max(
            (
                abs(support[hypothesis_id] - primary_support[hypothesis_id])
                for hypothesis_id in primary_support
            ),
            default=0.0,
        )
        conclusion = comparative_conclusion(result)
        scenarios.append(
            LikelihoodPolicyScenarioResult(
                policy_id=policy_spec.policy_id,
                label=policy_spec.label,
                ranking=result.ranking,
                comparative_support=support,
                top_hypothesis_id=(
                    conclusion.leading_hypothesis_ids[0]
                    if conclusion.status == "unique_leader"
                    else None
                ),
                rank_changed_from_primary=result.ranking != primary.ranking,
                max_absolute_support_shift=round(max_shift, 6),
                narrative_reassessment_required=(max_shift > 1e-12),
            )
        )
    primary.policy_sensitivity = LikelihoodPolicySensitivity(
        primary_policy_id=PRIMARY_POLICY.policy_id,
        scenarios=scenarios,
        any_rank_change=any(item.rank_changed_from_primary for item in scenarios),
        max_absolute_support_shift=max(
            (item.max_absolute_support_shift for item in scenarios),
            default=0.0,
        ),
    )
    return primary


def replay_bayesian_policy_analysis(result: ProcessTracingResult) -> BayesianResult:
    """Project a legacy result through the current deterministic policy without mutation."""

    if (
        result.bayesian.likelihood_policy is not None
        and result.bayesian.likelihood_policy.policy_id == PRIMARY_POLICY.policy_id
        and result.bayesian.policy_sensitivity is not None
    ):
        return result.bayesian
    listed_ids = [hypothesis.id for hypothesis in result.hypothesis_space.hypotheses]
    include_residual = any(
        item.hypothesis_id == RESIDUAL_ID for item in result.bayesian.posteriors
    )
    priors = (
        result.prior_specification.weights
        if result.prior_specification is not None
        else None
    )
    return run_bayesian_policy_analysis(
        result.testing,
        listed_ids,
        priors,
        include_residual,
        evidence_types={
            evidence.id: evidence.evidence_type
            for evidence in result.extraction.evidence
        },
    )


def _normalized_posteriors(
    matrix: list[tuple[str, dict[str, float]]],
    hypothesis_ids: list[str],
    prior_by_id: dict[str, float],
) -> dict[str, float]:
    """Final joint posteriors for a given prior (no update trail)."""
    per_hyp = {h: [lrs[h] for _, lrs in matrix] for h in hypothesis_ids}
    return _joint_posteriors(per_hyp, hypothesis_ids, prior_by_id)


def _prior_sensitivity(
    matrix: list[tuple[str, dict[str, float]]],
    hypothesis_ids: list[str],
    prior_by_id: dict[str, float],
    baseline_top: str,
    factor: float = 2.0,
) -> PriorSensitivity:
    """Is the top-ranked hypothesis robust to up/down-weighting each prior by `factor`?"""
    stable = True
    for h in hypothesis_ids:
        for f in (factor, 1.0 / factor):
            pert = dict(prior_by_id)
            pert[h] = pert[h] * f
            tot = sum(pert.values())
            if tot <= 0:
                continue
            pert = {k: v / tot for k, v in pert.items()}
            post = _normalized_posteriors(matrix, hypothesis_ids, pert)
            if max(post, key=lambda k: post[k]) != baseline_top:
                stable = False
    return PriorSensitivity(
        top_hypothesis_id=baseline_top,
        stable_under_prior_perturbation=stable,
        perturbation_factor=factor,
    )


def _run_sensitivity(
    matrix: list[tuple[str, dict[str, float]]],
    hypothesis_ids: list[str],
    posteriors: list[HypothesisPosterior],
    prior_by_id: dict[str, float],
) -> list[SensitivityEntry]:
    """Perturb each hypothesis's most influential LRs ±50% on log-scale and measure
    posterior stability and rank stability under perturbation."""
    n_hyp = len(hypothesis_ids)
    if n_hyp == 0:
        return []

    # all_lrs[h_idx] = list of this hypothesis's LRs across evidence items
    all_lrs: dict[str, list[float]] = {h: [lrs[h] for _, lrs in matrix] for h in hypothesis_ids}

    # per-hypothesis top driver evidence indices (by |log LR|)
    per_hyp_top: dict[str, set[int]] = {}
    for h in hypothesis_ids:
        scored = [
            (abs(math.log(lr)) if lr > 0 else 0.0, e_idx)
            for e_idx, lr in enumerate(all_lrs[h])
        ]
        scored.sort(reverse=True)
        per_hyp_top[h] = {e_idx for mag, e_idx in scored[:TOP_DRIVERS_COUNT] if mag > 0.01}

    baseline_ranking = [p.hypothesis_id for p in sorted(
        posteriors, key=lambda p: p.final_posterior, reverse=True
    )]

    entries: list[SensitivityEntry] = []
    for target in posteriors:
        target_id = target.hypothesis_id
        # perturb target's own top drivers plus every rival's top drivers
        perturb: set[tuple[str, int]] = {(target_id, e) for e in per_hyp_top[target_id]}
        for h in hypothesis_ids:
            if h != target_id:
                for e in per_hyp_top[h]:
                    perturb.add((h, e))

        best_raw: dict[str, list[float]] = {}
        worst_raw: dict[str, list[float]] = {}
        for h in hypothesis_ids:
            best_lrs: list[float] = []
            worst_lrs: list[float] = []
            for e_idx, lr in enumerate(all_lrs[h]):
                log_lr = math.log(lr) if lr > 0 else 0.0
                if (h, e_idx) in perturb and abs(log_lr) > 0.01:
                    favorable = (h == target_id and log_lr >= 0) or (
                        h != target_id and log_lr < 0
                    )
                    if favorable:
                        best_lrs.append(math.exp(log_lr * (1 + PERTURB_FACTOR)))
                        worst_lrs.append(math.exp(log_lr * (1 - PERTURB_FACTOR)))
                    else:
                        best_lrs.append(math.exp(log_lr * (1 - PERTURB_FACTOR)))
                        worst_lrs.append(math.exp(log_lr * (1 + PERTURB_FACTOR)))
                else:
                    best_lrs.append(lr)
                    worst_lrs.append(lr)
            best_raw[h] = best_lrs
            worst_raw[h] = worst_lrs

        best_norm = _joint_posteriors(best_raw, hypothesis_ids, prior_by_id)
        worst_norm = _joint_posteriors(worst_raw, hypothesis_ids, prior_by_id)

        best_rank = sorted(best_norm, key=lambda k: best_norm[k], reverse=True)
        worst_rank = sorted(worst_norm, key=lambda k: worst_norm[k], reverse=True)
        baseline_pos = baseline_ranking.index(target_id)

        entries.append(SensitivityEntry(
            hypothesis_id=target_id,
            baseline_posterior=target.final_posterior,
            posterior_low=round(worst_norm.get(target_id, target.final_posterior), 6),
            posterior_high=round(best_norm.get(target_id, target.final_posterior), 6),
            rank_stable=(
                best_rank.index(target_id) == baseline_pos
                and worst_rank.index(target_id) == baseline_pos
            ),
        ))

    return entries
