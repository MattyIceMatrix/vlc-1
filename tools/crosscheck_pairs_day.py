#!/usr/bin/env python3
"""Cross-check one day's pairs.json against the REAL conformance.py (added 2026-12-21; reconcile_pairs_day.py and
every other tool unchanged). Blast radius: reads the files named; runs this repo's conformance.py on them; writes
one JSON document to stdout. No network, stdlib only.

    crosscheck_pairs_day.py --kind office|site --journal J --witness W --pairs P.json --journal-grade G.json
                            --witness-grade H.json --adapters DIR [--conformance PATH]

Exit 0 all counts agree, 1 a count disagrees, 2 cannot check (missing file, unknown adapter, checker output unreadable).

Why: an independent reviewer (Toshikatsu Oga, The HORIZONs Co., Ltd.) found an off-by-one in his own reader of these
logs only because he tested it against the real conformance.py inside Actions rather than against his own copy of
its rules. This does the same for ours. It re-runs the real checker with the very adapter the nightly grade used
(found by its SHA-256, not by name), takes the decision count the checker states ("'seq' runs 0 to N without a gap"),
and requires three independent counts to agree with it:
  1. the decision records in the journal file, counted here by class;
  2. the decisions pairs.json accounts for: paired + field mismatches + claimed-not-witnessed;
  3. the witness records naming a decision_seq, against paired + field mismatches + witnessed-not-claimed.
Both logs must also pass VLC-L1-1 under the real checker.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from reconcile_day import KINDS  # noqa: E402

RUNS = re.compile(r"'seq' runs 0 to (\d+) without a gap")


class CannotCheck(Exception):
    pass


def jload(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise CannotCheck(f"{path}: {e}")


def records(path):
    try:
        with open(path) as f:
            return [json.loads(l) for l in f if l.strip()]
    except (OSError, ValueError) as e:
        raise CannotCheck(f"{path}: {e}")


def adapter_by_sha(adapters_dir, sha):
    for name in sorted(os.listdir(adapters_dir)):
        p = os.path.join(adapters_dir, name)
        if name.endswith(".json") and hashlib.sha256(open(p, "rb").read()).hexdigest() == sha:
            return p
    raise CannotCheck(f"no adapter in {adapters_dir} has SHA-256 {sha}")


def grade(conformance, log, adapter):
    out = subprocess.run([sys.executable, "-I", conformance, "--log", log, "--adapter", adapter, "--json"],
                         capture_output=True, text=True, timeout=600)
    try:
        return json.loads(out.stdout)
    except ValueError:
        raise CannotCheck(f"conformance.py output unreadable for {log}: {out.stderr.strip()[:200]}")


def check(kind, journal, witness, pairs, jgrade, wgrade, adapters, conformance):
    k = KINDS[kind]
    p = jload(pairs)
    ja = adapter_by_sha(adapters, jload(jgrade).get("adapter_sha256", ""))
    wa = adapter_by_sha(adapters, jload(wgrade).get("adapter_sha256", ""))
    jg, wg = grade(conformance, journal, ja), grade(conformance, witness, wa)
    l1j = jg.get("requirements", {}).get("VLC-L1-1", {})
    l1w = wg.get("requirements", {}).get("VLC-L1-1", {})
    m = RUNS.search(l1j.get("note", ""))
    if not m:
        raise CannotCheck("the checker did not state the journal's decision ordinal range")
    by_checker = int(m.group(1)) + 1
    jrecs, wrecs = records(journal), records(witness)
    in_file = sum(1 for r in jrecs if r.get("class") == k["journal_event"])
    in_pairs = p.get("paired", 0) + len(p.get("field_mismatch", [])) + len(p.get("claimed_not_witnessed", []))
    w_named = sum(1 for r in wrecs if r.get("class") == k["witness_event"]
                  and isinstance(r.get("decision_seq"), int) and not isinstance(r.get("decision_seq"), bool)
                  and r["decision_seq"] >= 0)
    w_in_pairs = p.get("paired", 0) + len(p.get("field_mismatch", [])) + len(p.get("witnessed_not_claimed", []))
    checks = {
        "journal_l1_pass": l1j.get("status") == "PASS",
        "witness_l1_pass": l1w.get("status") == "PASS",
        "decisions_in_file_eq_checker": in_file == by_checker,
        "decisions_in_pairs_eq_checker": in_pairs == by_checker,
        "witness_named_eq_pairs": w_named == w_in_pairs,
        "same_day": p.get("day") == jrecs[0].get("day") == wrecs[0].get("day"),
    }
    return {
        "version": "vlc1.pairs-crosscheck.v1",
        "kind": kind,
        "day": p.get("day"),
        "verdict": "agree" if all(checks.values()) else "disagree",
        "counts": {"decisions_by_checker": by_checker, "decisions_in_file": in_file, "decisions_in_pairs": in_pairs,
                   "witness_naming_a_decision": w_named, "witness_in_pairs": w_in_pairs},
        "checks": checks,
        "adapters": {"journal": os.path.basename(ja), "witness": os.path.basename(wa)},
        "checker": jg.get("spec"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=sorted(KINDS), required=True)
    for a in ("journal", "witness", "pairs", "journal-grade", "witness-grade", "adapters"):
        ap.add_argument("--" + a, required=True)
    ap.add_argument("--conformance", default=os.path.join(HERE, "..", "conformance.py"))
    a = ap.parse_args()
    try:
        out = check(a.kind, a.journal, a.witness, a.pairs, a.journal_grade, a.witness_grade, a.adapters, a.conformance)
    except CannotCheck as e:
        print(f"cannot check: {e}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0 if out["verdict"] == "agree" else 1


if __name__ == "__main__":
    sys.exit(main())
