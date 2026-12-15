import { describe, expect, it } from "vitest";
import { carregarPaginado, gravou, TAMANHO_PAGINA } from "./dados";

function fonte(total: number) {
  const chamadas: [number, number][] = [];
  const linhas = Array.from({ length: total }, (_, i) => ({ id: i }));
  const pagina = async (ini: number, fim: number) => {
    chamadas.push([ini, fim]);
    return { data: linhas.slice(ini, Math.min(fim, ini + 999) + 1), error: null };
  };
  return { chamadas, pagina };
}

describe("carregarPaginado", () => {
  it("lê páginas de 1000 até uma página curta", async () => {
    const f = fonte(2003);
    const r = await carregarPaginado(f.pagina);
    expect(TAMANHO_PAGINA).toBe(1000);
    expect(r.error).toBeNull();
    expect(r.data).toHaveLength(2003);
    expect(f.chamadas).toEqual([[0, 999], [1000, 1999], [2000, 2999]]);
  });
  it("página exata pede mais uma (vazia) e para", async () => {
    const f = fonte(1000);
    const r = await carregarPaginado(f.pagina);
    expect(r.data).toHaveLength(1000);
    expect(f.chamadas).toEqual([[0, 999], [1000, 1999]]);
  });
  it("erro em qualquer página interrompe e devolve o erro", async () => {
    let n = 0;
    const r = await carregarPaginado(async () => {
      n += 1;
      return n === 1
        ? { data: Array.from({ length: 1000 }, () => ({})), error: null }
        : { data: null, error: { message: "boom" } };
    });
    expect(r.error).toEqual({ message: "boom" });
    expect(n).toBe(2);
  });
});

describe("gravou", () => {
  it("ok só sem erro e com ao menos uma linha devolvida", () => {
    expect(gravou({ data: [{ id_controle: "1" }], error: null })).toBe(true);
    expect(gravou({ data: [], error: null })).toBe(false); // RLS bloqueou: 0 linhas
    expect(gravou({ data: null, error: null })).toBe(false);
    expect(gravou({ data: [{}], error: { message: "x" } })).toBe(false);
  });
});
