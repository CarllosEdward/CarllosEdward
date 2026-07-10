import { describe, it, expect } from "vitest";
import { mapDataJudResponse } from "../datasource/datajud";

describe("mapDataJudResponse", () => {
  it("mapeia uma resposta típica do DataJud para o snapshot normalizado", () => {
    const response = {
      hits: {
        hits: [
          {
            _source: {
              classe: { nome: "Procedimento Comum Cível" },
              assuntos: [{ nome: "Rescisão / Resolução" }, { nome: "Indenização" }],
              orgaoJulgador: { nome: "1ª Vara Cível de Belém" },
              grau: "G1",
              movimentos: [
                { codigo: 26, nome: "Distribuição por sorteio", dataHora: "2024-05-01T10:00:00.000Z" },
                { codigo: "193", nome: "Intimação expedida", dataHora: "2024-06-10T15:30:00.000Z" },
              ],
            },
          },
        ],
      },
    };

    const snapshot = mapDataJudResponse(response);

    expect(snapshot.classe).toBe("Procedimento Comum Cível");
    expect(snapshot.assunto).toBe("Rescisão / Resolução; Indenização");
    expect(snapshot.orgaoJulgador).toBe("1ª Vara Cível de Belém");
    expect(snapshot.grau).toBe("G1");
    expect(snapshot.movimentos).toHaveLength(2);
    expect(snapshot.movimentos[0]).toMatchObject({ codigoTpu: "26", descricao: "Distribuição por sorteio" });
    expect(snapshot.movimentos[0].dataHora).toBeInstanceOf(Date);
  });

  it("retorna lista vazia quando não há hits (processo não encontrado)", () => {
    const snapshot = mapDataJudResponse({ hits: { hits: [] } });
    expect(snapshot.movimentos).toEqual([]);
  });

  it("ignora movimentos sem data ou descrição, sem lançar exceção", () => {
    const response = {
      hits: {
        hits: [
          {
            _source: {
              movimentos: [
                { codigo: 1, nome: "Sem data" },
                { codigo: 2, dataHora: "2024-01-01T00:00:00Z" },
                { codigo: 3, nome: "Válido", dataHora: "2024-01-02T00:00:00Z" },
              ],
            },
          },
        ],
      },
    };
    const snapshot = mapDataJudResponse(response);
    expect(snapshot.movimentos).toHaveLength(1);
    expect(snapshot.movimentos[0].descricao).toBe("Válido");
  });
});
