# Obsidian Workbench Cases

Fixtures contain only synthetic notes, source locators, and hashes.

## Expected cases

| Case | Preconditions and input | Invocation and key assertions |
|---|---|---|
| Capture | Human direct-root `inbox/capture.md` with original bytes retained | `check-vault` parses it; no generated view or formal write occurs. |
| Review loop | Generated proposal card and unchanged target | `preview` shows a concrete diff; explicit apply updates only the selected personal note and writes a receipt. |
| Manual drift | User edits a review card or externally changes a canonical target | The next operation reports drift and preserves the edited bytes. |
| Stale evidence | Source hash or target base hash changes | Status lists the unresolved item; apply refuses until a fresh preview. |
| History | Apply, reject, or failure is recorded | Review index links the card and the proposal history contains hashes and reason, never raw transcript text. |
| Projection failure | Explicit legacy projection writer is unavailable or locked | Continuity is independent of the Obsidian operation; direct-root default only validates. |
| Continuity status preview | Explicit repo/context record and current read-only identity | `continuity-status` renders only evidence state and next required action. No vault note, projection, raw project, or registered writer details are emitted. |

## Run current verification

Run `python -m unittest discover -s tests -p "test_obsidian.py"` and
`python -m unittest discover -s tests -p "test_review_proposals.py"` from the
configured checkout; real Obsidian UI Graph/Backlinks acceptance is still a human
gate and is not claimed by file-level tests.

Default check/sync must create no views, second index or manifest. Actual vault registration and old-vault unregistration require native GUI evidence; file checks do not perform them.
