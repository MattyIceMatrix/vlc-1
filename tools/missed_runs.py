#!/usr/bin/env python3
"""Missed-run watchdog (added 2026-12-21). GitHub's scheduler sometimes runs a cron hours late or not at all. This
reads a manifest of the workflows that must succeed every day, checks today's (UTC) runs of each, and re-dispatches
any without a successful run, ONE AT A TIME, waiting for each to finish (workflows that share a concurrency group
would otherwise cancel each other's pending runs). Dispatch uses the workflow's default inputs only.
Blast radius: this repository's Actions (read runs, dispatch workflows) through the gh CLI; writes a Markdown summary
to $GITHUB_STEP_SUMMARY when set, and nothing else.

    missed_runs.py MANIFEST.json [--dry-run]

Manifest: {"workflows": [{"file": "live-evidence.yml", "days": "daily" | "weekdays", "ok": ["success", ...]}]}
Exit 0 every workflow ran (or was recovered), 1 a recovery failed or could not start, 2 bad manifest.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time

REPO = os.environ.get("GITHUB_REPOSITORY", "")
REF = os.environ.get("WATCHDOG_REF", "main")
WAIT_S, POLL_S = 45 * 60, 20


def gh(*args):
    out = subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip()[:300])
    return json.loads(out.stdout) if out.stdout.strip() else None


def runs_today(wf, today):
    r = gh(f"repos/{REPO}/actions/workflows/{wf}/runs?per_page=30&created=>={today}T00:00:00Z")
    return r.get("workflow_runs", [])


def due(entry, now):
    days = entry.get("days", "daily")
    return days == "daily" or (days == "weekdays" and now.weekday() < 5)


def check(manifest, now, dry=False):
    today = now.strftime("%Y-%m-%d")
    report, failed = [], False
    for e in manifest["workflows"]:
        wf, ok = e["file"], set(e.get("ok", ["success"]))
        if not due(e, now):
            report.append((wf, "not due today", "")); continue
        runs = runs_today(wf, today)
        if any(r.get("conclusion") in ok for r in runs):
            report.append((wf, "ran", "")); continue
        if any(r.get("status") != "completed" for r in runs):
            report.append((wf, "still running", "")); continue
        if dry:
            report.append((wf, "MISSED (dry run: not dispatched)", "")); continue
        before = {r["id"] for r in runs}
        try:
            subprocess.run(["gh", "api", "-X", "POST", f"repos/{REPO}/actions/workflows/{wf}/dispatches", "-f", f"ref={REF}"],
                           check=True, capture_output=True, text=True, timeout=120)
        except subprocess.CalledProcessError as x:
            report.append((wf, "MISSED, dispatch failed", x.stderr.strip()[:200])); failed = True; continue
        deadline, run = time.time() + WAIT_S, None
        while time.time() < deadline:
            time.sleep(POLL_S)
            new = [r for r in runs_today(wf, today) if r["id"] not in before]
            if new:
                run = new[0]
                if run.get("status") == "completed":
                    break
        if run is None or run.get("status") != "completed":
            report.append((wf, "MISSED, re-run did not finish in time", run.get("html_url", "") if run else "")); failed = True
        elif run.get("conclusion") in ok:
            report.append((wf, "MISSED, recovered", run.get("html_url", "")))
        else:
            report.append((wf, f"MISSED, re-run {run.get('conclusion')}", run.get("html_url", ""))); failed = True
    return report, failed


def main(argv):
    if not argv:
        print(__doc__, file=sys.stderr); return 2
    try:
        manifest = json.load(open(argv[0]))
        assert isinstance(manifest.get("workflows"), list)
    except (OSError, ValueError, AssertionError) as x:
        print(f"bad manifest: {x}", file=sys.stderr); return 2
    now = dt.datetime.now(dt.timezone.utc)
    report, failed = check(manifest, now, "--dry-run" in argv)
    lines = [f"### Missed-run watchdog, {now:%Y-%m-%d %H:%M} UTC", "", "| Workflow | Today | Run |", "|---|---|---|"]
    lines += [f"| {w} | {s} | {u} |" for w, s, u in report]
    missed = [s for _, s, _ in report if s.startswith("MISSED")]
    if not missed:
        verdict = "Nothing missed."
    elif "--dry-run" in argv:
        verdict = f"{len(missed)} missed (dry run: nothing dispatched)."
    else:
        verdict = f"{len(missed)} missed; " + ("all recovered." if not failed else "NOT all recovered.")
    lines += ["", verdict]
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text + "\n")
    for w, s, _ in report:
        if s.startswith("MISSED"):
            print(f"::{'warning' if s.endswith('recovered') or 'dry run' in s else 'error'}::{w}: {s}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
