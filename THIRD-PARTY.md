# Scoring other people's logs

How we report what we find in other people's software, and when we publish it: [DISCLOSURE.md](DISCLOSURE.md).

**Disclosure log** (DISCLOSURE.md step 5; write-ups published before the policy, maintainers told on 2026-12-21):
secure-log, by email to the maintainer; OpenAI Agents SDK
[openai/openai-agents-python#6875](https://github.com/openai/openai-agents-python/issues/6875);
OpenTelemetry GenAI
[open-telemetry/opentelemetry-python-contrib#5521](https://github.com/open-telemetry/opentelemetry-python-contrib/issues/5521);
Claude Agent SDK [anthropics/claude-agent-sdk-python#1700](https://github.com/anthropics/claude-agent-sdk-python/issues/1700);
Falco [falcosecurity/falco#4105](https://github.com/falcosecurity/falco/issues/4105). The gateways, AER-1,
OpenShell, controller-binding-v0 and metamorphic-log had been reported upstream at the time; see their rows.

## In one minute

What happened when VLC-1 was pointed at other people's work, newest first. Detail
for each is further down this page.

- **Decision-record chain, [dps-scitt-decision-layer](https://github.com/Laurent-Lemonnier/dps-scitt-decision-layer) (read 2026-12-22).** Offered by its
  author, Laurent Lemonnier (iSoluce), and read at commit
  [`e1e9e53`](https://github.com/Laurent-Lemonnier/dps-scitt-decision-layer/tree/e1e9e53d481b1a5fca5c0b7382a7ef0ab7b23f7f). No VLC-1 level is given,
  because the checker does not recompute hashes over CBOR maps; a separate reader was written. All
  six receipts link and their signed statements verify. Removing any receipt except the last leaves
  a visible gap. Removing the last one shows only as a Task with no end, which looks the same as a
  Task still open. A shortened stage list shows nothing. The author confirmed each point, and his
  reader now reports that the end is not shown
  ([`49f266c`](https://github.com/Laurent-Lemonnier/dps-scitt-decision-layer/tree/49f266c074ab30ca9da80824d1dc53cb6a704a1a), read but not run by us). We
  suggested a signed stage count; he pointed out that it would not be enough, because the shorter
  version carries its own correct count. It takes something the presenter cannot leave out, such as
  a stage list fixed before the run or the latest digest held elsewhere.
- **controller-binding-v0, agent-action-capsule's key-binding vectors (2026-12-12 to 13).** An
  independent verifier written from the spec text agrees on all 42 vectors, including the 8 Nostr
  (BIP-340) ones. A planted bug, a BIP-340 verifier without the even-y rule, passes the whole set.
  The case that catches it was built and reported upstream, with five earlier proposed cases, in
  issue #941. [Folder](examples/third-party/controller-binding-v0/README.md)
- **AER-1, an IETF agent-receipt draft (2026-09-30 to 10-01).** Three rounds of
  tamper tests against the draft's own verifier found problems in -05, -06 and -07.
  The author fixed every one, and the -07 and -08 drafts credit the testing.
  [Details](#cross-testing-another-drafts-chain-aer-1)
- **Five MCP/agent gateways (2026-09-29).** agentgateway, Docker MCP Gateway, IBM
  ContextForge, Lasso and Bifrost, each from one live run: in every one, a refused
  tool call could be removed from the log without changing what the log proves.
  Each was reported upstream with a proposed fix. [Results](#results)
- **Two ledgers offered by their operators (2026-09-28 to 30).** JIDEC and
  invinoveritas asked to be scored. Both chains verified, and both reach L1 against a
  head held outside the log (a Bitcoin stamp, a signed Nostr event). The
  invinoveritas case added a new chain mechanism to VLC-1's own checker. [Results](#results)
- **Agent SDKs, runtime tools and a transparency log (2026-09-29 to 30).** OpenAI Agents SDK,
  OpenTelemetry GenAI, NVIDIA OpenShell, Falco and Trillian Tessera, from live runs.
  [Results](#results)
- **The Claude Agent SDK on a real model (2026-11-28).** Its session transcript, from one
  live session on the Claude API: L0, and the refused tool call can be removed without
  changing what the log proves. [Results](#results)
- **Six standard formats from public documentation.** OpenTelemetry, Kubernetes
  audit, Linux auditd, AWS CloudTrail, MCP and fab equipment. None is badly
  engineered; integrity was specified and completeness never was. [Results](#results)

**See every run:** [`examples/third-party/DEMO.md`](examples/third-party/DEMO.md) rescores each
case from the files in this repository and shows, per case, whether removing the
refused or dropped records changed the score. CI regenerates it on every change.

Want your own format scored? Field names are enough:
[open an access request](https://github.com/MattyIceMatrix/vlc-1/issues/new?template=access-request.yml).


**2026-09-12, revised 2026-09-27.** VLC-1 is only worth something if it can be
applied to logs this project did not produce. This is that exercise, run against
eight formats: six scored from their **open, public documentation**, one (NVIDIA
OpenShell, open source) from a single live capture, and one (the JIDEC ledger)
scored by its own operator. It is not run against closed commercial products, whose
internals cannot be checked and about which this document therefore says
nothing.

Except the OpenShell capture and the JIDEC export, which the table labels as
such, every sample under `examples/third-party/` is **shape-accurate synthetic
data built from the public specification**, not a capture. Field names, structures and
chaining are taken from the sources cited per adapter. If a field name is wrong,
the adapter is wrong and a correction is welcome — that is the point of shipping
the adapters as data.

## A note on which number this is

Every score below is the **structural** level — what the delivered evidence
demonstrates on its own, with nothing taken on anyone's word. That is the fair
number to publish about somebody else's format, because none of these producers
supplied an adapter or an evidence manifest and it would be wrong to score them
on assertions they never made. See `SPEC.md` §8.4.

If any of these vendors wants to supply a declaration, the attested number is
theirs to claim and ours to relay, clearly labelled as relayed.

## Results

| producer | structural level | what it has | what stops it |
|---|---|---|---|
| **OpenTelemetry** (OTLP logs) | **L0** | `droppedAttributesCount` and friends; Collector queue metrics; OTLP `partial_success.rejected_log_records` | No integrity binding of any kind in OTLP. No per-record ordinal. Loss is real and counted — on the **metrics path**, which is a different pipeline that fails independently and is not bound to the data. |
| **Kubernetes audit** (`audit.k8s.io/v1`) | **L0** | rich, well-specified event content; an audit **policy** that is genuine coverage information | `auditID` is a random UID, not an ordinal, so holes are invisible. Full-queue discards raise `apiserver_audit_error_total` and the error string *"audit buffer queue blocked"* — neither of which is in the log. No chain, no signature. |
| **Linux auditd** | **L0** | the kernel **counts** discarded records in `audit_lost` | `audit_log_lost()` writes that count to **dmesg**, not to `audit.log`; it is otherwise readable only over netlink. The counter exists and is on the wrong side of the boundary. No default integrity binding. |
| **AWS CloudTrail** (digest files) — *from the public documentation reviewed* | **L0**, blocked only by **VLC-L1-3** | A real chain: `previousDigestHashValue` over the previous digest **file**, RSA signature in S3 object metadata, and an hour with no activity still emits a digest with `logFiles: []` — a rare explicit *"nothing this interval"* assertion | From the public documentation reviewed: no end marker. Truncating the newest digest is undetectable **from the chain alone**; you need out-of-band knowledge of which hour it should be. Chain is over files, not events; the documentation reviewed describes no dropped-event count; scope is in `EventSelector` config, not in the evidence. |
| **MCP tool calls** (`tools/call` over JSON-RPC 2.0) | **L0** | a request/response correlation `id`; a `tools/list` result that is genuine coverage information | The `id` correlates a call with its reply; it is not an ordinal over the delivered file, and hosts assign it per connection, so absent calls leave no hole. No integrity field, no record counter, no requirement to state which servers were connected. NSA's June 2026 MCP information sheet names *"poor or missing audit logs"* as a risk and recommends logging every invocation — and specifies no mechanism for integrity, loss or coverage. |
| **Fab equipment** (SECS-II/GEM over HSMS, SEMI E5/E30/E37) — *scored from public documentation, not from the paywalled standards; see the adapter's `_basis`* | **L0** | `SMPLN`, a real ordinal over the trace samples of one `TRID`; `S2F23`, which names the SVIDs a trace requested | No per-message digest appears in the public documentation or the open-source implementations, and HSMS is a session protocol over TCP/IP — it protects the hop, not the stored row. The ordinal covers trace samples only, not event reports or alarms. The larger loss needs no standard to establish: the **sampling period itself** is undeclared dead time — at one sample a minute, fifty-nine seconds in sixty go unobserved and no record marks them as unobserved rather than uneventful. Which SVIDs were enabled, and which wafers the sampling plan measured, live in equipment configuration. **Each of these is written in the adapter as a question a clause reference would settle.** |
| **NVIDIA OpenShell** 0.1.2 (Open Agent Safety Platform), the sandbox event stream held by the gateway — *one live run, one driver, 2026-09-29, not confirmed by NVIDIA; see the adapter's `_basis`* | **L0**, blocked by **VLC-L1-1** | In this run: every denial carried a reason; every allow named the policy rule that decided it; policy loads and reloads carried the policy's version and full SHA-256; the record was held **outside the agent** (VLC-L5-1 passes) | In this run: no integrity field, no sequence number and no drop accounting were present, and 7 of 75 adjacent line pairs were out of timestamp order. A decision line did not carry the hash of the policy it was decided under. Removing the six DENIED lines leaves a log that scores identically. **This replaces a documentation-based score made earlier the same day**, which assumed the agent could write its own log; in this run it could not. The OCSF JSON file the documentation describes was not produced in this run, on this driver; other drivers and configurations have not been tried. None of this has been confirmed by NVIDIA. **Sentry is not scored.** Reported upstream with a proposed fix: [NVIDIA/OpenShell#3817](https://github.com/NVIDIA/OpenShell/issues/3817). |
| **agentgateway** 1.5.0 (Linux Foundation), JSON request log — *one live run, 2026-09-29, not confirmed by the agentgateway maintainers; see `examples/third-party/gateways-live/`* | **L0**, blocked by **VLC-L1-1** | every MCP request logged with method, tool name, session and status; held outside the agent (VLC-L5-1 passes) | A call refused by the `mcpAuthorization` rules (allow `echo`, deny `get-sum`; `get-sum` is registered by server-everything 2026.8.31, `dist/tools/index.js`) is logged **identically to a call to a tool that does not exist** — same `Unknown tool` error, same HTTP 400, same `reason: MCP`, no policy field. No integrity field, no ordinal, no drop count; config loaded without a hash. Reported upstream with a proposed fix: [agentgateway/agentgateway#3710](https://github.com/agentgateway/agentgateway/issues/3710). |
| **agentgateway** 1.8.1 (Linux Foundation), JSON request log — *re-test, one live run, 2026-12-08, same configuration and calls as 1.5.0; see `examples/third-party/gateways-live/agentgateway-1.8.1/`* | **L0**, blocked by **VLC-L1-1** (unchanged) | **The refusal is now recorded as a refusal.** The call denied by `mcpAuthorization` (`get-sum`) is logged `error: "mcp: authorization denied for tool: get-sum"`, `reason: "Authorization"`; in 1.5.0 the same call read `Unknown tool`. Upstream fix for [#3710](https://github.com/agentgateway/agentgateway/issues/3710): [#4079](https://github.com/agentgateway/agentgateway/pull/4079) and [#2162](https://github.com/agentgateway/agentgateway/pull/2162), merged 2026-10-21. The client still receives a generic `unknown resource`, by the maintainers' design; the log carries the distinction. | Still open: the record does not say **which rule** refused. The explicit `deny get-sum` rule and the default deny that refused `no-such-tool` produce identical lines. Still no integrity field, ordinal or drop count, so `agentgateway-1.8.1-live-scrubbed.jsonl`, with the refusal line removed, scores exactly as the full record does. |
| **Docker MCP Gateway** v0.44.1, `--log-calls --verbose` on stderr — *one live run, 2026-09-29, not confirmed by Docker* | **L0**, blocked by **VLC-L1-1** | lists enabled servers and tool count at start-up; held outside the agent | A call outside the `--tools` allow-list is logged as `Calling tool convert_time` — the line an **executed** call gets; a call `--block-secrets` refused leaves an argument scan with no outcome. What separates refused from executed is what is absent: the `Running mcp/time`, `took:` and response-scan lines; and the refused call's lines have the same shape as those of a call to a tool that does not exist. No timestamps; according to the source, Docker's allowed/denied audit events are sent only to Docker Desktop. The first start exited because `mcp/time` was not pinned to a digest; the capture passed `--verify-signatures=false` rather than pinning. Reported upstream with a proposed fix: [docker/mcp-gateway#591](https://github.com/docker/mcp-gateway/issues/591). |
| **IBM ContextForge** 1.0.11, `structured_log_entries` (served by `/api/logs/search`), every audit switch on — *one live run, 2026-09-29, not confirmed by IBM* | **L0**, blocked by **VLC-L1-1** | rich tables: audit trail, security events, structured logs, traces; held outside the agent | With `AUDIT_TRAIL_ENABLED`, `PERMISSION_AUDIT_ENABLED` and `SECURITY_LOGGING_LEVEL=all`: in `structured_log_entries` the PII-plugin block is an ERROR row, `invocation failed`, `is_security_event` 0, no error message, plus a `POST /rpc - 200` row; the token-scope refusal left only `POST /rpc - 200`. `security_events` holds eight authentication successes — including one for each refused request — and neither refusal; `permission_audit_log` is empty. Both refusals are in the **text** log. Reported upstream with a proposed fix: [IBM/mcp-context-forge#7063](https://github.com/IBM/mcp-context-forge/issues/7063). |
| **Lasso MCP Gateway** 1.2.1, xetrack trace — *one live run, 2026-09-29, not confirmed by Lasso Security* | **L0**, blocked by **VLC-L1-1** and **VLC-L5-1** | a row per traced response with a call id | The guardrail's masking is stored as if it were the tool's output, with no marker field (only `structuredContent` is null on that row); a call that failed inside the gateway has **no row**; requests are not traced. The gateway is a subprocess of the agent's host and writes where the host tells it. Did not start with the current `mcp` SDK 2.x (run `run-20260929T012350Z` on the capture branch). Reported upstream with a proposed fix: [lasso-security/mcp-gateway#32](https://github.com/lasso-security/mcp-gateway/issues/32). |
| **Bifrost** 2.2.3 (Maxim AI), `mcp_tool_logs` via `/api/mcp-logs` — *one live run, 2026-09-29, not confirmed by Maxim AI* | **L0**, blocked by **VLC-L1-1** and **VLC-L5-1** | of the five records scored, the only one that states a refusal **as** a refusal, with the reason; an out-of-band dropped-write counter | With no admin authentication configured (the capture also set `disable_auth_on_inference`), `DELETE /api/mcp-logs` on the port that executes tools removed the record of the caller's own refused call — `MCP tool logs deleted successfully` — and `/api/logs/dropped` still read 0. Its documentation describes audit logs with HMAC signing as an Enterprise feature covering admin changes, not tool calls. Reported upstream with a proposed fix: [maximhq/bifrost#7769](https://github.com/maximhq/bifrost/issues/7769). **Fixed upstream:** [maximhq/bifrost#7913](https://github.com/maximhq/bifrost/pull/7913), merged 2026-10-04, refuses the delete with 403 unless authenticated management access is configured, and #7769 was closed as completed. Not re-tested here; the score above is for 2.2.3. The change as described covers authentication; the report's other two suggestions (a tombstone or counter for deletions, an append-only mode) are not part of it. |
| **OpenAI Agents SDK** 0.22.3, trace and span `export()` payloads from its `BatchTraceProcessor` — *one live run, 2026-09-30, mock model endpoint, not confirmed by OpenAI; see `examples/third-party/agent-sdks-live/`* | **L0**, blocked by **VLC-L1-1** and **VLC-L5-1** | a span per model call, tool call, turn and agent, with parent ids and the tool's input and output | A call refused by a tool input guardrail is an ordinary `function` span with `error: null` and the rejection text as its output; no guardrail span was emitted for the tool input guardrail and its decision is not recorded (the SDK has a `guardrail` span type, but it was not used here). With `max_queue_size=4` the exported file held 4 of the 29 items a witness processor recorded; the other 25 were discarded by `put_nowait` on a full queue (`agents/tracing/processors.py` lines 627-630 in 0.22.3), each logged at WARNING level (printed to stderr as the bare line `Queue is full, dropping span.`) and nothing in the trace. The file with the drops scores exactly as the full one. The default queue (8192) dropped nothing in this run; the load at which it overflows was not measured. Processors run in the agent's process, and `set_trace_processors` replaces them. |
| **OpenTelemetry GenAI** spans (`opentelemetry-instrumentation-openai-v2` 2.4b0, `opentelemetry-util-genai` 1.1b0, SDK 1.45.0; latest experimental conventions opted in) — *one live run, 2026-09-30, mock model endpoint, not confirmed by the OpenTelemetry project* | **L0**, blocked by **VLC-L1-1** and **VLC-L5-1** | `chat` spans with model, token counts and, opted in, the messages including tool calls; `execute_tool` spans with tool name, call id, arguments and result | The openai instrumentation records model calls only; the two `execute_tool` spans were written by the application through util-genai. The refused call is recorded, as status ERROR with the application's message and `error.type: PermissionError`; none of the `execute_tool` attributes util-genai lists after the conventions is a policy field, so a refusal and a tool that failed look alike. No integrity field, no ordinal, no drop count; the batch processor was not exercised. The GenAI conventions are not stable (opt-in flag `gen_ai_latest_experimental`; `_incubating` attributes). instrumentation-openai-v2 2.4b0 does not import against util-genai 1.2b0 (found by reading the source, not recorded in this run); 1.1b0 was pinned. |
| **Claude Agent SDK** 0.2.189 (bundled Claude Code CLI 2.1.332), the session transcript the CLI writes — *one live run, 2026-11-28, real model (claude-opus-5-5 on the Claude API), not confirmed by Anthropic; see `examples/third-party/claude-agent-sdk-live/`* | **L0**, blocked by **VLC-L1-1** and **VLC-L5-1** | conversation turns linked by `uuid`/`parentUuid`, with the tool calls, their inputs and results; request shapes and blobs, attachments, cost and bookkeeping entries | The call refused by the host's permission callback is a `tool_result` with `is_error: true` and the refusal text, the shape of a command that ran and failed; the decision, rule and decider are not recorded. Of the hook events a witness registered (PreToolUse and PostToolUse for Read, PreToolUse for Bash, Stop), only a stop-hook summary is in the transcript. Entries are linked, not bound: a removed entry shows only if its child is left pointing at it. `api-request-blob` entries carry a sha256 of their own message, a content address that binds nothing else. No entry count. The file is plain JSONL in the user's home directory, written by the CLI subprocess that runs the agent. |
| **Agent tool-call transcripts** (every framework) | **L0** | readability | Written by the audited process. Fails **VLC-L5-1** by construction, whatever else is done to them. |
| **Falco** 0.45.0 (falcosecurity), modern_ebpf driver, JSON alert stream (`file_output`, `json_output: true`) — *one live run per configuration scored (a second, unscored run replicated it), 2026-09-30, not confirmed by the Falco maintainers; see `examples/third-party/falco-live/`* | **L0**, blocked by **VLC-L1-1** | the most detailed in-band drop statement scored so far: with `syscall_event_drops` threshold 0 and rate 1, four `Falco internal: syscall event drop` alerts whose `n_drops` summed to 8081, exactly the kernel drop counter; every rule trigger alerted (16 of each of four rules); written by a separate privileged process from kernel events (VLC-L5-1 passes as declared) | The drop statement counts syscalls, not alerts, and nothing states how many alerts were produced, so there is no production count; no integrity field, no sequence number. With `syscall_event_drops` at the image defaults (threshold .1, actions `[log, alert]`, rate .03333, max_burst 1; `falco.yaml` lines 1134-1152), the same load dropped 11694 syscalls and the stream held **no drop alert**: no one-second interval in the side metrics file exceeded 3.9% dropped, and `event_drops.cpp` (0.45.0, line 104) acts only above the threshold; the `log` action logs at DEBUG, below the default `log_level: info`, and Falco's own exit summary, which counts the seconds that crossed the threshold, read `event drop detected: 0 occurrences`. That capture, and one with a rule alert removed, score exactly as the tuned one. In the second, unscored run's default configuration one of 16 `Read sensitive file untrusted` triggers produced no alert, in a one-second side-file interval with 4.7% of syscalls dropped and no drop alert; a causal link was not established. |
| **Trillian Tessera** v1.0.4 tile log (C2SP tlog-tiles, Ed25519-signed checkpoint), the library under Sigstore's Rekor v2 — *positive control, one live run, 2026-09-30, POSIX example, not a Rekor deployment, not confirmed by the Tessera or Sigstore maintainers; see `examples/third-party/tessera-live/`* | **L1** (1.4.3-draft, `merkle-tlog`), blocked at L2 by **VLC-L2-2** and **VLC-L2-4**, and failing L3, L4 and **VLC-L5-1**; the scrubbed file scores **L0** (VLC-L1-1 fails). *Up to 1.4.2-draft: L0 for both, identically, because the checker had no Merkle-tree mechanism (EXT-026)* | RFC 6962 Merkle tree with a signed size and root: inclusion proofs for every entry and a consistency proof from the size-3 to the size-6 checkpoint, built by Tessera's client from the tiles, all verified, and a standard-library verifier (`verify_tlog.py`) reproduces all of it; removing one entry is detected, now by `conformance.py` too | Up to 1.4.2-draft `conformance.py` could recompute only hash chains, so the adapter declared `none` rather than fake a pass, and the file with an entry removed scored exactly as the full one: a gap in the checker, not in the log, closed by `merkle-tlog` (1.4.3-draft), which recomputes the tree and verifies the checkpoint signature. It fails coverage and policy for real: it binds any bytes it is given. VLC-L5-1 fails because in this capture one job wrote the entries and held the key; no witness was configured. |
| **metamorphic-log** 0.5.0 (Moss Piglet, Rust, commit `c4217f8`): C2SP tlog-tiles log with dual-line signed checkpoints, one hybrid post-quantum line and one Ed25519 line — *second tile-log positive control, one live run, 2026-12-05, built with the library's public API by this repository's harness because the library ships no storage; not Metamorphic's or Mosslet's own log, not confirmed by Moss Piglet; see `examples/third-party/metamorphic-log-live/`* | **L1** (`merkle-tlog`), blocked at L2 by **VLC-L2-2** and **VLC-L2-4**, and failing L3, L4 and **VLC-L5-1**; the scrubbed file scores **L0** (VLC-L1-1 fails). *Requirement for requirement the same as Tessera* | RFC 6962 Merkle tree with a signed size and root: the library verified both checkpoints under each key, the root from the tiles, an inclusion proof for every entry and a consistency proof from size 3 to size 6; `verify_tlog.py` and `replay_proofs.py` (standard library) reproduce the Ed25519 line, the root and every proof; a flipped byte fails exactly that entry's proof. Read by the checker, converter and verifier written for Tessera with no change | The checker verifies the Ed25519 line only: the hybrid line was verified by the library alone, so the score says nothing about the post-quantum signature. It fails coverage and policy for real: the Merkle layer binds any bytes it is given. VLC-L5-1 fails because in this capture one job wrote the entries and held the key; the library implements witness cosignatures, and none was configured. |
| **secure-log** 0.1.1 (tegmentum, Rust, commit `9216a66`): hash-chained entries over deterministic CBOR, Merkle-sealed segments, Ed25519-signed checkpoints, in its own SQLite store — *one live run, 2026-12-06, the library writing and verifying everything, this repository's harness supplying statements and the signer; not a deployment of tegmentum's, not confirmed by them; see `examples/third-party/secure-log-live/`* | **L1** (`sha256-cbor-fields` with a `signed_checkpoint` end marker, 1.4.15-draft): the chain recomputes and the checker verifies the checkpoint's Ed25519 signature, range and Merkle root. Blocked at L2 by **VLC-L2-1** and **VLC-L2-5**, and failing L3, L4 and **VLC-L5-1**. The scrubbed file scores **L0** (VLC-L1-1 fails). *Under 1.4.14-draft, before the checker read the signature, the same file scored L0 on the log alone and L1 against a supplied head* | Every entry hash recomputes from its twelve fields and links to the one before; `seqno` is inside the hash and runs without a gap. `verify_seclog.py` (standard library) reproduces both Merkle roots, both checkpoint hashes, the checkpoint chain and both Ed25519 signatures. The library's own verifiers caught a rewritten payload and an entry removed from a signed segment | Three things, each demonstrated in the capture. **The tail is uncovered:** with the seventh, unsealed entry removed, every library check still passed. **The policy slot is empty:** the signed checkpoint has a `policy_hash` field and the library passes 32 zero bytes for it; both signatures reproduce only with zeros there. **An inclusion proof is not bound to its position:** the genuine proof for entry 3, relabelled as entry 5 of segment 99, was accepted by `verify_inclusion_proof`. The checker walks neither the checkpoint chain nor the inclusion proofs; `verify_seclog.py` walks the first and `verify.jsonl` records the second. |
| **invinoveritas verdict ledger** (babyblueviper), hash chain from entry 40 with the head broadcast as signed Nostr events — *positive control, scored from public data, three live fetches, 2026-09-30, offered for scoring by the operator on PR #3, who supplied no number; not confirmed by the operator; see `examples/third-party/invinoveritas-ledger-live/`* | **L0** on the log alone, blocked by **VLC-L1-3** (the signed head event is not a chain link); **L1** against the head its signed Nostr event states (`--expect-head`) | 230 entries, 40→269: every `content_hash` recomputed from its full record, every `head_hash` from it and the recomputed predecessor, zero link breaks; the newest head event on the relays (NIP-01 id and BIP-340 signature verified, the key `/ledger` publishes) states entry 269 and the head the recomputation reaches. `verify_ledger.py` (standard library) catches a removed, edited or reordered entry from the chain alone, and a dropped newest entry or a consistently rewritten chain only against the signed head | `conformance.py` recomputes the chain under `sha256-hex-join` (added for this shape; the adapter declared `none` before it rather than fake a pass). It recomputes `head_hash` over the delivered `content_hash` values, not `content_hash` from the full records, which are not in the file; the capture run did that. With the signed head, the file with the newest entry dropped fails VLC-L1-1; on the log alone it scores as the full one. It fails loss, coverage and policy for real: nothing in the chain states what was issued against what was written, which the ledger's own `completeness` block says in its own words. VLC-L5-1 fails because the operator writes the entries and signs the heads. In the scored capture (13:43Z) head events were found only for entries 264–269, on 2 of 6 relays; a re-capture at 18:52Z, after the operator widened its relay set, found signed heads for entries 263–270 on 6 of 9 relays, the chain grown to 231 entries (40→270) with zero breaks and the newest head matching (`capture/runs/run-20260930T185207Z`). No heads for entries 40–262 were found on any relay queried. **Rescored 2026-11-26 at the operator's request (PR #3):** 239 entries, 40→278, zero breaks; structural L1 / attested L1 against the newest signed head (entry 278), with a signed report (`capture/runs/invinoveritas-rescore-20261126T170312Z` on the `capture/invinoveritas-ledger` branch). The 264–269 incident (six entries written outside the chain, later chained and labelled as backfilled) was reconstructed from the served chain and the operator's account: the forked segment alone recomputes cleanly from the published genesis, and fails VLC-L1-1 only against a held earlier head. Heads were found on 5 of 9 relays queried, for entries 264–278 only. Twenty valid signed heads under the ledger key claimed entries 1–20, which this ledger never chains. The operator traced them to a **test leak**, not a parallel ledger: test runs on temporary ledgers published real heads to three relays between 2026-10-10 and 2026-11-14. Fixed 2026-11-26 (tests can no longer publish, and every head's signed content now names its chain, `invinoveritas-verdict-ledger:api.babyblueviper.com/ledger`), and disclosed in `chain_spec.non_chain_heads` on `/ledger`, checked live 2026-11-28. The finding stands as a contradiction of the published spec, now fixed and disclosed. Next: the operator will add a periodic chained checkpoint, signed by the ledger key, carrying each window's produced count, the first by 2026-12-05, for L2. |
| **invinoveritas verdict ledger**, first loss-accounting checkpoint (babyblueviper), entries 40→448 with a chained `invinoveritas.ledger_checkpoint.v1` record at entry 448 — *graded 2026-12-08 on the operator's exact export (`examples/vlc1-ledger-export-448/export.jsonl` at their commit `775af2b`, sha256 `10465066…c30098`, 410 lines), offered on PR #3, results public at the operator's word; not otherwise confirmed by the operator* | **L2** structural / **L2** attested with `invinoveritas-ledger-l2.json` and `--expect-head bc211878…acfe`; blocked at L3 by **VLC-L3-1**. The same file still scores **L1** under `invinoveritas-ledger-live.json`, as it should | The checkpoint states, inside the chain, `production_count` from 40 to 448: 410 received, 0 refused, **1 lost**, with the basis for each count. VLC-L2-5 closes: 409 written + 1 declared lost == 410 received. The loss is real and explained by the operator: on 2026-12-06 two writers took entry 366 fourteen seconds apart, so one signed record never entered the chain; it was re-issued as entry 447 with `reissue_of`, and the cause (an entry-number lock that did not cover the reservation) is fixed on their side. Without the checkpoint nothing in the export would have shown it. | Refusals were not counted before this checkpoint, so `refused_complete_since` is 449 and 40..448 make no refusal claim (the adapter reads that field since PR #57). Coverage and policy are still unstated (L3, L4), and VLC-L5-1 still fails because the operator writes the entries and signs the heads. The next checkpoint is to count refusals from 449. |
| **JIDEC ledger, before 2026-09-28** (HORIZON SHIELD), *scored by its own operator; kept as a control* | **L0**, blocked by **VLC-L1-1** and **VLC-L1-3** | a real ordinal `n`; SHA-256 over each entry's canonical bytes; every hash anchored individually to Bitcoin through OpenTimestamps | No predecessor binding: entries verify one at a time, so removing one or truncating the newest leaves every survivor valid. A gap in `n` is visible; the tail is not, because nothing states how many entries exist and there is no end marker. The Bitcoin anchor proves a hash existed by a block time, not that the ledger delivered every hash it anchored. The entries are written by the operator whose own work several of them record. |
| **JIDEC ledger** (HORIZON SHIELD), *live export, scored by its own operator; end marker bound 2026-09-29* | **L1** on the log alone; blocked from L2 by **VLC-L2-1** and the rest of L2 | `prev_entry_sha256` and `entry_sha256` on every row by this specification's `sha256-canonical-fields` recipe; a `jidec-head-v1` end marker that links to the last entry and is hashed by the same recipe, so the EXT-022 tail cut breaks a hash; the marker hash is a function of the head that each daily batch stamps to Bitcoin | No loss accounting: nothing states how many submissions arrived or were dropped, only what was appended. Coverage and policy unchanged. On the log alone L1 is internal consistency; a complete rewrite shows only against a held head, which the stamped batch provides. Since 2026-09-30 the ledger stamps its head daily: the n 65 checkpoint (entry 66) is Bitcoin-confirmed in blocks 969240 and 969244, checked here against two public explorers, and the export cut at n 65 is L1 against it, while the same export cut at n 64 and re-sealed consistently is caught (`jidec-ledger-chained-n65*.jsonl`). |
| **JIDEC ledger, 2026-09-28 capture** (HORIZON SHIELD), *end marker not chained; kept as a control* | **L0** on the log alone, blocked by **VLC-L1-3** (EXT-022); **L1** against the head stamped in its daily Bitcoin batch | as above, without the marker binding | The tail could be cut and the marker's head rewritten without recomputing a hash; this is what 1.4.1-draft now refuses on the log alone. |
| this project's kernel journal (live capture) | **L4 structural**, L5 attested | | its L5 rests on a declared trust boundary, and is labelled as such rather than counted as demonstrated |
| this project's journal, **pre-2026-09-12** | **L2** | | failed VLC-L3-1(d); kept as a control |

## Read this the right way

**None of these products is badly engineered.** CloudTrail's digest chain is
careful work and is the best thing in the set. OpenTelemetry's dropped counters
are a genuine loss-accounting primitive. auditd has counted lost records since
before most of this field existed.

The pattern is not incompetence. It is that **integrity was specified and
completeness never was**, so every team built the property someone asked them
for. Four of them are one design decision from L2:

- OpenTelemetry: put `rejected_log_records` in-band, in the stream, instead of
  only on the metrics path and the response.
- Kubernetes: make `auditID` monotonic per epoch, or emit a `dropped: n` event
  when `audit buffer queue blocked` fires.
- auditd: emit the `audit_lost` delta into `audit.log` as a record, not to dmesg.
- MCP: write the connected servers and their exposed tools into the transcript as
  a record, and re-emit on `tools/list_changed`. The host already has the list —
  it is how it routes the call.

None of those is a research problem. They are afternoon-sized changes that nobody
has been asked for, which is precisely the argument for asking in a standard
rather than in a product.

## Reproduce

```sh
python3 conformance.py --log examples/third-party/cloudtrail-digests.jsonl \
                       --adapter adapters/aws-cloudtrail-digest.json
```

The MCP pair is the one to run if you only run one:

```sh
for f in mcp-toolcall mcp-toolcall-partial-host; do
  python3 conformance.py --log examples/third-party/$f.jsonl \
                         --adapter adapters/mcp-toolcall.json --json
done
```

`mcp-toolcall.jsonl` is a session in which the agent called a files server, a
partner order API and a mail server. `mcp-toolcall-partial-host.jsonl` is the
**same session** recorded by a host connected to only the files server: the
outbound `http_post` and the `send_email` left no trace at all. The surviving
`id`s run 3, 4, 5 with no hole, because a host numbers per connection. The two
logs are indistinguishable — same level, same failed requirements — and one of
them is missing an agent posting to a third party and sending mail. That is not a
tamper-evidence problem and no amount of hashing the transcript addresses it.

The OpenShell pair is a single live capture of NVIDIA's agent runtime — one run,
one driver, 2026-09-29, not confirmed by NVIDIA:

```sh
for f in openshell-live-full openshell-live-scrubbed; do
  python3 conformance.py --log examples/third-party/$f.jsonl \
                         --adapter adapters/nvidia-openshell-live.json --json
done
```

`openshell-live-full.jsonl` is one sandbox run on a GitHub-hosted runner, converted line for line from `openshell logs` by `openshell-live/convert.py` (the raw output is beside it). Under the default policy the agent's requests to the GitHub API and to example.com were both denied; under NVIDIA's quickstart policy the GitHub request was allowed and example.com was still denied. `openshell-live-scrubbed.jsonl` is the same capture with the six DENIED lines removed. Both score L0 on the same twelve failed requirements. In this run, OpenShell enforced the policy and kept the record out of the agent's reach; what the record, as captured, cannot do is show, to anyone holding it later, that nothing was taken out.

The five gateways were run the same way, each with at least one allowed call and
one call the gateway refused or altered (`examples/third-party/gateways-live/README.md` has the table and what
each needed to start):

```sh
for g in agentgateway docker-mcp contextforge lasso bifrost; do
  for v in full scrubbed; do
    python3 conformance.py --log examples/third-party/$g-live-$v.jsonl \
                           --adapter adapters/$g-live.json --json
  done
done
```

Each `-scrubbed` file removes the lines for a refused or altered call (the rule is
in `convert.py` and each adapter's integrity note); each scores exactly as its
`-full` file does, and CI checks that requirement by requirement.
Bifrost's scrubbed file was produced by Bifrost: it is the table as served after
the unauthenticated delete. The five fail differently — a refusal that looks like
a typo, a refusal that looks like an execution, a refusal kept out of the audit
tables, an alteration that looks like output, and a correct refusal record that
the refused caller could delete — and in none of the five scored records can the
checker tell that anything is missing.

Two agent-SDK trace formats were captured the same way on 2026-09-30, with no API
key: each SDK ran against a local mock OpenAI-compatible endpoint that asks for one
allowed and one refused tool call (`examples/third-party/agent-sdks-live/README.md`):

```sh
for v in full scrubbed overflow; do
  python3 conformance.py --log examples/third-party/openai-agents-live-$v.jsonl \
                         --adapter adapters/openai-agents-live.json --json
done
for v in full scrubbed; do
  python3 conformance.py --log examples/third-party/otel-genai-live-$v.jsonl \
                         --adapter adapters/otel-genai-live.json --json
done
```

Both score L0 and each `-scrubbed` file scores exactly as its `-full` file. The
OpenAI Agents SDK's `-overflow` file is the same run through a
`BatchTraceProcessor` with `max_queue_size=4`: 25 of 29 items were dropped, the SDK
said so only on stderr, and the file scores exactly as the full one. CI checks all
three comparisons requirement by requirement.

The Claude Agent SDK's session transcript was captured on 2026-11-28 on a real model,
not a mock endpoint: one session on `claude-opus-5-5` asked to read a file (allowed)
and to delete it with the Bash tool (refused by the host's permission callback)
(`examples/third-party/claude-agent-sdk-live/README.md`):

```sh
for v in full scrubbed; do
  python3 conformance.py --log examples/third-party/claude-agent-sdk-live-$v.jsonl \
                         --adapter adapters/claude-agent-sdk-live.json --json
done
```

It scores L0, failing the same 13 requirements as the two captures above, and the
`-scrubbed` file, with the refused call's two entries removed and the next entry
re-parented, scores exactly as the full one. CI checks that comparison.

Falco and a Tessera transparency log were captured on 2026-09-30 by
`.github/workflows/falco-rekor-capture.yml` (`examples/third-party/falco-live/README.md`,
`examples/third-party/tessera-live/README.md`):

```sh
for v in full scrubbed default; do
  python3 conformance.py --log examples/third-party/falco-live-$v.jsonl \
                         --adapter adapters/falco-live.json --json
done
for v in full scrubbed; do
  python3 conformance.py --log examples/third-party/tessera-live-$v.jsonl \
                         --adapter adapters/tessera-live.json --json
  python3 examples/third-party/tessera-live/verify_tlog.py jsonl \
          examples/third-party/tessera-live-$v.jsonl examples/third-party/tessera-live/log.vkey
done
```

metamorphic-log was captured on 2026-12-05 by `.github/workflows/metamorphic-log-capture.yml`
(`examples/third-party/metamorphic-log-live/README.md`):

```sh
for v in full scrubbed; do
  python3 conformance.py --log examples/third-party/metamorphic-log-live-$v.jsonl \
                         --adapter adapters/metamorphic-log-live.json --json
done
python3 examples/third-party/metamorphic-log-live/replay_proofs.py
```

It scores as Tessera does: L1 for the full file, L0 with VLC-L1-1 failing for the scrubbed one.

secure-log was captured on 2026-12-06 by `.github/workflows/secure-log-capture.yml`
(`examples/third-party/secure-log-live/README.md`):

```sh
python3 conformance.py --log examples/third-party/secure-log-live-sealed.jsonl --adapter adapters/secure-log-live.json --json
python3 examples/third-party/secure-log-live/checkpoint_cases.py
python3 examples/third-party/secure-log-live/verify_seclog.py
```

The sealed file scores L1, the signed checkpoint verified by the checker; the scrubbed one L0.

The three Falco files score L0. Falco's `-default` file is the same load with the drop
settings left as shipped: 11694 syscalls dropped, no drop alert, and the file scores
exactly as the tuned one. The Tessera pair is the positive control: `verify_tlog.py`
accepts the full file and rejects the scrubbed one, and from 1.4.3-draft
(`merkle-tlog`, EXT-026) so does `conformance.py`: full L1, scrubbed L0 with VLC-L1-1
failed. Up to 1.4.2-draft the checker scored the two identically, at L0, because it had
no mechanism for a Merkle tree. CI checks both.

The invinoveritas verdict ledger was fetched from its public API and public Nostr
relays on 2026-09-30 by `.github/workflows/ledger-capture.yml`
(`examples/third-party/invinoveritas-ledger-live/README.md`):

```sh
for v in full truncated; do
  python3 conformance.py --log examples/third-party/invinoveritas-ledger-live-$v.jsonl \
                         --adapter adapters/invinoveritas-ledger-live.json --json
  python3 examples/third-party/invinoveritas-ledger-live/verify_ledger.py jsonl \
          examples/third-party/invinoveritas-ledger-live-$v.jsonl --mutations
done
```

A second positive control, and the case `--expect-head` exists for: the chain alone
catches a removed, edited or reordered entry, but not a dropped newest entry or a chain
rewritten consistently from genesis; the signed head held on third-party relays catches
both. `conformance.py` recomputes `head = sha256(content_hash + "|" + prev_head)` under
`sha256-hex-join`. On the log alone it scores both files L0, identically, because the
signed head event is not a chain link and the checker does not verify its signature;
with `--expect-head` set to the head that event states, the full file scores L1 and the
truncated one fails VLC-L1-1. CI checks the verifier, the mutations and both scores.

The fab pair makes the same point on a production line:

```sh
for f in fab-equipment-full fab-equipment-sampled; do
  python3 conformance.py --log examples/third-party/$f.jsonl \
                         --adapter adapters/fab-equipment-secsgem.json --json
done
```

One overlay excursion, one tool, two records of it. In `fab-equipment-full.jsonl`
the trace was re-initialised inside the window, four SVIDs are collected and three
wafers a lot are measured: the stage-Z drift is visible from **16 April** and wafer
W13 is out of the 3.0 nm action limit the same day. In
`fab-equipment-sampled.jsonl` the trace was initialised before the window opened,
the stage-Z SVID is not in the set, and the sampling plan measures wafers 01 and
25 — the two the thermal gradient reaches last. Its first evidence of anything is
the alarm on **24 April**. Eight days of centre wafers out of spec, and the file
does not know it. Both score L0 on the same twelve failed requirements, so nothing
in either one tells a reader which of the two they are holding.

Each adapter carries its `sources` inline. Disagree with a scoring by editing the
adapter and re-running; that is a shorter argument than an email.

## Cross-testing another draft's chain: AER-1

VLC-1's tamper cases are not tied to its own checker. Between 2026-09-30 and
2026-10-01 they were run against the hash-chained job timelines of AER-1, Brennan
Zambo's agent execution receipt draft on the IETF agent2agent list
(`draft-zambo-aer1`), using the draft's own reference verifier from its public
conformance kit (gitlab.com/rambozambodotdev/zambo). This is not a VLC-1 score:
AER-1 is a receipt format, not a log delivered for scoring. It is the same
question, whether removal, reordering or relabeling is detectable, asked of
someone else's construction. Every result was reported on the list, and every
one the author accepted is now in the draft.

| draft | what was run | result | what the author did |
|---|---|---|---|
| -05 | review of the text | the Section 7 chain construction was unpinned, so the trailing entry could be cut undetected; duplicate `receipt_id` values collide in the workflow Merkle tree; the test-vector count was stale | all three folded into -06 |
| -06 | 14 cases against `verify_chain()`, kit commit `c4e75ec` (`examples/third-party/aer1-06/chain_attacks.py`) | 6 as the text specified, **8 accepted that should not have been**: the entry digest covered only the output bytes, so splicing, reordering, close-flag moves and relabeling went undetected | -07 rebinds the entry digest to `prev_digest`, `seq`, `job_id`, `close`, `id`, `tool`, `provenance_class` and the output hash, and states the trailing-truncation limit in Section 7.3 |
| -07 | the 14 cases again plus 16 new ones against `verify_chain_v07()`, kit `aff1330` (`examples/third-party/aer1-07/`) | all 14 as -07 specifies; 3 new: the **last entry** can be edited or relabeled and still verify, because no later entry references its digest; 1 spec/code mismatch: `seq` 1.0 rejected though Section 7.1 accepts it | -08 adds Section 7.3 guidance that the outside commitment SHOULD bind the final entry digest, not just the step count; the author reports the `seq` fix |
| -08 | recheck against kits `e1430ec` and `1b3e3ee` | the 7.3 text is as described; the kit holds two Python chain verifiers: `aer-1/conformance.py` accepts `seq` 1.0 and normalizes it before hashing (19 of 19), while `aer1-implementations/python/verifier.py` still rejects it and fails the kit's own `v07-seq-float-valid` (18 of 19) | the second Python file fixed in `4edbcbb`, rechecked the same day: 19 of 19, `seq` 1.0 and 1 give the same digest, and this harness gives 27 of 30 as the text specifies, the other 3 being the last-entry cases -08 assigns to an outside commitment |

The draft's Acknowledgments (Section 18 of -07 and -08) credit this work. The -07
and -08 findings are the last-entry case: the same reason VLC-1 asks for an
independently held head (`--expect-head`, L5) rather than trusting a chain on its
own.

Limits, stated plainly. Only the Python reference implementation was run, not the
other six languages in the kit. The results are one harness run per kit commit,
not confirmed by the author beyond what he has written on the list. The fetches
are in `capture/runs/aer1-*` on branch `capture/aer1`.

```sh
# with the AER-1 kit checked out at the commit named above
python3 examples/third-party/aer1-07/chain_attacks.py /path/to/zambo/aer1-implementations/python
```

## Caveat

These are **structural** scores of **formats**, from **public documentation**, on
**synthetic samples** — except the OpenShell row (one live run, one driver, not
confirmed by NVIDIA) and the JIDEC rows (scored by their own operator). A deployment can do better than its format allows — sequence numbers
in an attribute, an external signer, an out-of-band coverage statement — and a
vendor who has done so should say which clause they meet and how. That statement
is the deliverable VLC-1 is really asking for.
