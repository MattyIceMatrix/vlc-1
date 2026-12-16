# A second pen: mirroring the anchors off GitHub

EXT-038's finding 4 said it plainly: one operator holds every pen. The Bitcoin
timestamps (OpenTimestamps on each day's `heads.txt`) already make a quiet
rewrite of history expensive. A mirror of the anchors on a second forge makes
it *visible*: two independently hosted copies of the same append-only history,
where divergence is itself the alarm.

## What runs

`.github/workflows/mirror-anchors.yml` pushes `live-anchors` and `main` to a
repository on another forge after each nightly extras run. Pushes are plain,
never forced; if the mirror has diverged from GitHub the job fails loudly,
because that divergence is exactly what the mirror exists to catch.

The workflow is inert until two repository secrets exist. Without them it
exits 0 with a notice.

## Setup (about five minutes, once)

1. Create an account on the second forge (e.g. gitlab.com) and an empty
   repository there, e.g. `vlc-1-anchors-mirror`. Public, so anyone can
   compare the two histories.
2. Create a token for that repository with write access to its git repo
   (on GitLab: a project access token with the `write_repository` scope).
3. In this GitHub repository's settings, add two Actions secrets:
   - `MIRROR_GIT_URL` — the mirror's https clone URL
   - `MIRROR_GIT_TOKEN` — the token from step 2
4. Run the `mirror-anchors` workflow once by hand (Actions → mirror-anchors →
   Run workflow) and check the mirror shows the same `live-anchors` head.

## What this does and does not prove

A matching mirror shows the anchors history is the same in two places that
don't share an operator login. It does not make the witness key independent
of the operator, and it is not a custody claim: both copies are still
written by this project's automation. Independence improves one hop at a
time — timestamps, then copies, then outside parties holding their own
stamps of the heads (any reader can do that today: `ots stamp` on a day's
`heads.txt` needs no one's permission).
