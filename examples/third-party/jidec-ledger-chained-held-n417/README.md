# JIDEC ledger: a head held at an earlier length (fixtures for issue #37)

Fixtures for `--expect-prefix-head HEX[@N]` (VLC-1 1.4.12-draft, EXT-036): the JIDEC ledger's export through n 424, graded against a
value another public log signed when the JIDEC ledger stood at n 417. Adapter: `adapters/jidec-ledger-chained-ordinal.json`
for every case (see Cases).

`export-424.jsonl` is a real capture. Everything else is derived from it by `make_fixtures.py`, which uses the
standard library only:

    python3 -I -B make_fixtures.py --check

rebuilds every derived file in memory, checks the signed event in `held/`, and compares each file here byte for byte.

## Files

| File | What it is |
|---|---|
| `export-424.jsonl` | Lines 1 to 424: the ledger's export (`GET https://ledger.horizonshield.dev/ledger/export.jsonl`) byte for byte, from the copy horizon-shield keeps every day (`workers/hs-ledger/nenrin/survive-v0/kept/export.jsonl` at commit `fa464ff25c52758a4f0b2aa17e354053256f2db8`, 2026-12-03T03:28:45Z, 429 entries). Line 425: the `jidec-head-v1` end marker for n 424, computed by the ledger's recipe. The ledger is append-only, so today's export starts with the same 424 lines. |
| `export-424-rewritten-at-417.jsonl` | Entry 417 given another `claim_sha256`, entries 417 to 424 and the marker re-derived. Every link checks on the log alone. |
| `export-424-rewritten-at-418.jsonl` | The same with entry 418, the first entry after the held length. |
| `export-416.jsonl` | Entries 1 to 416 byte for byte, then the marker for n 416. |
| `export-424-without-420-renumbered.jsonl` | Entry 420 removed and entries 421 to 424 renumbered to 420 to 423, each re-linked to the entry before it, and the end marker re-derived for n 423. Nothing breaks anywhere: the careful removal. |
| `export-424-without-420.jsonl` | Entry 420 removed. Entries 421 to 424 keep their `n` and are re-linked to the entry before them, and the end marker is re-derived for n 424. Every link and the marker check on the log alone; only the sequence of `n` breaks (419, then 421). |
| `held/invinoveritas-witnessed-claim-n417.json` | The held value's source: invinoveritas's signed Nostr event (kind 30078, tag `schema` = `invinoveritas.witnessed_claim.v1`) whose body is the JIDEC `/ledger/head` at n 417, byte for byte as the relay served it. |
| `held/held.json` | The four held values the cases use, each with where it comes from, and what was checked on the event. |
| `EXPECTED.json` | The cases and the verdict the design in #37 gives each. |
| `make_fixtures.py` | Builds and checks all of the above. `cut --from export.jsonl --n 424 --out export-424.jsonl` is how the first file was made. |
| `SHA256SUMS` | SHA-256 of every file here. |

## The held value

Event `f548a0e4d4a24eba97533033a447d237ee44886e326786096417f45ddc432ac9`, signed with invinoveritas's BIP-340 key
`6786e18a864893a900bd9858e650f67ccc3513f248fed374b591e2ff6922fbb7`, created_at 1796143253 (2026-12-01T16:40:53Z),
4,825 bytes, SHA-256 `6f4ec6911d1dfe7283996ae9b0abd23359ef1b958925be655783072632390995`. Its body carries both forms of
the value:

* the marker: `entry_sha256` `2bd0370734df8672752f52b088df34c844712c6d05874abb32274f1a282370cf` for n 417;
* the running head after 417 entries: `head` `70aa3d96221d4c250f3b5150eccfad9a60ca94a364408eb64d3ab10686aeb9e4`.

We took it on 2026-12-03 between 08:15 and 08:25 UTC by asking six relays for its id. nos.lol served it.
relay.primal.net, offchain.pub, nostr.mom and relay.nostr.net answered without it, and relay.damus.io did not connect.
`make_fixtures.py` checks that the event has exactly the seven NIP-01 fields, that its id is the SHA-256 of the NIP-01
serialization, that the BIP-340 signature verifies against the key above, that `body_hash` is the SHA-256 of the body,
and that the body is a `jidec-head-v1` marker for n 417 which `export-424.jsonl` reproduces at that prefix.

What the event itself says it establishes (`source_verification_note`): when this exact body was received and what it
contains, not who wrote the body. The value is held by a second log, taken from that log's own publication and not
from any export graded here.

So the held value is a time-and-content witness. It can anchor records 1 to 417 as they stood when invinoveritas
received the body. It says nothing about who published them: the source named in the event is self-declared by the
submitter and not verified by invinoveritas. An option that accepts this value accepts a time-and-content witness,
and that bounds the level it can support.

The NIP-01 and BIP-340 code in `make_fixtures.py` is a fixture-time check. It confirms the held event before its values
go into `held/held.json`, and nothing in the conformance path depends on it: the cases pass the held values as plain
hex, and a checker for `--expect-prefix-head` needs no signature code. The curve arithmetic is hand-written (taken from
`tools/peer_head/peer_head.py` in horizon-shield); an independent secp256k1 and BIP-340 implementation gives the same
result.

## The marker recipe

    marker = sha256(canon({n, schema: "jidec-head-v1", prev_entry_sha256: head, head}))
    canon  = keys sorted, separators , and : without spaces, non-ASCII escaped

`n` is the last entry's `n`, which is also the number of entries: entries are numbered from 1 without gaps, and each
links to the one before. `head` is that entry's `entry_sha256`. So the marker held at 417 is the recipe with n 417 and
the `entry_sha256` of entry 417. The schema string has been `jidec-head-v1` on every end marker the ledger has served
since `jidec-chain-v1`; from 2026-09-29 the marker carries its own `entry_sha256` by this recipe (before that it did
not, which is `adapters/jidec-ledger-chained-unbound.json`). There is no other marker schema in the ledger's code. If
the recipe ever changes, the marker gets a new schema string and `jidec-head-v1` keeps this recipe.

The lines: `HEAD_SCHEMA` (line 16), `HEAD_RECIPE` (line 80) and `markerSha` (line 85) in
[`workers/hs-ledger/src/chain_v1.mjs`](https://github.com/ogasurfproject-jpg/horizon-shield/blob/286dde63c3e4c001dee51e2e48dab0a999b4bf05/workers/hs-ledger/src/chain_v1.mjs#L80-L87),
and `HEAD_SCHEMA` in `workers/hs-ledger/nenrin/survive-v0/verify_chain.py` (line 36), at horizon-shield commit
`286dde63`.

## Cases

Marker-form cases carry `@N`, as the option requires. N is a length in records; the JIDEC ledger numbers its entries
from 1, so here the length is also the entry number n. Every case names `adapters/jidec-ledger-chained-ordinal.json`
(VLC-1 1.4.10-draft, EXT-035), the variant that declares the ledger's `n` as its ordinal. Under
`adapters/jidec-ledger-chained.json`, which declares none, every verdict is the same except F8, which passes at 417.

| Id | Export | Held value | Expected |
|---|---|---|---|
| P1 | `export-424.jsonl` | marker 2bd03707…@417 | pass, matched at 417 |
| P2 | `export-424.jsonl` | head 70aa3d96…@417 | pass, matched at 417 |
| P3 | `export-424.jsonl` | head 70aa3d96… | pass, and the report names 417 |
| P4 | `export-424-rewritten-at-418.jsonl` | marker 2bd03707…@417 | pass the anchor at 417, and say records 418 to 424 are chain-consistent and bound only by the log's own end marker |
| P5 | `export-424-without-420-renumbered.jsonl` | marker 2bd03707…@417 | pass the anchor at 417, and say records 418 to 423 are chain-consistent and bound only by the log's own end marker |
| F1 | `export-424-rewritten-at-417.jsonl` | marker 2bd03707…@417 | fail VLC-L1-1: no prefix produces the held value |
| F2 | `export-424-rewritten-at-417.jsonl` | head 70aa3d96… | fail VLC-L1-1: no prefix produces the held value |
| F3 | `export-416.jsonl` | marker 2bd03707…@417 | fail VLC-L1-1: truncated below the held length |
| F4 | `export-416.jsonl` | head 70aa3d96…@417 | fail VLC-L1-1: truncated below the held length |
| F5 | `export-416.jsonl` | head 70aa3d96… | fail VLC-L1-1: no prefix produces the held value |
| F6 | `export-424.jsonl` | a fork's marker at 417 (the marker `export-424-rewritten-at-417.jsonl` gives at 417)@417 | fail VLC-L1-1: no prefix produces the held value |
| F7 | `export-424.jsonl` | invinoveritas's own head 281 (`1659a3bd…ad8c`, kept in JIDEC entry 423) | fail VLC-L1-1: no prefix produces the held value |
| F8 | `export-424-without-420.jsonl` | marker 2bd03707…@417 | fail VLC-L1-1: record 419 carries n 421 where 420 is expected, although the held value matches the prefix at 417 |

Each failure in `EXPECTED.json` is the full sentence `conformance.py` 1.4.12-draft prints for VLC-L1-1; the table
shortens them.

P1 and P4 hold for records 1 to 417 only: records 418 to 424 are chain-consistent and bound only by the log's own end
marker. P4 is the control that keeps the report saying so, because the rewrite at 418 is invisible to a value held at
417.

F8 separates "a prefix produces the held value" from "this log verifies". The held value matches at 417, every link
and the end marker recompute, and the marker names the last entry's n. What is wrong is the sequence: n 420 is
missing, so the marker's n 424 stands over 423 entries. The ordinal walk of 1.4.10-draft catches it; a walk of the
links alone does not, which is EXT-035. The case was asked for in the review of #38.

P5 is the careful version of F8: the survivors are renumbered, so there is no gap for the ordinal walk to find. It is
the same kind of change as P4, after the held length and invisible to a value held at 417, so it passes the anchor
with the same limit. Only a value held from after the removal catches it.

## What we verified, and what we did not

Verified, by `make_fixtures.py --check`: every link of every export recomputes, each export ends in the marker the
ledger's recipe gives for its last entry, the held event's id and signature, and that the event's head and marker are
the ones `export-424.jsonl` gives at n 417. Also checked once by hand: the ledger's own marker line at n 429 and all 429
entry lines of the kept export re-serialize to the same bytes as the script writes, so the rewritten lines have the
ledger's format.

Also verified by `make_fixtures.py --check`: in `export-424-without-420.jsonl` every link and the end marker
recompute, lines 1 to 417 are those of `export-424.jsonl` byte for byte, and the sequence of n first breaks at line
420; in `export-424-without-420-renumbered.jsonl` lines 1 to 419 are those of `export-424.jsonl` and the marker names
n 423; every export but `export-424-without-420.jsonl` has no break at all. Both files are byte for byte the ones a
separate script builds.

Run as written: every case, with `conformance.py` 1.4.12-draft at `a3fa8c2`, under both adapters. Under
`adapters/jidec-ledger-chained-ordinal.json` every verdict, matched length and anchored / chain-consistent-only range is
as `EXPECTED.json` states, and each failure is the sentence the checker prints. Under `adapters/jidec-ledger-chained.json`
the same holds except F8, which passes at 417. `selftest.sh` runs all thirteen under both adapters.

Run without the option, on every export, with the same checker: under `adapters/jidec-ledger-chained-ordinal.json` all six
grade structural L1 except `export-424-without-420.jsonl`, which fails VLC-L1-1 ("record 419 carries n 421 where 420 is
expected"). Under `adapters/jidec-ledger-chained.json` all six grade L1, the renumbered file included. Before
1.4.10-draft the unchanged checker gave `export-424-without-420.jsonl` and `export-424.jsonl` the same report (EXT-035).

These files are a third-party example with stated expectations; since 1.4.12-draft the checker confirms every one.

The same cases in the other direction (invinoveritas's export against its head 281 as JIDEC entry 423 holds it) are
proposed in #39, with its operator's agreement.
