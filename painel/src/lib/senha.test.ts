import { describe, expect, it } from "vitest";
import { validarSenha } from "./senha";

describe("validarSenha", () => {
  it("exige tamanho mínimo e confirmação igual", () => {
    expect(validarSenha("curta", "curta")).toMatch(/8/);
    expect(validarSenha("senhaboa123", "senhaboa124")).toMatch(/iguais/);
    expect(validarSenha("senhaboa123", "senhaboa123")).toBe("");
  });
});

import { emailValido } from "./senha";

describe("emailValido", () => {
  it("aceita e-mail comum e recusa lixo", () => {
    expect(emailValido("thaysse@planearmeioambiente.com.br")).toBe(true);
    expect(emailValido("sem-arroba")).toBe(false);
    expect(emailValido("a@b")).toBe(false);
  });
});
