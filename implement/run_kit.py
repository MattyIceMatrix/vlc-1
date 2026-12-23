#!/usr/bin/env python3
"""Run your own VLC-1 checker over the kit's logs and compare its answers.

  python3 implement/run_kit.py -- ./my-checker {log} {adapter}

{log} and {adapter} are replaced by file paths. Your checker prints one JSON object with a "level" member, 0 to 4, as
its last line. Exit code: 0 all agree, 1 any difference, 2 wrong usage.
It runs the command you give it, without a shell, and writes nothing."""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def answer(cmd, log, adapter):
    argv = [a.replace("{log}", log).replace("{adapter}", adapter) for a in cmd]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except subprocess.TimeoutExpired:
        return "no answer in 60 s"
    except OSError as e:
        sys.exit(f"cannot run {argv[0]}: {e}")
    try:
        level = json.loads(r.stdout.strip().splitlines()[-1])["level"]
    except (IndexError, ValueError, KeyError, TypeError):
        return "no JSON with a level; stderr: " + (r.stderr.strip().splitlines() or ["(empty)"])[-1][:160]
    return level if type(level) is int else f"level {level!r} is not an integer"


def main():
    cmd = sys.argv[2:]
    if sys.argv[1:2] != ["--"] or not any("{log}" in a for a in cmd):
        print(__doc__)
        return 2
    with open(os.path.join(HERE, "expected.json"), encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    agree = 0
    for c in cases:
        got = answer(cmd, os.path.join(HERE, c["log"]), os.path.join(ROOT, c["adapter"]))
        ok = got == c["level"]
        agree += ok
        print(f"{'agree ' if ok else 'DIFFER'} {os.path.basename(c['log'])[:-6]:32} expected {c['level']}, got {got}")
        if not ok:
            print("       " + c["why"])
    print(f"{agree} of {len(cases)} agree")
    return 0 if agree == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
