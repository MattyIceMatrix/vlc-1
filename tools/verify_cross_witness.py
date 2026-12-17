#!/usr/bin/env python3
"""Verify a cross-witness statement (Annex L draft, cross-witness.v1).

Usage:
    python3 tools/verify_cross_witness.py <cross-statement.json> <observer-pubkey.json> <peer-heads.txt>

A cross-witness statement is estate A's signed record that, on day D, it
observed peer B's published heads to be exactly these bytes. This tool checks,
from the delivered files alone:

  1. the statement's shape (kind cross-witness.v1, required fields);
  2. the Ed25519 signature over the canonical statement bytes, under the
     OBSERVER's pinned witness key (same envelope and canonical form as
     witness statements: sorted keys, ASCII-only, key_id = sha256(spki));
  3. that peer_heads_sha256 equals the SHA-256 of the peer heads file as
     delivered, byte for byte — the binding that makes a later rewrite of the
     peer's day provable.

It deliberately does NOT judge the peer's own logs: a cross-witness statement
attests "these are the bytes B committed to", never "B's log is complete".
Exit 0 verified; 1 usage or environment; 2 tamper or mismatch.
Verification shells out to the openssl CLI (Ed25519 raw verify; no installs,
stdlib only here). Blast radius: a self-created temp dir.
"""
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile

REQUIRED = ("kind", "peer", "day", "observed_at", "peer_heads_sha256")


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def die(code, msg):
    print(f"verify_cross_witness: {msg}", file=sys.stderr)
    sys.exit(code)


def main(argv):
    if len(argv) != 3:
        die(1, "usage: verify_cross_witness.py <cross-statement.json> <observer-pubkey.json> <peer-heads.txt>")
    st = json.loads(open(argv[0], "rb").read())
    pk = json.loads(open(argv[1], "rb").read())
    heads_bytes = open(argv[2], "rb").read()
    if not shutil.which("openssl"):
        die(1, "openssl CLI not found")

    statement = st.get("statement")
    if not isinstance(statement, dict):
        die(2, "no statement object")
    if statement.get("kind") != "cross-witness.v1":
        die(2, f"kind is {statement.get('kind')!r}, not cross-witness.v1")
    missing = [k for k in REQUIRED if k not in statement]
    if missing:
        die(2, f"statement is missing {missing}")
    payload = canon(statement)
    if any(ord(c) > 126 for c in payload):
        die(1, "statement contains non-ASCII; refusing rather than risk canonical-form mismatch")

    spki = base64.b64decode(pk["spki_b64"])
    kid = hashlib.sha256(spki).hexdigest()
    if kid != pk.get("key_id"):
        die(2, "observer pubkey key_id does not match sha256 of its own spki bytes")
    if kid != st.get("key_id"):
        die(2, "statement key_id does not match the observer key")

    heads_digest = hashlib.sha256(heads_bytes).hexdigest()
    if heads_digest != statement["peer_heads_sha256"]:
        die(2, f"peer heads file hashes to {heads_digest[:16]}… but the statement binds "
               f"{str(statement['peer_heads_sha256'])[:16]}…: the peer's day differs from what was witnessed")

    pem = "-----BEGIN PUBLIC KEY-----\n" + "\n".join(
        base64.encodebytes(spki).decode().replace("\n", "")[i:i + 64]
        for i in range(0, len(base64.b64encode(spki)), 64)) + "\n-----END PUBLIC KEY-----\n"
    tmp = tempfile.mkdtemp(prefix="cross-wit-")
    try:
        open(f"{tmp}/pub.pem", "w").write(pem)
        open(f"{tmp}/payload.bin", "wb").write(payload.encode())
        open(f"{tmp}/sig.bin", "wb").write(base64.b64decode(st["signature_b64"]))
        r = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", f"{tmp}/pub.pem",
                            "-rawin", "-in", f"{tmp}/payload.bin", "-sigfile", f"{tmp}/sig.bin"],
                           capture_output=True, text=True, timeout=60)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode == 0:
        print(f"VERIFIED cross-witness.v1 peer {statement['peer']} day {statement['day']} "
              f"heads {heads_digest[:16]}… observer key {kid[:16]}…")
        return 0
    print(r.stdout + r.stderr, file=sys.stderr)
    die(2, "signature did not verify over the canonical statement bytes")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
