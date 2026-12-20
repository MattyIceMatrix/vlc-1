#!/usr/bin/env python3
"""tools/reconcile_pairs_day.py (added 2026-12-20): pairing a day's journal and witness one to one by decision_seq.

Real input: the anchored 2026-12-18 OCTA office journal and witness, byte for byte as on live-anchors
(export_sha256 checked below). Forgeries are rebuilt in a temp dir and RE-CHAINED, so every chain still verifies:
only the pairing can catch them.

Cases:
  1. honest day                                   -> consistent, 41 paired, witness never earlier than journal
  2. witness args_sha256 edited, re-chained        -> field_mismatch; the multiset reconcile (key without
                                                     args_sha256) still says consistent: the catch is the pairing's
  3. two witnessed decisions point at each other   -> field_mismatch on both
  4. one decision named twice, another never       -> witnessed_not_claimed and claimed_not_witnessed
  5. an edit NOT re-chained                        -> exit 2 (chain broken), never a verdict

Mutants: three planted bugs in reconcile_pairs_day.py, each of which the cases must catch.
Exit 0 when every case holds and every mutant is killed; 1 otherwise.
Blast radius: a self-created temp dir. No network, no installs, fails loud.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
J = os.path.join(HERE, "day-2026-12-18.journal.jsonl")
W = os.path.join(HERE, "day-2026-12-18.witness.jsonl")
ANCHORS = {J: "c33c469aa85bd13d23cc0bc803d7bf73a41a313c26989fd8ed8b8dc91af229a5",
           W: "f2ac5be0b1dfc08f2e3595f84c313a94d427b529570c3f1373619c15c30b9996"}

canon = lambda r: json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False)  # noqa: E731
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731


def rechain(recs):
    """Recompute every hash as reconcile_day.load verifies them (v2: root over the whole first record)."""
    out = [dict(r) for r in recs]
    prev = None
    for i, r in enumerate(out):
        body = {k: v for k, v in r.items() if k != "hash"}
        if r.get("class") == "END":
            r["head"] = prev
            body["head"] = prev
        if i == 0:
            h = sha(canon(body)) if body.get("chain") == "octa-chain.v2" else sha(body.get("policy_digest", ""))
        else:
            h = sha(prev + canon(body))
        r["hash"] = h
        prev = h
    return out


def read(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def write(path, recs):
    with open(path, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(canon(r) + "\n")


def run(tool, journal, witness, cwd):
    p = subprocess.run([sys.executable, "-I", os.path.join(cwd, "tools", tool), "--kind", "office",
                        "--journal", journal, "--witness", witness], capture_output=True, text=True)
    try:
        return p.returncode, json.loads(p.stdout)
    except ValueError:
        return p.returncode, {}


def requests(recs):
    return [i for i, r in enumerate(recs) if r.get("class") == "REQUEST" and isinstance(r.get("decision_seq"), int) and r["decision_seq"] >= 0]


def cases(cwd, tmp):
    held = []
    rc, o = run("reconcile_pairs_day.py", J, W, cwd)
    held.append(rc == 0 and o.get("verdict") == "consistent" and o.get("paired") == 41
                and o.get("clock", {}).get("witness_earlier") == 0)

    w = read(W)
    idx = requests(w)
    f2 = [dict(r) for r in w]
    f2[idx[5]]["args_sha256"] = "0" * 64
    p2 = os.path.join(tmp, "w2.jsonl"); write(p2, rechain(f2))
    rc, o = run("reconcile_pairs_day.py", J, p2, cwd)
    rc_multi, o_multi = run("reconcile_day.py", J, p2, cwd)
    held.append(rc == 1 and len(o.get("field_mismatch", [])) == 1 and "args_sha256" in o["field_mismatch"][0]["fields"]
                and rc_multi == 0 and o_multi.get("result") == "consistent")

    a, b = None, None
    for x in idx:
        for y in idx:
            if x < y and (w[x]["verb"], w[x]["resource"]) != (w[y]["verb"], w[y]["resource"]):
                a, b = x, y
                break
        if a is not None:
            break
    f3 = [dict(r) for r in w]
    f3[a]["decision_seq"], f3[b]["decision_seq"] = w[b]["decision_seq"], w[a]["decision_seq"]
    p3 = os.path.join(tmp, "w3.jsonl"); write(p3, rechain(f3))
    rc, o = run("reconcile_pairs_day.py", J, p3, cwd)
    held.append(rc == 1 and len(o.get("field_mismatch", [])) == 2 and not o.get("claimed_not_witnessed"))

    f4 = [dict(r) for r in w]
    lost = f4[idx[8]]["decision_seq"]
    f4[idx[8]]["decision_seq"] = f4[idx[7]]["decision_seq"]
    p4 = os.path.join(tmp, "w4.jsonl"); write(p4, rechain(f4))
    rc, o = run("reconcile_pairs_day.py", J, p4, cwd)
    held.append(rc == 1 and [c["decision_seq"] for c in o.get("claimed_not_witnessed", [])] == [lost]
                and len(o.get("witnessed_not_claimed", [])) == 1)

    f5 = [dict(r) for r in w]
    f5[idx[3]]["args_sha256"] = "1" * 64
    p5 = os.path.join(tmp, "w5.jsonl"); write(p5, f5)
    rc, _ = run("reconcile_pairs_day.py", J, p5, cwd)
    held.append(rc == 2)
    return held


MUTANTS = [
    ("args_sha256 not compared", 'NOT_COMPARED = {"seq", "hash", "at", "class", "decision_seq", "status", "prev"}',
     'NOT_COMPARED = {"seq", "hash", "at", "class", "decision_seq", "status", "prev", "args_sha256"}'),
    ("double naming allowed", "        if d is None or named[s] > 1:", "        if d is None:"),
    ("unnamed decisions not reported", '    cnw = [{"decision_seq": s} for s in sorted(decisions) if named[s] == 0]', "    cnw = []"),
]


def main():
    for path, want in ANCHORS.items():
        if hashlib.sha256(open(path, "rb").read()).hexdigest() != want:
            print(f"pairs-day: {os.path.basename(path)} is not the anchored export")
            return 1
    tmp = tempfile.mkdtemp(prefix="vlc1-pairs-")
    try:
        held = cases(ROOT, tmp)
        if not all(held):
            print(f"pairs-day: case(s) {[i + 1 for i, h in enumerate(held) if not h]} do not hold")
            return 1
        killed = 0
        for name, old, new in MUTANTS:
            copy = os.path.join(tmp, "m")
            shutil.rmtree(copy, ignore_errors=True)
            os.makedirs(os.path.join(copy, "tools"))
            for t in ("reconcile_day.py", "reconcile_pairs_day.py"):
                shutil.copy(os.path.join(ROOT, "tools", t), os.path.join(copy, "tools", t))
            f = os.path.join(copy, "tools", "reconcile_pairs_day.py")
            src = open(f).read()
            if src.count(old) != 1:
                print(f"pairs-day: stale mutant {name}")
                return 1
            open(f, "w").write(src.replace(old, new))
            if not all(cases(copy, tmp)):
                killed += 1
            else:
                print(f"SURVIVED {name}")
        print(f"pairs-day: all hold, {killed} of {len(MUTANTS)} mutants killed")
        return 0 if killed == len(MUTANTS) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
