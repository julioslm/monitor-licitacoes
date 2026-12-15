import { describe, expect, it } from "vitest";
import { contadores, diasRestantes, filtrar, type Filtros, type Oportunidade } from "./filtros";

// 2026-12-15 12:00 BRT
const AGORA = new Date("2026-12-15T15:00:00Z");

function op(p: Partial<Oportunidade> & { id_controle: string }): Oportunidade {
  return {
    orgao: "Órgão", municipio_exibicao: "Itaúna", municipio_nome: "Itaúna", dist_km: 38, regional: false,
    categorias: ["agua"], objeto: "Análises de água", valor_estimado: 1000, modalidade: "Pregão",
    data_encerramento: "2026-12-30T13:00:00Z", link_origem: null, relevancia: 8, resumo_ia: null,
    aderencia_pct: null, aderencia_faixa: null, status: "Novo", anotacoes: "",
    ...p,
  };
}
const F: Filtros = { categoria: "todas", aderencia: "todas", soPrazoCurto: false, status: "ativos", busca: "" };

describe("diasRestantes (BRT)", () => {
  it("23:59 BRT de hoje = 0 dias mesmo sendo dia seguinte em UTC", () => {
    expect(diasRestantes("2026-12-16T02:59:00Z", AGORA)).toBe(0);
  });
  it("amanhã 00:30 BRT = 1 dia", () => {
    expect(diasRestantes("2026-12-16T03:30:00Z", AGORA)).toBe(1);
  });
  it("agora às 22:00 BRT (01:00 UTC do dia seguinte) ainda conta pelo dia BRT", () => {
    expect(diasRestantes("2026-12-22T15:00:00Z", new Date("2026-12-16T01:00:00Z"))).toBe(7);
  });
  it("nulo e passado", () => {
    expect(diasRestantes(null, AGORA)).toBeNull();
    expect(diasRestantes("2026-12-14T15:00:00Z", AGORA)).toBe(-1);
  });
});

describe("filtrar", () => {
  const ops = [
    op({ id_controle: "a", data_encerramento: "2026-12-30T13:00:00Z" }),
    op({ id_controle: "b", data_encerramento: "2026-12-18T13:00:00Z", categorias: ["licenciamento"] }),
    op({ id_controle: "c", data_encerramento: null }),
    op({ id_controle: "d", status: "Descartado" }),
    op({ id_controle: "e", status: "Descartado auto" }),
    op({ id_controle: "f", status: "Encerrado" }),
    op({ id_controle: "g", status: "Interesse", data_encerramento: "2026-12-22T13:00:00Z", categorias: ["ambiental"] }),
  ];
  const ids = (r: Oportunidade[]) => r.map((o) => o.id_controle);

  it("ativos exclui descartados e encerrados; ordena por encerramento, nulos por último", () => {
    expect(ids(filtrar(ops, F, AGORA))).toEqual(["b", "g", "a", "c"]);
  });
  it("ativos também esconde prazo já vencido (dias restantes < 0); hoje continua", () => {
    const com = [
      ...ops,
      op({ id_controle: "v", data_encerramento: "2026-12-10T13:00:00Z" }),
      op({ id_controle: "h", data_encerramento: "2026-12-15T13:00:00Z" }),
    ];
    expect(ids(filtrar(com, F, AGORA))).toEqual(["h", "b", "g", "a", "c"]);
    expect(ids(filtrar(com, { ...F, status: "todos" }, AGORA))).toContain("v");
  });
  it("status individual e todos", () => {
    expect(ids(filtrar(ops, { ...F, status: "Descartado auto" }, AGORA))).toEqual(["e"]);
    expect(ids(filtrar(ops, { ...F, status: "todos" }, AGORA)).length).toBe(7);
  });
  it("categoria", () => {
    expect(ids(filtrar(ops, { ...F, categoria: "licenciamento" }, AGORA))).toEqual(["b"]);
  });
  it("prazo curto ≤ 7 dias, exclui sem prazo e vencidos", () => {
    const com = [...ops, op({ id_controle: "v", data_encerramento: "2026-12-10T13:00:00Z" })];
    expect(ids(filtrar(com, { ...F, soPrazoCurto: true }, AGORA))).toEqual(["b", "g"]);
  });
  it("aderência por faixa, null = Sem dados", () => {
    const l = [
      op({ id_controle: "x", aderencia_faixa: "Alta", aderencia_pct: 85 }),
      op({ id_controle: "y", aderencia_faixa: "Sem dados" }),
      op({ id_controle: "z", aderencia_faixa: null }),
    ];
    expect(ids(filtrar(l, { ...F, aderencia: "Alta" }, AGORA))).toEqual(["x"]);
    expect(ids(filtrar(l, { ...F, aderencia: "Sem dados" }, AGORA)).sort()).toEqual(["y", "z"]);
  });
  it("busca sem acento e sem caixa em objeto, órgão e município", () => {
    const l = [
      op({ id_controle: "x", objeto: "Análise de EFLUENTES" }),
      op({ id_controle: "y", orgao: "SAAE Divinópolis", objeto: "outro" }),
      op({ id_controle: "z", municipio_exibicao: "São Tiago", municipio_nome: "São Tiago", objeto: "outro" }),
    ];
    expect(ids(filtrar(l, { ...F, busca: "analise efluentes" }, AGORA))).toEqual(["x"]);
    expect(ids(filtrar(l, { ...F, busca: "DIVINOPOLIS" }, AGORA))).toEqual(["y"]);
    expect(ids(filtrar(l, { ...F, busca: "sao tiago" }, AGORA))).toEqual(["z"]);
  });
  it("cidade", () => {
    const l = [op({ id_controle: "x" }), op({ id_controle: "y", municipio_exibicao: "Formiga", municipio_nome: "Formiga" })];
    expect(ids(filtrar(l, { ...F, cidade: "Formiga" }, AGORA))).toEqual(["y"]);
  });
});

describe("contadores", () => {
  it("abertas, fecham em 7 dias, interesse, valor", () => {
    const l = [
      op({ id_controle: "a", valor_estimado: 100, data_encerramento: "2026-12-18T13:00:00Z" }),
      op({ id_controle: "b", valor_estimado: 200, status: "Interesse", data_encerramento: "2027-01-20T13:00:00Z" }),
      op({ id_controle: "c", valor_estimado: null, data_encerramento: null }),
      op({ id_controle: "d", valor_estimado: 999, status: "Descartado" }),
      op({ id_controle: "e", valor_estimado: 999, status: "Encerrado" }),
      op({ id_controle: "f", valor_estimado: 999, data_encerramento: "2026-12-01T13:00:00Z" }),
    ];
    expect(contadores(l, AGORA)).toEqual({ abertas: 3, fechamEm7: 1, interesse: 1, valorAberto: 300 });
  });
});
