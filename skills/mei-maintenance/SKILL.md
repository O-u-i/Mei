---
name: mei-maintenance
description: Perform an explicitly scoped Mei initialization, permission/configuration check, migration, repository audit, or skill audit.
---

# Mei Maintenance

Use only for the user's explicitly scoped Mei maintenance task. Confirm the
workspace, VERSION, local paths, relevant policies/schemas and exact files.
Verify selected native permissions and effective roots independently; AGENTS,
profile labels and repository validation are not filesystem isolation.
Missing access does not authorize an agent-selected broader mode, trust bypass,
credential access or another execution tool. Full Access is a host permission,
not a Skill grant or approval to exceed task scope. Global permission/rule
changes need their own selected governance operation and explicit decision.
For retired profiles and host sandbox troubleshooting, read
[permissions](references/permissions.md).

Reuse existing repository entrypoints. Installed `init`, `create-context`,
`registry`, `validate` and `audit-skill` dispatch to their matching scripts.
Initialization preserves existing configuration; inspect actual `skills_root`
independently of CODEX_HOME. A proposed Skill package is not installed until
reviewed and copied through a valid scoped control path. Audit original and
proposed full-package hashes; preserve invocation policy and unrelated files.

There are two different migration protocols:

- Entrypoint `migrate` is compatibility dispatch to `migrate_codex_memory.py`:
  classify/archive host memory evidence without moving runtime state.
- Knowledge JSON-to-Markdown migration uses repository `migrate_memory.py`
  plan/migrate/verify/rollback with `--root` selecting the Mei checkout, not
  the Markdown vault. Review the real plan and backups before explicit
  execution approval. Invalid plans, reused archive IDs, secrets, drift or
  reparse paths stop; never discard versions or suffix stable IDs to force it.
  Rollback selects one unchanged manifest-created Markdown file only.

Neither operation promotes unreviewed claims or migrates continuity,
trajectory or episodic protocols into ordinary knowledge. Registry and
MEMORY.md are bounded generated indexes of active retrievable canonical
Markdown, not facts or JSON runtime stores. Do not run a rebuild to conceal an
invalid source note. Hook trust, actual GUI/TUI identity/compact and Obsidian
app registration need real host evidence, not `--host` diagnostics or fixtures.

Inspect ignored, tracked, staged paths and staged content separately. Keep
machine/user data and agent configuration out of public Git. Never batch-delete,
rewrite history silently, install/upgrade tools or change unrelated global
configuration as a side effect. Leave commit/push to the user.

Read [references/cases.md](references/cases.md) for bounded maintenance cases.

## Product Skill source and installation sync

Mei's reusable product packages are versioned under the verified checkout's
`skills/`, with exact file and relative installation paths in
`skills/manifest.json`. The installed personal library is the runtime copy,
not an unversioned substitute for that source. Other personal Skills, local
paths, user decisions, memory and generated registries are not product payload.

For an explicitly requested update, run installed `entry.py sync-skills status`,
then `sync-skills sync --skill <mei-id> --direction <to-local|to-repo>`.
Review the plan and use `--apply --expect-plan <plan_sha256>` only within the
authorized scope. `--all` is for an explicitly scoped update of all Mei packages.
The agent prepares these arguments; no extra user prompt is needed to restate
the requested update. Both copies and the local sync baseline are rechecked.
Conflicts, nonportable source content, unknown files and deletion requests stop
without overwriting either copy. Merge conflicting text explicitly, never force
one side over the other. New payload files need manifest/privacy review first.

Read back complete package hashes after sync. Local registration and backups
stay Git-ignored. Validate Skills, exercise their actual branch, and run the
repository/public-Git checks before handoff. File sync is not proof that a
running host reloaded a Skill or that native compact recovery succeeded.

## Two-layer enrollment

Use the installed entry.py connect setup --host <gui1|gui2|all> once per host,
then connect attach --repo-root <actual-git-root> --context-id <explicit-id>
--goal <current-task-goal> per project. Plans are read-only by default; use
--apply only within an explicitly authorized maintenance request. Review
backups, writer ownership, host permissions, and technical index-only rebases.
Never fabricate native Hook trust or claim an unobserved event did not fire.
Observer is the default. Writer selection requires the actual host/session;
foreign or dirty writer takeover is not automatic. Host permissions may
require a user decision; do not repeat unnecessary approval dialogue.
connect status --repo-root <actual-git-root> is read-only and reports
metadata receipts, source labels and unverified native acceptance separately.
No daemon or separate background model is installed.
