#!/usr/bin/env python3
"""Independent check of controller-binding-v0 vectors: digest, form, Ed25519 signatures, window,
revocation and the complete-list declaration. Written 2026-12-12 from the text of
spec/controller-binding-v0.md (CB) only, with VLC-1's own JCS and strict Ed25519 verifier;
bip340 added 2026-12-13 (bip340.py, written from the BIP-340 text).
It imports nothing from agent-action-capsule; the vectors are read as data.

    python3 -I check_cb_v0.py <vectors.json> [vlc-1 checkout; default: this repository]

Not covered, reported as NOT RUN rather than guessed: the credential, issuer_independence, the
halves' own signatures, `proves`.
Blast radius: reads the two paths given; writes nothing. No network.
"""
import hashlib
import json
import re
import sys
from datetime import datetime, timezone

_HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__))
VEC = sys.argv[1]
VLC = sys.argv[2] if len(sys.argv) > 2 else __import__("os").path.join(_HERE, "..", "..", "..")
sys.path.insert(0, VLC)
from conformance import canon_jcs, ed25519_verify  # noqa: E402
sys.path.insert(0, _HERE)
import bip340  # noqa: E402


def sig_ok(typ, key_hex, version, octets, sig):
    """CB §4.1: verify one signature by key type. Malformed is simply False."""
    if typ == "ed25519":
        return isinstance(sig, str) and bool(HEX128.match(sig)) and ed25519_verify(bytes.fromhex(key_hex), octets, bytes.fromhex(sig))
    if typ == "bip340":
        if not (isinstance(sig, dict) and set(sig) == {"created_at", "sig"}):
            return False
        ca, sg = sig["created_at"], sig["sig"]
        if isinstance(ca, bool) or not isinstance(ca, int) or not (0 <= ca <= 2 ** 53 - 1):
            return False
        if not (isinstance(sg, str) and HEX128.match(sg)) or not re.match(r"^[0-9a-f]{64}$", key_hex):
            return False
        content = version + ":" + hashlib.sha256(octets).hexdigest()
        ev = json.dumps([0, key_hex, ca, 3374, [], content], separators=(",", ":"), ensure_ascii=False)
        eid = hashlib.sha256(ev.encode("utf-8")).digest()
        return bip340.verify(bytes.fromhex(key_hex), eid, bytes.fromhex(sg))
    return False

HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX128 = re.compile(r"^[0-9a-f]{128}$")
TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
KNOWN_TYPES = {"ed25519", "bip340"}
METHODS = {"same_controller_asserted": "dual_signature/0", "delegated_by": "dual_signature/0",
           "same_organization_credentialed": "dual_signature_credential/0"}
ADDED = {"same_controller_asserted": set(), "delegated_by": {"delegator"},
         "same_organization_credentialed": {"credential"}}
BASE = {"binding_version", "claim", "method", "keys", "issued_at", "not_before", "not_after",
        "revocation", "nonce", "sigs"}


class Skip(Exception):
    pass


def t(s):
    if not isinstance(s, str) or not TIME.match(s):
        return None
    try:
        return int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    except ValueError:
        return None


def no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"duplicate member {k}")
        d[k] = v
    return d


def parse(text):
    return json.loads(text, object_pairs_hook=no_dupes)


def signing_input(rec):
    return canon_jcs({k: v for k, v in rec.items() if k != "sigs"}).encode("utf-8")


def form_ok(rec):
    """CB §3.1, §3.2."""
    if not isinstance(rec, dict):
        return False
    claim = rec.get("claim")
    if claim not in METHODS:
        return False
    allowed = BASE | ADDED[claim] | {"key_types"}
    need = BASE | ADDED[claim]
    if set(rec) - allowed or need - set(rec):
        return False
    if rec["binding_version"] != "controller-binding/0" or rec["revocation"] != "revocation_statement/0":
        return False
    m = rec["method"]
    if not isinstance(m, str) or any(m == mm for c, mm in METHODS.items() if c != claim and mm != METHODS[claim]):
        return False
    keys = rec["keys"]
    if not (isinstance(keys, list) and len(keys) == 2 and keys[0] != keys[1] and keys == sorted(keys)
            and all(isinstance(k, str) for k in keys)):
        return False
    kt = rec.get("key_types", ["ed25519", "ed25519"])
    if not (isinstance(kt, list) and len(kt) == 2 and all(isinstance(x, str) for x in kt)):
        return False
    for k, typ in zip(keys, kt):
        if typ == "ed25519" and not HEX64.match(k):
            return False
    a, b, c = t(rec["issued_at"]), t(rec["not_before"]), t(rec["not_after"])
    if None in (a, b, c) or not (b <= a < c):
        return False
    if not isinstance(rec["nonce"], str) or not rec["nonce"]:
        return False
    if "bip340" in kt and not re.match(r"^[0-9a-f]{32,}$", rec["nonce"]):
        return False
    if claim == "delegated_by" and rec["delegator"] not in keys:
        return False
    if not isinstance(rec["sigs"], list):
        return False
    return True


def signatures(rec, impl_methods):
    kt = rec.get("key_types", ["ed25519", "ed25519"])
    if rec["method"] not in impl_methods or any(x not in KNOWN_TYPES for x in kt):
        return "NOT_CHECKED"
    sigs, keys, msg = rec["sigs"], rec["keys"], signing_input(rec)
    if len(sigs) != 2:
        return "FAIL"
    for s, k, typ in zip(sigs, keys, kt):
        if not (isinstance(s, dict) and set(s) == {"key_id", "sig"} and s["key_id"] == k):
            return "FAIL"
        if not sig_ok(typ, k, "controller-binding/0", msg, s["sig"]):
            return "FAIL"
    return "PASS"


def statement_applies(text, digest, rec):
    """CB §5. Returns revoked_at (seconds) if the statement applies, else None."""
    try:
        st = parse(text) if isinstance(text, str) else text
    except ValueError:
        return None
    if not (isinstance(st, dict) and set(st) == {"revocation_version", "binding", "key_id", "revoked_at", "sig"}):
        return None
    if st["revocation_version"] != "controller-binding-revocation/0" or st["binding"] != digest:
        return None
    if st["key_id"] not in rec["keys"] or t(st["revoked_at"]) is None:
        return None
    typ = rec.get("key_types", ["ed25519", "ed25519"])[rec["keys"].index(st["key_id"])]
    if typ not in KNOWN_TYPES:
        return None  # a key type no verifier knows: the sig cannot verify, so it does not apply
    msg = canon_jcs({k: v for k, v in st.items() if k != "sig"}).encode("utf-8")
    return t(st["revoked_at"]) if sig_ok(typ, st["key_id"], "controller-binding-revocation/0", msg, st["sig"]) else None


def declaration_counts(decl, list_octets, digest, Ts, E):
    """CB §5.1."""
    want = {"profile", "asserted_by", "binding", "list_digest", "as_of", "max_age"}
    if not (isinstance(decl, dict) and set(decl) == want):
        return False
    if not (isinstance(decl["profile"], str) and isinstance(decl["asserted_by"], str)):
        return False
    ma = decl["max_age"]
    if isinstance(ma, bool) or not isinstance(ma, int) or not (0 <= ma <= 2 ** 53 - 1):
        return False
    as_of = t(decl["as_of"])
    if as_of is None or decl["binding"] != digest:
        return False
    if decl["list_digest"] != hashlib.sha256(list_octets).hexdigest():
        return False
    try:
        if not isinstance(json.loads(list_octets), list):
            return False
    except ValueError:
        return False
    if not Ts or any(as_of < T for T in Ts):
        return False
    return as_of <= E and E - as_of <= ma


def run(case):
    inp, exp, pins = case["inputs"], case["expected"]["binding"], case["pins"]
    rec = parse(inp["binding"]["octets_text"])
    got = {}
    digest = hashlib.sha256(signing_input(rec)).hexdigest()
    if "binding_digest" in exp:
        got["binding_digest"] = digest
    if not form_ok(rec):
        got["properties"] = {"controller_binding_form": "FAIL"}
        return got
    Ts = [t(parse(h["octets_text"])["issued_at"]) for h in inp["halves"]]
    E = t(pins["evaluation_time"])
    props = {"controller_binding_form": "PASS",
             "controller_binding_signatures": signatures(rec, pins["verification_policy"]["binding_methods_implemented"]),
             "controller_binding_window": "PASS" if all(t(rec["not_before"]) <= T < t(rec["not_after"]) for T in Ts) else "FAIL"}
    received = [s["octets_text"] for s in inp.get("revocations", [])]
    counts = False
    rl = inp.get("revocation_list")
    if rl is not None:
        octs = rl["octets_text"].encode("utf-8")
        try:
            lst = json.loads(octs)
        except ValueError:
            lst = None
        if isinstance(lst, list):
            received += [canon_jcs(x) if isinstance(x, dict) else x for x in lst]
        counts = declaration_counts(rl["declaration"], octs, digest, Ts, E)
        d = rl["declaration"] if isinstance(rl["declaration"], dict) else {}
        got["revocation_list"] = {
            "profile": d.get("profile") if isinstance(d.get("profile"), str) else "",
            "asserted_by": d.get("asserted_by") if isinstance(d.get("asserted_by"), str) else "",
            "list_digest": hashlib.sha256(octs).hexdigest(),
            "as_of": d.get("as_of") if isinstance(d.get("as_of"), str) else "",
            "counts": counts}
    revoked = [r for r in (statement_applies(s, digest, rec) for s in received) if r is not None]
    if any(r <= T for r in revoked for T in Ts):
        props["controller_binding_revocation"] = "FAIL"
    else:
        props["controller_binding_revocation"] = "PASS" if counts else "NOT_CHECKED"
    got["properties"] = {k: v for k, v in props.items() if k in exp.get("properties", {})}
    return got


def main():
    v = json.load(open(VEC, encoding="utf-8"))
    agree, differ, skipped = [], [], []
    for case in v["cases"]:
        exp = case["expected"]["binding"]
        try:
            got = run(case)
        except Skip as s:
            skipped.append((case["id"], str(s)))
            continue
        diffs = []
        for k, g in got.items():
            e = exp.get(k)
            if k == "properties":
                for p, gv in g.items():
                    if e.get(p) != gv:
                        diffs.append(f"{p}: expected {e.get(p)}, independent {gv}")
            elif e != g:
                diffs.append(f"{k}: expected {e}, independent {g}")
        (differ if diffs else agree).append((case["id"], diffs))
    print(f"controller-binding-v0: {len(v['cases'])} cases; agree {len(agree)}, differ {len(differ)}, not run {len(skipped)}")
    for cid, d in differ:
        print(f"  DIFFER {cid}: " + "; ".join(d))
    for cid, why in skipped:
        print(f"  NOT RUN {cid}: {why}")
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
