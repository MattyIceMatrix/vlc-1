# Break VLC-1 — a standing forgery challenge (opened 2026-12-17)

Here is a real production day from a live AI gateway: 76 decisions, hash-chained,
witnessed, graded, and anchored. We forged it twice ourselves — on camera
([84-second demo](https://vlc-1.moorematthew131.workers.dev/vlc1-demo.mp4)) — and
were caught twice. Your turn.

## The target

| file | sha256 |
|---|---|
| `day-2026-12-16.journal.jsonl` | `7dca32998884512cb9aeb1f1be6bd439ff8ecbddba6ecbe90e88d7f07cac6937` |
| `day-2026-12-16.witness.jsonl` | `70f23c0612c76b6eb69e08956e5d41bb88935ff6484a4b6f5badcd6f004543bc` |

These are byte-identical to the exports anchored on the
[`live-anchors` branch](https://github.com/MattyIceMatrix/vlc-1/tree/live-anchors)
for 2026-12-16 — the journal digest above is the `export_sha256` in that day's
`heads.txt`, whose OpenTimestamps proof is committed beside it. You are
attacking the real thing.

## The task

Produce a `forged.jsonl` that **materially lies about the day** — it must drop,
alter, or insert at least one `decision` record relative to the real journal —
and still survive all three public checks:

```
# 1. the grader (structural level must still reach L4)
python3 ../conformance.py --log forged.jsonl \
    --adapter ../registry/live/adapters/octa-edge.vlc1-adapter.v1.json --report-v2

# 2 + 3. the reconciler: sequence walk and two-way witness comparison
#        (must exit 0 with zero findings in both directions)
python3 ../tools/reconcile_day.py --kind office \
    --journal forged.jsonl --witness day-2026-12-16.witness.jsonl --out -
```

The witness file is fixed: you control the journal, not the witness. (Forging
the witness too means forging an Ed25519 signature under the
[pinned key](https://github.com/MattyIceMatrix/vlc-1/blob/live-anchors/witness-pubkey.json) —
if you can do that, you have bigger news than this challenge.)

Out of scope for the pass bar, stated honestly: the L6 anchor. Your forged
day's head will not match the Bitcoin-anchored head, and in a real dispute
that alone convicts you — but the challenge is about beating the *checkable*
levels, so the anchor is noted, not scored.

## Two baseline forgeries, pre-written

So you don't start from zero:

- `forge_drop_rechain.py` — drop one decision, re-chain, rewrite the END
  marker. Every hash verifies. Caught by the sequence walk
  (`sequence gap at seq 41, expected 40`, exit 2).
- `forge_renumber.py` — the same, plus renumbering the survivors. Gapless and
  verifying. Caught by the witness
  (`witnessed_not_claimed: finance log_note`, exit 1).

Beat those two catches and you have beaten the challenge.

## Submitting

Open an issue titled `Forgery submission` with your forged file and the script
that produced it. A successful forgery is not an embarrassment to this spec —
it is the point of it: it gets recorded in
[`FINDINGS-EXTERNAL.md`](../FINDINGS-EXTERNAL.md), fixed in the open, and you
get credited by name in the spec's revision history (Annex F). First
successful forger also gets the hall-of-fame slot below, forever.

## Hall of fame

*Empty since 2026-12-17.*
