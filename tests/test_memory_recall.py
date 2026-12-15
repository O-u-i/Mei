"""Synthetic project recall checks; test directories are retained."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from tests.test_memory_markdown import ROOT, fixture_root, note
from check_continuity import repo_id_for
from memory_markdown import MemoryError, initialize_memory
from memory_recall import recall_read, recall_search


@contextmanager
def in_worktree(path: Path):
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


class MemoryRecallTests(unittest.TestCase):
    def setUp(self):
        self.root = fixture_root()
        self.mei = self.root / "mei"
        self.memory = self.mei / "memory" / "markdown"
        self.config = self.mei / "local" / "paths.toml"
        self.config.parent.mkdir(parents=True)
        initialize_memory(self.memory)
        self.project = self.make_worktree("project")
        self.foreign = self.make_worktree("foreign")
        self.nested = self.project / "nested"
        self.nested.mkdir()
        self.project_id = repo_id_for(self.project)
        self.foreign_id = repo_id_for(self.foreign)

    def make_worktree(self, name):
        repo = self.root / name
        repo.mkdir()
        subprocess.run(["git", "init", "--quiet", str(repo)], capture_output=True, check=True, timeout=10)
        return repo

    def bind(self, projects, *, shared=None):
        text = "[memory.retrieval]\nshared = " + json.dumps(shared or []) + "\n[memory.retrieval.projects]\n"
        text += "".join(f'"{repo_id}" = {json.dumps(locators)}\n' for repo_id, locators in projects.items())
        self.config.write_text(text, encoding="utf-8")

    def write_fixture(self, locator, description, body, *, flags=(), crlf=False):
        category, filename = locator.split("/")
        text = note(filename.removesuffix(".md"), category, body)
        text = text.replace("scope: test scope", "scope: synthetic project\ndescription: " + description)
        for before, after in flags:
            text = text.replace(before, after)
        raw = (text.replace("\n", "\r\n") if crlf else text).encode()
        (self.memory / locator).write_bytes(raw)
        return raw

    def test_bilingual_query_filters_before_scoring_and_abstains(self):
        case = json.loads((ROOT / "evals/cases/context-recall.json").read_text(encoding="utf-8"))["recall"]
        current = "project/verified-checkpoint.md"
        old = "project/old-checkpoint.md"
        archived = "project/archived-checkpoint.md"
        pending = "project/pending-checkpoint.md"
        other = "project/unbound-checkpoint.md"
        shared = "procedural/shared-checkpoint.md"
        description = case["query"]
        self.write_fixture(current, description, "CURRENT_BODY", flags=(
            ("verified_at: null", "verified_at: '2026-01-01T00:00:00Z'"),
        ))
        self.write_fixture(old, description, "OLD_BODY", flags=(
            ("review_due_at: null", "review_due_at: '2000-01-01T00:00:00Z'"),
        ))
        self.write_fixture(archived, description, "ARCHIVED_BODY", flags=(("status: active", "status: archived"),))
        self.write_fixture(pending, description, "PENDING_BODY", flags=(
            ("status: active", "status: active\nreview_required: true"),
        ))
        self.write_fixture(other, description + " " + case["private_foreign_marker"], "FOREIGN_BODY")
        self.write_fixture(shared, "通用核验 checkpoint contract", "SHARED_BODY")
        self.bind({self.project_id: [current, old, archived, pending], self.foreign_id: [other]}, shared=[shared])
        (self.memory / "MEMORY.md").write_text("LEGACY_GLOBAL_INDEX", encoding="utf-8")
        with in_worktree(self.nested), patch("memory_markdown.read_index", side_effect=AssertionError("global index")):
            result = recall_search(self.mei, description, repo_root=self.project)
            none = recall_search(self.mei, case["unrelated_query"])
        self.assertEqual([row["memory_id"] for row in result["notes"]], case["expected_rank"])
        self.assertEqual(result["notes"][0]["source"]["evidence_types"], ["user_decision"])
        self.assertEqual(result["notes"][0]["freshness"]["status"], "stored_evidence")
        self.assertEqual(result["notes"][0]["why"]["matched_fields"], ["id", "description"])
        self.assertEqual(result["notes"][1]["binding"], "shared")
        self.assertEqual(result["notes"][2]["freshness"]["reasons"], [case["due_note_reason"]])
        self.assertNotIn("index", result)
        self.assertNotIn("BODY", json.dumps(result))
        self.assertNotIn(case["private_foreign_marker"], json.dumps(result))
        self.assertEqual(none["notes"], [])

    def test_unconfigured_scope_and_foreign_root_never_open_any_note(self):
        shared = "preferences/shared-checkpoint.md"
        self.write_fixture(shared, "checkpoint", "SHARED_BODY")
        self.bind({self.project_id: []}, shared=[shared])
        with in_worktree(self.foreign), patch("memory_recall.read_note", side_effect=AssertionError("note read")):
            result = recall_search(self.mei, "checkpoint")
            self.assertEqual(result["scope_status"], "unconfigured")
            self.assertEqual(result["notes"], [])
            with self.assertRaisesRegex(MemoryError, "not available"):
                recall_read(self.mei, {"shared-checkpoint"})
            with self.assertRaisesRegex(MemoryError, "differs from the current"):
                recall_search(self.mei, "checkpoint", repo_root=self.project)

    def test_exact_locators_and_hash_bound_reads_never_include_index(self):
        selected = "project/selected-checkpoint.md"
        same_id = "feedback/selected-checkpoint.md"
        raw = self.write_fixture(selected, "checkpoint verify", "SELECTED_BODY", crlf=True)
        self.write_fixture(same_id, "checkpoint verify", "OTHER_CATEGORY_BODY")
        self.bind({self.project_id: [selected]})
        with in_worktree(self.project):
            receipt = recall_search(self.mei, "checkpoint verify")["notes"][0]
            digest = hashlib.sha256(raw).hexdigest()
            self.assertEqual(receipt["sha256"], digest)
            selected_read = recall_read(self.mei, {"selected-checkpoint"}, expected_sha256=digest)
            self.assertEqual(selected_read["notes"][0]["body"], "SELECTED_BODY")
            self.assertNotIn("index", selected_read)
            with patch("memory_recall.read_note", side_effect=AssertionError("mixed request read")):
                with self.assertRaisesRegex(MemoryError, "not available"):
                    recall_read(self.mei, {"selected-checkpoint", "unknown-checkpoint"})
            modified = raw.replace(b"SELECTED_BODY", b"REVISED_BODY")
            (self.memory / selected).write_bytes(modified)
            with self.assertRaisesRegex(MemoryError, "selected note changed"):
                recall_read(self.mei, {"selected-checkpoint"}, expected_sha256=digest)
            self.bind({self.project_id: [selected, same_id]})
            with self.assertRaisesRegex(MemoryError, "duplicate"):
                recall_search(self.mei, "checkpoint verify")

    def test_invalid_bindings_and_config_change_do_not_fall_back(self):
        selected = "project/selected-checkpoint.md"
        self.write_fixture(selected, "checkpoint verify", "SELECTED_BODY")
        self.bind({self.project_id: []}, shared=[selected])
        with in_worktree(self.project), patch("memory_recall.read_note", side_effect=AssertionError("invalid read")):
            with self.assertRaisesRegex(MemoryError, "invalid or duplicate"):
                recall_search(self.mei, "checkpoint")
            self.bind({self.project_id: ["../selected-checkpoint.md"]})
            with self.assertRaisesRegex(MemoryError, "invalid or duplicate"):
                recall_search(self.mei, "checkpoint")
        self.bind({self.project_id: [selected]})
        original = self.config.read_bytes()
        with in_worktree(self.project), patch("memory_recall._config_bytes", side_effect=[original, original, b""]):
            with self.assertRaisesRegex(MemoryError, "policy changed"):
                recall_read(self.mei, {"selected-checkpoint"})

    def test_actual_cli_and_installed_entrypoint_routing(self):
        selected = "project/selected-checkpoint.md"
        self.write_fixture(selected, "checkpoint 核验", "SELECTED_BODY")
        self.bind({self.project_id: [selected]})
        script = ROOT / "scripts" / "memory.py"
        command = [sys.executable, "-X", "utf8", "-B", str(script)]
        arguments = ["--mei-root", str(self.mei), "--repo-root", str(self.project)]
        def cli(*args):
            child = subprocess.run([*command, *args, *arguments], cwd=self.nested,
                                   capture_output=True, encoding="utf-8", timeout=10)
            self.assertEqual(child.returncode, 0, child.stderr or child.stdout)
            return json.loads(child.stdout)
        result = cli("search", "checkpoint 核验", "--limit", "1")
        candidate = result["notes"][0]
        detail = cli("read", "--id", candidate["memory_id"], "--expect-sha256", candidate["sha256"])
        self.assertEqual(detail["notes"][0]["body"], "SELECTED_BODY")
        self.assertNotIn("index", detail)

        entry = ROOT / "skills" / "mei-memory" / "scripts" / "entry.py"
        spec = importlib.util.spec_from_file_location("test_memory_entry", entry)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for options, expected_scope in (
            (["search", "checkpoint"], True),
            (["read", "--id", "selected-checkpoint"], True),
            (["read", "--library", "--root", str(self.memory)], False),
            (["doctor"], False),
        ):
            with (patch.object(module, "configured_root", return_value=self.mei),
                  patch.object(sys, "argv", [str(entry), *options]),
                  patch.object(module.subprocess, "run") as routed):
                routed.return_value.returncode = 0
                self.assertEqual(module.main(), 0)
                actual = routed.call_args.args[0]
                self.assertTrue(actual[4].endswith("memory.py"), actual)
                self.assertEqual("--scoped" in actual, expected_scope)
                self.assertNotIn("--library", actual)


if __name__ == "__main__":
    unittest.main()
