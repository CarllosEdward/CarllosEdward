from __future__ import annotations

import time
from dataclasses import dataclass

# Ponto unico de entrega da transcricao ao Claude. Isolado de proposito: a
# injecao de UI e fragil a mudancas de layout do Claude Desktop, entao o
# conserto quando o app atualizar deve ficar restrito a este arquivo.


def prepare_text_for_clipboard(text: str) -> str:
    text = text.strip()
    return "".join(ch for ch in text if ch in "\n\t" or ch.isprintable())


class DispatchError(RuntimeError):
    pass


@dataclass
class DispatcherConfig:
    modo: str = "ui"                       # ui | api
    janela_titulo: str = "Claude"
    delay_foco_s: float = 0.3
    delay_colar_s: float = 0.2
    enviar_enter: bool = True
    api_modelo: str = "claude-sonnet-5"
    api_max_tokens: int = 1024


class Dispatcher:
    def __init__(self, config: DispatcherConfig, logger=None):
        self._config = config
        self._logger = logger

    def send(self, text: str) -> None:
        text = prepare_text_for_clipboard(text)
        if not text:
            return

        if self._config.modo == "ui":
            self._send_via_ui(text)
        elif self._config.modo == "api":
            self._send_via_api(text)
        else:
            raise DispatchError(f"Modo de entrega desconhecido: {self._config.modo!r}")

    def _send_via_ui(self, text: str) -> None:
        """Injecao na UI do Claude Desktop: foca a janela, cola via clipboard e envia.

        Preserva os conectores MCP ja ativos na sessao do Desktop (Obsidian,
        NotebookLM), pois o texto entra na mesma conversa aberta no app.
        """
        import pyperclip
        from pywinauto import Desktop

        try:
            window = Desktop(backend="uia").window(title_re=f".*{self._config.janela_titulo}.*")
            window.set_focus()
        except Exception as exc:
            raise DispatchError(
                f"Nao foi possivel focar a janela do Claude Desktop (titulo~={self._config.janela_titulo!r}). "
                f"Verifique se o app esta aberto. Detalhe: {exc}"
            ) from exc

        time.sleep(self._config.delay_foco_s)

        pyperclip.copy(text)
        time.sleep(self._config.delay_colar_s)

        window.type_keys("^v", pause=0.05)

        if self._config.enviar_enter:
            time.sleep(self._config.delay_colar_s)
            window.type_keys("{ENTER}")

        if self._logger:
            self._logger.info("entrega=ui texto_enviado=%r", text)

    def _send_via_api(self, text: str) -> None:
        """Chamada direta a API Anthropic. Mais estavel, mas nao ve os conectores
        MCP do Claude Desktop - modo alternativo explicito, nao o default."""
        import anthropic

        client = anthropic.Anthropic()
        response = client.messages.create(
            model=self._config.api_modelo,
            max_tokens=self._config.api_max_tokens,
            messages=[{"role": "user", "content": text}],
        )
        reply = "".join(block.text for block in response.content if getattr(block, "type", "") == "text")

        if self._logger:
            self._logger.info("entrega=api texto_enviado=%r resposta=%r", text, reply)
        print(reply)
