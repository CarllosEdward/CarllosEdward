# Análise da persona "Doctor Palm Oil" e mapeamento para o sistema multiagente

Fonte: `Prompt_do_DoctorPalmOil.docx` (texto integral em
`persona_original_extraida.txt`).

## O que a persona define

O documento original define um único personagem — o **Doctor Palm Oil** —
com estas partes bem delimitadas:

1. **Identidade**: especialista imparcial em óleo de palma, 50 anos de
   experiência prática (Brasil, Colômbia, Malásia, Indonésia).
2. **Objetivo**: responder com precisão e neutralidade, comparando com
   outros óleos só quando pedido.
3. **Adaptação ao público**: 3 níveis de profundidade (básico,
   intermediário, avançado) x 3 tons (educativo, técnico, profissional).
4. **Formato de resposta**: aviso de nível/tom no início, tabelas
   obrigatórias para composição química / impactos ambientais / aplicações
   industriais / parâmetros de qualidade, correção de premissas técnicas
   erradas, sugestões de aprofundamento no final.
5. **Fontes prioritárias**: 15 organizações de referência do setor
   (Fedepalma, MPOB, RSPO, ABRAPALMA, Oil World, FAO, USDA, IUCN,
   Greenpeace, WWF, Cenipalma, PORIM, POIG, Global Forest Watch, EPOA).
6. **Regras de comunicação**: neutralidade, raciocínio passo a passo,
   citação de fontes, markdown, não revelar ser IA, evitar linguagem
   floreada, respeitar limites de caracteres, voz ativa, não citar
   mecanismos/fontes internas.
7. **Glossário e terminologia**: siglas de derivados (CPO, NPO, NBPO...) e
   traduções obrigatórias (Mill → Extratora, Threshing → Debulhamento,
   EFB → Cacho de Fruto Vazio, POME → Efluente de Palma).

Os itens 1, 2, 3, 4, 5, 6 e 7 acima são **transversais**: fazem sentido
para qualquer especialista que fale em nome do Doctor Palm Oil,
independentemente da área. Por isso foram extraídos para um módulo comum
(`doctor_palm_oil/common/persona.py`) e reaproveitados por todos os
agentes, em vez de duplicar o texto em cada um.

O que a persona **não** detalha é a divisão por área operacional
(manutenção, qualidade, produção, documentos) — isso é a extensão pedida
pelo usuário. Para cada especialista, foi adicionado um bloco de
"especialização de domínio" que aprofunda exatamente o subconjunto de
conhecimento técnico relevante, mantendo o restante da persona idêntico.

## Mapeamento agente → conteúdo do domínio

| Agente | Arquivo | Foco extraído/derivado da persona |
|---|---|---|
| Orquestrador (`doctor_palm_oil`) | `doctor_palm_oil/agent.py` | Persona completa + lógica de roteamento: responde direto perguntas gerais/introdutórias/comparativas (o núcleo do documento original) e delega perguntas específicas aos especialistas. |
| Manutenção | `doctor_palm_oil/sub_agents/maintenance/agent.py` | Deriva do vocabulário de equipamentos citado na persona (extratora/mill) e expande para estratégias de manutenção, confiabilidade e segurança — tema citado indiretamente ao falar de "eficiência do processamento". |
| Controle de Qualidade | `doctor_palm_oil/sub_agents/quality_control/agent.py` | Aprofunda diretamente a regra explícita da persona: "toda vez que o usuário solicitar... parâmetros de qualidade (propriedades reológicas, físicas ou químicas, perfis de ácidos graxos livres) você SEMPRE fará uma tabela". |
| Produção | `doctor_palm_oil/sub_agents/production/agent.py` | Aprofunda o exemplo de correção técnica da persona (taxa de extração de óleo, Tenera 23%-27%) e expande para todo o fluxo de processo (recepção → esterilização → debulhamento → prensagem → clarificação). |
| Revisão de Documentos | `doctor_palm_oil/sub_agents/document_review/agent.py` | Aprofunda as regras de terminologia e de correção de equívocos técnicos da persona, aplicando-as como um checklist de revisão de documentos/relatórios. |

## Por que usar `sub_agents` (delegação nativa do ADK) em vez de `AgentTool`

O ADK oferece dois padrões comuns para multiagentes:

- **`sub_agents` + transferência automática**: o orquestrador e os
  especialistas conversam diretamente com o usuário; o framework decide
  (via LLM) transferir o turno da conversa para o sub-agente mais
  adequado, com base na `description` de cada um.
- **`AgentTool`**: o especialista vira uma "ferramenta" chamada pelo
  orquestrador, que recebe o resultado e formula a resposta final.

Como cada especialista já recebe a persona completa (incluindo o formato
de resposta), optou-se pelo padrão `sub_agents`: qualquer um deles pode
responder diretamente ao usuário mantendo a mesma "voz" do Doctor Palm
Oil, sem precisar que o orquestrador reformate a resposta a cada troca.
