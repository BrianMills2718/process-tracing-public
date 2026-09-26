from __future__ import annotations

from copy import deepcopy

from pt.revolution_full_case import _canonicalize_full_case_proposal_hash_payload


def test_full_case_hash_compat_strips_only_added_default_review_fields() -> None:
    legacy = {
        "question_answers": [{"finding_id": "q1"}],
        "rival_appraisals": [{"finding_id": "r1"}],
        "relationship_appraisals": [{"relationship_id": "rel1"}],
        "stages": [{"stage_id": "s1"}],
    }
    expanded = deepcopy(legacy)
    expanded["question_answers"][0]["change_condition"] = None
    expanded["rival_appraisals"][0]["change_condition"] = None
    expanded["relationship_appraisals"][0].update(
        change_condition=None,
        evidence_anchor_ids=[],
        review_status="unresolved",
        source_limit=None,
    )
    expanded["stages"][0]["change_condition"] = None

    assert _canonicalize_full_case_proposal_hash_payload(expanded) == legacy


def test_full_case_hash_compat_keeps_nondefault_review_meaning() -> None:
    payload = {
        "question_answers": [{"finding_id": "q1", "change_condition": "new record"}],
        "rival_appraisals": [{"finding_id": "r1", "change_condition": None}],
        "relationship_appraisals": [
            {
                "relationship_id": "rel1",
                "review_status": "observed",
                "evidence_anchor_ids": ["anchor_1"],
                "source_limit": "single-source",
                "change_condition": None,
            }
        ],
        "stages": [{"stage_id": "s1", "change_condition": None}],
    }

    canonical = _canonicalize_full_case_proposal_hash_payload(payload)

    assert canonical["question_answers"][0]["change_condition"] == "new record"
    relationship = canonical["relationship_appraisals"][0]
    assert relationship["review_status"] == "observed"
    assert relationship["evidence_anchor_ids"] == ["anchor_1"]
    assert relationship["source_limit"] == "single-source"
