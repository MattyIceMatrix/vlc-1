#!/usr/bin/env python3
"""SYNTHETIC: was the agent still authorized when it acted? Added 2026-12-12.

Everything here is fabricated by this script, in the repository's generic application-layer shape
(adapters/generic-appjsonl.json). No real system produced these records. The scenario follows the
IETF SCITT "Trust Withdrawal" use case: a product's trust is declared, later withdrawn, and an agent
deploys the product the same day.

  one-chain.jsonl          declaration, deploy, withdrawal, deploy, all in one chain
                           -> first deploy AUTHORIZED_IN_ORDER, second AFTER_WITHDRAWAL
  registry.jsonl           a separate registry: declaration, two unrelated records, withdrawal
  agent-no-anchor.jsonl    the agent's own log, deploys carry no anchor          -> NO_VERDICT
  agent-anchor-before.jsonl anchor = registry state before the withdrawal
                           -> AUTHORIZED_AS_OF_ANCHOR, withdrawn 3 records later (the freshness question)
  agent-anchor-after.jsonl anchor = registry state that already holds the withdrawal
                           -> ACTED_AFTER_VISIBLE_WITHDRAWAL
  agent-anchor-forged.jsonl anchor that is no registry record's hash             -> NO_VERDICT
  registry-withdrawal-cut.jsonl the registry with its withdrawal cut out and the chain left broken
                           -> NO_VERDICT (below the floor) rather than a false "authorized"
  one-chain-timestamps-lie.jsonl the one-chain log with the second deploy's timestamp set BEFORE the
                           withdrawal's -> still AFTER_WITHDRAWAL: order comes from the chain, not ts

Run:  python3 examples/authorized-at-that-time/build_and_check.py
Blast radius: writes only into this example's own directory. No network.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import authorized_at as T  # noqa: E402

ADAPTER = os.path.join(REPO, "adapters", "generic-appjsonl.json")
ZERO = "0" * 64
PRODUCT = "product:acme-widget-4.2"


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def chain(bodies):
    """h_i = SHA256(h_{i-1} hex || canon(body)) from the all-zero root, closed by a self-bound END:
    the construction examples/make_examples.py uses. Returns the records with their hashes."""
    head, out, n = ZERO, [], 0
    for b in [{"class": "EPOCH_START", "producer": "synthetic/0.1", "synthetic": True}] + bodies:
        b = dict(b)
        if b["class"] not in ("EPOCH_START",):
            b["seq"] = n
            n += 1
        head = sha(head + canon(b))
        b["hash"] = head
        out.append(b)
    end = {"class": "END", "records": n, "lost_total": 0, "head": head}
    end["hash"] = sha(head + canon(end))
    out.append(end)
    return out


def write(name, recs):
    path = os.path.join(HERE, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(canon(r) + "\n" for r in recs))
    return path


def deploy(ts, anchor=None):
    b = {"class": "action", "op": "deploy", "subject": PRODUCT, "ts": ts}
    if anchor:
        b["anchor"] = anchor
    return b


def main():
    results = {}

    def case(label, want, **kw):
        rep = T.evaluate(ADAPTER, **kw)
        got = [a["verdict"] for a in rep["actions"]] or [rep["verdict"]]
        print(f"{label:<34} {rep['verdict']:<24} {' / '.join(got)}")
        assert got == want, f"{label}: expected {want}, got {got}: {rep.get('reasons')}"
        results[label] = {"verdict": rep["verdict"], "actions": got, "reasons": rep["reasons"]}
        return rep

    one = chain([{"class": "declaration", "subject": PRODUCT, "ts": 1796457600},
                 deploy(1796461200),
                 {"class": "withdrawal", "subject": PRODUCT, "ts": 1796464800},
                 deploy(1796468400)])
    case("one chain", [T.AUTHORIZED_IN_ORDER, T.AFTER_WITHDRAWAL], log=write("one-chain.jsonl", one))

    lie = json.loads(json.dumps(one))
    body = [r for r in lie if r["class"] not in ("EPOCH_START", "END")]
    body[-1]["ts"] = 1796450000  # claims to precede everything
    for r in body:
        r.pop("hash"), r.pop("seq")
    case("one chain, timestamps lie", [T.AUTHORIZED_IN_ORDER, T.AFTER_WITHDRAWAL],
         log=write("one-chain-timestamps-lie.jsonl", chain(body)))

    reg = chain([{"class": "declaration", "subject": PRODUCT, "ts": 1796457600},
                 {"class": "declaration", "subject": "product:other-1.0", "ts": 1796459000},
                 {"class": "declaration", "subject": "product:other-2.0", "ts": 1796462000},
                 {"class": "withdrawal", "subject": PRODUCT, "ts": 1796464800}])
    rpath = write("registry.jsonl", reg)
    before, after = reg[1]["hash"], reg[4]["hash"]  # after the first declaration / after the withdrawal

    case("two logs, no anchor", [T.NO_VERDICT], registry=rpath,
         log=write("agent-no-anchor.jsonl", chain([deploy(1796461200)])))
    rep = case("two logs, anchor before", [T.AUTHORIZED_AS_OF_ANCHOR], registry=rpath,
               log=write("agent-anchor-before.jsonl", chain([deploy(1796468400, before)])))
    assert rep["actions"][0]["withdrawn_later_by_records"] == 3
    case("two logs, anchor after", [T.ACTED_AFTER_VISIBLE_WITHDRAWAL], registry=rpath,
         log=write("agent-anchor-after.jsonl", chain([deploy(1796468400, after)])))
    case("two logs, forged anchor", [T.NO_VERDICT], registry=rpath,
         log=write("agent-anchor-forged.jsonl", chain([deploy(1796468400, "ab" * 32)])))

    cut = [r for r in reg if r["class"] != "withdrawal"]
    rep = case("registry with withdrawal cut", [T.NO_VERDICT],
               registry=write("registry-withdrawal-cut.jsonl", cut),
               log=os.path.join(HERE, "agent-anchor-before.jsonl"))
    assert "below the floor" in rep["reasons"][0]

    with open(os.path.join(HERE, "EXPECTED.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, sort_keys=True)
        f.write("\n")
    print(f"all {len(results)} cases hold")


if __name__ == "__main__":
    main()
