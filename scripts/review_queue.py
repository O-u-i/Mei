"""Find review signals in explicitly selected Mei evidence; never modify records."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from _common import ROOT, check_private_content, validate_schema
from check_continuity import _read_bounded, _read_json
from memory_markdown import CATEGORIES, MEMORY_ID_PATTERN, _relative, parse_note_datetime, read_note, resolve_memory_root

MAX_SELECTION = 24
MAX_EVIDENCE_BYTES = 1_048_576
TRAJECTORY_STATES = {"inbox", "processed", "rejected", "archive"}
HEADING = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$", re.MULTILINE)


class WorklistError(ValueError):
    """An actionable reason code safe to show without exposing record contents."""


def _locators(values: list[str]) -> list[str]:
    result = sorted({value.replace("\\", "/") for value in values})
    if any(len(value) > 240 or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+", value)
           or {".", ".."}.intersection(value.split("/")) for value in result):
        raise WorklistError("invalid_selected_locator")
    return result


def _record_locator(locator: str, suffix: str, categories: set[str]) -> None:
    parts = locator.split("/")
    if (len(parts) != 2 or parts[0] not in categories or not parts[1].endswith(suffix)
            or not MEMORY_ID_PATTERN.fullmatch(parts[1][:-len(suffix)])):
        raise WorklistError("invalid_selected_record")


def _evidence_allowed(locator: str) -> bool:
    # No host runtime, session transcripts, configuration, raw capture or unrelated roots.
    parts = locator.split("/")
    return parts[0] in {"docs", "policies", "schemas", "scripts"} or parts[:2] == ["memory", "legacy-json"]


def _evidence(locator: str, digest: str, field: str) -> dict:
    return {"locator": locator, "sha256": digest, "field": field}


def _cue(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _claim(body: str) -> str:
    headings = list(HEADING.finditer(body))
    for i, heading in enumerate(headings):
        if _cue(heading.group(1)) in {"claim", "主张"}:
            end = headings[i + 1].start() if i + 1 < len(headings) else len(body)
            return _cue(body[heading.end():end])
    return ""


def review_worklist(
    mei_root: Path,
    *,
    note_locators: list[str],
    trajectory_locators: list[str],
    scope: str | None = None,
    project: str | None = None,
    evidence_locators: list[str] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return hints and evidence pointers, not a decision or a retrieval corpus."""
    evidence_locators = evidence_locators or []
    if not (note_locators or trajectory_locators):
        raise WorklistError("select_named_records")
    if len(note_locators) + len(trajectory_locators) + len(evidence_locators) > MAX_SELECTION:
        raise WorklistError("selection_over_cap")
    if ((note_locators and not (scope and scope.strip()))
            or (trajectory_locators and not (project and project.strip()))):
        raise WorklistError("explicit_scope_and_project_required")
    notes = _locators(note_locators)
    trajectories = _locators(trajectory_locators)
    sources = set(_locators(evidence_locators))
    for locator in notes:
        _record_locator(locator, ".md", CATEGORIES)
    for locator in trajectories:
        _record_locator(locator, ".json", TRAJECTORY_STATES)
    if any(not _evidence_allowed(source) for source in sources):
        raise WorklistError("unsupported_evidence_namespace")

    memory_root = resolve_memory_root(mei_root) if notes else None
    checked_at = now or datetime.now(timezone.utc)
    signals: list[dict] = []
    claims: dict[str, list[dict]] = defaultdict(list)
    ids: dict[str, list[dict]] = defaultdict(list)
    corrections: dict[str, list[tuple[str, dict]]] = defaultdict(list)
    checked_sources: dict[str, str | None] = {}

    def signal(reason: str, *evidence: dict) -> None:
        signals.append({"reason": reason, "evidence": list(evidence), "disposition": "review_required"})

    for selection in notes:
        assert memory_root is not None
        try:
            note = read_note(memory_root, selection)
        except (OSError, ValueError) as exc:
            raise WorklistError("invalid_or_unreadable_note") from exc
        if note["scope"] != scope:
            raise WorklistError("selected_note_outside_scope")
        locator = (memory_root / selection).relative_to(mei_root).as_posix()

        def note_ref(field: str) -> dict:
            return _evidence(locator, note["sha256"], field)

        if note.get("review_required"):
            signal("provenance_review_required", note_ref("frontmatter.review_required"))
        if note["status"] != "active":
            continue  # Preserve archive history without reviving its claims.
        ids[note["memory_id"]].append(note_ref("frontmatter.memory_id"))
        claim = _claim(note["body"])
        if claim:
            claims[claim].append(note_ref("section:Claim"))
        if note["review_due_at"] is not None:
            due = parse_note_datetime(note["review_due_at"])
            if due is None:
                raise WorklistError("invalid_or_unreadable_note")
            if due <= checked_at:
                signal("review_due", note_ref("frontmatter.review_due_at"))
        if note["conflicts"]:
            signal("declared_conflict", note_ref("frontmatter.conflicts"))
        if any(edge["type"] in {"contradicts", "contradicted_by"} for edge in note["relations"]):
            signal("declared_conflict", note_ref("frontmatter.relations"))
        if note["review_triggers"]:
            signal("review_trigger_not_evaluated", note_ref("frontmatter.review_triggers"))

        saved_source, expected = note.get("source_path", "").replace("\\", "/"), note.get("source_sha256")
        if not expected or saved_source not in sources:
            if expected or saved_source:
                signal("source_match_not_checked", note_ref("frontmatter.provenance"))
            continue
        if saved_source not in checked_sources:
            try:
                source_path = _relative(mei_root, saved_source, "selected review evidence")
                checked_sources[saved_source] = (hashlib.sha256(
                    _read_bounded(source_path, MAX_EVIDENCE_BYTES, "review evidence")
                ).hexdigest() if source_path.is_file() else None)
            except (OSError, ValueError):
                checked_sources[saved_source] = None
        observed = checked_sources[saved_source]
        if observed is None:
            signal("source_unavailable", note_ref("frontmatter.source_path"))
        elif observed != expected:
            signal("source_changed", note_ref("frontmatter.source_sha256"),
                   _evidence(saved_source, observed, "file"))

    for selection in trajectories:
        locator = "trajectories/" + selection
        try:
            path = _relative(mei_root, locator, "selected trajectory")
            if not path.is_file():
                raise WorklistError("trajectory_not_a_file")
            trajectory, raw = _read_json(path, MAX_EVIDENCE_BYTES)
            validate_schema(trajectory, "trajectory.schema.json")
            check_private_content(trajectory)
            if path.stem != trajectory["id"]:
                raise WorklistError("trajectory_id_mismatch")
        except (OSError, ValueError) as exc:
            raise WorklistError("invalid_or_unreadable_trajectory") from exc
        if trajectory["project"] != project:
            raise WorklistError("selected_trajectory_outside_project")
        digest = hashlib.sha256(raw).hexdigest()
        for i, correction in enumerate(trajectory["corrections"]):
            cue = _cue(correction)
            if cue:
                corrections[cue].append((trajectory["id"], _evidence(locator, digest, f"/corrections/{i}")))

    for records in ids.values():
        if len(records) > 1:
            signal("duplicate_memory_id", *records)
    for records in claims.values():
        if len(records) > 1:
            signal("possible_duplicate_claim", *records)
    for records in corrections.values():
        unique = dict(records)  # Copies and repeats within one task are not independent evidence.
        if len(unique) > 1:
            signal("repeated_correction", *unique.values())
    return {"status": "review_only", "notes_checked": len(notes), "trajectories_checked": len(trajectories),
            "signals": signals, "promoted": False, "writes": False}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mei-root", type=Path, default=ROOT)
    parser.add_argument("--scope", help="exact declared scope of selected notes")
    parser.add_argument("--project", help="exact named project of selected trajectories")
    parser.add_argument("--note", action="append", default=[], help="select one category/memory-id.md; repeat as needed")
    parser.add_argument("--trajectory", action="append", default=[], help="select one state/trajectory-id.json; repeat as needed")
    parser.add_argument("--evidence", action="append", default=[], help="explicit repo-relative bound source to compare")
    args = parser.parse_args(argv)
    try:
        result = review_worklist(args.mei_root.resolve(), note_locators=args.note,
                                 trajectory_locators=args.trajectory, scope=args.scope,
                                 project=args.project, evidence_locators=args.evidence)
    except WorklistError as exc:
        result = {"status": "unavailable", "reason": str(exc), "writes": False}
    except (OSError, ValueError):
        result = {"status": "unavailable", "reason": "selection_unavailable", "writes": False}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "review_only" else 1


if __name__ == "__main__":
    raise SystemExit(main())
