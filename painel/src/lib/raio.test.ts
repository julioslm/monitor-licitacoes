import { describe, expect, it } from "vitest";
import { validarRaio } from "./raio";

describe("validarRaio", () => {
  it("aceita números dentro do limite e arredonda", () => {
    expect(validarRaio("250")).toEqual({ km: 250 });
    expect(validarRaio(" 180,6 ")).toEqual({ km: 181 });
  });
  it("recusa vazio, texto e fora do limite", () => {
    expect(validarRaio("")).toHaveProperty("erro");
    expect(validarRaio("abc")).toHaveProperty("erro");
    expect(validarRaio("5")).toHaveProperty("erro");
    expect(validarRaio("700")).toHaveProperty("erro");
  });
});
