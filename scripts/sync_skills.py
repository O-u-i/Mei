"""Plan-first, hash-checked sync of reviewed Mei product skills; never delete files."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

from _common import ROOT, check_private_content, validate_schema, version
from check_continuity import _assert_no_reparse, _safe_relative_path
from mei import _bytes, _config, _encoded, _publish


PORTABILITY_PATTERNS = (
    re.compile(r"(?i)\b[a-z]:[\\/]"),
    re.compile(r"\\\\[A-Za-z0-9_.-]+\\"),
    re.compile(r"/(?:home|Users|mnt|media)/[^\s<>\"']+"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest() if raw is not None else None


def manifest(root=ROOT):
    value = json.loads(_bytes(root / "skills/manifest.json"))
    if set(value) != {"schema_version", "skills"} or value["schema_version"] != 1:
        raise ValueError("unsupported skill manifest")
    result, destinations = {}, []
    for item in value["skills"]:
        if set(item) != {"id", "install", "files"}:
            raise ValueError("invalid skill manifest entry")
        skill_id = item["id"]
        if not re.fullmatch(r"mei-[a-z0-9-]+", skill_id) or skill_id in result:
            raise ValueError("invalid or duplicate Mei skill id")
        target = _safe_relative_path(root, item["install"], "skill install")
        if any(target == p or target.is_relative_to(p) or p.is_relative_to(target) for p in destinations):
            raise ValueError("overlapping skill installation paths")
        destinations.append(target)
        files = item["files"]
        if not isinstance(files, list) or "SKILL.md" not in files or len(files) != len(set(files)):
            raise ValueError("invalid skill payload files")
        for name in files:
            _safe_relative_path(root, name, "skill payload")
            if "\\" in name or Path(name).suffix not in {".md", ".py", ".yaml", ".json"}:
                raise ValueError("unreviewed skill payload type")
        result[skill_id] = item
    if not result:
        raise ValueError("empty skill manifest")
    return result


def public_skill_paths(root=ROOT):
    return {f"skills/{skill_id}/{name}" for skill_id, item in manifest(root).items() for name in item["files"]}


def inventory(directory, item):
    _assert_no_reparse(directory)
    files = {}
    if directory.exists():
        for path in sorted(directory.rglob("*")):
            _assert_no_reparse(path)
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                name = path.relative_to(directory).as_posix()
                if name not in item["files"]:
                    raise ValueError(f"{item['id']}: unreviewed payload file: {name}")
                files[name] = _bytes(path)
    return files


def validate_package(files, item):
    if set(files) != set(item["files"]):
        raise ValueError(f"{item['id']}: incomplete source package")
    for name, raw in files.items():
        text = raw.decode("utf-8")
        check_private_content({"text": text})
        if any(pattern.search(text) for pattern in PORTABILITY_PATTERNS):
            raise ValueError(f"{item['id']}/{name}: nonportable path or personal identifier; review locally")
        if name.endswith(".py"):
            compile(text, name, "exec")
        elif name.endswith(".yaml"):
            yaml.safe_load(text)
        elif name.endswith(".json"):
            json.loads(text)
    text = files["SKILL.md"].decode("utf-8")
    # Parse CRLF without rewriting the source bytes; require a closing fence.
    text = text.replace("\r\n", "\n")
    parts = text[4:].split("\n---\n", 1) if text.startswith("---\n") else []
    header = yaml.safe_load(parts[0]) if len(parts) == 2 else None
    if not isinstance(header, dict) or header.get("name") != item["id"]:
        raise ValueError(f"{item['id']}: invalid skill frontmatter/name")
    description = header.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 300:
        raise ValueError(f"{item['id']}: invalid skill description")
    return description


def validate_sources(root=ROOT):
    for skill_id, item in manifest(root).items():
        validate_package(inventory(root / "skills" / skill_id, item), item)


def _plan(root, skill_ids, direction):
    items, config = manifest(root), _config(root)
    skills_root = Path(config["paths"]["skills_root"]).expanduser()
    if not skills_root.is_absolute():
        raise ValueError("skills_root must be absolute")
    _assert_no_reparse(skills_root)
    skills_root = skills_root.resolve()
    if skills_root == root.resolve() or skills_root.is_relative_to(root.resolve()) or root.resolve().is_relative_to(skills_root):
        raise ValueError("installed skills_root must be separate from the Mei checkout")
    state_path, registry_path = root / "local/skill-sync.json", root / "registry/skills.yaml"
    old_state, old_registry = _bytes(state_path), _bytes(registry_path)
    state = json.loads(old_state) if old_state else {"schema_version": 1, "packages": {}}
    if state.get("schema_version") != 1 or not isinstance(state.get("packages"), dict):
        raise ValueError("invalid local skill sync state")
    registry = yaml.safe_load(old_registry) if old_registry else {"version": version(root), "skills": []}
    if not isinstance(registry, dict) or not isinstance(registry.get("skills"), list):
        raise ValueError("invalid local skill registry")
    selected = sorted(skill_ids or items)
    if len(selected) != len(set(selected)) or set(selected) - items.keys():
        raise ValueError("select distinct skills from skills/manifest.json")
    result = {"status": "planned", "direction": direction, "packages": [], "changes": [], "conflicts": [], "applied": False}
    observed, changes, installed_paths = [], [], []
    for skill_id in selected:
        item = items[skill_id]
        configured = config.get("skills", {}).get(skill_id.replace("-", "_"))
        skill_file = Path(configured).expanduser() if configured else skills_root / item["install"] / "SKILL.md"
        if not skill_file.is_absolute():
            raise ValueError(f"{skill_id}: configured installed path must be absolute")
        _assert_no_reparse(skill_file)
        local = skill_file.parent.resolve()
        if skill_file.name != "SKILL.md" or not local.is_relative_to(skills_root) or local == skills_root:
            raise ValueError(f"{skill_id}: installed path escapes skills_root")
        if any(local == p or local.is_relative_to(p) or p.is_relative_to(local) for p in installed_paths):
            raise ValueError("overlapping configured skill installation paths")
        installed_paths.append(local)
        source = root / "skills" / skill_id
        repo_files, local_files = inventory(source, item), inventory(local, item)
        base_entry = state["packages"].get(skill_id)
        if base_entry and base_entry.get("installed_dir") != str(local):
            raise ValueError(f"{skill_id}: sync installation path changed; review local enrollment")
        base = base_entry["files"] if base_entry else {}
        hashes = lambda files: {name: digest(raw) for name, raw in files.items()}
        rh, lh = hashes(repo_files), hashes(local_files)
        observed.append([skill_id, str(local), rh, lh])
        label = "in_sync" if rh == lh else ("repo_changed" if lh == base else "local_changed" if rh == base else "diverged")
        result["packages"].append({"id": skill_id, "status": label})
        if direction is None:
            if repo_files:
                validate_package(repo_files, item)
            continue
        incoming, target = (repo_files, local_files) if direction == "to-local" else (local_files, repo_files)
        description = validate_package(incoming, item)
        for name in sorted(set(repo_files) | set(local_files) | set(base)):
            new, old = incoming.get(name), target.get(name)
            if new == old:
                continue
            if new is None or (name in base and old is None):
                reason = "deletion requires separate single-file review"
            elif base_entry is None and old is not None:
                reason = "different copies without a shared baseline"
            elif base_entry is not None and digest(old) != base.get(name):
                reason = "destination changed since last sync"
            else:
                reason = None
            if reason:
                result["conflicts"].append({"skill": skill_id, "file": name, "reason": reason})
            else:
                dest = (local if direction == "to-local" else source) / name
                changes.append((dest, old, new))
                result["changes"].append({"skill": skill_id, "file": name, "before": digest(old), "after": digest(new)})
        state["packages"][skill_id] = {"installed_dir": str(local), "files": hashes(incoming)}
        entries = [entry for entry in registry["skills"] if entry["id"] == skill_id]
        if len(entries) > 1 or (entries and Path(entries[0]["path"]).resolve() != skill_file.resolve()):
            raise ValueError(f"{skill_id}: registry conflicts with configured installation")
        updated = {"id": skill_id, "path": str(skill_file.resolve()), "status": "active", "description": description.strip()}
        validate_schema(updated, "skill.schema.json", root)
        if entries:
            entries[0].update(updated)
        else:
            registry["skills"].append(updated)
    signature = [digest(_bytes(root / "skills/manifest.json")), digest(_bytes(root / "local/paths.toml")),
                 digest(old_state), digest(old_registry), observed, direction]
    result["plan_sha256"] = digest(_encoded(signature))
    if result["conflicts"]:
        result["status"] = "conflict"
    elif direction is None:
        result["status"] = "in_sync" if all(item["status"] == "in_sync" for item in result["packages"]) else "drift"
    if direction is not None:
        state_bytes = _encoded(state)
        registry_bytes = yaml.safe_dump(registry, allow_unicode=True, sort_keys=False).encode("utf-8")
        if old_registry and yaml.safe_load(old_registry) == registry:
            registry_bytes = old_registry
        changes.extend([(registry_path, old_registry, registry_bytes), (state_path, old_state, state_bytes)])
    return result, changes


def sync_skills(root=ROOT, *, skill_ids=None, direction=None, apply=False, expected_plan=None):
    if direction not in {None, "to-local", "to-repo"} or (apply and direction is None):
        raise ValueError("sync needs an explicit direction")
    result, changes = _plan(root, skill_ids, direction)
    if apply:
        if not expected_plan or expected_plan != result["plan_sha256"]:
            raise ValueError("reviewed plan hash missing or stale; reread the plan")
        if result["conflicts"]:
            raise ValueError("skill sync conflicts; neither copy was overwritten")

        def preflight():
            fresh, _ = _plan(root, skill_ids, direction)
            if fresh["plan_sha256"] != result["plan_sha256"]:
                raise ValueError("skill sync source/configuration drift; reread the plan")

        _publish(root, changes, True, preflight=preflight)
        # Independent full-package readback before claiming synchronization.
        readback, _ = _plan(root, skill_ids, None)
        if any(item["status"] != "in_sync" for item in readback["packages"]):
            raise ValueError("skill sync readback differs; preserve backups and review")
        result.update(status="synced", applied=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", nargs="?", choices=["status", "sync"], default="status")
    parser.add_argument("--mei-root", type=Path, default=ROOT)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--skill", action="append", dest="skill_ids")
    selection.add_argument("--all", action="store_true")
    parser.add_argument("--direction", choices=["to-local", "to-repo"])
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--expect-plan")
    args = parser.parse_args()
    if args.operation == "sync" and (not args.direction or not (args.skill_ids or args.all)):
        parser.error("sync requires --direction and --skill or --all")
    if args.operation == "status" and (args.direction or args.apply or args.expect_plan):
        parser.error("status is read-only")
    try:
        result = sync_skills(args.mei_root.resolve(), skill_ids=args.skill_ids, direction=args.direction,
                             apply=args.apply, expected_plan=args.expect_plan)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result["conflicts"] else 0
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, yaml.YAMLError) as exc:
        print(f"skill sync failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
