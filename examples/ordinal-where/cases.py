#!/usr/bin/env python3
"""EXT-039 (1.4.19-draft): integrity.ordinal.where — the class-scoped ordinal walk.

Real input: the anchored 2026-12-16 OCTA journal (challenge/), a mixed-class
chain whose decisions carry seq 0..75 while EPOCH_START, COVERAGE and END
carry none. EXT-035's walk reads every body record, so it could not be
declared on this shape; EXT-039 scopes it to one class.

Cases, all on the real day and real forgeries of it:
  1. honest day, scoped ordinal declared        -> structural L4
  2. drop-and-rechain (END rewritten), scoped   -> VLC-L1-1 fails, structural L0
  3. the same forgery, ordinal NOT declared     -> structural L4 (the catch is EXT-039's)
  4. drop + renumber survivors, scoped          -> structural L4 (the stated limit;
                                                   the witness catches this one)
  5. malformed where (extra key)                -> refused as an adapter error

Mutants: three planted bugs in conformance.py, each of which the cases above
must catch. Exit 0 when every case holds and every mutant is killed; 1 otherwise.
Blast radius: a self-created temp dir. No network, no installs, fails loud.
"""
import importlib.util
import json
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
LOG = os.path.join(ROOT, "challenge", "day-2026-12-16.journal.jsonl")
AD_V1 = os.path.join(ROOT, "registry", "live", "adapters", "octa-edge.vlc1-adapter.v1.json")
ANCHOR = "7dca32998884512cb9aeb1f1be6bd439ff8ecbddba6ecbe90e88d7f07cac6937"
VICTIM_SEQ = 40

canon = lambda r: json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def rec_hash(prev_hex, rec):
    body = {k: v for k, v in rec.items() if k != "hash"}
    return hashlib.sha256((prev_hex + canon(body)).encode()).hexdigest()


def forge(recs, renumber):
    out, n = [], 0
    for r in recs:
        if r["class"] == "decision":
            if r["seq"] == VICTIM_SEQ:
                continue
            r = dict(r)
            if renumber:
                r["seq"] = n
            n += 1
        out.append(dict(r))
    for i in range(1, len(out)):
        if out[i]["class"] == "END":
            out[i]["records"] = n
            out[i]["head"] = out[i - 1]["hash"]
        out[i]["hash"] = rec_hash(out[i - 1]["hash"], out[i])
    return out


def grade(conf_path, log_path, ad_path):
    r = subprocess.run([sys.executable, "-I", conf_path, "--log", log_path,
                        "--adapter", ad_path, "--json"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"error": "no-json", "stderr": r.stderr[:200]}


def run(conf_path, tmp):
    fails = []

    def need(cond, msg):
        if not cond:
            fails.append(msg)

    raw = open(LOG, "rb").read()
    need(hashlib.sha256(raw).hexdigest() == ANCHOR,
         "the fixture is not the anchored export (sha256 differs)")
    recs = [json.loads(l) for l in raw.decode().splitlines()]

    base = json.load(open(AD_V1))
    scoped = json.loads(json.dumps(base))
    scoped["integrity"]["ordinal"] = {"field": "seq", "start": 0,
                                      "where": {"field": "class", "equals": "decision"}}
    ap_scoped = os.path.join(tmp, "scoped.json"); json.dump(scoped, open(ap_scoped, "w"))
    ap_plain = os.path.join(tmp, "plain.json"); json.dump(base, open(ap_plain, "w"))

    drop = os.path.join(tmp, "forged-drop.jsonl")
    with open(drop, "w") as f:
        for r in forge(recs, renumber=False):
            f.write(canon(r) + "\n")
    renum = os.path.join(tmp, "forged-renumber.jsonl")
    with open(renum, "w") as f:
        for r in forge(recs, renumber=True):
            f.write(canon(r) + "\n")

    g = grade(conf_path, LOG, ap_scoped)
    need(g.get("structural_level") == 4,
         f"case 1: honest day under the scoped ordinal must stay structural L4, got {g.get('structural_level')} "
         f"(the walk must not read COVERAGE or END)")

    g = grade(conf_path, drop, ap_scoped)
    need(g.get("structural_level") == 0,
         f"case 2: drop-and-rechain with END rewritten must fail VLC-L1-1 under the scoped "
         f"ordinal (structural L0), got {g.get('structural_level')}")

    g = grade(conf_path, drop, ap_plain)
    need(g.get("structural_level") == 4,
         f"case 3: the same forgery without the ordinal declared must grade structural L4, "
         f"got {g.get('structural_level')} — the catch belongs to EXT-039, nothing else moved")

    g = grade(conf_path, renum, ap_scoped)
    need(g.get("structural_level") == 4,
         f"case 4: the renumbered forgery must pass the walk (structural L4, the stated limit), "
         f"got {g.get('structural_level')}")

    bad = json.loads(json.dumps(scoped))
    bad["integrity"]["ordinal"]["where"]["extra"] = 1
    ap_bad = os.path.join(tmp, "bad.json"); json.dump(bad, open(ap_bad, "w"))
    g = grade(conf_path, LOG, ap_bad)
    need(g.get("error") == "adapter" and "where" in g.get("message", ""),
         f"case 5: a malformed where must be refused as an adapter error naming it, got {g}")

    return fails


MUTANTS = [
    ("the where filter is ignored (every record walked)",
     '''        if ordn and (o_where is None
                     or dig(r.obj, o_where.get("field", "")) == o_where.get("equals")):''',
     '        if ordn:'),
    ("a gap in the ordinal is accepted",
     "or got != want:",
     "or False:"),
    ("the where shape is not validated",
     '''                     and set(w) <= {"field", "equals"},
                     "integrity.ordinal.where must be''',
     '''                     and True,
                     "integrity.ordinal.where must be'''),
]


def main():
    conf = os.path.join(ROOT, "conformance.py")
    src = open(conf).read()
    tmp = tempfile.mkdtemp(prefix="ordinal-where-")
    code = 1
    try:
        fails = run(conf, tmp)
        for f in fails:
            print("FAIL", f)
        killed = 0
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print("MUTANT NOT APPLIED", name)
                continue
            mp = os.path.join(tmp, "mutant.py")
            open(mp, "w").write(src.replace(old, new))
            if run(mp, tempfile.mkdtemp(dir=tmp)):
                killed += 1
            else:
                print("MUTANT SURVIVED", name)
        okc = not fails
        okm = killed == len(MUTANTS)
        print(f"ordinal-where: {'all hold' if okc else 'FAILED'}, {killed} of {len(MUTANTS)} mutants killed")
        code = 0 if (okc and okm) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
