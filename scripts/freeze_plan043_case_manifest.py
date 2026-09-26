#!/usr/bin/env python3
"""Reproduce and verify the repository-frozen Plan 043 case manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from pt.validity_benchmark import DEFAULT_SEED, generate_bundle, write_bundle


REPO_ROOT = Path(__file__).resolve().parents[1]
FROZEN_MANIFEST = REPO_ROOT / "docs/evaluations/plan043_known_dgp_manifest_v1.json"
PREREGISTRATION = REPO_ROOT / "docs/evaluations/plan043_likelihood_validity_preregistration.json"
AMENDMENT = REPO_ROOT / "docs/evaluations/plan043_likelihood_validity_v5_amendment.json"
PREREGISTRATION_COMMIT = "217a00107ed12ba6dd80c6eb3170dde7deae2c5b"
SUPERSEDED_MANIFEST_SHA256 = (
    "13d2917cff2a42a3cda08d71302ee08e894802daff09514025e49c973c233f03"
)


def expected_manifest() -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="plan043-freeze-") as directory:
        written = write_bundle(
            generate_bundle(seed=DEFAULT_SEED), Path(directory) / "generated"
        )
    preregistration = json.loads(PREREGISTRATION.read_text(encoding="utf-8"))
    amendment_bytes = AMENDMENT.read_bytes()
    return {
        **written["manifest"],
        "custody": {
            "preregistration_commit": PREREGISTRATION_COMMIT,
            "preregistration_schema_version": preregistration["schema_version"],
            "amendment_path": str(AMENDMENT.relative_to(REPO_ROOT)),
            "amendment_sha256": hashlib.sha256(amendment_bytes).hexdigest(),
            "public_latent_separation": True,
            "model_calls_before_freeze": 0,
            "supersedes_pre_exposure_manifest_sha256": SUPERSEDED_MANIFEST_SHA256,
            "supersession_reason": (
                "Independent sign-off rejected the exposed v4 run because actual "
                "repairs breached the 900-call cap and duplicate overcounting did "
                "not implement the preregistered support-shift estimand. The v4 "
                "readout has no decision authority."
            ),
        },
    }


def canonical_text(value: object) -> str:
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write the deterministic manifest; otherwise verify the committed file.",
    )
    args = parser.parse_args()
    expected = canonical_text(expected_manifest())
    if args.write:
        FROZEN_MANIFEST.write_text(expected, encoding="utf-8")
        print(f"Wrote frozen Plan 043 manifest: {FROZEN_MANIFEST}")
        return 0
    if not FROZEN_MANIFEST.exists() or FROZEN_MANIFEST.read_text(encoding="utf-8") != expected:
        raise ValueError("frozen Plan 043 case manifest is absent or has drifted")
    print("Plan 043 case manifest reproduces exactly; no model call was made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
