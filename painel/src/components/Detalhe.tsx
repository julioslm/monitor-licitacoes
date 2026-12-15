import { useEffect, useState } from "react";
import { cidadeDe, faixaDe, STATUS_DEFINIVEIS, type ItemAderencia, type Oportunidade, type Status } from "../lib/filtros";
import { dataHora, distancia, linkSeguro, moeda } from "../lib/formato";
import { seloAderencia } from "./CartaoOportunidade";

const ROTULO_STATUS_ITEM: Record<ItemAderencia["status"], string> = {
  atende: "Atende", parcial: "Parcial", nao_atende: "Não atende", verificar: "Verificar",
};

interface Props {
  o: Oportunidade | null;
  onStatus: (id: string, s: Status) => void;
  onAnotacoes: (id: string, texto: string) => Promise<boolean>;
  erro: string;
  salvandoStatus?: boolean;
}

export default function Detalhe({ o, onStatus, onAnotacoes, erro, salvandoStatus = false }: Props) {
  const [nota, setNota] = useState("");
  const [salvo, setSalvo] = useState(false);
  const [erroNota, setErroNota] = useState(false);
  const id = o?.id_controle;

  useEffect(() => {
    setNota(o?.anotacoes ?? "");
    setSalvo(false);
    setErroNota(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (!o) {
    return <aside className="detalhe"><p className="sub">Clique numa oportunidade para ver o resumo do edital.</p></aside>;
  }
  const r = o.resumo_ia;
  const dist = distancia(o);
  const exigencias = r?.exigencias ?? [];
  const link = linkSeguro(o.link_origem);
  const somenteLeitura = o.status === "Descartado auto" || o.status === "Encerrado";

  async function salvarNota() {
    if (!o || nota === o.anotacoes) return;
    const ok = await onAnotacoes(o.id_controle, nota);
    setSalvo(ok);
    setErroNota(!ok);
  }

  return (
    <aside className="detalhe" aria-label="Detalhe da oportunidade">
      <div className="bloco">
        <span className="eyebrow">Resumo do edital (IA)</span>
        <h2>{r?.objeto_resumido || o.objeto}</h2>
        <span className="sub">{o.orgao} · {cidadeDe(o)}{dist === "regional" ? " · regional" : dist ? ` · ${dist} de Divinópolis` : ""}</span>
      </div>
      <dl className="dl">
        <dt>Propostas até</dt><dd><strong>{dataHora(o.data_encerramento)}</strong></dd>
        <dt>Modalidade</dt><dd>{[o.modalidade, r?.plataforma].filter(Boolean).join(" · ") || "Não informado"}</dd>
        <dt>Valor estimado</dt><dd>{moeda(o.valor_estimado)}</dd>
        <dt>Vigência</dt><dd>{r?.vigencia || "Não informado"}</dd>
        <dt>Serviços pedidos</dt><dd>{r?.servicos?.length ? r.servicos.join("; ") : "Não informado"}</dd>
        <dt>Habilitação técnica</dt><dd>{r?.habilitacao_tecnica?.length ? r.habilitacao_tecnica.join(" · ") : "Não informado"}</dd>
        <dt>Por que é relevante</dt><dd>{r?.motivo || "Não informado"}</dd>
        {r?.fonte_texto === "objeto" && (<><dt>Fonte</dt><dd>Resumo feito só pelo objeto (edital sem texto legível).</dd></>)}
      </dl>

      <div className="acoes">
        {link ? (
          <>
            <a className="btn-primario" href={link} target="_blank" rel="noopener noreferrer">Ver edital (PDF)</a>
            <a className="btn-secundario" href={link} target="_blank" rel="noopener noreferrer">Abrir no PNCP</a>
          </>
        ) : (
          <span className="sub">link indisponível</span>
        )}
      </div>

      <section className="bloco" aria-labelledby="tit-ader">
        <h3 id="tit-ader">Aderência LabPlan (pré-classificação)</h3>
        <p className="sub">{seloAderencia(o)}{faixaDe(o) === "Sem dados" ? "" : " — estimativa automática, confirme no edital."}</p>
        {exigencias.length > 0 ? (
          <div className="tabela-wrap">
            <table className="tabela">
              <thead><tr><th scope="col">Exigência</th><th scope="col">Tipo</th><th scope="col">Status</th><th scope="col">Nota</th></tr></thead>
              <tbody>
                {exigencias.map((e, i) => (
                  <tr key={i}>
                    <td>{e.exigencia}</td>
                    <td>{e.tipo}</td>
                    <td><span className={`st-item st-${e.status}`}>{ROTULO_STATUS_ITEM[e.status] ?? e.status}</span></td>
                    <td>{e.nota}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="sub">Sem exigências avaliáveis.</p>
        )}
      </section>

      <div className="bloco">
        <span className="rotulo-forte" id="lbl-status">Status</span>
        {somenteLeitura && <p className="sub">Status automático: <strong>{o.status}</strong></p>}
        <div className="linha-pilulas" role="group" aria-labelledby="lbl-status">
          {STATUS_DEFINIVEIS.map((s) => (
            <button key={s} type="button" className="pilula" aria-pressed={o.status === s} disabled={salvandoStatus} onClick={() => o.status !== s && onStatus(o.id_controle, s)}>{s}</button>
          ))}
        </div>
        {erro && <p className="erro" role="alert">{erro}</p>}
      </div>

      <div className="bloco">
        <label className="rotulo-forte" htmlFor="anotacoes">Anotações</label>
        <textarea
          id="anotacoes" rows={3} value={nota}
          placeholder="Ex.: pedir visita técnica, ver atestado de 2025…"
          onChange={(e) => { setNota(e.target.value); setSalvo(false); }}
          onBlur={salvarNota}
        />
        <span className="salvo" role="status" aria-live="polite">{salvo ? "Salvo" : ""}</span>
        {erroNota && <p className="erro" role="alert">Não foi possível salvar (sem permissão?)</p>}
      </div>
    </aside>
  );
}
