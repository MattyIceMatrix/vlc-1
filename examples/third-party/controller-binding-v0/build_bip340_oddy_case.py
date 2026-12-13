"""Builds one proposed controller-binding-v0 vector: a bip340 signature whose R has odd y.
Blast radius: writes proposed_case_bip340_odd_y.json next to this script only.
Usage: python3 -I build_bip340_oddy_case.py <vectors.json> [vlc-1 checkout; default: this repository] Uses the vectors'
published TEST-ONLY operator-nostr key. A correct BIP-340 verifier refuses it; one that skips the
even-y rule accepts it, and no vector in the set at ef18b6f/0b72069 tells the two apart."""
import copy, hashlib, json, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import bip340 as b
_HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__))
vec = json.load(open(sys.argv[1]))
base = next(c for c in vec["cases"] if c["id"] == "valid-nostr-key")
d0 = int.from_bytes(hashlib.sha256(vec["test_keys"]["keys"]["operator-nostr"]["seed_label"].encode()).digest(), "big")
Pt = b._mul(b.G, d0); d = d0 if Pt[1] % 2 == 0 else b.N - d0
pk = Pt[0].to_bytes(32, "big"); assert pk.hex() == vec["test_keys"]["keys"]["operator-nostr"]["public"]
rec = json.loads(base["inputs"]["binding"]["octets_text"])
i = rec["keys"].index(pk.hex()); old = rec["sigs"][i]["sig"]
sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else __import__("os").path.join(_HERE, "..", "..", "..")); from conformance import canon_jcs
octets = canon_jcs({k: v for k, v in rec.items() if k != "sigs"}).encode()
content = "controller-binding/0:" + hashlib.sha256(octets).hexdigest()
ev = json.dumps([0, pk.hex(), old["created_at"], 3374, [], content], separators=(",", ":"))
eid = hashlib.sha256(ev.encode()).digest()
assert b.verify(pk, eid, bytes.fromhex(old["sig"])), "published signature should verify"
j = 0
while True:
    k = int.from_bytes(hashlib.sha256(b"cb-v0 proposed case: R with odd y %d" % j).digest(), "big") % b.N
    R = b._mul(b.G, k)
    if R[1] % 2 == 1: break
    j += 1
rx = R[0].to_bytes(32, "big")
e = int.from_bytes(b._tagged("BIP0340/challenge", rx + pk + eid), "big") % b.N
sig = rx + ((k + e * d) % b.N).to_bytes(32, "big")
assert not b.verify(pk, eid, sig)
case = copy.deepcopy(base)
rec["sigs"][i]["sig"] = {"created_at": old["created_at"], "sig": sig.hex()}
case["id"] = "nostr-sig-r-odd-y"
case["title"] = "The Nostr half's BIP-340 signature has an R with odd y: it does not verify"
case["cites"] = ["CB §4.1", "BIP-340 (verification: fail if not has_even_y(R))"]
case["inputs"]["binding"]["octets_text"] = json.dumps(rec, separators=(",", ":"), ensure_ascii=False, sort_keys=True)
exp = case["expected"]["binding"]
exp["properties"] = {"controller_binding_form": "PASS", "controller_binding_signatures": "FAIL",
                     "controller_binding_window": "PASS", "controller_binding_revocation": "NOT_CHECKED"}
exp["proves"] = []; exp["binds_pair"] = False; exp["applies"] = False
case["expected"]["fails"] = ["controller_binding_signatures"]
json.dump(case, f := open(__import__("os").path.join(_HERE, "proposed_case_bip340_odd_y.json"), "w"), indent=2, ensure_ascii=False)
f.write("\n"); f.close()
print("built", case["id"], "nonce tries", j + 1)
