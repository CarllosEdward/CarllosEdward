import { prisma } from "./prisma";
import { matchesAlertKeyword } from "./classification";

export interface NovidadeItem {
  movementId: string;
  dataHora: Date;
  descricao: string;
  categoria: string;
  alertKeyword: string | null;
}

export interface NovidadeGroup {
  processId: string;
  numeroCnjFmt: string;
  cliente: string;
  tribunal: string;
  items: NovidadeItem[];
}

/** Agrupa por processo as movimentações cuja data é posterior ao corte informado (padrão: últimos 7 dias). */
export async function getWeeklyNovidades(since?: Date): Promise<NovidadeGroup[]> {
  const cutoff = since ?? new Date(Date.now() - 7 * 24 * 60 * 60 * 1000);

  const movements = await prisma.movement.findMany({
    where: { dataHora: { gte: cutoff } },
    orderBy: { dataHora: "desc" },
    include: { process: true },
  });

  const groups = new Map<string, NovidadeGroup>();
  for (const m of movements) {
    if (!groups.has(m.processId)) {
      groups.set(m.processId, {
        processId: m.processId,
        numeroCnjFmt: m.process.numeroCnjFmt,
        cliente: m.process.cliente,
        tribunal: m.process.tribunal,
        items: [],
      });
    }
    groups.get(m.processId)!.items.push({
      movementId: m.id,
      dataHora: m.dataHora,
      descricao: m.descricao,
      categoria: m.categoria,
      alertKeyword: matchesAlertKeyword(m.descricao),
    });
  }

  return Array.from(groups.values());
}
