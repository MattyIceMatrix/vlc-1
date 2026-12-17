# live-anchors — the OCTA estate's evidence branch

This branch is written by machines, nightly, and meant to be read by verifiers.
It holds the public evidence trail of the live OCTA gateway and its independent
witness (see the `main` branch for the spec, the checker and the documentation,
and [the live status page](https://vlc-1.moorematthew131.workers.dev/octa-status.html),
which fetches and verifies everything here in your browser).

What each file is:

- **anchors.jsonl** — one line per exported log per day: the log's SHA-256 and
  chain head as anchored that night.
- **absent.jsonl** — days a log did not exist, recorded as a first-party claim
  rather than left as silence.
- **witness-pubkey.json** — the witness's Ed25519 public key, pinned here so a
  served key that differs is itself a finding.
- **live/\<day\>/** — the day's artifacts: exported logs, `*.grade.v2.json`
  conformance grades (with evidence tallies), `heads.txt` and its
  OpenTimestamps proof `heads.txt.ots` (Bitcoin-anchored once the calendars
  commit), the witness-signed `witness-statement.json`, and — from 17 Dec
  2026 — `reconcile.json` / `site-reconcile.json`, the nightly public
  re-derivation that what the gateway claimed and what the witness saw agree
  in both directions. A divergence is committed too, then the run goes red.

To verify any of it yourself, from `main`:

```
python3 conformance.py --log <exported day> --adapter registry/live/adapters/<adapter> --report-v2
python3 tools/verify_witness_statement.py live/<day>/witness-statement.json witness-pubkey.json
python3 tools/reconcile_day.py --kind office --journal <journal> --witness <witness> --out -
```

Nothing on this branch is ever hand-edited. The workflows that write it are
`live-evidence.yml`, `live-evidence-site.yml` and `live-evidence-extras.yml`
on `main`. The timestamp-renewal rule is written down in
`registry/live/README.md` there.
