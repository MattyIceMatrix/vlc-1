# Sample day with a v2 drand beacon (for The HORIZONs Co., 2026-12-21)

`2026-12-21-sample-v2-journal.jsonl` is a **sample**, not a live day. It sits outside `live/` so no nightly board
grades it as one. It is the v1 sample in `../beacon-sample/` written again with the v2 beacon: same producer, policy
digest, coverage, three made-up decisions (`run_id` "sample", zero argument hashes) and timestamps.

The only difference from the v1 sample is the beacon in `EPOCH_START`:
- `"v": "octa.beacon.drand.v2"` instead of `v1`;
- one new field, `previous_signature`: round 6746005's signature. drand's default network is chained, so round
  6746006's BLS signature covers it; with it in the record, the signature can be checked from the log alone.

Every hash changes, because the v2 root is SHA-256 over the whole `EPOCH_START` and every later record chains from it.
It was written by the octa-edge chain code (`ChainCore`, `rootMode` v2, `drandEpochFieldsV2` from `src/beacon.ts` in
moore-labs PR #224), with the relay answer for round 6746006 as api.drand.sh serves it. SHA-256 of
`previous_signature` is round 6746005's published randomness `fecf3ae0…ba23`.

Checked here (not checked: the BLS signature itself, which needs a BLS12-381 library):

```
python3 -I tools/beacon_floor.py examples/beacon-sample-v2/2026-12-21-sample-v2-journal.jsonl
{"file":"...","floor":"2026-12-21T00:00:00Z","round":6746006}
python3 -I conformance.py --log examples/beacon-sample-v2/2026-12-21-sample-v2-journal.jsonl \
  --adapter registry/live/adapters/octa-edge.vlc1-adapter.v3.json
structural L4, attested L5 (the same as the v1 sample)
```
