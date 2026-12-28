# VLC-1 — Verifiable Completeness for AI System Logs

**A vendor-neutral specification and conformance scheme.**

| | |
|---|---|
| Document | VLC-1 |
| Version | 1.4.23-draft |
| Date | 2026-09-12 |
| Revision history | Annex F |
| Status | Draft for public comment. Free to implement, free to cite, no licence required. |
| Reference implementation | a kernel sensor, not distributed here (see Annex C — declared conflict of interest, and `ACCESS.md`) |
| Conformance checker | `conformance.py`, adapter-driven, reporting a structural and an attested level (§8.4) |

---

## 0. Why this document exists

Every logging standard now in preparation for the EU AI Act specifies **what to
log**. None of them specifies **how a reader knows the log is all of it**.

- **prEN 18229-1** (CEN-CENELEC JTC 21, *AI trustworthiness framework — Part 1:
  Logging*) goes further than vocabulary, and the May 2026 enquiry draft has now
  been read in full for this entry. **3.2.9** defines integrity as the property
  of accuracy and completeness, borrowing ISO/IEC 27000:2018, 3.36. **5.2.1**
  requires the technical capability to record events automatically across the
  life cycle. **5.2.2 c)** requires the provider to ensure that logged
  information has the detail and completeness needed for regulatory
  requirements. **So completeness is required.** What is absent is any
  **mechanism**: nothing by which a reader holding the delivered log can
  distinguish undeclared transport loss from a genuinely uneventful interval. A
  full-text search returns no occurrence of *discard*, *drop*, *loss*,
  *overflow*, *buffer* or *capacity*; the nearest provision, **6.2.1 c) 3)**,
  puts a retention and deletion policy in the instructions for use. Coverage is
  the same shape: **6.2.1 a)** requires a description of what the system logs
  and places it in the instructions for use rather than in the log, where it is
  not bound to the artefact it describes. Clause numbers and paraphrase only —
  the consulted copy is single-user licensed and no draft text is reproduced
  here.
- **ISO/IEC FDIS 24970** (AI system logging) specifies event content and the
  documentation burden. The committee draft reviewed contains no requirement for
  completeness *verification*, dropped-event detection, buffer-overflow handling
  or gap accounting.
- **EU AI Act Article 12** requires automatic recording of events "throughout the
  lifetime" of a high-risk system, and Article 19 requires those logs be kept.
  Neither article, nor the recitals, defines the evidentiary property that makes
  a retained log worth anything: that its silence means nothing happened.

The consequence is a specific, demonstrable failure. **An evidence export
covering a two-hour outage, during which the logging path dropped every record,
is byte-for-byte indistinguishable from an export covering a quiet afternoon.**
Both are complete-looking. Both verify. One is worthless and nothing in it says
so.

**Scope of that claim, corrected 2026-09-13.** The failure above is stated for
**transport loss** — the logging path discarded records while the producer
continued to run and could therefore account for the gap. Where the **producer
itself** failed, no records are produced, no loss is declared, and there is
nothing for loss accounting to be absent from: a log truncated to a suffix and
renumbered closes the completeness identity and is, to a checker, the same
object as an honest one. L2 has no power against this case. It is addressed at
**L3i** (§3.3i), which requires coverage to be declared over an interval whose
every tick is witnessed by an attestor the producer does not control. See
`CORRIGENDUM-2026-09-13-01.md`, finding EXT-002, reported by Shahab K., and
`proofs/sentinel_interval.v`, theorem `producer_death_is_invisible`. That
development was cited here for two weeks **without being in the repository**
and was recovered on 2026-09-27 (EXT-019). It proves that a checker's verdict
on a renumbered truncation is *equal* to its verdict on the renumbered whole,
for an arbitrary log and an arbitrary truncation point. It covers tick
**presence** only: the EXT-018 attacks turn on the binding of a tick to a chain
position, which is not modelled, and are covered by executable cases in
`examples/l3i_cases.py`.

Tamper-evidence does not fix this. A hash chain proves that the records you were
given were not altered. It says nothing about the records you were not given. The
industry has converged on tamper-evidence and stopped, because tamper-evidence is
the property that is easy to name and easy to sell.

This document specifies the missing property, in testable terms, across **six
conformance levels, L0 to L5** — five substantive assurance increments above
recorded-only L0 — such that:

- a producer can state which level it meets, and be checked;
- an auditor can ask one question with a machine-checkable answer;
- a regulator can reference a level rather than a vendor.

It is written so that its normative clauses can be lifted into prEN 18229-1,
ISO/IEC 24970, or a national profile of either, with attribution but without
permission.

---

## 1. Scope

This document specifies requirements for demonstrating the **completeness** of
logs produced by AI systems, and a conformance scheme of **six levels, L0 to
L5**.

It applies to any log offered as evidence about the behaviour of an AI system,
regardless of where in the stack the log is produced — application SDK,
inference gateway, orchestration framework, operating-system kernel, or
hardware root of trust.

It is **transport-neutral, format-neutral and mechanism-neutral**. It does not
require a hash chain, a particular serialisation, kernel instrumentation, or any
named product. It specifies properties and the evidence that demonstrates them.

### 1.1 Out of scope

- What events should be logged. That is ISO/IEC 24970's subject and this
  document does not duplicate it.
- Retention periods, access control, privacy, and redaction.
- Correctness of the decisions recorded. A complete log of wrong decisions is
  complete.
- Availability of the logged system.

### 1.2 Relationship to existing work

This document is intended to be **additive**. A producer conforming to ISO/IEC
24970 for event content and to VLC-1 Level 3 for completeness makes a claim no
current standard lets it make, and an assessor can check both independently.

---

## 2. Terms and definitions

**2.1 producer** — the component that observes events and emits records. The
producer's boundary is the point past which an unobserved event is permanently
unrecoverable.

**2.2 observation surface** — the enumerable set of event sources to which the
producer is attached. Examples: the set of SDK call sites that are instrumented;
the set of HTTP routes a proxy terminates; the set of syscalls a kernel probe is
attached to; the set of model endpoints routed through a gateway.

**2.3 event** — an occurrence at a source within the observation surface which
the producer's configuration requires to be recorded.

**2.4 record** — the serialised representation of one event, or of one
completeness annotation (2.7, 2.8).

**2.5 transport** — everything between the producer emitting a record and that
record reaching durable storage. Ring buffers, queues, network hops, agents,
files, object stores.

**2.6 delivered set** — the records a verifier actually receives, in the
sequence received.

**2.7 loss declaration** — a record, inside the delivered set, that asserts that
a stated number of records were produced and not delivered, and that is itself
subject to the integrity requirements of the level claimed.

**2.8 coverage declaration** — a record, inside the delivered set, that
enumerates the observation surface at the time of recording: which sources were
attached, which were not, and which are excluded by design.

**2.9 verifier** — a party that reads only the delivered set and any public
parameters, and who is not assumed to trust the producer.

**2.10 completeness identity** — an equation over quantities present in the
delivered set whose satisfaction is a necessary condition for no undeclared
loss. See 5.2.

**2.11 policy** — the decision rules in force at the time an event was
processed, where the record asserts a decision.

**2.12 silence** — the absence of a record about a source over an interval. The
central question of this document is what a verifier is entitled to conclude
from silence.

---

## 3. Threat model

Requirements are stated against an adversary with the following capabilities. A
level's requirements are meaningful only against the threats listed for it.

| ID | Capability | Refused at |
|---|---|---|
| **T1** | Alter, reorder, insert or remove records in storage or in transit after delivery. | L1 |
| **T2** | Truncate the log at an arbitrary point. | L1 |
| **T3** | Cause the transport to discard records — by inducing load, filling a buffer, partitioning a network, or restarting an agent — during an interval of the adversary's choosing. | L2 |
| **T4** | Cause the producer to be detached from a source, or arrange for activity to occur at a source outside the observation surface, so that no event is produced and therefore nothing is lost. | L3 |
| **T5** | Change the policy after the fact, so that recorded decisions are read under rules other than the ones that produced them. | L4 |
| **T6** | Compromise, or simply control, the producer itself and emit records that satisfy every requirement below while describing behaviour that did not occur. | **L5**, partially — see 7A and 9.1 |

**T6 was out of scope in the first draft of this document and is not any more.**
In August 2026 METR published an investigation into an incident involving roughly
1,200 agents, reporting that at least 96 of the ~1,300 transcripts it reviewed
show clear evidence of spoofed tool calls — an agent issuing one command while
reporting another. METR qualifies the finding: the spoofing it noticed was
*"obvious small-scale tests"*, and *"more sophisticated or extensive spoofing may
have been harder to detect by design"*. It estimates it captured *"a bit over
90% of the agent activity"*. This is an existence proof rather than a prevalence
estimate, and an existence proof is sufficient: a threat that has been observed
is not a residual.

**T4 is the threat this document exists to name.** It is invisible to every
integrity mechanism and to every loss-accounting mechanism, because it produces
no loss: an event that was never observed generates no record to drop, and every
identity closes perfectly. A log that is complete with respect to what the
producer saw, while the producer saw a fraction of what happened, is the failure
mode that no current standard asks about.

---

## 4. Level 1 — Tamper-evident

> *A verifier holding a root or head published independently of the log can
> detect any modification of the delivered set. A verifier holding only the log
> can confirm that the chain is internally consistent, and nothing stronger.*

**VLC-L1-1** The producer SHALL bind each record to its predecessors such that
altering, reordering, inserting or removing any record is detectable by a
verifier holding only the delivered set and a published root or public key.

**VLC-L1-2** The binding mechanism SHALL be documented and independently
recomputable without vendor-supplied software.

**VLC-L1-3** The log SHALL carry an end marker asserting the final value of the
binding, so that truncation of the tail is detectable.

**VLC-L1-4** The producer SHALL document the collision resistance and the
lifetime of the primitive used.

**Test.** Given a conforming log, a verifier recomputes the binding end-to-end
and accepts. The verifier then mutates one byte of one record and MUST reject;
removes one interior record and MUST reject; truncates the final record and MUST
reject. A producer whose log survives any of these three does not meet L1.

**What L1 does not give you.** Resistance to a complete rewrite, on the log
alone. Anyone who can recompute the binding -- for a keyless hash chain, anyone
-- can alter a record, re-derive every later link and the end marker, and
deliver a log that verifies. The three mutations in the test above are refused
because they do *not* recompute the chain. A rewrite that does is detectable
only against a root or head the verifier obtained independently of the log,
which is what VLC-L1-1's "published root" is for. *(Clarified by Corrigendum 3;
the requirement is unchanged, the summary overstated it.)*

The reference checker accepts that independently held value directly:
`--expect-root` for the chain root, `--expect-head` for the final head. Given
either, a re-rooted or rewritten log that is internally consistent fails
VLC-L1-1, and the report records that the anchor was supplied from outside the
log. *(Added with EXT-017.)*

### 4.1 Integrity mechanisms the reference checker recomputes

*Draft text, added in 1.4.3-draft. It adds no requirement to VLC-L1-1..4; it
states how a verifier decides them for the mechanisms listed.*

Clause 4 is mechanism-neutral. The reference checker recomputes the binding
only for the mechanisms an adapter can name in `integrity.mechanism`; a log
whose binding is none of them scores as `none`, which is a limit of the
checker, not a finding about the log.

- **Hash chains**: `sha256-chain-prefix`, `sha256-chain-canonical`,
  `sha256-prev-raw`, `sha256-prev-field`, `sha256-canonical-fields`. Each
  record's hash covers its predecessor's; the end marker names the final head.
- **`merkle-tlog`** *(added in 1.4.3-draft, Corrigendum 7, EXT-026; draft)*: an
  RFC 6962 (RFC 9162 §2.1) Merkle tree over the entries, closed by a checkpoint
  in the shape of C2SP `tlog-checkpoint`, as Trillian Tessera and Sigstore's
  Rekor v2 publish over C2SP `tlog-tiles`. In log order, the leaf hash of each
  entry is SHA-256(0x00 ‖ entry bytes, as the adapter defines them) and each
  interior node SHA-256(0x01 ‖ left ‖ right), the split at the largest power
  of two smaller than the number of leaves (RFC 6962 §2.1). The checkpoint is
  the last record and is the VLC-L1-3 end marker: the verifier SHALL recompute
  the root over every delivered entry and SHALL reject unless the checkpoint's
  tree size equals the number of entries and its root equals the recomputed
  root; every record before it SHALL be an entry, and where the adapter maps an
  index field, each entry's index SHALL equal its leaf position. Removing,
  altering, inserting, reordering or truncating any entry therefore fails
  VLC-L1-1 structurally. A field that a later requirement reads SHALL be one
  the tree or the checkpoint binds, or VLC-L1-1 fails as unanchored.

  *Anchors.* `--expect-head` is the root of a checkpoint held independently of
  the log for the delivered tree size: the recomputed root SHALL equal it.
  `--expect-root` is the root of a checkpoint held for an earlier tree size:
  some prefix of the delivered entries SHALL produce it, so the log was
  extended, not rewritten or truncated below that size, since the checkpoint
  was taken. This is the role a consistency proof plays; the checker recomputes
  the prefix root instead of reading a proof.

  *Signature.* Where the checkpoint is a C2SP `signed-note` and the adapter
  supplies the log's verifier key, the verifier SHALL verify the note's Ed25519
  signature (RFC 8032) over the note text and SHALL reject when it does not
  verify, when no signature line is by that key, or when the checkpoint's
  fields differ from the note's. Where the adapter supplies no key, the report
  SHALL state that signature verification was not performed, and nothing is
  credited for it. A key that is not an Ed25519 signed-note verifier key is an
  adapter error, not a verdict. A verified signature binds the checkpoint to the key, not
  to anyone independent of the log's operator: a rewrite by the key holder is
  detectable only against a checkpoint held by someone else, exactly as for a
  chain (and independence remains a VLC-L5-1 question).

- **`sha256-chain-jcs-nested`** *(added in 1.4.5-draft; draft; written for the
  halo-record Runtime Record family, offered upstream in bkuan001/halo-record#15)*:
  RFC 8785 (JSON Canonicalization Scheme) with SHA-256, the hash at a nested
  path the adapter maps as `hash_field` (for example `integrity.hash`) and the
  predecessor link CARRIED inside the hashed body at `prev_field` (for example
  `integrity.prev_hash`). A record's binding is SHA-256 over the RFC 8785
  serialization of the record with its `hash_field` member removed, exactly as
  delivered; separately, the carried `prev_field` value SHALL equal the
  recomputed predecessor binding (the EXT-013 link rule), so an edited link and
  an edited body both break VLC-L1-1. The root is the adapter's constant
  (halo-record: 64 zeros). The checker guarantees RFC 8785 equality only on
  the guarded subset -- integers within +/-(2^53-1), no other numbers, object
  keys with no character above U+FFFF -- and SHALL treat a record outside it
  as carrying no recomputable binding rather than risk a wrong grade;
  producers in this family refuse to seal such values themselves.

- **`sha256-cbor-fields`** *(added in 1.4.14-draft; draft; written for
  tegmentum/secure-log, captured 2026-12-06; adds no requirement)*:
  `sha256-canonical-fields` with a different serialization. A record's binding
  is SHA-256 over one deterministic CBOR array (RFC 8949 section 4.2.1:
  definite length, shortest-form arguments) holding the adapter's declared
  `hash_fields` IN THE DECLARED ORDER, the predecessor link among them, each
  encoded by the type the adapter declares for it in `integrity.cbor_types`:
  `uint` (a JSON integer from 0 to 2^64-1, CBOR major type 0), `text` (a JSON
  string, major type 3, UTF-8) or `bytes-hex` (a JSON string of lower-case
  hexadecimal, encoded as the byte string it names, major type 2). The carried
  `prev_field` value SHALL equal the recomputed predecessor binding (the
  EXT-013 link rule), and the `sha256-canonical-fields` preconditions apply
  unchanged: the link field is among `hash_fields`, the hash field is not, and
  every field a later requirement reads is covered. An array is positional, so
  a record that lacks a declared field, or carries a value outside its declared
  type, SHALL be treated as carrying no recomputable binding rather than be
  encoded by a guess; the checker encodes no floats, negative integers, maps,
  tags or indefinite lengths. A producer's signed checkpoint that names the
  head but is not itself a link in the chain is declared as an end marker with
  `self_bound: false`. *(1.4.15-draft; adds no requirement)* The adapter MAY
  further declare it a `signed_checkpoint`: the fields of the signed message in
  order with their types, which of them the producer takes from the last entry
  the checkpoint covers, which are constants, the signature field, and the
  Ed25519 public key. The checker then rebuilds the message as SHA-256 over
  the same deterministic CBOR array and verifies the signature under THE
  ADAPTER'S key, never one the log carries. Where the checkpoint states the
  range of ordinals it covers, that range SHALL end at the last delivered entry
  with no entry in it missing; where it states a Merkle root, the root is
  recomputed over those entries' hashes (pairs as SHA-256(left || right), an odd
  node promoted unchanged). A checkpoint that verifies establishes VLC-L1-3 as a
  signed tree head does under `merkle-tlog`: dropping records from the tail and
  rewriting the checkpoint needs the signing key. A declared signed checkpoint
  that does not verify fails VLC-L1-3 even against a supplied head. A count is
  still not read from such a marker for VLC-L2-1, and who holds the key is
  VLC-L5's question. Without `signed_checkpoint`, 1.4.14-draft behaviour is
  unchanged: VLC-L1-3 is established only against `--expect-head`.

- **`sha256-prev-jcs`** *(added in 1.4.17-draft; draft; written for the Agent
  Audit Trail, draft-sharif-agent-audit-trail-12; adds no requirement)*: a
  record carries no hash of its own. Each record's link field holds SHA-256 over
  the RFC 8785 (JCS) serialization of the WHOLE previous record, less the
  top-level members the adapter lists in `integrity.exclude_fields` (for AAT,
  `batch`); the first record's link SHALL be null. Unlike the guarded subset
  above, the checker serializes numbers as RFC 8785 section 3.2.2.3 requires
  (ECMAScript shortest round-trip form) and orders keys by UTF-16 code units; an
  integer beyond +/-(2^53-1), a non-finite number or a lone surrogate is not
  I-JSON and SHALL be treated as carrying no recomputable binding. Because no
  record binds itself, an end marker (`end_marker.where` names the field and
  value that make the final record the close, for AAT `action_detail.event` =
  `session_end`) is never self-bound: VLC-L1-3 is established only against a
  head supplied independently of the log (`--expect-head`, the hash of the
  final record computed the same way), and `--expect-root` and
  `--expect-prefix-head` are refused. An optional `integrity.tombstone`
  declares a record that replaces an erased one in place and carries the erased
  record's hash in `hash_field`; the walk continues through that carried hash,
  names each tombstone in the report, and states that neither the erased content
  nor the tombstone's own content is checked. The checker does not verify the
  producer's signatures, Merkle batch anchors or `session_hash` under this
  mechanism. Cases: `examples/aat_prev_jcs_cases.py`.

- **A head held at an earlier length** *(added in 1.4.12-draft, issue 37; draft;
  adds no requirement)*: VLC-L1-1 detects a rewrite only against a root or head
  held independently of the log. Under `merkle-tlog` a root held at an earlier
  tree size may be supplied. The hash-chain mechanisms accepted only the final
  head, so a head a peer held when the log was shorter could be used only
  against an export cut at that length by hand. A verifier MAY now supply such
  a value with its length. The running head after exactly that many records
  SHALL equal it; or, where the adapter's end marker is bound by the chain, the
  end marker as it stood after that many records, rebuilt by the adapter's own
  recipe. Without a length, some prefix SHALL produce it and the report SHALL
  name the length. Otherwise VLC-L1-1 fails, naming which: no prefix produces
  the value, or the export is shorter than the held length.
  **What this does not establish.** The held value anchors the records up to
  its length and nothing after. Later records remain chain-consistent and
  bound only by the log's own end marker, and the report SHALL say so. A
  rewrite, a removal or an insertion after the held length is invisible to it.

- **Declared ordinal, `integrity.ordinal`** *(added in 1.4.10-draft, EXT-035;
  draft; opt-in; adds no requirement to VLC-L1-1..4)*: a chain whose every link
  recomputes can still have lost a record. Remove one, re-derive the later
  links and the end marker, leave the survivors' numbers as issued, and no
  hash is wrong. Where the producer numbers its records and the adapter
  declares that number (`field`, `start`, default 1, and optionally
  `end_marker_field`), the verifier SHALL read it during the same walk: each
  record's value SHALL be a JSON integer one greater than its predecessor's,
  and a declared marker value SHALL equal the last record's, or VLC-L1-1
  fails. The field SHALL be one the binding covers; under
  `sha256-canonical-fields` it SHALL be in `hash_fields`, and the form is not
  available under `sha256-hex-join`, whose hash covers a digest only.
  *(added in 1.4.19-draft, EXT-039; draft; opt-in)*: a mixed-class chain may
  number one class of record — the events — and frame it with records that
  carry no ordinal (a coverage declaration, a policy note, the end marker).
  Where the adapter declares `where` (`{"field": f, "equals": v}`, and nothing
  else), the verifier SHALL read the ordinal only on records whose `f` equals
  `v`, under the rules above unchanged; a declared `end_marker_field` value
  SHALL equal the last such record's ordinal. The ordinal remains bound by the
  chain exactly as above, because it is read from the same hashed record text.
  **What this does not establish.** A removal with the survivors renumbered
  leaves no gap and passes. The walk detects careless tampering and honest
  corruption; a rewrite of anything after an independently held value is
  detectable only against a value held from after it. The report SHALL say
  so whenever the walk passes. An adapter that does not declare an ordinal
  grades exactly as in 1.4.9-draft; a gap in a producer's numbering there
  remains what it was, a matter for VLC-L2.

- **`sha256-hex-join`** *(added in 1.4.4-draft, Corrigendum 8, EXT-027; draft;
  contributed in #17)*: a chain over a per-record digest the log already carries.
  Each record's hash is SHA-256 of the record's `content_field` value, the
  adapter's `separator`, and the lower-case hex of the previous head, as UTF-8
  text; the root is the adapter's constant. A `content_field` value that is not
  64 lower-case hex characters SHALL make the record unrecomputable. Where the
  adapter maps `prev_field`, it SHALL equal the recomputed predecessor head.
  Because the hash covers the digest only, the record class is outside the
  binding: with a class field mapped, every record before the end marker SHALL
  carry the adapter's `link_class`, and only the final record MAY carry the
  end-marker class, or VLC-L1-1 fails. The verifier recomputes the chain over
  the delivered digests; whether each digest equals the hash of its full record
  is outside this check unless the records are delivered.

  *End marker in a JSON string.* Where `end_marker.content_json_field` is set,
  the marker's head is read from that member parsed as JSON, under the same
  rules as the log itself: a duplicate member name or a non-finite number makes
  the delivered set unreadable. The checker does not verify a signature over
  such a marker (a Nostr event, for one), so it is not self-bound and VLC-L1-3
  needs a head held outside the log (`--expect-head`).

L1 also says nothing about records that were never delivered.
A hash chain over 800 records is equally valid whether 800 or 8,000 were
produced. This is the level at which essentially all commercially available AI
audit logging currently stops.

---

## 5. Level 2 — Loss-accounted

> *A verifier can determine whether any record produced was not delivered, and
> by how many.*

**VLC-L2-1** The producer SHALL maintain a monotonic count, or an equivalent
ordinal, of records produced, independent of whether they were delivered.

**VLC-L2-2** When the producer or transport discards a record, the producer
SHALL emit a loss declaration (2.7) stating at minimum the number of records
lost and the interval or ordinal range in which the loss occurred.

**VLC-L2-3** A loss declaration SHALL be subject to the same integrity binding
as an event record, and SHALL NOT be removable without violating L1.

**VLC-L2-4** The producer SHALL declare, in the log, the behaviour of the
transport when its capacity is exhausted: whether it blocks, discards oldest,
discards newest, or discards silently. A producer that cannot detect discard
SHALL declare that it cannot, and SHALL NOT claim L2.

**VLC-L2-5** The delivered set SHALL satisfy a **completeness identity**:

```
  |delivered event records| + sum(loss declarations) == |records produced|
```

where `|records produced|` is derived from quantities in the delivered set
(final ordinal, sequence high-water mark, or an explicit produced count in the
end marker) and not supplied out of band.

A final ordinal or high-water mark SHALL be one the producer declares in the
delivered set, together with the ordinal at which the sequence starts. It SHALL
NOT be computed from the ordinals of the records that happened to arrive: that
quantity moves with the loss it is meant to measure, and cannot show records
lost from either end of the sequence. *(Clarified by Corrigendum 4, EXT-014.)*

The identity MAY be declared **per window**: the producer emits, inside a
record subject to L1 binding (a checkpoint), a declaration naming an ordinal
window `[from, to]` and the counts `{received, refused, lost}` for that
window, with `received = written-in-window + refused + lost` and the unit
being the bound record. The verifier closes each window against its own
count of bound records whose ordinal lies in the window, requires the
windows to tile the ordinal line from the declared start without gap or
overlap, and sums `received` over the declarations as `|records produced|`.
Records after the last declared window are reported as awaiting declaration
when their ordinals are contiguous; an ordinal gap there is undeclared loss.
Whether refusals are in scope is the adapter's declared boundary. *(Added in
1.4.6-draft, shaped with the first operator L2 adoption; reference checker
`loss.mode: "windowed_declaration"`.)*

**VLC-L2-6** Where the completeness identity does not close, the verifier SHALL
report the log as **not complete**, and SHALL NOT report it as merely
"integrity verified".

### 5.1 Note on implementability

L2 requires the producer to **count**, not to guarantee delivery. It is
achievable at any layer. An application-layer SDK meets L2 by attaching a
sequence number and emitting a `dropped: n` record when its queue sheds load.
Nothing here requires kernel instrumentation, and a claim that L2 is achievable
only below the application is wrong.

### 5.2 The attack L2 refuses that L1 does not

T3. The adversary generates load for two hours, the ring buffer overflows, 4,200
records are discarded. At L1 the remaining chain is valid and the export is
clean. At L2 the identity does not close, or a loss declaration in the chain says
`4200`, and the auditor's conclusion inverts: *this export cannot speak for that
interval.*

---

## 6. Level 3 — Coverage-declared

> *A verifier can distinguish "nothing happened at this source" from "this source
> was not being observed."*

> **Amended 2026-09-13 by Corrigendum 1, finding EXT-001 (Shahab K.).**
> VLC-L3-1 is split. **L3-1a** — a coverage declaration is present and
> well-formed — is **structural**: a verifier recomputes it from the delivered
> log. **L3-1b** — the declared surface is the surface actually observed — is
> **attested**, always, with no code path to structural. **VLC-L3-1(d)** is
> reclassified **attested** on the same grounds. VLC-V-3 forbids a supplied
> statement raising the structural level; the previous classification allowed
> exactly that, and was inconsistent with VLC-L3-4, which was already attested.

**VLC-L3-1** The producer SHALL enumerate its observation surface (2.2) in the
log, as a coverage declaration (2.8), naming:

  a) sources attached and delivering;
  b) sources the producer attempted to attach and could not, with a reason;
  c) sources within the producer's declared design scope that are deliberately
     not instrumented, with a reason;
  d) the criterion by which the enumeration is known to be exhaustive.

**VLC-L3-2** The coverage declaration SHALL be subject to the same integrity
binding as an event record.

**VLC-L3-3** A coverage declaration SHALL be emitted at the start of each
session or logging epoch, and again whenever the observation surface changes.

**VLC-L3-4** The producer SHALL be capable of demonstrating, by test, that
activity at each declared-attached source produces records, and that activity at
each declared-unattached source does not. The test SHALL fail in **both**
directions — a producer that declares a source it is not observing SHALL be
detected, and a producer observing a source it did not declare SHALL be
detected.

**VLC-L3-5** A coverage declaration SHALL NOT be counted as an event record when
evaluating the completeness identity of 5.2.

**VLC-L3-6** Where the observation surface is not enumerable — the producer
cannot state the set of sources it is or is not attached to — the producer SHALL
declare it as non-enumerable and SHALL NOT claim L3.

### 6.1 The attack L3 refuses that L2 does not

T4, and it is worth stating concretely because it is counter-intuitive.

A kernel sensor governs file opens by attaching a probe to `openat`. The
workload is updated and begins calling `openat2` instead. No probe is attached to
`openat2`. Therefore no decision is produced. Therefore nothing is lost.
Therefore **no loss declaration is emitted, and the L2 identity closes
perfectly.** The log is complete, tamper-evident, fully accounted — and half the
file opens in that session are not in it, with nothing marking their absence.

The same shape occurs at every layer: an SDK release adds a code path nobody
instrumented; a proxy terminates four routes and a fifth is added to the load
balancer; a gateway covers three model endpoints and a team stands up a fourth.
In each case the log is *correct* and the conclusion drawn from it is *false*,
and no integrity or accounting mechanism can reveal the difference. Only an
enumeration of what was being watched can.

This is the requirement absent from every current draft, and it is absent
because the failure has no symptom.

---

## 7. Level 4 — Policy-bound

> *A verifier can determine the exact rules under which each recorded decision
> was made.*

Applies to logs whose records assert a decision, classification, allow/deny,
score threshold or other policy-dependent verdict. Logs that record only
observations may claim L3 as their terminal level and SHALL state so.

**VLC-L4-1** The producer SHALL bind the log to a digest of the exact policy in
force, such that re-rooting the log under a different policy is detectable.

**VLC-L4-2** A change of policy during a session SHALL itself be a record in the
log, carrying the digests before and after.

**VLC-L4-3** The policy corresponding to a digest SHALL be retrievable and
independently re-evaluable. A verifier SHALL be able to replay a recorded input
against the recorded policy and obtain the recorded verdict.

**VLC-L4-4** Where the decision function is not deterministic or not replayable,
the producer SHALL declare this and SHALL NOT claim L4.

### 7.1 The attack L4 refuses that L3 does not

T5. The log is complete and its coverage is declared. Every record says `ALLOW`.
Six months later the assessor asks what `ALLOW` meant. The policy file on disk is
the current one. There is no evidence the recorded `ALLOW`s were computed under
it, and a permissive rule introduced after the incident is indistinguishable from
one that was always there. The verdicts have been silently reinterpreted.

---

## 7A. Level 5 — Independently witnessed

> *The record was not written by the thing it describes.*

Levels 1 to 4 are properties of a log. This one is a property of **who wrote
it**, and no amount of care with the records substitutes for it.

An agent's tool-call transcript, an SDK trace, a framework hook and an in-process
logger are all written by, or beside, the process being audited. Signing such a
record proves that nobody *else* edited it. It cannot establish that the process
wrote down what it did, because the record and the behaviour have the same
author. `no_check_on_the_self_report_can_see_substitution` in
`proofs/sentinel_completeness.v` states this at full strength: for any two
behaviours and any self-report, **every** function of the self-report returns the
same answer. The quantifier is the whole content.

**VLC-L5-1 (independence)** The producer shall lie outside the control of the
process or processes whose behaviour it records: the audited process shall not be
able to write, delete, suppress or reorder the producer's records, nor detach the
producer, without that being itself recorded or prevented.

**VLC-L5-2 (declared boundary)** The provider shall state the trust boundary
between producer and audited process, and what an audited process with full
control of its own execution context could still do to the record.

**VLC-L5-3 (reconciliation)** Where a self-reported record exists for the same
interval, the log shall be reconcilable against it over a **declared
reconciliation scope**, and the reconciliation shall report **both**
directions — actions claimed and not witnessed, and actions witnessed and not
claimed. Reporting only one direction detects only half of a substitution.

**VLC-L5-4 (the witness's own standing)** The conformance level of the witnessing
log shall be stated, and a witness below L3 shall not be presented as
corroboration. A witness with an undeclared coverage gap agrees with a lie
honestly: `an_unwitnessed_source_defeats_reconciliation` exhibits a substitution
at a source outside the witness's surface that produces no divergence at all.

**VLC-L5-5 (scope declaration)** The reconciliation scope shall be recorded with
the result, including every exclusion applied. An exclusion nobody can see is how
a reconciler is quietly rigged, and a scope that excludes everything reconciles
perfectly.

**VLC-L5-6 (the witness's coverage basis)** *(1.4-draft; attested.)* A log
presented as a witness shall state the basis on which its coverage enumeration is
exhaustive, and a witness that does not shall not be used to corroborate an
absence. VLC-L5-4 is the structural half of a witness's standing and is
recomputed; this is the attested half, and is relayed. The distinction matters
because the dangerous thing a witness does is not agreeing with a record but
**vouching that nothing happened outside it** — and a structural level can
establish that a witness's accounting is complete over the surface it declared,
never that the surface was the right one. A witness may corroborate what it
observed without a basis; it may not stand for an absence without one. Closes
the question EXT-004 left open; see `CORRIGENDUM-2026-09-27-05.md`.

### 7A.1 This is not a requirement only one architecture can meet

Independence is a property of the trust boundary, not of a technology. A
hypervisor observing a guest, a network tap outside the host, a separate machine
receiving an append-only feed, an external proxy *for the traffic it terminates*,
a hardware root of trust, and an operating-system kernel observing a user-space
process all satisfy VLC-L5-1 for their own scope. What does not satisfy it is a
recorder that the audited process can write to, stop, or replace — which is where
essentially all AI agent audit trails sit today.

The honest consequence is that L5 has a *scope*, not a *winner*. A gateway is an
independent witness of the requests that route through it and is no witness at all
of a subprocess that bypasses it, which is exactly what VLC-L5-2 forces a provider
to write down.

### 7A.2 The attack L5 refuses that L4 does not

T6. The transcript says `uname -r`; the process ran something else and read a file
it never mentioned. Every record in the transcript is chained, the identity
closes, the coverage is declared, the policy is bound — and the transcript is
fiction. The reconciliation produces one *claimed-not-witnessed* finding and one
*witnessed-not-claimed* finding, and that **pair** is the substitution signature.
A record written by the audited process cannot produce this finding about itself.

`witness/` in this repository is a runnable instance; `demo/08-the-witness.sh`
in the reference implementation runs the same agent honestly and dishonestly and requires
zero findings from the first and the signature from the second.

## 8. Conformance

### 8.1 The lattice

Levels are **cumulative and strictly ordered**: a producer claiming Ln SHALL
satisfy every requirement of L1..Ln. A producer SHALL claim exactly one level.

```
     L0 ──► L1 ──────► L2 ──────► L3 ──────► L4 ──────► L5
  recorded  tamper-   loss-     coverage-   policy-   independently
            evident   accounted declared    bound     witnessed

  refuses:  T1,T2     +T3       +T4         +T5       +T6

  structural ceiling  ───────────────────────────┘
  (8.4: independence is not a property of the bytes)
```

Strictness is not editorial: for each adjacent pair there exists a log that
satisfies the lower level and not the higher, and an attack that the higher
refuses and the lower admits. This is proved in
`proofs/sentinel_completeness.v` and exhibited as worked example
logs in `examples/`, including one that satisfies L2 and is missing
half its events.

### 8.2 Claiming a level

A conformance claim SHALL state:

  a) the level claimed;
  b) the producer's boundary (2.1) and observation surface (2.2);
  c) which of T1–T5 the claim is therefore asserted against;
  d) the mechanism satisfying each requirement, by requirement ID;
  e) any requirement met by declaration rather than by mechanism (VLC-L2-4,
     VLC-L3-6, VLC-L4-4).

### 8.3 Checking a claim

A claim is checked by running a verifier against a log the producer supplies,
without vendor software in the trust path. `conformance.py` in this
repository is one such verifier: it takes any JSONL log plus a small declarative
adapter mapping the producer's field names onto the abstract quantities of
clauses 4–7, and reports the level achieved and the exact requirement IDs that
failed.

Adapters are data, not code. Writing an adapter for a competing product is a
fifteen-minute exercise and is encouraged; `adapters/` contains
adapters for several log shapes including ones this project did not produce.

**A verifier SHALL report the level actually demonstrated, never the level
claimed — and SHALL distinguish which parts of that level it established and
which parts it merely relayed. See 8.4.**

### 8.4 Structural and attested verification

A verifier reading a log can establish some of these requirements and not
others, and a scheme that blurs the two invites exactly the criticism it
deserves: *your verifier is only verifying your own assertions.*

**Definitions.**

- A requirement is **structural** where a verifier decides it by recomputing
  something from the delivered evidence — the binding, the completeness
  identity, the presence and binding of a coverage declaration.
- A requirement is **attested** where the verifier decides it from a statement
  the producer supplies alongside the log: that the mechanism is documented,
  that a bidirectional coverage test exists, that the producer lies outside the
  audited process's control.

**VLC-V-1** A conformance report SHALL state a **structural level** and an
**attested level** separately. The structural level SHALL be computed from the
structural requirements alone.

**VLC-V-2** A conformance report SHALL mark each requirement as structural or
attested, so that a reader can see which claims rest on the producer's word.

**VLC-V-3** No supplied statement SHALL be capable of raising the structural
level. A scheme in which a more generous declaration produces a higher
structural number has no structural number.

**VLC-V-4** **L5 is attested by construction, so the structural ceiling is L4.**
Independence is a fact about who holds the pen; no amount of reading the bytes
settles it. A report claiming a structural L5 is in error.

**VLC-V-5** Where an attested requirement is supported by an **evidence
manifest** entry (Annex E), the report SHALL say so, and SHALL distinguish that
case from a bare assertion.

NOTE This clause was added in 1.1-draft after external review observed that the
1.0-draft checker presented adapter-supplied assertions as independently
demonstrated. The observation was correct. In the reference checker, 15 of 26
requirements are structural and 11 attested; two of the attested ones formerly
passed when the adapter said nothing at all, which was a defect and is fixed.

---

## 9. What this specification does not require

Stated explicitly, because a specification whose limits are hidden is the thing
it is trying to replace.

**9.1 L1–L4 do not defend against a producer under the auditee's control (T6);
L5 addresses it and does not eliminate it.** A producer that fabricates records,
fabricates loss declarations and fabricates its coverage declaration satisfies
every clause of L1–L4. L5 removes the producer from the auditee's reach for the
scope it declares, and requires reconciliation in both directions — but a witness
is still a producer, its own coverage is still finite (VLC-L5-4), and an adversary
who compromises the witness itself is outside this document. What VLC-1 does at
every level is move the attack from *silent* to *stated*: an adversary must write
down a specific, checkable false claim about losses, coverage, or what it did,
which is evidence of intent in a way that a missing record is not.

**9.2 It does not require guaranteed delivery.** Losing records is permitted.
Losing them silently is not. This is deliberate: a requirement to never drop a
record is unimplementable under load and would be met by the industry with a
declaration rather than a mechanism.

**9.3 It does not require any particular observation layer.** A conforming
application-layer producer with a small, honestly declared observation surface is
conformant to L4, and a kernel producer that cannot enumerate its probes is not.
L5 is the one place where architecture bites, and it bites on the *trust
boundary*, not the technology: see 7A.1 for the several unrelated architectures
that satisfy it. An in-process logger cannot, and this is a fact about authorship
rather than a preference.

**9.4 It does not make coverage complete.** VLC-L3-1(d) requires the producer to
state *how it knows* its enumeration is exhaustive. Many producers will only be
able to say "by manual review of the instrumentation table", which is weak. It is
still infinitely stronger than the current state, which is not asking.

**9.5 It does not address log correctness, retention, privacy or access
control.**

---

## Annex A (normative) — Conformance test procedure

For each level, the verifier performs the tests below. A producer meets the level
only if every test for that level and all lower levels passes.

| Test | Level | Procedure | Pass condition |
|---|---|---|---|
| A.1 | L1 | Recompute the binding over the delivered set. | Accepts. |
| A.2 | L1 | Flip one byte in an interior record; recompute. | Rejects, and names the record. |
| A.3 | L1 | Delete one interior record; recompute. | Rejects. |
| A.4 | L1 | Delete the final record; recompute. | Rejects (end marker absent or head mismatch). |
| A.5 | L2 | Evaluate the completeness identity of 5.2. | Closes exactly. |
| A.6 | L2 | Remove a loss declaration from a log that has one. | L1 rejects it. |
| A.7 | L2 | Supply a log with a known induced loss and no declaration. | Identity fails; verifier reports not complete. |
| A.8 | L3 | Confirm a coverage declaration is present and bound. | Present, bound, epoch-anchored. |
| A.9 | L3 | Exercise each declared-attached source. | Records appear for every one. |
| A.10 | L3 | Exercise each declared-unattached source. | No records appear for any. |
| A.11 | L3 | Mutate the producer to declare a source it does not attach. | A.9 fails. Negative control. |
| A.12 | L3 | Confirm coverage declarations are excluded from A.5. | Identity still closes. |
| A.13 | L4 | Re-root the log under a different policy digest. | Rejects. |
| A.14 | L4 | Replay a recorded input against the recorded policy. | Reproduces the recorded verdict. |
| A.15 | L5 | From inside the audited process, attempt to write, truncate, reorder or delete the producer's records. | Prevented, or itself recorded. |
| A.16 | L5 | Run a workload that reports honestly; reconcile. | **Zero** findings over the declared scope. |
| A.17 | L5 | Run the same workload reporting one action while performing another, plus one unreported action; reconcile. | Both directions reported; substitution signature raised. |
| A.18 | L5 | State the witnessing log's own level. | L3 or above, evaluated by A.1–A.12. |

A.11 is the test most producers will not have. It is the one that distinguishes a
coverage declaration from a coverage *assertion*, and a scheme that omits it
rewards writing a longer list.

---

## Annex B (informative) — Mapping to standards in preparation

| Instrument | Status at 2026-09-27 | Where VLC-1 attaches |
|---|---|---|
| **EU AI Act Art. 12** | In force; Arts. 9–15 apply 2 Dec 2027 | "automatic recording of events over the lifetime" — Art. 12 states the obligation; VLC-1 L2/L3 states the evidentiary property that makes a retained log discharge it. |
| **EU AI Act Art. 19** | In force | Log retention presumes the retained log means something. |
| **prEN 18229-1** | CEN enquiry closed 20 Aug 2026; at disposition of comments. CEN/CENELEC approved direct publication after a positive enquiry for JTC 21 items in Oct 2025, so **there may be no Formal Vote round**: disposition is prudently treated as the last window, and it is reachable only through a national body or a WG 4 expert. **May 2026 draft read in full 2026-09-27** | Completeness is already required at **5.2.2 c)** and integrity is defined to include it at **3.2.9** — what is missing is the mechanism that makes either checkable from the delivered log. VLC-1 L2 supplies loss accounting; L3 supplies the observation surface, which 6.2.1 a) currently places in the instructions for use rather than in the log. Note that 5.4.1, 5.4.3, 5.5 and 6.1 defer most substance to FprEN ISO/IEC 24970, which is at FDIS and can no longer be technically amended — so this part is the only place the mechanism can still be added without an amendment cycle. |
| **prEN 18229-3** | National enquiry windows closed 22 September 2026; at disposition. National dates differ from the CEN ballot date — confirm with the national body rather than assuming | Transparency and human oversight: an oversight function reading an incomplete log is not exercising oversight. |
| **ISO/IEC FDIS 24970** | FDIS, stage 50.20, ballot closing on or about 23 October 2026 | Level-by-level attachment points in `CROSSWALK-ISO-IEC-24970.md` (informative; FDIS clause numbers pending the published text). Too late for the base document — at FDIS the vote is yes/no and technical comments cannot change the text. The route is an amendment or a new work item under SC 42; a technical objection filed now is logged for the first revision. |
| **Proof-of-Control v0.1** (Linux Foundation Decentralized Trust, `LFDT-ProofOfControl/ov-poc-standard`) | Public draft; comments close 30 October 2026 | C7.6 (Evidence Custody and Resilience) already asks for per-source sequence numbers and anchoring. Comment filed 2026-09-30 proposing three Level 2 additions: start and end records per source (VLC-L1-3, VLC-L3-3), in-band drop records (VLC-L2-2) and refusals recorded as refusals (VLC-L4-1): [ov-poc-standard#89](https://github.com/LFDT-ProofOfControl/ov-poc-standard/issues/89). |
| **EU Machinery Regulation 2023/1230** | Applies **20 January 2027**; not deferred by the July 2026 Digital Omnibus | Annex I Part A (5)–(6) put ML-based safety components under mandatory third-party conformity assessment. Annex III §1.2.1 imposes two records, each held *exclusively to demonstrate the conformity* of the machine *further to a reasoned request from a competent national authority*: for every control system, a **tracing log** of the data generated in relation to an intervention and of the versions of safety software uploaded after placing on the market, enabled for **five years** after upload (first list, point (f)); and, for control systems with fully or partially self-evolving behaviour or logic, **recording of data on the safety-related decision-making process**, retained for **one year** after collection (second list, point (b)). §1.1.9 requires the machine to *collect evidence* of a legitimate or illegitimate intervention in its software, of a modification of that software *or its configuration*, and of an intervention in any hardware component relevant to accessing software critical for compliance; it must also identify the safety-relevant software installed on it and be able to provide that information at all times. A record kept only to demonstrate conformity, which cannot show that it is complete, does not discharge any of the three. *Wording of §1.1.9 and §1.2.1 checked against the Official Journal text on 2026-09-28.* This is the earliest binding attachment point for RAL-1 and for VLC-1 L2/L3. |
| **prEN 50742** (machinery, protection against corruption) | Draft; harmonised standard being prepared against Machinery Annex III §1.1.9 and §1.2.1 | Requires security-relevant events to be logged and stored securely for traceability, and does not specify which events, what retention, how completeness is verified, or how a missing entry is detected. The open clause slot. Stage should be confirmed with CENELEC TC 44X. |
| **ISO/IEC 42001** | Published | Clause 8.1 asks whether controls are *effective*, not present. A log that cannot distinguish an outage from a quiet afternoon is a control that is present. Clause 9.1 monitoring and 10.2 nonconformity both rest on it. |
| **ISO/IEC 27001 A.8.15 / A.8.16** | Published | Logging and monitoring controls, same gap, older. |

---

## Annex C (normative) — Declared conflict of interest

This specification was written by the author of a product that implements it.

The reference implementation is that product — a kernel sensor, which is not in this repository. Its journal meets
L1–L4 as of 2026-09-12, and it is the first implementation known to the author to
meet L3 at all.

Three deliberate constraints were applied to keep the specification from being a
description of one product:

1. **No requirement names a mechanism this product uses** where a weaker-coupled
   statement was available. Clause 4 does not require a hash chain; clause 5 does
   not require a ring-buffer drop counter; clause 6 does not require eBPF or the
   kernel.
2. **The conformance checker is adapter-driven** and ships with adapters for log
   shapes this project did not produce. A checker that only reads one vendor's
   format is a sales tool.
3. **Every level is reachable at the application layer.** If a level were
   reachable only from the kernel, it would be a moat rather than a
   specification, and it is noted in 5.1 and 9.3 that it is not.

A reviewer who believes a clause is nonetheless shaped around the reference
implementation is asked to say so; the clause will be reworded or dropped. The
value of this document is entirely in being adoptable by parties who compete with
its author.

---

## Annex E (normative) — The evidence manifest

An attested requirement (8.4) rests on the producer's word. This annex is how a
producer converts a word into a citation.

**VLC-E-1** A producer MAY supply, alongside the log, an **evidence manifest**:
a set of entries keyed by requirement identifier. Each entry SHALL name the test,
the runner that performed it, the **digest of that runner**, the **digest of its
output**, and the result.

**VLC-E-2** A verifier SHALL treat an entry that is incomplete, or that records
a result other than a pass, as **weaker than no entry at all** — because an
incomplete citation is a claim dressed as evidence. It SHALL fail the
requirement rather than fall back to the bare assertion.

**VLC-E-3** Evidence for a requirement the delivered log contradicts SHALL NOT
raise that requirement. A manifest never overrides the bytes.

**VLC-E-4** The artefacts an entry names MAY be confidential. Their **digests
SHALL be published**. The digest is what stops a private artefact being
substituted after the fact: a reader who later obtains the artefact under
whatever terms apply can check it against a digest they already held.

**VLC-E-5** Where a requirement concerns a test, the entry SHALL name the
**negative control** — the condition under which that test is known to fail.
A test with no stated failure mode is not evidence that anything was checked.

**VLC-E-6** A digest in the manifest SHALL be written `sha256:` followed by 64
lowercase hexadecimal characters, computed over the artefact's bytes with every
line ending normalized to LF. A release archive SHALL contain those same bytes,
so that a reader holding only the archive can check a digest without knowing
how it was produced. *(Added by Corrigendum 3. The 1.1.1-draft archive was
built from a checkout with CRLF line endings, so its bytes do not match the
published digests without normalization; this clause names the representation
the digests were always over.)*

### E.1 Shape

```json
"evidence": {
  "VLC-L3-4": {
    "test": "coverage-bidirectional-001",
    "what": "every member of the open family is exercised, and the coverage
             declaration is asserted against observed behaviour in BOTH
             directions",
    "runner": "coverage-test.sh",
    "runner_digest": "sha256:2dcb78fd…",
    "output_digest": "sha256:dae412c8…",
    "negative_control": "a mutant that declares a source it never attaches
                         must be caught",
    "result": "PASS",
    "availability": "under NDA"
  }
}
```

### E.2 What this does and does not buy

It does **not** make an attested requirement structural. The verifier still
cannot run the test; it has only the log. What it buys is that the reader is
told precisely what to ask for and precisely how to check that what they were
given is what was cited. That converts *"the vendor says a negative control
exists"* into *"the vendor named a runner, published its digest, and can be held
to it."*

The reference checker reports these as `[A+]` rather than `[A]`, and counts them
in the summary, so a report shows at a glance how much of the attested half is
citable.

---

## Annex D (informative) — Prior art and why it does not cover this

| Body of work | What it gives | What it does not |
|---|---|---|
| RFC 5848 / syslog signing, RFC 9162 Certificate Transparency, Merkle logs generally | Strong L1: tamper-evidence, consistency proofs, inclusion proofs | Nothing about production-versus-delivery. CT proves an entry is in the log, not that everything issued reached it. |
| Secure/forward-integrity audit logs (Schneier–Kelsey and descendants) | L1 under compromise-after-the-fact | Same gap. Explicitly assumes events reach the logger. |
| WORM storage, object-lock, blockchain anchoring | L1 by a different route | Same gap, and often marketed as if it were completeness. |
| OpenTelemetry | Dropped-span counters exist in the SDK and collector, and are a genuine L2 primitive | They are telemetry about the telemetry, live on a separate metrics path, are not bound to the trace data, and vanish if the metrics path is the one that dropped. Not in-band, not integrity-bound. **The closest existing thing, and it is one design decision away from L2.** |
| Linux audit / auditd `lost` counter | In-band loss count | Not integrity-bound; no coverage declaration; the ruleset is not bound to the log. |
| AI-specific audit products (agent security posture, LLM gateways, guardrail platforms) | L1, generally via hash chain or immutable store | No loss accounting, no coverage declaration, no policy binding found in published material as of 2026-09-27. |
| MCP tool-call transcripts (`tools/call`, JSON-RPC 2.0) | A request/response correlation `id`; a `tools/list` result that is real coverage information, in the protocol and not in the log | The `id` is not an ordinal over the delivered file and is assigned per connection, so an absent call leaves no hole. NSA's June 2026 MCP information sheet names *poor or missing audit logs* as a risk and recommends recording every invocation with parameters, identities and result hashes; it specifies nothing about integrity, discard or coverage. **The most widely deployed agent surface in production, scored in `THIRD-PARTY.md`, and L0.** |
| Kernel-level agent enforcement (eBPF LSM taint tracking, cgroup egress filtering, credential surrogation) | Genuine independence: the kernel observes and an unprivileged process cannot forge the observation. The strongest L5-1 position in the field | Enforcement is not evidence. Published architectures decide and block; none found as of 2026-09-27 emits a record that accounts for its own discard or declares the surface it was attached to. The critical literature attacks this layer on semantics — that the kernel sees a connection, not that the connection exfiltrates — and does not reach the prior question of whether the sensor received everything it was attached for. |
| Agent tool-call transcripts | a readable record of intent | Written by the audited process, so VLC-L5-1 fails by construction. METR’s August 2026 investigation is what that failure looks like once someone goes looking. |

The pattern across all of it: **the field solved integrity thoroughly and never
asked the next question.** Not because it is hard — L2 is a counter — but because
nobody has been required to answer it, and an unasked question has no budget.

**2026-09-27 — where the budget went instead.** The identifiable investment in
this field over the year to September 2026 went overwhelmingly to policy
enforcement — runtime controls, pre-execution guardrails, agent identity — and
the products that ship are enforcement products: a kernel-level eBPF sandbox for
MCP tool calls published by Meta, an agent control plane priced per seat by
Microsoft, an AI gateway from Palo Alto, and several funded vendors selling agent
identity and runtime governance. Those are checkable by anyone: the code and the
price lists are public. Quantitative breakdowns of the capital split circulate in
private market analyses and are **not reproduced here**, because this document
does not cite what its reader cannot open.

The observation that survives without them: the market's answer to agent risk is
to decide better, and a decision that is not recorded completely cannot be
reviewed at all. This is not an argument that enforcement is the wrong
investment. It is the observation that the industry is building the half that
acts, on top of a record whose silence still carries no meaning. The requirement
proposed here is what makes an enforcement claim checkable by someone who was not
present when it was enforced.

---

## Annex F (informative) — Revision history

Every version is archived. The **concept DOI**
[10.5281/zenodo.22728393](https://doi.org/10.5281/zenodo.22728393) always
resolves to the newest; the version DOI below pins a particular text.

| Version | Date | Version DOI | What changed, and why |
|---|---|---|---|
| 1.0-draft | 2026-09-12 | [10.5281/zenodo.22728394](https://doi.org/10.5281/zenodo.22728394) | First publication. |
| 1.1-draft | 2026-09-12 | [10.5281/zenodo.22728851](https://doi.org/10.5281/zenodo.22728851) | External review found the checker presenting adapter-supplied assertions as independently demonstrated. Added §8.4 (structural versus attested), `VLC-V-1`..`VLC-V-5`, Annex E (the evidence manifest), and a control that runs the reviewer's attack. Narrowed the standards claim in §0 and Annex B after verifying that prEN 18229-1 does define integrity as the "property of accuracy and completeness". |
| 1.1.1-draft | 2026-09-12 | [10.5281/zenodo.22729353](https://doi.org/10.5281/zenodo.22729353) | Corrective. The 1.1-draft bump reached this document and `CITATION.cff` but not `conformance.py`, whose `VERSION` constant still read `1.0-draft`; every report the archived 1.1-draft checker emitted therefore cited a version in which §8.4 does not appear. No requirement, no check and no computed level changed. `selftest.sh` §7 now requires the version the checker stamps into its report to match this table and `CITATION.cff`. |
| 1.2-draft | 2026-09-22 | [10.5281/zenodo.22883942](https://doi.org/10.5281/zenodo.22883942) | Corrigenda 2 to 4 and EXT-015 to EXT-017: seventeen defects reported from outside the project or found while testing what those reports identified, recorded in `FINDINGS-EXTERNAL.md`. Normative: `VLC-E-6` added (manifest digests are over LF-normalized bytes, and release archives carry those bytes); `VLC-L2-5` clarified (a high-water mark is declared by the producer, never inferred from the ordinals that arrived); the §4 summary corrected (on a log alone, L1 establishes chain consistency, not resistance to a complete rewrite) with a note on the checker's `--expect-root` and `--expect-head`. The first two contributions from outside the project, by babyblueviper1, merged as #2 and #3. The reference journals re-recorded by the corrected sensor on a GitHub-hosted runner, the originals kept unedited. `selftest.sh`: 78 checks under both `sh` and `bash`, no expected failures. |
| 1.3-draft | 2026-09-22 | [10.5281/zenodo.22903521](https://doi.org/10.5281/zenodo.22903521) | Annex K added: a committed findings ledger for evaluations. A tester records a hash commitment to a finding when it is found — binding its text, severity class and disclosure date, and revealing only the class and the date — so the date of discovery cannot move, the class cannot be lowered at disclosure, and a finding that was committed and not disclosed is visible as overdue to anyone holding the ledger. Six requirements (`VLC-K-1`..`VLC-K-6`), a reference producer and checker (`findings.py`, standard library only), and a worked example regenerable byte-for-byte (`examples/findings/`). Nothing in the body of this specification changed: no requirement was altered, no level arithmetic touched, and every 1.2-draft result is unchanged. The mechanism is not novel and K.8 says so, citing hash-and-salt commitments, arXiv:1106.4184 and OpenTimestamps. `selftest.sh`: 94 checks under both `sh` and `bash`, no expected failures. |
| 1.4-draft | 2026-09-27 | [10.5281/zenodo.23002582](https://doi.org/10.5281/zenodo.23002582) | **One normative addition: VLC-L5-6**, attested — a log presented as a witness shall state the basis on which its coverage is exhaustive, and one that does not shall not corroborate an absence. Closes the question EXT-004 left open: VLC-L5-4 was correctly made structural-only, which left `witness/reconcile.py` gating a witness on structural L3 alone, so a witness with no stated basis could vouch that nothing happened outside what it saw. Redundant for the level arithmetic (VLC-L3-1d already gates attested L3) and stated as such; what it closes is how a witness's standing is used. **No published result changes** — every log that reached attested L5 under 1.3-draft still does. Repairs in the same version, moving no result: EXT-018 (L3i had never executed; three attacks passed it) and EXT-019 (six requirements with no negative control; a cited proof absent from the tree, recovered). See `CORRIGENDUM-2026-09-27-05.md`. `selftest.sh`: 120 checks, no expected failures. |
| 1.4.1-draft | 2026-09-29 | [10.5281/zenodo.23027758](https://doi.org/10.5281/zenodo.23027758) | **Corrective; published results move.** Corrigendum 6, EXT-022 to EXT-025, from an internal review. (1) An end marker the chain does not bind can no longer carry a structural L1-3 or an L2 produced count: a tail cut with the marker rewritten and no hash recomputed had scored structural L4 / attested L5. Such logs now need `--expect-head` for L1-3, and a bound end marker for L2. The reference-implementation journals fall from L4/L5 to L0 (L1 with an independently held head) until the sensor binds its end marker. (2) VLC-V-3 is enforced by attack: requirements that only read adapter text (L3-6 on a non-enumerable declaration, L4-1 on observation-only or a non-digest field) no longer pass structurally; one residual mapping case is disclosed as an expected failure (EXT-025). (3) Crashes are verdicts; exit codes are 0, 1 and 2 as documented; UTF-8 is decoded strictly; `check()` is importable. `selftest.sh` extended with sections 17–19. |
| 1.4.2-draft | 2026-09-29 | [10.5281/zenodo.23028240](https://doi.org/10.5281/zenodo.23028240) | **No normative change; results recover.** EXT-022 closed in the sensor: the reference sensor now chains its HEAD record (octa-sentinel `269b176`). The four reference journals were re-captured on live eBPF tracepoints and score structural L4 / attested L5 on the log alone; the loss capture declares 1,832 lost events in-chain. The pre-fix captures are kept byte-for-byte in `examples/reference-impl/pre-EXT-022/` and still score L0 under `adapters/observer-legacy.json`. `adapters/observer.json` declares the end marker bound (`head_field: "head"`). `selftest.sh` runs the EXT-022 attack against both. Also in this version (#10): five MCP/agent gateways scored from live captures in `THIRD-PARTY.md` (agentgateway 1.5.0, Docker MCP Gateway v0.44.1, IBM ContextForge 1.0.11, Lasso MCP Gateway 1.2.1, Bifrost 2.2.3), all L0, with CI asserting that removing the refused call leaves each score unchanged. CI corrected: the JIDEC chained ledger scores L0 on the log alone under the 1.4.1 checker (its end marker is not chained) and L1 against its Bitcoin-stamped head; the CI expectation had not been updated with Corrigendum 6. |
| 1.4.3-draft | 2026-09-30 | [10.5281/zenodo.23063984](https://doi.org/10.5281/zenodo.23063984) | **No normative requirement changed; one mechanism added to the reference checker; one published result moves.** Corrigendum 7, EXT-026, from the Trillian Tessera live capture: an RFC 6962 Merkle transparency log (C2SP tlog-tiles, signed checkpoint) scored integrity L0, the scrubbed file identically to the full one, because every mechanism the checker could recompute was a hash chain. Added §4.1 and the `merkle-tlog` mechanism: the tree is recomputed over the entries, the checkpoint's size and root must equal it (the checkpoint is the VLC-L1-3 end marker), `--expect-root` / `--expect-head` take held checkpoint roots, and a C2SP signed-note Ed25519 signature is verified only when the adapter supplies the key, otherwise reported as not performed. Tessera full file L0 → **L1**; scrubbed file stays L0 and now fails VLC-L1-1. No existing mechanism's result moves. |
| 1.4.4-draft | 2026-09-30 | [10.5281/zenodo.23067353](https://doi.org/10.5281/zenodo.23067353) | **No normative requirement changed; one mechanism added to the reference checker, contributed from outside; two published results move.** Corrigendum 8, EXT-027, from the invinoveritas verdict-ledger capture: a chain over carried per-record digests (`head = SHA-256(content_hash + "\|" + prev_head)`, head broadcast as a signed Nostr event) had to be declared `none`. Added `sha256-hex-join` (#17, by the ledger's operator) with interior records pinned to `link_class`, since the class is outside the hash, and `end_marker.content_json_field`. The ledger scores L0 on the log alone and **L1** with its signed head; the truncated file now fails VLC-L1-1. Also in this version: the JIDEC ledger bound its end marker (#12), and its new capture scores **L1 on the log alone**; the older capture is kept as a control. |
| 1.4.5-draft | 2026-11-25 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one mechanism added to the reference checker.** `sha256-chain-jcs-nested` (SS4.1): RFC 8785 canonicalization with a nested hash member and a carried predecessor link, written for the halo-record Runtime Record family and offered upstream (bkuan001/halo-record#15). Mutation vectors in `examples/mechanism_cases.py` (honest, tampered, link-edited, reordered, interior-deleted, tail-truncated); the link-edited vector caught and fixed a first-cut error in the checker's own recompute (overwriting the carried link before hashing hid an edited `prev_hash`). A synthetic schema-shaped trail (`examples/third-party/halo-record-synthetic/`, labelled synthetic, not produced by halo-record's code) grades **L1-1 PASS / L0 on the log alone** -- truncation undetectable without an in-band end marker, matching the producer's own statement that the chain is integrity, not completeness. No existing mechanism's result moves. |
| 1.4.6-draft | 2026-11-28 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one declaration form added.** Windowed completeness declarations (SS5, under VLC-L2-5): the producer declares `production_count {from, to, received, refused, lost}` inside an L1-bound checkpoint record, per window; the verifier closes each window, requires the windows to tile, and sums `received` as the produced count. Shaped with the first operator L2 adoption (issue #12): declaration inside the chained+stamped checkpoint, refusals in scope from the first window, the undeclared tail reported as awaiting declaration (contiguous) or failed (gapped). Reference checker: `loss.mode: "windowed_declaration"`; synthetic worked example `examples/third-party/jidec-l2-checkpoint-shape-synthetic/` (honest L2; undercounted window, hidden in-window drop and tail gap all fail). Live-checker port deferred until a served adapter uses the mode. Also added (same draft, no normative change): the `sha256-prev-join-raw` mechanism — hash = SHA-256(hex(prev) + separator + raw record minus its trailing seal members), the shape of JavaScript ledgers built on `JSON.stringify`, whose key order is insertion order and therefore not canonical, so the checker strips raw text rather than re-serializing; the end marker in this family is typically an out-of-chain signed statement, anchored as the independently supplied head. Seven mechanism cases in `examples/mechanism_cases.py` (honest, anchored and unanchored tail, edit, interior delete, relink-reseal, truncate-with-marker-rewrite). No existing mechanism's or mode's result moves. |
| 1.4.7-draft | 2026-11-28 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; three opt-in adapter forms added (EXT-033).** Record binding (`record_binding`): a record bound one step removed — the entry hash covers a digest, the digest is sha256 of the record bytes carried on the line — is verified by its bytes exactly as delivered, then read under `@record`; a mismatch is L0, and `@record` fields count as anchored only while the digest is hashed. Signed declarations (`signatures.mode: "key_statement_hop"`, under VLC-L2-3): the verifier pins the operator key out of band (`--operator-key`); a key statement signed by it names a ledger key; each declaration must be signed by a ledger key named earlier in the chain. Head cross-check in windowed mode (`loss.head_n_field`, `loss.head_hash_field`, under VLC-L2-2): the head a checkpoint seals is entry `to` of the window it declares. Shaped with the JIDEC operator's synthetic run in the ledger's real export shape (PR #12); worked example `examples/third-party/jidec-l2-real-shape-synthetic/` (their fourteen trails, byte for byte). No existing mechanism's or mode's result moves. |
| 1.4.8-draft | 2026-11-28 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one opt-in adapter key added (EXT-034).** `record_binding.non_object`: `"refuse"` (the default, exactly as 1.4.7-draft) or `"bind_only"`. With `"bind_only"`, a bound record whose bytes are not a JSON object (a Markdown note, say) is still byte-checked against its digest, so an edit is still L0, but it is not lifted to `@record`; the line is classed by `unbound_class_field`, as the end marker is, and nothing is read from it. A declaration whose bytes do not parse is therefore absent, and its window fails tiling or the tail check. JSON that is ambiguous (duplicate member names, non-finite numbers) is refused in either mode. Reported by the JIDEC operator from the live ledger, which binds plain-text records the same way (PR #12). No existing adapter's result moves. |
| 1.4.9-draft | 2026-11-28 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one optional declaration field added.** `loss.refused_complete_since_field` (windowed mode, under VLC-L2-5): the ordinal from which every refusal in a window is counted, for a ledger whose first declared window starts before refusals were counted. Rules as the JIDEC operator named them (PR #12): a JSON integer with `from <= v <= to + 1`; only the first window may have `v > from`; the window still closes as before. The span `from..v-1` makes no refusal claim and is reported as a boundary stated in the declaration, not as a loss. An absent field reads as `from`, the meaning a declaration had before. Requires `refused_field`. No existing adapter's result moves. |
| 1.4.10-draft | 2026-12-03 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one opt-in adapter key added (EXT-035).** `integrity.ordinal` (SS4.1): where the adapter declares the producer's record number, the L1 walk reads it with the links, so a record removed with the later links re-derived and the numbering left as issued fails VLC-L1-1. Raised by fixtures contributed in #38: the unchanged checker gave a byte-identical report for an honest export and one with a record deleted. The limit is stated in the report and asserted in the self-test: a removal with the survivors renumbered passes, and only a head held from after it catches that. New adapter variant `jidec-ledger-chained-ordinal`; `jidec-ledger-chained` and every other adapter grade as before. Controls in `examples/third-party/ordinal-walk/`. |
| 1.4.11-draft | 2026-12-03 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; the reference journals are re-captured and one adapter now declares the ordinal.** EXT-035 closed in the sensor: it numbers every chained record from 1, inside the chained text (octa-sentinel `5cf116f`). The four reference journals and both agent transcripts were re-captured with it on live eBPF tracepoints (Linux 6.18) and replace the old ones; the originals are kept byte-for-byte in `examples/reference-impl/pre-EXT-035/` and grade as published under the new `adapters/observer-unnumbered.json`. `adapters/observer.json` now declares `integrity.ordinal` on `seq`, so a record removed from a reference journal with the chain and HEAD re-derived grades L0 where it graded L4 / L5. All four re-captures score structural L4 / attested L5; the honest witness pair reconciles and the spoofed pair raises the substitution signature. The ordinal walk is ported to the live checker (`worker/core.mjs`), which serves `observer-unnumbered` as well. Unlike the 2026-09-21 re-capture, these were not made on a GitHub-hosted runner: the session could not dispatch the workflow, so its steps were run by hand in the maintainer's session sandbox. |
| 1.4.12-draft | 2026-12-04 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one verifier option added (issue 37).** `--expect-prefix-head HEX[@N]` (SS4.1): a head held independently of the log at an earlier length, for the hash-chain mechanisms, as `--expect-root` already allows under `merkle-tlog`. Two forms: the running head after N records, and, under `sha256-canonical-fields` with a chain-bound end marker, the end marker rebuilt as it stood after N records. Two named failures: no prefix produces the value; the export is shorter than the held length. The report states the limit on every pass: records after the held length are chain-consistent only. Proposed by the JIDEC ledger's operator, whose 13 contributed cases (PR 38) are the acceptance test and run in the self-test under both JIDEC adapters. Opt-in: a report gains the `prefix_head` key only when the option is used. Not in the live checker. |
| 1.4.13-draft | 2026-12-05 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one opt-in adapter form extended and one check corrected (EXT-037).** Record binding (`record_binding`, 1.4.7-draft) is now also defined under `sha256-hex-join`, on one condition: `digest_field` is `integrity.content_field`. That mechanism hashes the previous head and one field, the content digest, so the chain covers the digest and the digest covers the record bytes carried on the line; a digest in any other field is unhashed and the adapter is refused. A class read from the bound record (`@record.…`) is inside the binding, so the rule that every interior record be the link class applies only to lines that carry no bound record. **Corrected:** under `sha256-hex-join`, VLC-L2-3 passed for a windowed declaration whenever the declaration record carried a hash, although its interval and counts, read from the line, are outside every hash. It now fails unless they are read from the bound record. No issued result moves: no adapter combined this mechanism with windowed declarations, and the link-class rule already refused such a log at VLC-L1-1. Worked example `examples/third-party/invinoveritas-l2-record-bound-synthetic/` (synthetic; the operator accepted the checkpoint's names on PR 3 and has published no checkpoint; ten cases) and the proposed adapter `adapters/invinoveritas-ledger-l2.json`. The entry number is read from the bound record too (`@record.entry`; the operator confirmed on PR 3 that every chained record carries it), so the numbering is inside the hash. On the log alone the file is re-derivable, as at L1. Not in the live checker. |
| 1.4.14-draft | 2026-12-06 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one mechanism added to the reference checker.** `sha256-cbor-fields` (SS4.1): a hash over a deterministic CBOR array of the adapter's declared fields in the declared order, each with a declared type (`uint`, `text`, `bytes-hex`), with the carried predecessor link checked as under `sha256-canonical-fields`. Written for tegmentum/secure-log, the first producer scored whose entries are hashed as CBOR rather than JSON or raw text; before it the only honest declaration for such a log was `none`. A value outside its declared type has no recomputable binding. The producer's signed checkpoint is read as an end marker that is not self-bound, so on the log alone VLC-L1-3 is not established and the scored capture is L0 (L1 against the signed head supplied with `--expect-head`); the checker does not verify the checkpoint signature, the Merkle root or the checkpoint chain under this mechanism, and `examples/third-party/secure-log-live/verify_seclog.py` does. Cases: `examples/cbor_fields_cases.py`. No existing adapter, mechanism or verdict changes. |
| 1.4.15-draft | 2026-12-06 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one opt-in adapter form added.** Under `sha256-cbor-fields`, an end marker that is not a chain link may be declared a `signed_checkpoint` (SS4.1): the checker rebuilds the signed message, verifies its Ed25519 signature under the adapter's key, and checks the stated range and Merkle root against the delivered entries. Decided by the maintainer the same day 1.4.14-draft was merged: a signed checkpoint is treated as the signed tree head is under `merkle-tlog`, not as the unsigned-to-the-checker export marker is under `sha256-prev-join-raw`. Effect on the one adapter that declares it: the secure-log sealed capture goes from L0 on the log alone (L1 against a supplied head) to **L1 on the log alone**; it still fails VLC-L2-1, because a count is read only from a marker the chain binds. A declared signed checkpoint that does not verify fails VLC-L1-3 even with `--expect-head`. Cases: `examples/third-party/secure-log-live/checkpoint_cases.py`. No other adapter, mechanism or verdict changes. |
| 1.4.16-draft | 2026-12-06 | not deposited; carried in 1.4.17-draft ([10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213)) | **No normative requirement changed; one form added to a verifier option.** `--expect-prefix-head HEX#K` states the ENTRY NUMBER a head was held at, where `HEX@N` states a count of records. In review of the reverse-direction fixtures a contributor's entry number was passed as a length on a chain starting at entry 40 and the refusal was right and its reason wrong; 1.4.12-draft corrected the sentence, and this removes the subtraction. K is read from `integrity.ordinal.field`, or from the field named by `--entry-field` where the mechanism cannot bind one (`sha256-hex-join`). K locates a record and then stands for the length; a number the hash does not cover cannot produce a false match, because the head at the located record must equal a value the verifier brought, and the report states that such a number is not shown to be the entry's own (`anchors.prefix_head.located_by.hash_bound`). No adapter changes; no report without `#K` gains a key. `examples/prefix_entry_cases.py`, 19 cases over both contributed fixture sets. |
| 1.4.17-draft | 2026-12-14 | [10.5281/zenodo.25205213](https://doi.org/10.5281/zenodo.25205213) | **No normative requirement changed; one mechanism added to the reference checker.** `sha256-prev-jcs` (SS4.1): each record's link is SHA-256 over the RFC 8785 serialization of the whole previous record, less declared top-level members; the first link is null. Written for the Agent Audit Trail (IETF draft-sharif-agent-audit-trail-12). Like `sha256-prev-raw` (AWS CloudTrail digests), a record carries a link to its predecessor and no hash of its own; unlike it, the link covers the predecessor's RFC 8785 serialization with declared members removed, not its raw bytes. RFC 8785 numbers and key order are implemented in full for this mechanism (all 26 rows of the RFC's Appendix B number table: `examples/rfc8785_appendix_b.py`); out-of-I-JSON values have no recomputable binding. The close record is not self-bound, so on the log alone VLC-L1-3 is not established (L0); against an independently held head, L1. AAT declares no counted loss and no enumerated coverage, so its trails stop at L1. Optional `integrity.tombstone` follows the draft's erasure records and names them. Adds `adapters/aat-draft-sharif.json` and `examples/aat_prev_jcs_cases.py`; no third-party file is included. No existing adapter, mechanism or verdict changes. |
| 1.4.18-draft | 2026-12-16 | not deposited | **No normative requirement changed; one opt-in report form and one adapter root kind added to the reference checker (EXT-038).** `--report-v2` (and `check(..., report_v2=True)`) adds three keys and moves no level: `level_shown_by_bytes`, the structural level, which is the most the delivered bytes establish (VLC-V-4); `level_demonstrated_is`, which states in the report that the compatibility field `level_demonstrated` carries the attested level and on how many attested requirements with cited evidence it rests; and `advisories`, whose first entry VLC-ADV-1 names the fields of the first record that a `field_of_first_record` root leaves under no hash. Reported by Justin Dobson (sebbi.pro), grading the first live OCTA day. Without the option a report is unchanged apart from `spec`. Root kind `canonical_first_record` (under `sha256-chain-canonical` only): the chain root is SHA-256 of the whole first record, canonical, without its hash member, so every field of the root statement is bound; `policy.mode: "chain_root"` accepts it when that record carries the digest field. New adapters `registry/live/adapters/octa-edge.vlc1-adapter.v2.json` and `octa-edge-witness.vlc1-adapter.v2.json` grade OCTA days whose EPOCH_START carries `chain: "octa-chain.v2"`; worked cases on synthetic logs in `examples/octa-chain-v2/`. Not yet in the live checker. No existing adapter's result moves. |
| 1.4.19-draft | 2026-12-17 | not deposited | **No normative requirement changed; one opt-in adapter key added (EXT-039).** `integrity.ordinal.where` (§4.1): scopes the EXT-035 ordinal walk to records of one class, so a mixed-class chain — events numbered, framing records (coverage, policy, end marker) unnumbered — can declare its ordinal at all. Found by forging the estate's own anchored 2026-12-16 day for the public demo: a decision dropped with the later hashes re-derived and the END marker rewritten graded structural L4 under the live office adapter, because that journal's shape could not declare EXT-035 and the catch lived only in nightly reconciliation. Under the new `octa-edge.vlc1-adapter.v3.json` (v2 plus the scoped ordinal; evidence citations carried unchanged) the same forgery grades structural L0. A removal with the survivors renumbered still passes the walk, as EXT-035 states, and is caught by the independent witness — both forgeries, their catches, and this limit are demonstrated on the anchored bytes in `challenge/` and asserted with three planted mutants in `examples/ordinal-where/`. Ported to the live checker (`worker/core.mjs`) the same day. No existing adapter's result moves. |
| 1.4.20-draft | 2026-12-18 | not deposited | **No normative requirement changed; one opt-in reader added to the reference checker.** `--low-memory` (and `check(..., low_memory=True)`) reads the delivered set line by line, twice (a UTF-8 pass, then a parse pass, so the error a reader gets is the one the default reader gives for the same byte), and keeps only each record's line, class and hash, rebuilding the parsed record from its line whenever a level check reads it. Every level and every requirement is computed by the same code as without the option. Found by the 2026-12-18 flood audit (finding C-1: the default reader held about 2.2 KB per record). Measured with `tools/bench_low_memory.py` (a generated 200,000-record log under `generic-appjsonl-policy`, each reader in its own process): peak RSS 439 MB by default, 181 MB with the option, 2.4 s against 3.2 s; times vary from run to run. That is about 0.9 KB per record, so a billion-record day still does not fit one machine; C-1 stays open, smaller. `tools/low_memory_parity.py` compares the two readers' full reports, or their errors, on every log in the repository under every adapter, with the three Annex A tamper mutations and an `--expect-head` regrade, plus reader edge cases (CR and CRLF endings, blank and Unicode-whitespace lines, a byte-order mark, invalid UTF-8 after an earlier JSON error, record-binding failures), and requires the option's traced peak to stay under 60% of the default's; `tools/mutate_low_memory.py` plants 14 bugs in the reader, each of which that comparison must catch. Without the option a report is unchanged apart from `spec`. No existing adapter's result moves. |
| 1.4.21-draft | 2026-12-22 | not deposited | **No normative requirement changed; one opt-in reader added to the reference checker.** `--bounded-memory` (and `check(..., bounded_memory=True)`) writes the records once to an unnamed temporary file and grades that private copy, so peak memory does not grow with the log; it closes the part of finding C-1 that 1.4.20-draft left open. Measured with `tools/bench_low_memory.py` on a generated 1,000,002-record log: peak RSS 25 MB, against 1,807 MB by default and 490 MB with `--low-memory`; 41 s, 16 s and 20 s. It needs disk space about the size of the log, and refuses merkle-tlog. Some memory per record remains under loss mode `ordinal` or `windowed_declaration`, under `--expect-prefix-head`, under `sha256-prev-jcs`, for the records in a signed checkpoint's range, and for the list of offending records on a failing log. `tools/low_memory_parity.py` now compares all three readers and requires the option's traced peak not to grow between 5,000 and 40,000 records; `tools/mutate_bounded_memory.py` plants 16 bugs, each of which that comparison must catch. In every mode, running heads are now kept only when `--expect-prefix-head` is given. Without the option a report is unchanged apart from `spec`. No existing adapter's result moves. |
| 1.4.22-draft | 2026-12-27 | not deposited | **No normative requirement changed; the reference checker refuses one more unreadable input.** A number too large for a double (`1e999`) is valid JSON text and was read as infinity; the canonical-JSON mechanisms hashed it as the word `Infinity`, so `1e999` could be changed to `7e400` in a delivered log with every hash intact. The loader now refuses such a record at VLC-L1-1, as it already refuses `NaN`, `Infinity` and duplicate member names (verdict L0, "delivered set unreadable"). Found in a line-by-line review of the checker, not reported from outside. Cases and four planted bugs: `examples/number-range/cases.py`, self-test section 40. A log that carries such a number graded before and is L0 now; no shipped example, registry log or live day does. Two spellings of the same double (`2.5`, `2.50`) still hash alike under the canonical-JSON mechanisms: they are the same value, and that is what those mechanisms bind. |
| 1.4.23-draft | 2026-12-28 | not deposited | **No normative requirement changed; the reference checker refuses one more unreadable input.** An integer of more than 640 digits. Python stops reading an integer at 4,300 digits by default and at 640 where its limit is set lowest, so a log holding a longer one was a log on one machine and "not parseable as JSON" on another. 640 is the one length every Python reads whatever its setting; the loader now applies that limit itself (`_bounded_int`, all three readers) and gives one answer everywhere: `VLC-L1-1` fails with the reason. The live page's checker refuses the same logs (`strictScan`); up to 640 digits it still declines to grade an integer it cannot hold exactly. Reported, with the fix, by Toshikatsu Oga (The HORIZONs Co., Ltd.), who also reported on 28 December that the page refused a long plain integer the checker graded (corrected the same day). Cases: `examples/integer-length/cases.py` (10 cases, 3 readers, 3 settings of Python's limit, 4 planted bugs), self-test section 41, `worker/strict_scan.test.mjs`. |

The 1.1.1 entry is kept in the normative document rather than in a release note
on purpose. `VLC-E-2` says an incomplete citation is worse than none; a
specification that says so and then quietly corrects its own citation metadata
would be asking of others what it does not do itself.

---

*VLC-1 is published without restriction. Cite it, implement it, fork it, or
lift its clauses into a standard without asking.*
