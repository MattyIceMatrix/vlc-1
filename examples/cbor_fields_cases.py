#!/usr/bin/env python3
"""Cases for the sha256-cbor-fields mechanism (1.4.14-draft). Standard library only.

    python3 examples/cbor_fields_cases.py

Builds a small synthetic chain in a temporary directory -- each record's hash is
SHA-256 over the deterministic CBOR array of its declared fields, the predecessor
link included -- and asserts what the checker says about it and about each way of
breaking it. Synthetic data: no producer wrote these records. Prints one line per
case and exits 1 if any case does not come out as stated.
"""
import copy, hashlib, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "..", "conformance.py")
FIELDS = [("n", "uint"), ("kind", "text"), ("body", "bytes-hex"), ("prev", "bytes-hex")]


def head(major, n):
    if n < 24:
        return bytes([major << 5 | n])
    for add, size in ((24, 1), (25, 2), (26, 4), (27, 8)):
        if n < 1 << (8 * size):
            return bytes([major << 5 | add]) + n.to_bytes(size, "big")


def enc(r):
    out = [head(4, len(FIELDS))]
    for f, t in FIELDS:
        v = r[f]
        if t == "uint":
            out.append(head(0, v))
        else:
            b = v.encode() if t == "text" else bytes.fromhex(v)
            out.append(head(3 if t == "text" else 2, len(b)) + b)
    return b"".join(out)


def chain(n=5):
    recs, prev = [], "00" * 32
    for i in range(1, n + 1):
        # a 300-byte body on record 3 exercises the two-byte length form
        r = {"n": i, "kind": "event" if i % 2 else "événement", "body": ("%02x" % (0xa0 + i)) * (300 if i == 3 else 4), "prev": prev}
        r["hash"] = hashlib.sha256(enc(r)).hexdigest()
        recs.append(r)
        prev = r["hash"]
    return recs


ADAPTER = {
    "name": "cbor-fields-cases", "producer": "synthetic", "description": "synthetic cases for sha256-cbor-fields",
    "record_class_field": "kind", "marker_classes": [], "non_event_classes": [],
    "integrity": {"mechanism": "sha256-cbor-fields", "hash_field": "hash", "prev_field": "prev",
                  "hash_fields": [f for f, _ in FIELDS], "cbor_types": dict(FIELDS), "root": {"kind": "zero"},
                  "ordinal": {"field": "n", "start": 1},
                  "primitive": "SHA-256", "documented": True, "primitive_documented": True},
    "loss": {"mode": "none", "note": "L1 mechanism cases only"},
    "coverage": {"mode": "none", "note": "L1 mechanism cases only"},
    "policy": {"mode": "none", "note": "L1 mechanism cases only"},
    "independence": {"mode": "self_reported", "audited_process_can_write_records": True, "boundary_statement": "synthetic"},
}


def run(d, name, recs, adapter=ADAPTER):
    lp, ap = os.path.join(d, name + ".jsonl"), os.path.join(d, name + ".adapter.json")
    with open(lp, "w", newline="\n") as f:
        f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n")
    json.dump(adapter, open(ap, "w"))
    p = subprocess.run([sys.executable, CHECK, "--log", lp, "--adapter", ap, "--json"], capture_output=True, text=True)
    try:
        return p.returncode, json.loads(p.stdout)["requirements"]["VLC-L1-1"]["status"]
    except (ValueError, KeyError):
        return p.returncode, "ERROR"


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        def case(name, recs, want, adapter=ADAPTER):
            nonlocal bad
            rc, got = run(d, name, recs, adapter)
            ok = got == want
            bad += not ok
            print(("ok    " if ok else "FAIL  ") + f"{name}: VLC-L1-1 {got}" + ("" if ok else f" (expected {want})"))

        base = chain()
        case("honest", base, "PASS")
        t = copy.deepcopy(base); t[1]["body"] = "ff" + t[1]["body"][2:]
        case("content-edited", t, "FAIL")
        case("interior-removed", base[:2] + base[3:], "FAIL")
        t = copy.deepcopy(base); t[1], t[2] = t[2], t[1]
        case("reordered", t, "FAIL")
        # removed, later links AND numbers re-derived by someone who can hash: the chain is
        # self-consistent again, and only a head held from before catches it (not L1-1's job)
        t = [dict(r) for r in base[:2] + base[3:]]
        prev = t[1]["hash"]
        for i, r in enumerate(t[2:], start=3):
            r["n"], r["prev"] = i, prev
            r["hash"] = hashlib.sha256(enc(r)).hexdigest(); prev = r["hash"]
        case("removed-and-rederived", t, "PASS")
        t = copy.deepcopy(base); t[2]["n"] = 3.0
        case("float-where-uint-declared", t, "FAIL")
        t = copy.deepcopy(base); t[2]["body"] = t[2]["body"].upper()
        case("upper-case-hex", t, "FAIL")
        t = copy.deepcopy(base); del t[2]["kind"]
        case("declared-field-absent", t, "FAIL")
        t = copy.deepcopy(base); t[2]["n"] = -3
        case("negative-where-uint-declared", t, "FAIL")
        # field order is the array order: the same fields declared in another order are another hash
        a = copy.deepcopy(ADAPTER); a["integrity"]["hash_fields"] = ["kind", "n", "body", "prev"]
        case("wrong-declared-order", base, "FAIL", a)
        # a malformed adapter is an error, not a verdict
        a = copy.deepcopy(ADAPTER); del a["integrity"]["cbor_types"]["body"]
        rc, got = run(d, "types-incomplete", base, a)
        ok = got == "ERROR" and rc != 0
        bad += not ok
        print(("ok    " if ok else "FAIL  ") + f"types-incomplete: adapter refused (exit {rc})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
