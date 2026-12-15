"""Opt-in project recall over reviewed canonical note locators."""

from __future__ import annotations

import re
import subprocess
import tomllib
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path
from typing import Any

from check_continuity import REPO_ID_PATTERN, ContinuityError, repo_id_for
from memory_markdown import (
    CATEGORIES, MEMORY_ID_PATTERN, MemoryError, _assert_no_reparse, _configured_memory_root,
    parse_note_datetime, read_note,
)

MAX_CONFIG_BYTES = 262_144
MAX_BOUND_NOTES = 64
MAX_RESULTS = 10
MAX_QUERY_CHARS = 256
SHARED_CATEGORIES = {"preferences", "procedural"}
STOP_WORDS = {
    "a", "an", "and", "are", "for", "how", "in", "is", "it", "of", "on", "or", "the", "to",
    "was", "what", "when", "which", "with", "you", "一下", "一个", "什么", "可以", "如何", "怎么",
    "是否", "这个", "那个", "哪些", "需要", "请问", "的是", "的吗",
}
UNAVAILABLE = "one or more requested notes are not available in the selected project scope"


@dataclass(frozen=True)
class _Scope:
    memory_root: Path
    config_path: Path
    config_raw: bytes | None
    bindings: dict[str, str] | None
    shared: frozenset[str]

    def check_unchanged(self) -> None:
        if _config_bytes(self.config_path) != self.config_raw:
            raise MemoryError("recall policy changed; retry after it is reviewed")
        if self.bindings and (self.memory_root / ".relation-transaction.json").exists():
            raise MemoryError("incomplete relation transaction; explicit recovery is required")


def _workspace_repo(repo_root: str | Path | None) -> Path:
    try:
        cwd = Path.cwd()
        git = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(cwd), "rev-parse", "--show-toplevel"],
            capture_output=True, encoding="utf-8", timeout=5, check=True,
        )
        actual = Path(git.stdout.strip())
        _assert_no_reparse(actual)
        if not actual.is_absolute() or not cwd.resolve().is_relative_to(actual.resolve()):
            raise MemoryError("scoped recall requires the current Git worktree")
        if repo_root is not None:
            supplied = Path(repo_root).expanduser()
            _assert_no_reparse(supplied)
            if supplied.resolve() != actual.resolve():
                raise MemoryError("requested repo root differs from the current Git worktree")
        return actual.resolve()
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise MemoryError("scoped recall requires the current Git worktree") from exc


def _config_bytes(path: Path) -> bytes | None:
    _assert_no_reparse(path)
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_CONFIG_BYTES + 1)
    except FileNotFoundError:
        return None
    if len(data) > MAX_CONFIG_BYTES:
        raise MemoryError("recall policy exceeds its size bound")
    return data


def _locators(value: Any, categories: set[str]) -> dict[str, str]:
    if not isinstance(value, list) or len(value) > MAX_BOUND_NOTES:
        raise MemoryError("recall bindings must be a bounded list of canonical note locators")
    result = {}
    for locator in value:
        if not isinstance(locator, str) or locator.count("/") != 1:
            raise MemoryError("invalid canonical recall locator")
        category, filename = locator.split("/")
        memory_id = filename.removesuffix(".md")
        if (category not in categories or not filename.endswith(".md")
                or not MEMORY_ID_PATTERN.fullmatch(memory_id) or memory_id in result):
            raise MemoryError("invalid or duplicate canonical recall locator")
        result[memory_id] = locator
    return result


def _resolve_scope(
    mei_root: str | Path, repo_root: str | Path | None, expected_memory_root: str | Path | None,
) -> _Scope:
    # Do not read a note or use a library-wide fallback until scope is selected.
    actual = _workspace_repo(repo_root)
    try:
        repo_id = repo_id_for(actual)
    except (ContinuityError, OSError, UnicodeError, ValueError) as exc:
        raise MemoryError("cannot determine the current Git worktree identity") from exc
    mei = Path(mei_root).expanduser()
    _assert_no_reparse(mei)
    mei = mei.resolve()
    config_path = mei / "local" / "paths.toml"
    raw = _config_bytes(config_path)
    try:
        config = tomllib.loads(raw.decode("utf-8")) if raw is not None else {}
        memory = config.get("memory", {})
        if not isinstance(memory, dict):
            raise ValueError
        policy = memory.get("retrieval", {})
        if not isinstance(policy, dict) or set(policy) - {"projects", "shared"}:
            raise ValueError
        projects = policy.get("projects", {})
        if not isinstance(projects, dict) or any(not REPO_ID_PATTERN.fullmatch(key) for key in projects):
            raise ValueError
    except (UnicodeError, ValueError) as exc:
        raise MemoryError("invalid local project recall policy") from exc
    root = _configured_memory_root(mei, config.get("paths", {}))
    if expected_memory_root is not None:
        supplied_root = Path(expected_memory_root).expanduser()
        _assert_no_reparse(supplied_root)
        if supplied_root.resolve() != root:
            raise MemoryError("scoped recall does not allow selecting a different memory root")
    if repo_id not in projects:
        return _Scope(root, config_path, raw, None, frozenset())
    shared = _locators(policy.get("shared", []), SHARED_CATEGORIES)
    own = _locators(projects[repo_id], CATEGORIES)
    if any(shared[memory_id] != own[memory_id] for memory_id in shared.keys() & own.keys()):
        raise MemoryError("ambiguous memory ID in project recall bindings")
    bindings = {**shared, **own}
    if len(bindings) > MAX_BOUND_NOTES:
        raise MemoryError("selected project exceeds the recall binding limit")
    return _Scope(root, config_path, raw, bindings, frozenset(shared.keys() - own.keys()))


def _response(scope: _Scope, notes: list[dict[str, Any]]) -> dict[str, Any]:
    scope.check_unchanged()
    return {
        "status": "ok", "scope": "project",
        "scope_status": "configured" if scope.bindings is not None else "unconfigured",
        "notes": notes,
    }


def _load(scope: _Scope, memory_id: str) -> dict[str, Any] | None:
    locator = (scope.bindings or {}).get(memory_id)
    if locator is None:
        return None
    try:
        note = read_note(scope.memory_root, locator)
    except (MemoryError, OSError, UnicodeError):
        return None  # Never turn an unavailable note into a hint about another locator.
    if note["status"] != "active" or note.get("review_required"):
        return None
    return note


def _preview(note: dict[str, Any], scope: _Scope, now: datetime) -> dict[str, Any]:
    provenance = note["provenance"]
    timestamps = [item["verified_at"] for item in provenance if item["verified_at"]]
    verified = [(parsed, value) for value in timestamps if (parsed := parse_note_datetime(value)) is not None]
    reasons = []
    if len(verified) != len(timestamps):
        reasons.append("invalid_evidence_date")
    if note["review_due_at"]:
        due = parse_note_datetime(note["review_due_at"])
        if due is None:
            reasons.append("invalid_review_date")
        elif due <= now:
            reasons.append("review_due")
    if note["conflicts"] or any(relation["type"] in {"contradicts", "contradicted_by"}
                                for relation in note["relations"]):
        reasons.append("conflict_recorded")
    if any(relation["type"] == "superseded_by" for relation in note["relations"]):
        reasons.append("supersession_recorded")
    return {
        "memory_id": note["memory_id"],
        "category": note["category"],
        "description": note.get("description", note["scope"]),
        "path": note["path"],
        "sha256": note["sha256"],
        "binding": "shared" if note["memory_id"] in scope.shared else "project",
        "source": {"evidence_types": sorted({item["evidence_type"] for item in provenance})},
        "freshness": {
            "status": "review_needed" if reasons else "stored_evidence" if verified else "unverified",
            "reasons": reasons,
            "last_verified_at": max(verified)[1] if verified else None,
            "review_due_at": note["review_due_at"],
            "has_review_triggers": bool(note["review_triggers"]),
        },
    }


def _han(char: str) -> bool:
    return "\u3400" <= char <= "\u9fff" or "\U00020000" <= char <= "\U000323af"


def _terms(text: str) -> set[str]:
    result = set()
    for word in re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()):
        for han, run in groupby(word, _han):
            term = "".join(run)
            if han:
                result.update(term[i:i + 2] for i in range(len(term) - 1))
            elif len(term) >= 2:
                result.add(term)
    return result - STOP_WORDS


def recall_search(
    mei_root: str | Path, query: str, *, repo_root: str | Path | None = None, limit: int = 3,
    expected_memory_root: str | Path | None = None,
) -> dict[str, Any]:
    """Metadata only; ranks reviewed local bindings without reading the global index."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_RESULTS:
        raise MemoryError(f"recall limit must be between 1 and {MAX_RESULTS}")
    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY_CHARS:
        raise MemoryError(f"recall query must contain 1–{MAX_QUERY_CHARS} characters")
    scope = _resolve_scope(mei_root, repo_root, expected_memory_root)
    query_terms = _terms(query)
    if not scope.bindings or not query_terms:
        return _response(scope, [])
    scope.check_unchanged()
    now = datetime.now(timezone.utc)
    ranked = []
    for memory_id in scope.bindings:
        note = _load(scope, memory_id)
        if note is None:
            continue
        hits: dict[str, set[str]] = {
            "id": query_terms & _terms(note["memory_id"]),
            "description": query_terms & _terms(note.get("description", note["scope"])),
            "scope": query_terms & _terms(note["scope"]) if "description" in note else set(),
        }
        matched = set().union(*hits.values())
        if len(matched) < (len(query_terms) + 1) // 2:
            continue
        item = _preview(note, scope, now)
        review_needed = item["freshness"]["status"] == "review_needed"
        weights = {"id": 3, "description": 4, "scope": 1}
        score = sum(max(weights[field] for field in hits if term in hits[field]) for term in matched)
        item["why"] = {
            "matched_fields": [field for field, terms in hits.items() if terms],
            "matched_terms": len(matched), "query_terms": len(query_terms),
        }
        ranked.append((review_needed, -score, memory_id, item))
    return _response(scope, [item for *_, item in sorted(ranked)[:limit]])


def recall_read(
    mei_root: str | Path, memory_ids: set[str], *, repo_root: str | Path | None = None,
    expected_sha256: str | None = None, expected_memory_root: str | Path | None = None,
) -> dict[str, Any]:
    """Open named notes in the same project scope; never attach the global index."""
    if (not memory_ids or len(memory_ids) > MAX_RESULTS
            or any(not isinstance(memory_id, str) or not MEMORY_ID_PATTERN.fullmatch(memory_id)
                   for memory_id in memory_ids)):
        raise MemoryError(f"scoped read requires 1–{MAX_RESULTS} valid memory IDs")
    if expected_sha256 is not None and (
        len(memory_ids) != 1 or not isinstance(expected_sha256, str)
        or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)
    ):
        raise MemoryError("expected SHA-256 requires exactly one valid memory ID")
    scope = _resolve_scope(mei_root, repo_root, expected_memory_root)
    if scope.bindings is None or not memory_ids <= scope.bindings.keys():
        raise MemoryError(UNAVAILABLE)
    scope.check_unchanged()
    now = datetime.now(timezone.utc)
    notes = []
    for memory_id in sorted(memory_ids):
        note = _load(scope, memory_id)
        if note is None:
            raise MemoryError(UNAVAILABLE)
        if expected_sha256 is not None and note["sha256"] != expected_sha256:
            raise MemoryError("selected note changed; search again before relying on it")
        notes.append({**_preview(note, scope, now), "body": note["body"]})
    return _response(scope, notes)
