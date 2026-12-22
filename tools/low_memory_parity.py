#!/usr/bin/env python3
"""Low-memory parity: the --low-memory reader must give the same verdict as the
default reader, report for report and error for error.

    ./tools/low_memory_parity.py            # full sweep
    ./tools/low_memory_parity.py --quick    # edge fixtures + example logs only

What is compared, for each case, is the whole outcome of conformance._check:
the full JSON report (every level, every requirement's status and note, the
head, the anchors), or the exception type and message when it raises.

Cases:
  1. every *.jsonl in the repository x every adapter in the repository
     (adapters/ and every *adapter*.json elsewhere);
  2. for each pair that reaches structural L1 or more: the three Annex A
     tamper mutations, and the pair re-graded with --expect-head set to the
     head the default reader reported;
  3. hand-built edge fixtures for the reader itself: CRLF and lone-CR line
     endings, blank and whitespace-only lines (Unicode whitespace too), a
     byte-order mark, no final newline, an empty and an all-blank file,
     invalid UTF-8 after an earlier JSON error (the UTF-8 error must win, as
     in the default reader), duplicate member names, non-finite numbers, a
     line that is not an object, and the record-binding cases (bound, digest
     mismatch, reserved member, non-object record).

  1.4.21-draft: every comparison above is made for --bounded-memory too, with
  its file read in tiny pieces so that every boundary is crossed; merkle-tlog
  adapters, which it does not support, must be refused by name.

  4. the point of the option: on a generated 20,000-record log, the peak
     memory traced while grading with low_memory must be under 60% of the
     default reader's (so an option that silently fell back to load() fails).
    For --bounded-memory the peak must not grow with the log: 40,000 records
    must peak within 1.25 times 5,000 records.

Exit 0: identical everywhere. Exit 1: any difference (each printed).

Blast radius: reads the repo; writes only a self-created temp dir, cleaned up.
"""
import glob
import json
import os
import shutil
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import conformance as C  # noqa: E402

MUTATIONS = ["flip-byte", "drop-interior", "truncate-tail"]


def outcome(log, ad, digest, low, bounded=False, **kw):
    try:
        return ("ok", json.dumps(C._check(log, ad, digest, low_memory=low, bounded_memory=bounded, **kw), sort_keys=True))
    except Exception as e:  # the type and message are part of the verdict
        return ("raise", f"{type(e).__name__}: {e}")


def compare(label, log, ad, digest, bad, **kw):
    a = outcome(log, ad, digest, False, **kw)
    b = outcome(log, ad, digest, True, **kw)
    if a != b:
        bad.append(f"{label}\n    default   : {a[1][:300]}\n    low-memory: {b[1][:300]}")
    c = outcome(log, ad, digest, False, bounded=True, **kw)
    if ad["integrity"].get("mechanism") == "merkle-tlog":
        a_want = ("raise", "UsageError: --bounded-memory does not support merkle-tlog; use --low-memory")
    else:
        a_want = a
    if c != a_want:
        bad.append(f"{label}\n    default       : {a_want[1][:300]}\n    bounded-memory: {c[1][:300]}")
    return a


def adapters():
    paths = sorted(set(glob.glob(os.path.join(REPO, "adapters", "*.json")) +
                       [p for p in glob.glob(os.path.join(REPO, "**", "*adapter*.json"), recursive=True)
                        if "/.git/" not in p]))
    out = []
    for p in paths:
        try:
            ad, digest = C.load_adapter(p)
        except C.AdapterError:
            continue          # a deliberately malformed adapter: no verdict either way
        out.append((os.path.relpath(p, REPO), ad, digest))
    return out


def edge_fixtures(d):
    """(name, bytes) pairs exercising the reader, not the levels."""
    base = open(os.path.join(REPO, "examples", "L4-policybound.jsonl"), "rb").read()
    lines = base.rstrip(b"\n").split(b"\n")
    nb = "\u00a0".encode("utf-8")
    fx = {
        "crlf": b"\r\n".join(lines) + b"\r\n",
        "lone-cr": b"\r".join(lines) + b"\r",
        "mixed-endings": b"\n".join(lines[:5]) + b"\r\n" + b"\r".join(lines[5:10]) + b"\r" + b"\n".join(lines[10:]),
        "blank-lines": b"\n\n".join(lines) + b"\n\n  \n\t\n",
        "unicode-blank-line": b"\n".join(lines[:3] + [nb + b" " + nb] + lines[3:]) + b"\n",
        "no-final-newline": b"\n".join(lines),
        "bom": b"\xef\xbb\xbf" + base,
        "empty": b"",
        "all-blank": b"\n \n\r\n\t\n",
        "utf8-after-json-error": b"not json\n" + b"\n".join(lines[1:3]) + b"\n" + b'{"x":"\xff"}\n',
        "utf8-in-middle": b"\n".join(lines[:4]) + b'\n{"class":"inference","x":"\xc3"}\n' + b"\n".join(lines[4:]) + b"\n",
        "utf8-after-crs": b"\r".join(lines[:4]) + b'\r{"x":"\xe2\x82"}\r',
        "duplicate-names": b"\n".join(lines[:2]) + b'\n{"class":"inference","class":"END"}\n' + b"\n".join(lines[2:]) + b"\n",
        "non-finite": b"\n".join(lines[:2]) + b'\n{"class":"inference","tokens_in":NaN}\n',
        "not-object": b"\n".join(lines[:2]) + b"\n[1,2,3]\n",
        "truncated-utf8-last-byte": base + b"\xe2",
    }
    out = []
    for name, data in fx.items():
        p = os.path.join(d, f"edge-{name}.jsonl")
        with open(p, "wb") as f:
            f.write(data)
        out.append((name, p))
    return out


def binding_fixtures(d):
    """Record-bound logs that bind, break and abuse record_binding, built from
    the committed invinoveritas synthetic trail (graded under every adapter,
    including the two record-binding ones in the repository)."""
    import hashlib
    src = os.path.join(REPO, "examples", "third-party", "invinoveritas-l2-record-bound-synthetic",
                       "trail-counts-both.jsonl")
    lines = [l for l in open(src, encoding="utf-8").read().split("\n") if l.strip()]

    def edit(i, fn):
        ls = list(lines)
        o = json.loads(ls[i])
        fn(o)
        ls[i] = json.dumps(o, separators=(",", ":"))
        return ls

    def non_object(o):
        o["record_canonical"] = "[1,2]"
        o["content_hash"] = hashlib.sha256(b"[1,2]").hexdigest()
    cases = {
        "bound": lines,
        "digest-mismatch": edit(1, lambda o: o.__setitem__("record_canonical", o["record_canonical"] + " ")),
        "reserved-member": edit(1, lambda o: o.__setitem__("@record", {"kind": "forged"})),
        "record-not-object": edit(1, non_object),
        "record-not-json": edit(1, lambda o: (o.__setitem__("record_canonical", "# a note"),
                                             o.__setitem__("content_hash", hashlib.sha256(b"# a note").hexdigest()))),
        "digest-not-hex": edit(2, lambda o: o.__setitem__("content_hash", "XYZ")),
    }
    out = []
    for name, ls in cases.items():
        p = os.path.join(d, f"binding-{name}.jsonl")
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(ls) + "\n")
        out.append((name, p))
    return out


def memory_check(d, bad):
    """Peak traced memory, default vs low-memory, on a generated log."""
    import tracemalloc
    sys.path.insert(0, os.path.join(REPO, "examples"))
    import make_examples as m
    g = m.Log(root=m.sha(m.POLICY))
    g.add({"class": "EPOCH_START", "producer": "parity", "policy_digest": m.POLICY}, first=True)
    for c in m.calls(20000, seed=7):
        g.add(c)
    g.add({"class": "END", "records": 20000, "lost_total": 0}, head_field="head")
    log = os.path.join(d, "memory-20k.jsonl")
    with open(log, "w") as f:
        f.write("\n".join(g.lines) + "\n")
    ad, dg = C.load_adapter(os.path.join(REPO, "adapters", "generic-appjsonl-policy.json"))
    peaks = []
    for low in (False, True):
        tracemalloc.start()
        C._check(log, ad, dg, low_memory=low)
        peaks.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
    ratio = peaks[1] / peaks[0]
    print(f"low-memory parity: peak memory on 20k records {peaks[0] / 2**20:.1f} MB default, "
          f"{peaks[1] / 2**20:.1f} MB low-memory ({ratio:.0%})")
    if ratio >= 0.60:
        bad.append(f"memory: low-memory peak is {ratio:.0%} of the default's (must be under 60%)")


def bounded_check(d, bad):
    """--bounded-memory: the traced peak must not grow with the log."""
    import tracemalloc
    sys.path.insert(0, os.path.join(REPO, "examples"))
    import make_examples as m
    ad, dg = C.load_adapter(os.path.join(REPO, "adapters", "generic-appjsonl-policy.json"))
    peaks = []
    for n in (5000, 40000):
        g = m.Log(root=m.sha(m.POLICY))
        g.add({"class": "EPOCH_START", "producer": "parity", "policy_digest": m.POLICY}, first=True)
        for c in m.calls(n, seed=7):
            g.add(c)
        g.add({"class": "END", "records": n, "lost_total": 0}, head_field="head")
        log = os.path.join(d, f"bounded-{n}.jsonl")
        with open(log, "w") as f:
            f.write("\n".join(g.lines) + "\n")
        del g
        tracemalloc.start()
        C._check(log, ad, dg, bounded_memory=True)
        peaks.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
    print(f"bounded-memory: peak {peaks[0] / 2**20:.2f} MB on 5k records, {peaks[1] / 2**20:.2f} MB on 40k")
    if peaks[1] > 1.25 * peaks[0]:
        bad.append(f"memory: bounded-memory peak grew from {peaks[0]} to {peaks[1]} bytes with the log")


def main(argv):
    quick = "--quick" in argv
    bad, n = [], 0
    tmp = tempfile.mkdtemp(prefix="vlc1-lowmem-parity-")
    try:
        ads = adapters()
        edge = edge_fixtures(tmp)
        bind = binding_fixtures(tmp)
        memory_check(tmp, bad)
        bounded_check(tmp, bad)
        C.SPOOL_STEP, C.SPOOL_BLOCK = 3, 64     # so small logs cross every boundary
        for name, p in edge:
            for rel, ad, dg in ads:
                compare(f"edge {name} x {rel}", p, ad, dg, bad); n += 1
        for name, p in bind:
            for rel, ad, dg in ads:
                compare(f"binding {name} x {rel}", p, ad, dg, bad); n += 1
        # a produced count found by walking the log backwards (loss.produced.kind field_of_any): on the end
        # marker the chain does not bind (the walk must know it is AT the last record), and on ordinary records
        p = os.path.join(REPO, "examples", "L4-policybound.jsonl")
        base, _ = C.load_adapter(os.path.join(REPO, "adapters", "generic-appjsonl-policy.json"))
        for field, bound in (("records", True), ("records", False), ("tokens_in", True)):
            ad = json.loads(json.dumps(base))
            ad["integrity"]["end_marker"]["self_bound"] = bound
            ad["loss"]["produced"] = {"kind": "field_of_any", "field": field}
            r = compare(f"field_of_any {field} bound={bound}", p, ad, "x" * 64, bad); n += 1
            if r[0] != "ok":
                bad.append(f"field_of_any {field} bound={bound}: fixture gives no report: {r[1][:200]}")
        if quick:
            logs = sorted(glob.glob(os.path.join(REPO, "examples", "*.jsonl")) +
                          glob.glob(os.path.join(REPO, "examples", "third-party", "secure-log-live-sealed.jsonl")))
        else:
            logs = sorted(p for p in glob.glob(os.path.join(REPO, "**", "*.jsonl"), recursive=True)
                          if "/.git/" not in p)
        for log in logs:
            for rel, ad, dg in ads:
                label = f"{os.path.relpath(log, REPO)} x {rel}"
                kind, val = compare(label, log, ad, dg, bad); n += 1
                if kind != "ok":
                    continue
                rep = json.loads(val)
                if rep["structural_level"] < 1:
                    continue
                for m in MUTATIONS:
                    compare(f"{label} --mutate {m}", log, ad, dg, bad, mutation=m); n += 1
                if isinstance(rep.get("head"), str) and C.HEX64.match(rep["head"]):
                    compare(f"{label} --expect-head", log, ad, dg, bad, expect_head=rep["head"]); n += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for b in bad:
        print("DIFFERENT:", b)
    print(f"low-memory parity: {n - len(bad)}/{n} cases identical")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
