#!/usr/bin/env python3
"""Not-before floor of one OCTA day, from the drand beacon in its EPOCH_START (added 2026-12-21).

  python3 -I tools/beacon_floor.py live/<day>/journal.jsonl

Prints one JSON line. "floor" is the drand round time when all of these hold:
  * the first record is a v2 EPOCH_START (chain "octa-chain.v2") whose hash is SHA-256 of the whole record
    without "hash", so the beacon is inside the day's root;
  * the beacon names the pinned drand default chain, randomness == SHA-256(signature), and round_time is
    genesis + (round - 1) * period.
Otherwise "floor" is null and "reason" says why. Every later record of the day chains from that root, so it
was written after the floor. Not checked here: the BLS signature (the record keeps it, so it can be checked
against the drand public key), and the rest of the chain (conformance.py does that).
A v2 beacon ("octa.beacon.drand.v2") must also carry previous_signature (192 lowercase hex characters, not equal
to signature): the default network is chained, so with it the BLS signature can be checked from the log alone.

Blast radius: reads the one file named; writes nothing; no network.
"""
import datetime, hashlib, json, sys

DRAND = {"chain_hash": "8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce",
         "genesis_time": 1595431050, "period": 30}


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def floor_of(first):
    if not isinstance(first, dict) or first.get("class") != "EPOCH_START":
        return None, "first record is not EPOCH_START"
    if first.get("chain") != "octa-chain.v2":
        return None, "not a v2 day: the root does not cover the EPOCH_START, so a beacon there proves nothing"
    body = {k: v for k, v in first.items() if k != "hash"}
    if hashlib.sha256(canon(body).encode()).hexdigest() != first.get("hash"):
        return None, "EPOCH_START hash does not match its contents"
    b = first.get("beacon")
    if b is None:
        why = first.get("beacon_unavailable")
        return None, f"no beacon ({why})" if why else "no beacon"
    if not isinstance(b, dict) or b.get("chain_hash") != DRAND["chain_hash"]:
        return None, "beacon is not from the pinned drand default chain"
    r, rnd, sig = b.get("round"), b.get("randomness"), b.get("signature")
    if not isinstance(r, int) or isinstance(r, bool) or r < 1:
        return None, "bad round"
    try:
        sig_bytes = bytes.fromhex(sig) if isinstance(sig, str) and len(sig) == 192 else None
    except ValueError:
        sig_bytes = None
    if sig_bytes is None:
        return None, "bad signature"
    if hashlib.sha256(sig_bytes).hexdigest() != rnd:
        return None, "randomness is not SHA-256(signature)"
    t = DRAND["genesis_time"] + (r - 1) * DRAND["period"]
    if b.get("round_time") != t:
        return None, "round_time does not match the drand schedule"
    if b.get("v") == "octa.beacon.drand.v2":  # v2 (added 2026-12-21) also records previous_signature
        ps = b.get("previous_signature")
        if not (isinstance(ps, str) and len(ps) == 192 and all(c in "0123456789abcdef" for c in ps)):
            return None, "bad previous_signature"
        if ps == sig:
            return None, "previous_signature equals signature"
    return t, ""


def main(path):
    with open(path, encoding="utf-8") as f:
        line = f.readline()
    first = json.loads(line) if line.strip() else None
    t, why = floor_of(first)
    out = {"file": path, "floor": None if t is None else
           datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if t is not None:
        out["round"] = first["beacon"]["round"]
    else:
        out["reason"] = why
    print(canon(out))
    return 0 if t is not None else 2


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
