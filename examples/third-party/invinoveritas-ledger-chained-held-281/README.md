# invinoveritas verdict ledger: a head held at entry 281 by another log (fixtures for issue #37, the other direction)

These fixtures are the other direction of `examples/third-party/jidec-ledger-chained-held-n417/`:

- That example grades the JIDEC ledger against a value invinoveritas signed.
- This one grades invinoveritas's ledger against invinoveritas's own signed head for its entry 281, as the JIDEC
  ledger holds it in its entry 423.

The operator of invinoveritas agreed to these fixtures on 2026-12-03. He checked the same chain on his side:
- no break from the genesis through entries 40 to 303;
- entry 281's head is `1659a3bd…ad8c`.

The adapter is `adapters/invinoveritas-ledger-live.json` (unchanged):
- integrity `sha256-hex-join`: `head_hash = sha256(content_hash + "|" + prev_head_hash)`;
- root `sha256("invinoveritas-ledger-genesis:before-entry-40")`.

## The listing these rows come from

| | |
| --- | --- |
| URL | `https://api.babyblueviper.com/ledger` |
| taken | once, 2026-12-03T12:05:10Z, HTTP 200 |
| size | 1,152,496 bytes |
| SHA-256 | `7fc577b8170a7367aa19c8cc42ab5f56311442135c8864181071d4a980f5be3b` |
| held head | entry 281, `head_hash` `1659a3bdc027ac296c86d3aeed638371fe9c5de5639a49552aa1f626a7e7ad8c` |

The listing grows with every new entry, so these exact bytes will not be served again. They are not in this folder:
the full bytes are kept in HORIZON SHIELD's evidence copy at https://github.com/ogasurfproject-jpg/horizon-shield/blob/c2b74ef20b33d01c56919ebd602bdaf4fd43735f/tools/peer_head/captures/invinoveritas_ledger_20261203T120510Z.json. What is here is the chain block of
every chained entry, which is all the checker reads.

The listing held 303 entries when it was taken. Entries 40 to 303 carry a `chain` block (264 entries). Entries 1 to
39 predate the chain, as the listing's own `chain_spec` says.

## The rows

`export-303.jsonl` has one row per chained entry, 40 to 303, in entry order. Each row is the entry's `chain` block
from the listing, with a class added:

| row field | from the listing |
| --- | --- |
| `class` | always `ledger-entry` (added; the adapter's `link_class`) |
| `entry` | `entries[i].entry` |
| `content_hash` | `entries[i].chain.content_hash` |
| `prev_head_hash` | `entries[i].chain.prev_head_hash` |
| `head_hash` | `entries[i].chain.head_hash` |

Entry 40's chain block also carries `prev_head_hash_note` (a sentence naming the genesis). It is not in the row, as
in `invinoveritas-ledger-live-full.jsonl`. The rows are written as compact JSON with the keys in the order above, one
per line.

The chain starts at entry 40, so counting rows gives 242 where the entry number is 281; N in HEX@N is the entry number.

## Files

| File | What it is |
| --- | --- |
| `export-303.jsonl` | The 264 rows above. Every other file is made from it and `held/jidec-entry-423.json` by `make_fixtures.py`. |
| `export-303-rewritten-at-281.jsonl` | Entry 281 is given another `content_hash` (not a real record), and entries 281 to 303 are re-derived. Every link checks on the log alone. |
| `export-303-rewritten-at-282.jsonl` | The same with entry 282, the first entry after the held one. |
| `export-280.jsonl` | Entries 40 to 280 of `export-303.jsonl`. |
| `export-303-without-290.jsonl` | Entry 290 removed. Entries 291 to 303 keep their numbers and are re-linked to the entry before them. The entry number is not in the hash, so every link checks on the log alone; only the numbering breaks (289, then 291). |
| `held/jidec-entry-423.json` | `GET https://ledger.horizonshield.dev/ledger/423?format=json`, byte for byte (2026-12-03T12:05:10Z): the JIDEC ledger entry that holds head 281. It is anchored to Bitcoin block 978467. |
| `held/head-281-event.json` | invinoveritas's signed Nostr event for head 281 (kind 30078, schema `invinoveritas.ledger_chain_head.v1`), byte for byte as JIDEC entry 423 holds it. Its SHA-256 is `3899dfe8d8ff78cfc54aa09a012fd851bf11fe92c34f4a204a86019e3d6713be`. |
| `held/held.json` | The three held values the cases use, where each comes from, and what was checked on the event. |
| `EXPECTED.json` | The cases and the verdict the design in #37 gives each. The listing's URL, time, size and SHA-256 are at its top and in every case. |
| `make_fixtures.py` | Builds everything above and checks it, using the standard library only. |
| `SHA256SUMS` | SHA-256 of every file here. |

    python3 -I -B make_fixtures.py --check

The check does the following:
- It checks that `export-303.jsonl` is the file cut on 2026-12-03 (its SHA-256 is pinned in the script) and that
  every row has exactly the shape above.
- It rebuilds every derived file in memory and compares each file here byte for byte.
- It recomputes the whole chain from the genesis, and checks that the head at entry 281 is the held head.
- On the held event, it checks:
  - `held/jidec-entry-423.json` hashes to its claim;
  - the event bytes in it hash to the value it records;
  - the event has exactly the seven NIP-01 fields, and its id is the SHA-256 of the NIP-01 serialization;
  - the BIP-340 signature verifies against `6786e18a864893a900bd9858e650f67ccc3513f248fed374b591e2ff6922fbb7`, and a
    changed signature does not;
  - the head in its content recomputes from its `content_hash` and `prev_head_hash`.
- It checks the shape of `export-303-without-290.jsonl`: every link recomputes, entries 40 to 281 are those of
  `export-303.jsonl`, its head at 281 is the held head, and the numbering first breaks at entry 291.
- It grades each case and requires the result the design states.

## What the held head establishes

JIDEC ledger entry 423 holds invinoveritas's signed head event byte for byte, and the entry is anchored to Bitcoin
block 978467. That makes it a time-and-content witness: the head existed in this form by the entry's time. Who wrote
the head is a separate question, answered here by the event's own BIP-340 signature with invinoveritas's key. A
checker given the head as plain hex relies on neither; whoever supplies the value vouches for where it came from.

The NIP-01 and BIP-340 code in `make_fixtures.py` is a fixture-time check. It confirms the held event before its head
goes into `held/held.json`, and nothing in the conformance path depends on it. It is the same hand-written code as in
the first direction.

## Cases

invinoveritas's chain has one form of head (`head_hash`) and no self-bound end marker, so every case uses the head
form.

| Id | Export | Held value | Expected |
| --- | --- | --- | --- |
| P1 | `export-303.jsonl` | head 1659a3bd…@281 | pass, matched at 281 |
| P2 | `export-303.jsonl` | head 1659a3bd… | pass, and the report names 281 |
| P3 | `export-303-rewritten-at-282.jsonl` | head 1659a3bd…@281 | pass the anchor at 281; records 282 to 303 are chain-consistent and bound only by the log itself |
| F1 | `export-303-rewritten-at-281.jsonl` | head 1659a3bd…@281 | fail: no prefix produces the held value |
| F2 | `export-303-rewritten-at-281.jsonl` | head 1659a3bd… | fail: no prefix produces the held value |
| F3 | `export-280.jsonl` | head 1659a3bd…@281 | fail: truncated below the held length |
| F4 | `export-280.jsonl` | head 1659a3bd… | fail: no prefix produces the held value |
| F5 | `export-303.jsonl` | a fork's head at 281 (`822411d0…`, the head `export-303-rewritten-at-281.jsonl` gives at 281)@281 | fail: no prefix produces the held value |
| F6 | `export-303.jsonl` | the JIDEC ledger's head after 417 entries (`70aa3d96…`, the value of the first direction) | fail: no prefix produces the held value |
| F7 | `export-303-without-290.jsonl` | head 1659a3bd…@281 | fail: the chain itself is broken (entry 291 where 290 should be), although the held head matches the prefix at 281 |

F5 and F6 fail on the real export by design, because the held value is not invinoveritas's. The operator asked that
they stay: a checker that cannot fail checks nothing. No case fails on the real export with invinoveritas's own head.

F7 separates "a prefix produces the held value" from "this log verifies". The held head matches at 281 and every link
recomputes, because the entry number is not in the hash. Only a walk of the entry numbers finds that 290 is missing.
The case was asked for in the review of #38.

## What was verified, and what was not

Verified, by `make_fixtures.py --check`:
- Every link of every export recomputes.
- The real export reaches the held head at entry 281.
- The held event's id and signature verify.
- The verdicts agree with the design.

Negative controls of the grader, run once by hand, all fail on the chain itself:
- a `content_hash` edited without re-deriving;
- a middle entry removed;
- two entries swapped.

Not verified here:
- `content_hash` against each entry's full `record`. The listing does not serve `record` (only
  `GET /ledger/{entry}` does, as `chain_spec.content_hash_spec` says). These fixtures bind continuity, not content.
- The newest head event. The rows end at entry 303 without a `chain-head` row, because no relay was asked.
  Run once, unchanged, `conformance.py` (VLC-1 1.4.9-draft at `d815700e`) with this adapter reports VLC-L1-1 ok on
  `export-303-without-290.jsonl`, as on `export-303.jsonl`, and stops both at L0 on VLC-L1-3 for that reason.
- `conformance.py` with any change. The verdicts in `EXPECTED.json` are what the design in #37 says they should be,
  for the checker to confirm or correct.
