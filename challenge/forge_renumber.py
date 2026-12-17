#!/usr/bin/env python3
# Blast radius: reads the fixture beside it, writes forged-renumber.jsonl beside it.
# No network, no installs, fails loud.
"""Baseline forgery no. 2 — the smarter liar.

Drops the decision with seq 40, renumbers the survivors 0..74 so the sequence
is gapless again, re-chains, and fixes the END marker. Clean sequence, clean
hashes, agreeing count. It is caught anyway: the independent witness saw the
dropped record, so reconciliation reports it as witnessed_not_claimed
(see CHALLENGE.md for the exact commands).
"""
import json, hashlib, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "day-2026-12-16.journal.jsonl")
OUT = os.path.join(HERE, "forged-renumber.jsonl")
VICTIM_SEQ = 40

canon = lambda r: json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def rec_hash(prev_hex, rec):
    body = {k: v for k, v in rec.items() if k != "hash"}
    return hashlib.sha256((prev_hex + canon(body)).encode()).hexdigest()

recs = [json.loads(l) for l in open(SRC)]
for i in range(1, len(recs)):
    if rec_hash(recs[i - 1]["hash"], recs[i]) != recs[i]["hash"]:
        sys.exit(f"chain rule mismatch at record {i} — fixture or rule is wrong")

out, n = [], 0
for r in recs:
    if r["class"] == "decision":
        if r["seq"] == VICTIM_SEQ:
            continue
        r = dict(r); r["seq"] = n; n += 1
    out.append(dict(r))

for i in range(1, len(out)):
    if out[i]["class"] == "END":
        out[i]["records"] = n
        out[i]["head"] = out[i - 1]["hash"]
    out[i]["hash"] = rec_hash(out[i - 1]["hash"], out[i])

with open(OUT, "w") as f:
    for r in out:
        f.write(canon(r) + "\n")
print(f"forged-renumber.jsonl: dropped seq {VICTIM_SEQ}, renumbered 0..{n-1}, "
      f"re-chained, END fixed. Gapless and verifying. The witness still saw "
      f"what you dropped.")
