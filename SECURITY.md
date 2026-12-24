# Security policy

*Added 2026-12-24. This is the file scanners and GitHub's security tab look for; the policy it
points at has been in force since 2026-12-21.*

## Reporting a problem in this project

If you find a way to make the checker pass a log it should fail, to forge, hide or replay a record
that the levels claim to detect, to move a published grade, or to get past a check in the live
estate's public endpoints, please tell us privately first:

- GitHub private vulnerability reporting on this repository, if it is enabled for you; otherwise
- **hello@moore-labs.com**, subject line starting `[security]`.

Say what you ran (version and commit), what you saw, and how to reproduce it from public files.
You will get an answer within seven days. We publish nothing about a security finding for 90 days,
or until a fix ships, or until you agree to earlier, whichever comes first; a finding that is a grade
or a documentation gap rather than a security problem is handled in the open after 14 days. The same
rules we hold ourselves to when we report on other people's software are in
[DISCLOSURE.md](DISCLOSURE.md); a finding you make is logged in
[FINDINGS-EXTERNAL.md](FINDINGS-EXTERNAL.md) with your name if you want it there, and a wrong claim
of ours is corrected by a numbered corrigendum.

## What is in scope

- `conformance.py`, the adapters, the tools, the implementer kit and the workflows in this repository.
- The `vlc-check` package on PyPI.
- The public endpoints of the live estate (the VLC-1 site, the witness exports, the Bot Gate) as
  listed in `README.md`. Please do not flood them; the front-door defence will refuse you and record it.

## What is out of scope

- The third-party systems graded in `THIRD-PARTY.md`: report those to their maintainers (that is what
  `DISCLOSURE.md` is for), and tell us if you like.
- The private gateway code, which is not in this repository.

## Supported versions

The current `main` and the latest `vlc-check` release on PyPI. Older releases are not patched; the
fix lands on `main` and in the next release, with a corrigendum if a published result moves.

## What we will never ask of you

No non-disclosure agreement, no form, no account. If you would rather stay anonymous, say so and we
will log the finding without a name.
