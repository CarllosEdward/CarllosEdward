"""Testes de report.py: convenções de LaTeX, contagem de blocos e .docx."""

from __future__ import annotations

import shutil

import pytest

from mcalc.boiler_direct import BoilerCase, calcular
from mcalc.checks import rodar_checks
from mcalc.fuel import Fuel
from mcalc.report import contar_blocos_equacao, contar_omath, escrever_memoria, fmt, gerar_markdown, nome_arquivo


@pytest.fixture
def fuel_acai() -> Fuel:
    return Fuel(
        nome="Caroço de açaí",
        pci_seco_mj_kg=17.875,
        umidade=0.20,
        fonte_pci="ASTM D5865",
        h_lv_mj_kg=2.442,
    )


@pytest.fixture
def caso_a(fuel_acai: Fuel) -> BoilerCase:
    return BoilerCase(
        m_v_kg_h=180000,
        p_v_bar_g=87,
        t_v_c=480,
        t_ag_c=120,
        p_tubulao_bar_g=87,
        b_purga=0.02,
        incluir_purga=True,
        fuel=fuel_acai,
        eta=0.75,
        caso="Caldeira 180 t/h, vapor superaquecido 87 bar(g) / 480 °C, caroço de açaí a 20 % de umidade",
        premissas_pendentes=["Rendimento de 75 % imposto, não medido em campanha"],
    )


@pytest.fixture
def markdown_caso_a(caso_a: BoilerCase) -> str:
    resultado = calcular(caso_a)
    checks = rodar_checks(caso_a, resultado)
    return gerar_markdown(caso_a, resultado, checks, data_iso="2026-08-11")


def test_fmt_texto():
    assert fmt(12.5, 1) == "12,5"
    assert fmt(509242.0, 0) == "509.242"


def test_fmt_equacao():
    assert fmt(12.5, 1, "equacao") == "12{,}5"
    assert fmt(509242.0, 0, "equacao") == "509\\,242"


def test_fmt_contexto_invalido():
    with pytest.raises(ValueError):
        fmt(1.0, 0, "invalido")


def test_nome_arquivo_sem_barra():
    nome = nome_arquivo("2026-08-11", "Caldeira 180 t/h, teste")
    assert "/" not in nome
    assert nome.startswith("2026-08-11 - MC - ")
    assert nome.endswith(".md")


def test_markdown_tem_frontmatter(markdown_caso_a: str):
    assert markdown_caso_a.startswith("---\n")
    assert "tipo: memoria-de-calculo" in markdown_caso_a
    assert 'template: "rendimento-caldeira-direto"' in markdown_caso_a
    assert "premissas_pendentes:" in markdown_caso_a


def test_markdown_secoes_na_ordem(markdown_caso_a: str):
    secoes = [
        "## Objetivo",
        "## Escopo e hipóteses",
        "## Referências",
        "## Dados de entrada",
        "## Propriedades termodinâmicas",
        "## Formulação",
        "## Desenvolvimento numérico",
        "## Resultado",
        "## Verificações",
        "## Sensibilidade",
        "## Observações e limitações",
        "## Referências normativas",
    ]
    posicoes = [markdown_caso_a.index(s) for s in secoes]
    assert posicoes == sorted(posicoes)


def test_markdown_sem_tag_latex(markdown_caso_a: str):
    assert r"\tag{" not in markdown_caso_a


def test_markdown_blocos_equacao_pareados(markdown_caso_a: str):
    n_blocos = contar_blocos_equacao(markdown_caso_a)
    assert n_blocos == 12  # 6 na formulação simbólica + 6 no desenvolvimento numérico


def test_markdown_nao_colapsa_bloco_em_dolar_simples(markdown_caso_a: str):
    corpo = markdown_caso_a
    assert "\n$ " not in corpo
    assert " $\n" not in corpo


def test_markdown_convencoes_decimal_e_milhar(markdown_caso_a: str):
    assert "12{,}5" not in markdown_caso_a  # não usado neste caso, só checando ausência de erro grosseiro
    assert "13{,}812" in markdown_caso_a or "13{,}8116" in markdown_caso_a or "13{,}81" in markdown_caso_a
    assert "180\\,000" in markdown_caso_a


def test_markdown_deterministico_exceto_data(caso_a: BoilerCase):
    resultado = calcular(caso_a)
    checks = rodar_checks(caso_a, resultado)
    md1 = gerar_markdown(caso_a, resultado, checks, data_iso="2026-08-11")
    md2 = gerar_markdown(caso_a, resultado, checks, data_iso="2026-08-11")
    assert md1 == md2


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc não disponível no ambiente")
def test_docx_passa_na_contagem_de_omath(tmp_path, caso_a: BoilerCase):
    resultado = calcular(caso_a)
    checks = rodar_checks(caso_a, resultado)
    caminho_md, caminho_docx = escrever_memoria(
        caso_a, resultado, checks, tmp_path, gerar_docx=True, data_iso="2026-08-11"
    )
    assert caminho_docx is not None
    assert caminho_docx.exists()
    markdown = caminho_md.read_text(encoding="utf-8")
    n_blocos = contar_blocos_equacao(markdown)
    n_omath = contar_omath(caminho_docx)
    assert n_omath >= n_blocos


def test_sem_docx_nao_gera_arquivo(tmp_path, caso_a: BoilerCase):
    resultado = calcular(caso_a)
    checks = rodar_checks(caso_a, resultado)
    caminho_md, caminho_docx = escrever_memoria(
        caso_a, resultado, checks, tmp_path, gerar_docx=False, data_iso="2026-08-11"
    )
    assert caminho_docx is None
    assert caminho_md.exists()
