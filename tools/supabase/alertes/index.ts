import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "jsr:@supabase/supabase-js@2";
import webpush from "npm:web-push@3.6.7";

/* Notifications BasketSpot. À déployer sans vérification JWT : les envois exigent l'en-tête x-cron.
   GET  : clé publique d'abonnement (créée au premier appel ; la clé privée reste dans app_secrets).
   POST : appelée par le déclencheur notify_admin_new, { table, id }.
   - terrain, photo, annonce, demande de club, signalement : appareils des modérateurs ;
   - message sur un terrain : appareils de l'auteur, ou des modérateurs quand c'est lui qui répond. */
declare const EdgeRuntime: { waitUntil(p: Promise<unknown>): void };
const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
const SITE = "https://basketspot.fr/";
const SURF: Record<string, string> = { sable: "3x3", herbe: "Couvert", bitume: "Playground", gymnase: "Salle" };
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "apikey, authorization, content-type" };
const json = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "Content-Type": "application/json", ...CORS } });

async function secret(k: string) {
  const { data } = await sb.from("app_secrets").select("v").eq("k", k).maybeSingle();
  return data?.v as string | undefined;
}
async function vapid(): Promise<{ publicKey: string; privateKey: string }> {
  let v = await secret("vapid");
  if (!v) {
    /* Deux premiers appels en même temps : le premier enregistré gagne, puis on relit. */
    await sb.from("app_secrets").upsert({ k: "vapid", v: JSON.stringify(webpush.generateVAPIDKeys()) }, { onConflict: "k", ignoreDuplicates: true });
    v = await secret("vapid");
  }
  return JSON.parse(v!);
}
type Sub = { endpoint: string; p256dh: string; auth: string };
async function send(subs: Sub[], msg: { title: string; body: string; url: string; tag: string }) {
  if (!subs.length) return 0;
  const k = await vapid();
  webpush.setVapidDetails(SITE, k.publicKey, k.privateKey);
  let n = 0;
  for (const s of subs) {
    try {
      await webpush.sendNotification({ endpoint: s.endpoint, keys: { p256dh: s.p256dh, auth: s.auth } }, JSON.stringify(msg), { TTL: 24 * 3600, urgency: "high" });
      n++;
    } catch (e: any) {
      if (e?.statusCode === 404 || e?.statusCode === 410) await sb.from("push_subs").delete().eq("endpoint", s.endpoint);
      else console.error("push", e?.statusCode);
    }
  }
  return n;
}
/* Une personne retirée de la modération ne reçoit plus rien, même si son appareil reste abonné. */
async function modSubs() {
  const { data: a } = await sb.from("admins").select("user_id");
  const { data } = await sb.from("push_subs").select("endpoint,p256dh,auth").eq("admin", true).in("admin_uid", (a || []).map((x) => x.user_id));
  return (data || []) as Sub[];
}
async function spotMessage(id: string) {
  /* Quelqu'un qui a la conversation ouverte lit le message en quelques secondes : inutile de le notifier. */
  await new Promise((r) => setTimeout(r, 9000));
  const { data: m } = await sb.from("spot_messages").select("id,body,from_admin,read_at,pushed_at,user_spots(id,name,created_by)").eq("id", id).maybeSingle();
  if (!m || m.read_at || m.pushed_at) return;
  const spot = m.user_spots as any;
  let subs: Sub[];
  if (m.from_admin) {
    const { data } = await sb.from("push_subs").select("endpoint,p256dh,auth").eq("user_id", spot.created_by);
    subs = data || [];
  } else subs = await modSubs();
  const n = await send(subs, { title: `${m.from_admin ? "Message" : "Réponse"} sur « ${spot.name} »`, body: String(m.body).slice(0, 140), url: SITE + "?message=" + spot.id, tag: "msg-" + m.id });
  if (n) await sb.from("spot_messages").update({ pushed_at: new Date().toISOString() }).eq("id", m.id);
}

Deno.serve(async (req) => {
  try {
    if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
    if (req.method === "GET") return json({ key: (await vapid()).publicKey });
    const cron = await secret("cron");
    if (!cron || req.headers.get("x-cron") !== cron) return json({ error: "forbidden" }, 403);
    const { table, id } = await req.json();
    if (table === "spot_messages") { EdgeRuntime.waitUntil(spotMessage(id).catch((e) => console.error(e))); return json({ ok: true }); }
    if (!["user_spots", "spot_photos", "annonces", "club_claims", "reports"].includes(table)) return json({ error: "bad table" }, 400);
    const { data: r } = await sb.from(table).select("*").eq("id", id).maybeSingle();
    if (!r) return json({ ok: false });
    let title = "", body = "", url = SITE + "?admin=1";
    if (table === "user_spots") { title = `Nouveau terrain : ${r.name}`; body = `${SURF[r.type_surface] || "Terrain"} · ${r.city} · à valider`; }
    else if (table === "spot_photos") { title = "Nouvelle photo de terrain"; body = "Une photo attend une validation"; }
    else if (table === "annonces") { title = `Nouvelle annonce : ${r.title}`; body = r.kind === "club" ? "Un club cherche" : "Un joueur cherche une équipe"; url = SITE + "?recrutement=1"; }
    else if (table === "club_claims") { title = "Demande de gestion de club"; body = r.role || "Rôle non précisé"; }
    else { title = "Contenu signalé"; body = "Un message du chat est à vérifier"; }
    return json({ ok: true, pushed: await send(await modSubs(), { title, body, url, tag: `mod-${table}-${id}` }) });
  } catch (e) { console.error(e); return json({ error: "internal" }, 500); }
});
