# Readers checked against the kit

*Added 2026-12-24. The list is empty at the time of writing; the rules come first so that the first
entry is made under them.*

## What this list is

A **kit-checked reader** is a VLC-1 checker, written by someone other than this project, whose
verdicts on the kit's 40 small logs ([`vectors/`](vectors/)) equal the reference answers in
[`expected.json`](expected.json), run by its own author and reported here in public. The working
name of that state is *kit-checked*; the name is provisional and may be replaced before the first
entry, never after.

That is all it says. It says the reader agrees with the reference checker on 40 logs that exercise
the rules in [`README.md`](README.md). It does not grade a product, it is not a certification,
there is no mark, and nobody is "VLC-1 compliant" because of a line here. The same shape as
self-certification elsewhere: the implementer runs the open test suite, signs their own result,
and the result is published where anyone can read it.

## How an entry is made

1. Run your reader over every file in `vectors/` and compare with `expected.json`. The kit's own
   harness, [`run_kit.py`](run_kit.py), does this for a reader that takes a path and prints a
   verdict; any harness is fine as long as the output is shown.
2. Open an issue with the **Kit result** template. It asks for: the reader's name and version, a
   link to its source or binary if public, the commit of this repository you used, the SHA-256
   of the `expected.json` you compared with, the full output of the run, and one honest sentence
   on independence: whether the reader's author had read `conformance.py` before writing it.
3. This project reads the issue and adds a row below with those facts, as reported. **This project
   does not run your code.** Where the reader is public, anyone can re-run it; where it is not, the
   row says so, and the row is worth exactly what a reader's own word is worth.
4. A row is dated and names the kit it was checked against (by the `expected.json` hash). When the
   kit gains vectors, or after twelve months, the row keeps its date and gains the note
   *as of <date>, kit <hash>*; it returns to current when the reader is re-run and re-reported.
   Nothing is removed; a reader that no longer agrees is marked *disagrees since <date>* with the
   vectors named.

A reader whose author had read `conformance.py` is listed with that stated. It still counts as a
second reading of the rules; it does not count as evidence that the rules are complete, because
whatever the author misread in the rules they may have copied from the code.

## Why the number is 40 and not more

The kit covers one format (`sha256-chain-canonical` with a stated root), the END marker, the
ordinal, DROP records and coverage declarations. It does not cover adapters, attested levels or
anchoring, and it says so in `README.md`. A reader that handles more than the kit is welcome to
say so in its row; the kit will not have checked it.

## Entries

| Reader | Author | Kit (`expected.json` SHA-256, first 12) | Result | Independence (as stated) | Date | Row status |
| --- | --- | --- | --- | --- | --- | --- |
| *(none yet)* | | | | | | |

The project's own second reader, written on 2026-12-23 to find gaps in the kit, agreed on all 39
(the kit's size then; a 40th log, a number no double can hold, was added on 2026-12-28)
and found three implementer mistakes the kit then gained vectors for. It is not listed: its author
had read the checker, and the point of this list is readings by other people.
