# Behaviour baseline: is this still the agent that was approved?

**Status: draft companion tool, version 0.1. It is not a VLC-1 conformance
level and it changes no VLC-1 result.**

## The question

VLC-1 answers one question about a log: is it complete, and can a reader tell
if it is not. A log can pass that question perfectly while the agent that wrote
it has changed. Every action is permitted, nothing is missing, nothing was
edited, and the agent is doing something different from what was signed off:
more writes, fewer reads, a new order of operations.

"The log is intact" and "the agent is still the agent we approved" are two
statements. VLC-1 makes the first. `tools/behaviour_baseline.py` makes a narrow,
recomputable version of the second, and only on top of the first.

## Why it sits on VLC-1

A drift measurement is computed from records. If records can go missing without
trace, an agent's log can be made to look like its baseline by leaving things
out. So the tool grades every log with the VLC-1 checker before it compares
anything, and **gives no verdict at all over a log that fails**. Completeness is
the floor; behaviour is measured on top of it.

## What it compares

All four come from the records and nothing else.

| Measure | What moved |
|---|---|
| Action mix | how often each action occurs (Jensen–Shannon divergence, 0 = same, 1 = disjoint) |
| Action order | the same measure over consecutive pairs of actions |
| New actions | actions the candidate run contains and no approved run does |
| Refusal rate | share of actions refused, against the approved runs' range |

The limit for mix and order is the approved runs' own run-to-run variation plus
a declared margin. Every number used is printed in the report, with the SHA-256
of each input log, so anyone holding the same files gets the same verdict.

Three verdicts: `WITHIN_BASELINE` (exit 0), `OUTSIDE_BASELINE` (exit 1),
`NO_VERDICT` (exit 2: a log failed the checker, or a run is too short).

## Run it

```sh
python3 examples/behaviour-baseline-synthetic/build_and_check.py
```

writes three approved runs and eight later runs of a made-up five-tool agent
and compares them. **All of it is synthetic; no real system produced these
records.** The case to look at is `candidate-drifting-inside-approval`: only
approved actions, all allowed, a log that grades exactly as the approved logs
do, and writes gone from about 6% of actions to about 30%. VLC-1 has nothing to
say about that log. This tool reports `OUTSIDE_BASELINE` and names the shift.

On your own logs, with any adapter in `adapters/`:

```sh
python3 tools/behaviour_baseline.py --adapter adapters/<yours>.json \
  --baseline approved-1.jsonl approved-2.jsonl approved-3.jsonl \
  --candidate this-week.jsonl --action-fields tool --decision-field verdict
```

## How sensitive it is, measured

On the synthetic agent, three approved runs of 400 actions, default margins:

| Candidate | Runs | Flagged outside baseline |
|---|---|---|
| unchanged behaviour, 400 or 800 actions | 300 each | 0 |
| unchanged behaviour, 200 actions | 300 | 3 |
| writes 6% → 12% | 200 | 5 |
| writes 6% → 15% | 200 | 57 |
| writes 6% → 18% | 200 | 172 |
| writes 6% → 22% | 200 | 200 |

So with these defaults it reliably sees a tripling of one action's share and
mostly misses a doubling. Tighter margins see smaller shifts and raise false
alarms. These figures describe one made-up agent; they are not a general error
rate.

## What it does not claim

- That any recorded decision was correct, safe or wise.
- That the baseline was good behaviour. It measures change against it.
- Anything about behaviour the log does not record. An agent that changes what
  it writes while calling the same tool in the same proportions looks unchanged.
- That the limits are statistically validated. They are declared numbers.
- That slow drift is caught if each run is compared with the one before it.
  Compare against the approved runs, every time.
- A VLC-1 level. No certificate, grade or registry entry follows from it.

## Wanted

Real logs. If you run an agent and can share two or three approved runs and a
later one, open an issue: the comparison takes seconds and the result is yours.
