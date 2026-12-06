# secure-log, live (the first CBOR-hashed log scored)

Captured 2026-12-06 on a GitHub-hosted runner (Ubuntu 26.04, rustc 1.100.1) by
`.github/workflows/secure-log-capture.yml` on branch `capture/secure-log`, run
`run-20261206T082310Z`. The log was written by
**[secure-log](https://github.com/tegmentum/secure-log) 0.1.1** at commit `9216a66`,
into its own SQLite store.

**Read this first.** The library wrote and verified everything in the database:
entries, sequence numbers, hashes, segments, Merkle roots, checkpoints. This
repository's harness (`capture/scripts/seclogcap` on the capture branch) supplied
seven statements and an Ed25519 signer behind the library's `CheckpointSigner`
trait, because the native crates define the signer as a trait and ship software
signers only as WASI components. This is one small run. It is not a deployment of
tegmentum's, it was not produced or confirmed by them, and it says nothing about any
system built on the library.

## What was done

The same six audit statements as the Tessera and metamorphic-log captures, in two
rounds of three. After each round the segment was closed and its checkpoint signed.
A seventh statement was then appended and left after the last segment.

The library's own verifiers ran over the result (`verify.jsonl`): `verify_chain` over
all seven entries, `verify_checkpoint_chain` over both segments, and an inclusion
proof for each of the six sealed entries. All passed.

Three controls, each on its own copy of the database, each verified by the library:

| Control | What the library said | File |
| --- | --- | --- |
| The refused `delete_file` call rewritten as allowed | `verify_chain` fails at entry 3: content does not match stored hash | `verify-tampered.jsonl` |
| That entry removed from its signed segment | `verify_chain` fails at entry 4; the checkpoint chain fails | `verify-interior-removed.jsonl` |
| The unsealed seventh entry removed | every check passes | `verify-tail-removed.jsonl` |

## Checked again without the library

`verify_seclog.py` (standard library, plus the RFC 8032 verifier written for the
Tessera example) recomputes every entry hash from its twelve fields, both Merkle
roots, both checkpoint hashes, the link between the checkpoints and both Ed25519
signatures. It agrees with the library on the log and on all three controls.

## Score

```sh
H=$(tail -1 examples/third-party/secure-log-live-sealed.jsonl | python3 -c "import json,sys;print(json.load(sys.stdin)['last_entry_hash'])")
A="--adapter adapters/secure-log-live.json --json"
python3 conformance.py --log examples/third-party/secure-log-live-sealed.jsonl $A
python3 conformance.py --log examples/third-party/secure-log-live-sealed.jsonl $A --expect-head $H
python3 conformance.py --log examples/third-party/secure-log-live-scrubbed.jsonl $A --expect-head $H
python3 conformance.py --log examples/third-party/secure-log-live-with-tail.jsonl $A
python3 examples/third-party/secure-log-live/verify_seclog.py
```

| File | Score | Why |
| --- | --- | --- |
| `-sealed` (entries 1 to 6, then the last signed checkpoint), log alone | **L0** | VLC-L1-1 and VLC-L1-2 pass. VLC-L1-3 is not established: the checkpoint names the head but is not a link in the chain |
| `-sealed`, against the signed head (`--expect-head`) | **L1** | the tail is anchored by the head the checkpoint signs |
| `-scrubbed` (entry 3 removed) | L0 | VLC-L1-1 fails: `seqno` jumps from 2 to 4 |
| `-with-tail` (all seven entries, nothing after them) | L0 | VLC-L1-3 fails: no end marker |

**Why L0 and L1 are both stated.** The checker grades what the delivered file proves
on its own. A signed checkpoint proves more than a line in a file only to a reader
who verifies the signature under a key they trust, and VLC-1's checker does not
verify this signature under the `sha256-cbor-fields` mechanism. `verify_seclog.py`
does. So the honest statement is the pair: L0 on the log alone, one requirement
short; L1 once the signed head is taken as held. In this capture the same job held
the key, so that head is independent of nothing here. In a deployment where the key
sits in a keystore the logger cannot read, it would be.

**Above L1** it stops where Tessera and metamorphic-log stop: no loss declaration
(VLC-L2-1, VLC-L2-5), no coverage or policy binding (L3, L4), and in this capture
one party held everything (VLC-L5-1).

## Three things the capture shows

Each is demonstrated in the files here. None is a claim about any deployment.

1. **The tail after the last checkpoint is covered by nothing.** With entry 7 removed,
   the library's chain check, checkpoint check and proofs all pass. Until a segment
   is closed, the newest entries can be dropped without trace.
2. **The policy slot is empty.** The signed checkpoint has a `policy_hash` field. At
   this commit the library passes 32 zero bytes for it at all three call sites, and
   `verify_seclog.py` reproduces both signatures only with zeros there.
3. **An inclusion proof is not bound to its position.** `verify.jsonl` records the
   genuine proof for entry 3 being accepted by `verify_inclusion_proof` after its
   `seqno` was rewritten to 5 and its `segment_id` to 99. The function checks the
   hash path against the root and reads neither field. The tree also has no
   leaf/node prefix, where RFC 6962, which the source comment cites, has one.

Also worth knowing: after the payload rewrite, `verify_checkpoint_chain` and the
inclusion proofs still pass, because they read the stored entry hash. Only
`verify_chain` recomputes it. A verifier has to run both.

## Files

`log.jsonl` the database's rows as exported (7 entries, 2 checkpoints) ·
`signer.pub` the Ed25519 public key · `entry-files/` the seven statements ·
`build.stdout.txt` what the library assigned · `verify*.jsonl` the library's
verification of the log and of each control · `schema.sql` the store's schema ·
`steps.txt` the runner's step log with compile lines removed ·
`seclogcap.Cargo.lock` the resolved dependencies · `verify_seclog.py`.
The database file itself and the exports of the three control copies are on the
capture branch.
