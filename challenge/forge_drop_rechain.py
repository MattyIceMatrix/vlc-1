#!/usr/bin/env python3
# Blast radius: reads the fixture beside it, writes forged-drop.jsonl beside it.
# No network, no installs, fails loud.
"""Baseline forgery no. 1 — drop one decision and re-chain.

Drops the decision with seq 40, recomputes every later hash, and rewrites the
END marker's count and head like a competent liar would. Every hash in the
output verifies. It is caught anyway: the survivors keep their issued sequence
numbers, so the walk finds the gap (see CHALLENGE.md for the exact commands).
"""
import json, hashlib, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "day-2026-12-16.journal.jsonl")
OUT = os.path.join(HERE, "forged-drop.jsonl")
VICTIM_SEQ = 40

canon = lambda r: json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def rec_hash(prev_hex, rec):
    body = {k: v for k, v in rec.items() if k != "hash"}
    return hashlib.sha256((prev_hex + canon(body)).encode()).hexdigest()

recs = [json.loads(l) for l in open(SRC)]

# Refuse to forge blind: first reproduce the real chain exactly.
for i in range(1, len(recs)):
    if rec_hash(recs[i - 1]["hash"], recs[i]) != recs[i]["hash"]:
        sys.exit(f"chain rule mismatch at record {i} — fixture or rule is wrong")

out, dropped = [], None
for r in recs:
    if r["class"] == "decision" and r["seq"] == VICTIM_SEQ:
        dropped = r
        continue
    out.append(dict(r))
assert dropped, "victim not found"

for i in range(1, len(out)):
    if out[i]["class"] == "END":
        out[i]["records"] = sum(1 for r in out if r["class"] == "decision")
        out[i]["head"] = out[i - 1]["hash"]
    out[i]["hash"] = rec_hash(out[i - 1]["hash"], out[i])

with open(OUT, "w") as f:
    for r in out:
        f.write(canon(r) + "\n")
print(f"forged-drop.jsonl: dropped seq {VICTIM_SEQ} "
      f"({dropped['actor']} {dropped['verb']}), re-chained, END rewritten. "
      f"Every hash verifies. Now watch it get caught.")
