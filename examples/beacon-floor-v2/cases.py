#!/usr/bin/env python3
"""Cases for v2 beacons in tools/beacon_floor.py, with three planted bugs that must each be caught (added 2026-12-21).
The beacon is real: drand default round 6746006 (2026-12-21T00:00:00Z); its previous_signature is round 6746005's.
Blast radius: a self-created temp dir, removed on exit; runs python3 -I on copies of the tool. No network.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "..", "tools", "beacon_floor.py")
B = {"v": "octa.beacon.drand.v2",
     "chain_hash": "8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce",
     "round": 6746006, "round_time": 1797811200,
     "randomness": "39c5de73c0773a91a7ae55a696f584aae5885da1e371095db1eeddf4dce00130",
     "signature": "a8a1ca9b71625822f61ba8f6b13b92d702510390c00bca4090d8869f97346ae84346ca698c875de3d7fdbc34ac4b090001424e1e64becda3595ed85b083a0563e202bd7ebedc9a2be45d002e37bcd7bc16edb96667b931cd915bf1712260bc4a",
     "previous_signature": "986e7f6fddf387f75b75dcece1cf69f40a6c6b34172eb3b371a8e9611bbb8234b524b3d58acb0e639eb06bdf6773a5a005c2eb10558df067709909402ff8b9b5c92ddd5d10287124980022e96040a384907a45f2fc7a7bedbdf4b5e2ff4537ec"}
PREV_RANDOMNESS = "fecf3ae0706347981b1f516cb74372994a509466ffef1ecfc417967a44eaba23"  # round 6746005, as drand serves it


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def epoch(beacon):
    e = {"class": "EPOCH_START", "producer": "octa-test", "policy_digest": "p" * 64, "day": "2026-12-21",
         "started_at": 1797811230, "chain": "octa-chain.v2", "beacon": beacon}
    e["hash"] = hashlib.sha256(canon(e).encode()).hexdigest()
    return e


def without(d, k):
    return {x: y for x, y in d.items() if x != k}


CASES = [  # name, first record, expected floor or None
    ("honest v2", epoch(B), "2026-12-21T00:00:00Z"),
    ("v2 without previous_signature", epoch(without(B, "previous_signature")), None),
    ("previous_signature cut short", epoch({**B, "previous_signature": B["previous_signature"][2:]}), None),
    ("previous_signature upper case", epoch({**B, "previous_signature": B["previous_signature"].upper()}), None),
    ("previous_signature not hex", epoch({**B, "previous_signature": "zz" + B["previous_signature"][2:]}), None),
    ("previous_signature = signature", epoch({**B, "previous_signature": B["signature"]}), None),
    ("v1 label, no previous_signature (v1 rules)", epoch({**without(B, "previous_signature"), "v": "octa.beacon.drand.v1"}),
     "2026-12-21T00:00:00Z"),
    ("v2 with v1's checks failing", epoch({**B, "randomness": "0" * 64}), None),
]

MUTANTS = [
    ("v2 rule skipped", '    if b.get("v") == "octa.beacon.drand.v2":  #', '    if False:  #'),
    ("previous_signature shape not checked",
     '        if not (isinstance(ps, str) and len(ps) == 192 and all(c in "0123456789abcdef" for c in ps)):\n',
     '        if not isinstance(ps, str):\n'),
    ("previous_signature = signature accepted", '        if ps == sig:\n', '        if False:\n'),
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
    if hashlib.sha256(bytes.fromhex(B["previous_signature"])).hexdigest() != PREV_RANDOMNESS:
        print("beacon-floor-v2: the vector's previous_signature is not round 6746005's signature"); return 1
    tmp = tempfile.mkdtemp(prefix="vlc1-beacon-v2-")
    try:
        bad = run_all(TOOL, tmp)
        if bad:
            print("\n".join(bad)); print("beacon-floor-v2: FAIL"); return 1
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
        print(f"beacon-floor-v2: all hold, {killed} of {len(MUTANTS)} mutants killed")
        return 0 if killed == len(MUTANTS) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
