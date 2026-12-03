#!/usr/bin/env python3
"""Controls for integrity.ordinal (1.4.10-draft, EXT-035).

Built from ../jidec-ledger-chained-n65.jsonl with the ledger's own recipe.
Standard library only.

    python3 -I -B make_cases.py --check    rebuild in memory, compare byte for byte
    python3 -I -B make_cases.py --write    write the three derived files

  without-40.jsonl     entry 40 removed; 41..65 keep their n, are re-linked, and
                       the marker is re-derived for n 65. Every link recomputes.
                       The lazy forgery: the ordinal walk catches it.
  renumbered-64.jsonl  entry 40 removed; the survivors are renumbered 40..64 and
                       re-linked, marker for n 64. A clean chain AND a clean
                       sequence. The careful forgery: the ordinal walk does NOT
                       catch it, and the case is here so nobody thinks it does.
                       Only the genuine head, held from outside, fails it.
  repeated-40.jsonl    entry 40 delivered twice (the second re-linked), later
                       entries re-linked keeping their n, marker for n 65.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "..", "jidec-ledger-chained-n65.jsonl")
ZERO = "0" * 64
GONE = 40


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def dump(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=True)


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def entry_hash(e, prev):
    body = {"n": e["n"], "claim_sha256": e["claim_sha256"], "prev_entry_sha256": prev}
    for k in ("schema", "created_at"):
        if isinstance(e.get(k), str):
            body[k] = e[k]
    return sha(canon(body))


def marker(template, n, head):
    m = dict(template)
    m["n"], m["head"], m["prev_entry_sha256"] = n, head, head
    m["entry_sha256"] = sha(canon({"n": n, "schema": m["schema"], "prev_entry_sha256": head, "head": head}))
    return m


def build():
    raw = open(BASE, "rb").read()
    lines = raw[:-1].split(b"\n")
    rows = [json.loads(l) for l in lines]
    entries, mk = rows[:-1], rows[-1]
    # the recipe must reproduce the honest bytes before it is used to forge any
    prev = ZERO
    for i, e in enumerate(entries):
        assert e["entry_sha256"] == entry_hash(e, prev) and dump(e).encode() == lines[i], "recipe"
        prev = e["entry_sha256"]
    assert dump(marker(mk, mk["n"], prev)).encode() == lines[-1], "marker recipe"

    def relink(seq, renumber):
        out, prev, n = [], ZERO, 0
        for src, e in seq:
            n += 1
            e2 = dict(e)
            if renumber:
                e2["n"] = n
            if e2["n"] != e["n"] or e.get("prev_entry_sha256") != prev:
                e2["prev_entry_sha256"] = prev
                e2["entry_sha256"] = entry_hash(e2, prev)
                out.append(dump(e2).encode())
            else:
                out.append(src)
            prev = e2["entry_sha256"]
            last_n = e2["n"]
        out.append(dump(marker(mk, last_n, prev)).encode())
        return b"\n".join(out) + b"\n"

    pairs = list(zip(lines, entries))
    kept = [p for p in pairs if p[1]["n"] != GONE]
    twice = pairs[:GONE] + [pairs[GONE - 1]] + pairs[GONE:]
    return {"without-40.jsonl": relink(kept, False),
            "renumbered-64.jsonl": relink(kept, True),
            "repeated-40.jsonl": relink(twice, False)}


def main():
    files = build()
    if "--write" in sys.argv:
        for name, data in files.items():
            open(os.path.join(HERE, name), "wb").write(data)
        print("wrote", ", ".join(sorted(files)))
        return 0
    bad = [n for n, d in files.items()
           if not os.path.exists(os.path.join(HERE, n)) or open(os.path.join(HERE, n), "rb").read() != d]
    print("CASES OK" if not bad else "differs: " + ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
