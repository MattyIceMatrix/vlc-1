// OCTA front door for /api/ (2026-12-14, additive). Blast radius: none of its own; it calls only the OCTA
// service binding (env.OCTA, a Cloudflare service binding to the OCTA decision point) and returns a Response
// or null. Without the binding it does nothing.
//
// Before the Worker handles a request under /api/, it sends the decision point FACTS about the request, never
// its content: method, path, declared length, whether an admin key header is present (not the key). Mode is
// env.OCTA_SITE_MODE: "enforce" refuses what the decision point refuses, and refuses a request it got no
// answer for; anything else is shadow, where the ask runs in the background and the request is served
// whatever the answer. The Worker's own checks (rate limits, admin key, body caps) apply in both modes.

export function siteFacts(request, url) {
  const cl = request.headers.get("content-length");
  const n = cl === null ? null : Number(cl);
  return {
    method: request.method,
    path: url.pathname,
    length: n !== null && Number.isSafeInteger(n) && n >= 0 ? n : null,
    admin_key_present: request.headers.has("x-admin-key"),
  };
}

// 2026-12-22 (flood-audit finding E-1): in shadow mode an ask that failed left no record and nothing said so. Now it
// is counted, and the next ask that gets through carries the counts, so OCTA declares the loss inside its own chain.
// Two counts that only grow: asks octa-edge did not confirm it journaled, and asks octa-witness did not confirm it
// recorded. They are an upper bound: an answer lost on the way back is counted although its record exists. They are
// kept in a Durable Object of this Worker, not of OCTA's, so OCTA being down does not lose them. If that object is
// unreachable too, the count waits in this isolate and goes when the isolate does.
const RELOAD_MS = 60_000;
let lost = { journal: 0, witness: 0 }, unsaved = { journal: 0, witness: 0 }, loadedAt = -Infinity;
export function resetLossesForTest() {
  lost = { journal: 0, witness: 0 }; unsaved = { journal: 0, witness: 0 }; loadedAt = -Infinity;
}

async function syncLosses(env, force) {
  if (!env.SIGNUPS || (!force && Date.now() - loadedAt < RELOAD_MS)) return;
  const send = unsaved;
  unsaved = { journal: 0, witness: 0 };
  try {
    const o = env.SIGNUPS.get(env.SIGNUPS.idFromName("octa-ask-loss"));
    const r = await o.fetch(`https://losses/ask-lost?journal=${send.journal}&witness=${send.witness}`, { method: "POST" });
    if (!r.ok) throw new Error("losses not saved");
    const t = await r.json();
    lost = { journal: Math.max(lost.journal, t.journal), witness: Math.max(lost.witness, t.witness) };
    loadedAt = Date.now();
  } catch {
    unsaved = { journal: unsaved.journal + send.journal, witness: unsaved.witness + send.witness };
  }
}

async function shadowAsk(ask, env) {
  await syncLosses(env, unsaved.journal + unsaved.witness > 0);
  let journal = 1, witness = env.OCTA_WITNESS ? 1 : 0;
  try {
    const r = await ask(lost.journal || lost.witness ? { lost: { ...lost } } : {});
    const d = await r.json();
    // 400: octa-edge says these are not request facts, so by design there is no decision to journal
    if (r.status === 400 || Number.isInteger(d?.seq)) journal = 0;
    if (Number.isInteger(d?.witness_seq)) witness = 0;
  } catch { /* counted below */ }
  if (journal || witness) {
    unsaved = { journal: unsaved.journal + journal, witness: unsaved.witness + witness };
    await syncLosses(env, true);
  }
}

const REFUSED_HEADERS = { "access-control-allow-origin": "*", "content-type": "application/json" };

export async function octaGate(request, env, ctx, url) {
  if ((!env.OCTA && !env.OCTA_WITNESS) || !url.pathname.startsWith("/api/")) return null;
  // 2026-12-14, opt-in: with the OCTA_WITNESS binding (octa-witness, entrypoint SiteWitness) the ask goes through
  // the witness, which records it and the answer in its own chain before answering. Without it, as before.
  const ask = env.OCTA_WITNESS ? async (more) => {
    const o = await env.OCTA_WITNESS.ask({ ...siteFacts(request, url), ...more });
    return new Response(JSON.stringify(o.answer), { status: o.status, headers: { "content-type": "application/json" } });
  } : (more) => env.OCTA.fetch("https://octa-edge/v1/site/decide", {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ...siteFacts(request, url), ...more }),
  });
  if (env.OCTA_SITE_MODE !== "enforce") {
    try { ctx.waitUntil(shadowAsk(ask, env).catch(() => {})); } catch { /* shadow never blocks */ }
    return null;
  }
  let d;
  try {
    const r = await ask();
    d = await r.json();
    if (r.status !== 200) throw new Error("no decision");
  } catch {
    return new Response(JSON.stringify({ error: "front door unavailable; try again shortly" }), { status: 503, headers: REFUSED_HEADERS });
  }
  if (d && d.allowed === true) return null;
  return new Response(JSON.stringify({ error: "refused at the front door: " + String(d?.reason ?? "no reason") }),
    { status: 403, headers: REFUSED_HEADERS });
}
