import tpuConfig from "@/config/tpu-classification.json";

export type MovementCategory = keyof typeof tpuConfig.categories;

export interface CategoryInfo {
  label: string;
  color: string;
  description: string;
}

export function getCategoryInfo(category: string): CategoryInfo {
  const info = (tpuConfig.categories as Record<string, CategoryInfo>)[category];
  return info ?? (tpuConfig.categories as Record<string, CategoryInfo>)["outro"];
}

export function listCategories(): Record<string, CategoryInfo> {
  return tpuConfig.categories as Record<string, CategoryInfo>;
}

/**
 * Classifica um movimento em uma categoria, combinando o código TPU (quando
 * disponível e mapeado) com correspondência de palavras-chave na descrição.
 * O código TPU tem prioridade; palavras-chave servem de camada de reforço,
 * já que a tabela TPU tem milhares de códigos e nem todos estão mapeados.
 */
export function classifyMovement(codigoTpu: string | null | undefined, descricao: string): string {
  const codeMap = tpuConfig.codigoTpu as Record<string, string>;
  if (codigoTpu && codeMap[codigoTpu]) {
    return codeMap[codigoTpu];
  }

  const text = (descricao ?? "").toLowerCase();
  const keywordMap = tpuConfig.keywords as Record<string, string[]>;

  const priority = ["sentenca", "recurso", "decisao", "prazo", "tramite"];
  for (const category of priority) {
    const words = keywordMap[category] ?? [];
    if (words.some((w) => text.includes(w.toLowerCase()))) {
      return category;
    }
  }

  return "outro";
}

export function matchesAlertKeyword(descricao: string): string | null {
  const text = (descricao ?? "").toLowerCase();
  const keywords = tpuConfig.alertKeywords as string[];
  const match = keywords.find((k) => text.includes(k.toLowerCase()));
  return match ?? null;
}
