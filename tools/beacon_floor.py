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

Added 2026-12-27, after two reviewers of the SCITT point-in-time vectors (ietf-wg-scitt/examples#11), Alex
Tikonoff and Konrad Gruszka, showed what the checks above let through:
  * started_at rule (always on): if the first record carries an integer started_at and the beacon's round is
    scheduled more than ONE PERIOD (30 s) after it, there is no floor. One period is the producer's own bound:
    the OCTA gateway stamps started_at, then asks the relay, and refuses a round more than one period ahead of
    that stamp. So an honest day can carry a round up to 30 s after started_at (a round published while the
    relay was being asked), and anything later is a record the producer would not have written. On the twelve
    live logs with a beacon up to 2026-12-25 the round is 0 to 28 s BEFORE started_at. started_at is
    self-declared, so this narrows what a forger can claim and does not replace the signature. A record without
    an integer started_at is read as before.
  * --bls (opt-in): also verify the drand BLS signature, from the log alone. Needs the py_ecc package; without it
    the run stops with exit 3 and says so (it never reports "verified" for a check it did not make). A v2 beacon
    whose signature does not verify for its round has no floor. A v1 beacon has no previous_signature, so its
    signature cannot be checked from the log and under --bls it has no floor. With --bls a floor line also
    carries "bls":"verified". Without --bls the output is what it was, and the signature is NOT checked.

  python3 -I tools/beacon_floor.py --bls live/<day>/journal.jsonl

Blast radius: reads the one file named; writes nothing; no network.
"""
import datetime, hashlib, json, sys

DRAND = {"chain_hash": "8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce",
         "genesis_time": 1595431050, "period": 30}


# drand default chain (pedersen-bls-chained) group public key, as https://api.drand.sh/<chain_hash>/info serves it
DRAND_PUBLIC_KEY = ("868f005eb8e6e4ca0a47c8a77ceaa5309a47978a7c71bc5cce96366b5d7a5699"
                    "37c529eeda66c7293784a9402801af31")


def bls_verifies(b):
    """True if the beacon's signature is the chain's signature for its round. Raises ImportError without py_ecc.
    Chained scheme: the signed message is SHA-256(previous_signature || round as 8 bytes, big-endian)."""
    from py_ecc.bls import G2Basic
    try:
        msg = hashlib.sha256(bytes.fromhex(b["previous_signature"]) + b["round"].to_bytes(8, "big")).digest()
        return bool(G2Basic.Verify(bytes.fromhex(DRAND_PUBLIC_KEY), msg, bytes.fromhex(b["signature"])))
    except ImportError:
        raise
    except Exception:
        return False  # not a point on the curve, or not in the group: refused


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def floor_of(first, bls=False):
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
    started = first.get("started_at")
    if isinstance(started, int) and not isinstance(started, bool) and t > started + DRAND["period"]:
        return None, "beacon round is more than one period after the record's own started_at"
    if bls:
        if b.get("v") != "octa.beacon.drand.v2":
            return None, "BLS not checkable from the log: no previous_signature (not a v2 beacon)"
        if not bls_verifies(b):
            return None, "BLS signature does not verify for this round"
    return t, ""


def main(path, bls=False):
    with open(path, encoding="utf-8") as f:
        line = f.readline()
    first = json.loads(line) if line.strip() else None
    try:
        t, why = floor_of(first, bls)
    except ImportError:
        print("beacon_floor: --bls needs the py_ecc package, which is not installed; nothing was verified",
              file=sys.stderr)
        return 3
    out = {"file": path, "floor": None if t is None else
           datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if t is not None:
        out["round"] = first["beacon"]["round"]
        if bls:
            out["bls"] = "verified"
    else:
        out["reason"] = why
    print(canon(out))
    return 0 if t is not None else 2


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--bls"]
    if len(args) != 1 or args[0].startswith("--"):
        sys.exit(__doc__)
    sys.exit(main(args[0], bls="--bls" in sys.argv[1:]))
