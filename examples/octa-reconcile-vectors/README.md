# OCTA reconcile vectors — the journal-only decision

Two cross-spec vectors contributed from the AgentProto Q1 thread
("Architecture Q1: authorization freshness and checkpoint responses across
hops", 15–17 Dec 2026). They pin the evidence boundary that thread settled:

- a decision present in a producer's own hash-chained journal, with **no
  matching record in the independent witness log**, yields the finding
  **`lookup_not_verified`** — and never `none_attempted`, because absence of
  the witness record is not evidence that the check was skipped (it is
  indistinguishable from the record being unavailable);
- the **witness-backed twin** of the same decision shape verifies, so the
  limit is about missing evidence, not about such checks being unverifiable
  in principle.

The matched pair of histories is tested in
[`agorail-labs/agentproto-freshness-demo`](https://github.com/agorail-labs/agentproto-freshness-demo)
(branch `q1-lookup-not-verified`, commit `caf1661`); these vectors add the
operational case that grounds it — the shape OCTA's nightly reconcile names
`claimed_not_witnessed` in production — as fixture bytes both suites can run.

## Files

| file | what |
|---|---|
| `journal-2026-01-07.jsonl` | synthetic gateway journal day: 2 decisions, `octa-chain.v2` |
| `witness-2026-01-07.jsonl` | synthetic witness day: a REQUEST record for decision 0 **only** |
| `vectors/xq-1-journal-only-decision.json` | decision 1 → `lookup_not_verified`, never `none_attempted` |
| `vectors/xq-2-witness-backed-decision.json` | decision 0 → `lookup_verified` (positive control) |
| `verify_reconcile.py` | stdlib verifier: recomputes both chains, reconciles, checks expected findings (exit 0/1/2) |
| `build_fixture.py` | deterministic generator of the two `.jsonl` files (stdlib, no randomness) |

The vectors pin both fixture files by SHA-256; `build_fixture.py` reproduces
them byte-for-byte.

## Status

**Proposed. Not a conformance claim, and not frozen.** Synthetic, first-party
data: the fixtures are shaped like the live OCTA export
(`octa-witness.moorematthew131.workers.dev`) and reproduce a case its nightly
reconcile detects, but no production bytes are included and the day
(2026-01-07) is deliberately far from any live day. Independent recomputation
is invited — that is the point of filing them here.

## Verification method (per CONTRIBUTING, cross-spec)

No JWS signing: integrity is by hash chain, recomputed from the bytes.
`octa-chain.v2`: the first record's `hash` is SHA-256 of the record's
canonical JSON (sorted keys, `(",", ":")` separators, UTF-8) without its
`hash` member; every later record's `hash` is SHA-256 of the previous hash's
lowercase hex, UTF-8, concatenated with the record's canonical JSON without
`hash`. `verify_reconcile.py` recomputes both chains and fails loud (exit 2)
on any mismatch.

Optionally, the same files grade under the open VLC-1 checker
(`pip install vlc-check`) with the production adapters named inside each
vector's `input` — both fixtures grade structural L4 under them.

## Reconcile rule

Join journal `class:"decision"` records to witness `class:"REQUEST"` records
on `seq == decision_seq`; a match must also agree on `actor`, `verb`,
`resource`, `allowed` and `args_sha256`. Matched → `lookup_verified`.
Unmatched → `lookup_not_verified`, with `none_attempted` never inferred.
