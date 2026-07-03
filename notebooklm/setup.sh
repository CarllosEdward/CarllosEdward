#!/usr/bin/env bash
# Instala o NotebookLM CLI (notebooklm-py) com suporte a navegador.
set -euo pipefail

if command -v uv >/dev/null 2>&1; then
    uv tool install "notebooklm-py[browser]"
elif command -v pipx >/dev/null 2>&1; then
    pipx install "notebooklm-py[browser]"
else
    echo "Erro: instale 'uv' (https://docs.astral.sh/uv/) ou 'pipx' antes de continuar." >&2
    exit 1
fi

echo
echo "Instalado. Agora rode manualmente (precisa de tela/navegador):"
echo "  notebooklm login"
echo "  notebooklm auth check --test --json"
