#!/usr/bin/env python3
"""The late pen, tested from the workflow's own text (added 2026-12-24).

live-evidence-extras.yml writes live/<day>/heads.v2.txt once the egress-witness and notary-botgate anchors
exist for the day, from a Python heredoc inside the "Silence, bytes level, second pen" step. This test cuts
that heredoc out of the workflow file (so the test can never drift from what runs) and runs it against
planted anchors.jsonl / absent.jsonl files in a temporary directory:

  1. every log of the day anchored or recorded absent, both late logs present  -> header + one sorted row each
  2. the late logs not anchored yet                                            -> nothing (a later run writes it)
  3. a day where the site logs are recorded absent, late logs present          -> written, absences listed
  4. the same input twice                                                      -> byte-identical output (a stamp
                                                                                  must be over fixed bytes)

Then two planted bugs in the heredoc text, each of which must make a case fail:
  M1: the late-log requirement removed (case 2 would write a half pen)
  M2: the rows no longer sorted (case 4 can still pass by luck, so M2 is checked on an input whose
      insertion order differs from sorted order)

Blast radius: reads .github/workflows/live-evidence-extras.yml; writes only inside a temporary directory it
creates and removes. Exit 0 when everything holds and both mutants are killed, 1 otherwise.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "live-evidence-extras.yml")

START = 'heads.v2.txt.new"'          # the heredoc opener line ends with this
END = "          PY"                  # the heredoc terminator, at the step's indentation


def heredoc() -> str:
    lines = open(WORKFLOW, encoding="utf-8").read().split("\n")
    i = next(k for k, l in enumerate(lines) if l.rstrip().endswith(START) and "<<'PY'" in l)
    j = next(k for k in range(i + 1, len(lines)) if lines[k] == END)
    return textwrap.dedent("\n".join(lines[i + 1:j])) + "\n"


def run(code: str, day: str, anchors: list[dict], absent: list[dict]) -> tuple[int, str]:
    with tempfile.TemporaryDirectory(prefix="late-pen-") as d:
        with open(os.path.join(d, "anchors.jsonl"), "w", encoding="utf-8") as f:
            for r in anchors:
                f.write(json.dumps(r, sort_keys=True) + "\n")
        if absent:
            with open(os.path.join(d, "absent.jsonl"), "w", encoding="utf-8") as f:
                for r in absent:
                    f.write(json.dumps(r, sort_keys=True) + "\n")
        with open(os.path.join(d, "pen.py"), "w", encoding="utf-8") as f:
            f.write(code)
        p = subprocess.run([sys.executable, "-I", "pen.py", day], cwd=d, capture_output=True, text=True)
        return p.returncode, p.stdout


def row(day: str, log: str, n: int) -> dict:
    return {"day": day, "log": log, "head": f"{n:064x}", "export_sha256": f"{n + 100:064x}", "events": n}


DAY = "2026-12-23"
EARLY = ["journal", "witness", "site-journal", "site-witness", "egress", "botgate"]
LATE = ["egress-witness", "notary-botgate"]


def check(code: str, mutant: str | None = None) -> list[str]:
    """Returns the list of failed case names for this heredoc text."""
    failed = []
    # case 1: all eight, inserted in a deliberately unsorted order
    order = ["witness", "notary-botgate", "journal", "egress-witness", "botgate", "site-witness", "egress", "site-journal"]
    anchors = [row(DAY, l, k) for k, l in enumerate(order, 1)]
    rc, out = run(code, DAY, anchors, [])
    lines = out.rstrip("\n").split("\n") if out.strip() else []
    want = [f"vlc-1 live heads v2 {DAY}"] + sorted(f"{r['log']} head {r['head']} export_sha256 {r['export_sha256']}" for r in anchors)
    if rc != 0 or lines != want:
        failed.append("all eight present, sorted")
    # case 2: late logs missing -> nothing written
    rc, out = run(code, DAY, [row(DAY, l, k) for k, l in enumerate(EARLY, 1)], [])
    if rc != 0 or out.strip():
        failed.append("late logs missing writes nothing")
    # case 3: site logs recorded absent, late logs present
    anchors = [row(DAY, l, k) for k, l in enumerate(["journal", "witness", "egress", "botgate"] + LATE, 1)]
    absent = [{"day": DAY, "log": l, "witness_http": 404, "checked_at": 1798000000} for l in ("site-journal", "site-witness")]
    rc, out = run(code, DAY, anchors, absent)
    lines = out.rstrip("\n").split("\n") if out.strip() else []
    # header + six anchored rows + two absences
    if rc != 0 or len(lines) != 9 or not any(l.startswith("site-journal absent witness_http 404") for l in lines):
        failed.append("absences listed beside anchored heads")
    # case 4: determinism
    rc2, out2 = run(code, DAY, anchors, absent)
    if out2 != out:
        failed.append("same input, same bytes")
    # another day's rows must not leak in
    anchors2 = anchors + [row("2026-12-22", "journal", 99)]
    rc, out3 = run(code, DAY, anchors2, absent)
    if out3 != out:
        failed.append("other days' rows are left out")
    return failed


def main() -> int:
    code = heredoc()
    failed = check(code)
    for name in ("all eight present, sorted", "late logs missing writes nothing", "absences listed beside anchored heads",
                 "same input, same bytes", "other days' rows are left out"):
        print(("FAIL " if name in failed else "ok   ") + name)
    mutants = {
        "M1 late-log requirement removed": code.replace('{"egress-witness", "notary-botgate"} <= logs', "True"),
        "M2 rows not sorted": code.replace("sorted(rows)", "rows"),
    }
    killed = 0
    for name, text in mutants.items():
        if text == code:
            print(f"FAIL {name}: the mutation did not apply (the workflow text changed?)")
            continue
        if check(text):
            killed += 1
            print(f"ok   mutant caught: {name}")
        else:
            print(f"FAIL mutant survived: {name}")
    ok = not failed and killed == len(mutants)
    print(f"late-pen: {'all hold' if not failed else str(len(failed)) + ' failed'}, {killed} of {len(mutants)} mutants killed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
