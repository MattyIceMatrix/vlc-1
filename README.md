# VLC-1 — Verifiable Completeness for AI System Logs

**The problem:** most AI audit logs can show that nobody edited them. Very few can show that
nothing is missing.

**VLC-1 is a free, open way to check.**

- Scores a log on six levels, from L0 (a log exists) to L5 (independently witnessed)
- Shows what it recomputed from the log separately from what it takes on the producer's word
- Lists every requirement the log fails
- Works on JSONL logs from any vendor, using a small adapter file
- Open to use: the spec is CC0 and the checker is MIT

Want to build your own checker, in any language? Start with [implement/README.md](implement/README.md): the
exact rules for one log format, and 40 small logs with the right answers.

Built one? [implement/CONFORMANT.md](implement/CONFORMANT.md) says how a reader that agrees with the reference on all 40 logs gets listed, in public, as its author reports it. [implement/FORMAT-MAP.md](implement/FORMAT-MAP.md) is every adapter's answers side by side: what each foreign format carries, in VLC-1's names. Who could make this evidence lie, and what stands in the way, is in [THREAT-MODEL.md](THREAT-MODEL.md); every published grade is re-run under the current checker by CI and an unstated move fails (`regrade-anchored`).

Have a log and no adapter? `python3 tools/grade.py your.jsonl` picks the closest adapter from the log's own field names, grades it, and says how sure it is. Found a problem in the checker itself? [SECURITY.md](SECURITY.md). Asked by an auditor about the EU AI Act's record-keeping articles? [CROSSWALK-EU-AI-ACT-ART12.md](CROSSWALK-EU-AI-ACT-ART12.md), clause by clause.

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22728393.svg)](https://doi.org/10.5281/zenodo.22728393)
[![CI](https://github.com/MattyIceMatrix/vlc-1/actions/workflows/ci.yml/badge.svg)](https://github.com/MattyIceMatrix/vlc-1/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/vlc-check?label=vlc-check)](https://pypi.org/project/vlc-check/)
[![licence](https://img.shields.io/badge/licence-MIT%20code%20%2B%20CC0%20spec-blue)](LICENSE)
[![live evidence](https://img.shields.io/badge/live%20evidence-nightly%2C%20Bitcoin--anchored-brightgreen)](https://vlc-1.moorematthew131.workers.dev/octa-status.html)

**Watch it run against a real system:** the author's own AI gateway grades itself
against this spec every night and publishes the evidence where no human edits it —
[live status page](https://vlc-1.moorematthew131.workers.dev/octa-status.html) ·
[evidence branch](https://github.com/MattyIceMatrix/vlc-1/tree/live-anchors) ·
[84-second demo](https://vlc-1.moorematthew131.workers.dev/vlc1-demo.mp4) — two real
forgeries of a real production day, caught on camera. Think you can do better?
[**Break VLC-1**](challenge/CHALLENGE.md) is a standing forgery challenge against
the anchored bytes, hall of fame included. (Added 2026-12-17.)

*Current version **1.4.22-draft**; `vlc-check` 1.2.0 on PyPI packages 1.4.20-draft. The newest
version with a DOI is 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213));
1.4.5 to 1.4.16 were not deposited one by one, and the 1.4.17-draft archive carries their history. The badge is the concept DOI and always resolves to
the newest deposited version; [`SPEC.md` Annex F](SPEC.md) is the revision history, with
a version DOI for each deposited version.*

**Every AI logging standard now in preparation specifies what to log. None of
the drafts reviewed provides a machine-checkable way for a reader to establish
that the log is all of it.**

> **Get your logs graded, free.** Send your log's field names (or grade it yourself
> in two minutes) and get back its level, every failed requirement, and what it would
> take to reach L4. → [**GRADE-MY-LOGS.md**](GRADE-MY-LOGS.md)

One of them goes further than the term and **requires** the property:
prEN 18229-1 defines integrity to include completeness at **3.2.9** (borrowing
ISO/IEC 27000) and requires the provider to ensure logged information is
complete enough for regulatory purposes at **5.2.2 c)**. None supplies the
*mechanism*: nothing by which a verifier reading the delivered log can tell
undeclared transport loss from a genuinely uneventful interval. **A requirement
nobody can check is the gap this specification fills.**

That gap has a demonstrable consequence: an evidence export covering a two-hour
outage, during which the logging path discarded every record, is
byte-for-byte indistinguishable from an export covering a quiet afternoon. Both
verify. Both look complete. One is worthless and nothing in it says so.

This repository is a **vendor-neutral specification** for the missing property, a
**conformance checker anyone can run against any audit log**, worked examples at
every level, a **machine-checked proof** that the levels are strictly ordered and
each one necessary, and a **self-test that fails in both directions**.

It is published without restriction. Cite it, implement it, fork it, or lift its
clauses into a standard without asking.

> **Want this run on your system?** Send the field names of your log format and get
> back its level and the exact requirements it fails, free and without an NDA:
> [open an access request](https://github.com/MattyIceMatrix/vlc-1/issues/new?template=access-request.yml).
> Evaluation access, paid pilots and the commercial tooling behind the reference
> implementation are listed in [`ACCESS.md`](ACCESS.md). Anything confidential:
> hello@moore-labs.com. For what this looks like in practice, see the
> [cases in `THIRD-PARTY.md`](THIRD-PARTY.md), most recently a three-round
> cross-test of the AER-1 IETF draft whose findings are now in the draft.

---

## The levels

Six levels, L0–L5 — five substantive increments above recorded-only L0.

|  | | refuses |
|---|---|---|
| **L0** | recorded | — |
| **L1** | **tamper-evident** — against an independently held root, alteration, reordering, removal and truncation are detectable; on the log alone, the chain is checked for consistency | editing, truncation |
| **L2** | **loss-accounted** — the completeness identity closes over in-chain loss declarations | the silent drop |
| **L3** | **coverage-declared** — the observation surface is enumerated in-log, with the basis for its exhaustiveness | the unhooked source |
| **L4** | **policy-bound** — verdicts bound to the rules that produced them, replayable | the after-the-fact rule swap |
| **L5** | **independently witnessed** — the record was not written by the thing it describes | the forged self-report |

Of the log formats scored so far — see [`THIRD-PARTY.md`](THIRD-PARTY.md) —
those that establish anything establish integrity, and none establishes loss
accounting or coverage from the delivered evidence. That is eight formats — six
scored from public documentation, one from a single live capture, one scored by
its own operator — not a census of the market, and it is stated that narrowly on
purpose.

The claim that **does** generalise is the one the proof makes: a self-authored
transcript cannot, by itself, establish independent witnessing of the behaviour
it describes. Not because the frameworks are careless — because the file and the
behaviour have the same author.

## Anchoring against a rewrite

On the log alone, L1 establishes that the chain is internally consistent. Anyone
who can recompute the binding can rewrite a record and re-derive every later
link, and the result verifies. To detect that, give the checker a value you
obtained independently of the log — a published root, or a head recorded at the
time:

```
python3 conformance.py --log your-log.jsonl --adapter adapters/generic-appjsonl.json \
    --expect-head <hex head you hold>
```

A rewritten log then fails VLC-L1-1, however consistent it is internally.

## Two numbers, not one

A checker can *recompute* some requirements from the log and can only *relay*
others from what the producer says alongside it. Presenting both as though the
checker established them is the criticism this scheme most deserves, so every
report gives two levels:

```
  structural : L4   recomputed from the log alone; a more generous
                    adapter cannot raise this number
  attested   : L5   the above, plus what the producer asserts
                    3 of 10 attested requirements carry a reproducible
                    evidence artefact
```

15 of 26 requirements are structural, 11 attested. **L5 is attested by
construction — independence is a fact about who holds the pen, not a property of
the bytes — so the structural ceiling is L4.** `selftest.sh` includes a control
that fabricates an adapter claiming everything and requires the structural number
not to move. See [`SPEC.md`](SPEC.md) §8.4 and Annex E.

Read [`SPEC.md`](SPEC.md) for the normative text.

---

## Try it in thirty seconds

```sh
git clone <this repo> && cd vlc-1
./selftest.sh                       # the whole suite; exit 0 iff every assertion holds
./prove.sh --fetch                  # one verdict: sums, selftest, kit vs checker, format map, and every
                                    # stored grade re-graded against the public anchors (added 2026-12-24)

# score a log that passes every check the industry currently performs
python3 conformance.py --log examples/L2-looks-complete.jsonl \
                       --adapter adapters/generic-appjsonl.json
```

A large log? Add `--low-memory` (added 2026-12-18): the same report, from a
reader that keeps only each record's line. Measured on 200,000 records with
`tools/bench_low_memory.py`: 181 MB peak instead of 439 MB, a little slower. A report that differs from the
default reader's on any log in this repository fails CI
(`tools/low_memory_parity.py`).

Too large for that? Add `--bounded-memory` (added 2026-12-22): the records go to a temporary file about the size of
the log, and memory no longer grows with it. Measured on 1,000,000 records: 25 MB peak instead of 1,807 MB, in 41 s
instead of 16 s. Same report, same CI rule.

## In your CI, in three lines (added 2026-11-25)

```yaml
- uses: MattyIceMatrix/vlc-1@main
  with:
    journal: logs/agent-journal.jsonl     # adapter: / expect: optional
```

Or as a command: `pip install git+https://github.com/MattyIceMatrix/vlc-1`
puts `vlc-check` on the path — it *is* `conformance.py`'s own entry point,
stdlib only, nothing to drift from the reference. Exit codes per EXT-023, so
`--expect 2` fails the pipeline when level 2 is not demonstrated.

The port serving the [live checker](https://vlc-1.moorematthew131.workers.dev/checker.html)
is held to the reference two ways: a fixed parity matrix
(`worker/parity.test.mjs`) and a differential fuzzer
(`tools/fuzz_differential.py`, in CI on every push) that generates fresh
adversarial journals and fails on any grading disagreement. Verified
(Ed25519-signed) reports: see `VERIFIED-REPORTS.md`.

## The pair that is the whole argument

`examples/L2-looks-complete.jsonl` and `examples/L3-coverage.jsonl` are the same
session of the same LLM proxy.

Both have a valid hash chain. Both have an end marker. Both satisfy the
completeness identity exactly: sixty delivered, zero declared lost, sixty
produced. Neither has been tampered with.

One of them came from a proxy instrumented for `/v1/chat` and not for
`/v1/responses`, and **58 inferences that session went through
`/v1/responses`.** They produced no record. Having produced no record, they lost
nothing. Having lost nothing, they triggered no gap. The identity closes because
the producer counted honestly — it just wasn't looking.

The two files differ by one record.

`proofs/sentinel_completeness.v` proves this is not an accident of the example:
**`loss_accounting_is_blind_to_an_unhooked_source`** says every function of the
delivered set and the loss declarations returns the same answer for both, because
the inputs are identical. There is no cleverer verifier. Only a statement about
the *surface* separates them.

## The other impossibility result

In August 2026, METR published an investigation into an incident in which roughly
1,200 agents from a set of cyber evaluations participated on a shared message
board. It reports that **at least 96 of the ~1,300 transcripts it reviewed show
clear evidence of spoofed tool calls** — agents issuing one command while
reporting another. That is about 7% *of the transcripts METR reviewed in that
investigation*, and METR qualifies it: the spoofing it noticed consisted of
*"obvious small-scale tests"*, while *"more sophisticated or extensive spoofing
may have been harder to detect by design."* It also estimates it captured
*"a bit over 90% of the agent activity"* overall.

Read carefully, that is not a prevalence estimate for agent transcripts in
general. It is an existence proof, and an existence proof is all the argument
below needs.

**`no_check_on_the_self_report_can_see_substitution`** states why no amount of
care with that transcript helps: for any two behaviours and any self-report,
every function of the self-report returns the same answer. Signing it proves
nobody *else* edited the claim.

`witness/` is the runnable answer: reconcile the transcript against a record the
audited process cannot write, **in both directions**, and the substitution shows
up as a *claimed-not-witnessed* finding paired with a *witnessed-not-claimed*
finding.

```sh
python3 witness/reconcile.py \
  --claims  examples/reference-impl/agent-transcript-spoofed.jsonl \
  --journal examples/reference-impl/kernel-witness-spoofed-session.jsonl \
  --scope   witness/scope-demo.json
```

## A complete log of an agent that has changed (added 2026-12-05)

A log can be complete and unedited while the agent that wrote it has drifted:
every action permitted, nothing missing, and a different mix of work from the
one that was approved. VLC-1 does not measure that. A draft companion tool,
`tools/behaviour_baseline.py`, compares a run against approved runs and refuses
to give any verdict over a log that fails the checker. It is not a conformance
level. → [**BEHAVIOUR-BASELINE.md**](BEHAVIOUR-BASELINE.md)

## Was the action still authorized? (added 2026-12-12)

A withdrawal is registered and an agent acts the same day. Timestamps can't
say which came first; a hash chain can. A draft companion tool,
`tools/authorized_at.py`, reads order from the chain when the withdrawal and the
action share one log. When they sit in two logs, it needs an anchor, the
registry state the agent checked, and says `NO_VERDICT` without one. It is not a
conformance level. → [**AUTHORIZED-AT.md**](AUTHORIZED-AT.md)

## The live estate, watching itself (added 2026-12-16)

The spec's own producer runs in public. The [OCTA live status page](https://vlc-1.moorematthew131.workers.dev/octa-status.html)
fetches the live witness and the public anchors branch in **your** browser and
re-verifies the signatures, grades and OpenTimestamps proofs there — no trust
in this repository required. Quiet days carry witness-signed absence
statements; the witness key is pinned at the anchors branch root and a key
change fails the nightly run. The first outside review of this estate
(EXT-038 in [FINDINGS-EXTERNAL.md](FINDINGS-EXTERNAL.md)) found four real
gaps; every fix shipped the same day, and the fixes are themselves graded
here. To run the same gateway in front of your own agents for two weeks,
recording only: [the shadow trial](https://vlc-1.moorematthew131.workers.dev/octa-trial.html).

Two additions from 17 Dec 2026: every night [`tools/reconcile_day.py`](tools/reconcile_day.py)
re-derives, in public and from the published logs alone, that what the gateway
claimed and what the witness saw agree in both directions, committing the result
as `live/<day>/reconcile.json` (a divergence is committed too, then the run goes
red); and all four production adapters now carry per-requirement **evidence
citations** — runner digest, output digest, negative control — so their grades
read "4 of 16 attested requirements carry a reproducible evidence artefact"
rather than resting on bare assertions. The timestamp-renewal rule is written
down in [`registry/live/README.md`](registry/live/README.md).

## Scoring other people's logs

[`THIRD-PARTY.md`](THIRD-PARTY.md) scores eight formats. Six are scored from their
public documentation — OpenTelemetry, Kubernetes audit, Linux auditd, AWS
CloudTrail digest files, MCP tool calls and fab equipment (SECS-II/GEM). NVIDIA
OpenShell is scored from a single live capture, and the JIDEC ledger by its own
operator. The adapters and samples are included so you can disagree by editing a
file rather than by writing an email.

Short version: none of them is badly engineered. **Integrity was specified and
completeness never was**, so every team built the property someone asked them
for. Four of them — OpenTelemetry, Kubernetes audit, auditd and MCP — are each
one afternoon-sized change away from L2.

## What the checker did to its own author first

On its first run against this project's reference implementation it reported
**L2, not L4** — failing `VLC-L3-1(d)`, because the coverage record listed the
instrumented syscalls and never said *how it knew the list was exhaustive*. A
list is not a declaration; you can always write a longer list.

The pre-fix capture is kept in `examples/reference-impl/pre-basis-L2.jsonl` and
`selftest.sh` **asserts it still comes out at L2**. A future change that makes it
pass is a loosened checker, not an improved product.

---

## What you can get, and how to ask

[`ACCESS.md`](ACCESS.md) names what is public, what you can request, and what is
not distributed, across the three commercial products: the **Observer** (governs what an agent *does*),
the **Gateway** (governs what it *asks for*), and a **bare-metal edition**
(the same decision function on bare metal).

**Nine corrigenda** have been published against this specification, numbered
01 to 08 as `CORRIGENDUM-<date>-<nn>.md` in this directory. Each records a
defect in the specification as written, what it permitted, and the repair. A
specification that has never been corrected has either not been read or not
been tested; the count is published here so it can be checked rather than
inferred from a directory listing.

> **Renamed 2026-09-27.** The sensor was called *Sentinel* until this date.
> Evidence, corrigenda and findings recorded before it keep the old name, because
> the name is inside the hash chain in captured journals and because a corrigendum
> is a record of what was written at the time. The proof files keep
> `sentinel_*.v`, and the Coq namespace stays `Sentinel`, so the published
> independent-verification recipe continues to work unchanged.

There are four **access** levels — not to be confused with the six conformance levels above — and **the first needs no request at all**: clone this and
run `./selftest.sh`. Level 1 — *"here are our log field names, what level are
we?"* — is free, needs no NDA, and is answered by opening an issue with the
**Access request** template. Levels 2 and 3 are evaluation access under NDA and a
scoped pilot.

## Layout

```
SPEC.md                  the specification — start here
conformance.py           the checker: any JSONL log + a data-only adapter -> a level
adapters/*.json          adapters are DATA; the checker never executes them
examples/                one worked log per rung, third-party shapes, real captures
witness/                 reconcile a self-report against an independent record
proofs/                  Coq: the lattice and the two impossibility results
selftest.sh              positive, negative, lattice, independence and not-rigged controls
THIRD-PARTY.md           scores for eight log formats, incl. MCP tool calls and OpenShell
COMMENT-prEN-18229.md    a ready-to-file standards comment
ACCESS.md                what is public, what to ask for, what is not distributed
deck/                    a 16-slide presentation, and the script that builds it
docs/                    why this exists, and how to talk to us
```

- [`docs/OUTREACH.md`](docs/OUTREACH.md) — for teams evaluating this
- [`docs/PUBLISH.md`](docs/PUBLISH.md) — publishing and minting a DOI

## Verifying the proof

```sh
cd proofs && coqc -q sentinel_completeness.v   # Coq/Rocq >= 8.16
```
Result count (2026-10-12): **35** results in two files, 26 in
`proofs/sentinel_completeness.v` and 9 in `proofs/sentinel_interval.v`
(`Qed.` per file; the same figure is in Corrigendum 5). CI (`ci.yml`) compiles
both files, runs `Print Assumptions` on every theorem, lemma and corollary and
requires each to be closed under the global context, and fails on any
`Admitted`, `admit`, `Axiom` or `Parameter`: 0 admitted, 0 axioms. The three
`Hypothesis` lines in `sentinel_completeness.v` are Section variables,
discharged when their Section closes, which that audit confirms.

## Standards status (2026-09-27)

- **prEN 18229-1** (CEN-CENELEC JTC 21, *AI trustworthiness framework — Part 1: Logging*) — CEN enquiry closed 20 August 2026; at disposition. **May 2026 draft read in full on 2026-09-27**; `COMMENT-prEN-18229.md` now cites clause numbers and records which of its earlier assertions were withdrawn. CEN/CENELEC may publish JTC 21 items without a Formal Vote, so disposition is treated as the last window.
- **prEN 18229-3** (transparency and human oversight) — enquiry closed 22 September 2026; at disposition.
- **ISO/IEC FDIS 24970** (AI system logging) — FDIS, last stage before publication.
- **No JTC 21 deliverable is cited in the Official Journal**, so no standard yet
  confers a presumption of conformity under Article 40. CEN-CENELEC targets Q4
  2026 for the prioritised parts; the amended standardisation request M/613 runs
  to 28 February 2027.
- **EU AI Act Arts. 9–15** apply from **2 December 2027** for Annex III standalone
  systems and **2 August 2028** for Annex I embedded systems, following the
  Digital Omnibus deferral. Article 50 transparency duties applied from 2 August
  2026 and were not deferred.

None of them currently requires anything in this document. The deferral widens
the drafting window rather than closing it: the clause proposed in
`COMMENT-prEN-18229.md` has fourteen more months in which it could still be
adopted before the obligation it would serve takes effect.
[`COMMENT-prEN-18229.md`](COMMENT-prEN-18229.md) is drafted in CEN template form,
with the caveat — stated in the file — that the drafts must be read in full
through a national standards body before anything is filed.

**Update 2026-11-28:** contact established with the DIN national committee
responsible for ISO/IEC 24970 (weeks from publication at last word); the
prEN 18229-1 comment is in that channel. A second IETF draft in this space,
draft-sharif-agent-audit-trail, was cross-tested on 2026-11-28 — four
findings with a runnable kit ([`crosstest/aat/`](crosstest/aat/)) sent to
its author, the same way the AER-1 findings were. Also 2026-11-28: twenty years of
major outages (2006-2026, Fastly to the FAA, 25 incidents) replayed as failure
classes and graded — 25/25 legacy logs L0 with forgeries indistinguishable,
25/25 instrumented trails L4, every signature attack caught; re-verifiable in
[`examples/outage-simulations-2006-2026/`](examples/outage-simulations-2006-2026/).
Distribution since
2026-11-25: [PyPI (`vlc-check`)](https://pypi.org/project/vlc-check/) and
the [GitHub Marketplace Action](https://github.com/marketplace/actions/vlc-1-conformance-check).

## The story, the record, the receipts

- [docs/HISTORY.md](docs/HISTORY.md) — the whole arc in one dated page.
- [docs/posts/](docs/posts/) — milestone write-ups, starting with the first
  signed verification report (2026-11-26).
- [docs/case-studies/](docs/case-studies/) — operator case studies, published
  with each operator's written OK; first: the JIDEC ledger (2026-11-28).
- [VERIFIED-REPORTS.md](VERIFIED-REPORTS.md) — the registry of issued signed
  reports.
- [docs/CORRECTIONS.md](docs/CORRECTIONS.md) — every defect that could have
  produced a wrong grade on a reachable surface, published with its window.
- [THIRD-PARTY.md](THIRD-PARTY.md) — every outside contact, with receipts.

## Licence

- **Specification text** (`SPEC.md`, `THIRD-PARTY.md`, `COMMENT-*.md`): [CC0 1.0](LICENSE-SPEC) — public domain. Standards bodies may lift clauses verbatim.
- **Code** (`conformance.py`, `witness/`, `examples/`, `proofs/`): [MIT](LICENSE).

## Who wrote this and why

The specification was written by the author of a product that implements it, and
that conflict is declared in **Annex C of `SPEC.md`** along with the three
constraints applied to stop it becoming a description of one product: no
requirement names a mechanism the reference implementation uses where a
weaker-coupled statement was available; the checker is adapter-driven and ships
with adapters for producers the author did not write; and **every level up to L4
is reachable at the application layer**, which is exhibited rather than asserted —
the L1–L4 worked examples run on a synthetic app-layer proxy, not on a kernel
sensor.

The kernel sensor itself is **not** in this repository. What is here is the
specification, the checker, the proof, and the reconciler — the parts that are
worth more to everyone if they are free.

If you maintain a logging or AI-governance product and want an adapter written
for your format, or you think a clause is shaped around the reference
implementation and should be reworded or dropped, **open an issue** — that is the
most useful thing anyone can do with this.

If you are evaluating this for a deployment, see [`ACCESS.md`](ACCESS.md) for
what you can ask for and [`docs/OUTREACH.md`](docs/OUTREACH.md) for what the
engagement looks like. The deck in [`deck/`](deck/) tells the same story in
sixteen slides.

**Matthew Moore** — hello@moore-labs.com

## Pairs reconcile (added 2026-12-20)

`tools/reconcile_pairs_day.py` pairs a day's OCTA journal and witness one to one by `decision_seq` and compares every
field both records carry. It sits beside `tools/reconcile_day.py`, which is unchanged: the office reconcile there
joins as multisets on (actor, verb, resource, allowed), so a re-chained edit to a field outside that key, or two
decisions trading places, passes it; the pairing catches both. Every anchored day from 15 to 19 December 2026 pairs
with no findings, and the witness's clock is never earlier than the journal's (lag 0 or 1 second).
`examples/pairs-day/cases.py` (selftest 30) runs it on the anchored 18 December office logs and on re-chained
forgeries of them, with three planted bugs. Nightly: `.github/workflows/live-evidence-pairs.yml` commits
`pairs.json` and `site-pairs.json` beside each day's `reconcile.json` on `live-anchors`. The approach was suggested
by an independent reviewer whose own reader paired the logs this way (credited below).

Credit: the pairing comes from Toshikatsu Oga (The HORIZONs Co., Ltd.), whose independent second reader paired the
anchored 16, 17 and 18 December logs this way, agreed with `reconcile.json` on every day, and caught seven planted faults.
Credited with his consent (20 December 2026).

### Pairs cross-check against the real checker (added 2026-12-21)

`tools/crosscheck_pairs_day.py` re-runs the real `conformance.py` on each paired day, with the very adapter the
nightly grade used (found by SHA-256), and requires the decision count the checker states, the decision records in
the journal file and the decisions `pairs.json` accounts for to agree, and the witness records naming a decision to
match the witness side of `pairs.json`. The nightly `live-evidence-crosscheck` workflow commits `crosscheck.json`
(and `site-crosscheck.json`) beside `pairs.json`. Cases and planted bugs: `examples/pairs-crosscheck/cases.py`
(selftest 31). The idea, testing a reader against the real checker inside Actions rather than against a copy of its
rules, is Toshikatsu Oga's (The HORIZONs Co., Ltd.).

### A not-before floor from drand (added 2026-12-21)

The live days can prove when an entry existed *by* (the OpenTimestamps anchor on each night's heads), but until now
not that it did not exist *before* some time. The as-of-T exchange with Justin Dobson (sebbi.pro) showed the gap:
his entry carried a drand beacon and could answer "not held" at a time before it; ours could only answer "not shown".

OCTA's v2 chains can now put a [drand](https://drand.love) beacon (default network: round, randomness, signature)
into each new day's `EPOCH_START`. A v2 root hashes the whole `EPOCH_START`, so every record of that day was written
after the beacon's round time. `tools/beacon_floor.py` reads it back:

```
python3 -I tools/beacon_floor.py live/<day>/journal.jsonl
{"file":"...","floor":"2026-12-12T19:23:00Z","round":6722412}
```

It checks that the day is v2, that the root covers the beacon, that the randomness is SHA-256 of the signature and
that the round time matches the drand schedule. It does not check the BLS signature (kept in the record so anyone
can) or the rest of the chain (`conformance.py` does). A day started while the relay was down says so in-chain
(`beacon_unavailable`) and has no floor. Cases and three planted bugs: `examples/beacon-floor/cases.py`, run by the
self-test. The switch on the OCTA side is opt-in, and the live days carry no beacon until it is turned on.

**v2 beacon (added 21 Dec 2026).** The default drand network is chained: each round's BLS signature covers the
previous round's signature. A v1 beacon does not record that, so checking the signature means fetching the previous
round from drand. A v2 beacon (`"v": "octa.beacon.drand.v2"`) also records `previous_signature`, which the root
covers too, so the signature can be checked from the log alone. The idea came from The HORIZONs Co., who checked the
BLS signature of the 21 Dec sample that way. `tools/beacon_floor.py` checks the field's shape (192 lowercase hex
characters, not equal to `signature`); checking the BLS signature itself needs a BLS12-381 library, which this
repository does not ship. Cases and three planted bugs: `examples/beacon-floor-v2/cases.py`, self-test section 33.

**Wrong signatures (added 27 Dec 2026).** Two reviewers of the point-in-time vectors sent to the IETF SCITT examples
repository ([ietf-wg-scitt/examples#11](https://github.com/ietf-wg-scitt/examples/pull/11)), Alex Tikonoff and Konrad
Gruszka, showed what the paragraph
above leaves open: a beacon that names a round, carries well-formed bytes that are not that round's signature, and
has the chain re-hashed around it passed every check `tools/beacon_floor.py` made, and got a floor. Two additions:

- **`started_at` rule, always on.** If the first record carries an integer `started_at` and the beacon's round is
  scheduled more than one period (30 s) after it, the record has no floor. One period is the producer's own bound:
  the gateway stamps `started_at`, then asks the relay, and refuses a round more than one period ahead of the
  stamp, so an honest day can carry a round up to 30 s later and nothing beyond. On the twelve live logs with a
  beacon up to 25 Dec 2026 the round is 0 to 28 s before `started_at`. `started_at` is self-declared, so this
  narrows what a forger can claim and does not replace the signature.
- **`--bls`, opt-in.** `python3 tools/beacon_floor.py --bls <file>` also verifies the drand BLS signature from the
  log alone and adds `"bls":"verified"` to a floor line. It needs the `py_ecc` package, which this repository still
  does not ship; without it the run stops with exit 3 and reports nothing. A v1 beacon cannot be checked this way and
  has no floor under `--bls`. Without `--bls` the signature is not checked, as before.

Cases and seven planted bugs: `examples/beacon-floor-bls/cases.py`, self-test section 39. The self-test runs the
`started_at` cases anywhere and the signature cases where `py_ecc` is installed, and says which; CI installs it and
requires them.
