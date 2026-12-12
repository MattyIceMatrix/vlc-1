#!/usr/bin/env python3
"""Was the action still authorized when it was taken? A companion tool, not a VLC-1 level.

Added 2026-12-12, for the question in the IETF SCITT "Trust Withdrawal" thread and the agentproto
"authorization freshness" thread: a withdrawal is registered, an agent acts the same day, and a
verifier wants to know which came first. This tool answers only what the records can prove, and it
never trusts a timestamp for order.

Two shapes:

  ONE CHAIN   the withdrawals and the actions are records in the same hash-chained log.
              Order is fixed by the chain. Each action is AUTHORIZED_IN_ORDER (no withdrawal of
              its subject earlier in the chain) or AFTER_WITHDRAWAL.

  TWO LOGS    the actions are in one log and the withdrawals in another (a registry, such as a
              SCITT transparency service). Two chains have no common order of their own. An action
              is decidable only if it carries an ANCHOR: the hash of the registry record the agent
              checked before acting. Then:
                ACTED_AFTER_VISIBLE_WITHDRAWAL  the withdrawal is at or before the anchor: it was
                                                already in the state the agent checked
                AUTHORIZED_AS_OF_ANCHOR         it was not; if it appears later in the registry,
                                                the report says how many registry records later
                                                (freshness is then a policy question, not a fact
                                                the records settle)
                NO_VERDICT                      no anchor, or an anchor the registry does not hold

Every input log is graded by the VLC-1 checker first. A log below the floor (default structural
L2) gets no verdict at all: an incomplete log can hide the withdrawal or the action.

    python3 tools/authorized_at.py --adapter A --log actions.jsonl [--registry R --registry-adapter RA]
        [--action-class action] [--withdrawal-class withdrawal] [--subject-field subject]
        [--anchor-field anchor] [--floor 2]

Exit 0: every action authorized. Exit 1: any action after a withdrawal. Exit 2: any NO_VERDICT, or usage.
Blast radius: reads the logs and adapters named on the command line; writes nothing. No network.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from conformance import check  # noqa: E402

AUTHORIZED_IN_ORDER = "AUTHORIZED_IN_ORDER"
AFTER_WITHDRAWAL = "AFTER_WITHDRAWAL"
AUTHORIZED_AS_OF_ANCHOR = "AUTHORIZED_AS_OF_ANCHOR"
ACTED_AFTER_VISIBLE_WITHDRAWAL = "ACTED_AFTER_VISIBLE_WITHDRAWAL"
NO_VERDICT = "NO_VERDICT"


def records(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def grade(path, adapter, floor):
    r = check(path, adapter)
    s = r.get("structural_level")
    return {"log": os.path.basename(path), "structural_level": s, "attested_level": r.get("attested_level"),
            "head": r.get("head"), "meets_floor": isinstance(s, int) and s >= floor}


def one_chain(recs, action_class, withdrawal_class, subject_field):
    out, withdrawn = [], {}
    for i, r in enumerate(recs):
        c, subj = r.get("class"), r.get(subject_field)
        if c == withdrawal_class:
            withdrawn.setdefault(subj, i)
        elif c == action_class:
            if subj in withdrawn:
                out.append({"index": i, "subject": subj, "verdict": AFTER_WITHDRAWAL,
                            "why": f"a withdrawal of this subject is record {withdrawn[subj]}, earlier in the same chain"})
            else:
                out.append({"index": i, "subject": subj, "verdict": AUTHORIZED_IN_ORDER,
                            "why": "no withdrawal of this subject comes earlier in the chain"})
    return out


def two_logs(actions, registry, action_class, withdrawal_class, subject_field, anchor_field):
    pos = {r.get("hash"): i for i, r in enumerate(registry) if isinstance(r.get("hash"), str)}
    first_w = {}
    for i, r in enumerate(registry):
        if r.get("class") == withdrawal_class:
            first_w.setdefault(r.get(subject_field), i)
    out = []
    for i, r in enumerate(actions):
        if r.get("class") != action_class:
            continue
        subj, anchor = r.get(subject_field), r.get(anchor_field)
        v = {"index": i, "subject": subj}
        w = first_w.get(subj)
        if not anchor:
            v.update(verdict=NO_VERDICT, why="the action names no registry state it checked; two separate "
                     "chains have no common order, so before/after cannot be decided")
        elif anchor not in pos:
            v.update(verdict=NO_VERDICT, why="the anchor is not the hash of any record in the registry log")
        elif w is not None and w <= pos[anchor]:
            v.update(verdict=ACTED_AFTER_VISIBLE_WITHDRAWAL, anchor_index=pos[anchor], withdrawal_index=w,
                     why="the withdrawal was already in the registry state the agent checked")
        else:
            v.update(verdict=AUTHORIZED_AS_OF_ANCHOR, anchor_index=pos[anchor],
                     why="no withdrawal of this subject in the registry state the agent checked")
            if w is not None:
                v["withdrawn_later_by_records"] = w - pos[anchor]
                v["why"] += (f"; a withdrawal appears {w - pos[anchor]} registry record(s) later, so how "
                             "fresh the check had to be is a policy question the records do not settle")
        out.append(v)
    return out


def evaluate(adapter, log, registry=None, registry_adapter=None, action_class="action",
             withdrawal_class="withdrawal", subject_field="subject", anchor_field="anchor", floor=2):
    inputs = [grade(log, adapter, floor)]
    if registry:
        inputs.append(grade(registry, registry_adapter or adapter, floor))
    rep = {"tool": "authorized_at 0.1 (companion tool, not a VLC-1 level)", "floor": floor, "inputs": inputs}
    if not all(g["meets_floor"] for g in inputs):
        bad = [g["log"] for g in inputs if not g["meets_floor"]]
        rep.update(verdict=NO_VERDICT, actions=[],
                   reasons=[f"below the floor (structural L{floor}): {', '.join(bad)}; an incomplete log "
                            "can hide a withdrawal or an action, so nothing is decided over it"])
        return rep
    if registry:
        acts = two_logs(records(log), records(registry), action_class, withdrawal_class, subject_field, anchor_field)
    else:
        acts = one_chain(records(log), action_class, withdrawal_class, subject_field)
    verdicts = {a["verdict"] for a in acts}
    if not acts:
        overall = NO_VERDICT
    elif NO_VERDICT in verdicts:
        overall = NO_VERDICT
    elif verdicts & {AFTER_WITHDRAWAL, ACTED_AFTER_VISIBLE_WITHDRAWAL}:
        overall = "ACTION_AFTER_WITHDRAWAL"
    else:
        overall = "ALL_AUTHORIZED"
    counts = {}
    for a in acts:
        counts[a["verdict"]] = counts.get(a["verdict"], 0) + 1
    rep.update(verdict=overall, counts=counts, actions=acts,
               reasons=["no action records" if not acts else
                        ", ".join(f"{k}: {v}" for k, v in sorted(counts.items()))],
               does_not_claim=[
                   "When anything happened in wall-clock time: order comes from the chains and anchors only.",
                   "That the withdrawal or the action was right, or that the registry is honest.",
                   "Anything about actions the log does not record.",
                   "That a log was not rewritten whole by whoever holds it: a re-chained log passes. "
                   "Compare its head with one you held earlier (conformance.py --expect-head).",
               ])
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--registry")
    ap.add_argument("--registry-adapter")
    ap.add_argument("--action-class", default="action")
    ap.add_argument("--withdrawal-class", default="withdrawal")
    ap.add_argument("--subject-field", default="subject")
    ap.add_argument("--anchor-field", default="anchor")
    ap.add_argument("--floor", type=int, default=2)
    a = ap.parse_args(argv)
    try:
        rep = evaluate(a.adapter, a.log, a.registry, a.registry_adapter, a.action_class,
                       a.withdrawal_class, a.subject_field, a.anchor_field, a.floor)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(rep, indent=2, sort_keys=True))
    return {"ALL_AUTHORIZED": 0, "ACTION_AFTER_WITHDRAWAL": 1}.get(rep["verdict"], 2)


if __name__ == "__main__":
    sys.exit(main())
