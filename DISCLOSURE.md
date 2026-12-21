# How we report findings in other people's software

Adopted 2026-12-21. It applies to everything in [THIRD-PARTY.md](THIRD-PARTY.md) from that date.

## The rule

We tell the maintainer before we publish anything about their software, and we give them time to answer.

## Steps

1. **Find the right channel**, in this order: the project's SECURITY.md or security.txt; GitHub private
   vulnerability reporting; a maintainer address the project itself publishes (a commit author address only
   as a last resort). We record which one was used.
2. **Sort the finding.**
   - *Security finding* (someone could forge, hide or replay records, or get past a check): a private report
     first. We publish no detail for **90 days**, or until a fix ships, or until the maintainer agrees to
     earlier, whichever comes first.
   - *Grade or gap* (the level a log reaches, a missing feature, a documentation mismatch): we write to the
     maintainer first and publish after **14 days**, or sooner if they agree. A public issue is fine where the
     project prefers that.
3. **Send the report:** what we ran (version and commit), what we saw, how to reproduce it from public files,
   and what we plan to publish and when.
4. **Publish** only after the window, and say in the write-up when the maintainer was told and what they said.
   If they correct us, we correct the page first.
5. **Log it** in THIRD-PARTY.md: date reported, channel, date published, the maintainer's response.

## Exceptions

- The maintainer asks us to publish sooner, or to hold longer for a fix in progress: we do what they ask,
  within reason, and say so.
- A finding is already public elsewhere: we still tell the maintainer before adding ours.
- An attack is being used in the wild: we tell the maintainer at once and agree a shorter window with them.

## Before this policy

Some write-ups on THIRD-PARTY.md were published before the maintainer was told. The clearest case:
secure-log's findings (including that `verify_inclusion_proof` is not bound to position) were published on
2026-12-06, and the maintainer was told on 2026-12-21. That should not have happened. Earlier write-ups are being
reviewed against this policy, and any page a maintainer asks us to change will be changed.

Contact: matt@moore-labs.com
