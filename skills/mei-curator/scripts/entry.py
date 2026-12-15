"""Thin dispatcher for the existing Mei Curator and proposal review scripts."""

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
    args = sys.argv[1:] or ["status"]
    operation = args[0]
    if operation in {"status", "preview", "apply", "reject"}:
        script = "review_proposals.py"
        forwarded = args + ([] if "--mei-root" in args else ["--mei-root", str(root)])
    elif operation == "worklist":
        script = "review_queue.py"
        forwarded = [*args[1:], "--mei-root", str(root)]
    elif operation == "curator-handoff":
        script = "complete_continuity.py"
        forwarded = ["curator", *args[1:], "--mei-root", str(root)]
    else:
        raise SystemExit(f"unsupported Curator operation: {operation}")
    return subprocess.run([sys.executable, "-X", "utf8", "-B", str(root / "scripts" / script), *forwarded], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
