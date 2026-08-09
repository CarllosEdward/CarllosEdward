"""Etapa 6: exportacao.

Quatro saidas:
1. pontos_digitalizados.csv - todos os pares extraidos.
2. ajuste.json - modelo escolhido, coeficientes, metricas, dominio de
   validade, data e hash da imagem de origem.
3. curva_gerada.py - modulo Python autocontido (depende so de numpy/scipy,
   nao do pacote graphdigitizer) com y_de_x, x_de_y e, se familia, avaliar.
4. relatorio.png - sobreposicao + residuos + tabela de metricas.
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .calibration import image_sha256
from .fitting import FitResult
from .validation import draw_fit_overlay, residuals_report, runs_test


# --------------------------------------------------------------------------
# 1. pontos_digitalizados.csv
# --------------------------------------------------------------------------
def export_points_csv(df: pd.DataFrame, path: str | Path) -> None:
    df.to_csv(path, index=False)


# --------------------------------------------------------------------------
# 2. ajuste.json
# --------------------------------------------------------------------------
def export_fit_json(
    path: str | Path,
    image_path: str | Path,
    fits: dict[str, FitResult],
    orientation: str,
    family_comparison: dict | None = None,
    physics_check: dict | None = None,
) -> None:
    payload = {
        "gerado_em": _dt.datetime.now().isoformat(timespec="seconds"),
        "imagem_origem": str(image_path),
        "imagem_sha256": image_sha256(image_path),
        "orientacao": orientation,
        "curvas": {},
    }
    for name, fit in fits.items():
        payload["curvas"][str(name)] = {
            "modelo": fit.name,
            "coeficientes": fit.coeffs,
            "n_parametros": fit.n_params,
            "dominio_validade": list(fit.domain),
            "metricas": {
                "r2": fit.r2,
                "r2_ajustado": fit.r2_adj,
                "rmse": fit.rmse,
                "erro_abs_maximo": fit.max_abs_err,
                "erro_abs_maximo_indice": fit.max_abs_err_at,
                "aicc": fit.aicc,
            },
            "monotonico": fit.monotonic,
            "sinal_derivada": fit.derivative_sign,
        }
    if family_comparison is not None:
        payload["familia_comparacao_metodos"] = family_comparison
    if physics_check is not None:
        payload["validacao_fisica"] = physics_check
    Path(path).write_text(json.dumps(payload, indent=2, default=float))


# --------------------------------------------------------------------------
# 3. curva_gerada.py
# --------------------------------------------------------------------------
_MODULE_HEADER = '''"""Modulo gerado automaticamente por graphdigitizer.export.

Fonte: {source_description}
Gerado em: {generated_at}
Imagem de origem: {image_path} (sha256={image_sha256})
Orientacao de ajuste: {orientation}

Cada curva foi ajustada como {orientation_desc}. As funcoes `y_de_x` e
`x_de_y` aceitam escalar ou array numpy e EMITEM AVISO (warnings.warn) ao
extrapolar fora do dominio de validade documentado por curva -- nunca
retornam silenciosamente fora da faixa calibrada.

Dependencias: numpy, scipy (interpolate/optimize). Nao depende do pacote
graphdigitizer.
"""
from __future__ import annotations

import warnings

import numpy as np
from numpy.polynomial import chebyshev as _C
from scipy.optimize import brentq as _brentq

CURVAS = {curvas_repr}

DOMINIOS = {dominios_repr}
'''

_MODULE_COMMON = '''

def _predict_curve(nome, xx):
    c = CURVAS[nome]
    cheb = _C.Chebyshev(c["coef"], domain=c["dominio"])
    return cheb(xx)
'''

# As curvas foram ajustadas como {input -> output}; qual variavel e a
# entrada direta (Chebyshev, analitica) e qual e a inversa (Brent) depende
# da orientacao escolhida em fitting.fit_best_orientation:
#   x_of_y: entrada=y (ex. pressao), saida=x (ex. fracao)  -> x_de_y e direta, y_de_x e por Brent
#   y_of_x: entrada=x, saida=y                              -> y_de_x e direta, x_de_y e por Brent
_DIRECT_FN_TEMPLATE = '''

def {direct_name}({in_var}, curva=None):
    """Avalia a curva ajustada (direta, base de Chebyshev) em `{in_var}`.
    `curva` e obrigatorio se houver mais de uma curva no modulo."""
    nome = curva if curva is not None else next(iter(CURVAS))
    lo, hi = DOMINIOS[nome]
    {in_var} = np.atleast_1d(np.asarray({in_var}, dtype=float))
    if np.any(({in_var} < lo - 1e-9) | ({in_var} > hi + 1e-9)):
        warnings.warn(f"Extrapolacao fora do dominio de validade [{{lo}}, {{hi}}] da curva '{{nome}}'.")
    return _predict_curve(nome, {in_var})
'''

_INVERSE_FN_TEMPLATE = '''

def {inverse_name}({out_var}, curva=None):
    """Inversa de {direct_name} por busca de raiz (Brent) no dominio de validade.
    `curva` e obrigatorio se houver mais de uma curva no modulo."""
    nome = curva if curva is not None else next(iter(CURVAS))
    lo, hi = DOMINIOS[nome]
    {out_var} = np.atleast_1d(np.asarray({out_var}, dtype=float))
    out = np.empty_like({out_var}, dtype=float)
    for i, vi in enumerate({out_var}):
        f = lambda xx: float(_predict_curve(nome, np.array([xx]))[0]) - vi
        f_lo, f_hi = f(lo), f(hi)
        if f_lo * f_hi > 0:
            warnings.warn(f"Extrapolacao (inversa) fora da faixa coberta pela curva '{{nome}}'.")
            out[i] = lo if abs(f_lo) < abs(f_hi) else hi
            continue
        out[i] = _brentq(f, lo, hi, xtol=1e-10)
    return out
'''

_MODULE_FOOTER_FAMILY_AVALIAR = '''

PARAMS = np.array({params_repr})


def avaliar(param, {in_var}):
    """Avalia a familia por interpolacao dos coeficientes ao longo de
    `param` (ex.: pressao de flash), depois avalia o polinomio resultante
    (curva direta, mesma convencao de {direct_name}) em `{in_var}`. `param`
    deve estar dentro de PARAMS.min()..PARAMS.max() para evitar
    extrapolacao no parametro."""
    if param < PARAMS.min() or param > PARAMS.max():
        warnings.warn(
            f"Extrapolacao no parametro da familia: {{param}} fora de [{{PARAMS.min()}}, {{PARAMS.max()}}]."
        )
    coeff_len = max(len(CURVAS[str(p)]["coef"]) for p in PARAMS)
    coeff_matrix = np.array(
        [np.pad(CURVAS[str(p)]["coef"], (0, coeff_len - len(CURVAS[str(p)]["coef"]))) for p in PARAMS]
    )
    lo_by_param = np.array([DOMINIOS[str(p)][0] for p in PARAMS])
    hi_by_param = np.array([DOMINIOS[str(p)][1] for p in PARAMS])
    coeffs = np.array([np.interp(param, PARAMS, coeff_matrix[:, j]) for j in range(coeff_len)])
    lo = float(np.interp(param, PARAMS, lo_by_param))
    hi = float(np.interp(param, PARAMS, hi_by_param))
    cheb = _C.Chebyshev(coeffs, domain=[lo, hi])
    {in_var} = np.atleast_1d(np.asarray({in_var}, dtype=float))
    if np.any(({in_var} < lo - 1e-9) | ({in_var} > hi + 1e-9)):
        warnings.warn(f"Extrapolacao fora do dominio de validade [{{lo}}, {{hi}}] para param={{param}}.")
    return cheb({in_var})
'''


def render_curva_gerada_module(
    fits: dict[str, FitResult],
    orientation: str,
    image_path: str | Path,
    source_description: str,
    is_family: bool = False,
) -> str:
    """Gera o texto-fonte de um modulo Python autocontido com y_de_x, x_de_y
    e (se `is_family`) avaliar(param, x). So suporta diretamente curvas
    ajustadas com modelo polinomial (base de Chebyshev) -- o modelo forcado
    usado por graphdigitizer.surface.fit_family e o padrao recomendado para
    exportacao de familias por essa razao (coeficientes comparaveis e
    reconstrucao trivial sem depender do pacote graphdigitizer)."""
    for name, fit in fits.items():
        if "chebyshev_coef" not in fit.coeffs:
            raise ValueError(
                f"curva '{name}': export de modulo autocontido so suporta modelos polinomiais "
                f"(Chebyshev); modelo ajustado foi '{fit.name}'. Reajuste com model='poly1'..'poly5'."
            )

    curvas_repr = {
        str(name): {"coef": fit.coeffs["chebyshev_coef"], "dominio": fit.coeffs["domain"]}
        for name, fit in fits.items()
    }
    dominios_repr = {str(name): list(fit.domain) for name, fit in fits.items()}

    orientation_desc = (
        "x = f(y) (fracao/valor de saida como funcao da variavel de entrada 'y')"
        if orientation == "x_of_y"
        else "y = f(x)"
    )

    header = _MODULE_HEADER.format(
        source_description=source_description,
        generated_at=_dt.datetime.now().isoformat(timespec="seconds"),
        image_path=str(image_path),
        image_sha256=image_sha256(image_path),
        orientation=orientation,
        orientation_desc=orientation_desc,
        curvas_repr=repr(curvas_repr),
        dominios_repr=repr(dominios_repr),
    )

    # x_of_y: ajuste direto e x_de_y (entrada y, saida x); y_de_x e a inversa.
    # y_of_x: ajuste direto e y_de_x (entrada x, saida y); x_de_y e a inversa.
    if orientation == "x_of_y":
        direct_name, direct_var = "x_de_y", "y"
        inverse_name, inverse_var = "y_de_x", "x"
    else:
        direct_name, direct_var = "y_de_x", "x"
        inverse_name, inverse_var = "x_de_y", "y"

    direct_fn = _DIRECT_FN_TEMPLATE.format(direct_name=direct_name, in_var=direct_var)
    inverse_fn = _INVERSE_FN_TEMPLATE.format(
        inverse_name=inverse_name, out_var=inverse_var, direct_name=direct_name
    )
    footer = _MODULE_COMMON + direct_fn + inverse_fn
    if is_family:
        params = sorted(float(k) for k in fits.keys())
        footer += _MODULE_FOOTER_FAMILY_AVALIAR.format(
            params_repr=repr(params), in_var=direct_var, direct_name=direct_name
        )
    return header + footer


def export_curva_gerada(
    path: str | Path,
    fits: dict[str, FitResult],
    orientation: str,
    image_path: str | Path,
    source_description: str,
    is_family: bool = False,
) -> None:
    code = render_curva_gerada_module(fits, orientation, image_path, source_description, is_family=is_family)
    Path(path).write_text(code)


# --------------------------------------------------------------------------
# 4. relatorio.png
# --------------------------------------------------------------------------
def export_relatorio_png(
    path: str | Path,
    image_path: str | Path,
    calibration,
    fits: dict[str, FitResult],
    curves_xy: dict[str, tuple[np.ndarray, np.ndarray]],
    orientation: str,
    raw_points: dict | None = None,
) -> dict:
    """Gera o relatorio combinado (sobreposicao + residuos + tabela de
    metricas) e retorna o dicionario de metricas por curva usado na
    tabela (util para tambem gravar em ajuste.json)."""
    import matplotlib.gridspec as gridspec
    import matplotlib.pyplot as plt

    import cv2

    names = list(fits.keys())
    report = residuals_report(curves_xy, fits, out_path=None)

    fig = plt.figure(figsize=(16, 11))
    outer = gridspec.GridSpec(2, 2, height_ratios=[2.6, 1.4], width_ratios=[1.3, 1.0], figure=fig)

    ax_overlay = fig.add_subplot(outer[0, 0])
    bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    ax_overlay.imshow(rgb)
    for name, fit in fits.items():
        lo, hi = fit.domain
        s = np.linspace(lo, hi, 300)
        out = fit.predict(s)
        if orientation == "x_of_y":
            y_data, x_data = s, out
        else:
            x_data, y_data = s, out
        u, v = calibration.data_to_px(x_data, y_data)
        ax_overlay.plot(u, v, "-", linewidth=1.4, label=str(name))
    ax_overlay.set_title("Sobreposicao: ajuste sobre a imagem original")
    ax_overlay.legend(fontsize=6, loc="upper left", ncol=2)

    ax_table = fig.add_subplot(outer[0, 1])
    ax_table.axis("off")
    col_labels = ["curva", "modelo", "R2", "RMSE", "err.max", "monoton.", "resid."]
    rows = []
    for name in names:
        fit = fits[name]
        rt = report[name]["runs_test"]
        rows.append(
            [
                str(name),
                fit.name,
                f"{fit.r2:.5f}",
                f"{fit.rmse:.2e}",
                f"{fit.max_abs_err:.2e}",
                "sim" if fit.monotonic else "NAO",
                "estrut." if rt["structured"] else "ok",
            ]
        )
    table = ax_table.table(cellText=rows, colLabels=col_labels, loc="center", cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.scale(1, 1.4)
    ax_table.set_title("Tabela de metricas", fontsize=10)

    inner = gridspec.GridSpecFromSubplotSpec(1, max(len(names), 1), subplot_spec=outer[1, :], wspace=0.4)
    for i, name in enumerate(names):
        ax = fig.add_subplot(inner[0, i])
        x_in, y_out = curves_xy[name]
        resid = np.asarray(y_out) - fits[name].predict(x_in)
        ax.axhline(0, color="gray", linewidth=0.8)
        ax.plot(x_in, resid, ".", markersize=2)
        flag = "ESTR." if report[name]["runs_test"]["structured"] else "ok"
        ax.set_title(f"{name} ({flag})", fontsize=8)
        ax.tick_params(labelsize=6)

    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return report
