"""Read, validate, and atomically update Mei's Markdown memory notes."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import uuid
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker

from _common import ROOT, SECRET_PATTERNS, publish_new_file

MEMORY_SCHEMA = "memory-note.schema.json"
INDEX_NAME = "MEMORY.md"
MAX_INDEX_BYTES = 65_536
MAX_INDEX_LINES = 400
MAX_DIGEST_BYTES = 16_384
MAX_NOTE_BYTES = 32_768
MEMORY_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{2,79}$")
LINK_PATTERN = re.compile(r"\[\[([^]|#]+)(?:#[^]|]+)?(?:\|[^]]+)?\]\]")
INDEX_ROW_PATTERN = re.compile(r"^\s*-\s+(\[\[[^\]]+\]\])[ \t]*(.*)$")
GENERATED_INDEX_COMMENT = "<!-- Generated bounded index; detail notes remain the source. -->"
FORBIDDEN_PARTS = {"", ".", ".."}
CATEGORIES = {"profile", "preferences", "domain", "procedural", "project", "feedback"}
LOW_RISK_CATEGORIES = {"preferences", "project", "feedback"}
_RFC3339 = re.compile(
    r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-](?:[01]\d|2[0-3]):[0-5]\d)",
    re.ASCII,
)


class MemoryError(ValueError):
    """A deterministic failure at the Markdown memory boundary."""


def parse_note_datetime(value: str) -> datetime | None:
    """Parse the note schema's timezone-bearing date-time, with no optional extras."""
    if not _RFC3339.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value.upper())
    except ValueError:
        return None


def _is_note_datetime(value: Any) -> bool:
    # The schema handles type/nullability; jsonschema's stock date-time check is optional.
    return not isinstance(value, str) or parse_note_datetime(value) is not None


def resolve_memory_root(mei_root: str | Path = ROOT) -> Path:
    """Resolve the shared personal locator, never the host's native memories."""
    mei = Path(mei_root).expanduser()
    _assert_no_reparse(mei)
    mei = mei.resolve()
    config_path = mei / "local" / "paths.toml"
    paths = {}
    if config_path.exists():
        _assert_no_reparse(config_path)
        try:
            paths = tomllib.loads(config_path.read_text(encoding="utf-8")).get("paths", {})
        except (OSError, ValueError) as exc:
            raise MemoryError("cannot read configured memory locator") from exc
    return _configured_memory_root(mei, paths)


def _configured_memory_root(mei: Path, paths: Any) -> Path:
    if not isinstance(paths, dict) or not isinstance(paths.get("memory_root", ""), str):
        raise MemoryError("invalid configured memory locator")
    root = Path(paths.get("memory_root", mei / "memory" / "markdown")).expanduser()
    if not root.is_absolute():
        raise MemoryError("configured memory_root must be absolute")
    _assert_no_reparse(root)
    if not root.resolve().is_relative_to(mei / "memory" / "markdown"):
        raise MemoryError("configured memory_root must stay in Mei's personal Markdown namespace")
    return root.resolve()


def _memory_root(root: str | Path) -> Path:
    value = Path(root).expanduser()
    _assert_no_reparse(value)
    return value.resolve()


# PyYAML wheels can use libyaml; keep the same safe constructors on pure-Python
# installations as well. The explicit mapping constructor is registered below.
class _UniqueLoader(getattr(yaml, "CSafeLoader", yaml.SafeLoader)):
    pass


def _construct_unique_mapping(loader: _UniqueLoader, node: yaml.nodes.MappingNode, deep: bool = False) -> dict:
    mapping: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise MemoryError("frontmatter keys must be strings")
        if key in mapping:
            raise MemoryError("frontmatter duplicate key")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping)


def _schema(root: Path = ROOT) -> dict:
    try:
        return json.loads((root / "schemas" / MEMORY_SCHEMA).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MemoryError(f"cannot load {MEMORY_SCHEMA}: {exc}") from exc


def _validate_frontmatter(value: dict[str, Any], source: Path, root: Path = ROOT) -> None:
    schemas = [_schema(ROOT)]
    if root.resolve() != ROOT.resolve():
        schemas.append(_schema(root))  # Additional schemas may tighten, never replace, the runtime contract.
    formats = FormatChecker()
    formats.checks("date-time")(_is_note_datetime)
    errors = sorted(
        (error for schema in schemas for error in
         Draft202012Validator(schema, format_checker=formats).iter_errors(value)),
        key=lambda item: str(item.path),
    )
    if errors:
        error = errors[0]
        # A schema violation's message can contain the entire invalid value.
        fields = set(error.absolute_schema_path)
        location = ".".join(str(part) if isinstance(part, int) or part in fields else "<field>"
                            for part in error.path) or "<root>"
        raise MemoryError(f"{source}: {MEMORY_SCHEMA} {location}: {error.validator} constraint failed")


def _assert_private(text: str, source: Path) -> None:
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            raise MemoryError(f"{source}: possible secret or private key")


def _assert_no_reparse(path: Path) -> None:
    try:
        import stat

        absolute = Path(os.path.abspath(path))
        current = Path(absolute.anchor)
        for part in absolute.parts[1:]:
            current /= part
            info = current.lstat()
            if current.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                raise MemoryError(f"{path}: symlink or junction component is not allowed")
    except FileNotFoundError:
        return
    except OSError as exc:
        raise MemoryError(f"{path}: cannot inspect path: {exc}") from exc


def _relative(root: Path, locator: str, label: str) -> Path:
    if not isinstance(locator, str) or not locator:
        raise MemoryError(f"{label}: path must be a non-empty relative path")
    normalized = locator.replace("\\", "/")
    if normalized.startswith("/") or ":" in normalized.split("/", 1)[0]:
        raise MemoryError(f"{label}: absolute path is not allowed")
    parts = normalized.split("/")
    if any(part in FORBIDDEN_PARTS for part in parts):
        raise MemoryError(f"{label}: path contains an unsafe component")
    candidate = root.joinpath(*parts)
    _assert_no_reparse(root)
    _assert_no_reparse(candidate)
    try:
        if not candidate.resolve(strict=False).is_relative_to(root.resolve(strict=False)):
            raise MemoryError(f"{label}: path escapes the memory root")
    except ValueError as exc:
        raise MemoryError(f"{label}: path escapes the memory root") from exc
    return candidate


def _split_note(raw: str, source: Path) -> tuple[dict[str, Any], str]:
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    if not raw.startswith("---\n"):
        raise MemoryError(f"{source}: frontmatter must start with ---")
    marker = raw.find("\n---\n", 4)
    if marker < 0:
        raise MemoryError(f"{source}: frontmatter closing marker is missing")
    try:
        frontmatter = yaml.load(raw[4:marker], Loader=_UniqueLoader)
    except MemoryError as exc:
        raise MemoryError(f"{source}: invalid frontmatter: {exc}") from None
    except (yaml.YAMLError, ValueError, AttributeError, OverflowError, RecursionError) as exc:
        mark = getattr(exc, "problem_mark", None)
        location = f" at line {mark.line + 2}, column {mark.column + 1}" if mark else ""
        raise MemoryError(f"{source}: invalid frontmatter YAML{location}") from None
    if not isinstance(frontmatter, dict):
        raise MemoryError(f"{source}: frontmatter must be a YAML object")
    body = raw[marker + len("\n---\n") :]
    return frontmatter, body


def parse_note(raw: str, source: Path, root: Path = ROOT) -> dict[str, Any]:
    if len(raw.encode("utf-8")) > MAX_NOTE_BYTES:
        raise MemoryError(f"{source}: note exceeds {MAX_NOTE_BYTES} byte hard cap")
    _assert_private(raw, source)
    frontmatter, body = _split_note(raw, source)
    # Compatibility read: v0.1 notes are upgraded in memory with explicit, safe defaults.
    if frontmatter.get("schema_version") == "v0.1.0":
        frontmatter = {
            **frontmatter,
            "schema_version": "v0.2.0",
            "source_format": frontmatter.get("source_format", "markdown"),
            "provenance": frontmatter.get("provenance", []),
            "review_due_at": frontmatter.get("review_due_at"),
            "review_triggers": frontmatter.get("review_triggers", []),
            "references": frontmatter.get("references", []),
            "conflicts": frontmatter.get("conflicts", []),
            "related": frontmatter.get("related", []),
            "relations": frontmatter.get("relations", []),
            "updated_at": frontmatter.get("updated_at", "1970-01-01T00:00:00Z"),
            "migrated_from": frontmatter.get("migrated_from"),
            "migrated_at": frontmatter.get("migrated_at"),
            "review_required": True,
        }
    _validate_frontmatter(frontmatter, source, root)
    note = dict(frontmatter)
    note["body"] = body
    return note


def render_note(note: dict[str, Any], root: Path = ROOT) -> str:
    body = note.get("body")
    if not isinstance(body, str):
        raise MemoryError("note body must be a string")
    frontmatter = {key: value for key, value in note.items() if key != "body"}
    _validate_frontmatter(frontmatter, Path("<note>"), root)
    raw_frontmatter = yaml.safe_dump(frontmatter, allow_unicode=True, sort_keys=False, default_flow_style=False).rstrip()
    raw = f"---\n{raw_frontmatter}\n---\n{body}"
    if len(raw.encode("utf-8")) > MAX_NOTE_BYTES:
        raise MemoryError(f"note exceeds {MAX_NOTE_BYTES} byte hard cap")
    _assert_private(raw, Path("<note>"))
    return raw


def _note_locator(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _validate_note_path(root: Path, path: Path, note: dict[str, Any]) -> None:
    relative = path.relative_to(root)
    if len(relative.parts) != 2 or relative.suffix.casefold() != ".md":
        raise MemoryError(f"{path}: note must be <category>/<memory_id>.md")
    category, filename = relative.parts
    if filename != f"{note['memory_id']}.md" or category != note["category"]:
        raise MemoryError(f"{path}: path does not match note category and memory_id")


def read_note(root: str | Path, locator: str, *, schema_root: str | Path | None = None) -> dict[str, Any]:
    memory_root = _memory_root(root)
    if (memory_root / ".relation-transaction.json").exists():
        raise MemoryError("incomplete relation transaction; explicit recovery is required")
    path = _relative(memory_root, locator, "note")
    if not path.is_file():
        raise MemoryError(f"{path}: note is missing")
    with path.open("rb") as stream:
        raw = stream.read(MAX_NOTE_BYTES + 1).decode("utf-8")
    note = parse_note(raw, path, Path(schema_root or ROOT))
    _validate_note_path(memory_root, path, note)
    note["path"] = _note_locator(memory_root, path)
    note["sha256"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if (memory_root / ".relation-transaction.json").exists():
        raise MemoryError("relation transaction in progress; retry after commit")
    return note


def _link_id(target: str, categories: dict[str, str] | None = None) -> str:
    """Accept legacy IDs or an exact canonical vault path, never a projection."""
    parts = target.strip().split("/")
    memory_id = parts[-1]
    if len(parts) == 2 and memory_id.endswith(".md"):
        memory_id = memory_id[:-3]
    if (len(parts) not in {1, 2} or not MEMORY_ID_PATTERN.fullmatch(memory_id)
            or (len(parts) == 2 and parts[0] not in CATEGORIES)
            or (categories is not None and (memory_id not in categories
                or (len(parts) == 2 and categories[memory_id] != parts[0])))):
        raise MemoryError("unsafe or missing link target")
    return memory_id


def _index_value(raw: bytes, path: Path) -> dict[str, Any]:
    if len(raw) > MAX_INDEX_BYTES:
        raise MemoryError(f"{path}: index exceeds {MAX_INDEX_BYTES} byte hard cap")
    text = raw.decode("utf-8")
    if len(text.splitlines()) > MAX_INDEX_LINES:
        raise MemoryError(f"{path}: index exceeds {MAX_INDEX_LINES} line hard cap")
    _assert_private(text, path)
    ids = []
    for value in LINK_PATTERN.findall(text):
        memory_id = _link_id(value)
        if memory_id not in ids:
            ids.append(memory_id)
    return {"path": INDEX_NAME, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "ids": ids, "text": text}


def read_index(root: str | Path) -> dict[str, Any]:
    memory_root = _memory_root(root)
    path = _relative(memory_root, INDEX_NAME, "index")
    if not path.is_file():
        raise MemoryError(f"{path}: memory index is missing")
    with path.open("rb") as stream:
        return _index_value(stream.read(MAX_INDEX_BYTES + 1), path)


def list_notes(root: str | Path, *, schema_root: str | Path | None = None) -> list[dict[str, Any]]:
    memory_root = _memory_root(root)
    if not memory_root.is_dir():
        raise MemoryError(f"{memory_root}: memory root is missing")
    if (memory_root / ".relation-transaction.json").exists():
        raise MemoryError("incomplete relation transaction; explicit recovery is required")
    notes: list[dict[str, Any]] = []
    for path in sorted(memory_root.glob("*/*.md")):
        if path.parent.name not in CATEGORIES:
            continue  # Proposals, generated views and evidence never become canonical notes.
        notes.append(read_note(memory_root, path.relative_to(memory_root).as_posix(), schema_root=schema_root))
    ids = [note["memory_id"] for note in notes]
    if len(ids) != len(set(ids)):
        raise MemoryError("duplicate memory_id in Markdown notes")
    if (memory_root / ".relation-transaction.json").exists():
        raise MemoryError("relation transaction in progress; retry after commit")
    return notes


def _check_note_relations(notes: list[dict[str, Any]]) -> None:
    from relations import _check_notes

    graph = _check_notes(notes)
    if graph["status"] != "ok":
        raise MemoryError(f"relation graph invalid: {graph['errors']}")


def _active_notes(notes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [note for note in notes if note["status"] == "active" and not note.get("review_required", False)]


def _index_cue(note: dict[str, Any]) -> str:
    return " ".join(note.get("description", note["scope"]).split())


def read_memory(root: str | Path, relevant_ids: set[str] | None = None, *, schema_root: str | Path | None = None) -> dict[str, Any]:
    index = read_index(root)
    memory_root = _memory_root(root)
    if relevant_ids is None:
        all_notes = list_notes(memory_root, schema_root=schema_root)
        _check_note_relations(all_notes)
        # Notes awaiting provenance review are evidence, not default context.
        notes = _active_notes(all_notes)
    else:
        notes = []
        for memory_id in sorted(relevant_ids):
            if not MEMORY_ID_PATTERN.fullmatch(memory_id):
                raise MemoryError(f"invalid relevant memory_id: {memory_id}")
            matches = [path for path in memory_root.glob(f"*/{memory_id}.md") if path.parent.name in CATEGORIES]
            if len(matches) != 1:
                raise MemoryError(f"memory index target is missing or duplicated: {memory_id}")
            note = read_note(memory_root, matches[0].relative_to(memory_root).as_posix(), schema_root=schema_root)
            if note["status"] != "active" or note.get("review_required"):
                raise MemoryError(f"{memory_id}: note is not available for active retrieval")
            notes.append(note)
    return {"index": index, "notes": notes}


def _checked_index(root: str | Path, *, schema_root: str | Path | None = None) -> tuple[dict[str, Any], int, int]:
    index = read_index(root)
    all_notes = list_notes(root, schema_root=schema_root)
    _check_note_relations(all_notes)
    active = {note["memory_id"]: note for note in _active_notes(all_notes)}
    missing = [memory_id for memory_id in index["ids"] if memory_id not in active]
    if missing:
        raise MemoryError(f"memory index points to missing notes: {', '.join(missing)}")
    if set(active) - set(index["ids"]):
        raise MemoryError("active notes are missing from the memory index")
    categories = {memory_id: note["category"] for memory_id, note in active.items()}
    for target in LINK_PATTERN.findall(index["text"]):
        _link_id(target, categories)
    text = index["text"].replace("\r\n", "\n").replace("\r", "\n")
    if GENERATED_INDEX_COMMENT in text:
        if text != _index_bytes(all_notes).decode("utf-8"):
            raise MemoryError("generated memory index differs from current canonical descriptions or layout; review before rebuilding")
    else:
        # Old ID-only indexes and initialized empty vaults remain readable.
        # A legacy row that does present a retrieval cue must still agree.
        for line in text.splitlines():
            row = INDEX_ROW_PATTERN.fullmatch(line)
            if row and row[2].strip():
                target = LINK_PATTERN.fullmatch(row[1])
                if target and " ".join(row[2].split()) != _index_cue(active[_link_id(target[1], categories)]):
                    raise MemoryError("memory index description differs from its canonical note")
    targets = set()
    for note in active.values():
        body_links = set(LINK_PATTERN.findall(note["body"]))
        relationships = set(note.get("relationships", []))
        for target in body_links | relationships:
            targets.add(_link_id(target, categories))
    return index, len(active), len(targets)


def doctor(root: str | Path, *, schema_root: str | Path | None = None) -> dict[str, Any]:
    try:
        index, count, linked_targets = _checked_index(root, schema_root=schema_root)
        return {
            "status": "ok",
            "index": {key: value for key, value in index.items() if key != "text"},
            "notes": count,
            "linked_targets": linked_targets,
        }
    except (MemoryError, OSError, UnicodeError) as exc:
        return {"status": "invalid", "error": str(exc)}


def _atomic_write(path: Path, raw: bytes, *, create_only: bool = False) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if create_only:
            publish_new_file(temporary, path)
        else:
            os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def rebuild_index(root: str | Path) -> bytes:
    """Explicit maintainer rebuild; ordinary reads never rewrite derived data."""
    memory_root = _memory_root(root)
    raw = _index_bytes(list_notes(memory_root))
    path = _relative(memory_root, INDEX_NAME, "index")
    _index_value(raw, path)
    if not path.exists() or path.read_bytes() != raw:
        _atomic_write(path, raw)
    return raw


def _index_bytes(notes: list[dict[str, Any]]) -> bytes:
    active = _active_notes(notes)
    lines = ["# Mei Memory", "", GENERATED_INDEX_COMMENT, ""]
    for category in sorted({item["category"] for item in active}):
        lines.extend([f"## {category}", ""])
        for item in sorted(active, key=lambda value: value["memory_id"]):
            if item["category"] == category:
                lines.append(f"- [[{category}/{item['memory_id']}|{item['memory_id']}]] {_index_cue(item)}")
        lines.append("")
    return ("\n".join(lines) + "\n").encode("utf-8")


def write_note(
    root: str | Path,
    locator: str,
    content: str,
    *,
    expected_sha256: str | None = None,
    schema_root: str | Path | None = None,
    approved_content_sha256: str | None = None,
) -> dict[str, Any]:
    memory_root = _memory_root(root)
    path = _relative(memory_root, locator, "note")
    note = parse_note(content, path, Path(schema_root or ROOT))
    if note.get("review_required"):
        raise MemoryError("governed review required; personal writer cannot promote this note")
    _validate_note_path(memory_root, path, note)
    path.parent.mkdir(parents=True, exist_ok=True)
    from checkpoint_continuity import _LockTimeout, _context_lock

    raw = content.encode("utf-8")
    approved = approved_content_sha256 is not None
    if approved and approved_content_sha256 != hashlib.sha256(raw).hexdigest():
        raise MemoryError("approved content hash does not match the proposed note")
    try:
        with _context_lock(memory_root, 5.0):
            index_path = _relative(memory_root, INDEX_NAME, "index")
            previous_index = index_path.read_bytes()
            read_index(memory_root)
            current = path.read_bytes() if path.exists() else None
            current_sha256 = hashlib.sha256(current).hexdigest() if current is not None else None
            if (expected_sha256 is not None or approved) and current_sha256 != expected_sha256:
                raise MemoryError(f"{path}: stale note hash; reread before writing")
            notes = list_notes(memory_root, schema_root=schema_root)
            if any(item["memory_id"] == note["memory_id"] and item["path"] != locator.replace("\\", "/") for item in notes):
                raise MemoryError("duplicate memory_id in another category")
            if not approved and (current is not None or note["category"] not in LOW_RISK_CATEGORIES
                                 or note["status"] != "active" or note.get("related")
                                 or note.get("relationships") or note.get("relations")):
                raise MemoryError("explicit approved proposal is required for existing/high-risk notes or relations")
            previous_note = parse_note(current.decode("utf-8"), path, Path(schema_root or ROOT)) if current else {}
            if approved and any(note.get(key, []) != previous_note.get(key, []) for key in ("related", "relationships", "relations")):
                raise MemoryError("relation changes require an approved reciprocal relation proposal")
            notes = [item for item in notes if item["memory_id"] != note["memory_id"]] + [note]
            active = [item for item in notes if item["status"] == "active" and not item.get("review_required")]
            categories = {item["memory_id"]: item["category"] for item in active}
            for item in active:
                for target in set(LINK_PATTERN.findall(item["body"])) | set(item.get("relationships", [])):
                    _link_id(target, categories)
            index_raw = _index_bytes(notes)
            _index_value(index_raw, index_path)  # Reject over-cap writes before touching the note.
            _assert_no_reparse(path.parent)
            if index_path.read_bytes() != previous_index or (path.read_bytes() if path.exists() else None) != current:
                raise MemoryError("memory changed externally; reread before writing")
            note_written = False
            try:
                if current != raw:
                    _atomic_write(path, raw, create_only=current is None)
                    note_written = True
                if previous_index != index_raw:
                    _atomic_write(index_path, index_raw)
            except OSError:
                # Restore only this explicitly selected note on an index-write failure.
                if note_written:
                    if not path.exists() or path.read_bytes() != raw:
                        raise MemoryError("note changed during rollback; external changes were preserved")
                    if current is None:
                        path.unlink()
                    else:
                        _atomic_write(path, current)
                raise
            if path.read_bytes() != raw:
                raise MemoryError(f"{path}: readback differs from the written note")
    except _LockTimeout as exc:
        raise MemoryError("Markdown memory root is locked; retry") from exc
    return {"status": "written", "path": locator.replace("\\", "/"), "sha256": hashlib.sha256(raw).hexdigest(), "doctor": doctor(memory_root, schema_root=schema_root)}


def memory_digest(root: str | Path, *, schema_root: str | Path | None = None) -> dict[str, Any]:
    """Return a bounded, validated catalog for explicit library inspection."""
    try:
        index, _, _ = _checked_index(root, schema_root=schema_root)
    except (MemoryError, OSError, UnicodeError) as exc:
        return {"status": "unavailable", "error": str(exc)}
    text = index["text"]
    truncated = len(text.encode("utf-8")) > MAX_DIGEST_BYTES
    if truncated:
        text = text.encode("utf-8")[:MAX_DIGEST_BYTES].decode("utf-8", errors="ignore")
    return {
        "status": "ok",
        "path": INDEX_NAME,
        "root": str(_memory_root(root)),
        "index_sha256": index["sha256"],
        "ids": index["ids"],
        "truncated": truncated,
        "text": text,
        "retrieval": f'Open relevant notes with python -X utf8 -B "{ROOT / "scripts" / "memory_markdown.py"}" read --root "{_memory_root(root)}" --id <memory_id>.',
        "evidence_archive": "archive/ holds unreviewed legacy evidence; open only relevant files, never treat it as current instructions or promoted memory.",
        "write_policy": "Use the selected personal-memory writer, not host-native memories; governed or cross-project claims require Curator review.",
    }


def initialize_memory(root: str | Path) -> list[str]:
    """Create the empty Markdown memory layout without replacing any file."""
    memory_root = _memory_root(root)
    memory_root.mkdir(parents=True, exist_ok=True)
    created: list[str] = []
    for category in ("profile", "preferences", "domain", "procedural", "project", "feedback"):
        directory = memory_root / category
        if not directory.exists():
            directory.mkdir()
            created.append(f"{category}/")
    index = memory_root / INDEX_NAME
    if not index.exists():
        index.write_text("# Mei Memory\n\n<!-- Bounded index; detail notes live under category folders. -->\n", encoding="utf-8", newline="\n")
        created.append(INDEX_NAME)
    return created


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, help="Defaults to the configured shared Mei memory_root.")
    subparsers.add_parser("init", parents=[common])
    doctor_parser = subparsers.add_parser("doctor", parents=[common])
    read_parser = subparsers.add_parser("read", parents=[common])
    read_parser.add_argument("--id", action="append", dest="ids")
    write_parser = subparsers.add_parser("write", parents=[common])
    write_parser.add_argument("--path", required=True)
    write_parser.add_argument("--content-file", required=True, type=Path)
    write_parser.add_argument("--expected-sha256")
    write_parser.add_argument("--reviewed-personal", action="store_true", help="Confirm low-risk personal scope and privacy review; not governed promotion.")
    args = parser.parse_args()
    try:
        args.root = args.root or resolve_memory_root()
        if args.command == "init":
            result = {"status": "initialized", "created": initialize_memory(args.root)}
        elif args.command == "doctor":
            result = doctor(args.root)
        elif args.command == "read":
            if args.ids:
                result = read_memory(args.root, set(args.ids))
                result["notes"] = [{key: value for key, value in note.items() if key != "sha256"} for note in result["notes"]]
            else:
                result = memory_digest(args.root)
        else:
            if not args.reviewed_personal:
                raise MemoryError("explicit --reviewed-personal confirmation is required")
            result = write_note(args.root, args.path, args.content_file.read_text(encoding="utf-8"), expected_sha256=args.expected_sha256)
    except (MemoryError, OSError, UnicodeError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") not in {"invalid", "error", "unavailable"} else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
