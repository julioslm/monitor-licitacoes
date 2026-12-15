export type Categoria = "agua" | "licenciamento" | "ambiental";
export type Faixa = "Alta" | "Média" | "Baixa" | "Sem dados";
export type Status =
  | "Novo" | "Interesse" | "Proposta enviada" | "Ganho" | "Perdido"
  | "Descartado" | "Descartado auto" | "Encerrado";

export type StatusDefinivel = Exclude<Status, "Descartado auto" | "Encerrado">;
export const STATUS_DEFINIVEIS: StatusDefinivel[] = [
  "Novo", "Interesse", "Proposta enviada", "Ganho", "Perdido", "Descartado",
];
export const STATUS_INATIVOS: Status[] = ["Descartado", "Descartado auto", "Encerrado"];

export interface ItemAderencia {
  exigencia: string;
  tipo: string;
  status: "atende" | "parcial" | "nao_atende" | "verificar";
  nota: string;
}

export interface ResumoIA {
  categorias?: string[];
  relevancia?: number;
  objeto_resumido?: string;
  valor_estimado?: number | null;
  data_encerramento?: string | null;
  vigencia?: string | null;
  servicos?: string[];
  habilitacao_tecnica?: string[];
  documentos?: string[];
  plataforma?: string | null;
  motivo?: string;
  fonte_texto?: "pdf" | "ocr" | "objeto";
  exigencias?: ItemAderencia[];
}

export interface Oportunidade {
  id_controle: string;
  orgao: string | null;
  municipio_exibicao: string | null;
  municipio_nome: string | null;
  dist_km: number | null;
  regional: boolean;
  categorias: string[];
  objeto: string | null;
  valor_estimado: number | null;
  modalidade: string | null;
  data_encerramento: string | null;
  link_origem: string | null;
  relevancia: number | null;
  resumo_ia: ResumoIA | null;
  aderencia_pct: number | null;
  aderencia_faixa: string | null;
  status: Status;
  anotacoes: string;
}

export interface Filtros {
  categoria: "todas" | Categoria;
  aderencia: "todas" | Faixa;
  soPrazoCurto: boolean;
  status: Status | "ativos" | "todos";
  busca: string;
  cidade?: string;
}

export const PRAZO_CURTO_DIAS = 7;
const TZ = "America/Sao_Paulo";

const fmtDia = new Intl.DateTimeFormat("en-CA", {
  timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit",
});

/** Dia civil em BRT como número de dias desde a época (para subtrair datas). */
function diaBRT(d: Date): number {
  const [y, m, dia] = fmtDia.format(d).split("-").map(Number);
  return Date.UTC(y, m - 1, dia) / 86_400_000;
}

/** Dias restantes pela data civil em BRT; null se não houver prazo. */
export function diasRestantes(encerramento: string | null, agora: Date): number | null {
  if (!encerramento) return null;
  const d = new Date(encerramento);
  if (Number.isNaN(d.getTime())) return null;
  return diaBRT(d) - diaBRT(agora);
}

export function normalizar(s: string | null | undefined): string {
  return (s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

export function faixaDe(o: Oportunidade): Faixa {
  const f = o.aderencia_faixa;
  return f === "Alta" || f === "Média" || f === "Baixa" ? f : "Sem dados";
}

export function cidadeDe(o: Oportunidade): string {
  return o.municipio_exibicao || o.municipio_nome || "";
}

function ts(o: Oportunidade): number {
  return o.data_encerramento ? new Date(o.data_encerramento).getTime() : Number.POSITIVE_INFINITY;
}

export function filtrar(ops: Oportunidade[], f: Filtros, agora: Date): Oportunidade[] {
  const termos = normalizar(f.busca).split(/\s+/).filter(Boolean);
  return ops
    .filter((o) => {
      if (f.status === "ativos") {
        if (STATUS_INATIVOS.includes(o.status)) return false;
        const d = diasRestantes(o.data_encerramento, agora);
        if (d !== null && d < 0) return false; // prazo já vencido
      } else if (f.status !== "todos" && o.status !== f.status) return false;
      if (f.categoria !== "todas" && !o.categorias.includes(f.categoria)) return false;
      if (f.aderencia !== "todas" && faixaDe(o) !== f.aderencia) return false;
      if (f.cidade && cidadeDe(o) !== f.cidade && o.municipio_nome !== f.cidade) return false;
      if (f.soPrazoCurto) {
        const d = diasRestantes(o.data_encerramento, agora);
        if (d === null || d < 0 || d > PRAZO_CURTO_DIAS) return false;
      }
      if (termos.length) {
        const alvo = normalizar(`${o.objeto ?? ""} ${o.orgao ?? ""} ${o.municipio_exibicao ?? ""} ${o.municipio_nome ?? ""}`);
        if (!termos.every((t) => alvo.includes(t))) return false;
      }
      return true;
    })
    .sort((a, b) => ts(a) - ts(b));
}

export interface Contadores {
  abertas: number;
  fechamEm7: number;
  interesse: number;
  valorAberto: number;
}

/** "Abertas": status ativo e prazo não vencido (ou sem prazo informado). */
export function contadores(ops: Oportunidade[], agora: Date): Contadores {
  const abertas = ops.filter((o) => {
    if (STATUS_INATIVOS.includes(o.status)) return false;
    const d = diasRestantes(o.data_encerramento, agora);
    return d === null || d >= 0;
  });
  return {
    abertas: abertas.length,
    fechamEm7: abertas.filter((o) => {
      const d = diasRestantes(o.data_encerramento, agora);
      return d !== null && d <= PRAZO_CURTO_DIAS;
    }).length,
    interesse: abertas.filter((o) => o.status === "Interesse").length,
    valorAberto: abertas.reduce((t, o) => t + (o.valor_estimado ?? 0), 0),
  };
}
