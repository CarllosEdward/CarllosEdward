"""Etapa 3: ajuste e selecao de modelo.

Biblioteca de candidatos (polinomio 1-5 em base de Chebyshev, potencia,
exponencial, logaritmica, racional 1a/2a ordem, PCHIP como fallback nao
parametrico), com R2, R2 ajustado, RMSE, erro absoluto maximo, AICc,
verificacao de monotonicidade, e funcao inversa (analitica quando possivel,
por Brent no domino de validade caso contrario).
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from numpy.polynomial import chebyshev as C
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq, curve_fit


class ExtrapolationWarning(UserWarning):
    pass


@dataclass
class FitResult:
    name: str
    domain: tuple[float, float]
    predict_fn: Callable[[np.ndarray], np.ndarray] = field(repr=False)
    inverse_analytic: Callable[[np.ndarray], np.ndarray] | None = field(default=None, repr=False)
    coeffs: dict = field(default_factory=dict)
    n_params: int = 0
    r2: float = np.nan
    r2_adj: float = np.nan
    rmse: float = np.nan
    max_abs_err: float = np.nan
    max_abs_err_at: float = np.nan
    aicc: float = np.inf
    monotonic: bool = False
    derivative_sign: int = 0  # +1 crescente, -1 decrescente, 0 indefinido/oscila

    def predict(self, x) -> np.ndarray:
        x = np.atleast_1d(np.asarray(x, dtype=float))
        lo, hi = self.domain
        if np.any((x < lo - 1e-9) | (x > hi + 1e-9)):
            warnings.warn(
                f"Extrapolacao fora do dominio de validade [{lo:.6g}, {hi:.6g}] do modelo '{self.name}'.",
                ExtrapolationWarning,
                stacklevel=2,
            )
        return self.predict_fn(x)

    def inverse(self, y) -> np.ndarray:
        y = np.atleast_1d(np.asarray(y, dtype=float))
        lo, hi = self.domain
        y_lo, y_hi = sorted([float(self.predict_fn(np.array([lo]))[0]), float(self.predict_fn(np.array([hi]))[0])])
        if np.any((y < y_lo - 1e-9) | (y > y_hi + 1e-9)):
            warnings.warn(
                f"Extrapolacao (inversa) fora da faixa de valores validos [{y_lo:.6g}, {y_hi:.6g}] "
                f"do modelo '{self.name}'.",
                ExtrapolationWarning,
                stacklevel=2,
            )
        if self.inverse_analytic is not None:
            return self.inverse_analytic(y)
        if not self.monotonic:
            raise ValueError(
                f"Modelo '{self.name}' nao e monotonico no dominio ajustado; "
                "a inversa por Brent exige monotonicidade."
            )
        out = np.empty_like(y, dtype=float)
        for i, yi in enumerate(y):
            lo_b, hi_b = lo, hi
            f = lambda xx: float(self.predict_fn(np.array([xx]))[0]) - yi
            f_lo, f_hi = f(lo_b), f(hi_b)
            if f_lo * f_hi > 0:
                # fora da faixa estritamente coberta por Brent: extrapola linearmente pela borda mais proxima
                out[i] = lo_b if abs(f_lo) < abs(f_hi) else hi_b
                continue
            out[i] = brentq(f, lo_b, hi_b, xtol=1e-10)
        return out


# --------------------------------------------------------------------------
# Metricas
# --------------------------------------------------------------------------
def _metrics(y: np.ndarray, y_hat: np.ndarray, n_params: int) -> dict:
    n = len(y)
    resid = y - y_hat
    ss_res = float(np.sum(resid**2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
    dof = n - n_params - 1
    r2_adj = 1 - (1 - r2) * (n - 1) / dof if (dof > 0 and not np.isnan(r2)) else np.nan
    rmse = float(np.sqrt(ss_res / n))
    max_idx = int(np.argmax(np.abs(resid)))
    max_abs_err = float(np.abs(resid[max_idx]))

    k_eff = n_params + 1  # +1 pela variancia estimada, convencao usual de AIC/AICc
    if ss_res <= 0:
        aic = -np.inf
    else:
        aic = n * np.log(ss_res / n) + 2 * k_eff
    denom = n - k_eff - 1
    aicc = aic + (2 * k_eff * (k_eff + 1)) / denom if denom > 0 else np.inf

    return dict(
        r2=r2,
        r2_adj=r2_adj,
        rmse=rmse,
        max_abs_err=max_abs_err,
        max_abs_err_at=max_idx,
        aicc=aicc,
    )


def _check_monotonic(predict_fn, domain: tuple[float, float], n_samples: int = 400) -> tuple[bool, int]:
    xs = np.linspace(domain[0], domain[1], n_samples)
    ys = predict_fn(xs)
    d = np.diff(ys)
    d = d[np.abs(d) > 1e-12]
    if d.size == 0:
        return True, 0
    signs = np.sign(d)
    if np.all(signs >= 0):
        return True, 1
    if np.all(signs <= 0):
        return True, -1
    return False, 0


# --------------------------------------------------------------------------
# Candidatos
# --------------------------------------------------------------------------
def _fit_poly(x, y, degree: int) -> FitResult | None:
    try:
        cheb, extra = C.Chebyshev.fit(x, y, degree, full=True)
    except Exception:
        return None
    domain = (float(np.min(x)), float(np.max(x)))

    def predict_fn(xx, cheb=cheb):
        return cheb(xx)

    inverse_analytic = None
    if degree == 1:
        coefs = cheb.convert(kind=np.polynomial.Polynomial).coef  # [c0, c1]
        c0, c1 = (list(coefs) + [0.0, 0.0])[:2]
        if abs(c1) > 1e-300:
            inverse_analytic = lambda yy, c0=c0, c1=c1: (yy - c0) / c1

    y_hat = predict_fn(x)
    monotonic, sign = _check_monotonic(predict_fn, domain)
    m = _metrics(y, y_hat, n_params=degree + 1)
    return FitResult(
        name=f"poly{degree}",
        domain=domain,
        predict_fn=predict_fn,
        inverse_analytic=inverse_analytic,
        coeffs={"chebyshev_coef": cheb.coef.tolist(), "domain": cheb.domain.tolist()},
        n_params=degree + 1,
        monotonic=monotonic,
        derivative_sign=sign,
        **m,
    )


def _safe_curve_fit(f, x, y, p0, bounds=(-np.inf, np.inf), maxfev=20000):
    try:
        popt, _ = curve_fit(f, x, y, p0=p0, bounds=bounds, maxfev=maxfev)
        return popt
    except Exception:
        return None


def _fit_power(x, y) -> FitResult | None:
    if np.any(x <= 0):
        return None

    def f(x, a, b, c):
        return a * np.power(x, b) + c

    p0 = [1.0, 1.0, float(np.min(y))]
    popt = _safe_curve_fit(f, x, y, p0)
    if popt is None:
        return None
    a, b, c = popt
    domain = (float(np.min(x)), float(np.max(x)))
    predict_fn = lambda xx, a=a, b=b, c=c: a * np.power(xx, b) + c

    def inverse_analytic(yy, a=a, b=b, c=c):
        base = (yy - c) / a
        with np.errstate(invalid="ignore"):
            out = np.power(base, 1.0 / b)
        return out

    y_hat = predict_fn(x)
    monotonic, sign = _check_monotonic(predict_fn, domain)
    m = _metrics(y, y_hat, n_params=3)
    return FitResult(
        name="power",
        domain=domain,
        predict_fn=predict_fn,
        inverse_analytic=inverse_analytic,
        coeffs={"a": float(a), "b": float(b), "c": float(c)},
        n_params=3,
        monotonic=monotonic,
        derivative_sign=sign,
        **m,
    )


def _fit_exp(x, y) -> FitResult | None:
    def f(x, a, b, c):
        return a * np.exp(b * x) + c

    p0 = [float(np.ptp(y) or 1.0), 0.1, float(np.min(y))]
    popt = _safe_curve_fit(f, x, y, p0)
    if popt is None:
        return None
    a, b, c = popt
    domain = (float(np.min(x)), float(np.max(x)))
    predict_fn = lambda xx, a=a, b=b, c=c: a * np.exp(b * xx) + c

    def inverse_analytic(yy, a=a, b=b, c=c):
        base = (yy - c) / a
        with np.errstate(invalid="ignore"):
            out = np.log(base) / b
        return out

    y_hat = predict_fn(x)
    monotonic, sign = _check_monotonic(predict_fn, domain)
    m = _metrics(y, y_hat, n_params=3)
    return FitResult(
        name="exp",
        domain=domain,
        predict_fn=predict_fn,
        inverse_analytic=inverse_analytic,
        coeffs={"a": float(a), "b": float(b), "c": float(c)},
        n_params=3,
        monotonic=monotonic,
        derivative_sign=sign,
        **m,
    )


def _fit_log(x, y) -> FitResult | None:
    c0 = max(1e-6, -float(np.min(x)) + 1e-3)

    def f(x, a, c, d):
        return a * np.log(x + c) + d

    p0 = [float(np.ptp(y) or 1.0), c0, float(np.mean(y))]
    popt = _safe_curve_fit(f, x, y, p0, bounds=([-np.inf, 1e-9, -np.inf], [np.inf, np.inf, np.inf]))
    if popt is None:
        return None
    a, c, d = popt
    domain = (float(np.min(x)), float(np.max(x)))
    predict_fn = lambda xx, a=a, c=c, d=d: a * np.log(xx + c) + d

    def inverse_analytic(yy, a=a, c=c, d=d):
        return np.exp((yy - d) / a) - c

    y_hat = predict_fn(x)
    monotonic, sign = _check_monotonic(predict_fn, domain)
    m = _metrics(y, y_hat, n_params=3)
    return FitResult(
        name="log",
        domain=domain,
        predict_fn=predict_fn,
        inverse_analytic=inverse_analytic,
        coeffs={"a": float(a), "c": float(c), "d": float(d)},
        n_params=3,
        monotonic=monotonic,
        derivative_sign=sign,
        **m,
    )


def _fit_rational1(x, y) -> FitResult | None:
    def f(x, a, b, c):
        return (a * x + b) / (x + c)

    c0 = -float(np.min(x)) - 1.0
    p0 = [1.0, float(np.mean(y)), c0 if c0 < -1e-3 else -abs(np.max(x)) - 1.0]
    popt = _safe_curve_fit(f, x, y, p0)
    if popt is None:
        return None
    a, b, c = popt
    domain = (float(np.min(x)), float(np.max(x)))
    dense = np.linspace(domain[0], domain[1], 200)
    if np.any(np.abs(dense + c) < 1e-6):
        return None  # polo dentro do dominio de validade: candidato invalido
    predict_fn = lambda xx, a=a, b=b, c=c: (a * xx + b) / (xx + c)

    def inverse_analytic(yy, a=a, b=b, c=c):
        denom = yy - a
        with np.errstate(divide="ignore", invalid="ignore"):
            out = (b - c * yy) / denom
        return out

    y_hat = predict_fn(x)
    monotonic, sign = _check_monotonic(predict_fn, domain)
    m = _metrics(y, y_hat, n_params=3)
    return FitResult(
        name="rational1",
        domain=domain,
        predict_fn=predict_fn,
        inverse_analytic=inverse_analytic,
        coeffs={"a": float(a), "b": float(b), "c": float(c)},
        n_params=3,
        monotonic=monotonic,
        derivative_sign=sign,
        **m,
    )


def _fit_rational2(x, y) -> FitResult | None:
    def f(x, a, b, c, d, e):
        return (a * x**2 + b * x + c) / (x**2 + d * x + e)

    p0 = [0.0, 1.0, float(np.mean(y)), 0.0, float(np.max(x)) + 1.0]
    popt = _safe_curve_fit(f, x, y, p0, maxfev=40000)
    if popt is None:
        return None
    a, b, c, d, e = popt
    domain = (float(np.min(x)), float(np.max(x)))
    dense = np.linspace(domain[0], domain[1], 200)
    if np.any(np.abs(dense**2 + d * dense + e) < 1e-6):
        return None  # polo dentro do dominio de validade: candidato invalido
    predict_fn = lambda xx, a=a, b=b, c=c, d=d, e=e: (a * xx**2 + b * xx + c) / (xx**2 + d * xx + e)
    y_hat = predict_fn(x)
    monotonic, sign = _check_monotonic(predict_fn, domain)
    m = _metrics(y, y_hat, n_params=5)
    return FitResult(
        name="rational2",
        domain=domain,
        predict_fn=predict_fn,
        inverse_analytic=None,
        coeffs={"a": float(a), "b": float(b), "c": float(c), "d": float(d), "e": float(e)},
        n_params=5,
        monotonic=monotonic,
        derivative_sign=sign,
        **m,
    )


def _fit_pchip(x, y) -> FitResult:
    order = np.argsort(x)
    xs, ys = x[order], y[order]
    xs_u, idx_u = np.unique(xs, return_index=True)
    ys_u = ys[idx_u]
    pchip = PchipInterpolator(xs_u, ys_u, extrapolate=True)
    domain = (float(np.min(x)), float(np.max(x)))
    predict_fn = lambda xx, pchip=pchip: pchip(xx)
    y_hat = predict_fn(x)
    monotonic, sign = _check_monotonic(predict_fn, domain)
    m = _metrics(y, y_hat, n_params=len(xs_u))
    return FitResult(
        name="pchip",
        domain=domain,
        predict_fn=predict_fn,
        inverse_analytic=None,
        coeffs={"breakpoints_x": xs_u.tolist(), "breakpoints_y": ys_u.tolist()},
        n_params=len(xs_u),
        monotonic=monotonic,
        derivative_sign=sign,
        **m,
    )


# --------------------------------------------------------------------------
# Orquestracao
# --------------------------------------------------------------------------
def fit_all_candidates(x: np.ndarray, y: np.ndarray, poly_degrees=(1, 2, 3, 4, 5)) -> list[FitResult]:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    results: list[FitResult] = []
    for deg in poly_degrees:
        if len(x) > deg + 1:
            r = _fit_poly(x, y, deg)
            if r is not None:
                results.append(r)
    for fitter in (_fit_power, _fit_exp, _fit_log, _fit_rational1, _fit_rational2):
        r = fitter(x, y)
        if r is not None:
            results.append(r)
    results.append(_fit_pchip(x, y))
    return results


def select_best(results: list[FitResult], force: str | None = None) -> FitResult:
    if force is not None:
        for r in results:
            if r.name == force:
                return r
        raise ValueError(f"Modelo '{force}' nao encontrado entre os candidatos ajustados.")
    monotonic_ok = [r for r in results if r.monotonic]
    pool = monotonic_ok if monotonic_ok else results
    return min(pool, key=lambda r: r.aicc)


_SINGLE_FITTERS = {
    "power": _fit_power,
    "exp": _fit_exp,
    "log": _fit_log,
    "rational1": _fit_rational1,
    "rational2": _fit_rational2,
    "pchip": _fit_pchip,
}


def fit_curve(x: np.ndarray, y: np.ndarray, model: str | None = None, poly_degrees=(1, 2, 3, 4, 5)):
    """Ajusta todos os candidatos e seleciona o de menor AICc que passe na
    verificacao de monotonicidade (ou o modelo forcado por `model`).
    Retorna (best, all_results).

    Quando `model` forca um candidato especifico, ajusta APENAS esse
    candidato (nao a biblioteca inteira) -- mais rapido, e e o caminho
    tipico ao reconstruir um ajuste ja conhecido (ex.: export.py refazendo
    o mesmo ajuste registrado em ajuste.json)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if model is not None:
        if model.startswith("poly") and model[4:].isdigit():
            r = _fit_poly(x, y, int(model[4:]))
        elif model in _SINGLE_FITTERS:
            r = _SINGLE_FITTERS[model](x, y)
        else:
            r = None
        if r is None:
            raise ValueError(f"Nao foi possivel ajustar o modelo '{model}' aos dados fornecidos.")
        return r, [r]
    results = fit_all_candidates(x, y, poly_degrees=poly_degrees)
    best = select_best(results, force=None)
    return best, results


def fit_best_orientation(xy_x_of_y: tuple[np.ndarray, np.ndarray], xy_y_of_x: tuple[np.ndarray, np.ndarray]):
    """Ajusta a curva nas duas orientacoes (x=f(y) e y=f(x)) e escolhe a de
    menor RMSE relativo. `xy_x_of_y` = (y, x) pois e ajustado como x=f(y);
    `xy_y_of_x` = (x, y) pois e ajustado como y=f(x). Retorna
    (orientacao, best_fit, all_results)."""
    y_in, x_out = xy_x_of_y
    best_a, results_a = fit_curve(y_in, x_out)
    x_in, y_out = xy_y_of_x
    best_b, results_b = fit_curve(x_in, y_out)

    range_a = np.ptp(x_out) or 1.0
    range_b = np.ptp(y_out) or 1.0
    rel_rmse_a = best_a.rmse / range_a
    rel_rmse_b = best_b.rmse / range_b

    if rel_rmse_a <= rel_rmse_b:
        return "x_of_y", best_a, results_a
    return "y_of_x", best_b, results_b
