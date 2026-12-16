# External findings

Defects in this specification or its checker reported by people outside the
project. Listed with the reporter's name where permission was given.

Every figure in this project before 2026-09-13 was produced by the maintainer,
on the maintainer's machine, with the maintainer's harness. By this
specification's own L5 that establishes nothing. This file exists because that
is a problem, and because the only fix is other people.

---

## EXT-001 — coverage declaration raised the structural level

**Reporter:** Shahab K. · **Reported:** 2026-09-13 · **Status:** confirmed, fixed
**Severity:** specification classification error, contradicting VLC-V-3

A coverage declaration that was present but false scored structural L3,
identically to an honest declaration. The checker tested presence and
non-emptiness, not correspondence. VLC-V-3 forbids a supplied statement raising
the structural level; this did. The reporter also identified that L3-4 was
already classified attested for the same reason, making the specification
inconsistent with itself.

Fixed by Corrigendum 1: L3-1 split into L3-1a (structural, well-formedness) and
L3-1b (attested, correspondence); L3-1d reclassified attested.

## EXT-002 — L2 loss accounting assumes the producer survives its own outage

**Reporter:** Shahab K. · **Reported:** 2026-09-13 · **Status:** confirmed, fixed
**Severity:** invalidates a claim made in §1 as published

A log truncated to a suffix and renumbered closes the L2 completeness identity
and scores structural L3. The specification's headline example — a two-hour
outage indistinguishable from a quiet afternoon — was established only for
*transport* loss. Where the producer is what failed, nothing is produced,
nothing is declared, and the delivered file is internally perfect over whatever
window it covers.

The reporter further noted that T3 in the threat model already names agent
restart, so the threat model listed a threat no requirement addressed.

Proved as `producer_death_is_invisible` and `l2_cannot_detect_producer_loss` in
`proofs/sentinel_interval.v`. That file was **absent from this repository for
two weeks** while being cited here, and was recovered and committed on
2026-09-27 (EXT-019). It compiled at 8 results, 0 admitted, 0 axioms when recovered, the
count this ledger and the corrigendum claimed all along (9 results since
1.4.1-draft, commit `8c2192b`; counted 2026-10-12). Fixed by Corrigendum 1: §1 amended, and a new
level L3i requiring interval coverage witnessed by an attestor the producer does
not control.

**Answered 2026-09-27, see EXT-018.** Dropping attestor traffic wholesale does
not defeat L3i: the absent ticks fail VLC-L3i-2. Replaying an anchor across an
interval did defeat it, and is now refused. Both questions went unanswered for
two weeks because L3i had no fixture, no adapter and no test, and its checker
raised NameError the first time one was supplied.

---

## How to report

Open an issue, or write to the maintainer. Findings that break a published
claim are the most valuable thing this project can receive, and they are
credited by name unless the reporter prefers otherwise.

## EXT-003 — the completeness identity ran over the wrong record class

**Reporter:** pipavlo82 · **Reported:** 2026-09-21 · **Status:** confirmed, fixed
**Severity:** the identity could be satisfied by a log with a deleted event

SPEC VLC-L2-5 is over *event* records. `check_l2` computed `non_event` and never
used it, so coverage and loss declarations were counted as delivered events. A
producer could delete an event, substitute one framing record, and the identity
still closed. The adapters already declared the right classes; the checker
ignored them, and the example generator encoded the same wrong count, so the two
agreed with each other while disagreeing with the specification.

Fixed by Corrigendum 2. The reference implementation's own captured journals
were written under the old count and now fail; they are hash-chained and are not
being edited in place.

**Fix verified independently.** The reporter checked the fix against the repository tree, not the maintainer's account of it, on 2026-09-21 (trustless-ai/recompute-kit#48).


## EXT-004 — a structural requirement read the adapter

**Reporter:** pipavlo82 · **Reported:** 2026-09-21 · **Status:** confirmed, fixed
**Severity:** a requirement classed as recomputed changed with the adapter alone

The report was that changing only the adapter's `coverage.basis_field` moved a
capture from structural L2 to structural L4. Reproduced against the checker as
it stood, the **structural level did not move** — it was L4 before and after.
The number that moved was the attested level, L2 to L5, which adapter text is
permitted to move. The file is named for its attested level, which is the
likeliest source of the reading.

What the report did find, underneath, is real: VLC-L5-4 is classed structural
but scored the witness log on *every* requirement at each level, attested ones
included. VLC-L3-1d is attested and reads the adapter's `basis_field`, so
pointing that field at any non-empty field flipped VLC-L5-4 from FAIL to ok with
the log unchanged. The structural level survived only because L5 is attested by
construction and caps it.

Fixed: VLC-L5-4 now scores the witness on its structural requirements only.
`selftest.sh` section 8 rewrites the adapter's coverage basis on every worked
example with a coverage block and requires every structural requirement to come
out identical; it fails against the unfixed checker and names VLC-L5-4.

A consequence, stated rather than hidden: on the capture above VLC-L5-4 now
passes where it used to fail, because the witness's recomputable coverage
accounting is complete and only its exhaustiveness basis, an attested claim, is
missing. If that basis should still count against a witness, it belongs in a
separate attested requirement. Left open.

**Closed 2026-09-27 in 1.4-draft, by VLC-L5-6.** It should count, and the place it
mattered was not the checker's level arithmetic — VLC-L3-1d already gates
attested L3 — but `witness/reconcile.py`, which let a witness corroborate on its
structural level alone. With the basis removed, the reference implementation's
honest session dropped to attested L2 in the checker and still qualified in the
reconciler, free to vouch for an absence on a coverage claim nobody had grounded.
VLC-L5-6 is the attested half of a witness's standing, VLC-L5-4 stays the
structural half, and the reconciler requires both. See
`CORRIGENDUM-2026-09-27-05.md`.

**Fix verified independently.** The reporter checked the fix against the repository tree, not the maintainer's account of it, on 2026-09-21 (trustless-ai/recompute-kit#48). They also confirmed that their original structural figure was wrong and that the attested level was the one that moved, as reproduced above.


## EXT-005 — reconciliation reported agreement without valid evidence

**Reporter:** pipavlo82 · **Reported:** 2026-09-21 · **Status:** confirmed, fixed
**Severity:** fail-open — `--require-agreement` succeeded on inputs that establish nothing

`--require-agreement` returned success whenever no divergence was found. Two
empty inputs, a claim record with unparseable lines, and a witness journal
whose hashes were replaced with garbage all produced no divergence and exited
0. Confirming it turned up a fourth case: exec paths were compared by basename,
so a transcript claiming `/safe/bin/id` was corroborated by a kernel record of
`/usr/bin/id` — the substitution the reconciler exists to catch. Connection
scope was also applied to the witness side only.

Fixed in `witness/reconcile.py` 1.2. Evidence validity is established
separately from agreement: both records non-empty, no unparseable lines, and
the witness journal's own chain verifying through `conformance.py`. Agreement
over nothing corroborated is reported as vacuous. The strong result requires
valid evidence and non-vacuous agreement. Absolute exec paths are compared in
full. Four selftest controls, each failing against the previous reconciler.

The reconciler remains set-level: it establishes that each claimed effect was
witnessed and vice versa, not how many times. Stated rather than changed.

## EXT-006 — seven obligations checked for presence rather than type

**Reporter:** pipavlo82 · **Reported:** 2026-09-21 · **Status:** confirmed, fixed
**Severity:** each could reach L4 while violated

Every case below scored S4/A4 against the previous checker, after being
re-sealed so the chain still verified: a loss declaration without its interval;
a negative loss count with compensating totals; a declared loss range whose
records were in fact delivered; a coverage category omitted and read as empty;
a second coverage declaration without its basis; a policy change record
without its before and after digests; per-record policy binding where one event
lacked the digest; and determinism accepted from a reference alone. The last
three were in VLC-L4, the rest in L2 and L3.

The per-record check was also wrong in the other direction: it counted every
record carrying a digest, including the root record, so an honest per-record
log scored S3.

The worked example itself declared records 12–14 lost while delivering them.
The generator now omits them from the sequence.

Fixed: each obligation is checked as SPEC states it. `adapters/sentinel.json`
(now `adapters/observer.json`; records written before 2026-09-27 keep the old
name, per the forward-only rule)
declares that a GAP record's interval is its chain position, which is weaker
than an explicit range and is said so in the adapter. Selftest section 9
re-seals ten mutants and asserts the specific requirement each must fail, with
VLC-L1-1 still passing; nine of the ten fail against the previous checker, and
the tenth is the honest control.

## EXT-007 — evidence manifest entries could fail open

**Reporter:** pipavlo82 · **Reported:** 2026-09-21 · **Status:** confirmed, fixed
**Severity:** a citation that was not one could still support a requirement

A present but malformed entry was treated as absent, so the requirement fell
back to the bare assertion — contrary to VLC-E-2. Digests were accepted as any
non-empty string. The negative control VLC-E-5 requires was not required, and
the project's own VLC-L4-3 entry did not name one.

Separately, the 1.1.1-draft release archive was built from a checkout with CRLF
line endings. `witness/reconcile.py` in that archive does not match its
published digest until line endings are normalized; in the repository it
matches exactly. Neither the specification nor the manifest said which
representation a digest is over.

Fixed: malformed entries fail; digests must be `sha256:` and 64 lowercase hex;
the negative control is required. VLC-E-6 states normatively that digests are
over LF-normalized bytes and that release archives carry those bytes. The
reconciler digest in `sentinel.json` is **not** updated: it pins the version
that produced the cited 2026-09-12 output, and the entry now says the
reconciler has since changed.

## EXT-008 — L1 was described as rewrite resistance

**Reporter:** pipavlo82 · **Reported:** 2026-09-21 · **Status:** confirmed, wording corrected
**Severity:** a summary claimed more than the requirement establishes

A verdict was altered, the chain and end marker recomputed, and the log still
reached L4. That is correct behaviour for a keyless chain checked on the log
alone. VLC-L1-1 already requires "a published root or public key"; the §4
summary, the README table and the checker's output implied detection without
one. All three now say that on the log alone L1 establishes chain consistency,
and that a complete rewrite is detectable only against an independently held
root or head. The requirement is unchanged.

## EXT-009 — ordinal-mode L2 accepted silent loss

**Reporter:** babyblueviper1 (invinoveritas) · **Reported:** 2026-09-21 (vlc-1#1) ·
**Status:** fixed by the reporter in #2, merged as `c002804`
**Severity:** a log with undeclared gaps scored L2

In `loss.mode: ordinal`, every hole in the delivered ordinals was counted as a
declared loss, so the identity closed by arithmetic for any log whose events
carried distinct ordinals. SPEC VLC-L2-2 requires the *producer* to declare
loss; here nobody had. Fixed: ordinal mode reads loss declarations exactly as
declaration mode does (`interval_fields`, the same typed checks) and requires
every hole to be covered by one.

## EXT-010 — duplicate member names were invisible to L1

**Reporter:** babyblueviper1 (invinoveritas) · **Reported:** 2026-09-21 (vlc-1#1) ·
**Status:** fixed by the reporter in #2, merged as `c002804`
**Severity:** a record's meaning could change with every hash still valid

The canonical-JSON mechanisms hash the parsed record, and Python's parser keeps
the last of two members with the same name. Adding an earlier duplicate changed
no hash, so an edited record verified while a first-wins parser read the
opposite value, with nothing recomputed. RFC 7493 §2.3 forbids duplicate names.
Fixed: the loader refuses duplicate member names, and — at the maintainer's
suggestion — `NaN` and `Infinity`, which are not canonical JSON.

## EXT-011 — a non-object line crashed the checker

**Reporter:** babyblueviper1 (invinoveritas) · **Reported:** 2026-09-21 (vlc-1#1) ·
**Status:** fixed by the reporter in #2, merged as `c002804`
**Severity:** hostile input indistinguishable from a low score

A line containing a bare JSON value such as `1` raised `AttributeError` and
exited 1 with nothing on stdout, where exit 1 otherwise means an expectation
was not met. Fixed: reported at VLC-L1-1 as an unreadable record.

## EXT-012 — a permanently red suite, and a verification workflow that could not go red

**Reporter:** babyblueviper1 · **Reported:** 2026-09-21 (vlc-1#1, finding 4) · **Status:** confirmed, fixed
**Severity:** CI could neither show a new regression nor, in one workflow, any failure at all

The report: since Corrigendum 2 the self-test failed three disclosed assertions
on every run, so a new regression would hide behind them; and the CI step that
scores the third-party formats piped its output through `tail -3` and asserted
nothing.

Confirming it found a third problem, worse than either. The "Independent
verification" workflow — the one written for outsiders — ran
`./selftest.sh | tee selftest.log` without `pipefail`, so the step took `tee`'s
exit status and could not fail on the self-test whatever it found. Its proof
step recorded `exit: $?` after `coqc | tee`, which is also `tee`'s status: the
log it publishes would have said `exit: 0` beside a proof that did not compile.
The separate `ci.yml` proof job checks the proofs correctly, so no failing proof
was ever published as passing. The artefact meant for outsiders could not have
reported one.

Fixed:

- The two captured witness journals are marked as expected failures, printed
  with their reason on every run. Each is marked only for its known cause: if it
  fails for any other reason, or starts passing, the suite goes red.
- The pre-fix capture cannot be regenerated, so it is re-pinned to the corrected
  result (L1) with both reasons asserted, including VLC-L3-1d, the gap it was
  kept to demonstrate. If that ever passes, the checker has been loosened.
- `independent-verification.yml` sets `pipefail` for the self-test and takes
  `coqc`'s status from `PIPESTATUS`, failing on a non-zero exit, an admitted
  proof or an axiom.
- `ci.yml` asserts each third-party format's structural and attested level.

Verified: an unrelated regression still fails the suite, a known capture
failing for a different reason still fails it, and both workflow fixes
propagate a failing exit.

**Addendum, same day.** The first run after the fix turned "Independent
verification" red, which is the fix working. The cause was a defect introduced
by the maintainer in Corrigendum 3: `selftest.sh` declares `#!/bin/sh`, and two
constructs added in sections 9 and 10 (process substitution and a here-string)
are bash-only. `ci.yml` runs `bash selftest.sh` and passed; this workflow runs
`./selftest.sh` under `sh`, which stopped with a syntax error on reaching
section 9, so sections 9 and 10 never ran there. Because of the `tee` defect
above, the workflow showed a green tick on `120f568` while the self-test had
crashed halfway through. Both constructs are now POSIX, reading from temporary
files rather than pipes so that a failure inside the loop is not lost in a
subshell. The two workflows now run the suite under `bash` and `sh`
respectively, so a future bash-only construct fails one of them.

## EXT-013 — sha256-prev-field did not link records to each other

**Found by:** the maintainer, writing tests for code paths babyblueviper1
reported as unexercised (vlc-1#1, finding 4) · **Found:** 2026-09-21 ·
**Status:** fixed
**Severity:** a deleted or reordered record passed VLC-L1-1

Under the `sha256-prev-field` mechanism each record's hash covers its own
`prev` field, so every record is self-consistent whatever that field says.
Nothing compared it with the hash of the record actually before it. Deleting an
interior record, or swapping two, left every hash valid and the end marker's
head unchanged, and VLC-L1-1 passed. No shipped adapter uses this mechanism,
which is why it was never seen; it is exactly the property L1 exists for.

Fixed: each record's declared predecessor must equal the recomputed hash of the
record before it, including the end marker's. Selftest section 2b builds an
honest, a deleted and a reordered log under this mechanism; the latter two fail
against the previous checker.

## EXT-014 — max_ordinal cannot see loss at either end of the sequence

**Found by:** the maintainer, from the same tests · **Found:** 2026-09-21 ·
**Status:** fixed after #2 merged
**Severity:** undeclared loss of the first or last records scores L2

`loss.produced.kind: max_ordinal` computes the produced count from the lowest
and highest ordinals among the records delivered. Losing records from the start
or the end of the sequence lowers those bounds with them, so the identity still
closes. Demonstrated with ten records, the first two or the last two removed
and nothing declared: `max_ordinal` reports L2; `field_of_end_marker` and
`field_of_any` both fail the identity.

SPEC VLC-L2-5 names "sequence high-water mark" as a source for the produced
count, which reads as a quantity the producer declares, not one inferred from
what arrived. The fix is likely to take both bounds from producer-declared
records. It is deferred deliberately: PR #2, in review, builds its ordinal-mode
tests on `max_ordinal`, and changing its meaning now would break a contribution
in flight. Selftest section 2b carries both cases as disclosed expected
failures; if either starts failing the identity, the suite goes red until the
marker is removed.

**Fixed, same day, after #2 merged.** `max_ordinal` now takes the high-water
mark from the end marker (`produced.high_water_field`) and the start from the
adapter (`produced.start`), and refuses to infer either. SPEC VLC-L2-5 now says
the high-water mark is a producer-declared quantity. Section 11's ordinal-mode
fixtures declare their bounds; section 2b's two expected failures now pass as
ordinary cases, with a third case showing that undeclared bounds are refused.

## EXT-015 — a witness below L3 could corroborate

**Reporter:** pipavlo82 · **Reported:** 2026-09-22 (trustless-ai/recompute-kit#48) ·
**Status:** fixed
**Severity:** the reconciler's strong result could rest on a witness the
specification says may not corroborate

EXT-005 made the reconciler check the witness journal before accepting
agreement, but it checked only the chain and end marker (VLC-L1-1, VLC-L1-3).
VLC-L5-4 requires a witness to demonstrate L3 before it may be presented as
corroboration, since a witness with an undeclared coverage gap agrees with a
lie honestly. A structural-L1 witness therefore produced the strong result.
The maintainer's own EXT-005 fix introduced the gap.

Fixed in `witness/reconcile.py` 1.3: the witness must pass VLC-L1-1 and
VLC-L1-3 and demonstrate at least structural L3. Consequence, disclosed: the
demo witness journals predate EXT-003 and score structural L1, so the honest
reconciliation is now refused, and is carried as an expected failure until the
sensor re-capture replaces them. Section 6's controls now each assert the
specific problem they exist to catch, since a control that only checks the
exit code would pass for the wrong reason while every case built on the demo
witness is refused for its standing.

## EXT-016 — "excluded both ways" was not true of unmapped tools

**Reporter:** pipavlo82 · **Reported:** 2026-09-22 (trustless-ai/recompute-kit#48) ·
**Status:** fixed
**Severity:** the report described a projection the code did not perform

A claimed tool with no entry in the scope's mapping was dropped from the claim
side, but its real effects stayed in the witness projection, where they could
surface as unclaimed effects. The report nonetheless said such tools were
"excluded both ways". Fixed: an unmapped claimed tool is an evidence problem
that blocks the strong result, and the report says so.

## Resolution of the captured-journal failures (EXT-003, EXT-015)

**Resolved:** 2026-09-21. The Sentinel sensor now reports event records only in
its end marker (octa-sentinel `5c7d8e0`). All four reference journals and both
agent transcripts were re-recorded by that sensor on a GitHub-hosted Ubuntu
runner, not the maintainer's machine (octa-sentinel workflow "Sensor
re-capture", run 35657697524). All four score structural L4, attested L5; the
loss capture declares over ten thousand kernel-dropped events in-chain and
still closes the identity; the honest witness pair is accepted by the
EXT-015 reconciler and the spoofed pair raises the substitution signature.

The 2026-09-12 captures are kept unedited in `examples/reference-impl/pre-EXT-003/`,
with a note on why. One is still load-bearing: section 6 uses it as the witness
below structural L3 that VLC-L5-4 says may not corroborate.

`selftest.sh` carries no expected failures after this change.

## EXT-017 — re-rooting was detectable only against a value the checker was never given

**Reporter:** babyblueviper1 (invinoveritas) · **Reported:** 2026-09-21
(trustless-ai/recompute-kit#48, Annex A.13) · **Status:** fixed by the reporter in
#3, merged as `7a1d129`
**Severity:** Annex A.13's claim that re-rooting is detectable held only for an
in-place edit

The Annex A re-root mutation edits the log in place, so it breaks the chain and
is killed by VLC-L1-1 for the wrong reason. Regenerating the example under a
different policy digest and re-sealing the whole chain produced a log that
scored structural L4, with VLC-L4-1 reporting that the policy digest roots the
binding. It does — but nothing compared it with the digest that should be
there, because the checker took no such input. EXT-008 had already conceded
this in words; this makes it a mechanism.

Fixed: `--expect-root` and `--expect-head` supply a root or final head obtained
independently of the log. Against either, a re-rooted or rewritten log fails
VLC-L1-1 however consistent it is internally, and the report says the anchor
was supplied from outside. Selftest section 12 builds the re-rooted, re-sealed
log and checks both flags in both directions; it fails against the checker
without them.

The same PR corrected a misleading message: on a truncated log, VLC-L1-3 said
the adapter declared no end marker, when the adapter did and the log had lost
it. It now names the log.

This is the second contribution to VLC-1 from outside the project.


---

## EXT-018 — L3i had never executed, and three attacks passed it

**Found by:** the maintainer, answering the two questions EXT-002's reporter
(Shahab K.) left open · **Found:** 2026-09-27 · **Status:** confirmed, fixed
**Severity:** the repair for EXT-002 crashed on first use; once running, a
replayed anchor scored a window as fully witnessed

EXT-002 closed with two questions put back to the reporter: whether **dropping
attestor traffic wholesale**, or **replaying anchors across intervals**,
defeats L3i. They were never answered, and this is why: **no adapter declared
`interval` mode, no example carried a tick or an interval declaration, and
`selftest.sh` had no L3i section.** Every log ever scored took the "not
claimed" branch at the top of `check_l3i`, returned, and never reached the
scoring body. `conformance.py` named `test_check_l3i.py` in a comment; the file
does not exist.

**First defect — it crashes.** `_dig` is called ten times in the scoring body
and was never defined or imported. The first adapter to declare `interval` mode
raised `NameError` out of `conformance.py` line 1041. The level had a checker, a
Coq development (`proofs/sentinel_interval.v`) and a corrigendum, and did not
run.

**Second defect — membership was mistaken for observation.** With `_dig`
supplied, a tick's `bound_field` was checked only for presence in the set of
hashes occurring anywhere in the log. Three attacks then passed every L3i
requirement:

| Attack | What it does | Was |
|---|---|---|
| **replayed anchor** | every tick binds the *same* position: eight signatures over one observed point | PASS |
| **self-anchored** | each tick binds the tick before it, so no tick binds a producer record at all | PASS |
| **reversed** | positions real and distinct, bound in reverse order | PASS |

A tick asserts *at tick n the log had reached position P*. Fixed by requiring
that P be a producer record rather than another witness, that P not move
backwards as n increases, and that the last tick reach the end of what was
delivered — otherwise the witnesses cover a prefix and the records after it are
unwitnessed while the interval reads as complete. Equal positions are still
allowed: a quiet stretch leaves the head where it was, and two ticks may
honestly bind the same record.

**The reporter's questions, answered.** Dropping attestor traffic wholesale
does **not** defeat L3i — the absent ticks fail VLC-L3i-2, which is the level
working as designed. Replaying an anchor **did** defeat it, and now fails
VLC-L3i-3.

`examples/l3i_cases.py` builds six fixtures; `selftest.sh` section 14 runs them
and goes red on the three attack cases if the guards are removed. Checks: 103 →
109.

**The lesson is the project's own.** A rule that holds with no test to notice it
going is the defect class named throughout this ledger. Here it had reached the
repair for the most serious finding the project has received, and stayed there
for two weeks.

---

## EXT-019 — a tree-wide audit: six requirements that could not be seen to fail, and a proof that is not here

**Found by:** the maintainer, auditing the whole tree after EXT-018 ·
**Found:** 2026-09-27 · **Status:** confirmed; five fixed, one disclosed
**Severity:** a normative claim of machine-checked proof, unsupported in this
repository

EXT-018 showed that a level could pass every log for two weeks by never
running. The obvious next question is what else in this tree is in that
position. Two audits were run.

### Audit 1 — which requirements have never been seen to fail

Every example, mechanism case, typed mutant and L3i fixture was scored against
every adapter: **1512 scorings, 72 logs × 21 adapters.** Eight requirements
passed in every one and had never been observed to fail. Two of those
(`VLC-L1-4`, `VLC-L3-4`) do have negative controls, built inline in
`selftest.sh` and so invisible to the sweep. **Six did not:**

| Requirement | Can it fail? | Now controlled by |
|---|---|---|
| `VLC-L2-3` | yes | an adapter declaring no integrity binding |
| `VLC-L2-4` | yes | `overflow_behaviour` of `silent`, and absent |
| `VLC-L3-5` | yes | the coverage class removed from `non_event_classes` |
| `VLC-L4-3` | yes | a policy digest with no retrievable artefact |
| `VLC-L3i-4` | yes | a declared attestor the reader does not accept |
| `VLC-L3-1b` | **no, by design** | see below |

`VLC-L3-1b` has no failure path on purpose: it is the attested half of the
coverage declaration, the EXT-001 fix, and a reader cannot recompute it. What
was missing was any statement of that invariant. Section 15 now asserts that it
is only ever emitted alongside `VLC-L3-1a`, which is recomputed, so it can
never carry a level by itself. When the declaration is malformed, `VLC-L3-1a`
fails, `VLC-L3-1b` is not emitted at all, and the level is capped at L0 by
`VLC-L3-1a` regardless — checked, and benign.

`selftest.sh` section 15 flips each of the five, one at a time, and requires
the requirement to go red and nothing else to move. 109 → 116 checks.

### Audit 2 — artefacts this repository cites and does not contain

**`proofs/sentinel_interval.v` is cited in five files and is not in this
tree.** It is named in a normative sentence of `SPEC.md` §1, in
`CORRIGENDUM-2026-09-13-01.md` as "8 results, 0 admitted, 0 axioms", in this
ledger as the fix for EXT-002, and twice in `check_l3i.py`. `proofs/` contains
one development, `sentinel_completeness.v`.

Nothing caught it because **the CI proof step globs `proofs/*.v`**. It compiles
what is present, counts its theorems and checks for `Admitted`, and has no way
to notice that something cited is absent. It has been reporting success over
one file while the specification referred to two.

The theorems `producer_death_is_invisible` and `l2_cannot_detect_producer_loss`
are therefore **asserted, not machine-checked**, as far as any reader of this
repository can establish. Every citation now says so. The corrigendum carries a
correction rather than a rewrite, because the claim was published and a reader
who relied on it is owed the record.

`selftest.sh` section 16 now reads the citations rather than the directory:
every `proofs/*.v` path named anywhere in the repository must exist. It carries
this one as a **disclosed expected failure** until the development is published
or the claim is withdrawn, so the suite stays honest without going permanently
red.

### The original was recovered, and the replacement was wrong

**The maintainer produced the original the same evening.** It is now committed
verbatim: **8 results, 0 admitted, 0 axioms** — exactly the count the
corrigendum printed. The corrigendum was accurate; the file was never
committed, and for two weeks nothing in this repository could tell the
difference between "proved" and "claimed".

Before it turned up, a replacement was written to make the citations true. It
has been **discarded**, and the reason belongs in this ledger rather than in a
commit message, because it is this project's own defect class committed by the
person auditing for it.

The replacement's `producer_death_is_invisible` defined the account left by a
dead producer and the account of a genuinely short session as the *same
expression*, then proved a verifier agrees on both by `reflexivity`. That is
not a theorem about logs. It is `V x = V x`, wearing the name of a result. It
would have compiled, passed `Print Assumptions`, counted as a result in CI, and
established nothing.

The original does the real work: `closes` is a fixpoint that walks a concrete
log checking counter continuity the way the checker does, `renumber` is
modelled explicitly, and the theorem quantifies over an arbitrary log and an
arbitrary truncation point. Its strength comes from `renumber_closes`, an
inductive proof that any renumbered log closes the identity — which is the
actual content of Shahab K.'s finding.

**A check that passes because there is nothing for it to check** is the shape of
EXT-018, of the six uncontrolled requirements, of the globbed CI proof step, and
now of a proof written to close the gap they left. Four in one day. The lesson
is not that the tooling is weak; it is that "it compiles and reports success"
is the same evidence in every one of these cases, and it is not evidence of
anything.

One theorem from the replacement survived on merit and is appended to the
original, marked and dated: `missing_any_tick_fails`, the interior-tick case.
`missing_start_tick_fails` covers a gap at the declared start; the checker's
scan does not privilege the start, so the interior case deserved stating. Nine
results now.

### What was fixed before the original turned up `proofs/sentinel_interval.v`
now exists: **10 results, 0 admitted, 0 axioms, every one closed under the
global context**, compiled by CI. It proves `producer_death_is_invisible` (the
two accounts are *equal*, so every function of an account agrees),
`l2_cannot_detect_producer_loss` (a dead producer's account always closes, so a
verifier that rejects only non-closing accounts can never reject one), and the
tick-presence results `check_l3i.py` names in its correspondence note.

Three things about that file are stated in its own header and repeated here,
because a replacement that quietly stands in for a lost original is the same
defect wearing different clothes:

- it was **written on 2026-09-27** and claims no continuity with whatever the
  citations originally meant;
- it has **ten results, not the eight** the corrigendum printed, because that
  is what the work needed. The corrigendum's count is left uncorrected so the
  record of what was claimed survives;
- it covers **tick presence only**. The EXT-018 attacks turn on the binding of
  a tick to a chain position, which is not modelled, and the file says so. They
  are covered by executable cases, not by proof.

The CI step that could not see the absence is also fixed: it named one
development by hand, and now compiles every `.v` in `proofs/` and fails if
there are none.

### What the two audits have in common

Both defects are the same shape as EXT-018 and as the `sha256-canonical-fields`
reorder gap found the same day: **a check that passes because there is nothing
for it to check.** A requirement no fixture can fail, a level no adapter
claims, a proof step that globs a directory. The ledger's own recurring lesson,
found three times in one day by looking for it deliberately rather than waiting
for a reporter.

---

## EXT-020 — an honest log refused L1 because its end marker's head was not hashed

**Reporter:** ogasurfproject-jpg (Oga), while working on #5 · **Reported:**
2026-09-27 · **Status:** fixed by babyblueviper1 in #6, merged as `b8316d5`
**Severity:** false positive: an honest log failed VLC-L1-1 and scored L0

Under `sha256-canonical-fields`, a precondition requires every field some later
requirement reads to be listed in `hash_fields`, because a field the checker
relies on but the hash does not cover could change while the binding still
verified. That rule swept in `integrity.end_marker.head_field`. For an end
marker that is not self-bound, no hashed record carries that field, so an
honest log could not satisfy the precondition and was refused at L1.

The design note on #4 had predicted exactly this class of error: the read-set
collects every `*_field` key, and some of them do not need hash coverage.

**Why this field, and only this field, can be exempt.** VLC-L1-3 compares the
end marker's head with the head recomputed from the chain. An edited head fails
there whether or not the marker is self-bound; the comparison anchors it, and
the hash does not need to. The other end-marker fields, the loss-accounting
counts read by `field_of_end_marker` and `sum_of_end_marker_fields`, have no
such comparison, so they stay in the read set and must still be hashed.

Fixed in #6: `_read_fields` excludes that one adapter path. The match is on the
full path, so a field of the same name read by any other requirement is still
required in `hash_fields`. Three vectors: head not hashed passes VLC-L1-1, head
correct passes VLC-L1-3, head edited fails VLC-L1-3. The first two fail against
the checker before the fix.

**Maintainer's review.** Four further vectors check that the exemption is no
wider than stated: an end marker with no head, a head naming an earlier real
record, and a log with its last event dropped and the original marker kept all
fail VLC-L1-3; a loss count on the end marker left out of `hash_fields` is
still refused as unanchored. All four held on the patched checker before they
were committed.

This is the fourth contribution to VLC-1 from babyblueviper1, and the first
finding from Oga.

---

## EXT-021 — the Coq job was red for a day, and one of its checks had never been able to fail

**Diagnosed by:** babyblueviper1, on #6 · **Reported:** 2026-09-28 ·
**Status:** fixed by the reporter in #7, merged as `7171eb1`; the second defect
fixed by the maintainer
**Severity:** CI could not confirm the proofs from `fb834af` to `08be31c`,
including the 1.4-draft release commit `6c40df4`; separately, the
no-axioms check had passed unconditionally since 2026-09-12

**The red job.** EXT-019 made the CI compile step build every development under
the logical prefix `Sentinel` (`-Q . Sentinel`). The audit step that follows,
which prints the assumptions behind each result, still loaded the compiled
files with `-R . ""`, and Coq refused: the file "contains library
Sentinel.sentinel_completeness and not library sentinel_completeness". The Coq
job failed on every commit from `fb834af` onward. 1.4-draft was released from
one of them. The maintainer had checked the proofs from a clean clone before
release, but did not check that CI was green.

babyblueviper1 noticed the failure while his #6 was open, traced it to the
mismatch, and fixed it in #7. At the maintainer's request the fix also widened
the audit: it had covered Theorems in one development only, and now covers
every Theorem, Lemma and Corollary in every `proofs/*.v`, and requires the
number of closed results to equal the number audited. 35 audited, 35 closed.
His negative control, a Lemma proved from an Axiom, fails the step.

**The check that could not fail.** Re-running that control during review
showed the next step, "no admitted proofs, no axioms", printing the offending
`Axiom` line and passing anyway. It was written `! grep ...`, and bash with
`-e` ignores the status of a command negated with `!`, so the step's result
was always that of the `echo` after it. It had been written that way since
`1881316` (2026-09-12). It also matched `Admitted` only at the start of a
line, which the usual `Proof. Admitted.` is not.

The damage was limited by the audit step: any axiom or admitted proof that a
result depends on appears in its printed assumptions. An axiom no result used
would have passed. Fixed: the step uses `if grep ...; then exit 1; fi`, flags
`Admitted` and `admit` anywhere in a line and top-level `Axiom`, `Parameter`
and `Conjecture`, and was checked against three controls (a mid-line
`Admitted`, an `Axiom`, an `admit`), all of which now fail it. Section
`Hypothesis` and `Variable` are not flagged; they are discharged when the
Section closes, which the audit confirms.

**A count that was wrong.** The 1.4-draft release notes and Corrigendum 5 gave
the proofs as 20 results. The audit counts 35: 26 in `sentinel_completeness.v`
and 9 in `sentinel_interval.v`. The first figure was mis-taken; the README had
it right. Corrigendum 5 is corrected in place with a note; the Zenodo record is
left as published.

All three are the same shape the ledger keeps finding: a check that passes
because it cannot see what it is meant to check.

This is the fifth contribution to VLC-1 from babyblueviper1.


---

## EXT-022 — a tail cut past an unbound end marker scored L4 / L5

*Internal review, 2026-09-29. Fixed in 1.4.1-draft, Corrigendum 6.*

`adapters/observer.json` declares its end marker `self_bound: false`, yet the
checker read both the final head (VLC-L1-3) and the produced count (VLC-L2-5)
from it. Removing the last five events, copying the previous record's hash into
the marker and lowering its counts by five kept structural L4 / attested L5. No
hash was recomputed. The reference journals now score L0 (L1 with
`--expect-head`) until the sensor binds its end marker. Control: `selftest.sh`
§17.

## EXT-023 — crashes where there should be verdicts

*Internal review, 2026-09-29.* An empty log (IndexError), a non-integer count
(ValueError, or `int(3.7)` read as 3) and a malformed adapter produced
tracebacks with exit 1, the same code as a missed expectation. Fixed: reports,
and exit codes 0, 1 and 2 as documented. Control: §19.

## EXT-024 — two different byte strings hashed the same

*Internal review, 2026-09-29.* `load()` decoded with `errors="replace"`, so
every undecodable sequence became U+FFFD before hashing. Fixed: strict
decoding; an undecodable line fails VLC-L1-1. Control: §19.

## EXT-025 — a more generous adapter raised the structural level

*Internal review, 2026-09-29.* With the log unchanged, an adapter pointing
coverage at an existing record class and the policy digest at the chain's own
hash moved `L2-looks-complete.jsonl` from structural L2 to L4. This violated
VLC-V-3. Fixed for L3-1a, L3-6 and L4-1. One residual case is disclosed as an
expected failure in §18: a relabelled record that no other role claims still
reaches structural L3. It is bounded by `adapter_sha256` in every report.
Control: §18.

### EXT-022 — closed in the sensor, 2026-09-29

The reference sensor now chains its HEAD record (octa-sentinel `269b176`):
HEAD names the head it closes (`"head"`) and carries its own `h`. The four
reference journals were re-captured on 2026-09-29 on live eBPF tracepoints and
replace the old ones; the originals are kept byte-for-byte in
`examples/reference-impl/pre-EXT-022/` and are scored with
`adapters/observer-legacy.json`, where they stay at L0. `adapters/observer.json`
now declares the end marker `self_bound: true`, `head_field: "head"`.

| Journal | pre-EXT-022 capture | re-capture, sealed HEAD |
|---|---|---|
| kernel-witness-L5 | L0 / L0 | **L4 / L5** (85 events, 0 lost) |
| kernel-witness-with-loss-L5 | L0 / L0 | **L4 / L5** (60 delivered, 1,832 declared lost in-chain) |
| kernel-witness-honest-session | refused as witness | accepted under `--require-agreement` |
| kernel-witness-spoofed-session | — | substitution signature raised |

`selftest.sh` §17 now runs the EXT-022 attack against both: the old capture
needs an independently held head to be caught, the sealed capture is caught on
the log alone.

## EXT-026 — a Merkle transparency log scored integrity L0, like logs with no binding

*Source: the Trillian Tessera v1.0.4 live capture, 2026-09-30
(`examples/third-party/tessera-live/`, capture run `run-20260930T112902Z`), scored
as a positive control in #14. Fixed in 1.4.3-draft, Corrigendum 7.*

Every integrity mechanism `conformance.py` could recompute was a hash chain. The
Tessera log -- an RFC 6962 Merkle tree over the entries, published as C2SP
tlog-tiles with an Ed25519-signed checkpoint, the shape Sigstore's Rekor v2 also
writes -- had to be declared `none`, so it scored L0 with the agent logs in
`THIRD-PARTY.md`, and the file with the refused `delete_file` entry removed
scored exactly as the full one, although `verify_tlog.py` rejects it. The capture
showed the gap by being the strongest log on integrity in the repository and
scoring with the weakest. Fixed: `integrity.mechanism: "merkle-tlog"` recomputes
the tree and requires the checkpoint's size and root to equal it (SPEC.md §4.1);
`--expect-head` / `--expect-root` take held checkpoint roots; the checkpoint's
signed-note Ed25519 signature is verified only when the adapter supplies the key,
and otherwise reported as not performed and not credited. Tessera full L0 → L1;
scrubbed L0 with VLC-L1-1 failed. The key that signed the capture's checkpoints was
held by the job that wrote the entries, so the signature establishes nothing about
independence (VLC-L5-1 still fails). Control: `selftest.sh` §2b (26 vectors) and
§20; CI asserts the Tessera levels and scrubbed < full.

---
## EXT-027 — a hash chain over carried per-record digests had to be declared `none`

*Source: the invinoveritas verdict-ledger capture from public data, 2026-09-30
(`examples/third-party/invinoveritas-ledger-live/`, #16). Mechanism contributed by
the ledger's operator, babyblueviper1, in #17. Fixed in 1.4.4-draft, Corrigendum 8.*

The ledger chains digests, not records: `head_hash = SHA-256(content_hash + "|" +
prev_head_hash)`, with `content_hash` the SHA-256 of each full record and the head
broadcast as a signed Nostr event. No mechanism in `conformance.py` computed that,
so the adapter declared `none`, the ledger scored L0, and the file with its newest
entry dropped scored exactly as the full one, although `verify_ledger.py` rejects it
against the signed head. Fixed: `integrity.mechanism: "sha256-hex-join"` recomputes
the chain over the carried digests (SPEC.md §4.1), with interior records pinned to
the adapter's `link_class` because the class is outside the hash, and
`end_marker.content_json_field` reads a head from a JSON string member under the
log's I-JSON rules. Full file L0 on the log alone and L1 with its signed head;
truncated L0 with VLC-L1-1 failed. The checker does not recompute each digest from
its full record; the capture run did. Control: `selftest.sh` §2b (10 vectors); CI
asserts the levels.

---
## EXT-028 — the EXT-018 repair was skippable by omitting one adapter key

*Source: an independent audit of `check_l3i.py` commissioned against the EXT-018
repair, 2026-11-21. Fixed in 1.4.5-draft, Corrigendum 9.*

**Critical.** EXT-018 tightened VLC-L3i-3 so a bound position must be a producer
record, must not move backwards, and must reach the end of what was delivered.
That repair is the reason L3i exists as a level.

`bound_field` was read inside the per-tick loop and `if bf:` guarded all three
binding clauses *and* the assignment to `bound_pos`. With the key absent,
`bound_pos` stayed empty, the ordering loop iterated over nothing, the
end-of-log coverage test was skipped because it tests `if bound_pos`, and the
clause fell through to `res.ok`. Every attack fixture in this repository passed,
including all three EXT-002 reporter questions that Corrigendum 6 was issued to
answer.

An omitted key in a configuration file — not reviewed code — turned the clause
the whole level exists to supply into a no-op that reported conformance, and the
output was indistinguishable from a real result. This is the defect this
specification was written about, occurring inside its own checker. Every L3i
verdict issued before 1.4.5-draft should be treated as unestablished unless the
adapter can be shown to have declared `bound_field`.

Control: `selftest.sh` §14 runs four fixtures against an adapter with
`bound_field` removed and requires FAIL from each.

---
## EXT-029 — a replayed anchor pinned to the end of the log scored as coverage

*Source: the same audit, 2026-11-21. Fixed in 1.4.5-draft, Corrigendum 9.*

**High.** The coverage test is `high_water < last_witnessable`, and equal
positions are allowed because a quiet stretch honestly leaves the head where it
was. Eight ticks all binding the *last* record satisfied both: one observed
point, scored as a covered window. `l3i-anchor-replayed` binds the *first*
record and was caught; the identical attack moved to the end was not.

Reported as unestablished rather than failed. From the log alone, N ticks
binding one position is indistinguishable from an honest interval in which
nothing was appended between the first tick and the last, so failing it would
refuse honest quiet logs. What is establishable is that such a witness set
carries one observation however many signatures it holds, and therefore cannot
evidence coverage of an interval declaring several ticks.

Control: fixture `l3i-anchor-replayed-at-end`, expected `n/a` in the §14 matrix.

---
## EXT-030 — an empty witness set passed, and every unestablished requirement was scored as a pass

*Source: the same audit, 2026-11-21. Fixed in 1.4.5-draft, Corrigendum 9.*

**Medium**, in two parts.

With no tick naming the interval, the L3i-3 loop did not run, no problem was
recorded, and the clause reported `0 witness(es) bound ... and to a position in
this log` as a pass — a positive statement about nothing. VLC-L3i-2 catches the
wholesale drop, so no level was wrongly awarded, but a pass row for a clause
that examined no witness is a line that gets quoted out of a report.

Worse, in the result collector: `_na` looked for an `unestablished` channel, did
not find one, and fell back to `ok(rid, "unestablished: ...")`. Every
requirement the checker could not establish was counted as a pass, and a run's
pass count included rows nothing had examined. The fallback was written to avoid
scoring an honest absence as a defect, which is right; with no third channel to
fall back *to*, it produced the opposite error.

Control: `Results.unestablished` exists and never upgrades a failure; the §14
matrix reports `n/a` as itself rather than folding it into PASS.

---
## EXT-031 — an honest log writing uppercase hex was refused as a forgery

*Source: the same audit, 2026-11-21. Fixed in 1.4.5-draft, Corrigendum 9.*

**Medium.** `binds` was compared as a raw string, so a log writing its hex in
uppercase was refused with `binds a position absent from this log: a witness
lifted from elsewhere`. A binding names a hash and is now compared as one.

An over-refusal is also a defect, and this one accuses the adopter of forgery
for a formatting choice no requirement constrains.

Control: fixture `l3i-uppercase-binding`, expected PASS in the §14 matrix.

## EXT-032 — windowed declarations counted the end marker as a record of the chain

*Source: the JIDEC operator (ogasurfproject-jpg), from a synthetic run in the
ledger's real export shape, PR #12, 2026-11-28. Fixed in 1.4.6-draft.*

**Medium.** `check_l2_windowed` built its ordinal set from every record, the
end marker included, while the delivered set already left marker classes out.
A marker carrying the `n` of the head it binds — the live ledger's numbering —
read as a duplicate ordinal and failed an honest trail at L1. The template's
own marker, numbered `n + 1`, hid this but was then reported as a tail record
awaiting declaration. Marker classes are now left out of the ordinal set, as
the delivered set does: the marker is the frame, not a record of the chain.

Control: `examples/third-party/jidec-l2-checkpoint-shape-synthetic/`, trail
`trail-live-marker.jsonl` (the operator's reproduction: the honest template
with only the marker's numbering changed), expected structural L2.

A second finding from the same run — the declaration lives in the record
behind `claim_sha256`, bound one step removed, so record edits are not yet
examined — was open and tracked on PR #12; it is closed as EXT-033 below.

## EXT-033 — a record bound one step removed could be edited without the checker seeing it

*Source: the JIDEC operator (ogasurfproject-jpg), from the same synthetic run
in the ledger's real export shape, PR #12, 2026-11-28; builder, independent
verifier and fourteen trails sent the same day under the MIT licence. Fixed in
1.4.7-draft.*

**Medium.** The JIDEC ledger's entry hash covers `claim_sha256`, and
`claim_sha256` is the sha256 of the record's bytes, carried on the export line
as `record_canonical`. The chain binds the record one step removed. The
checker did not verify that step, so an edit to the record bytes with the
digest kept passed: the operator's `unbound_edit` trail graded L1 when it is
L0. Nor could it read a declaration from the record at all, so the honest
trails graded L1 ("no declaration records found").

Fixed with an opt-in `record_binding` adapter block: sha256 of the record
string's UTF-8 bytes **exactly as delivered** (no re-canonicalization; the
producer's key order is kept) must equal the digest field, or the delivered
set is not the bound set and the verdict is L0. Only then is the parsed record
read under `@record`, and the coverage guard counts `@record.…` fields as
anchored only while the digest field is itself in `hash_fields`. A line that
carries an `@record` member of its own is refused.

Two further checks the same run asked for came with it, both opt-in:
`signatures.mode: "key_statement_hop"` (a checkpoint is the producer's word
only if it is signed by a ledger key that a statement signed by the operator
key, pinned out of band with `--operator-key`, named earlier in the chain) and
the head cross-check in windowed mode (`loss.head_n_field`,
`loss.head_hash_field`: the head a checkpoint seals is entry `to` of the window
it declares).

Control: `examples/third-party/jidec-l2-real-shape-synthetic/`. The operator's
fourteen trails, byte for byte, grade as their independent verifier does on
thirteen; the fourteenth (a refusal list one line short) grades L2 by design,
because the list is a separate file and the export carries only its hash — the
operator's own table says the same. No adapter without the new blocks moves.

## EXT-034 — one plain-text record made the whole export unreadable under record binding

*Source: the JIDEC operator (ogasurfproject-jpg), reading the 1.4.7-draft
adapter against the live ledger, PR #12, 2026-11-28. Fixed in 1.4.8-draft.*

**Medium.** The live ledger binds every entry's record the same way, and many
records are not JSON: entry 399 is a Markdown note (schema `v0-plain`). The
1.4.7-draft `record_binding` refused any record that was not a JSON object, and
refused it for the whole delivered set, so one note turned an honest export
into L0 (`VLC-L1-1 delivered set unreadable: record 0: record binding:
'record_canonical' is not parseable as JSON`). An over-refusal, and on the
producer's ordinary output.

Fixed with an opt-in key, as the operator suggested: `record_binding.non_object:
"bind_only"`. The byte check still runs on every line, so the Markdown records
are bound too and an edit to one is L0. A record that is not a JSON object is
then left unlifted: no `@record`, classed by `unbound_class_field` like the end
marker, and nothing is read from it. Nothing gets weaker: a declaration whose
bytes do not parse is simply absent, and the window it should close fails
tiling or the tail check. Ambiguous JSON (duplicate member names, non-finite
numbers) is still refused in either mode. The default, `"refuse"`, grades
exactly as 1.4.7-draft did.

Controls in `examples/third-party/jidec-l2-real-shape-synthetic/check_real_shape.py`,
built from the honest trail by swapping the tail entry's record and re-chaining
it and the end marker with the operator's own recipe (checked first against the
honest bytes): a Markdown record grades structural L2 with `"bind_only"` and
reproduces the operator's L0 without it; the same record edited with its digest
kept is L0; a JSON array record is L2; a record with duplicate member names is
still refused; an unlifted line whose own class is the declaration class does
not grade L2. The adapter in that directory now sets `"bind_only"`; its
fourteen trails grade as before.


## EXT-035 — a log with a record deleted graded the same as the honest one

Raised by the fixtures contributed in #38 (ogasurfproject-jpg, JIDEC ledger),
case F8, which was asked for in the maintainer's review of that PR. Entry 420
of a 424-entry export is removed, entries 421 to 424 are re-linked keeping
their `n`, and the end marker is re-derived. `conformance.py` 1.4.9-draft gave
that file and the honest export **byte-identical reports**: structural L1,
VLC-L1-1 and VLC-L1-3 ok. Reproduced by the maintainer on the contributed
files before any change.

The checker followed the specification. VLC-L1 is about links, the adapter
declared no ordinal, and a gap in a producer's numbering is VLC-L2's subject —
which this ledger does not reach. So nothing was mis-graded against the text.
But a reader shown "L1" for a log that visibly skips from 419 to 421 has been
told less than the evidence says.

Fixed with an opt-in key, `integrity.ordinal`, in 1.4.10-draft. Where the
adapter declares the producer's record number, the walk reads it with the
links.

**The limit, which matters more than the fix.** A removal with the survivors
renumbered leaves a clean chain and a clean sequence and passes. The ordinal
walk catches a careless forgery and honest corruption, not a careful one. Only
a head held independently from after the removal catches both; against the
genuine head the renumbered file fails VLC-L1-1. The report says this on every
pass, and the self-test asserts that the renumbered file passes, so the
sentence cannot be dropped without a red suite.

Controls in `examples/third-party/ordinal-walk/`, built from
`jidec-ledger-chained-n65.jsonl` with the ledger's recipe (checked first
against the honest bytes): removed-and-numbering-kept fails; delivered-twice
fails; removed-and-renumbered passes, and fails against the held head; the
same files under the adapter with no ordinal declared grade L1 as before; an
ordinal outside `hash_fields` is refused as an adapter error.

Not ported to the live checker (`worker/core.mjs`): no adapter the live
endpoint serves declares an ordinal, and the parity sweep (300 pairs) agrees
with the reference as before. The port is due when a served adapter uses the
key, as with the windowed mode in 1.4.6-draft.

### EXT-035 — closed in the sensor, 2026-12-03

The same defect was in the reference implementation. The sentinel's records
carried no position, and its chain is unkeyed, so a captured journal with one
record removed, every later hash re-derived and HEAD's counts rewritten
verified as honest: confirmed by experiment on `kernel-witness` output before
any change, under both the sensor's own verifier and this checker (L4 / L5).

The sensor now numbers every chained record (`"seq"`, from 1, inside the
chained text; octa-sentinel `5cf116f`). The four reference journals and both
agent transcripts were re-captured with it and replace the old ones; the
originals are in `examples/reference-impl/pre-EXT-035/`, byte for byte, graded
by `adapters/observer-unnumbered.json`. `adapters/observer.json` declares the
ordinal.

| Journal | pre-EXT-035 capture | re-capture, numbered |
|---|---|---|
| kernel-witness-L5 | L4 / L5 (85 events) | **L4 / L5** (300 events, 0 lost) |
| kernel-witness-with-loss-L5 | L4 / L5 (60 delivered, 1,832 lost) | **L4 / L5** (18 delivered, 1,944 declared lost in-chain) |
| kernel-witness-honest-session | accepted under `--require-agreement` | accepted under `--require-agreement` |
| kernel-witness-spoofed-session | substitution signature raised | substitution signature raised |
| one record removed, chain and HEAD re-derived | **L4 / L5** | **L0** |

**Added 2026-12-06: how those re-captures were made, and what replaces them.**
The re-captures in the right-hand column were made by hand in a working
session on 2026-12-03, not on a GitHub-hosted runner as the 2026-09-21
captures had been. This file did not say so. They are kept byte for byte in
`examples/reference-impl/hand-capture-2026-12-03/` and still grade L4 / L5.

The reference journals are now captures from a GitHub-hosted Ubuntu 24.04
runner (octa-sentinel workflow run 47643035455, 2026-12-06, sensor tree
`459e5028`; `examples/reference-impl/PROVENANCE-2026-12-06.txt`, hashes in
`SHA256SUMS-2026-12-06`). The capture job held a read-only token; a second job
committed the files. Nothing was edited after capture.

| Journal | hand capture, 2026-12-03 | hosted runner, 2026-12-06 |
|---|---|---|
| kernel-witness-L5 | L4 / L5 (300 events, 0 lost) | **L4 / L5** (306 events, 0 lost) |
| kernel-witness-with-loss-L5 | L4 / L5 (18 delivered, 1,944 lost) | **L4 / L5** (3,370 delivered, 11,579 declared lost in-chain) |
| kernel-witness-honest-session | accepted under `--require-agreement` | accepted under `--require-agreement` |
| kernel-witness-spoofed-session | substitution signature raised | substitution signature raised |

The sensor repository is private, so the run itself cannot be inspected from
outside; what can be checked here is that the files match the published
hashes and grade as stated. The journals carry the runner's file paths
(`/usr/lib/...`, `/home/runner/work/...`), process ids and session ids, and no
credentials or hostnames; they were scanned before publication.

Two things this does not change. A removal that also renumbers the survivors
still passes, on these journals as on any other; the self-test asserts it.
And these captures were made by running the re-capture workflow's steps by
hand in the maintainer's session sandbox (Linux 6.18, root, tracefs, a cleared
environment so no session-specific path is journaled), not on a
GitHub-hosted runner as on 2026-09-21: the session could not dispatch the
workflow. Re-running `sensor-capture.yml` there would restore that property.

The live checker now implements the ordinal walk, because a served adapter
declares it; the parity sweep agrees on every served pair.

## EXT-036 — a head held when the log was shorter could not be used (issue 37)

Raised by Toshikatsu Oga, operator of the JIDEC ledger. Two public logs hold
each other's heads: invinoveritas signs the JIDEC end marker and publishes it,
and JIDEC keeps invinoveritas's signed heads as ledger entries. Each side's
held value is older than the other side's current export. `--expect-head`
takes only the final head, so those values could be checked only by cutting the
export at the held length by hand, as was done at n 65 in #22. `merkle-tlog`
had no such gap: `--expect-root` takes a root held at an earlier tree size.

Closed in 1.4.12-draft with `--expect-prefix-head HEX[@N]`. The contributor
supplied the acceptance test before the option existed: 13 cases over six
exports (PR 38), including the two limits asked for in review, a rewrite after
the held length (P4) and a removal with the survivors renumbered (P5), both of
which must PASS the anchor with the limit stated. All 13 give the expected
verdict, matched length and ranges under `jidec-ledger-chained-ordinal`; under
`jidec-ledger-chained` the same, except the removal that keeps its numbering
(F8), which only an adapter declaring the ordinal can fail.

**Added 2026-12-06 (1.4.16-draft).** The option also takes `HEX#K`, the entry
number the value was held at, read from the adapter's declared ordinal or from
`--entry-field`. It removes the subtraction that made an entry number passed
as a length fail with a misleading reason in review. A number the hash does
not cover only locates the record, and the report says so. The contributed
fixtures and their expected results are unchanged; the new cases are in
`examples/prefix_entry_cases.py`.

Rebuilding an end marker at an earlier length needs to know which of its
fields move with the length. The checker takes that from the adapter where it
is declared and otherwise from the delivered log. Reading the recipe from the
log is safe here for one reason, stated in the code: the result is compared
with a SHA-256 the verifier brought, so a wrong reading can only fail to
match, never match falsely.

Not decided here, and still VLC-1's call: whether a second public log counts
as "obtained independently of the log". The option checks arithmetic. Where
the value came from is the verifier's assertion, as with `--expect-head`.

Not ported to the live checker.

### EXT-036 — the other direction, 2026-12-04

PR 39 supplied the reverse case: invinoveritas's ledger against its own signed
head for entry 281, as the JIDEC ledger holds it in entry 423. Nine cases, all
as stated under 1.4.12-draft, now in the self-test. Verified independently:
the chain recomputes over 264 rows; the Nostr event's id and BIP-340 signature
verify; and the JIDEC entry that holds the event has the same claim hash as
entry 423 of the JIDEC export merged from PR 38, so the two directions are
bound to each other inside this repository.

Two things that review surfaced.

**These exports grade L0.** The rows carry no end marker, so VLC-L1-3 fails
with or without the option. The prefix verdict is VLC-L1-1's alone. An anchor
that holds is not a level.

**N is a count of records, and that is easy to get wrong.** This chain starts
at entry 40, so the head at entry 281 is the head at length 242. Passing 281
failed with "rewritten at or below the held length, or it is a different log",
which is false and sends the reader the wrong way. It still fails; the message
now adds where the value does match and that N is a count, not an entry
number. Taking an entry number directly, where an adapter declares the field,
is left open.

## EXT-037 — a declaration outside the hash was reported as bound

Found by the maintainer on 2026-12-05 while building the L2 adapter promised
to the invinoveritas ledger's operator on PR 3. Not externally reported; filed
here because it concerns a third party's chain type and was disclosed to them
on that thread the same day.

`sha256-hex-join` hashes the previous head and one field, the content digest:
`head_hash = sha256(content_hash + "|" + prev_head_hash)`. A window
declaration's interval and counts, written on the export line, are covered by
nothing. VLC-L2-3 asks whether the declaration is integrity-bound, and in
windowed mode the test was that each declaration record carries a hash. Under
this mechanism every record does, so the requirement passed with the counts
unbound.

**No wrong level was issued.** No adapter combined this mechanism with
windowed declarations, and a separate rule (every interior record must be the
link class, because the class is unhashed too) already refused such a log at
VLC-L1-1. The pass was unearned all the same, and it would have become a wrong
L2 the day that rule was relaxed.

Closed in 1.4.13-draft, in two parts.

- VLC-L2-3 now fails under this mechanism unless the interval and counts are
  read from the bound record. The failure names the fields read from the line.
- Record binding is defined for this mechanism when the digest field is the
  content field. The ledger's published recipe makes that possible without any
  change to its chain: `content_hash` is the SHA-256 of
  `json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))`,
  so an export that carries that string lets the checker verify the bytes and
  read the declaration from them.

A correction to what was first posted on PR 3: that comment said the operator
would need to publish the recipe or carry the bytes. The recipe is already
published in `chain_spec`; the bytes can be added by whoever builds the export.
The only thing that has to come from the operator is the checkpoint entry
itself.

Worked example, synthetic and not endorsed by the operator:
`examples/third-party/invinoveritas-l2-record-bound-synthetic/`, ten cases,
in the self-test. Honest two-window and honest-with-tail reach structural L2;
an undercounted window, an in-window removal and a tail gap do not; changed
checkpoint bytes are refused at the binding; counts written only on the line
fail; the same chain exported without bytes grades L1 as it does today.

**The numbering, closed the same day.** As first written the adapter read the
entry number from the export line, which the hash does not cover, and said so.
The operator replied on PR 3 within the hour: every chained entry's record has
an `entry` member, covered by `content_hash`, equal to the entry number
(checked by them at entries 40, 45, 100 and 300). The adapter now reads
`@record.entry`. A tenth case changes every line's number and leaves the
records alone; the grade does not move. The operator also accepted the
proposed schema name and field names. On the log alone the whole file is still
re-derivable, as at L1.

---

## EXT-038 — the first record's other fields were unbound, and a report field said more than the bytes

Reported by **Justin Dobson** (sebbi.pro) on 2026-12-16, grading the first live OCTA day (15 December 2026) with
a reader of his own, written from the adapters and SPEC.md at 22c1404 and not from this checker. Credited with
his permission given on the thread. Four findings and one minor point; how each is taken up:

1. **The first record is only partly bound.** Under root kind `field_of_first_record` with the OCTA adapters,
   the chain covers `policy_digest` alone. `day`, `started_at`, `producer` (and `class`) on line 0 can be edited
   and the log still passes on its own; the checker skips line 0 the same way. An anchored export hash catches
   it. Closed in the checker in 1.4.18-draft: advisory VLC-ADV-1 under `--report-v2` names those fields, and
   a new root kind, `canonical_first_record`, roots a chain in the SHA-256 of the whole first record. The OCTA
   edge and witness gain an opt-in v2 chain built that way (moore-labs, merged 16 Dec), graded with the new v2
   adapters; editing any field of a v2 EPOCH_START fails VLC-L1-1 (`examples/octa-chain-v2/`). v1 days stay
   readable as they were. Merged and switched on the same day: 17 December is the first v2 day, office and
   site logs both.
2. **Silence is not anchored.** A day with no traffic left no anchor line, so it could not be told apart from
   a day whose logs were held back. The nightly anchor jobs now write a line for a day the witness reports
   as absent (HTTP 404 at a stated time). A signed empty day from the witness itself is to follow.
3. **`level_demonstrated` said more than the bytes.** The live grades recorded `level_demonstrated: 5` with
   0 of 16 attested requirements evidenced. VLC-V-4 already says L5 is not shown by bytes. The field is kept
   for compatibility. `--report-v2` adds `level_shown_by_bytes` and a sentence in the report saying what
   `level_demonstrated` is, and the live anchor jobs now grade with it.
4. **One holder of every pen.** Edge, witness and anchor repository are one operator's. Justin timestamped
   both 15 December heads into Bitcoin through the sebbi.pro notary; the nightly anchor job now also
   requests OpenTimestamps proofs of each day's heads.

Minor: the witness record of an unauthenticated (401) request carries an actor name that the request body
claimed and nothing verified. New witness records mark it as claimed (`actor_basis`; moore-labs, merged 16 Dec). The same day the witness also
gained its own Ed25519 pen, generated inside its own storage: `GET /v1/witness/statement/<day>` signs what it
serves for any day, absence included, so a quiet day is the witness's first-party claim
(`tools/verify_witness_statement.py` re-checks one; finding 4 follow-through).
