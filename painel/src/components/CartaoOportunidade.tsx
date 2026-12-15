import { cidadeDe, diasRestantes, faixaDe, type Oportunidade } from "../lib/filtros";
import { diaMes, distancia, moeda, NOME_CATEGORIA } from "../lib/formato";

export function seloAderencia(o: Oportunidade): string {
  const faixa = faixaDe(o);
  if (faixa === "Sem dados" || o.aderencia_pct == null) return "Aderência LabPlan: Sem dados";
  return `Aderência LabPlan: ${faixa} ${o.aderencia_pct}%`;
}

export function rotuloPrazo(o: Oportunidade, agora: Date): { texto: string; urgente: boolean } {
  const d = diasRestantes(o.data_encerramento, agora);
  if (d === null || !o.data_encerramento) return { texto: "Prazo não informado", urgente: false };
  if (d < 0) return { texto: `Encerrou em ${diaMes(o.data_encerramento)}`, urgente: false };
  const quando = d === 0 ? "Fecha hoje" : d === 1 ? "Fecha amanhã" : d <= 7 ? `Fecha em ${d} dias` : `Faltam ${d} dias`;
  return { texto: `${quando} · ${diaMes(o.data_encerramento)}`, urgente: d <= 7 };
}

interface Props {
  o: Oportunidade;
  agora: Date;
  selecionado: boolean;
  onSelecionar: () => void;
}

export default function CartaoOportunidade({ o, agora, selecionado, onSelecionar }: Props) {
  const prazo = rotuloPrazo(o, agora);
  const faixa = faixaDe(o);
  const dist = distancia(o);
  const exige = o.resumo_ia?.habilitacao_tecnica?.join(" · ");
  return (
    <button type="button" className={`cartao${selecionado ? " selecionado" : ""}`} aria-pressed={selecionado} onClick={onSelecionar}>
      <div className="cartao-topo">
        <div className="cartao-id">
          {o.categorias.map((c) => <span key={c} className={`chip chip-${c}`}>{NOME_CATEGORIA[c] ?? c}</span>)}
          <span className="orgao">{o.orgao ?? "Órgão não informado"}</span>
          <span className="sub">· {cidadeDe(o)}{dist ? ` · ${dist}` : ""}</span>
        </div>
        <span className={`prazo${prazo.urgente ? " urgente" : ""}`}>{prazo.texto}</span>
      </div>
      <div className="cartao-objeto">{o.objeto}</div>
      <div className="cartao-meta">
        <span>Valor est. <strong>{moeda(o.valor_estimado)}</strong></span>
        {o.modalidade && <span>{o.modalidade}</span>}
        {exige && <span>Exige: {exige}</span>}
        {o.relevancia != null && <span>Relevância <strong>{o.relevancia}/10</strong></span>}
      </div>
      <div className="cartao-rodape">
        <span className="selo-status">{o.status}</span>
        <span className={`selo-ader ader-${faixa === "Média" ? "media" : faixa === "Sem dados" ? "sem" : faixa.toLowerCase()}`}>{seloAderencia(o)}</span>
      </div>
    </button>
  );
}
