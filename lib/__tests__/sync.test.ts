import { describe, it, expect } from "vitest";
import { diffMovements } from "../sync";
import type { RawMovement } from "../datasource/types";

function mv(dataHora: string, descricao: string, codigoTpu: string | null = null): RawMovement {
  return { dataHora: new Date(dataHora), descricao, codigoTpu };
}

describe("diffMovements", () => {
  it("na primeira sincronização, todos os movimentos buscados são novos", () => {
    const fetched = [mv("2024-01-01T10:00:00Z", "Distribuição"), mv("2024-01-05T10:00:00Z", "Juntada de petição")];
    const result = diffMovements([], fetched);
    expect(result).toHaveLength(2);
  });

  it("na segunda sincronização sem mudanças, nenhum movimento é marcado como novo", () => {
    const existing = [
      { dataHora: new Date("2024-01-01T10:00:00Z"), descricao: "Distribuição" },
      { dataHora: new Date("2024-01-05T10:00:00Z"), descricao: "Juntada de petição" },
    ];
    const fetched = [mv("2024-01-01T10:00:00Z", "Distribuição"), mv("2024-01-05T10:00:00Z", "Juntada de petição")];

    const result = diffMovements(existing, fetched);
    expect(result).toHaveLength(0);
  });

  it("detecta apenas o movimento realmente novo quando parte já existe", () => {
    const existing = [{ dataHora: new Date("2024-01-01T10:00:00Z"), descricao: "Distribuição" }];
    const fetched = [
      mv("2024-01-01T10:00:00Z", "Distribuição"),
      mv("2024-02-10T14:30:00Z", "Sentença publicada"),
    ];

    const result = diffMovements(existing, fetched);
    expect(result).toHaveLength(1);
    expect(result[0].descricao).toBe("Sentença publicada");
  });

  it("trata movimentos com mesma descrição em datas diferentes como distintos", () => {
    const existing = [{ dataHora: new Date("2024-01-01T10:00:00Z"), descricao: "Juntada de petição" }];
    const fetched = [mv("2024-03-01T10:00:00Z", "Juntada de petição")];

    const result = diffMovements(existing, fetched);
    expect(result).toHaveLength(1);
  });
});
