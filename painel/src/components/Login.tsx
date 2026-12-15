import { useState, type FormEvent } from "react";
import { configurado, supabase } from "../lib/supabase";

export default function Login() {
  const [email, setEmail] = useState("");
  const [enviado, setEnviado] = useState(false);
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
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
        <form onSubmit={enviar} className="login-form">
          <label>
            E-mail
            <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <button type="submit" className="btn-primario" disabled={enviando}>
            {enviando ? "Enviando…" : "Receber link de acesso"}
          </button>
          {erro && <p className="erro" role="alert">{erro}</p>}
        </form>
      )}
    </main>
  );
}
