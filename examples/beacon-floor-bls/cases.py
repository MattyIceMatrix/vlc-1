#!/usr/bin/env python3
"""Cases for the started_at rule and the opt-in --bls check in tools/beacon_floor.py, with planted bugs that
must each be caught (added 2026-12-27).

Why: two reviewers of the SCITT point-in-time vectors (ietf-wg-scitt/examples#11), Alex Tikonoff and Konrad
Gruszka, showed that a beacon with a wrong signature passes every check the tool made. Their cases are rebuilt
here on this suite's own test record. The beacons are real: drand default rounds 6746005 and 6746006.

  python3 -I examples/beacon-floor-bls/cases.py                 started_at cases always; BLS cases if py_ecc is there
  python3 -I examples/beacon-floor-bls/cases.py --require-bls   fail if the BLS cases cannot run (CI uses this)

The last line says which ran: "... BLS checked" or "... BLS NOT checked (py_ecc not installed)".
Blast radius: a self-created temp dir, removed on exit; runs python3 on copies of the tool. No network.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "..", "tools", "beacon_floor.py")
SIG_6746004 = ("b1a87ed464d06cd3b36cb520db2104e00da1444765b56d660aa9e226cc9a9ce1f0d0656306384af8c1d9ba5c9580dd260"
               "fd3aec812f69f47142658ff060290a095c3ca1fe0d9a624644910adb1950df6f69449638a06b206c5c0a5e904ec3500")
SIG_6746005 = ("986e7f6fddf387f75b75dcece1cf69f40a6c6b34172eb3b371a8e9611bbb8234b524b3d58acb0e639eb06bdf6773a5a0"
               "05c2eb10558df067709909402ff8b9b5c92ddd5d10287124980022e96040a384907a45f2fc7a7bedbdf4b5e2ff4537ec")
SIG_6746006 = ("a8a1ca9b71625822f61ba8f6b13b92d702510390c00bca4090d8869f97346ae84346ca698c875de3d7fdbc34ac4b0900"
               "01424e1e64becda3595ed85b083a0563e202bd7ebedc9a2be45d002e37bcd7bc16edb96667b931cd915bf1712260bc4a")
CHAIN = "8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce"
T6 = 1797811200  # round 6746006, 2026-12-21T00:00:00Z
STARTED = T6 + 60  # the test record says it was started at 00:01:00Z, the time of round 6746008


def beacon(rnd, sig, prev):
    return {"v": "octa.beacon.drand.v2", "chain_hash": CHAIN, "round": rnd, "round_time": T6 + (rnd - 6746006) * 30,
            "randomness": hashlib.sha256(bytes.fromhex(sig)).hexdigest(), "signature": sig, "previous_signature": prev}


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def epoch(b, started=STARTED):
    e = {"class": "EPOCH_START", "producer": "octa-test", "policy_digest": "p" * 64, "day": "2026-12-21",
         "chain": "octa-chain.v2", "beacon": b}
    if started is not None:
        e["started_at"] = started
    e["hash"] = hashlib.sha256(canon(e).encode()).hexdigest()
    return e


HONEST = beacon(6746006, SIG_6746006, SIG_6746005)
MADE_UP = (hashlib.sha256(b"made up 1").digest() * 3).hex()  # 96 bytes that are not a signature
V1 = {k: v for k, v in HONEST.items() if k != "previous_signature"}
V1["v"] = "octa.beacon.drand.v1"
F6, F5, F7, F8 = "2026-12-21T00:00:00Z", "2026-12-20T23:59:30Z", "2026-12-21T00:00:30Z", "2026-12-21T00:01:00Z"

PLAIN = [  # name, first record, expected floor without --bls
    ("honest, round before started_at", epoch(HONEST), F6),
    ("round scheduled exactly at started_at is accepted", epoch(HONEST, started=T6), F6),
    ("round one period after started_at: the producer's own bound, accepted", epoch(HONEST, started=T6 - 30), F6),
    ("round one period and one second after started_at", epoch(HONEST, started=T6 - 31), None),
    ("round a day later than started_at (made-up signature)", epoch(beacon(6748886, MADE_UP, SIG_6746005)), None),
    ("no started_at: read as before", epoch(HONEST, started=None), F6),
    ("started_at not an integer: read as before", epoch(HONEST, started="2026-12-21T00:01:00Z"), F6),
    ("wrong signature, round before started_at: passes WITHOUT --bls (that is what --bls is for)",
     epoch(beacon(6746007, SIG_6746006, SIG_6746005)), F7),
]
BLS = [  # name, first record, expected floor with --bls, expected "bls" field, optionally words the reason must hold
    ("honest round 6746006", epoch(HONEST), F6, "verified"),
    ("honest round 6746005 (the paired day)", epoch(beacon(6746005, SIG_6746005, SIG_6746004)), F5, "verified"),
    ("round 6746006's signature under round 6746007", epoch(beacon(6746007, SIG_6746006, SIG_6746005)), None, None),
    ("round 6746006's signature under round 6746008, scheduled at started_at",
     epoch(beacon(6746008, SIG_6746006, SIG_6746005)), None, None),
    ("96 made-up bytes as the signature", epoch(beacon(6746006, MADE_UP, SIG_6746005)), None, None),
    ("right signature, wrong previous_signature", epoch(beacon(6746006, SIG_6746006, SIG_6746004)), None, None),
    # the reason is checked here: without the v1 rule the case is still refused, but as a failed signature,
    # which would tell the reader something untrue about a v1 day
    ("v1 beacon: nothing to check the signature against", epoch(V1), None, None, "not a v2 beacon"),
]
RULE = '    if isinstance(started, int) and not isinstance(started, bool) and t > started + DRAND["period"]:\n'
PLAIN_MUTANTS = [
    ("started_at rule skipped", RULE, '    if False:\n'),
    ("the producer's one-period bound refused (an honest day would lose its floor)", RULE,
     RULE.replace(' + DRAND["period"]', '')),
    ("bound doubled", RULE, RULE.replace('DRAND["period"]', '2 * DRAND["period"]')),
]
BLS_MUTANTS = [
    ("BLS result ignored", '        if not bls_verifies(b):\n', '        if False:\n'),
    ("round left out of the signed message",
     'bytes.fromhex(b["previous_signature"]) + b["round"].to_bytes(8, "big")).digest()',
     'bytes.fromhex(b["previous_signature"])).digest()'),
    ("v1 beacon passes --bls unchecked", '        if b.get("v") != "octa.beacon.drand.v2":\n            return None, "BLS not',
     '        if False:\n            return None, "BLS not'),
    ("--bls flag dropped on the way in", "        t, why = floor_of(first, bls)\n", "        t, why = floor_of(first)\n"),
]


def run(tool, tmp, cases, bls):
    bad = []
    for i, case in enumerate(cases):
        name, first, want = case[0], case[1], case[2]
        p = os.path.join(tmp, f"c{i}.jsonl")
        with open(p, "w") as f:
            f.write(canon(first) + "\n")
        cmd = [sys.executable, tool] + (["--bls"] if bls else []) + [p]  # no -I: --bls needs the installed py_ecc
        r = subprocess.run(cmd if bls else [sys.executable, "-I", tool, p], capture_output=True, text=True, timeout=300)
        try:
            out = json.loads(r.stdout)
        except ValueError:
            bad.append(f"{name}: no JSON (exit {r.returncode}) {r.stderr.strip()[:120]}")
            continue
        if out.get("floor") != want:
            bad.append(f"{name}: got {out.get('floor')}, want {want}")
        if bls and out.get("bls") != case[3]:
            bad.append(f"{name}: bls field {out.get('bls')}, want {case[3]}")
        if bls and len(case) > 4 and case[4] not in (out.get("reason") or ""):
            bad.append(f"{name}: reason {out.get('reason')!r} lacks {case[4]!r}")
        if not bls and "bls" in out:
            bad.append(f"{name}: says bls without --bls")
    return bad


def mutants(src, tmp, muts, cases, bls):
    killed = 0
    for name, old, new in muts:
        assert src.count(old) == 1, name
        m = os.path.join(tmp, "mut.py")
        with open(m, "w") as f:
            f.write(src.replace(old, new))
        if run(m, tmp, cases, bls):
            killed += 1
        else:
            print(f"SURVIVED {name}")
    return killed


def no_library_is_loud(tmp):
    """With py_ecc hidden, --bls must stop with exit 3 and print no floor."""
    os.makedirs(os.path.join(tmp, "hide", "py_ecc"), exist_ok=True)
    with open(os.path.join(tmp, "hide", "py_ecc", "__init__.py"), "w") as f:
        f.write('raise ImportError("hidden for the test")\n')
    p = os.path.join(tmp, "honest.jsonl")
    with open(p, "w") as f:
        f.write(canon(epoch(HONEST)) + "\n")
    env = dict(os.environ, PYTHONPATH=os.path.join(tmp, "hide"))
    r = subprocess.run([sys.executable, TOOL, "--bls", p], capture_output=True, text=True, timeout=60, env=env)
    return r.returncode == 3 and not r.stdout.strip() and "nothing was verified" in r.stderr


def main():
    require = "--require-bls" in sys.argv[1:]
    try:
        import py_ecc.bls  # noqa: F401
        have = True
    except Exception:
        have = False
    tmp = tempfile.mkdtemp(prefix="vlc1-beacon-bls-")
    try:
        src = open(TOOL).read()
        bad = run(TOOL, tmp, PLAIN, False)
        if not no_library_is_loud(tmp):
            bad.append("--bls without py_ecc did not stop with exit 3 and an empty stdout")
        if have:
            bad += run(TOOL, tmp, BLS, True)
        elif require:
            bad.append("py_ecc is not installed and --require-bls was given")
        if bad:
            print("\n".join(bad)); print("beacon-floor-bls: FAIL"); return 1
        killed = mutants(src, tmp, PLAIN_MUTANTS, PLAIN, False)
        total = len(PLAIN_MUTANTS)
        if have:
            killed += mutants(src, tmp, BLS_MUTANTS, BLS, True)
            total += len(BLS_MUTANTS)
        tail = "BLS checked" if have else "BLS NOT checked (py_ecc not installed)"
        print(f"beacon-floor-bls: all hold, {killed} of {total} mutants killed, {tail}")
        return 0 if killed == total else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
