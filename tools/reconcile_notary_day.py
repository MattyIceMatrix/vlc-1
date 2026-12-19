#!/usr/bin/env python3
"""Public twin of the producer's tools/reconcile_notary.py (moore-labs enterprise/cloudflare): reconcile one anchored
day of OCTA Bot Gate's journal against octa-witness's notarized copy, from the public bytes alone. Added 2026-12-20.
Blast radius: reads the two files named; prints one JSON document to stdout. No network, stdlib only.

    reconcile_notary_day.py <gate> <notary-day.jsonl> <gate-journal-day.jsonl> [out.json]   exit 0 consistent, 1 findings, 2 cannot

Both chains are verified first (same checks as tools/reconcile_day.py). Every journal decision must have exactly one notarized
copy naming its seq, carrying its hash and its fields unchanged; every copy must match a journal decision.
  notary_missing     a journal decision with no copy (the copy was never delivered: the gate answered anyway)
  copy_mismatch      a copy whose hash or fields differ from the journal record now (edited after the fact)
  copy_unmatched     a copy naming a seq the journal no longer has (deleted), or named twice
What this cannot show: a gate that wrote the same lie into its journal and its copy. The notary is a second copy
kept by someone else, not an observation of the request.
"""
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from reconcile_day import canon, die, sha  # noqa: E402

GATES = {"botgate": ("octa-botgate",)}   # producer; its event classes are everything not structural
STRUCTURAL = {"EPOCH_START", "COVERAGE", "POLICY", "END"}
CHAIN_FIELDS = {"seq", "hash", "at"}   # added by the chain; a gate record's "class" is its own field, compared


def load(path, producer, is_event):
    """reconcile_edge.load's chain checks, keeping each record's hash, with events chosen by a predicate
    (a gate journal's events carry the gate's own classes, such as verified_trusted or unknown)."""
    recs, head, seq = [], None, 0
    try:
        lines = [l for l in open(path, encoding="utf-8") if l.strip()]
    except OSError as e:
        die(f"{path}: {e}")
    for i, line in enumerate(lines, 1):
        r = json.loads(line)
        h = r.pop("hash", None)
        if i == 1 and r.get("chain") == "octa-chain.v2":
            want = sha(canon(r))
        else:
            want = sha(r.get("policy_digest", "")) if i == 1 else sha(head + canon(r))
        if h != want:
            die(f"{path} line {i}: chain broken")
        if is_event(r):
            if r.get("seq") != seq:
                die(f"{path} line {i}: sequence gap")
            seq += 1
        if r.get("class") == "END" and (r.get("head") != head or r.get("records") != seq):
            die(f"{path}: END does not match the chain")
        head = h
        recs.append(dict(r, hash=h))
    if not recs or recs[0].get("class") != "EPOCH_START" or recs[0].get("producer") != producer:
        die(f"{path}: not a {producer} log")
    if recs[-1].get("class") != "END":
        die(f"{path}: no END marker (export it, do not copy the live log)")
    return recs


def reconcile(gate, notary, journal):
    if notary[0].get("day") != journal[0].get("day"):
        die(f"different days: notary {notary[0].get('day')}, journal {journal[0].get('day')}")
    decisions = {r["seq"]: r for r in journal if r.get("class") not in STRUCTURAL}
    copies = [r for r in notary if r.get("class") == "NOTARIZED"]
    named, mismatch, unmatched = Counter(), [], []
    for c in copies:
        s = c.get("gate_seq")
        named[s] += 1
        d = decisions.get(s)
        if d is None or named[s] > 1 or c.get("gate_day") != journal[0].get("day"):
            unmatched.append({"notary_seq": c.get("seq"), "gate_seq": s})
            continue
        fields = canon({k: v for k, v in d.items() if k not in CHAIN_FIELDS})
        if c.get("gate_hash") != d.get("hash") or c.get("record") != fields:
            mismatch.append({"notary_seq": c.get("seq"), "gate_seq": s,
                             "hash_matches": c.get("gate_hash") == d.get("hash"), "fields_match": c.get("record") == fields})
    missing = [s for s in sorted(decisions) if named[s] == 0]
    ok = not missing and not mismatch and not unmatched
    return ok, {
        "verdict": "consistent" if ok else "divergent",
        "gate": gate, "day": journal[0].get("day"),
        "journal_decisions": len(decisions), "notarized_copies": len(copies),
        "notary_missing": missing, "copy_mismatch": mismatch, "copy_unmatched": unmatched,
        "scope": "every decision in the gate's journal for the day against every notarized copy, paired by gate seq on "
                 "hash and fields; a gate that lies identically in both is not detectable here",
    }


def main(argv):
    if len(argv) not in (4, 5) or argv[1] not in GATES:
        die(f"usage: reconcile_notary_day.py <{'|'.join(GATES)}> <notary-day.jsonl> <gate-journal-day.jsonl>")
    gate = argv[1]
    journal = load(argv[3], GATES[gate][0], lambda r: r.get("class") not in STRUCTURAL)
    notary = load(argv[2], f"octa-notary-{gate}", lambda r: r.get("class") == "NOTARIZED")
    ok, out = reconcile(gate, notary, journal)
    if len(argv) == 5:
        with open(argv[4], "w", encoding="utf-8") as f:
            f.write(canon(out) + "\n")
    else:
        print(canon(out))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
