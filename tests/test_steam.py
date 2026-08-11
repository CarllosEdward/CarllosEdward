"""Testes de steam.py: pontos de verificação da IAPWS-IF97 e comportamento de erro."""

from __future__ import annotations

import pytest

from mcalc import steam
from mcalc.errors import EstadoIncompativelError, OutOfRangeError, PremissaInvalidaError

_TOL_REL = 1e-5


def _prox(valor: float, esperado: float, tol_rel: float = _TOL_REL) -> bool:
    return abs(valor - esperado) <= abs(esperado) * tol_rel


# Pontos de verificação publicados na release IAPWS-IF97, Região 1 (líquido comprimido, Tabela 5).
_REGIAO_1 = [
    (3.0, 300.0, 115.331273, 0.392294792),
    (80.0, 300.0, 184.142828, 0.368563852),
    (3.0, 500.0, 975.542239, 2.58041912),
]

# Região 2 (vapor, Tabela 15).
_REGIAO_2 = [
    (0.0035, 300.0, 2549.91145, 8.52238967),
    (0.0035, 700.0, 3335.68375, 10.1749996),
    (30.0, 700.0, 2631.49474, 5.17540298),
]

# Região 4, pressão de saturação (Tabela 35).
_REGIAO_4 = [
    (300.0, 0.00353658941),
    (500.0, 2.63889776),
    (600.0, 12.3443146),
]


@pytest.mark.parametrize("p_mpa,t_k,h_esperado,s_esperado", _REGIAO_1)
def test_regiao_1_liquido_comprimido(p_mpa, t_k, h_esperado, s_esperado):
    p_bar_a = p_mpa * 10.0
    t_c = t_k - 273.15
    estado = steam.compressed_liquid(p_bar_a, t_c)
    assert _prox(estado.h_kj_kg, h_esperado)
    assert _prox(estado.s_kj_kg_k, s_esperado)


@pytest.mark.parametrize("p_mpa,t_k,h_esperado,s_esperado", _REGIAO_2)
def test_regiao_2_vapor_superaquecido(p_mpa, t_k, h_esperado, s_esperado):
    p_bar_a = p_mpa * 10.0
    t_c = t_k - 273.15
    estado = steam.superheated(p_bar_a, t_c)
    assert _prox(estado.h_kj_kg, h_esperado)
    assert _prox(estado.s_kj_kg_k, s_esperado)


@pytest.mark.parametrize("t_k,p_esperado_mpa", _REGIAO_4)
def test_regiao_4_pressao_saturacao(t_k, p_esperado_mpa):
    t_c = t_k - 273.15
    p_bar_a = steam.p_sat(t_c)
    assert _prox(p_bar_a / 10.0, p_esperado_mpa)


def test_estado_errado_superheated_levanta_excecao():
    with pytest.raises(EstadoIncompativelError):
        steam.superheated(88.013, 250.0)


def test_agua_comprimida_difere_do_saturado_na_temperatura():
    """Trava o comportamento contra a simplificação de aproximar por líquido saturado."""
    comprimida = steam.compressed_liquid(88.013, 120.0)
    saturada_na_temp = steam.saturated_liquid(steam.p_sat(120.0))
    diferenca = comprimida.h_kj_kg - saturada_na_temp.h_kj_kg
    assert 5.5 <= diferenca <= 6.5


def test_saturated_vapor_x_igual_1():
    estado = steam.saturated_vapor(88.013)
    assert estado.x == 1.0
    assert estado.phase == "saturated_vapor"


def test_saturated_liquid_x_igual_0():
    estado = steam.saturated_liquid(88.013)
    assert estado.x == 0.0
    assert estado.phase == "saturated_liquid"


def test_wet_vapor_titulo_intermediario():
    estado = steam.wet_vapor(88.013, 0.9)
    assert estado.x == 0.9
    assert estado.phase == "two_phase"
    saturado = steam.saturated_vapor(88.013)
    assert estado.h_kj_kg < saturado.h_kj_kg


def test_wet_vapor_titulo_fora_da_faixa():
    with pytest.raises(PremissaInvalidaError):
        steam.wet_vapor(88.013, 1.5)


def test_pressao_fora_da_faixa_levanta_out_of_range():
    with pytest.raises(OutOfRangeError):
        steam.superheated(1200.0, 500.0)


def test_temperatura_fora_da_faixa_levanta_out_of_range():
    with pytest.raises(OutOfRangeError):
        steam.compressed_liquid(10.0, 900.0)


def test_compressed_liquid_estado_errado_levanta_excecao():
    with pytest.raises(EstadoIncompativelError):
        steam.compressed_liquid(88.013, 350.0)
