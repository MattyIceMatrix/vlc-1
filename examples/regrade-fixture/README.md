# Re-grade fixture

One anchored day, copied byte for byte from the `live-anchors` branch on 2026-12-24
(`live/2026-12-14/site-journal.jsonl` and its published grade), so that `selftest.sh` can prove
`tools/regrade_anchored.py` reports planted drift without a network or a second checkout.
The full re-grade of every anchored day runs in CI (`.github/workflows/regrade-anchored.yml`).
Never edit these two files; if the checker legitimately moves this day's grade, state it in
`regrade/ACCEPTED.jsonl` like any other day.
