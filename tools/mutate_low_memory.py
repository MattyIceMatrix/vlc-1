#!/usr/bin/env python3
"""Planted bugs in the --low-memory reader (1.4.20-draft). Each one must make
tools/low_memory_parity.py --quick fail; a bug it lets through is a gap in the
parity test, not a harmless change.

    ./tools/mutate_low_memory.py        # prints "N/M mutants killed", exit 0 only if all

Each mutant is applied to a copy of conformance.py inside a copy of the
repository (no .git), and the copy's parity test is run there.

Blast radius: reads the repo; writes only a self-created temp dir, cleaned up.
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (name, old, new): old must occur exactly once in conformance.py.
# Not listed, because no input can tell it apart: dropping the duplicate-name
# and non-finite hooks from LeanRec.obj. load_lean already refused every line
# those hooks would refuse, so the rebuilt parse cannot meet one; the hooks
# stay as a guard, and the read-time refusals are mutants above.
MUTANTS = [
    ("lone CR no longer ends a line",
     '.decode("utf-8").replace("\\r\\n", "\\n").replace("\\r", "\\n")',
     '.decode("utf-8").replace("\\r\\n", "\\n")'),
    ("whitespace-only lines kept",
     "            for l in text.split(\"\\n\"):\n                if l.strip():\n                    yield l",
     "            for l in text.split(\"\\n\"):\n                if l:\n                    yield l"),
    ("UTF-8 pass skipped, so a JSON error earlier in the file wins",
     "                try:\n                    chunk.decode(\"utf-8\")\n                except UnicodeDecodeError as e:",
     "                try:\n                    pass\n                except UnicodeDecodeError as e:"),
    ("UTF-8 error reports the offset within its line, not the file",
     "                    start = offset + e.start\n",
     "                    start = e.start\n"),
    ("UTF-8 error line number not advanced",
     "                newlines += chunk.count(b\"\\n\")\n",
     ""),
    ("rebuilt record skips the record binding",
     "        if self._rb:\n            _bind_record(o, self.i, self._rb)\n        return o",
     "        return o"),
    ("binding not checked while reading",
     "            if rb:\n                _bind_record(o, i, rb)\n            h = dig(o, hf)\n            cls = dig(o, cf) if cf else \"?\"\n            if rb and cf and cls is None and rb.get(\"unbound_class_field\"):\n                cls = dig(o, rb[\"unbound_class_field\"])\n            out.append(LeanRec(",
     "            h = dig(o, hf)\n            cls = dig(o, cf) if cf else \"?\"\n            if rb and cf and cls is None and rb.get(\"unbound_class_field\"):\n                cls = dig(o, rb[\"unbound_class_field\"])\n            out.append(LeanRec("),
    ("unbound class field ignored",
     "            if rb and cf and cls is None and rb.get(\"unbound_class_field\"):\n                cls = dig(o, rb[\"unbound_class_field\"])\n            out.append(LeanRec(",
     "            out.append(LeanRec("),
    ("record class dropped",
     "sys.intern(str(cls)) if cf else \"?\"",
     "\"?\""),
    ("record hash dropped",
     "                               h if isinstance(h, str) else None, rb))",
     "                               None, rb))"),
    ("non-object line accepted",
     "            if not isinstance(o, dict):\n                raise LogError(f\"record {i} is not a JSON object\")\n            if rb:\n                _bind_record(o, i, rb)\n            h = dig(o, hf)",
     "            if not isinstance(o, dict):\n                o = {}\n            if rb:\n                _bind_record(o, i, rb)\n            h = dig(o, hf)"),
    ("duplicate names and non-finite numbers accepted while reading",
     "        for i, l in enumerate(_lean_lines(path)):\n            try:\n                o = json.loads(l, object_pairs_hook=_no_duplicate_names,\n                               parse_constant=_reject_nonfinite)",
     "        for i, l in enumerate(_lean_lines(path)):\n            try:\n                o = json.loads(l)"),
    ("empty set not refused",
     "    if not out:\n        raise LogError(\"the delivered set is empty: no record to verify\")\n    return out\n",
     "    return out\n"),
    ("the option silently falls back to the default reader",
     "recs = load_lean(path, ad) if low_memory else load(path, ad)",
     "recs = load(path, ad)"),
]


def main():
    src = open(os.path.join(REPO, "conformance.py"), encoding="utf-8").read()
    killed, survivors = 0, []
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"STALE mutant (target occurs {src.count(old)} times): {name}")
            survivors.append(name)
            continue
        tmp = tempfile.mkdtemp(prefix="vlc1-lowmem-mutant-")
        try:
            dst = os.path.join(tmp, "repo")
            shutil.copytree(REPO, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules"))
            with open(os.path.join(dst, "conformance.py"), "w", encoding="utf-8") as f:
                f.write(src.replace(old, new))
            p = subprocess.run([sys.executable, "-I", os.path.join(dst, "tools", "low_memory_parity.py"), "--quick"],
                               capture_output=True, text=True, timeout=600)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if p.returncode != 0:
            killed += 1
            print(f"killed   : {name}")
        else:
            survivors.append(name)
            print(f"SURVIVED : {name}")
    print(f"{killed}/{len(MUTANTS)} mutants killed")
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
