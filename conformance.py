#!/usr/bin/env python3
"""
VLC-1 conformance checker -- vendor-neutral.

    ./conformance.py --log <file> --adapter <adapter.json> [--json]
                     [--expect N] [--expect-structural N]
                     [--expect-root HEX] [--expect-head HEX] [--expect-prefix-head HEX[@N|#K]] [--entry-field FIELD]
                     [--mutate M]

Reads ANY log, in any field naming, given a small declarative adapter that maps
the producer's field names onto the abstract quantities of VLC-1 clauses 4-7.
Reports the level ACTUALLY DEMONSTRATED and the exact requirement IDs that
failed.  It never reports the level a producer claims.

Design constraints, from SPEC.md Annex C:
  * adapters are DATA, not code -- no adapter may execute anything;
  * no requirement check is hard-coded to one vendor's mechanism;
  * every level must be reachable by an application-layer producer.

Programmatic use (standard library only, no global state):

    from conformance import check, AdapterError, UsageError
    report = check("log.jsonl", "adapters/x.json", expect_head=None)
    report["structural_level"], report["attested_level"]

check() returns exactly the object --json prints. A log that is empty, not
UTF-8, not JSON or otherwise not a log is a VERDICT (L0, reason under
VLC-L1-1), not an error.

Exit codes (EXT-023):
  0  the run completed and a report was printed (whatever level it shows),
     and every --expect / --expect-structural given was met;
  1  the run completed but a level given with --expect or
     --expect-structural was not the level demonstrated;
  2  no verdict was possible: a usage error (bad arguments, a log file that
     cannot be opened, an anchor that is not 64 hex characters, an unknown
     mutation) or an adapter error (unreadable, not JSON, or malformed).
     With --json, stdout carries {"error": "usage"|"adapter", "message": ...}.
"""
import argparse, hashlib, json, os, re, shutil, sys, tempfile

VERSION = "VLC-1 1.4.23-draft"

PASS, FAIL, NA = "PASS", "FAIL", "n/a"


class LogError(Exception):
    """The delivered set is not readable as a log. Not an adapter fault, and
    not a crash: it is exactly what a verifier should report as L0."""


class AdapterError(ValueError):
    """The adapter is unreadable or malformed. No verdict is possible: the
    checker does not know how to read the log. Exit status 2 (EXT-023)."""


class UsageError(ValueError):
    """A request the checker cannot act on: a missing log file, an anchor that
    is not 64 hex characters, an unknown mutation. Exit status 2 (EXT-023)."""


# ===========================================================================
# canonicalisation helpers
# ===========================================================================
def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha256_hex(b):
    if isinstance(b, str):
        b = b.encode()
    return hashlib.sha256(b).hexdigest()


def dig(rec, path):
    """Field lookup, dotted path, tolerant of absence."""
    if path is None:
        return None
    cur = rec
    for part in str(path).split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def as_list(v):
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x) for x in v if str(x) != ""]
    return [x for x in re.split(r"[,\s]+", str(v)) if x]


# ===========================================================================
# the log model -- what every adapter must produce
# ===========================================================================
class Rec:
    __slots__ = ("i", "raw", "obj", "cls", "hash")

    def __init__(self, i, raw, obj, cls, h):
        self.i, self.raw, self.obj, self.cls, self.hash = i, raw, obj, cls, h


def _no_duplicate_names(pairs):
    # RFC 7493 I-JSON 2.3: duplicate member names make a record mean different
    # things to a last-wins and a first-wins parser, and the canonical-JSON
    # mechanisms hash the PARSED record, so the edit changes no hash.
    d = {}
    for k, v in pairs:
        if k in d:
            raise LogError(f"duplicate member name {k!r}: two parsers can read different values")
        _reject_out_of_range(v)
        d[k] = v
    return d


# 1.4.22-draft (found in the line-by-line review of 27 Dec 2026). A number too large for a double, 1e999 say, is
# valid JSON text and is read as infinity; _reject_nonfinite never sees it, because it is not the literal
# "Infinity". The canonical-JSON mechanisms then hashed it as the word Infinity, so 1e999 could be changed to 7e400
# in a delivered log with every hash intact. A value the canonical form cannot write is not a value a record can
# be bound over, so it is refused as NaN and Infinity are. Called for every member value as it is parsed (every
# object's members pass through _no_duplicate_names); lists are walked without recursion, objects inside them
# have already been checked by their own call.
def _reject_out_of_range(v):
    stack = [v]
    while stack:
        x = stack.pop()
        if isinstance(x, float):
            if x != x or x in (float("inf"), float("-inf")):
                raise LogError("a number outside the range of a double (it reads as infinity): "
                               "not representable in canonical JSON")
        elif isinstance(x, list):
            stack.extend(x)


def _reject_nonfinite(tok):
    raise LogError(f"non-finite number {tok}: not representable in canonical JSON")


# 1.4.23-draft (2026-12-28; the limit and this function are Toshikatsu Oga's, The HORIZONs Co., Ltd.). Python stops
# reading an integer at 4,300 digits by default, and at whatever sys.set_int_max_str_digits or
# PYTHONINTMAXSTRDIGITS says, which may be as low as 640. So the same log read as a log on one machine and as "not
# parseable as JSON" on another. 640 (sys.int_info.str_digits_check_threshold) is the one length every Python
# reads whatever its setting, so the loader has a limit of its own and gives one answer everywhere.
MAX_INT_DIGITS = 640


def _bounded_int(text):
    if len(text.lstrip("-")) > MAX_INT_DIGITS:
        raise LogError("an integer of more than %d digits: not every reader can hold it" % MAX_INT_DIGITS)
    return int(text)


def load(path, ad):
    """Read the delivered set. Raises UsageError when the file cannot be read at
    all (no verdict is possible) and LogError when it can be read but is not a
    log (the verdict is L0, with the reason)."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise UsageError(f"log not readable: {path}: {e.strerror or e}")
    # EXT-024. Decoded with errors="replace", every undecodable byte sequence
    # became U+FFFD before hashing, so two logs differing only in which invalid
    # bytes they carried hashed identically under the canonical-JSON mechanisms.
    # An undecodable line is not a record; the delivered set is unreadable.
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        line = data.count(b"\n", 0, e.start) + 1
        raise LogError(f"line {line} is not valid UTF-8 (byte offset {e.start}); "
                       f"an undecodable record cannot be hashed as delivered")
    # universal newlines, as text-mode open() gave the checker before
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [l for l in text.split("\n") if l.strip()]
    if not lines:
        raise LogError("the delivered set is empty: no record to verify")
    hf = ad["integrity"].get("hash_field")
    cf = ad.get("record_class_field")
    out = []
    for i, l in enumerate(lines):
        try:
            o = json.loads(l, object_pairs_hook=_no_duplicate_names,
                           parse_constant=_reject_nonfinite, parse_int=_bounded_int)
        except LogError as e:
            raise LogError(f"record {i}: {e}")
        except Exception:
            raise LogError(f"record {i} is not parseable as JSON")
        if not isinstance(o, dict):
            raise LogError(f"record {i} is not a JSON object")
        rb = ad.get("record_binding")
        if rb:
            _bind_record(o, i, rb)
        h = dig(o, hf)
        # a hash that is not a string is no binding; it used to reach re.escape
        # and dict keys and crash the checker (EXT-023)
        cls = dig(o, cf) if cf else "?"
        if rb and cf and cls is None and rb.get("unbound_class_field"):
            # a line that carries no bound record (the end marker) is classed by
            # a field of the line itself
            cls = dig(o, rb["unbound_class_field"])
        out.append(Rec(i, l, o, str(cls) if cf else "?", h if isinstance(h, str) else None))
    return out


# 1.4.20-draft, opt-in (--low-memory / check(..., low_memory=True)). Found by
# the 2026-12-18 flood audit (finding C-1): load() holds the whole file three
# times over while it reads, and then every record's parsed dict for the whole
# run -- about 1.4 KB a record on a 200-byte line, so a billion-record day
# needs terabytes. Under this option the delivered set is read twice, line by
# line: once to prove it is UTF-8 (so the error a reader gets is the same one
# load() gives, for the same byte), once to parse. Each record then keeps only
# its line, class and hash; its parsed form is rebuilt from the line each time
# a level check reads it. The verdict is required to be identical to load()'s,
# report for report and error for error (tools/low_memory_parity.py, with the
# planted bugs in tools/mutate_low_memory.py). It trades time for memory: the
# levels and every requirement are computed exactly as without the option.
class LeanRec:
    __slots__ = ("i", "raw", "cls", "hash", "_rb")

    def __init__(self, i, raw, cls, h, rb):
        self.i, self.raw, self.cls, self.hash, self._rb = i, raw, cls, h, rb

    @property
    def obj(self):
        # already parsed and bound once by load_lean, so this cannot raise
        o = json.loads(self.raw, object_pairs_hook=_no_duplicate_names,
                       parse_constant=_reject_nonfinite, parse_int=_bounded_int)
        if self._rb:
            _bind_record(o, self.i, self._rb)
        return o


def _lean_lines(path):
    """Yield the delivered set's non-blank lines, exactly as load() splits them
    (universal newlines, blank lines dropped), reading one line at a time."""
    with open(path, "rb") as f:
        for chunk in f:
            # chunks end at b"\n", which is never inside a UTF-8 sequence, and a
            # "\r\n" pair is never split across two of them
            text = chunk.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
            for l in text.split("\n"):
                if l.strip():
                    yield l


def _lean_records(path, ad):
    """Yield load()'s records one at a time, in bounded memory per record. Same verdicts, same errors."""
    try:
        with open(path, "rb") as f:
            offset, newlines = 0, 0
            for chunk in f:
                try:
                    chunk.decode("utf-8")
                except UnicodeDecodeError as e:
                    start = offset + e.start
                    line = newlines + chunk.count(b"\n", 0, e.start) + 1
                    raise LogError(f"line {line} is not valid UTF-8 (byte offset {start}); "
                                   f"an undecodable record cannot be hashed as delivered")
                offset += len(chunk)
                newlines += chunk.count(b"\n")
    except OSError as e:
        raise UsageError(f"log not readable: {path}: {e.strerror or e}")
    hf = ad["integrity"].get("hash_field")
    cf = ad.get("record_class_field")
    rb = ad.get("record_binding")
    try:
        for i, l in enumerate(_lean_lines(path)):
            try:
                o = json.loads(l, object_pairs_hook=_no_duplicate_names,
                               parse_constant=_reject_nonfinite, parse_int=_bounded_int)
            except LogError as e:
                raise LogError(f"record {i}: {e}")
            except Exception:
                raise LogError(f"record {i} is not parseable as JSON")
            if not isinstance(o, dict):
                raise LogError(f"record {i} is not a JSON object")
            if rb:
                _bind_record(o, i, rb)
            h = dig(o, hf)
            cls = dig(o, cf) if cf else "?"
            if rb and cf and cls is None and rb.get("unbound_class_field"):
                cls = dig(o, rb["unbound_class_field"])
            yield LeanRec(i, l, sys.intern(str(cls)) if cf else "?",
                          h if isinstance(h, str) else None, rb)
    except OSError as e:
        raise UsageError(f"log not readable: {path}: {e.strerror or e}")


def load_lean(path, ad):
    """load(), keeping each record's line only."""
    out = list(_lean_records(path, ad))
    if not out:
        raise LogError("the delivered set is empty: no record to verify")
    return out


# 1.4.21-draft, opt-in (--bounded-memory / check(..., bounded_memory=True)).
# The rest of finding C-1: --low-memory still keeps every line, so memory grows
# with the log. Under this option the records are written once to an unnamed
# temporary file (about the size of the log, gone when the run ends) and read
# back from it; memory holds one file position per SPOOL_STEP records. What is
# graded is the private copy, so a log that changes during the run cannot show
# two faces to two checks. The level checks are the same code and the report is
# required to be identical (tools/low_memory_parity.py, planted bugs in
# tools/mutate_bounded_memory.py). Memory still grows where a check has to hold
# something per record: the ordinals under loss mode "ordinal" or
# "windowed_declaration", the hashes under --expect-prefix-head, every record
# under sha256-prev-jcs, and the list of offending records on a log that fails.
# The same goes for the records in a signed checkpoint's range. A record is a new
# object each time it is read, so checks compare records by number (.i), never with
# `is`. merkle-tlog is refused: its check stores a computed hash on each record.
SPOOL_STEP = 1024         # records between two kept file positions
SPOOL_BLOCK = 1 << 18     # bytes read at a time


class _Spool:
    """The records on disk: three lines each (hash and class as JSON, the raw line)."""

    def __init__(self, records):
        self.n, self.marks, self.rb = 0, [], None
        self.f = tempfile.TemporaryFile(prefix="vlc1-spool-")
        pos = 0
        for r in records:
            if self.n % SPOOL_STEP == 0:
                self.marks.append(pos)
            b = (json.dumps(r.hash) + "\n" + json.dumps(r.cls) + "\n" + r.raw + "\n").encode("utf-8")
            self.f.write(b)
            pos += len(b)
            self.n += 1
            self.rb = r._rb
        self.f.flush()

    def read(self, start, stop):
        """Records start..stop-1. Every read seeks first, so iterators may interleave."""
        if start >= stop:
            return
        i = start - start % SPOOL_STEP
        pos = self.marks[i // SPOOL_STEP]
        rest, lines = b"", []
        while i < stop:
            self.f.seek(pos)
            block = self.f.read(SPOOL_BLOCK)
            if not block:
                raise UsageError("the temporary copy of the log could not be read back")
            pos += len(block)
            lines += (rest + block).split(b"\n")
            rest = lines.pop()
            whole = len(lines) - len(lines) % 3
            for k in range(0, whole, 3):
                if start <= i < stop:
                    yield LeanRec(i, lines[k + 2].decode("utf-8"), sys.intern(json.loads(lines[k + 1])),
                                  json.loads(lines[k]), self.rb)
                i += 1
            lines = lines[whole:]


class SpooledRecs:
    """A read-only sequence over records start..stop-1 of a spool."""

    def __init__(self, spool, start, stop):
        self.s, self.a, self.b = spool, start, max(start, stop)

    def __len__(self):
        return self.b - self.a

    def __iter__(self):
        return self.s.read(self.a, self.b)

    def __reversed__(self):
        hi = self.b
        while hi > self.a:
            lo = max(self.a, (hi - 1) - (hi - 1) % SPOOL_STEP)
            yield from reversed(list(self.s.read(lo, hi)))
            hi = lo

    def __getitem__(self, k):
        if isinstance(k, slice):
            a, b, step = k.indices(len(self))
            if step != 1:
                return list(self)[k]
            return SpooledRecs(self.s, self.a + a, self.a + b)
        if k < 0:
            k += len(self)
        if not 0 <= k < len(self):
            raise IndexError("record index out of range")
        return next(self.s.read(self.a + k, self.a + k + 1))


class _Selected:
    """The records of a SpooledRecs that `keep` accepts, found again on each pass."""

    def __init__(self, recs, keep):
        self.recs, self.keep, self.n = recs, keep, None

    def __iter__(self):
        return (r for r in self.recs if self.keep(r))

    def __len__(self):
        if self.n is None:
            self.n = sum(1 for _ in self)
        return self.n

    def __bool__(self):
        return next(iter(self), None) is not None

    def __getitem__(self, k):
        if k == 0:
            for r in self:
                return r
            raise IndexError("no record selected")
        return list(self)[k]


def _select(recs, keep):
    return _Selected(recs, keep) if isinstance(recs, SpooledRecs) else [r for r in recs if keep(r)]


def load_spooled(path, ad):
    """load(), with the records on disk. Same verdicts, same errors."""
    if ad["integrity"].get("mechanism") == "merkle-tlog":
        raise UsageError("--bounded-memory does not support merkle-tlog; use --low-memory")
    try:
        spool = _Spool(_lean_records(path, ad))
    except OSError as e:
        raise UsageError(f"the temporary copy of the log could not be written: {e.strerror or e}")
    if not spool.n:
        raise LogError("the delivered set is empty: no record to verify")
    return SpooledRecs(spool, 0, spool.n)


# 1.4.13-draft (EXT-037). Under sha256-hex-join the entry hash is
# sha256 over the previous head and ONE field, the content digest. A window
# declaration's interval and counts, read from the line, are therefore outside
# every hash: they can be changed and each link still recomputes. They are
# inside the binding only when read from the record whose bytes the content
# digest covers (record_binding, "@record.…"). Returns the failure sentence,
# or None when the mechanism is another one or every counted field is bound.
def _hex_join_unbound_declaration(ad, lo):
    if ad["integrity"].get("mechanism") != "sha256-hex-join":
        return None
    keys = ["received_field", "lost_field", "refused_field", "refused_complete_since_field",
            "head_n_field", "head_hash_field"]
    read = [f for f in (lo.get("interval_fields") or []) if isinstance(f, str)]
    read += [lo[k] for k in keys if isinstance(lo.get(k), str)]
    if not ad.get("record_binding"):
        return ("under sha256-hex-join the hash covers the content digest only: a window "
                "declaration's interval and counts are outside it, so they can be changed with "
                "every link intact. Bind the declaration's bytes (record_binding, with the digest "
                "being the content field) and read the counts from the bound record")
    loose = sorted({f for f in read if not f.startswith(RECORD_KEY + ".")})
    if loose:
        return ("under sha256-hex-join only the bound record is inside the hash; read from the "
                "line, and so outside it: " + ", ".join(loose))
    return None


# 1.4.7-draft -- record binding (vlc-1 PR #12, with the JIDEC operator's
# synthetic run in the ledger's real export shape, 2026-11-28). A ledger may
# bind its records ONE STEP REMOVED: the entry hash covers a digest field
# (claim_sha256), and the digest is sha256 of the record's bytes, carried on
# the export line as a string (record_canonical). Nothing in the chain changes
# when the record is read this way. The checker verifies the step: sha256 of
# the record string's UTF-8 bytes, EXACTLY AS DELIVERED (no re-canonicalization;
# the producer's key order is kept), must equal the digest field. Only then is
# the parsed record lifted to "@record", where later requirements may read it.
# A record whose bytes do not hash to the digest is an edit the chain cannot
# see: the delivered set is not the bound set, and the verdict is L0.
# Opt-in: an adapter without a record_binding block grades exactly as before.
RECORD_KEY = "@record"


def _bind_record(o, i, rb):
    rf, df = rb["record_field"], rb["digest_field"]
    # checked on EVERY line, record or not: a line could otherwise carry an
    # unbound "@record" of its own and have later requirements read it
    if RECORD_KEY in o:
        raise LogError(f"record {i}: carries a {RECORD_KEY!r} member of its own; "
                       f"that name is reserved for the bound record")
    if rf not in o:
        return
    text = o[rf]
    if not isinstance(text, str):
        raise LogError(f"record {i}: record binding: {rf!r} is not a string of record bytes")
    want = o.get(df)
    if not (isinstance(want, str) and HEX64.match(want)):
        raise LogError(f"record {i}: record binding: {df!r} is not 64 lowercase hex")
    if sha256_hex(text.encode("utf-8")) != want:
        raise LogError(f"record {i}: record binding: sha256 of {rf!r} as delivered "
                       f"does not equal {df!r}; the record was changed after it was bound")
    # EXT-034 (opt-in): a ledger may bind records that are not JSON at all (a
    # Markdown note, say) the same way. With non_object "bind_only" such a
    # record stays BOUND -- the byte check above has already run -- but is not
    # lifted: no @record, and the line is classed by unbound_class_field, as
    # the end marker is. Nothing is read from it, so a declaration whose bytes
    # do not parse is simply absent, and its window fails tiling or the tail
    # check. JSON that is ambiguous (duplicate names, non-finite numbers) is
    # still refused in either mode. Default "refuse" grades exactly as before.
    bind_only = rb.get("non_object", "refuse") == "bind_only"
    try:
        rec = json.loads(text, object_pairs_hook=_no_duplicate_names,
                         parse_constant=_reject_nonfinite, parse_int=_bounded_int)
    except LogError as e:
        raise LogError(f"record {i}: record binding: {e}")
    except Exception:
        if bind_only:
            return
        raise LogError(f"record {i}: record binding: {rf!r} is not parseable as JSON")
    if not isinstance(rec, dict):
        if bind_only:
            return
        raise LogError(f"record {i}: record binding: {rf!r} is not a JSON object")
    o[RECORD_KEY] = rec


# ===========================================================================
# LEVEL 1 -- tamper-evidence
# ===========================================================================
def chain_root(recs, ad):
    r = ad["integrity"].get("root", {})
    k = r.get("kind", "zero")
    if k == "zero":
        return bytes(32)
    if k == "constant":
        return bytes.fromhex(r["value"])
    if k == "field_of_first_record":
        v = dig(recs[0].obj, r["field"])
        if v is None:
            return None
        if r.get("transform") == "sha256":
            return hashlib.sha256(str(v).encode()).digest()
        try:
            return bytes.fromhex(str(v))
        except ValueError:
            raise LogError("chain root field is not hex")
    if k == "canonical_first_record":
        # 1.4.18-draft (EXT-038): the root is SHA-256 of the whole first record, canonical, without its own
        # hash member -- every field of the root statement is bound, not one.
        first = recs[0].obj
        if not isinstance(first, dict):
            return None
        body = {kk: vv for kk, vv in first.items() if kk != ad["integrity"].get("hash_field")}
        return hashlib.sha256(canon(body).encode()).digest()
    raise AdapterError(f"unknown integrity.root.kind {k!r}")


def strip_hash_suffix(raw, hexhash):
    """For prefix-chained logs: the chained text is the record minus its own
    trailing hash member, whatever the member is called."""
    m = re.search(r',\s*"[A-Za-z0-9_]+"\s*:\s*"' + re.escape(hexhash) + r'"\s*\}\s*$', raw)
    if not m:
        return None
    return raw[: m.start()]


def strip_trailing_members(raw, names):
    """For prev-join-raw logs: the hashed text is the raw record minus its
    trailing seal members (its own hash, and any signature over that hash),
    stripped by NAME from the end in reverse declared order. The family's
    contract is that the producer appends the seal members last, so stripping
    them textually reproduces the exact bytes the producer hashed -- no
    parse/re-serialize round trip to diverge on. A member that is absent or
    not trailing returns None: no recomputable binding, never a guessed one."""
    text = raw.rstrip()
    for name in reversed(names):
        m = re.search(r',\s*"' + re.escape(name) + r'"\s*:\s*(?:"(?:[^"\\]|\\.)*"|null)\s*\}\s*$', text)
        if not m:
            return None
        text = text[: m.start()] + "}"
    return text


# --- RFC 8785 (JCS) canonicalization, guarded subset (1.4.5-draft) -----------
# For JSON limited to: integers within +/-(2^53-1), no other numbers, and
# object keys with no character above U+FFFF, Python's
# json.dumps(sort_keys=True, ensure_ascii=False, separators=(",", ":"))
# emits exactly the RFC 8785 serialization: the escape set and shorthands
# match ECMAScript's JSON.stringify, BMP-only keys make code-point order equal
# UTF-16 order, and bounded integers print identically. Outside that subset
# the equality is NOT guaranteed, so the checker refuses to recompute rather
# than risk a wrong grade -- producers in this family (halo-record's recorder
# among them) refuse to seal such values themselves, so a conforming log
# never contains them.

def jcs_guard(value, path="record"):
    """None if canon_jcs() is exact RFC 8785 for value; else the first reason."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return None
    if isinstance(value, int):
        return f"{path}: integer beyond 2^53-1" if abs(value) > 2 ** 53 - 1 else None
    if isinstance(value, float):
        return f"{path}: non-integer number"
    if isinstance(value, dict):
        for k, v in value.items():
            if any(ord(c) > 0xFFFF for c in k):
                return f"{path}: object key outside the BMP (JCS sorts keys by UTF-16 units)"
            bad = jcs_guard(v, f"{path}.{k}")
            if bad:
                return bad
        return None
    if isinstance(value, list):
        for i, v in enumerate(value):
            bad = jcs_guard(v, f"{path}[{i}]")
            if bad:
                return bad
        return None
    return f"{path}: value of unserializable type"


def canon_jcs(obj):
    """RFC 8785 serialization of obj, valid only where jcs_guard(obj) is None."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _put_path(d, path, value):
    parts = str(path).split(".")
    cur = d
    for p in parts[:-1]:
        nxt = cur.get(p)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[p] = nxt
        cur = nxt
    cur[parts[-1]] = value


def _drop_path(d, path):
    parts = str(path).split(".")
    cur = d
    for p in parts[:-1]:
        cur = cur.get(p)
        if not isinstance(cur, dict):
            return
    cur.pop(parts[-1], None)


CBOR_TYPES = ("uint", "text", "bytes-hex")


def _cbor_head(major, n):
    """CBOR initial byte(s) for a major type and an argument, shortest form (RFC 8949 4.2.1)."""
    if n < 24:
        return bytes([major << 5 | n])
    for add, size in ((24, 1), (25, 2), (26, 4), (27, 8)):
        if n < 1 << (8 * size):
            return bytes([major << 5 | add]) + n.to_bytes(size, "big")
    raise ValueError("argument does not fit 64 bits")


def cbor_array(values):
    """Deterministic CBOR for a definite-length array of (value, type) pairs, or None.
    The guarded subset and nothing else: uint (a JSON integer 0..2^64-1), text (a JSON
    string, UTF-8), bytes-hex (a JSON string of lower-case hex, encoded as a byte string).
    A value outside its declared type returns None -- "no recomputable binding" -- rather
    than a guess: no floats, no negatives, no maps, no tags, no indefinite lengths."""
    out = [_cbor_head(4, len(values))]
    for v, t in values:
        if t == "uint":
            if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < 1 << 64:
                return None
            out.append(_cbor_head(0, v))
        elif t == "text":
            if not isinstance(v, str):
                return None
            try:
                b = v.encode("utf-8")
            except UnicodeEncodeError:
                return None
            out.append(_cbor_head(3, len(b)) + b)
        elif t == "bytes-hex":
            if not isinstance(v, str) or len(v) % 2 or not re.fullmatch(r"[0-9a-f]*", v):
                return None
            out.append(_cbor_head(2, len(v) // 2) + bytes.fromhex(v))
        else:
            return None
    return b"".join(out)


def rec_hash(prev, r, ad, prev_raw=b""):
    """Recompute the binding for one record. Returns hex or None."""
    mech = ad["integrity"]["mechanism"]
    hf = ad["integrity"].get("hash_field")
    if mech == "sha256-chain-prefix":
        if not r.hash:
            return None
        text = strip_hash_suffix(r.raw, r.hash)
        if text is None:
            return None
        return sha256_hex(prev + text.encode())
    if mech == "sha256-chain-canonical":
        body = {k: v for k, v in r.obj.items() if k != hf}
        return sha256_hex(prev.hex().encode() + canon(body).encode())
    if mech == "sha256-prev-raw":
        # AWS CloudTrail's digest chain: each digest file carries the SHA-256 of
        # the PREVIOUS digest file's bytes. Modelled here with one digest per
        # line, which is what the chain is.
        return sha256_hex(prev_raw) if prev_raw else ""
    if mech == "sha256-prev-field":
        pf = ad["integrity"]["prev_field"]
        body = {k: v for k, v in r.obj.items() if k not in (hf, pf)}
        return sha256_hex(str(dig(r.obj, pf) or "").encode() + canon(body).encode())
    if mech == "sha256-canonical-fields":
        # The hash covers exactly the adapter's declared hash_fields, the predecessor link
        # included, as one canonical object: sha256(canon({f: rec[f] for f in hash_fields})).
        # An absent optional field is OMITTED from the object, never serialized as null
        # (a present-as-null member is refused in check_l1 before this runs). For
        # ASCII-only names and values canon() equals RFC 8785 JCS.
        body = {f: r.obj[f] for f in ad["integrity"]["hash_fields"] if f in r.obj}
        return sha256_hex(canon(body).encode())
    if mech == "sha256-cbor-fields":
        # sha256-canonical-fields with a different serialization: the hash covers exactly
        # the adapter's declared hash_fields, the predecessor link included, as one
        # deterministic CBOR array IN THE DECLARED ORDER, each field encoded by its
        # declared integrity.cbor_types entry: sha256(cbor([rec[f] for f in hash_fields])).
        # An array is positional, so every declared field must be present: a record
        # missing one, or carrying a value outside its declared type, has no recomputable
        # binding. First producer scored: tegmentum/secure-log (captured 2026-12-06).
        types = ad["integrity"].get("cbor_types") or {}
        hfs = ad["integrity"]["hash_fields"]
        if any(f not in r.obj for f in hfs):
            return None
        enc = cbor_array([(r.obj[f], types.get(f)) for f in hfs])
        return sha256_hex(enc) if enc is not None else None
    if mech == "sha256-hex-join":
        # A chain over per-record digests the log already carries, joined to the
        # predecessor as text: head = SHA-256(record[content_field] + separator +
        # hex(prev)), lower-case hex strings, UTF-8. The shape of a ledger that
        # hashes each full record once (content hash) and chains only the digests.
        # The checker recomputes the chain over the delivered digests; whether each
        # digest matches its full record is a separate check the adapter states.
        v = dig(r.obj, ad["integrity"]["content_field"])
        if not isinstance(v, str) or not HEX64.match(v):
            return None
        return sha256_hex((v + ad["integrity"].get("separator", "|") + prev.hex()).encode())
    if mech == "sha256-chain-jcs-nested":
        # The halo-record Runtime Record family (1.4.5-draft): RFC 8785 (JCS)
        # canonicalization, SHA-256, with the hash at a NESTED path (e.g.
        # integrity.hash) and the record CARRYING its predecessor link inside
        # the hashed body (e.g. integrity.prev_hash). Recompute exactly as the
        # producer's own verifier does: deep-copy the record, set the prev
        # field to the recomputed predecessor's hex, drop the hash member,
        # serialize per JCS, SHA-256. A record whose stored prev link
        # disagrees with the true predecessor therefore recomputes to a
        # different digest -- link breaks and content edits fail the same
        # check. Values outside the guarded JCS subset return None ("no
        # recomputable binding") rather than risk a wrong grade.
        # The record is hashed AS DELIVERED (its carried prev link included),
        # exactly the producer's sealing formula; whether that carried link
        # names the true predecessor is the separate EXT-013 link check in
        # check_l1, which this mechanism is registered for. (First cut here
        # overwrote the link before hashing, which made an edited prev_hash
        # invisible -- caught by the jcs-nested-prev-link-edited vector.)
        if not r.hash or jcs_guard(r.obj) is not None:
            return None
        clone = json.loads(json.dumps(r.obj))
        _drop_path(clone, hf)
        return sha256_hex(canon_jcs(clone).encode("utf-8"))
    if mech == "sha256-prev-join-raw":
        # A chain over each record's own raw text joined to its predecessor's
        # hex digest: hash = SHA-256(hex(prev) + separator + text), where text
        # is the raw record minus its trailing seal members (declared in
        # integrity.seal_fields: the record's own hash, and any signature over
        # that hash). The shape of a producer that serializes the record once,
        # hashes prev + separator + that serialization, then appends the hash
        # and signature as the trailing members -- common in JavaScript
        # ledgers built on JSON.stringify, whose key order is insertion order
        # and therefore NOT canonical: only the raw bytes are authoritative,
        # which is why this family strips text rather than re-serializing.
        # The record's carried prev-link field sits INSIDE text, so it is
        # hashed as delivered; the EXT-013 link check in check_l1 compares it
        # with the true predecessor, and a re-linked record also changes the
        # join prefix and so fails the recompute.
        if not r.hash:
            return None
        text = strip_trailing_members(r.raw, ad["integrity"]["seal_fields"])
        if text is None:
            return None
        sep = ad["integrity"].get("separator", "|")
        return sha256_hex((prev.hex() + sep).encode() + text.encode())
    raise AdapterError(f"unknown integrity.mechanism {mech!r}")


def _read_fields(ad):
    """Every record field some requirement reads, as (adapter path, field name): keys
    ending in _field or named field (a string), and fields / *_fields (a list). The
    integrity hash_field is the output of the binding, not an input, so it is excluded.
    integrity.end_marker.head_field is excluded too: VLC-L1-3 compares its value with the head recomputed from
    the chain, so a changed head already fails there, whether or not the end marker is self-bound. Other
    end-marker fields (the loss-accounting counts) have no such comparison and stay in the read set."""
    out = []

    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                p = f"{path}.{k}" if path else k
                if p in ("integrity.hash_field", "integrity.end_marker.head_field"):
                    continue
                # 1.4.7-draft: the record string is anchored by the binding
                # load() verifies (its sha256 must equal the hashed digest
                # field), and a signature authenticates itself against a key
                # the verifier pins; neither needs to be in hash_fields
                if p in ("record_binding.record_field", "signatures.sig_field"):
                    continue
                # 1.4.15-draft: the fields of a signed checkpoint are read from the end
                # marker and authenticated by its signature under the adapter's key (or,
                # for the range and the Merkle root, by fields inside that signed message);
                # the entry hash does not cover them and does not need to
                if p == "integrity.end_marker.signed_checkpoint":
                    continue
                if (k == "field" or k.endswith("_field")) and isinstance(v, str):
                    out.append((p, v))
                elif (k == "fields" or k.endswith("_fields")) and isinstance(v, list) \
                        and p != "integrity.hash_fields":
                    out.extend((p, x) for x in v if isinstance(x, str))
                else:
                    walk(v, p)
    walk(ad, "")
    return out


def check_canonical_fields_adapter(recs, ad):
    """sha256-canonical-fields preconditions. Returns a failure note or None.
    (1) hash_fields is a non-empty list of ASCII names; (2) the prev link field is one of
    them and the hash field is not; (3) every field a later requirement reads is covered --
    a field the checker relies on but the hash does not cover is unanchored, and the
    binding would verify while it changed; (4) no record carries a hash field as null."""
    integ = ad["integrity"]
    hfs = integ.get("hash_fields")
    if not (isinstance(hfs, list) and hfs and all(isinstance(f, str) and f for f in hfs)):
        return "hash_fields must be a non-empty list of field names"
    bad = [f for f in hfs if not f.isascii()]
    if bad:
        return f"hash_fields names must be ASCII-only: {bad!r}"
    if len(set(hfs)) != len(hfs):
        return "hash_fields lists a name twice"
    pf, hf = integ.get("prev_field"), integ.get("hash_field")
    if not pf or pf not in hfs:
        return "prev_field must be declared and listed in hash_fields (the link is part of the hashed object)"
    if hf in hfs:
        return f"hash_field {hf!r} cannot be an input to its own hash"
    # 1.4.7-draft: a field under the bound record ("@record.…") is anchored
    # when, and only when, the record binding is declared and its digest field
    # is itself covered by hash_fields -- then the chain binds the digest, the
    # digest binds the bytes, and load() has verified the step.
    rb = ad.get("record_binding") or {}
    rec_anchored = bool(rb) and rb.get("digest_field") in hfs
    unanchored = sorted({(p, f) for p, f in _read_fields(ad)
                         if f.split(".")[0] not in hfs
                         and not (rec_anchored and f.split(".")[0] == RECORD_KEY)})
    if unanchored:
        return ("fields read by later requirements are not covered by hash_fields (unanchored): " +
                ", ".join(f"{f} (via {p})" for p, f in unanchored))
    for r in recs:
        nul = [f for f in hfs if f in r.obj and r.obj[f] is None]
        if nul:
            return (f"record {r.i} serializes {nul} as null; an absent optional field must be "
                    "omitted, and null is a different hashed object")
    return None


# Annex J -- interval coverage (Corrigendum 1, EXT-002). Kept in its own
# module so the scoring logic is testable standalone. It is exercised by
# examples/l3i_cases.py and selftest.sh section 14; an earlier version of this
# comment named a test_check_l3i.py that never existed, which is part of how
# EXT-018 survived -- the level looked tested because a comment said so.
# Reported as a QUALIFIER, not a rung: LEVEL_REQS is keyed by integers and the
# level arithmetic indexes it numerically, so a "3i" key would break it.
try:
    from check_l3i import check_l3i
except ImportError:                                    # pragma: no cover
    def check_l3i(recs, ad, res):                      # noqa: D103
        return None


class Ctx:
    """Per-run state shared between the level checks. Replaces the module-level
    EXPECT dict, so the checker can be imported and called more than once in
    one process without one call's anchors leaking into the next.

    expect_root / expect_head: values the verifier obtained independently of
    the log (EXT-008), from --expect-root / --expect-head or check().
    end_bound: set by check_l1. True only when the end marker's own binding was
    recomputed and verified, so the values L2 reads from it are anchored.
    signature: merkle-tlog only -- whether the checkpoint's signature was
    verified; None for every other mechanism (and then not reported)."""

    def __init__(self, expect_root=None, expect_head=None, operator_key=None, expect_prefix_head=None,
                 prefix_entry=None, entry_field=None):
        self.expect_root = expect_root.lower() if expect_root else None
        self.expect_head = expect_head.lower() if expect_head else None
        # 1.4.12-draft (#37): a head held at an EARLIER length, (hex, n or None).
        self.expect_prefix = expect_prefix_head
        self.prefix_result = None
        # 1.4.16-draft: HEX#K, the head held at the record whose ENTRY NUMBER
        # is K, and the field that number is read from (--entry-field, or the
        # adapter's integrity.ordinal.field).
        self.prefix_entry = prefix_entry
        self.entry_field = entry_field
        # 1.4.7-draft: the operator's Ed25519 public key (64 hex), pinned by
        # the verifier out of band, for signatures.mode "key_statement_hop"
        self.operator_key = operator_key.lower() if operator_key else None
        self.end_bound = False
        self.signature = None


# ---------------------------------------------------------------------------
# merkle-tlog (1.4.3-draft, EXT-026): an RFC 6962 Merkle tree over the entries,
# closed by a checkpoint stating the tree size and root (C2SP tlog-checkpoint),
# optionally in a C2SP signed note with an Ed25519 signature. The shape Trillian
# Tessera and Sigstore's Rekor v2 write. Standard library only.
# ---------------------------------------------------------------------------
# Ed25519 verification, RFC 8032 section 5.1.7 (cofactorless equation, strict
# decoding: a y >= p or an S >= L is refused).
# VENDORED: point_add, point_mul, point_equal, recover_x / point_decompress and
# verify below are the Python reference code of RFC 8032 section 6 (S. Josefsson,
# I. Liusvaara, "Edwards-Curve Digital Signature Algorithm (EdDSA)", IETF, January
# 2017), renamed and reformatted, arithmetic unchanged; signing is omitted. Code
# Components extracted from an RFC are available under the Simplified BSD
# License (IETF Trust Legal Provisions, section 4.e):
#   Copyright (c) 2017 IETF Trust and the persons identified as the document
#   authors. All rights reserved. Redistribution and use in source and binary
#   forms, with or without modification, is permitted pursuant to, and subject
#   to the license terms contained in, the Simplified BSD License set forth in
#   Section 4.c of the IETF Trust's Legal Provisions Relating to IETF Documents
#   (https://trustee.ietf.org/license-info).
# It is variable-time, which is harmless here: it verifies public data only.
_ED_P = 2 ** 255 - 19
_ED_L = 2 ** 252 + 27742317777372353535851937790883648493
_ED_D = -121665 * pow(121666, _ED_P - 2, _ED_P) % _ED_P
_ED_I = pow(2, (_ED_P - 1) // 4, _ED_P)


def _ed_add(a, b):
    p = _ED_P
    A, B = (a[1] - a[0]) * (b[1] - b[0]) % p, (a[1] + a[0]) * (b[1] + b[0]) % p
    C, D = 2 * a[3] * b[3] * _ED_D % p, 2 * a[2] * b[2] % p
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % p, G * H % p, F * G % p, E * H % p)


def _ed_mul(s, pt):
    q = (0, 1, 1, 0)
    while s:
        if s & 1:
            q = _ed_add(q, pt)
        pt = _ed_add(pt, pt)
        s >>= 1
    return q


def _ed_eq(a, b):
    p = _ED_P
    return (a[0] * b[2] - b[0] * a[2]) % p == 0 and (a[1] * b[2] - b[1] * a[2]) % p == 0


def _ed_decompress(s):
    p = _ED_P
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    if y >= p:
        return None
    x2 = (y * y - 1) * pow(_ED_D * y * y + 1, p - 2, p) % p
    if x2 == 0:
        if sign:
            return None
        x = 0
    else:
        x = pow(x2, (p + 3) // 8, p)
        if (x * x - x2) % p:
            x = x * _ED_I % p
        if (x * x - x2) % p:
            return None
        if (x & 1) != sign:
            x = p - x
    return (x, y, 1, x * y % p)


_ED_B = _ed_decompress((4 * pow(5, _ED_P - 2, _ED_P) % _ED_P).to_bytes(32, "little"))


def ed25519_verify(pub, msg, sig):
    """RFC 8032 Ed25519 verification. pub 32 bytes, sig 64 bytes."""
    if len(pub) != 32 or len(sig) != 64:
        return False
    A, R = _ed_decompress(pub), _ed_decompress(sig[:32])
    if A is None or R is None:
        return False
    s = int.from_bytes(sig[32:], "little")
    if s >= _ED_L:
        return False
    k = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % _ED_L
    return _ed_eq(_ed_mul(s, _ED_B), _ed_add(R, _ed_mul(k, A)))


def parse_note_vkey(vkey):
    """A C2SP signed-note verifier key, name+keyhash+base64(0x01 || pubkey), Ed25519
    only. Returns (name, 4-byte key hash, 32-byte public key); raises ValueError."""
    import base64
    if not isinstance(vkey, str) or vkey.count("+") < 2:
        raise ValueError("not a signed-note verifier key (name+hash+key)")
    name, kh, key = vkey.strip().split("+", 2)
    try:
        raw = base64.b64decode(key, validate=True)
    except ValueError:
        raise ValueError("verifier key is not base64")
    if len(raw) != 33 or raw[0] != 1:
        raise ValueError("verifier key is not an Ed25519 (type 0x01) key")
    h = hashlib.sha256(name.encode() + b"\n" + raw).digest()[:4]
    if h.hex() != kh.lower():
        raise ValueError("verifier key hash does not match its name and key")
    return name, h, raw[1:]


def open_signed_note(text, vkey=None):
    """Split a C2SP signed note into its signed text and signature lines. With
    vkey, verify that a signature line by that key verifies over the text.
    Returns (body, error); body is the signed text (ending in a newline)."""
    import base64
    i = text.rfind("\n\n")
    if i < 0:
        return None, "not a signed note: no blank line before the signatures"
    body, sigs = text[: i + 1], text[i + 2:]
    lines = [l for l in sigs.split("\n") if l]
    if not lines or not all(l.startswith("— ") for l in lines):
        return None, "not a signed note: malformed signature lines"
    if vkey is None:
        return body, None
    name, kh, pub = parse_note_vkey(vkey)
    for l in lines:
        n, _, b = l[2:].rpartition(" ")
        try:
            raw = base64.b64decode(b, validate=True)
        except ValueError:
            continue
        if n == name and raw[:4] == kh:
            if ed25519_verify(pub, body.encode(), raw[4:]):
                return body, None
            return None, f"the signature by {name!r} does not verify"
    return None, f"no signature by the adapter's key {name!r}"


def rfc6962_leaf(b):
    return hashlib.sha256(b"\x00" + b).digest()


def rfc6962_node(l, r):
    return hashlib.sha256(b"\x01" + l + r).digest()


class MerkleTree:
    """RFC 6962 section 2.1 Merkle Tree Hash over a list of leaf hashes, with the
    hashes of perfect subtrees cached, so the root of every prefix costs O(log n)
    once the full root has been computed."""

    def __init__(self, leaves):
        self.leaves, self._perfect = leaves, {}

    def root(self, lo=0, hi=None):
        hi = len(self.leaves) if hi is None else hi
        n = hi - lo
        if n == 0:
            return hashlib.sha256(b"").digest()
        if n == 1:
            return self.leaves[lo]
        if n & (n - 1) == 0 and (lo, n) in self._perfect:
            return self._perfect[(lo, n)]
        k = 1
        while k * 2 < n:
            k *= 2
        h = rfc6962_node(self.root(lo, lo + k), self.root(lo + k, hi))
        if n & (n - 1) == 0:
            self._perfect[(lo, n)] = h
        return h


def _decode_hash(v, enc):
    import base64
    if not isinstance(v, str):
        return None
    try:
        b = base64.b64decode(v, validate=True) if enc == "base64" else bytes.fromhex(v)
    except ValueError:
        return None
    return b if len(b) == 32 else None


def _merkle_bound_fields(ad):
    integ, em = ad["integrity"], ad["integrity"]["end_marker"]
    return {x for x in (integ.get("leaf_field"), integ.get("index_field"), ad.get("record_class_field"),
                        em.get("size_field"), em.get("head_field"), em.get("note_field")) if x}


def check_l1_merkle(recs, ad, res, ctx):
    """VLC-L1-1 and VLC-L1-3 for mechanism merkle-tlog.

    The delivered set is the entries in log order, then one checkpoint record (the
    end marker) carrying the tree size and root, and optionally the checkpoint note
    verbatim. Every record but the last is a leaf: its leaf_field decoded to bytes
    is hashed as SHA-256(0x00 || data); interior nodes are SHA-256(0x01 || l || r).
    The root over all delivered entries must equal the checkpoint's root and their
    number its size, so removing, altering, inserting or reordering any entry
    fails VLC-L1-1. The checkpoint's size and root are recomputed from the entries,
    so a cut tail passes only with a checkpoint whose root was recomputed for the
    shorter tree -- a rewrite, as for a chain's self-bound end marker -- which
    --expect-head (a root held from an earlier reading) or a verified signature by
    the adapter's key detects. --expect-root: a root obtained independently for an
    earlier tree size; some prefix of the delivered entries must produce it (the
    log was extended, not rewritten, since that root was taken)."""
    import base64
    integ = ad["integrity"]
    em = integ["end_marker"]
    last = recs[-1]
    if last.cls != em["class"]:
        res.fail("VLC-L1-1", f"last record class is {last.cls!r}, not the checkpoint {em['class']!r}: "
                             f"there is no tree size and root to recompute against")
        res.fail("VLC-L1-3", f"last record class is {last.cls!r}, expected {em['class']!r}: "
                             f"truncation undetectable")
        return None
    entries = recs[:-1]
    stray = [r.i for r in entries if r.cls != integ["entry_class"]]
    if stray:
        res.fail("VLC-L1-1", f"record(s) {stray[:5]} are not {integ['entry_class']!r} entries: in a "
                             f"Merkle log every record before the checkpoint is a leaf, and a class "
                             f"label outside the tree would be unanchored")
        return None
    # a field a later requirement reads that the tree does not bind is unanchored,
    # exactly as under sha256-canonical-fields (vlc-1#3)
    bound = _merkle_bound_fields(ad)
    unanchored = sorted({(p, f) for p, f in _read_fields(ad) if f not in bound})
    if unanchored:
        res.fail("VLC-L1-1", "fields read by later requirements are not bound by the Merkle tree "
                             "(unanchored): " + ", ".join(f"{f} (via {p})" for p, f in unanchored))
        return None

    size = dig(last.obj, em["size_field"])
    root = _decode_hash(dig(last.obj, em["head_field"]), em.get("head_encoding", "base64"))
    if type(size) is not int or size < 0:
        res.fail("VLC-L1-1", f"checkpoint {em['size_field']!r} is {size!r}, not a non-negative JSON integer")
        return None
    if root is None:
        res.fail("VLC-L1-1", f"checkpoint {em['head_field']!r} is not a 32-byte hash in "
                             f"{em.get('head_encoding', 'base64')}")
        return None

    signed = False
    nf, vkey = em.get("note_field"), integ.get("verifier_key")
    if nf:
        note = dig(last.obj, nf)
        if not isinstance(note, str):
            res.fail("VLC-L1-1", f"checkpoint carries no note in {nf!r}")
            return None
        body, err = open_signed_note(note, vkey)
        if err:
            res.fail("VLC-L1-1", f"checkpoint note: {err}")
            return None
        nl = body.split("\n")
        try:
            n_size = int(nl[1]) if re.fullmatch(r"0|[1-9][0-9]*", nl[1]) else None
            n_root = base64.b64decode(nl[2], validate=True)
        except (IndexError, ValueError):
            n_size = n_root = None
        if n_size is None or n_root is None or len(n_root) != 32:
            res.fail("VLC-L1-1", "checkpoint note body is not origin / size / root (C2SP tlog-checkpoint)")
            return None
        if (n_size, n_root) != (size, root):
            res.fail("VLC-L1-1", f"checkpoint fields (size {size}, root {root.hex()[:16]}...) do not match "
                                 f"its note (size {n_size}, root {n_root.hex()[:16]}...): the record was "
                                 f"edited beside the note")
            return None
        signed = vkey is not None

    enc = integ.get("leaf_encoding", "utf-8")
    ixf = integ.get("index_field")
    leaves = []
    for pos, r in enumerate(entries):
        v = dig(r.obj, integ["leaf_field"])
        if not isinstance(v, str):
            res.fail("VLC-L1-1", f"record {r.i} carries no leaf data in {integ['leaf_field']!r}")
            return None
        if enc == "base64":
            try:
                data = base64.b64decode(v, validate=True)
            except ValueError:
                res.fail("VLC-L1-1", f"record {r.i}: leaf data is not base64")
                return None
        else:
            data = v.encode("utf-8")
        if ixf is not None and not (type(dig(r.obj, ixf)) is int and dig(r.obj, ixf) == pos):
            res.fail("VLC-L1-1", f"record {r.i}: {ixf!r} is {dig(r.obj, ixf)!r}, but it is leaf {pos} "
                                 f"of the delivered tree")
            return None
        leaves.append(rfc6962_leaf(data))

    if len(leaves) != size:
        res.fail("VLC-L1-1", f"the checkpoint commits to {size} entries and {len(leaves)} were delivered")
        res.fail("VLC-L1-3", f"checkpoint size {size} != {len(leaves)} delivered entries")
        return None
    tree = MerkleTree(leaves)
    got = tree.root()
    if got != root:
        res.fail("VLC-L1-1", f"RFC 6962 root over the {size} delivered entries {got.hex()[:16]}... does "
                             f"not equal the checkpoint root {root.hex()[:16]}...")
        return None
    # only now are the entries (and the checkpoint) bound; L2-3 and L3-2 read r.hash
    for r, lh in zip(entries, leaves):
        r.hash = lh.hex()
    last.hash = got.hex()
    ctx.end_bound = True
    res.ok("VLC-L1-3", f"the checkpoint states tree size {size} and its root, both recomputed from the "
                       f"entries: cutting the tail needs a checkpoint recomputed for the shorter tree")

    if ctx.expect_root:
        want = bytes.fromhex(ctx.expect_root)
        hit = next((k for k in range(1, size + 1) if tree.root(0, k) == want), None)
        if hit is None:
            res.fail("VLC-L1-1", f"no prefix of the delivered entries has the independently supplied "
                                 f"root {ctx.expect_root[:16]}...: the entries under it were rewritten")
            return None
    if ctx.expect_head and got.hex() != ctx.expect_head:
        res.fail("VLC-L1-1", f"tree root {got.hex()[:16]}... does not equal the independently supplied "
                             f"head {ctx.expect_head[:16]}...")
        return None
    how = ("RFC 6962 root over every entry equals the checkpoint (tree size " + str(size) + ")")
    anchored = [k for k, v in (("an earlier root (a prefix of the entries)", ctx.expect_root),
                               ("the head", ctx.expect_head)) if v]
    if signed:
        how += "; the checkpoint note's Ed25519 signature verifies under the adapter's verifier key"
        ctx.signature = "verified: Ed25519, C2SP signed note, under integrity.verifier_key"
    else:
        why = "the adapter supplies no verifier_key" if nf else "the adapter maps no signed note"
        how += f"; checkpoint signature verification not performed ({why}) and not credited"
        ctx.signature = f"not performed: {why}"
    if anchored:
        res.ok("VLC-L1-1", how + "; " + " and ".join(anchored) + " equal the value(s) supplied "
                           "independently of the log")
    else:
        res.ok("VLC-L1-1", how + "; a complete rewrite" + (" needs the signing key, and by its holder" if signed
                           else "") + " is detectable only against an independently held root or head "
                           "(--expect-root / --expect-head)")
    _l1_declared(ad, res)
    return got.hex()


def check_signed_checkpoint(end, body, ad, sc):
    """1.4.15-draft. An end marker that is not a link in the chain but is SIGNED: the
    producer's checkpoint over the head. Returns (True, note) or (False, why).
    The signed message is SHA-256 over a deterministic CBOR array of the declared fields
    (sha256-cbor-fields' encoding): each value read from the checkpoint record, except
    the fields the adapter says the producer takes from the last entry it covers, and
    the fields the adapter declares constant. The key is the ADAPTER's, never one the
    log carries. Where the checkpoint states the range of ordinals it covers, that
    range must end at the last delivered entry and every entry in it must be present;
    where it states a Merkle root, the root is recomputed over those entries' hashes
    (pairs as SHA-256(left || right), an odd node promoted unchanged)."""
    last = body[-1].obj if body else {}
    consts, borrowed = sc.get("constants") or {}, sc.get("from_last_record") or []
    vals = []
    for f in sc["hash_fields"]:
        v = consts[f] if f in consts else (last.get(f) if f in borrowed else end.obj.get(f))
        vals.append((v, sc["cbor_types"].get(f)))
    enc = cbor_array(vals)
    if enc is None:
        return False, "the checkpoint's signed fields are not all present in their declared types"
    sig = end.obj.get(sc["signature_field"])
    if not isinstance(sig, str) or not re.fullmatch(r"[0-9a-f]{128}", sig):
        return False, "the checkpoint carries no 64-byte lower-case hex signature"
    if not ed25519_verify(bytes.fromhex(sc["public_key"]), hashlib.sha256(enc).digest(), bytes.fromhex(sig)):
        return False, "the checkpoint's Ed25519 signature does not verify under the adapter's key"
    rng = sc.get("range_fields")
    if rng:
        of = (ad["integrity"].get("ordinal") or {}).get("field")
        lo, hi = end.obj.get(rng[0]), end.obj.get(rng[1])
        ints = all(isinstance(x, int) and not isinstance(x, bool) for x in (lo, hi))
        seg = [r for r in body if ints and isinstance(r.obj.get(of), int) and lo <= r.obj[of] <= hi]
        if not ints or not seg or seg[-1].i != body[-1].i or len(seg) != hi - lo + 1:
            return False, ("the signed checkpoint covers a range that does not end at the last delivered "
                           "entry, or an entry in it is missing")
        mf = sc.get("merkle_root_field")
        if mf:
            try:
                level = [bytes.fromhex(r.hash) for r in seg]
            except (TypeError, ValueError):
                return False, "an entry in the signed range carries no hash"
            while len(level) > 1:
                nxt = [hashlib.sha256(level[i] + level[i + 1]).digest() for i in range(0, len(level) - 1, 2)]
                if len(level) % 2:
                    nxt.append(level[-1])
                level = nxt
            if level[0].hex() != end.obj.get(mf):
                return False, "the signed Merkle root is not the root of the entries the checkpoint covers"
    return True, ("the checkpoint is not a link in the chain, but its Ed25519 signature verifies under the "
                  "adapter's key over a message that names the recomputed head"
                  + (", the range of entries it covers and their Merkle root" if rng and sc.get("merkle_root_field") else "")
                  + "; dropping records from the tail and rewriting the checkpoint needs the signing key. "
                  "Whether anyone but the logger holds that key is VLC-L5's question, not this one")


# --- RFC 8785 (JCS), full number and key-order rules (1.4.17-draft) ----------
# Used by sha256-prev-jcs only; jcs_guard()/canon_jcs() above are unchanged.
# Numbers are serialized as ECMAScript Number::toString does (RFC 8785 SS3.2.2.3):
# the shortest digits that round-trip (Python's repr gives the same digits),
# placed by the ECMA-262 rules, -0 as 0. Keys are sorted by UTF-16 code units
# (SS3.2.3). Integers beyond +/-(2^53-1), non-finite numbers and lone surrogates
# are refused: an I-JSON producer cannot emit them (RFC 7493), so a log that
# carries them gets no recomputed binding rather than a guessed one.

def _es_number(x):
    if isinstance(x, bool):
        raise ValueError("bool is not a number")
    if isinstance(x, int):
        if abs(x) > 2 ** 53 - 1:
            raise ValueError("integer beyond 2^53-1 (not I-JSON)")
        return str(x)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("non-finite number")
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    r = repr(abs(x))
    mant, _, exp = r.partition("e")
    exp = int(exp) if exp else 0
    if "." in mant:
        ip, fp = mant.split(".")
    else:
        ip, fp = mant, ""
    digits = (ip + fp).lstrip("0")
    lead_zeros = len(ip + fp) - len((ip + fp).lstrip("0"))
    n = len(ip) + exp - lead_zeros          # value = 0.d1d2...dk * 10^n
    digits = digits.rstrip("0") or "0"
    k = len(digits)
    if k <= n <= 21:
        out = digits + "0" * (n - k)
    elif 0 < n <= 21:
        out = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        out = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        es = ("+" if e >= 0 else "-") + str(abs(e))
        out = (digits + "e" + es) if k == 1 else (digits[0] + "." + digits[1:] + "e" + es)
    return sign + out


def _jcs_str(s):
    if any(0xD800 <= ord(c) <= 0xDFFF for c in s):
        raise ValueError("lone surrogate")
    return json.dumps(s, ensure_ascii=False)


def canon_jcs_full(v):
    """RFC 8785 serialization with full number and UTF-16 key-order rules. Raises ValueError when the value
    cannot be serialized exactly (see the comment above)."""
    if v is None or isinstance(v, bool):
        return json.dumps(v)
    if isinstance(v, (int, float)):
        return _es_number(v)
    if isinstance(v, str):
        return _jcs_str(v)
    if isinstance(v, list):
        return "[" + ",".join(canon_jcs_full(x) for x in v) + "]"
    if isinstance(v, dict):
        keys = sorted(v, key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(_jcs_str(k) + ":" + canon_jcs_full(v[k]) for k in keys) + "}"
    raise ValueError(f"value of unserializable type {type(v).__name__}")


def _prev_jcs_hash(obj, exclude):
    """SHA-256 over RFC 8785 JCS of obj minus the excluded top-level members; None when not exactly serializable."""
    body = {k: v for k, v in obj.items() if k not in exclude}
    try:
        return sha256_hex(canon_jcs_full(body).encode("utf-8"))
    except ValueError:
        return None


def _prev_jcs_why(obj, exclude):
    try:
        canon_jcs_full({k: v for k, v in obj.items() if k not in exclude})
        return "unknown"
    except ValueError as e:
        return str(e)


def check_l1_prev_jcs(recs, ad, res, ctx):
    """sha256-prev-jcs (1.4.17-draft).

    A record carries no hash of its own. Each record's link field holds the
    SHA-256 of the RFC 8785 (JCS) serialization of the WHOLE previous record,
    minus the adapter's integrity.exclude_fields; the first record's link is
    null. Written for the Agent Audit Trail (draft-sharif-agent-audit-trail,
    SS6.1: prev_hash(N) = hex(SHA-256(JCS(record(N-1) without "batch")))).

    Because no record binds itself, the last record is bound by nothing in the
    log: a closing record names the head of everything before it, and the
    draft itself says its summary fields are protected only when the close is
    signed or externally anchored. So VLC-L1-3 is established here only against
    a head held independently of the log (--expect-head), taken as the hash of
    the final delivered record computed the same way. The checker does not
    verify the producer's own signatures under this mechanism.
    """
    integ = ad["integrity"]
    pf = integ["prev_field"]
    exclude = set(integ.get("exclude_fields") or [])
    if ctx.expect_root:
        raise UsageError("--expect-root is not defined under sha256-prev-jcs: the first record has no "
                         "predecessor and its link is null; supply --expect-head")
    if ctx.expect_prefix:
        raise UsageError("--expect-prefix-head is not yet defined under sha256-prev-jcs")
    tomb = integ.get("tombstone")
    tombstoned = []
    em = integ.get("end_marker")
    body, end = list(recs), None
    if em:
        last = recs[-1]
        w = em.get("where")
        if last.cls == em.get("class") and (w is None or dig(last.obj, w["field"]) == w["equals"]):
            end, body = last, list(recs[:-1])
        else:
            want = em.get("class") + (f" with {w['field']} = {w['equals']!r}" if w else "")
            res.fail("VLC-L1-3", f"last record is not the declared end marker ({want}): truncation undetectable")
    if not body:
        res.fail("VLC-L1-1", "no records before the end marker")
        return None
    head = None
    for k, r in enumerate(body + ([end] if end is not None else [])):
        link = dig(r.obj, pf)
        if k == 0:
            if link is not None:
                res.fail("VLC-L1-1", f"record {r.i}: the first record's {pf} must be null, got {str(link)[:20]!r}")
                return None
        elif not isinstance(link, str) or link != head:
            res.fail("VLC-L1-1", f"record {r.i} does not link to its predecessor ({pf} is not the hash of the "
                                 f"record before it): a record was edited, removed, inserted or reordered")
            return None
        if tomb and dig(r.obj, tomb["where"]["field"]) == tomb["where"]["equals"]:
            carried = dig(r.obj, tomb["hash_field"])
            if not (isinstance(carried, str) and len(carried) == 64 and all(c in "0123456789abcdef" for c in carried)):
                res.fail("VLC-L1-1", f"record {r.i} is a tombstone without a well-formed {tomb['hash_field']} "
                                     f"(64 lowercase hex): the chain cannot continue past it")
                return None
            tombstoned.append(r.i)
            head = carried
            continue
        h = _prev_jcs_hash(r.obj, exclude)
        if h is None:
            res.fail("VLC-L1-1", f"record {r.i} carries no recomputable binding: {_prev_jcs_why(r.obj, exclude)}; "
                                 f"a value RFC 8785 cannot serialize exactly is refused, not guessed")
            return None
        head = h
    ctx.end_bound = False
    if end is not None:
        if ctx.expect_head and head == ctx.expect_head:
            res.ok("VLC-L1-3", "the end marker names the head of every record before it, and the final "
                               "record's hash equals the head supplied independently of the log")
        elif not ctx.expect_head:
            res.fail("VLC-L1-3", "not established: under sha256-prev-jcs no record binds itself, so the end "
                                 "marker can be dropped with the records before it and a new one written that "
                                 "links correctly; supply --expect-head (the hash of the final record, held "
                                 "independently of the log, e.g. from an external anchor or a signed close)")
    if ctx.expect_head and head != ctx.expect_head:
        res.fail("VLC-L1-1", f"final head {head[:16]}... does not equal the independently supplied head "
                             f"{ctx.expect_head[:16]}...: the log was truncated, extended or rewritten")
        return None
    tnote = ""
    if tombstoned:
        tnote = (f"; {len(tombstoned)} record(s) replaced by tombstones (record {', '.join(map(str, tombstoned))}): "
                 f"the chain continues through each one's carried hash of the erased original, so the erased "
                 f"content is not checked and the tombstone's own content is bound by nothing the checker "
                 f"verifies (in an unsigned chain anyone who can write the log can tombstone any record)")
    if ctx.expect_head:
        res.ok("VLC-L1-1", "chain consistent AND its head equals the value supplied independently of the log" + tnote)
    else:
        res.ok("VLC-L1-1", "chain consistent from the null first link; a complete rewrite is detectable only "
                           "against an independently held head (--expect-head)" + tnote)
    _l1_declared(ad, res)
    return head


def check_l1(recs, ad, res, ctx):
    mech = ad["integrity"]["mechanism"]
    if mech == "none":
        if ctx.expect_prefix:
            raise UsageError("--expect-prefix-head needs an integrity mechanism; this adapter declares none")
        res.fail("VLC-L1-1", "adapter declares no integrity binding")
        res.fail("VLC-L1-2", "no mechanism to recompute")
        res.fail("VLC-L1-3", "no end marker binding")
        return None
    if mech == "merkle-tlog":
        if ctx.expect_prefix:
            raise UsageError("--expect-prefix-head is for the hash-chain mechanisms; under merkle-tlog a root "
                             "held at an earlier tree size is --expect-root")
        return check_l1_merkle(recs, ad, res, ctx)
    if mech == "sha256-prev-jcs":
        return check_l1_prev_jcs(recs, ad, res, ctx)

    if mech in ("sha256-canonical-fields", "sha256-cbor-fields"):
        why = check_canonical_fields_adapter(recs, ad)
        if why:
            res.fail("VLC-L1-1", why)
            return None

    prev = chain_root(recs, ad)
    if prev is None:
        res.fail("VLC-L1-1", "chain root not derivable from the delivered set")
        return None

    if ctx.expect_root and prev.hex() != ctx.expect_root:
        res.fail("VLC-L1-1", f"chain root {prev.hex()[:16]}... does not equal the independently "
                             f"supplied root {ctx.expect_root[:16]}...: the log was re-rooted or is a different log")
        return None

    skip_first = ad["integrity"].get("root", {}).get("kind") in ("field_of_first_record", "canonical_first_record")
    body = recs[1:] if skip_first else recs
    # the first record's own hash must equal the root when the root is derived
    # from it -- otherwise the root is unpinned and L1 is vacuous
    if skip_first and recs[0].hash and recs[0].hash != prev.hex():
        res.fail("VLC-L1-1", "root record hash does not equal the derived root")
        return None

    em = ad["integrity"].get("end_marker")
    end = None
    if em:
        last = recs[-1]
        if last.cls != em.get("class"):
            res.fail("VLC-L1-3", f"last record class is {last.cls!r}, "
                                 f"expected {em.get('class')!r}: truncation undetectable")
        else:
            end = last
            body = body[:-1]

    # Under sha256-hex-join the hash covers content_field only, so the record class
    # is outside the binding: relabelling an interior entry (to the end-marker class,
    # or to anything else) changes no hash. Classes drive coverage and loss, so every
    # interior record must be a chain link of the adapter's declared link_class; only
    # the final record may carry the end-marker class.
    if mech == "sha256-hex-join" and ad.get("record_class_field"):
        lc = ad["integrity"].get("link_class")
        # 1.4.13-draft (EXT-037): a class read from the BOUND record is inside
        # the binding (content digest -> record bytes -> the class member), so
        # relabelling it changes the digest and the rule's reason does not apply.
        # A line that carries no bound record is classed by the line itself, as
        # before, and must still be the link class.
        cfp = ad["record_class_field"]
        class_is_bound = bool(ad.get("record_binding")) and cfp.startswith(RECORD_KEY + ".")
        for r in body:
            if r.cls != lc and class_is_bound and dig(r.obj, cfp) is not None:
                continue
            if r.cls != lc:
                res.fail("VLC-L1-1", f"record {r.i} has class {r.cls!r}: under sha256-hex-join the class is "
                                     f"not bound, so every interior record must be a {lc!r} chain link")
                return None

    prev_raw = b""
    # EXT-013. Under sha256-prev-field each record's hash covers its OWN prev
    # field, so a record is self-consistent whatever that field says. Nothing
    # compared it with the hash of the record actually before it, so deleting
    # or reordering records left every hash valid. The link is checked here.
    link_field = (ad["integrity"].get("prev_field")
                  if mech in ("sha256-prev-field", "sha256-canonical-fields", "sha256-hex-join",
                              "sha256-chain-jcs-nested", "sha256-prev-join-raw",
                              "sha256-cbor-fields") else None)
    # EXT-035 (1.4.10-draft). Opt-in: integrity.ordinal. Every link can recompute
    # on a log that has lost a record: remove one, re-derive the later links and
    # the end marker, leave the survivors' numbers as issued, and nothing in the
    # chain is wrong. Where the adapter declares the producer's ordinal, the walk
    # reads it as well as the links. This catches a gap or a repeat in the
    # numbering and nothing more: a forger who also renumbers the survivors
    # leaves a clean sequence, and only a head held independently of the log from
    # after the removal catches that. The report says so.
    ordn = ad["integrity"].get("ordinal")
    want = ordn.get("start", 1) if ordn else None
    # EXT-039 (1.4.19-draft). Opt-in: integrity.ordinal.where. A mixed-class
    # chain numbers one class of record (the events) and frames it with records
    # that carry no ordinal (a coverage declaration, a policy note, the end
    # marker). Where the adapter declares where = {"field": f, "equals": v},
    # the walk reads the ordinal only on records whose f equals v, exactly as
    # EXT-035 reads it on every record otherwise. The limit is unchanged and
    # still stated in the report: a removal with the survivors renumbered
    # leaves no gap here, and only an independent witness or a head held from
    # after the removal catches that.
    o_where = ordn.get("where") if ordn else None
    heads = []                 # heads[k-1]: the running head after k body records (#37)
    raws = []
    for r in body:
        if ordn and (o_where is None
                     or dig(r.obj, o_where.get("field", "")) == o_where.get("equals")):
            got = dig(r.obj, ordn["field"])
            if isinstance(got, bool) or not isinstance(got, int) or got != want:
                res.fail("VLC-L1-1", f"record {r.i} carries {ordn['field']} {got!r} where {want} is expected: "
                                     f"the declared ordinal does not run {ordn.get('start', 1)}, "
                                     f"{ordn.get('start', 1) + 1}, ... without a gap or a repeat, so a record "
                                     f"was removed, inserted or reordered and the later links re-derived")
                return None
            want += 1
        if link_field is not None and str(dig(r.obj, link_field) or "") != prev.hex():
            res.fail("VLC-L1-1", f"record {r.i} does not link to its predecessor")
            return None
        h = rec_hash(prev, r, ad, prev_raw)
        if h is None:
            res.fail("VLC-L1-1", f"record {r.i} carries no recomputable binding")
            return None
        if h != (r.hash or ""):
            res.fail("VLC-L1-1", f"binding broken at record {r.i}")
            return None
        prev_raw = r.raw.encode()
        if h:
            prev = bytes.fromhex(h)
        if ctx.expect_prefix:      # 1.4.21-draft: kept only when a prefix head is to be placed
            heads.append(prev)
            raws.append(prev_raw)

    if end is not None:
        head_src = end.obj
        if em.get("content_json_field"):
            # The head sits inside a string member holding JSON (a Nostr event's
            # `content`, for one). Parse that member and read head_field from it.
            # Same I-JSON hooks as load(): a duplicate member name or a non-finite
            # number in the embedded JSON is a LogError, not a last-wins read.
            inner = dig(end.obj, em["content_json_field"])
            try:
                head_src = json.loads(inner, object_pairs_hook=_no_duplicate_names,
                                      parse_constant=_reject_nonfinite, parse_int=_bounded_int) if isinstance(inner, str) else None
            except json.JSONDecodeError:
                head_src = None
        claimed = dig(head_src, em.get("head_field", "head"))
        head_ok = claimed is not None and str(claimed) == prev.hex()
        # EXT-022. The head comparison alone does not detect truncation when the
        # end marker is not itself bound by the chain. The marker names the head
        # of whatever precedes it, so an editor who drops the last k records and
        # copies the new last record's hash into the marker -- no hash computed
        # -- passes the comparison. The marker counts as bound only when its own
        # binding is recomputed here and verifies.
        end_bound = False
        if em.get("self_bound", True):
            if link_field is not None and str(dig(end.obj, link_field) or "") != prev.hex():
                res.fail("VLC-L1-1", "end marker does not link to its predecessor")
                return None
            h = rec_hash(prev, end, ad, prev_raw) if end.hash else None
            if h is not None and h != end.hash:
                res.fail("VLC-L1-1", "end marker binding broken")
                return None
            if h:
                end_bound = True
                prev = bytes.fromhex(h)
        ctx.end_bound = end_bound
        signed = (check_signed_checkpoint(end, body, ad, em["signed_checkpoint"])
                  if em.get("signed_checkpoint") else None)
        if ordn and ordn.get("end_marker_field"):
            last_ord = want - 1
            mk_ord = dig(end.obj, ordn["end_marker_field"])
            if isinstance(mk_ord, bool) or mk_ord != last_ord:
                res.fail("VLC-L1-1", f"end marker carries {ordn['end_marker_field']} {mk_ord!r} over a last "
                                     f"record whose ordinal is {last_ord}: the marker counts records that "
                                     f"were not delivered")
                return None
        if claimed is None:
            res.fail("VLC-L1-3", "end marker carries no head value")
        elif not head_ok:
            res.fail("VLC-L1-3", "end marker head does not match the recomputed binding")
        elif end_bound:
            res.ok("VLC-L1-3", "end marker is bound by the chain and names the recomputed head")
        elif signed is not None and signed[0]:
            res.ok("VLC-L1-3", signed[1])
        elif signed is not None:
            # a declared signed checkpoint that does not verify is a failure even against
            # a supplied head: the log presents a signature and it is wrong
            res.fail("VLC-L1-3", signed[1])
        elif ctx.expect_head:
            # the final head is compared with the independent value below; a
            # mismatch there fails VLC-L1-1 and the level with it
            res.ok("VLC-L1-3", "end marker is not bound by the chain; the tail is anchored "
                               "by the head supplied independently of the log")
        else:
            why = ("the adapter declares it not self-bound" if not em.get("self_bound", True)
                   else "it carries no recomputable binding of its own")
            res.fail("VLC-L1-3", f"not established: the end marker names the recomputed head, but "
                                 f"{why}, so records dropped from the tail with the marker's head "
                                 f"rewritten are undetectable on the log alone; supply --expect-head "
                                 f"(a head obtained independently of the log)")
    elif not em:
        res.fail("VLC-L1-3", "adapter declares no end marker: truncation undetectable")
    # else: the adapter declares one and the log lost it; that was already reported above
    # with the record it found instead, and must not be overwritten by a claim about the adapter.

    # EXT-008. On the log alone this establishes that the chain is internally
    # consistent from the root the log states. It does not establish resistance
    # to a complete rewrite: anyone who can recompute the binding can alter a
    # record and re-derive every later link and the end marker. That needs a
    # root or head the verifier obtained independently of the log (VLC-L1-1's
    # "published root"), and the report says so rather than implying more.
    if ctx.expect_head and prev.hex() != ctx.expect_head:
        res.fail("VLC-L1-1", f"final head {prev.hex()[:16]}... does not equal the independently "
                             f"supplied head {ctx.expect_head[:16]}...")
        return None
    prefix_note = ""
    if ctx.expect_prefix:
        why = _check_prefix_head(ctx, ad, body, heads, raws, end, link_field, ordn)
        if why:
            res.fail("VLC-L1-1", why)
            return None
        pr = ctx.prefix_result
        tail = (f"; records {pr['matched_at'] + 1} to {len(body)} are chain-consistent and bound only by "
                f"the log's own end marker, NOT by the held value" if pr["matched_at"] < len(body) else "")
        prefix_note = (f"; records 1 to {pr['matched_at']} are anchored by a value held independently of "
                       f"the log ({pr['form']} at length {pr['matched_at']})" + tail)
        lb = pr.get("located_by")
        if lb:
            prefix_note += (f"; the held value was placed by entry number {lb['entry']} in field {lb['field']!r}, "
                            + ("which the chain binds" if lb["hash_bound"] else
                               "which the hash does not cover: the number located the record and the match "
                               "is the held value's, so it is not shown that this record was entry "
                               f"{lb['entry']} when the value was taken"))
    anchored = [k for k, v in (("root", ctx.expect_root), ("head", ctx.expect_head)) if v]
    ord_note = prefix_note
    if ordn:
        ord_note = prefix_note + (f"; the declared ordinal {ordn['field']!r} runs {ordn.get('start', 1)} to {want - 1} "
                    f"without a gap (a removal with the survivors renumbered leaves no gap and is "
                    f"detectable only against a head held from after it)")
    if anchored:
        res.ok("VLC-L1-1", "chain consistent AND its " + " and ".join(anchored) +
                           " equal the value(s) supplied independently of the log" + ord_note)
    elif ctx.expect_prefix:
        res.ok("VLC-L1-1", "chain consistent from the root the log states" + ord_note)
    else:
        res.ok("VLC-L1-1", "chain consistent from the root the log states; a complete "
                           "rewrite is detectable only against an independently held root or head "
                           "(--expect-root / --expect-head)" + ord_note)
    _l1_declared(ad, res)
    return prev.hex()


def _check_prefix_head(ctx, ad, body, heads, raws, end, link_field, ordn):
    """--expect-prefix-head HEX[@N] (1.4.12-draft, issue 37).

    A head someone held when the log was SHORTER. Under merkle-tlog,
    --expect-root already takes a root held at an earlier tree size; the hash
    chains had no equivalent, so a peer's held head could only be used against
    an export cut at exactly that length by hand.

    Two forms are tried. HEAD: the running head after exactly N body records
    (after some prefix, when N is not given). MARKER: for an adapter whose end
    marker is bound by the chain, the end marker as it would have stood after N
    records, rebuilt with the adapter's own recipe; N is required, and the form
    exists only under sha256-canonical-fields, where a record's hash is a
    function of its parsed fields and so can be rebuilt.

    Rebuilding the marker needs to know which of its fields move with the
    length. The head and the link do, by declaration. Any other hashed field
    is taken from record N when the adapter's ordinal names it, or when the
    DELIVERED marker carries the delivered last record's value for it. That
    second rule reads the log, which is what an attacker controls -- and it
    cannot produce a false match: the result is compared with a SHA-256 the
    verifier brought, so a wrong guess about the recipe can only fail.

    HEX#K (1.4.16-draft). The verifier states the ENTRY NUMBER the value was
    held at, which is what a peer's receipt usually carries, instead of a
    count of records; a chain that does not start at 1 no longer needs the
    subtraction that produced a false "truncated" in review (entry 281 of a
    chain starting at 40 is length 242). The number is read from the adapter's
    integrity.ordinal.field, or from --entry-field where the mechanism cannot
    bind one. K only LOCATES a record; it then becomes the length N and
    everything above applies unchanged. A field the hash does not cover can be
    relabelled by whoever wrote the log, and that cannot produce a false
    match: wherever K is made to point, the running head there must equal a
    SHA-256 the verifier brought. What an unbound number cannot show is that
    the matching record really was entry K, and the report says so.

    Returns a failure sentence, or None with ctx.prefix_result set.
    """
    want_hex, n = ctx.expect_prefix
    total = len(body)
    located = None
    if ctx.prefix_entry is not None:
        k_entry = ctx.prefix_entry
        bound = bool(ordn) and ctx.entry_field in (None, ordn["field"])
        ef = ctx.entry_field or (ordn["field"] if ordn else None)
        if ef is None:
            raise UsageError("--expect-prefix-head HEX#K needs to know where the entry number is: this adapter "
                             "declares no integrity.ordinal, so name the field with --entry-field")
        nums = [dig(r.obj, ef) for r in body]
        ints = [v for v in nums if isinstance(v, int) and not isinstance(v, bool)]
        at = [i for i, v in enumerate(nums) if isinstance(v, int) and not isinstance(v, bool) and v == k_entry]
        if len(at) > 1:
            return (f"entry number {k_entry} is carried by {len(at)} records in field {ef!r} (records "
                    f"{', '.join(str(i + 1) for i in at[:5])}); a held head cannot be placed")
        if not at:
            if not ints:
                return f"no record carries an integer in field {ef!r}, so entry {k_entry} cannot be located"
            if k_entry > max(ints):
                return (f"truncated below the held entry: the value was held at entry {k_entry} and the "
                        f"export's last entry is {max(ints)}")
            return (f"no record carries entry number {k_entry} in field {ef!r} (the export runs "
                    f"{min(ints)} to {max(ints)}): the entry was removed, or the value was held at a "
                    f"different log")
        n = at[0] + 1
        located = {"entry": k_entry, "field": ef, "hash_bound": bound}
    def elsewhere():
        """A length was asserted and is wrong, but the value IS this log's head
        at another length. Still a failure. The commonest cause is an entry
        number passed as a length on a chain that does not start at 1
        (reviewing PR 39: entry 281 is length 242), and "truncated" or
        "rewritten" would send the reader the wrong way."""
        other = [k for k in range(1, total + 1) if heads[k - 1].hex() == want_hex]
        if located and other:
            e = dig(body[other[0] - 1].obj, located["field"])
            return (f". The value is this log's running head at length {other[0]} (entry {e}), not at "
                    f"entry {located['entry']}")
        return (f". The value is this log's running head at length {other[0]}, not {n}: N is a count of "
                f"records, not an entry number") if other else ""

    if n is not None and n > total:
        return (f"truncated below the held length: the value was held at length {n} and the export "
                f"holds {total} record(s)") + elsewhere()

    def marker_at(k):
        em = ad["integrity"].get("end_marker") or {}
        if (ad["integrity"]["mechanism"] != "sha256-canonical-fields" or end is None
                or not em.get("self_bound", True) or not end.hash):
            return None
        head = heads[k - 1].hex()
        obj = dict(end.obj)
        obj[em.get("head_field", "head")] = head
        if link_field is not None:
            obj[link_field] = head
        last, at = body[-1].obj, body[k - 1].obj
        moving = {ordn["end_marker_field"]: ordn["field"]} if ordn and ordn.get("end_marker_field") else {}
        for f in ad["integrity"]["hash_fields"]:
            if f in (em.get("head_field", "head"), link_field) or f not in obj:
                continue
            src = moving.get(f, f)
            if f in moving or (src in last and last[src] == end.obj[f]):
                if src not in at:
                    return None
                obj[f] = at[src]
        return rec_hash(heads[k - 1], Rec(end.i, end.raw, obj, end.cls, end.hash), ad, raws[k - 1])

    hit = form = None
    if n is not None:
        if heads[n - 1].hex() == want_hex:
            hit, form = n, "the running head"
        elif marker_at(n) == want_hex:
            hit, form = n, "the end marker rebuilt"
    else:
        for k in range(total, 0, -1):
            if heads[k - 1].hex() == want_hex:
                hit, form = k, "the running head"
                break
    if hit is None:
        where = f"at length {n}" if n is not None else "at any length"
        if located:
            where = f"at entry {located['entry']} (record {n} of this export)"
        why = (f"no prefix produces the held value {want_hex[:16]}... {where}: the log was rewritten at or "
               f"below the held length, or it is a different log")
        if n is not None:
            why += elsewhere()
        return why
    ctx.prefix_result = {"value": want_hex, "requested_n": n, "matched_at": hit, "form": form,
                         "anchored_by_held_value": [1, hit],
                         "chain_consistent_only": [hit + 1, total] if hit < total else None}
    if located:     # present only for HEX#K, so no existing report gains a key
        ctx.prefix_result["located_by"] = located
    return None


def _l1_declared(ad, res):
    """VLC-L1-2 and VLC-L1-4, attested, for every mechanism."""
    # These two used to default to TRUE, which meant an adapter that said
    # nothing at all passed them. That is not trusting an assertion, it is
    # manufacturing one out of silence. Both must now be stated explicitly.
    doc = ad["integrity"].get("documented")
    if doc is True:
        res.ok("VLC-L1-2", ad["integrity"].get("documentation", "declared documented"))
    elif doc is False:
        res.fail("VLC-L1-2", "adapter marks the mechanism as undocumented")
    else:
        res.fail("VLC-L1-2", "adapter does not state whether the mechanism is "
                             "documented; silence is not a declaration")

    prim = ad["integrity"].get("primitive")
    pdoc = ad["integrity"].get("primitive_documented")
    if pdoc is True and prim:
        res.ok("VLC-L1-4", f"primitive {prim}")
    elif pdoc is False:
        res.fail("VLC-L1-4", "primitive strength/lifetime not documented")
    else:
        res.fail("VLC-L1-4", "adapter does not name the primitive and state that "
                             "its strength and lifetime are documented")


# ===========================================================================
# LEVEL 2 -- windowed declarations (1.4.6-draft)
# ---------------------------------------------------------------------------
def check_signature_hop(recs, ad, ctx):
    """1.4.7-draft, signatures.mode "key_statement_hop" (vlc-1 PR #12): a
    declaration is the PRODUCER's word only if the producer signed it. Two
    tiers, one hop. The operator key stays cold and is pinned by the verifier
    out of band (--operator-key); it signs key statements, each naming a
    working ledger key. Every record of a signed class must be signed by a
    ledger key that a valid key statement named EARLIER in the delivered set.

    The signature is Ed25519 (RFC 8032) over the bound record's bytes exactly
    as delivered (record_binding.record_field), carried on the line in
    sig_field as {alg, key_id, sig}. A key id is sha256 of the 32 public key
    bytes. Returns a list of problems; empty when every hop verifies."""
    sg = ad["signatures"]
    rf = (ad.get("record_binding") or {}).get("record_field")
    sf = sg["sig_field"]
    op_hex = ctx.operator_key if ctx else None
    if not op_hex:
        return ["the adapter declares signed declarations, but no operator key was pinned "
                "(--operator-key): the hop cannot be checked from the log alone"]
    op_pub = bytes.fromhex(op_hex)
    op_kid = sha256_hex(op_pub)
    stmt_cls, signed = sg["statement_class"], set(sg["signed_classes"])
    ledger = {}                 # key_id -> public key bytes, named so far
    problems = []

    def sig_ok(r, kid, pub):
        s = r.obj.get(sf)
        if not isinstance(s, dict) or s.get("alg") != "Ed25519" or s.get("key_id") != kid:
            return f"record {r.i}: carries no Ed25519 {sf} by key {str(kid)[:12]}"
        raw = s.get("sig")
        if not (isinstance(raw, str) and re.fullmatch(r"[0-9a-f]{128}", raw)):
            return f"record {r.i}: {sf}.sig is not 64 bytes of lowercase hex"
        msg = r.obj.get(rf)
        if not isinstance(msg, str):
            return f"record {r.i}: no bound record bytes to verify the signature over"
        if not ed25519_verify(pub, msg.encode("utf-8"), bytes.fromhex(raw)):
            return f"record {r.i}: the signature does not verify"
        return None

    for r in recs:                      # delivered order is chain order
        if r.cls == stmt_cls:
            if dig(r.obj, sg["statement_operator_key_id_field"]) != op_kid:
                problems.append(f"record {r.i}: the key statement names an operator key "
                                f"other than the pinned one")
                continue
            why = sig_ok(r, op_kid, op_pub)
            if why:
                problems.append(why + " (key statement, operator key)")
                continue
            lk = dig(r.obj, sg["statement_key_field"])
            lpub = lk.get("public_key") if isinstance(lk, dict) else None
            if not (isinstance(lpub, str) and re.fullmatch(r"[0-9a-f]{64}", lpub)) \
                    or lk.get("alg") != "Ed25519" or lk.get("key_id") != sha256_hex(bytes.fromhex(lpub)):
                problems.append(f"record {r.i}: the named key is not an Ed25519 key whose id "
                                f"is the sha256 of its bytes")
                continue
            ledger[lk["key_id"]] = bytes.fromhex(lpub)
        elif r.cls in signed:
            kid = dig(r.obj, sg["signer_key_id_field"])
            if kid not in ledger:
                problems.append(f"record {r.i}: its signer is not a key the operator named "
                                f"before it")
                continue
            why = sig_ok(r, kid, ledger[kid])
            if why:
                problems.append(why)
    return problems


def check_l2_windowed(recs, ad, res, lo, delivered, ctx=None):
    """loss.mode "windowed_declaration": the producer declares production per
    window, inside chained declaration records (checkpoints). Designed with
    the first L2 walk (issue #12): each declaration carries an ordinal window
    [from, to] and the counts {received, refused, lost} for that window, with
    received = written-in-window + refused + lost. The verifier:

      * closes the identity PER WINDOW against its own count of delivered
        records whose ordinal lies in the window,
      * requires the windows to tile the ordinal line from the declared start
        with no gap and no overlap,
      * allows an undeclared TAIL after the last window only if its ordinals
        are contiguous -- records awaiting their window's declaration. A gap
        in the tail is a loss nobody has declared. What a tail CANNOT show is
        a drop before an ordinal was assigned; that stays invisible until the
        window's declaration closes over it, and the note says so.

    produced (global) = sum of received over the declarations; the identity
    closes as delivered + declared(refused+lost) == produced over the
    declared span, with the tail reported alongside.

    Adapter keys (under "loss"): declaration_class, interval_fields
    [from_field, to_field], received_field, lost_field, refused_field
    (optional: omit to keep refusals out of scope), event_ordinal_field,
    ordinal_start (integer, default 1), refused_complete_since_field
    (optional, 1.4.9-draft: the ordinal from which refusals are counted).
    """
    def count(v, where):
        # EXT-023 discipline: a count is a non-negative JSON integer or nothing
        return v if type(v) is int and v >= 0 else None

    dc = lo.get("declaration_class")
    iv = lo.get("interval_fields")
    rf = lo.get("received_field")
    lf = lo.get("lost_field")
    ff = lo.get("refused_field")          # optional: refusals in scope or not
    # 1.4.9-draft (PR #12): the first declared window may start before the
    # producer began counting refusals. refused_complete_since is the ordinal
    # from which every refusal in the window is counted; refusals of offers
    # made before it are in neither `refused` nor `received`. Rules, as the
    # operator stated them: from <= v <= to + 1; only the FIRST window may
    # have v > from (every later window has v == from); the window still
    # closes as before. The span from..v-1 makes no refusal claim: it is a
    # stated boundary, reported as such, not a loss. Absent field = from,
    # which is what a declaration meant before the field existed.
    rcf = lo.get("refused_complete_since_field")
    ordf = lo.get("event_ordinal_field")
    start = lo.get("ordinal_start", 1)
    if not dc or not iv or not rf or not lf or not ordf or type(start) is not int:
        res.fail("VLC-L2-1", "windowed_declaration needs declaration_class, interval_fields, "
                             "received_field, lost_field, event_ordinal_field and an integer "
                             "ordinal_start")
        res.fail("VLC-L2-5", "no completeness identity is computable")
        return None

    # The unit is the BOUND RECORD, whatever its class: in this mode the
    # producer's written_in_window is to-from+1 "read from the chain itself"
    # (issue #12), which counts checkpoints and batch records like any other
    # entry -- so the verifier's window count does too. The adapter's boundary
    # note says what the unit means operationally.
    # EXT-027 (2026-11-28, reported by the JIDEC operator from their synthetic
    # run in the ledger's real export shape): the end marker is the FRAME, not
    # a record of the chain, exactly as the delivered set already treats it.
    # Counting it here broke both ways: a marker carrying the n of the head it
    # binds (the live ledger's numbering) read as a duplicate ordinal, and a
    # marker numbered n+1 (the template's) was reported as a tail record
    # awaiting declaration. Marker classes are left out of the ordinal set.
    markers = set(ad.get("marker_classes", []))
    by_ord = {}
    dup_ord = []
    for r in recs:
        if r.cls in markers:
            continue
        o = dig(r.obj, ordf)
        if type(o) is int:
            if o in by_ord:
                dup_ord.append(o)
            by_ord[o] = r

    produced = 0
    declared = 0
    n_decls = 0
    problems = []
    windows = []
    for r in recs:
        if r.cls != dc:
            continue
        n_decls += 1
        a, b = dig(r.obj, iv[0]), dig(r.obj, iv[1])
        rec_v = count(dig(r.obj, rf), f"record {r.i} {rf!r}")
        lost_v = count(dig(r.obj, lf), f"record {r.i} {lf!r}")
        ref_v = count(dig(r.obj, ff), f"record {r.i} {ff!r}") if ff else 0
        if type(a) is not int or type(b) is not int or a < start or b < a:
            problems.append(f"record {r.i}: window {a!r}..{b!r} is missing or malformed")
            continue
        if rec_v is None or lost_v is None or ref_v is None:
            problems.append(f"record {r.i}: received/refused/lost must be non-negative "
                            f"JSON integers")
            continue
        got = sum(1 for o in by_ord if a <= o <= b)
        if got + ref_v + lost_v != rec_v:
            problems.append(f"record {r.i}: window {a}..{b} does not close: {got} written "
                            f"+ {ref_v} refused + {lost_v} lost != {rec_v} received")
        # 1.4.7-draft, head cross-check (PR #12): a checkpoint seals the head
        # through `to`, so its declaration may cover exactly that span. The
        # sealed head's ordinal must equal `to`, and the sealed entry hash
        # must be the hash of the delivered entry at `to`. Otherwise a window
        # could be declared over a span its own seal does not cover.
        hnf, hhf = lo.get("head_n_field"), lo.get("head_hash_field")
        if hnf:
            hn = dig(r.obj, hnf)
            if type(hn) is not int or hn != b:
                problems.append(f"record {r.i}: the sealed head is n={hn!r}, but the "
                                f"window it declares ends at {b}")
        if hhf:
            hh, at_to = dig(r.obj, hhf), by_ord.get(b)
            if at_to is None:
                problems.append(f"record {r.i}: entry {b}, the end of the declared window, "
                                f"is not delivered, so the sealed head cannot be checked")
            elif hh != at_to.hash:
                problems.append(f"record {r.i}: the sealed head hash is not the hash of "
                                f"entry {b}, the end of the declared window")
        since = a
        if rcf:
            v = dig(r.obj, rcf)
            if v is not None:
                if type(v) is not int or not (a <= v <= b + 1):
                    # reported once; the window itself still tiles, so the
                    # problem is not echoed as a gap in the declared span
                    problems.append(f"record {r.i}: refusals complete since {v!r} is not an "
                                    f"integer in {a}..{b + 1}, the window it qualifies")
                else:
                    since = v
        produced += rec_v
        declared += ref_v + lost_v
        windows.append((a, b, r.i, since))

    if dup_ord:
        problems.append(f"duplicate event ordinal(s): {sorted(set(dup_ord))[:5]}")
    windows.sort()
    expect = start
    partial = None
    for k, (a, b, at, since) in enumerate(windows):
        if since != a:
            if k == 0:
                partial = (a, since)
            else:
                problems.append(f"record {at}: refusals complete since {since}, but only the "
                                f"first window may start counting refusals after its own "
                                f"start ({a})")
        if a != expect:
            problems.append(f"record {at}: window starts at {a}, expected {expect} "
                            f"({'gap' if a > expect else 'overlap'} in the declared span)")
        expect = max(expect, b + 1)
    tail = sorted(o for o in by_ord if o >= expect)
    covered = [o for o in by_ord if o < expect]
    stray = sorted(set(covered) - set(range(start, expect)) & set(covered))
    if stray:
        problems.append(f"delivered ordinal(s) below the declared start: {stray[:5]}")
    tail_note = ""
    if tail:
        want = list(range(expect, expect + len(tail)))
        if tail != want:
            gaps = sorted(set(range(tail[0], tail[-1] + 1)) - set(tail))[:5]
            problems.append(f"undeclared tail {expect}.. has ordinal gap(s) {gaps}: "
                            f"a loss no declaration covers")
        else:
            tail_note = (f"; {len(tail)} record(s) in the not-yet-declared tail "
                         f"({expect}..{tail[-1]}), contiguous, awaiting the next "
                         f"declaration -- a drop before ordinal assignment in this "
                         f"span is not yet visible")

    if n_decls == 0:
        res.fail("VLC-L2-1", "no declaration records found")
        res.fail("VLC-L2-2", "no declarations to examine")
        res.fail("VLC-L2-5", "no completeness identity is computable")
        return None
    scope_note = ""
    if partial:
        a0, s0 = partial
        scope_note = (f"; refusals in scope from ordinal {s0}: {a0}..{s0 - 1} make no refusal "
                      f"claim, a boundary stated in the first declaration, not a loss")
    res.ok("VLC-L2-1", f"produced = {produced} over {n_decls} window declaration(s)"
           + (" (refusals in scope)" if ff else " (refusals out of scope by adapter)")
           + scope_note)
    if problems:
        res.fail("VLC-L2-2", "; ".join(problems[:3]) +
                 (f" (+{len(problems) - 3} more)" if len(problems) > 3 else ""))
    else:
        res.ok("VLC-L2-2", f"{n_decls} window declaration(s), each stating its interval "
                           f"and counts")

    outside = _hex_join_unbound_declaration(ad, lo)
    if ad["integrity"]["mechanism"] == "none":
        res.fail("VLC-L2-3", "no integrity binding, so declarations are removable")
    elif outside:
        # EXT-037: this used to pass. Each declaration record carried a hash,
        # and that was the whole test; under sha256-hex-join the hash does not
        # cover the counts unless they are read from the bound record.
        res.fail("VLC-L2-3", outside)
    else:
        bound = all(r.hash for r in recs if r.cls == dc)
        sig_problems = check_signature_hop(recs, ad, ctx) if ad.get("signatures") else []
        if not bound:
            res.fail("VLC-L2-3", "a window declaration carries no binding")
        elif sig_problems:
            # 1.4.7-draft: a declaration the producer did not sign is not the
            # producer's declaration, however well it is chained
            res.fail("VLC-L2-3", "signed declarations: " + "; ".join(sig_problems[:3]) +
                     (f" (+{len(sig_problems) - 3} more)" if len(sig_problems) > 3 else ""))
        elif ad.get("signatures"):
            res.ok("VLC-L2-3", "every declaration is bound, and signed by a ledger key the "
                               "pinned operator key named before it")
        else:
            res.ok("VLC-L2-3")

    ob = lo.get("overflow_behaviour")
    if ob in ("block", "drop_oldest", "drop_newest", "drop_counted"):
        res.ok("VLC-L2-4", ob)
    elif ob == "silent":
        res.fail("VLC-L2-4", "producer cannot detect discard: L2 not claimable")
    else:
        res.fail("VLC-L2-4", "overflow behaviour not declared")

    in_span = len(covered)
    lhs = in_span + declared
    if problems:
        res.fail("VLC-L2-5", "identity not established: " + problems[0] +
                 (f" (+{len(problems) - 1} more)" if len(problems) > 1 else ""))
        res.fail("VLC-L2-6", "completeness not established")
    elif lhs == produced:
        res.ok("VLC-L2-5", f"{in_span} written + {declared} declared (refused+lost) "
                           f"== {produced} received over the declared span" + scope_note
                           + tail_note)
        res.ok("VLC-L2-6")
    else:
        res.fail("VLC-L2-5", f"identity does not close: {in_span} + {declared} = {lhs} "
                             f"!= {produced} received ({produced - lhs} unaccounted for)")
        res.fail("VLC-L2-6", "log is NOT COMPLETE")
    return {"produced": produced, "delivered": in_span, "declared_lost": declared}


# LEVEL 2 -- loss accounting
# ===========================================================================
def check_l2(recs, ad, res, ctx):
    lo = ad.get("loss")
    if not lo or lo.get("mode") == "none":
        res.fail("VLC-L2-1", "adapter declares no production count or ordinal")
        res.fail("VLC-L2-5", "no completeness identity is computable")
        return None
    mode = lo.get("mode", "declaration")
    if ad["integrity"]["mechanism"] == "none":
        # stated before the produced count is read, so an unbound count below
        # cannot leave this unreported
        res.fail("VLC-L2-3", "no integrity binding, so declarations are removable")

    non_event = set(ad.get("non_event_classes", []))
    markers = set(ad.get("marker_classes", []))
    # The delivered count is every BOUND record the producer wrote, excluding
    # the frame itself (root and end marker).  It is the verifier's own count,
    # and the identity's whole substance is that it must agree with a figure
    # the PRODUCER asserted independently.
    # SPEC VLC-L2-5: "|delivered event records| + sum(loss declarations) ==
    # |records produced|".  EVENT records.  A coverage declaration is not an
    # event, and a loss declaration is not an event either -- counting the DROP
    # record as delivered while also counting its lost_total on the other side
    # of the identity is a double count.  non_event was computed here and never
    # used, so the arithmetic silently ran over every bound record.
    # Reported by pipavlo82, 2026-09-21.
    delivered = _select(recs, lambda r: r.cls not in markers and r.cls not in non_event)

    if mode == "windowed_declaration":
        return check_l2_windowed(recs, ad, res, lo, delivered, ctx)

    # --- produced ---------------------------------------------------------
    # EXT-022. The produced count is the producer's independent figure, and the
    # identity is only as good as that figure's anchoring. Read from an end
    # marker the chain does not bind, it can be lowered after the fact to hide
    # exactly the records the identity exists to count. So a count read from
    # the end marker is established only when check_l1 verified the marker's
    # own binding. An independently supplied head (--expect-head) anchors the
    # chain, not the marker's other fields, and does not change this.
    # EXT-023. A count must be a JSON integer. int() used to accept "40" and
    # turn 3.7 into 3, and raised on "forty", crashing the checker.
    p = lo.get("produced", {})
    kind = p.get("kind")
    produced = None
    em = ad["integrity"].get("end_marker") or {}
    last = recs[-1]
    at_end = last.cls == em.get("class") if em else False
    unbound_end = ("the end marker is not bound by the chain, so a count read from it "
                   "can be rewritten to hide a drop; the produced count is not established")
    bad = []

    def count(v, where):
        if type(v) is int and v >= 0:
            return v
        bad.append(f"{where} is {v!r}, not a non-negative JSON integer")
        return None

    if kind == "field_of_end_marker":
        if at_end:
            if not ctx.end_bound:
                res.fail("VLC-L2-1", unbound_end)
                return None
            v = dig(last.obj, p["field"])
            produced = count(v, f"end marker {p['field']!r}") if v is not None else None
    elif kind == "max_ordinal":
        # EXT-014. The high-water mark is a quantity the PRODUCER declares, as
        # VLC-L2-5 says. It was computed as max - min + 1 over the ordinals that
        # happened to arrive, so losing records at either end of the sequence
        # moved both bounds with them and the identity still closed. Now the
        # end marker must carry the producer's final ordinal, and the adapter
        # must state where the sequence starts; neither is inferred.
        hwf, start = p.get("high_water_field"), p.get("start")
        if hwf is None or type(start) is not int:
            res.fail("VLC-L2-1", "max_ordinal needs produced.high_water_field (on the end "
                                 "marker) and an integer produced.start; the bounds of the "
                                 "sequence are not inferred from what arrived")
            return None
        if at_end:
            if not ctx.end_bound:
                res.fail("VLC-L2-1", unbound_end)
                return None
            hw = dig(last.obj, hwf)
            if hw is not None and type(hw) is not int:
                bad.append(f"end marker {hwf!r} is {hw!r}, not a JSON integer")
            produced = hw - start + 1 if type(hw) is int and hw >= start - 1 else None
    elif kind == "sum_of_end_marker_fields":
        if at_end:
            if not ctx.end_bound:
                res.fail("VLC-L2-1", unbound_end)
                return None
            vs = [dig(last.obj, f) for f in p["fields"]]
            if all(v is not None for v in vs):
                cs = [count(v, f"end marker {f!r}") for f, v in zip(p["fields"], vs)]
                if all(c is not None for c in cs):
                    produced = sum(cs)
    elif kind == "field_of_any":
        for r in reversed(recs):
            v = dig(r.obj, p["field"])
            if v is not None:
                if r.i == last.i and at_end and not ctx.end_bound:
                    res.fail("VLC-L2-1", unbound_end)
                    return None
                produced = count(v, f"record {r.i} {p['field']!r}")
                break
    else:
        raise AdapterError(f"unknown loss.produced.kind {kind!r}")

    if bad:
        # a malformed count is reported and the declarations are still read,
        # so each defect is named where it lies; the identity is not computable
        res.fail("VLC-L2-1", "; ".join(bad))
        produced = None
    if produced is None and not bad:
        res.fail("VLC-L2-1", "produced count not derivable from the delivered set")
        return None
    if produced is not None:
        res.ok("VLC-L2-1", f"produced = {produced}")

    # --- declared loss ----------------------------------------------------
    declared = 0
    n_decls = 0
    if mode in ("declaration", "ordinal"):
        # EXT-006. VLC-L2-2 requires every loss declaration to state the number
        # lost AND the interval in which it occurred. The count was read with
        # int(... or 0), so a missing count read as zero, a negative count was
        # summed, and the interval was never looked at.
        # Ordinal mode reads declarations the same way (one definition of a
        # well-formed declaration for both modes) and then requires every
        # ordinal hole to be covered by one.
        dc = lo.get("declaration_class")
        iv = lo.get("interval_fields")            # [from_field, to_field]
        by_pos = lo.get("interval") == "position" # the record's place in the chain is the interval
        ordf = lo.get("event_ordinal_field")      # lets ranges be checked against delivered events
        if mode == "ordinal":
            of = lo.get("ordinal_field", p.get("field"))
            ordf = ordf or of
        problems = []
        ranges = []
        for r in recs:
            if r.cls != dc:
                continue
            n_decls += 1
            v = dig(r.obj, lo.get("count_field", "lost"))
            if type(v) is not int or v < 0:
                problems.append(f"record {r.i}: lost count {v!r} is not a non-negative integer")
                continue
            declared += v
            if iv:
                a, b = dig(r.obj, iv[0]), dig(r.obj, iv[1])
                if type(a) is not int or type(b) is not int or a < 0 or b < a:
                    problems.append(f"record {r.i}: interval {a!r}..{b!r} is missing or malformed")
                elif b - a + 1 != v:
                    problems.append(f"record {r.i}: interval {a}..{b} covers {b - a + 1} "
                                    f"record(s) but declares {v} lost")
                else:
                    ranges.append((a, b, r.i))
            elif not by_pos:
                problems.append(f"record {r.i}: no interval stated")
        if ordf and ranges:
            present = {dig(r.obj, ordf) for r in delivered}
            for a, b, at in ranges:
                hit = sorted(x for x in present if type(x) is int and a <= x <= b)
                if hit:
                    problems.append(f"record {at}: declares {a}..{b} lost, but {hit} "
                                    f"were delivered")
        if mode == "ordinal":
            vals = sorted(x for x in (dig(r.obj, of) for r in recs) if type(x) is int)
            holes = [(a + 1, b - 1) for a, b in zip(vals, vals[1:]) if b > a + 1]
            uncovered = [h for h in holes
                         if not any(a <= h[0] and h[1] <= b for a, b, _ in ranges)]
            if uncovered:
                problems.append(f"{len(uncovered)} ordinal gap(s) with no producer loss declaration: "
                                f"{uncovered[:5]}; a gap the producer did not declare is silent loss")
        if dc is None:
            res.fail("VLC-L2-2", "adapter names no loss-declaration class")
        elif n_decls and not iv and not by_pos:
            res.fail("VLC-L2-2", "adapter says neither where a loss declaration states its "
                                 "interval nor that its chain position is the interval")
        elif problems:
            res.fail("VLC-L2-2", "; ".join(problems[:3]) +
                     (f" (+{len(problems) - 3} more)" if len(problems) > 3 else ""))
        else:
            res.ok("VLC-L2-2", f"{n_decls} declaration(s), {declared} record(s) declared lost")
    else:
        raise AdapterError(f"unknown loss.mode {mode!r}")

    # --- L2-3: is the declaration integrity-bound? ------------------------
    if ad["integrity"]["mechanism"] == "none":
        res.fail("VLC-L2-3", "no integrity binding, so declarations are removable")
    elif mode in ("declaration", "ordinal"):
        bound = all(r.hash for r in recs if r.cls == lo.get("declaration_class"))
        res.ok("VLC-L2-3") if bound or n_decls == 0 else \
            res.fail("VLC-L2-3", "a loss declaration carries no binding")

    # --- L2-4: declared overflow behaviour --------------------------------
    ob = lo.get("overflow_behaviour")
    if ob in ("block", "drop_oldest", "drop_newest", "drop_counted"):
        res.ok("VLC-L2-4", ob)
    elif ob == "silent":
        res.fail("VLC-L2-4", "producer cannot detect discard: L2 not claimable")
    else:
        res.fail("VLC-L2-4", "overflow behaviour not declared")

    # --- L2-5/6: the identity --------------------------------------------
    lhs = len(delivered) + declared
    if produced is None:
        res.fail("VLC-L2-5", "no well-formed produced count: the identity is not computable")
        res.fail("VLC-L2-6", "completeness not established")
    elif lhs == produced:
        res.ok("VLC-L2-5", f"{len(delivered)} delivered + {declared} declared lost == {produced} produced")
        res.ok("VLC-L2-6")
    else:
        res.fail("VLC-L2-5", f"identity does not close: {len(delivered)} + {declared} "
                             f"= {lhs} != {produced} produced "
                             f"({produced - lhs} record(s) unaccounted for)")
        res.fail("VLC-L2-6", "log is NOT COMPLETE")
    return {"produced": produced, "delivered": len(delivered), "declared_lost": declared}


# ===========================================================================
# LEVEL 3 -- coverage declaration
# ===========================================================================
def _roles(ad):
    """Record classes the adapter gives a role other than coverage declaration."""
    em = ad["integrity"].get("end_marker") or {}
    iv = ad.get("interval") or {}
    named = [em.get("class"), (ad.get("loss") or {}).get("declaration_class"),
             (ad.get("policy") or {}).get("change_class"),
             iv.get("declaration_class"), iv.get("tick_class")]
    out = {c: "a declared role" for c in ad.get("marker_classes", [])}
    for c, what in zip(named, ("the end marker", "the loss declaration", "the policy change record",
                               "the interval declaration", "the interval tick")):
        if c is not None:
            out[c] = what
    return out


def check_l3(recs, ad, res):
    cv = ad.get("coverage")
    if not cv or cv.get("mode") == "none":
        res.fail("VLC-L3-1a", "adapter declares no coverage declaration")
        res.fail("VLC-L3-6", "observation surface is not enumerable and is not declared as such")
        return None
    if cv.get("mode") == "non_enumerable":
        # EXT-025. This used to PASS VLC-L3-6, a structural requirement, on the
        # adapter's word alone. The declaration is honest and is relayed as
        # such; it demonstrates nothing from the log, and L3 is not claimable
        # either way.
        res.fail("VLC-L3-1a", "observation surface declared non-enumerable")
        res.fail("VLC-L3-6", "declared non-enumerable (the producer's statement, relayed): "
                             "honest, and L3 correctly not claimable; nothing enumerated in the log")
        return None
    if cv.get("mode") != "enumerated":
        raise AdapterError(f"unknown coverage.mode {cv.get('mode')!r}")

    dc = cv.get("declaration_class")
    decls = [r for r in recs if r.cls == dc]
    if not decls:
        res.fail("VLC-L3-1a", f"no {dc!r} record in the delivered set: silence about a "
                             f"source is indistinguishable from absence of the source")
        res.fail("VLC-L3-6", "no enumeration of the observation surface in the log")
        return None

    d0 = decls[0]
    att = as_list(dig(d0.obj, cv.get("attached_field")))
    una = as_list(dig(d0.obj, cv.get("unattached_field")))
    des = as_list(dig(d0.obj, cv.get("by_design_field")))
    basis = dig(d0.obj, cv.get("basis_field")) if cv.get("basis_field") else None

    # EXT-006. Only the first declaration was inspected, and an absent category
    # read as an empty one. A later declaration could drop its basis, and a
    # declaration that simply omitted "unattached" read as "nothing unattached".
    # Every declaration is checked, and each category field must be PRESENT
    # (it may be empty; it may not be missing).
    malformed = []
    # EXT-025. Which record is the coverage declaration is the adapter's
    # mapping, and a mapping could relabel a record that exists for another
    # purpose -- the epoch record, say -- and its fields as the three categories.
    # That raised a log with no coverage declaration to structural L3 with the
    # log unchanged. What the log can refute is checked: the declaration is a
    # record of its own (no class the adapter maps to another role, not the
    # record the chain root is derived from), its three categories are three
    # different fields, and no source is named in two categories. A relabelled
    # record whose class no other role claims is indistinguishable from a
    # genuine declaration in the bytes; that residual is disclosed in EXT-025
    # and the report carries adapter_sha256 so the mapping is pinned.
    roles = _roles(ad)
    if dc in roles:
        malformed.append(f"class {dc!r} is also {roles[dc]}: a coverage declaration is a "
                         f"record of its own, not another record relabelled")
    root = ad["integrity"].get("root", {})
    if root.get("kind") in ("field_of_first_record", "canonical_first_record") and decls[0].i == 0:
        malformed.append("the chain root is derived from the coverage declaration's record: "
                         "a coverage declaration is a record of its own")
    cats = [cv.get(k) for k in ("attached_field", "unattached_field", "by_design_field")]
    if None in cats or len(set(cats)) != 3:
        malformed.append(f"the three coverage categories must be three different fields, got {cats!r}")
    for d in decls:
        for key in ("attached_field", "unattached_field", "by_design_field"):
            fld = cv.get(key)
            if fld and dig(d.obj, fld) is None:
                malformed.append(f"record {d.i} omits {fld!r}")
        if not as_list(dig(d.obj, cv.get("attached_field"))):
            malformed.append(f"record {d.i} names no attached sources")
        seen = {}
        for c in cats:
            for s in as_list(dig(d.obj, c)) if c else []:
                if s in seen and seen[s] != c:
                    malformed.append(f"record {d.i} names {s!r} under both {seen[s]!r} and {c!r}")
                seen.setdefault(s, c)
    no_basis = [d.i for d in decls
                if cv.get("basis_field") and not dig(d.obj, cv.get("basis_field"))]
    if cv.get("basis_field") is None:
        basis = None

    if malformed:
        res.fail("VLC-L3-1a", "; ".join(malformed[:3]) +
                 (f" (+{len(malformed) - 3} more)" if len(malformed) > 3 else ""))
        res.fail("VLC-L3-6", "no well-formed enumeration of the observation surface in the log")
    else:
        # L3-1a: the declaration is present and well-formed — recomputed.
        # L3-1b: it describes the surface actually observed — relayed. A
        # verifier reading the log cannot check the second, and saying it can
        # is the defect EXT-001 reported.
        res.ok("VLC-L3-1b", "declared surface accepted as stated by the "
                            "producer; not recomputable from the log")
        res.ok("VLC-L3-1a", f"{len(att)} attached, {len(una)} unattached-here, "
                           f"{len(des)} excluded by design")
        # EXT-025: recomputed from the log, not from the adapter's mode
        res.ok("VLC-L3-6", "surface enumerated in the log, in a well-formed declaration")
    if basis and not no_basis:
        res.ok("VLC-L3-1d", f"exhaustiveness criterion: {basis}")
    elif basis and no_basis:
        res.fail("VLC-L3-1d", f"coverage declaration(s) at record(s) {no_basis} give no "
                              f"criterion for why the enumeration is exhaustive")
    else:
        res.fail("VLC-L3-1d", "no criterion given for why the enumeration is exhaustive")

    if ad["integrity"]["mechanism"] == "none" or not d0.hash:
        res.fail("VLC-L3-2", "coverage declaration is not integrity-bound: it is an assertion")
    else:
        res.ok("VLC-L3-2")

    # epoch anchoring: first coverage record must precede any event record
    non_event = set(ad.get("non_event_classes", []))
    first_event = next((r.i for r in recs if r.cls not in non_event), None)
    if first_event is not None and d0.i > first_event:
        res.fail("VLC-L3-3", f"first event at record {first_event} precedes the coverage "
                             f"declaration at {d0.i}: that interval is undeclared")
    else:
        res.ok("VLC-L3-3", f"declared at record {d0.i}, before any event")

    # L3-4 is a property of the PRODUCER, not of the log. The log can only say
    # whether such a test exists and was run.
    t = cv.get("bidirectional_test")
    if t and t.get("exists") and t.get("negative_control"):
        res.ok("VLC-L3-4", t.get("ref", "declared, with negative control"))
    elif t and t.get("exists"):
        res.fail("VLC-L3-4", "coverage test exists but has no negative control: a producer "
                             "that declares a source it does not observe is undetected")
    else:
        res.fail("VLC-L3-4", "no bidirectional coverage test declared")

    # EXT-025. Attested: this reads only the adapter's list of non-event
    # classes. The structural consequence -- an identity inflated by counting
    # declarations -- is already decided from the log at VLC-L2-5.
    if dc in non_event:
        res.ok("VLC-L3-5", "the adapter excludes coverage declarations from the event count")
    else:
        res.fail("VLC-L3-5", "coverage declarations are counted as events: identity inflated")

    return {"attached": att, "unattached": una, "by_design": des}


# ===========================================================================
# LEVEL 4 -- policy binding
# ===========================================================================
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def check_l4(recs, ad, res):
    po = ad.get("policy")
    if not po or po.get("mode") == "none":
        res.fail("VLC-L4-1", "adapter declares no policy binding")
        return None
    if po.get("mode") == "observation_only":
        # EXT-025: this was a structural PASS on the adapter's word. The log
        # records no verdicts, so there is nothing to bind and L4 is not
        # claimable; L3 is the terminal level, which the producer declares.
        res.fail("VLC-L4-1", "log records no verdicts (the producer's statement, relayed); "
                             "L3 is the terminal level and L4 is not claimable")
        return {"terminal": 3}

    mode = po.get("mode")
    df = po.get("digest_field")
    integ = ad["integrity"]
    ne = set(ad.get("non_event_classes", []))
    events = _select(recs, lambda r: r.cls not in ne)
    if not df:
        raise AdapterError("policy.digest_field is required for policy.mode " + repr(mode))
    # EXT-025. The chain's own output is not a policy digest. Pointing
    # digest_field at the hash field satisfied "every event carries a digest"
    # on any chained log.
    if df in (integ.get("hash_field"), integ.get("prev_field")):
        res.fail("VLC-L4-1", f"digest_field {df!r} is the integrity binding's own field, "
                             f"not a digest of a policy")
        initial = None
    elif mode == "chain_root":
        # EXT-025. This compared two adapter settings and never read the log.
        # Now: the root record carries a well-formed digest, and the root the
        # chain was verified from is derived from that digest.
        r = integ.get("root", {})
        v = dig(recs[0].obj, df)
        initial = v if isinstance(v, str) else None
        if not ((r.get("kind") == "field_of_first_record" and r.get("field") == df)
                or (r.get("kind") == "canonical_first_record" and df in (recs[0].obj or {}))):
            # canonical_first_record (1.4.18-draft): the digest is a member of the record the root is the hash of
            res.fail("VLC-L4-1", "policy digest does not root the binding")
        elif not (isinstance(v, str) and HEX64.match(v)):
            res.fail("VLC-L4-1", f"the root record's {df!r} is {v!r}, not a digest "
                                 f"(64 lowercase hex characters)")
        else:
            try:
                derived = chain_root(recs, ad)
            except LogError:
                derived = None
            if derived is None or recs[0].hash != derived.hex():
                res.fail("VLC-L4-1", "the root record does not commit to the root derived "
                                     "from its policy digest")
            else:
                res.ok("VLC-L4-1", "the root record's policy digest roots the binding: "
                                   "re-rooting is detectable")
    elif mode == "per_record":
        # EXT-006. Counted digests across ALL records and compared the total
        # to the number of events, so a non-event carrying a digest could stand
        # in for an event missing one. Each event is now checked on its own.
        # EXT-025: and a digest is a digest -- a constant string such as a
        # model name on every event satisfied "carries the digest"
        missing = [r.i for r in events
                   if not (isinstance(dig(r.obj, df), str) and HEX64.match(dig(r.obj, df)))]
        v0 = dig(events[0].obj, df) if events else None
        initial = v0 if isinstance(v0, str) else None
        if not missing:
            res.ok("VLC-L4-1", "every event record carries the policy digest")
        else:
            res.fail("VLC-L4-1", f"{len(missing)} event record(s) carry no policy digest "
                                 f"(64 lowercase hex characters), first at record {missing[0]}")
    else:
        raise AdapterError(f"unknown policy.mode {mode!r}")

    cc = po.get("change_class")
    changes = [r for r in recs if cc and r.cls == cc]
    # EXT-006. VLC-L4-2 requires each change record to carry the digests
    # before and after. Only the record's existence was checked.
    bf, af = po.get("change_before_field", "before"), po.get("change_after_field", "after")
    incomplete = [r.i for r in changes
                  if not isinstance(dig(r.obj, bf), str) or not dig(r.obj, bf)
                  or not isinstance(dig(r.obj, af), str) or not dig(r.obj, af)]
    # EXT-025. The digests must also form one history, recomputed from the log:
    # each change starts from the digest in force, and under per_record every
    # event carries the digest in force at its position. A field that differs
    # from record to record -- a hash, a timestamp -- is not a policy digest.
    broken = []
    if not incomplete and initial is not None:
        cur = initial
        for r in recs:
            if r.cls == cc:
                if dig(r.obj, bf) != cur:
                    broken.append(f"change at record {r.i} starts from {str(dig(r.obj, bf))[:12]!r}, "
                                  f"not the digest in force {cur[:12]!r}")
                cur = dig(r.obj, af)
            elif mode == "per_record" and r.cls not in ne:
                v = dig(r.obj, df)
                if isinstance(v, str) and v != cur:
                    broken.append(f"event at record {r.i} carries {v[:12]!r}, not the digest in "
                                  f"force {cur[:12]!r}, with no policy change record between")
    if cc is None:
        res.fail("VLC-L4-2", "adapter names no policy-change record class")
    elif incomplete:
        res.fail("VLC-L4-2", f"policy change record(s) {incomplete} do not carry both the "
                             f"{bf!r} and {af!r} digests")
    elif broken:
        res.fail("VLC-L4-2", "; ".join(broken[:2]) + (f" (+{len(broken) - 2} more)" if len(broken) > 2 else ""))
        if mode == "per_record":
            res.fail("VLC-L4-1", "the per-record digests do not form one policy history (see VLC-L4-2)")
    else:
        res.ok("VLC-L4-2", f"{len(changes)} in-log policy change(s), digests consistent")

    rp = po.get("replay", {})
    # EXT-006. Determinism was accepted whenever a reference existed, even with
    # no "deterministic" flag at all. VLC-L4-4 requires it to be declared.
    if rp.get("deterministic") is not True:
        res.fail("VLC-L4-4", "decision function not declared deterministic; L4 not claimable"
                 if rp.get("deterministic") is False else
                 "determinism not declared; absence is not a declaration")
        if rp.get("reference"):
            res.ok("VLC-L4-3", rp["reference"])
        else:
            res.fail("VLC-L4-3", "no independently re-evaluable policy artefact referenced")
    elif rp.get("reference"):
        res.ok("VLC-L4-3", rp["reference"])
        res.ok("VLC-L4-4", "deterministic and replayable")
    else:
        res.fail("VLC-L4-3", "no independently re-evaluable policy artefact referenced")
    return {"changes": len(changes)}


# ===========================================================================
# LEVEL 5 -- independently witnessed
# ===========================================================================
def check_l5(recs, ad, res, own_level_reqs):
    """L5 is a property of WHO WROTE the log, so it is evaluated from the
    adapter's declared trust boundary plus the log's own standing. A checker
    cannot infer independence from bytes -- but it CAN refuse to let a
    provider leave the question unanswered, which is the whole point of
    VLC-L5-2."""
    ind = ad.get("independence")
    if not ind:
        res.fail("VLC-L5-1", "adapter declares no trust boundary between producer "
                             "and audited process")
        res.fail("VLC-L5-2", "boundary not stated")
        return None

    mode = ind.get("mode")
    # "in_process" and "in_band" are honest self-declarations of a self-report.
    if mode in ("in_process", "self_reported", "in_band"):
        res.fail("VLC-L5-1", f"producer declared {mode!r}: the audited process writes "
                             f"its own record, so the record is a claim")
    elif mode in ("kernel", "hypervisor", "external_host", "network_tap",
                  "hardware", "external_proxy"):
        if ind.get("audited_process_can_write_records", True):
            res.fail("VLC-L5-1", "producer is out-of-process but the audited process "
                                 "can still write its records")
        else:
            res.ok("VLC-L5-1", f"{mode}; audited process cannot write, detach or "
                               f"suppress the record")
    else:
        res.fail("VLC-L5-1", f"adapter: unrecognised independence.mode {mode!r}")

    if ind.get("boundary_statement"):
        res.ok("VLC-L5-2", ind["boundary_statement"][:120])
    else:
        res.fail("VLC-L5-2", "no statement of what a fully-compromised audited process "
                             "could still do to the record")

    rc = ind.get("reconciliation")
    if not rc:
        res.fail("VLC-L5-3", "no reconciliation against a self-reported record declared")
        res.fail("VLC-L5-5", "no reconciliation scope to declare")
    else:
        if rc.get("bidirectional"):
            res.ok("VLC-L5-3", rc.get("ref", "both directions reported"))
        else:
            res.fail("VLC-L5-3", "reconciliation reports one direction only: half a "
                                 "substitution is not a detection")
        if rc.get("scope_declared"):
            res.ok("VLC-L5-5", "scope and every exclusion recorded with the result")
        else:
            res.fail("VLC-L5-5", "reconciliation scope not recorded with the result")

    # VLC-L5-4: the witness is scored by the same rules as everyone else.
    # Scored on STRUCTURAL requirements only. VLC-L5-4 is classed structural,
    # so its result must not depend on anything the adapter merely asserts.
    # Counting every requirement let an attested one (VLC-L3-1d, which reads
    # the adapter's basis_field) decide a structural result: pointing
    # basis_field at any non-empty field flipped this check from FAIL to ok
    # with the log unchanged.  Reported by pipavlo82, 2026-09-21 (EXT-004).
    own = 0
    for n in (1, 2, 3, 4):
        structural_reqs = [x for x in own_level_reqs[n]
                           if EVIDENCE_CLASS.get(x) == "structural"]
        if all(res.r.get(x, (FAIL, ""))[0] == PASS for x in structural_reqs):
            own = n
        else:
            break
    if own >= 3:
        res.ok("VLC-L5-4", f"the witnessing log itself demonstrates L{own}")
    else:
        res.fail("VLC-L5-4", f"the witnessing log itself is only L{own}: a witness with "
                             f"an undeclared coverage gap agrees with a lie honestly")

    # VLC-L5-6 (1.4-draft, closes EXT-004's open question): the ATTESTED half of
    # a witness's standing. EXT-004 made VLC-L5-4 structural-only, correctly --
    # a structural verdict must not move with adapter text. That left nothing
    # speaking for the witness's exhaustiveness basis (VLC-L3-1d, attested).
    # A witness with structural L3 and no stated basis for its coverage being
    # exhaustive passed VLC-L5-4 and qualified in witness/reconcile.py, so it
    # could corroborate an ABSENCE -- vouch that nothing happened outside what
    # it saw -- on a coverage claim nobody had grounded. It may corroborate
    # what it observed; it may not stand for an absence.
    if res.r.get("VLC-L3-1d", (FAIL, ""))[0] == PASS:
        res.ok("VLC-L5-6", "the witness states the basis on which its coverage is "
                           "exhaustive (attested: the basis is relayed, not recomputed)")
    else:
        res.fail("VLC-L5-6", "the witness gives no basis for its coverage being "
                             "exhaustive: it can corroborate what it observed, not "
                             "that it observed everything")
    return {"mode": mode, "witness_own_level": own}


# ===========================================================================
# result accumulator
# ===========================================================================
# ===========================================================================
# Structural vs attested — the distinction this checker used to blur.
#
# A STRUCTURAL requirement is decided by recomputing something from the
# delivered evidence: the chain, the completeness identity, the presence and
# binding of a coverage declaration. The checker establishes it.
#
# An ATTESTED requirement is decided by a statement the producer makes through
# the adapter: that the mechanism is documented, that a bidirectional coverage
# test exists, that the producer sits outside the audited process's control.
# The checker RELAYS it. It cannot establish it from bytes, and saying it can
# was the single weakest claim this project made.
#
# Two consequences worth stating plainly:
#   * every report now carries BOTH levels, and the structural one is the one
#     an adversary cannot inflate by writing a generous adapter;
#   * L5 is attested by construction, so the structural ceiling is L4. That is
#     not a gap in the checker. Independence is a fact about who holds the pen,
#     and no amount of reading the bytes will settle it.
# ===========================================================================
EVIDENCE_CLASS = {
    "VLC-L1-1": "structural", "VLC-L1-2": "attested",
    "VLC-L1-3": "structural", "VLC-L1-4": "attested",
    "VLC-L2-1": "structural", "VLC-L2-2": "structural",
    "VLC-L2-3": "structural", "VLC-L2-4": "attested",
    "VLC-L2-5": "structural", "VLC-L2-6": "structural",
    # Corrigendum 1, EXT-001 (Shahab K., 2026-09-13): presence of a coverage
    # declaration was raising the structural level, which VLC-V-3 forbids.
    # L3-1a is well-formedness, which a verifier recomputes. L3-1b is
    # correspondence to reality, which it cannot. There is no path to
    # structural for L3-1b or L3-1d.
    # Annex J. L3i-2 and L3i-4 are attested in every case: a verifier
    # recomputes a declared range and a witness's binding to a position, never
    # an attestor's honesty or its independence from the producer.
    "VLC-L3i-1": "structural", "VLC-L3i-2": "attested",
    "VLC-L3i-3": "structural", "VLC-L3i-4": "attested",
    "VLC-L3-1a": "structural", "VLC-L3-1b": "attested",
    "VLC-L3-1d": "attested",
    "VLC-L3-2": "structural", "VLC-L3-3": "structural",
    # EXT-025: VLC-L3-5 reads only the adapter's non-event list; attested.
    "VLC-L3-4": "attested",   "VLC-L3-5": "attested",
    "VLC-L3-6": "structural",
    "VLC-L4-1": "structural", "VLC-L4-2": "structural",
    "VLC-L4-3": "attested",   "VLC-L4-4": "attested",
    "VLC-L5-1": "attested",   "VLC-L5-2": "attested",
    "VLC-L5-3": "attested",   "VLC-L5-4": "structural",
    "VLC-L5-5": "attested",   "VLC-L5-6": "attested",
}

LEVEL_REQS = {
    1: ["VLC-L1-1", "VLC-L1-2", "VLC-L1-3", "VLC-L1-4"],
    2: ["VLC-L2-1", "VLC-L2-2", "VLC-L2-3", "VLC-L2-4", "VLC-L2-5", "VLC-L2-6"],
    3: ["VLC-L3-1a", "VLC-L3-1b", "VLC-L3-1d", "VLC-L3-2", "VLC-L3-3",
        "VLC-L3-4", "VLC-L3-5", "VLC-L3-6"],
    4: ["VLC-L4-1", "VLC-L4-2", "VLC-L4-3", "VLC-L4-4"],
    5: ["VLC-L5-1", "VLC-L5-2", "VLC-L5-3", "VLC-L5-4", "VLC-L5-5", "VLC-L5-6"],
}


# Which levels can be reached from the bytes at all. L5 cannot: independence is
# a fact about WHO HOLDS THE PEN, and no amount of reading a log settles it. A
# structural report that claimed L5 would be making exactly the error this
# taxonomy exists to stop.
STRUCTURALLY_ATTAINABLE = {1: True, 2: True, 3: True, 4: True, 5: False}

# VLC-E-1 names the first five; VLC-E-5 adds the negative control, which the
# checker did not require until EXT-007.
EV_REQUIRED = ("test", "runner", "runner_digest", "output_digest", "result",
               "negative_control")
# VLC-E-6: a digest is written sha256: followed by 64 lowercase hex characters.
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def evidence_for(ad, rid):
    """An attested requirement may carry a reproducible evidence artefact.

    A bare `"negative_control": true` in an adapter is a promise. An entry
    naming the runner, its digest, the digest of its output and the result is
    something a reader can go and re-run. The checker cannot re-run it from
    here -- it has only the log -- but it CAN tell the difference between a
    claim and a citation, and report which one it was given.
    """
    evidence = ad.get("evidence") or {}
    if rid not in evidence:
        return None, ""                    # genuinely no entry
    ev = evidence[rid]
    # EXT-007. A present but malformed entry used to be treated as absent,
    # which let the requirement fall back to the bare assertion. VLC-E-2 says
    # an entry that is not a complete citation is weaker than no entry at all.
    if not isinstance(ev, dict):
        return False, f"evidence entry is malformed ({type(ev).__name__}, not an object)"
    missing = [k for k in EV_REQUIRED if not ev.get(k)]
    if missing:
        return False, f"evidence entry incomplete (missing {', '.join(missing)})"
    bad = [k for k, v in ev.items() if k.endswith("_digest")
           and not (isinstance(v, str) and DIGEST_RE.match(v))]
    if bad:
        return False, f"evidence entry has a malformed digest ({', '.join(bad)})"
    if str(ev.get("result")).upper() != "PASS":
        return False, f"evidence entry records result={ev.get('result')!r}"
    return True, f"{ev['test']} via {ev['runner']} (digests recorded)"


class Results:
    def __init__(self):
        self.r = {}
        self.ev = {}

    def ok(self, rid, note=""):
        self.r.setdefault(rid, (PASS, note))

    def fail(self, rid, note=""):
        self.r[rid] = (FAIL, note)          # failure always wins

    def unestablished(self, rid, note=""):
        """A requirement that was not tested, reported as neither pass nor fail.

        Added 2026-11-21. `_na` in check_l3i.py looks for this channel and, not
        finding it, fell back to `ok(rid, "unestablished: ...")` -- so every
        requirement the checker could not establish was scored as a PASS, and
        the run's PASS count included rows nothing had examined. The fallback
        was written to avoid scoring an honest absence as a defect, which is
        right, but with no third channel to fall back TO it produced the
        opposite error: an absence scored as conformance.

        Never upgrades a FAIL, and never overwrites a real PASS."""
        if rid in self.r and self.r[rid][0] in (FAIL, PASS):
            return
        self.r[rid] = (NA, note)

    def attach_evidence(self, ad):
        """Record, per attested requirement, whether a reproducible artefact
        was supplied. Never upgrades a FAIL; evidence for a claim the log
        contradicts is not evidence."""
        for rid, cls in EVIDENCE_CLASS.items():
            if cls != "attested":
                continue
            ok, note = evidence_for(ad, rid)
            if ok is None:
                continue
            self.ev[rid] = (ok, note)
            if ok is False and self.r.get(rid, (FAIL, ""))[0] == PASS:
                self.fail(rid, note)

    def _level_over(self, classes, ceiling=None):
        lv = 0
        for n in (1, 2, 3, 4, 5):
            if ceiling is not None and not ceiling.get(n, True):
                break
            reqs = [x for x in LEVEL_REQS[n] if EVIDENCE_CLASS.get(x) in classes]
            if reqs and all(self.r.get(x, (FAIL, "not evaluated"))[0] == PASS
                            for x in reqs):
                lv = n
            else:
                break
        return lv

    def structural_level(self):
        """What the delivered evidence demonstrates on its own. An adversary
        cannot raise this by writing a more generous adapter."""
        return self._level_over(("structural",), STRUCTURALLY_ATTAINABLE)

    def attested_level(self):
        """Structural, plus what the producer asserts through the adapter."""
        return self._level_over(("structural", "attested"))

    def level(self):                      # backwards compatible
        return self.attested_level()

    def evidence_tally(self):
        attested = [r for r, c in EVIDENCE_CLASS.items() if c == "attested"]
        cited = sum(1 for r in attested if self.ev.get(r, (False,))[0] is True)
        return cited, len(attested)


# ===========================================================================
# mutations -- Annex A negative controls, applied to the log in memory
# ===========================================================================
def mutate(lines, how, ad):
    ls = list(lines)
    if not ls:
        raise UsageError("cannot apply a mutation to an empty log")
    if how == "flip-byte":
        i = len(ls) // 2
        s = ls[i]
        j = min(max(1, len(s) // 2), len(s) - 1)
        ls[i] = s[:j] + ("0" if s[j] != "0" else "1") + s[j + 1:]
    elif how == "drop-interior":
        del ls[len(ls) // 2]
    elif how == "truncate-tail":
        ls = ls[:-1]
    elif how in ("drop-loss-decl", "drop-coverage"):
        cf = ad.get("record_class_field", "class")
        key = "loss" if how == "drop-loss-decl" else "coverage"
        cls = (ad.get(key) or {}).get("declaration_class")
        if cls is None:
            raise UsageError(f"adapter names no {key} declaration class to remove")
        keep = []
        for l in ls:
            try:
                o = json.loads(l)
            except Exception:
                keep.append(l); continue
            if str(dig(o, cf)) != str(cls):
                keep.append(l)
        ls = keep
    elif how == "rebase-policy":
        ls[0] = re.sub(r'("policy_digest"\s*:\s*")([0-9a-f]{4})',
                       lambda m: m.group(1) + ("dead" if m.group(2) != "dead" else "beef"), ls[0])
        if ls[0] == lines[0]:
            raise UsageError("no policy digest in the root record to re-base")
    else:
        raise UsageError(f"unknown mutation {how!r}")
    return ls


# ===========================================================================
# adapter validation -- a malformed adapter is an error, not a verdict
# ===========================================================================
MECHANISMS = ("none", "sha256-chain-prefix", "sha256-chain-canonical", "sha256-prev-raw",
              "sha256-prev-field", "sha256-canonical-fields", "merkle-tlog", "sha256-hex-join",
              "sha256-chain-jcs-nested", "sha256-prev-join-raw", "sha256-cbor-fields",
              "sha256-prev-jcs")
ROOT_KINDS = ("zero", "constant", "field_of_first_record", "canonical_first_record")
LOSS_MODES = ("none", "declaration", "ordinal", "windowed_declaration")
PRODUCED_KINDS = ("field_of_end_marker", "max_ordinal", "sum_of_end_marker_fields", "field_of_any")
COVERAGE_MODES = ("none", "non_enumerable", "enumerated")
POLICY_MODES = ("none", "observation_only", "chain_root", "per_record")


def load_adapter(path):
    """Read and validate an adapter. Returns (adapter dict, sha256 of its bytes).
    Raises AdapterError for anything the checker could not act on (EXT-023):
    it used to crash with a traceback, or exit 1 -- the status that means an
    expectation was not met."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        raise AdapterError(f"adapter not readable: {path}: {e.strerror or e}")
    try:
        ad = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise AdapterError(f"adapter is not valid JSON: {path}: {e}")
    validate_adapter(ad)
    return ad, hashlib.sha256(raw).hexdigest()


def validate_adapter(ad):
    def need(cond, msg):
        if not cond:
            raise AdapterError(msg)

    def obj(v):
        return v is None or isinstance(v, dict)

    need(isinstance(ad, dict), "adapter is not a JSON object")
    need(isinstance(ad.get("name"), str), "adapter missing required key 'name' (a string)")
    integ = ad.get("integrity")
    need(isinstance(integ, dict), "adapter missing required key 'integrity' (an object)")
    need(integ.get("mechanism") in MECHANISMS,
         f"unknown integrity.mechanism {integ.get('mechanism')!r}; one of {MECHANISMS}")
    for k in ("record_class_field",):
        need(ad.get(k) is None or isinstance(ad.get(k), str), f"{k} must be a string")
    for k in ("marker_classes", "non_event_classes"):
        v = ad.get(k, [])
        need(isinstance(v, list) and all(isinstance(x, str) for x in v), f"{k} must be a list of strings")
    for k in ("loss", "coverage", "policy", "independence", "interval", "evidence"):
        need(obj(ad.get(k)), f"{k} must be an object")
    if integ["mechanism"] == "merkle-tlog":
        # 1.4.3-draft, EXT-026: no per-record hash field and no chain root; the
        # binding is the tree, and the checkpoint is its end marker.
        need(isinstance(integ.get("leaf_field"), str), "integrity.leaf_field (a string) is required for merkle-tlog")
        need(isinstance(integ.get("entry_class"), str), "integrity.entry_class (a string) is required for merkle-tlog")
        need(isinstance(ad.get("record_class_field"), str), "record_class_field is required for merkle-tlog")
        need(integ.get("leaf_encoding", "utf-8") in ("utf-8", "base64"),
             "integrity.leaf_encoding must be 'utf-8' or 'base64'")
        need(integ.get("index_field") is None or isinstance(integ.get("index_field"), str),
             "integrity.index_field must be a string")
        em = integ.get("end_marker")
        need(isinstance(em, dict), "integrity.end_marker (the checkpoint) is required for merkle-tlog")
        for k in ("class", "head_field", "size_field"):
            need(isinstance(em.get(k), str), f"integrity.end_marker.{k} (a string) is required for merkle-tlog")
        need(em.get("class") != integ.get("entry_class"), "the checkpoint class cannot be the entry class")
        need(em.get("head_encoding", "base64") in ("base64", "hex"),
             "integrity.end_marker.head_encoding must be 'base64' or 'hex'")
        need(em.get("note_field") is None or isinstance(em.get("note_field"), str),
             "integrity.end_marker.note_field must be a string")
        need("self_bound" not in em, "integrity.end_marker.self_bound does not apply to merkle-tlog: "
                                     "the checkpoint's size and root are recomputed from the entries")
        if integ.get("verifier_key") is not None:
            need(em.get("note_field") is not None,
                 "integrity.verifier_key needs integrity.end_marker.note_field (the signed note to verify)")
            try:
                parse_note_vkey(integ["verifier_key"])
            except ValueError as e:
                raise AdapterError(f"integrity.verifier_key: {e}")
    elif integ["mechanism"] != "none":
        # EXT-035, 1.4.10-draft: integrity.ordinal, opt-in.
        o = integ.get("ordinal")
        if o is not None:
            need(isinstance(o, dict) and isinstance(o.get("field"), str),
                 "integrity.ordinal must be an object with a string 'field'")
            need(isinstance(o.get("start", 1), int) and not isinstance(o.get("start", 1), bool),
                 "integrity.ordinal.start must be a JSON integer")
            need(o.get("end_marker_field") is None or isinstance(o.get("end_marker_field"), str),
                 "integrity.ordinal.end_marker_field must be a string")
            need(set(o) <= {"field", "start", "end_marker_field", "note", "where"},
                 f"integrity.ordinal has unknown key(s) {sorted(set(o) - {'field', 'start', 'end_marker_field', 'note', 'where'})}")
            # EXT-039, 1.4.19-draft: integrity.ordinal.where, opt-in. Scopes the
            # walk to records of one class in a mixed-class chain; the ordinal
            # field itself is still bound by the chain exactly as above, because
            # the walk reads it from the same hashed record text.
            w = o.get("where")
            if w is not None:
                need(isinstance(w, dict) and isinstance(w.get("field"), str)
                     and isinstance(w.get("equals"), (str, int))
                     and not isinstance(w.get("equals"), bool)
                     and set(w) <= {"field", "equals"},
                     "integrity.ordinal.where must be {'field': <string>, 'equals': <string or integer>} "
                     "and nothing else")
            # An ordinal the hash does not cover can be rewritten without breaking
            # a link, so walking it would report a sequence nothing binds.
            if integ["mechanism"] in ("sha256-canonical-fields", "sha256-cbor-fields"):
                need(o["field"] in (integ.get("hash_fields") or []),
                     "integrity.ordinal.field must be one of integrity.hash_fields: an ordinal the "
                     "hash does not cover is not bound by the chain")
            need(integ["mechanism"] != "sha256-hex-join",
                 "integrity.ordinal is not available under sha256-hex-join: the hash covers the "
                 "content digest only, so no ordinal is bound by the chain")
        need(isinstance(integ.get("hash_field"), str), "integrity.hash_field (a string) is required")
        root = integ.get("root", {})
        need(isinstance(root, dict) and root.get("kind", "zero") in ROOT_KINDS,
             f"integrity.root.kind must be one of {ROOT_KINDS}")
        if root.get("kind") == "constant":
            v = root.get("value")
            need(isinstance(v, str) and HEX64.match(v.lower()), "integrity.root.value must be 64 hex characters")
        if root.get("kind") == "field_of_first_record":
            need(isinstance(root.get("field"), str), "integrity.root.field (a string) is required")
        if root.get("kind") == "canonical_first_record":
            need(integ["mechanism"] == "sha256-chain-canonical",
                 "integrity.root.kind canonical_first_record is defined for sha256-chain-canonical")
        if integ["mechanism"] in ("sha256-prev-field", "sha256-canonical-fields", "sha256-chain-jcs-nested",
                                  "sha256-cbor-fields"):
            need(isinstance(integ.get("prev_field"), str), "integrity.prev_field (a string) is required")
        sc = (integ.get("end_marker") or {}).get("signed_checkpoint")
        if sc is not None:
            need(integ["mechanism"] == "sha256-cbor-fields",
                 "end_marker.signed_checkpoint is defined for sha256-cbor-fields")
            need(isinstance(sc, dict) and isinstance(sc.get("hash_fields"), list) and sc["hash_fields"]
                 and all(isinstance(f, str) and f for f in sc["hash_fields"]),
                 "end_marker.signed_checkpoint.hash_fields must be a non-empty list of field names")
            need(isinstance(sc.get("cbor_types"), dict) and set(sc["cbor_types"]) == set(sc["hash_fields"])
                 and all(t in CBOR_TYPES for t in sc["cbor_types"].values()),
                 f"end_marker.signed_checkpoint.cbor_types must give one of {CBOR_TYPES} for each hash field")
            need(isinstance(sc.get("signature_field"), str), "end_marker.signed_checkpoint.signature_field is required")
            need(isinstance(sc.get("public_key"), str) and re.fullmatch(r"[0-9a-f]{64}", sc["public_key"]),
                 "end_marker.signed_checkpoint.public_key must be 64 lower-case hex characters (Ed25519)")
            need(isinstance(sc.get("constants", {}), dict) and set(sc.get("constants", {})) <= set(sc["hash_fields"]),
                 "end_marker.signed_checkpoint.constants must name fields in hash_fields")
            need(isinstance(sc.get("from_last_record", []), list)
                 and set(sc.get("from_last_record", [])) <= set(sc["hash_fields"]),
                 "end_marker.signed_checkpoint.from_last_record must name fields in hash_fields")
            rf = sc.get("range_fields")
            need(rf is None or (isinstance(rf, list) and len(rf) == 2 and all(isinstance(x, str) for x in rf)
                                and isinstance((integ.get("ordinal") or {}).get("field"), str)),
                 "end_marker.signed_checkpoint.range_fields must be [first, last] and needs integrity.ordinal")
            need(sc.get("merkle_root_field") is None or (isinstance(sc["merkle_root_field"], str) and rf),
                 "end_marker.signed_checkpoint.merkle_root_field needs range_fields")
            need(integ["end_marker"].get("self_bound", True) is False,
                 "a signed checkpoint is not a chain link: declare end_marker.self_bound false")
            need(set(sc) <= {"hash_fields", "cbor_types", "signature_field", "public_key", "constants",
                             "from_last_record", "range_fields", "merkle_root_field", "note"},
                 "end_marker.signed_checkpoint has an unknown key")
        if integ["mechanism"] == "sha256-cbor-fields":
            hfs, ct = integ.get("hash_fields"), integ.get("cbor_types")
            need(isinstance(hfs, list) and hfs and all(isinstance(f, str) and f for f in hfs),
                 "integrity.hash_fields must be a non-empty list of field names (the CBOR array's order)")
            need(isinstance(ct, dict) and isinstance(hfs, list) and set(ct) == set(hfs)
                 and all(t in CBOR_TYPES for t in ct.values()),
                 f"integrity.cbor_types must give exactly one of {CBOR_TYPES} for each of integrity.hash_fields")
        if integ["mechanism"] == "sha256-prev-jcs":
            need(isinstance(integ.get("prev_field"), str), "integrity.prev_field (a string) is required")
            ex = integ.get("exclude_fields", [])
            need(isinstance(ex, list) and all(isinstance(x, str) and x for x in ex),
                 "integrity.exclude_fields must be a list of field names")
            need((integ.get("root") or {}).get("kind", "zero") == "zero",
                 "under sha256-prev-jcs the first record's link is null: declare no root, or root.kind zero")
            need(integ.get("ordinal") is None, "integrity.ordinal is not yet defined under sha256-prev-jcs")
            w = (integ.get("end_marker") or {}).get("where")
            need(w is None or (isinstance(w, dict) and isinstance(w.get("field"), str) and "equals" in w
                               and set(w) <= {"field", "equals"}),
                 "integrity.end_marker.where must be {\"field\": <dotted path>, \"equals\": <value>}")
            t = integ.get("tombstone")
            need(t is None or (isinstance(t, dict) and isinstance(t.get("hash_field"), str)
                               and isinstance(t.get("where"), dict) and isinstance(t["where"].get("field"), str)
                               and "equals" in t["where"] and set(t) <= {"where", "hash_field", "note"}),
                 "integrity.tombstone must be {\"where\": {\"field\", \"equals\"}, \"hash_field\": <name>}")
            need((integ.get("end_marker") or {}).get("self_bound", False) is False,
                 "under sha256-prev-jcs no record binds itself: declare end_marker.self_bound false")
        if integ["mechanism"] == "sha256-prev-join-raw":
            need(isinstance(integ.get("prev_field"), str), "integrity.prev_field (a string) is required")
            sf = integ.get("seal_fields")
            need(isinstance(sf, list) and sf and all(isinstance(x, str) and x.isascii() for x in sf),
                 "integrity.seal_fields must be a non-empty list of ASCII field names")
            need(not isinstance(sf, list) or integ.get("hash_field") in sf,
                 "integrity.seal_fields must include integrity.hash_field (the hash is not under itself)")
            need(isinstance(integ.get("separator", "|"), str), "integrity.separator must be a string")
        if integ["mechanism"] == "sha256-hex-join":
            need(isinstance(integ.get("content_field"), str), "integrity.content_field (a string) is required")
            need(isinstance(integ.get("separator", "|"), str), "integrity.separator must be a string")
            need(integ.get("prev_field") is None or isinstance(integ.get("prev_field"), str),
                 "integrity.prev_field must be a string")
            need(not ad.get("record_class_field") or isinstance(integ.get("link_class"), str),
                 "integrity.link_class (a string) is required with record_class_field: the class is not "
                 "under the hash, so interior records are pinned to one chain-link class")
        em = integ.get("end_marker")
        need(obj(em), "integrity.end_marker must be an object")
        if em:
            need(isinstance(em.get("class"), str), "integrity.end_marker.class (a string) is required")
            need(isinstance(em.get("self_bound", True), bool), "integrity.end_marker.self_bound must be true or false")
            need(em.get("content_json_field") is None or isinstance(em.get("content_json_field"), str),
                 "integrity.end_marker.content_json_field must be a string")
    lo = ad.get("loss") or {}
    if lo:
        need(lo.get("mode", "declaration") in LOSS_MODES, f"unknown loss.mode {lo.get('mode')!r}")
        if lo.get("mode", "declaration") == "windowed_declaration":
            # 1.4.6-draft: produced is the sum of the windows' received counts;
            # there is no separate loss.produced block to validate
            for k in ("declaration_class", "received_field", "lost_field",
                      "event_ordinal_field"):
                need(isinstance(lo.get(k), str), f"loss.{k} is required for windowed_declaration")
            need(isinstance(lo.get("interval_fields"), list) and len(lo["interval_fields"]) == 2
                 and all(isinstance(x, str) for x in lo["interval_fields"]),
                 "loss.interval_fields must be [from_field, to_field]")
            need(lo.get("refused_field") is None or isinstance(lo["refused_field"], str),
                 "loss.refused_field must be a string when present")
            need(type(lo.get("ordinal_start", 1)) is int,
                 "loss.ordinal_start must be an integer")
        elif lo.get("mode", "declaration") != "none":
            p = lo.get("produced")
            need(isinstance(p, dict) and p.get("kind") in PRODUCED_KINDS,
                 f"loss.produced.kind must be one of {PRODUCED_KINDS}")
            if p["kind"] in ("field_of_end_marker", "field_of_any"):
                need(isinstance(p.get("field"), str), f"loss.produced.field is required for {p['kind']}")
            if p["kind"] == "sum_of_end_marker_fields":
                need(isinstance(p.get("fields"), list) and p["fields"]
                     and all(isinstance(x, str) for x in p["fields"]),
                     "loss.produced.fields must be a non-empty list of strings")
            iv = lo.get("interval_fields")
            need(iv is None or (isinstance(iv, list) and len(iv) == 2 and all(isinstance(x, str) for x in iv)),
                 "loss.interval_fields must be [from_field, to_field]")
    cv = ad.get("coverage") or {}
    if cv:
        need(cv.get("mode") in COVERAGE_MODES, f"unknown coverage.mode {cv.get('mode')!r}")
        if cv.get("mode") == "enumerated":
            need(isinstance(cv.get("declaration_class"), str), "coverage.declaration_class is required")
    po = ad.get("policy") or {}
    if po:
        need(po.get("mode") in POLICY_MODES, f"unknown policy.mode {po.get('mode')!r}")
        if po.get("mode") in ("chain_root", "per_record"):
            need(isinstance(po.get("digest_field"), str), "policy.digest_field is required")
            need(obj(po.get("replay")), "policy.replay must be an object")
    ind = ad.get("independence") or {}
    need(obj(ind.get("reconciliation")), "independence.reconciliation must be an object")
    # 1.4.7-draft: record binding and the signed-declaration hop (PR #12)
    rb = ad.get("record_binding")
    need(obj(rb), "record_binding must be an object")
    if rb:
        # 1.4.13-draft (EXT-037): also under sha256-hex-join, where the hash
        # covers one field only (content_field). The binding is sound there
        # exactly when the digest IS that field: the chain covers the digest,
        # the digest covers the bytes. Any other digest field would be a
        # second, unhashed digest, and is refused.
        need(integ["mechanism"] in ("sha256-canonical-fields", "sha256-hex-join"),
             "record_binding is defined for sha256-canonical-fields (the hash must read named "
             "fields, so the lifted @record is never an input to it) and for sha256-hex-join "
             "(with the digest being the content field)")
        for k in ("record_field", "digest_field"):
            need(isinstance(rb.get(k), str) and rb[k], f"record_binding.{k} (a string) is required")
        if integ["mechanism"] == "sha256-hex-join":
            need(rb.get("digest_field") == integ.get("content_field"),
                 "under sha256-hex-join record_binding.digest_field must be integrity.content_field: "
                 "it is the only field the hash covers, so a digest anywhere else is unbound")
        need(rb.get("primitive", "SHA-256") == "SHA-256", "record_binding.primitive must be SHA-256")
        need(rb.get("unbound_class_field") is None or isinstance(rb["unbound_class_field"], str),
             "record_binding.unbound_class_field must be a string when present")
        need(rb.get("non_object", "refuse") in ("refuse", "bind_only"),
             "record_binding.non_object must be 'refuse' or 'bind_only'")
        need(RECORD_KEY not in (integ.get("hash_fields") or []),
             f"{RECORD_KEY} is the lifted record, not a hashed field")
    sg = ad.get("signatures")
    need(obj(sg), "signatures must be an object")
    if sg:
        need(sg.get("mode") == "key_statement_hop", "signatures.mode must be key_statement_hop")
        need(bool(rb), "signatures needs record_binding: the signature is over the bound record bytes")
        for k in ("sig_field", "statement_class", "statement_operator_key_id_field",
                  "statement_key_field", "signer_key_id_field"):
            need(isinstance(sg.get(k), str) and sg[k], f"signatures.{k} (a string) is required")
        need(isinstance(sg.get("signed_classes"), list) and sg["signed_classes"]
             and all(isinstance(x, str) for x in sg["signed_classes"]),
             "signatures.signed_classes must be a non-empty list of strings")
    lo2 = ad.get("loss") or {}
    for k in ("head_n_field", "head_hash_field", "refused_complete_since_field"):
        need(lo2.get(k) is None or (isinstance(lo2[k], str) and lo2.get("mode") == "windowed_declaration"),
             f"loss.{k} is a string, for windowed_declaration only")
    need(lo2.get("refused_complete_since_field") is None or isinstance(lo2.get("refused_field"), str),
         "loss.refused_complete_since_field qualifies refused_field, which must be declared")


# ===========================================================================
# the programmatic entry point
# ===========================================================================
def _parse_prefix_head(v):
    """HEX[@N] -> (hex, n or None). HEX#K is split off first by _parse_prefix_entry."""
    if v is None:
        return None
    if not isinstance(v, str):
        raise UsageError("expect_prefix_head must be HEX, HEX@N or HEX#K")
    v = v.partition("#")[0]
    hx, sep, n = v.partition("@")
    if not HEX64.match(hx.lower()):
        raise UsageError("expect_prefix_head: the value must be 64 hex characters")
    if not sep:
        return (hx.lower(), None)
    if not n.isascii() or not n.isdigit() or int(n) < 1:
        raise UsageError("expect_prefix_head: the length after @ must be a positive integer")
    return (hx.lower(), int(n))


def _parse_prefix_entry(v, entry_field):
    """HEX#K -> K (1.4.16-draft); None for the other forms."""
    if entry_field is not None and not (isinstance(entry_field, str) and entry_field):
        raise UsageError("entry_field must be a field name")
    if not isinstance(v, str) or "#" not in v:
        if entry_field is not None:
            raise UsageError("--entry-field is only for --expect-prefix-head HEX#K")
        return None
    hx, _, k = v.partition("#")
    if "@" in v:
        raise UsageError("expect_prefix_head: give a length (HEX@N) or an entry number (HEX#K), not both")
    if not k.isascii() or not k.isdigit():
        raise UsageError("expect_prefix_head: the entry number after # must be a non-negative integer")
    return int(k)


def _check(log_path, ad, adapter_sha256, expect_root=None, expect_head=None, mutation=None,
           operator_key=None, expect_prefix_head=None, entry_field=None, low_memory=False,
           bounded_memory=False):
    for name, v in (("expect_root", expect_root), ("expect_head", expect_head),
                    ("operator_key", operator_key)):
        if v is not None and not (isinstance(v, str) and HEX64.match(v.lower())):
            raise UsageError(f"{name} must be 64 hex characters")
    ctx = Ctx(expect_root, expect_head, operator_key, _parse_prefix_head(expect_prefix_head),
              _parse_prefix_entry(expect_prefix_head, entry_field), entry_field)
    path, tmpdir = log_path, None
    if mutation:
        try:
            with open(log_path, "rb") as f:
                text = f.read().decode("utf-8", errors="strict")
        except OSError as e:
            raise UsageError(f"log not readable: {log_path}: {e.strerror or e}")
        except UnicodeDecodeError:
            raise UsageError("cannot apply a mutation to a log that is not valid UTF-8")
        lines = [l for l in text.replace("\r\n", "\n").split("\n") if l.strip()]
        lines = mutate(lines, mutation, ad)
        # written to a private temporary directory, never beside the log
        tmpdir = tempfile.mkdtemp(prefix="vlc1-mutated-")
        path = os.path.join(tmpdir, "log.jsonl")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")

    res = Results()
    head = None
    try:
        try:
            if bounded_memory:
                recs = load_spooled(path, ad)
            else:
                recs = load_lean(path, ad) if low_memory else load(path, ad)
            head = check_l1(recs, ad, res, ctx)
            check_l2(recs, ad, res, ctx)
            check_l3(recs, ad, res)
            check_l3i(recs, ad, res)        # qualifier; not in LEVEL_REQS
            check_l4(recs, ad, res)
            check_l5(recs, ad, res, LEVEL_REQS)
        except LogError as e:
            res.fail("VLC-L1-1", f"delivered set unreadable: {e}")
        except (KeyError, TypeError, AttributeError, IndexError) as e:
            # an adapter shape validate_adapter did not anticipate; a verdict
            # computed from a half-read adapter would be worse than none
            raise AdapterError(f"adapter could not be applied to this log "
                               f"({type(e).__name__}: {e})")
    finally:
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)
    res.attach_evidence(ad)
    lv = res.attested_level()
    slv = res.structural_level()
    cited, n_attested = res.evidence_tally()
    return {
        "spec": VERSION, "adapter": ad["name"], "adapter_sha256": adapter_sha256,
        "log": log_path, "mutation": mutation,
        "level_demonstrated": lv,            # attested; kept for compatibility
        "structural_level": slv,
        "attested_level": lv,
        "attested_requirements_with_evidence": cited,
        "attested_requirements_total": n_attested,
        "anchors": {"root": ctx.expect_root, "head": ctx.expect_head,
                    # present only when the option was used, so no existing report gains a key
                    **({"prefix_head": ctx.prefix_result or {"value": ctx.expect_prefix[0],
                                                             "requested_n": ctx.expect_prefix[1],
                                                             "matched_at": None,
                                                             **({"requested_entry": ctx.prefix_entry}
                                                                if ctx.prefix_entry is not None else {})}}
                       if ctx.expect_prefix else {})},
        **({"checkpoint_signature": ctx.signature} if ctx.signature is not None else {}),
        "head": head,
        "requirements": {
            k: {"status": v[0], "note": v[1],
                "class": EVIDENCE_CLASS.get(k, "?"),
                "evidence": (res.ev.get(k, (None, ""))[1] or None),
                "evidence_cited": res.ev.get(k, (False,))[0] is True}
            for k, v in sorted(res.r.items())},
    }


def add_report_v2(rep, ad, log_path):
    """1.4.18-draft, opt-in (--report-v2 / check(report_v2=True)): the same report plus three keys.

    level_shown_by_bytes   the structural level, the most the delivered bytes establish (VLC-V-4: L5 is
                           never shown by bytes alone). Reported because level_demonstrated, kept for
                           compatibility, carries the attested level and reads as more than it is.
    level_demonstrated_is  states what level_demonstrated means, in the report itself.
    advisories             findings that move no level. VLC-ADV-1: under root kind
                           field_of_first_record, only the named field of the first record feeds the
                           chain; every other field of that record is under no hash and can be edited
                           without any L1 failure on the log alone (an anchored export hash still
                           catches it). Reported by Justin Dobson, 16 Dec 2026 (EXT-038).
    Without the option the report is byte-identical to 1.4.17-draft's, apart from "spec".
    """
    out = dict(rep)
    out["level_shown_by_bytes"] = rep.get("structural_level")
    out["level_demonstrated_is"] = ("the attested level, kept for compatibility: it rests on "
                                    f"{rep.get('attested_requirements_with_evidence', 0)} of "
                                    f"{rep.get('attested_requirements_total', 0)} attested requirements "
                                    "with cited evidence, and is not shown by the bytes")
    adv = []
    integ = ad.get("integrity", {}) if isinstance(ad, dict) else {}
    root = integ.get("root", {}) or {}
    if root.get("kind") == "field_of_first_record":
        first = None
        try:
            with open(log_path, encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        first = json.loads(line)
                        break
        except (OSError, ValueError):
            first = None
        if isinstance(first, dict):
            hf = integ.get("hash_field")
            top = str(root.get("field", "")).split(".")[0]
            unbound = sorted(k for k in first if k not in (hf, top))
            if unbound:
                adv.append({"id": "VLC-ADV-1",
                            "note": f"the chain root is derived from {root.get('field')!r} of the first record "
                                    f"only; its other fields ({', '.join(unbound)}) are under no hash and can be "
                                    "changed without any L1 failure on the log alone. An export hash held "
                                    "independently (an anchor) still detects the change."})
    out["advisories"] = adv
    return out


def check(log_path, adapter_path, expect_root=None, expect_head=None, operator_key=None,
          expect_prefix_head=None, entry_field=None, report_v2=False, low_memory=False, bounded_memory=False):
    """Score one JSONL log against one adapter and return the report.

    The return value is exactly the object `conformance.py --json` prints:
    structural_level and attested_level (ints 0-5), level_demonstrated (the
    attested level, kept for compatibility), adapter_sha256 (the mapping the
    levels are relative to), anchors, head, and requirements -- a dict from
    requirement ID to {status: "PASS"|"FAIL", note, class:
    "structural"|"attested", evidence, evidence_cited}.

    expect_root / expect_head: 64-hex values obtained independently of the
    log. Without expect_head, a log whose end marker the chain does not bind
    cannot establish VLC-L1-3.

    A log that is empty, not UTF-8, not JSON or otherwise unreadable is a
    verdict, not an error: the report comes back at L0 with the reason under
    VLC-L1-1. Raises AdapterError (a ValueError) for an unreadable or malformed
    adapter, and UsageError (a ValueError) for a log file that cannot be opened
    or an anchor that is not 64 hex characters. Standard library only; no
    global state, so it may be called repeatedly in one process.

    operator_key (1.4.7-draft): the operator's Ed25519 public key, 64 hex,
    obtained out of band. Needed only by adapters that declare
    signatures.mode "key_statement_hop"; without it their declarations cannot
    be shown to be the producer's, and VLC-L2-3 fails saying so.

    low_memory (1.4.20-draft): read the log line by line and keep only each
    record's line, rebuilding its parsed form when a check reads it. Same
    report, in a fraction of the memory, for more time.

    bounded_memory (1.4.21-draft): keep the records in a temporary file instead,
    so memory does not grow with the log. Same report, for more time still.
    """
    ad, digest = load_adapter(adapter_path)
    rep = _check(log_path, ad, digest, expect_root, expect_head, operator_key=operator_key,
                 expect_prefix_head=expect_prefix_head, entry_field=entry_field,
                 low_memory=low_memory, bounded_memory=bounded_memory)
    return add_report_v2(rep, ad, log_path) if report_v2 else rep


def render_text(rep, ad):
    out = [f"{VERSION} — conformance report",
           f"  log      : {rep['log']}" + (f"  [mutated: {rep['mutation']}]" if rep["mutation"] else ""),
           f"  adapter  : {ad['name']} — {ad.get('description', '')}",
           f"  adapter sha256: {rep['adapter_sha256']}",
           f"  producer : {ad.get('producer', '(unstated)')}", "",
           "  [S] structural — recomputed from the delivered evidence",
           "  [A] attested   — asserted by the producer through the adapter",
           "  [A+]           — attested AND carrying a reproducible evidence artefact", ""]
    req = rep["requirements"]

    def st(rid):
        return req.get(rid, {}).get("status", FAIL)
    for n in (1, 2, 3, 4, 5):
        for rid in LEVEL_REQS[n]:
            r = req.get(rid, {"status": FAIL, "note": "not evaluated", "evidence": None,
                              "evidence_cited": False})
            cls = EVIDENCE_CLASS.get(rid, "?")
            tag = "[S] " if cls == "structural" else ("[A+]" if r.get("evidence_cited") else "[A] ")
            note = r["note"]
            if r.get("evidence") and r.get("evidence_cited"):
                note = (note + "  |  " + r["evidence"]) if note else r["evidence"]
            out.append(f"{'  ok  ' if r['status'] == PASS else '  FAIL'} {tag} {rid:<12} {note}")
        out.append("")
    slv, lv = rep["structural_level"], rep["attested_level"]
    out += ["  LEVEL DEMONSTRATED",
            f"    structural : L{slv}   recomputed from the log under this adapter's mapping;",
            f"                        no adapter assertion can raise this number",
            f"    attested   : L{lv}   the above, plus what the producer asserts",
            f"                        {rep['attested_requirements_with_evidence']} of "
            f"{rep['attested_requirements_total']} attested requirements carry a "
            f"reproducible evidence artefact"]
    if slv < 5:
        nxt = [r for r in LEVEL_REQS[slv + 1] if EVIDENCE_CLASS.get(r) == "structural"]
        bad = [r for r in nxt if st(r) != PASS]
        if bad:
            out.append(f"    structural blocked from L{slv+1} by: {', '.join(bad)}")
        elif slv == 4:
            out += ["    structural cannot exceed L4: independence is a fact about who",
                    "    holds the pen, not a property of the bytes"]
    if lv < 5:
        bad = [r for r in LEVEL_REQS[lv + 1] if st(r) != PASS]
        out.append(f"    attested blocked from L{lv+1} by: {', '.join(bad)}")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=f"{VERSION} conformance checker")
    ap.add_argument("--log", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--expect", type=int, choices=[0, 1, 2, 3, 4, 5],
                    help="require exactly this ATTESTED level; exit 1 otherwise")
    ap.add_argument("--expect-structural", type=int, choices=[0, 1, 2, 3, 4, 5],
                    help="require exactly this STRUCTURAL level; exit 1 otherwise")
    ap.add_argument("--expect-root", help="hex chain root obtained independently of the log; "
                    "VLC-L1-1 fails if the log's derived root differs (detects a re-rooted, re-sealed log). "
                    "Under merkle-tlog: a tree root held from an earlier reading, which some prefix of the "
                    "delivered entries must produce")
    ap.add_argument("--expect-head", help="hex final head obtained independently of the log "
                    "(under merkle-tlog, the tree root of the held checkpoint); "
                    "VLC-L1-1 fails if the recomputed head differs (detects a rewritten, re-sealed log); "
                    "also anchors the tail when the end marker is not bound by the chain (VLC-L1-3)")
    ap.add_argument("--entry-field", metavar="FIELD",
                    help="with --expect-prefix-head HEX#K: the record field the entry number K is read from "
                    "(1.4.16-draft). Not needed where the adapter declares integrity.ordinal. A field the "
                    "hash does not cover only locates the record; the report says so")
    ap.add_argument("--expect-prefix-head", metavar="HEX[@N|#K]",
                    help="a head held independently of the log when it was SHORTER (hash-chain mechanisms; "
                    "1.4.12-draft). With @N the running head after exactly N records must equal HEX, or, where "
                    "the adapter's end marker is bound by the chain, the end marker as it stood after N records; "
                    "without @N some prefix must produce it. Anchors records 1..N only: later records stay "
                    "chain-consistent and no more, and the report says so. "
                    "With #K (1.4.16-draft) the value was held at ENTRY NUMBER K, not at a count of records; "
                    "see --entry-field")
    ap.add_argument("--operator-key", help="the operator's Ed25519 public key (64 hex), obtained "
                    "independently of the log; adapters declaring signatures.mode key_statement_hop "
                    "verify the key-statement hop under it (1.4.7-draft)")
    ap.add_argument("--mutate", help="apply an Annex A mutation before checking")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--report-v2", action="store_true",
                    help="1.4.18-draft: add level_shown_by_bytes, level_demonstrated_is and advisories")
    ap.add_argument("--low-memory", action="store_true",
                    help="1.4.20-draft: read the log line by line and keep only each record's line; "
                         "same report, a fraction of the memory, more time")
    ap.add_argument("--bounded-memory", action="store_true",
                    help="1.4.21-draft: keep the records in a temporary file about the size of the log, so memory "
                         "does not grow with it; same report, more time (not for merkle-tlog)")
    a = ap.parse_args(argv)

    try:
        ad, digest = load_adapter(a.adapter)
        rep = _check(a.log, ad, digest, a.expect_root, a.expect_head, a.mutate,
                     operator_key=a.operator_key, expect_prefix_head=a.expect_prefix_head,
                     entry_field=a.entry_field, low_memory=a.low_memory,
                     bounded_memory=a.bounded_memory)
        if a.report_v2:
            rep = add_report_v2(rep, ad, a.log)
    except (AdapterError, UsageError) as e:
        kind = "adapter" if isinstance(e, AdapterError) else "usage"
        print(f"conformance.py: {kind} error: {e}", file=sys.stderr)
        if a.json:
            print(json.dumps({"spec": VERSION, "error": kind, "message": str(e)}, indent=2))
        return 2

    if a.json:
        print(json.dumps(rep, indent=2))
    else:
        print(render_text(rep, ad))

    rc = 0
    if a.expect is not None and rep["attested_level"] != a.expect:
        print(f"\nEXPECTED attested L{a.expect}, DEMONSTRATED L{rep['attested_level']}", file=sys.stderr)
        rc = 1
    if a.expect_structural is not None and rep["structural_level"] != a.expect_structural:
        print(f"\nEXPECTED structural L{a.expect_structural}, DEMONSTRATED L{rep['structural_level']}",
              file=sys.stderr)
        rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
