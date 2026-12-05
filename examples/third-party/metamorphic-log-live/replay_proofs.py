#!/usr/bin/env python3
"""Replay the proofs in verify.jsonl without metamorphic-log's code.

  python3 replay_proofs.py [VERIFY_JSONL]      (default: verify.jsonl next to this file)

verify.jsonl is what capture/scripts/mlogcap printed on the capture runner: for every
entry an RFC 6962 inclusion proof against the size-6 checkpoint, and one consistency
proof from the size-3 checkpoint to the size-6 one, each already verified there by
metamorphic-log's own verifier. This script checks the same proofs again with the
RFC 9162 section 2.1 verification functions of ../tessera-live/verify_tlog.py
(standard library only), against the roots in the two signed checkpoints kept here
and the entry bytes in the entry bundle, so a pass does not rest on the library
agreeing with itself. Exit 0 if every proof verifies, 1 otherwise.
"""
import base64
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("verify_tlog", HERE.parent / "tessera-live" / "verify_tlog.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)


def root_of(note):
    _origin, size, root = note.split("\n")[:3]
    return int(size), base64.b64decode(root)


def main(path):
    n2, r2 = root_of((HERE / "log" / "checkpoint").read_text())
    n1, r1 = root_of((HERE / "checkpoint.round1").read_text())
    bundle = (HERE / "log" / "tile" / "entries" / "000.p" / str(n2)).read_bytes()
    entries, i = [], 0
    while i < len(bundle):
        n = int.from_bytes(bundle[i:i + 2], "big")
        entries.append(bundle[i + 2:i + 2 + n])
        i += 2 + n
    bad, seen = 0, set()
    for line in Path(path).read_text().splitlines():
        o = json.loads(line)
        if o["check"] == "inclusion":
            proof = [bytes.fromhex(h) for h in o["proof"]]
            ok = (o["size"] == n2 and o["index"] < len(entries)
                  and V.verify_inclusion(o["index"], n2, V.leaf_hash(entries[o["index"]]), proof, r2))
            seen.add(o["index"])
            what = f"inclusion proof, entry {o['index']} of {n2}"
        elif o["check"] == "consistency":
            proof = [bytes.fromhex(h) for h in o["proof"]]
            ok = o["size1"] == n1 and o["size2"] == n2 and V.verify_consistency(n1, n2, proof, r1, r2)
            seen.add("consistency")
            what = f"consistency proof, size {n1} to size {n2}"
        else:
            continue
        print(("ok    " if ok else "FAIL  ") + what)
        bad += not ok
    missing = [x for x in list(range(n2)) + ["consistency"] if x not in seen]
    if missing:
        print(f"FAIL  no proof in the file for: {missing}")
        bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else HERE / "verify.jsonl"))
