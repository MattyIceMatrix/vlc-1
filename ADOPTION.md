# Who has used VLC-1, and what they did

*Counted from this repository's public history and `FINDINGS-EXTERNAL.md` on 2026-10-12, with rows added through December 2026 (noted 2026-12-24). Every row
links to something a reader can open. Nothing here is a testimonial or an endorsement: it records
what other people did with the specification and the checker. Where a producer was scored from the
outside, the vendor has not confirmed the result unless it says so.*

## People outside the project who found or fixed something

| Who | What they did | Where to check |
|---|---|---|
| **pipavlo82** | Reported 8 defects in the specification or checker | `FINDINGS-EXTERNAL.md` (EXT entries naming pipavlo82 as reporter) |
| **babyblueviper1** (invinoveritas) | Reported 5 findings; wrote the anchored root/head check for VLC-L1-1, the loader hardening (duplicate names, NaN/Infinity, non-object lines), the `sha256-canonical-fields` and `sha256-hex-join` mechanisms with their test vectors, and the CI step that audits every Theorem/Lemma/Corollary; offered a real production ledger, with an incident, to be scored | commits `bc6896a`, `2346919`, `1801cde`, `1a6c757`, `271b3b7`, `82cdec4`, `491c879`; `examples/third-party/invinoveritas-ledger-live/` |
| **Shahab K.** | Reported 2 defects, including that L2 assumes the producer survives its own outage, which led to a proof (`producer_death_is_invisible`) and a new level, L3i | EXT-001, EXT-002; `proofs/sentinel_interval.v` |
| **ogasurfproject-jpg** (Oga) and **Horizon** (HORIZON SHIELD / JIDEC) | Scored their own ledger with the checker, found the unbound end marker (EXT-022), fixed it, and re-scored the live export from L0 to L1; Oga's PR #12 bounds the end marker | PR #12; commits `297e5f9`, `6b83a7b`, `dada2c9`; `adapters/jidec-ledger*.json` |
| **Justin Dobson** (sebbi.pro) | Graded the first live OCTA day (15 December 2026) with a reader of his own, written from the adapters and SPEC.md rather than this checker, and reported four findings and one minor point on 2026-12-16; added 2026-12-18 | EXT-038 in `FINDINGS-EXTERNAL.md` |
| **Arjun Garg** (agorail-labs) | Implemented an independent adapter for `examples/octa-reconcile-vectors/` and published a cross-suite comparison: xq-1/xq-2, four controlled cases and a matrix with its applicability limits. Its fixture copies are byte-identical to this repository's at `5766a2e`; added 2026-12-18 | `agorail-labs/agentproto-freshness-demo` commit `ca56f45` (branch `q1-lookup-not-verified`); `examples/octa-reconcile-vectors/README.md` |

## Software scored with the checker

Scored from live runs or public documentation and listed in `THIRD-PARTY.md`, each with its basis
stated: OpenTelemetry (OTLP logs and GenAI spans), Kubernetes audit, Linux auditd, AWS CloudTrail
digests, MCP tool calls, NVIDIA OpenShell, agentgateway, Docker MCP Gateway, IBM ContextForge,
Lasso MCP Gateway, Bifrost, OpenAI Agents SDK, Falco, Trillian Tessera, the invinoveritas ledger,
and the JIDEC ledger. Tessera and invinoveritas are positive controls and the JIDEC ledger was scored by its own
operator; the rest are independent producers scored by this project, **not confirmed by their vendors**.

## Upstream effects

- **Bifrost** fixed an unauthenticated log delete upstream (maximhq/bifrost PR #7913, from issue #7769) after it was
  reported from a VLC-1 scoring run.
- The OpenShell finding is linked to NVIDIA/OpenShell #3817.
- **agentgateway** closed the report as completed (agentgateway/agentgateway issue #3710): a maintainer
  first explained that hiding the reason from the client is intended and that the internal error
  message probably should not hide it, then on 2026-10-26 marked the issue "fixed by" their pull
  request #2162. Read from the issue thread on 2026-12-05. This project has not re-run the capture
  against a release carrying the fix, so the published score for 1.5.0 stands as it was.

## What this does not show

- No vendor has confirmed a score, and no organisation is known to be relying on a VLC-1 level in a
  procurement or audit.
- Clones, forks and stars are not in the commit history; the repository's Insights page has them.
- The `ledger-capture`, `falco-rekor-capture`, `agent-sdk-capture` and `jidec-n65` commit authors are
  automated capture workflows (`.github/workflows/`), not people, and are not counted above.
