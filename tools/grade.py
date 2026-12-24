#!/usr/bin/env python3
"""Grade a log you have in hand, with no adapter to write first.

    python3 tools/grade.py my-log.jsonl

Why. `conformance.py` needs an adapter that says which field is which. The implementer kit and the
adapter files are for people building something; the person who just wants to know "what level is
this log" should not have to read them first. This tool looks at the log's field names and record
classes, picks the adapter in `adapters/` (and `registry/live/adapters/`) whose declared fields and
marker classes it matches best, runs the checker with it, and says plainly which adapter it chose,
why, and what the grade means. When nothing matches it uses the generic JSONL adapter and says so:
that grade is a floor, not a verdict, and the way up is one adapter file (implement/README.md).

It never guesses in your favour: a tie is reported as a tie, a weak match is reported as weak, and
the adapter it used is printed so the result can be reproduced with conformance.py directly.

    python3 tools/grade.py --selftest     # three known logs pick the right adapter; a planted bug is caught

Blast radius: reads the log and the adapter files; writes nothing. Stdlib only; runs conformance.py
from this checkout with -I.
"""

import argparse
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENERIC = os.path.join(ROOT, "adapters", "generic-appjsonl.json")
SAMPLE = 200   # records read for sniffing


def flatten(obj, prefix=""):
    """Top-level keys plus one level of dotted nesting, which is how adapters name fields."""
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.add(prefix + k)
            if isinstance(v, dict) and not prefix:
                out |= flatten(v, k + ".")
    return out


def read_sample(path):
    fields, class_values = set(), {}
    n = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if not isinstance(rec, dict):
                continue
            n += 1
            fields |= flatten(rec)
            for k, v in rec.items():
                if isinstance(v, (str, int)) and k in ("class", "stage", "rule", "type", "kind", "event", "level", "verb"):
                    class_values.setdefault(k, set()).add(str(v))
            if n >= SAMPLE:
                break
    return n, fields, class_values


def signature(adapter):
    """The field names and marker classes an adapter declares."""
    fields = set()
    rc = adapter.get("record_class_field")
    if isinstance(rc, str):
        fields.add(rc)
    for block in ("integrity", "loss", "coverage", "policy"):
        b = adapter.get(block)
        if isinstance(b, dict):
            for k, v in b.items():
                if k.endswith("_field") and isinstance(v, str) and v:
                    fields.add(v)
                if k in ("ordinal", "index_field") and isinstance(v, str) and v:
                    fields.add(v)
    markers = set()
    for key in ("marker_classes", "non_event_classes"):
        v = adapter.get(key)
        if isinstance(v, list):
            markers |= {str(x) for x in v}
    return rc, fields, markers


def candidates(fields, class_values, scoring=True):
    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, "adapters", "*.json")) + glob.glob(os.path.join(ROOT, "registry", "live", "adapters", "*.json"))):
        try:
            ad = json.load(open(path, encoding="utf-8"))
        except ValueError:
            continue
        rc, sig, markers = signature(ad)
        matched = sorted(sig & fields)
        seen = class_values.get(rc, set()) if isinstance(rc, str) else set()
        marker_hits = sorted(markers & seen)
        score = (len(matched) + len(marker_hits)) if scoring else 0
        declared = len(sig) + len(markers)
        rows.append({"adapter": os.path.relpath(path, ROOT), "name": ad.get("name") or os.path.basename(path)[:-5],
                     "score": score, "declared": declared, "matched_fields": matched, "matched_markers": marker_hits})
    rows.sort(key=lambda r: (-r["score"], -(r["score"] / r["declared"] if r["declared"] else 0), r["adapter"]))
    return rows


def choose(rows):
    """The adapter to run with, and a sentence saying how sure that is."""
    if not rows or rows[0]["score"] < 2:
        return GENERIC, "weak", "no adapter's declared fields or marker classes matched this log well enough (fewer than two hits); using the generic JSONL adapter"
    best = rows[0]
    ties = [r for r in rows[1:] if r["score"] == best["score"]]
    if ties:
        names = ", ".join(r["name"] for r in ties[:4])
        return os.path.join(ROOT, best["adapter"]), "tie", f"{best['name']} and {names} match equally ({best['score']} hits); using {best['name']}, first by name"
    return os.path.join(ROOT, best["adapter"]), "clear", f"{best['name']} matched {best['score']} of its {best['declared']} declared fields and marker classes: " + ", ".join(best["matched_fields"] + best["matched_markers"])


def run_checker(log, adapter):
    r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "conformance.py"), "--log", log, "--adapter", adapter, "--json"],
                       capture_output=True, text=True, timeout=600)
    try:
        return json.loads(r.stdout), None
    except ValueError:
        return None, (r.stderr or r.stdout)[-400:]


MEANING = {
    0: "L0: not a log the checker can account for (no record class or no usable structure)",
    1: "L1: a chain; on the log alone this proves consistency, not history (a whole rewrite needs an anchor to detect)",
    2: "L2: loss is countable: an ordinal or a declared count says what is missing",
    3: "L3: coverage is declared: the log says what it covers and what it leaves out",
    4: "L4: independent evidence binds the record (a second party or an anchor)",
    5: "L5: attested end to end",
}


def grade(log, verbose=True):
    n, fields, class_values = read_sample(log)
    if n == 0:
        print(f"{log}: no JSON object records found in the first lines; this tool reads JSONL")
        return 2
    rows = candidates(fields, class_values)
    adapter, confidence, why = choose(rows)
    result, err = run_checker(log, adapter)
    if err:
        print(f"checker gave no result with {os.path.relpath(adapter, ROOT)}: {err}")
        return 1
    s, a = result.get("structural_level"), result.get("attested_level")
    if verbose:
        print(f"log: {log} ({n} records sampled, {len(fields)} field names)")
        print(f"adapter: {os.path.relpath(adapter, ROOT)} [{confidence}] -- {why}")
        print(f"grade: structural L{s}, attested L{a}")
        print(f"  {MEANING.get(s, '')}")
        if confidence != "clear":
            print("  this grade is a floor: a matching adapter can only raise it. Write one from implement/README.md,")
            print("  or ask for a free grade: GRADE-MY-LOGS.md")
        print(f"reproduce: python3 -I conformance.py --log {log} --adapter {os.path.relpath(adapter, ROOT)} --json")
    return 0, adapter, confidence, s, a


def selftest():
    cases = [
        ("examples/third-party/cloudtrail-digests.jsonl", "adapters/aws-cloudtrail-digest.json", "clear"),
        ("docs/examples/demo-accounted.jsonl", "adapters/generic-appjsonl", None),   # generic family, any confidence
        ("examples/third-party/docker-mcp-live-full.jsonl", "adapters/docker-mcp-live.json", None),
    ]
    fails = 0
    for log, want, want_conf in cases:
        n, fields, cv = read_sample(os.path.join(ROOT, log))
        adapter, conf, why = choose(candidates(fields, cv))
        rel = os.path.relpath(adapter, ROOT)
        ok = rel.startswith(want) and (want_conf is None or conf == want_conf)
        print(f"  {'ok   ' if ok else 'BAD  '} {log} -> {rel} [{conf}]" + ("" if ok else f" (wanted {want} {want_conf or ''})"))
        fails += 0 if ok else 1
    # the checker must agree with a direct run for the first case
    result, err = run_checker(os.path.join(ROOT, cases[0][0]), os.path.join(ROOT, cases[0][1]))
    direct = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "conformance.py"), "--log", os.path.join(ROOT, cases[0][0]),
                             "--adapter", os.path.join(ROOT, cases[0][1]), "--json"], capture_output=True, text=True).stdout
    same = result is not None and json.loads(direct).get("structural_level") == result.get("structural_level")
    print(f"  {'ok   ' if same else 'BAD  '} grade equals a direct conformance.py run")
    fails += 0 if same else 1
    # planted bug: scoring disabled must break the first case (the sniffer would fall back to generic)
    n, fields, cv = read_sample(os.path.join(ROOT, cases[0][0]))
    mutant_adapter, conf, _ = choose(candidates(fields, cv, scoring=False))
    killed = not os.path.relpath(mutant_adapter, ROOT).startswith(cases[0][1])
    print(f"  {'ok   ' if killed else 'BAD  '} planted bug (scoring disabled) caught: the sniffer no longer finds the CloudTrail adapter")
    fails += 0 if killed else 1
    print("grade-selftest: " + ("all hold, 1 of 1 mutants killed" if fails == 0 else f"{fails} failure(s)"))
    return 0 if fails == 0 else 1


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.log:
        ap.error("give a log file (JSONL), or --selftest")
    r = grade(a.log)
    return r if isinstance(r, int) else r[0]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
