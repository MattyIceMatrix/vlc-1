#!/usr/bin/env python3
"""Planted bugs in the live core's strictScan (worker/core.mjs, added 2026-12-27). Each one must make
worker/strict_scan.test.mjs fail; a bug it lets through is a gap in that test.

    python3 -I tools/mutate_strict_scan.py        # prints "N/M mutants killed", exit 0 only if all

Blast radius: reads the repo; writes only a self-created temp dir (a copy of worker/, conformance.py and
check_l3i.py), cleaned up. Runs node and python3 there. No network.
"""
import os, shutil, subprocess, sys, tempfile

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MUTANTS = [
    ("the scan's result is ignored", "    if (unreadable) {\n", "    if (false) {\n"),
    ("only the first member of an object is checked", "if (top) top.wantKey = true; i++; }", "i++; }"),
    ("names are compared as written, not decoded", "const k = JSON.parse(raw.slice(i, j + 1));", "const k = raw.slice(i, j + 1);"),
    ("numbers are not looked at", "if (!/^-?[0-9]+$/.test(tok) && !Number.isFinite(Number(tok))) return", "if (false) return"),
    # added 2026-12-28 with the long-integer fix
    ("a long plain integer is refused as unreadable", "if (!/^-?[0-9]+$/.test(tok) && !Number.isFinite(", "if (!Number.isFinite("),
    ("a number with an exponent passes as an integer", "if (!/^-?[0-9]+$/.test(tok) && !Number.isFinite(Number(tok))) return \"a number",
     "if (!/^-?[0-9]/.test(tok) && !Number.isFinite(Number(tok))) return \"a number"),
    # added 2026-12-28 with the 640-digit limit (1.4.23-draft)
    ("a long integer is not refused by the live core", 'tok.replace("-", "").length > MAX_INT_DIGITS) return', 'false) return'),
    ("the live core's limit is 4300", "export const MAX_INT_DIGITS = 640;", "export const MAX_INT_DIGITS = 4300;"),
    ("the minus sign counts as a digit in the live core", 'tok.replace("-", "").length > MAX_INT_DIGITS', "tok.length > MAX_INT_DIGITS"),
]


def run(d):
    return subprocess.run(["node", "--test", "worker/strict_scan.test.mjs"], cwd=d, capture_output=True, text=True, timeout=300).returncode


def main():
    src = open(os.path.join(REPO, "worker", "core.mjs"), encoding="utf-8").read()
    tmp = tempfile.mkdtemp(prefix="vlc1-strict-scan-mut-")
    try:
        shutil.copytree(os.path.join(REPO, "worker"), os.path.join(tmp, "worker"))
        for f in ("conformance.py", "check_l3i.py"):
            shutil.copy(os.path.join(REPO, f), tmp)
        if run(tmp) != 0:
            print("the test fails on the unchanged core"); return 1
        killed = 0
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print(f"STALE mutant (text found {src.count(old)} times): {name}"); continue
            with open(os.path.join(tmp, "worker", "core.mjs"), "w", encoding="utf-8") as f:
                f.write(src.replace(old, new, 1))
            if run(tmp) != 0:
                killed += 1
            else:
                print("SURVIVED", name)
        print(f"{killed}/{len(MUTANTS)} mutants killed")
        return 0 if killed == len(MUTANTS) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
