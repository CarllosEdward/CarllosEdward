# voz-claude — Acionamento por Voz do Claude no Windows

Agente de voz standalone para usar o Claude Desktop no Windows sem depender das
mãos. O Claude Desktop não tem entrada de voz nativa no Windows (Quick Entry
por Caps Lock é exclusivo do macOS; Voice Mode é só web/mobile), então este
agente roda por fora, em segundo plano, e entrega o texto transcrito ao
Desktop.

Ver `../Descritivo de Projeto — Acionamento por Voz do Claude no Windows.md`
(descritivo original) para o raciocínio completo de arquitetura. Este README
cobre a **Fase 1 (MVP)**, que já roda de ponta a ponta:

```
hotkey (push-to-talk) → grava áudio → faster-whisper local → injeta no Claude Desktop via clipboard
```

Sem wake word e sem TTS nesta fase — ver "Roadmap" abaixo.

## Por que não é um servidor MCP

MCP é pull-based: o Claude só aciona uma ferramenta com a conversa já ativa.
Isso resolve ditado dentro de uma sessão já aberta, mas não sustenta escuta
contínua em segundo plano nem wake word. Por isso a Fase 1 é um processo
Python standalone (`main.py`), não um MCP. Um MCP fino para ligar/desligar
esse processo fica reservado para a Fase 3 (`mcp_server.py`, ainda vazio).

## Estrutura

```
voz-claude/
├── config.yaml       # idioma, hotkey, modelo STT, vocabulário, modo de entrega
├── main.py           # orquestração: hotkey → STT → dispatcher
├── ptt.py            # push-to-talk por hotkey global (implementado)
├── stt.py            # transcrição local via faster-whisper (implementado)
├── vocab.py          # termos de domínio + biasing do STT (implementado)
├── dispatcher.py      # entrega: injeção de UI ou API Anthropic (implementado)
├── logger.py          # log de transcrições com timestamp (implementado)
├── vocab_termos.txt   # lista de termos técnicos de processo
├── wake_word.py        # Fase 2 — vazio de propósito
├── tts.py               # Fase 3 — vazio de propósito
├── mcp_server.py        # Fase 3 (Arquitetura C) — vazio de propósito
└── tests/                # testes de unidade da lógica pura (multiplataforma)
```

## Instalação (Windows 10/11, Python 3.11+)

```powershell
cd voz-claude
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

`pywinauto`, `keyboard` e `sounddevice` dependem de APIs do Windows — a
automação de UI e o hotkey global só funcionam de fato lá. Este repositório
foi desenvolvido e testado sinteticamente em Linux (ver "O que foi validado
neste ambiente" abaixo); a validação end-to-end real precisa acontecer no
Windows de destino.

Abra o Claude Desktop e mantenha a janela acessível (não precisa estar em
foco — o `dispatcher` foca sozinho na hora de enviar).

## Uso

```powershell
python main.py
```

- Segure `Ctrl+Alt+Space` (configurável em `config.yaml` → `hotkey.push_to_talk`)
  para gravar. Solte para transcrever e enviar automaticamente ao Claude
  Desktop.
- O texto é colado na janela do Claude Desktop (identificada por
  `entrega.janela_titulo`) e o Enter é enviado, a menos que
  `entrega.enviar_enter: false`.
- Ctrl+C encerra o agente.

Frase de teste sugerida (critério de aceite do descritivo):

> "Ajustar o setpoint de degomagem para reduzir o desvio de cor no
> branqueamento em 6 por cento"

## Configuração (`config.yaml`)

| Chave | Descrição |
|---|---|
| `idioma` | `pt` \| `en` \| `es` \| `fr` — idioma primário da transcrição |
| `stt.modelo` | tamanho do modelo faster-whisper (`tiny` a `large-v3`), ajustar ao hardware |
| `stt.device` / `stt.compute_type` | `cpu`/`cuda`, precisão do faster-whisper |
| `vocabulario.arquivo` | caminho para a lista de termos técnicos (biasing do STT) |
| `entrega.modo` | `ui` (default, injeção no Claude Desktop) ou `api` (chamada direta à API Anthropic — perde os conectores MCP do Desktop) |
| `entrega.janela_titulo` | trecho do título da janela do Claude Desktop a focar |
| `hotkey.push_to_talk` | combinação de teclas para o push-to-talk |
| `log.arquivo` | caminho do log de transcrições (timestamp + latência) |

Trocar o vocabulário técnico é só editar `vocab_termos.txt` — não precisa
recompilar nem tocar em código.

## O módulo `dispatcher`

Toda a fragilidade de automação de UI fica isolada em `dispatcher.py`. Se uma
atualização do Claude Desktop mudar o layout e quebrar `_send_via_ui`, o
conserto é local a esse arquivo — o resto do pipeline (hotkey, STT, log) não
muda. Trocar `entrega.modo` entre `ui` e `api` também não toca em mais nada.

## O que foi validado neste ambiente

Este ambiente de desenvolvimento é Linux, sem acesso a áudio real, ao Claude
Desktop ou às APIs do Windows — não dá para exercitar o pipeline completo
aqui. O que foi verificado:

- Sintaxe de todos os módulos (`python -m py_compile`).
- 17 testes de unidade (`pytest tests/`) cobrindo a lógica pura e
  multiplataforma: parsing do vocabulário e do `initial_prompt` de biasing,
  parsing/matching da combinação de hotkey, concatenação do buffer de áudio,
  normalização de texto antes do clipboard, carregamento de config e defaults
  do `dispatcher`.
- O que **não** foi exercitado aqui (requer Windows + hardware real):
  gravação de áudio via `sounddevice`, hotkey global via `keyboard`,
  transcrição real via `faster-whisper` (peso do modelo), foco de janela e
  colagem via `pywinauto` no Claude Desktop.

Rodar `pytest tests/` (deps: `pyyaml`, `numpy`, `pytest` — não precisa do
resto do `requirements.txt` para esses testes).

## Riscos assumidos

- Injeção de UI é frágil a mudanças de layout do Desktop — por isso fica
  isolada em `dispatcher.py`.
- Wake word (Fase 2) não é confiável em planta ruidosa (85+ dB) — push-to-talk
  é o modo real nessas áreas, não um plano B.
- Modelo `large` do Whisper em hardware modesto pode levar alguns segundos por
  transcrição — ajustar `stt.modelo` ao hardware disponível.
- Sem suporte oficial da Anthropic; manutenção é responsabilidade do autor.

## Roadmap

- **Fase 2** — `wake_word.py`: detecção de wake word (openWakeWord ou
  Picovoice Porcupine) rodando no mesmo processo standalone, com
  push-to-talk mantido em paralelo.
- **Fase 3** — `tts.py` (resposta falada opcional), `mcp_server.py`
  (ferramentas MCP finas `iniciar_escuta`/`parar_escuta`, registradas em
  `%APPDATA%\Claude\claude_desktop_config.json` sem sobrescrever os
  servidores MCP já configurados — Obsidian, NotebookLM), fallback de STT em
  nuvem, troca dinâmica de idioma.
