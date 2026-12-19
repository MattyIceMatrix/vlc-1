# Live OCTA evidence (first-party)

Since 14 Dec 2026, every tool call the AI agents of the Moore & Sons office make is first sent to an OCTA
(Observe, Connect, Transform, Adapt) decision point on Cloudflare. Two Workers keep two hash-chained logs, one
chain per UTC day:

- **octa-edge**, the decision journal: one `decision` record per decision, written before the answer is given.
- **octa-witness**, the only public route to octa-edge: one `REQUEST` record per request, written before the
  answer is passed back.

Anyone can fetch either day from the witness:

    https://octa-witness.moorematthew131.workers.dev/v1/journal/<YYYY-MM-DD>.jsonl
    https://octa-witness.moorematthew131.workers.dev/v1/witness/<YYYY-MM-DD>.jsonl

and grade it with this repository's checker and the adapters in `adapters/`:

    python3 conformance.py --log journal.jsonl --adapter registry/live/adapters/octa-edge.vlc1-adapter.v1.json
    python3 conformance.py --log witness.jsonl --adapter registry/live/adapters/octa-edge-witness.vlc1-adapter.v1.json

**Anchors.** Once a day `.github/workflows/live-evidence.yml` fetches the previous day, grades both logs and
commits them with their heads to the `live-anchors` branch. A head committed there cannot be changed later
without the change showing in git history. To check that a log you fetch still contains an anchored day
unchanged, pass that head as `--expect-prefix-head HEAD@N`, where N is the number of records before END.

**What the logs hold:** the desk that asked, the tool, the file path or board status, the decision and its
reason, a SHA-256 of the arguments and the GitHub run id. Never file contents, prompts or credentials.

**Limits, stated plainly.** This is first-party evidence: Moore Labs runs the office, the Workers and this
registry. Both Workers run on one Cloudflare account, so the witness boundary is Worker isolation under one
operator. The office starts in shadow mode: the journal shows what was asked and answered, not what the office
then did. Not a certificate.

**Site front door (added 15 Dec 2026).** The public VLC-1 site's API also goes through OCTA, with its own journal and
witness at `/v1/journal/site/<day>.jsonl` and `/v1/witness/site/<day>.jsonl`. `.github/workflows/live-evidence-site.yml`
anchors both the same way, as `live/<day>/site-journal.jsonl` and `site-witness.jsonl`, graded with
`adapters/octa-edge-site.vlc1-adapter.v2.json` and `adapters/octa-witness-site.vlc1-adapter.v1.json`. Every line of
`anchors.jsonl` also carries `export_sha256`, the SHA-256 of the file as committed. So a copy of a day that someone
emails you can be checked against the anchor without reaching the witness.

**Silence, bytes level and a second pen (added 16 Dec 2026, EXT-038).** Prompted by Justin Dobson (sebbi.pro), who
graded the first live day independently. `.github/workflows/live-evidence-extras.yml` runs after both anchor jobs
and changes nothing they wrote:
- A log the witness answers 404 for, and that is not anchored, gets a line in `absent.jsonl` saying so and when. That
  is the operator's own record of a quiet day, not a signed statement from the witness; a signed empty day is to follow.
- Each anchored log gets `<log>.grade.v2.json`, the checker's `--report-v2` form. `level_shown_by_bytes` is what the
  file shows (L4 on these logs); `level_demonstrated` in `<log>.grade.json` is kept for compatibility and carries
  the attested level, which no file can show. Advisory VLC-ADV-1 names the first-record fields the v1 chain root
  leaves unbound (`day`, `producer`, `started_at`): on v1 days those are protected by `export_sha256` alone.
- `live/<day>/heads.txt` lists every head and absence for the day, and `heads.txt.ots` is its OpenTimestamps
  proof, so the day's state is fixed in Bitcoin by a party other than Moore Labs. A fresh proof is pending until the
  calendars commit (a few hours); later runs of the same workflow upgrade it in place to a self-contained Bitcoin
  attestation, and `ots verify heads.txt.ots` checks it.
- `live/<day>/witness-statement.json` (from the witness-signer release on): the witness's own
  Ed25519-signed account of the day — each served log present (head, counts) or absent — verified against
  the key the witness serves (`/v1/witness/pubkey`, pinned at `witness-pubkey.json`) before it is
  committed. Re-check any statement yourself: `tools/verify_witness_statement.py`. The live status page
  (`octa-status.html` on the site) fetches and verifies all of this in the browser.
- The browser checker at the site front page serves the four office adapters (octa-edge and octa-edge-witness,
  v1 and v2) since 16 Dec 2026, so any exported day can be pasted in and graded on the L1/L2 live subset, v2
  chain root included. The parity sweep proves the live subset against the reference checker on the OCTA
  examples before serving, as with every served adapter.

**v2 adapters (added 16 Dec 2026, EXT-038).** `octa-edge.vlc1-adapter.v2.json` and
`octa-edge-witness.vlc1-adapter.v2.json` are for days whose EPOCH_START carries `chain: "octa-chain.v2"`: the
chain root is the SHA-256 of that whole record (root kind `canonical_first_record`), so `day`, `producer` and
`started_at` are bound too. The OCTA Workers write v2 only once switched on; until then every day is v1 and
grades with the v1 adapters, exactly as before. Each adapter refuses the other version's days at L0, so a day
graded with the wrong one fails loudly rather than passing.

## The public reconcile (added 17 Dec 2026)

`tools/reconcile_day.py` is the public re-derivation of the producer's own
reconcile tools: it recomputes both chains (v1 and v2 roots) and matches every
journal decision against the witness in both directions — `claimed_not_witnessed`
(made around the witness) and `witnessed_not_claimed` (suppressed or altered).
The nightly extras run commits its output as `live/<day>/reconcile.json`
(and `site-reconcile.json`), so the daily "none made around the witness" is an
artifact anyone can re-run, not a claim. Deliberately not included: the policy
replay, which needs the producer's policy source and stays with the producer's
own tools; the artifact says so in its `scope`.

## Timestamp renewal (written down 17 Dec 2026)

The `heads.txt.ots` proofs are SHA-256 OpenTimestamps attestations into Bitcoin. The nightly
extras run upgrades every pending proof until the calendar servers deliver the Bitcoin
attestation, usually within a day; an upgraded proof is committed, never hand-edited.

A timestamp's strength is its hash function's, so the renewal rule — raised on the SCITT list,
17 Dec 2026, and adopted here — is: if SHA-256's collision resistance is credibly threatened
(a published attack materially below the generic bound), every day's `heads.txt` is
re-timestamped with a successor hash function before relying on the old proofs, and the new
proofs are committed alongside the old ones, which stay in history as what was known when.
Until that day, the nightly upgrade pass is the whole policy. A reader who needs a stricter
deadline than "credibly threatened" should apply their own and treat an un-renewed proof past
it as "cannot be determined", not as invalid.

**OCTA Egress, Interlock, Bot Gate and MCP Gate (added 19 Dec 2026).** The outbound decision point
`https://octa-egress.moorematthew131.workers.dev` serves its own journal at `/v1/egress/journal/<day>.jsonl`
and the Interlock grant journal at `/v1/interlock/journal/<day>.jsonl`. `.github/workflows/live-evidence-egress.yml`
grades both nightly with `adapters/octa-egress.vlc1-adapter.v1.json` and `adapters/octa-interlock.vlc1-adapter.v1.json`
and anchors them on `live-anchors` as `live/<day>/egress.jsonl` and `interlock.jsonl`; the OCTA Bot Gate journal (from `octa-botgate`, `/_octa/botgate/journal/<day>.jsonl`) is anchored the same way as `botgate.jsonl`. Adapters for OCTA Bot Gate
(`octa-botgate`) and OCTA MCP Gate (`octa-mcpgate`) are here too. All four are first-party with **no independent
witness yet**, so their attested level stops below L5 by design. OCTA Egress signs what it forwards (Web Bot Auth);
its public key directory is `/.well-known/http-message-signatures-directory` on the same host.

## OCTA Egress witness (added 2026-12-19)

Since 19 Dec the office's outbound requests go through octa-witness, which records each one before Egress's
answer comes back. `live-evidence-egress-witness.yml` (01:35 UTC, backup 04:35) fetches the witness's record for
the previous day, grades it with `adapters/octa-witness-egress.vlc1-adapter.v1.json`, reconciles it both ways
against the already-anchored Egress journal with `tools/reconcile_egress_day.py`, and anchors the record, its grade
and the reconcile result. `adapters/octa-egress.vlc1-adapter.v2.json` grades the same Egress journal with the
reconciliation declared; v1 is unchanged.

First live check (19 Dec, part day): witness record structural L4 / attested L5; all 8 witnessed decisions match
the journal; the 10 decisions made before the witness existed (seq 0 to 9) show as claimed_not_witnessed, as they
should. 20 Dec is the first full day routed through the witness. Bot Gate is not witnessed: its callers reach it
directly.

## OCTA Bot Gate notary (added 2026-12-20)

Bot Gate's visitors reach it directly, so no witness can stand in front of it. Since 20 Dec (about 01:10 Berlin)
Bot Gate hands every decision, before answering, to octa-witness over a private service binding, and the witness
keeps its own chained copy. `live-evidence-notary.yml` (01:50 UTC, backup 04:50) anchors that copy, grades it with
`adapters/octa-notary-botgate.vlc1-adapter.v1.json`, and reconciles it against the anchored `botgate.jsonl` with
`tools/reconcile_notary_day.py`. Limit: Bot Gate reports its own decisions, so this proves a second, independent
copy exists and matches, not that each decision was right.

First live check (19 Dec UTC, part day): copy structural L4 / attested L5; all 6 copies match their journal
records by hash and fields; decisions 0 to 3, made before the notary existed, show as notary_missing, as they
should. 20 Dec is the first full day.
