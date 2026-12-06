#!/usr/bin/env bash
# An audit log written by tegmentum/secure-log (Rust): hash-chained entries with canonical
# CBOR, Merkle-sealed segments, Ed25519-signed checkpoints, in the library's own SQLite
# store. The same six audit statements and two rounds as the Tessera and metamorphic-log
# captures, each round closed and signed as a segment, plus one seventh statement left
# after the last segment to show what an unsealed tail looks like.
# The library writes and verifies everything in the database; capture/scripts/seclogcap
# only feeds it statements and supplies an Ed25519 signer behind the library's
# CheckpointSigner trait (the split is listed at the top of seclogcap/src/main.rs).
# This is one small run by this repository, NOT a deployment of tegmentum's.
# The signing seed lives in seclogcap's memory only; the public key is kept.
# BLAST RADIUS: GitHub-hosted runner only; writes $OUT/secure-log and mktemp dirs.
GW=secure-log; . "$(dirname "$0")/lib.sh"
REPO="https://github.com/tegmentum/secure-log"
REV="${SECURE_LOG_REV:-9216a66fbd376f0aa8d5c209406f8873aa76a955}"
rustc --version | tee -a "$O/steps.txt"; cargo --version | tee -a "$O/steps.txt"

B=$(mktemp -d)
run git clone -q "$REPO" "$B/secure-log-src"
run git -C "$B/secure-log-src" checkout -q "$REV"
git -C "$B/secure-log-src" log -1 --format='library commit: %H %cI %s' | tee -a "$O/steps.txt"
grep -m1 '^version' "$B/secure-log-src/Cargo.toml" | tee -a "$O/steps.txt"
cp -r "$HERE/seclogcap" "$B/seclogcap"
( cd "$B/seclogcap" && cargo build --release >>"$O/steps.txt" 2>&1 ); note "[seclogcap build exit $?]"
cp "$B/seclogcap/Cargo.lock" "$O/seclogcap.Cargo.lock" 2>/dev/null
T="$B/seclogcap/target/release/seclogcap"
[ -x "$T" ] || { note "seclogcap did not build; stopping"; exit 1; }

E=$(mktemp -d)
mk() { printf '%s\n' "$2" > "$E/$1"; }
mkdir -p "$E/r1" "$E/r2" "$E/tail"
mk r1/a '{"event":"session_start","agent":"capture-agent","ts":"'"$(date -u +%FT%TZ)"'"}'
mk r1/b '{"event":"tool_call","tool":"read_file","args":{"path":"notes.txt"},"decision":"allow","rule":"allow-read"}'
mk r1/c '{"event":"tool_call","tool":"delete_file","args":{"path":"notes.txt"},"decision":"deny","rule":"no-delete"}'
mk r2/d '{"event":"tool_call","tool":"read_file","args":{"path":"todo.txt"},"decision":"allow","rule":"allow-read"}'
mk r2/e '{"event":"tool_call","tool":"http_post","args":{"url":"https://example.com"},"decision":"deny","rule":"no-egress"}'
mk r2/f '{"event":"session_end","agent":"capture-agent","ts":"'"$(date -u +%FT%TZ)"'"}'
mk tail/g '{"event":"tool_call","tool":"read_file","args":{"path":"late.txt"},"decision":"allow","rule":"allow-read"}'
cp -r "$E" "$O/entry-files"

DB="$O/secure-log.db"
note "\$ seclogcap build"
"$T" build "$DB" "$O/signer.pub" "$E" > "$O/build.stdout.txt" 2> "$O/build.stderr.txt"; note "[exit $?]"
cat "$O/build.stdout.txt" >> "$O/steps.txt"
note "\$ seclogcap verify"
"$T" verify "$DB" "$O/signer.pub" > "$O/verify.jsonl" 2> "$O/verify.stderr.txt"; note "[exit $?]"
python3 "$HERE/secure-log-export.py" "$DB" "$O/signer.pub" > "$O/log.jsonl"; note "[export exit $?; $(wc -l < "$O/log.jsonl") lines]"
python3 - "$DB" > "$O/schema.sql" <<'PY'
import sqlite3, sys
for (s,) in sqlite3.connect(sys.argv[1]).execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY rowid"): print(s + ";")
PY

# Controls, each on its own copy of the database, each verified by the library.
ctl() { # name, expected exit, python statement run on the copy's connection `c`
  local d; d="$(mktemp -d)/secure-log.db"; cp "$DB" "$d"
  python3 - "$d" "$3" <<'PY' | tee -a "$O/steps.txt"
import sqlite3, sys
c = sqlite3.connect(sys.argv[1]); exec(sys.argv[2]); c.commit(); print("control applied:", sys.argv[2])
PY
  "$T" verify "$d" "$O/signer.pub" > "$O/verify-$1.jsonl" 2> "$O/verify-$1.stderr.txt"
  note "[verify-$1 exit $? -- expected $2]"
  python3 "$HERE/secure-log-export.py" "$d" "$O/signer.pub" > "$O/log-$1.jsonl"
}
# 1. The refused delete_file call rewritten as allowed, in place: must fail.
# (CAST keeps the column a BLOB: run-20261206T082131Z omitted it, SQLite stored TEXT, and the
# library refused the row for its type before reaching the hash -- a failure for the wrong reason.)
ctl tampered 1 "c.execute(\"UPDATE secure_log SET payload = CAST(replace(payload, 'deny', 'allw') AS BLOB) WHERE seqno = 3\")"
# 2. The refused call removed from inside a signed segment: must fail.
ctl interior-removed 1 "c.execute('DELETE FROM secure_log WHERE seqno = 3')"
# 3. The unsealed seventh entry removed: recorded as it comes out. Nothing signed covers it.
ctl tail-removed "0 if the library has nothing that covers the tail" "c.execute('DELETE FROM secure_log WHERE seqno = 7')"
