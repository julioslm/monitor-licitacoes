import { describe, expect, it } from "vitest";
import { validarSenha } from "./senha";

describe("validarSenha", () => {
  it("exige tamanho mínimo e confirmação igual", () => {
    expect(validarSenha("curta", "curta")).toMatch(/8/);
    expect(validarSenha("senhaboa123", "senhaboa124")).toMatch(/iguais/);
    expect(validarSenha("senhaboa123", "senhaboa123")).toBe("");
  });
});
