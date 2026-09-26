#!/usr/bin/env python3
"""Append one frozen source cohort to an accepted RevolutionNCaseStudy."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from pt.revolution_ncase_study import (
    NCaseStudyContractError,
    RevolutionNCaseStudy,
    adopt_source_cohort,
    load_cohort_adoption_specification,
    write_ncase_study,
)


def _clean_revision() -> str:
    repo_root = Path(__file__).resolve().parents[1]
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise NCaseStudyContractError("cohort adoption checkout must be clean")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specification", type=Path, required=True)
    parser.add_argument("--base-study", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base_path = args.base_study.expanduser().resolve()
    study = RevolutionNCaseStudy.model_validate_json(base_path.read_text(encoding="utf-8"))
    adopted = adopt_source_cohort(
        study=study,
        study_file_sha256=hashlib.sha256(base_path.read_bytes()).hexdigest(),
        specification=load_cohort_adoption_specification(args.specification),
        compiler_revision=_clean_revision(),
    )
    output = args.output.expanduser().resolve()
    write_ncase_study(output, adopted)
    print(json.dumps(adopted.model_dump(mode="json"), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
