// Link direto para uma oportunidade: <painel>#op=<id_controle>
export function idDoHash(hash: string): string | null {
  const m = /^#op=(.+)$/.exec(hash);
  if (!m) return null;
  try {
    return decodeURIComponent(m[1]);
  } catch {
    return null;
  }
}

export function hashDe(id: string): string {
  return `#op=${encodeURIComponent(id)}`;
}
