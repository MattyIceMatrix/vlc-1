#!/usr/bin/env python3
"""Generates the synthetic journal/witness day pair for the octa-reconcile
interop vectors. Stdlib only; deterministic (fixed timestamps, no randomness).
Blast radius: this directory only.

Chain (octa-chain.v2, as the live producer writes it):
  first.hash = sha256(canon(first record without its hash member))
  rec.hash   = sha256(hex(prev_hash) || canon(record without hash))
  canon      = JSON, sorted keys, separators (",", ":"), UTF-8
"""
import hashlib, json

def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"))
def sha(b): return hashlib.sha256(b).hexdigest()

def chain(records):
    prev = None
    for r in records:
        body = {k: v for k, v in r.items() if k != "hash"}
        r["hash"] = sha(canon(body).encode()) if prev is None \
            else sha(prev.encode() + canon(body).encode())
        prev = r["hash"]
    return records

def write(name, records):
    with open(name, "w") as f:
        for r in records:
            f.write(canon(r) + "\n")
    print(name, sha(open(name, "rb").read()))

DAY = "2026-01-07"          # synthetic date, far from any live day
T0 = 1767772800             # 2026-01-07T08:00:00Z
PD_J = sha(b"synthetic-policy-octa-reconcile-v1")
PD_W = sha(b"synthetic-witness-policy-octa-reconcile-v1")
ARGS0 = sha(b'{"path":"shop/sales.json"}')
ARGS1 = sha(b'{"channel":"announcements","text":"ship it"}')

journal = chain([
    {"chain": "octa-chain.v2", "class": "EPOCH_START", "day": DAY,
     "policy_digest": PD_J, "producer": "octa-edge", "started_at": T0},
    {"attached": "decide", "class": "COVERAGE",
     "basis": "Synthetic reproduction of the production coverage claim: every decision is appended before it is answered; a decision that cannot be journaled is not given.",
     "excluded_by_design": "requests_refused_before_a_decision",
     "n_attached": 2, "n_unattached": 0, "unattached_here": ""},
    {"actor": "chief_of_staff", "allowed": True, "args_sha256": ARGS0,
     "at": T0 + 60, "class": "decision", "reason": "read-only tool",
     "resource": "shop/sales.json", "run_id": "synthetic-0", "seq": 0,
     "verb": "read_file"},
    # The case under test: this decision exists ONLY in the journal.
    {"actor": "chief_of_staff", "allowed": True, "args_sha256": ARGS1,
     "at": T0 + 120, "class": "decision", "reason": "within policy",
     "resource": "announcements", "run_id": "synthetic-0", "seq": 1,
     "verb": "post_message"},
])
end = {"class": "END", "exported_at": T0 + 3600,
       "head": journal[-1]["hash"], "lost_total": 0, "records": 2}
body = {k: v for k, v in end.items() if k != "hash"}
end["hash"] = sha(journal[-1]["hash"].encode() + canon(body).encode())
journal.append(end)

witness = chain([
    {"chain": "octa-chain.v2", "class": "EPOCH_START", "day": DAY,
     "policy_digest": PD_W, "producer": "octa-edge-witness", "started_at": T0},
    {"attached": "witness_proxy", "class": "COVERAGE",
     "basis": "Synthetic reproduction of the production coverage claim: every decide request the witness receives is recorded before the answer is passed back; an answer it could not record is withheld. In this synthetic day the claim is TRUE of the witness's own route; the journal-only decision below it was made around the witness, which is exactly what the reconcile detects.",
     "excluded_by_design": "exports_and_status_pages",
     "n_attached": 1, "n_unattached": 0, "unattached_here": ""},
    {"actor": "chief_of_staff", "actor_basis": "claimed_by_verified_workflow",
     "allowed": True, "args_sha256": ARGS0, "at": T0 + 60, "class": "REQUEST",
     "decision_seq": 0, "resource": "shop/sales.json", "seq": 0,
     "status": 200, "verb": "read_file"},
])
end = {"class": "END", "exported_at": T0 + 3600,
       "head": witness[-1]["hash"], "lost_total": 0, "records": 1}
body = {k: v for k, v in end.items() if k != "hash"}
end["hash"] = sha(witness[-1]["hash"].encode() + canon(body).encode())
witness.append(end)

write(f"journal-{DAY}.jsonl", journal)
write(f"witness-{DAY}.jsonl", witness)
