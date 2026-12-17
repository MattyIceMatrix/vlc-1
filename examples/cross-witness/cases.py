#!/usr/bin/env python3
"""Annex L draft: cases and mutants for tools/verify_cross_witness.py.

Synthetic input, generated fresh each run: an Ed25519 observer keypair (openssl,
in a temp dir, deleted after), a peer heads file, and a properly signed
cross-witness statement over it.

Cases:
  1. honest statement over the peer heads          -> exit 0
  2. one byte of the peer heads file changed       -> exit 2 (the binding)
  3. one byte of the signature changed             -> exit 2
  4. a different observer key presented            -> exit 2
  5. kind rewritten to something else, re-signed   -> exit 2 under the original
                                                      envelope key check path
Mutants: three planted bugs in the verifier, each of which the cases above
must catch. Exit 0 when every case holds and every mutant is killed; 1 otherwise.
Blast radius: a self-created temp dir. Keys are generated and destroyed here;
no real estate key is touched. No network, no installs, fails loud.
"""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
TOOL = os.path.join(ROOT, "tools", "verify_cross_witness.py")

canon = lambda o: json.dumps(o, sort_keys=True, separators=(",", ":"))


def keypair(tmp, name):
    priv = os.path.join(tmp, f"{name}.pem")
    subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", priv],
                   check=True, capture_output=True)
    der = subprocess.run(["openssl", "pkey", "-in", priv, "-pubout", "-outform", "DER"],
                         check=True, capture_output=True).stdout
    pub = os.path.join(tmp, f"{name}.pub.json")
    json.dump({"spki_b64": base64.b64encode(der).decode(),
               "key_id": hashlib.sha256(der).hexdigest()}, open(pub, "w"))
    return priv, pub, hashlib.sha256(der).hexdigest()


def sign(tmp, priv, payload):
    p = os.path.join(tmp, "p.bin"); open(p, "wb").write(payload.encode())
    s = os.path.join(tmp, "s.bin")
    subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", priv, "-rawin",
                    "-in", p, "-out", s], check=True, capture_output=True)
    return base64.b64encode(open(s, "rb").read()).decode()


def run_tool(tool, st_path, pub_path, heads_path):
    return subprocess.run([sys.executable, "-I", tool, st_path, pub_path, heads_path],
                          capture_output=True, text=True).returncode


def build(tmp):
    priv, pub, kid = keypair(tmp, "observer")
    heads = os.path.join(tmp, "peer-heads.txt")
    open(heads, "w").write(
        "vlc-1 live heads 2026-12-16\n"
        "journal head " + "ab" * 32 + " export_sha256 " + "cd" * 32 + "\n")
    statement = {"kind": "cross-witness.v1", "peer": "example-peer",
                 "day": "2026-12-16", "observed_at": 1797500000,
                 "peer_heads_sha256": hashlib.sha256(open(heads, "rb").read()).hexdigest(),
                 "peer_witness_sig_ok": True}
    st = {"statement": statement, "key_id": kid,
          "signature_b64": sign(tmp, priv, canon(statement))}
    st_path = os.path.join(tmp, "cross.json"); json.dump(st, open(st_path, "w"))
    return priv, pub, st, st_path, heads


def run(tool, tmp):
    fails = []

    def need(cond, msg):
        if not cond:
            fails.append(msg)

    priv, pub, st, st_path, heads = build(tmp)
    need(run_tool(tool, st_path, pub, heads) == 0, "case 1: honest statement must verify (exit 0)")

    bad_heads = os.path.join(tmp, "heads-tampered.txt")
    b = bytearray(open(heads, "rb").read()); b[30] ^= 1
    open(bad_heads, "wb").write(bytes(b))
    need(run_tool(tool, st_path, pub, bad_heads) == 2,
         "case 2: a 1-byte change to the peer heads must fail (exit 2) — the binding is the product")

    st2 = json.loads(json.dumps(st))
    sig = bytearray(base64.b64decode(st2["signature_b64"])); sig[5] ^= 1
    st2["signature_b64"] = base64.b64encode(bytes(sig)).decode()
    p2 = os.path.join(tmp, "cross-badsig.json"); json.dump(st2, open(p2, "w"))
    need(run_tool(tool, p2, pub, heads) == 2, "case 3: a tampered signature must fail (exit 2)")

    _, pub_other, _ = keypair(tmp, "stranger")
    need(run_tool(tool, st_path, pub_other, heads) == 2,
         "case 4: a different observer key must fail (exit 2)")

    st3 = json.loads(json.dumps(st))
    st3["statement"]["kind"] = "witness-statement.v1"
    st3["signature_b64"] = sign(tmp, priv, canon(st3["statement"]))
    p3 = os.path.join(tmp, "cross-rekind.json"); json.dump(st3, open(p3, "w"))
    need(run_tool(tool, p3, pub, heads) == 2,
         "case 5: a re-signed statement of another kind must be refused (exit 2)")

    return fails


MUTANTS = [
    ("the heads binding is not checked",
     '    if heads_digest != statement["peer_heads_sha256"]:',
     '    if False:'),
    ("a failed signature verifies anyway",
     '    if r.returncode == 0:',
     '    if True:'),
    ("any kind accepted",
     '    if statement.get("kind") != "cross-witness.v1":',
     '    if False:'),
]


def main():
    src = open(TOOL).read()
    tmp = tempfile.mkdtemp(prefix="cross-cases-")
    code = 1
    try:
        fails = run(TOOL, tmp)
        for f in fails:
            print("FAIL", f)
        killed = 0
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print("MUTANT NOT APPLIED", name)
                continue
            mp = os.path.join(tmp, "mutant.py")
            open(mp, "w").write(src.replace(old, new))
            if run(mp, tempfile.mkdtemp(dir=tmp)):
                killed += 1
            else:
                print("MUTANT SURVIVED", name)
        okc, okm = not fails, killed == len(MUTANTS)
        print(f"cross-witness: {'all hold' if okc else 'FAILED'}, {killed} of {len(MUTANTS)} mutants killed")
        code = 0 if (okc and okm) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
