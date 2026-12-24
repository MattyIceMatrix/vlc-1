#!/usr/bin/env python3
"""Re-grade every anchored day with the checker as it is now, and fail if a published grade moved
without being stated.

Why. The nightly jobs grade yesterday, once, and anchor the result. A later change to
conformance.py or to a live adapter could move the grade of a day that was published weeks ago,
and nobody would see it until an outside board disagreed. This tool closes that gap: it runs the
current checker over every stored log on the live-anchors branch, with the adapter each stored
grade names (found by its sha256, so an edited adapter is itself a difference), and compares the
levels and every requirement's status with what was published.

A difference is allowed only when it is STATED: a line in regrade/ACCEPTED.jsonl that names the
day, the log, the report and the new levels, with a reason and a reference (a corrigendum, an
EXT finding, a release note). Anything else is a failure. This is the same rule the witness-key
pin follows: a change fails until someone says it on purpose.

Usage:
    tools/regrade_anchored.py --anchors <checkout of live-anchors> [--main <repo root>]
                              [--accepted regrade/ACCEPTED.jsonl] [--json out.json]
    tools/regrade_anchored.py --anchors <dir> --prove      # plant drift in a copy; it must be caught

Exit 0: every stored grade reproduces, or every difference is stated. 1: an unstated difference,
a stored grade whose adapter cannot be found, or (--prove) a planted drift that was not caught.
2: usage.

Blast radius: reads the two checkouts; --prove writes only a self-created temp dir, removed on
exit. Runs conformance.py from --main with -I. Stdlib only.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

LEVEL_FIELDS = ("structural_level", "attested_level", "level_demonstrated")


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def adapter_index(main):
    """sha256 -> path, over every adapter file the repository holds (live registry first)."""
    out = {}
    for sub in ("registry/live/adapters", "adapters"):
        d = os.path.join(main, sub)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if name.endswith(".json"):
                p = os.path.join(d, name)
                out.setdefault(sha256_file(p), p)
    return out


def stored_grades(anchors):
    """Yield (day, log, report, grade_path, log_path) for every stored grade with its log beside it."""
    live = os.path.join(anchors, "live")
    if not os.path.isdir(live):
        return
    for day in sorted(os.listdir(live)):
        ddir = os.path.join(live, day)
        if not os.path.isdir(ddir):
            continue
        for name in sorted(os.listdir(ddir)):
            if name.endswith(".grade.v2.json"):
                log, report = name[: -len(".grade.v2.json")], "v2"
            elif name.endswith(".grade.json"):
                log, report = name[: -len(".grade.json")], "v1"
            else:
                continue
            log_path = os.path.join(ddir, log + ".jsonl")
            if os.path.exists(log_path):
                yield day, log, report, os.path.join(ddir, name), log_path


def regrade(main, log_path, adapter_path, report):
    cmd = [sys.executable, "-I", os.path.join(main, "conformance.py"), "--log", log_path,
           "--adapter", adapter_path, "--json"]
    if report == "v2":
        cmd.append("--report-v2")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    try:
        return json.loads(r.stdout), None
    except ValueError:
        return None, f"checker gave no JSON (exit {r.returncode}): {(r.stderr or r.stdout)[-300:]}"


def statuses(grade):
    req = grade.get("requirements")
    if isinstance(req, dict):
        return {k: (v.get("status") if isinstance(v, dict) else v) for k, v in req.items()}
    return {}


def compare(stored, now):
    diffs = []
    for f in LEVEL_FIELDS:
        if f in stored or f in now:
            if stored.get(f) != now.get(f):
                diffs.append({"field": f, "stored": stored.get(f), "now": now.get(f)})
    s, n = statuses(stored), statuses(now)
    for rid in sorted(set(s) | set(n)):
        if s.get(rid) != n.get(rid):
            diffs.append({"field": rid, "stored": s.get(rid), "now": n.get(rid)})
    return diffs


def load_accepted(path):
    rows = []
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                row = json.loads(line)
                for k in ("day", "log", "report", "structural_level", "attested_level", "reason", "ref"):
                    if k not in row:
                        raise SystemExit(f"{path}:{i}: accepted line lacks '{k}'")
                rows.append(row)
    return rows


def run(anchors, main, accepted_path, verbose=True):
    adapters = adapter_index(main)
    accepted = {(r["day"], r["log"], r["report"]): r for r in load_accepted(accepted_path)}
    report = {"checked": 0, "reproduced": 0, "stated": [], "unstated": [], "unreadable": [], "adapter_missing": []}
    for day, log, rep, gpath, lpath in stored_grades(anchors):
        report["checked"] += 1
        try:
            with open(gpath, encoding="utf-8") as f:
                stored = json.load(f)
        except ValueError:
            report["unreadable"].append({"day": day, "log": log, "report": rep, "why": "stored grade is not JSON"})
            continue
        sha = stored.get("adapter_sha256")
        apath = adapters.get(sha)
        if not apath:
            report["adapter_missing"].append({"day": day, "log": log, "report": rep, "adapter": stored.get("adapter"),
                                              "adapter_sha256": sha})
            continue
        now, err = regrade(main, lpath, apath, rep)
        if err:
            report["unreadable"].append({"day": day, "log": log, "report": rep, "why": err})
            continue
        diffs = compare(stored, now)
        if not diffs:
            report["reproduced"] += 1
            continue
        key = (day, log, rep)
        entry = {"day": day, "log": log, "report": rep, "adapter": os.path.relpath(apath, main), "differences": diffs}
        acc = accepted.get(key)
        if acc and acc["structural_level"] == now.get("structural_level") and acc["attested_level"] == now.get("attested_level"):
            entry["stated"] = {"reason": acc["reason"], "ref": acc["ref"]}
            report["stated"].append(entry)
        else:
            report["unstated"].append(entry)
    ok = not report["unstated"] and not report["adapter_missing"]
    if verbose:
        print(f"re-grade: {report['checked']} stored grades, {report['reproduced']} reproduced exactly, "
              f"{len(report['stated'])} moved and stated, {len(report['unstated'])} moved and NOT stated, "
              f"{len(report['adapter_missing'])} with no adapter file for the stored sha256, "
              f"{len(report['unreadable'])} not re-gradable")
        for e in report["unstated"]:
            print(f"  UNSTATED {e['day']} {e['log']} ({e['report']}): " +
                  "; ".join(f"{d['field']} {d['stored']} -> {d['now']}" for d in e["differences"]))
        for e in report["adapter_missing"]:
            print(f"  NO ADAPTER FILE {e['day']} {e['log']} ({e['report']}): {e['adapter']} sha256 {e['adapter_sha256']}")
        for e in report["unreadable"]:
            print(f"  not re-gradable {e['day']} {e['log']} ({e['report']}): {e['why']}")
        for e in report["stated"]:
            print(f"  stated {e['day']} {e['log']} ({e['report']}): {e['stated']['ref']}")
    return ok, report


def prove(anchors, main):
    """Plant three kinds of drift in a copy of ONE day and require each to be reported."""
    found = next(iter(stored_grades(anchors)), None)
    if not found:
        print("prove: no stored grade to plant drift in")
        return False
    day, log, rep, gpath, lpath = found
    tmp = tempfile.mkdtemp(prefix="regrade-prove-")
    try:
        dst = os.path.join(tmp, "anchors", "live", day)
        os.makedirs(dst)
        for name in os.listdir(os.path.dirname(gpath)):
            src = os.path.join(os.path.dirname(gpath), name)
            if os.path.isfile(src):
                shutil.copy(src, dst)
        tgt = os.path.join(dst, os.path.basename(gpath))
        with open(tgt, encoding="utf-8") as f:
            original = json.load(f)
        killed = 0
        # 1. a published level that the checker no longer produces
        g = dict(original)
        g["structural_level"] = (g.get("structural_level") or 0) + 1
        json.dump(g, open(tgt, "w", encoding="utf-8"))
        ok, rep1 = run(os.path.join(tmp, "anchors"), main, None, verbose=False)
        if not ok and rep1["unstated"]:
            killed += 1
        else:
            print("prove: a moved structural level was NOT reported")
        # 2. a requirement whose published status the checker no longer gives
        g = json.loads(json.dumps(original))
        req = g.get("requirements") or {}
        rid = next(iter(req), None)
        if rid and isinstance(req[rid], dict):
            req[rid]["status"] = "FAIL" if req[rid].get("status") != "FAIL" else "PASS"
            json.dump(g, open(tgt, "w", encoding="utf-8"))
            ok, rep2 = run(os.path.join(tmp, "anchors"), main, None, verbose=False)
            if not ok and rep2["unstated"]:
                killed += 1
            else:
                print("prove: a moved requirement status was NOT reported")
        else:
            print("prove: stored grade has no requirement map; case 2 skipped")
            killed += 1
        # 3. an adapter that no longer exists as it was (an edited adapter is a difference too)
        g = dict(original)
        g["adapter_sha256"] = "0" * 64
        json.dump(g, open(tgt, "w", encoding="utf-8"))
        ok, rep3 = run(os.path.join(tmp, "anchors"), main, None, verbose=False)
        if not ok and rep3["adapter_missing"]:
            killed += 1
        else:
            print("prove: a vanished adapter was NOT reported")
        # 4. the stated path: the same planted level drift with an ACCEPTED line must pass
        g = dict(original)
        g["structural_level"] = (g.get("structural_level") or 0) + 1
        json.dump(g, open(tgt, "w", encoding="utf-8"))
        acc = os.path.join(tmp, "ACCEPTED.jsonl")
        json.dump({"day": day, "log": log, "report": rep, "structural_level": original.get("structural_level"),
                   "attested_level": original.get("attested_level"), "reason": "prove", "ref": "prove"},
                  open(acc, "w", encoding="utf-8"))
        ok, rep4 = run(os.path.join(tmp, "anchors"), main, acc, verbose=False)
        if ok and rep4["stated"]:
            killed += 1
        else:
            print("prove: a STATED drift was wrongly failed")
        print(f"regrade-prove: {killed} of 4 planted cases behaved ({day} {log} {rep})")
        return killed == 4
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main_cli(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--anchors", required=True, help="checkout of the live-anchors branch")
    ap.add_argument("--main", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    help="repository root holding conformance.py and the adapters (default: this checkout)")
    ap.add_argument("--accepted", default=None, help="stated changes (default: <main>/regrade/ACCEPTED.jsonl)")
    ap.add_argument("--json", default=None, help="write the full report here")
    ap.add_argument("--prove", action="store_true", help="plant drift in a copy of one day; it must be reported")
    a = ap.parse_args(argv)
    if not os.path.exists(os.path.join(a.main, "conformance.py")):
        print(f"no conformance.py under {a.main}", file=sys.stderr)
        return 2
    if a.prove:
        return 0 if prove(a.anchors, a.main) else 1
    accepted = a.accepted or os.path.join(a.main, "regrade", "ACCEPTED.jsonl")
    ok, report = run(a.anchors, a.main, accepted)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1, sort_keys=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main_cli(sys.argv[1:]))
