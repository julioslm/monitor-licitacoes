import { describe, expect, it } from "vitest";
import { hashDe, idDoHash } from "./link";

describe("link direto", () => {
  it("ida e volta com id do PNCP", () => {
    const id = "11222333000181-1-000045/2026";
    expect(idDoHash(hashDe(id))).toBe(id);
  });
  it("ignora hash sem op ou inválido", () => {
    expect(idDoHash("")).toBeNull();
    expect(idDoHash("#")).toBeNull();
    expect(idDoHash("#op=%E0%A4%A")).toBeNull();
  });
});
