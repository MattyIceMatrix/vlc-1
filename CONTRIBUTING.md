# Contributing

The most valuable contributions, in order:

### 1. Tell us a clause is wrong

Especially: *"VLC-Lx-y is shaped around your implementation."* Annex C of
`SPEC.md` commits to rewording or dropping any clause where that is true. A
specification is worth something only if parties who compete with its author can
adopt it, so this is not a courtesy — it is the acceptance criterion.

### 2. Write an adapter for a format we got wrong, or have not covered

Adapters are **data**. `conformance.py` never executes anything an adapter
supplies. Copy the closest file in `adapters/`, change the field names, add a
`sources` list pointing at the public documentation you worked from, and add a
shape-accurate sample under `examples/third-party/`.

If a scoring in `THIRD-PARTY.md` is wrong because a field name is wrong, fixing
the adapter *is* the correction, and it is a shorter argument than an email.

### 3. Bring a capture

Every sample in `examples/` except `examples/reference-impl/` is synthetic,
because synthetic logs can be made to sit exactly on a rung. Real captures are
better evidence and worse tests. Both are welcome; label which one you are
bringing.

### 4. Break the self-test

`selftest.sh` asserts in both directions: the worked examples must sit exactly on
their rung, every Annex A mutation must lower the level, and the author's own
pre-fix capture must **still fail** at L2. A patch that makes something pass
which used to fail is suspect until it explains which of those three it changed.

---

## Ground rules

- **No claims about closed products.** `THIRD-PARTY.md` scores only open,
  publicly documented formats. A vendor's marketing page is not a specification
  and we will not score one from it.
- **Say what you verified.** "I read the spec" and "I ran it against a capture"
  are different strengths of claim and the difference should be in the text.
- **Negative controls or it didn't happen.** Any new check must be shown to fail
  when the property it tests is absent.

## Running everything

```sh
./selftest.sh
cd proofs && coqc -q sentinel_completeness.v
```

Questions, or a format you want scored: hello@moore-labs.com

## The review rule for changes (added 2026-12-24)

Most of this repository was written with AI coding tools, and so are most pull requests to it.
That is not a secret and it is not a problem by itself; the self-test and the planted bugs are
what make it safe. What was missing was the rule in writing, so here it is:

- **A security-relevant change is read by a person before it merges.** Security-relevant means
  anything under `conformance.py`, `adapters/`, `registry/live/`, `tools/`, `implement/`,
  `.github/workflows/` or `SPEC.md`: the checker, the things the checker trusts, the jobs that
  anchor evidence, and the rules themselves. The reader is named in the merge (a review, or
  "read by <name>" in the commit message when the author merges their own change).
- **A new check gets a planted bug in the same change.** If a change adds a check, it adds the
  test that fails when the check is broken (a mutant in the self-test, a `--prove` mode, a
  negative control). "Negative controls or it didn't happen" already says this for properties;
  this says it for machinery too, workflows included (`tools/test_workflow_steps.py` is the
  pattern: the step's own text, run against a wrong key).
- **A moved result is a stated result.** If a change moves any published grade, kit answer or
  anchored level, the change says so where the number lives: a corrigendum, a line in
  `regrade/ACCEPTED.jsonl`, or a release note. CI (`implementer-kit`, `regrade-anchored`)
  fails on an unstated move; passing CI by editing a stored result is never the fix.
- **AI-written is the default, not a disclosure.** You need not say a change was written with a
  tool. You do need to have read it, run the self-test, and be able to say what each new line
  is for. A change nobody can explain is not merged, whoever or whatever wrote it.
