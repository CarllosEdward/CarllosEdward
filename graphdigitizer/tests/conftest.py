from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TESTDATA = ROOT / "testdata"
sys.path.insert(0, str(ROOT))


def _ensure_synthetic_figure():
    png = TESTDATA / "fig_14_1_3_synthetic.png"
    if not png.exists():
        subprocess.run([sys.executable, str(ROOT / "tools" / "make_synthetic_figure.py")], check=True)
    return png


@pytest.fixture(scope="session")
def synthetic_figure_path() -> Path:
    return _ensure_synthetic_figure()


@pytest.fixture(scope="session")
def calibration_truth() -> dict:
    _ensure_synthetic_figure()
    return json.loads((TESTDATA / "fig_14_1_3_synthetic.calibration_truth.json").read_text())


@pytest.fixture(scope="session")
def curves_truth() -> dict:
    _ensure_synthetic_figure()
    return json.loads((TESTDATA / "fig_14_1_3_synthetic.curves_truth.json").read_text())
