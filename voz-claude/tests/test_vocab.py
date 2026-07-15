from pathlib import Path

from vocab import build_initial_prompt, load_vocab_terms


def test_load_vocab_terms_ignora_comentarios_e_linhas_vazias(tmp_path: Path):
    arquivo = tmp_path / "vocab.txt"
    arquivo.write_text(
        "# comentario\n\ndegomagem\nOER\n  \nbranqueamento\n",
        encoding="utf-8",
    )

    assert load_vocab_terms(arquivo) == ["degomagem", "OER", "branqueamento"]


def test_load_vocab_terms_arquivo_inexistente(tmp_path: Path):
    assert load_vocab_terms(tmp_path / "nao_existe.txt") == []


def test_build_initial_prompt_vazio():
    assert build_initial_prompt([]) == ""


def test_build_initial_prompt_com_termos():
    prompt = build_initial_prompt(["degomagem", "setpoint"])
    assert "degomagem" in prompt
    assert "setpoint" in prompt
    assert prompt.endswith(".")
