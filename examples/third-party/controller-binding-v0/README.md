# controller-binding-v0: an independent check, and one missing vector

agent-action-capsule's `spec/controller-binding-v0.md` lets two keys state that one controller holds
both. Its conformance vectors ship with its own four implementations. This folder is a fifth verifier,
written from the spec text alone. It imports nothing from that project and reads the vectors as data.

```
python3 -I examples/third-party/controller-binding-v0/run_all.py
```

## What it found (13 December 2026)

- **42 of 42 vectors agree**, with nothing left unrun. The 8 `bip340` (Nostr key) vectors are checked
  by `bip340.py`, a BIP-340 verifier written from the BIP-340 text. It agrees with all 19 official
  BIP-340 test vectors (`bip340-test-vectors.csv`).
- **One gap.** Five deliberate bugs were planted in the `bip340` path. The published set catches four of
  them. It misses a verifier that drops BIP-340's rule that R must have an even y. That verifier
  passes all 42 vectors, yet accepts signatures BIP-340 calls invalid.
- **The case that closes it.** `build_bip340_oddy_case.py` writes `proposed_case_bip340_odd_y.json`
  (`nostr-sig-r-odd-y`). It is `valid-nostr-key` with the Nostr half's signature replaced by one whose R
  has odd y, made with the vectors' own published TEST-ONLY key. Expected: `controller_binding_signatures`
  FAIL. With it, a correct verifier agrees 43 of 43, and the bug above is caught. The builder is
  deterministic, and the selftest checks that it reproduces the committed file.

Reported upstream in agent-action-capsule issue #941, where five earlier proposed cases also live.

## What it does not check

The credential, issuer independence, the halves' own signatures and `proves`. These are reported as
NOT RUN rather than guessed. Agreement means this verifier and the vectors' expected values match
case by case. It is not a conformance claim for anyone, and VLC-1 makes none about this format.

## Files and their licences

| File | Origin | Licence |
|---|---|---|
| `check_cb_v0.py`, `bip340.py`, `build_bip340_oddy_case.py`, `run_all.py`, `proposed_case_bip340_odd_y.json` | this repository | CC0, as the rest of VLC-1 |
| `vectors-aac-0b72069.json` | `vectors/controller-binding-v0/vectors.json` of action-state-group/agent-action-capsule at commit `0b720698003fc3597e73c9a1e328bab24c542843`, unmodified | BSD 3-Clause, Copyright (c) 2026 Action State Group, Inc.; text in `LICENSE-agent-action-capsule-vectors` |
| `bip340-test-vectors.csv` | `bip-0340/test-vectors.csv` of bitcoin/bips, unmodified | BSD 2-Clause, as BIP-340 states (authors Pieter Wuille, Jonas Nick, Tim Ruffing) |

`bip340.py` verifies only and is not constant-time. It handles public data. Do not reuse it to sign.
