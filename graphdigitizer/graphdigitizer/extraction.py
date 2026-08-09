"""Etapa 2: extracao dos pontos das curvas.

Modo A - semiautomatico por semente: o usuario informa um pixel sobre cada
          curva; o algoritmo remove a grade e traca a curva coluna a coluna
          (ou linha a linha) a partir da semente.
Modo B - por cor (HSV), para curvas com cores distintas.
Modo C - manual, coleta de pontos por clique (matplotlib.ginput) ou lista
          de pontos ja clicados, para figuras degradadas.

Saida comum: DataFrame com colunas curva, x, y, x_px, y_px.

Duas orientacoes de traçado sao suportadas porque, nesta familia de curvas,
a inclinacao em relacao a x fica quase vertical na parte inferior do
grafico (Fig. 14.1.3): traçar "linha a linha" (x como funcao de y) e muito
mais bem condicionado do que "coluna a coluna" (y como funcao de x) nessa
regiao. A escolha final entre as duas fica a cargo de fitting.py, que ajusta
ambas e compara o RMSE.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import cv2
import numpy as np
import pandas as pd

Orientation = Literal["x_of_y", "y_of_x"]


# --------------------------------------------------------------------------
# Carregamento e binarizacao
# --------------------------------------------------------------------------
def load_gray(path: str) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Nao foi possivel ler a imagem: {path}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def load_bgr(path: str) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Nao foi possivel ler a imagem: {path}")
    return img


def ink_mask_otsu(gray: np.ndarray) -> np.ndarray:
    """Mascara booleana de pixels 'tinta' (grade + curvas + texto), por Otsu."""
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    _, mask = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return mask.astype(bool)


def ink_mask_adaptive(gray: np.ndarray, block_size: int = 35, C: int = 10) -> np.ndarray:
    mask = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, C
    )
    return mask.astype(bool)


# --------------------------------------------------------------------------
# Remocao de grade
# --------------------------------------------------------------------------
def remove_gridlines_hough(
    gray: np.ndarray,
    ink_mask: np.ndarray,
    min_line_length_frac: float = 0.35,
    line_thickness: int = 3,
    angle_tol_deg: float = 3.0,
    return_bounds: bool = False,
):
    """Detecta linhas retas longas (a grade, incluindo as bordas do
    retangulo de plotagem) via transformada de Hough probabilistica e as
    subtrai da mascara de tinta. Preserva as curvas (que nao sao retas
    longas nem alinhadas aos eixos).

    Se `return_bounds=True`, tambem retorna a caixa delimitadora
    (u_min, u_max, v_min, v_max) do retangulo de plotagem, estimada a
    partir da extensao das proprias linhas de grade/borda detectadas. Isso
    e usado para impedir que o tracado por semente escape do grafico e
    passe a seguir rotulos/texto fora da area de plotagem."""
    h, w = gray.shape
    edges = (ink_mask.astype(np.uint8)) * 255
    min_len = int(min_line_length_frac * max(h, w))
    lines = cv2.HoughLinesP(
        edges, 1, np.pi / 180, threshold=120, minLineLength=min_len, maxLineGap=4
    )
    grid_mask = np.zeros_like(ink_mask, dtype=np.uint8)
    xs: list[float] = []
    ys: list[float] = []
    if lines is not None:
        for x1, y1, x2, y2 in lines.reshape(-1, 4):
            angle = np.degrees(np.arctan2(y2 - y1, x2 - x1)) % 180
            is_horizontal = angle < angle_tol_deg or angle > 180 - angle_tol_deg
            is_vertical = abs(angle - 90) < angle_tol_deg
            if is_horizontal or is_vertical:
                cv2.line(grid_mask, (x1, y1), (x2, y2), 1, thickness=line_thickness)
                xs.extend([x1, x2])
                ys.extend([y1, y2])
    curve_mask = ink_mask & ~grid_mask.astype(bool)
    # fecha pequenas lacunas deixadas onde uma curva cruzava uma linha de grade removida
    closed = cv2.morphologyEx(
        curve_mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)
    )
    result = closed.astype(bool)
    if not return_bounds:
        return result
    if xs and ys:
        bounds = (int(min(xs)), int(max(xs)), int(min(ys)), int(max(ys)))
    else:
        bounds = (0, w - 1, 0, h - 1)
    return result, bounds


def remove_gridlines_morph(
    ink_mask: np.ndarray, min_thickness_px: float = 2.2, open_kernel: int = 2
) -> np.ndarray:
    """Alternativa por espessura: grade e fina/clara, curva e espessa/escura.
    Usa a transformada de distancia dentro de cada componente conexo para
    estimar a espessura local e descarta componentes finos."""
    opened = cv2.morphologyEx(
        ink_mask.astype(np.uint8),
        cv2.MORPH_OPEN,
        np.ones((open_kernel, open_kernel), np.uint8),
    )
    n_labels, labels = cv2.connectedComponents(opened, connectivity=8)
    dist = cv2.distanceTransform(opened, cv2.DIST_L2, 5)
    keep = np.zeros_like(opened, dtype=bool)
    for lbl in range(1, n_labels):
        comp = labels == lbl
        thickness = 2.0 * dist[comp].mean() if comp.any() else 0.0
        if thickness >= min_thickness_px:
            keep |= comp
    return keep


# --------------------------------------------------------------------------
# Tracado por semente
# --------------------------------------------------------------------------
def _estimate_thickness(mask: np.ndarray, primary: int, secondary: float) -> float:
    """Espessura (em px) do aglomerado de tinta que contem (primary, secondary)."""
    row = mask[int(round(primary))]
    idx = np.nonzero(row)[0]
    if idx.size == 0:
        return 3.0
    i_nearest = int(np.argmin(np.abs(idx.astype(float) - secondary)))
    breaks = np.flatnonzero(np.diff(idx) > 1)
    starts = np.concatenate([[0], breaks + 1])
    ends = np.concatenate([breaks, [len(idx) - 1]])
    run_i = int(np.clip(np.searchsorted(starts, i_nearest, side="right") - 1, 0, len(starts) - 1))
    return float(idx[ends[run_i]] - idx[starts[run_i]] + 1)


def _trace_1d(
    mask: np.ndarray,
    seed_primary: int,
    seed_secondary: float,
    window: int,
    max_gap: int,
    slope_fit_points: int = 8,
):
    """mask indexada [primary, secondary]. Caminha a partir de seed_primary
    nos dois sentidos. Em cada indice primario, restringe os candidatos a
    um raio estreito (aprox. a espessura propria da curva, medida na
    semente) em torno da posicao PREVISTA por regressao linear dos ultimos
    `slope_fit_points` pontos encontrados -- nao apenas do ultimo ponto,
    pois a diferenca entre 2 pontos consecutivos e dominada por ruido de
    quantizacao de pixel quando a inclinacao real e sub-pixel.

    O raio estreito (em vez de tomar a mediana de toda a janela de busca,
    maior, usada so para verificar se ha tinta por perto) e o que permite
    separar duas curvas que se tocam ou se cruzam: mesmo quando as duas se
    sobrepoem totalmente em pixel por 1-2 colunas/linhas, cada tracado
    continua sua propria extrapolacao linear e volta a capturar apenas os
    pixels da sua propria curva assim que elas se separam de novo -- sem
    nunca ter misturado a mediana com a curva vizinha."""
    n_primary, n_secondary = mask.shape
    result: dict[int, float] = {}
    own_thickness = _estimate_thickness(mask, seed_primary, seed_secondary)
    radius = max(own_thickness, 3.0)

    def walk(rng):
        history = [(float(seed_primary), float(seed_secondary))]
        gap = 0
        for p in rng:
            if len(history) >= 2:
                recent = history[-slope_fit_points:]
                ps = np.array([h[0] for h in recent])
                ss = np.array([h[1] for h in recent])
                A = np.vstack([ps, np.ones_like(ps)]).T
                slope, intercept = np.linalg.lstsq(A, ss, rcond=None)[0]
                predicted = slope * p + intercept
            else:
                predicted = history[-1][1]
            lo = max(0, int(round(predicted)) - window)
            hi = min(n_secondary, int(round(predicted)) + window + 1)
            row = mask[p, lo:hi]
            idx = np.nonzero(row)[0]
            if idx.size == 0:
                gap += 1
                if gap > max_gap:
                    break
                continue
            gap = 0
            candidates = lo + idx.astype(float)
            near = candidates[np.abs(candidates - predicted) <= radius]
            if near.size:
                secondary = float(np.median(near))
            else:
                secondary = float(candidates[np.argmin(np.abs(candidates - predicted))])
            result[p] = secondary
            history.append((float(p), secondary))

    seed_p = int(round(seed_primary))
    result[seed_p] = float(seed_secondary)
    walk(range(seed_p + 1, n_primary))
    walk(range(seed_p - 1, -1, -1))
    return result


def trace_curve(mask: np.ndarray, seed_u: float, seed_v: float, orientation: Orientation, window: int = 12, max_gap: int = 8):
    """Traca uma curva a partir de um pixel semente (u, v).

    orientation='x_of_y' -> caminha linha a linha (v), retorna u=g(v).
    orientation='y_of_x' -> caminha coluna a coluna (u), retorna v=g(u).
    """
    if orientation == "x_of_y":
        result = _trace_1d(mask, seed_primary=seed_v, seed_secondary=seed_u, window=window, max_gap=max_gap)
        v = np.array(sorted(result.keys()), dtype=float)
        u = np.array([result[int(p)] for p in v], dtype=float)
    else:
        result = _trace_1d(mask.T, seed_primary=seed_u, seed_secondary=seed_v, window=window, max_gap=max_gap)
        u = np.array(sorted(result.keys()), dtype=float)
        v = np.array([result[int(p)] for p in u], dtype=float)
    return u, v


def _smooth_savgol(values: np.ndarray, window: int, poly: int) -> np.ndarray:
    from scipy.signal import savgol_filter

    n = len(values)
    w = min(window, n if n % 2 == 1 else n - 1)
    if w <= poly or w < 3:
        return values
    return savgol_filter(values, window_length=w, polyorder=poly)


@dataclass
class Seed:
    name: str
    u: float
    v: float


def extract_curves_seed(
    image_path: str,
    seeds: list[Seed],
    orientation: Orientation = "x_of_y",
    window: int = 12,
    max_gap: int = 8,
    grid_method: Literal["hough", "morph"] = "hough",
    calibration=None,
    smooth: bool = True,
    savgol_window: int = 11,
    savgol_poly: int = 3,
    bounds_px: tuple[int, int, int, int] | None = None,
) -> pd.DataFrame:
    """Modo A: extracao semiautomatica por semente.

    `bounds_px`, se fornecido, e (u_min, u_max, v_min, v_max): a caixa do
    retangulo de plotagem, usada para impedir que o tracado escape para
    fora do grafico (rotulos, titulo, texto dos eixos). Quando omitido e
    `grid_method='hough'`, a caixa e estimada automaticamente a partir da
    extensao das linhas de grade/borda detectadas.
    """
    gray = load_gray(image_path)
    ink = ink_mask_otsu(gray)
    if grid_method == "hough":
        curve_mask, auto_bounds = remove_gridlines_hough(gray, ink, return_bounds=True)
        if bounds_px is None:
            bounds_px = auto_bounds
    else:
        curve_mask = remove_gridlines_morph(ink)

    if bounds_px is not None:
        u_min, u_max, v_min, v_max = bounds_px
        clipped = np.zeros_like(curve_mask)
        clipped[v_min : v_max + 1, u_min : u_max + 1] = curve_mask[v_min : v_max + 1, u_min : u_max + 1]
        curve_mask = clipped

    rows = []
    for seed in seeds:
        u, v = trace_curve(curve_mask, seed.u, seed.v, orientation=orientation, window=window, max_gap=max_gap)
        if len(u) == 0:
            continue
        order = np.argsort(v if orientation == "x_of_y" else u)
        u, v = u[order], v[order]
        if smooth:
            if orientation == "x_of_y":
                u = _smooth_savgol(u, savgol_window, savgol_poly)
            else:
                v = _smooth_savgol(v, savgol_window, savgol_poly)
        if calibration is not None:
            x, y = calibration.px_to_data(u, v)
        else:
            x = np.full_like(u, np.nan)
            y = np.full_like(v, np.nan)
        rows.append(pd.DataFrame({"curva": seed.name, "x": x, "y": y, "x_px": u, "y_px": v}))

    if not rows:
        return pd.DataFrame(columns=["curva", "x", "y", "x_px", "y_px"])
    return pd.concat(rows, ignore_index=True)


# --------------------------------------------------------------------------
# Modo B: por cor
# --------------------------------------------------------------------------
def color_mask_hsv(bgr: np.ndarray, seed_u: int, seed_v: int, tol: tuple[int, int, int] = (10, 60, 60)) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    target = hsv[int(round(seed_v)), int(round(seed_u))].astype(int)
    lo = np.clip(target - np.array(tol), 0, 255)
    hi = np.clip(target + np.array(tol), 0, 255)
    mask = cv2.inRange(hsv, lo.astype(np.uint8), hi.astype(np.uint8))
    return mask.astype(bool)


def extract_curves_color(
    image_path: str,
    seeds: list[Seed],
    orientation: Orientation = "y_of_x",
    tol: tuple[int, int, int] = (10, 60, 60),
    window: int = 12,
    max_gap: int = 8,
    calibration=None,
    smooth: bool = True,
    savgol_window: int = 11,
    savgol_poly: int = 3,
) -> pd.DataFrame:
    """Modo B: segmentacao por cor em HSV, tolerancia ajustavel por curva."""
    bgr = load_bgr(image_path)
    rows = []
    for seed in seeds:
        mask = color_mask_hsv(bgr, seed.u, seed.v, tol=tol)
        u, v = trace_curve(mask, seed.u, seed.v, orientation=orientation, window=window, max_gap=max_gap)
        if len(u) == 0:
            continue
        order = np.argsort(v if orientation == "x_of_y" else u)
        u, v = u[order], v[order]
        if smooth:
            if orientation == "x_of_y":
                u = _smooth_savgol(u, savgol_window, savgol_poly)
            else:
                v = _smooth_savgol(v, savgol_window, savgol_poly)
        if calibration is not None:
            x, y = calibration.px_to_data(u, v)
        else:
            x = np.full_like(u, np.nan)
            y = np.full_like(v, np.nan)
        rows.append(pd.DataFrame({"curva": seed.name, "x": x, "y": y, "x_px": u, "y_px": v}))
    if not rows:
        return pd.DataFrame(columns=["curva", "x", "y", "x_px", "y_px"])
    return pd.concat(rows, ignore_index=True)


# --------------------------------------------------------------------------
# Modo C: manual
# --------------------------------------------------------------------------
def points_to_dataframe(points_px: dict[str, list[tuple[float, float]]], calibration=None) -> pd.DataFrame:
    """Constroi o DataFrame padrao a partir de pontos clicados manualmente."""
    rows = []
    for name, pts in points_px.items():
        pts = np.asarray(pts, dtype=float)
        u, v = pts[:, 0], pts[:, 1]
        if calibration is not None:
            x, y = calibration.px_to_data(u, v)
        else:
            x = np.full_like(u, np.nan)
            y = np.full_like(v, np.nan)
        rows.append(pd.DataFrame({"curva": name, "x": x, "y": y, "x_px": u, "y_px": v}))
    if not rows:
        return pd.DataFrame(columns=["curva", "x", "y", "x_px", "y_px"])
    return pd.concat(rows, ignore_index=True)


def extract_curves_manual(image_path: str, curve_names: list[str], n_points: int = 15, calibration=None) -> pd.DataFrame:
    """Modo C: coleta interativa por clique (matplotlib.ginput).

    Requer um backend grafico interativo; leva o usuario a clicar
    `n_points` pontos por curva, na ordem de `curve_names`. Para uso
    headless, prefira `points_to_dataframe` com pontos ja coletados
    (por exemplo, exportados da interface Streamlit)."""
    import matplotlib.pyplot as plt

    bgr = load_bgr(image_path)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    points_px: dict[str, list[tuple[float, float]]] = {}
    fig, ax = plt.subplots()
    ax.imshow(rgb)
    for name in curve_names:
        ax.set_title(f"Clique {n_points} pontos sobre a curva '{name}' (ordem qualquer)")
        fig.canvas.draw()
        pts = plt.ginput(n_points, timeout=0)
        points_px[name] = pts
    plt.close(fig)
    return points_to_dataframe(points_px, calibration=calibration)


# --------------------------------------------------------------------------
# Visualizacao rapida (sobreposicao de pontos extraidos, sem ajuste)
# --------------------------------------------------------------------------
def draw_points_overlay(image_path: str, df: pd.DataFrame, out_path: str) -> None:
    import matplotlib.pyplot as plt

    bgr = load_bgr(image_path)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    fig, ax = plt.subplots(figsize=(8, 9))
    ax.imshow(rgb)
    for name, g in df.groupby("curva"):
        ax.plot(g["x_px"], g["y_px"], ".", markersize=3, label=str(name))
    ax.legend(fontsize=7, loc="upper left", ncol=2)
    ax.set_title("Pontos extraidos (Modo A/B/C) sobre a imagem original")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
