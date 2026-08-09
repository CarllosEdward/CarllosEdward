"""Etapa 4: familia de curvas e superficie f(pressao_purgador, pressao_flash).

O grafico da Fig. 14.1.3 nao e uma unica curva, e uma familia parametrizada
pela pressao de flash. Depois de ajustar cada curva individualmente
(fitting.py), esse modulo combina as seis curvas em duas superficies
independentes:

1. Interpolacao dos COEFICIENTES do modelo ao longo do parametro (pressao
   de flash) - reajusta cada curva com o MESMO tipo/grau de modelo (para
   que os coeficientes sejam comparaveis) e interpola cada coeficiente
   (e o dominio de validade) com spline cubica ou linear no parametro.
2. Interpolacao 2D direta sobre a nuvem de pontos digitalizados
   (scipy.interpolate.griddata, cubica), sem passar por nenhum modelo
   parametrico por curva.

As duas sao comparadas; se a diferenca maxima passar de 2% do valor lido,
o modulo reporta qual das duas e mais confiavel (a interpolacao direta
sobre os pontos digitalizados, por nao herdar o viés de forcar o mesmo
grau de modelo em todas as curvas).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import griddata, interp1d

from .fitting import FitResult, fit_curve


@dataclass
class FamilySurface:
    """f(p_trap, p_flash) -> fracao de flash steam, por duas vias."""

    params: np.ndarray  # pressoes de flash, ordenadas
    per_curve_fits: dict[float, FitResult]
    model_name: str
    coeff_len: int
    _domain_lo_interp: interp1d
    _domain_hi_interp: interp1d
    _coeff_interps: list[interp1d]
    _cloud_y: np.ndarray
    _cloud_param: np.ndarray
    _cloud_x: np.ndarray

    # ---------------- via 1: interpolacao de coeficientes ----------------
    def evaluate_coeff_interp(self, p_trap, p_flash) -> np.ndarray:
        from numpy.polynomial import chebyshev as C

        p_trap = np.atleast_1d(np.asarray(p_trap, dtype=float))
        p_flash = np.atleast_1d(np.asarray(p_flash, dtype=float))
        p_trap, p_flash = np.broadcast_arrays(p_trap, p_flash)
        out = np.empty(p_trap.shape, dtype=float)
        for i, (yt, pf) in enumerate(zip(p_trap.ravel(), p_flash.ravel())):
            lo = float(self._domain_lo_interp(pf))
            hi = float(self._domain_hi_interp(pf))
            coeffs = np.array([c(pf) for c in self._coeff_interps])
            cheb = C.Chebyshev(coeffs, domain=[lo, hi])
            out.flat[i] = cheb(yt)
        return out.reshape(p_trap.shape)

    # ---------------- via 2: interpolacao 2D direta na nuvem ----------------
    def evaluate_griddata(self, p_trap, p_flash, method: str = "cubic") -> np.ndarray:
        p_trap = np.atleast_1d(np.asarray(p_trap, dtype=float))
        p_flash = np.atleast_1d(np.asarray(p_flash, dtype=float))
        p_trap, p_flash = np.broadcast_arrays(p_trap, p_flash)
        shape = p_trap.shape
        pts = np.column_stack([self._cloud_y, self._cloud_param])
        query = np.column_stack([p_trap.ravel(), p_flash.ravel()])
        out = griddata(pts, self._cloud_x, query, method=method)
        nanmask = np.isnan(out)
        if np.any(nanmask):
            out[nanmask] = griddata(pts, self._cloud_x, query[nanmask], method="nearest")
        return out.reshape(shape)

    def evaluate(self, p_trap, p_flash, method: str = "coeff") -> np.ndarray:
        if method == "coeff":
            return self.evaluate_coeff_interp(p_trap, p_flash)
        if method == "griddata":
            return self.evaluate_griddata(p_trap, p_flash)
        raise ValueError("method deve ser 'coeff' ou 'griddata'")

    def compare_methods(self, p_trap_grid: np.ndarray, p_flash_grid: np.ndarray) -> dict:
        """Avalia as duas superficies num grid (p_trap x p_flash) e reporta a
        diferenca maxima relativa entre elas."""
        Pt, Pf = np.meshgrid(p_trap_grid, p_flash_grid, indexing="ij")
        a = self.evaluate_coeff_interp(Pt, Pf)
        b = self.evaluate_griddata(Pt, Pf)
        valid = np.isfinite(a) & np.isfinite(b)
        diff = np.abs(a - b)
        ref = np.maximum(np.abs(b), 1e-9)
        rel_diff = np.where(valid, diff / ref, np.nan)
        max_rel = float(np.nanmax(rel_diff)) if np.any(valid) else float("nan")
        return {
            "max_abs_diff": float(np.nanmax(diff[valid])) if np.any(valid) else float("nan"),
            "max_rel_diff": max_rel,
            "recommendation": (
                "interpolacao 2D direta sobre a nuvem digitalizada (griddata) e mais confiavel: "
                "nao depende de forcar o mesmo grau de modelo em todas as curvas"
                if max_rel > 0.02
                else "as duas vias concordam dentro de 2%; qualquer uma pode ser usada"
            ),
        }


def fit_family(
    curves: dict[float, tuple[np.ndarray, np.ndarray]],
    model: str = "poly3",
) -> FamilySurface:
    """curves: {p_flash: (y_pressao_purgador, x_fracao)} por curva, orientacao x=f(y).

    Reajusta cada curva com `model` (forcado, para coeficientes comparaveis)
    e monta os interpoladores de coeficiente e de dominio ao longo do
    parametro p_flash, alem da nuvem de pontos completa para a via 2."""
    params = np.array(sorted(curves.keys()), dtype=float)
    per_curve_fits: dict[float, FitResult] = {}
    coeff_matrix = []
    domain_lo = []
    domain_hi = []
    cloud_y, cloud_param, cloud_x = [], [], []

    for p in params:
        y, x = curves[p]
        y = np.asarray(y, dtype=float)
        x = np.asarray(x, dtype=float)
        best, all_results = fit_curve(y, x, model=model)
        per_curve_fits[p] = best
        cheb_coef = np.array(best.coeffs["chebyshev_coef"])
        coeff_matrix.append(cheb_coef)
        domain_lo.append(best.domain[0])
        domain_hi.append(best.domain[1])
        cloud_y.append(y)
        cloud_param.append(np.full_like(y, p))
        cloud_x.append(x)

    coeff_len = max(len(c) for c in coeff_matrix)
    coeff_matrix = np.array([np.pad(c, (0, coeff_len - len(c))) for c in coeff_matrix])

    domain_lo_interp = interp1d(params, domain_lo, kind="linear", fill_value="extrapolate")
    domain_hi_interp = interp1d(params, domain_hi, kind="linear", fill_value="extrapolate")
    kind = "cubic" if len(params) >= 4 else "linear"
    coeff_interps = [
        interp1d(params, coeff_matrix[:, j], kind=kind, fill_value="extrapolate") for j in range(coeff_len)
    ]

    return FamilySurface(
        params=params,
        per_curve_fits=per_curve_fits,
        model_name=model,
        coeff_len=coeff_len,
        _domain_lo_interp=domain_lo_interp,
        _domain_hi_interp=domain_hi_interp,
        _coeff_interps=coeff_interps,
        _cloud_y=np.concatenate(cloud_y),
        _cloud_param=np.concatenate(cloud_param),
        _cloud_x=np.concatenate(cloud_x),
    )
