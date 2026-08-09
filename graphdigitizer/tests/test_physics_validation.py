from __future__ import annotations

import numpy as np

from graphdigitizer.calibration import Calibration
from graphdigitizer.extraction import Seed, extract_curves_seed
from graphdigitizer.fitting import fit_curve
from graphdigitizer.physics import flash_fraction
from graphdigitizer.surface import fit_family
from graphdigitizer.validation import compare_to_reference, residuals_report, runs_test


def _extract_all_curves(synthetic_figure_path, calibration_truth):
    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(calibration_truth["x_axis"]["px_u"]),
        x_values=tuple(calibration_truth["x_axis"]["values"]),
        y_px=tuple(calibration_truth["y_axis"]["px_v"]),
        y_values=tuple(calibration_truth["y_axis"]["values"]),
    )
    seeds = [Seed(name=k, u=v[0], v=v[1]) for k, v in calibration_truth["seed_px"].items()]
    df = extract_curves_seed(str(synthetic_figure_path), seeds, orientation="x_of_y", calibration=cal)
    return df, cal


def test_physical_regression_4bar_atmospheric_flash(synthetic_figure_path, calibration_truth):
    """Teste de regressao (Etapa 5, camada 3): para a linha de 0 bar g em
    4 bar de pressao no purgador, o grafico indica cerca de 10%. O desvio
    entre a curva digitalizada e a fisica IAPWS-IF97 deve ficar abaixo de
    3 pontos percentuais relativos -- senao o problema esta na calibracao
    ou na extracao, nao na fisica."""
    df, cal = _extract_all_curves(synthetic_figure_path, calibration_truth)
    curve0 = df[df.curva == "0.0"]
    best, _ = fit_curve(curve0["y"].to_numpy(), curve0["x"].to_numpy())

    digitized = float(best.predict(np.array([4.0]))[0])
    theory = flash_fraction(4.0, 0.0)

    assert 0.095 < digitized < 0.105
    rel_dev_pp = abs(digitized - theory) * 100  # pontos percentuais (fracao em kg/kg)
    assert rel_dev_pp < 3.0, f"desvio {rel_dev_pp:.2f} pp excede 3 pp"


def test_physical_validation_generalizable_across_all_curves(synthetic_figure_path, calibration_truth):
    """A camada 3 e generalizavel: compare_to_reference deve funcionar
    plugando flash_fraction como equacao de referencia para toda a
    familia, nao so para o ponto de 4 bar / 0 bar g."""
    df, cal = _extract_all_curves(synthetic_figure_path, calibration_truth)
    curves = {float(name): (g["y"].to_numpy(), g["x"].to_numpy()) for name, g in df.groupby("curva")}
    fam = fit_family(curves, model="poly3")

    def evaluate_fn(p_trap, p_flash):
        return fam.evaluate(p_trap, p_flash, method="griddata")[0]

    query_points = [
        (4.0, 0.0),
        (6.0, 0.5),
        (9.0, 1.0),
        (11.0, 1.5),
        (13.0, 2.0),
        (14.0, 2.5),
    ]
    result = compare_to_reference(evaluate_fn, flash_fraction, query_points)
    assert result["max_abs_diff"] < 0.01, result


def test_residuals_layer_flags_structured_pattern_on_wrong_model(synthetic_figure_path, calibration_truth):
    """Camada 2: ao forcar deliberadamente um modelo linear (grau 1) numa
    curva claramente nao-linear, o residuo deve ficar estruturado (padrao
    em U/S), sinalizado pelo teste de runs -- nao apenas ruidoso."""
    df, cal = _extract_all_curves(synthetic_figure_path, calibration_truth)
    curve0 = df[df.curva == "0.0"]
    x_in = curve0["y"].to_numpy()
    y_out = curve0["x"].to_numpy()
    bad_fit, _ = fit_curve(x_in, y_out, model="poly1")

    report = residuals_report({"0.0": (x_in, y_out)}, {"0.0": bad_fit}, out_path=None)
    assert report["0.0"]["runs_test"]["structured"]


def test_runs_test_does_not_flag_random_noise():
    # seed escolhida deliberadamente estavel: o teste de runs tem ~5% de
    # falso-positivo por natureza (z fora de +-2 por acaso); qualquer seed
    # "azarada" faria este teste falhar sem que o codigo estivesse errado.
    rng = np.random.default_rng(0)
    resid = rng.normal(0, 1, size=200)
    rt = runs_test(resid)
    assert not rt["structured"]
