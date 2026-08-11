"""Exceções nomeadas do pacote mcalc.

Nenhum módulo do pacote usa ``except Exception`` genérico; todo erro
esperado é uma destas classes, para que o chamador saiba exatamente
o que tratar.
"""

from __future__ import annotations


class McalcError(Exception):
    """Base de todas as exceções nomeadas do pacote."""


class OutOfRangeError(McalcError, ValueError):
    """Estado fora da faixa de validade da IAPWS-IF97 (273,15 K a 1073,15 K, até 100 MPa)."""


class EstadoIncompativelError(McalcError, ValueError):
    """Função de estado chamada para uma região termodinâmica que ela não representa.

    Exemplo: pedir ``superheated`` para uma condição que a IAPWS-IF97
    resolve como bifásica ou saturada.
    """


class ModoAmbiguoError(McalcError, ValueError):
    """``BoilerCase`` recebeu ``m_c_kg_h`` e ``eta`` juntos, ou nenhum dos dois."""


class PremissaInvalidaError(McalcError, ValueError):
    """Dado de entrada fora do domínio de validade das hipóteses do cálculo."""
