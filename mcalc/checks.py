"""Verificações e critérios de aceitação, seção 9 do template ``rendimento-caldeira-direto``."""

from __future__ import annotations

from dataclasses import dataclass

from .boiler_direct import BoilerCase, BoilerResult
from .fuel import Fuel
from .units import fmt_pt

_ETA_MIN = 0.60
_ETA_MAX = 0.80
_UMIDADE_MAX_VALIDADE = 0.55
_FECHAMENTO_AGUA_TOL_PCT = 3.0
_PCI_SECO_BIOMASSA_LIMITE_MJ_KG = 22.0
"""Heurística: combustíveis com PCI seco abaixo deste valor são tratados como biomassa
para fins da verificação de faixa de rendimento; carvões ficam tipicamente acima."""


@dataclass(frozen=True)
class Check:
    """Um item da tabela de verificações da memória."""

    verificacao: str
    criterio: str
    situacao: str
    veredito: str  # "aprovado" | "atencao" | "reprovado" | "nao_aplicavel"


def _eh_biomassa(fuel: Fuel) -> bool:
    return fuel.pci_seco_mj_kg < _PCI_SECO_BIOMASSA_LIMITE_MJ_KG


def _check_faixa_rendimento(case: BoilerCase, result: BoilerResult) -> Check:
    criterio = f"{_ETA_MIN:.0%} a {_ETA_MAX:.0%}"
    situacao = f"eta = {fmt_pt(result.eta, 4)} ({fmt_pt(result.eta * 100, 1)}%)"
    if _ETA_MIN <= result.eta <= _ETA_MAX:
        return Check("Faixa de rendimento, biomassa úmida", criterio, situacao, "aprovado")
    if result.eta > _ETA_MAX and _eh_biomassa(case.fuel):
        situacao += (
            ". Rendimento acima da faixa esperada para biomassa úmida: a suspeita recai "
            "sobre a medição de vazão de combustível (balança de correia), não sobre o "
            "desempenho da caldeira."
        )
        return Check("Faixa de rendimento, biomassa úmida", criterio, situacao, "reprovado")
    return Check("Faixa de rendimento, biomassa úmida", criterio, situacao, "reprovado")


def _check_umidade(case: BoilerCase) -> Check:
    criterio = f"U <= {_UMIDADE_MAX_VALIDADE:.0%}"
    situacao = f"U = {fmt_pt(case.fuel.umidade, 4)} ({fmt_pt(case.fuel.umidade * 100, 1)}%)"
    if case.fuel.umidade <= _UMIDADE_MAX_VALIDADE:
        return Check("Umidade do combustível", criterio, situacao, "aprovado")
    situacao += ". Fora da validade das hipóteses do cálculo."
    return Check("Umidade do combustível", criterio, situacao, "reprovado")


def _check_fechamento_agua(result: BoilerResult) -> Check:
    criterio = f"m_ag ≈ m_v + m_p, dentro de {_FECHAMENTO_AGUA_TOL_PCT:.0f}%"
    situacao = (
        f"m_ag = {fmt_pt(result.m_ag_kg_h, 1)} kg/h calculado como m_v + m_p, sem medição "
        "independente de água de alimentação nesta memória para conferir o fechamento."
    )
    return Check("Fechamento do balanço de água", criterio, situacao, "atencao")


def _check_estabilidade_campanha() -> Check:
    return Check(
        "Estabilidade da campanha",
        "Carga estável por 2 h",
        "Cálculo de projeto, sem campanha de medição associada.",
        "nao_aplicavel",
    )


def _check_estado_vapor(case: BoilerCase, result: BoilerResult) -> Check:
    criterio = "Superaquecimento acima de 0 K quando a entrada declarar vapor superaquecido"
    if case.t_v_c is None:
        return Check("Estado do vapor", criterio, "Entrada declara vapor saturado.", "nao_aplicavel")
    situacao = f"Superaquecimento = {fmt_pt(result.superaquecimento_k, 2)} K"
    if result.superaquecimento_k > 0.0:
        return Check("Estado do vapor", criterio, situacao, "aprovado")
    situacao += ". Entrada declara vapor superaquecido, mas a IAPWS-IF97 resolveu estado bifásico."
    return Check("Estado do vapor", criterio, situacao, "reprovado")


def _check_peso_purga(result: BoilerResult) -> Check:
    return Check(
        "Peso da purga",
        "Informativo",
        f"q_purga / q_absorvido = {fmt_pt(result.peso_purga_pct, 2)}%",
        "nao_aplicavel",
    )


def rodar_checks(case: BoilerCase, result: BoilerResult) -> list[Check]:
    """Executa todas as verificações da seção 9 e retorna a lista de ``Check``.

    Cada premissa em ``case.premissas_pendentes`` vira um ``Check`` adicional
    com veredito ``"atencao"``: o cálculo não trava por premissa não
    confirmada, apenas declara e segue.
    """
    checks = [
        _check_faixa_rendimento(case, result),
        _check_umidade(case),
        _check_fechamento_agua(result),
        _check_estabilidade_campanha(),
        _check_estado_vapor(case, result),
        _check_peso_purga(result),
    ]
    for premissa in case.premissas_pendentes:
        checks.append(
            Check(
                verificacao=f"Premissa pendente: {premissa}",
                criterio="Confirmar antes de campanha ou medição de campo.",
                situacao="Não confirmada nesta memória; ver seção de sensibilidade.",
                veredito="atencao",
            )
        )
    return checks
