import { supabase } from "./supabase";

// Chave pública VAPID (pública por natureza). A privada fica só no segredo VAPID_PRIVATE_KEY do GitHub.
export const VAPID_PUBLICA = "BLyOxDXJ2L4UmQOjSnWhCwp3B2E9VWEhFVeKMzya-JDNZk1au-xBfjKB8NgiF10903jo8ji5UczKQNCMDPoFmhY";

export type EstadoPush = "carregando" | "sem-suporte" | "bloqueado" | "ativo" | "inativo";

export function suportaPush(): boolean {
  return typeof window !== "undefined" && "serviceWorker" in navigator && "PushManager" in window
    && "Notification" in window;
}

function chaveBytes(b64url: string): Uint8Array<ArrayBuffer> {
  const pad = "=".repeat((4 - (b64url.length % 4)) % 4);
  const bin = atob((b64url + pad).replace(/-/g, "+").replace(/_/g, "/"));
  const out = new Uint8Array(new ArrayBuffer(bin.length));
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function registrarSW(): Promise<ServiceWorkerRegistration> {
  const base = import.meta.env.BASE_URL;
  return navigator.serviceWorker.register(`${base}sw.js`, { scope: base });
}

export async function estadoPush(): Promise<EstadoPush> {
  if (!suportaPush()) return "sem-suporte";
  if (Notification.permission === "denied") return "bloqueado";
  const reg = await registrarSW();
  const sub = await reg.pushManager.getSubscription();
  return sub ? "ativo" : "inativo";
}

export async function ativarPush(): Promise<EstadoPush> {
  const perm = await Notification.requestPermission();
  if (perm !== "granted") return perm === "denied" ? "bloqueado" : "inativo";
  const reg = await registrarSW();
  await navigator.serviceWorker.ready;
  const sub = (await reg.pushManager.getSubscription())
    ?? (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: chaveBytes(VAPID_PUBLICA) }));
  const j = sub.toJSON();
  const { error } = await supabase.rpc("registrar_push", {
    p_endpoint: sub.endpoint, p_p256dh: j.keys?.p256dh ?? "", p_auth: j.keys?.auth ?? "",
  });
  if (error) {
    await sub.unsubscribe();
    throw new Error("Não foi possível registrar este computador.");
  }
  return "ativo";
}

export async function desativarPush(): Promise<EstadoPush> {
  const reg = await registrarSW();
  const sub = await reg.pushManager.getSubscription();
  if (sub) {
    await supabase.rpc("remover_push", { p_endpoint: sub.endpoint });
    await sub.unsubscribe();
  }
  return "inativo";
}
