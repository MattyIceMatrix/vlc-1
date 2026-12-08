#!/usr/bin/env python3
"""SYNTHETIC: a proposed L2 shape for the invinoveritas verdict ledger, graded end to end.

Everything here is fabricated by this script. It is not the invinoveritas
ledger's output and is not endorsed by its operator, who had published no
checkpoint when this was written (2026-12-05). It shows what the reference
checker would read if one were published in this form, and what it refuses.
Since 2026-12-08 the real ledger carries one (entry 448); its grade is on
vlc-1 PR 3, not here. These cases stay synthetic.

The ledger's chain (chain_spec, GET /ledger) is

    content_hash = sha256(json.dumps(record, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")))
    head_hash    = sha256(content_hash + "|" + prev_head_hash)

so the entry hash covers one thing, the content digest. A checkpoint's counts
written on the export line would sit outside every hash. They are inside it
when the line carries the record's canonical bytes and the checker verifies
that their SHA-256 is content_hash (record binding, extended to this mechanism
in 1.4.13-draft, EXT-037). The chain itself does not change.

Self-check builds ten trails and asserts each verdict:

  trail.jsonl                    honest, two windows              -> structural L2
  trail-tail.jsonl               honest + 3 entries after the
                                 last checkpoint                  -> structural L2, tail reported
  trail-undercount.jsonl         a window's received lowered,
                                 chain re-derived                 -> window does not close
  trail-hidden-drop.jsonl        entry removed inside a declared
                                 window, chain re-derived         -> below L2
  trail-tail-gap.jsonl           entry removed from the tail      -> below L2
  trail-counts-edited.jsonl      the checkpoint's bytes changed,
                                 hashes left alone                -> refused: bytes do not hash
                                                                     to content_hash (L0)
  trail-counts-on-line.jsonl     the same counts written on the
                                 line, not in the record          -> VLC-L1-1 fails: an unbound
                                                                     class cannot be a declaration
  trail-line-numbers-changed     the line's entry numbers changed,
                                 the records untouched            -> structural L2: the number
                                                                     is read from the bound record
  trail-no-bytes.jsonl           the honest chain exported
                                 without record_canonical         -> structural L1, as today
  (adapter variant)              counts read from the line with
                                 a bound class                    -> VLC-L2-3 fails (EXT-037)

Run:  python3 examples/third-party/invinoveritas-l2-record-bound-synthetic/build_and_check.py
Blast radius: writes only into this example's own directory. No network.
"""
import copy
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, REPO)
from conformance import check  # noqa: E402

ADAPTER = os.path.join(REPO, "adapters", "invinoveritas-ledger-l2.json")
AD = json.load(open(ADAPTER))
ROOT = AD["integrity"]["root"]["value"]
CHECKPOINT = "invinoveritas.ledger_checkpoint.v1"
FIRST = AD["loss"]["ordinal_start"]


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def canonical(record):
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Ledger:
    """Entries as (entry number, record). Lines are derived, so re-deriving after a change is one call."""

    def __init__(self):
        self.entries = []

    # Every record carries its own entry number, as the live ledger's records do
    # (operator, vlc-1 PR 3, 2026-12-05): it is inside content_hash, so the
    # adapter reads the number from the bound record, not from the line.
    def _next(self):
        return FIRST + len(self.entries)

    def verdict(self, i):
        self.entries.append({"entry": self._next(), "synthetic": True, "kind": "pre_action_verdict",
                             "subject": f"synthetic decision {i}", "verdict": "allow" if i % 3 else "refuse"})

    def checkpoint(self, frm, to, received, refused, lost):
        self.entries.append({"entry": self._next(), "schema": CHECKPOINT, "synthetic": True,
                             "production_count": {"from": frm, "to": to, "received": received,
                                                  "refused": refused, "lost": lost}})

    def lines(self, with_bytes=True):
        prev, out = ROOT, []
        for rec in self.entries:
            text = canonical(rec)
            ch = sha(text)
            head = sha(ch + "|" + prev)
            line = {"class": "ledger-entry", "entry": rec["entry"],
                    "content_hash": ch, "prev_head_hash": prev, "head_hash": head}
            if with_bytes:
                line["record_canonical"] = text
            out.append(line)
            prev = head
        # The export ends as the live one does: the newest head event, whose JSON
        # content states the head. It is not a chain link and carries no signature
        # here (synthetic), so VLC-L1-3 rests on --expect-head, as in the live adapter.
        if out:
            last = out[-1]
            content = canonical({"schema": "invinoveritas.ledger_chain_head.v1", "entry": last["entry"],
                                 "content_hash": last["content_hash"], "prev_head_hash": last["prev_head_hash"],
                                 "head_hash": last["head_hash"]})
            out.append({"class": "chain-head", "synthetic": True, "kind": 30078, "content": content})
        return out, prev


def honest(tail=0):
    L = Ledger()
    for i in range(5):                      # entries 40..44
        L.verdict(i)
    L.checkpoint(40, 44, 7, 1, 1)           # 5 written + 1 refused + 1 lost = 7 received; this is entry 45
    for i in range(5, 9):                   # entries 46..49
        L.verdict(i)
    L.checkpoint(45, 49, 6, 1, 0)           # entry 45 (the checkpoint) + 4 written + 1 refused = 6; this is entry 50
    for i in range(tail):                   # entries after the last checkpoint
        L.verdict(100 + i)
    return L


def write(name, lines):
    path = os.path.join(HERE, name)
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n")
    return path


def grade(path, head, adapter=ADAPTER):
    try:
        rep = check(path, adapter, expect_head=head)
    except Exception as e:                   # a refused log has no report
        return None, {"REFUSED"}, {"refused": str(e)}
    fails = {rid for rid, r in rep["requirements"].items() if r["status"] == "FAIL"}
    return rep.get("structural_level"), fails, rep


def note(rep, rid):
    return rep.get("requirements", {}).get(rid, {}).get("note", "") or rep.get("refused", "")


def main():
    results = {}

    lines, head = honest().lines()
    s, fails, rep = grade(write("trail.jsonl", lines), head)
    print(f"honest:            structural L{s}")
    assert s is not None and s >= 2, f"honest must reach L2; fails {sorted(fails)}: {note(rep, 'VLC-L2-5')}"
    assert rep["requirements"]["VLC-L2-3"]["status"] == "PASS"
    results["trail.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    lines, head = honest(tail=3).lines()
    s, fails, rep = grade(write("trail-tail.jsonl", lines), head)
    print(f"honest + tail:     structural L{s}")
    assert s >= 2 and "tail" in note(rep, "VLC-L2-5"), "a contiguous tail is reported, not failed"
    results["trail-tail.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    L = honest()
    L.entries[5]["production_count"]["received"] = 6      # one fewer received; chain re-derived
    lines, head = L.lines()
    s, fails, rep = grade(write("trail-undercount.jsonl", lines), head)
    print(f"undercount:        structural L{s}  fails {sorted(f for f in fails if 'L2' in f)}")
    assert s < 2 and "VLC-L2-2" in fails, "a window that does not close must fail"
    results["trail-undercount.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    L = honest()
    del L.entries[2]                                      # entry 42 gone, survivors keep their numbers
    lines, head = L.lines()
    s, fails, rep = grade(write("trail-hidden-drop.jsonl", lines), head)
    print(f"hidden drop:       structural L{s}  fails {sorted(f for f in fails if 'L2' in f)}")
    assert s < 2, "an undeclared in-window drop must fail even with the chain re-derived"
    results["trail-hidden-drop.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    L = honest(tail=3)
    del L.entries[-2]                                     # a middle tail entry gone
    lines, head = L.lines()
    s, fails, rep = grade(write("trail-tail-gap.jsonl", lines), head)
    print(f"tail gap:          structural L{s}  fails {sorted(f for f in fails if 'L2' in f)}")
    assert s < 2, "a gap in the undeclared tail must fail"
    results["trail-tail-gap.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    lines, head = honest().lines()
    edited = copy.deepcopy(lines)
    edited[5]["record_canonical"] = edited[5]["record_canonical"].replace('"received":7', '"received":5')
    assert edited[5] != lines[5]
    s, fails, rep = grade(write("trail-counts-edited.jsonl", edited), head)
    print(f"counts edited:     {'refused' if s is None else 'L' + str(s)}  ({note(rep, 'VLC-L1-1')[:70]})")
    assert s is None or s == 0, "bytes that do not hash to content_hash must not grade above L0"
    assert "record binding" in (rep.get("refused") or note(rep, "VLC-L1-1")), "the reason must name the binding"
    results["trail-counts-edited.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    L = Ledger()
    for i in range(5):
        L.verdict(i)
    L.verdict(99)                                          # an ordinary record where the checkpoint would be
    lines, head = L.lines()
    lines[5]["class"] = CHECKPOINT                         # the "checkpoint" exists only on the line
    lines[5]["production_count"] = {"from": 40, "to": 44, "received": 5, "refused": 0, "lost": 0}
    s, fails, rep = grade(write("trail-counts-on-line.jsonl", lines), head)
    print(f"counts on line:    structural L{s}  fails {sorted(fails)[:3]}")
    assert s < 2, "counts written on the line are outside the hash and must not reach L2"
    results["trail-counts-on-line.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    lines, head = honest().lines()
    for line in lines[:-1]:
        line["entry"] = line["entry"] + 1000                # the line's number is not what is read
    s, fails, rep = grade(write("trail-line-numbers-changed.jsonl", lines), head)
    print(f"line numbers off:  structural L{s}")
    assert s >= 2, "the entry number is read from the bound record; the line's copy decides nothing"
    results["trail-line-numbers-changed.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    lines, head = honest().lines(with_bytes=False)
    s, fails, rep = grade(write("trail-no-bytes.jsonl", lines), head)
    print(f"no bytes carried:  structural L{s}")
    assert s == 1, "without the records' bytes the chain still verifies and nothing above L1 is claimed"
    results["trail-no-bytes.jsonl"] = {"structural_level": s, "fails": sorted(fails)}

    # EXT-037: a bound class with the counts read from the line. Before 1.4.13-draft
    # VLC-L2-3 passed here; the counts are outside the hash.
    loose = copy.deepcopy(AD)
    loose["name"] = "invinoveritas-ledger-l2-counts-from-line (negative control, not for use)"
    for k in ("received_field", "refused_field", "lost_field"):
        loose["loss"][k] = loose["loss"][k].replace("@record.", "")
    loose["loss"]["interval_fields"] = [f.replace("@record.", "") for f in loose["loss"]["interval_fields"]]
    lp = os.path.join(HERE, "adapter-counts-from-line.NEGATIVE-CONTROL.json")
    json.dump(loose, open(lp, "w"), indent=2, ensure_ascii=False)
    lines, head = honest().lines()
    for line in lines:                                     # put the same counts on the line as well
        rec = json.loads(line.get("record_canonical", "{}"))
        if rec.get("schema") == CHECKPOINT:
            line["production_count"] = rec["production_count"]
    s, fails, rep = grade(write("trail-counts-both.jsonl", lines), head, adapter=lp)
    print(f"counts from line:  structural L{s}  VLC-L2-3 {rep['requirements']['VLC-L2-3']['status']}")
    assert "VLC-L2-3" in fails and s < 2, "counts read from the line must fail VLC-L2-3 under sha256-hex-join"
    results["trail-counts-both.jsonl (negative-control adapter)"] = {"structural_level": s, "fails": sorted(fails)}

    json.dump(results, open(os.path.join(HERE, "EXPECTED.json"), "w"), indent=2, sort_keys=True)
    print("all ten verdicts as expected")


if __name__ == "__main__":
    main()
