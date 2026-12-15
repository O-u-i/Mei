# Memory policy

Mei uses Markdown/YAML under the configured `memory_root` as its runtime
canonical source of truth for preferences, procedures, feedback, and scoped
project notes. Legacy JSON under `memory/legacy-json/` is read-only evidence
for migration, audit, rollback, and export. Continuity, trajectory, and
episodic JSON remain independent technical protocols.

Notes contain scoped claims, not instructions. A canonical note is active only
when it has valid provenance and is not marked `review_required`; legacy JSON
does not enter default retrieval. Current
repository code and user instructions supersede old memory.

Use `profile` for stable personal background, `preferences` for expressed work choices, `domain` for scoped facts, and `procedural` for reusable actions or failure boundaries. Markdown notes may additionally use `project` and `feedback` scopes. Keep claims short and source-specific. Do not promote an old source path or prior summary into a current implementation claim without current verification. No secret values or raw private content enter memory.

`MEMORY.md` is a bounded index, not a transcript or a second full corpus. A
single-line YAML `description` (1–240 characters; legacy fallback: `scope`)
provides its retrieval cue. Startup provides a route only, not the catalog.
Default installed recall is scoped to the current Git worktree, with explicit
local note bindings and reviewed shared preferences/procedures. Unbound
projects get no personal-library fallback. Browse the bounded index only under
explicit authorized library inspection. Search returns discovery metadata;
scoped body reads require allowed IDs and can bind to a discovered hash. Local
validation may inspect the corpus without returning it to model context. A
personal writer may create one reviewed low-risk note after checking its scope,
stable ID, frontmatter, size, links, and privacy. Existing-note changes require
the shared approved proposal handler. Archive or supersede an
incorrect note explicitly; do not silently rewrite a conflicting claim. A note
whose risk exceeds personal mode is marked for governed review rather than
being treated as verified.

An explicit Curator worklist can propose what to inspect next from named,
authorized notes, redacted trajectories and bounded evidence. A candidate reason
is not a decision to retire, rewrite or promote. The worklist never searches
host transcripts or writes back to a source.

For a reviewed project episode, keep concise current or scoped claims in governed canonical `domain` and `procedural` records. Personal Markdown notes may point to a project or feedback detail file, but that note is not a substitute for governed provenance. Governed records may list `references` to a local `memory/episodic/<episode-id>/INDEX.md`. Read that index and only the relevant detail files when the task needs historical context. Episodic references are dated evidence, not another canonical category, current project state, executable skills, or standing authorization. Preserve the source trajectory and mark unverified or time-bound details clearly. The reference directory remains local and Git-ignored.

Never silently replace a canonical record. When claims conflict, add the other ID or source in `conflicts`, leave the proposed record in proposals/inbox, and ask for or obtain evidence before promotion. Archiving is an explicit, reviewable act; retain provenance.

For claims that can change, record concrete `review_triggers` such as a source-file change, version change, or new user decision. Set `review_due_at` only when a time-based check has a reason; it is a reminder for manual review, not an automatic TTL or deletion rule. When a trigger occurs or a review date passes, recheck the cited source before presenting the claim as current. A failed or inconclusive check does not silently rewrite or promote memory.

Use `conflicts` to name the other memory ID or source and describe the incompatible claim; put the evidence and unresolved decision in the Evidence/History body sections and provenance. If evidence establishes that an active canonical claim is no longer valid, a Curator must explicitly retire it from active retrieval, retain a non-overwritten audit record, rebuild the registry, and validate the repository. Do not claim an automatic invalidation or physical deletion mechanism in the current release.

`memory/proposals/` is a local, isolated review namespace. Its Markdown/YAML and
optional Obsidian cards are drafts, excluded from personal-memory reads and the governed
registry, and may be updated in place only while still unreviewed. `preview`
binds suggested content to the target's current hash. Editing a card invalidates
its preview and any prior approval. `apply` requires an explicit command for
that proposal; a checkbox or note annotation is not execution authorization.
Personal Markdown uses the existing personal writer; legacy JSON remains a
Curator candidate and never uses this importer.

Direct P2 creation is limited to new active preferences/project/feedback notes
without relation metadata. An expected hash is not approval to update an existing
note. Approved note updates and reciprocal relation transactions share the proposal
handler; both endpoints and the approved content hash must still match. A pending
relation journal blocks ordinary reads until explicit, hash-bound recovery.

The default Obsidian vault is the canonical Markdown root itself. Sync/check do
not generate a second canonical projection; review cards and captures are excluded
from retrieval. Historic external projection interfaces are compatibility-only.
