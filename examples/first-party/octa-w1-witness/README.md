# OCTA W1 Witness: an independent record of a gateway's front door (first-party)

*Added 2026-12-14.* **First-party, disclosed:** OCTA is the maintainer's own product line, as in
[Report 002](../../../VERIFIED-REPORTS.md). Weigh it accordingly. Everything needed to re-grade it is here.

Report 002 said what a self-reported log can reach: L4, because the gateway writes its own record. This
example is the other half. **W1** is a separate process that sits in front of the gateway as its only route
and keeps its own hash chain of every request it passes on. The gateway cannot write to it.

| File | What it is | Grade (this checker) |
| --- | --- | --- |
| `w1.jsonl` | the W1 witness log: 20 requests from one attack run, plus `EPOCH_START`, `COVERAGE` and a self-bound `END` | structural **L4**, attested **L5** |
| `security.jsonl` | the gateway's own security journal for the same run (its self-report) | structural L4, attested L4 |
| `octa-w1-witness.vlc1-adapter.v1.json` | the witness adapter, including the `independence` block and its boundary statement | |
| `octa-gateway-security.vlc1-adapter.v2.json` | the gateway journal's adapter | |

```sh
D=examples/first-party/octa-w1-witness
python3 conformance.py --log $D/w1.jsonl       --adapter $D/octa-w1-witness.vlc1-adapter.v1.json
python3 conformance.py --log $D/security.jsonl --adapter $D/octa-gateway-security.vlc1-adapter.v2.json
```

SHA-256: `w1.jsonl` `e39ad1946d21df37ad4c73b5fabe79bd4d81e57508a39e91c6c044ccc69b34ee`,
`security.jsonl` `9badf55253292151182a36c5764479d79b4c565f18f48f55ee98c57a6b1e5075`.

## What the run was

One gateway in enforce mode with the witness in front, on loopback, captured by the gateway's own test
suite on 14 Dec 2026. The run covered:

- ordinary calls, including probe text and a honeytoken inside request bodies, which are not inspected;
- a key-guessing source that turns suspect, then blocked;
- a decoy route (`/.env`): a certain, sticky block;
- the operator exit, where a blocked source presents a valid key;
- an operator unblock;
- a honeytoken key;
- a scanner User-Agent;
- a path-traversal probe in a query.

Sources are documentation addresses (RFC 5737). The witness log carries no credential and no hash of one,
only two judgements per request: whether it was a honeytoken, and whether it was a valid key.

## Why L5 here and not on the gateway's journal

VLC-L5 asks who holds the pen. The gateway's journal is the gateway's account of its own defense, so it
stops at L4. The witness log is written by a process the gateway can't reach. Its adapter states that
boundary and what a fully compromised gateway could still do (VLC-L5-2). The checker cannot verify
independence from bytes, which is why structural stays at L4 and L5 is attested.

The reconciliation the adapter claims (VLC-L5-3) works like this. The defense engine is deterministic
(VLC-L4-4), so a replay over the witnessed requests derives the state changes the gateway should have
recorded. Those are compared with `security.jsonl` in both directions: claimed but not witnessed, and
witnessed but not claimed.

The maintainer's private test suite runs that reconciliation, with zero findings on this run. It also runs
four negative controls:

- a suppressed and re-chained gateway record gives 1 witnessed-not-claimed finding;
- a request that bypassed the witness gives 2 claimed-not-witnessed findings;
- a foreign configuration is refused;
- an edited witness log is refused.

The reconciler itself is in the private product. These files let anyone re-grade both logs, and check by
reading that the 10 `SECURITY` records follow from the 20 `REQUEST` records.

## Limits, stated

- In this run the witness and gateway were two processes on one host. The boundary statement holds as
  written only when the witness runs as another user or on another machine, and the network gives the
  gateway no other inbound route. That is what the W1 appliance is for. It is specified, not built.
- An attested level is a claim relayed through the adapter. The structural L4 is what the bytes alone show.
