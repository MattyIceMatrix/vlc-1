#!/usr/bin/env python3
"""sha256-prev-jcs (1.4.17-draft): synthetic Agent Audit Trail sessions, each case stated before it runs.
Blast radius: writes only into a self-created temp dir, removed on exit. Standard library only.

    python3 examples/aat_prev_jcs_cases.py        # exit 0 iff every case comes out as stated

The trails are written here from the text of draft-sharif-agent-audit-trail-12 (SS3.1 fields, SS6.1 chain, SS8.1
genesis, SS8.3 close); they are first-party and synthetic. No third-party file or code is used.
"""
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import conformance as C  # noqa: E402

ADAPTER = os.path.join(os.path.dirname(HERE), "adapters", "aat-draft-sharif.json")


def jcs(o):  # exact RFC 8785 for the integers-and-BMP-strings JSON used here
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def rhash(rec):
    return hashlib.sha256(jcs({k: v for k, v in rec.items() if k != "batch"}).encode()).hexdigest()


def rec(n, action_type, detail, outcome="success", phase="concurrent"):
    return {
        "record_id": str(uuid.UUID(int=n + 1)), "timestamp": f"2026-12-15T07:17:{n:02d}.000Z",
        "agent_id": "urn:agent:example-office.builder",
        "principal": {"principal_type": "organization", "principal_id": "urn:org:example", "authority_ref": None},
        "agent_version": "1.0.0", "session_id": str(uuid.UUID(int=4242)), "action_type": action_type,
        "action_detail": detail, "outcome": outcome, "trust_level": "L1", "parent_record_id": None,
        "prev_hash": None, "record_phase": phase,
    }


def chain(records):
    out = copy.deepcopy(records)
    for i in range(1, len(out)):
        out[i]["prev_hash"] = rhash(out[i - 1])
        out[i]["parent_record_id"] = out[i - 1]["record_id"]
    return out


def session(n_tools=3, close=True):
    rs = [rec(0, "lifecycle", {"event": "session_start", "recording_mode": "self",
                               "enabled_tools": ["read_file", "write_file"]})]
    for k in range(n_tools):
        rs.append(rec(len(rs), "tool_call", {"tool_name": "write_file", "target": f"deliverables/d{k}.md"},
                      phase="pre_execution"))
    if close:
        rs.append(rec(len(rs), "lifecycle", {"event": "session_end", "record_count": len(rs) + 1},
                      phase="post_execution"))
    return chain(rs)


def grade(tmp, name, records, expect_head=None):
    p = os.path.join(tmp, name + ".jsonl")
    with open(p, "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")  # not JCS on disk: the hash is over the parsed record (SS6.1)
    rep = C.check(p, ADAPTER, expect_head=expect_head)
    req = rep["requirements"]
    l13 = (req.get("VLC-L1-3") or {}).get("status", "not reached")
    return rep["structural_level"], req["VLC-L1-1"]["status"], l13, req["VLC-L1-1"]["note"]


def main():
    tmp = tempfile.mkdtemp(prefix="vlc-aat-")
    ok = bad = 0
    try:
        honest = session()
        head = rhash(honest[-1])

        def case(name, want, got):
            nonlocal ok, bad
            if got == want:
                ok += 1
                print(f"ok    {name}")
            else:
                bad += 1
                print(f"FAIL  {name}: want {want}, got {got}")

        s, l11, l13, _ = grade(tmp, "honest", honest)
        case("honest closed session, log alone: chain holds, tail not established, L0", (0, "PASS", "FAIL"), (s, l11, l13))
        s, l11, l13, _ = grade(tmp, "honest-anchored", honest, expect_head=head)
        case("honest session against the anchored head of its close: L1", (1, "PASS", "PASS"), (s, l11, l13))

        edited = copy.deepcopy(honest)
        edited[2]["outcome"] = "denied"
        s, l11, _, note = grade(tmp, "edited", edited)
        case("an interior record edited: the next link breaks", ("FAIL", True), (l11, "does not link" in note))

        dropped = copy.deepcopy(honest)
        del dropped[2]
        s, l11, _, _ = grade(tmp, "dropped", dropped)
        case("an interior record removed: the link breaks", "FAIL", l11)

        swapped = copy.deepcopy(honest)
        swapped[1], swapped[2] = swapped[2], swapped[1]
        s, l11, _, _ = grade(tmp, "swapped", swapped)
        case("two records reordered: the link breaks", "FAIL", l11)

        forged = session(n_tools=1)  # the tail dropped and a new close written that links correctly
        forged[0], forged[1] = honest[0], honest[1]
        forged = chain(forged)
        s, l11, l13, _ = grade(tmp, "truncated-relinked", forged)
        case("tail truncated and a new close re-linked: passes on the log alone (the reason for --expect-head)",
             (0, "PASS", "FAIL"), (s, l11, l13))
        s, l11, _, _ = grade(tmp, "truncated-relinked-anchored", forged, expect_head=head)
        case("the same truncation against the anchored head: caught", ("FAIL", 0), (l11, s))

        g = copy.deepcopy(honest)
        g[0]["prev_hash"] = "0" * 64
        s, l11, _, _ = grade(tmp, "genesis-link", chain(g)[:1] + chain(g)[1:])
        case("a genesis record with a non-null prev_hash: refused", "FAIL", l11)

        batched = copy.deepcopy(honest)
        batched[2]["batch"] = {"merkle_root": "ab" * 32, "index": 0}
        s, l11, _, _ = grade(tmp, "batch-excluded", batched)
        case("a batch object added after the fact: outside the hash by SS6.1, chain still holds", "PASS", l11)

        signed = copy.deepcopy(honest)
        signed[2]["signature"] = "AAAA"
        s, l11, _, _ = grade(tmp, "signature-covered", signed)
        case("a signature field changed: covered by the next record's prev_hash, link breaks", "FAIL", l11)

        flt = session()
        flt[1]["action_detail"]["confidence"] = 0.92
        flt[1]["action_detail"]["ratio"] = 1e21
        flt = chain(flt)  # Python writes 0.92 and 1e+21 exactly as RFC 8785 does
        s, l11, _, _ = grade(tmp, "es-numbers", flt)
        case("non-integer numbers serialized as RFC 8785 requires (0.92, 1e+21): chain holds", "PASS", l11)

        big = session()
        big[1]["action_detail"]["count"] = 2 ** 53
        big = chain(big)
        s, l11, _, note = grade(tmp, "beyond-ijson", big)
        case("an integer beyond 2^53-1: not I-JSON, refused rather than guessed",
             ("FAIL", True), (l11, "2^53" in note))

        tomb = copy.deepcopy(honest)
        original = rhash(tomb[2])
        tomb[2] = dict(tomb[2], action_type="lifecycle", outcome="success",
                       action_detail={"event": "record_deleted", "deletion_reason": "gdpr_art17"},
                       tombstone_hash=original)
        s, l11, _, note = grade(tmp, "tombstone", tomb)
        case("a record erased and replaced by a tombstone carrying its original hash: passes, and is named",
             ("PASS", True), (l11, "tombstone" in note))
        tomb_bad = copy.deepcopy(tomb)
        tomb_bad[2]["tombstone_hash"] = "ab" * 32
        s, l11, _, _ = grade(tmp, "tombstone-wrong-hash", tomb_bad)
        case("a tombstone whose carried hash is not the erased record's: the next link breaks", "FAIL", l11)

        open_ = session(close=False)
        s, l11, l13, _ = grade(tmp, "no-close", open_)
        case("no close record: chain holds, truncation undetectable", ("PASS", "FAIL"), (l11, l13))

        try:
            ad = json.load(open(ADAPTER))
            del ad["integrity"]["prev_field"]
            ap = os.path.join(tmp, "bad-adapter.json")
            json.dump(ad, open(ap, "w"))
            C.check(os.path.join(tmp, "honest.jsonl"), ap)
            case("an adapter without prev_field: refused as malformed", "AdapterError", "accepted")
        except C.AdapterError:
            case("an adapter without prev_field: refused as malformed", "AdapterError", "AdapterError")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{ok}/{ok + bad} cases as stated")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
