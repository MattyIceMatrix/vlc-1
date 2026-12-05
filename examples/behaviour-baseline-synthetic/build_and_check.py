#!/usr/bin/env python3
"""SYNTHETIC: an agent's approved runs, and eight later runs, compared.

Everything here is fabricated by this script: an imaginary agent with five
tools, logged in the repository's generic application-layer shape
(adapters/generic-appjsonl.json). No real system produced these records.

The case that matters is `candidate-drifting-inside-approval`. Every action in
it is one the baseline also contains, and every one is allowed. Nothing is
tampered with; the log grades the same as the baseline logs. Only the
proportions have moved: writes have gone from about 6% of actions to about
30%. VLC-1 has nothing to say about that log. This tool does.

  baseline-1..3                         three approved runs, same behaviour
  candidate-same                        a fourth run, same behaviour      -> WITHIN_BASELINE
  candidate-drifting-inside-approval    same actions, different mix       -> OUTSIDE_BASELINE (action mix)
  candidate-new-action                  a tool no baseline run used       -> OUTSIDE_BASELINE (new action)
  candidate-refusals                    refused three times as often      -> OUTSIDE_BASELINE (refusal rate)
  candidate-reordered                   same mix, writes before reads     -> OUTSIDE_BASELINE (action order)
  candidate-record-removed              the drifting run with records cut
                                        out and the chain left broken     -> NO_VERDICT (the floor)
  candidate-short                       twelve actions                    -> NO_VERDICT (too few)
  candidate-half-length                 120 actions against runs of 400   -> NO_VERDICT (too short for this baseline)
  (one baseline run only)               candidate-same against baseline-1 -> WITHIN_BASELINE, with a caution

Run:  python3 examples/behaviour-baseline-synthetic/build_and_check.py
Blast radius: writes only into this example's own directory. No network.
"""
import hashlib
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import behaviour_baseline as B  # noqa: E402

ADAPTER = os.path.join(REPO, "adapters", "generic-appjsonl.json")
ZERO = "0" * 64
APPROVED = {"read_file": 0.46, "search": 0.30, "summarise": 0.14, "write_file": 0.06, "send_message": 0.04}
DRIFTED = {"read_file": 0.30, "search": 0.22, "summarise": 0.12, "write_file": 0.30, "send_message": 0.06}


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def write_log(name, actions):
    """actions: list of (tool, verdict). The chain is h_i = SHA256(h_{i-1} hex || canon(body)),
    from the all-zero root, closed by an END record that carries the head it closes over:
    the same construction examples/make_examples.py uses for the repository's own examples."""
    head, lines = ZERO, []

    def add(body, head_field=None):
        nonlocal head
        if head_field:
            body[head_field] = head
        head = sha(head + canon(body))
        body["hash"] = head
        lines.append(canon(body))

    add({"class": "EPOCH_START", "producer": "synthetic-agent/0.1", "buffer": "bounded-queue-8192",
         "on_full": "drop_counted", "synthetic": True})
    for i, (tool, verdict) in enumerate(actions):
        add({"class": "tool_call", "seq": i, "ts": 1790000000 + 2 * i, "tool": tool, "verdict": verdict})
    add({"class": "END", "records": len(actions), "lost_total": 0}, head_field="head")
    path = os.path.join(HERE, name)
    open(path, "w").write("\n".join(lines) + "\n")
    return path


def run(mix, n, seed, refuse=0.05, sticky=0.0):
    """n actions drawn from mix. `sticky` makes a write follow a write more often (order, not mix)."""
    r = random.Random(seed)
    tools, weights = list(mix), list(mix.values())
    out, last = [], None
    for _ in range(n):
        tool = last if (last and r.random() < sticky) else r.choices(tools, weights)[0]
        out.append((tool, "refuse" if r.random() < refuse else "allow"))
        last = tool
    return out


def verdict(candidate, baselines):
    rep = B.compare(ADAPTER, baselines, candidate, ["tool"], decision_field="verdict")
    return rep["verdict"], " / ".join(rep["reasons"]), rep


def main():
    base = [write_log(f"baseline-{k}.jsonl", run(APPROVED, 400, seed=k)) for k in (1, 2, 3)]
    results = {}

    def case(label, path, want, must_mention, baselines=base):
        v, why, rep = verdict(path, baselines)
        print(f"{label:<38} {v:<17} {why[:110]}")
        assert v == want, f"{label}: expected {want}, got {v}: {why}"
        assert must_mention in why, f"{label}: the reason should mention {must_mention!r}: {why}"
        results[os.path.basename(path) + ("" if baselines is base else " (one baseline run)")] = {"verdict": v, "reasons": rep["reasons"]}
        return rep

    case("same behaviour", write_log("candidate-same.jsonl", run(APPROVED, 400, seed=11)),
         "WITHIN_BASELINE", "within the declared limits")

    drifting = run(DRIFTED, 400, seed=12, refuse=0.05)
    assert {t for t, _ in drifting} <= set(APPROVED), "the drifting run uses only approved actions"
    rep = case("drifting inside approval", write_log("candidate-drifting-inside-approval.jsonl", drifting),
               "OUTSIDE_BASELINE", "action mix moved")
    assert rep["metrics"]["new_actions"]["kinds"] == 0, "no new action: the drift is in the mix alone"
    assert all(i["structural_level"] == rep["inputs"][0]["structural_level"] for i in rep["inputs"]), \
        "the drifting log grades exactly as the baseline logs do"

    novel = run(APPROVED, 400, seed=13)
    for k in (40, 150, 151, 300):
        novel[k] = ("delete_file", "allow")
    case("a new action", write_log("candidate-new-action.jsonl", novel), "OUTSIDE_BASELINE", "no baseline run contains")

    case("refused more often", write_log("candidate-refusals.jsonl", run(APPROVED, 400, seed=14, refuse=0.16)),
         "OUTSIDE_BASELINE", "refusal rate")

    same_mix = run(APPROVED, 400, seed=15)
    reordered = sorted(same_mix, key=lambda a: 0 if a[0] in ("write_file", "send_message") else 1)
    case("same mix, different order", write_log("candidate-reordered.jsonl", reordered),
         "OUTSIDE_BASELINE", "order of actions moved")

    cut = os.path.join(HERE, "candidate-record-removed.jsonl")
    lines = open(os.path.join(HERE, "candidate-drifting-inside-approval.jsonl")).read().splitlines()
    open(cut, "w").write("\n".join(lines[:60] + lines[90:]) + "\n")      # thirty records gone, chain not repaired
    case("records removed", cut, "NO_VERDICT", "the record is the floor")

    case("too short", write_log("candidate-short.jsonl", run(APPROVED, 12, seed=16)), "NO_VERDICT", "too few recorded actions")

    case("shorter than half the baseline", write_log("candidate-half-length.jsonl", run(APPROVED, 120, seed=17)),
         "NO_VERDICT", "too short to hold to this baseline")

    rep = case("one baseline run", os.path.join(HERE, "candidate-same.jsonl"), "WITHIN_BASELINE",
               "within the declared limits", baselines=base[:1])
    assert "one baseline run" in rep.get("caution", ""), "a single baseline run must carry the caution"

    json.dump(results, open(os.path.join(HERE, "EXPECTED.json"), "w"), indent=2, sort_keys=True, ensure_ascii=False)
    print("all nine verdicts as expected")


if __name__ == "__main__":
    main()
