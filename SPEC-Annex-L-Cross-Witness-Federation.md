# Annex L (draft, informative) — Cross-witness federation

*Status: design draft, 2026-12-17. Nothing in this annex is normative yet, and no
requirement or grade changes because of it. It is published at proposal stage, in
the open, because that is how the rest of this specification was built.*

## The limit this closes

Everything a single estate publishes — grades, witness statements, reconciliations,
timestamps — rests at its top level on one fact a reader cannot check from the
bytes: that the witness is actually independent of the operator. §4.1 states the
consequence for the ordinal walk: *a forger who also renumbers the survivors leaves
a clean sequence, and only a head held independently of the log from after the
removal catches that.* OpenTimestamps supplies independence in **time** (yesterday's
head cannot be rewritten today). Nothing yet supplies independence in **who holds
the head**: in a single-operator estate, every pen except Bitcoin's belongs to the
same hand.

Federation supplies the missing holder. Two estates, run by strangers, each hold
the other's heads — signed, nightly, inside their own anchored evidence.

## The design, in one paragraph

Estate A already publishes, nightly, a `heads.txt` and a signed witness statement
on a public evidence branch. Under federation, A's nightly run additionally fetches
peer B's `heads.txt` and witness statement for the closed day, verifies B's witness
signature against a key **pinned in A's own repository**, and commits into A's own
evidence branch a signed cross-witness statement: *"On day D I observed peer B's
heads to be exactly these bytes."* A's own `heads.txt` for that night includes the
digest of what it observed, so the observation rides inside A's OpenTimestamps
proof. B does the same for A. From that night on, a rewrite of B's day D must get
past A's committed, anchored receipt of it — and symmetrically.

## What a reader can then check

- **Holder independence.** A head of B's day D exists, signed and anchored, in a
  repository B cannot write to. The §4.1 limit — "only a head held independently
  of the log catches that" — is met by construction, not by trust.
- **Rewrite evidence.** If B's branch later serves different bytes for day D, any
  reader holding both branches can prove the rewrite without either operator's
  cooperation.
- **Collusion cost.** A same-day rewrite now requires every federated peer to lie
  in the same direction on the same night, each inside their own Bitcoin-anchored
  history. Each added peer multiplies the cost.

## What federation does not establish — stated first, as always

- It does not make either operator honest, and it does not witness either estate's
  **traffic** — only its published heads. A peer attests *"these are the bytes B
  committed to"*, never *"B's log is complete."* Levels are unchanged.
- A peer that goes silent proves nothing either way; silence is recorded as its own
  dated statement, exactly as `absent.jsonl` records a log that did not exist.
- Two estates secretly run by one hand gain nothing but theater. Federation's value
  grows with the real-world independence of the peers, which this annex cannot
  verify and therefore does not claim.

## Protocol sketch (v0, subject to change)

- **Peer manifest** — `registry/live/peers.json` in each estate: for every peer,
  a name, the evidence-branch URL, the pinned witness public key, and the date
  federation began. Changing a pinned key is a version bump with both old and new
  recorded, never an edit.
- **Cross-witness statement** — one JSON object per peer per day, committed at
  `live/<day>/cross/<peer>.json`: `{"kind": "cross-witness.v1", "peer": …,
  "day": …, "observed_at": …, "peer_heads_sha256": …, "peer_heads": {…},
  "peer_witness_sig_ok": true, "sig": …}` — signed with the observing estate's
  witness key, over the canonical form, like every other statement in the estate.
- **Anchoring** — the observing estate's `heads.txt` gains one line per peer:
  `cross <peer> <peer_heads_sha256>`, so the observation is inside the OTS proof.
- **Failure is a finding** — a peer's served key differing from the pinned key, or
  a day's heads differing from a previously committed observation, is committed as
  a finding and the run goes red, exactly like a reconciliation divergence.
- **Verification** — a public stdlib tool, `tools/verify_cross_witness.py` (shipped with this draft, with its own planted-mutant cases in `examples/cross-witness/`),
  checks any cross-witness statement against the peer's branch and both pinned keys.

## Becoming a peer

Any estate that publishes nightly heads with a pinned signing key and is prepared
to hold ours can federate. Open an issue titled `Federation peer` with your
evidence-branch URL and pinned key. The first federation pact will be worked out
in the open, in this repository, and this annex revised to match what actually
ships — including everything the first attempt gets wrong.
