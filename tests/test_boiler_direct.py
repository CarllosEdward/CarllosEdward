"""Testes de regressão do balanço térmico de caldeira, seção 12 do descritivo."""

from __future__ import annotations

import pytest

from mcalc.boiler_direct import BoilerCase, calcular
from mcalc.errors import ModoAmbiguoError
from mcalc.fuel import Fuel

_TOL_REL = 1e-3  # 0,1%


def _prox(valor: float, esperado: float) -> bool:
    return abs(valor - esperado) <= abs(esperado) * _TOL_REL


@pytest.fixture
def fuel_acai() -> Fuel:
    return Fuel(
        nome="Caroço de açaí",
        pci_seco_mj_kg=17.875,
        umidade=0.20,
        fonte_pci="ASTM D5865, laudo de 2026-08-05",
        h_lv_mj_kg=2.442,
    )


@pytest.fixture
def caso_a(fuel_acai: Fuel) -> BoilerCase:
    return BoilerCase(
        m_v_kg_h=180000,
        p_v_bar_g=87,
        t_v_c=480,
        x_v=1.0,
        t_ag_c=120,
        p_tubulao_bar_g=87,
        b_purga=0.02,
        incluir_purga=True,
        fuel=fuel_acai,
        eta=0.75,
        caso="Caldeira 180 t/h, vapor superaquecido 87 bar(g) / 480 °C, caroço de açaí a 20 % de umidade",
    )


@pytest.fixture
def fuel_carvao() -> Fuel:
    return Fuel(nome="Carvão", pci_seco_mj_kg=26.0, umidade=0.10, fonte_pci="literatura", h_lv_mj_kg=2.44)


@pytest.fixture
def caso_b(fuel_carvao: Fuel) -> BoilerCase:
    return BoilerCase(
        m_v_kg_h=100000,
        p_v_bar_g=100,
        t_v_c=None,
        x_v=1.0,
        t_ag_c=80,
        p_tubulao_bar_g=100,
        b_purga=0.02,
        incluir_purga=True,
        fuel=fuel_carvao,
        eta=0.80,
        caso="Caldeira 100 t/h, vapor saturado 100 bar(g), carvão a 10 % de umidade",
    )


_ESPERADO_A = {
    "p_abs_bar_a": 88.013,
    "t_sat_c": 301.75,
    "h_v_kj_kg": 3338.97,
    "h_p_kj_kg": 1354.61,
    "h_ag_kj_kg": 509.85,
    "pci_u_mj_kg": 13.812,
    "q_util_mj_h": 509242,
    "m_p_kg_h": 3600,
    "q_purga_mj_h": 3041,
    "q_comb_mj_h": 683044,
    "m_c_kg_h": 49454,
    "cec_kg_t": 274.7,
}

_ESPERADO_B = {
    "h_v_kj_kg": 2723.62,
    "h_p_kj_kg": 1412.24,
    "h_ag_kj_kg": 342.95,
    "pci_u_mj_kg": 23.156,
    "q_util_mj_h": 238066,
    "q_comb_mj_h": 300256,
    "m_c_kg_h": 12967,
    "cec_kg_t": 129.7,
}


def test_caso_a_modo_inverso(caso_a: BoilerCase):
    resultado = calcular(caso_a)
    assert resultado.modo == "inverso"
    for campo, esperado in _ESPERADO_A.items():
        assert _prox(getattr(resultado, campo), esperado), f"{campo}: {getattr(resultado, campo)} != {esperado}"


def test_caso_b_modo_inverso(caso_b: BoilerCase):
    resultado = calcular(caso_b)
    assert resultado.modo == "inverso"
    for campo, esperado in _ESPERADO_B.items():
        assert _prox(getattr(resultado, campo), esperado), f"{campo}: {getattr(resultado, campo)} != {esperado}"


def test_ida_e_volta_caso_a(caso_a: BoilerCase, fuel_acai: Fuel):
    resultado_inverso = calcular(caso_a)

    caso_direto = BoilerCase(
        m_v_kg_h=caso_a.m_v_kg_h,
        p_v_bar_g=caso_a.p_v_bar_g,
        t_v_c=caso_a.t_v_c,
        x_v=caso_a.x_v,
        t_ag_c=caso_a.t_ag_c,
        p_tubulao_bar_g=caso_a.p_tubulao_bar_g,
        b_purga=caso_a.b_purga,
        incluir_purga=caso_a.incluir_purga,
        fuel=fuel_acai,
        m_c_kg_h=resultado_inverso.m_c_kg_h,
        caso=caso_a.caso,
    )
    resultado_direto = calcular(caso_direto)
    assert resultado_direto.modo == "direto"
    assert abs(resultado_direto.eta - 0.75) < 1e-9


def test_modo_ambiguo_dois_preenchidos(fuel_acai: Fuel):
    caso = BoilerCase(
        m_v_kg_h=180000, p_v_bar_g=87, t_v_c=480, t_ag_c=120, fuel=fuel_acai, m_c_kg_h=1000, eta=0.5
    )
    with pytest.raises(ModoAmbiguoError):
        caso.modo()


def test_modo_ambiguo_nenhum_preenchido(fuel_acai: Fuel):
    caso = BoilerCase(m_v_kg_h=180000, p_v_bar_g=87, t_v_c=480, t_ag_c=120, fuel=fuel_acai)
    with pytest.raises(ModoAmbiguoError):
        caso.modo()


def test_purga_excluida_do_numerador_reduz_eta(caso_a: BoilerCase, fuel_acai: Fuel):
    caso_com_m_c = BoilerCase(
        m_v_kg_h=caso_a.m_v_kg_h,
        p_v_bar_g=caso_a.p_v_bar_g,
        t_v_c=caso_a.t_v_c,
        t_ag_c=caso_a.t_ag_c,
        p_tubulao_bar_g=caso_a.p_tubulao_bar_g,
        b_purga=caso_a.b_purga,
        incluir_purga=True,
        fuel=fuel_acai,
        m_c_kg_h=49454.0,
        caso=caso_a.caso,
    )
    caso_sem_purga = BoilerCase(**{**caso_com_m_c.__dict__, "incluir_purga": False})
    resultado_com = calcular(caso_com_m_c)
    resultado_sem = calcular(caso_sem_purga)
    assert resultado_sem.eta < resultado_com.eta
    # a purga em si é sempre calculada e reportada, independentemente da escolha
    assert resultado_sem.q_purga_mj_h == pytest.approx(resultado_com.q_purga_mj_h)


def test_wet_vapor_x_menor_que_1(fuel_carvao: Fuel):
    caso = BoilerCase(
        m_v_kg_h=100000,
        p_v_bar_g=100,
        t_v_c=None,
        x_v=0.98,
        t_ag_c=80,
        b_purga=0.02,
        fuel=fuel_carvao,
        eta=0.80,
        caso="teste x<1",
    )
    resultado = calcular(caso)
    assert resultado.superaquecimento_k == 0.0
    assert resultado.h_v_kj_kg < 2723.62
