import { useState, type FormEvent } from "react";
import { configurado, supabase } from "../lib/supabase";
import { validarSenha } from "../lib/senha";

type Modo = "senha" | "primeiro" | "link";

/** Traduz o erro do Supabase para dizer a causa real (senha, conta não confirmada, login desligado...). */
export function motivoLogin(msg: string): string {
  if (/invalid login credentials/i.test(msg)) return "E-mail ou senha incorretos.";
  if (/email not confirmed/i.test(msg)) return "Conta ainda não confirmada. Peça para confirmar o e-mail no Supabase.";
  if (/logins are disabled|provider is not enabled|signups not allowed/i.test(msg))
    return "Entrada por e-mail e senha está desligada no Supabase (Authentication → Sign In / Providers → Email).";
  if (/rate limit|too many/i.test(msg)) return "Muitas tentativas. Espere alguns minutos e tente de novo.";
  return `Não foi possível entrar (${msg}).`;
}

export default function Login() {
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [senha2, setSenha2] = useState("");
  const [modo, setModo] = useState<Modo>("senha");
  const modoLink = modo === "link";
  const [enviado, setEnviado] = useState(false);
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function entrar(e: FormEvent) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    const { error } = await supabase.auth.signInWithPassword({ email: email.trim(), password: senha });
    setEnviando(false);
    if (error) setErro(motivoLogin(error.message));
  }

  async function criarAcesso(e: FormEvent) {
    e.preventDefault();
    const problema = validarSenha(senha, senha2);
    if (problema) { setErro(problema); return; }
    setErro("");
    setEnviando(true);
    const { data, error } = await supabase.auth.signUp({ email: email.trim().toLowerCase(), password: senha });
    setEnviando(false);
    if (error) {
      setErro(/already|registered/i.test(error.message)
        ? "Este e-mail já tem senha. Use \"Entrar\"."
        : "Este e-mail não está autorizado. Peça para quem já usa o painel autorizar em 👥 Usuários.");
      return;
    }
    if (!data.session) setEnviado(true); // projeto exige confirmação por e-mail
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
        <form onSubmit={modo === "link" ? enviarLink : modo === "primeiro" ? criarAcesso : entrar} className="login-form">
          {modo === "primeiro" && <p className="rotulo">Primeiro acesso: use o e-mail autorizado e crie sua senha.</p>}
          <label>
            E-mail
            <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          {!modoLink && (
            <label>
              {modo === "primeiro" ? "Crie uma senha" : "Senha"}
              <input type="password" required autoComplete={modo === "primeiro" ? "new-password" : "current-password"}
                value={senha} onChange={(e) => setSenha(e.target.value)} />
            </label>
          )}
          {modo === "primeiro" && (
            <label>
              Repita a senha
              <input type="password" required autoComplete="new-password" value={senha2} onChange={(e) => setSenha2(e.target.value)} />
            </label>
          )}
          <button type="submit" className="btn-primario" disabled={enviando}>
            {modo === "link" ? (enviando ? "Enviando…" : "Receber link de acesso")
              : modo === "primeiro" ? (enviando ? "Criando…" : "Criar acesso")
              : (enviando ? "Entrando…" : "Entrar")}
          </button>
          {erro && <p className="erro" role="alert">{erro}</p>}
          {modo !== "senha" && (
            <button type="button" className="link-discreto" onClick={() => { setModo("senha"); setErro(""); }}>Entrar com senha</button>
          )}
          {modo !== "primeiro" && (
            <button type="button" className="link-discreto" onClick={() => { setModo("primeiro"); setErro(""); }}>Primeiro acesso? Criar minha senha</button>
          )}
          {modo !== "link" && (
            <button type="button" className="link-discreto" onClick={() => { setModo("link"); setErro(""); }}>Esqueci a senha / entrar por link no e-mail</button>
          )}
        </form>
      )}
    </main>
  );
}
