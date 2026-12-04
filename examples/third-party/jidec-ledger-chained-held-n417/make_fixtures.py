#!/usr/bin/env python3
"""Fixtures for issue #37: a head held at an earlier length, for the JIDEC ledger's hash chain.

Standard library only. Run from anywhere:

    python3 -I -B make_fixtures.py --check
        Rebuilds every derived file in memory from export-424.jsonl and the signed event in held/, checks the
        event, and compares each file here byte for byte. Prints FIXTURES OK, or names what differs and exits 1.

    python3 -I -B make_fixtures.py --write
        Writes the derived files (the five other exports, held/held.json, EXPECTED.json, SHA256SUMS).

    python3 -I -B make_fixtures.py cut --from export.jsonl --n 424 --out export-424.jsonl
        Takes the first N entry lines of a JIDEC export byte for byte and appends the jidec-head-v1 end marker the
        ledger serves when it holds N entries. This is how export-424.jsonl was made.

export-424.jsonl is the input. Its lines 1 to 424 are the ledger's export (GET /ledger/export.jsonl) byte for byte,
from the copy horizon-shield keeps of it every day (workers/hs-ledger/nenrin/survive-v0/kept/export.jsonl at commit
fa464ff25c52758a4f0b2aa17e354053256f2db8, 2026-12-03T03:28:45Z, 429 entries, sha256 8b75986b...1c851). The ledger is
append-only, so the same 424 lines start today's export too. Line 425 is the end marker for n 424.

The recipes are the ledger's (workers/hs-ledger/src/chain_v1.mjs in ogasurfproject-jpg/horizon-shield):
    entry_sha256  = sha256(canon({n, schema, claim_sha256, created_at, prev_entry_sha256})), entry 1 links to 64 zeros,
                    an absent schema or created_at is left out, never null
    marker        = sha256(canon({n, schema: "jidec-head-v1", prev_entry_sha256: head, head})), where n is the last
                    entry's n (entries are numbered from 1 without gaps) and head is that entry's entry_sha256
    canon         = keys sorted, separators , and : without spaces, non-ASCII escaped

The NIP-01 and BIP-340 code below is a fixture-time check only: it confirms the held event before its values go into
held/held.json. Nothing in the conformance path depends on it; the cases pass the held values as plain hex.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ZERO = "0" * 64
MARKER_SCHEMA = "jidec-head-v1"
CHAIN_SCHEMA = "jidec-chain-v1"
BASE = "export-424.jsonl"
BASE_N = 424
HELD_N = 417
GONE = 420
GAP = "export-424-without-420.jsonl"
REN = "export-424-without-420-renumbered.jsonl"
ADAPTER = "adapters/jidec-ledger-chained-ordinal.json"
ADAPTER_PLAIN = "adapters/jidec-ledger-chained.json"
EVENT = "held/invinoveritas-witnessed-claim-n417.json"
EVENT_SERVED = {
    "served_by": ["wss://nos.lol"],
    "asked_without_it": ["wss://relay.primal.net", "wss://offchain.pub", "wss://nostr.mom", "wss://relay.nostr.net"],
    "not_reached": ["wss://relay.damus.io"],
    "taken_at": "2026-12-03, between 08:15 and 08:25 UTC",
    "how": "REQ with ids [the event id]; the event object cut out of the EVENT frame byte for byte",
}
# invinoveritas signs Nostr events with this BIP-340 key (its verifier_keys document and every event it publishes).
INVINOVERITAS_KEY = "6786e18a864893a900bd9858e650f67ccc3513f248fed374b591e2ff6922fbb7"
WITNESSED_SCHEMA = "invinoveritas.witnessed_claim.v1"
# A value from another log: invinoveritas's own chain head at its entry 281, signed by it (Nostr event
# 7206f1679cc35f8f9373cd9d8edd54d0baceeb004c08d68639ad2ca4600dbd9d) and kept in JIDEC ledger entry 423.
OTHER_LOG_HEAD = "1659a3bdc027ac296c86d3aeed638371fe9c5de5639a49552aa1f626a7e7ad8c"


# The sentences conformance.py 1.4.12-draft prints for VLC-L1-1 when --expect-prefix-head fails.
def no_prefix(value, n=None):
    where = "at length %d" % n if n is not None else "at any length"
    return ("no prefix produces the held value %s... %s: the log was rewritten at or below the held length, or it is "
            "a different log" % (value[:16], where))


def truncated(n, total):
    return "truncated below the held length: the value was held at length %d and the export holds %d record(s)" % (
        n, total)


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha(s):
    return hashlib.sha256(s if isinstance(s, bytes) else s.encode("utf-8")).hexdigest()


def dump(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=True)


def entry_hash(e, prev):
    body = {"n": e["n"], "claim_sha256": e["claim_sha256"], "prev_entry_sha256": prev}
    for k in ("schema", "created_at"):
        if isinstance(e.get(k), str):
            body[k] = e[k]
    return sha(canon(body))


def marker_hash(n, head):
    return sha(canon({"n": n, "schema": MARKER_SCHEMA, "prev_entry_sha256": head, "head": head}))


def marker_row(n, head):
    # the ledger's boundHeadRecord: these fields in this order
    return {"schema": MARKER_SCHEMA, "n": n, "head": head, "root": ZERO, "chain": CHAIN_SCHEMA,
            "prev_entry_sha256": head, "entry_sha256": marker_hash(n, head)}


def read_lines(path):
    with open(path, "rb") as f:
        b = f.read()
    if not b.endswith(b"\n") or b"\r" in b:
        raise SystemExit("%s: expected LF line ends and a final LF" % path)
    return b[:-1].split(b"\n")


def parse_export(lines):
    """-> entry rows (dicts, key order kept), the running heads after each entry; checks every link and the marker."""
    rows = [json.loads(l) for l in lines]
    if not rows or rows[-1].get("schema") != MARKER_SCHEMA:
        raise SystemExit("the export does not end in a %s marker" % MARKER_SCHEMA)
    entries, mk = rows[:-1], rows[-1]
    prev, heads = ZERO, []
    for i, e in enumerate(entries, 1):
        h = entry_hash(e, prev)
        if e.get("n") != i or e.get("prev_entry_sha256") != prev or e.get("entry_sha256") != h:
            raise SystemExit("the chain breaks at line %d" % i)
        heads.append(h)
        prev = h
    if mk != marker_row(len(entries), prev):
        raise SystemExit("the end marker is not the one the ledger serves for n %d" % len(entries))
    return entries, heads


def serialize(raw_lines, entries, upto=None):
    """entry lines byte for byte where unchanged, re-serialized where changed, then the end marker"""
    n = len(entries) if upto is None else upto
    out = []
    for i in range(n):
        out.append(raw_lines[i] if raw_lines[i] is not None else dump(entries[i]).encode())
    head = entries[n - 1]["entry_sha256"]
    out.append(dump(marker_row(n, head)).encode())
    return b"\n".join(out) + b"\n"


def rewritten(raw_lines, entries, at):
    """entry `at` gets another claim_sha256; that entry and every later one are re-derived, and the marker with them"""
    rows = [dict(e) for e in entries]
    raws = list(raw_lines[:len(entries)])
    rows[at - 1]["claim_sha256"] = sha("vlc-1 issue 37 fixture: JIDEC entry %d rewritten" % at)
    prev = rows[at - 2]["entry_sha256"] if at > 1 else ZERO
    for i in range(at - 1, len(rows)):
        rows[i]["prev_entry_sha256"] = prev
        rows[i]["entry_sha256"] = entry_hash(rows[i], prev)
        prev = rows[i]["entry_sha256"]
        raws[i] = None
    return serialize(raws, rows), rows


def without(raw_lines, entries, gone, renumber=False):
    """entry `gone` is removed and every later entry is re-linked to the one before it; the end marker is the recipe
    for the last entry's n and head. Keeping the numbers (the careless removal), every link and the marker recompute
    and only the sequence of n breaks. Renumbering the survivors (the careful removal) leaves no break at all."""
    rows, raws, prev = [], [], ZERO
    for i, e in enumerate(entries):
        if e["n"] == gone:
            continue
        if e["n"] > gone:
            e = dict(e)
            if renumber:
                e["n"] -= 1
            e["prev_entry_sha256"] = prev
            e["entry_sha256"] = entry_hash(e, prev)
            raws.append(dump(e).encode())
        else:
            raws.append(raw_lines[i])
        rows.append(e)
        prev = e["entry_sha256"]
    last = rows[-1]
    out = raws + [dump(marker_row(last["n"], last["entry_sha256"])).encode()]
    return b"\n".join(out) + b"\n"


def walk_problems(data):
    """-> (problems with the links and the marker, problems with the sequence of n), read from an export's bytes"""
    rows = [json.loads(l) for l in data[:-1].split(b"\n")]
    entries, mk = rows[:-1], rows[-1]
    links, seq, prev = [], [], ZERO
    for i, e in enumerate(entries, 1):
        if e.get("n") != i:
            seq.append("line %d holds n %s" % (i, e.get("n")))
        if e.get("prev_entry_sha256") != prev or e.get("entry_sha256") != entry_hash(e, prev):
            links.append("the link breaks at line %d" % i)
        prev = e.get("entry_sha256")
    if mk != marker_row(entries[-1]["n"], prev):
        links.append("the end marker does not bind the last entry")
    if mk.get("n") != len(entries):
        seq.append("the end marker says n %s over %d entries" % (mk.get("n"), len(entries)))
    return links, seq


# ---------------------------------------------------------------- the held event: NIP-01 id and BIP-340 signature
# Verification only, as BIP-340 and NIP-01 write them (from tools/peer_head/peer_head.py in horizon-shield, MIT).
_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
      0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0] and a[1] != b[1]:
        return None
    if a == b:
        lam = 3 * a[0] * a[0] * pow(2 * a[1], _P - 2, _P) % _P
    else:
        lam = (b[1] - a[1]) * pow(b[0] - a[0], _P - 2, _P) % _P
    x = (lam * lam - a[0] - b[0]) % _P
    return (x, (lam * (a[0] - x) - a[1]) % _P)


def _mul(pt, k):
    r = None
    for i in range(256):
        if (k >> i) & 1:
            r = _add(r, pt)
        pt = _add(pt, pt)
    return r


def _tagged(tag, msg):
    t = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(t + t + msg).digest()


def _lift_x(x):
    if x >= _P:
        return None
    c = (pow(x, 3, _P) + 7) % _P
    y = pow(c, (_P + 1) // 4, _P)
    if y * y % _P != c:
        return None
    return (x, y if y % 2 == 0 else _P - y)


def bip340_verify(msg, pubkey, sig):
    if len(msg) != 32 or len(pubkey) != 32 or len(sig) != 64:
        return False
    pt = _lift_x(int.from_bytes(pubkey, "big"))
    r = int.from_bytes(sig[:32], "big")
    s = int.from_bytes(sig[32:], "big")
    if pt is None or r >= _P or s >= _N:
        return False
    e = int.from_bytes(_tagged("BIP0340/challenge", sig[:32] + pubkey + msg), "big") % _N
    big_r = _add(_mul(_G, s), _mul(pt, _N - e))
    return big_r is not None and big_r[1] % 2 == 0 and big_r[0] == r


_BS = chr(92)
_ESC = {0x0A: _BS + "n", 0x22: _BS + '"', 0x5C: _BS + _BS, 0x0D: _BS + "r", 0x09: _BS + "t", 0x08: _BS + "b",
        0x0C: _BS + "f"}


def _s(x):
    return '"' + "".join(_ESC.get(ord(c), c) for c in x) + '"'


def nip01_id(ev):
    tags = "[" + ",".join("[" + ",".join(_s(v) for v in t) + "]" for t in ev["tags"]) + "]"
    s = "[0," + _s(ev["pubkey"]) + "," + str(ev["created_at"]) + "," + str(ev["kind"]) + "," + tags + "," \
        + _s(ev["content"]) + "]"
    return sha(s)


def check_event(raw):
    """-> the head and the marker the event holds, with what was checked; exits if any check fails"""
    ev = json.loads(raw)
    if sorted(ev) != ["content", "created_at", "id", "kind", "pubkey", "sig", "tags"]:
        raise SystemExit("the held event does not have exactly the seven NIP-01 fields")
    if nip01_id(ev) != ev["id"]:
        raise SystemExit("the held event's id is not the SHA-256 of its NIP-01 serialization")
    if ev["pubkey"] != INVINOVERITAS_KEY:
        raise SystemExit("the held event is not signed with invinoveritas's key")
    if not bip340_verify(bytes.fromhex(ev["id"]), bytes.fromhex(ev["pubkey"]), bytes.fromhex(ev["sig"])):
        raise SystemExit("the held event's BIP-340 signature does not verify")
    if ["schema", WITNESSED_SCHEMA] not in ev["tags"]:
        raise SystemExit("the held event is not an %s" % WITNESSED_SCHEMA)
    content = json.loads(ev["content"])
    body = json.loads(content["body"])
    if content.get("body_hash") != sha(content["body"]):
        raise SystemExit("the event's body_hash is not the SHA-256 of its body")
    if body.get("schema") != MARKER_SCHEMA or body.get("n") != HELD_N:
        raise SystemExit("the event's body is not the %s marker for n %d" % (MARKER_SCHEMA, HELD_N))
    if body.get("entry_sha256") != marker_hash(body["n"], body["head"]):
        raise SystemExit("the event's body does not follow the marker recipe")
    return {
        "event_id": ev["id"],
        "event_sha256": sha(raw),
        "event_bytes": len(raw),
        "signer": ev["pubkey"],
        "created_at": ev["created_at"],
        "kind": ev["kind"],
        "schema_tag": WITNESSED_SCHEMA,
        "body_hash": content["body_hash"],
        "witnessed_at": content.get("witnessed_at"),
        "source_as_declared": content.get("source"),
        "what_the_event_says_it_establishes": content.get("source_verification_note"),
        "n": body["n"],
        "head": body["head"],
        "marker": body["entry_sha256"],
        "checked": ["seven NIP-01 fields", "id = SHA-256 of the NIP-01 serialization", "BIP-340 signature verifies "
                    "against " + INVINOVERITAS_KEY, "tag schema " + WITNESSED_SCHEMA, "body_hash = SHA-256 of body",
                    "body is a jidec-head-v1 marker for n 417 that follows the marker recipe"],
    }


# ---------------------------------------------------------------- build
def build():
    raw_lines = read_lines(os.path.join(HERE, BASE))
    entries, heads = parse_export(raw_lines)
    if len(entries) != BASE_N:
        raise SystemExit("%s holds %d entries, not %d" % (BASE, len(entries), BASE_N))
    with open(os.path.join(HERE, EVENT), "rb") as f:
        raw_event = f.read()
    held = check_event(raw_event)
    if held["head"] != heads[HELD_N - 1] or held["marker"] != marker_hash(HELD_N, heads[HELD_N - 1]):
        raise SystemExit("the event's head and marker are not the ones %s gives at n %d" % (BASE, HELD_N))

    files = {}
    r417, rows417 = rewritten(raw_lines, entries, HELD_N)
    r418, _ = rewritten(raw_lines, entries, HELD_N + 1)
    files["export-424-rewritten-at-417.jsonl"] = r417
    files["export-424-rewritten-at-418.jsonl"] = r418
    files["export-416.jsonl"] = serialize(list(raw_lines), entries, upto=HELD_N - 1)
    fork_marker = marker_hash(HELD_N, rows417[HELD_N - 1]["entry_sha256"])
    # The twelfth case (from the review of #38): a prefix produces the held value, and the log does not verify.
    gap = without(raw_lines, entries, GONE)
    files[GAP] = gap
    links, seq = walk_problems(gap)
    if links:
        raise SystemExit("%s: a link or the end marker does not recompute (%s); the case needs them all to" % (GAP, links[0]))
    if seq[:1] != ["line %d holds n %d" % (GONE, GONE + 1)]:
        raise SystemExit("%s: the sequence of n should first break at line %d, not %s" % (GAP, GONE, seq[:1]))
    if gap.split(b"\n")[:HELD_N] != list(raw_lines[:HELD_N]):
        raise SystemExit("%s: lines 1 to %d should be export-424.jsonl's, byte for byte" % (GAP, HELD_N))
    # The thirteenth case (from the second review of #38): the careful removal. The survivors are renumbered, so there
    # is no gap for any walk to find; only a value held from after the removal catches it.
    ren = without(raw_lines, entries, GONE, renumber=True)
    files[REN] = ren
    if ren.split(b"\n")[:GONE - 1] != list(raw_lines[:GONE - 1]):
        raise SystemExit("%s: lines 1 to %d should be export-424.jsonl's, byte for byte" % (REN, GONE - 1))
    if json.loads(ren[:-1].split(b"\n")[-1])["n"] != BASE_N - 1:
        raise SystemExit("%s: the end marker should name n %d" % (REN, BASE_N - 1))
    for name, data in files.items():
        if name != GAP and walk_problems(data) != ([], []):
            raise SystemExit("%s should be a chain with no break" % name)

    values = {
        "marker_417": {"value": held["marker"], "at": HELD_N, "form": "marker",
                       "from": "the signed event in " + EVENT + " (content.body.entry_sha256)"},
        "head_417": {"value": held["head"], "at": HELD_N, "form": "head",
                     "from": "the signed event in " + EVENT + " (content.body.head)"},
        "fork_marker_417": {"value": fork_marker, "at": HELD_N, "form": "marker",
                            "from": "the marker at n 417 of export-424-rewritten-at-417.jsonl: a fork of the ledger "
                                    "that no prefix of export-424.jsonl produces (made here, nobody signed it)"},
        "other_log_head": {"value": OTHER_LOG_HEAD, "at": None, "form": "head",
                           "from": "invinoveritas's own chain head at its entry 281, from its signed Nostr event "
                                   "7206f1679cc35f8f9373cd9d8edd54d0baceeb004c08d68639ad2ca4600dbd9d as JIDEC ledger "
                                   "entry 423 keeps it: a value from another log"},
    }
    held_doc = {
        "schema": "vlc37-held-values-v0",
        "event": dict(held, file=EVENT, **EVENT_SERVED),
        "values": values,
    }
    files["held/held.json"] = (json.dumps(held_doc, indent=1, ensure_ascii=True) + "\n").encode()

    anchored = {"anchored_by_held_value": [1, HELD_N], "chain_consistent_only": [HELD_N + 1, BASE_N]}
    cases = [
        dict(id="P1", export=BASE, held="marker_417", arg=held["marker"] + "@417", expect="pass", matched_at=HELD_N,
             **anchored),
        dict(id="P2", export=BASE, held="head_417", arg=held["head"] + "@417", expect="pass", matched_at=HELD_N,
             **anchored),
        dict(id="P3", export=BASE, held="head_417", arg=held["head"], expect="pass", matched_at=HELD_N,
             note="without @N the report names the length at which the held head matched", **anchored),
        dict(id="P4", export="export-424-rewritten-at-418.jsonl", held="marker_417", arg=held["marker"] + "@417",
             expect="pass", matched_at=HELD_N,
             note="entry 418 was rewritten and the chain re-derived; the held value cannot see it, so the report must "
                  "say that records 418 to 424 are chain-consistent and bound only by the log's own end marker",
             **anchored),
        dict(id="F1", export="export-424-rewritten-at-417.jsonl", held="marker_417", arg=held["marker"] + "@417",
             expect="fail", failure=no_prefix(held["marker"], HELD_N)),
        dict(id="F2", export="export-424-rewritten-at-417.jsonl", held="head_417", arg=held["head"],
             expect="fail", failure=no_prefix(held["head"])),
        dict(id="F3", export="export-416.jsonl", held="marker_417", arg=held["marker"] + "@417", expect="fail",
             failure=truncated(HELD_N, HELD_N - 1)),
        dict(id="F4", export="export-416.jsonl", held="head_417", arg=held["head"] + "@417", expect="fail",
             failure=truncated(HELD_N, HELD_N - 1)),
        dict(id="F5", export="export-416.jsonl", held="head_417", arg=held["head"], expect="fail",
             failure=no_prefix(held["head"])),
        dict(id="F6", export=BASE, held="fork_marker_417", arg=fork_marker + "@417", expect="fail",
             failure=no_prefix(fork_marker, HELD_N)),
        dict(id="F7", export=BASE, held="other_log_head", arg=OTHER_LOG_HEAD, expect="fail",
             failure=no_prefix(OTHER_LOG_HEAD)),
        dict(id="F8", export=GAP, held="marker_417", arg=held["marker"] + "@417", expect="fail",
             failure="record %d carries n %d where %d is expected: the declared ordinal does not run 1, 2, ... without a "
                     "gap or a repeat, so a record was removed, inserted or reordered and the later links re-derived"
                     % (GONE - 1, GONE + 1, GONE),
             held_value_matches_prefix_at=HELD_N,
             note="entry %d was removed and entries %d to %d re-linked, keeping their n, and the end marker was "
                  "re-derived for n %d. Every link and the marker recompute and the held value matches the prefix "
                  "at %d; only the ordinal walk catches it. A prefix producing the held value is not the log "
                  "verifying. Under %s, which declares no ordinal, this file passes at %d (EXT-035)."
                  % (GONE, GONE + 1, BASE_N, BASE_N, HELD_N, ADAPTER_PLAIN, HELD_N)),
    ]
    # P5 sits with the other passes; every case names the adapter its verdict is for.
    cases.insert(4, dict(id="P5", export=REN, held="marker_417", arg=held["marker"] + "@417", expect="pass",
                         matched_at=HELD_N,
                         note="entry %d was removed and entries %d to %d renumbered to %d to %d, the links and the end "
                              "marker re-derived. No gap is left for the ordinal walk, and the held value cannot see a "
                              "change after %d: like P4, records %d to %d are chain-consistent and bound only by the "
                              "log's own end marker. Only a value held from after the removal catches it."
                              % (GONE, GONE + 1, BASE_N, GONE, BASE_N - 1, HELD_N, HELD_N + 1, BASE_N - 1),
                         anchored_by_held_value=[1, HELD_N], chain_consistent_only=[HELD_N + 1, BASE_N - 1]))
    cases = [dict(c, adapter=ADAPTER) for c in cases]
    expected = {
        "schema": "vlc37-expected-v0",
        "adapters": "every case names %s (VLC-1 1.4.10-draft, EXT-035). Under %s every verdict is the same except "
                    "F8, which passes at %d there because that adapter declares no ordinal." % (ADAPTER, ADAPTER_PLAIN,
                                                                                                HELD_N),
        "option": "--expect-prefix-head HEX[@N] (VLC-1 1.4.12-draft, EXT-036, issue 37). N is a length in records; "
                  "this ledger numbers its entries from 1, so the length is also the entry number n.",
        "marker_recipe": "sha256(canon({n, schema: \"jidec-head-v1\", prev_entry_sha256: head, head})), n = the last "
                         "entry's n, head = that entry's entry_sha256",
        "cases": cases,
        "run": "every case was run as written with conformance.py 1.4.12-draft at a3fa8c2, under both adapters. Under %s "
               "every verdict, matched_at, anchored_by_held_value and chain_consistent_only is as stated here, and "
               "each failure is the sentence the checker prints for VLC-L1-1. Under %s the same holds except F8, "
               "which passes at %d. selftest.sh runs all thirteen under both adapters." % (ADAPTER, ADAPTER_PLAIN,
                                                                                           HELD_N),
    }
    files["EXPECTED.json"] = (json.dumps(expected, indent=1, ensure_ascii=True) + "\n").encode()

    names = sorted([BASE, EVENT, "make_fixtures.py", "README.md"] + list(files))
    sums = []
    for name in names:
        if name in files:
            b = files[name]
        else:
            with open(os.path.join(HERE, name), "rb") as f:
                b = f.read()
        sums.append("%s  %s" % (sha(b), name))
    files["SHA256SUMS"] = ("\n".join(sums) + "\n").encode()
    return files


def cut(src, n, out):
    raw_lines = read_lines(src)
    entries, heads = parse_export(raw_lines)
    if n > len(entries):
        raise SystemExit("the export has only %d entries" % len(entries))
    data = serialize(list(raw_lines), entries, upto=n)
    with open(out, "wb") as f:
        f.write(data)
    print("wrote %s: entries 1..%d byte for byte, then the marker %s" % (out, n, marker_hash(n, heads[n - 1])))


def main(argv):
    if argv[:1] == ["cut"]:
        a = dict(zip(argv[1::2], argv[2::2]))
        return cut(a["--from"], int(a["--n"]), a["--out"])
    if argv not in (["--check"], ["--write"]):
        raise SystemExit(__doc__)
    files = build()
    if argv == ["--write"]:
        for name, b in files.items():
            with open(os.path.join(HERE, name), "wb") as f:
                f.write(b)
        print("wrote %d files" % len(files))
        return
    bad = []
    for name, b in sorted(files.items()):
        try:
            with open(os.path.join(HERE, name), "rb") as f:
                if f.read() != b:
                    bad.append(name)
        except FileNotFoundError:
            bad.append(name + " (missing)")
    if bad:
        print("DIFFERS: " + ", ".join(bad))
        sys.exit(1)
    print("FIXTURES OK (%d files rebuilt and equal; the held event's id and BIP-340 signature verify)" % len(files))


if __name__ == "__main__":
    main(sys.argv[1:])
