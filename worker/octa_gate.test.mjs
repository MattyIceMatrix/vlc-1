// The OCTA front-door client. Blast radius: none (no I/O; a fake binding). Run: node --test worker/octa_gate.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { octaGate, siteFacts } from "./octa_gate.mjs";

function env({ mode, answer = { allowed: true, reason: "public route" }, status = 200, fail = false } = {}) {
  const sent = [];
  return {
    sent,
    OCTA_SITE_MODE: mode,
    OCTA: {
      async fetch(url, init) {
        sent.push({ url, body: JSON.parse(init.body) });
        if (fail) throw new Error("binding down");
        return new Response(JSON.stringify(answer), { status });
      },
    },
  };
}
const ctx = () => { const w = []; return { w, waitUntil: (p) => w.push(p) }; };
const req = (path, init = {}) => { const r = new Request("https://vlc-1.example" + path, init); return [r, new URL(r.url)]; };

test("facts carry no content: no query, no body, no key, no IP", () => {
  const [r, u] = req("/api/signup?token=abc&email=a@b.c", { method: "POST", body: "{\"email\":\"a@b.c\"}",
    headers: { "x-admin-key": "secret", "cf-connecting-ip": "203.0.113.9", "content-length": "17" } });
  const f = siteFacts(r, u);
  assert.deepEqual(f, { method: "POST", path: "/api/signup", length: 17, admin_key_present: true });
  const s = JSON.stringify(f);
  for (const leak of ["abc", "a@b.c", "secret", "203.0.113"]) assert.ok(!s.includes(leak), leak);
});

test("no binding, or a static page: nothing is asked", async () => {
  const [r, u] = req("/api/check", { method: "POST" });
  assert.equal(await octaGate(r, {}, ctx(), u), null);
  const e = env({ mode: "enforce" });
  const [r2, u2] = req("/checker.html");
  assert.equal(await octaGate(r2, e, ctx(), u2), null);
  assert.equal(e.sent.length, 0);
});

test("shadow (the default): asks in the background and never blocks, even on a deny or a failure", async () => {
  for (const e of [env({}), env({ answer: { allowed: false, reason: "x" } }), env({ fail: true }), env({ mode: "shadow", status: 503 })]) {
    const c = ctx();
    const [r, u] = req("/api/check", { method: "POST" });
    assert.equal(await octaGate(r, e, c, u), null);
    assert.equal(c.w.length, 1);
    await Promise.all(c.w);
    assert.equal(e.sent.length, 1);
    assert.equal(e.sent[0].url, "https://octa-edge/v1/site/decide");
  }
});

test("enforce: allow passes, deny is 403 with the reason, no answer is 503", async () => {
  const [r, u] = req("/api/check", { method: "POST" });
  assert.equal(await octaGate(r, env({ mode: "enforce" }), ctx(), u), null);
  let res = await octaGate(r, env({ mode: "enforce", answer: { allowed: false, reason: "unknown route: denied by default" } }), ctx(), u);
  assert.equal(res.status, 403);
  assert.match((await res.json()).error, /unknown route/);
  assert.equal(res.headers.get("access-control-allow-origin"), "*");
  for (const e of [env({ mode: "enforce", fail: true }), env({ mode: "enforce", status: 503, answer: { allowed: true } }),
    env({ mode: "enforce", answer: { allowed: "true" } })]) {
    res = await octaGate(r, e, ctx(), u);
    assert.ok(res && (res.status === 503 || res.status === 403), "fails closed");
  }
});

// 2026-12-14: through the witness entrypoint when that binding exists.
test("with OCTA_WITNESS the ask goes through the witness, and its refusal is enforced", async () => {
  const asked = [];
  const env = {
    OCTA_SITE_MODE: "enforce",
    OCTA: { fetch: async () => { throw new Error("must not be used when the witness binding exists"); } },
    OCTA_WITNESS: { ask: async (f) => { asked.push(f); return { status: 200, answer: { ok: true, allowed: false, reason: "route closed", witness_seq: 3 } }; } },
  };
  const req = new Request("https://vlc1.example/api/score", { method: "POST", headers: { "content-length": "10" } });
  const r = await octaGate(req, env, { waitUntil() {} }, new URL(req.url));
  assert.equal(asked.length, 1);
  assert.equal(asked[0].path, "/api/score");
  assert.equal(r.status, 403);
});

