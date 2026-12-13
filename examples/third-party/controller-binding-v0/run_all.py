#!/usr/bin/env python3
"""Runs the independent controller-binding-v0 check end to end and prints one summary line.

Blast radius: reads files in this directory and the repository's conformance.py; writes only
inside a self-created temporary directory, removed on exit. No network.

  1. bip340.py against the 19 official BIP-340 test vectors;
  2. check_cb_v0.py against agent-action-capsule's controller-binding-v0 vectors (pinned copy);
  3. the same set plus the proposed case nostr-sig-r-odd-y;
  4. five mutants of the bip340 path, each of which must be caught by step 3's set,
     and a record of which ones the published set alone misses.
"""
import csv, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
VEC = os.path.join(HERE, "vectors-aac-0b72069.json")
CASE = os.path.join(HERE, "proposed_case_bip340_odd_y.json")
sys.path.insert(0, HERE)
import bip340  # noqa: E402

MUTANTS = [
    ("check_cb_v0.py", "3374, []", "1, []", "wrong event kind"),
    ("check_cb_v0.py", 'content = version + ":" +', 'content = "controller-binding/0:" +', "one version for every signed object"),
    ("check_cb_v0.py", "(0 <= ca <= 2 ** 53 - 1)", "(True)", "created_at range not checked"),
    ("bip340.py", "R[1] % 2 == 0 and R[0] == r", "R[0] == r", "BIP-340 even-y rule dropped"),
    ("check_cb_v0.py", 'separators=(",", ":")', 'separators=(", ", ":")', "event id serialised with whitespace"),
]


def check(script_dir, vectors):
    r = subprocess.run([sys.executable, "-I", os.path.join(script_dir, "check_cb_v0.py"), vectors, REPO],
                       capture_output=True, text=True)
    return (r.stdout.strip().splitlines() or ["(no output) " + r.stderr.strip()[-200:]])[-1]


def main():
    fails = []
    n = ok = 0
    for row in csv.DictReader(open(os.path.join(HERE, "bip340-test-vectors.csv"))):
        n += 1
        got = bip340.verify(bytes.fromhex(row["public key"]), bytes.fromhex(row["message"]),
                            bytes.fromhex(row["signature"]))
        ok += got == (row["verification result"] == "TRUE")
    print(f"BIP-340 official vectors: {ok}/{n}")
    if ok != n:
        fails.append("bip340 official vectors")

    base = check(HERE, VEC)
    print("published set:", base)
    if base != "controller-binding-v0: 42 cases; agree 42, differ 0, not run 0":
        fails.append("published set")

    tmp = tempfile.mkdtemp(prefix="cbv0-")
    try:
        v = json.load(open(VEC))
        v["cases"].append(json.load(open(CASE)))
        plus = os.path.join(tmp, "vectors-plus.json")
        json.dump(v, open(plus, "w"))
        withcase = check(HERE, plus)
        print("with proposed case:", withcase)
        if withcase != "controller-binding-v0: 43 cases; agree 43, differ 0, not run 0":
            fails.append("set with proposed case")
        missed_by_published = []
        for i, (fname, old, new, what) in enumerate(MUTANTS):
            md = os.path.join(tmp, f"m{i}")
            os.mkdir(md)
            for f in ("check_cb_v0.py", "bip340.py"):
                shutil.copy(os.path.join(HERE, f), md)
            p = os.path.join(md, fname)
            s = open(p).read()
            if old not in s:
                fails.append(f"mutant {i} did not apply")
                continue
            open(p, "w").write(s.replace(old, new, 1))
            killed_plus = "DIFFER" in check(md, plus)
            killed_pub = "DIFFER" in check(md, VEC)
            print(f"  mutant {i} ({what}): published set {'kills' if killed_pub else 'MISSES'}; "
                  f"with proposed case {'kills' if killed_plus else 'MISSES'}")
            if not killed_plus:
                fails.append(f"mutant {i} survived")
            if not killed_pub:
                missed_by_published.append(what)
    finally:
        shutil.rmtree(tmp)
    if fails:
        print("FAIL:", "; ".join(fails))
        return 1
    print(f"all hold: 42/42 agree, 43/43 with the proposed case, 5 of 5 mutants killed; "
          f"missed by the published set alone: {', '.join(missed_by_published) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
