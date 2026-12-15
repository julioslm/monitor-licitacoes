const TZ = "America/Sao_Paulo";

const fData = new Intl.DateTimeFormat("pt-BR", { timeZone: TZ, day: "2-digit", month: "2-digit", year: "numeric" });
const fDiaMes = new Intl.DateTimeFormat("pt-BR", { timeZone: TZ, day: "2-digit", month: "2-digit" });
const fHora = new Intl.DateTimeFormat("pt-BR", { timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false });
const fBRL = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });

export function dataHora(iso: string | null | undefined): string {
  if (!iso) return "Não informado";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "Não informado";
  return `${fData.format(d)} às ${fHora.format(d).replace(":", "h")}`;
}

export function diaMes(iso: string): string {
  return fDiaMes.format(new Date(iso));
}

export function moeda(n: number | null | undefined): string {
  return n == null ? "Não informado" : fBRL.format(n);
}

export function moedaCompacta(n: number): string {
  if (n >= 1_000_000) return `R$ ${(n / 1_000_000).toFixed(1).replace(".", ",")} mi`;
  if (n >= 1000) return `R$ ${Math.round(n / 1000)} mil`;
  return fBRL.format(n);
}

export function distancia(o: { regional: boolean; dist_km: number | null }): string {
  if (o.regional) return "regional";
  return o.dist_km == null ? "" : `${Math.round(o.dist_km)} km`;
}

export const NOME_CATEGORIA: Record<string, string> = {
  agua: "Água",
  licenciamento: "Licenciamento",
  ambiental: "Meio ambiente",
};

/** Só links http(s) viram href; qualquer outro esquema (javascript:, data:...) é descartado. */
export function linkSeguro(url: string | null | undefined): string | null {
  const u = (url ?? "").trim();
  if (/^https?:\/\//i.test(u)) return u;
  // Links sem esquema (comuns no PNCP): aceita se parecem um host.
  if (/^[a-z0-9.-]+\.[a-z]{2,}(\/|$)/i.test(u)) return `https://${u}`;
  return null;
}
