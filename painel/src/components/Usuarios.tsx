import { useCallback, useEffect, useState, type FormEvent } from "react";
import { supabase } from "../lib/supabase";
import { emailValido } from "../lib/senha";

type Dono = { email: string; tem_conta: boolean };

/** Lista quem tem acesso e permite autorizar/remover e-mails. */
export default function Usuarios({ meuEmail, onFechar }: { meuEmail: string; onFechar: () => void }) {
  const [lista, setLista] = useState<Dono[] | null>(null);
  const [novo, setNovo] = useState("");
  const [erro, setErro] = useState("");
  const [msg, setMsg] = useState("");
  const [ocupado, setOcupado] = useState(false);

  const carregar = useCallback(async () => {
    const { data, error } = await supabase.rpc("listar_donos");
    if (error) setErro("Não foi possível carregar os usuários (rodou o 004_usuarios.sql?).");
    else setLista(data as Dono[]);
  }, []);
  useEffect(() => { carregar(); }, [carregar]);

  async function adicionar(e: FormEvent) {
    e.preventDefault();
    const email = novo.trim().toLowerCase();
    if (!emailValido(email)) { setErro("Digite um e-mail válido."); return; }
    setOcupado(true); setErro(""); setMsg("");
    const { error } = await supabase.rpc("adicionar_dono", { p_email: email });
    setOcupado(false);
    if (error) { setErro("Não foi possível autorizar esse e-mail."); return; }
    setNovo("");
    setMsg(`${email} autorizado. Peça para abrir o painel e clicar em "Primeiro acesso".`);
    carregar();
  }

  async function remover(email: string) {
    if (!window.confirm(`Remover o acesso de ${email}?`)) return;
    setOcupado(true); setErro(""); setMsg("");
    const { error } = await supabase.rpc("remover_dono", { p_email: email });
    setOcupado(false);
    if (error) { setErro("Não foi possível remover."); return; }
    carregar();
  }

  return (
    <section className="usuarios" aria-label="Usuários">
      <div className="usuarios-topo">
        <h2>👥 Usuários com acesso</h2>
        <button type="button" className="btn-secundario" onClick={onFechar}>Fechar</button>
      </div>
      {lista === null && !erro && <p className="rotulo">Carregando…</p>}
      {lista && (
        <ul className="usuarios-lista">
          {lista.map((d) => (
            <li key={d.email}>
              <span>{d.email}</span>
              <span className="rotulo">{d.tem_conta ? "✅ já entrou" : "⏳ falta o primeiro acesso"}</span>
              {d.email.toLowerCase() !== meuEmail.toLowerCase() && (
                <button type="button" className="btn-secundario" disabled={ocupado} onClick={() => remover(d.email)}>Remover</button>
              )}
            </li>
          ))}
        </ul>
      )}
      <form className="raio" onSubmit={adicionar}>
        <input type="email" className="usuarios-input" placeholder="novo@planearmeioambiente.com.br"
          value={novo} onChange={(e) => setNovo(e.target.value)} />
        <button type="submit" className="btn-primario" disabled={ocupado}>Autorizar</button>
      </form>
      {msg && <p className="login-ok" role="status">{msg}</p>}
      {erro && <p className="erro" role="alert">{erro}</p>}
    </section>
  );
}
