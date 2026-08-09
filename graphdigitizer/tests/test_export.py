from __future__ import annotations

import importlib.util
import json
import sys

import numpy as np
import pandas as pd

from graphdigitizer.calibration import Calibration, image_sha256
from graphdigitizer.export import (
    export_curva_gerada,
    export_fit_json,
    export_points_csv,
    export_relatorio_png,
)
from graphdigitizer.extraction import Seed, extract_curves_seed
from graphdigitizer.fitting import fit_curve
from graphdigitizer.physics import flash_fraction


def _prepare(synthetic_figure_path, calibration_truth, model="poly3"):
    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(calibration_truth["x_axis"]["px_u"]),
        x_values=tuple(calibration_truth["x_axis"]["values"]),
        y_px=tuple(calibration_truth["y_axis"]["px_v"]),
        y_values=tuple(calibration_truth["y_axis"]["values"]),
    )
    seeds = [Seed(name=k, u=v[0], v=v[1]) for k, v in calibration_truth["seed_px"].items()]
    df = extract_curves_seed(str(synthetic_figure_path), seeds, orientation="x_of_y", calibration=cal)
    fits, curves_xy = {}, {}
    for name, g in df.groupby("curva"):
        best, _ = fit_curve(g["y"].to_numpy(), g["x"].to_numpy(), model=model)
        fits[name] = best
        curves_xy[name] = (g["y"].to_numpy(), g["x"].to_numpy())
    return cal, df, fits, curves_xy


def test_export_points_csv_roundtrip(tmp_path, synthetic_figure_path, calibration_truth):
    _, df, _, _ = _prepare(synthetic_figure_path, calibration_truth)
    out = tmp_path / "pontos_digitalizados.csv"
    export_points_csv(df, out)
    back = pd.read_csv(out)
    assert list(back.columns) == ["curva", "x", "y", "x_px", "y_px"]
    assert len(back) == len(df)


def test_export_fit_json_has_hash_and_metrics(tmp_path, synthetic_figure_path, calibration_truth):
    _, _, fits, _ = _prepare(synthetic_figure_path, calibration_truth)
    out = tmp_path / "ajuste.json"
    export_fit_json(out, synthetic_figure_path, fits, "x_of_y")
    payload = json.loads(out.read_text())
    assert payload["imagem_sha256"] == image_sha256(synthetic_figure_path)
    assert set(payload["curvas"].keys()) == {"0.0", "0.5", "1.0", "1.5", "2.0", "2.5"}
    for c in payload["curvas"].values():
        assert c["modelo"] == "poly3"
        assert "rmse" in c["metricas"]
        assert len(c["dominio_validade"]) == 2


def test_export_curva_gerada_is_importable_and_matches_physics(tmp_path, synthetic_figure_path, calibration_truth):
    """Criterio de aceitacao: o modulo gerado, usado isoladamente (sem o
    pacote graphdigitizer), deve reproduzir o ponto de referencia da
    figura (4 bar no purgador, flash a 0 bar g) entre 0.095 e 0.105."""
    _, _, fits, _ = _prepare(synthetic_figure_path, calibration_truth)
    out = tmp_path / "curva_gerada.py"
    export_curva_gerada(out, fits, "x_of_y", synthetic_figure_path, "Fig. 14.1.3 (teste)", is_family=True)

    spec = importlib.util.spec_from_file_location("curva_gerada_test_mod", out)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["curva_gerada_test_mod"] = spec.loader.exec_module(mod) or mod
    spec.loader.exec_module(mod)  # idempotent re-exec is fine for this smoke test

    val = float(mod.x_de_y(4.0, curva="0.0")[0])
    assert 0.095 < val < 0.105

    val_family = float(mod.avaliar(0.0, 4.0)[0])
    assert abs(val_family - val) < 1e-9

    theory = flash_fraction(4.0, 0.0)
    assert abs(val - theory) < 0.01

    # round-trip direta/inversa
    y_back = float(mod.y_de_x(np.array([val]), curva="0.0")[0])
    assert abs(y_back - 4.0) < 0.05


def test_export_curva_gerada_rejects_non_polynomial_model(tmp_path, synthetic_figure_path, calibration_truth):
    _, _, fits_pchip, _ = _prepare(synthetic_figure_path, calibration_truth, model="pchip")
    out = tmp_path / "curva_gerada.py"
    try:
        export_curva_gerada(out, fits_pchip, "x_of_y", synthetic_figure_path, "teste", is_family=False)
        assert False, "deveria ter levantado ValueError para modelo nao polinomial"
    except ValueError:
        pass


def test_export_relatorio_png_created(tmp_path, synthetic_figure_path, calibration_truth):
    cal, df, fits, curves_xy = _prepare(synthetic_figure_path, calibration_truth)
    out = tmp_path / "relatorio.png"
    raw_points = {n: g for n, g in df.groupby("curva")}
    report = export_relatorio_png(out, synthetic_figure_path, cal, fits, curves_xy, "x_of_y", raw_points=raw_points)
    assert out.exists() and out.stat().st_size > 10_000
    assert set(report.keys()) == set(fits.keys())
