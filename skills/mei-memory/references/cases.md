# Memory Retrieval and Proposal Cases

Inputs are synthetic Markdown/YAML proposals; JSON only exercises legacy compatibility. Actual verification is kept
separate from expected behavior.

## Expected cases

| Case | Preconditions and synthetic input | Invocation and key assertions |
|---|---|---|
| Scoped discovery | Explicit binding for the actual worktree; similarly named unbound or archived note | Search returns bounded metadata and evidence status for allowed matches only, not an index or bodies. Use the selected ID and SHA for a named read. |
| Unconfigured scope | Current worktree has no reviewed binding, even though a shared list exists | Search returns an unconfigured empty result; a named read denies. Never retry with another worktree or the personal library. |
| Changed note | Candidate SHA differs from current canonical bytes | Named read reports that the note changed; search again. A matching SHA does not make a historical claim current. |
| Catalog drift | A generated catalog has a stale description for the same valid ID | Explicit library doctor reports drift without repairing it. A scoped result uses the canonical note rather than the global catalog. |
| Draft and apply | Valid personal note, user-decision source, absent target | `draft` then `preview`; `apply` without `--confirm` is denied, named `--confirm` writes once and returns a receipt. |
| Edited card | Draft card is manually changed after preview | First apply returns `repreview_required`; preview binds the new content hash and clears approval. |
| Old target | Target is changed by another writer after preview | Apply returns `stale`; target bytes are preserved and no last-writer-wins overwrite occurs. |
| Governed target | Legacy JSON compatibility proposal with source locator | Apply returns `requires_curator`; no candidate or canonical file is written by this CLI. |
| Unknown source | Source path is absent, changed or outside the allowed evidence root | Preview lists an unresolved evidence item; it never marks the claim verified. |
| Retry and failure | Applied proposal is retried, or writer fails before readback | Retry is idempotent; failure keeps a receipt state and leaves a failed target unchanged. |

## Run current verification

Run `python -m unittest tests.test_memory_recall tests.test_review_proposals` from the configured checkout;
full repository validation remains the release gate. Record current results,
not a reusable claim that another installation was verified.
