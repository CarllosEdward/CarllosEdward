"""Interface de linha de comando: ``python -m mcalc caldeira ...``."""

from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import sys
from pathlib import Path

import yaml

from . import steam
from .boiler_direct import BoilerCase, BoilerResult, resolver_estados, calcular
from .checks import rodar_checks
from .errors import McalcError
from .fuel import Fuel
from .report import escrever_memoria
from .sensitivity import EIXO_UMIDADE_BIOMASSA_PADRAO, varrer

logger = logging.getLogger("mcalc")


def _carregar_caso(caminho_yaml: Path) -> BoilerCase:
    dados = yaml.safe_load(caminho_yaml.read_text(encoding="utf-8"))
    dados = dict(dados)
    fuel_dados = dict(dados.pop("fuel"))
    fuel = Fuel(**fuel_dados)
    return BoilerCase(fuel=fuel, **dados)


def _obter_atributo(case: BoilerCase, caminho: str) -> float | None:
    obj: object = case
    for parte in caminho.split("."):
        obj = getattr(obj, parte)
    return obj  # type: ignore[return-value]


def _eixo_padrao(caminho: str, valor_base: float) -> list[float]:
    if caminho == "fuel.umidade":
        return EIXO_UMIDADE_BIOMASSA_PADRAO
    if caminho == "eta":
        candidatos = [valor_base + delta for delta in (-0.05, -0.025, 0.0, 0.025, 0.05)]
        return sorted({round(v, 4) for v in candidatos if 0.0 < v < 1.0})
    candidatos = [valor_base * fator for fator in (0.90, 0.95, 1.0, 1.05, 1.10)]
    return sorted({round(v, 6) for v in candidatos})


def _rodar_cross_check(case: BoilerCase) -> None:
    for nome, estado in zip(("vapor", "líquido saturado", "água de alimentação"), resolver_estados(case)):
        try:
            desvio_pct = steam.cross_check(estado)
        except McalcError as exc:
            logger.error("Cross-check falhou para %s: %s", nome, exc)
            raise
        if desvio_pct is None:
            logger.info("Cross-check ignorado (CoolProp não instalado).")
            return
        logger.info("Cross-check %s: desvio de %.5f%% contra CoolProp.", nome, desvio_pct)


def _resultado_para_json(case: BoilerCase, result: BoilerResult) -> dict:
    dados = dataclasses.asdict(result)
    dados["caso"] = case.caso
    return dados


def _comando_caldeira(args: argparse.Namespace) -> int:
    caminho_yaml = Path(args.caso)
    case = _carregar_caso(caminho_yaml)

    if args.modo != "auto" and case.modo() != args.modo:
        logger.error(
            "--modo=%s pedido, mas o caso '%s' está preenchido para o modo '%s'.",
            args.modo,
            caminho_yaml,
            case.modo(),
        )
        return 2

    result = calcular(case)

    if args.cross_check:
        _rodar_cross_check(case)

    checks = rodar_checks(case, result)

    sensibilidade = None
    if args.sensibilidade:
        caminhos = [c.strip() for c in args.sensibilidade.split(",") if c.strip()]
        eixos = {caminho: _eixo_padrao(caminho, _obter_atributo(case, caminho)) for caminho in caminhos}
        alvo = "m_c_kg_h" if result.modo == "inverso" else "eta"
        sensibilidade = varrer(case, eixos, alvo)

    saida_dir = Path(args.saida)
    caminho_md, caminho_docx = escrever_memoria(
        case, result, checks, saida_dir, sensibilidade=sensibilidade, gerar_docx=args.gerar_docx
    )
    if args.json:
        # stdout fica reservado ao JSON, para permitir pipe direto a outra ferramenta;
        # os caminhos gerados vão para o log (stderr).
        logger.info("Markdown: %s", caminho_md)
        if caminho_docx is not None:
            logger.info("Word: %s", caminho_docx)
        print(json.dumps(_resultado_para_json(case, result), ensure_ascii=False, indent=2))
    else:
        print(f"Markdown: {caminho_md}")
        if caminho_docx is not None:
            print(f"Word: {caminho_docx}")

    reprovados = [c for c in checks if c.veredito == "reprovado"]
    if reprovados:
        for c in reprovados:
            logger.warning("Verificação reprovada: %s — %s", c.verificacao, c.situacao)
        return 1
    return 0


def _construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m mcalc", description="mcalc, motor de cálculo de balanço térmico.")
    parser.add_argument("--debug", action="store_true", help="Log em nível DEBUG (inclui propriedades consultadas).")
    subparsers = parser.add_subparsers(dest="comando", required=True)

    caldeira = subparsers.add_parser("caldeira", help="Balanço térmico de caldeira pelo método direto.")
    caldeira.add_argument("--caso", required=True, help="Caminho do YAML de entrada do caso.")
    caldeira.add_argument("--saida", default="./out", help="Pasta de saída da memória (padrão: ./out).")
    caldeira.add_argument(
        "--modo",
        choices=["auto", "direto", "inverso"],
        default="auto",
        help="Modo esperado; 'auto' deduz do campo preenchido no caso (m_c_kg_h ou eta).",
    )
    caldeira.add_argument("--sensibilidade", help="Eixos separados por vírgula, ex.: eta,fuel.umidade.")
    grupo_docx = caldeira.add_mutually_exclusive_group()
    grupo_docx.add_argument("--docx", dest="gerar_docx", action="store_true", help="Gera o .docx (padrão).")
    grupo_docx.add_argument("--sem-docx", dest="gerar_docx", action="store_false", help="Não gera o .docx.")
    caldeira.set_defaults(gerar_docx=True)
    caldeira.add_argument(
        "--cross-check", action="store_true", help="Compara propriedades contra CoolProp, se instalado."
    )
    caldeira.add_argument("--json", action="store_true", help="Despeja o BoilerResult completo em JSON no stdout.")
    caldeira.set_defaults(func=_comando_caldeira)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _construir_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        return args.func(args)
    except McalcError as exc:
        logger.error("%s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
