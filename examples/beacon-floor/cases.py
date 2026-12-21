#!/usr/bin/env python3
"""Cases for tools/beacon_floor.py, with three planted bugs that must each be caught (added 2026-12-21).
The beacon is real: drand default round 6722412 (2026-12-12T19:23:00Z), the round in sebbi.pro entry 11579.
Blast radius: a self-created temp dir, removed on exit; runs python3 -I on copies of the tool. No network.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "..", "tools", "beacon_floor.py")
B = {"v": "octa.beacon.drand.v1",
     "chain_hash": "8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce",
     "round": 6722412, "round_time": 1797103380,
     "randomness": "ba1244706fe09880f16caac158176d977e03a280c5fae7c1efbf83dc341927ff",
     "signature": "9048ef8d94c13b62ed0fb73573dc120e951a7b035c3b409cd440a9e6516efd635b707cfccb7ab7b155843b88c5b50fb307df6a7f2208424d6ab9094c08b0ed6bbffd0f0c5bd3acff915b1faa0b0289dd75740746ea04ade513ee3525571b3bb9"}


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def epoch(beacon=None, chain="octa-chain.v2", rehash=True, **extra):
    e = {"class": "EPOCH_START", "producer": "octa-test", "policy_digest": "p" * 64, "day": "2026-12-12",
         "started_at": 1797103400, **extra}
    if chain:
        e["chain"] = chain
    if beacon is not None:
        e["beacon"] = beacon
    e["hash"] = hashlib.sha256(canon(e).encode()).hexdigest() if rehash else "0" * 64
    return e


CASES = [  # name, first record, expected floor or None
    ("honest", epoch(B), "2026-12-12T19:23:00Z"),
    ("no beacon", epoch(), None),
    ("relay was down", epoch(beacon_unavailable="relay timeout"), None),
    ("v1 day", epoch(B, chain=None), None),
    ("beacon edited after hashing", {**epoch(B), "beacon": {**B, "round": 6722411, "round_time": 1797103350}}, None),
    ("randomness not from signature", epoch({**B, "randomness": "0" * 64}), None),
    ("round_time moved earlier", epoch({**B, "round_time": 1797100000}), None),
    ("other drand chain", epoch({**B, "chain_hash": "1" * 64}), None),
]

MUTANTS = [
    ("v2 check dropped", '    if first.get("chain") != "octa-chain.v2":\n', '    if False:\n'),
    ("root not recomputed", '    if hashlib.sha256(canon(body).encode()).hexdigest() != first.get("hash"):\n', '    if False:\n'),
    ("randomness not bound", '    if hashlib.sha256(sig_bytes).hexdigest() != rnd:\n', '    if False:\n'),
]


def run_all(tool, tmp):
    bad = []
    for i, (name, first, want) in enumerate(CASES):
        p = os.path.join(tmp, f"c{i}.jsonl")
        with open(p, "w") as f:
            f.write(canon(first) + "\n")
        r = subprocess.run([sys.executable, "-I", tool, p], capture_output=True, text=True, timeout=60)
        got = json.loads(r.stdout).get("floor") if r.stdout.strip() else "crash"
        if got != want:
            bad.append(f"{name}: got {got}, want {want}")
    return bad


def main():
    tmp = tempfile.mkdtemp(prefix="vlc1-beacon-")
    try:
        bad = run_all(TOOL, tmp)
        if bad:
            print("\n".join(bad)); print("beacon-floor: FAIL"); return 1
        src = open(TOOL).read()
        killed = 0
        for name, old, new in MUTANTS:
            assert src.count(old) == 1, name
            m = os.path.join(tmp, "mut.py")
            with open(m, "w") as f:
                f.write(src.replace(old, new))
            if run_all(m, tmp):
                killed += 1
            else:
                print(f"SURVIVED {name}")
        print(f"beacon-floor: all hold, {killed} of {len(MUTANTS)} mutants killed")
        return 0 if killed == len(MUTANTS) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
