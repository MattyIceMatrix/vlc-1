#!/usr/bin/env python3
"""Cases for very long integers (1.4.23-draft, added 2026-12-28), with planted bugs that must each be caught.

Why: Python stops reading an integer at 4,300 digits by default, and at 640 where its limit is set lowest. Before
this, a log holding an integer of 641 to 4,300 digits read as a log on one machine and as "not parseable as JSON" on
another, and one of 4,301 digits or more depended on the setting too. The loader now refuses an integer of more than
640 digits itself, so every machine gives the same answer for the same bytes. Reported, with the fix, by
Toshikatsu Oga (The HORIZONs Co., Ltd.).

Every case is run under three settings of Python's own limit (640, the default 4,300, and 0 for none) and by all
three readers, and the answer must be the same in all nine.

  python3 -I examples/integer-length/cases.py      last line: "integer-length: all hold, 4 of 4 mutants killed"

Blast radius: a self-created temp dir, removed on exit; runs python3 on copies of conformance.py. No network.
"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..", "..")
_spec = importlib.util.spec_from_file_location("number_range_cases", os.path.join(HERE, "..", "number-range", "cases.py"))
_nr = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_nr)
ADAPTER, sealed, EV = _nr.ADAPTER, _nr.sealed, _nr.EV

WORDS = "an integer of more than 640 digits"
CASES = [  # name, raw record bodies, expected VLC-L1-1, words the note must hold (or None)
    ("640 digits, the longest every Python reads", [EV % (1, "9" * 640)], "PASS", None),
    ("-640 digits (the sign is not a digit)", [EV % (1, "-" + "9" * 640)], "PASS", None),
    ("641 digits", [EV % (1, "5"), EV % (2, "9" * 641)], "FAIL", WORDS),
    ("-641 digits", [EV % (1, "-" + "9" * 641)], "FAIL", WORDS),
    ("4,300 digits, which the default Python still reads", [EV % (1, "1" * 4300)], "FAIL", WORDS),
    ("4,301 digits, which the default Python does not", [EV % (1, "1" * 4301)], "FAIL", WORDS),
    ("641 digits inside a list", [EV % (1, "[1,[2,%s]]" % ("7" * 641))], "FAIL", WORDS),
    ("641 digits in a nested object", [EV % (1, '{"a":{"b":%s}}' % ("7" * 641))], "FAIL", WORDS),
    ("5,000 digits inside a string is text, not a number", [EV % (1, '"%s"' % ("3" * 5000))], "PASS", None),
    ("a long fraction is a float, not a long integer", [EV % (1, "0." + "3" * 700)], "PASS", None),
]
MUTANTS = [
    ("the limit is not applied", '    if len(text.lstrip("-")) > MAX_INT_DIGITS:\n', "    if False:\n"),
    ("the limit is Python's default, 4300", "MAX_INT_DIGITS = 640\n", "MAX_INT_DIGITS = 4300\n"),
    ("the minus sign counts as a digit", 'if len(text.lstrip("-")) > MAX_INT_DIGITS', "if len(text) > MAX_INT_DIGITS"),
    ("the refusal is a crash, not a verdict", '        raise LogError("an integer of more than', '        raise OverflowError("an integer of more than'),
]
READERS = ([], ["--low-memory"], ["--bounded-memory"])
LIMITS = ("640", "4300", "0")


def run(checker, tmp):
    bad = []
    ad = os.path.join(tmp, "ad.json")
    with open(ad, "w") as f:
        json.dump(ADAPTER, f)
    for i, (name, bodies, want, words) in enumerate(CASES):
        p = os.path.join(tmp, f"c{i}.jsonl")
        with open(p, "w") as f:
            f.write(sealed_long(bodies))
        seen = set()
        for lim in LIMITS:
            for opt in READERS:
                r = subprocess.run([sys.executable, "-I", "-X", "int_max_str_digits=" + lim, checker, "--log", p,
                                    "--adapter", ad, "--json"] + opt, capture_output=True, text=True, timeout=120)
                try:
                    req = json.loads(r.stdout)["requirements"]["VLC-L1-1"]
                except (ValueError, KeyError):
                    bad.append(f"{name} limit {lim} {opt}: no verdict (exit {r.returncode}) {r.stderr.strip()[-100:]}")
                    continue
                seen.add((req["status"], req["note"]))
                if req["status"] != want or (words and words not in req["note"]):
                    bad.append(f"{name} limit {lim} {opt}: VLC-L1-1 {req['status']} ({req['note'][:70]}), want {want}")
        if len({s for s, _ in seen}) > 1:
            bad.append(f"{name}: the answer depends on Python's setting or on the reader")
    return bad


def sealed_long(bodies):
    """As number-range's sealed(), with this process's own integer limit lifted so the cases can be built."""
    old = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(0)
    try:
        return sealed(bodies)
    finally:
        sys.set_int_max_str_digits(old)


def main():
    src = open(os.path.join(REPO, "conformance.py"), encoding="utf-8").read()
    tmp = tempfile.mkdtemp(prefix="vlc1-integer-length-")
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
        print(f"integer-length: {'all hold' if not bad else str(len(bad)) + ' case(s) fail'}, {killed} of {len(MUTANTS)} mutants killed")
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
