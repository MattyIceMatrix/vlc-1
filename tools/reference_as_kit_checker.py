#!/usr/bin/env python3
"""The reference checker in the shape the implementer kit expects (added 2026-12-24).

implement/run_kit.py runs *your* checker as `checker {log} {adapter}` and reads one JSON object with a
"level" member (0 to 4) from its last stdout line. conformance.py prints a fuller report, so this small
adapter maps `structural_level` to that shape. It exists so the kit's 39 expected answers can be proven
against the reference checker itself, in selftest.sh section 37:

    python3 implement/run_kit.py -- python3 -I tools/reference_as_kit_checker.py {log} {adapter}

A checker change that moves one of the kit's answers, or a vector change that moves the checker's answer,
fails that section. Nothing here is a mechanism of the spec; it is plumbing. Blast radius: reads the two
files named on the command line, writes one line to stdout.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CONFORMANCE = os.path.join(os.path.dirname(HERE), "conformance.py")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        sys.stderr.write("usage: reference_as_kit_checker.py LOG ADAPTER\n")
        return 2
    log, adapter = argv[1], argv[2]
    p = subprocess.run([sys.executable, "-I", CONFORMANCE, "--json", "--log", log, "--adapter", adapter],
                       capture_output=True, text=True)
    try:
        report = json.loads(p.stdout)
    except ValueError:
        sys.stderr.write("reference checker printed no JSON: " + (p.stderr.strip().splitlines() or ["(empty)"])[-1] + "\n")
        return 1
    level = report.get("structural_level")
    if type(level) is not int:
        sys.stderr.write(f"reference checker gave no integer structural_level: {level!r}\n")
        return 1
    print(json.dumps({"level": level, "attested_level": report.get("attested_level"), "spec": report.get("spec")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
