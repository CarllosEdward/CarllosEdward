"""Etapa 5: validacao (tres camadas obrigatorias).

1. Sobreposicao visual: curva ajustada desenhada sobre a imagem original,
   no espaco de pixels (criterio de aceite pratico).
2. Residuos: grafico de residuo vs x, com deteccao automatica de padrao
   estruturado (teste de runs de Wald-Wolfowitz) que indicaria modelo
   errado, nao ruido.
3. Validacao fisica: comparacao com uma equacao de referencia plugavel
   (generalizavel a qualquer grafico que tenha uma). Para a Fig. 14.1.3,
   a referencia e a fracao de flash steam via IAPWS-IF97
   (graphdigitizer.physics.flash_fraction).
"""
from __future__ import annotations

from typing import Callable

import numpy as np


# --------------------------------------------------------------------------
# Camada 1: sobreposicao visual
# --------------------------------------------------------------------------
def draw_fit_overlay(image_path: str, calibration, fits: dict, orientation: str, out_path: str, raw_points: dict | None = None, n_samples: int = 300) -> None:
    import cv2
    import matplotlib.pyplot as plt

    bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    fig, ax = plt.subplots(figsize=(8, 9))
    ax.imshow(rgb)

    for name, fit in fits.items():
        lo, hi = fit.domain
        s = np.linspace(lo, hi, n_samples)
        out = fit.predict(s)
        if orientation == "x_of_y":
            y_data, x_data = s, out
        else:
            x_data, y_data = s, out
        u, v = calibration.data_to_px(x_data, y_data)
        ax.plot(u, v, "-", linewidth=1.6, label=f"{name} (ajuste)")
        if raw_points is not None and name in raw_points:
            df = raw_points[name]
            ax.plot(df["x_px"], df["y_px"], ".", markersize=1.5, alpha=0.5)

    ax.legend(fontsize=6, loc="upper left", ncol=2)
    ax.set_title("Sobreposicao: ajuste sobre a imagem original")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


# --------------------------------------------------------------------------
# Camada 2: residuos + teste de runs (padrao estruturado vs ruido)
# --------------------------------------------------------------------------
def runs_test(residuals: np.ndarray) -> dict:
    """Teste de runs de Wald-Wolfowitz sobre o sinal dos residuos.
    |z| > 2 (aprox. p<0.05) indica sequencia nao aleatoria de sinais, ou
    seja, residuo ESTRUTURADO (padrao em U/S) -> modelo mal especificado,
    nao apenas ruido de medicao."""
    signs = np.sign(residuals)
    signs = signs[signs != 0]
    n = len(signs)
    if n < 4:
        return {"z": 0.0, "n_runs": n, "structured": False, "note": "poucos pontos para o teste"}
    n1 = int(np.sum(signs > 0))
    n2 = int(np.sum(signs < 0))
    if n1 == 0 or n2 == 0:
        return {"z": np.inf, "n_runs": 1, "structured": True, "note": "todos os residuos com o mesmo sinal"}
    runs = 1 + int(np.sum(signs[1:] != signs[:-1]))
    mean_r = 2 * n1 * n2 / (n1 + n2) + 1
    var_r = (2 * n1 * n2 * (2 * n1 * n2 - n1 - n2)) / (((n1 + n2) ** 2) * (n1 + n2 - 1))
    z = (runs - mean_r) / np.sqrt(var_r) if var_r > 0 else 0.0
    return {"z": float(z), "n_runs": runs, "structured": bool(abs(z) > 2.0)}


def residuals_report(curves_xy: dict, fits: dict, out_path: str | None = None) -> dict:
    """curves_xy: {nome: (x_input, y_output)} nas MESMAS variaveis usadas no
    ajuste (ex.: x_input=y_pressao, y_output=x_fracao, se orientacao
    x_of_y). Retorna {nome: {rmse, max_abs_err, runs_test}} e opcionalmente
    salva um grid de graficos de residuo vs x_input."""
    import matplotlib.pyplot as plt

    names = list(curves_xy.keys())
    report = {}

    if out_path is not None:
        ncols = min(3, len(names)) or 1
        nrows = int(np.ceil(len(names) / ncols))
        fig, axes = plt.subplots(nrows, ncols, figsize=(4 * ncols, 3 * nrows), squeeze=False)
    for i, name in enumerate(names):
        x_in, y_out = curves_xy[name]
        fit = fits[name]
        y_hat = fit.predict(x_in)
        resid = np.asarray(y_out) - y_hat
        rt = runs_test(resid)
        report[name] = {
            "rmse": float(np.sqrt(np.mean(resid**2))),
            "max_abs_err": float(np.max(np.abs(resid))),
            "runs_test": rt,
        }
        if out_path is not None:
            ax = axes[i // ncols][i % ncols]
            ax.axhline(0, color="gray", linewidth=0.8)
            ax.plot(x_in, resid, ".", markersize=3)
            flag = "ESTRUTURADO" if rt["structured"] else "ok"
            ax.set_title(f"{name} (residuo {flag}, z={rt['z']:.2f})", fontsize=9)
            ax.set_xlabel("x (variavel de entrada do ajuste)")
            ax.set_ylabel("residuo")
    if out_path is not None:
        for j in range(len(names), nrows * ncols):
            axes[j // ncols][j % ncols].axis("off")
        fig.tight_layout()
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
    return report


# --------------------------------------------------------------------------
# Camada 3: validacao fisica (generalizavel a qualquer equacao de referencia)
# --------------------------------------------------------------------------
def compare_to_reference(
    evaluate_fn: Callable[..., float],
    reference_fn: Callable[..., float],
    query_points: list[tuple],
) -> dict:
    """Compara `evaluate_fn(*args)` com `reference_fn(*args)` num conjunto de
    pontos de consulta. Generico: funciona para qualquer grafico que tenha
    uma equacao de referencia para plugar (nao apenas flash steam)."""
    rows = []
    for args in query_points:
        val = float(evaluate_fn(*args))
        ref = float(reference_fn(*args))
        rows.append({"args": args, "digitalizado": val, "referencia": ref, "abs_diff": abs(val - ref)})
    max_abs_diff = max(r["abs_diff"] for r in rows) if rows else float("nan")
    return {"rows": rows, "max_abs_diff": max_abs_diff}
