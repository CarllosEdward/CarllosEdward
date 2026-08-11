"""Balanço térmico de caldeira pelo método direto (ASME PTC 4).

Implementa os modos direto (vazão de combustível conhecida, incógnita o
rendimento) e inverso (rendimento imposto, incógnita a vazão de
combustível), na sequência da seção 7 do template
``rendimento-caldeira-direto`` v1.0.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from . import steam
from .errors import ModoAmbiguoError
from .fuel import Fuel, pci_como_recebido
from .units import P_ATM_BAR, bar_g_to_bar_a

logger = logging.getLogger(__name__)


@dataclass
class BoilerCase:
    """Caso de entrada do balanço térmico de caldeira."""

    # produção
    m_v_kg_h: float
    p_v_bar_g: float
    t_v_c: float | None = None
    x_v: float = 1.0
    # água e purga
    t_ag_c: float = 0.0
    p_tubulao_bar_g: float | None = None
    b_purga: float = 0.02
    incluir_purga: bool = True
    # combustível
    fuel: Fuel | None = None
    m_c_kg_h: float | None = None
    eta: float | None = None
    # identificação
    caso: str = ""
    premissas_pendentes: list[str] = field(default_factory=list)

    def modo(self) -> str:
        """Retorna ``"direto"`` ou ``"inverso"`` conforme o campo preenchido.

        Levanta ``ModoAmbiguoError`` se ``m_c_kg_h`` e ``eta`` vierem os
        dois preenchidos, ou os dois vazios.
        """
        tem_m_c = self.m_c_kg_h is not None
        tem_eta = self.eta is not None
        if tem_m_c and tem_eta:
            raise ModoAmbiguoError(
                "BoilerCase recebeu m_c_kg_h e eta preenchidos ao mesmo tempo; "
                "escolha o modo direto (m_c_kg_h) ou o inverso (eta)."
            )
        if not tem_m_c and not tem_eta:
            raise ModoAmbiguoError(
                "BoilerCase não recebeu m_c_kg_h nem eta; escolha o modo direto "
                "(m_c_kg_h) ou o inverso (eta)."
            )
        return "direto" if tem_m_c else "inverso"


@dataclass
class BoilerResult:
    """Resultado do balanço térmico, com todo intermediário preservado.

    A memória mostra substituição numérica equação por equação, e não há
    como mostrar o que não foi guardado.
    """

    modo: str
    p_abs_bar_a: float
    t_sat_c: float
    superaquecimento_k: float
    h_v_kj_kg: float
    h_p_kj_kg: float
    h_ag_kj_kg: float
    pci_u_mj_kg: float
    q_util_mj_h: float
    m_p_kg_h: float
    q_purga_mj_h: float
    q_absorvido_mj_h: float
    q_comb_mj_h: float
    q_perdas_mj_h: float
    m_c_kg_h: float
    eta: float
    cec_kg_t: float
    m_c_seco_kg_h: float
    m_h2o_combustivel_kg_h: float
    m_ag_kg_h: float
    peso_purga_pct: float


def _h_v(case: BoilerCase, p_v_bar_a: float) -> steam.SteamState:
    """Entalpia do vapor produzido, Eq. (0) implícita da seção 4 do template."""
    if case.t_v_c is not None:
        return steam.superheated(p_v_bar_a, case.t_v_c)
    if case.x_v >= 1.0:
        return steam.saturated_vapor(p_v_bar_a)
    return steam.wet_vapor(p_v_bar_a, case.x_v)


def resolver_estados(case: BoilerCase) -> tuple[steam.SteamState, steam.SteamState, steam.SteamState]:
    """Resolve os três estados de água/vapor do balanço: vapor, líquido saturado e água de alimentação.

    Isolado de ``calcular`` para reuso pelo ``--cross-check`` do CLI, que
    precisa dos ``SteamState`` completos (não só das entalpias) para
    comparar contra o CoolProp.
    """
    p_v_bar_a = bar_g_to_bar_a(case.p_v_bar_g, P_ATM_BAR)
    p_tubulao_bar_g = case.p_tubulao_bar_g if case.p_tubulao_bar_g is not None else case.p_v_bar_g
    p_tubulao_bar_a = bar_g_to_bar_a(p_tubulao_bar_g, P_ATM_BAR)

    estado_v = _h_v(case, p_v_bar_a)
    estado_p = steam.saturated_liquid(p_tubulao_bar_a)
    estado_ag = steam.compressed_liquid(p_tubulao_bar_a, case.t_ag_c)
    return estado_v, estado_p, estado_ag


def calcular(case: BoilerCase) -> BoilerResult:
    """Executa o balanço térmico direto (ASME PTC 4) para ``case``.

    Referência normativa: ASME PTC 4-2013, método direto (input-output).
    Sequência conforme a seção 7 do template ``rendimento-caldeira-direto``
    v1.0.
    """
    modo = case.modo()
    logger.info("Iniciando balanço, caso='%s', modo=%s", case.caso, modo)

    # 1. Pressões absolutas.
    p_v_bar_a = bar_g_to_bar_a(case.p_v_bar_g, P_ATM_BAR)
    p_tubulao_bar_g = case.p_tubulao_bar_g if case.p_tubulao_bar_g is not None else case.p_v_bar_g
    p_tubulao_bar_a = bar_g_to_bar_a(p_tubulao_bar_g, P_ATM_BAR)
    logger.info("p_v_bar_a=%.4f p_tubulao_bar_a=%.4f", p_v_bar_a, p_tubulao_bar_a)

    # 2., 3., 4. Entalpias do vapor produzido, do líquido saturado no tubulão (base da
    # purga) e da água de alimentação, na pressão do tubulão.
    estado_v, estado_p, estado_ag = resolver_estados(case)
    t_sat_c = steam.t_sat(p_v_bar_a)
    superaquecimento_k = (case.t_v_c - t_sat_c) if case.t_v_c is not None else 0.0

    # 5. PCI como recebido, Eq. (1).
    pci_u_mj_kg = pci_como_recebido(case.fuel)
    logger.info("pci_u_mj_kg=%.6f", pci_u_mj_kg)

    # 6. Calor útil, purga e calor absorvido, Eq. (2) e Eq. (3).
    q_util_mj_h = case.m_v_kg_h * (estado_v.h_kj_kg - estado_ag.h_kj_kg) / 1000.0
    m_p_kg_h = case.b_purga * case.m_v_kg_h
    q_purga_mj_h = m_p_kg_h * (estado_p.h_kj_kg - estado_ag.h_kj_kg) / 1000.0
    q_absorvido_mj_h = q_util_mj_h + (q_purga_mj_h if case.incluir_purga else 0.0)
    logger.info(
        "q_util_mj_h=%.4f m_p_kg_h=%.4f q_purga_mj_h=%.4f q_absorvido_mj_h=%.4f (incluir_purga=%s)",
        q_util_mj_h,
        m_p_kg_h,
        q_purga_mj_h,
        q_absorvido_mj_h,
        case.incluir_purga,
    )

    # 7. Combustível e rendimento, modo direto ou inverso.
    if modo == "direto":
        m_c_kg_h = case.m_c_kg_h
        q_comb_mj_h = m_c_kg_h * pci_u_mj_kg
        eta = q_absorvido_mj_h / q_comb_mj_h
    else:
        eta = case.eta
        q_comb_mj_h = q_absorvido_mj_h / eta
        m_c_kg_h = q_comb_mj_h / pci_u_mj_kg
    logger.info("modo=%s m_c_kg_h=%.4f q_comb_mj_h=%.4f eta=%.6f", modo, m_c_kg_h, q_comb_mj_h, eta)

    q_perdas_mj_h = q_comb_mj_h - q_absorvido_mj_h

    # 8. Consumo específico de combustível.
    cec_kg_t = m_c_kg_h / case.m_v_kg_h * 1000.0

    m_c_seco_kg_h = m_c_kg_h * (1.0 - case.fuel.umidade)
    m_h2o_combustivel_kg_h = m_c_kg_h * case.fuel.umidade
    m_ag_kg_h = case.m_v_kg_h + m_p_kg_h
    peso_purga_pct = q_purga_mj_h / q_absorvido_mj_h * 100.0

    return BoilerResult(
        modo=modo,
        p_abs_bar_a=p_v_bar_a,
        t_sat_c=t_sat_c,
        superaquecimento_k=superaquecimento_k,
        h_v_kj_kg=estado_v.h_kj_kg,
        h_p_kj_kg=estado_p.h_kj_kg,
        h_ag_kj_kg=estado_ag.h_kj_kg,
        pci_u_mj_kg=pci_u_mj_kg,
        q_util_mj_h=q_util_mj_h,
        m_p_kg_h=m_p_kg_h,
        q_purga_mj_h=q_purga_mj_h,
        q_absorvido_mj_h=q_absorvido_mj_h,
        q_comb_mj_h=q_comb_mj_h,
        q_perdas_mj_h=q_perdas_mj_h,
        m_c_kg_h=m_c_kg_h,
        eta=eta,
        cec_kg_t=cec_kg_t,
        m_c_seco_kg_h=m_c_seco_kg_h,
        m_h2o_combustivel_kg_h=m_h2o_combustivel_kg_h,
        m_ag_kg_h=m_ag_kg_h,
        peso_purga_pct=peso_purga_pct,
    )
