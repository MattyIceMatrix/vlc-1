# Authorized at that time? Order from the chain, not the clock

**Status: draft companion tool, version 0.1, added 2026-12-12. It is not a
VLC-1 conformance level and it changes no VLC-1 result.**

## Credit

The question comes from a use case posted to the IETF SCITT list in December
2026 by Staford Titus S., built from a live SCITT-registered Trust Withdrawal and
co-authored by Dick Brooks (Business Cyber Guardian, SAG-CTR) and Steven Mih
(Action State Group), and from the agentproto list's discussion of
authorization freshness. This tool is an independent answer to that public
question. It uses none of their code or data; the example is synthetic.

## The question

A trust withdrawal is registered. An agent deploys the product the same day.
Was it still authorized when it acted? (The case put to the IETF SCITT list as
a live Trust Withdrawal, and to agentproto as authorization freshness.)

Timestamps can't answer it. They are whatever the writer put in the record,
and two systems' clocks disagree. What a hash chain *can* answer is order:
inside one chain, a record cannot be moved before another without breaking
every hash after it.

## Two shapes, two different answers

**One chain.** If the withdrawal and the action are records in the same log,
order is fixed by the chain. `tools/authorized_at.py` reports each action as
`AUTHORIZED_IN_ORDER` or `AFTER_WITHDRAWAL`. The timestamps are ignored. In the
example, a deploy whose timestamp claims to precede everything is still found
after the withdrawal, because that is where the chain puts it.

**Two logs.** If the actions are in the agent's log and the withdrawals in a
registry, the two chains have no common order. An action becomes decidable only
if it carries an **anchor**: the hash of the registry record the agent checked
before acting.

| What the records hold | Verdict |
|---|---|
| no anchor | `NO_VERDICT` (before/after cannot be decided) |
| an anchor that is no registry record's hash | `NO_VERDICT` |
| the withdrawal at or before the anchor | `ACTED_AFTER_VISIBLE_WITHDRAWAL` |
| the withdrawal after the anchor, or none | `AUTHORIZED_AS_OF_ANCHOR`, with how many registry records later the withdrawal appears |

That last count is the freshness question, stated precisely. The agent checked
a state; the withdrawal came three records later. Whether three records of lag
was acceptable is a policy decision. The records give you the number, not the
answer.

## Why it sits on VLC-1

Every input log is graded by the checker first, and a log below the floor
(default structural L2) gets **no verdict**. A registry with its withdrawal cut
out would otherwise make every action look authorized. In the example it
comes out `NO_VERDICT`, not a false "authorized".

## Run it

```sh
python3 examples/authorized-at-that-time/build_and_check.py   # seven synthetic cases
python3 examples/authorized-at-that-time/mutants.py           # eight mutants, all must be killed
python3 tools/authorized_at.py --adapter adapters/generic-appjsonl.json \
  --log examples/authorized-at-that-time/agent-anchor-before.jsonl \
  --registry examples/authorized-at-that-time/registry.jsonl
```

Exit 0: every action authorized. Exit 1: an action after a withdrawal. Exit 2:
no verdict.

**All the example data is synthetic. No real system produced these records.**

## What it does not claim

- When anything happened in wall-clock time.
- That the withdrawal or the action was right, or that the registry is honest.
- Anything about actions the log does not record.
- That a log was not rewritten whole by whoever holds it. A re-chained log
  passes, so compare its head with one you held earlier
  (`conformance.py --expect-head`).

## What an anchor would need from a registry

For the two-log case to work across real systems, the agent's record must name
a registry state the registry itself can prove it held: for a SCITT service, a
receipt over a log position. The tool's anchor is the simplest form of that, a
record hash. An effective-time field bounded by the receipt, as proposed on the
SCITT list, would answer a different question: when the withdrawal took effect.
Both are useful, and neither replaces the other.
