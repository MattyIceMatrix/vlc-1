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
