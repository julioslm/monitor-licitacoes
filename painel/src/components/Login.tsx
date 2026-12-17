import { useState, type FormEvent } from "react";
import { configurado, supabase } from "../lib/supabase";

export default function Login() {
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [modoLink, setModoLink] = useState(false);
  const [enviado, setEnviado] = useState(false);
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function entrar(e: FormEvent) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    const { error } = await supabase.auth.signInWithPassword({ email: email.trim(), password: senha });
    setEnviando(false);
    if (error) setErro("E-mail ou senha incorretos.");
  }

  async function enviarLink(e: FormEvent) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    const { error } = await supabase.auth.signInWithOtp({
      email: email.trim(),
      options: { shouldCreateUser: false, emailRedirectTo: window.location.origin + import.meta.env.BASE_URL },
    });
    setEnviando(false);
    if (error) setErro("Não foi possível enviar o link. Tente novamente.");
    else setEnviado(true);
  }

  return (
    <main className="login">
      <h1>Monitor de Licitações</h1>
      {!configurado && (
        <p className="erro" role="alert">Painel sem configuração do Supabase (VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY).</p>
      )}
      {enviado ? (
        <p role="status" className="login-ok"><strong>Verifique seu e-mail.</strong> Enviamos um link de acesso para {email}.</p>
      ) : (
        <form onSubmit={modoLink ? enviarLink : entrar} className="login-form">
          <label>
            E-mail
            <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          {!modoLink && (
            <label>
              Senha
              <input type="password" required autoComplete="current-password" value={senha} onChange={(e) => setSenha(e.target.value)} />
            </label>
          )}
          <button type="submit" className="btn-primario" disabled={enviando}>
            {modoLink ? (enviando ? "Enviando…" : "Receber link de acesso") : (enviando ? "Entrando…" : "Entrar")}
          </button>
          {erro && <p className="erro" role="alert">{erro}</p>}
          <button type="button" className="link-discreto" onClick={() => { setModoLink(!modoLink); setErro(""); }}>
            {modoLink ? "Entrar com senha" : "Esqueci a senha / entrar por link no e-mail"}
          </button>
        </form>
      )}
    </main>
  );
}
