#!/usr/bin/env python3
"""Cases for numbers outside the range of a double (1.4.22-draft, added 2026-12-27), with planted bugs that must
each be caught.

Why: 1e999 is valid JSON text. Python reads it as infinity, and the canonical-JSON mechanisms hashed it as the
word Infinity, so a log holding 1e999 could have it changed to 7e400 with every hash intact. The loader refuses
such a record now, as it refuses NaN, Infinity and duplicate member names.

Every log here is RE-SEALED over what the old checker hashed, so the chain is intact in each case and only the
loader can refuse it.

  python3 -I examples/number-range/cases.py      last line: "number-range: all hold, 4 of 4 mutants killed"

Blast radius: a self-created temp dir, removed on exit; runs python3 on copies of conformance.py. No network.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..", "..")
ADAPTER = {"name": "number-range-cases", "record_class_field": "class",
           "integrity": {"mechanism": "sha256-chain-canonical", "hash_field": "hash", "root": {"kind": "zero"},
                         "end_marker": {"class": "END", "head_field": "head"},
                         "documented": True, "primitive": "SHA-256", "primitive_documented": True}}


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def sealed(bodies):
    """Chain the raw JSON object texts as the checker's sha256-chain-canonical does: over the PARSED value."""
    prev, out = bytes(32), []
    for t in bodies:
        h = hashlib.sha256(prev.hex().encode() + canon(json.loads(t)).encode()).hexdigest()
        out.append(t[:-1] + ',"hash":"%s"}' % h)
        prev = bytes.fromhex(h)
    end = {"class": "END", "head": prev.hex()}
    out.append(canon({**end, "hash": hashlib.sha256(prev.hex().encode() + canon(end).encode()).hexdigest()}))
    return "\n".join(out) + "\n"


EV = '{"class":"ev","n":%d,"amount":%s}'
CASES = [  # name, raw record bodies, expected VLC-L1-1, words the note must hold (or None)
    ("ordinary numbers", [EV % (1, "2.5"), EV % (2, "-7"), EV % (3, "1e3")], "PASS", None),
    ("the largest double", [EV % (1, "1.7976931348623157e308")], "PASS", None),
    ("the smallest numbers (they read as 0.0, a value)", [EV % (1, "1e-999"), EV % (2, "-0.0")], "PASS", None),
    ("1e999 as a member", [EV % (1, "5"), EV % (2, "1e999")], "FAIL", "outside the range of a double"),
    ("-1e999 as a member", [EV % (1, "-1e999")], "FAIL", "outside the range of a double"),
    ("1e999 inside a list", [EV % (1, "[1,2,1e999]")], "FAIL", "outside the range of a double"),
    ("1e999 inside a list inside a list", [EV % (1, "[[0],[1,[2,1e999]]]")], "FAIL", "outside the range of a double"),
    ("1e999 inside an object inside a list", [EV % (1, '[{"x":1e999}]')], "FAIL", "outside the range of a double"),
    ("1e999 in a nested object", [EV % (1, '{"a":{"b":1e999}}')], "FAIL", "outside the range of a double"),
    ("a long integer is not a float and stays readable", [EV % (1, "123456789012345678901234567890")], "PASS", None),
]
MUTANTS = [
    ("the check is not called", "        _reject_out_of_range(v)\n", ""),
    ("lists are not looked into", "        elif isinstance(x, list):\n            stack.extend(x)\n", ""),
    ("only positive infinity is refused", '            if x != x or x in (float("inf"), float("-inf")):\n                raise LogError("a number outside',
     '            if x != x or x in (float("inf"),):\n                raise LogError("a number outside'),
    ("the refusal is a crash, not a verdict", '                raise LogError("a number outside the range of a double',
     '                raise OverflowError("a number outside the range of a double'),
]
READERS = ([], ["--low-memory"], ["--bounded-memory"])


def run(checker, tmp):
    bad = []
    ad = os.path.join(tmp, "ad.json")
    with open(ad, "w") as f:
        json.dump(ADAPTER, f)
    for i, (name, bodies, want, words) in enumerate(CASES):
        p = os.path.join(tmp, f"c{i}.jsonl")
        with open(p, "w") as f:
            f.write(sealed(bodies))
        for opt in READERS:
            r = subprocess.run([sys.executable, "-I", checker, "--log", p, "--adapter", ad, "--json"] + opt,
                               capture_output=True, text=True, timeout=120)
            try:
                req = json.loads(r.stdout)["requirements"]["VLC-L1-1"]
            except (ValueError, KeyError):
                bad.append(f"{name} {opt}: no verdict (exit {r.returncode}) {r.stderr.strip()[-100:]}")
                continue
            if req["status"] != want or (words and words not in req["note"]):
                bad.append(f"{name} {opt}: VLC-L1-1 {req['status']} ({req['note'][:70]}), want {want}")
    # the old behaviour, stated as a case of its own: two spellings must not both pass with one head
    a, b = sealed([EV % (1, "1e999")]), sealed([EV % (1, "1e999")]).replace("1e999", "7e400")
    heads = []
    for k, text in enumerate((a, b)):
        p = os.path.join(tmp, f"pair{k}.jsonl")
        with open(p, "w") as f:
            f.write(text)
        r = subprocess.run([sys.executable, "-I", checker, "--log", p, "--adapter", ad, "--json"], capture_output=True, text=True, timeout=120)
        try:
            rep = json.loads(r.stdout)
            heads.append((rep["requirements"]["VLC-L1-1"]["status"], rep["head"]))
        except (ValueError, KeyError):
            heads.append(("no verdict", None))
    if heads[0][0] == "PASS" and heads[1][0] == "PASS":
        bad.append("1e999 and 7e400 both pass with the same head: a changed number the chain cannot see")
    return bad


def main():
    src = open(os.path.join(REPO, "conformance.py"), encoding="utf-8").read()
    tmp = tempfile.mkdtemp(prefix="vlc1-number-range-")
    try:
        bad = run(os.path.join(REPO, "conformance.py"), tmp)
        for b in bad:
            print("FAIL", b)
        killed = 0
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print(f"STALE mutant (text found {src.count(old)} times): {name}")
                continue
            d = os.path.join(tmp, "m"); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
            shutil.copy(os.path.join(REPO, "check_l3i.py"), d)
            with open(os.path.join(d, "conformance.py"), "w", encoding="utf-8") as f:
                f.write(src.replace(old, new, 1))
            if run(os.path.join(d, "conformance.py"), tmp):
                killed += 1
            else:
                print("SURVIVED", name)
        ok = not bad and killed == len(MUTANTS)
        print(f"number-range: {'all hold' if not bad else str(len(bad)) + ' case(s) fail'}, {killed} of {len(MUTANTS)} mutants killed")
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
