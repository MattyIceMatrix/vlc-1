#!/usr/bin/env python3
"""--expect-prefix-head HEX#K (VLC-1 1.4.16-draft): a head held at an ENTRY
NUMBER rather than at a count of records.

Uses the two contributed fixture sets as they are; nothing here writes into
them. Blast radius: one self-created temp dir, removed on exit.

    python3 examples/prefix_entry_cases.py        exit 0 if every case holds
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(ROOT, "conformance.py")
IV = os.path.join(ROOT, "examples/third-party/invinoveritas-ledger-chained-held-281")
JD = os.path.join(ROOT, "examples/third-party/jidec-ledger-chained-held-n417")
IA = os.path.join(ROOT, "adapters/invinoveritas-ledger-live.json")       # hex-join: no ordinal can be bound
JO = os.path.join(ROOT, "adapters/jidec-ledger-chained-ordinal.json")    # ordinal "n", bound by the chain
JU = os.path.join(ROOT, "adapters/jidec-ledger-chained.json")            # same log, no ordinal declared
IH = "1659a3bdc027ac296c86d3aeed638371fe9c5de5639a49552aa1f626a7e7ad8c"  # invinoveritas head at entry 281
JM = json.load(open(os.path.join(JD, "EXPECTED.json")))["cases"][0]["arg"].split("@")[0]  # JIDEC marker at n=417

bad = 0
def run(log, adapter, arg, field=None):
    cmd = [sys.executable, C, "--log", log, "--adapter", adapter, "--expect-prefix-head", arg, "--json"]
    if field:
        cmd += ["--entry-field", field]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (json.loads(r.stdout) if r.stdout.strip().startswith("{") else None), r.stderr

def case(name, got, want):
    global bad
    okay = got == want
    bad += 0 if okay else 1
    print(("  ok   " if okay else "  BAD  ") + name + ("" if okay else f"\n         got  {got!r}\n         want {want!r}"))

def l11(rep):
    q = rep["requirements"]["VLC-L1-1"]
    return q["status"], json.dumps(q), rep["anchors"]["prefix_head"]

tmp = tempfile.mkdtemp(prefix="vlc-entry-")
try:
    # 1. The case that caused finding 421: entry 281 of a chain that starts at 40.
    _, rep, _ = run(f"{IV}/export-303.jsonl", IA, IH + "#281", "entry")
    st, txt, pr = l11(rep)
    case("entry 281 named as an entry: passes, matched at length 242",
         (st, pr["matched_at"], pr["anchored_by_held_value"], pr["chain_consistent_only"]),
         ("PASS", 242, [1, 242], [243, 264]))
    case("the report says how the record was located, and that the number is not hash-bound",
         (pr["located_by"], "which the hash does not cover" in txt),
         ({"entry": 281, "field": "entry", "hash_bound": False}, True))
    _, rep2, _ = run(f"{IV}/export-303.jsonl", IA, IH + "@242")
    case("same verdict and ranges as the length form @242",
         [l11(rep2)[2][k] for k in ("matched_at", "anchored_by_held_value", "chain_consistent_only")],
         [pr[k] for k in ("matched_at", "anchored_by_held_value", "chain_consistent_only")])
    case("the length form's report gains no key", "located_by" in l11(rep2)[2], False)

    # 2. Failures say what happened in entry numbers.
    st, txt, _ = l11(run(f"{IV}/export-280.jsonl", IA, IH + "#281", "entry")[1])
    case("export cut before the held entry: truncated, in entry numbers",
         (st, "held at entry 281 and the export's last entry is 280" in txt), ("FAIL", True))
    st, txt, _ = l11(run(f"{IV}/export-303-rewritten-at-281.jsonl", IA, IH + "#281", "entry")[1])
    case("rewrite at the held entry: fails", (st, "no prefix produces the held value" in txt), ("FAIL", True))
    st, _, _ = l11(run(f"{IV}/export-303-rewritten-at-282.jsonl", IA, IH + "#281", "entry")[1])
    case("rewrite after the held entry: the anchor still holds", st, "PASS")
    st, txt, pr = l11(run(f"{IV}/export-303.jsonl", IA, IH + "#282", "entry")[1])
    case("wrong entry number: fails and names the entry the value IS at",
         (st, "running head at length 242 (entry 281), not at entry 282" in txt, pr["matched_at"]),
         ("FAIL", True, None))
    st, txt, _ = l11(run(f"{IV}/export-303.jsonl", IA, IH + "#39", "entry")[1])
    case("an entry below the export's first: fails, says the range", (st, "runs 40 to 303" in txt), ("FAIL", True))

    # 3. The number is a locator. Relabelling it cannot manufacture a match.
    rows = [json.loads(l) for l in open(f"{IV}/export-303.jsonl") if l.strip()]
    moved = [dict(r) for r in rows]
    for r in moved:                      # relabel so that "281" points one record later
        if r.get("class") == "ledger-entry":
            r["entry"] -= 1
    p = os.path.join(tmp, "relabelled.jsonl")
    open(p, "w").write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in moved))
    st, txt, _ = l11(run(p, IA, IH + "#281", "entry")[1])
    case("entry numbers relabelled to point one record later: fails (the head there is not the held value)",
         (st, "no prefix produces the held value" in txt), ("FAIL", True))
    dup = [dict(r) for r in rows]
    dup[5]["entry"] = 281
    open(p, "w").write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in dup))
    st, txt, _ = l11(run(p, IA, IH + "#281", "entry")[1])
    case("two records carrying entry 281: fails, cannot be placed", (st, "carried by 2 records" in txt), ("FAIL", True))

    # 4. Where the adapter declares the ordinal, no --entry-field is needed and the number is bound.
    _, rep, _ = run(f"{JD}/export-424.jsonl", JO, JM + "#417")
    st, txt, pr = l11(rep)
    case("declared ordinal: HEX#417 passes with the end-marker form, located_by says hash_bound",
         (st, pr["matched_at"], pr["located_by"], "which the chain binds" in txt),
         ("PASS", 417, {"entry": 417, "field": "n", "hash_bound": True}, True))
    st, txt, _ = l11(run(f"{JD}/export-416.jsonl", JO, JM + "#417")[1])
    case("declared ordinal, export one short: truncated below the held entry",
         (st, "last entry is 416" in txt), ("FAIL", True))
    _, rep, _ = run(f"{JD}/export-424.jsonl", JO, JM + "#417", "created_at")
    case("naming a different field than the declared ordinal is honoured, and found not to be a number",
         (l11(rep)[0], "no record carries an integer in field 'created_at'" in l11(rep)[1]), ("FAIL", True))

    # 5. Usage errors: exit 2 and an error object, never a grade.
    rc, rep, err = run(f"{IV}/export-303.jsonl", IA, IH + "#281")
    case("no ordinal declared and no --entry-field: usage error", (rc, (rep or {}).get("error"), "--entry-field" in (rep or {}).get("message", "")), (2, "usage", True))
    rc, rep, err = run(f"{JD}/export-424.jsonl", JU, JM + "#417")
    case("same under an adapter that declares no ordinal for this log", (rc, (rep or {}).get("error")), (2, "usage"))
    rc, rep, err = run(f"{IV}/export-303.jsonl", IA, IH + "@242#281", "entry")
    case("a length and an entry number together: usage error", (rc, "not both" in json.dumps(rep) + err), (2, True))
    rc, rep, err = run(f"{IV}/export-303.jsonl", IA, IH + "@242", "entry")
    case("--entry-field with the length form: usage error", (rc, "only for" in json.dumps(rep) + err), (2, True))
    rc, rep, err = run(f"{IV}/export-303.jsonl", IA, IH + "#x", "entry")
    case("a non-numeric entry: usage error", rc, 2)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"{'FAILED' if bad else 'all cases hold'} ({bad} bad)")
sys.exit(1 if bad else 0)
