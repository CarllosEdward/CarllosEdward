import { prisma } from "./prisma";

export interface ProcessSummary {
  id: string;
  numeroCnj: string;
  numeroCnjFmt: string;
  cliente: string;
  parteContraria: string | null;
  tribunal: string;
  responsavel: string | null;
  tags: string[];
  observacoes: string | null;
  lastSyncAt: Date | null;
  lastMovement: { dataHora: Date; descricao: string; categoria: string } | null;
  novidadeCount: number;
}

export function parseTags(tags: string | null): string[] {
  return tags
    ? tags
        .split(";")
        .map((t) => t.trim())
        .filter(Boolean)
    : [];
}

export async function listProcessesSummary(): Promise<ProcessSummary[]> {
  const [processes, newCounts] = await Promise.all([
    prisma.process.findMany({
      orderBy: { updatedAt: "desc" },
      include: { movements: { orderBy: { dataHora: "desc" }, take: 1 } },
    }),
    prisma.movement.groupBy({ by: ["processId"], where: { isNew: true }, _count: { _all: true } }),
  ]);

  const newCountMap = new Map(newCounts.map((c) => [c.processId, c._count._all]));

  return processes.map((p) => ({
    id: p.id,
    numeroCnj: p.numeroCnj,
    numeroCnjFmt: p.numeroCnjFmt,
    cliente: p.cliente,
    parteContraria: p.parteContraria,
    tribunal: p.tribunal,
    responsavel: p.responsavel,
    tags: parseTags(p.tags),
    observacoes: p.observacoes,
    lastSyncAt: p.lastSyncAt,
    lastMovement: p.movements[0]
      ? { dataHora: p.movements[0].dataHora, descricao: p.movements[0].descricao, categoria: p.movements[0].categoria }
      : null,
    novidadeCount: newCountMap.get(p.id) ?? 0,
  }));
}

export async function markProcessViewed(id: string): Promise<void> {
  await prisma.$transaction([
    prisma.movement.updateMany({ where: { processId: id, isNew: true }, data: { isNew: false } }),
    prisma.process.update({ where: { id }, data: { lastViewedAt: new Date() } }),
  ]);
}

export async function getProcessDetail(id: string) {
  const proc = await prisma.process.findUnique({
    where: { id },
    include: {
      movements: { orderBy: { dataHora: "desc" } },
      syncLogs: { orderBy: { timestamp: "desc" }, take: 20 },
    },
  });
  if (!proc) return null;
  return { ...proc, tags: parseTags(proc.tags) };
}

/** URL pública de consulta do processo no tribunal, para abrir em nova aba (texto integral não disponível via DataJud). */
export function buildTribunalSearchUrl(tribunal: string, numeroCnjFmt: string): string {
  const query = encodeURIComponent(numeroCnjFmt);
  const knownUrls: Record<string, string> = {
    TJSP: `https://esaj.tjsp.jus.br/cpopg/search.do?conversationId=&cbPesquisa=NUMPROC&numeroDigitoAnoUnificado=${query}`,
    TJRJ: `https://www3.tjrj.jus.br/consultaprocessual/#/consultapublica`,
  };
  return knownUrls[tribunal.toUpperCase()] ?? `https://www.cnj.jus.br/pjecnj/`;
}
