# Process scorecard, 2026-12-28

Counted from this repository and its `live-anchors` branch by `tools/scorecard.py`. Numbers, not judgements.

## Self-test
- `selftest.sh`: **PASS**; 316 ok, 3 expected failures (each disclosed with its reason), 0 failures
- planted bugs caught: **45 of 45**

## Published grades under today's checker
- 120 stored grades re-run: **120 reproduced exactly**, 0 moved and stated, 0 moved and not stated

## Anchored evidence
- 14 days anchored (2026-12-14 to 2026-12-27), 120 stored grades
- 14 days with a witness-signed statement, 14 with a Bitcoin timestamp, 6 cross-checked against the real checker
- 14 absent records; witness key pinned: True

## Outside findings
- 38 numbered findings; 21 carry a Status line, of which 21 say fixed, closed or corrected; 17 have no Status line (read the entry)
- days-to-fix: **not computed** (17 entries carry a Reported date; fix dates are not recorded as a field, so a median would be invented)

## Supply chain
- 27 workflows; action references pinned by commit hash: **62**, by tag or branch: 0

## Published process
- 9 corrigenda, 3 release notes, 53 adapter files, 40 kit vectors, 26 third-party rows, 0 stated re-grades

## Not counted here
- The outside operator's own nightly grading runs (they live in that operator's repository).
- Anything about private repositories.
