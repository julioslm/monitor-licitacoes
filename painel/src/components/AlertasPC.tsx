import { useEffect, useState } from "react";
import { ativarPush, desativarPush, estadoPush, type EstadoPush } from "../lib/push";

const DICA_BLOQUEADO =
  "As notificações estão bloqueadas neste navegador. Clique no cadeado ao lado do endereço e permita notificações.";

export default function AlertasPC() {
  const [estado, setEstado] = useState<EstadoPush>("carregando");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");

  useEffect(() => {
    estadoPush().then(setEstado).catch(() => setEstado("sem-suporte"));
  }, []);

  if (estado === "carregando" || estado === "sem-suporte") return null;

  async function alternar() {
    setOcupado(true);
    setErro("");
    try {
      setEstado(estado === "ativo" ? await desativarPush() : await ativarPush());
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Falha ao ativar alertas.");
    } finally {
      setOcupado(false);
    }
  }

  if (estado === "bloqueado") {
    return <span className="rotulo" title={DICA_BLOQUEADO}>🔕 Alertas bloqueados</span>;
  }
  return (
    <>
      <button type="button" className={estado === "ativo" ? "btn-secundario" : "btn-primario"}
        onClick={alternar} disabled={ocupado}
        title={estado === "ativo" ? "Este computador recebe alertas de novos editais" : undefined}>
        {estado === "ativo" ? "🔔 Alertas ativos" : "🔔 Ativar alertas neste computador"}
      </button>
      {erro && <span className="erro" role="alert">{erro}</span>}
    </>
  );
}
