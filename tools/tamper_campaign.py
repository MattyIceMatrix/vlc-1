#!/usr/bin/env python3
"""Tamper campaign: every systematic edit of a log, graded with and without an independently held head.

For each target log the campaign builds tampered copies -- delete each record, swap each neighbouring pair,
duplicate each record, flip one character in each field value, change each number by +1, truncate the tail
by 1..3 records, reorder every record's keys (a harmless change), and the same deletions RESEALED: the chain
recomputed with this checker's own hash recipe, as a forger who knows the format but not the held head would.
Each copy is graded twice: anchored (--expect-head, the honest head held out of band) and log-alone.

A copy that changes content and still grades at the honest level is reported:
  anchored   any such copy is a checker defect -- the campaign fails (exit 1);
  log-alone  only resealed copies are expected to pass: VLC-1 says on a log alone L1 establishes chain
             consistency, not resistance to a complete rewrite (SPEC 4). Any OTHER log-alone pass is a defect.
A harmless key reorder must keep the honest level, or that is a defect (over-refusal).

Targets: the plain L2 example (sha256-chain-canonical, declared loss) and the JIDEC-shape signed v1.1 trail
(record-bound, signed checkpoints, windowed declarations; operator key pinned in both modes).

Usage: python3 tools/tamper_campaign.py [--json OUT]
Blast radius: reads the repository; writes only a self-created temp dir (removed) and OUT if given.
"""
import argparse, copy, hashlib, json, os, shutil, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import conformance as C  # noqa: E402

J = "examples/third-party/jidec-l2-real-shape-synthetic/"
TARGETS = {
    "plain-l2": dict(log="examples/L2-accounted.jsonl", adapter="adapters/generic-appjsonl.json", key=None),
    "signed-jidec": dict(log=J + "trails-v1_1/honest/export.jsonl", adapter=J + "adapter-l2-record-bound.json",
                         key=J + "trails-v1_1/operator_key.json"),
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def reseal_plain(objs, ad):
    """sha256-chain-canonical: hash = sha256(hex(prev) + canon(record without hash)); END carries the head."""
    hf = ad["integrity"]["hash_field"]
    em = ad["integrity"]["end_marker"]
    prev = bytes.fromhex(ad["integrity"]["root"]["value"])
    out = []
    for o in objs:
        o = dict(o)
        if o.get(ad["record_class_field"]) == em["class"]:
            o[em["head_field"]] = prev.hex()
            n = [x for x in out if x.get(ad["record_class_field"]) not in ad["marker_classes"]]
            if "records" in o:
                o["records"] = sum(1 for x in n if x.get(ad["record_class_field"]) != ad["loss"]["declaration_class"])
        o.pop(hf, None)
        h = sha(prev.hex().encode() + C.canon(o).encode())
        o[hf] = h
        prev = bytes.fromhex(h)
        out.append(o)
    return out


def reseal_signed(objs, ad):
    """JIDEC shape: entry_sha256 over canonical {n, schema, claim_sha256, created_at, prev_entry_sha256};
    the end marker over {n, schema, prev_entry_sha256, head}. Records are not re-signed (no key)."""
    out, prev = [], "0" * 64
    for o in objs:
        o = dict(o)
        if o.get("schema") == "jidec-head-v1":
            o["head"] = o["prev_entry_sha256"] = prev
            o["n"] = out[-1]["n"] if out else 0
            o["entry_sha256"] = sha(C.canon({k: o[k] for k in ("n", "schema", "prev_entry_sha256", "head")}).encode())
        else:
            o["prev_entry_sha256"] = prev
            o["entry_sha256"] = sha(C.canon({k: o[k] for k in ("n", "schema", "claim_sha256", "created_at",
                                                                 "prev_entry_sha256")}).encode())
        prev = o["entry_sha256"]
        out.append(o)
    return out


def flip(v):
    if isinstance(v, str) and v:
        c = v[len(v) // 2]
        return v[:len(v) // 2] + ("0" if c != "0" else "1") + v[len(v) // 2 + 1:]
    if isinstance(v, bool):
        return not v
    if isinstance(v, (int, float)):
        return v + 1
    return None


def variants(objs, ad, name):
    n = len(objs)
    is_marker = lambda o: (o.get("schema") == "jidec-head-v1") if name == "signed-jidec" \
        else o.get(ad["record_class_field"]) in ad["marker_classes"]
    reseal = reseal_signed if name == "signed-jidec" else reseal_plain
    for i in range(n):
        if is_marker(objs[i]):
            continue
        cut = objs[:i] + objs[i + 1:]
        yield f"delete[{i}]", cut, True, False
        yield f"delete+reseal[{i}]", reseal(cut, ad), True, True
        yield f"duplicate[{i}]", objs[:i + 1] + [objs[i]] + objs[i + 1:], True, False
        if i + 1 < n and not is_marker(objs[i + 1]):
            yield f"swap[{i},{i+1}]", objs[:i] + [objs[i + 1], objs[i]] + objs[i + 2:], True, False
        for k, v in objs[i].items():
            w = flip(v)
            if w is None or w == v:
                continue
            e = copy.deepcopy(objs); e[i][k] = w
            yield f"edit[{i}].{k}", e, True, False
            if name == "plain-l2" and k != ad["integrity"]["hash_field"]:
                yield f"edit+reseal[{i}].{k}", reseal(e, ad), True, True
    for t in (1, 2, 3):
        body = [o for o in objs if not is_marker(o)]
        kept = [o for o in objs if not is_marker(o)][:-t] if t < len(body) else []
        marks = [o for o in objs if is_marker(o)]
        if kept:
            yield f"truncate-tail[{t}]+reseal", reseal(([marks[0]] if name == "plain-l2" and marks and
                                                         marks[0] is objs[0] else []) + kept +
                                                        ([marks[-1]] if marks and marks[-1] is objs[-1] else []), ad), True, True
    yield "reorder-keys (harmless)", [dict(sorted(o.items(), reverse=True)) for o in objs], False, False


def grade(path, adapter, head, key):
    try:
        return C.check(path, adapter, expect_head=head, operator_key=key)["structural_level"]
    except Exception:
        return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json")
    a = ap.parse_args()
    td = tempfile.mkdtemp(prefix="tamper-")
    report, defects = {}, []
    try:
        for name, t in TARGETS.items():
            adapter = os.path.join(REPO, t["adapter"]); ad = json.load(open(adapter))
            key = json.load(open(os.path.join(REPO, t["key"])))["operator_public_key"] if t["key"] else None
            log = os.path.join(REPO, t["log"])
            honest = C.check(log, adapter, operator_key=key)
            head, lvl = honest["head"], honest["structural_level"]
            objs = [json.loads(l) for l in open(log, encoding="utf-8") if l.strip()]
            rows = []
            for vid, vobjs, changes, resealed in variants(objs, ad, name):
                p = os.path.join(td, "v.jsonl")
                with open(p, "w", encoding="utf-8") as f:
                    f.write("".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n" for o in vobjs))
                an, la = grade(p, adapter, head, key), grade(p, adapter, None, key)
                row = {"variant": vid, "changes_content": changes, "resealed": resealed,
                       "anchored": an, "log_alone": la}
                if changes and an >= lvl:
                    defects.append(f"{name} {vid}: anchored L{an} = honest L{lvl}")
                if changes and la >= lvl and not resealed:
                    defects.append(f"{name} {vid}: log-alone L{la} = honest L{lvl}, not resealed")
                if not changes and an < lvl:
                    defects.append(f"{name} {vid}: harmless change graded L{an} < L{lvl}")
                rows.append(row)
            caught_an = sum(r["changes_content"] and r["anchored"] < lvl for r in rows)
            n_ch = sum(r["changes_content"] for r in rows)
            res = [r for r in rows if r["resealed"]]
            pass_la = [r["variant"] for r in res if r["log_alone"] >= lvl]
            report[name] = {"honest_level": lvl, "variants": len(rows), "content_changes": n_ch,
                            "caught_anchored": caught_an, "resealed": len(res),
                            "resealed_passing_log_alone": pass_la, "rows": rows}
            print(f"{name}: honest L{lvl}; {len(rows)} variants, {n_ch} change content; anchored caught "
                  f"{caught_an}/{n_ch}; log-alone: {len(pass_la)}/{len(res)} resealed copies still grade L{lvl}")
    finally:
        shutil.rmtree(td, ignore_errors=True)
    if a.json:
        json.dump({"report": report, "defects": defects}, open(a.json, "w"), indent=1)
    for d in defects:
        print("DEFECT", d)
    print("TAMPER CAMPAIGN", "PASS" if not defects else f"FAIL ({len(defects)})")
    sys.exit(1 if defects else 0)


if __name__ == "__main__":
    main()
