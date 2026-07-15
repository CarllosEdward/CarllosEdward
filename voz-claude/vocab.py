from __future__ import annotations

from pathlib import Path


def load_vocab_terms(path: str | Path) -> list[str]:
    """Le a lista de termos de dominio de um arquivo texto (um termo por linha)."""
    path = Path(path)
    if not path.exists():
        return []

    terms: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        terms.append(line)
    return terms


def build_initial_prompt(terms: list[str]) -> str:
    """Monta o initial_prompt usado para viesar o STT em favor do vocabulario tecnico."""
    if not terms:
        return ""
    return "Vocabulario tecnico do dominio: " + ", ".join(terms) + "."
