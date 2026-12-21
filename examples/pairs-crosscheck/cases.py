#!/usr/bin/env python3
"""tools/crosscheck_pairs_day.py (added 2026-12-21): pairs.json checked against the real conformance.py.

Real input: the anchored 2026-12-19 OCTA office day, byte for byte as on live-anchors (SHA-256 checked below):
journal, witness, the nightly pairs.json and both nightly grades.

Cases:
  1. honest day                                     -> agree; 3 decisions by the checker, in the file and in pairs
  2. pairs.json one short (the off-by-one an outside reader hit)  -> disagree
  3. pairs.json one over                            -> disagree
  4. one decision moved from paired to claimed-not-witnessed  -> decision count still agrees; witness count does not
  5. witness file with one REQUEST dropped          -> disagree (witness count, and its chain no longer passes)
  6. a grade naming an adapter this repo lacks      -> exit 2, never a verdict

Mutants: three planted bugs in crosscheck_pairs_day.py, each of which the cases must catch.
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
F = {k: os.path.join(HERE, f"day-2026-12-19.{k}") for k in
     ("journal.jsonl", "witness.jsonl", "pairs.json", "journal.grade.json", "witness.grade.json")}
EXPECT = {
    "journal.jsonl": "b76a0280ff38663d23f812933bcb039ba991f6595b086b2ee577b9033a8545a6",
    "witness.jsonl": "72bd9b1c84c1dc3c5b38f0156968fa8a563702ac4188bd170d229334af4f2bbc",
}


def run(tool, files, cwd):
    p = subprocess.run([sys.executable, "-I", tool, "--kind", "office", "--journal", files["journal.jsonl"],
                        "--witness", files["witness.jsonl"], "--pairs", files["pairs.json"],
                        "--journal-grade", files["journal.grade.json"], "--witness-grade", files["witness.grade.json"],
                        "--adapters", os.path.join(ROOT, "registry", "live", "adapters"),
                        "--conformance", os.path.join(ROOT, "conformance.py")],
                       capture_output=True, text=True, cwd=cwd, timeout=600)
    try:
        return p.returncode, json.loads(p.stdout) if p.stdout.strip() else None
    except ValueError:
        return p.returncode, None


def cases(tool, tmp):
    ok = []
    rc, out = run(tool, F, tmp)
    ok.append(rc == 0 and out and out["verdict"] == "agree" and out["counts"]["decisions_by_checker"] == 3
              and out["counts"]["decisions_in_file"] == 3 and out["counts"]["decisions_in_pairs"] == 3)
    for delta in (-1, 1):
        p = json.load(open(F["pairs.json"]))
        p["paired"] += delta
        alt = dict(F, **{"pairs.json": os.path.join(tmp, f"pairs{delta}.json")})
        json.dump(p, open(alt["pairs.json"], "w"))
        rc, out = run(tool, alt, tmp)
        ok.append(rc == 1 and out and out["verdict"] == "disagree" and not out["checks"]["decisions_in_pairs_eq_checker"])
    p = json.load(open(F["pairs.json"]))
    p["paired"] -= 1
    p["claimed_not_witnessed"] = [{"decision_seq": 0}]
    alt = dict(F, **{"pairs.json": os.path.join(tmp, "pairs-cnw.json")})
    json.dump(p, open(alt["pairs.json"], "w"))
    rc, out = run(tool, alt, tmp)
    ok.append(rc == 1 and out and out["checks"]["decisions_in_pairs_eq_checker"] and not out["checks"]["witness_named_eq_pairs"])
    lines = open(F["witness.jsonl"]).read().splitlines(True)
    idx = max(i for i, l in enumerate(lines) if json.loads(l).get("class") == "REQUEST")
    alt = dict(F, **{"witness.jsonl": os.path.join(tmp, "witness-short.jsonl")})
    open(alt["witness.jsonl"], "w").write("".join(lines[:idx] + lines[idx + 1:]))
    rc, out = run(tool, alt, tmp)
    ok.append(rc == 1 and out and out["verdict"] == "disagree" and not out["checks"]["witness_named_eq_pairs"])
    g = json.load(open(F["journal.grade.json"]))
    g["adapter_sha256"] = "00" * 32
    alt = dict(F, **{"journal.grade.json": os.path.join(tmp, "grade-unknown.json")})
    json.dump(g, open(alt["journal.grade.json"], "w"))
    rc, out = run(tool, alt, tmp)
    ok.append(rc == 2 and out is None)
    return ok


MUTANTS = [
    ("checker count off by one", "    by_checker = int(m.group(1)) + 1", "    by_checker = int(m.group(1))"),
    ("claimed-not-witnessed ignored", " + len(p.get(\"claimed_not_witnessed\", []))", ""),
    ("witness count not compared", "        \"witness_named_eq_pairs\": w_named == w_in_pairs,", "        \"witness_named_eq_pairs\": True,"),
]


def main():
    for k, want in EXPECT.items():
        got = hashlib.sha256(open(F[k], "rb").read()).hexdigest()
        if got != want:
            print(f"pairs-crosscheck: input {k} changed ({got})")
            return 1
    tmp = tempfile.mkdtemp(prefix="vlc1-crosscheck-")
    try:
        tool = os.path.join(ROOT, "tools", "crosscheck_pairs_day.py")
        res = cases(tool, tmp)
        if not all(res):
            print(f"pairs-crosscheck: case(s) failed: {[i + 1 for i, r in enumerate(res) if not r]}")
            return 1
        tools = os.path.join(tmp, "tools")
        os.makedirs(tools)
        for f in ("crosscheck_pairs_day.py", "reconcile_day.py"):
            shutil.copy(os.path.join(ROOT, "tools", f), tools)
        src = open(os.path.join(tools, "crosscheck_pairs_day.py")).read()
        killed = 0
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print(f"pairs-crosscheck: stale mutant {name}")
                return 1
            open(os.path.join(tools, "crosscheck_pairs_day.py"), "w").write(src.replace(old, new))
            killed += not all(cases(os.path.join(tools, "crosscheck_pairs_day.py"), tmp))
        open(os.path.join(tools, "crosscheck_pairs_day.py"), "w").write(src)
        if killed != len(MUTANTS):
            print(f"pairs-crosscheck: only {killed} of {len(MUTANTS)} mutants killed")
            return 1
        print(f"pairs-crosscheck: all hold, {killed} of {len(MUTANTS)} mutants killed")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
