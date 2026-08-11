"""Renderização da memória de cálculo: markdown + LaTeX, frontmatter, pandoc.

Saída primária: markdown com LaTeX no padrão da biblioteca
``Ferramentas/Memórias/`` do vault. Documento Word é opcional, gerado por
``pandoc`` via ``subprocess``; se o ``pandoc`` não estiver disponível, o
pacote emite só o markdown e avisa.
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import zipfile
from datetime import date
from pathlib import Path

from .boiler_direct import BoilerCase, BoilerResult
from .checks import Check
from .units import fmt_pt

logger = logging.getLogger(__name__)

TEMPLATE_NOME = "rendimento-caldeira-direto"
TEMPLATE_VERSAO = "1.0"
AUTOR_PADRAO = "Carlos Eduardo de Almeida Cordeiro"

_FASE_PT = {
    "superheated": "vapor superaquecido",
    "saturated_vapor": "vapor saturado seco",
    "saturated_liquid": "líquido saturado",
    "two_phase": "vapor úmido (bifásico)",
    "compressed_liquid": "líquido comprimido",
}

_VEREDITO_PT = {
    "aprovado": "aprovado",
    "atencao": "atenção",
    "reprovado": "reprovado",
    "nao_aplicavel": "não aplicável",
}


def fmt(valor: float, casas: int, contexto: str = "texto") -> str:
    """Formata ``valor`` com ``casas`` decimais na convenção numérica brasileira.

    ``contexto="texto"`` (padrão): vírgula decimal simples, ponto como
    separador de milhar — uso em texto corrido e em tabela.
    ``contexto="equacao"``: vírgula decimal entre chaves (``12{,}5``) e
    separador de milhar ``\\,`` (``509\\,242``) — uso exclusivo dentro de
    blocos ``$$``, onde siunitx não está disponível.
    """
    if contexto == "texto":
        return fmt_pt(valor, casas)
    if contexto == "equacao":
        bruto = f"{valor:,.{casas}f}"
        parte_int, _, parte_dec = bruto.partition(".")
        parte_int_fmt = parte_int.replace(",", r"\,")
        return f"{parte_int_fmt}{{,}}{parte_dec}" if parte_dec else parte_int_fmt
    raise ValueError(f"contexto inválido para fmt(): {contexto!r}")


def nome_arquivo(data_iso: str, assunto: str) -> str:
    """Nome do arquivo de memória: ``{AAAA-MM-DD} - MC - {assunto}.md``.

    Barra é proibida no nome do arquivo (``t/h`` vira ``t-h``).
    """
    assunto_limpo = assunto.replace("/", "-")
    return f"{data_iso} - MC - {assunto_limpo}.md"


def _yaml_str(valor: str) -> str:
    return '"' + valor.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _resumo_resultado(case: BoilerCase, result: BoilerResult) -> str:
    if result.modo == "inverso":
        return (
            f"m_c = {fmt(result.m_c_kg_h, 0)} kg/h para eta imposto de "
            f"{fmt(result.eta * 100, 1)}%"
        )
    return (
        f"eta = {fmt(result.eta * 100, 2)}% para m_c informado de "
        f"{fmt(result.m_c_kg_h, 0)} kg/h"
    )


def _frontmatter(case: BoilerCase, result: BoilerResult, data_iso: str) -> str:
    premissas = case.premissas_pendentes
    if premissas:
        lista_premissas = "[" + ", ".join(_yaml_str(p) for p in premissas) + "]"
    else:
        lista_premissas = "[]"
    linhas = [
        "---",
        "tipo: memoria-de-calculo",
        f'template: "{TEMPLATE_NOME}"',
        f"titulo: {_yaml_str(case.caso)}",
        f"data: {data_iso}",
        f"autor: {AUTOR_PADRAO}",
        f"caso: {_yaml_str(case.caso)}",
        f"resultado: {_yaml_str(_resumo_resultado(case, result))}",
        f'versao: "{TEMPLATE_VERSAO}"',
        "status: emitida",
        f"premissas_pendentes: {lista_premissas}",
        "---",
    ]
    return "\n".join(linhas)


def _eq(latex: str, numero: int) -> str:
    return f"\n$$\n{latex} \\qquad ({numero})\n$$\n"


def _secao_objetivo(case: BoilerCase, result: BoilerResult) -> str:
    alvo = "consumo de combustível" if result.modo == "inverso" else "rendimento térmico"
    return (
        "## Objetivo\n\n"
        f"Determinar o {alvo} da caldeira do caso \"{case.caso}\" pelo método direto "
        "(*input-output*) da ASME PTC 4, com propriedades de água e vapor pela formulação "
        "IAPWS-IF97."
    )


def _secao_escopo_hipoteses(case: BoilerCase, result: BoilerResult) -> str:
    linhas = [
        "## Escopo e hipóteses",
        "",
        f"- Modo de cálculo: **{result.modo}**.",
        "- Método direto (*input-output*) da ASME PTC 4: rendimento pela razão entre calor "
        "absorvido pela água/vapor e calor disponibilizado pela queima do combustível.",
        f"- Purga do tubulão {'incluída' if case.incluir_purga else 'excluída'} no numerador do "
        "rendimento (calor absorvido). A purga é sempre calculada e reportada; a escolha de "
        "incluí-la ou não é declarada aqui porque muda o critério de rendimento.",
        "- Água de alimentação tratada como líquido comprimido na pressão do tubulão, não "
        "aproximada por líquido saturado na temperatura de alimentação.",
    ]
    if case.premissas_pendentes:
        linhas.append("- Premissas pendentes de confirmação em campo:")
        for premissa in case.premissas_pendentes:
            linhas.append(f"  - **{premissa}**")
    return "\n".join(linhas)


def _secao_referencias() -> str:
    return (
        "## Referências\n\n"
        f"- Template de cálculo: `{TEMPLATE_NOME}`, versão {TEMPLATE_VERSAO}.\n"
        "- ASME PTC 4-2013, *Fired Steam Generators*, método direto (*input-output*).\n"
        "- IAPWS-IF97, *Revised Release on the IAPWS Industrial Formulation 1997 for the "
        "Thermodynamic Properties of Water and Steam*."
    )


def _secao_dados_entrada(case: BoilerCase) -> str:
    linhas = [
        "## Dados de entrada",
        "",
        "| Grandeza | Valor | Unidade |",
        "| --- | --- | --- |",
        f"| Vazão de vapor, m_v | {fmt(case.m_v_kg_h, 0)} | kg/h |",
        f"| Pressão do vapor, p_v | {fmt(case.p_v_bar_g, 2)} | bar(g) |",
    ]
    if case.t_v_c is not None:
        linhas.append(f"| Temperatura do vapor, t_v | {fmt(case.t_v_c, 1)} | °C |")
    else:
        linhas.append(f"| Título do vapor, x_v | {fmt(case.x_v, 3)} | adimensional |")
    linhas.append(f"| Temperatura da água de alimentação, t_ag | {fmt(case.t_ag_c, 1)} | °C |")
    p_tubulao = case.p_tubulao_bar_g if case.p_tubulao_bar_g is not None else case.p_v_bar_g
    linhas.append(f"| Pressão do tubulão, p_tubulao | {fmt(p_tubulao, 2)} | bar(g) |")
    linhas.append(f"| Fração de purga, b_purga | {fmt(case.b_purga * 100, 2)} | % |")
    linhas.append(f"| Purga no numerador do rendimento | {'sim' if case.incluir_purga else 'não'} | - |")
    linhas.append(f"| Combustível | {case.fuel.nome} | - |")
    linhas.append(f"| PCI seco, PCI_s | {fmt(case.fuel.pci_seco_mj_kg, 3)} | MJ/kg |")
    linhas.append(f"| Umidade, U | {fmt(case.fuel.umidade * 100, 1)} | % |")
    linhas.append(f"| Fonte do PCI | {case.fuel.fonte_pci} | - |")
    linhas.append(f"| Calor latente a 25 °C, h_lv | {fmt(case.fuel.h_lv_mj_kg, 3)} | MJ/kg |")
    if case.m_c_kg_h is not None:
        linhas.append(f"| Vazão de combustível, m_c (dado) | {fmt(case.m_c_kg_h, 0)} | kg/h |")
    else:
        linhas.append(f"| Rendimento imposto, eta | {fmt(case.eta * 100, 2)} | % |")
    return "\n".join(linhas)


def _fase_vapor_produzido(case: BoilerCase, result: BoilerResult) -> str:
    if case.t_v_c is not None:
        return _FASE_PT["superheated"]
    if case.x_v >= 1.0:
        return _FASE_PT["saturated_vapor"]
    return _FASE_PT["two_phase"]


def _secao_propriedades(case: BoilerCase, result: BoilerResult) -> str:
    linhas = [
        "## Propriedades termodinâmicas",
        "",
        "Fonte: IAPWS-IF97 (biblioteca `iapws`).",
        "",
        "| Estado | Fase | p | t | h |",
        "| --- | --- | --- | --- | --- |",
        f"| Vapor produzido | {_fase_vapor_produzido(case, result)} "
        f"| {fmt(result.p_abs_bar_a, 3)} bar(a) | {fmt(result.t_sat_c + result.superaquecimento_k, 2)} °C "
        f"| {fmt(result.h_v_kj_kg, 2)} kJ/kg |",
        f"| Líquido saturado no tubulão | {_FASE_PT['saturated_liquid']} "
        f"| {fmt(result.p_abs_bar_a, 3)} bar(a) | {fmt(result.t_sat_c, 2)} °C "
        f"| {fmt(result.h_p_kj_kg, 2)} kJ/kg |",
        f"| Água de alimentação | {_FASE_PT['compressed_liquid']} "
        f"| {fmt(result.p_abs_bar_a, 3)} bar(a) | - "
        f"| {fmt(result.h_ag_kj_kg, 2)} kJ/kg |",
    ]
    return "\n".join(linhas)


def _secao_formulacao() -> str:
    partes = [
        "## Formulação",
        "",
        "PCI do combustível como recebido, corrigido pela umidade:",
        _eq(r"PCI_u = PCI_s \left( 1 - U \right) - h_{lv} \, U", 1),
        "Calor útil entregue ao vapor:",
        _eq(r"q_{util} = m_v \left( h_v - h_{ag} \right)", 2),
        "Vazão e calor perdido pela purga contínua do tubulão:",
        _eq(
            r"\begin{aligned} m_p &= b_{purga} \, m_v \\ "
            r"q_{purga} &= m_p \left( h_p - h_{ag} \right) \end{aligned}",
            3,
        ),
        "Calor absorvido, útil mais purga quando a purga entra no numerador do rendimento:",
        _eq(r"q_{absorvido} = q_{util} + q_{purga}", 4),
        "Modo direto, m_c conhecido, incógnita o rendimento; modo inverso, eta imposto, "
        "incógnita m_c:",
        _eq(
            r"\begin{aligned} "
            r"\text{direto: } & q_{comb} = m_c \, PCI_u, \quad \eta = \dfrac{q_{absorvido}}{q_{comb}} \\ "
            r"\text{inverso: } & q_{comb} = \dfrac{q_{absorvido}}{\eta}, \quad "
            r"m_c = \dfrac{q_{comb}}{PCI_u} \end{aligned}",
            5,
        ),
        "Consumo específico de combustível por tonelada de vapor:",
        _eq(r"CEC = \dfrac{m_c}{m_v} \, 1000", 6),
    ]
    return "\n".join(partes)


def _secao_desenvolvimento_numerico(case: BoilerCase, result: BoilerResult) -> str:
    partes = ["## Desenvolvimento numérico", ""]

    partes.append("Substituindo os dados do laudo na Eq. (1):")
    partes.append(
        _eq(
            r"PCI_u = " + fmt(case.fuel.pci_seco_mj_kg, 3, "equacao")
            + r" \left( 1 - " + fmt(case.fuel.umidade, 3, "equacao") + r" \right) - "
            + fmt(case.fuel.h_lv_mj_kg, 3, "equacao") + r" \times " + fmt(case.fuel.umidade, 3, "equacao")
            + r" = " + fmt(result.pci_u_mj_kg, 3, "equacao") + r"\ \mathrm{MJ/kg}",
            1,
        )
    )

    partes.append("Calor útil, Eq. (2):")
    partes.append(
        _eq(
            r"q_{util} = " + fmt(case.m_v_kg_h, 0, "equacao") + r" \left( "
            + fmt(result.h_v_kj_kg, 2, "equacao") + " - " + fmt(result.h_ag_kj_kg, 2, "equacao")
            + r" \right) = " + fmt(result.q_util_mj_h, 0, "equacao") + r"\ \mathrm{MJ/h}",
            2,
        )
    )

    partes.append("Purga, Eq. (3):")
    partes.append(
        _eq(
            r"\begin{aligned} "
            r"m_p &= " + fmt(case.b_purga, 3, "equacao") + r" \times " + fmt(case.m_v_kg_h, 0, "equacao")
            + r" = " + fmt(result.m_p_kg_h, 0, "equacao") + r"\ \mathrm{kg/h} \\ "
            r"q_{purga} &= " + fmt(result.m_p_kg_h, 0, "equacao") + r" \left( "
            + fmt(result.h_p_kj_kg, 2, "equacao") + " - " + fmt(result.h_ag_kj_kg, 2, "equacao")
            + r" \right) = " + fmt(result.q_purga_mj_h, 0, "equacao") + r"\ \mathrm{MJ/h}"
            r" \end{aligned}",
            3,
        )
    )

    inclusao = (
        r" + " + fmt(result.q_purga_mj_h, 0, "equacao")
        if case.incluir_purga
        else r" + 0 \quad \text{(purga excluída do numerador)}"
    )
    partes.append("Calor absorvido, Eq. (4):")
    partes.append(
        _eq(
            r"q_{absorvido} = " + fmt(result.q_util_mj_h, 0, "equacao") + inclusao
            + r" = " + fmt(result.q_absorvido_mj_h, 0, "equacao") + r"\ \mathrm{MJ/h}",
            4,
        )
    )

    partes.append(f"Eq. (5), modo **{result.modo}**:")
    if result.modo == "direto":
        partes.append(
            _eq(
                r"\begin{aligned} "
                r"q_{comb} &= " + fmt(case.m_c_kg_h, 0, "equacao") + r" \times "
                + fmt(result.pci_u_mj_kg, 3, "equacao") + r" = "
                + fmt(result.q_comb_mj_h, 0, "equacao") + r"\ \mathrm{MJ/h} \\ "
                r"\eta &= \dfrac{" + fmt(result.q_absorvido_mj_h, 0, "equacao") + r"}{"
                + fmt(result.q_comb_mj_h, 0, "equacao") + r"} = "
                + fmt(result.eta * 100, 2, "equacao") + r"\%"
                r" \end{aligned}",
                5,
            )
        )
    else:
        partes.append(
            _eq(
                r"\begin{aligned} "
                r"q_{comb} &= \dfrac{" + fmt(result.q_absorvido_mj_h, 0, "equacao") + r"}{"
                + fmt(result.eta, 4, "equacao") + r"} = "
                + fmt(result.q_comb_mj_h, 0, "equacao") + r"\ \mathrm{MJ/h} \\ "
                r"m_c &= \dfrac{" + fmt(result.q_comb_mj_h, 0, "equacao") + r"}{"
                + fmt(result.pci_u_mj_kg, 3, "equacao") + r"} = "
                + fmt(result.m_c_kg_h, 0, "equacao") + r"\ \mathrm{kg/h}"
                r" \end{aligned}",
                5,
            )
        )

    partes.append("Consumo específico de combustível, Eq. (6):")
    partes.append(
        _eq(
            r"CEC = \dfrac{" + fmt(result.m_c_kg_h, 0, "equacao") + r"}{"
            + fmt(case.m_v_kg_h, 0, "equacao") + r"} \times 1000 = "
            + fmt(result.cec_kg_t, 1, "equacao") + r"\ \mathrm{kg/t}",
            6,
        )
    )
    return "\n".join(partes)


def _secao_resultado(case: BoilerCase, result: BoilerResult) -> str:
    linhas = [
        "## Resultado",
        "",
        "| Grandeza | Valor | Unidade |",
        "| --- | --- | --- |",
        f"| Modo de cálculo | {result.modo} | - |",
        f"| Rendimento, eta | {fmt(result.eta * 100, 2)} | % |",
        f"| Vazão de combustível, m_c | {fmt(result.m_c_kg_h, 0)} | kg/h |",
        f"| Fração seca do combustível, m_c seco | {fmt(result.m_c_seco_kg_h, 0)} | kg/h |",
        f"| Água no combustível | {fmt(result.m_h2o_combustivel_kg_h, 0)} | kg/h |",
        f"| Calor disponibilizado, q_comb | {fmt(result.q_comb_mj_h, 0)} | MJ/h |",
        f"| Calor absorvido, q_absorvido | {fmt(result.q_absorvido_mj_h, 0)} | MJ/h |",
        f"| Calor perdido, q_perdas | {fmt(result.q_perdas_mj_h, 0)} | MJ/h |",
        f"| Consumo específico, CEC | {fmt(result.cec_kg_t, 1)} | kg/t |",
        f"| Água de alimentação, m_ag | {fmt(result.m_ag_kg_h, 0)} | kg/h |",
        f"| Peso da purga no calor absorvido | {fmt(result.peso_purga_pct, 2)} | % |",
    ]
    return "\n".join(linhas)


def _secao_verificacoes(checks: list[Check]) -> str:
    linhas = [
        "## Verificações",
        "",
        "| Verificação | Critério | Situação | Veredito |",
        "| --- | --- | --- | --- |",
    ]
    for c in checks:
        veredito_pt = _VEREDITO_PT.get(c.veredito, c.veredito)
        situacao = c.situacao
        if c.veredito == "atencao":
            situacao = f"**{situacao}**"
        linhas.append(f"| {c.verificacao} | {c.criterio} | {situacao} | {veredito_pt} |")
    return "\n".join(linhas)


def _secao_sensibilidade(sensibilidade: list[dict] | None) -> str:
    linhas = ["## Sensibilidade", ""]
    if not sensibilidade:
        linhas.append("Nenhuma varredura de sensibilidade solicitada para este caso.")
        return "\n".join(linhas)

    colunas = [c for c in sensibilidade[0].keys() if c != "base"]
    linhas.append("| " + " | ".join(colunas) + " |")
    linhas.append("| " + " | ".join("---" for _ in colunas) + " |")
    for linha in sensibilidade:
        celulas = []
        for coluna in colunas:
            valor = linha[coluna]
            texto = fmt(valor, 3) if isinstance(valor, float) else str(valor)
            if linha.get("base"):
                texto = f"**{texto}**"
            celulas.append(texto)
        linhas.append("| " + " | ".join(celulas) + " |")
    linhas.append("")
    linhas.append("O ponto base do caso vem destacado em negrito.")
    return "\n".join(linhas)


def _secao_observacoes(case: BoilerCase, result: BoilerResult) -> str:
    linhas = ["## Observações e limitações", ""]
    linhas.append(
        "- Cálculo de projeto pelo método direto da ASME PTC 4; não substitui campanha de "
        "medição para fins contratuais ou de garantia."
    )
    linhas.append(
        "- Água de alimentação resolvida como líquido comprimido pela IAPWS-IF97, sem "
        "aproximação por líquido saturado na temperatura."
    )
    if not case.incluir_purga:
        linhas.append(
            "- Purga calculada e reportada, mas excluída do numerador do rendimento por "
            "escolha declarada nesta memória."
        )
    if case.premissas_pendentes:
        linhas.append("- Premissas pendentes de confirmação, ver seção de sensibilidade:")
        for premissa in case.premissas_pendentes:
            linhas.append(f"  - {premissa}")
    return "\n".join(linhas)


def _secao_referencias_normativas() -> str:
    return (
        "## Referências normativas\n\n"
        "- ASME PTC 4-2013, *Fired Steam Generators*.\n"
        "- IAPWS-IF97, *Revised Release on the IAPWS Industrial Formulation 1997 for the "
        "Thermodynamic Properties of Water and Steam*, International Association for the "
        "Properties of Water and Steam."
    )


def _rodape(data_iso: str) -> str:
    return (
        "---\n\n"
        f"Template `{TEMPLATE_NOME}` versão {TEMPLATE_VERSAO}, emitido em {data_iso}. "
        "Propriedades de água e vapor pela IAPWS-IF97 (biblioteca `iapws`). "
        "Gerado por `mcalc`."
    )


def gerar_markdown(
    case: BoilerCase,
    result: BoilerResult,
    checks: list[Check],
    sensibilidade: list[dict] | None = None,
    data_iso: str | None = None,
) -> str:
    """Monta a memória completa em markdown+LaTeX, na ordem de seções da seção 10."""
    data_iso = data_iso or date.today().isoformat()
    secoes = [
        _frontmatter(case, result, data_iso),
        f"# {case.caso}",
        _secao_objetivo(case, result),
        _secao_escopo_hipoteses(case, result),
        _secao_referencias(),
        _secao_dados_entrada(case),
        _secao_propriedades(case, result),
        _secao_formulacao(),
        _secao_desenvolvimento_numerico(case, result),
        _secao_resultado(case, result),
        _secao_verificacoes(checks),
        _secao_sensibilidade(sensibilidade),
        _secao_observacoes(case, result),
        _secao_referencias_normativas(),
        _rodape(data_iso),
    ]
    return "\n\n".join(secoes) + "\n"


def _remover_frontmatter(markdown: str) -> str:
    if markdown.startswith("---\n"):
        fim = markdown.find("\n---\n", 4)
        if fim != -1:
            return markdown[fim + len("\n---\n"):]
    return markdown


def contar_blocos_equacao(markdown: str) -> int:
    """Conta blocos ``$$...$$`` no corpo (frontmatter removido)."""
    corpo = _remover_frontmatter(markdown)
    total = corpo.count("$$")
    if total % 2 != 0:
        raise RuntimeError("Número ímpar de '$$' no markdown: bloco de equação não fechado.")
    return total // 2


def contar_omath(caminho_docx: Path) -> int:
    """Conta ocorrências de ``m:oMath>`` no XML do documento, prova de que o LaTeX virou equação nativa."""
    with zipfile.ZipFile(caminho_docx) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    return len(re.findall(r"m:oMath>", xml))


def escrever_memoria(
    case: BoilerCase,
    result: BoilerResult,
    checks: list[Check],
    saida_dir: Path,
    sensibilidade: list[dict] | None = None,
    gerar_docx: bool = True,
    data_iso: str | None = None,
) -> tuple[Path, Path | None]:
    """Escreve a memória em ``saida_dir``: sempre o markdown, e o ``.docx`` se pedido e possível.

    Retorna ``(caminho_md, caminho_docx)``, com ``caminho_docx`` como
    ``None`` quando ``gerar_docx`` é falso ou o ``pandoc`` não está
    disponível no ambiente.
    """
    saida_dir = Path(saida_dir)
    saida_dir.mkdir(parents=True, exist_ok=True)
    data_iso = data_iso or date.today().isoformat()

    markdown = gerar_markdown(case, result, checks, sensibilidade, data_iso)
    assunto = case.caso or "memoria"
    caminho_md = saida_dir / nome_arquivo(data_iso, assunto)
    caminho_md.write_text(markdown, encoding="utf-8")
    logger.info("Markdown escrito em %s", caminho_md)

    if not gerar_docx:
        return caminho_md, None

    if shutil.which("pandoc") is None:
        logger.warning("pandoc não encontrado no ambiente; apenas o markdown foi emitido.")
        return caminho_md, None

    caminho_docx = caminho_md.with_suffix(".docx")
    corpo = _remover_frontmatter(markdown)
    caminho_md_pandoc = caminho_md.with_suffix(".pandoc.md")
    caminho_md_pandoc.write_text(corpo, encoding="utf-8")
    try:
        subprocess.run(
            ["pandoc", str(caminho_md_pandoc), "-o", str(caminho_docx), "--from", "markdown+tex_math_dollars"],
            check=True,
            capture_output=True,
            text=True,
        )
    finally:
        caminho_md_pandoc.unlink(missing_ok=True)

    n_omath = contar_omath(caminho_docx)
    n_blocos = contar_blocos_equacao(markdown)
    if n_omath < n_blocos:
        raise RuntimeError(
            f".docx gerado com {n_omath} elementos m:oMath, abaixo dos {n_blocos} blocos de "
            "equação do markdown. LaTeX rejeitado pelo pandoc; corrigir e regerar."
        )
    logger.info("docx escrito em %s (%d elementos m:oMath para %d blocos)", caminho_docx, n_omath, n_blocos)
    return caminho_md, caminho_docx
