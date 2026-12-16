export const RAIO_MIN = 10;
export const RAIO_MAX = 600;

/** Valida o texto digitado; devolve o raio em km (inteiro) ou a mensagem de erro. */
export function validarRaio(texto: string): { km: number } | { erro: string } {
  const n = Number(texto.trim().replace(",", "."));
  if (!texto.trim() || !Number.isFinite(n)) return { erro: "Digite o raio em km (só números)." };
  const km = Math.round(n);
  if (km < RAIO_MIN || km > RAIO_MAX) return { erro: `O raio deve ficar entre ${RAIO_MIN} e ${RAIO_MAX} km.` };
  return { km };
}
