import { prisma } from "./prisma";
import { parseProcessSpreadsheet, ParsedProcessRow, RejectedRow } from "./excel-parser";

export interface ImportSummary {
  createdCount: number;
  updatedCount: number;
  rejected: RejectedRow[];
  total: number;
}

/**
 * Importa uma planilha e grava/atualiza os processos no banco.
 * Chave de deduplicação: número CNJ normalizado (apenas dígitos).
 * Reimportar a mesma planilha atualiza os cadastros existentes em vez de duplicar.
 */
export async function importProcessSpreadsheet(buffer: Buffer, filename: string): Promise<ImportSummary> {
  const { valid, rejected } = parseProcessSpreadsheet(buffer, filename);

  let createdCount = 0;
  let updatedCount = 0;

  for (const row of valid) {
    const existing = await prisma.process.findUnique({ where: { numeroCnj: row.numeroCnjDigits } });

    const data = buildProcessData(row);

    if (existing) {
      await prisma.process.update({ where: { id: existing.id }, data });
      updatedCount++;
    } else {
      await prisma.process.create({ data: { numeroCnj: row.numeroCnjDigits, ...data } });
      createdCount++;
    }
  }

  return { createdCount, updatedCount, rejected, total: valid.length + rejected.length };
}

function buildProcessData(row: ParsedProcessRow) {
  return {
    numeroCnjFmt: row.numeroCnjFormatted,
    cliente: row.cliente,
    parteContraria: row.parteContraria ?? null,
    tribunal: row.tribunal,
    responsavel: row.responsavel ?? null,
    tags: row.tags ?? null,
    observacoes: row.observacoes ?? null,
  };
}
