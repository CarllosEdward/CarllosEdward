"""Camada IAPWS-IF97. Único ponto do pacote que toca propriedades de água e vapor.

Nenhum outro módulo do pacote importa ``iapws``. Toda função pública recebe
pressão em bar absoluto e temperatura em Celsius (fronteira de engenharia) e
converte para MPa e Kelvin (núcleo SI) uma única vez, aqui dentro.

Faixa de validade da formulação: 273,15 K a 1073,15 K, até 100 MPa.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from iapws import IAPWS97

from .errors import EstadoIncompativelError, OutOfRangeError, PremissaInvalidaError
from .units import bar_a_to_mpa, c_to_k, k_to_c, mpa_to_bar_a

logger = logging.getLogger(__name__)

_T_MIN_K = 273.15
_T_MAX_K = 1073.15
_P_MAX_MPA = 100.0
_P_CRIT_MPA = 22.064
"""Pressão crítica da água. Acima dela não existe curva de saturação (região 4)."""

_SOURCE = "IAPWS-IF97 (iapws 1.5.5)"


@dataclass(frozen=True)
class SteamState:
    """Estado termodinâmico da água/vapor resolvido pela IAPWS-IF97."""

    p_bar_a: float
    t_c: float
    h_kj_kg: float
    s_kj_kg_k: float
    rho_kg_m3: float
    x: float | None
    phase: str
    source: str = _SOURCE


def _validar_faixa(p_mpa: float, t_k: float) -> None:
    if not (0.0 < p_mpa <= _P_MAX_MPA):
        raise OutOfRangeError(
            f"Pressão {mpa_to_bar_a(p_mpa):.4f} bar(a) fora da faixa da IAPWS-IF97 "
            f"(0 a {mpa_to_bar_a(_P_MAX_MPA):.2f} bar(a))."
        )
    if not (_T_MIN_K <= t_k <= _T_MAX_K):
        raise OutOfRangeError(
            f"Temperatura {k_to_c(t_k):.2f} °C fora da faixa da IAPWS-IF97 "
            f"({k_to_c(_T_MIN_K):.2f} a {k_to_c(_T_MAX_K):.2f} °C)."
        )


def _resolver(**kwargs: float) -> IAPWS97:
    try:
        estado = IAPWS97(**kwargs)
    except (ValueError, NotImplementedError, ArithmeticError) as exc:
        raise OutOfRangeError(f"IAPWS-IF97 não resolveu o estado {kwargs}: {exc}") from exc
    if getattr(estado, "status", 1) != 1:
        raise OutOfRangeError(
            f"IAPWS-IF97 não resolveu o estado {kwargs}: {getattr(estado, 'msg', 'falha desconhecida')}"
        )
    logger.debug("IAPWS-IF97 resolvido: entrada=%s h=%.4f kJ/kg s=%.6f kJ/kg.K", kwargs, estado.h, estado.s)
    return estado


def t_sat(p_bar_a: float) -> float:
    """Temperatura de saturação, em °C, para a pressão informada em bar(a)."""
    p_mpa = bar_a_to_mpa(p_bar_a)
    _validar_faixa(p_mpa, _T_MIN_K)
    estado = _resolver(P=p_mpa, x=0)
    return float(k_to_c(estado.T))


def p_sat(t_c: float) -> float:
    """Pressão de saturação, em bar(a), para a temperatura informada em °C."""
    t_k = c_to_k(t_c)
    _validar_faixa(0.0 + 1e-9, t_k)
    estado = _resolver(T=t_k, x=0)
    return float(mpa_to_bar_a(estado.P))


def superheated(p_bar_a: float, t_c: float) -> SteamState:
    """Vapor superaquecido na saída do superaquecedor.

    Levanta ``EstadoIncompativelError`` se ``t_c`` não estiver acima da
    temperatura de saturação na pressão informada: chamar esta função para
    o estado errado é erro de entrada, não arredondamento.
    """
    p_mpa = bar_a_to_mpa(p_bar_a)
    if p_mpa < _P_CRIT_MPA:
        t_sat_c = t_sat(p_bar_a)
        if t_c <= t_sat_c:
            raise EstadoIncompativelError(
                f"t_c={t_c:.2f} °C não está acima de t_sat={t_sat_c:.2f} °C em "
                f"{p_bar_a:.4f} bar(a); o estado não é vapor superaquecido."
            )
    t_k = c_to_k(t_c)
    _validar_faixa(p_mpa, t_k)
    estado = _resolver(P=p_mpa, T=t_k)
    if estado.x is not None and 0.0 <= estado.x < 1.0:
        raise EstadoIncompativelError(
            f"IAPWS-IF97 resolveu {p_bar_a:.4f} bar(a)/{t_c:.2f} °C como bifásico (x={estado.x:.4f})."
        )
    logger.debug("superheated: p=%.4f bar(a) t=%.2f C -> h=%.4f kJ/kg", p_bar_a, t_c, estado.h)
    return SteamState(
        p_bar_a=p_bar_a,
        t_c=t_c,
        h_kj_kg=float(estado.h),
        s_kj_kg_k=float(estado.s),
        rho_kg_m3=float(estado.rho),
        x=None,
        phase="superheated",
    )


def saturated_vapor(p_bar_a: float) -> SteamState:
    """Vapor saturado seco (título 1) na pressão informada."""
    p_mpa = bar_a_to_mpa(p_bar_a)
    _validar_faixa(p_mpa, _T_MIN_K)
    estado = _resolver(P=p_mpa, x=1)
    logger.debug("saturated_vapor: p=%.4f bar(a) -> h=%.4f kJ/kg", p_bar_a, estado.h)
    return SteamState(
        p_bar_a=p_bar_a,
        t_c=float(k_to_c(estado.T)),
        h_kj_kg=float(estado.h),
        s_kj_kg_k=float(estado.s),
        rho_kg_m3=float(estado.rho),
        x=1.0,
        phase="saturated_vapor",
    )


def saturated_liquid(p_bar_a: float) -> SteamState:
    """Líquido saturado (título 0) na pressão informada, base da purga no tubulão."""
    p_mpa = bar_a_to_mpa(p_bar_a)
    _validar_faixa(p_mpa, _T_MIN_K)
    estado = _resolver(P=p_mpa, x=0)
    logger.debug("saturated_liquid: p=%.4f bar(a) -> h=%.4f kJ/kg", p_bar_a, estado.h)
    return SteamState(
        p_bar_a=p_bar_a,
        t_c=float(k_to_c(estado.T)),
        h_kj_kg=float(estado.h),
        s_kj_kg_k=float(estado.s),
        rho_kg_m3=float(estado.rho),
        x=0.0,
        phase="saturated_liquid",
    )


def wet_vapor(p_bar_a: float, x: float) -> SteamState:
    """Vapor com título ``x`` (0 a 1) na pressão informada."""
    if not (0.0 <= x <= 1.0):
        raise PremissaInvalidaError(f"Título x={x} fora da faixa fisicamente válida (0 a 1).")
    p_mpa = bar_a_to_mpa(p_bar_a)
    _validar_faixa(p_mpa, _T_MIN_K)
    estado = _resolver(P=p_mpa, x=x)
    if x == 1.0:
        fase = "saturated_vapor"
    elif x == 0.0:
        fase = "saturated_liquid"
    else:
        fase = "two_phase"
    logger.debug("wet_vapor: p=%.4f bar(a) x=%.4f -> h=%.4f kJ/kg", p_bar_a, x, estado.h)
    return SteamState(
        p_bar_a=p_bar_a,
        t_c=float(k_to_c(estado.T)),
        h_kj_kg=float(estado.h),
        s_kj_kg_k=float(estado.s),
        rho_kg_m3=float(estado.rho),
        x=float(x),
        phase=fase,
    )


def compressed_liquid(p_bar_a: float, t_c: float) -> SteamState:
    """Água comprimida (líquida, sub-resfriada) na pressão e temperatura informadas.

    Não aproxima por líquido saturado na temperatura: a 88 bar(a) e 120 °C a
    diferença para o saturado é de cerca de 6 kJ/kg, e ela entra no
    resultado do balanço.
    """
    p_mpa = bar_a_to_mpa(p_bar_a)
    t_k = c_to_k(t_c)
    _validar_faixa(p_mpa, t_k)
    if p_mpa < _P_CRIT_MPA:
        t_sat_c = t_sat(p_bar_a)
        if t_c >= t_sat_c:
            raise EstadoIncompativelError(
                f"t_c={t_c:.2f} °C não está abaixo de t_sat={t_sat_c:.2f} °C em "
                f"{p_bar_a:.4f} bar(a); o estado não é água comprimida."
            )
    estado = _resolver(P=p_mpa, T=t_k)
    if estado.phase not in ("Liquid", "Compressible liquid"):
        raise EstadoIncompativelError(
            f"IAPWS-IF97 resolveu {p_bar_a:.4f} bar(a)/{t_c:.2f} °C como fase '{estado.phase}', "
            "não líquida."
        )
    logger.debug("compressed_liquid: p=%.4f bar(a) t=%.2f C -> h=%.4f kJ/kg", p_bar_a, t_c, estado.h)
    return SteamState(
        p_bar_a=p_bar_a,
        t_c=t_c,
        h_kj_kg=float(estado.h),
        s_kj_kg_k=float(estado.s),
        rho_kg_m3=float(estado.rho),
        x=None,
        phase="compressed_liquid",
    )


def cross_check(estado: SteamState, tolerancia_pct: float = 0.05) -> float | None:
    """Compara ``estado.h_kj_kg`` contra CoolProp, se instalado.

    Retorna o desvio percentual, ou ``None`` se o CoolProp não estiver
    disponível. Levanta ``OutOfRangeError`` se o desvio ultrapassar
    ``tolerancia_pct``. O desvio é registrado no log, não na memória.
    """
    try:
        import CoolProp.CoolProp as CP
    except ImportError:
        logger.debug("CoolProp não instalado; cross-check ignorado.")
        return None

    p_pa = bar_a_to_mpa(estado.p_bar_a) * 1e6
    if estado.x is not None:
        h_coolprop_j_kg = CP.PropsSI("H", "P", p_pa, "Q", estado.x, "Water")
    else:
        h_coolprop_j_kg = CP.PropsSI("H", "P", p_pa, "T", c_to_k(estado.t_c), "Water")
    h_coolprop_kj_kg = h_coolprop_j_kg / 1000.0

    desvio_pct = abs(estado.h_kj_kg - h_coolprop_kj_kg) / abs(h_coolprop_kj_kg) * 100.0
    logger.info(
        "cross-check CoolProp: IAPWS-IF97=%.4f kJ/kg CoolProp=%.4f kJ/kg desvio=%.5f%%",
        estado.h_kj_kg,
        h_coolprop_kj_kg,
        desvio_pct,
    )
    if desvio_pct > tolerancia_pct:
        raise OutOfRangeError(
            f"Desvio de {desvio_pct:.5f}% entre IAPWS-IF97 e CoolProp excede a tolerância "
            f"de {tolerancia_pct}% em p={estado.p_bar_a:.4f} bar(a), t={estado.t_c:.2f} °C."
        )
    return desvio_pct
