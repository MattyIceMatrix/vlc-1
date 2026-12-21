# Sample day with a drand beacon (for The HORIZONs Co., 2026-12-21)

`2026-12-21-sample-journal.jsonl` is a **sample**, not a live day. It sits outside `live/` so no nightly board
grades it as one. The three decisions in it are made up (`run_id` "sample", zero argument hashes).

What is real:
- It was written by the octa-edge Worker's own chain code (`ChainCore`, `JOURNAL_CFG`, `rootMode` v2, the opt-in
  beacon from `src/beacon.ts`), with the policy digest of the live journal of 2026-12-20.
- The beacon is drand default-network round 6746006 (2026-12-21T00:00:00Z) as served by api.drand.sh:
  `randomness` is SHA-256 of `signature`, and `round_time` is genesis 1595431050 + (round - 1) x 30.

The only change from a live v2 day is one field in `EPOCH_START`: `beacon`. The v2 root is SHA-256 over the whole
`EPOCH_START`, so the beacon is covered without any change to a reader. Every number in the beacon (`round`,
`round_time`) is an integer; `randomness` and `signature` are lowercase hex strings. No floats are written anywhere.

Checked here:

```
python3 -I tools/beacon_floor.py examples/beacon-sample/2026-12-21-sample-journal.jsonl
{"file":"...","floor":"2026-12-21T00:00:00Z","round":6746006}
python3 -I conformance.py --log examples/beacon-sample/2026-12-21-sample-journal.jsonl \
  --adapter registry/live/adapters/octa-edge.vlc1-adapter.v3.json
structural L4, attested L5 (the live 2026-12-20 journal grades the same)
```
