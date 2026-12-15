"""Thin entrypoint for Mei memory and proposal commands."""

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
    args = sys.argv[1:] or ["status"]
    operation = args[0]
    if operation in {"read", "search", "doctor"}:
        options = args[1:]
        if any(option.split("=", 1)[0] == "--mei-root" for option in options):
            raise SystemExit("the installed entrypoint already selects the Mei checkout")
        library = "--library" in options
        if library and any(option.split("=", 1)[0] in {"--scoped", "--repo-root"} for option in options):
            raise SystemExit("--library cannot be combined with a project scope")
        options = [option for option in options if option != "--library"]
        script, forwarded = "memory.py", [operation, *options, "--mei-root", str(root)]
        if operation != "doctor" and not library:
            forwarded.append("--scoped")
    elif operation in {"draft", "preview", "status", "apply", "reject"}:
        script, forwarded = "review_proposals.py", args
        if "--mei-root" not in forwarded:
            forwarded += ["--mei-root", str(root)]
    else:
        raise SystemExit(f"unsupported memory operation: {operation}")
    return subprocess.run([sys.executable, "-X", "utf8", "-B", str(root / "scripts" / script), *forwarded], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
