import type { Categoria, Faixa, Filtros as F, Status } from "../lib/filtros";
import { STATUS_DEFINIVEIS } from "../lib/filtros";

const CATS: ["todas" | Categoria, string][] = [
  ["todas", "Todas"], ["agua", "Água"], ["licenciamento", "Licenciamento"], ["ambiental", "Meio ambiente"],
];
const FAIXAS: ("todas" | Faixa)[] = ["todas", "Alta", "Média", "Baixa", "Sem dados"];
const STATUS_FILTRO: [F["status"], string][] = [
  ["ativos", "Ativos"],
  ...STATUS_DEFINIVEIS.map((s): [Status, string] => [s, s]),
  ["Descartado auto", "Descartado auto"],
  ["Encerrado", "Encerrado"],
  ["todos", "Todos"],
];

interface Props {
  f: F;
  onChange: (f: F) => void;
  cidades: string[];
}

export default function Filtros({ f, onChange, cidades }: Props) {
  const set = (p: Partial<F>) => onChange({ ...f, ...p });
  return (
    <section className="filtros" aria-label="Filtros">
      <div className="linha-filtro" role="group" aria-label="Categoria">
        <span className="rotulo">Categoria:</span>
        {CATS.map(([k, l]) => (
          <button key={k} type="button" className="pilula" aria-pressed={f.categoria === k} onClick={() => set({ categoria: k })}>{l}</button>
        ))}
        <button type="button" className="pilula" aria-pressed={f.soPrazoCurto} onClick={() => set({ soPrazoCurto: !f.soPrazoCurto })}>
          Só prazo curto (≤ 7 dias)
        </button>
      </div>
      <div className="linha-filtro" role="group" aria-label="Aderência LabPlan">
        <span className="rotulo">Aderência LabPlan:</span>
        {FAIXAS.map((k) => (
          <button key={k} type="button" className="pilula" aria-pressed={f.aderencia === k} onClick={() => set({ aderencia: k })}>
            {k === "todas" ? "Todas" : k}
          </button>
        ))}
      </div>
      <div className="linha-filtro">
        <label className="campo-inline">
          <span className="rotulo">Status:</span>
          <select value={f.status} onChange={(e) => set({ status: e.target.value as F["status"] })}>
            {STATUS_FILTRO.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
        </label>
        <label className="campo-inline">
          <span className="rotulo">Cidade:</span>
          <select value={f.cidade ?? ""} onChange={(e) => set({ cidade: e.target.value || undefined })}>
            <option value="">Todas</option>
            {cidades.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <label className="campo-inline busca">
          <span className="rotulo">Buscar:</span>
          <input type="search" value={f.busca} placeholder="objeto, órgão ou município" onChange={(e) => set({ busca: e.target.value })} />
        </label>
      </div>
    </section>
  );
}
