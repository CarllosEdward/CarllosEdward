from __future__ import annotations

import numpy as np

from graphdigitizer.calibration import Calibration


def test_calibration_linear_roundtrip(calibration_truth):
    """Calibra com os 2 pontos de referencia por eixo e verifica erro < 0.5% do fundo de escala
    em pontos de grade conhecidos que NAO foram usados na calibracao."""
    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(calibration_truth["x_axis"]["px_u"]),
        x_values=tuple(calibration_truth["x_axis"]["values"]),
        y_px=tuple(calibration_truth["y_axis"]["px_v"]),
        y_values=tuple(calibration_truth["y_axis"]["values"]),
    )

    x_domain = calibration_truth["x_domain"]
    y_domain = calibration_truth["y_domain"]
    fs_x = x_domain[1] - x_domain[0]
    fs_y = y_domain[1] - y_domain[0]

    # pontos de grade conhecidos (independentes dos usados na calibracao),
    # restritos ao intervalo coberto pelos 2 pontos de referencia de cada
    # eixo (fora dele np.interp apenas clampeia, o que nao testaria a
    # calibracao e sim o clamping do proprio numpy).
    check_x_values = np.arange(0.02, 0.20 + 1e-9, 0.02)
    check_y_values = np.arange(1.0, 14.0 + 1e-9, 1.0)

    u = np.interp(
        check_x_values,
        calibration_truth["x_axis"]["values"],
        calibration_truth["x_axis"]["px_u"],
    )
    v = np.interp(
        check_y_values,
        calibration_truth["y_axis"]["values"],
        calibration_truth["y_axis"]["px_v"],
    )

    x_rec, _ = cal.px_to_data(u, np.zeros_like(u))
    _, y_rec = cal.px_to_data(np.zeros_like(v), v)

    err_x = np.abs(x_rec - check_x_values) / fs_x
    err_y = np.abs(y_rec - check_y_values) / fs_y

    assert np.max(err_x) < 0.005, f"erro X {np.max(err_x):.4%} excede 0.5% do fundo de escala"
    assert np.max(err_y) < 0.005, f"erro Y {np.max(err_y):.4%} excede 0.5% do fundo de escala"


def test_calibration_data_to_px_inverse(calibration_truth):
    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(calibration_truth["x_axis"]["px_u"]),
        x_values=tuple(calibration_truth["x_axis"]["values"]),
        y_px=tuple(calibration_truth["y_axis"]["px_v"]),
        y_values=tuple(calibration_truth["y_axis"]["values"]),
    )
    x = np.array([0.0, 0.05, 0.10, 0.20])
    y = np.array([0.0, 3.0, 8.0, 15.0])
    u, v = cal.data_to_px(x, y)
    x2, y2 = cal.px_to_data(u, v)
    assert np.allclose(x, x2, atol=1e-9)
    assert np.allclose(y, y2, atol=1e-9)


def test_calibration_log_scale():
    """Calibracao logaritmica: 2 pontos conhecidos por eixo, escala log em y."""
    x_px = (100.0, 700.0)
    x_values = (0.0, 10.0)
    # eixo y log: valor 1 em px 500, valor 100 em px 100 (crescendo para cima)
    y_px = (500.0, 100.0)
    y_values = (1.0, 100.0)

    cal = Calibration.from_two_points_per_axis(
        x_px=x_px, x_values=x_values, y_px=y_px, y_values=y_values, y_scale="log"
    )

    # pixel do meio (300) deve corresponder a 10**(log10(1)+0.5*(log10(100)-log10(1))) = 10
    u, v = cal.data_to_px(np.array([5.0]), np.array([10.0]))
    assert np.isclose(v[0], 300.0, atol=1.0)

    x_rec, y_rec = cal.px_to_data(np.array([700.0]), np.array([100.0]))
    assert np.isclose(x_rec[0], 10.0, atol=1e-6)
    assert np.isclose(y_rec[0], 100.0, rtol=1e-6)


def test_calibration_persist_roundtrip(tmp_path, calibration_truth):
    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(calibration_truth["x_axis"]["px_u"]),
        x_values=tuple(calibration_truth["x_axis"]["values"]),
        y_px=tuple(calibration_truth["y_axis"]["px_v"]),
        y_values=tuple(calibration_truth["y_axis"]["values"]),
    )
    p = tmp_path / "calibration.json"
    cal.save(p)
    cal2 = Calibration.load(p)
    u, v = cal.data_to_px(np.array([0.1]), np.array([5.0]))
    u2, v2 = cal2.data_to_px(np.array([0.1]), np.array([5.0]))
    assert np.allclose(u, u2)
    assert np.allclose(v, v2)
