"""Fail if Git could publish paths outside Mei's reviewed public scaffold."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from check_continuity import ContinuityError, _assert_no_reparse
from sync_skills import public_skill_paths, validate_sources

ROOT = Path(__file__).resolve().parents[1]

PUBLIC_FILES = frozenset(
    {
        ".codex/config.example.toml",
        ".gitignore",
        "README.zh.md",
        "README.md",
        "VERSION",
        "LICENSE",
        "THIRD_PARTY_NOTICES.md",
        "docs/architecture/mei-continuity-handoff.html",
        "docs/architecture/memory-read.architecture.json",
        "docs/architecture/memory-read.html",
        "docs/architecture/memory-read.svg",
        "docs/architecture/memory-promotion.workflow.json",
        "docs/architecture/memory-promotion.html",
        "docs/architecture/memory-promotion.svg",
        "docs/architecture/memory-v2.workflow.json",
        "docs/architecture/memory-v2.workflow.html",
        "docs/architecture/memory-v2.workflow.svg",
        "evals/cases/synthetic-task.json",
        "evals/cases/context-recall.json",
        "local/paths.example.toml",
        "policies/memory-policy.md",
        "policies/permissions-policy.md",
        "policies/promotion-policy.md",
        "policies/skill-policy.md",
        "policies/trajectory-policy.md",
        "registry/memory.example.yaml",
        "registry/projects.example.yaml",
        "registry/skills.example.yaml",
        "requirements.txt",
        "schemas/memory.schema.json",
        "schemas/skill.schema.json",
        "schemas/trajectory.schema.json",
        "schemas/continuity-checkpointer.schema.json",
        "schemas/continuity-index.schema.json",
        "schemas/continuity-project.schema.json",
        "schemas/memory-note.schema.json",
        "schemas/memory-proposal.schema.json",
        "scripts/_common.py",
        "scripts/audit_skill.py",
        "scripts/sync_skills.py",
        "skills/manifest.json",
        "scripts/archive_trajectory.py",
        "scripts/check_public_git.py",
        "scripts/check_continuity.py",
        "scripts/checkpoint_continuity.py",
        "scripts/create_continuity.py",
        "scripts/continuity_adapters.py",
        "scripts/sync_continuity.py",
        "scripts/complete_continuity.py",
        "scripts/memory_markdown.py",
        "scripts/sync_obsidian.py",
        "scripts/check_obsidian.py",
        "scripts/migrate_codex_memory.py",
        "scripts/migrate_memory.py",
        "scripts/relations.py",
        "scripts/memory.py",
        "scripts/memory_recall.py",
        "scripts/light_architecture.mjs",
        "scripts/review_proposals.py",
        "scripts/review_queue.py",
        "scripts/continuity_handoff.py",
        "scripts/mei.py",
        "scripts/init_local.py",
        "scripts/normalize_trajectory.py",
        "scripts/rebuild_registry.py",
        "scripts/validate_repository.py",
        "scripts/validate_trajectory.py",
        "tests/test_v0.py",
        "tests/test_continuity.py",
        "tests/test_checkpoint_continuity.py",
        "tests/test_create_continuity.py",
        "tests/test_adapters.py",
        "tests/test_sync_continuity.py",
        "tests/test_complete_continuity.py",
        "tests/test_memory_markdown.py",
        "tests/test_memory_recall.py",
        "tests/test_obsidian.py",
        "tests/test_migrate_codex_memory.py",
        "tests/test_review_proposals.py",
        "tests/test_review_queue.py",
        "tests/test_v2_memory.py",
        "tests/test_continuity_handoff.py",
        "tests/test_mei.py",
        "tests/test_sync_skills.py",
    }
)
# An empty file can still reveal the private project or episode in its path.
SKELETON_FILES = frozenset(
    f"{folder}/.gitkeep"
    for folder in (
        "evals/cases", "evals/datasets", "evals/reports", "logs",
        "memory/archive", "memory/candidates", "memory/canonical/domain",
        "memory/canonical/preferences", "memory/canonical/procedural",
        "memory/canonical/profile", "memory/episodic", "skills/archive", "skills/candidates",
        "trajectories/archive", "trajectories/inbox", "trajectories/normalized",
        "trajectories/processed", "trajectories/rejected",
    )
)


def public_path(path: str) -> bool:
    return path in PUBLIC_FILES or path in SKELETON_FILES or path in public_skill_paths(ROOT)


def _git(*args: str, stdin: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        input=stdin,
        capture_output=True,
        check=True,
    ).stdout


def _git_records(*args: str):
    return (item.decode("utf-8") for item in _git("ls-files", "-z", *args).split(b"\0") if item)


def _index_entries():
    for entry in _git_records("--stage"):
        metadata, path = entry.split("\t", 1)
        mode, blob, stage = metadata.split()
        yield path, mode, blob, stage


def main() -> int:
    try:
        validate_sources(ROOT)
        index = list(_index_entries())
        tracked = {path for path, _, _, _ in index}
        visible_untracked = set(_git_records("--others", "--exclude-standard"))
        all_paths = tracked | visible_untracked
        # Compute the allowlist once, not one manifest parse per placeholder.
        allowed = PUBLIC_FILES | public_skill_paths(ROOT)
        placeholders = all_paths & SKELETON_FILES
        blocked = sorted(all_paths - allowed - placeholders)
        invalid_modes = {path for path, mode, _, stage in index
                         if stage != "0" or mode not in {"100644", "100755"}}
        # An empty worktree file does not prove that the staged blob is empty.
        # Let the repository's Git choose the SHA-1 or SHA-256 object format.
        empty_blob = _git("hash-object", "--stdin", stdin=b"").decode("ascii").strip() if placeholders & tracked else None
        nonempty = {path for path, _, blob, _ in index if path in placeholders and blob != empty_blob}
        for path in placeholders:
            candidate = ROOT / path
            _assert_no_reparse(candidate)
            if candidate.is_file() and candidate.stat().st_size:
                nonempty.add(path)
    except (OSError, ValueError, ContinuityError, subprocess.CalledProcessError) as exc:
        print(f"public Git check failed: {exc}", file=sys.stderr)
        return 1

    if blocked or invalid_modes or nonempty:
        if blocked:
            print("Paths outside public scaffold:", *blocked, sep="\n- ", file=sys.stderr)
        if invalid_modes:
            print("Non-regular or unresolved Git index entries:", *sorted(invalid_modes), sep="\n- ", file=sys.stderr)
        if nonempty:
            print("Nonempty folder placeholders (index or worktree):", *sorted(nonempty), sep="\n- ", file=sys.stderr)
        return 1

    print(f"public Git paths valid: {len(tracked)} tracked, {len(visible_untracked)} visible untracked")
    print("Skill portability/secret checks passed. Review staged content manually; these checks cannot detect all private text.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
