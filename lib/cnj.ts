/**
 * Validação e formatação do número único de processo (CNJ),
 * conforme Resolução CNJ nº 65/2008 (dígito verificador módulo 97, base 10).
 *
 * Formato: NNNNNNN-DD.AAAA.J.TR.OOOO (20 dígitos)
 */

export interface CnjValidationResult {
  valid: boolean;
  digits: string; // 20 dígitos, apenas números
  formatted: string; // NNNNNNN-DD.AAAA.J.TR.OOOO
  error?: string;
}

export function onlyDigits(value: string): string {
  return (value ?? "").replace(/\D/g, "");
}

export function formatCnjNumber(digits: string): string {
  if (digits.length !== 20) return digits;
  return `${digits.slice(0, 7)}-${digits.slice(7, 9)}.${digits.slice(9, 13)}.${digits.slice(13, 14)}.${digits.slice(14, 16)}.${digits.slice(16, 20)}`;
}

/**
 * Calcula o dígito verificador (DD) esperado para os demais campos do número.
 * Fórmula oficial: DV = 98 - ((NNNNNNN + AAAA + J + TR + OOOO concatenados) * 100) mod 97
 */
export function computeCnjCheckDigit(digitsWithoutDv: string): string {
  if (digitsWithoutDv.length !== 18) {
    throw new Error("Esperado 18 dígitos (número sem o dígito verificador)");
  }
  const base = BigInt(digitsWithoutDv) * 100n;
  const remainder = base % 97n;
  const dv = 98n - remainder;
  return dv.toString().padStart(2, "0");
}

export function validateCnj(raw: string): CnjValidationResult {
  const digits = onlyDigits(raw);

  if (digits.length !== 20) {
    return {
      valid: false,
      digits,
      formatted: raw,
      error: `Número CNJ deve ter 20 dígitos (encontrados ${digits.length})`,
    };
  }

  const nnnnnnn = digits.slice(0, 7);
  const dd = digits.slice(7, 9);
  const aaaa = digits.slice(9, 13);
  const j = digits.slice(13, 14);
  const tr = digits.slice(14, 16);
  const oooo = digits.slice(16, 20);

  const withoutDv = nnnnnnn + aaaa + j + tr + oooo;
  const expectedDd = computeCnjCheckDigit(withoutDv);

  if (expectedDd !== dd) {
    return {
      valid: false,
      digits,
      formatted: formatCnjNumber(digits),
      error: `Dígito verificador inválido (esperado ${expectedDd}, encontrado ${dd})`,
    };
  }

  const year = Number(aaaa);
  const currentYear = new Date().getFullYear();
  if (year < 1998 || year > currentYear + 1) {
    return {
      valid: false,
      digits,
      formatted: formatCnjNumber(digits),
      error: `Ano do processo (${aaaa}) fora do intervalo plausível`,
    };
  }

  return {
    valid: true,
    digits,
    formatted: formatCnjNumber(digits),
  };
}
