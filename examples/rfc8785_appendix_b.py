#!/usr/bin/env python3
"""RFC 8785 Appendix B (Table 1, number serialization samples), every row, against the serializer that
sha256-prev-jcs uses (conformance.canon_jcs_full's number path). NaN and Infinity have no JSON form and must be
refused. Blast radius: none (no files, no network). Exit 0 iff every row comes out as the RFC states.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import conformance as C  # noqa: E402

# (IEEE 754 hex, JSON representation; None = no representation) - RFC 8785 Appendix B, Table 1, in order.
ROWS = [
    ("0000000000000000", "0"), ("8000000000000000", "0"), ("0000000000000001", "5e-324"),
    ("8000000000000001", "-5e-324"), ("7fefffffffffffff", "1.7976931348623157e+308"),
    ("ffefffffffffffff", "-1.7976931348623157e+308"), ("4340000000000000", "9007199254740992"),
    ("c340000000000000", "-9007199254740992"), ("4430000000000000", "295147905179352830000"),
    ("7fffffffffffffff", None), ("7ff0000000000000", None),
    ("44b52d02c7e14af5", "9.999999999999997e+22"), ("44b52d02c7e14af6", "1e+23"),
    ("44b52d02c7e14af7", "1.0000000000000001e+23"), ("444b1ae4d6e2ef4e", "999999999999999700000"),
    ("444b1ae4d6e2ef4f", "999999999999999900000"), ("444b1ae4d6e2ef50", "1e+21"),
    ("3eb0c6f7a0b5ed8c", "9.999999999999997e-7"), ("3eb0c6f7a0b5ed8d", "0.000001"),
    ("41b3de4355555553", "333333333.3333332"), ("41b3de4355555554", "333333333.33333325"),
    ("41b3de4355555555", "333333333.3333333"), ("41b3de4355555556", "333333333.3333334"),
    ("41b3de4355555557", "333333333.33333343"), ("becbf647612f3696", "-0.0000033333333333333333"),
    ("43143ff3c1cb0959", "1424953923781206.2"),
]


def main():
    bad = 0
    for hx, want in ROWS:
        x = struct.unpack(">d", bytes.fromhex(hx))[0]
        try:
            got = C._es_number(x)
        except ValueError:
            got = None
        if got != want:
            bad += 1
            print(f"FAIL  {hx}: RFC {want!r}, got {got!r}")
    print(f"{len(ROWS) - bad}/{len(ROWS)} RFC 8785 Appendix B rows as stated")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
