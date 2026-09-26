"""Fast process-tracing CLI smoke tests."""

from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_cli_exposes_full_pipeline_controls() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pt", "--help"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "--source-packet" in result.stdout
    assert "--inference-design" in result.stdout
    assert "--prediction-audit-model" in result.stdout
    assert "--mechanism-audit-model" in result.stdout
