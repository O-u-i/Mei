# Curator Proposal Cases

Cases use synthetic cards and records; no private session text is included.

## Expected cases

| Case | Preconditions and input | Invocation and key assertions |
|---|---|---|
| Card review | Named card, current source locator, canonical target base hash | `status` then `preview` binds the decision to the displayed version and reports unresolved evidence. |
| Card edit | Card body changes after the first preview | Old decision is invalid; a fresh preview is required before any application. |
| Target conflict | Another writer changes the canonical target | Apply returns stale/conflict and preserves the target; Curator records the conflict instead of overwriting. |
| Governed approval | Unapproved Markdown/YAML proposal with provenance and scope | Curator checks duplicates/conflicts/currentness; only hash-bound explicit human approval applies the named canonical Markdown proposal. |
| Retry | Apply or promotion is interrupted after an atomic writer call | Receipt and hashes make a retry idempotent; no duplicate proposal or trajectory is created. |
| Privacy failure | Synthetic secret pattern or unknown source | Review stops with a bounded reason and does not echo sensitive content. |

## Run current verification

Run `python -m unittest tests.test_complete_continuity tests.test_review_proposals`
from the configured checkout; retain the current results separately.
Actual governed promotion remains an explicit maintainer operation and is not
performed by the proposal CLI.
