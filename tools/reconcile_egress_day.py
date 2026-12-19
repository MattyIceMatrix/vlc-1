#!/usr/bin/env python3
"""Reconcile one anchored day of the OCTA Egress journal against octa-witness's egress record, from the public
bytes alone. Blast radius: reads the two files named; writes one JSON document (stdout or --out). No network,
stdlib only. Added 2026-12-19.

    reconcile_egress_day.py --journal egress.jsonl --witness egress-witness.jsonl [--out R.json]

Exit 0 consistent, 1 findings, 2 cannot reconcile (broken chain, wrong log).

The public re-derivation of the producer's tools/reconcile_egress.py (enterprise/cloudflare in the producer's
repository), with the same chain checks as tools/reconcile_day.py. Every witnessed request that Egress answered
with a journal seq (decision_seq >= 0) must name, by that seq, exactly one journal decision agreeing on
(method, host, url_sha256, body_sha256, allowed); every journal decision must be named exactly once.

  claimed_not_witnessed   a decision no witnessed request produced (Egress called around the witness)
  witnessed_not_claimed   a witnessed answer the journal lacks or records differently (suppressed or altered)

No replay: Egress's decision depends on the hourly count and approvals, recorded as outcomes, not inputs.
"""
import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reconcile_day import canon, load  # noqa: E402

KEY = ("method", "host", "url_sha256", "body_sha256", "allowed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--journal", required=True)
    ap.add_argument("--witness", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    key = lambda r: tuple(r.get(f) for f in KEY)  # noqa: E731
    journal, j_head = load(a.journal, "octa-egress", "egress")
    witness, w_head = load(a.witness, "octa-witness-egress", "REQUEST")
    if journal[0].get("day") != witness[0].get("day"):
        print(f"reconcile_egress_day: different days: {journal[0].get('day')} vs {witness[0].get('day')}", file=sys.stderr)
        return 2
    decisions = {r["seq"]: r for r in journal if r.get("class") == "egress"}
    witnessed = [r for r in witness if r.get("class") == "REQUEST"]
    named, wnc = Counter(), []
    for r in witnessed:
        s = r.get("decision_seq")
        if not isinstance(s, int) or s < 0:
            continue
        named[s] += 1
        d = decisions.get(s)
        if d is None or key(d) != key(r) or named[s] > 1:
            wnc.append({"witness_seq": r.get("seq"), "decision_seq": s, "witnessed": list(key(r)),
                        "journal": list(key(d)) if d else None})
    cnw = [{"seq": s, "decision": list(key(d))} for s, d in sorted(decisions.items()) if named[s] == 0]
    ok = not cnw and not wnc
    out = canon({
        "verdict": "consistent" if ok else "divergent",
        "day": journal[0].get("day"),
        "journal_head": j_head, "witness_head": w_head,
        "journal_decisions": len(decisions), "witnessed_requests": len(witnessed),
        "witnessed_decisions": sum(named.values()),
        "claimed_not_witnessed": cnw, "witnessed_not_claimed": wnc,
        "scope": "every Egress journal decision of the day against every witnessed request answered with a journal seq; "
                 "requests refused before a decision carry no seq and are not compared; no policy replay",
    })
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    else:
        print(out)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
