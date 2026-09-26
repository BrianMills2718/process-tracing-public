from __future__ import annotations

import pytest

from pt.revolution_source_development import SourceDevelopmentContractError
from pt.schemas_study import RevolutionCaseSourceManifest
from scripts.run_revolution_source_canary import _require_manifest_trace


def test_paid_execution_requires_the_prepared_trace_root() -> None:
    manifest = RevolutionCaseSourceManifest.model_construct(
        trace_id="plan044-france-hungary-source-cohort-v1"
    )

    _require_manifest_trace(manifest, "plan044-france-hungary-source-cohort-v1")

    with pytest.raises(
        SourceDevelopmentContractError,
        match="requested trace ID differs from the prepared source manifest",
    ):
        _require_manifest_trace(manifest, "plan041-revolution-source-canary-v1")
