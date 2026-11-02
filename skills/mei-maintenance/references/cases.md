# Maintenance Cases

These are bounded synthetic or read-only cases; real profile changes require a
separate human acceptance gate.

## Expected cases

| Case | Preconditions and synthetic input | Invocation and key assertions |
|---|---|---|
| Initialization | Portable `paths.example.toml`, no existing local records | `init_local.py` creates only the selected local configuration and reports paths. |
| Audit | One named installed skill and a proposed directory | `audit_skill.py` reports additions/removals/changes without editing either directory. |
| Product Skill sync | Reviewed package, explicit direction and current plan hash | `sync_skills.py` checks both copies/baseline, preserves backups, updates local registration and independently reads back; conflicts do not overwrite. |
| Permission check | Host-selected permissions for the actual session | Report effective scope and user authorization separately; no trust hash or fallback profile is synthesized. |
| Host evidence migration | Explicit source roots and a reviewed manifest | `migrate_codex_memory.py` preserves source files and records hashes/privacy results; host runtime state is untouched. |
| Registry | Selected canonical Markdown contains a duplicate or invalid graph | Rebuild stops with the exact issue; no record is silently overwritten. |
| Rollback | A failed writer or profile change has named backups | Disable the relevant switch and retain data; remove at most one explicitly named file only if requested. |

## Run current verification

Run `python scripts/validate_repository.py`, `python scripts/check_public_git.py`
and the selected Skill audit/sync tests from the configured checkout. Native
profile, host reload and migration acceptance require separate current evidence.

Knowledge migration separately uses migrate_memory.py plan/migrate/verify/rollback; a real-data plan and execution decision are distinct from host evidence migration and synthetic checks.
