---
name: mei-rule-governance
description: Create or revise an agent's global or project instructions and native command policies with clear scope, precedence, and safe boundaries. Use only when the user requests instruction or execution-rule changes; not for ordinary development.
---

# Agent rule governance

## Resolve the actual host

This skill is agent-independent; read `SKILL.md` directly when the host has no skill invocation syntax. Identify the agent, current workspace, selected permission mode, and the exact instruction/configuration files it actually loads. Resolve global and project locations from user-approved configuration or the host's current supported interface; do not assume every agent uses Codex directories or `AGENTS.md`. Inspect only relevant settings, never credential stores or full configuration dumps containing secrets.

Read the current instruction chain and effective tool/filesystem boundaries. Use the host's actual precedence rather than inventing one common order. Keep global instructions short (cross-project bootstrap and universal prohibitions), and project instructions scoped to project architecture and workflow. If a host cannot load separate scopes, present a scoped proposal and state that limitation; do not silently change another host's files.

For Mei context, resolve `mei_root`, consult its registry, and read relevant canonical scope/conflict/provenance fields. Recheck mutable claims. Ordinary project work may save explicitly authorized continuity and one eligible redacted trajectory; memory or Skill changes require their own authorized workflows. Maintenance must meet current Mei policies. Full Access and host-native approval modes are not automatically Curator authorization or filesystem isolation.

## Edit only the requested layer

Before editing, state the affected projects, exact files, precedence, and likely side effects. Preserve unrelated instructions and user boundaries. Documenting behavior is not permission to broaden workspace access, allow an executable prefix, change a permission mode, or edit another repository.

- **Instruction files:** use the format and supported loading mechanism of the actual agent. Verify loading in a fresh session when possible; file-content validation alone does not prove runtime loading.
- **Command policies:** use only the host's supported policy format/interface, and only when command-policy changes were explicitly requested. Inspect matching scopes/prefixes and shell wrappers; add the smallest needed decision. Test matching and nonmatching commands without running dangerous operations. If the host has no verifier, report that gap instead of asserting enforcement.
- **Codex-specific branch:** `.codex/rules/*.rules` and `codex execpolicy check` apply only to a confirmed Codex command-policy task with that CLI available. Use its current supported paths and precedence. Never create these files for another agent or substitute command rules for a filesystem profile.

Keep project agent instructions, local agent configuration, unrelated personal Skills, and equivalent local rule files out of Git using explicit ignore paths. Reusable Mei product Skill source is different: its privacy-reviewed packages and portable manifest belong in Mei Git, synchronized with the configured runtime library through `sync_skills.py`. Never export local paths, user decisions or memory with those packages. Check ignored, tracked, and staged paths separately and inspect staged content. Ignoring a tracked file does not untrack it; report it and wait for explicit reviewed untracking. Do not stage broadly, reset, or rewrite history.

Never batch delete. Delete at most one explicit file path per action when authorized. Leave commits and pushes to the user; after changes provide an English proposed commit message. Memory promotion is not a governance side effect: submit one redacted trajectory only if eligible under the current Mei policy; canonical promotion requires a separate Curator decision.
