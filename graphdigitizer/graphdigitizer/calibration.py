"""Etapa 1: calibracao de eixos (pixel <-> unidade de engenharia).

Suporta:
- escala linear ou logaritmica, independente por eixo;
- correcao de rotacao/cisalhamento via 2 pontos por eixo (afim) ou
  homografia completa a partir de 4 cantos do retangulo de plotagem;
- persistencia em calibration.json.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np

Scale = Literal["linear", "log"]


def _forward(values: np.ndarray, scale: Scale) -> np.ndarray:
    if scale == "log":
        if np.any(values <= 0):
            raise ValueError("Escala logaritmica exige valores > 0.")
        return np.log10(values)
    return values


def _inverse(values: np.ndarray, scale: Scale) -> np.ndarray:
    if scale == "log":
        return 10.0**values
    return values


@dataclass
class AxisCalibration:
    """Mapeamento 1D pixel -> valor de dado, por eixo, feito de 2+ pontos."""

    px: np.ndarray  # coordenadas de pixel (u para x, v para y)
    values: np.ndarray  # valores reais correspondentes
    scale: Scale = "linear"
    slope: float = field(init=False)
    intercept: float = field(init=False)

    def __post_init__(self):
        self.px = np.asarray(self.px, dtype=float)
        self.values = np.asarray(self.values, dtype=float)
        if self.px.shape[0] < 2:
            raise ValueError("Sao necessarios ao menos 2 pontos de referencia por eixo.")
        y = _forward(self.values, self.scale)
        # ajuste linear (minimos quadrados) pixel -> valor transformado
        A = np.vstack([self.px, np.ones_like(self.px)]).T
        self.slope, self.intercept = np.linalg.lstsq(A, y, rcond=None)[0]

    def px_to_value(self, px: np.ndarray) -> np.ndarray:
        px = np.asarray(px, dtype=float)
        y = self.slope * px + self.intercept
        return _inverse(y, self.scale)

    def value_to_px(self, value: np.ndarray) -> np.ndarray:
        value = np.asarray(value, dtype=float)
        y = _forward(value, self.scale)
        return (y - self.intercept) / self.slope

    def to_dict(self) -> dict:
        return {
            "px": self.px.tolist(),
            "values": self.values.tolist(),
            "scale": self.scale,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "AxisCalibration":
        return cls(px=np.array(d["px"]), values=np.array(d["values"]), scale=d.get("scale", "linear"))


@dataclass
class Calibration:
    """Calibracao completa de uma figura: eixo X, eixo Y, e homografia opcional.

    Se `homography` for fornecida (4 cantos do retangulo de plotagem em pixel
    mapeados para os 4 cantos em coordenadas de dado), ela e usada para
    corrigir rotacao/perspectiva antes da conversao 1D por eixo. Caso
    contrario, usa-se apenas o ajuste afim independente por eixo (suficiente
    para a maioria dos graficos escaneados sem distorcao de perspectiva).
    """

    x_axis: AxisCalibration
    y_axis: AxisCalibration
    homography: np.ndarray | None = None
    image_path: str | None = None
    image_sha256: str | None = None

    # ---------- construcao a partir de 4 cantos (homografia completa) ----------
    @classmethod
    def from_corners(
        cls,
        corners_px: np.ndarray,
        corners_data: np.ndarray,
        x_scale: Scale = "linear",
        y_scale: Scale = "linear",
        image_path: str | None = None,
    ) -> "Calibration":
        """corners_px/corners_data: 4x2 arrays, ordem [inf-esq, inf-dir, sup-dir, sup-esq]."""
        import cv2

        corners_px = np.asarray(corners_px, dtype=np.float32)
        data = np.asarray(corners_data, dtype=float)
        data_t = np.column_stack(
            [_forward(data[:, 0], x_scale), _forward(data[:, 1], y_scale)]
        ).astype(np.float32)
        H, _ = cv2.findHomography(corners_px, data_t, method=0)

        x_axis = AxisCalibration(px=corners_px[[0, 1], 0], values=data[[0, 1], 0], scale=x_scale)
        y_axis = AxisCalibration(px=corners_px[[0, 3], 1], values=data[[0, 3], 1], scale=y_scale)
        return cls(x_axis=x_axis, y_axis=y_axis, homography=H, image_path=image_path)

    # ---------- conversao vetorizada ----------
    def px_to_data(self, u, v):
        u = np.atleast_1d(np.asarray(u, dtype=float))
        v = np.atleast_1d(np.asarray(v, dtype=float))
        if self.homography is not None:
            pts = np.column_stack([u, v, np.ones_like(u)])
            out = (self.homography @ pts.T).T
            out = out[:, :2] / out[:, 2:3]
            x = _inverse(out[:, 0], self.x_axis.scale)
            y = _inverse(out[:, 1], self.y_axis.scale)
        else:
            x = self.x_axis.px_to_value(u)
            y = self.y_axis.px_to_value(v)
        return x, y

    def data_to_px(self, x, y):
        x = np.atleast_1d(np.asarray(x, dtype=float))
        y = np.atleast_1d(np.asarray(y, dtype=float))
        if self.homography is not None:
            xt = _forward(x, self.x_axis.scale)
            yt = _forward(y, self.y_axis.scale)
            Hinv = np.linalg.inv(self.homography)
            pts = np.column_stack([xt, yt, np.ones_like(xt)])
            out = (Hinv @ pts.T).T
            out = out[:, :2] / out[:, 2:3]
            u, v = out[:, 0], out[:, 1]
        else:
            u = self.x_axis.value_to_px(x)
            v = self.y_axis.value_to_px(y)
        return u, v

    # ---------- persistencia ----------
    def to_dict(self) -> dict:
        return {
            "x_axis": self.x_axis.to_dict(),
            "y_axis": self.y_axis.to_dict(),
            "homography": self.homography.tolist() if self.homography is not None else None,
            "image_path": self.image_path,
            "image_sha256": self.image_sha256,
        }

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2))

    @classmethod
    def from_dict(cls, d: dict) -> "Calibration":
        h = d.get("homography")
        return cls(
            x_axis=AxisCalibration.from_dict(d["x_axis"]),
            y_axis=AxisCalibration.from_dict(d["y_axis"]),
            homography=np.array(h) if h is not None else None,
            image_path=d.get("image_path"),
            image_sha256=d.get("image_sha256"),
        )

    @classmethod
    def load(cls, path: str | Path) -> "Calibration":
        return cls.from_dict(json.loads(Path(path).read_text()))

    @classmethod
    def from_two_points_per_axis(
        cls,
        x_px: tuple[float, float],
        x_values: tuple[float, float],
        y_px: tuple[float, float],
        y_values: tuple[float, float],
        x_scale: Scale = "linear",
        y_scale: Scale = "linear",
        image_path: str | None = None,
    ) -> "Calibration":
        return cls(
            x_axis=AxisCalibration(px=np.array(x_px), values=np.array(x_values), scale=x_scale),
            y_axis=AxisCalibration(px=np.array(y_px), values=np.array(y_values), scale=y_scale),
            image_path=image_path,
        )


def image_sha256(path: str | Path) -> str:
    import hashlib

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
