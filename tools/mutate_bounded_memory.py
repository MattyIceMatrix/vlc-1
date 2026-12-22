#!/usr/bin/env python3
"""Planted bugs in the --bounded-memory reader (1.4.21-draft, finding C-1). Each one must make
tools/low_memory_parity.py --quick fail; a bug it lets through is a gap in the parity test.

    ./tools/mutate_bounded_memory.py        # prints "N/M mutants killed", exit 0 only if all

Each mutant is applied to a copy of conformance.py inside a copy of the repository (no .git), by the same driver as
tools/mutate_low_memory.py.

Blast radius: reads the repo; writes only a self-created temp dir, cleaned up.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mutate_low_memory as M  # noqa: E402

M.MUTANTS = [
    ("the option silently falls back to the default reader", "                recs = load_spooled(path, ad)\n",
     "                recs = load(path, ad)\n"),
    ("a selection is held in memory", "    return _Selected(recs, keep) if isinstance(recs, SpooledRecs) else",
     "    return"),
    ("running heads kept for every record", "        if ctx.expect_prefix:      # 1.4.21-draft", "        if True:      # 1.4.21-draft"),
    ("records compared as objects again", "seg[-1].i != body[-1].i", "seg[-1] is not body[-1]"),
    ("the last record not recognised", "if r.i == last.i and at_end", "if r is last and at_end"),
    ("record numbers restart at each block", "                i += 1\n            lines = lines[whole:]",
     "                i += 1\n            i -= 1 if whole > 3 else 0\n            lines = lines[whole:]"),
    ("a line cut by a block boundary loses its first part", "lines += (rest + block)", "lines += (block)"),
    ("a slice forgets its start", "SpooledRecs(self.s, self.a + a, self.a + b)", "SpooledRecs(self.s, a, self.a + b)"),
    ("a slice forgets its end", "SpooledRecs(self.s, self.a + a, self.a + b)", "SpooledRecs(self.s, self.a + a, self.b)"),
    ("backwards reading in forward order", "yield from reversed(list(self.s.read(lo, hi)))", "yield from list(self.s.read(lo, hi))"),
    ("record hash not kept", "(json.dumps(r.hash) +", "(json.dumps(None) +"),
    ("record class not kept", "json.dumps(r.cls) +", "json.dumps('?') +"),
    ("record binding not applied on reading back", "json.loads(lines[k]), self.rb)", "json.loads(lines[k]), None)"),
    ("wrong position kept", "                self.marks.append(pos)\n", "                self.marks.append(0)\n"),
    ("empty set not refused", "    if not spool.n:\n        raise LogError(", "    if not spool.n:\n        raise UsageError("),
    ("merkle-tlog accepted", '    if ad["integrity"].get("mechanism") == "merkle-tlog":\n        raise UsageError("--bounded',
     '    if False:\n        raise UsageError("--bounded'),
]

if __name__ == "__main__":
    sys.exit(M.main())
