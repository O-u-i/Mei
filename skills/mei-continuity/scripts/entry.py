"""Thin entrypoint for the configured Mei continuity scripts."""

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
    operation = args[0] if args else "check"
    mapping = {
        "save": "continuity_handoff.py",
        "check": "check_continuity.py",
        "create": "create_continuity.py",
        "complete": "complete_continuity.py",
    }
    script = mapping.get(operation)
    if script is None:
        raise SystemExit(f"unsupported continuity operation: {operation}")
    if operation == "save":
        import argparse
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("--repo-root", type=Path)
        selected, _ = parser.parse_known_args(args[1:])
        if selected.repo_root:
            sys.path.insert(0, str(root / "scripts"))
            from continuity_adapters import _attachment
            if _attachment(root, selected.repo_root):
                return subprocess.run([sys.executable, "-X", "utf8", "-B", str(root / "scripts/mei.py"),
                                       "save", *args[1:]], check=False).returncode
    command = [sys.executable, "-X", "utf8", "-B", str(root / "scripts" / script), *args[1:]]
    if script not in {"complete_continuity.py"} and "--mei-root" not in args:
        command.extend(["--mei-root", str(root)])
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
