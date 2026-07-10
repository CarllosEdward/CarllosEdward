import { describe, it, expect } from "vitest";
import { validateCnj, formatCnjNumber, onlyDigits } from "../cnj";

describe("validateCnj", () => {
  it("aceita um número real e válido (TJSP)", () => {
    const result = validateCnj("1048291-26.2024.8.26.0114");
    expect(result.valid).toBe(true);
    expect(result.digits).toBe("10482912620248260114");
    expect(result.formatted).toBe("1048291-26.2024.8.26.0114");
  });

  it("aceita o mesmo número sem pontuação", () => {
    const result = validateCnj("10482912620248260114");
    expect(result.valid).toBe(true);
  });

  it("rejeita número com dígito verificador incorreto", () => {
    const result = validateCnj("1048291-27.2024.8.26.0114");
    expect(result.valid).toBe(false);
    expect(result.error).toMatch(/dígito verificador/i);
  });

  it("rejeita número com quantidade errada de dígitos", () => {
    const result = validateCnj("123456");
    expect(result.valid).toBe(false);
    expect(result.error).toMatch(/20 dígitos/i);
  });

  it("rejeita ano implausível", () => {
    const result = validateCnj("0000001-05.1500.8.26.0100");
    expect(result.valid).toBe(false);
  });

  it("rejeita string vazia", () => {
    const result = validateCnj("");
    expect(result.valid).toBe(false);
  });
});

describe("formatCnjNumber", () => {
  it("formata 20 dígitos no padrão CNJ", () => {
    expect(formatCnjNumber("10482912620248260114")).toBe("1048291-26.2024.8.26.0114");
  });
});

describe("onlyDigits", () => {
  it("remove pontuação e espaços", () => {
    expect(onlyDigits(" 1048291-26.2024.8.26.0114 ")).toBe("10482912620248260114");
  });
});
