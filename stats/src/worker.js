// Collects which configurations people take away from the web configurator. Nothing personal is kept: the address is
// hashed with a salt that changes every day, free text arrives already replaced by "*".
const ORIGINS = ["https://mrucznik.github.io"];
const MAX_BODY = 16 * 1024, MAX_KEYS = 120, MAX_VALUE = 200;
const ACTIONS = ["file", "link", "command"];
const word = /^[A-Za-z0-9_.-]{1,64}$/;

const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const sha256 = async (text) => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)));

/** Same JSON for the same object, whatever the key order. */
const canonical = (o) => JSON.stringify(Object.keys(o).sort().map((k) => [k, o[k]]));

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== "/v1/config") return new Response("not found", { status: 404 });
    if (request.method !== "POST") return new Response("method", { status: 405 });
    if (!ORIGINS.includes(request.headers.get("Origin"))) return new Response("origin", { status: 403 });

    const raw = await request.text();
    if (raw.length > MAX_BODY) return new Response("too big", { status: 413 });
    let d;
    try { d = JSON.parse(raw); } catch { return new Response("json", { status: 400 }); }
    if (!d || typeof d !== "object" || !word.test(d.p ?? "") || !ACTIONS.includes(d.a)) return new Response("shape", { status: 400 });
    const s = d.s && typeof d.s === "object" && !Array.isArray(d.s) ? d.s : null;
    if (!s) return new Response("shape", { status: 400 });
    const entries = Object.entries(s);
    if (entries.length > MAX_KEYS) return new Response("too many", { status: 400 });
    for (const [k, v] of entries) {
      if (!word.test(k) || !["string", "number", "boolean"].includes(typeof v) || JSON.stringify(v).length > MAX_VALUE) {
        return new Response("value", { status: 400 });
      }
    }

    const now = new Date(), day = now.toISOString().slice(0, 10);
    const ip = request.headers.get("CF-Connecting-IP") ?? "";
    const ipHash = (await sha256(env.SALT + "|" + day + "|" + ip)).slice(0, 32);
    const configHash = (await sha256(d.p + "|" + canonical(s))).slice(0, 32);

    const inserted = await env.DB.prepare(
      `INSERT INTO events (day, ts, ip_hash, config_hash, schema_v, preset, nearest, lang, action, n_changed, country)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING RETURNING id`,
    ).bind(day, Math.floor(now / 1000), ipHash, configHash, Number.isInteger(d.v) ? d.v : null, d.p,
      word.test(d.near ?? "") ? d.near : null, /^[a-z]{2}$/.test(d.lang ?? "") ? d.lang : null, d.a, entries.length,
      request.cf?.country ?? null).first();
    if (inserted && entries.length) {
      const add = env.DB.prepare("INSERT INTO changes (event_id, key, value) VALUES (?, ?, ?)");
      await env.DB.batch(entries.map(([k, v]) => add.bind(inserted.id, k, JSON.stringify(v))));
    }
    return new Response(null, { status: 204 });
  },
};
