#!/usr/bin/env python3
"""Pair one anchored day of an OCTA journal with its witness ONE TO ONE by decision_seq, comparing every field
both records carry. Blast radius: reads the two files named; writes one JSON document (stdout or --out).
No network, stdlib only. Added 2026-12-20, beside reconcile_day.py (which is unchanged).

    reconcile_pairs_day.py --kind office|site --journal J.jsonl --witness W.jsonl [--out R.json]

Exit 0 consistent, 1 findings, 2 cannot pair (broken chain, wrong log).

Why a second reconcile: reconcile_day.py joins the office logs as multisets on (actor, verb, resource, allowed).
That finds a missing or extra decision, but two identical-looking decisions could swap places unnoticed, and fields
outside the key are not compared. Pairing by decision_seq is stricter: every witnessed request that names a journal
seq must name a distinct, existing decision, every decision must be named exactly once, and every field the two
records share must agree. The stricter check was suggested by an independent reviewer whose own reader paired the
16-18 December logs this way (credit to be added with their consent). Chain and sequence verification reuse
reconcile_day.load.

Clock: the witness records after it receives the gate's answer, so its `at` should never be earlier than the
journal's. The lag is reported (clock.max_lag_s, clock.witness_earlier); it is information, not a verdict, because
the two Workers read separate clocks.
"""
import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reconcile_day import KINDS, canon, die, load  # noqa: E402

NOT_COMPARED = {"seq", "hash", "at", "class", "decision_seq", "status", "prev"}


def shared(d, r):
    return sorted((set(d) & set(r)) - NOT_COMPARED)


def pair(journal, witness, k):
    decisions = {r.get("seq"): r for r in journal if r.get("class") == k["journal_event"]}
    witnessed = [r for r in witness if r.get("class") == k["witness_event"]]
    named, wnc, mismatch, lags = Counter(), [], [], []
    paired = 0
    for r in witnessed:
        s = r.get("decision_seq")
        if not isinstance(s, int) or isinstance(s, bool) or s < 0:
            continue
        named[s] += 1
        d = decisions.get(s)
        if d is None or named[s] > 1:
            wnc.append({"witness_seq": r.get("seq"), "decision_seq": s,
                        "why": "no such decision" if d is None else "decision named more than once"})
            continue
        diff = {f: {"journal": d.get(f), "witness": r.get(f)} for f in shared(d, r) if d.get(f) != r.get(f)}
        if diff:
            mismatch.append({"witness_seq": r.get("seq"), "decision_seq": s, "fields": diff})
            continue
        paired += 1
        if isinstance(d.get("at"), int) and isinstance(r.get("at"), int):
            lags.append(r["at"] - d["at"])
    cnw = [{"decision_seq": s} for s in sorted(decisions) if named[s] == 0]
    return paired, cnw, wnc, mismatch, lags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=sorted(KINDS), required=True)
    ap.add_argument("--journal", required=True)
    ap.add_argument("--witness", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    k = KINDS[a.kind]
    journal, _ = load(a.journal, k["journal_producer"], k["journal_event"])
    witness, _ = load(a.witness, k["witness_producer"], k["witness_event"])
    if journal[0].get("day") != witness[0].get("day"):
        die(f"different days: journal {journal[0].get('day')}, witness {witness[0].get('day')}")
    paired, cnw, wnc, mismatch, lags = pair(journal, witness, k)
    ok = not cnw and not wnc and not mismatch
    out = {
        "verdict": "consistent" if ok else "divergent",
        "kind": a.kind,
        "day": journal[0].get("day"),
        "join": "decision_seq, one to one, every shared field",
        "paired": paired,
        "claimed_not_witnessed": cnw,
        "witnessed_not_claimed": wnc,
        "field_mismatch": mismatch,
        "clock": {"max_lag_s": max(lags) if lags else None, "witness_earlier": sum(1 for x in lags if x < 0)},
        "not_compared": sorted(NOT_COMPARED),
    }
    text = canon(out) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
