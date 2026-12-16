#!/usr/bin/env python3
"""EXT-038 (1.4.18-draft): root kind canonical_first_record and the OCTA v2 adapters.

The two logs are SYNTHETIC: three made-up office decisions chained by the OCTA edge's own ChainCore (moore-labs,
src/core.ts) once with rootMode "v2" and once without, under the live policy digest. They are not live evidence.

Blast radius: reads files in this repo; writes only into self-created temp dirs, removed on exit. No network.
Exit 0 when every case holds and every mutant is killed; 1 otherwise.
"""
import hashlib, importlib.util, json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
AD = os.path.join(ROOT, "registry", "live", "adapters")
V2, V1 = os.path.join(HERE, "journal-v2-synthetic.jsonl"), os.path.join(HERE, "journal-v1-synthetic.jsonl")
EDGE2, EDGE1 = os.path.join(AD, "octa-edge.vlc1-adapter.v2.json"), os.path.join(AD, "octa-edge.vlc1-adapter.v1.json")
WIT2 = os.path.join(AD, "octa-edge-witness.vlc1-adapter.v2.json")


def load(path):
    spec = importlib.util.spec_from_file_location("conformance_under_test", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def write(tmp, name, recs):
    p = os.path.join(tmp, name)
    open(p, "w").write("".join(canon(r) + "\n" for r in recs))
    return p


def rechain(recs):
    """Re-derive every hash of a v2 log after an edit, the way a forger with the producer's code would."""
    out, head = [], None
    for i, r in enumerate(recs):
        body = {k: v for k, v in r.items() if k != "hash"}
        if i == 0:
            h = hashlib.sha256(canon(body).encode()).hexdigest()
        else:
            if body.get("class") == "END":
                body["head"] = head
            h = hashlib.sha256((head + canon(body)).encode()).hexdigest()
        out.append({**body, "hash": h})
        head = h
    return out


def run(C, tmp):
    fails = []

    def need(c, m):
        if not c:
            fails.append(m)

    recs = [json.loads(l) for l in open(V2) if l.strip()]
    need(recs[0].get("chain") == "octa-chain.v2", "the v2 log is not marked octa-chain.v2")

    r = C.check(V2, EDGE2, report_v2=True)
    need(r["structural_level"] == 4, f"honest v2 log grades S{r['structural_level']}, not 4")
    need(r["requirements"]["VLC-L4-1"]["status"] == "PASS", "v2: policy digest does not bind")
    need(r["advisories"] == [], "v2: an unbound-root advisory was raised")

    r1 = C.check(V1, EDGE1, report_v2=True)
    need(r1["structural_level"] == 4, "v1 log no longer grades 4 under v1")
    need(any(a["id"] == "VLC-ADV-1" for a in r1["advisories"]), "v1 log lost its advisory")

    need(C.check(V2, EDGE1)["structural_level"] == 0, "a v2 day graded under the v1 adapter")
    need(C.check(V1, EDGE2)["structural_level"] == 0, "a v1 day graded under the v2 adapter")

    for f, v in (("day", "2026-12-14"), ("producer", "someone-else"), ("started_at", 1), ("policy_digest", "0" * 64)):
        e = [dict(x) for x in recs]
        e[0][f] = v
        g = C.check(write(tmp, f"edit-{f}.jsonl", e), EDGE2)
        need(g["requirements"]["VLC-L1-1"]["status"] == "FAIL", f"v2: editing {f} on line 0 still passes L1")

    # a forger who re-derives the whole chain is caught only by a held head; the checker must say the log alone passes
    forged = rechain([{**recs[0], "day": "2026-12-14"}] + recs[1:])
    g = C.check(write(tmp, "rechained.jsonl", forged), EDGE2)
    need(g["requirements"]["VLC-L1-1"]["status"] == "PASS", "a consistently re-derived v2 log does not pass on its own")
    held = recs[-1]["head"]
    g2 = C.check(write(tmp, "rechained2.jsonl", forged), EDGE2, expect_head=held)
    need(g2["requirements"]["VLC-L1-1"]["status"] == "FAIL" or g2["structural_level"] < 4,
         "a held head did not catch the re-derived v2 log")

    try:
        bad = dict(json.load(open(EDGE2)))
        bad["integrity"] = {**bad["integrity"], "mechanism": "sha256-chain-prefix"}
        p = os.path.join(tmp, "bad-adapter.json")
        json.dump(bad, open(p, "w"))
        C.check(V2, p)
        fails.append("canonical_first_record accepted outside sha256-chain-canonical")
    except C.AdapterError:
        pass

    w = json.load(open(WIT2))
    need(w["integrity"]["root"] == {"kind": "canonical_first_record"}, "witness v2 adapter root is not canonical_first_record")
    return fails


MUTANTS = [
    ("root covers policy_digest only",
     'body = {kk: vv for kk, vv in first.items() if kk != ad["integrity"].get("hash_field")}',
     'body = {"policy_digest": first.get("policy_digest")}'),
    ("first record walked as a link",
     'in ("field_of_first_record", "canonical_first_record")\n    body = recs[1:]',
     'in ("field_of_first_record",)\n    body = recs[1:]'),
    ("policy binding refuses the new kind",
     'or (r.get("kind") == "canonical_first_record" and df in (recs[0].obj or {}))', 'or False'),
    ("any mechanism accepted",
     'need(integ["mechanism"] == "sha256-chain-canonical",\n                 "integrity.root.kind canonical_first_record',
     'need(True,\n                 "integrity.root.kind canonical_first_record'),
]


def main():
    src = open(os.path.join(ROOT, "conformance.py")).read()
    tmp = tempfile.mkdtemp(prefix="octa-v2-")
    try:
        fails = run(load(os.path.join(ROOT, "conformance.py")), tmp)
        for f in fails:
            print("FAIL", f)
        killed = 0
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print("MUTANT NOT APPLIED", name)
                continue
            mp = os.path.join(tmp, "conformance_mut.py")
            open(mp, "w").write(src.replace(old, new))
            t2 = tempfile.mkdtemp(prefix="octa-v2-m-", dir=tmp)
            k = bool(run(load(mp), t2))
            killed += k
            print("killed  " if k else "SURVIVED", name)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = not fails and killed == len(MUTANTS)
    print(f"octa-chain-v2: {'all hold' if not fails else 'FAILED'}, {killed} of {len(MUTANTS)} mutants killed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
