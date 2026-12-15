import { useCallback, useEffect, useMemo, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import { supabase } from "./lib/supabase";
import { cidadeDe, contadores, filtrar, type Filtros as F, type Oportunidade, type Status } from "./lib/filtros";
import { dataHora } from "./lib/formato";
import Login from "./components/Login";
import Contadores from "./components/Contadores";
import Filtros from "./components/Filtros";
import CartaoOportunidade from "./components/CartaoOportunidade";
import Detalhe from "./components/Detalhe";

const COLUNAS =
  "id_controle,orgao,municipio_exibicao,municipio_nome,dist_km,regional,categorias,objeto,valor_estimado,modalidade," +
  "data_encerramento,link_origem,relevancia,resumo_ia,aderencia_pct,aderencia_faixa,status,anotacoes";

const FILTRO_INICIAL: F = { categoria: "todas", aderencia: "todas", soPrazoCurto: false, status: "ativos", busca: "" };

function Painel({ onSair }: { onSair: () => void }) {
  const [ops, setOps] = useState<Oportunidade[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erroCarga, setErroCarga] = useState("");
  const [ultima, setUltima] = useState<string | null>(null);
  const [f, setF] = useState<F>(FILTRO_INICIAL);
  const [selId, setSelId] = useState<string | null>(null);
  const [erroStatus, setErroStatus] = useState("");
  const [agora] = useState(() => new Date());

  useEffect(() => {
    (async () => {
      const { data, error } = await supabase.from("oportunidades").select(COLUNAS);
      if (error) setErroCarga("Não foi possível carregar as oportunidades.");
      else setOps((data ?? []) as unknown as Oportunidade[]);
      setCarregando(false);
      const ex = await supabase.from("execucoes").select("inicio").order("inicio", { ascending: false }).limit(1);
      setUltima(ex.data?.[0]?.inicio ?? null);
    })();
  }, []);

  const lista = useMemo(() => filtrar(ops, f, agora), [ops, f, agora]);
  const cont = useMemo(() => contadores(ops, agora), [ops, agora]);
  const cidades = useMemo(() => [...new Set(ops.map(cidadeDe).filter(Boolean))].sort((a, b) => a.localeCompare(b, "pt-BR")), [ops]);
  const sel = ops.find((o) => o.id_controle === selId) ?? null;

  const mudarStatus = useCallback(async (id: string, novo: Status) => {
    setErroStatus("");
    const anterior = ops.find((o) => o.id_controle === id)?.status;
    if (!anterior) return;
    setOps((l) => l.map((o) => (o.id_controle === id ? { ...o, status: novo } : o)));
    const { error } = await supabase.from("oportunidades").update({ status: novo }).eq("id_controle", id);
    if (error) {
      setOps((l) => l.map((o) => (o.id_controle === id ? { ...o, status: anterior } : o)));
      setErroStatus("Não foi possível salvar o status. Tente novamente.");
    }
  }, [ops]);

  const salvarAnotacoes = useCallback(async (id: string, texto: string) => {
    const { error } = await supabase.from("oportunidades").update({ anotacoes: texto }).eq("id_controle", id);
    if (error) return false;
    setOps((l) => l.map((o) => (o.id_controle === id ? { ...o, anotacoes: texto } : o)));
    return true;
  }, []);

  return (
    <div className="pagina">
      <header className="topo">
        <div>
          <h1>Monitor de Licitações</h1>
          <p className="sub">Análise de água · Licenciamento · Meio ambiente — Divinópolis + 200 km (MG)</p>
        </div>
        <div className="topo-dir">
          {ultima && <span className="sub">Última execução: {dataHora(ultima)}</span>}
          <button type="button" className="btn-secundario" onClick={onSair}>Sair</button>
        </div>
      </header>

      <Contadores c={cont} />
      <Filtros f={f} onChange={setF} cidades={cidades} />

      <div className="conteudo">
        <section className="lista" aria-label="Oportunidades" aria-busy={carregando}>
          {carregando && <div className="vazio">Carregando…</div>}
          {erroCarga && <div className="vazio erro" role="alert">{erroCarga}</div>}
          {!carregando && !erroCarga && lista.length === 0 && <div className="vazio">Nenhuma oportunidade</div>}
          {lista.map((o) => (
            <CartaoOportunidade key={o.id_controle} o={o} agora={agora} selecionado={o.id_controle === selId} onSelecionar={() => { setSelId(o.id_controle); setErroStatus(""); }} />
          ))}
        </section>
        <Detalhe o={sel} onStatus={mudarStatus} onAnotacoes={salvarAnotacoes} erro={erroStatus} />
      </div>
    </div>
  );
}

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [pronto, setPronto] = useState(false);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => { setSession(data.session); setPronto(true); });
    const { data } = supabase.auth.onAuthStateChange((_e, s) => setSession(s));
    return () => data.subscription.unsubscribe();
  }, []);

  if (!pronto) return <div className="vazio">Carregando…</div>;
  if (!session) return <Login />;
  return <Painel onSair={() => supabase.auth.signOut()} />;
}
