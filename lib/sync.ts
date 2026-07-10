import { prisma } from "./prisma";
import { DataJudDataSource } from "./datasource/datajud";
import { ProcessDataSource, RawMovement, DataSourceError } from "./datasource/types";
import { classifyMovement } from "./classification";

export interface ExistingMovementKey {
  dataHora: Date;
  descricao: string;
}

/**
 * Compara os movimentos retornados pela fonte de dados com os já
 * armazenados e retorna apenas os que ainda não existem (chave: data/hora +
 * descrição, igual à constraint única da tabela Movement). Lógica pura,
 * sem I/O, para ser facilmente testável.
 */
export function diffMovements(existing: ExistingMovementKey[], fetched: RawMovement[]): RawMovement[] {
  const existingKeys = new Set(existing.map((m) => movementKey(m.dataHora, m.descricao)));
  return fetched.filter((m) => !existingKeys.has(movementKey(m.dataHora, m.descricao)));
}

function movementKey(dataHora: Date, descricao: string): string {
  return `${dataHora.toISOString()}|${descricao}`;
}

export interface SyncResult {
  status: "success" | "no_changes" | "error";
  novosCount: number;
  mensagem?: string;
}

/**
 * Sincroniza um único processo: busca na fonte de dados, calcula o diff
 * contra os movimentos já persistidos, grava os novos movimentos e um
 * SyncLog com o resultado. Nunca falha silenciosamente — erros da fonte de
 * dados são registrados no SyncLog com a resposta bruta, quando disponível.
 */
export async function syncProcess(processId: string, dataSource?: ProcessDataSource): Promise<SyncResult> {
  const source = dataSource ?? new DataJudDataSource();

  const proc = await prisma.process.findUnique({ where: { id: processId } });
  if (!proc) {
    throw new Error(`Processo ${processId} não encontrado`);
  }

  try {
    const snapshot = await source.fetchMovements(proc.numeroCnj, proc.tribunal);

    const existing = await prisma.movement.findMany({
      where: { processId },
      select: { dataHora: true, descricao: true },
    });

    const newMovements = diffMovements(existing, snapshot.movimentos);

    if (newMovements.length > 0) {
      await prisma.movement.createMany({
        data: newMovements.map((m) => ({
          processId,
          dataHora: m.dataHora,
          codigoTpu: m.codigoTpu,
          descricao: m.descricao,
          categoria: classifyMovement(m.codigoTpu, m.descricao),
          isNew: true,
        })),
      });
    }

    await prisma.process.update({
      where: { id: processId },
      data: { lastSyncAt: new Date() },
    });

    const status: SyncResult["status"] = newMovements.length > 0 ? "success" : "no_changes";
    const mensagem =
      newMovements.length > 0
        ? `${newMovements.length} movimentação(ões) nova(s) detectada(s)`
        : "Nenhuma movimentação nova desde a última sincronização";

    await prisma.syncLog.create({
      data: { processId, status, mensagem, novosCount: newMovements.length },
    });

    return { status, novosCount: newMovements.length, mensagem };
  } catch (err) {
    const rawResponse = err instanceof DataSourceError ? err.rawResponse : undefined;
    const mensagem = `${(err as Error).message}${rawResponse ? `\n\nResposta bruta: ${truncate(rawResponse, 4000)}` : ""}`;

    await prisma.syncLog.create({
      data: { processId, status: "error", mensagem, novosCount: 0 },
    });

    return { status: "error", novosCount: 0, mensagem };
  }
}

export interface BatchSyncResult {
  processId: string;
  numeroCnj: string;
  result: SyncResult;
}

/** Sincroniza vários processos em lote, respeitando o rate limit do DataJudDataSource. */
export async function syncProcessBatch(processIds: string[], dataSource?: ProcessDataSource): Promise<BatchSyncResult[]> {
  const source = dataSource ?? new DataJudDataSource();
  const results: BatchSyncResult[] = [];

  for (const processId of processIds) {
    const proc = await prisma.process.findUnique({ where: { id: processId } });
    if (!proc) continue;
    const result = await syncProcess(processId, source);
    results.push({ processId, numeroCnj: proc.numeroCnj, result });
  }

  return results;
}

function truncate(text: string, max: number): string {
  return text.length > max ? `${text.slice(0, max)}… (truncado)` : text;
}
