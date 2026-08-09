"""Equacao de referencia IAPWS-IF97 para validacao fisica (Etapa 5, camada 3).

fracao = (hf(P1) - hf(P2)) / hfg(P2)

P1 = pressao absoluta no purgador (pressure on traps).
P2 = pressao absoluta do flash steam.

As pressoes de entrada desta API sao manometricas (bar g), seguindo a
convencao dos eixos da Fig. 14.1.3 do manual Spirax Sarco.
"""
from __future__ import annotations

from functools import lru_cache

ATM_BAR = 1.01325  # pressao atmosferica padrao, bar


def _require_iapws():
    try:
        from iapws import IAPWS97
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "O pacote 'iapws' e necessario para a validacao fisica. "
            "Instale com: pip install iapws"
        ) from exc
    return IAPWS97


def barg_to_mpa(p_barg: float) -> float:
    """Converte pressao manometrica (bar g) para pressao absoluta (MPa)."""
    return (p_barg + ATM_BAR) * 0.1


@lru_cache(maxsize=4096)
def _saturated_liquid_enthalpy_mpa(p_mpa: float) -> float:
    IAPWS97 = _require_iapws()
    return IAPWS97(P=p_mpa, x=0).h


@lru_cache(maxsize=4096)
def _saturated_vapor_enthalpy_mpa(p_mpa: float) -> float:
    IAPWS97 = _require_iapws()
    return IAPWS97(P=p_mpa, x=1).h


def hf_barg(p_barg: float) -> float:
    """Entalpia de liquido saturado (kJ/kg) na pressao manometrica dada."""
    return _saturated_liquid_enthalpy_mpa(round(barg_to_mpa(p_barg), 9))


def hfg_barg(p_barg: float) -> float:
    """Entalpia de vaporizacao (kJ/kg) na pressao manometrica dada."""
    p_mpa = round(barg_to_mpa(p_barg), 9)
    return _saturated_vapor_enthalpy_mpa(p_mpa) - _saturated_liquid_enthalpy_mpa(p_mpa)


def flash_fraction(p_trap_barg: float, p_flash_barg: float) -> float:
    """Fracao massica de flash steam, kg flash / kg condensado.

    p_trap_barg: pressao (manometrica, bar g) a montante do purgador (P1).
    p_flash_barg: pressao (manometrica, bar g) do vaso de flash (P2).
    """
    if p_trap_barg <= p_flash_barg:
        return 0.0
    hf1 = hf_barg(p_trap_barg)
    hf2 = hf_barg(p_flash_barg)
    hfg2 = hfg_barg(p_flash_barg)
    return max(0.0, (hf1 - hf2) / hfg2)
