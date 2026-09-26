from __future__ import annotations

from pathlib import Path

import pytest

from pt.revolution_full_case import FullCaseStudy
from pt.revolution_full_case_acquisition import (
    FullCaseAcquisitionContractError,
    build_full_case_acquisition_agenda,
    materialize_candidate_receipt,
)
from pt.revolution_full_case_projection import FullCaseComparativeProjection

from tests.revolution_corpus import (  # noqa: F401
    DATA_ROOT,
    REVOLUTION_STUDY_ROOT,
    requires_data_root,
)

# Reads pipeline output that is not committed to the repository. Skip when
# this machine has no research data; an incomplete corpus still fails loudly.



DATA_ROOT = Path.home() / "projects/data/process_tracing/revolution_study/v1"
CANARY_ROOT = DATA_ROOT / "full_case_canaries/plan044_romania_myanmar_v17/cases"
CASE_IDS = ("case_10ab0a304e6c740a3a19", "case_0dd48cb9920ee1627483")
pytestmark = [pytest.mark.plans(44), requires_data_root]


def _artifacts(case_id: str) -> tuple[FullCaseStudy, FullCaseComparativeProjection]:
    root = CANARY_ROOT / case_id
    return (
        FullCaseStudy.model_validate_json(
            (root / "full_case.json").read_text(encoding="utf-8")
        ),
        FullCaseComparativeProjection.model_validate_json(
            (root / "projection.json").read_text(encoding="utf-8")
        ),
    )


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_authentic_full_case_gaps_compile_without_provider(case_id: str) -> None:
    full_case, projection = _artifacts(case_id)
    agenda = build_full_case_acquisition_agenda(
        full_case=full_case, projection=projection
    )

    assert [item.target_id for item in agenda.plan.targets] == [
        item.target_id for item in full_case.proposal.next_evidence
    ]
    assert agenda.evidence_admission == "forbidden_without_review"
    assert all(item.priority_score == 100 for item in agenda.plan.targets)
    assert all(len(item.search_queries) == 2 for item in agenda.plan.targets)


def test_projection_lineage_drift_is_rejected() -> None:
    full_case, projection = _artifacts(CASE_IDS[0])
    changed = projection.model_copy(update={"full_case_semantic_sha256": "0" * 64})

    with pytest.raises(FullCaseAcquisitionContractError, match="semantic digest drift"):
        build_full_case_acquisition_agenda(full_case=full_case, projection=changed)


def test_retrieval_candidates_are_never_auto_admitted() -> None:
    full_case, projection = _artifacts(CASE_IDS[0])
    agenda = build_full_case_acquisition_agenda(
        full_case=full_case, projection=projection
    )
    target = agenda.plan.targets[0]
    receipt = materialize_candidate_receipt(
        agenda=agenda,
        retrieval_records=[
            {
                "target_id": target.target_id,
                "query": target.search_queries[0],
                "providers": ["searxng"],
                "hits": [
                    {
                        "provider": "searxng",
                        "rank": 1,
                        "title": "Candidate archive record",
                        "url": "https://example.test/archive",
                        "snippet": "Search-result text is not admitted evidence.",
                        "publisher": "Example archive",
                        "published_at": None,
                        "fetched": True,
                        "extracted": True,
                        "extracted_title": "Candidate archive record",
                        "text_char_count": 1200,
                        "error": None,
                    }
                ],
            }
        ],
    )

    assert receipt.lifecycle == "review_required"
    assert receipt.evidence_admission == "none"
    assert receipt.admitted_source_ids == []


def test_receipt_rejects_unknown_target() -> None:
    full_case, projection = _artifacts(CASE_IDS[1])
    agenda = build_full_case_acquisition_agenda(
        full_case=full_case, projection=projection
    )

    with pytest.raises(FullCaseAcquisitionContractError, match="unknown acquisition"):
        materialize_candidate_receipt(
            agenda=agenda,
            retrieval_records=[
                {
                    "target_id": "invented_gap",
                    "query": "invented query",
                    "providers": ["brave"],
                    "hits": [],
                    "query_error": (
                        "OpenWebRetrievalError: search returned no results"
                    ),
                }
            ],
        )
