"""Testes de fuel.py: PCI como recebido, Dulong e validações."""

from __future__ import annotations

import pytest

from mcalc.errors import PremissaInvalidaError
from mcalc.fuel import Fuel, dulong, pci_como_recebido


def test_pci_como_recebido_acai():
    combustivel = Fuel(
        nome="Caroço de açaí",
        pci_seco_mj_kg=17.875,
        umidade=0.20,
        fonte_pci="ASTM D5865",
        h_lv_mj_kg=2.442,
    )
    assert pci_como_recebido(combustivel) == pytest.approx(13.8116, abs=1e-4)


def test_pci_como_recebido_carvao():
    combustivel = Fuel(
        nome="Carvão",
        pci_seco_mj_kg=26.0,
        umidade=0.10,
        fonte_pci="literatura",
        h_lv_mj_kg=2.44,
    )
    assert pci_como_recebido(combustivel) == pytest.approx(23.156, abs=1e-4)


def test_h_lv_e_parametro_nao_literal():
    """h_lv entra pelo caso; usar valores diferentes muda o PCI_u."""
    base = Fuel(nome="x", pci_seco_mj_kg=17.875, umidade=0.20, fonte_pci="y", h_lv_mj_kg=2.44)
    outro = Fuel(nome="x", pci_seco_mj_kg=17.875, umidade=0.20, fonte_pci="y", h_lv_mj_kg=2.442)
    assert pci_como_recebido(base) != pci_como_recebido(outro)


def test_umidade_fora_da_faixa_levanta_excecao():
    with pytest.raises(PremissaInvalidaError):
        Fuel(nome="x", pci_seco_mj_kg=17.875, umidade=0.9, fonte_pci="y")


def test_umidade_negativa_levanta_excecao():
    with pytest.raises(PremissaInvalidaError):
        Fuel(nome="x", pci_seco_mj_kg=17.875, umidade=-0.1, fonte_pci="y")


def test_pci_seco_nao_positivo_levanta_excecao():
    with pytest.raises(PremissaInvalidaError):
        Fuel(nome="x", pci_seco_mj_kg=0.0, umidade=0.2, fonte_pci="y")


def test_pci_como_recebido_nao_positivo_levanta_excecao():
    """Combustível cuja umidade consome todo o PCI seco não sustenta combustão."""
    with pytest.raises(PremissaInvalidaError):
        Fuel(nome="x", pci_seco_mj_kg=3.0, umidade=0.59, fonte_pci="y", h_lv_mj_kg=2.442)


def test_dulong():
    # Celulose pura (C6H10O5)n: frações mássicas aproximadas c=0.444, h=0.062, o=0.494, s=0.0
    pcs = dulong(c=0.444, h=0.062, o=0.494, s=0.0)
    assert pcs == pytest.approx(33.87 * 0.444 + 144.3 * (0.062 - 0.494 / 8.0), abs=1e-9)
