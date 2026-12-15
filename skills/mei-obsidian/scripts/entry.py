"""Thin entrypoint for configured Mei Obsidian operations."""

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
    for directory in (Path.cwd(), *Path.cwd().parents):
        config = directory / "local" / "paths.toml"
        if config.is_file():
            with config.open("rb") as stream:
                root = Path(tomllib.load(stream)["paths"]["mei_root"]).expanduser().resolve()
            if root == directory.resolve():
                return root
    raise SystemExit("Mei local/paths.toml was not found in the current workspace")


def main() -> int:
    root = configured_root()
    args = sys.argv[1:] or ["check-vault"]
    operation = args[0]
    if operation in {"draft", "preview", "status", "apply", "reject"}:
        script = "review_proposals.py"
        forwarded = args + ([] if "--mei-root" in args else ["--mei-root", str(root)])
    elif operation == "continuity-status":
        script = "sync_obsidian.py"
        forwarded = [*args, "--mei-root", str(root)]
    elif operation in {"sync", "check-vault"}:
        script = "check_obsidian.py" if operation == "check-vault" else "sync_obsidian.py"
        forwarded = args[1:] if operation == "check-vault" else args
        if operation == "check-vault" and "--mei-root" not in forwarded:
            forwarded += ["--mei-root", str(root)]
        if "--memory-root" not in forwarded:
            with (root / "local" / "paths.toml").open("rb") as stream:
                memory_root = tomllib.load(stream)["paths"]["memory_root"]
            forwarded += ["--memory-root", memory_root]
    else:
        raise SystemExit(f"unsupported Obsidian operation: {operation}")
    return subprocess.run([sys.executable, "-X", "utf8", "-B", str(root / "scripts" / script), *forwarded], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
