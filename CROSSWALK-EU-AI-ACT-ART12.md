# Crosswalk: EU AI Act Articles 12 and 19 (record-keeping) and VLC-1

*Added 2026-12-24. Not legal advice; the Regulation's text is the authority and this page quotes
its structure, not its words. It is for a provider of a high-risk AI system who must show that
the system's logging does what Article 12 asks, and for a deployer monitoring one under Article
26(5). VLC-1 does not make a system high-risk, compliant or certified; it grades whether a log is
whole, which is the question an auditor asks after "do you log?". Companion pages:
[CROSSWALK-ISO-IEC-24970.md](CROSSWALK-ISO-IEC-24970.md) and
[COMMENT-prEN-18229.md](COMMENT-prEN-18229.md).*

**Dates.** After the Digital Omnibus on AI, the high-risk obligations apply from 2 December 2027
for the stand-alone systems of Annex III and from 2 August 2028 for systems embedded in products
under Annex I (Article 113(c)); the record-keeping duty of Article 12 and the retention duty of
Article 19 moved with those dates and were not weakened.

## Clause by clause

| Clause | What it asks (paraphrased) | What a VLC-1 grade shows | What it does not show |
| --- | --- | --- | --- |
| **Art. 12(1)** | The system must technically allow the automatic recording of events (logs) over its lifetime | Structural L1–L2: each day is a chain with a first record, numbered records, and an END marker carrying the count, so a day's record is checkable as a whole; a day with no log gets an absent record (`absent.jsonl` on the live-anchors branch), so the *lifetime* is itself accounted for, including the silences | That the recording was switched on in production; a grade is of a log that exists |
| **Art. 12(2)(a)** | Events relevant to identifying situations that may present a risk (Art. 79(1)) or a substantial modification | L3 coverage declaration: the log states which classes of events it covers and which it does not; an adapter's `policy` block names the field that identifies the policy in force and the record class that marks a change, so a modification is a record, not an absence; refusals are records with reasons | Which events are relevant to *this* system's risks: that is the provider's risk management (Art. 9), which VLC-1 takes as given |
| **Art. 12(2)(b)** | Events relevant to post-market monitoring (Art. 72) | The same day chains, anchored (hash of each day's export, head stamped into Bitcoin), so the post-market record cannot be rewritten after the fact without the rewrite showing | What the monitoring plan should look for |
| **Art. 12(2)(c)** | Events relevant to the deployer's monitoring (Art. 26(5)) | A deployer can run the public checker over the provider's export with no access to the provider's systems; the implementer kit lets the deployer write its own reader and check it agrees | — |
| **Art. 12(3)(a)** (Annex III 1(a) systems) | The period of each use: start and end date and time | Per day: the first record's start time and the END marker's export time; per use: the agent's own call log bound to the decision by its ordinal (`seq`), reconciled in `pairs.json` | Per-use periods inside a day unless the producer records them; VLC-1 grades the binding, not the clock |
| **Art. 12(3)(b)** | The reference database against which input data was checked | Not a VLC-1 concept: a payload field the adapter can name, graded for presence and binding, not for content | Whether the named database was the right one |
| **Art. 12(3)(c)** | The input data for which the search led to a match | As (b): a payload field, hashed into the chain, so it cannot be changed later without the chain showing | — |
| **Art. 12(3)(d)** | The identity of the natural persons involved in verifying the results (Art. 14(5)) | **Not yet.** A signed daily "read by a person" statement, naming who read which day's record and when, is designed and not built | — |
| **Art. 19(1)** | Providers keep the automatically generated logs under their control, for at least six months unless other law says longer | The anchoring pattern: a day's export, its grade and its head are committed to a public branch and timestamped; the live estate's anchored days have been kept since 2026-12-14 with no deletion; the witness's copy is made by a separate service, which is what "under their control" has to be read against | **Retention of the raw exports behind the anchors is not stated anywhere**; a written retention statement is owed (below) |
| **Art. 19(1), second sentence** | Financial institutions keep logs under their sector's governance rules | Out of scope here; the same anchors serve, the retention period is theirs | — |

## What the Act asks for and VLC-1 does not touch

Risk management (Art. 9), data governance (Art. 10), technical documentation (Art. 11), transparency
to deployers (Art. 13), human oversight (Art. 14) and accuracy (Art. 15) are separate requirements.
VLC-1 bears on Articles 12 and 19 only, and on the one word in them that is hardest to prove:
that the log is *complete*. Article 12 asks that events be recorded; an auditor asks whether every
event was. The levels are the answer to the second question, and nothing in the Act requires a
particular answer to it.

## Retention statement for the live estate (the part that was missing)

Stated here so that it is stated somewhere, 2026-12-24:

- **Anchored days** (`live/<day>/` on the `live-anchors` branch: exports, grades, reconciliations,
  pairs, witness statements, stamped heads): kept indefinitely; nothing has been deleted since the
  first day, 2026-12-14. The branch is public and anyone may clone it, which is part of the design.
- **Timestamps:** OpenTimestamps proofs for each day's heads are committed beside them.
- **Second forge copy:** prepared, not yet configured (`mirror-anchors.yml`); until it is, the
  retention of the public copy rests on one forge plus whoever has cloned it.
- **The services' own exports** (the witness's per-day files): retention is not stated by the
  services and is therefore not claimed here. Six months is the floor Article 19 names; the anchors
  already exceed it, the raw exports may not.

## How to use this page

Point an auditor at the day they ask about: the export, its grade (two numbers, structural and
attested), the witness statement, the stamp, and the absent record for any day with no log. If
they ask who read it, the honest answer today is "nobody signs that yet"; that line changes when
the record in Art. 12(3)(d) above is built.
