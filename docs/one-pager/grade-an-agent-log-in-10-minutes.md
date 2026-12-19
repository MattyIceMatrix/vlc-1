# Grade an AI agent’s log in 10 minutes

Dec 19, 2026 · Matthew Moore

**VLC-1 checks, without trusting whoever produced it, whether an AI agent’s log is complete and untampered, and grades it from Level 0 to Level 5.** The specification is open (CC0), the checker is free, and nothing leaves your machine.

## Run it yourself

```bash
git clone https://github.com/MattyIceMatrix/vlc-1 && cd vlc-1
pip install vlc-check
vlc-check --log your-export.jsonl --adapter adapters/generic-appjsonl.json
```

The clone brings the adapters: small data files that map your log’s field names onto the specification. If none fits your format, send us the field names only (timestamp, sequence, any hash or dropped-record counter) and we write the adapter.

## What it finds

Results from the repository’s reference checker on its bundled example logs, run on 19 December 2026:

| Log | Level | What it means |
| --- | --- | --- |
| Plain log, 32 records | **L0** | Nothing ties the records together. A forged copy would grade the same |
| Hash-chained log, 32 records | **L1** | Each record is bound to the one before it |
| Same chained log, one field changed in one record | **L0** | The checker fails the chain and names the broken record |

## A real signed report

Report 002 in the public registry grades the export of OCTA, our own AI-governance gateway (first-party, disclosed):

- **Grade:** structural L4 / attested L4, 6 records
- **Export SHA-256:** `c81c5f11…f6c7a80f`
- **Signature:** Ed25519, key `1850088997f1bb4c`, issued 28 November 2026
- **Check it offline:** `python3 tools/verify_report.py verified-report.json` prints `VALID`
- **Honest limit:** 0 of 16 attested requirements carry a reproducible evidence artefact, and L5 is blocked because the same party produced and graded the log

The report, the export and the adapter are on the [`capture/octa-signed-report`](https://github.com/MattyIceMatrix/vlc-1/tree/capture/octa-signed-report/capture/runs/octa-report-001) branch, so you can reproduce the grade yourself.

## Why it matters to you

- **Auditors (AIUC-1, ISO/IEC 42001):** a reproducible check of the logging evidence. You re-run it rather than trust the vendor’s log.
- **Insurers:** after an incident, a complete record is what lets a claim be reconstructed. The grade is a signal before you underwrite.
- **Public sector and testers (AI Act Art. 12 and 14):** evidence that a system’s records support record-keeping and human oversight.

## Free offer

Send a scrubbed or synthetic export from one system. You get back your level, every requirement that passed or failed with the reason, the list of what’s needed to reach the next level, and the adapter, so you can regrade on your own.

**Contact:** Matthew Moore · matt@moore-labs.com · github.com/MattyIceMatrix/vlc-1
