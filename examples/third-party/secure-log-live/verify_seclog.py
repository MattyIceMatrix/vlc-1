#!/usr/bin/env python3
"""Verify a secure-log export without secure-log's code and without conformance.py.

  python3 verify_seclog.py [LOG_JSONL]        (default: log.jsonl next to this file)

LOG_JSONL is what capture/scripts/secure-log-export.py wrote from the library's SQLite
database: one "entry" line per row, then one "checkpoint" line per closed segment.
Standard library only, plus the RFC 8032 verifier in ../tessera-live/verify_tlog.py.
For every entry it recomputes SHA-256 over the deterministic CBOR array of the twelve
entry fields and checks the link to the entry before it. For every checkpoint it
recomputes the Merkle root over the segment's entry hashes (pairs hashed as
SHA-256(left || right), an odd node promoted unchanged), the checkpoint hash
(SHA-256 over the CBOR array of the twelve checkpoint fields, boot_id and session_id
taken from the segment's last entry, policy_hash as 32 zero bytes, which is what the
library passes), the link to the checkpoint before it, and the Ed25519 signature over
that hash. It then reports the entries no checkpoint covers.
Exit 0 if everything stated verifies, 1 otherwise. An uncovered tail is reported, not
failed: it is a property of the log, and the report is the point.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("verify_tlog", HERE.parent / "tessera-live" / "verify_tlog.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

ENTRY = [("version", "u"), ("stream_id", "t"), ("session_id", "t"), ("boot_id", "t"), ("seqno", "u"),
         ("timestamp", "t"), ("event_type", "t"), ("severity", "t"), ("producer", "t"),
         ("payload_encoding", "t"), ("payload_hex", "b"), ("prev_entry_hash", "b")]
CKPT = [("version", "u"), ("stream_id", "t"), ("segment_id", "u"), ("seq_start", "u"), ("seq_end", "u"),
        ("merkle_root", "b"), ("last_entry_hash", "b"), ("prev_checkpoint_hash", "b"), ("boot_id", "t"),
        ("session_id", "t"), ("policy_hash", "b"), ("closed_at", "t")]
ZERO = "00" * 32


def head(major, n):
    if n < 24:
        return bytes([major << 5 | n])
    for add, size in ((24, 1), (25, 2), (26, 4), (27, 8)):
        if n < 1 << (8 * size):
            return bytes([major << 5 | add]) + n.to_bytes(size, "big")
    raise ValueError(n)


def cbor(obj, fields):
    out = [head(4, len(fields))]
    for f, t in fields:
        v = obj[f]
        if t == "u":
            out.append(head(0, v))
        elif t == "t":
            b = v.encode("utf-8")
            out.append(head(3, len(b)) + b)
        else:
            b = bytes.fromhex(v)
            out.append(head(2, len(b)) + b)
    return b"".join(out)


def merkle_root(leaves):
    level = list(leaves)
    while len(level) > 1:
        nxt = [hashlib.sha256(level[i] + level[i + 1]).digest() for i in range(0, len(level) - 1, 2)]
        if len(level) % 2:
            nxt.append(level[-1])
        level = nxt
    return level[0]


def main(path):
    rows = [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
    entries = [r for r in rows if r["record"] == "entry"]
    ckpts = [r for r in rows if r["record"] == "checkpoint"]
    bad = 0

    def say(ok, what):
        nonlocal bad
        bad += not ok
        print(("ok    " if ok else "FAIL  ") + what)

    prev, by_seq = ZERO, {}
    for e in entries:
        h = hashlib.sha256(cbor(e, ENTRY)).hexdigest()
        say(h == e["entry_hash"] and e["prev_entry_hash"] == prev,
            f"entry {e['seqno']}: hash recomputes from its twelve fields and links to the entry before it")
        prev, by_seq[e["seqno"]] = e["entry_hash"], e
    prev_ck, covered = ZERO, 0
    for c in ckpts:
        seg = [by_seq.get(n) for n in range(c["seq_start"], c["seq_end"] + 1)]
        if any(s is None for s in seg):
            say(False, f"checkpoint {c['segment_id']}: an entry in {c['seq_start']}..{c['seq_end']} is missing")
            continue
        root = merkle_root([bytes.fromhex(s["entry_hash"]) for s in seg]).hex()
        say(root == c["merkle_root"] and seg[-1]["entry_hash"] == c["last_entry_hash"],
            f"checkpoint {c['segment_id']}: Merkle root and last entry hash match entries {c['seq_start']}..{c['seq_end']}")
        fields = dict(c, boot_id=seg[-1]["boot_id"], session_id=seg[-1]["session_id"], policy_hash=ZERO)
        ck = hashlib.sha256(cbor(fields, CKPT)).digest()
        say(c["prev_checkpoint_hash"] == prev_ck, f"checkpoint {c['segment_id']}: links to the checkpoint before it")
        say(V.ed25519_verify(bytes.fromhex(c["public_key"]), ck, bytes.fromhex(c["signature"])),
            f"checkpoint {c['segment_id']}: Ed25519 signature verifies over the checkpoint hash {ck.hex()[:16]}... "
            f"(computed with an all-zero policy_hash)")
        prev_ck, covered = ck.hex(), max(covered, c["seq_end"])
    tail = [e["seqno"] for e in entries if e["seqno"] > covered]
    print(f"note  entries covered by a signed checkpoint: 1..{covered}; not covered by any: {tail or 'none'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else HERE / "log.jsonl"))
