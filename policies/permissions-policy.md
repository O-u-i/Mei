# Permissions policy

Ordinary project work may read Mei, save an explicitly authorized continuity handoff through its entrypoint, and create one eligible redacted trajectory. It does not curate canonical memory, registries, policies or personal Skills. Reviewed low-risk personal memory creation and approved existing-note changes use their explicit workflows; the CLI's review, base-hash and content-bound approval checks still apply.

Continuity enrollment binds one explicit repo/context and host/session writer in
Mei's local attachment. Saves and hooks use the host process's existing permissions;
Mei creates no worker permission profile and does not request or change permissions.
Old attachment profile fields remain compatibility data. Writer identity, locks,
CAS, validation and explicit clean-state takeover remain required.
Explicit creation/index rebase is a maintainer operation with technical backups.
User-level hook discovery and trust remain native user actions; never synthesize
trust hashes or use a trust-bypass flag as acceptance.
Legacy unenrolled lifecycle writes require an explicitly matching thread ID;
an old profile label alone never enables them.

The default Obsidian vault is `memory/markdown` itself. Direct-root sync and
drift checks are read-only: they never generate a second note projection or
need a projection writer. Automatic external projection is retired; external
projections use the explicit Obsidian sync entrypoint. The old
`mei-obsidian-projection` and `mei-continuity-writer` menu profiles are no longer
required. An environment-variable profile name is not proof of authorization.
Personal semantic writes and governed promotion are never automatic hook work.

`mei-maintainer` is the only custom Mei profile retained for scoped maintenance. The user may select the host's Full Access mode for ordinary work; it grants broad filesystem and network capabilities, not permission to ignore the user, proposal approval, writer ownership or CAS. Skills and instructions are behavioral controls, not filesystem isolation. A denied operation stops; any permission change or approval belongs to the user and host.

The installed personal skills directory is independent of `codex_home`; record its machine-specific location as `skills_root` in Git-ignored `local/paths.toml` and the local skill registry. The repository validator checks that active skill pointers resolve under the configured `skills_root`, not that it equals `codex_home/skills`. GUI1 and GUI2 may use different host homes and memory-source paths, but both resolve the same Mei `memory_root` and continuity root.

`codex_home_gui1` and `codex_home_gui2` are host-owned runtime roots. Authentication,
capability tokens, configuration, active SQLite databases, locks, sessions,
caches, plugins, and attachments remain there. A memory migration may read
classified Markdown source files through `codex_memory_source_gui1` and
`codex_memory_source_gui2`, but it does not move or rewrite either host home.
The previous `gui` and `tui` labels remain valid for historical evidence and
compatibility readers; current local bindings identify GUI1 and GUI2 explicitly.

These are Codex command/filesystem boundaries. Verify each host's effective boundaries separately before assuming equivalent enforcement. Approvals, prompts, browser/connectors, and escalated operations have separate controls. `AGENTS.md` and session naming are behavior guidance, not filesystem isolation. Select the intended Codex mode explicitly, confirm the workspace and paths in a fresh session, and describe only enforcement that has been verified. Keep machine-specific verification evidence local.

Machine-specific roots and migration state belong in Git-ignored `local/paths.toml` and `local/pi-permissions-migration.md`. Follow the repository rule against batch deletion; remove only one explicit file per action when necessary.

Continuity hooks write only technical lifecycle state in the selected context;
they never write semantic memory or proposals. Optional memory drafts remain
an explicit handoff operation with separately authorized proposal access, not
a profile created by setup or attach.
