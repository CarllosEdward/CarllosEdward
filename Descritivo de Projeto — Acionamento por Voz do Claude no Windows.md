# Descritivo de Projeto — Acionamento por Voz do Claude no Windows

Autor: Carlos Eduardo de Almeida Cordeiro — Black Brain Industrial AI
Destino: Claude Code
Plataforma-alvo: Windows 10/11 (desktop de trabalho + estação em ambiente industrial)
Data: 2026-07-15

Implementação da Fase 1 (MVP) em [`voz-claude/`](voz-claude/README.md).

## 1. Objetivo

Construir um sistema que permita interagir com o Claude por voz no Windows,
incluindo operação hands-free em ambiente de planta, onde as mãos
frequentemente estão ocupadas ou sujas. O sistema deve transcrever fala em
português (primário), inglês, espanhol e francês, reconhecer vocabulário
técnico de processo (degomagem, OER, APC, HEFA, macaúba, barg, NIR, EFB etc.)
e entregar o texto ao Claude preservando o contexto de trabalho — os
conectores MCP já ativos no Claude Desktop (Obsidian em `B:\BlackBrain\BlackBrain`
e NotebookLM).

## 2. A restrição de partida

O Claude Desktop no Windows não tem entrada de voz nativa. O recurso Quick
Entry com ditado por Caps Lock é exclusivo do macOS; no Windows o Desktop
roda sem ele. O Voice Mode "falar e ouvir" existe só no Claude web e no
mobile. Portanto qualquer voz no Desktop no Windows é solução construída por
fora.

Um segundo ponto, técnico e não negociável na arquitetura: um servidor MCP
puro não resolve o hands-free. MCP é pull-based — o Claude só invoca a
ferramenta quando a conversa já está ativa. Um MCP consegue expor
`iniciar_escuta` / `transcrever` para uso sob demanda dentro de uma sessão,
mas não consegue ficar ligado aguardando uma palavra de ativação por conta
própria. Ativação real por wake word exige um processo standalone rodando em
segundo plano. Não gastar esforço tentando forçar wake word contínua dentro
de MCP; não é o modelo de execução dele.

## 3. Decisão de arquitetura

Duas arquiteturas viáveis. A recomendação é a Arquitetura A, opcionalmente
somada a um MCP fino (C).

- **A — Agente de voz standalone (recomendada, entrega o hands-free).**
  Processo Python em background que faz: detecção de wake word → gravação →
  transcrição → entrega ao Claude. É a única que serve para operação com mãos
  ocupadas e a única que funciona offline na planta.
- **B — Servidor MCP sob demanda (não é hands-free).** Servidor MCP
  registrado em `%APPDATA%\Claude\claude_desktop_config.json`, expondo
  ferramentas de escuta. Útil só para ditar prompts longos por voz dentro de
  uma sessão já iniciada por texto. Serve como complemento, não como solução
  principal.
- **C — MCP fino acoplado ao agente (opcional).** Expor `iniciar_escuta` /
  `parar_escuta` como MCP para que, já dentro de uma conversa, o próprio
  Claude possa ligar/desligar a escuta do agente da Arquitetura A. Baixo
  custo, bom ganho de fluidez. Construir só depois do MVP funcionando.

Construir A. Deixar ganchos para C. B não é prioridade.

## 4. Modo de entrega ao Claude

O agente precisa entregar o texto transcrito. Duas opções, cada uma com
custo:

- **Injeção na UI do Claude Desktop (preferida):** focar a janela do
  Desktop, colar a transcrição via clipboard e enviar. Mantém tudo dentro do
  Desktop, com os conectores MCP (Obsidian, NotebookLM) intactos. Risco:
  frágil a atualizações de layout do app — automação de UI quebra quando a
  interface muda. Isolar essa camada num único módulo (`dispatcher`) para
  conserto rápido.
- **Chamada direta à API Anthropic:** mais estável e rápida, mas perde o
  contexto dos conectores MCP do Desktop, a menos que replicados. Deixar
  como modo alternativo selecionável por config.

Default = injeção na UI. Fallback configurável = API.

## 5. Stack técnica sugerida

- Linguagem: Python 3.11+
- Wake word: openWakeWord (open source, treino de palavra custom) ou
  Picovoice Porcupine (tier gratuito, robusto). Wake word sugerida a
  configurar: `"Ei Claude"` / `"Claude"`.
- STT: `faster-whisper` local (offline, sem nuvem, bom com PT/EN técnico).
  Tamanho de modelo configurável (`base` a `large-v3`) conforme hardware.
  Fallback de nuvem (Deepgram ou Whisper API) opcional para máxima acurácia
  quando houver rede.
- Viés de vocabulário: lista de termos de domínio injetada como prompt/bias
  no STT.
- TTS (opcional, fase posterior): `pyttsx3` offline para resposta falada;
  ElevenLabs se quiser qualidade. Em zona ruidosa, priorizar legenda em tela
  em vez de áudio.
- Automação de UI: `pywinauto` (preferido no Windows) ou `pyautogui` +
  clipboard.
- Hotkey global: biblioteca de hotkey global para o push-to-talk.

## 6. Módulos

```
voz-claude/
├── config.yaml            # idioma, wake word, modelo STT, vocabulário, modo de entrega, hotkey
├── main.py                # loop principal / orquestração
├── wake_word.py           # detecção de wake word
├── stt.py                 # transcrição (faster-whisper + fallback)
├── vocab.py               # lista de termos de domínio e biasing
├── dispatcher.py          # entrega: injeção UI OU API (isolar aqui a fragilidade)
├── ptt.py                 # push-to-talk por hotkey global
├── tts.py                 # resposta falada (fase 3, opcional)
├── logger.py              # log de reconhecimento p/ depurar erros
└── mcp_server.py          # ganchos MCP iniciar/parar escuta (fase 3, opcional)
```

## 7. Requisitos funcionais

- Offline-first. A planta não tem rede confiável e há questão de privacidade
  de dados operacionais. STT local deve funcionar sem internet; nuvem é
  opcional e explícita.
- Push-to-talk como modo real, não fallback decorativo. Em zona de caldeira /
  área de 85+ dB, wake word contínua vai ter falso-negativo alto. Hotkey
  global de push-to-talk precisa funcionar de forma independente e confiável
  — é o modo primário nas áreas barulhentas.
- Multilíngue com troca por config: PT-BR primário; EN, ES, FR selecionáveis.
- Vocabulário técnico configurável por arquivo, sem recompilar.
- Modo de entrega selecionável (UI / API) por config.
- Log de transcrições com timestamp para depurar erros de reconhecimento.

## 8. Build em fases

- **Fase 1 — MVP:** push-to-talk (hotkey) + `faster-whisper` local +
  injeção via clipboard no Claude Desktop. Sem wake word, sem TTS. Objetivo:
  ditar prompt por voz e enviar, funcionando de ponta a ponta.
- **Fase 2 — Hands-free:** adicionar detecção de wake word + escuta
  contínua com viés de vocabulário. Manter push-to-talk ativo em paralelo.
- **Fase 3 — Refino:** TTS opcional, MCP fino (Arquitetura C), fallback de
  STT em nuvem, troca dinâmica de idioma.

## 9. Critérios de aceite (mensuráveis)

- Push-to-talk transcreve e entrega ao Claude em ≤ 3 s de latência com
  modelo `base`/`small` em CPU comum.
- Frase-teste técnica transcrita corretamente incluindo termos de domínio:
  "Ajustar o setpoint de degomagem para reduzir o desvio de cor no
  branqueamento em 6 por cento" — sem erro nos termos "degomagem",
  "branqueamento", "setpoint".
- Wake word (Fase 2): taxa de falso-positivo aceitável em ambiente de
  escritório silencioso; em zona ruidosa, documentar a degradação e assumir
  push-to-talk.
- Módulo `dispatcher` isolado de forma que trocar UI↔API não toque no resto
  do código.

## 10. Riscos assumidos

- Injeção de UI é frágil. Atualização do Claude Desktop pode quebrar o
  envio. Por isso o `dispatcher` fica isolado — conserto de um arquivo, não
  do sistema.
- Wake word em planta ruidosa não é confiável. Push-to-talk é o modo real
  nas áreas de 85+ dB, não um plano B.
- Whisper local grande em hardware modesto roda em 1–3 s por transcrição.
  Dimensionar o tamanho do modelo ao hardware disponível.
- Sem suporte oficial da Anthropic. Isto roda por fora do produto;
  manutenção é minha.

## 11. Contexto de ambiente para o Claude Code

- Config do Claude Desktop no Windows:
  `%APPDATA%\Claude\claude_desktop_config.json`.
- Conectores MCP já ativos que não podem ser quebrados: Obsidian
  (`B:\BlackBrain\BlackBrain`) e NotebookLM.
- Se optar por expor MCP (Fase 3), registrar sem sobrescrever os servidores
  existentes no arquivo de config.

**Instrução ao Claude Code:** comece pela Fase 1 (MVP). Entregue rodando de
ponta a ponta antes de avançar. Isole a fragilidade de injeção de UI no
`dispatcher` desde o primeiro commit. Não implemente wake word dentro de MCP.
