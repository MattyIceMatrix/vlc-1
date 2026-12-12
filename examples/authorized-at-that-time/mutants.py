#!/usr/bin/env python3
"""Mutation check for tools/authorized_at.py. Added 2026-12-12.

Loads a mutated copy of the tool in memory and runs it over the committed example files; the result
must then differ from EXPECTED.json. A mutant that still reproduces every expected verdict is a guard
no case pins. Exit 0: all killed. Exit 1: any survivor or setup error.
Blast radius: reads this example's files and the tool's source; writes nothing. No network.
"""
import importlib.util
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = open(os.path.join(REPO, "tools", "authorized_at.py"), encoding="utf-8").read()
ADAPTER = os.path.join(REPO, "adapters", "generic-appjsonl.json")
EXPECTED = json.load(open(os.path.join(HERE, "EXPECTED.json"), encoding="utf-8"))

CASES = {  # label -> evaluate() arguments, the same files the builder wrote
    "one chain": {"log": "one-chain.jsonl"},
    "one chain, timestamps lie": {"log": "one-chain-timestamps-lie.jsonl"},
    "two logs, no anchor": {"log": "agent-no-anchor.jsonl", "registry": "registry.jsonl"},
    "two logs, anchor before": {"log": "agent-anchor-before.jsonl", "registry": "registry.jsonl"},
    "two logs, anchor after": {"log": "agent-anchor-after.jsonl", "registry": "registry.jsonl"},
    "two logs, forged anchor": {"log": "agent-anchor-forged.jsonl", "registry": "registry.jsonl"},
    "registry with withdrawal cut": {"log": "agent-anchor-before.jsonl", "registry": "registry-withdrawal-cut.jsonl"},
}

MUTANTS = [
    ("one chain ignores withdrawals", "            withdrawn.setdefault(subj, i)\n", "            pass\n"),
    ("missing anchor treated as decidable", "        if not anchor:\n", "        if False:\n"),
    ("unknown anchor accepted", "        elif anchor not in pos:\n", "        elif False:\n"),
    ("withdrawal at the anchor counted as later", "w <= pos[anchor]", "w < pos[anchor]"),
    ("floor ignored", "if not all(g[\"meets_floor\"] for g in inputs):", "if False:"),
    ("NO_VERDICT not overall", "    elif NO_VERDICT in verdicts:\n        overall = NO_VERDICT\n", ""),
    ("violation not overall", "        overall = \"ACTION_AFTER_WITHDRAWAL\"", "        overall = \"ALL_AUTHORIZED\""),
    ("timestamps trusted for order", "    out, withdrawn = [], {}\n",
     "    recs = sorted(recs, key=lambda x: x.get(\"ts\", 0))\n    out, withdrawn = [], {}\n"),
]


def run(src):
    mod = types.ModuleType("authorized_at_mutant")
    mod.__file__ = os.path.join(REPO, "tools", "authorized_at.py")
    sys.path.insert(0, REPO)
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)
    got = {}
    for label, kw in CASES.items():
        kw = {k: os.path.join(HERE, v) for k, v in kw.items()}
        rep = mod.evaluate(ADAPTER, **kw)
        # the overall verdict, each action's verdict, and the start of each explanation:
        # a right verdict for the wrong stated reason is still a defect
        got[label] = (rep["verdict"], [(a["verdict"], a["why"][:40]) for a in rep["actions"]])
    return got


def main():
    want = run(SRC)
    if {k: [x[0] for x in v[1]] or [v[0]] for k, v in want.items()} != {k: v["actions"] for k, v in EXPECTED.items()} \
            or {k: v[0] for k, v in want.items()} != {k: v["verdict"] for k, v in EXPECTED.items()}:
        print("SETUP ERROR: the unmutated tool does not reproduce EXPECTED.json")
        return 1
    survivors = []
    for name, old, new in MUTANTS:
        if SRC.count(old) != 1:
            print(f"SETUP ERROR {name}: pattern found {SRC.count(old)} times")
            return 1
        try:
            killed = run(SRC.replace(old, new)) != want
        except Exception:
            killed = True
        print(f"{'killed  ' if killed else 'SURVIVED'} {name}")
        if not killed:
            survivors.append(name)
    print(f"{len(MUTANTS) - len(survivors)}/{len(MUTANTS)} mutants killed")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
