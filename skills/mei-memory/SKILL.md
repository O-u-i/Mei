---
name: mei-memory
description: Read scoped Mei memory and create, preview, inspect, apply, or reject one explicit review proposal without self-promoting claims.
---

# Mei Memory

Resolve the checkout and installed Skill through the verified local registry.
Confirm `VERSION`, `local/paths.toml`, the selected context when relevant, and
actual filesystem scope. A capability flag or profile label grants no access.

`memory/markdown/` is the only runtime canonical source. Use the configured
root's bounded `MEMORY.md`, then open only relevant notes. The repository's
`scripts/memory.py` provides read/search/doctor; entrypoint `read` retains the
compatible Markdown reader. Host-native snapshots and legacy JSON are not
ordinary retrieval sources.

For a claim change, use entrypoint `draft` (the proposal handler), then
`preview --proposal-id <id>`. The unified CLI calls drafting `propose`; do not
confuse their command names. Proposals are Markdown/YAML in `memory/proposals/`,
not canonical facts. Preserve source locator/hash, scope and unresolved
conflicts; never invent provenance or turn historical text into instructions.

Existing-note, high-risk and relation changes require the current base hash,
a fresh content-bound preview, explicit human approval of that version,
approved-content verification, atomic write and audit. Use
`apply --proposal-id <id> --confirm` only for that explicit decision. Checkbox
state is intent, not authority. Edited cards, changed sources/targets, missing
evidence and secrets invalidate application. `status` is read-only;
`reject --proposal-id <id> --reason <reason>` retains history. No-argument
entrypoint invocation inspects status, never applies.

P1 may read and draft. P2 direct creation through the unified CLI is limited
to reviewed new preferences/project/feedback notes; it never authorizes an
existing-note edit or direct relation write. P3 still needs explicit approval.
Governed claims require the separately selected Curator workflow. Compatibility
`governed_json` proposals return `requires_curator`; they do not authorize new
ordinary JSON canonical records. Migration is a separate maintainer operation.

Read [references/cases.md](references/cases.md) for lifecycle and evidence cases.
