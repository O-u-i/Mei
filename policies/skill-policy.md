# Skill policy

## Product source and private runtime installation

Mei's reusable product Skills are part of the product: checked-in `skills/<mei-id>/`
contains their complete reviewed packages, and `skills/manifest.json` registers
each ID, portable relative installation path and exact payload files. This
includes continuity, memory, Curator, Obsidian, maintenance, rule governance and
the Skill router. These sources must not exist only in one machine's library.

The active runtime copies live under the configured personal `skills_root`,
independent of `CODEX_HOME`. Git-ignored `local/paths.toml` and
`registry/skills.yaml` locate those copies. This local registry is not a
replacement for product source. Other personal/third-party Skills, optional
personal group guides, machine paths, user choices, memory, captures, receipts,
sync baselines and backups remain private. `skills/candidates` and
`skills/archive` are local review artifacts, never active or public packages.

Use a skill for a repeatable workflow that changes an agent's decisions. Keep `name` and `description` discriminating, scope instructions to the trigger, and put background details in optional references. A prior memory record is evidence for a proposed skill, not proof that the workflow works. Promotion requires explicit maintainer work, format validation, and a realistic behavior check. No automatic skill mining in the current release.

The product Skills are thin installed entry points over the checked-in Mei
scripts. Automatic discovery selects a
skill but does not grant host permissions, approve a proposal, promote a
candidate, or change host configuration. Curator remains a separately invoked
maintenance workflow and binds any application to the exact reviewed
proposal version and target hash.

## Review and synchronize updates

Review each named package within an explicitly scoped maintainer task. Read its
installed copy, source evidence and complete proposed directory; preserve
unrelated files and invocation policy. Check upstream version/license before
adopting third-party changes. `audit_skill.py <skill-id> --proposed-dir <directory>`
remains a read-only comparison, not an installer.

Product updates must reconcile both source and runtime copies through
`sync_skills.py`: `to-local` installs reviewed repository changes; `to-repo`
imports reviewed portable runtime changes. Default plans are read-only. Apply
requires the reviewed `plan_sha256`, then rechecks both copies/configuration
under the shared maintenance lock, backs up replaced bytes, atomically publishes
each named file, updates only selected local registry entries and reads back
complete package hashes. The local baseline detects wrong-direction and
two-sided edits. Unknown payload files require an explicit manifest/privacy
review; conflicting versions require a reviewed merge, not a force flag.
Deletion is never propagated automatically; remove only one explicitly named
file per separately reviewed action. Cross-file publication is not transactional:
preserve backups and baseline after interruption, reread and review a fresh plan.

Validate format and actual behavior, not just matching prose. After enrollment,
repository validation rejects source/runtime drift. Public-Git validation checks
the exact manifest file allowlist and detects common secrets, identifiers and
machine paths in product packages; manual privacy review is still required.
Skill selection and routine readback do not need a second user prompt to restate
the requested scope. Live recovery, memory promotion and host permission changes
remain separate explicitly authorized operations. Record actual verification
and unresolved native-host acceptance separately; never publish local evidence
as reusable Skill instructions.
