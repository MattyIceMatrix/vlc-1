# Threat model

*Added 2026-12-24. This page says who could make the evidence in this repository lie, what each
of them could do, which control stands in the way, and where the proof of that control lives.
It claims nothing that is not in the repository. Where a control is missing, it says so.*

## What is being protected

| Asset | Where | What it must not become |
| --- | --- | --- |
| The rules | `SPEC.md`, annexes | Shaped around one implementation (Annex C is the standing promise against that) |
| The checker and the adapters | `conformance.py`, `adapters/`, `registry/live/adapters/` | A reader that passes a log it should fail |
| Published grades and anchored days | `THIRD-PARTY.md`, the `live-anchors` branch | A number that moved without anyone saying so |
| The witness key pin | `witness-pubkey.json` on `live-anchors` | Replaced by a key that signs whatever an attacker wants |
| The timestamps | `live/<day>/heads.txt.ots` | Lost, so a rewrite cannot be dated against them |
| The implementer kit | `implement/vectors/`, `implement/expected.json` | Answers edited to match a wrong reader |
| The verified-report key | the live checker's own signing key (`VERIFIED-REPORTS.md`) | Used to sign a verdict the server never computed |
| The forge account | github.com/MattyIceMatrix | The single place everything above is held |

## Who could attack it, and what stands in the way

**T1. A log producer hiding a loss or a change in its own log.**
The ordinary case: a tool call dropped, a record altered after the fact.
*What they can do:* re-seal a keyless chain after editing it; renumber survivors after a removal.
*Control:* the levels. On the log alone, L1 establishes chain consistency only; a complete
rewrite is detectable only against an independently held root or head (`--expect-root`,
`--expect-head`, `--expect-prefix-head`), and the checker and its wording say exactly that
since EXT-008. Loss needs a declared count or an ordinal (L2); coverage needs a declaration (L3).
*Evidence:* `selftest.sh` cases `merkle-prefix-rewritten-resealed`, `merkle-tail-cut-resealed`,
`merkle-unsigned-altered-resealed`, the ordinal walk, and the 14 planted bugs the CI sweep carries.
*Residual:* a producer that holds the only copy of its log and anchors nothing can rewrite it
whole. The grade says so (structural L1, nothing attested), which is the point.

**T2. The operator of the live estate, which is this project, rewriting its own history.**
*What they can do:* edit a day's journal after publication; re-anchor it; move a grade.
*Control:* the witness runs as a separate worker with its own Ed25519 key and signs each day's
heads and counts; the day's heads are stamped into Bitcoin by OpenTimestamps; grades, logs,
reconciliations and pairs are committed to a public branch; an unrelated operator grades the same
logs nightly with their own board; `regrade-anchored` re-runs every stored grade under the current
checker and fails on an unstated move.
*Evidence:* `live/<day>/witness-statement.json`, `heads.txt.ots`, `anchors.jsonl`,
`crosscheck.json`; `.github/workflows/live-evidence*.yml`, `regrade-anchored.yml`,
`tools/regrade_anchored.py` (`--prove` plants drift and must report it).
*Residual:* the edge and the witness run in the same Cloudflare account, so one account
compromise reaches both (the private runbook treats that as "account taken"); the anchors have one
forge copy plus the Bitcoin stamps, and the second-forge mirror job exists but is not yet
configured. Anyone who clones `live-anchors` holds a copy; nothing in this repository can make
them do so.

**T3. The author of the checker moving grades by changing the checker.**
*What they can do:* a "fix" that silently turns an L2 into an L4 for a day already published.
*Control:* the kit's 39 answers are rebuilt from the checker on every push and must not differ
(`implementer-kit`); every anchored day is re-graded and an unstated move fails
(`regrade-anchored`, `regrade/ACCEPTED.jsonl` is the only way to state one); captures from before
a rule change are kept and re-graded in `selftest.sh` ("published result does not move");
corrections are published as numbered corrigenda.
*Evidence:* `implement/build_vectors.py --check`, `tools/regrade_anchored.py`,
`CORRIGENDUM-*.md`, `selftest.sh` section "REFERENCE JOURNALS".
*Residual:* the author writes both the checker and its tests. The implementer kit exists so
that other people's readers become the test; `implement/CONFORMANT.md` is where those readings go,
and it is empty at the time of writing.

**T4. Someone who takes the forge account.**
*What they can do:* rewrite `main`, rewrite `live-anchors`, delete branches, merge anything.
*Control:* a rewritten day cannot carry the Bitcoin stamp of the original heads, so anyone holding
an earlier clone or the `.ots` files can show the rewrite; `SHA256SUMS` is refreshed on every
commit; the witness's signed statements are made by a key the forge does not hold.
*Evidence:* `heads.txt.ots` per day; `SHA256SUMS`; `witness-pubkey.json`.
*Residual:* there is one forge copy; whether branch protection is on is a forge setting and is not
evidence, so this page does not claim it. Detection needs someone outside the account to have kept
a copy. That is the case for the mirror, once configured, and for the outside operator's board.

**T5. Someone who takes the Cloudflare account.**
*What they can do:* change the edge, the witness and the site; serve a new witness key.
*Control:* the nightly job pins the first witness key it saw and fails on any later difference
until the change is stated on purpose; `tools/test_workflow_steps.py` runs that step's own text
against a wrong key and against a statement that does not verify, with three planted bugs in the
step that must be caught. Heads stamped before the takeover stand.
*Evidence:* `.github/workflows/live-evidence-extras.yml` ("a rotation must be a stated change"),
`tools/test_workflow_steps.py`, `selftest.sh` section 34.
*Residual:* the first key is trusted on first use; the gateway and witness share the account.
What a deliberate rotation looks like is written in the private runbook, not here.

**T6. A contributor whose change is hostile or just wrong.**
*What they can do:* weaken a check inside a plausible pull request; edit a stored answer so CI
passes.
*Control:* the self-test and its planted bugs run on every pull request; the kit and the re-grade
job fail on a moved answer; `CONTRIBUTING.md` requires a named human read of any security-relevant
change and a planted bug for any new check; "negative controls or it didn't happen".
*Evidence:* `.github/workflows/` (the self-test, `implementer-kit`, `regrade-anchored`),
`CONTRIBUTING.md` "The review rule for changes".
*Residual:* one maintainer reads most changes; the rule is written, the second reader is not yet
standing.

**T7. The supply chain: a GitHub Action, a runner image, a dependency.**
*What they can do:* run as the workflow and alter what gets anchored.
*Control:* every Action reference is pinned to a commit hash, none to a tag (56 of 56 across 25
workflows on 2026-12-24, counted by `tools/scorecard.py`); the tools are standard-library Python run with `-I`;
nothing is installed from a script; signature checks shell out to the runner's `openssl` only.
*Evidence:* `grep -r "uses:" .github/workflows/`, the scorecard.
*Residual:* `ubuntu-latest` and its `openssl` are trusted as GitHub ships them.

**T8. A reader of the evidence who is told more than it proves.**
Not an attacker, but the failure the whole repository exists to prevent.
*Control:* every grade is two numbers, structural and attested, and the checker's wording was
corrected when it implied more (EXT-008); days with no log get an absent record rather than
silence; the kit list says it is not a certification; nothing here is called quantum-safe,
certified or compliant.
*Evidence:* `README.md` "Two numbers, not one", `absent.jsonl`, `implement/CONFORMANT.md`.
*Residual:* a reader can still skip the second number. The documents say it; they cannot make
anyone read it.

## What this page does not cover

- The gateway's internals and its enforcement policies, which are private. Their threat model is
  held with the private runbook.
- An outside review of the checker's code by a security engineer, which has not happened; the
  findings in `FINDINGS-EXTERNAL.md` are readings of the rules and the outputs, by people who
  chose to look.
- Cryptography: this repository composes SHA-256 chains, Ed25519 signatures checked through
  `openssl`, and OpenTimestamps. It invents no primitive and claims no certification.

## How this page changes

Add a threat, a control or a residual; never delete one. A control that stops existing becomes a
residual with a date. A residual that gets closed keeps its line with "closed <date>, see <file>".
