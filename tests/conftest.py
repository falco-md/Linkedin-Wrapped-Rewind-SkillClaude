"""Shared fixtures. Every byte of test data here is synthetic."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "synthetic_export.xlsx"
GENERATOR = ROOT / "scripts" / "make_synthetic_export.py"

sys.path.insert(0, str(ROOT / "src"))


def _generate(destination: Path, lang: str = "en") -> Path:
    subprocess.run(
        [sys.executable, str(GENERATOR), str(destination), "--lang", lang],
        check=True,
        capture_output=True,
    )
    return destination


@pytest.fixture(scope="session")
def export_path() -> Path:
    """The committed English fixture, regenerated if it is missing."""
    if not FIXTURE.is_file():
        _generate(FIXTURE)
    return FIXTURE


@pytest.fixture(scope="session")
def export_path_pt(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The same data in a workbook with Portuguese sheet names."""
    return _generate(tmp_path_factory.mktemp("pt") / "AggregateAnalytics_pt.xlsx", lang="pt")


@pytest.fixture(scope="session")
def export(export_path: Path):
    from linkedin_wrapped.parse_export import parse_export

    return parse_export(export_path)


@pytest.fixture(scope="session")
def metrics(export):
    from linkedin_wrapped.metrics import compute_metrics

    return compute_metrics(export)
