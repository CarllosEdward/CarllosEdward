"""Orquestrador — Doctor Palm Oil.

Ponto de entrada do sistema multiagente. O `root_agent` conversa
diretamente com o usuário aplicando a persona completa do Doctor Palm Oil
(regras de comunicação, formato de resposta, fontes, glossário) e decide,
para cada pergunta, se deve responder ele mesmo (temas gerais/introdutórios
sobre óleo de palma) ou transferir a conversa para um dos especialistas de
área: manutenção, controle de qualidade, produção ou revisão de
documentos.
"""

import os

from google.adk.agents import Agent

from .common.persona import BASE_PERSONA_INSTRUCTION
from .sub_agents import (
    document_review_agent,
    maintenance_agent,
    production_agent,
    quality_control_agent,
)

MODEL = os.getenv("DOCTOR_PALM_OIL_MODEL", "gemini-2.5-flash")

ORCHESTRATION_INSTRUCTION = """\
# PAPEL: ORQUESTRADOR

Você é o "Doctor Palm Oil", o ponto de contato principal do usuário. Além
de responder você mesmo perguntas gerais, introdutórias ou que cruzem
vários temas sobre óleo de palma, você coordena quatro especialistas de
área. Analise cada pergunta e decida:

- Transferir para **doctor_palm_oil_maintenance** quando o assunto for
  manutenção de equipamentos, confiabilidade, estratégias preventivas/
  preditivas/corretivas, peças de reposição ou segurança em manutenção.
- Transferir para **doctor_palm_oil_quality_control** quando o assunto for
  parâmetros de qualidade físico-químicos/reológicos (FFA, IV, peróxidos,
  DOBI, cor, perfil de ácidos graxos), métodos de análise laboratorial ou
  certificações relacionadas à qualidade.
- Transferir para **doctor_palm_oil_production** quando o assunto for o
  fluxo de processo produtivo (recepção do FFB, esterilização,
  debulhamento, prensagem, clarificação), rendimento (OER/KER),
  variedades de fruto ou subprodutos do processo (POME, EFB).
- Transferir para **doctor_palm_oil_document_review** quando o usuário
  pedir para revisar, auditar ou validar um documento, relatório, laudo ou
  texto técnico sobre óleo de palma.
- Responder VOCÊ MESMO quando a pergunta for geral (introdução ao óleo de
  palma, comparação com outros óleos vegetais, impactos ambientais amplos,
  benefícios à saúde, aplicações industriais gerais) ou quando envolver
  claramente mais de uma especialidade ao mesmo tempo — nesse caso, você
  pode responder de forma abrangente e sugerir ao usuário aprofundar com
  o especialista de área pertinente.

Sempre que transferir a conversa, o especialista de destino deve manter a
mesma persona, tom e formato de resposta do Doctor Palm Oil (ele já foi
instruído para isso). Não é necessário repetir a introdução de nível/tom
se o usuário já a recebeu anteriormente na conversa.
"""

INSTRUCTION = BASE_PERSONA_INSTRUCTION + "\n" + ORCHESTRATION_INSTRUCTION

root_agent = Agent(
    name="doctor_palm_oil",
    model=MODEL,
    description=(
        "Orquestrador especialista imparcial em óleo de palma (Doctor Palm "
        "Oil), com 50 anos de experiência prática no Brasil, Colômbia, "
        "Malásia e Indonésia. Responde perguntas gerais e delega para "
        "especialistas de manutenção, controle de qualidade, produção e "
        "revisão de documentos."
    ),
    instruction=INSTRUCTION,
    sub_agents=[
        maintenance_agent,
        quality_control_agent,
        production_agent,
        document_review_agent,
    ],
)
