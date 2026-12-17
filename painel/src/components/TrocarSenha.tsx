import { useState, type FormEvent } from "react";
import { supabase } from "../lib/supabase";
import { validarSenha } from "../lib/senha";

/** Define ou troca a senha de quem está logado. */
export default function TrocarSenha() {
  const [aberto, setAberto] = useState(false);
  const [s1, setS1] = useState("");
  const [s2, setS2] = useState("");
  const [msg, setMsg] = useState("");
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);

  async function salvar(e: FormEvent) {
    e.preventDefault();
    const problema = validarSenha(s1, s2);
    if (problema) { setErro(problema); return; }
    setSalvando(true);
    setErro("");
    const { error } = await supabase.auth.updateUser({ password: s1 });
    setSalvando(false);
    if (error) { setErro("Não foi possível salvar a senha. Tente outra senha."); return; }
    setS1(""); setS2(""); setAberto(false); setMsg("Senha salva ✅");
  }

  if (!aberto) {
    return (
      <>
        <button type="button" className="btn-secundario" onClick={() => { setAberto(true); setMsg(""); }}>🔑 Senha</button>
        {msg && <span className="rotulo" role="status">{msg}</span>}
      </>
    );
  }
  return (
    <form className="raio" onSubmit={salvar}>
      <input className="senha-input" type="password" placeholder="Nova senha" autoComplete="new-password"
        value={s1} onChange={(e) => setS1(e.target.value)} autoFocus />
      <input className="senha-input" type="password" placeholder="Repita a senha" autoComplete="new-password"
        value={s2} onChange={(e) => setS2(e.target.value)} />
      <button type="submit" className="btn-primario" disabled={salvando}>{salvando ? "Salvando…" : "Salvar"}</button>
      <button type="button" className="btn-secundario" onClick={() => { setAberto(false); setErro(""); }}>Cancelar</button>
      {erro && <span className="erro" role="alert">{erro}</span>}
    </form>
  );
}
