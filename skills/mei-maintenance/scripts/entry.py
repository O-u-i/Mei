"""Thin entrypoint for explicitly selected Mei maintenance commands."""

from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path


def configured_root() -> Path:
    explicit = os.environ.get("MEI_ROOT")
    if explicit:
        return Path(explicit).expanduser().resolve()
    for directory in Path(__file__).resolve().parents:
        pointer = directory / ".mei-root.json"
        if pointer.is_file():
            import json
            value = json.loads(pointer.read_text(encoding="utf-8"))
            root = Path(value["mei_root"]).expanduser().resolve()
            skills = Path(value["skills_root"]).expanduser().resolve()
            if directory != skills or not Path(__file__).resolve().is_relative_to(skills):
                raise SystemExit("Mei skill pointer scope mismatch")
            with (root / "local/paths.toml").open("rb") as stream:
                configured = tomllib.load(stream)["paths"]
            if Path(configured["mei_root"]).resolve() != root or Path(configured["skills_root"]).resolve() != skills:
                raise SystemExit("Mei skill pointer differs from configured paths")
            return root
    for directory in (Path.cwd(), *Path.cwd().parents):
        config = directory / "local/paths.toml"
        if config.is_file():
            with config.open("rb") as stream:
                root = Path(tomllib.load(stream)["paths"]["mei_root"]).expanduser().resolve()
            if root == directory.resolve():
                return root
    raise SystemExit("Mei is not enrolled; run the configured checkout's scripts/mei.py setup once")

def main() -> int:
    root = configured_root()
    args = sys.argv[1:]
    operation = args[0] if args else "validate"
    mapping = {
        "connect": "mei.py",
        "sync-skills": "sync_skills.py",
        "validate": "validate_repository.py",
        "registry": "rebuild_registry.py",
        "audit-skill": "audit_skill.py",
        "init": "init_local.py",
        "create-context": "create_continuity.py",
        "migrate": "migrate_codex_memory.py",
    }
    script = mapping.get(operation)
    if script is None:
        raise SystemExit(f"unsupported maintenance operation: {operation}")
    forwarded = args[1:]
    if script == "sync_skills.py" and "--mei-root" not in forwarded:
        forwarded = [*forwarded, "--mei-root", str(root)]
    if script in {"validate_repository.py", "rebuild_registry.py"}:
        forwarded = ([str(root), *forwarded] if script == "validate_repository.py" and forwarded and forwarded[0].startswith("-") else forwarded)
    return subprocess.run([sys.executable, "-X", "utf8", "-B", str(root / "scripts" / script), *forwarded], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
