# Monitor de Processos Judiciais

Aplicação web para advogados acompanharem uma carteira de processos judiciais:
importe uma planilha, sincronize as movimentações via **API Pública do DataJud
(CNJ)**, acompanhe novidades e exporte relatórios semanais.

## Stack

- Next.js 14 (App Router) + TypeScript
- Prisma + SQLite (driver adapter `@prisma/adapter-better-sqlite3`)
- SheetJS (`xlsx`) para leitura/geração de planilhas
- Tailwind CSS + TanStack Table
- `node-cron` para o job diário (com endpoint alternativo para cron externo)
- Vitest para o parser de Excel, validador CNJ, diff de movimentos, mapeamento
  DataJud e rate limiter
- `iron-session` para sessão simples de e-mail/senha (sem OAuth)

## Configuração inicial

```bash
npm install
cp .env.example .env      # ajuste os segredos antes de ir para produção
npx prisma migrate dev    # cria o banco SQLite e aplica o schema
npm run db:seed           # cria 3 processos de exemplo + usuário de teste
npm run dev
```

Usuário de teste criado pelo seed: `advogado@escritorio.com.br` / `mudeesta123`
(troque a senha assim que possível — não há fluxo de troca de senha na UI
ainda; atualize via Prisma Studio ou um script).

### Variáveis de ambiente (`.env`)

| Variável | Descrição |
|---|---|
| `DATABASE_URL` | Caminho do arquivo SQLite (`file:./prisma/dev.db`) |
| `DATAJUD_API_KEY` | Chave pública da API DataJud (CNJ). Confirme a versão vigente em [datajud-wiki.cnj.jus.br](https://datajud-wiki.cnj.jus.br) antes de usar em produção — nunca hardcode a chave no código. |
| `SESSION_SECRET` | Segredo (≥32 caracteres) usado para cifrar o cookie de sessão |
| `ENABLE_SYNC_CRON` | `"true"` para habilitar o job `node-cron` diário dentro do processo Next |
| `CRON_SECRET` | Segredo do header `x-cron-secret` aceito por `POST /api/cron/sync` |

## Estrutura de dados

`Process` (dados cadastrais), `Movement` (linha do tempo, com `isNew` marcando
novidade desde a última visita do usuário ao processo), `SyncLog` (histórico de
cada sincronização, inclusive erros com a resposta bruta da fonte de dados),
`User` (autenticação simples).

## Fonte de dados: DataJud

A busca de movimentações usa a **API Pública do DataJud (CNJ)**, abstraída
atrás da interface `ProcessDataSource` (`lib/datasource/types.ts`) — trocar de
fonte (scraping, outra API) não exige alterar a lógica de sincronização
(`lib/sync.ts`). A implementação padrão (`lib/datasource/datajud.ts`):

- Respeita um rate limit de ~2 requisições/segundo (`lib/rate-limiter.ts`),
  compartilhado entre todas as chamadas.
- Faz retry com backoff exponencial em erros 5xx/rede.
- Nunca falha silenciosamente: erros (inclusive contrato de resposta
  inesperado) são gravados no `SyncLog` com a resposta bruta.
- Mapeia sigla de tribunal → endpoint via `config/tribunais.json` (edite para
  adicionar tribunais).

O DataJud não retorna o texto integral de decisões — cada processo tem um link
para a consulta pública do tribunal (`lib/processes-query.ts#buildTribunalSearchUrl`).

> **Nota sobre este ambiente:** o acesso de saída deste sandbox bloqueia o
> host `api-publica.datajud.cnj.jus.br` (política de rede do ambiente
> gerenciado), então a sincronização real não pôde ser testada ao vivo aqui —
> o comportamento foi validado com testes unitários (mapeamento de resposta,
> diff de movimentos) e manualmente contra o erro real de rede (que é
> corretamente capturado e registrado no `SyncLog`, sem quebrar a aplicação).
> Ao rodar em um ambiente com acesso à internet, configure `DATAJUD_API_KEY`
> e teste a sincronização de um processo real.

## Classificação de movimentos (TPU)

`config/tpu-classification.json` mapeia códigos TPU e palavras-chave (aplicadas
sobre a descrição do movimento) para as categorias: Sentença/Acórdão (vermelho),
Decisão/Despacho (laranja), Recurso (roxo), Prazo/Intimação (amarelo), Trâmite
interno (cinza). Edite o JSON para ajustar o mapeamento sem tocar em código
(`lib/classification.ts`). O mesmo arquivo define as palavras-chave de alerta
usadas no painel de novidades.

## Sincronização

- Manual: botão "Sincronizar agora" no painel (lote) ou na tela do processo
  (individual) — `POST /api/processes/:id/sync` e `POST /api/processes/sync-all`.
- Automática: job diário via `node-cron` (`lib/cron.ts`), habilitado por
  `ENABLE_SYNC_CRON=true` e agendado via `instrumentation.ts`.
  **Em deploys serverless (Vercel etc.) o processo Node não roda continuamente,
  então `node-cron` não é confiável** — use um cron externo (Vercel Cron,
  GitHub Actions) apontando para `POST /api/cron/sync` com o header
  `x-cron-secret: <CRON_SECRET>`.

## Autenticação

Login simples por e-mail/senha (`iron-session`, cookie cifrado) — pensado para
um único escritório com poucos usuários, sem OAuth. Todas as rotas (páginas e
API) exigem sessão válida, exceto `/login`, `/api/auth/*` e `/api/cron/sync`
(protegida por segredo compartilhado em vez de sessão). Ver `middleware.ts`.

## Planilha de processos

Colunas: `numero_processo` (obrigatória, validada com dígito verificador
CNJ — módulo 97, Resolução CNJ 65/2008), `cliente` (obrigatória), `tribunal`
(obrigatória), `parte_contraria`, `responsavel`, `tags` (separadas por `;`),
`observacoes`. Linhas inválidas são reportadas com o motivo, sem abortar a
importação; reimportar a mesma planilha atualiza os processos existentes pela
chave do número CNJ (sem duplicar). Baixe o modelo em `/upload` ou
`GET /api/template`.

## Comandos

```bash
npm run dev             # servidor de desenvolvimento
npm run build            # build de produção
npm run test              # testes (Vitest)
npm run lint               # ESLint
npx prisma studio          # explorar o banco
npm run prisma:migrate    # nova migração
npm run db:seed             # repopular dados de exemplo
```

## Extensões futuras (fora do escopo atual)

- Envio de e-mail para alertas (ponto de extensão já isolado em
  `lib/classification.ts#matchesAlertKeyword` e no painel `/novidades`).
- Gestão de usuários pela UI (hoje via seed/Prisma Studio).
- Troca de fonte de dados (scraping) implementando `ProcessDataSource`.
