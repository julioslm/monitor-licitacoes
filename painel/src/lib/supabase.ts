import { createClient } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL as string | undefined;
const anon = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined;

export const configurado = Boolean(url && anon);

// A chave anon é pública por design; a RLS do Supabase protege os dados.
export const supabase = createClient(url || "http://localhost", anon || "anon");
