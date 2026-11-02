"""Fail if Git could publish paths outside Mei's reviewed public scaffold."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from sync_skills import public_skill_paths, validate_sources

ROOT = Path(__file__).resolve().parents[1]

PUBLIC_FILES = frozenset(
    {
        ".codex/config.example.toml",
        ".gitignore",
        "README.md",
        "VERSION",
        "LICENSE",
        "THIRD_PARTY_NOTICES.md",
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
        "scripts/light_architecture.mjs",
        "scripts/review_proposals.py",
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
        "tests/test_obsidian.py",
        "tests/test_migrate_codex_memory.py",
        "tests/test_review_proposals.py",
        "tests/test_v2_memory.py",
        "tests/test_continuity_handoff.py",
        "tests/test_mei.py",
        "tests/test_sync_skills.py",
    }
)
SKELETON_PATH = re.compile(r"^(?:memory|skills|trajectories|evals|logs)/(?:[^/]+/)*\.gitkeep$")


def public_path(path: str) -> bool:
    return path in PUBLIC_FILES or path in public_skill_paths(ROOT) or SKELETON_PATH.fullmatch(path) is not None


def git_paths(*args: str) -> set[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z", *args],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    return {item.decode("utf-8") for item in result.stdout.split(b"\0") if item}


def main() -> int:
    try:
        validate_sources(ROOT)
        tracked = git_paths("--cached")
        visible_untracked = git_paths("--others", "--exclude-standard")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"public Git check failed: {exc}", file=sys.stderr)
        return 1

    blocked = sorted(path for path in tracked | visible_untracked if not public_path(path))
    nonempty_placeholders = sorted(
        path
        for path in tracked | visible_untracked
        if SKELETON_PATH.fullmatch(path) and (ROOT / path).is_file() and (ROOT / path).stat().st_size
    )
    if blocked or nonempty_placeholders:
        if blocked:
            print("Paths outside public scaffold:", *blocked, sep="\n- ", file=sys.stderr)
        if nonempty_placeholders:
            print("Nonempty folder placeholders:", *nonempty_placeholders, sep="\n- ", file=sys.stderr)
        return 1

    print(f"public Git paths valid: {len(tracked)} tracked, {len(visible_untracked)} visible untracked")
    print("Skill portability/secret checks passed. Review staged content manually; these checks cannot detect all private text.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
