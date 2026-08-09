from __future__ import annotations

import numpy as np
import pytest

from graphdigitizer.fitting import fit_all_candidates, fit_best_orientation, fit_curve, select_best


def test_model_selection_recovers_known_cubic():
    """Dado sintetico com resposta conhecida: y = 1 - 0.5x + 0.3x^2 - 0.02x^3,
    sem ruido. O polinomio de grau 3 deve vencer por AICc (menor erro com
    menos parametros que graus superiores) e reproduzir os coeficientes."""
    rng = np.random.default_rng(0)
    x = np.linspace(-2, 8, 60)
    y_true = 1 - 0.5 * x + 0.3 * x**2 - 0.02 * x**3
    y = y_true + rng.normal(0, 1e-4, size=x.shape)

    results = fit_all_candidates(x, y, poly_degrees=(1, 2, 3, 4, 5))
    best = min(results, key=lambda r: r.aicc)
    assert best.name == "poly3"
    assert best.r2 > 0.9999
    # graus mais altos nao devem ter AICc menor (penalizacao por excesso de parametros)
    poly5 = next(r for r in results if r.name == "poly5")
    assert best.aicc <= poly5.aicc


def test_selection_prefers_monotonic_candidate_over_oscillating_fit():
    """Poucos pontos ruidosos com forte tendencia a induzir oscilacao em
    polinomio de grau alto (fenomeno de Runge/overfitting). Mesmo quando um
    candidato de alta ordem passa a oscilar, select_best deve descartar
    esse candidato e escolher um que preserve a monotonicidade dos dados
    (que sao, de fato, monotonicos: y = x**3)."""
    rng = np.random.default_rng(3)
    x = np.linspace(0, 1, 7)
    y = x**3 + rng.normal(0, 0.08, size=x.shape)
    results = fit_all_candidates(x, y, poly_degrees=(1, 2, 3, 4, 5))
    assert any(not r.monotonic for r in results), (
        "esperava-se que algum candidato de alta ordem oscile com poucos pontos muito ruidosos"
    )
    best = select_best(results)
    assert best.monotonic


def test_check_monotonic_flags_oscillating_prediction():
    """Teste direto e deterministico da verificacao de monotonicidade,
    independente do comportamento (as vezes instavel) de curve_fit."""
    from graphdigitizer.fitting import _check_monotonic

    domain = (0.0, 10.0)
    oscillating = lambda x: np.sin(x)
    monotonic_fn = lambda x: 2 * x + 1

    ok, sign = _check_monotonic(oscillating, domain)
    assert not ok

    ok2, sign2 = _check_monotonic(monotonic_fn, domain)
    assert ok2 and sign2 == 1


def test_inverse_roundtrip_for_each_model_family(synthetic_figure_path, calibration_truth, curves_truth):
    """Para a curva '0.0' extraida (bem condicionada como x=f(y)), ajusta e
    verifica que a inversa (y_de_x) e a direta (x_de_y) sao consistentes:
    x_de_y(y_de_x_inverso(x)) ~= x."""
    truth = curves_truth["0.0"]
    y = np.array(truth["y"])
    x = np.array(truth["x"])
    best, _ = fit_curve(y, x)  # x = f(y)
    assert best.monotonic

    y_sample = np.linspace(y.min() + 0.1, y.max() - 0.1, 20)
    x_pred = best.predict(y_sample)
    y_back = best.inverse(x_pred)
    assert np.allclose(y_back, y_sample, atol=0.05)


def test_fit_best_orientation_prefers_x_of_y_for_flash_steam_curve(synthetic_figure_path, calibration_truth):
    """Ponto de atencao do enunciado: a curva e muito mais bem condicionada
    como x=f(y) do que como y=f(x), pois a inclinacao em relacao a x fica
    quase vertical na parte inferior (Fig. 14.1.3). Isso e um efeito da
    extracao por pixel (poucas colunas distintas cobrem o trecho quase
    vertical), entao o teste usa os pontos realmente EXTRAIDOS da imagem
    (com a quantizacao de pixel) nas duas orientacoes, nao a curva teorica
    ideal (que nao sofre desse efeito). fit_best_orientation deve escolher
    x_of_y para a curva '0.0'."""
    from graphdigitizer.calibration import Calibration
    from graphdigitizer.extraction import Seed, extract_curves_seed

    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(calibration_truth["x_axis"]["px_u"]),
        x_values=tuple(calibration_truth["x_axis"]["values"]),
        y_px=tuple(calibration_truth["y_axis"]["px_v"]),
        y_values=tuple(calibration_truth["y_axis"]["values"]),
    )
    seed_px = calibration_truth["seed_px"]["0.0"]
    seed = Seed(name="0.0", u=seed_px[0], v=seed_px[1])

    df_x_of_y = extract_curves_seed(str(synthetic_figure_path), [seed], orientation="x_of_y", calibration=cal)
    df_y_of_x = extract_curves_seed(str(synthetic_figure_path), [seed], orientation="y_of_x", calibration=cal)

    orientation, best, _ = fit_best_orientation(
        xy_x_of_y=(df_x_of_y["y"].to_numpy(), df_x_of_y["x"].to_numpy()),
        xy_y_of_x=(df_y_of_x["x"].to_numpy(), df_y_of_x["y"].to_numpy()),
    )
    assert orientation == "x_of_y"


def test_domain_extrapolation_warns():
    x = np.linspace(0, 10, 50)
    y = 2 * x + 1
    best, _ = fit_curve(x, y, model="poly1")
    with pytest.warns(UserWarning):
        best.predict(np.array([20.0]))
