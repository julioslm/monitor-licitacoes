/** Supabase/PostgREST limita cada select a 1000 linhas: lê em páginas. */
export const TAMANHO_PAGINA = 1000;

export interface RespostaPagina<T> {
  data: T[] | null;
  error: unknown;
}

export async function carregarPaginado<T>(
  pagina: (inicio: number, fim: number) => PromiseLike<RespostaPagina<T>>,
): Promise<{ data: T[]; error: unknown }> {
  const out: T[] = [];
  for (let inicio = 0; ; inicio += TAMANHO_PAGINA) {
    const { data, error } = await pagina(inicio, inicio + TAMANHO_PAGINA - 1);
    if (error) return { data: out, error };
    const linhas = data ?? [];
    out.push(...linhas);
    if (linhas.length < TAMANHO_PAGINA) return { data: out, error: null };
  }
}

/** UPDATE com .select(): 0 linhas devolvidas = nada gravado (ex.: RLS sem permissão). */
export function gravou(r: { data: unknown[] | null; error: unknown }): boolean {
  return !r.error && Array.isArray(r.data) && r.data.length > 0;
}
