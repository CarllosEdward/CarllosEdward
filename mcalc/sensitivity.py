"""Varredura de premissas sobre o caso base, seção 9 do descritivo.

Nenhuma interpolação, nenhuma linearização: cada célula da grade é um
balanço completo recalculado do zero, porque grandezas como ``pci_u``
entram no denominador e a resposta não é linear.
"""

from __future__ import annotations

import dataclasses
import itertools
import math

from .boiler_direct import BoilerCase, BoilerResult, calcular

EIXO_UMIDADE_BIOMASSA_PADRAO: list[float] = [round(0.05 * i, 2) for i in range(10)]
"""Grade padrão de umidade para biomassa, 0% a 45% em passos de 5 pontos percentuais.

Cobre a faixa em que o caroço de açaí chega do beneficiamento, mesmo quando
o caso base assume material mais seco.
"""


def _obter(case: BoilerCase, caminho: str) -> float | None:
    obj: object = case
    for parte in caminho.split("."):
        obj = getattr(obj, parte)
    return obj  # type: ignore[return-value]


def _aplicar(case: BoilerCase, caminho: str, valor: float) -> BoilerCase:
    partes = caminho.split(".")
    if len(partes) == 1:
        campo = partes[0]
        kwargs: dict[str, object] = {campo: valor}
        if campo == "eta":
            kwargs["m_c_kg_h"] = None
        elif campo == "m_c_kg_h":
            kwargs["eta"] = None
        return dataclasses.replace(case, **kwargs)
    if len(partes) == 2 and partes[0] == "fuel":
        novo_fuel = dataclasses.replace(case.fuel, **{partes[1]: valor})
        return dataclasses.replace(case, fuel=novo_fuel)
    raise ValueError(f"Caminho de atributo não suportado em sensibilidade: {caminho}")


def varrer(case: BoilerCase, eixos: dict[str, list[float]], alvo: str) -> list[dict]:
    """Varredura de até dois eixos sobre ``case``, recalculando o balanço em cada ponto.

    ``eixos`` mapeia caminho de atributo (``"fuel.umidade"``, ``"eta"``) para
    a lista de valores a testar. O produto cartesiano dos eixos é
    percorrido; cada linha do retorno traz o valor de cada eixo, o valor de
    ``alvo`` no ``BoilerResult`` e ``"base": True`` quando a linha coincide
    com o ponto base do caso, para a memória destacá-la em negrito.
    """
    if not (1 <= len(eixos) <= 2):
        raise ValueError("varrer aceita um ou dois eixos.")

    caminhos = list(eixos.keys())
    valores_pontobase = {caminho: _obter(case, caminho) for caminho in caminhos}

    linhas: list[dict] = []
    for combinacao in itertools.product(*(eixos[caminho] for caminho in caminhos)):
        case_variado = case
        for caminho, valor in zip(caminhos, combinacao):
            case_variado = _aplicar(case_variado, caminho, valor)
        resultado = calcular(case_variado)

        eh_base = all(
            valores_pontobase[caminho] is not None
            and math.isclose(valores_pontobase[caminho], valor, rel_tol=1e-9, abs_tol=1e-9)
            for caminho, valor in zip(caminhos, combinacao)
        )

        linha = {caminho: valor for caminho, valor in zip(caminhos, combinacao)}
        linha[alvo] = getattr(resultado, alvo)
        linha["base"] = eh_base
        linhas.append(linha)
    return linhas


def derivada_local(
    case: BoilerCase,
    param: str,
    delta: float,
    alvo: str = "m_c_kg_h",
) -> float:
    """Sensibilidade unitária de ``alvo`` em relação a ``param``, por diferença central.

    Exemplo de uso: ``derivada_local(case, "eta", 0.01)`` responde "cada
    ponto percentual de rendimento vale quantos kg/h de combustível".
    """
    valor_base = _obter(case, param)
    if valor_base is None:
        raise ValueError(f"Parâmetro '{param}' não tem valor definido no caso base.")

    resultado_mais: BoilerResult = calcular(_aplicar(case, param, valor_base + delta))
    resultado_menos: BoilerResult = calcular(_aplicar(case, param, valor_base - delta))

    return (getattr(resultado_mais, alvo) - getattr(resultado_menos, alvo)) / (2.0 * delta)
