#!/usr/bin/env python3
"""make_fixtures.py: the invinoveritas verdict ledger's chain, graded against its head 281 as JIDEC ledger entry 423
holds it (the other direction of the fixtures for VLC-1 issue #37). Python 3 standard library only; no network.

  python3 -I -B make_fixtures.py --build      write every derived file here from export-303.jsonl and held/jidec-entry-423.json
  python3 -I -B make_fixtures.py --check      rebuild everything in memory, check the held event and every case,
                                              and compare each file here byte for byte

Inputs (one GET each, 2026-12-03T12:05:10Z):
  export-303.jsonl           the chain block of every chained entry (40 to 303) of GET https://api.babyblueviper.com/ledger
                             (1,152,496 bytes, sha256 7fc577b8170a7367aa19c8cc42ab5f56311442135c8864181071d4a980f5be3b),
                             one row per entry; the listing itself is kept by HORIZON SHIELD, not here
  held/jidec-entry-423.json  GET https://ledger.horizonshield.dev/ledger/423?format=json, byte for byte

Chain rule (chain_spec in the listing at https://api.babyblueviper.com/ledger): head_hash = sha256(content_hash + "|" + prev_head_hash) over the hex
strings; entry 40 links to sha256("invinoveritas-ledger-genesis:before-entry-40"); entries 1 to 39 are not chained.
The held value: head_hash 1659a3bdc027ac296c86d3aeed638371fe9c5de5639a49552aa1f626a7e7ad8c at entry 281.

The NIP-01 and BIP-340 code below is a fixture-time check only: it confirms the held event before its head goes into
held/held.json. Nothing in the conformance path depends on it; the cases pass the held head as plain hex.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXPORT_URL = "https://api.babyblueviper.com/ledger"
EXPORT_TAKEN_AT = "2026-12-03T12:05:10Z"
EXPORT_BYTES = 1152496
EXPORT_SHA256 = "7fc577b8170a7367aa19c8cc42ab5f56311442135c8864181071d4a980f5be3b"
BASE = "export-303.jsonl"
BASE_SHA256 = "db411c3c1c8cbd726fce565b77faaba17b7509deb0a957e75d6071958ebd83c4"
LISTING = {"url": EXPORT_URL, "taken_at": EXPORT_TAKEN_AT, "bytes": EXPORT_BYTES, "sha256": EXPORT_SHA256,
           "kept_by": "HORIZON SHIELD's evidence copy (see README.md); not in this folder"}
ENTRY423_URL = "https://ledger.horizonshield.dev/ledger/423?format=json"
GENESIS_TEXT = "invinoveritas-ledger-genesis:before-entry-40"
FIRST = 40
HELD_N = 281
HELD_LEN = HELD_N - FIRST + 1  # 242: --expect-prefix-head takes N as a length in records, and the chain starts at entry 40
HELD_HEAD = "1659a3bdc027ac296c86d3aeed638371fe9c5de5639a49552aa1f626a7e7ad8c"
SIGNER = "6786e18a864893a900bd9858e650f67ccc3513f248fed374b591e2ff6922fbb7"
HEAD_SCHEMA = "invinoveritas.ledger_chain_head.v1"
CHAIN_NAME = "invinoveritas-verdict-ledger:api.babyblueviper.com/ledger"
EVENT_SHA256 = "3899dfe8d8ff78cfc54aa09a012fd851bf11fe92c34f4a204a86019e3d6713be"
EVENT_ID = "7206f1679cc35f8f9373cd9d8edd54d0baceeb004c08d68639ad2ca4600dbd9d"
JIDEC_HEAD_417 = "70aa3d96221d4c250f3b5150eccfad9a60ca94a364408eb64d3ab10686aeb9e4"
# What VLC-1 1.4.12-draft's --expect-prefix-head must give each case, written before grading (the grader below must
# agree). matched_at is a length in records: 242 is entry 281.
INTENDED = {"P1": ("pass", 242), "P2": ("pass", 242), "P3": ("pass", 242), "F1": ("fail", "no prefix"), "F2": ("fail", "no prefix"),
            "F3": ("fail", "truncated"), "F4": ("fail", "no prefix"), "F5": ("fail", "no prefix"), "F6": ("fail", "no prefix")}


ADAPTER = "adapters/invinoveritas-ledger-live.json"

def sha(s):
    return hashlib.sha256(s.encode("utf-8") if isinstance(s, str) else s).hexdigest()


def link(content_hash, prev):
    return sha(content_hash + "|" + prev)


GENESIS = sha(GENESIS_TEXT)

# ---------------------------------------------------------------- BIP-340 and NIP-01 (verification only)
# Copied from make_fixtures.py of examples/third-party/jidec-ledger-chained-held-n417 (vlc-1 commit fa98422d), which
# takes them from tools/peer_head/peer_head.py in horizon-shield (MIT), as BIP-340 and NIP-01 write them.
_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
      0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0] and a[1] != b[1]:
        return None
    if a == b:
        lam = 3 * a[0] * a[0] * pow(2 * a[1], _P - 2, _P) % _P
    else:
        lam = (b[1] - a[1]) * pow(b[0] - a[0], _P - 2, _P) % _P
    x = (lam * lam - a[0] - b[0]) % _P
    return (x, (lam * (a[0] - x) - a[1]) % _P)


def _mul(pt, k):
    r = None
    for i in range(256):
        if (k >> i) & 1:
            r = _add(r, pt)
        pt = _add(pt, pt)
    return r


def _tagged(tag, msg):
    t = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(t + t + msg).digest()


def _lift_x(x):
    if x >= _P:
        return None
    c = (pow(x, 3, _P) + 7) % _P
    y = pow(c, (_P + 1) // 4, _P)
    if y * y % _P != c:
        return None
    return (x, y if y % 2 == 0 else _P - y)


def bip340_verify(msg, pubkey, sig):
    if len(msg) != 32 or len(pubkey) != 32 or len(sig) != 64:
        return False
    pt = _lift_x(int.from_bytes(pubkey, "big"))
    r = int.from_bytes(sig[:32], "big")
    s = int.from_bytes(sig[32:], "big")
    if pt is None or r >= _P or s >= _N:
        return False
    e = int.from_bytes(_tagged("BIP0340/challenge", sig[:32] + pubkey + msg), "big") % _N
    big_r = _add(_mul(_G, s), _mul(pt, _N - e))
    return big_r is not None and big_r[1] % 2 == 0 and big_r[0] == r


_BS = chr(92)
_ESC = {0x0A: _BS + "n", 0x22: _BS + '"', 0x5C: _BS + _BS, 0x0D: _BS + "r", 0x09: _BS + "t", 0x08: _BS + "b",
        0x0C: _BS + "f"}


def _s(x):
    return '"' + "".join(_ESC.get(ord(c), c) for c in x) + '"'


def nip01_id(ev):
    tags = "[" + ",".join("[" + ",".join(_s(v) for v in t) + "]" for t in ev["tags"]) + "]"
    s = "[0," + _s(ev["pubkey"]) + "," + str(ev["created_at"]) + "," + str(ev["kind"]) + "," + tags + "," \
        + _s(ev["content"]) + "]"
    return sha(s)


# ---------------------------------------------------------------- the held event, from JIDEC ledger entry 423

def held_event(entry423_bytes):
    d = json.loads(entry423_bytes)
    rc = d["record_canonical"]
    checked = []
    if sha(rc) != d["claim_sha256"]:
        raise SystemExit("entry 423: record_canonical does not hash to claim_sha256")
    checked.append("entry 423's record_canonical hashes to its claim_sha256 (%s)" % d["claim_sha256"])
    rec = json.loads(rc)
    heads = [h for h in rec["heads"] if h.get("peer") == "invinoveritas" and h.get("entry") == HELD_N]
    if len(heads) != 1:
        raise SystemExit("entry 423 does not hold exactly one invinoveritas head for entry %d" % HELD_N)
    h = heads[0]
    raw = h["event"]
    if sha(raw) != h["event_sha256"] or h["event_sha256"] != EVENT_SHA256:
        raise SystemExit("the event bytes in entry 423 do not hash to %s" % EVENT_SHA256)
    checked.append("the event bytes in entry 423 hash to event_sha256 %s" % EVENT_SHA256)
    ev = json.loads(raw)
    if sorted(ev) != ["content", "created_at", "id", "kind", "pubkey", "sig", "tags"]:
        raise SystemExit("the event does not have exactly the seven NIP-01 fields")
    checked.append("seven NIP-01 fields")
    if nip01_id(ev) != ev["id"] or ev["id"] != EVENT_ID:
        raise SystemExit("the event's id is not the SHA-256 of its NIP-01 serialization")
    checked.append("id %s = SHA-256 of the NIP-01 serialization" % EVENT_ID)
    if ev["pubkey"] != SIGNER or not bip340_verify(bytes.fromhex(ev["id"]), bytes.fromhex(ev["pubkey"]), bytes.fromhex(ev["sig"])):
        raise SystemExit("the event's BIP-340 signature does not verify against %s" % SIGNER)
    checked.append("BIP-340 signature verifies against %s" % SIGNER)
    bad_sig = ev["sig"][:-1] + ("0" if ev["sig"][-1] != "0" else "1")
    if bip340_verify(bytes.fromhex(ev["id"]), bytes.fromhex(ev["pubkey"]), bytes.fromhex(bad_sig)):
        raise SystemExit("a changed signature verified: the BIP-340 code is wrong")
    checked.append("a signature with its last hex digit changed does not verify")
    if ev["kind"] != 30078 or ["schema", HEAD_SCHEMA] not in ev["tags"]:
        raise SystemExit("the event is not a kind 30078 %s" % HEAD_SCHEMA)
    checked.append("kind 30078, tag schema %s" % HEAD_SCHEMA)
    c = json.loads(ev["content"])
    if (c.get("schema"), c.get("chain"), c.get("entry"), c.get("head_hash")) != (HEAD_SCHEMA, CHAIN_NAME, HELD_N, HELD_HEAD):
        raise SystemExit("the event's content is not the head %s at entry %d of %s" % (HELD_HEAD, HELD_N, CHAIN_NAME))
    if link(c["content_hash"], c["prev_head_hash"]) != c["head_hash"]:
        raise SystemExit("the event's head_hash does not recompute from its content_hash and prev_head_hash")
    checked.append("content: entry 281, head_hash recomputes as sha256(content_hash|prev_head_hash)")
    if (h["head_hash"], h["prev_head_hash"], h["entry"]) != (c["head_hash"], c["prev_head_hash"], c["entry"]):
        raise SystemExit("entry 423's own fields disagree with the event's content")
    return {"event_id": ev["id"], "event_sha256": EVENT_SHA256, "event_bytes": len(raw.encode("utf-8")), "signer": SIGNER,
            "created_at": ev["created_at"], "kind": ev["kind"], "schema_tag": HEAD_SCHEMA, "chain": c["chain"], "entry": c["entry"],
            "content_hash": c["content_hash"], "prev_head_hash": c["prev_head_hash"], "head_hash": c["head_hash"],
            "held_in": "JIDEC ledger entry 423 (%s), record_canonical.heads[0].event; claim_sha256 %s; anchored to Bitcoin block %s"
                       % (ENTRY423_URL, d["claim_sha256"], d.get("bitcoin_block")),
            "relays_as_entry_423_records": h["served_by"], "taken_from_relays_at": h["taken_at"], "checked": checked}, raw


# ---------------------------------------------------------------- the export

def chain_rows(base_bytes):
    """export-303.jsonl -> rows. Each line must be exactly the shape dump() writes."""
    rows = []
    for line in base_bytes.decode("utf-8").splitlines():
        r = json.loads(line)
        if list(r) != ["class", "entry", "content_hash", "prev_head_hash", "head_hash"] or r["class"] != "ledger-entry":
            raise SystemExit("%s: a row is not {class, entry, content_hash, prev_head_hash, head_hash}" % BASE)
        rows.append(r)
    if dump(rows) != base_bytes:
        raise SystemExit("%s does not re-serialize to the same bytes" % BASE)
    return rows


def dump(rows):
    return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode("utf-8")


def walk(rows):
    """Recompute the chain from the genesis. -> (list of problems, {entry: recomputed head})"""
    probs, prev, heads = [], GENESIS, {}
    for i, r in enumerate(rows):
        if r["entry"] != FIRST + i:
            probs.append("entry %s is not %d (order or gap)" % (r["entry"], FIRST + i))
        if r["prev_head_hash"] != prev:
            probs.append("entry %s: prev_head_hash is not the recomputed head of the entry before" % r["entry"])
        h = link(r["content_hash"], prev)
        if h != r["head_hash"]:
            probs.append("entry %s: head_hash does not recompute" % r["entry"])
        heads[r["entry"]] = h
        prev = h
    return probs, heads


def rewritten(rows, at):
    out, prev = [], None
    for r in rows:
        r = dict(r)
        if r["entry"] == at:
            r["content_hash"] = sha("vlc37 reverse fixture: entry %d given another content (not a real record)" % at)
        if r["entry"] >= at:
            r["prev_head_hash"] = prev
            r["head_hash"] = link(r["content_hash"], prev)
        prev = r["head_hash"]
        out.append(r)
    return out


def no_prefix(value, n=None):
    where = "at length %d" % n if n is not None else "at any length"
    return ("no prefix produces the held value %s... %s: the log was rewritten at or below the held length, or it is "
            "a different log" % (value[:16], where))


def truncated(n, total):
    return "truncated below the held length: the value was held at length %d and the export holds %d record(s)" % (
        n, total)


def grade(rows, value, n):
    """--expect-prefix-head HEX[@N] as VLC-1 1.4.12-draft defines it, for a head-only chain. N is a length in records:
    the held value must be the running head after exactly N rows, or, without N, after some prefix (the longest one
    that gives it). The chain starts at entry 40, so length L ends at entry L + 39. The failure sentences are the ones
    the checker prints for VLC-L1-1."""
    probs, heads = walk(rows)
    if probs:
        return {"result": "fail", "failure": "the chain itself does not recompute: " + probs[0]}
    total = len(rows)
    by_len = [heads[r["entry"]] for r in rows]
    if n is not None:
        if n > total:
            return {"result": "fail", "failure": truncated(n, total)}
        hit = n if by_len[n - 1] == value else None
    else:
        hit = next((k for k in range(total, 0, -1) if by_len[k - 1] == value), None)
    if hit is None:
        return {"result": "fail", "failure": no_prefix(value, n)}
    entries = "entries %d to %d are anchored by the held value" % (FIRST, FIRST + hit - 1)
    if hit < total:
        entries += "; entries %d to %d are chain-consistent only" % (FIRST + hit, FIRST + total - 1)
    return {"result": "pass", "matched_at": hit, "anchored_by_held_value": [1, hit],
            "chain_consistent_only": [hit + 1, total] if hit < total else None, "entries": entries}


# ---------------------------------------------------------------- build

def build():
    base_bytes = open(os.path.join(HERE, BASE), "rb").read()
    if sha(base_bytes) != BASE_SHA256:
        raise SystemExit("%s is not the file cut on 2026-12-03 (sha256 %s)" % (BASE, BASE_SHA256))
    e423 = open(os.path.join(HERE, "held", "jidec-entry-423.json"), "rb").read()
    held, raw_event = held_event(e423)
    rows = chain_rows(base_bytes)
    probs, heads = walk(rows)
    if probs:
        raise SystemExit("the captured export does not recompute: %s" % probs[:3])
    if heads.get(HELD_N) != HELD_HEAD or heads[HELD_N] != held["head_hash"]:
        raise SystemExit("the export's head at entry %d is not the held head" % HELD_N)
    last = rows[-1]["entry"]
    if rows[0]["entry"] != FIRST or rows[0]["prev_head_hash"] != GENESIS or len(rows) != last - FIRST + 1:
        raise SystemExit("%s does not start at entry 40 on the genesis, or has a gap" % BASE)
    base = "export-%d.jsonl" % last
    if base != BASE:
        raise SystemExit("the base export ends at %d, not at the file name's number" % last)
    r_at = rewritten(rows, HELD_N)
    r_after = rewritten(rows, HELD_N + 1)
    short = [r for r in rows if r["entry"] <= HELD_N - 1]
    files = {"export-%d-rewritten-at-%d.jsonl" % (last, HELD_N): dump(r_at),
             "export-%d-rewritten-at-%d.jsonl" % (last, HELD_N + 1): dump(r_after), "export-%d.jsonl" % (HELD_N - 1): dump(short),
             "held/head-281-event.json": raw_event.encode("utf-8")}
    fork = walk(r_at)[1][HELD_N]
    values = {
        "head_281": {"value": HELD_HEAD, "at": HELD_LEN, "entry": HELD_N, "form": "head",
                     "from": "invinoveritas's signed head event %s for its entry 281, as JIDEC ledger entry 423 holds it (held/head-281-event.json)" % EVENT_ID},
        "fork_head_281": {"value": fork, "at": HELD_LEN, "entry": HELD_N, "form": "head",
                          "from": "the head at entry 281 of %s: a fork no prefix of %s produces (made here, nobody signed it)" % ("export-%d-rewritten-at-%d.jsonl" % (last, HELD_N), base)},
        "other_log_head": {"value": JIDEC_HEAD_417, "at": None, "form": "head",
                           "from": "the JIDEC ledger's running head after 417 entries, as invinoveritas's signed witnessed_claim event f548a0e4... holds it (the value of the first direction): a value from another log"}}
    held_doc = {"schema": "vlc37-held-values-v0", "listing": LISTING, "held_head_281": HELD_HEAD, "event": held, "values": values}
    files["held/held.json"] = (json.dumps(held_doc, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    ra = "export-%d-rewritten-at-%d.jsonl" % (last, HELD_N)
    rb = "export-%d-rewritten-at-%d.jsonl" % (last, HELD_N + 1)
    sh = "export-%d.jsonl" % (HELD_N - 1)
    spec = [("P1", base, "head_281", True), ("P2", base, "head_281", False), ("P3", rb, "head_281", True),
            ("F1", ra, "head_281", True), ("F2", ra, "head_281", False), ("F3", sh, "head_281", True),
            ("F4", sh, "head_281", False), ("F5", base, "fork_head_281", True), ("F6", base, "other_log_head", False)]
    rows_of = {base: rows, ra: r_at, rb: r_after, sh: short}
    cases = []
    for cid, ex, hv, with_at in spec:
        v = values[hv]
        at = v["at"] if with_at else None
        g = grade(rows_of[ex], v["value"], at)
        c = {"id": cid, "export": ex, "listing_url": EXPORT_URL, "listing_taken_at": EXPORT_TAKEN_AT, "listing_bytes": EXPORT_BYTES,
             "listing_sha256": EXPORT_SHA256, "held_head_281": HELD_HEAD,
             "held": hv, "arg": v["value"] + ("@%d" % at if at is not None else ""), "expect": g["result"]}
        want = INTENDED[cid]
        if g["result"] != want[0] or (want[0] == "pass" and g.get("matched_at") != want[1]) or \
                (want[0] == "fail" and not g["failure"].startswith(want[1])):
            raise SystemExit("case %s: the grader gives %s, the design says %s" % (cid, g, want))
        c.update({k: x for k, x in g.items() if k != "result" and x is not None})
        c["adapter"] = ADAPTER
        cases.append(c)
    expected = {"schema": "vlc37-expected-v0", "direction": "invinoveritas's export graded against its own head 281 as JIDEC ledger entry 423 holds it",
                "adapters": "every case names %s (sha256-hex-join; integrity.ordinal is not available for it, SPEC 4.1)" % ADAPTER,
                "listing": LISTING, "held_head_281": HELD_HEAD,
                "option": "--expect-prefix-head HEX[@N] (VLC-1 1.4.12-draft, EXT-036, issue 37). N is a length in records.",
                "entry_numbers": "the chain starts at entry 40, so length L ends at entry L + 39: the head at entry 281 is the running head at length 242, the N these cases pass",
                "rows": "%s: one row per chained entry of the listing, {class: ledger-entry, entry, content_hash, prev_head_hash, head_hash} from its chain block; entry 40's prev_head_hash_note is not in the row" % BASE,
                "chain_rule": "head_hash = sha256(content_hash + '|' + prev_head_hash); entry 40 links to sha256('%s')" % GENESIS_TEXT,
                "cases": cases,
                "run": "every case was run as written with conformance.py 1.4.12-draft at a3fa8c2 under %s: every verdict, matched_at, anchored_by_held_value and chain_consistent_only is as stated here, and each failure is the sentence the checker prints for VLC-L1-1. The prefix verdict is VLC-L1-1's. With or without the option, every export grades structural L0 on VLC-L1-3, because the rows carry no chain-head record." % ADAPTER}
    files["EXPECTED.json"] = (json.dumps(expected, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    return files, {"rows": len(rows), "first": rows[0]["entry"], "last": last, "fork_head_281": fork}


def main(argv):
    if argv[:1] == ["--build"]:
        files, info = build()
        for name, b in files.items():
            p = os.path.join(HERE, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(b)
        print(json.dumps(info))
        return 0
    if argv[:1] == ["--check"]:
        files, info = build()
        bad = 0
        for name, b in sorted(files.items()):
            p = os.path.join(HERE, name)
            same = os.path.exists(p) and open(p, "rb").read() == b
            bad += not same
            print("%s %s" % ("same" if same else "DIFFERENT", name))
        exp = json.loads(files["EXPECTED.json"])
        for c in exp["cases"]:
            print("%s %s %s -> %s%s" % (c["id"], c["export"], c["arg"][:16] + "…" + c["arg"][-5:], c["expect"],
                                        (" matched at %s" % c["matched_at"]) if "matched_at" in c else (": " + c.get("failure", ""))))
        print("CHECK_OK" if not bad else "CHECK_NG %d" % bad)
        return 0 if not bad else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
