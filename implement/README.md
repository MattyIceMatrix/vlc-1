# Build your own VLC-1 checker

VLC-1 has one reference checker, `conformance.py`, written by the author of the spec. A second one, written by someone
else from the text, tests the spec in a way the author cannot. This page is everything you need to start: the exact
rules for one log format, and 40 small logs with the right answer for each.

**Please don't read `conformance.py` first.** If this page is not enough, that is a fault in this page. Open an issue
and say where you got stuck. That is as useful as a finished checker.

## What you are building

A program that reads one log and one adapter, and prints the **structural level**, 0 to 4:

```
$ ./my-checker implement/vectors/05-coverage.jsonl adapters/generic-appjsonl.json
{"level": 3}
```

Structural means: decided from the log's own bytes, never from what the producer or the adapter claims
([SPEC 8.4](../SPEC.md)). Level 5 depends on who wrote the log, so no reader of the bytes can give it.

Compare your answers:

```
python3 implement/run_kit.py -- ./my-checker {log} {adapter}
```

You may write the names below into your code. An adapter is a small file that says what a log calls its fields, and
this kit uses only two: `generic-appjsonl` and `generic-appjsonl-policy`. They differ only where this page says so.

Members with a type these rules don't expect, such as a number where a name belongs, are outside this kit. No log here
has one, except where a rule says what to do.

## The rules for this format

Levels are cumulative. If any rule of a level fails, the answer is the level below it. For Level 1, that is 0.

### Reading the log

1. The file must be valid UTF-8. If not: level 0.
2. Lines end with LF or CRLF. Blank lines are skipped. An empty log is level 0.
3. Every line is one JSON object. If a line does not parse, is not an object, names a member twice, or holds `NaN` or
   `Infinity`: level 0.
   (Added 2026-12-27.) A number too large for a double, such as `1e999`, counts as `Infinity` here: many parsers read
   it as infinity without complaint, so check for it yourself. Log 40 holds one (added 2026-12-28); more cases
   are in `examples/number-range/cases.py`.
   (Added 2026-12-28; the 640-digit limit added the same day with 1.4.23-draft.) A plain integer of up to 640
   digits is never out of range: the reference checker keeps it exactly and grades the log. If your language cannot
   hold such an integer exactly, decline to grade the log and say why. Do not refuse it as unreadable, and do not
   grade it from a rounded value. An integer of more than 640 digits (the sign not counted) is refused as
   unreadable, like `1e999`: 640 is the longest integer every Python reads whatever its setting, so a longer one
   would get different answers on different machines. Both points were reported by Toshikatsu Oga
   (The HORIZONs Co., Ltd.). Cases are in `examples/integer-length/cases.py`.
4. A record's kind is its `class` member. `EPOCH_START`, `COVERAGE`, `DROP`, `POLICY` and `END` are not events. Every
   other record is an **event**.

### Level 1: the chain

5. The **canonical form** of an object is JSON with members sorted by name, no spaces, and every character outside
   ASCII written as `\uXXXX` in lowercase hex (a surrogate pair above U+FFFF). This is Python's
   `json.dumps(obj, sort_keys=True, separators=(",", ":"))`. All numbers in this kit are integers.
6. Each record's `hash` is the SHA-256, in lowercase hex, of two strings joined: the **previous hash** as 64 hex
   characters, then the canonical form of the record **without its `hash` member**.
7. The previous hash of the first record is 64 zeros.
   *Policy adapter only:* the first record is the root. Its `hash` is the SHA-256 of the text of its `policy_digest`,
   and the chain runs on from there with the second record. A first record with no `hash` is
   outside this kit.
8. The last record must be `END`. Its `head` must equal the hash of the record before it, and its own `hash` must be
   present and follow rule 6.

### Level 2: the count

9. `END` carries `records` and `lost_total`. Both must be JSON integers, zero or more. Their sum is the number
   **produced**.
10. Each `DROP` record carries `lost`, `from_seq` and `to_seq`, all integers, with `0 <= from_seq <= to_seq`. `lost`
    must equal the size of that interval, both ends included.
11. No delivered event may have a `seq` inside a declared interval.
12. Delivered events, plus the sum of every `lost`, must equal the number produced.

### Level 3: what was being watched

13. There is at least one `COVERAGE` record, and the first one comes before the first event.
14. **Every** `COVERAGE` record has all three members `attached`, `unattached_here` and `excluded_by_design`. Each is
    a list of names separated by commas or spaces. A member may be empty but not missing, except that `attached` must
    name at least one source.
15. No source appears in two of the three lists of the same record.

`basis` is not a structural rule. Leaving it out does not change this level.

### Level 4: which rules were in force

With the plain adapter, stop at 3. With the policy adapter:

16. The first record's `policy_digest` is 64 lowercase hex characters.
17. Every `POLICY` record has `before` and `after`, both non-empty text. `before` must equal the digest in force at
    that point, which then becomes `after`.

## What the last log is for

`39-rewritten-from-scratch` had an event removed and everything recomputed. The right answer is 3. Anyone can recompute
a chain with no key, so no reader can see this from the log alone. Only a head kept somewhere else can show it. A
checker that claims to catch it is wrong.

## What agreement means, and what it doesn't

Agreeing on all 40 means your checker reads this one format as the reference checker does. It does not cover the other
formats, signatures or Level 5, and it does not prove either checker right about a log that isn't here.

If your answer differs from the expected one, and you believe the spec is on your side, please open an issue. The
reference checker has been wrong before, and [the corrigenda](../CORRIGENDUM-2026-09-22-04.md) say so.

## Tell us

Built one? Open an issue with a link, the language, and whether you read `conformance.py` before you finished. All three
matter, and so does an unfinished attempt. We will not list or name you anywhere without asking.

The expected answers come from the reference checker: `python3 implement/build_vectors.py --check` rebuilds every log
and answer. Everything in this folder is under the repository's MIT licence.
