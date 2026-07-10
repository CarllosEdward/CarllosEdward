import { ProcessDataSource, ProcessSnapshot, DataSourceError, RawMovement } from "./types";
import { RateLimiter } from "../rate-limiter";
import tribunaisConfig from "@/config/tribunais.json";

const DATAJUD_BASE_URL = "https://api-publica.datajud.cnj.jus.br";
const MAX_REQUESTS_PER_SECOND = 2;
const MAX_RETRIES = 3;
const RETRY_BASE_DELAY_MS = 500;

// Fila compartilhada entre todas as instâncias para respeitar o rate limit global da API.
const sharedRateLimiter = new RateLimiter(MAX_REQUESTS_PER_SECOND);

interface DataJudMovimento {
  codigo?: number | string;
  nome?: string;
  dataHora?: string;
}

interface DataJudSource {
  classe?: { nome?: string };
  assuntos?: Array<{ nome?: string }>;
  orgaoJulgador?: { nome?: string };
  grau?: string;
  movimentos?: DataJudMovimento[];
}

interface DataJudSearchResponse {
  hits?: {
    hits?: Array<{ _source?: DataJudSource }>;
  };
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function resolveTribunalAlias(tribunal: string): string {
  const map = tribunaisConfig as Record<string, string>;
  const alias = map[tribunal.toUpperCase().trim()];
  if (!alias) {
    throw new DataSourceError(
      `Tribunal "${tribunal}" não está mapeado para um endpoint DataJud. Atualize config/tribunais.json.`
    );
  }
  return alias;
}

export class DataJudDataSource implements ProcessDataSource {
  private readonly apiKey: string;
  private readonly rateLimiter: RateLimiter;

  constructor(apiKey?: string, rateLimiter: RateLimiter = sharedRateLimiter) {
    const key = apiKey ?? process.env.DATAJUD_API_KEY;
    if (!key) {
      throw new Error("DATAJUD_API_KEY não configurada. Defina no arquivo .env (veja .env.example).");
    }
    this.apiKey = key;
    this.rateLimiter = rateLimiter;
  }

  async fetchMovements(numeroCnjDigits: string, tribunal: string): Promise<ProcessSnapshot> {
    const alias = resolveTribunalAlias(tribunal);
    const url = `${DATAJUD_BASE_URL}/${alias}/_search`;

    const body = JSON.stringify({
      query: { match: { numeroProcesso: numeroCnjDigits } },
    });

    const json = await this.rateLimiter.schedule(() => this.requestWithRetry(url, body));

    return mapDataJudResponse(json);
  }

  private async requestWithRetry(url: string, body: string): Promise<DataJudSearchResponse> {
    let lastError: unknown;

    for (let attempt = 1; attempt <= MAX_RETRIES; attempt++) {
      try {
        const response = await fetch(url, {
          method: "POST",
          headers: {
            Authorization: `APIKey ${this.apiKey}`,
            "Content-Type": "application/json",
          },
          body,
        });

        const rawText = await response.text();

        if (!response.ok) {
          if (response.status >= 500 && attempt < MAX_RETRIES) {
            await sleep(RETRY_BASE_DELAY_MS * 2 ** (attempt - 1));
            continue;
          }
          throw new DataSourceError(
            `DataJud retornou status ${response.status} ${response.statusText}`,
            rawText
          );
        }

        try {
          return JSON.parse(rawText) as DataJudSearchResponse;
        } catch {
          throw new DataSourceError("Resposta do DataJud não é um JSON válido (contrato pode ter mudado)", rawText);
        }
      } catch (err) {
        lastError = err;
        if (err instanceof DataSourceError) throw err;
        if (attempt < MAX_RETRIES) {
          await sleep(RETRY_BASE_DELAY_MS * 2 ** (attempt - 1));
          continue;
        }
      }
    }

    throw new DataSourceError(
      `Falha ao consultar DataJud após ${MAX_RETRIES} tentativas: ${(lastError as Error)?.message ?? "erro desconhecido"}`
    );
  }
}

export function mapDataJudResponse(json: DataJudSearchResponse): ProcessSnapshot {
  const hit = json.hits?.hits?.[0]?._source;

  if (!hit) {
    return { movimentos: [] };
  }

  const movimentos: RawMovement[] = (hit.movimentos ?? [])
    .filter((m) => m.dataHora && m.nome)
    .map((m) => ({
      dataHora: new Date(m.dataHora as string),
      codigoTpu: m.codigo !== undefined ? String(m.codigo) : null,
      descricao: m.nome as string,
    }))
    .filter((m) => !Number.isNaN(m.dataHora.getTime()));

  return {
    classe: hit.classe?.nome,
    assunto: hit.assuntos?.map((a) => a.nome).filter(Boolean).join("; "),
    orgaoJulgador: hit.orgaoJulgador?.nome,
    grau: hit.grau,
    movimentos,
  };
}
