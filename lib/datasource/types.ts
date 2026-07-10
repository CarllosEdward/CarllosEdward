/**
 * Camada de abstração da fonte de dados de movimentações processuais.
 * A implementação padrão consulta a API Pública do DataJud (CNJ); outras
 * fontes (scraping de tribunal, outra API) podem implementar a mesma
 * interface sem alterar a lógica de sincronização.
 */

export interface RawMovement {
  dataHora: Date;
  codigoTpu: string | null;
  descricao: string;
}

export interface ProcessSnapshot {
  classe?: string;
  assunto?: string;
  orgaoJulgador?: string;
  grau?: string;
  movimentos: RawMovement[];
}

export class DataSourceError extends Error {
  /** Corpo bruto da resposta da fonte externa, para diagnóstico no SyncLog. */
  rawResponse?: string;

  constructor(message: string, rawResponse?: string) {
    super(message);
    this.name = "DataSourceError";
    this.rawResponse = rawResponse;
  }
}

export interface ProcessDataSource {
  /**
   * Busca a situação atual de um processo (movimentações e metadados).
   * @param numeroCnjDigits número CNJ apenas com dígitos (20 caracteres)
   * @param tribunal sigla do tribunal (ex.: "TJSP")
   */
  fetchMovements(numeroCnjDigits: string, tribunal: string): Promise<ProcessSnapshot>;
}
