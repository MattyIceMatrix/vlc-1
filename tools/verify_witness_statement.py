#!/usr/bin/env python3
"""Verify an OCTA witness day statement (octa-witness-statement.v1).

Usage:
    tools/verify_witness_statement.py statement.json pubkey.json
    tools/verify_witness_statement.py --url https://<witness>/v1/witness/statement/<YYYY-MM-DD>

statement.json is the statement endpoint's full answer: {"statement", "alg", "key_id",
"signature_b64"}. pubkey.json is GET /v1/witness/pubkey ({"alg", "spki_b64", "key_id"});
in --url mode both are fetched from the statement URL's own origin.

The signature is Ed25519 over the canonical JSON of the `statement` object (sorted keys, ASCII
escapes, no spaces). Every field such a statement holds is ASCII, where Python's
json.dumps(sort_keys=True, separators=(",", ":")) produces byte-identical canonical form; this
script REFUSES a statement containing non-ASCII rather than risk a canonicalisation mismatch.

Verification shells out to the openssl CLI (Ed25519 raw verify; no installs, stdlib only here).
It also checks the served key id: sha256(spki bytes) must equal pubkey.json's key_id and the
statement's key_id.

Blast radius: reads the named files or URLs; writes only a self-created temp dir, removed on exit.
Exit 0: verified. 2: not verified / mismatch. 1: could not check (bad input, no openssl).
"""
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def die(code, msg):
    print(f"verify_witness_statement: {msg}", file=sys.stderr)
    sys.exit(code)


def load(path_or_bytes):
    return json.loads(path_or_bytes if isinstance(path_or_bytes, (bytes, str)) and str(path_or_bytes).lstrip().startswith("{")
                      else open(path_or_bytes, "rb").read())


def main(argv):
    if len(argv) == 2 and argv[0] == "--url":
        url = argv[1]
        if not url.startswith("https://"):
            die(1, "--url must be https")
        origin = url.split("/v1/")[0]
        with urllib.request.urlopen(url, timeout=30) as r:
            st = json.loads(r.read())
        with urllib.request.urlopen(origin + "/v1/witness/pubkey", timeout=30) as r:
            pk = json.loads(r.read())
    elif len(argv) == 2:
        st, pk = load(argv[0]), load(argv[1])
    else:
        die(1, __doc__.strip().splitlines()[2].strip())
        return
    if not shutil.which("openssl"):
        die(1, "openssl CLI not found")

    statement = st.get("statement")
    if not isinstance(statement, dict):
        die(1, "no statement object")
    payload = canon(statement)
    if any(ord(c) > 126 for c in payload):
        die(1, "statement contains non-ASCII; refusing rather than risk canonical-form mismatch")

    spki = base64.b64decode(pk["spki_b64"])
    kid = hashlib.sha256(spki).hexdigest()
    if kid != pk.get("key_id"):
        die(2, "pubkey.json key_id does not match sha256 of its own spki bytes")
    if kid != st.get("key_id"):
        die(2, "statement key_id does not match the served key")

    pem = "-----BEGIN PUBLIC KEY-----\n" + "\n".join(
        base64.encodebytes(spki).decode().replace("\n", "")[i:i + 64]
        for i in range(0, len(base64.b64encode(spki)), 64)) + "\n-----END PUBLIC KEY-----\n"
    tmp = tempfile.mkdtemp(prefix="octa-stmt-")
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
        print(f"VERIFIED octa-witness-statement.v1 day {statement.get('day')} key {kid[:16]}… "
              f"logs {sorted((statement.get('logs') or {}).keys())}")
        return 0
    print(r.stdout + r.stderr, file=sys.stderr)
    die(2, "signature did not verify over the canonical statement bytes")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
