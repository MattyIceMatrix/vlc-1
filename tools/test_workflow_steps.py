#!/usr/bin/env python3
"""Run the nightly workflow's own shell steps against planted situations, without changing them.

Why. The planted-bug suites bite on checker code. The workflows that decide what gets anchored
and which witness key is pinned had no test of their own: the key-pin step of
live-evidence-extras.yml trusts the first key it sees and must fail on any later difference,
and that logic had never been exercised against a wrong key. This test takes the step's script
TEXT straight out of the workflow file, runs it under bash in a temp dir with a stand-in `curl`
that serves canned answers, and checks each outcome. Then it plants three bugs in the extracted
script and requires each one to be caught, so the test cannot pass vacuously.

Cases (step "Witness-signed day statement"):
  1. first use: no pin, key A served, statement signed by A  -> exit 0, A pinned, statement kept
  2. next day, same key                                       -> exit 0, statement kept
  3. a DIFFERENT key served while A is pinned                 -> exit 1, names the pin
  4. a statement that does not verify against the served key -> exit 1, nothing kept
  5. no statement yet (HTTP 404)                              -> exit 0, stands down, nothing kept
  6. the day already recorded                                 -> exit 0, nothing refetched
Mutants: the pin comparison inverted; the pin failure's exit removed; the verify branch forced true.

Usage: tools/test_workflow_steps.py [--workflow .github/workflows/live-evidence-extras.yml]
Prints one summary line last: "workflow-steps: all hold, 3 of 3 mutants killed".
Exit 0 only then. Needs bash and the openssl CLI (Ed25519); no installs, stdlib only.

Blast radius: reads the workflow and tools/verify_witness_statement.py; writes only a
self-created temp dir, removed on exit; runs nothing but bash, python and openssl on it.
"""

import base64
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = "Witness-signed day statement"


def extract_step(workflow_path, step_name):
    """Return the dedented `run: |` script of the named step, taken from the YAML text."""
    lines = open(workflow_path, encoding="utf-8").read().splitlines()
    i = next((n for n, l in enumerate(lines) if l.strip() == f"- name: {step_name}"), None)
    if i is None:
        raise SystemExit(f"step not found: {step_name}")
    j = next((n for n in range(i + 1, len(lines)) if lines[n].strip() == "run: |"), None)
    if j is None:
        raise SystemExit(f"step has no 'run: |' block: {step_name}")
    indent = len(lines[j]) - len(lines[j].lstrip())
    body = []
    for l in lines[j + 1:]:
        if l.strip() == "":
            body.append("")
            continue
        if len(l) - len(l.lstrip()) <= indent:
            break
        body.append(l)
    width = min(len(l) - len(l.lstrip()) for l in body if l.strip())
    return "\n".join(l[width:] if l.strip() else "" for l in body) + "\n"


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120, **kw)


def keypair(tmp, tag):
    priv = os.path.join(tmp, f"{tag}.pem")
    r = sh(["openssl", "genpkey", "-algorithm", "ed25519", "-out", priv])
    if r.returncode:
        raise SystemExit("openssl could not make an Ed25519 key: " + r.stderr)
    spki = subprocess.run(["openssl", "pkey", "-in", priv, "-pubout", "-outform", "DER"],
                          capture_output=True, timeout=60).stdout
    kid = hashlib.sha256(spki).hexdigest()
    pub = {"alg": "Ed25519", "spki_b64": base64.b64encode(spki).decode(), "key_id": kid}
    return priv, pub


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sign(tmp, priv, kid, statement):
    payload = os.path.join(tmp, "payload.bin")
    open(payload, "wb").write(canon(statement).encode())
    sig = os.path.join(tmp, "sig.bin")
    r = sh(["openssl", "pkeyutl", "-sign", "-inkey", priv, "-rawin", "-in", payload, "-out", sig])
    if r.returncode:
        raise SystemExit("openssl could not sign: " + r.stderr)
    return {"statement": statement, "alg": "Ed25519", "key_id": kid,
            "signature_b64": base64.b64encode(open(sig, "rb").read()).decode()}


CURL_SHIM = r'''#!/usr/bin/env python3
# Stand-in for curl: answers from the canned directory named by CANNED, writes -o, prints -w http_code.
import os, sys
args = sys.argv[1:]
out = None; want_code = False; url = None
i = 0
while i < len(args):
    a = args[i]
    if a == "-o": out = args[i + 1]; i += 2; continue
    if a == "-w": want_code = True; i += 2; continue
    if a == "--max-time": i += 2; continue
    if a.startswith("-"): i += 1; continue
    url = a; i += 1
path = url.split("/v1/", 1)[1] if url and "/v1/" in url else ""
canned = os.path.join(os.environ["CANNED"], path.replace("/", "__"))
if os.path.exists(canned):
    if out: open(out, "wb").write(open(canned, "rb").read())
    code = "200"
else:
    if out: open(out, "wb").write(b"not found")
    code = "404"
if want_code: sys.stdout.write(code)
'''

PY_SHIM = "#!/bin/sh\nexec \"%s\" \"$@\"\n"


def make_world(tmp, script_text):
    """A fresh working dir: anchors/ (cwd of the step is its parent), main/tools/verify..., shims."""
    world = tempfile.mkdtemp(prefix="world-", dir=tmp)
    os.makedirs(os.path.join(world, "anchors"))
    os.makedirs(os.path.join(world, "main", "tools"))
    shutil.copy(os.path.join(ROOT, "tools", "verify_witness_statement.py"),
                os.path.join(world, "main", "tools", "verify_witness_statement.py"))
    bindir = os.path.join(world, "bin")
    os.makedirs(bindir)
    for name, text in (("curl", CURL_SHIM), ("python", PY_SHIM % sys.executable)):
        p = os.path.join(bindir, name)
        open(p, "w").write(text)
        os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
    open(os.path.join(world, "step.sh"), "w").write(script_text)
    os.makedirs(os.path.join(world, "canned"))
    return world


def serve(world, day, pub=None, statement=None):
    canned = os.path.join(world, "canned")
    for f in os.listdir(canned):
        os.remove(os.path.join(canned, f))
    if pub is not None:
        json.dump(pub, open(os.path.join(canned, "witness__pubkey"), "w"))
    if statement is not None:
        json.dump(statement, open(os.path.join(canned, f"witness__statement__{day}"), "w"))


def run_step(world, day):
    env = dict(os.environ)
    env["PATH"] = os.path.join(world, "bin") + os.pathsep + env.get("PATH", "")
    env["CANNED"] = os.path.join(world, "canned")
    env["WITNESS"] = "https://witness.invalid"
    env["DAY"] = day
    env["RUNNER_TEMP"] = os.path.join(world, "runner-temp")   # GitHub supplies this on a runner
    os.makedirs(env["RUNNER_TEMP"], exist_ok=True)
    env.pop("PYTHONPATH", None)
    r = subprocess.run(["bash", os.path.join(world, "step.sh")], cwd=world, env=env,
                       capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def pinned(world):
    p = os.path.join(world, "anchors", "witness-pubkey.json")
    return json.load(open(p)) if os.path.exists(p) else None


def kept(world, day):
    return os.path.exists(os.path.join(world, "anchors", "live", day, "witness-statement.json"))


def cases(tmp, script_text, verbose):
    """Run the six cases; return the list of failures (empty when every case holds)."""
    fails = []
    world = make_world(tmp, script_text)
    privA, pubA = keypair(tmp, "A")
    privB, pubB = keypair(tmp, "B")
    stA1 = sign(tmp, privA, pubA["key_id"], {"day": "2026-12-20", "logs": {"journal": {"records": 3}}})
    # 1. first use
    serve(world, "2026-12-20", pubA, stA1)
    rc, out = run_step(world, "2026-12-20")
    if not (rc == 0 and pinned(world) == pubA and kept(world, "2026-12-20")):
        fails.append(f"case 1 first use: rc {rc}, pinned {pinned(world) == pubA}, kept {kept(world, '2026-12-20')}")
    # 2. next day, same key
    stA2 = sign(tmp, privA, pubA["key_id"], {"day": "2026-12-21", "logs": {"journal": {"records": 5}}})
    serve(world, "2026-12-21", pubA, stA2)
    rc, out = run_step(world, "2026-12-21")
    if not (rc == 0 and pinned(world) == pubA and kept(world, "2026-12-21")):
        fails.append(f"case 2 same key next day: rc {rc}")
    # 3. a different key served while A is pinned
    stB = sign(tmp, privB, pubB["key_id"], {"day": "2026-12-22", "logs": {"journal": {"records": 7}}})
    serve(world, "2026-12-22", pubB, stB)
    rc, out = run_step(world, "2026-12-22")
    if not (rc != 0 and "DIFFERENT key" in out and pinned(world) == pubA and not kept(world, "2026-12-22")):
        fails.append(f"case 3 rotated key: rc {rc}, names pin {'DIFFERENT key' in out}, still A {pinned(world) == pubA}, kept {kept(world, '2026-12-22')}")
    # 4. a statement that does not verify against the served (pinned) key: signed by B, served as A's
    bad = dict(stB)
    bad["key_id"] = pubA["key_id"]
    bad["statement"] = {"day": "2026-12-23", "logs": {}}
    serve(world, "2026-12-23", pubA, bad)
    rc, out = run_step(world, "2026-12-23")
    if not (rc != 0 and "did not verify" in out and not kept(world, "2026-12-23")):
        fails.append(f"case 4 bad statement: rc {rc}, kept {kept(world, '2026-12-23')}")
    # 5. no statement yet
    serve(world, "2026-12-24", pubA, None)
    rc, out = run_step(world, "2026-12-24")
    if not (rc == 0 and "no signed statement" in out and not kept(world, "2026-12-24")):
        fails.append(f"case 5 no statement: rc {rc}")
    # 6. already recorded (day 1 again, with a different key served: must not even look)
    serve(world, "2026-12-20", pubB, stB)
    rc, out = run_step(world, "2026-12-20")
    if not (rc == 0 and "already recorded" in out and pinned(world) == pubA):
        fails.append(f"case 6 already recorded: rc {rc}")
    if verbose:
        for f in fails:
            print("  FAIL " + f)
    return fails


MUTANTS = [
    ("pin comparison inverted", "! cmp -s", "cmp -s"),
    ("pin failure no longer exits", "a rotation must be a stated change\"\n  exit 1", "a rotation must be a stated change\""),
    ("verify branch forced true", "if python -I ../main/tools/verify_witness_statement.py", "if true || python -I ../main/tools/verify_witness_statement.py"),
]


def main(argv):
    wf = os.path.join(ROOT, ".github", "workflows", "live-evidence-extras.yml")
    if len(argv) == 2 and argv[0] == "--workflow":
        wf = argv[1]
    if not shutil.which("openssl") or not shutil.which("bash"):
        print("workflow-steps: needs bash and openssl")
        return 1
    script = extract_step(wf, STEP)
    for needle in ("cmp -s", "verify_witness_statement.py", "already recorded"):
        if needle not in script:
            print(f"workflow-steps: the extracted step no longer contains '{needle}'; update this test")
            return 1
    tmp = tempfile.mkdtemp(prefix="wfsteps-")
    try:
        fails = cases(tmp, script, verbose=True)
        if fails:
            print(f"workflow-steps: {len(fails)} case(s) failed on the real step")
            return 1
        print("  ok    6 cases hold on the step text as committed")
        killed = 0
        for name, old, new in MUTANTS:
            if old not in script:
                print(f"  ??    mutant '{name}': pattern not found; the step text changed, update this test")
                continue
            mutated = script.replace(old, new, 1)
            f = cases(tmp, mutated, verbose=False)
            if f:
                killed += 1
                print(f"  ok    mutant '{name}' caught ({f[0].split(':')[0]})")
            else:
                print(f"  BAD   mutant '{name}' survived: the cases did not notice it")
        print(f"workflow-steps: all hold, {killed} of {len(MUTANTS)} mutants killed")
        return 0 if killed == len(MUTANTS) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
