#!/usr/bin/env python3
"""ledger_export_448.py -- rebuild invinoveritas's export of entries 40..448 and grade it.

BLAST RADIUS: runs only on a GitHub-hosted runner (workflow ledger-export.yml). Reads
https://api.babyblueviper.com (GET only) and public Nostr relays (REQ only; nothing is
ever published). Writes only under $OUT/export.

vlc-1 PR #3, 2026-12-08: the operator graded an export of entries 40..448 (sha256
104650667265f85d41ed9bdc8e3787195d602f7829028880abc0ec20fdc30098, head bc211878bd6fddc0...)
and asked for the same bytes to be graded independently. The file itself is not
published, so this rebuilds it from the same public sources: each entry's served chain
block, its record's canonical bytes (record_canonical, the string chain_spec pins), and
the signed chain-head event for entry 448 as the last line. Three key layouts are
written; whichever reproduces the operator's digest is graded as "the same bytes". If
none does, every layout is still graded and the report says the bytes differ.
"""
import asyncio, hashlib, json, os, subprocess, sys, urllib.request

API = "https://api.babyblueviper.com"
PUBKEY = "6786e18a864893a900bd9858e650f67ccc3513f248fed374b591e2ff6922fbb7"
THEIRS = "104650667265f85d41ed9bdc8e3787195d602f7829028880abc0ec20fdc30098"
FIRST, LAST = 40, 448
RELAYS = ["wss://nos.lol", "wss://relay.damus.io", "wss://relay.primal.net", "wss://relay.nostr.net", "wss://nostr.mom"]
OUT = os.path.join(os.environ["OUT"], "export"); os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "vlc-1-conformance-capture (github.com/MattyIceMatrix/vlc-1)"}
report = {"theirs_sha256": THEIRS, "first": FIRST, "last": LAST}


def get(path):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, headers=UA), timeout=30) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            import time; time.sleep(2 * (i + 1))
    raise last


def canon(rec):
    return json.dumps(rec, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


async def heads():
    import websockets
    found = {}
    for url in RELAYS:
        try:
            async with websockets.connect(url, open_timeout=10, max_size=2 ** 24) as ws:
                await ws.send(json.dumps(["REQ", "h", {"authors": [PUBKEY], "kinds": [30078], "limit": 3000}]))
                while True:
                    m = json.loads(await asyncio.wait_for(ws.recv(), 20))
                    if m[0] == "EOSE":
                        break
                    if m[0] == "EVENT":
                        ev = m[2]
                        try:
                            c = json.loads(ev.get("content", ""))
                        except Exception:  # noqa: BLE001
                            continue
                        if isinstance(c, dict) and c.get("schema") == "invinoveritas.ledger_chain_head.v1" and c.get("entry") == LAST:
                            found.setdefault(ev["id"], (url, ev))
        except Exception as e:  # noqa: BLE001
            report.setdefault("relay_errors", {})[url] = repr(e)[:200]
    return found


def event_id(ev):
    ser = json.dumps([0, ev["pubkey"], ev["created_at"], ev["kind"], ev["tags"], ev["content"]],
                     ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(ser.encode()).hexdigest()


def main():
    rows, bad = [], []
    index = json.loads(get("/ledger"))
    chains = {e.get("entry"): e["chain"] for e in index.get("entries", []) if isinstance(e, dict) and e.get("chain")}
    report["index_entries_with_chain"] = len(chains)
    for n in range(FIRST, LAST + 1):
        d = json.loads(get(f"/ledger/{n}"))
        rec = d.get("record")
        chain = d.get("chain") or chains.get(n) or {}
        if rec is None:
            bad.append(n)
            continue
        text = canon(rec)
        if hashlib.sha256(text.encode()).hexdigest() != chain.get("content_hash"):
            bad.append(n)
        rows.append((n, chain, text))
    report["entries"] = len(rows)
    report["record_canonical_mismatch"] = bad
    found = asyncio.run(heads())
    report["head_events_for_448"] = [{"relay": u, "id": i, "id_recomputes": event_id(e) == i} for i, (u, e) in found.items()]
    if not found:
        report["error"] = "no signed head event for entry 448 on the relays queried"
        json.dump(report, open(os.path.join(OUT, "report.json"), "w"), indent=1); return
    pref = [x for x in found.values() if x[0] == "wss://nos.lol"] or list(found.values())
    ev = dict(pref[0][1]); head = json.loads(ev["content"])["head_hash"]
    report["head"] = head
    layouts = {
        "A_class_entry_chain_record": lambda n, c, t: {"class": "ledger-entry", "entry": n, "content_hash": c["content_hash"],
                                                       "prev_head_hash": c["prev_head_hash"], "head_hash": c["head_hash"], "record_canonical": t},
        "B_no_class": lambda n, c, t: {"entry": n, "content_hash": c["content_hash"], "prev_head_hash": c["prev_head_hash"],
                                       "head_hash": c["head_hash"], "record_canonical": t},
        "C_sorted_keys": lambda n, c, t: dict(sorted({"class": "ledger-entry", "entry": n, "content_hash": c["content_hash"],
                                                      "prev_head_hash": c["prev_head_hash"], "head_hash": c["head_hash"],
                                                      "record_canonical": t}.items())),
    }
    head_line = dict(ev); head_line["class"] = "chain-head"
    report["layouts"] = {}
    for name, mk in layouts.items():
        lines = [json.dumps(mk(n, c, t), ensure_ascii=False, separators=(",", ":")) for n, c, t in rows]
        lines.append(json.dumps(head_line, ensure_ascii=False, separators=(",", ":")))
        raw = ("\n".join(lines) + "\n").encode()
        path = os.path.join(OUT, f"export-{name}.jsonl")
        open(path, "wb").write(raw)
        h = hashlib.sha256(raw).hexdigest()
        grades = {}
        for adapter in ("adapters/invinoveritas-ledger-l2.json", "/tmp/l2-before-57.json", "adapters/invinoveritas-ledger-live.json"):
            p = subprocess.run([sys.executable, "-I", "conformance.py", "--log", path, "--adapter", adapter,
                                "--expect-head", head, "--json"], capture_output=True, text=True, timeout=300)
            try:
                grades[os.path.basename(adapter)] = json.loads(p.stdout)
            except Exception:  # noqa: BLE001
                grades[os.path.basename(adapter)] = {"exit": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-2000:]}
        report["layouts"][name] = {"sha256": h, "bytes": len(raw), "matches_theirs": h == THEIRS, "grades": grades}
    json.dump(report, open(os.path.join(OUT, "report.json"), "w"), indent=1)


main()
