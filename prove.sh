#!/usr/bin/env bash
# prove.sh -- one command, one verdict (added 2026-12-24).
#
# What a reviewer runs after a fresh clone, in the order a sceptic would:
#   1. SHA256SUMS: every tracked file is the one the sums name.
#   2. selftest.sh: the whole self-test, planted bugs included (sections 1-38).
#   3. The implementer kit against the reference checker (39 expected answers).
#   4. tools/format_map.py --check: the format map matches the adapters on disk.
#   5. With an anchors checkout (--anchors DIR, or --fetch to clone the public live-anchors branch into a
#      temp dir): every stored grade re-graded by this checker, differences only where regrade/ACCEPTED.jsonl
#      says so.
# Ends with one line: "PROVE PASS" or "PROVE FAIL (n step(s))", exit 0 or 1.
#
# Blast radius: this clone, read-only, plus one temp dir it creates and removes (trap). No installs. No
# network unless --fetch is given (then one `git clone --depth 1` of the public branch).
set -uo pipefail
cd "$(dirname "$0")"
ANCHORS=""; FETCH=0
while [ $# -gt 0 ]; do
  case "$1" in
    --anchors) ANCHORS="${2:?--anchors needs a directory}"; shift 2 ;;
    --fetch) FETCH=1; shift ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
TMP="$(mktemp -d -t vlc1-prove-XXXXXX)"; trap 'rm -rf "$TMP"' EXIT
FAILED=0; T0=$(date +%s)
step() {  # step NAME COMMAND...  (prints ok/FAIL with the command's last line and its seconds)
  local name="$1"; shift; local s=$(date +%s); local out rc
  out=$("$@" 2>&1); rc=$?
  local last; last=$(printf '%s\n' "$out" | grep -vE '^\s*$' | tail -n 1 | cut -c1-110)
  if [ $rc -eq 0 ]; then printf 'ok    %-46s %4ss  %s\n' "$name" "$(( $(date +%s) - s ))" "$last"
  else printf 'FAIL  %-46s %4ss  %s\n' "$name" "$(( $(date +%s) - s ))" "$last"; FAILED=$((FAILED+1)); fi
}
sums_check() { sha256sum -c SHA256SUMS --quiet && echo "every tracked file matches SHA256SUMS"; }
selftest_run() { bash selftest.sh | tee "$TMP/selftest.log" | tail -n 1 | grep -q "SELFTEST PASS" && echo "SELFTEST PASS ($(grep -cE '^\s*ok\s' "$TMP/selftest.log") ok)"; }
kit_run() { python3 -I implement/run_kit.py -- python3 -I tools/reference_as_kit_checker.py '{log}' '{adapter}' | tail -n 1 | tee /dev/stderr | grep -q "39 of 39 agree"; }
regrade_run() { python3 -I tools/regrade_anchored.py --anchors "$1"; }

echo "VLC-1 prove $(git rev-parse --short HEAD 2>/dev/null || echo '(no git)')  $(date -u +%FT%TZ)"
step "1 SHA256SUMS over every tracked file"      sums_check
step "2 selftest.sh (planted bugs included)"      selftest_run
step "3 implementer kit vs reference checker"     kit_run
step "4 format map matches the adapters"          python3 -I tools/format_map.py --check
if [ "$FETCH" -eq 1 ] && [ -z "$ANCHORS" ]; then
  ANCHORS="$TMP/anchors"
  step "5a clone the public live-anchors branch"   git clone -q --depth 1 --branch live-anchors https://github.com/MattyIceMatrix/vlc-1 "$ANCHORS"
fi
if [ -n "$ANCHORS" ]; then
  step "5 re-grade every stored grade"             regrade_run "$ANCHORS"
else
  echo "skip  5 re-grade of stored grades (give --anchors DIR or --fetch)"
fi
echo "----"
if [ "$FAILED" -eq 0 ]; then echo "PROVE PASS  ($(( $(date +%s) - T0 ))s)"; exit 0
else echo "PROVE FAIL ($FAILED step(s))  ($(( $(date +%s) - T0 ))s)"; exit 1; fi
