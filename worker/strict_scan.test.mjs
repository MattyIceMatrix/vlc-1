// The live core refuses what the reference checker's loader refuses: a member named twice, and a number outside
// the range of a double (added 2026-12-27). Each case is also run through conformance.py, so the two cannot drift.
// Run: node --test worker/strict_scan.test.mjs   (from the repository root)
// Blast radius: a self-created temp dir, removed at the end; runs python3 -I conformance.py on files there.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { check, strictScan } from "./core.mjs";

const AD = { name: "strict-scan-cases", record_class_field: "class",
  integrity: { mechanism: "sha256-chain-canonical", hash_field: "hash", root: { kind: "zero" },
    end_marker: { class: "END", head_field: "head" }, documented: true, primitive: "SHA-256", primitive_documented: true } };
const sha = (s) => createHash("sha256").update(s).digest("hex");
const canon = (o) => JSON.stringify(Object.fromEntries(Object.keys(o).sort().map((k) => [k, o[k]])));

/** Chain raw record texts. `hashed` gives, per record, the canonical text the hash is taken over. */
function sealed(records) {
  let prev = "0".repeat(64); const out = [];
  for (const [raw, hashed] of records) { const h = sha(prev + hashed); out.push(raw.slice(0, -1) + `,"hash":"${h}"}`); prev = h; }
  const end = { class: "END", head: prev };
  out.push(canon({ ...end, hash: sha(prev + canon(end)) }));
  return out.join("\n") + "\n";
}
const CASES = [
  // name, log, should the loader refuse it
  ["an ordinary log", sealed([['{"class":"ev","n":1}', '{"class":"ev","n":1}']]), false],
  ["a member named twice (sealed over the last value, as JSON.parse reads it)",
    sealed([['{"class":"ev","n":2,"n":1}', '{"class":"ev","n":1}']]), true],
  ["a member named twice in a nested object", sealed([['{"class":"ev","x":{"a":1,"a":2}}', '{"class":"ev","x":{"a":2}}']]), true],
  ["the same name spelled with an escape", sealed([['{"class":"ev","a":1,"\\u0061":2}', '{"a":2,"class":"ev"}']]), true],
  ["the same name in two different objects is fine", sealed([['{"class":"ev","x":{"a":1},"y":{"a":2}}', '{"class":"ev","x":{"a":1},"y":{"a":2}}']]), false],
  ["a name that also appears as a string value is fine", sealed([['{"class":"ev","k":"class"}', '{"class":"ev","k":"class"}']]), false],
  ["braces, commas and quotes inside a string are fine", sealed([['{"class":"ev","k":"{\\"a\\":1,\\"a\\":2},"}', '{"class":"ev","k":"{\\"a\\":1,\\"a\\":2},"}']]), false],
  ["1e999 (sealed as null, which is what JSON.stringify writes)", sealed([['{"class":"ev","amount":1e999}', '{"amount":null,"class":"ev"}']]), true],
  ["-1e999 inside a list", sealed([['{"class":"ev","amount":[1,-1e999]}', '{"amount":[1,null],"class":"ev"}']]), true],
  ["a long integer in a string is not a number", sealed([['{"class":"ev","k":"1e999"}', '{"class":"ev","k":"1e999"}']]), false],
];

test("strictScan: reasons", () => {
  assert.equal(strictScan('{"a":1,"b":[{"a":2}],"c":{"a":3}}'), null);
  assert.match(strictScan('{"a":1,"a":2}'), /^duplicate member name "a"/);
  assert.match(strictScan('{"a":[{"b":1,"b":1}]}'), /^duplicate member name "b"/);
  assert.match(strictScan('{"a":1E400}'), /outside the range of a double/);
  assert.equal(strictScan('{"a":1.7976931348623157e308,"b":-0.0,"c":1e-999}'), null);
});

test("the live core and the reference checker refuse the same logs", async () => {
  const dir = mkdtempSync(join(tmpdir(), "vlc1-strict-scan-"));
  try {
    const ad = join(dir, "ad.json"); writeFileSync(ad, JSON.stringify(AD));
    for (const [i, [name, log, refuse]] of CASES.entries()) {
      const live = await check(log, AD);
      assert.equal(live.verdict === "UNREADABLE", refuse, `live core: ${name}`);
      if (!refuse) assert.equal(live.results.find((x) => x.check === "VLC-L1-1")?.ok, true, `live core chain: ${name}`);
      const p = join(dir, `c${i}.jsonl`); writeFileSync(p, log);
      const r = spawnSync("python3", ["-I", "conformance.py", "--log", p, "--adapter", ad, "--json"], { encoding: "utf8" });
      const note = JSON.parse(r.stdout).requirements["VLC-L1-1"].note;
      assert.equal(note.startsWith("delivered set unreadable"), refuse, `reference: ${name}: ${note.slice(0, 80)}`);
    }
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

// Added 2026-12-28. A plain integer of 310 digits is beyond a double, but it is not "infinity" to the reference
// checker: Python keeps it exactly and grades the log. The live core cannot hold it, so it declines to grade; it must
// not call the log unreadable, or the two checkers would give different verdicts on the same bytes.
test("a very long integer: the reference grades it, the live core declines (and does not refuse the log)", async () => {
  const big = "9".repeat(310);
  for (const n of [big, "-" + big]) {
    const log = sealed([[`{"class":"ev","n":${n}}`, `{"class":"ev","n":${n}}`]]);
    assert.equal(strictScan(log), null, "strictScan must not refuse a plain integer");
    const live = await check(log, AD);
    assert.equal(live.verdict, "NOT GRADABLE LIVE");
    assert.equal(live.results[0].check, "precision");
  }
  assert.match(strictScan(`{"n":${big}.0}`), /outside the range of a double/, "written with a fraction it is a float");
  assert.match(strictScan(`{"n":${big}e0}`), /outside the range of a double/, "written with an exponent it is a float");
  const dir = mkdtempSync(join(tmpdir(), "vlc1-strict-scan-"));
  try {
    const ad = join(dir, "ad.json"); writeFileSync(ad, JSON.stringify(AD));
    const p = join(dir, "big.jsonl"); writeFileSync(p, sealed([[`{"class":"ev","n":${big}}`, `{"class":"ev","n":${big}}`]]));
    const r = spawnSync("python3", ["-I", "conformance.py", "--log", p, "--adapter", ad, "--json"], { encoding: "utf8" });
    const req = JSON.parse(r.stdout).requirements["VLC-L1-1"];
    assert.equal(req.status, "PASS", `reference: ${String(req.note).slice(0, 120)}`);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

// Added 2026-12-28 (1.4.23-draft; the limit is Toshikatsu Oga's, The HORIZONs Co., Ltd.). Python reads an integer of
// up to 640 digits whatever its setting, and no longer one only where the setting allows. The reference checker
// therefore refuses more than 640 digits itself, and the live core refuses the same logs, so the two agree on the
// same bytes: up to 640 digits "cannot grade this live", from 641 "unreadable", in both.
test("an integer of more than 640 digits: both checkers refuse it; one of 640 is declined live and graded by the reference", async () => {
  const dir = mkdtempSync(join(tmpdir(), "vlc1-int-length-"));
  try {
    const ad = join(dir, "ad.json"); writeFileSync(ad, JSON.stringify(AD));
    const cases = [["9".repeat(640), false], ["-" + "9".repeat(640), false], ["9".repeat(641), true], ["-" + "9".repeat(641), true],
      ["1".repeat(4300), true], ["1".repeat(4301), true]];
    for (const [k, [n, refuse]] of cases.entries()) {
      const body = `{"class":"ev","n":${n}}`;
      const log = sealed([[body, body]]);
      const live = await check(log, AD);
      assert.equal(live.verdict, refuse ? "UNREADABLE" : "NOT GRADABLE LIVE", `live core, ${n.length} characters`);
      if (refuse) assert.match(live.results[0].note, /an integer of more than 640 digits/);
      const p = join(dir, `n${k}.jsonl`); writeFileSync(p, log);
      for (const lim of ["640", "4300", "0"]) {
        const r = spawnSync("python3", ["-I", "-X", `int_max_str_digits=${lim}`, "conformance.py", "--log", p, "--adapter", ad, "--json"], { encoding: "utf8" });
        const note = JSON.parse(r.stdout).requirements["VLC-L1-1"].note;
        assert.equal(note.startsWith("delivered set unreadable"), refuse, `reference, limit ${lim}, ${n.length} characters: ${note.slice(0, 80)}`);
        if (refuse) assert.match(note, /an integer of more than 640 digits/, `reference, limit ${lim}: the reason`);
      }
    }
    assert.equal(strictScan(`{"k":"${"3".repeat(5000)}"}`), null, "digits inside a string are text");
    assert.equal(strictScan(`{"n":0.${"3".repeat(700)}}`), null, "a long fraction is a float");
  } finally { rmSync(dir, { recursive: true, force: true }); }
});
