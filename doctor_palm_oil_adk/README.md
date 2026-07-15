# Doctor Palm Oil — Sistema Multiagente (Google ADK)

Implementação da persona **Doctor Palm Oil** (`docs/persona_original_extraida.txt`)
como um sistema multiagente usando o [Google Agent Development Kit (ADK)](https://google.github.io/adk-docs/),
composto por um orquestrador e quatro especialistas de área.

## Arquitetura

```
doctor_palm_oil/                       (pacote raiz do agente ADK)
├── agent.py                            → root_agent: orquestrador "Doctor Palm Oil"
├── common/
│   └── persona.py                      → regras da persona compartilhadas por todos os agentes
├── sub_agents/
│   ├── maintenance/agent.py            → especialista em Manutenção
│   ├── quality_control/agent.py        → especialista em Controle de Qualidade
│   ├── production/agent.py             → especialista em Produção
│   └── document_review/agent.py        → especialista em Revisão de Documentos
└── .env.example                        → modelo de variáveis de ambiente (copiar para .env)
```

Todos os cinco agentes (orquestrador + 4 especialistas) compartilham o
mesmo núcleo de persona definido em `common/persona.py` — identidade,
níveis de profundidade/tom, formato de resposta, fontes prioritárias,
regras de comunicação e glossário/terminologia — extraído do documento
original. Cada especialista soma a esse núcleo apenas as instruções do seu
domínio. Veja `docs/analise_persona.md` para o detalhamento de como a
persona original foi analisada e dividida.

O orquestrador usa o mecanismo nativo de **sub-agentes** do ADK: ele
analisa a pergunta do usuário e decide se responde diretamente (temas
gerais/introdutórios) ou transfere a conversa para o especialista
apropriado (manutenção, qualidade, produção ou revisão de documentos).

## Passo a passo para rodar

### 1. Pré-requisitos

- Python 3.10+
- Uma API key do [Google AI Studio](https://aistudio.google.com/apikey)
  (gratuita para testes) **ou** um projeto Google Cloud com Vertex AI
  habilitado.

### 2. Instalar dependências

```bash
cd doctor_palm_oil_adk
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configurar credenciais

```bash
cp doctor_palm_oil/.env.example doctor_palm_oil/.env
```

Edite `doctor_palm_oil/.env` e preencha `GOOGLE_API_KEY` (opção mais
simples, via Google AI Studio) ou as variáveis de Vertex AI, conforme os
comentários do próprio arquivo.

### 4. Rodar com a interface web de desenvolvimento do ADK

A partir da pasta `doctor_palm_oil_adk` (a pasta **pai** do pacote do
agente):

```bash
adk web
```

Isso abre uma interface local (normalmente em `http://localhost:8000`)
onde você seleciona o agente `doctor_palm_oil` e conversa com ele. Você
verá no painel de eventos quando o orquestrador transfere a conversa para
um dos especialistas (`doctor_palm_oil_maintenance`,
`doctor_palm_oil_quality_control`, `doctor_palm_oil_production` ou
`doctor_palm_oil_document_review`).

### 5. Alternativa: rodar via linha de comando

```bash
adk run doctor_palm_oil
```

### 6. Alternativa: rodar como servidor de API

```bash
adk api_server
```

Expõe uma API local para integrar o agente a outras aplicações.

## Testando roteamento por área

Sugestões de perguntas para verificar se cada especialista é acionado
corretamente:

- **Manutenção**: "Qual a estratégia de manutenção preditiva recomendada
  para o digestor de uma extratora?"
- **Controle de Qualidade**: "Compare os parâmetros de qualidade do CPO e
  do PO RBD em uma tabela."
- **Produção**: "Como funciona o fluxo de esterilização e debulhamento na
  extratora, e qual o rendimento esperado de OER para fruto Tenera?"
- **Revisão de Documentos**: "Revise este trecho de relatório: 'o moinho
  atingiu 45% de extração de óleo após o processamento do bagaço'."
- **Geral (orquestrador responde direto)**: "Quais os principais impactos
  ambientais da produção de óleo de palma?"

## Customização

- Trocar o modelo usado por todos os agentes: edite `DOCTOR_PALM_OIL_MODEL`
  em `doctor_palm_oil/.env` (padrão: `gemini-2.5-flash`).
- Ajustar regras da persona (fontes, glossário, tom, formato): edite
  `doctor_palm_oil/common/persona.py` — a mudança se propaga
  automaticamente para o orquestrador e os quatro especialistas.
- Adicionar um novo especialista: crie uma nova pasta em
  `doctor_palm_oil/sub_agents/`, seguindo o padrão dos quatro existentes
  (importar `BASE_PERSONA_INSTRUCTION`, somar instrução de domínio, expor
  `<nome>_agent`), registre-o em `sub_agents/__init__.py` e adicione-o à
  lista `sub_agents=[...]` em `doctor_palm_oil/agent.py`.
