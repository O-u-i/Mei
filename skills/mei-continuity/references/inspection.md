# Inspect and verify a selected handoff

Read this once when resolving the installed command or diagnosing genuine
readback drift. Inspection never enrolls a writer, creates a context or
changes permissions.

## Resolve the installed entry and Python

Resolve `scripts/entry.py` relative to the directory containing **this
`SKILL.md`**, then retain its absolute path as `<ContinuityEntry>`. It is not
`<Mei>/scripts/entry.py` or a script in the current project. The installed
`.mei-root.json` pointer lives at the configured skills root, not necessarily
beside this skill. Verify it against Mei `local/paths.toml` and `VERSION`.
Do not create a repository-local shim or infer a broken installation from a
missing guessed entrypoint or permission-profile file.

Before the first check, verify a candidate Python 3.11+ runtime:

```text
python -X utf8 -B -c "import sys; print(sys.executable); import tomllib, yaml, jsonschema"
```

Only after all imports succeed, retain the printed absolute executable as
`<Python>` and use that same interpreter for every entrypoint command below
and in the handoff reference. In PowerShell, invoke a quoted executable with
`&`. `python` and `py` can select different environments; neither a different
launcher nor a permission mode installs the required dependencies for you.
On import failure, report the actual interpreter and missing dependency;
check an already available runtime before proposing any installation. Do not
automatically install packages, change permissions, or bypass the entrypoint.

An unselected context is an enrollment/selection state, not evidence of a
broken installation. Do not guess or create a context to clear it. Authorized
project work may continue without claiming continuity recovery.

## Host rejects the command before startup

If Windows reports `cannot enforce split writable root sets directly` before
startup, the entrypoint did not run. This was observed with an unelevated
sandbox and a split-root project profile, not with a Mei save. Verify the
actual session's workspace and host permissions; another chat's successful
command does not establish this session's state. The user can choose a host
permission mode or approve a specific retry where supported. Full Access is
broad filesystem/network access, not a Skill capability or proof of ownership.
Do not change host configuration, impersonate a writer, or claim a save ran.
See `mei-maintenance/references/permissions.md` for the profile distinction.

## Read back the exact selected snapshot

Use `<Python> -X utf8 -B <ContinuityEntry> check --repo-root <actual-git-root>
--context-id <explicit-context> --selected-only`. After a SessionStart recovery cue (including
`source=compact`), run this before relying on a saved task. Compare the
cue's exact repo/context, project and index hashes and synced generation;
recheck generation and status. An advancing lifecycle generation is not a
semantic save. On drift inspect read-only; do not overwrite newer data.
On a cold thread, a recognized older handoff is still only an available record.

To check a cue mechanically, add `--expect-repo-id <id>
--expect-project-sha256 <hash> --expect-index-sha256 <hash>
--expect-synced-generation <integer> --expect-generation <integer>` using the
cue's values, not values from the fresh result. Exit 2 indicates drift or
invalid stored integrity; inspect the structured `readback` result.

Use `handoff.required_action` and `recovery_action` for the next allowed
workflow, not as authorization. Distinguish three facts:

- **Saved record integrity:** a matching readback says which saved version
  survived, not whether its historical claims remain true.
- **Progress coverage:** check actual files/diff and the relevant artifact or
  test result. If an external effect might have happened without confirmation,
  check its outcome read-only before retrying; do not replay it based on a note.
- **Write eligibility:** the actual enrolled writer and current state determine
  eligibility. A matching hash and Full Access do not authorize a save.

No selected context, unavailable Hook, foreign session or recovery debt need not
block separately authorized work. Inspect only the requested scope, report an
unresolved gap once, and do not resume mutations from the saved goal unless
the current user requests them. `PostCompact` is only an adapter diagnostic;
`SessionStart(source=compact)` supplies the new model cue. Neither is a
semantic readback or a guarantee about unsaved progress.
