"""Gera uma figura sintetica analoga a Fig. 14.1.3 (Spirax Sarco) a partir da
fisica IAPWS-IF97, para servir de fixture de teste com verdade fundamental
conhecida.

Este script existe porque a imagem original da figura nao foi anexada como
arquivo neste ambiente de execucao (apenas exibida na conversa). As seis
curvas desenhadas aqui sao calculadas por graphdigitizer.physics.flash_fraction,
a mesma equacao IAPWS-IF97 usada na camada 3 de validacao (Etapa 5), portanto
qualquer digitalizacao correta deve reproduzi-las com erro proximo de zero -
o que torna este arquivo um teste de regressao muito mais rigoroso do que a
imagem impressa (que carrega erro de leitura grafica do manual original).

Uso: python tools/make_synthetic_figure.py
Saida: testdata/fig_14_1_3_synthetic.png
       testdata/fig_14_1_3_synthetic.calibration_truth.json
       testdata/fig_14_1_3_synthetic.curves_truth.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from graphdigitizer.physics import flash_fraction  # noqa: E402

FLASH_PRESSURES = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
X_MIN, X_MAX = 0.0, 0.22
Y_MIN, Y_MAX = 0.0, 15.0
DPI = 150
FIG_W_IN, FIG_H_IN = 6.4, 7.4


def build_figure(out_png: Path) -> dict:
    fig, ax = plt.subplots(figsize=(FIG_W_IN, FIG_H_IN), dpi=DPI)
    fig.subplots_adjust(left=0.12, right=0.97, top=0.90, bottom=0.10)

    ax.set_xlim(X_MIN, X_MAX)
    ax.set_ylim(Y_MIN, Y_MAX)
    ax.set_facecolor("white")

    x_ticks = np.round(np.arange(X_MIN, X_MAX + 1e-9, 0.02), 2)
    y_ticks = np.arange(Y_MIN, Y_MAX + 1e-9, 1.0)
    ax.set_xticks(x_ticks)
    ax.set_yticks(y_ticks)
    ax.grid(True, color="0.55", linewidth=0.7)
    ax.tick_params(labelsize=8)

    ax.set_xlabel("kg Flash steam/kg condensate", fontsize=9)
    ax.set_ylabel("Pressure on traps bar", fontsize=9)
    ax.set_title("Fig. 14.1.3  Quantity of Flash Steam Graph (synthetic, physics-generated)", fontsize=9)

    curves_truth = {}
    for p_flash in FLASH_PRESSURES:
        y_vals = np.linspace(max(p_flash, 0.0) + 1e-6, Y_MAX, 400)
        x_vals = np.array([flash_fraction(y, p_flash) for y in y_vals])
        mask = (x_vals >= X_MIN) & (x_vals <= X_MAX)
        y_vals, x_vals = y_vals[mask], x_vals[mask]
        ax.plot(x_vals, y_vals, color="black", linewidth=2.2, solid_capstyle="round")
        curves_truth[str(p_flash)] = {"x": x_vals.tolist(), "y": y_vals.tolist()}

    fig.canvas.draw()

    def data_to_px(x, y):
        disp = ax.transData.transform(np.column_stack([x, y]))
        w, h = fig.canvas.get_width_height()
        u = disp[:, 0]
        v = h - disp[:, 1]
        return u, v

    ref_x = np.array([0.02, 0.20])
    ref_y = np.array([1.0, 14.0])
    ux, _ = data_to_px(ref_x, np.full_like(ref_x, Y_MIN))
    _, vy = data_to_px(np.full_like(ref_y, X_MIN), ref_y)

    calibration_truth = {
        "description": "Pontos de referencia de calibracao com pixel exato (fonte: geracao programatica).",
        "x_axis": {"values": ref_x.tolist(), "px_u": ux.tolist(), "scale": "linear"},
        "y_axis": {"values": ref_y.tolist(), "px_v": vy.tolist(), "scale": "linear"},
        "image_size_px": list(fig.canvas.get_width_height()),
        "x_domain": [X_MIN, X_MAX],
        "y_domain": [Y_MIN, Y_MAX],
    }

    seeds_px = {}
    for p_flash in FLASH_PRESSURES:
        xs = np.array(curves_truth[str(p_flash)]["x"])
        ys = np.array(curves_truth[str(p_flash)]["y"])
        mid = len(xs) // 2
        u, v = data_to_px(xs[mid : mid + 1], ys[mid : mid + 1])
        seeds_px[str(p_flash)] = [float(u[0]), float(v[0])]
    calibration_truth["seed_px"] = seeds_px

    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=DPI)
    plt.close(fig)
    return calibration_truth, curves_truth


def main():
    out_dir = ROOT / "testdata"
    out_png = out_dir / "fig_14_1_3_synthetic.png"
    calib, curves = build_figure(out_png)
    (out_dir / "fig_14_1_3_synthetic.calibration_truth.json").write_text(json.dumps(calib, indent=2))
    (out_dir / "fig_14_1_3_synthetic.curves_truth.json").write_text(json.dumps(curves, indent=2))
    print(f"Escrito: {out_png}")


if __name__ == "__main__":
    main()
