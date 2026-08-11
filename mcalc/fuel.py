"""Poder calorífico e correção de umidade do combustível.

Reusado por outros cálculos da biblioteca ``Ferramentas/`` além da caldeira
(poder calorífico por Dulong), por isso ``dulong`` mora aqui mesmo não
sendo usado pelo balanço da caldeira.
"""

from __future__ import annotations

from dataclasses import dataclass

from .errors import PremissaInvalidaError
from .units import H_LV_25C_MJ_KG

_UMIDADE_MAX = 0.6


@dataclass(frozen=True)
class Fuel:
    """Combustível caracterizado por PCI seco e umidade em base úmida."""

    nome: str
    pci_seco_mj_kg: float
    umidade: float
    fonte_pci: str
    h_lv_mj_kg: float = H_LV_25C_MJ_KG

    def __post_init__(self) -> None:
        if not (0.0 <= self.umidade < _UMIDADE_MAX):
            raise PremissaInvalidaError(
                f"Umidade {self.umidade:.4f} fora da faixa válida (0 a {_UMIDADE_MAX}, base úmida)."
            )
        if self.pci_seco_mj_kg <= 0.0:
            raise PremissaInvalidaError(
                f"PCI seco {self.pci_seco_mj_kg} MJ/kg deve ser positivo."
            )
        if pci_como_recebido(self) <= 0.0:
            raise PremissaInvalidaError(
                f"PCI como recebido não positivo para '{self.nome}': combustível não sustenta combustão "
                f"nesta umidade ({self.umidade:.2%})."
            )


def pci_como_recebido(fuel: Fuel) -> float:
    r"""PCI como recebido, em MJ/kg.

    Eq. (1) do template ``rendimento-caldeira-direto``:

    .. math::

        PCI_u = PCI_s (1 - U) - h_{lv} U
    """
    return fuel.pci_seco_mj_kg * (1.0 - fuel.umidade) - fuel.h_lv_mj_kg * fuel.umidade


def dulong(c: float, h: float, o: float, s: float) -> float:
    """PCS em base seca, em MJ/kg, pela correlação de Dulong.

    ``c``, ``h``, ``o`` e ``s`` são as frações mássicas (base seca) de
    carbono, hidrogênio, oxigênio e enxofre. Mantida aqui para reuso pelo
    template ``poder-calorifico-dulong``; não é usada pelo balanço da
    caldeira.
    """
    return 33.87 * c + 144.3 * (h - o / 8.0) + 9.4 * s
