from __future__ import annotations

import numpy as np

from graphdigitizer.calibration import Calibration
from graphdigitizer.extraction import Seed, extract_curves_seed
from graphdigitizer.physics import flash_fraction
from graphdigitizer.surface import fit_family


def _extract_all_curves(synthetic_figure_path, calibration_truth):
    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(calibration_truth["x_axis"]["px_u"]),
        x_values=tuple(calibration_truth["x_axis"]["values"]),
        y_px=tuple(calibration_truth["y_axis"]["px_v"]),
        y_values=tuple(calibration_truth["y_axis"]["values"]),
    )
    seeds = [Seed(name=k, u=v[0], v=v[1]) for k, v in calibration_truth["seed_px"].items()]
    df = extract_curves_seed(str(synthetic_figure_path), seeds, orientation="x_of_y", calibration=cal)
    curves = {float(name): (g["y"].to_numpy(), g["x"].to_numpy()) for name, g in df.groupby("curva")}
    return curves


def test_family_surface_reproduces_reference_point(synthetic_figure_path, calibration_truth):
    """Criterio de aceitacao: 4 bar no purgador, flash a 0 bar g, resultado
    entre 0.095 e 0.105 kg/kg (conforme a Fig. 14.1.3 e a validacao fisica
    IAPWS-IF97 em graphdigitizer.physics)."""
    curves = _extract_all_curves(synthetic_figure_path, calibration_truth)
    fam = fit_family(curves, model="poly3")

    for method in ("coeff", "griddata"):
        val = float(fam.evaluate(4.0, 0.0, method=method)[0])
        assert 0.095 < val < 0.105, f"metodo {method}: {val} fora de [0.095, 0.105]"


def test_family_surface_methods_agree_reasonably(synthetic_figure_path, calibration_truth):
    curves = _extract_all_curves(synthetic_figure_path, calibration_truth)
    fam = fit_family(curves, model="poly3")

    pt_grid = np.linspace(3.0, 14.0, 20)
    pf_grid = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 2.5])
    cmp = fam.compare_methods(pt_grid, pf_grid)
    assert cmp["max_abs_diff"] < 0.01  # menos de 1% do fundo de escala (0.22) de diferenca absoluta
    assert "recommendation" in cmp


def test_family_surface_matches_physics_across_grid(synthetic_figure_path, calibration_truth):
    curves = _extract_all_curves(synthetic_figure_path, calibration_truth)
    fam = fit_family(curves, model="poly3")

    for p_flash in [0.0, 1.0, 2.5]:
        for p_trap in [p_flash + 2.0, 8.0, 13.0]:
            val = float(fam.evaluate(p_trap, p_flash, method="griddata")[0])
            theory = flash_fraction(p_trap, p_flash)
            assert abs(val - theory) < 0.01, f"p_trap={p_trap} p_flash={p_flash}: {val} vs {theory}"
