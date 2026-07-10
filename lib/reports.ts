import * as XLSX from "xlsx";
import { prisma } from "./prisma";
import { getCategoryInfo } from "./classification";
import { formatDateTime } from "./format";

/** Relatório semanal: uma linha por movimento com data posterior ao corte informado. */
export async function buildWeeklyReportBuffer(since: Date): Promise<Buffer> {
  const movements = await prisma.movement.findMany({
    where: { dataHora: { gte: since } },
    orderBy: { dataHora: "desc" },
    include: { process: true },
  });

  const rows = movements.map((m) => ({
    processo: m.process.numeroCnjFmt,
    cliente: m.process.cliente,
    data: formatDateTime(m.dataHora),
    movimento: m.descricao,
    categoria: getCategoryInfo(m.categoria).label,
  }));

  const worksheet = XLSX.utils.json_to_sheet(rows, {
    header: ["processo", "cliente", "data", "movimento", "categoria"],
  });
  const workbook = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(workbook, worksheet, "novidades");
  return XLSX.write(workbook, { type: "buffer", bookType: "xlsx" }) as Buffer;
}
