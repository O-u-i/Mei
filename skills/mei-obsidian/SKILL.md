---
name: mei-obsidian
description: Operate the configured Mei Obsidian review workbench for capture, proposal cards, previews, explicit apply, rejection, and drift checks.
---

# Mei Obsidian

Resolve the verified Mei checkout and local paths. The configured canonical
`memory_root` is the direct vault (normally `memory/markdown/`), not all of
`memory/` and not the old `obsidian-vault/Mei Memory` projection. Confirm actual
permissions; no Skill or capability flag supplies missing access.

The installed entrypoint defaults to `check-vault`, a read-only canonical and
review-workbench check bound to that checkout. `sync` validates the same direct
root without generating `views/`, a second `index.md`, or a projection manifest.
Explicit legacy projection is compatibility only and cannot target another
canonical root or a nested namespace inside it. Preserve historical files and
report drift rather than overwriting human changes.

Human captures live in the direct root's `inbox/`; proposal cards live in
`review/`. Neither is canonical merely because Obsidian displays it. A named
capture may be imported through repository `sync_obsidian.py import-inbox`
only after explicit personal/privacy review, as a new low-risk note. Existing
notes and governed claims require proposals, not direct capture overwrites.

Use `draft`, `status --proposal-id <id>`, and `preview --proposal-id <id>` through
the shared proposal handler. Inspect the diff, source evidence, current base
hash and content hash. Only explicit approval of that version permits
`apply --proposal-id <id> --confirm`; checkbox state is intent only. Edits or
stale hashes invalidate approval. `reject --proposal-id <id> --reason <reason>`
retains the card/history. Do not directly curate canonical files or write new
ordinary JSON memory. Relationships use reciprocal transaction proposals.

No GUI/plugin is required for CLI memory, proposals or diagnostics. File-level
health, paths.toml and a `.obsidian/` directory do not establish actual app
registration. Use an authorized native control path to open the exact canonical
folder as a vault. Retiring an old vault means reviewing captures/settings and
unregistering active usage, not deleting/moving its directory. Preserve every
old file pending individual review; do not change app registration, host config
or trust merely to make a check pass.

Read [references/cases.md](references/cases.md) for synthetic checks and the
separate real-GUI acceptance gate.
