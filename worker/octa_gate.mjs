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

const REFUSED_HEADERS = { "access-control-allow-origin": "*", "content-type": "application/json" };

export async function octaGate(request, env, ctx, url) {
  if ((!env.OCTA && !env.OCTA_WITNESS) || !url.pathname.startsWith("/api/")) return null;
  // 2026-12-14, opt-in: with the OCTA_WITNESS binding (octa-witness, entrypoint SiteWitness) the ask goes through
  // the witness, which records it and the answer in its own chain before answering. Without it, as before.
  const ask = env.OCTA_WITNESS ? async () => {
    const o = await env.OCTA_WITNESS.ask(siteFacts(request, url));
    return new Response(JSON.stringify(o.answer), { status: o.status, headers: { "content-type": "application/json" } });
  } : () => env.OCTA.fetch("https://octa-edge/v1/site/decide", {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(siteFacts(request, url)),
  });
  if (env.OCTA_SITE_MODE !== "enforce") {
    try { ctx.waitUntil(ask().then((r) => r.body?.cancel()).catch(() => {})); } catch { /* shadow never blocks */ }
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
