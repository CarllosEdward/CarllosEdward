from __future__ import annotations

import json

import numpy as np
import pytest

from graphdigitizer.calibration import Calibration
from graphdigitizer.extraction import Seed, extract_curves_seed


def _build_crossing_curves_png(tmp_path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(5, 5), dpi=150)
    x = np.linspace(0, 10, 300)
    y1 = 1 + 0.9 * x  # sobe (inclinacao acentuada): 1 -> 10
    y2 = 9 - 0.9 * x  # desce (inclinacao acentuada oposta): 9 -> 0, cruza em x~4.44
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.grid(True, color="0.6", linewidth=0.6)
    ax.plot(x, y1, color="black", linewidth=2.0)
    ax.plot(x, y2, color="black", linewidth=2.0)
    fig.canvas.draw()

    def data_to_px(xv, yv):
        disp = ax.transData.transform(np.column_stack([xv, yv]))
        w, h = fig.canvas.get_width_height()
        return disp[:, 0], h - disp[:, 1]

    ref_x = np.array([0.0, 10.0])
    ref_y = np.array([0.0, 10.0])
    ux, _ = data_to_px(ref_x, np.zeros(2))
    _, vy = data_to_px(np.zeros(2), ref_y)

    seed1_u, seed1_v = data_to_px(np.array([1.0]), np.interp(1.0, x, y1))
    seed2_u, seed2_v = data_to_px(np.array([1.0]), np.interp(1.0, x, y2))
    end1_u, end1_v = data_to_px(np.array([9.0]), np.interp(9.0, x, y1))
    end2_u, end2_v = data_to_px(np.array([9.0]), np.interp(9.0, x, y2))

    png_path = tmp_path / "crossing.png"
    fig.savefig(png_path, dpi=150)
    plt.close(fig)

    return {
        "path": png_path,
        "x_axis": {"px_u": ux.tolist(), "values": ref_x.tolist()},
        "y_axis": {"px_v": vy.tolist(), "values": ref_y.tolist()},
        "seed1_px": (float(seed1_u[0]), float(seed1_v[0])),
        "seed2_px": (float(seed2_u[0]), float(seed2_v[0])),
        "end1_v": float(end1_v[0]),
        "end2_v": float(end2_v[0]),
    }


def test_extraction_keeps_curves_separate_when_crossing(tmp_path):
    """As duas curvas se cruzam no meio do grafico. O tracado por semente,
    caminhando coluna a coluna a partir de um pixel antes do cruzamento,
    deve permanecer na curva correta apos o cruzamento (nao pular para a
    outra curva), pois a janela de busca e centrada no ultimo ponto
    encontrado, nao no pixel mais escuro absoluto."""
    info = _build_crossing_curves_png(tmp_path)
    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(info["x_axis"]["px_u"]),
        x_values=tuple(info["x_axis"]["values"]),
        y_px=tuple(info["y_axis"]["px_v"]),
        y_values=tuple(info["y_axis"]["values"]),
    )
    seeds = [
        Seed(name="sobe", u=info["seed1_px"][0], v=info["seed1_px"][1]),
        Seed(name="desce", u=info["seed2_px"][0], v=info["seed2_px"][1]),
    ]
    df = extract_curves_seed(str(info["path"]), seeds, orientation="y_of_x", window=8, calibration=cal)

    sobe = df[df.curva == "sobe"].sort_values("x_px")
    desce = df[df.curva == "desce"].sort_values("x_px")
    assert len(sobe) > 100 and len(desce) > 100

    # perto de x=9 (pixel u proximo de end*_v), a curva 'sobe' deve estar
    # perto do topo (v pequeno) e 'desce' perto da base (v grande) --
    # i.e. elas nao devem ter trocado de identidade no cruzamento.
    v_sobe_end = sobe.iloc[-5:]["y_px"].mean()
    v_desce_end = desce.iloc[-5:]["y_px"].mean()
    assert v_sobe_end < v_desce_end - 20  # sobe fica bem acima (v pixel menor) de desce


def test_extraction_scale_error_within_2pct(synthetic_figure_path, calibration_truth, curves_truth):
    """Criterio de aceitacao: erro maximo do ajuste/extracao abaixo de 2% do
    fundo de escala em cada curva do grafico de teste (Fig. 14.1.3)."""
    cal = Calibration.from_two_points_per_axis(
        x_px=tuple(calibration_truth["x_axis"]["px_u"]),
        x_values=tuple(calibration_truth["x_axis"]["values"]),
        y_px=tuple(calibration_truth["y_axis"]["px_v"]),
        y_values=tuple(calibration_truth["y_axis"]["values"]),
    )
    seeds = [Seed(name=k, u=v[0], v=v[1]) for k, v in calibration_truth["seed_px"].items()]
    df = extract_curves_seed(str(synthetic_figure_path), seeds, orientation="x_of_y", calibration=cal)

    fs_x = calibration_truth["x_domain"][1] - calibration_truth["x_domain"][0]
    for name, g in df.groupby("curva"):
        truth = curves_truth[name]
        x_truth = np.interp(g["y"], truth["y"], truth["x"])
        rel_err = np.abs(g["x"] - x_truth) / fs_x
        assert rel_err.max() < 0.02, f"curva {name}: erro maximo {rel_err.max():.3%} >= 2% do fundo de escala"
