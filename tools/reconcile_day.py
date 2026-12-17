#!/usr/bin/env python3
"""Reconcile one anchored day of an OCTA journal against its witness, from the
public bytes alone. Blast radius: reads the two files named; writes one JSON
document (stdout or --out). No network, stdlib only. Added 2026-12-17.

    reconcile_day.py --kind office --journal J.jsonl --witness W.jsonl [--out R.json]
    reconcile_day.py --kind site   --journal J.jsonl --witness W.jsonl [--out R.json]

Exit 0 consistent, 1 findings, 2 cannot reconcile (broken chain, wrong log).

This is the public re-derivation of the producer's own tools
(enterprise/cloudflare/tools/reconcile_edge.py and reconcile_site.py in the
producer's repository), matching their documented semantics:

  Both chains verify first. First record: octa-chain.v2 roots in SHA-256 of
  the whole canonical EPOCH_START (minus its hash); a v1 day roots in
  SHA-256(policy_digest). Every later hash is SHA-256(prev_hex || canonical
  record minus hash). Event seq must be gapless; END must carry the chain's
  head and the event count.

  office: every witnessed request answered 200 must have produced exactly one
  decision with the same (actor, verb, resource, allowed), and every decision
  must have been witnessed — compared as multisets, both directions.
  site: every witnessed request answered 200 names, by decision_seq, exactly
  one journal decision agreeing on (method, route, size, admin_key_present,
  allowed), and every decision is named exactly once.

  claimed_not_witnessed   a decision no witnessed request produced
                          (made around the witness)
  witnessed_not_claimed   a witnessed answer the journal lacks or records
                          differently (suppressed or altered)

One deliberate omission: the producer's tools also REPLAY each decision
against the policy source. The policy is the producer's; a public reconcile
can check presence and agreement, not re-derive intent. The result says so.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter

KINDS = {
    "office": {
        "journal_producer": "octa-edge", "witness_producer": "octa-edge-witness",
        "journal_event": "decision", "witness_event": "REQUEST",
        "join": "multiset", "key": ("actor", "verb", "resource", "allowed"),
    },
    "site": {
        "journal_producer": "octa-edge-site", "witness_producer": "octa-witness-site",
        "journal_event": "request", "witness_event": "REQUEST",
        "join": "decision_seq", "key": ("method", "route", "size", "admin_key_present", "allowed"),
    },
}


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def die(msg):
    print(f"reconcile_day: {msg}", file=sys.stderr)
    sys.exit(2)


def load(path, producer, event_class):
    """Verify the chain and the event sequence; return (records, head)."""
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
        elif i == 1:
            want = sha(r.get("policy_digest", ""))
        else:
            want = sha(head + canon(r))
        if h != want:
            die(f"{path} line {i}: chain broken (stored {h}, recomputed {want})")
        if r.get("class") == event_class:
            if r.get("seq") != seq:
                die(f"{path} line {i}: sequence gap at seq {r.get('seq')}, expected {seq}")
            seq += 1
        if r.get("class") == "END" and (r.get("head") != head or r.get("records") != seq):
            die(f"{path}: END does not match the chain")
        head = h
        recs.append(r)
    if not recs or recs[0].get("class") != "EPOCH_START":
        die(f"{path}: no EPOCH_START")
    if recs[0].get("producer") != producer:
        die(f"{path}: producer {recs[0].get('producer')!r}, expected {producer!r}")
    if recs[-1].get("class") != "END":
        die(f"{path}: no END marker (reconcile the export, not the live log)")
    return recs, head


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=sorted(KINDS), required=True)
    ap.add_argument("--journal", required=True)
    ap.add_argument("--witness", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    k = KINDS[a.kind]
    key = lambda r: tuple(r.get(f) for f in k["key"])  # noqa: E731

    journal, j_head = load(a.journal, k["journal_producer"], k["journal_event"])
    witness, w_head = load(a.witness, k["witness_producer"], k["witness_event"])
    decisions = [r for r in journal if r.get("class") == k["journal_event"]]
    witnessed = [r for r in witness if r.get("class") == k["witness_event"]]
    answered = [r for r in witnessed if r.get("status") == 200]

    cnw, wnc = [], []
    if k["join"] == "multiset":
        dc, wc = Counter(map(key, decisions)), Counter(map(key, answered))
        for kk, n in (dc - wc).items():
            cnw.extend([{"decision": dict(zip(k["key"], kk))}] * n)
        for kk, n in (wc - dc).items():
            wnc.extend([{"witnessed": dict(zip(k["key"], kk))}] * n)
    else:
        by_seq = {d.get("seq"): d for d in decisions}
        named = Counter()
        for r in answered:
            d = by_seq.get(r.get("decision_seq"))
            named[r.get("decision_seq")] += 1
            if d is None or key(d) != key(r) or named[r.get("decision_seq")] > 1:
                wnc.append({"witness_seq": r.get("seq"), "decision_seq": r.get("decision_seq"),
                            "witnessed": dict(zip(k["key"], key(r)))})
        for s, d in by_seq.items():
            if named.get(s, 0) == 0:
                cnw.append({"decision_seq": s, "decision": dict(zip(k["key"], key(d)))})

    day = journal[0].get("day")
    result = {
        "type": "octa-reconcile.v1",
        "kind": a.kind,
        "day": day,
        "chain": journal[0].get("chain", "octa-chain.v1"),
        "journal_head": j_head,
        "witness_head": w_head,
        "decisions": len(decisions),
        "witnessed": len(witnessed),
        "witnessed_answered_200": len(answered),
        "claimed_not_witnessed": cnw,
        "witnessed_not_claimed": wnc,
        "result": "consistent" if not cnw and not wnc else "findings",
        "scope": {
            "compared": f"every journal {k['journal_event']} of the day against every witness "
                        f"{k['witness_event']} answered 200, join {k['join']} on {list(k['key'])}",
            "not_compared": "policy replay: the producer's own reconcile tools also replay each "
                            "decision against the policy source; a public reconcile checks presence "
                            "and agreement between the two logs, not the policy's intent",
        },
    }
    text = json.dumps(result, indent=2, sort_keys=False) + "\n"
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    sys.exit(0 if result["result"] == "consistent" else 1)


if __name__ == "__main__":
    main()
