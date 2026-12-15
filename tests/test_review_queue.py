"""Synthetic worklist and Obsidian view regressions; no live records."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from jsonschema import FormatChecker

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from check_continuity import ContinuityError  # noqa: E402
from memory_markdown import initialize_memory, render_note  # noqa: E402
from review_queue import WorklistError, main, review_worklist  # noqa: E402
from sync_obsidian import _cli as obsidian_cli, continuity_status_markdown  # noqa: E402

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)
SCOPE = "synthetic note scope"
PROJECT = "Synthetic trajectories"


class WorklistTests(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / ".tmp" / "curator-worklist-tests" / uuid.uuid4().hex
        self.memory = self.root / "memory" / "markdown"
        initialize_memory(self.memory)

    def note(self, locator, body, **fields):
        path = self.memory / locator
        path.parent.mkdir(parents=True, exist_ok=True)
        note = {
            "schema_version": "v0.2.0",
            "memory_id": path.stem,
            "category": path.parent.name,
            "status": "active",
            "scope": SCOPE,
            "source": "selected user decision",
            "source_format": "markdown",
            "provenance": [{"source": "synthetic", "locator": "fixture decision",
                            "evidence_type": "user_decision", "verified_at": None}],
            "review_due_at": None,
            "review_triggers": [],
            "references": [],
            "conflicts": [],
            "related": [],
            "relations": [],
            "updated_at": "2029-01-01T00:00:00Z",
            "migrated_from": None,
            "migrated_at": None,
            "body": body,
            **fields,
        }
        path.write_text(render_note(note), encoding="utf-8")
        return path

    def trajectory(self, locator, corrections, **fields):
        path = self.root / "trajectories" / locator
        path.parent.mkdir(parents=True, exist_ok=True)
        record = json.loads((ROOT / "evals" / "cases" / "synthetic-task.json").read_text(encoding="utf-8"))
        record.update(id=path.stem, project=PROJECT, corrections=corrections, **fields)
        path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")

    def bytes_by_path(self):
        return {path.relative_to(self.root).as_posix(): path.read_bytes()
                for path in self.root.rglob("*") if path.is_file()}

    def test_signals_are_scoped_pointer_only_and_do_not_write(self):
        source = self.root / "docs" / "selected.md"
        source.parent.mkdir()
        source.write_text("FIXTURE-SOURCE-BODY", encoding="utf-8")
        first = self.note("project/example-note.md", "## Claim\nFIXTURE-NOTE-BODY\n## History\nTest.",
                          review_due_at="2029-12-31t19:00:00-05:00",
                          conflicts=["FIXTURE-CONFLICT-TEXT"],
                          review_triggers=["FIXTURE-TRIGGER-TEXT"],
                          source_path="docs/selected.md", source_sha256="a" * 64)
        self.note("domain/example-note.md", "## Claim\nfixture-note-body\n## Evidence\nTest.")
        unselected = self.memory / "project" / "unselected.md"
        unselected.write_text("Outside selected records; must not even be parsed.", encoding="utf-8")
        self.trajectory("inbox/first-task.json", ["FIXTURE-CORRECTION-BODY"] * 2)
        self.trajectory("archive/second-task.json", ["fixture-correction-body"])
        before = self.bytes_by_path()
        report = review_worklist(self.root, note_locators=["project/example-note.md", "domain/example-note.md"],
                                 trajectory_locators=["inbox/first-task.json", "archive/second-task.json"],
                                 scope=SCOPE, project=PROJECT, evidence_locators=["docs/selected.md"], now=NOW)
        actual = {item["reason"]: item for item in report["signals"]}
        self.assertEqual(set(actual), {"review_due", "declared_conflict", "review_trigger_not_evaluated",
                                      "source_changed", "duplicate_memory_id", "possible_duplicate_claim",
                                      "repeated_correction"})
        self.assertEqual(len(actual["repeated_correction"]["evidence"]), 2)
        self.assertEqual(actual["review_due"]["evidence"][0], {
            "locator": "memory/markdown/project/example-note.md",
            "field": "frontmatter.review_due_at",
            "sha256": hashlib.sha256(first.read_bytes()).hexdigest(),
        })
        wire = json.dumps(report).lower()
        for private in ("fixture-note-body", "fixture-correction-body", "fixture-conflict-text",
                        "fixture-trigger-text", "fixture-source-body", "unselected"):
            self.assertNotIn(private, wire)
        self.assertFalse(report["writes"])
        self.assertFalse(report["promoted"])
        self.assertEqual(self.bytes_by_path(), before)

    def test_only_named_never_follows_bound_source_by_default(self):
        self.note("project/example-note.md", "# Claim\nSaved fact.", source_path="docs/private-attachment.md",
                  source_sha256="b" * 64)
        result = review_worklist(self.root, note_locators=["project/example-note.md"],
                                 trajectory_locators=[], scope=SCOPE, now=NOW)
        self.assertEqual([x["reason"] for x in result["signals"]], ["source_match_not_checked"])
        self.assertNotIn("private-attachment", json.dumps(result))
        with self.assertRaisesRegex(WorklistError, "unsupported_evidence_namespace"):
            review_worklist(self.root, note_locators=["project/example-note.md"], trajectory_locators=[],
                            scope=SCOPE, evidence_locators=["local/paths.toml"], now=NOW)

    def test_repeat_from_same_id_is_not_an_independent_correction(self):
        self.trajectory("inbox/first-task.json", ["same correction", "SAME CORRECTION"])
        self.trajectory("archive/first-task.json", ["same correction"])
        result = review_worklist(self.root, note_locators=[],
                                 trajectory_locators=["inbox/first-task.json", "archive/first-task.json"],
                                 project=PROJECT, now=NOW)
        self.assertEqual(result["signals"], [])

    def test_bad_scope_input_rejected_without_echo_or_writes(self):
        self.note("project/example-note.md", "NOT-AUTHORIZED-NOTE")
        before = self.bytes_by_path()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--mei-root", str(self.root), "--note", "project/example-note.md",
                         "--scope", "different project"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out.getvalue()), {
            "status": "unavailable", "reason": "selected_note_outside_scope", "writes": False,
        })
        self.assertEqual(self.bytes_by_path(), before)
        for locator in ("../example-note.md", "review/example-note.md"):
            with self.assertRaises(WorklistError):
                review_worklist(self.root, note_locators=[locator], trajectory_locators=[], scope=SCOPE)
        with self.assertRaisesRegex(WorklistError, "select_named_records"):
            review_worklist(self.root, note_locators=[], trajectory_locators=[])

    def test_invalid_selected_data_reports_only_safe_reason_codes(self):
        bad = self.note("project/invalid-note.md", "SYNTHETIC_BAD_NOTE_BODY")
        bad.write_text(bad.read_text(encoding="utf-8").replace(
            "status: active", "status: SYNTHETIC_BAD_NOTE_VALUE"), encoding="utf-8")
        self.trajectory("inbox/invalid-task.json", ["SYNTHETIC_BAD_TRAJECTORY"],
                        goal={"invalid": "SYNTHETIC_BAD_TRAJECTORY_VALUE"})
        before = self.bytes_by_path()
        for args, reason in (
            (["--note", "project/invalid-note.md", "--scope", SCOPE], "invalid_or_unreadable_note"),
            (["--trajectory", "inbox/invalid-task.json", "--project", PROJECT],
             "invalid_or_unreadable_trajectory"),
        ):
            output = io.StringIO()
            with self.subTest(reason=reason), contextlib.redirect_stdout(output):
                self.assertEqual(main(["--mei-root", str(self.root), *args]), 1)
                self.assertEqual(json.loads(output.getvalue()), {
                    "status": "unavailable", "reason": reason, "writes": False,
                })
        self.assertEqual(self.bytes_by_path(), before)

    def test_malformed_review_date_reports_safe_json_without_optional_formats(self):
        bad = self.note("project/invalid-date.md", "SYNTHETIC_PRIVATE_NOTE_BODY")
        bad.write_text(bad.read_text(encoding="utf-8").replace(
            "review_due_at: null", "review_due_at: '2026-12-15'"), encoding="utf-8")
        before = self.bytes_by_path()
        formats = {key: value for key, value in FormatChecker.checkers.items() if key != "date-time"}
        output = io.StringIO()
        with patch.dict(FormatChecker.checkers, formats, clear=True), contextlib.redirect_stdout(output):
            code = main(["--mei-root", str(self.root), "--note", "project/invalid-date.md", "--scope", SCOPE])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(output.getvalue()), {
            "status": "unavailable", "reason": "invalid_or_unreadable_note", "writes": False,
        })
        self.assertEqual(self.bytes_by_path(), before)


class ObsidianStatusViewTests(unittest.TestCase):
    def test_renderer_only_uses_selected_pair_and_safe_metadata(self):
        repo, mei = ROOT / ".tmp" / "synthetic-project", ROOT / ".tmp" / "synthetic-mei"
        hashes = {"project_sha256": "1" * 64, "index_sha256": "2" * 64, "index_bytes": 100, "index_lines": 12}
        state = {
            "repo_id": "repo-" + "3" * 32,
            "context_id": "fixture-context",
            "status": "needs_reconcile",
            "checkpointer": {**hashes, "generation": 7, "synced_generation": 5},
            "project": {"updated_at": "2029-01-01T00:00:00Z", "goal": "PRIVATE-SYNTHETIC-GOAL",
                        "next_step": "UNAUTHORIZED-NEXT-STEP"},
            **hashes,
        }
        handoff = {"can_save": False, "required_action": "explicit_recovery_required",
                   "recovery_action": "source_writer_recovery_required", "registered_writer": "PRIVATE-FIXTURE-WRITER"}
        with patch("check_continuity.load_context", return_value=state) as check, \
                patch("continuity_adapters.handoff_status", return_value=handoff) as handoff_status:
            output = continuity_status_markdown(repo, "fixture-context", mei_root=mei)
        check.assert_called_once_with(repo, "fixture-context", mei_root=mei)
        handoff_status.assert_called_once_with(repo.resolve(), state, mei_root=mei.resolve())
        for field in ("matches_saved_record", "not_verified", "not_eligible",
                      "explicit_recovery_required", "source_writer_recovery_required", "7 / 5"):
            self.assertIn(field, output)
        for private in ("PRIVATE-SYNTHETIC-GOAL", "PRIVATE-FIXTURE-WRITER", "UNAUTHORIZED-NEXT-STEP",
                        str(repo), str(mei), hashes["project_sha256"]):
            self.assertNotIn(private, output)
        self.assertFalse(mei.exists())
        self.assertFalse(repo.exists())

    def test_missing_pair_refuses_without_fallback_or_payload(self):
        out, err = io.StringIO(), io.StringIO()
        args = ["sync_obsidian.py", "continuity-status", "--repo-root", str(ROOT), "--context-id", "fixture-context"]
        with patch.object(sys, "argv", args), patch("check_continuity.load_context",
                                                   side_effect=ContinuityError("PRIVATE-SYNTHETIC-PATH")) as check, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(obsidian_cli(), 1)
        check.assert_called_once()
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("PRIVATE-SYNTHETIC-PATH", err.getvalue())


if __name__ == "__main__":
    unittest.main()
