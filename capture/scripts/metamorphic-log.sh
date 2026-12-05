#!/usr/bin/env bash
# A tiled transparency log built with moss-piglet/metamorphic-log (Rust; RFC 6962 tree,
# C2SP tlog-tiles coordinates, dual-line signed checkpoints: one hybrid post-quantum line
# and one classical Ed25519 line). Same six audit statements and the same two rounds as
# the Tessera capture (capture/scripts/tessera.sh), so the two can be compared.
# The library is a verification core: it "ships no implementation and performs no I/O"
# for storage, so capture/scripts/mlogcap writes the bytes the library's coordinates name.
# What is the library's and what is the harness's is listed at the top of
# capture/scripts/mlogcap/src/main.rs. This is NOT Metamorphic's or Mosslet's own log.
# The signing key is generated inside mlogcap and never written; only verifier keys are kept.
# BLAST RADIUS: GitHub-hosted runner only; writes $OUT/metamorphic-log and mktemp dirs.
GW=metamorphic-log; . "$(dirname "$0")/lib.sh"
REPO="https://github.com/moss-piglet/metamorphic-log"
REV="${METAMORPHIC_LOG_REV:-c4217f8}"
rustc --version | tee -a "$O/steps.txt"; cargo --version | tee -a "$O/steps.txt"

B=$(mktemp -d)
run git clone -q "$REPO" "$B/metamorphic-log-src"
run git -C "$B/metamorphic-log-src" checkout -q "$REV"
git -C "$B/metamorphic-log-src" log -1 --format='library commit: %H %cI %s' | tee -a "$O/steps.txt"
grep -m1 '^version' "$B/metamorphic-log-src/Cargo.toml" | tee -a "$O/steps.txt"
cp -r "$HERE/mlogcap" "$B/mlogcap"
# Start from the library's own lockfile, so its dependencies are the ones its authors locked.
cp "$B/metamorphic-log-src/Cargo.lock" "$B/mlogcap/Cargo.lock"
( cd "$B/mlogcap" && cargo build --release >>"$O/steps.txt" 2>&1 ); note "[mlogcap build exit $?]"
cp "$B/mlogcap/Cargo.lock" "$O/mlogcap.Cargo.lock" 2>/dev/null
T="$B/mlogcap/target/release/mlogcap"
[ -x "$T" ] || { note "mlogcap did not build; stopping"; exit 1; }

E=$(mktemp -d)
# Each entry is one audit statement, the kind an agent gateway would log.
mk() { printf '%s\n' "$2" > "$E/$1"; }
mkdir -p "$E/r1" "$E/r2"
mk r1/a '{"event":"session_start","agent":"capture-agent","ts":"'"$(date -u +%FT%TZ)"'"}'
mk r1/b '{"event":"tool_call","tool":"read_file","args":{"path":"notes.txt"},"decision":"allow","rule":"allow-read"}'
mk r1/c '{"event":"tool_call","tool":"delete_file","args":{"path":"notes.txt"},"decision":"deny","rule":"no-delete"}'
mk r2/d '{"event":"tool_call","tool":"read_file","args":{"path":"todo.txt"},"decision":"allow","rule":"allow-read"}'
mk r2/e '{"event":"tool_call","tool":"http_post","args":{"url":"https://example.com"},"decision":"deny","rule":"no-egress"}'
mk r2/f '{"event":"session_end","agent":"capture-agent","ts":"'"$(date -u +%FT%TZ)"'"}'
cp -r "$E" "$O/entry-files"

note "\$ mlogcap build"
"$T" build "$O" "$E" > "$O/build.stdout.txt" 2> "$O/build.stderr.txt"; note "[exit $?]"
LOG="$O/log"
note "checkpoint.round1:"; cat "$O/checkpoint.round1" >> "$O/steps.txt"
note "checkpoint:"; cat "$LOG/checkpoint" >> "$O/steps.txt"
(cd "$LOG" && find . -type f | sort) > "$O/log-files.txt"

note "\$ mlogcap verify"
"$T" verify "$LOG" "$O/log.vkey" "$O/log.hybrid.vkey" "$O/checkpoint.round1" > "$O/verify.jsonl" 2> "$O/verify.stderr.txt"; note "[exit $?]"

# Negative control: flip one byte of the refused call's entry in a copy of the log.
N=$(mktemp -d)/log; cp -r "$LOG" "$N"
BUNDLE=$(cd "$N" && find tile/entries -type f | sort | tail -1)
python3 - "$N/$BUNDLE" <<'PY' | tee -a "$O/steps.txt"
import sys; p=sys.argv[1]; b=bytearray(open(p,'rb').read())
i=b.find(b'"deny"'); b[i+2]^=0x20; open(p,'wb').write(bytes(b))
print("flipped byte", i+2, "of", p)
PY
note "\$ mlogcap verify (tampered copy: $BUNDLE)"
"$T" verify "$N" "$O/log.vkey" "$O/log.hybrid.vkey" "$O/checkpoint.round1" > "$O/verify-tampered.jsonl" 2> "$O/verify-tampered.stderr.txt"; note "[exit $? -- 1 is the expected result: the tampered entry must fail]"
