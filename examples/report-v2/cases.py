#!/usr/bin/env python3
"""EXT-038 (1.4.18-draft): cases and mutants for the opt-in --report-v2 form.

Blast radius: reads files in this repo, writes only into a self-created temp dir that is removed on exit.
No network, no installs. Exit 0 when every case holds and every mutant is killed; 1 otherwise.

The log is the first live OCTA journal day (2026-12-15), a byte copy of the file anchored on the public
live-anchors branch (export_sha256 9a2f465b...). It is real, not synthetic.
"""
import copy, hashlib, json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
import conformance as C  # noqa: E402

LOG = os.path.join(HERE, "octa-journal-2026-12-15.jsonl")
AD = os.path.join(ROOT, "registry", "live", "adapters", "octa-edge.vlc1-adapter.v1.json")
ANCHOR = "9a2f465bcbfdf07aca8f249373ae785dea7cfe5853161ce8516cdcf98be7ea0e"
CONST_LOG = os.path.join(ROOT, "examples", "L1-hashchain.jsonl")
CONST_AD = os.path.join(ROOT, "adapters", "generic-appjsonl.json")
NEW_KEYS = ("level_shown_by_bytes", "level_demonstrated_is", "advisories")


def run(tmp):
    fails = []

    def need(cond, msg):
        if not cond:
            fails.append(msg)

    raw = open(LOG, "rb").read()
    need(hashlib.sha256(raw).hexdigest() == ANCHOR, "the copied day is not the anchored export")

    base = C.check(LOG, AD)
    need(not any(k in base for k in NEW_KEYS), "default report gained a v2 key")

    v2 = C.check(LOG, AD, report_v2=True)
    need(v2.get("level_demonstrated") == 5, "level_demonstrated moved")
    need(v2.get("level_shown_by_bytes") == v2.get("structural_level") == 4, "level_shown_by_bytes is not the structural level 4")
    need(v2.get("level_shown_by_bytes") != v2.get("level_demonstrated"), "bytes level equals the compatibility level")
    need("0 of 16" in v2.get("level_demonstrated_is", ""), "level_demonstrated_is does not state 0 of 16")
    adv = {a["id"]: a["note"] for a in v2.get("advisories", [])}
    need("VLC-ADV-1" in adv, "VLC-ADV-1 missing under field_of_first_record")
    for f in ("day", "started_at", "producer"):
        need(f in adv.get("VLC-ADV-1", ""), f"VLC-ADV-1 does not name {f}")
    need("policy_digest (" not in adv.get("VLC-ADV-1", "") and ", policy_digest" not in adv.get("VLC-ADV-1", ""),
         "VLC-ADV-1 lists the root field as unbound")
    for k in v2:
        if k not in NEW_KEYS:
            need(v2[k] == base[k], f"--report-v2 changed existing key {k}")

    # the finding itself: edit the unbound day on line 0; the log alone still passes L1, the anchor does not
    lines = raw.decode().split("\n")
    first = json.loads(lines[0]); first["day"] = "2026-12-14"
    lines[0] = json.dumps(first, separators=(",", ":"), sort_keys=True)
    edited = os.path.join(tmp, "edited.jsonl")
    open(edited, "w").write("\n".join(lines))
    e = C.check(edited, AD, report_v2=True)
    need(e["requirements"]["VLC-L1-1"]["status"] == "PASS", "edited day failed L1: the finding no longer reproduces")
    need(e["structural_level"] == base["structural_level"], "edited day moved the structural level")
    need(any(a["id"] == "VLC-ADV-1" for a in e["advisories"]), "VLC-ADV-1 missing on the edited log")
    need(hashlib.sha256(open(edited, "rb").read()).hexdigest() != ANCHOR, "edited export still matches the anchor")

    c = C.check(CONST_LOG, CONST_AD, report_v2=True)
    need(c["advisories"] == [], "advisory raised under a constant root")
    need(c["level_shown_by_bytes"] == c["structural_level"], "bytes level wrong under a constant root")
    return fails


def mutants():
    orig = C.add_report_v2

    def m_attested(rep, ad, p):
        o = orig(rep, ad, p); o["level_shown_by_bytes"] = rep["attested_level"]; return o

    def m_no_adv(rep, ad, p):
        o = orig(rep, ad, p); o["advisories"] = []; return o

    def m_always_adv(rep, ad, p):
        o = orig(rep, ad, p)
        if not o["advisories"]:
            o["advisories"] = [{"id": "VLC-ADV-1", "note": "x"}]
        return o

    def m_root_listed(rep, ad, p):
        a2 = copy.deepcopy(ad); a2.setdefault("integrity", {}).setdefault("root", {})["field"] = "__none__"
        return orig(rep, a2, p)

    def m_edits_base(rep, ad, p):
        o = orig(rep, ad, p); o["level_demonstrated"] = rep["structural_level"]; return o

    out = []
    for name, m in [("bytes level reads attested", m_attested), ("advisory dropped", m_no_adv),
                    ("advisory on every root", m_always_adv), ("root field reported unbound", m_root_listed),
                    ("compatibility field rewritten", m_edits_base)]:
        C.add_report_v2 = m
        tmp = tempfile.mkdtemp(prefix="rv2-mut-")
        try:
            out.append((name, bool(run(tmp))))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            C.add_report_v2 = orig
    # leak mutant: v2 keys added without the option
    orig_check = C.check
    C.check = lambda *a, **k: (orig_check(*a, **{**k, "report_v2": True}))
    tmp = tempfile.mkdtemp(prefix="rv2-mut-")
    try:
        out.append(("v2 keys without the option", bool(run(tmp))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        C.check = orig_check
    return out


def main():
    tmp = tempfile.mkdtemp(prefix="rv2-")
    try:
        fails = run(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for f in fails:
        print("FAIL", f)
    ms = mutants()
    for name, killed in ms:
        print(("killed  " if killed else "SURVIVED"), name)
    nk = sum(k for _, k in ms)
    ok = not fails and nk == len(ms)
    print(f"report-v2: {'all hold' if not fails else 'FAILED'}, {nk} of {len(ms)} mutants killed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
