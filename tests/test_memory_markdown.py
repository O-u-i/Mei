"""Focused tests for the Markdown personal-memory contract."""

from __future__ import annotations

import hashlib
import sys
import unittest
import uuid
from unittest.mock import patch
from pathlib import Path

from jsonschema import FormatChecker

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from memory_markdown import MemoryError, doctor, initialize_memory, read_memory, write_note  # noqa: E402


def fixture_root() -> Path:
    root = ROOT / ".tmp" / "pytest" / f"markdown-{uuid.uuid4().hex}"
    root.mkdir(parents=True)
    return root


def note(memory_id: str, category: str, body: str, *, relationships: list[str] | None = None) -> str:
    relation_block = ""
    if relationships:
        relation_block = "relationships:\n" + "".join(f"  - {item}\n" for item in relationships)
    return (
        "---\n"
        "schema_version: v0.2.0\n"
        f"memory_id: {memory_id}\n"
        f"category: {category}\n"
        "status: active\n"
        "scope: test scope\n"
        "source: user_decision\n"
        "source_format: markdown\n"
        "provenance:\n  - source: user_decision\n    locator: test\n    evidence_type: user_decision\n    verified_at: null\n"
        "review_due_at: null\nreview_triggers: []\nreferences: []\nconflicts: []\nrelated: []\nrelations: []\nupdated_at: '2026-10-15T00:00:00Z'\nmigrated_from: null\nmigrated_at: null\n"
        f"{relation_block}"
        "---\n"
        f"{body}"
    )


class MarkdownMemoryTests(unittest.TestCase):
    def test_date_time_validation_does_not_depend_on_optional_formats(self):
        from memory_markdown import parse_note

        path = Path("project/dated-note.md")
        content = note("dated-note", "project", "Synthetic date validation.")
        valid = "2028-02-29t06:10:01.123456789-04:30"
        formats = {key: value for key, value in FormatChecker.checkers.items() if key != "date-time"}
        with patch.dict(FormatChecker.checkers, formats, clear=True):
            for field, fallback in (("review_due_at", "null"), ("verified_at", "null"),
                                    ("updated_at", "'2026-10-15T00:00:00Z'"), ("migrated_at", "null")):
                source = content.replace(f"{field}: {fallback}", f"{field}: '{valid}'")
                parse_note(source, path)
                for invalid in ("2026-12-15", "2026-12-15T00:00:00", "2026-12-15 00:00:00Z",
                                "2026-12-15T00:00:00+00:60", "2026-02-29T00:00:00Z"):
                    with self.subTest(field=field, timestamp=invalid), self.assertRaises(MemoryError):
                        parse_note(source.replace(valid, invalid), path)

    def test_description_first_discovery_requires_explicit_id_for_bodies(self):
        import json
        import subprocess
        from memory_markdown import memory_digest, parse_note

        root = fixture_root()
        initialize_memory(root)
        content = note("discovery-note", "project", "BODY_SENTINEL: detailed evidence is not startup context.")
        content = content.replace("scope: test scope", "scope: test scope\ndescription: Use for a scoped discovery test.")
        write_note(root, "project/discovery-note.md", content)
        digest = memory_digest(root)
        self.assertIn("Use for a scoped discovery test.", digest["text"])
        self.assertNotIn("BODY_SENTINEL", json.dumps(digest))
        self.assertLessEqual(len(digest["text"].encode()), 16384)
        for script in ("memory.py", "memory_markdown.py"):
            command = [sys.executable, "-X", "utf8", "-B", str(ROOT / "scripts" / script), "read", "--root", str(root)]
            discovery = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(discovery.returncode, 0, discovery.stdout)
            self.assertNotIn("BODY_SENTINEL", discovery.stdout)
            self.assertNotIn("notes", json.loads(discovery.stdout))
            detail = subprocess.run(command + ["--id", "discovery-note"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(detail.returncode, 0, detail.stdout)
            self.assertIn("BODY_SENTINEL", detail.stdout)
        for invalid in ("", "x" * 241, "first\nsecond"):
            import yaml
            bad = content.replace("description: Use for a scoped discovery test.", "description: " + yaml.safe_dump(invalid, default_style="\"").strip())
            with self.subTest(description=invalid), self.assertRaises(MemoryError):
                parse_note(bad, Path("project/discovery-note.md"))

    def test_index_targets_canonical_path_despite_legacy_duplicate(self):
        root = fixture_root()
        initialize_memory(root)
        write_note(root, "project/sample-note.md", note("sample-note", "project", "Safe."))
        (root / "views").mkdir()
        duplicate = root / "views/sample-note.md"
        duplicate.write_text("Legacy projection; preserve it.", encoding="utf-8")
        index = (root / "MEMORY.md").read_text(encoding="utf-8")
        self.assertIn("[[project/sample-note|sample-note]]", index)
        self.assertEqual(read_memory(root)["index"]["ids"], ["sample-note"])
        self.assertEqual(doctor(root)["status"], "ok")
        self.assertEqual(duplicate.read_text(encoding="utf-8"), "Legacy projection; preserve it.")

    def test_qualified_links_validate_actual_category_and_preserve_old_ids(self):
        root = fixture_root()
        initialize_memory(root)
        write_note(root, "project/target-note.md", note("target-note", "project", "Safe."))
        result = write_note(root, "project/source-note.md", note("source-note", "project",
                            "[[project/target-note.md#Claim|target]] and [[target-note]]."))
        self.assertEqual(result["doctor"]["status"], "ok")
        before = (root / "MEMORY.md").read_bytes()
        for target in ("preferences/target-note", "views/target-note", "../project/target-note"):
            with self.subTest(target=target), self.assertRaisesRegex(MemoryError, "link target"):
                write_note(root, "project/broken-note.md", note("broken-note", "project", f"[[{target}]]"))
        self.assertEqual((root / "MEMORY.md").read_bytes(), before)
        self.assertFalse((root / "project/broken-note.md").exists())
        (root / "MEMORY.md").write_text("- [[preferences/target-note]]", encoding="utf-8")
        self.assertEqual(doctor(root)["status"], "invalid")

    def test_index_uses_lf_and_external_line_ending_changes_remain_visible(self):
        root = fixture_root()
        initialize_memory(root)
        index = root / "MEMORY.md"
        self.assertEqual(index.read_bytes(),
                         b"# Mei Memory\n\n<!-- Bounded index; detail notes live under category folders. -->\n")
        write_note(root, "project/line-ending-note.md", note("line-ending-note", "project", "Stable."))
        original = index.read_bytes()
        self.assertNotIn(b"\r", original)
        external = original.replace(b"\n", b"\r\n")
        index.write_bytes(external)  # Synthetic external-editor change; production files stay untouched.
        result = read_memory(root)["index"]
        self.assertEqual(result["sha256"], hashlib.sha256(external).hexdigest())
        self.assertNotEqual(result["sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(result["ids"], ["line-ending-note"])
        initialize_memory(root)
        self.assertEqual(index.read_bytes(), external)

    def test_doctor_reports_same_id_index_cue_drift_in_one_pass(self):
        import memory_markdown

        root = fixture_root()
        initialize_memory(root)
        original = note("current-note", "project", "Independent evidence.")
        original = original.replace("scope: test scope", "scope: test scope\ndescription: Current navigation cue.")
        write_note(root, "project/current-note.md", original)
        index = root / "MEMORY.md"
        drifted = index.read_bytes().replace(b"Current navigation cue", b"Old navigation cue")
        index.write_bytes(drifted)
        with patch("memory_markdown.read_note", wraps=memory_markdown.read_note) as reads:
            status = doctor(root)
        self.assertEqual(reads.call_count, 1)
        self.assertEqual(status["status"], "invalid")
        self.assertIn("descriptions", status["error"])
        self.assertEqual(index.read_bytes(), drifted)
        self.assertEqual((root / "project/current-note.md").read_bytes(), original.encode())

    def test_invalid_note_diagnostics_do_not_return_frontmatter_values(self):
        import json
        import subprocess
        from memory_markdown import parse_note
        from sync_obsidian import check_vault

        root = fixture_root()
        initialize_memory(root)
        path = root / "project/example-note.md"
        content = note("example-note", "project", "The body is also private.")
        marker = "SYNTHETIC_PRIVATE_DIAG_MARKER"
        cases = (
            ("scope: test scope", f"scope: [{marker}", "invalid frontmatter YAML"),
            ("status: active", f"status: {marker}", "status: enum constraint failed"),
            ("status: active", f"status: 'password: {marker}'", "possible secret"),
            ("scope: test scope", f"scope: !!timestamp {marker}", "invalid frontmatter YAML"),
            ("scope: test scope", f"{marker}: first\n{marker}: second", "duplicate key"),
        )
        for old, new, reason in cases:
            with self.subTest(reason=reason):
                raw = content.replace(old, new)
                path.write_text(raw, encoding="utf-8")
                with self.assertRaisesRegex(MemoryError, reason) as exc:
                    parse_note(raw, path)
                self.assertNotIn(marker, str(exc.exception))
                self.assertIn(reason, doctor(root)["error"])
                health = json.dumps(check_vault(root, memory_root=root))
                self.assertIn(reason, health)
                self.assertNotIn(marker, health)
        command = [sys.executable, "-X", "utf8", "-B", str(ROOT / "scripts/memory.py"),
                   "read", "--root", str(root), "--id", "example-note"]
        result = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertIn("duplicate key", result.stdout)
        self.assertNotIn(marker, result.stdout)
        path.write_text(content + f" [[{marker}]]", encoding="utf-8")
        (root / "MEMORY.md").write_text("- [[project/example-note]]\n", encoding="utf-8")
        health = doctor(root)
        self.assertIn("unsafe or missing link target", health["error"])
        self.assertNotIn(marker, json.dumps(health))

    def test_memory_yaml_loader_preserves_strict_safe_mapping(self):
        import memory_markdown
        import yaml

        class PureLoader(yaml.SafeLoader):
            pass

        PureLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
                                   memory_markdown._construct_unique_mapping)
        path = Path("project/example-note.md")
        content = note("example-note", "project", "正文\n").replace(
            "scope: test scope", "scope: >-\n  Mei memory\n  中文说明\ndescription: '审核后读取'")
        valid = memory_markdown.parse_note(content.replace("\n", "\r\n"), path)
        self.assertEqual(valid["scope"], "Mei memory 中文说明")
        for loader in (memory_markdown._UniqueLoader, PureLoader):
            with patch("memory_markdown._UniqueLoader", loader):
                self.assertEqual(memory_markdown.parse_note(content, path), valid)
                for invalid, reason in (
                    (content.replace("description: '审核后读取'", "scope: duplicate"), "duplicate key"),
                    (content.replace("description: '审核后读取'", "10: invalid"), "keys must be strings"),
                    (content.replace("scope: >-\n  Mei memory\n  中文说明",
                                     "scope: !!python/tuple [one, two]"), "invalid frontmatter YAML"),
                    (content.replace("    locator: test", "    locator: test\n    locator: repeated"), "duplicate key"),
                ):
                    with self.subTest(loader=loader, reason=reason), self.assertRaisesRegex(MemoryError, reason):
                        memory_markdown.parse_note(invalid, path)

    def test_write_is_discoverable_and_invalid_graph_preserves_both_files(self):
        root = fixture_root()
        initialize_memory(root)
        result = write_note(root, "project/small-note.md", note("small-note", "project", "Safe."))
        self.assertEqual(result["doctor"]["status"], "ok")
        self.assertEqual(read_memory(root)["index"]["ids"], ["small-note"])
        before = (root / "MEMORY.md").read_bytes()
        with self.assertRaisesRegex(MemoryError, "link target"):
            write_note(root, "project/broken-note.md", note("broken-note", "project", "[[missing-note]]"))
        self.assertFalse((root / "project/broken-note.md").exists())
        self.assertEqual((root / "MEMORY.md").read_bytes(), before)

    def test_over_cap_and_duplicate_ids_do_not_write_a_note(self):
        root = fixture_root()
        initialize_memory(root)
        write_note(root, "project/sample-note.md", note("sample-note", "project", "Safe."))
        with self.assertRaisesRegex(MemoryError, "duplicate"):
            write_note(root, "domain/sample-note.md", note("sample-note", "domain", "Duplicate."))
        original = (root / "project/sample-note.md").read_bytes()
        with patch("memory_markdown.MAX_INDEX_BYTES", 10):
            with self.assertRaisesRegex(MemoryError, "hard cap"):
                write_note(root, "project/other-note.md", note("other-note", "project", "Safe."))
        self.assertFalse((root / "project/other-note.md").exists())
        self.assertEqual((root / "project/sample-note.md").read_bytes(), original)

    def test_archive_leaves_evidence_but_removes_active_recall(self):
        root = fixture_root()
        initialize_memory(root)
        first = write_note(root, "project/sample-note.md", note("sample-note", "project", "Safe."))
        retired = note("sample-note", "project", "Retired.").replace("status: active", "status: archived")
        write_note(root, "project/sample-note.md", retired, expected_sha256=first["sha256"],
                   approved_content_sha256=hashlib.sha256(retired.encode()).hexdigest())
        self.assertEqual(read_memory(root)["notes"], [])
        self.assertEqual(read_memory(root)["index"]["ids"], [])
        self.assertTrue((root / "project/sample-note.md").is_file())

    def test_index_failure_restores_the_selected_note(self):
        import memory_markdown

        root = fixture_root()
        initialize_memory(root)
        original = memory_markdown._atomic_write
        def fail_index(path, raw, **kwargs):
            if path.name == "MEMORY.md":
                raise OSError("synthetic index failure")
            original(path, raw, **kwargs)
        with patch("memory_markdown._atomic_write", side_effect=fail_index):
            with self.assertRaises(OSError):
                write_note(root, "project/sample-note.md", note("sample-note", "project", "Safe."))
        self.assertFalse((root / "project/sample-note.md").exists())
        self.assertEqual(doctor(root)["status"], "ok")

    def test_configured_root_is_shared_and_governed_review_is_not_a_personal_write(self):
        from memory_markdown import resolve_memory_root

        mei = fixture_root()
        memory = mei / "memory/markdown/personal"
        (mei / "local").mkdir()
        (mei / "local/paths.toml").write_text(f"[paths]\nmemory_root = '{memory}'\n", encoding="utf-8")
        self.assertEqual(resolve_memory_root(mei), memory.resolve())
        initialize_memory(memory)
        content = note("review-note", "project", "Needs a Curator.").replace("status: active", "status: active\nreview_required: true")
        with self.assertRaisesRegex(MemoryError, "governed review"):
            write_note(memory, "project/review-note.md", content)

    def test_initialize_read_and_doctor(self):
        root = fixture_root()
        initialize_memory(root)
        approved = note("architecture-note", "domain", "Architecture details.")
        write_note(root, "domain/architecture-note.md", approved, approved_content_sha256=hashlib.sha256(approved.encode()).hexdigest())
        write_note(root, "preferences/editor-choice.md", note("editor-choice", "preferences", "Prefer small diffs. See [[architecture-note]]."))
        (root / "MEMORY.md").write_text(
            "# Mei Memory\n\n- [[architecture-note]]\n- [[editor-choice]]\n",
            encoding="utf-8",
        )

        result = doctor(root)

        self.assertEqual(result["status"], "ok")
        memory = read_memory(root)
        self.assertEqual([item["memory_id"] for item in memory["notes"]], ["architecture-note", "editor-choice"])

    def test_secret_and_path_mismatch_are_rejected(self):
        root = fixture_root()
        initialize_memory(root)
        with self.assertRaisesRegex(MemoryError, "secret"):
            write_note(root, "profile/private-note.md", note("private-note", "profile", "password: leaked-value"))
        with self.assertRaisesRegex(MemoryError, "does not match"):
            write_note(root, "profile/wrong-name.md", note("profile-note", "profile", "safe"))

    def test_writer_rejects_stale_hash_without_touching_note(self):
        root = fixture_root()
        initialize_memory(root)
        path = root / "project" / "sample-project.md"
        content = note("sample-project", "project", "Initial.")
        write_note(root, "project/sample-project.md", content)
        original = path.read_bytes()
        with self.assertRaisesRegex(MemoryError, "stale note hash"):
            write_note(root, "project/sample-project.md", note("sample-project", "project", "Changed."), expected_sha256="0" * 64)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(hashlib.sha256(original).hexdigest(), read_memory(root)["notes"][0]["sha256"])


if __name__ == "__main__":
    unittest.main()
