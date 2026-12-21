# v1.2.0 — new log shapes, held-head checks and a low-memory reader

*Paste this as the release body when drafting the `v1.2.0` release (RELEASING.md, "Later releases").
Everything below is on `main` and CI-green. Package `vlc-check` 1.2.0 carries the reference checker at
spec 1.4.20-draft.*

---

**Why this release:** `vlc-check` 1.1.0 carries spec 1.4.9-draft. Eleven spec revisions have landed since
(1.4.10 to 1.4.20-draft). **No normative requirement changed in any of them;** every addition is an opt-in adapter
key, mechanism, form or flag. Two revisions can change a result, each recorded in its SPEC.md history row: 1.4.13 corrected one
check under record binding, and 1.4.15 lets the secure-log capture read L1 on the log alone (L0 before).

## Added since 1.1.0
- **Record-number walk** (1.4.10, EXT-035; scoped by class in 1.4.19, EXT-039): where the adapter declares the
  producer's record number, the L1 walk reads it, so a record removed with the later links re-derived fails
  VLC-L1-1. A removal with the survivors renumbered still passes, and the report says so.
- **Held earlier heads** (1.4.12; entry-number form `HEX#K` in 1.4.16): `--expect-prefix-head HEX[@N|#K]`
  checks a head held independently at an earlier length.
- **Record binding under `sha256-hex-join`** (1.4.13, EXT-037), with one check corrected.
- **New mechanisms:** `sha256-cbor-fields` (1.4.14) with Ed25519 `signed_checkpoint` end markers (1.4.15), and
  `sha256-prev-jcs` (1.4.17, RFC 8785) for the IETF Agent Audit Trail draft.
- **Report v2** (1.4.18, EXT-038, opt-in `--report-v2`): states the level the bytes alone show, what the
  compatibility field carries, and advisories such as unhashed fields of the first record.
- **Low-memory reader** (1.4.20, opt-in `--low-memory`): reads line by line; every level and requirement is
  computed by the same code as the default reader.

## Unchanged
- The self-test's expected grade for every example in this repository still holds (all sections pass).
- The GitHub Action interface (`uses: MattyIceMatrix/vlc-1@v1`) is unchanged.

## Upgrade
`pip install -U vlc-check`. Pinned users can stay on 1.1.0: nothing they rely on changed.
