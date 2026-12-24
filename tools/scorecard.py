#!/usr/bin/env python3
"""Process scorecard: the numbers this repository's process produces, counted from its files.

Why. Tests, planted bugs, anchored days, outside findings and pinned actions were all countable
by hand (and were, on 2026-12-24) but nothing produced the count automatically or kept it.
This tool counts them from the checkout and from a checkout of the live-anchors branch, and
writes a Markdown page plus one JSON line for a history file. It counts; it does not judge.

What it does NOT compute, and says so: days-to-fix per finding (FINDINGS-EXTERNAL.md carries a
Reported date on some entries and a fix date on few, so a median would be invented), and the
outside operator's own grading runs (those live in the operator's repository, not here).

Usage:
    tools/scorecard.py --anchors <checkout of live-anchors> --selftest-log selftest.txt
                       [--main <repo root>] [--out scorecard.md] [--json-line history.jsonl]

The selftest log is the output of `bash selftest.sh`; pass it rather than letting this tool
run the suite, so the workflow's own run is the one counted.

Blast radius: reads the checkouts and the log; writes only the two named output files.
"""

import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def count_selftest(log_path):
    ok = xfail = bad = 0
    killed = total = 0
    if not log_path or not os.path.exists(log_path):
        return None
    for line in open(log_path, encoding="utf-8", errors="replace"):
        s = line.strip()
        if s.startswith("ok "):
            ok += 1
        elif s.startswith("xfail "):
            xfail += 1
        elif s.startswith("bad ") or s.startswith("FAIL "):
            bad += 1
        for k, t in re.findall(r"(\d+) of (\d+) mutants killed", s):
            killed += int(k)
            total += int(t)
        m = re.search(r"full sweep and (\d+) planted bugs in CI", s)
        if m:
            killed += int(m.group(1))
            total += int(m.group(1))
    verdict = "PASS" if any(l.strip() == "SELFTEST PASS" for l in open(log_path, encoding="utf-8", errors="replace")) else "not PASS"
    return {"ok": ok, "xfail": xfail, "bad": bad, "mutants_killed": killed, "mutants_total": total, "verdict": verdict}


def count_actions(main):
    sha = tag = 0
    for wf in glob.glob(os.path.join(main, ".github", "workflows", "*.yml")):
        for line in open(wf, encoding="utf-8"):
            m = re.search(r"uses:\s*([^\s#]+)", line)
            if not m or m.group(1).startswith("./"):
                continue
            ref = m.group(1).split("@")[-1] if "@" in m.group(1) else ""
            if re.fullmatch(r"[0-9a-f]{40}", ref):
                sha += 1
            else:
                tag += 1
    return {"pinned_by_sha": sha, "by_tag_or_branch": tag,
            "workflows": len(glob.glob(os.path.join(main, ".github", "workflows", "*.yml")))}


def count_findings(main):
    p = os.path.join(main, "FINDINGS-EXTERNAL.md")
    if not os.path.exists(p):
        return None
    text = open(p, encoding="utf-8").read()
    ids = sorted(set(re.findall(r"^## (EXT-\d{3})", text, re.M)))
    entries = re.split(r"^## (?=EXT-\d{3})", text, flags=re.M)[1:]
    with_status = closed = 0
    for e in entries:
        m = re.search(r"\*\*Status:\*\*\s*([^\n]*)", e)
        if m:
            with_status += 1
            if re.search(r"\b(fixed|closed|corrected|resolved)\b", m.group(1), re.I):
                closed += 1
    return {"ids": len(ids), "with_status_line": with_status, "status_says_fixed_or_closed": closed,
            "without_status_line": len(ids) - with_status,
            "reported_dates_present": len(re.findall(r"\*\*Reported:\*\*\s*\d{4}-\d{2}-\d{2}", text))}


def count_anchors(anchors):
    live = os.path.join(anchors, "live")
    if not os.path.isdir(live):
        return None
    days = sorted(d for d in os.listdir(live) if os.path.isdir(os.path.join(live, d)))
    def have(name):
        return sum(1 for d in days if os.path.exists(os.path.join(live, d, name)))
    absent = 0
    ap = os.path.join(anchors, "absent.jsonl")
    if os.path.exists(ap):
        absent = sum(1 for l in open(ap, encoding="utf-8") if l.strip())
    grades = sum(len([f for f in os.listdir(os.path.join(live, d)) if f.endswith(".grade.json") or f.endswith(".grade.v2.json")]) for d in days)
    return {"days": len(days), "first": days[0] if days else None, "last": days[-1] if days else None,
            "stored_grades": grades, "days_with_witness_statement": have("witness-statement.json"),
            "days_with_ots_stamp": have("heads.txt.ots"), "days_with_crosscheck": have("crosscheck.json"),
            "absent_records": absent, "witness_key_pinned": os.path.exists(os.path.join(anchors, "witness-pubkey.json"))}


def regrade(main, anchors):
    r = subprocess.run([sys.executable, "-I", os.path.join(main, "tools", "regrade_anchored.py"),
                        "--anchors", anchors, "--main", main], capture_output=True, text=True, timeout=1200)
    m = re.search(r"re-grade: (\d+) stored grades, (\d+) reproduced exactly, (\d+) moved and stated, (\d+) moved and NOT stated", r.stdout)
    if not m:
        return {"error": (r.stdout + r.stderr)[-300:]}
    return {"checked": int(m.group(1)), "reproduced": int(m.group(2)), "stated": int(m.group(3)),
            "unstated": int(m.group(4)), "exit": r.returncode}


def count_docs(main):
    def n(pattern):
        return len(glob.glob(os.path.join(main, pattern)))
    third = 0
    tp = os.path.join(main, "THIRD-PARTY.md")
    if os.path.exists(tp):
        third = sum(1 for l in open(tp, encoding="utf-8") if l.startswith("| **"))
    return {"corrigenda": n("CORRIGENDUM-*.md"), "release_notes": n("RELEASE-NOTES-*.md"),
            "adapters": n("adapters/*.json") + n("registry/live/adapters/*.json"),
            "kit_vectors": n("implement/vectors/*.jsonl"), "third_party_rows": third,
            "accepted_regrades": sum(1 for l in open(os.path.join(main, "regrade", "ACCEPTED.jsonl"), encoding="utf-8")
                                     if l.strip() and not l.startswith("#")) if os.path.exists(os.path.join(main, "regrade", "ACCEPTED.jsonl")) else 0}


def render(card):
    s = card
    L = [f"# Process scorecard, {s['date']}", "",
         "Counted from this repository and its `live-anchors` branch by `tools/scorecard.py`. Numbers, not judgements.", ""]
    st = s.get("selftest")
    if st:
        L += ["## Self-test", f"- `selftest.sh`: **{st['verdict']}**; {st['ok']} ok, {st['xfail']} expected failures (each disclosed with its reason), {st['bad']} failures",
              f"- planted bugs caught: **{st['mutants_killed']} of {st['mutants_total']}**", ""]
    rg = s.get("regrade")
    if rg and "error" not in rg:
        L += ["## Published grades under today's checker",
              f"- {rg['checked']} stored grades re-run: **{rg['reproduced']} reproduced exactly**, {rg['stated']} moved and stated, {rg['unstated']} moved and not stated", ""]
    an = s.get("anchors")
    if an:
        L += ["## Anchored evidence", f"- {an['days']} days anchored ({an['first']} to {an['last']}), {an['stored_grades']} stored grades",
              f"- {an['days_with_witness_statement']} days with a witness-signed statement, {an['days_with_ots_stamp']} with a Bitcoin timestamp, {an['days_with_crosscheck']} cross-checked against the real checker",
              f"- {an['absent_records']} absent records; witness key pinned: {an['witness_key_pinned']}", ""]
    fi = s.get("findings")
    if fi:
        L += ["## Outside findings", f"- {fi['ids']} numbered findings; {fi['with_status_line']} carry a Status line, of which {fi['status_says_fixed_or_closed']} say fixed, closed or corrected; {fi['without_status_line']} have no Status line (read the entry)",
              f"- days-to-fix: **not computed** ({fi['reported_dates_present']} entries carry a Reported date; fix dates are not recorded as a field, so a median would be invented)", ""]
    ac = s.get("actions")
    if ac:
        L += ["## Supply chain", f"- {ac['workflows']} workflows; action references pinned by commit hash: **{ac['pinned_by_sha']}**, by tag or branch: {ac['by_tag_or_branch']}", ""]
    dc = s.get("docs")
    if dc:
        L += ["## Published process", f"- {dc['corrigenda']} corrigenda, {dc['release_notes']} release notes, {dc['adapters']} adapter files, {dc['kit_vectors']} kit vectors, {dc['third_party_rows']} third-party rows, {dc['accepted_regrades']} stated re-grades", ""]
    L += ["## Not counted here", "- The outside operator's own nightly grading runs (they live in that operator's repository).",
          "- Anything about private repositories.", ""]
    return "\n".join(L)


def main_cli(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--anchors", required=True)
    ap.add_argument("--main", default=ROOT)
    ap.add_argument("--selftest-log", default=None)
    ap.add_argument("--out", default="scorecard.md")
    ap.add_argument("--json-line", default=None)
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    a = ap.parse_args(argv)
    card = {"date": a.date, "selftest": count_selftest(a.selftest_log), "regrade": regrade(a.main, a.anchors),
            "anchors": count_anchors(a.anchors), "findings": count_findings(a.main), "actions": count_actions(a.main),
            "docs": count_docs(a.main)}
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render(card))
    if a.json_line:
        with open(a.json_line, "a", encoding="utf-8") as f:
            f.write(json.dumps(card, sort_keys=True) + "\n")
    print(render(card))
    return 0


if __name__ == "__main__":
    sys.exit(main_cli(sys.argv[1:]))
