#!/usr/bin/env python3
"""Cases for the signed checkpoint as an end marker (1.4.15-draft). Standard library only.

    python3 examples/third-party/secure-log-live/checkpoint_cases.py

Each case edits the captured sealed log or the adapter in a temporary directory and
asserts what the checker says. No signing key exists here (the capture never wrote
one), so no case can produce a valid new signature: that is the point of the cases.
Prints one line per case; exits 1 if any does not come out as stated.
"""
import copy, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
ROWS = [json.loads(l) for l in open(os.path.join(HERE, "..", "secure-log-live-sealed.jsonl"), encoding="utf-8")]
ADAPTER = json.load(open(os.path.join(ROOT, "adapters", "secure-log-live.json"), encoding="utf-8"))


def run(d, name, rows, adapter, *extra):
    lp, ap = os.path.join(d, name + ".jsonl"), os.path.join(d, name + ".adapter.json")
    with open(lp, "w", newline="\n", encoding="utf-8") as f:
        f.write("".join(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n" for r in rows))
    json.dump(adapter, open(ap, "w", encoding="utf-8"))
    p = subprocess.run([sys.executable, os.path.join(ROOT, "conformance.py"), "--log", lp, "--adapter", ap,
                        "--json", *extra], capture_output=True, text=True)
    try:
        r = json.loads(p.stdout)
        q = r["requirements"]
        return r["structural_level"], q["VLC-L1-1"]["status"], q.get("VLC-L1-3", {}).get("status", "-")
    except (ValueError, KeyError):
        return "ERROR", p.returncode, "-"


def main():
    bad = 0
    entries, ck = ROWS[:-1], ROWS[-1]
    with tempfile.TemporaryDirectory() as d:
        def case(name, want, rows=ROWS, adapter=ADAPTER, extra=()):
            nonlocal bad
            got = run(d, name, rows, adapter, *extra)
            ok = got == want
            bad += not ok
            print(("ok    " if ok else "FAIL  ") + f"{name}: level {got[0]}, VLC-L1-1 {got[1]}, VLC-L1-3 {got[2]}"
                  + ("" if ok else f" (expected {want})"))

        case("as-captured", (1, "PASS", "PASS"))
        # The attack EXT-022 describes: drop the last entry and copy the new last hash and
        # number into the checkpoint. No hash is computed. The signature no longer covers it.
        c = dict(ck, last_entry_hash=entries[-2]["entry_hash"], seq_end=entries[-2]["seqno"])
        case("tail-dropped-checkpoint-rewritten", (0, "PASS", "FAIL"), entries[:-1] + [c])
        # ...and a head supplied by hand does not rescue a checkpoint whose signature is wrong
        case("tail-dropped-and-head-supplied", (0, "PASS", "FAIL"), entries[:-1] + [c],
             extra=("--expect-head", entries[-2]["entry_hash"]))
        c = dict(ck, signature=("0" if ck["signature"][0] != "0" else "1") + ck["signature"][1:])
        case("signature-edited", (0, "PASS", "FAIL"), entries + [c])
        c = dict(ck, merkle_root="00" * 32)
        case("merkle-root-edited", (0, "PASS", "FAIL"), entries + [c])
        c = dict(ck, closed_at=ck["closed_at"].replace("2026", "2027"))
        case("signed-timestamp-edited", (0, "PASS", "FAIL"), entries + [c])
        a = copy.deepcopy(ADAPTER)
        a["integrity"]["end_marker"]["signed_checkpoint"]["public_key"] = "11" * 32
        case("another-key-in-the-adapter", (0, "PASS", "FAIL"), adapter=a)
        # the log's own copy of the key is not read: changing it changes nothing
        case("key-on-the-log-line-edited", (1, "PASS", "PASS"), entries + [dict(ck, public_key="22" * 32)])
        a = copy.deepcopy(ADAPTER)
        a["integrity"]["end_marker"]["signed_checkpoint"]["constants"]["policy_hash"] = "ab" * 32
        case("non-zero-policy-hash-declared", (0, "PASS", "FAIL"), adapter=a)
        a = copy.deepcopy(ADAPTER)
        a["integrity"]["end_marker"]["self_bound"] = True
        got = run(d, "declared-self-bound", ROWS, a)
        ok = got[0] == "ERROR"
        bad += not ok
        print(("ok    " if ok else "FAIL  ") + f"declared-self-bound: adapter refused (exit {got[1]})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
