#!/usr/bin/env python3
"""Export a secure-log SQLite database to JSON lines (standard library only).

  python3 secure-log-export.py DB PUBKEY_FILE > log.jsonl

One line per entry, in seqno order, carrying every stored column (bytes as lowercase
hex, and the payload also as text when it is UTF-8), then one line per segment
(record "checkpoint") with its columns, signature, signer identity and the Ed25519
public key. Nothing is computed or checked here; the checker recomputes everything.
Reads DB read-only; writes only stdout.
"""
import json, sqlite3, sys
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
pub = open(sys.argv[2]).read().strip()
h = lambda b: None if b is None else bytes(b).hex()
for r in db.execute("SELECT seqno,stream_id,session_id,boot_id,timestamp,event_type,severity,producer,"
                    "payload_encoding,payload,prev_entry_hash,entry_hash FROM secure_log ORDER BY seqno"):
    o = dict(zip(("seqno","stream_id","session_id","boot_id","timestamp","event_type","severity","producer",
                  "payload_encoding"), r[:9]))
    o = {"record": "entry", "version": 1, **o, "payload_hex": h(r[9]), "prev_entry_hash": h(r[10]), "entry_hash": h(r[11])}
    try: o["payload_text"] = bytes(r[9]).decode("utf-8")
    except UnicodeDecodeError: pass
    print(json.dumps(o, separators=(",", ":"), ensure_ascii=False))
for r in db.execute("SELECT segment_id,stream_id,seq_start,seq_end,merkle_root,last_entry_hash,prev_checkpoint_hash,"
                    "closed_at,signature,signer_identity FROM secure_log_segments ORDER BY segment_id"):
    print(json.dumps({"record": "checkpoint", "version": 1, "segment_id": r[0], "stream_id": r[1], "seq_start": r[2],
                      "seq_end": r[3], "merkle_root": h(r[4]), "last_entry_hash": h(r[5]),
                      "prev_checkpoint_hash": h(r[6]), "closed_at": r[7], "signature": h(r[8]),
                      "signer_identity": r[9], "public_key": pub}, separators=(",", ":")))
