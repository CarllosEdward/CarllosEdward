"""Constantes e conversões de unidade. Sem lógica de processo.

Convenção obrigatória do pacote inteiro: toda variável carrega a unidade
no nome (``h_v_kj_kg``, ``m_v_kg_h``, ``q_util_mj_h``, ``p_v_bar_g``).
A fronteira do pacote fala em unidade de engenharia (bar(g), °C, kg/h,
MJ/kg); o núcleo fala SI da biblioteca de vapor (MPa, K, kJ/kg). A
conversão acontece uma vez, na entrada de ``steam.py``.
"""

from __future__ import annotations

P_ATM_BAR = 1.01325
"""Pressão atmosférica padrão, em bar."""

H_LV_25C_MJ_KG = 2.442
"""Calor latente de vaporização da água a 25 °C, em MJ/kg."""


def bar_g_to_bar_a(p_bar_g: float, p_atm_bar: float = P_ATM_BAR) -> float:
    """Converte pressão manométrica para pressão absoluta, em bar."""
    return p_bar_g + p_atm_bar


def bar_a_to_mpa(p_bar_a: float) -> float:
    """Converte bar absoluto para MPa."""
    return p_bar_a / 10.0


def mpa_to_bar_a(p_mpa: float) -> float:
    """Converte MPa para bar absoluto."""
    return p_mpa * 10.0


def c_to_k(t_c: float) -> float:
    """Converte Celsius para Kelvin."""
    return t_c + 273.15


def k_to_c(t_k: float) -> float:
    """Converte Kelvin para Celsius."""
    return t_k - 273.15


def kg_h_to_t_h(m_kg_h: float) -> float:
    """Converte kg/h para t/h."""
    return m_kg_h / 1000.0


def mj_h_to_mw(q_mj_h: float) -> float:
    """Converte MJ/h para MW (divisor 3600)."""
    return q_mj_h / 3600.0


def fmt_pt(valor: float, casas: int) -> str:
    """Formata ``valor`` na convenção numérica brasileira de texto corrido e tabela.

    Vírgula decimal, ponto como separador de milhar (``12,5``, ``509.242``).
    Função de apresentação de baixo nível, sem contexto de LaTeX; ``report.fmt``
    a reusa para o contexto ``"texto"`` e implementa por conta própria o
    contexto ``"equacao"``, que exige convenção diferente dentro de blocos ``$$``.
    """
    bruto = f"{valor:,.{casas}f}"
    parte_int, _, parte_dec = bruto.partition(".")
    parte_int_pt = parte_int.replace(",", ".")
    return f"{parte_int_pt},{parte_dec}" if parte_dec else parte_int_pt
