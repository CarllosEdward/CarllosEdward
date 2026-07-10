import * as XLSX from "xlsx";
import { validateCnj, onlyDigits } from "./cnj";

export interface ParsedProcessRow {
  row: number; // linha na planilha (1-based, incluindo cabeçalho)
  numeroCnjDigits: string;
  numeroCnjFormatted: string;
  cliente: string;
  parteContraria?: string;
  tribunal: string;
  responsavel?: string;
  tags?: string;
  observacoes?: string;
}

export interface RejectedRow {
  row: number;
  numeroProcesso?: string;
  motivo: string;
}

export interface ParseResult {
  valid: ParsedProcessRow[];
  rejected: RejectedRow[];
}

const REQUIRED_COLUMNS = ["numero_processo", "cliente", "tribunal"];

const COLUMN_ALIASES: Record<string, string> = {
  numero_processo: "numero_processo",
  numeroprocesso: "numero_processo",
  "numero do processo": "numero_processo",
  cliente: "cliente",
  parte_contraria: "parte_contraria",
  partecontraria: "parte_contraria",
  "parte contraria": "parte_contraria",
  tribunal: "tribunal",
  responsavel: "responsavel",
  "responsável": "responsavel",
  tags: "tags",
  observacoes: "observacoes",
  "observações": "observacoes",
};

function normalizeHeader(header: string): string {
  const stripped = header
    .toString()
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, ""); // remove acentos
  return COLUMN_ALIASES[stripped] ?? stripped;
}

function cellToString(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") return String(value);
  return String(value).trim();
}

/**
 * Faz o parse de um arquivo .xlsx ou .csv (buffer) contendo a planilha de
 * processos e retorna as linhas válidas e as rejeitadas com o motivo.
 * Não lança exceção por linhas inválidas — apenas por arquivo ilegível ou
 * sem as colunas obrigatórias.
 */
export function parseProcessSpreadsheet(buffer: Buffer | ArrayBuffer, filename = "planilha"): ParseResult {
  let workbook: XLSX.WorkBook;
  try {
    workbook = XLSX.read(buffer, { type: "buffer", cellDates: false });
  } catch (err) {
    throw new Error(`Não foi possível ler o arquivo "${filename}": ${(err as Error).message}`);
  }

  const sheetName = workbook.SheetNames[0];
  if (!sheetName) {
    throw new Error(`A planilha "${filename}" não contém nenhuma aba.`);
  }
  const sheet = workbook.Sheets[sheetName];
  const rows: unknown[][] = XLSX.utils.sheet_to_json(sheet, { header: 1, blankrows: false, defval: "" });

  if (rows.length === 0) {
    throw new Error(`A planilha "${filename}" está vazia.`);
  }

  const rawHeader = rows[0].map((h) => cellToString(h));
  const header = rawHeader.map(normalizeHeader);

  const missing = REQUIRED_COLUMNS.filter((c) => !header.includes(c));
  if (missing.length > 0) {
    throw new Error(
      `Colunas obrigatórias ausentes na planilha: ${missing.join(", ")}. Baixe o modelo para conferir o formato esperado.`
    );
  }

  const colIndex: Record<string, number> = {};
  header.forEach((name, idx) => {
    if (name && colIndex[name] === undefined) colIndex[name] = idx;
  });

  const valid: ParsedProcessRow[] = [];
  const rejected: RejectedRow[] = [];
  const seenInFile = new Set<string>();

  for (let i = 1; i < rows.length; i++) {
    const rowNumber = i + 1; // linha real na planilha (1-based, cabeçalho = linha 1)
    const raw = rows[i];
    const isEmptyRow = raw.every((cell) => cellToString(cell) === "");
    if (isEmptyRow) continue;

    const get = (col: string): string => {
      const idx = colIndex[col];
      return idx === undefined ? "" : cellToString(raw[idx]);
    };

    const numeroRaw = get("numero_processo");
    const cliente = get("cliente");
    const tribunal = get("tribunal");

    if (!numeroRaw) {
      rejected.push({ row: rowNumber, motivo: "Campo numero_processo vazio" });
      continue;
    }
    if (!cliente) {
      rejected.push({ row: rowNumber, numeroProcesso: numeroRaw, motivo: "Campo cliente vazio" });
      continue;
    }
    if (!tribunal) {
      rejected.push({ row: rowNumber, numeroProcesso: numeroRaw, motivo: "Campo tribunal vazio" });
      continue;
    }

    const cnj = validateCnj(numeroRaw);
    if (!cnj.valid) {
      rejected.push({ row: rowNumber, numeroProcesso: numeroRaw, motivo: cnj.error ?? "Número CNJ inválido" });
      continue;
    }

    if (seenInFile.has(cnj.digits)) {
      rejected.push({
        row: rowNumber,
        numeroProcesso: numeroRaw,
        motivo: "Número CNJ duplicado nesta planilha (apenas a primeira ocorrência foi mantida)",
      });
      continue;
    }
    seenInFile.add(cnj.digits);

    valid.push({
      row: rowNumber,
      numeroCnjDigits: cnj.digits,
      numeroCnjFormatted: cnj.formatted,
      cliente,
      parteContraria: get("parte_contraria") || undefined,
      tribunal: tribunal.toUpperCase(),
      responsavel: get("responsavel") || undefined,
      tags: get("tags") || undefined,
      observacoes: get("observacoes") || undefined,
    });
  }

  return { valid, rejected };
}

/** Gera o buffer .xlsx do modelo de planilha para download. */
export function buildTemplateWorkbook(): Buffer {
  const headers = [
    "numero_processo",
    "cliente",
    "parte_contraria",
    "tribunal",
    "responsavel",
    "tags",
    "observacoes",
  ];
  const example = [
    "1048291-26.2024.8.26.0114",
    "Carlos Eduardo A. Cordeiro",
    "FGR Urbanismo Belém",
    "TJSP",
    "Dr. Mateus Fachin",
    "imobiliário; repetitivo-1420",
    "REsp suspenso — Tema 1420 STJ",
  ];
  const worksheet = XLSX.utils.aoa_to_sheet([headers, example]);
  const workbook = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(workbook, worksheet, "processos");
  return XLSX.write(workbook, { type: "buffer", bookType: "xlsx" }) as Buffer;
}

export { onlyDigits };
