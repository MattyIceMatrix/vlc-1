#!/usr/bin/env python3
"""Recompute both chains, reconcile journal decisions against witness
records, and print one finding per decision. Stdlib only; read-only.

Vocabulary follows the AgentProto Q1 thread (16 Dec 2026) and the matched
regression in agorail-labs/agentproto-freshness-demo:

  lookup_verified      an independent witness record of this decision exists
                       and agrees on (actor, verb, resource, allowed, args)
  lookup_not_verified  no independent record; the journal's own claim is not
                       its own evidence. NEVER reported as "none_attempted":
                       absence of a witness record is not evidence that the
                       witness was skipped -- only that the claim rests on
                       the journal alone.

Exit 0 when findings match EXPECTED below; 1 otherwise; 2 on a broken chain.
"""
import hashlib, json, sys

DAY = "2026-01-07"
EXPECTED = {0: "lookup_verified", 1: "lookup_not_verified"}

def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"))
def sha(b): return hashlib.sha256(b).hexdigest()

def load_and_verify_chain(path):
    recs = [json.loads(l) for l in open(path) if l.strip()]
    prev = None
    for i, r in enumerate(recs):
        body = {k: v for k, v in r.items() if k != "hash"}
        want = sha(canon(body).encode()) if prev is None \
            else sha(prev.encode() + canon(body).encode())
        if r.get("hash") != want:
            print(f"BROKEN CHAIN: {path} record {i}: stored {r.get('hash')!r} != recomputed {want!r}")
            sys.exit(2)
        prev = r["hash"]
    return recs

journal = load_and_verify_chain(f"journal-{DAY}.jsonl")
witness = load_and_verify_chain(f"witness-{DAY}.jsonl")

requests = {r["decision_seq"]: r for r in witness if r.get("class") == "REQUEST"}
failures = 0
for d in (r for r in journal if r.get("class") == "decision"):
    w = requests.get(d["seq"])
    agree = w is not None and all(
        w.get(k) == d.get(k) for k in ("actor", "verb", "resource", "allowed", "args_sha256"))
    finding = "lookup_verified" if agree else "lookup_not_verified"
    assert finding != "none_attempted"  # by construction: the string is never produced
    status = "ok" if EXPECTED.get(d["seq"]) == finding else "UNEXPECTED"
    if status != "ok":
        failures += 1
    print(f"decision seq={d['seq']} verb={d['verb']:<12} -> {finding}  [{status}]")

print("both chains recomputed clean; findings",
      "match the vectors" if failures == 0 else "DIVERGE from the vectors")
sys.exit(0 if failures == 0 else 1)
