# Host permissions and retired Mei profiles

Mei retains `mei-maintainer` as its only custom Codex profile. The former
`mei-project`, `mei-personal-memory`, and invocation-local `mei-worker`
profiles are retired; old attachment fields are migration evidence, not active
permission selectors. Explicit continuity saves and lifecycle hooks run with
the current host process's permissions. Mei does not set, elevate, or switch
them automatically.

If the user selects Codex Full Access, it provides broad filesystem and network
access, not filesystem isolation. Never infer a user's default mode from this
reusable Skill. A Skill,
profile name, or environment variable is not a grant or proof of effective
permissions. Current task authorization, privacy, source review, writer
identity, lock/CAS and explicit promotion rules still apply. Other hosts and
managed requirements can impose different limits. Never use an alternate tool
or profile to evade a denial; use the host's user-owned approval or report it.

If an old local note describes a retired profile as current, recheck it against
the actual host and current permissions policy. Do not silently correct a
canonical note; that requires a separately authorized Curator review. Local
decisions, conflicts and evidence belong in local records, not this package.

## Windows split-root startup failure

If an unelevated restricted-token sandbox reports `cannot enforce split
writable root sets directly` before `exec_command` starts, Python and the Mei
entrypoint did not run. A read-only Mei root combined with narrower writable
roots can require host support that this session does not provide. Investigate
the actual host refusal separately from continuity observer/dirty-writer gates;
do not report a failed semantic save when no process started.

The two GUI homes have independent configuration and running processes can
retain old settings. Confirm the actual workspace, CODEX_HOME and effective
permissions for the failing session; a successful command in another chat or
a standalone CLI probe is not acceptance for it. If a user selects Full Access,
verify a fresh session through the host UI and a harmless command. Do not claim
the Skill itself elevated access. Preserve the prior records and report a
formal handoff blocked until the selected writer saves and independently reads
back the requested state.
