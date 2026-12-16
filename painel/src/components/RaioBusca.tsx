import { useEffect, useState } from "react";
import { supabase } from "../lib/supabase";
import { validarRaio } from "../lib/raio";

/** Raio de busca travado (🔒). Destravar → digitar → salvar. Vale a partir da próxima execução. */
export default function RaioBusca({ onRaio }: { onRaio: (km: number) => void }) {
  const [km, setKm] = useState<number | null>(null);
  const [editando, setEditando] = useState(false);
  const [texto, setTexto] = useState("");
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    supabase.from("configuracao").select("valor").eq("chave", "raio_km").maybeSingle()
      .then(({ data }) => {
        if (data) { setKm(Number(data.valor)); onRaio(Number(data.valor)); }
      });
  }, [onRaio]);

  if (km === null) return null; // tabela ainda não criada (003_raio.sql)

  async function salvar() {
    const v = validarRaio(texto);
    if ("erro" in v) { setErro(v.erro); return; }
    if (v.km === km) { setEditando(false); return; }
    if (!window.confirm(`Mudar o raio de busca de ${km} km para ${v.km} km?\nVale a partir da próxima checagem.`)) return;
    setSalvando(true);
    setErro("");
    const { data, error } = await supabase.rpc("definir_raio", { p_km: v.km });
    setSalvando(false);
    if (error) { setErro("Não foi possível salvar o raio. Tente novamente."); return; }
    const novo = Number(data);
    setKm(novo);
    onRaio(novo);
    setEditando(false);
  }

  if (!editando) {
    return (
      <span className="raio">
        <span className="rotulo-forte">📍 Raio: {km} km</span>
        <button type="button" className="btn-secundario" title="Destravar para alterar o raio de busca"
          onClick={() => { setTexto(String(km)); setErro(""); setEditando(true); }}>
          🔒 Alterar
        </button>
      </span>
    );
  }
  return (
    <span className="raio">
      <label className="rotulo-forte" htmlFor="raio-km">📍 Raio (km)</label>
      <input id="raio-km" className="raio-input" inputMode="numeric" value={texto} autoFocus
        onChange={(e) => setTexto(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter") salvar(); if (e.key === "Escape") setEditando(false); }} />
      <button type="button" className="btn-primario" onClick={salvar} disabled={salvando}>
        {salvando ? "Salvando…" : "Salvar"}
      </button>
      <button type="button" className="btn-secundario" onClick={() => setEditando(false)} disabled={salvando}>
        Cancelar
      </button>
      {erro && <span className="erro" role="alert">{erro}</span>}
    </span>
  );
}
