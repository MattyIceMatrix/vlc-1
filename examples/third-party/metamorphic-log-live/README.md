# metamorphic-log, live (a second tile-log positive control)

Captured 2026-12-05 on a GitHub-hosted runner (Ubuntu 26.04, rustc 1.100.1) by
`.github/workflows/metamorphic-log-capture.yml` on branch `capture/metamorphic-log`,
run `run-20261205T214924Z`. The log was built with
**[metamorphic-log](https://github.com/moss-piglet/metamorphic-log) 0.5.0** at commit
`c4217f8` (Moss Piglet Corporation; Rust; `metamorphic-crypto` 0.11.0, resolved from
the library's own `Cargo.lock`, kept here as `mlogcap.Cargo.lock`).

**Read this first.** metamorphic-log is a verification core. Its own source says the
crate "ships no implementation and performs no I/O" for storage. So this is a log
built *with the library's public API* by this repository's harness
(`capture/scripts/mlogcap` on the capture branch). It is **not** Metamorphic's or
Mosslet's production log, it was not produced or confirmed by Moss Piglet, and one
run of six entries says nothing about their service.

| From the library | From the harness |
| --- | --- |
| the RFC 6962 tree, roots and proofs (`merkle::MerkleTree`) | reading the six entry files |
| the checkpoint and its dual-line signed note (`checkpoint::sign_checkpoint_dual`) | writing the tile bytes to local files at the paths the library names |
| the verifier keys, and note and proof verification | the entry-bundle framing (uint16 length, then the entry, per C2SP tlog-tiles) |
| tile coordinates and paths (`ingest::plan_flush`, `tile::Tile`) | the JSON output |
| the root recomputed from tiles (`ingest::recompute_root_via`) | |

## What was done

The same six audit statements as the Tessera capture (`../tessera-live/`), in the same
two rounds of three, so the two logs can be compared. The harness generated a hybrid
composite signing key in memory and never wrote it; only the two verifier keys were
kept (`log.vkey`, Ed25519; `log.hybrid.vkey`, the hybrid composite). Each checkpoint is
a C2SP signed note with **two signature lines under one key name**: a hybrid
post-quantum line and a classical Ed25519 line. `checkpoint.round1` (size 3) is kept as
a verifier holding an earlier checkpoint would keep it; `log/checkpoint` is size 6.

On the runner, metamorphic-log's own verifier then read everything back from disk
(`verify.jsonl`, 15 checks, all `ok`):

- both checkpoints verify under the Ed25519 key alone, the hybrid key alone, and both;
- the signed root is recomputed from the level-0 hash tile through the library's
  `TileReader` read path;
- an inclusion proof for every entry and a consistency proof from size 3 to size 6.

`verify-tampered.jsonl` is the same on a copy of the log with one byte of the first
`"deny"` in the entry bundle flipped: the inclusion proof of that entry (index 2)
fails with "root mismatch", and the other 14 checks, which rest on the hash tile and
the signatures, still pass.

## Checked again without the library

- `../tessera-live/verify_tlog.py` (standard library only), unchanged, verifies this
  log too: the Ed25519 line of both checkpoints, the RFC 6962 root over the entries,
  the level-0 tile against the leaf hashes, and the size-3 checkpoint as the root of
  the first three entries. It passes on `metamorphic-log-live-full.jsonl` and fails on
  `-scrubbed.jsonl`.
- `replay_proofs.py` re-verifies every proof in `verify.jsonl` with that file's RFC 9162
  functions, against the roots in the signed checkpoints.

The **hybrid line is not checked independently here.** Only metamorphic-log verified
it. VLC-1's checker reads the Ed25519 line and passes over the hybrid one, as C2SP
signed-note prescribes for a signature by a key it does not know. So nothing in this
directory is evidence about the post-quantum signature, and VLC-1 makes no
post-quantum claim on the strength of it.

## Score, and why it is not higher

```sh
for v in full scrubbed; do
  python3 conformance.py --log examples/third-party/metamorphic-log-live-$v.jsonl \
                         --adapter adapters/metamorphic-log-live.json --json
done
python3 examples/third-party/metamorphic-log-live/replay_proofs.py
```

**The full file scores structural L1 / attested L1. The scrubbed file scores L0 and
fails VLC-L1-1** ("record 2: 'index' is 3, but it is leaf 2 of the delivered tree").
That is the same result, requirement for requirement, as Trillian Tessera:

- **L1 passes for real.** The checker recomputes the RFC 6962 root over the entries,
  matches the size and root in the signed note, and verifies the Ed25519 signature.
  Flipping a byte, dropping an interior entry or truncating the tail each drop it to L0.
- **Stops at L1** on VLC-L2-2 and VLC-L2-4: no loss declaration and no declared
  overflow behaviour. A transparency log is not built to say what it failed to record.
- **Fails VLC-L3-1a, L3-6 and L4-1**: coverage and policy. The log binds any bytes it
  is given; it does not say what should have been submitted or under which rules.
- **Fails VLC-L5-1 and L5-3 to L5-6**: in this capture one job wrote the entries and
  held the key. The library implements witness cosignatures (C2SP tlog-cosignature v1)
  and a browser monitor; none was configured, because a witness run by the same job
  would have been the same party again. A deployment with real witnesses was not
  captured and is not scored.

Held checkpoints anchor it: the size-3 root
(`9332e48f3728bebcf97c0b1ab104dabf50fa19dc77d98ea6309fc5398ac5e0b5`) as `--expect-root`
and the size-6 root (`30164f622f45a2fc5792dc92a2b58244d89f038dde1f54fa9abc323a1018740a`)
as `--expect-head` both hold, and the size-3 root is refused as a head. CI checks this.

## What this adds beside Tessera

A second, independent implementation of the same public format, in a different
language (Rust rather than Go), whose signed note has two signature lines rather than
one, and the checker, the converter and the standard-library verifier all read it
with no change. The `merkle-tlog` mechanism was written from the Tessera capture; this
is the first log it has graded that it was not written from.

## Files

`log/` the tile log as written (the size-3 partial tiles from round 1 remain beside
the size-6 ones, which tlog-tiles allows) · `checkpoint.round1` · `log.vkey`,
`log.hybrid.vkey` · `entry-files/` the six statements · `build.stdout.txt` the indices
assigned and tiles written · `verify.jsonl`, `verify-tampered.jsonl` · `steps.txt` the
runner's step log, with compile lines removed and the two long hybrid signature lines
shortened (the full notes are in the checkpoint files) · `mlogcap.Cargo.lock` ·
`replay_proofs.py`. The JSON lines files were made by `../tessera-live/convert.py`,
unchanged.
