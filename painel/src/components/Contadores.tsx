import type { Contadores as C } from "../lib/filtros";
import { moedaCompacta } from "../lib/formato";

export default function Contadores({ c }: { c: C }) {
  return (
    <div className="contadores">
      <div className="contador"><span className="rotulo">Abertas</span><span className="num">{c.abertas}</span></div>
      <div className="contador"><span className="rotulo">Fecham em 7 dias</span><span className="num urgente">{c.fechamEm7}</span></div>
      <div className="contador"><span className="rotulo">Com interesse</span><span className="num destaque">{c.interesse}</span></div>
      <div className="contador"><span className="rotulo">Valor estimado em aberto</span><span className="num">{moedaCompacta(c.valorAberto)}</span></div>
    </div>
  );
}
