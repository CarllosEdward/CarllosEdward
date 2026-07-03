# NotebookLM CLI

Instruções para instalar e autenticar o [notebooklm-py](https://github.com/teng-lin/notebooklm-py),
uma CLI não-oficial para o Google NotebookLM.

## Instalação

```bash
./notebooklm/setup.sh
```

Isso executa `uv tool install "notebooklm-py[browser]"` (ou `pipx install` como alternativa),
baixando também o Chromium usado pelo Playwright (~170 MB).

## Login

```bash
notebooklm login
```

Abre uma janela do Chromium para você fazer login com sua conta Google.
**Esse passo precisa ser executado numa máquina com tela** (não funciona em
ambientes headless/sandboxed sem servidor gráfico), pois exige a inserção
manual das suas credenciais do Google.

Alternativa sem abrir nova janela, reaproveitando um navegador já logado:

```bash
notebooklm login --browser-cookies
```

## Verificação

```bash
notebooklm auth check --test --json
```

Deve retornar `"status": "ok"` após o login bem-sucedido.
