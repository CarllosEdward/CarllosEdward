import { describe, it, expect } from "vitest";
import * as XLSX from "xlsx";
import { parseProcessSpreadsheet, buildTemplateWorkbook } from "../excel-parser";

const HEADERS = ["numero_processo", "cliente", "parte_contraria", "tribunal", "responsavel", "tags", "observacoes"];

function makeBuffer(rows: unknown[][]): Buffer {
  const ws = XLSX.utils.aoa_to_sheet([HEADERS, ...rows]);
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, ws, "processos");
  return XLSX.write(wb, { type: "buffer", bookType: "xlsx" }) as Buffer;
}

const VALID_1 = "1048291-26.2024.8.26.0114";
const VALID_2 = "0000002-58.2023.8.26.0100";
const VALID_3 = "0000003-78.2022.8.19.0001";
const INVALID_1 = "1048291-27.2024.8.26.0114"; // dígito verificador errado
const INVALID_2 = "123456"; // tamanho errado

describe("parseProcessSpreadsheet", () => {
  it("aceita linhas válidas e rejeita inválidas com motivo, sem abortar", () => {
    const buffer = makeBuffer([
      [VALID_1, "Cliente 1", "Réu 1", "TJSP", "Dr. A", "tag1", "obs1"],
      [VALID_2, "Cliente 2", "", "TJSP", "", "", ""],
      [INVALID_1, "Cliente 3", "", "TJSP", "", "", ""],
      [INVALID_2, "Cliente 4", "", "TJSP", "", "", ""],
      [VALID_3, "Cliente 5", "", "TJRJ", "", "", ""],
    ]);

    const { valid, rejected } = parseProcessSpreadsheet(buffer, "teste.xlsx");

    expect(valid).toHaveLength(3);
    expect(rejected).toHaveLength(2);
    expect(rejected.map((r) => r.row)).toEqual([4, 5]);
    expect(rejected[0].motivo).toMatch(/dígito verificador/i);
    expect(rejected[1].motivo).toMatch(/20 dígitos/i);
  });

  it("normaliza o número CNJ (com e sem pontuação)", () => {
    const buffer = makeBuffer([[VALID_1.replace(/\D/g, ""), "Cliente 1", "", "TJSP", "", "", ""]]);
    const { valid } = parseProcessSpreadsheet(buffer, "teste.xlsx");
    expect(valid[0].numeroCnjDigits).toBe("10482912620248260114");
    expect(valid[0].numeroCnjFormatted).toBe(VALID_1);
  });

  it("rejeita linhas com campos obrigatórios vazios", () => {
    const buffer = makeBuffer([
      ["", "Cliente sem numero", "", "TJSP", "", "", ""],
      [VALID_1, "", "", "TJSP", "", "", ""],
      [VALID_2, "Cliente sem tribunal", "", "", "", "", ""],
    ]);
    const { valid, rejected } = parseProcessSpreadsheet(buffer, "teste.xlsx");
    expect(valid).toHaveLength(0);
    expect(rejected).toHaveLength(3);
  });

  it("detecta duplicados dentro da mesma planilha", () => {
    const buffer = makeBuffer([
      [VALID_1, "Cliente 1", "", "TJSP", "", "", ""],
      [VALID_1, "Cliente 1 duplicado", "", "TJSP", "", "", ""],
    ]);
    const { valid, rejected } = parseProcessSpreadsheet(buffer, "teste.xlsx");
    expect(valid).toHaveLength(1);
    expect(rejected).toHaveLength(1);
    expect(rejected[0].motivo).toMatch(/duplicado/i);
  });

  it("lança erro quando faltam colunas obrigatórias", () => {
    const ws = XLSX.utils.aoa_to_sheet([["numero_processo", "cliente"], [VALID_1, "Cliente 1"]]);
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, "processos");
    const buffer = XLSX.write(wb, { type: "buffer", bookType: "xlsx" }) as Buffer;
    expect(() => parseProcessSpreadsheet(buffer, "teste.xlsx")).toThrow(/obrigatórias/i);
  });

  it("importa 50 processos com 2 inválidos: 48 válidos e 2 rejeitados", () => {
    function dv(base18: string): string {
      const num = BigInt(base18) * 100n;
      const rem = num % 97n;
      return (98n - rem).toString().padStart(2, "0");
    }
    function buildValid(seq: number): string {
      const nnnnnnn = String(seq).padStart(7, "0");
      const aaaa = "2024";
      const j = "8";
      const tr = "26";
      const oooo = "0100";
      const d = dv(nnnnnnn + aaaa + j + tr + oooo);
      return `${nnnnnnn}-${d}.${aaaa}.${j}.${tr}.${oooo}`;
    }

    const rows: unknown[][] = [];
    for (let i = 1; i <= 48; i++) {
      rows.push([buildValid(i), `Cliente ${i}`, "", "TJSP", "", "", ""]);
    }
    rows.push([INVALID_1, "Cliente inválido 1", "", "TJSP", "", "", ""]);
    rows.push([INVALID_2, "Cliente inválido 2", "", "TJSP", "", "", ""]);

    const buffer = makeBuffer(rows);
    const { valid, rejected } = parseProcessSpreadsheet(buffer, "carteira.xlsx");

    expect(valid).toHaveLength(48);
    expect(rejected).toHaveLength(2);
  });
});

describe("buildTemplateWorkbook", () => {
  it("gera um workbook xlsx válido com o cabeçalho esperado", () => {
    const buffer = buildTemplateWorkbook();
    const wb = XLSX.read(buffer, { type: "buffer" });
    const sheet = wb.Sheets[wb.SheetNames[0]];
    const rows = XLSX.utils.sheet_to_json(sheet, { header: 1 }) as unknown[][];
    expect(rows[0]).toEqual(HEADERS);
  });
});
