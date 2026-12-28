#!/usr/bin/env python3
"""Build the implementer kit's test logs and their expected answers.

  python3 implement/build_vectors.py          write implement/vectors/ and implement/expected.json
  python3 implement/build_vectors.py --check  rebuild in memory; exit 1 if anything committed differs

The expected answers are not typed in: they are read from conformance.py. Each case also states the level its author
meant, and the build stops if the checker disagrees. Blast radius: implement/vectors/ and implement/expected.json."""
import hashlib
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import conformance  # noqa: E402

ZERO = "0" * 64
DIGEST = hashlib.sha256(b"allow /v1/chat").hexdigest()
DIGEST2 = hashlib.sha256(b"allow nothing").hexdigest()
PLAIN, POLICY = "generic-appjsonl", "generic-appjsonl-policy"


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def epoch(**k):
    return {"class": "EPOCH_START", "producer": "example/1.0", **k}


def ev(seq, **k):
    return {"class": "inference", "seq": seq, "route": "/v1/chat", "verdict": "allow", **k}


def cov(**k):
    return {"class": "COVERAGE", "attached": "/v1/chat", "unattached_here": "/v1/batch",
            "excluded_by_design": "/healthz", "basis": "every route on the listener is listed once", **k}


def drop(lost, a=None, b=None):
    d = {"class": "DROP", "lost": lost}
    if a is not None:
        d.update(from_seq=a, to_seq=b)
    return d


def seal(recs, end, rooted=False):
    """Chain recs, add the end marker. rooted: the chain starts from sha256(policy_digest) and record 0 carries it."""
    out, prev = [], ZERO
    for i, r in enumerate(recs):
        r = dict(r)
        if rooted and i == 0:
            prev = sha(str(r["policy_digest"]))
        else:
            prev = sha(prev + canon(r))
        out.append({**r, "hash": prev})
    if end is not None:
        e = {"class": "END", "head": prev, **end}
        out.append({**e, "hash": sha(prev + canon(e))})
    return out


def lines(recs):
    return [canon(r) for r in recs]


def blob(ls):
    return ("\n".join(ls) + "\n").encode()


def cases():
    six = [ev(i) for i in range(6)]
    full = {"records": 6, "lost_total": 0}
    good = seal([epoch(), cov()] + six, full)
    g = lines(good)
    pol = seal([epoch(policy_digest=DIGEST), cov()] + six, full, rooted=True)
    acc = [epoch(), ev(0), ev(1), drop(2, 2, 3), ev(4), ev(5)]
    acc_end = {"records": 4, "lost_total": 2}

    # --- one honest log per level
    yield "01-no-chain", PLAIN, 0, "The same events with no hashes at all.", \
        blob(lines([epoch(), cov()] + six + [{"class": "END", **full}]))
    yield "02-chain-only", PLAIN, 1, "Chained, but the end marker states no counts.", blob(lines(seal([epoch()] + six, {})))
    yield "03-loss-declared", PLAIN, 2, "Two records lost and declared. The DROP record is not an event.", \
        blob(lines(seal(acc, acc_end)))
    yield "04-no-coverage", PLAIN, 2, "Every count closes, but nothing says what was being watched.", \
        blob(lines(seal([epoch()] + six, full)))
    yield "05-coverage", PLAIN, 3, "Adds a coverage declaration. It is not an event either.", blob(g)
    yield "06-policy", POLICY, 4, "The chain is rooted in the policy digest.", blob(lines(pol))
    yield "07-policy-change", POLICY, 4, "The policy changes once, and the change is a record.", \
        blob(lines(seal([epoch(policy_digest=DIGEST), cov()] + six[:3]
                        + [{"class": "POLICY", "before": DIGEST, "after": DIGEST2}] + six[3:], full, rooted=True)))

    # --- honest logs that a careless reader refuses
    yield "08-key-order", PLAIN, 3, "Members arrive in another order. The hash is over sorted keys.", \
        blob([json.dumps(dict(reversed(list(r.items())))) for r in good])
    yield "09-non-ascii", PLAIN, 3, "A value holds non-ASCII text. It is escaped before hashing.", \
        blob([json.dumps(r, ensure_ascii=False) for r in
              seal([epoch(), cov()] + [ev(0, note="Größe geprüft 検証")] + six[1:], full)])
    yield "10-crlf-and-blank-lines", PLAIN, 3, "CRLF line ends and blank lines. Neither is part of a record.", \
        ("\r\n\r\n".join(g) + "\r\n").encode()
    yield "11-empty-category", PLAIN, 3, "A coverage category is present and empty. Empty is a statement; missing is not.", \
        blob(lines(seal([epoch(), cov(unattached_here="")] + six, full)))
    nob = cov()
    del nob["basis"]
    yield "12-no-basis", PLAIN, 3, "The declaration gives no basis. That is an attested requirement: the structural " \
        "level stays.", blob(lines(seal([epoch(), nob] + six, full)))

    # --- broken chains
    yield "13-edited", PLAIN, 0, "One value changed, no hash recomputed.", \
        blob(g[:4] + [g[4].replace('"allow"', '"block"')] + g[5:])
    yield "14-interior-removed", PLAIN, 0, "One record taken from the middle.", blob(g[:4] + g[5:])
    yield "15-swapped", PLAIN, 0, "Two neighbouring records exchanged.", blob(g[:4] + [g[5], g[4]] + g[6:])
    yield "16-last-event-removed", PLAIN, 0, "The last event removed, the end marker kept.", blob(g[:-2] + g[-1:])
    yield "17-end-removed", PLAIN, 0, "The end marker removed.", blob(g[:-1])
    cut = dict(good[-1], head=good[-3]["hash"])
    yield "18-end-head-rewritten", PLAIN, 0, "The last event removed and the end marker's head corrected, but not its " \
        "own hash.", blob(g[:-2] + [canon(cut)])
    noh = {k: v for k, v in good[-1].items() if k != "hash"}
    yield "19-end-not-chained", PLAIN, 0, "The end marker names the right head but carries no hash of its own.", \
        blob(g[:-1] + [canon(noh)])
    yield "20-duplicate-member", PLAIN, 0, "A record names a member twice. Two JSON parsers can read two different logs.", \
        blob(g[:4] + ['{"verdict":"block",' + g[4][1:]] + g[5:])
    ghost = blob(lines(seal([epoch(producer="example/1.\ufffd"), cov()] + six, full)))
    yield "21-invalid-utf8", PLAIN, 0, "One byte is not valid UTF-8, and the hashes fit the text a lenient decoder " \
        "makes of it.", ghost.replace(b"\\ufffd", b"\xff", 1)
    bad_head = [dict(r) for r in good[:-1]]
    e = {"class": "END", **full, "head": "ab" * 32}
    yield "22-wrong-head", PLAIN, 0, "The end marker is chained, but names a head that is not the log's.", \
        blob(lines(bad_head + [{**e, "hash": sha(good[-2]["hash"] + canon(e))}]))
    after = ev(6)
    yield "23-record-after-end", PLAIN, 0, "A correctly chained event follows the end marker.", \
        blob(g + [canon({**after, "hash": sha(good[-1]["hash"] + canon(after))})])

    # --- counts that do not hold
    yield "24-undeclared-loss", PLAIN, 1, "Seven produced, six delivered, nothing declared.", \
        blob(lines(seal([epoch(), cov()] + six, {"records": 7, "lost_total": 0})))
    yield "25-interval-mismatch", PLAIN, 1, "Declares two lost over an interval of three.", \
        blob(lines(seal([epoch(), cov(), ev(0), drop(2, 1, 3), ev(4), ev(5)], {"records": 3, "lost_total": 2})))
    yield "26-lost-but-delivered", PLAIN, 1, "Declares 1 and 2 lost, and record 2 is in the log.", \
        blob(lines(seal([epoch(), cov(), ev(0), drop(2, 1, 2), ev(2), ev(3)], {"records": 3, "lost_total": 2})))
    yield "27-no-interval", PLAIN, 1, "A loss declaration that does not say where.", \
        blob(lines(seal([epoch(), cov(), ev(0), drop(2), ev(3)], {"records": 2, "lost_total": 2})))
    yield "28-count-is-text", PLAIN, 1, 'The end marker says "6", not 6.', \
        blob(lines(seal([epoch(), cov()] + six, {"records": "6", "lost_total": 0})))

    # --- coverage declarations that do not hold
    yield "29-coverage-late", PLAIN, 2, "The declaration comes after the first event.", \
        blob(lines(seal([epoch(), ev(0), cov()] + six[1:], full)))
    noc = cov()
    del noc["unattached_here"]
    yield "30-category-missing", PLAIN, 2, "One of the three categories is missing.", \
        blob(lines(seal([epoch(), noc] + six, full)))
    yield "31-source-twice", PLAIN, 2, "One source is listed both as watched and as not watched.", \
        blob(lines(seal([epoch(), cov(unattached_here="/v1/batch,/v1/chat")] + six, full)))
    yield "32-second-declaration-bad", PLAIN, 2, "The first declaration is good, a later one is not.", \
        blob(lines(seal([epoch(), cov()] + six[:3] + [cov(attached="")] + six[3:], full)))

    yield "33-source-excluded-too", PLAIN, 2, "One source is listed both as watched and as excluded by design.", \
        blob(lines(seal([epoch(), cov(excluded_by_design="/healthz,/v1/chat")] + six, full)))

    # --- policies that do not hold
    yield "34-policy-swapped", POLICY, 0, "Another policy digest put in the first record. The root no longer matches.", \
        blob([lines(pol)[0].replace(DIGEST, DIGEST2)] + lines(pol)[1:])
    yield "35-root-hash-wrong", POLICY, 0, "Only the first record's own hash is wrong.", \
        blob([canon(dict(pol[0], hash="ab" * 32))] + lines(pol)[1:])
    yield "36-policy-not-a-digest", POLICY, 3, "The policy digest is the text \"v1\".", \
        blob(lines(seal([epoch(policy_digest="v1"), cov()] + six, full, rooted=True)))
    yield "37-policy-change-from-nowhere", POLICY, 3, "A change starts from a policy that was not in force.", \
        blob(lines(seal([epoch(policy_digest=DIGEST), cov()] + six[:3]
                        + [{"class": "POLICY", "before": DIGEST2, "after": DIGEST}] + six[3:], full, rooted=True)))
    yield "38-policy-change-incomplete", POLICY, 3, "A change that does not say what it changed to.", \
        blob(lines(seal([epoch(policy_digest=DIGEST), cov()] + six[:3]
                        + [{"class": "POLICY", "before": DIGEST}] + six[3:], full, rooted=True)))

    # --- the limit
    yield "39-rewritten-from-scratch", PLAIN, 3, "One event removed, then every number, count and hash redone. It scores " \
        "3: a keyless chain cannot show this. Only a head held outside the log can.", \
        blob(lines(seal([epoch(), cov()] + [ev(i) for i in range(5)], {"records": 5, "lost_total": 0})))

    # --- added 2026-12-28 (checker 1.4.22-draft): a number no double can hold
    huge = lines(seal([epoch(), cov()] + [ev(i, **({"cost": float("inf")} if i == 2 else {})) for i in range(6)], full))
    yield "40-number-out-of-range", PLAIN, 0, "One number is too large for a double (1e999). The hashes fit the word " \
        "Infinity, which is what a lenient parser makes of it, so 7e400 would fit them too.", \
        blob([ln.replace('"cost":Infinity', '"cost":1e999') for ln in huge])


def build():
    files, exp = {}, []
    with tempfile.TemporaryDirectory() as d:
        for name, ad, meant, why, data in cases():
            p = os.path.join(d, name + ".jsonl")
            with open(p, "wb") as f:
                f.write(data)
            rep = conformance.check(p, os.path.join(ROOT, "adapters", ad + ".json"))
            got = rep["structural_level"]
            if got != meant:
                sys.exit(f"{name}: written as level {meant}, the checker says {got}: {rep['requirements']}")
            files[name + ".jsonl"] = data
            exp.append({"log": f"vectors/{name}.jsonl", "adapter": f"adapters/{ad}.json", "level": got, "why": why})
    text = json.dumps({"kit": "vlc1-implementer-kit.v1", "level": "structural level, 0 to 4",
                       "answers_from": "conformance.py",
                       "cases": exp}, indent=1, ensure_ascii=False) + "\n"
    return files, text.encode()


def main():
    files, exp = build()
    vec = os.path.join(HERE, "vectors")
    if sys.argv[1:] == ["--check"]:
        bad = [n for n in sorted(set(files) | set(os.listdir(vec)))
               if n not in files or not os.path.exists(os.path.join(vec, n))
               or open(os.path.join(vec, n), "rb").read() != files[n]]
        if open(os.path.join(HERE, "expected.json"), "rb").read() != exp:
            bad.append("expected.json")
        print(f"{len(files)} cases; " + ("DIFFERENT: " + ", ".join(bad) if bad else "all as committed"))
        sys.exit(1 if bad else 0)
    if sys.argv[1:]:
        sys.exit(__doc__)
    os.makedirs(vec, exist_ok=True)
    for n, data in files.items():
        with open(os.path.join(vec, n), "wb") as f:
            f.write(data)
    with open(os.path.join(HERE, "expected.json"), "wb") as f:
        f.write(exp)
    print(f"wrote {len(files)} cases")


if __name__ == "__main__":
    main()
