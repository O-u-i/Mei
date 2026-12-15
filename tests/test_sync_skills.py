"""Synthetic product/runtime Skill sync; no personal payload or native-host claims."""

import json
import os
import subprocess
import sys
import unittest
import uuid
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from sync_skills import inventory, manifest, public_skill_paths, sync_skills
from mei import _publish


class SkillSyncTests(unittest.TestCase):
    def setUp(self):
        # Retain synthetic fixtures; never recursively delete test directories.
        base = ROOT / ".tmp/skill-sync" / uuid.uuid4().hex
        self.root, self.installed = base / "mei", base / "installed"
        (self.root / "local").mkdir(parents=True)
        (self.root / "registry").mkdir()
        (self.root / "schemas").mkdir()
        self.repo = self.root / "skills/mei-example"
        self.repo.mkdir(parents=True)
        self.local = self.installed / "knowledge-governance/mei-example"
        self.config = self.root / "local/paths.toml"
        self.config.write_text('[paths]\nmei_root = ' + json.dumps(str(self.root)) +
                               '\nskills_root = ' + json.dumps(str(self.installed)) + '\n', encoding="utf-8")
        (self.root / "VERSION").write_text("v2.0.0\n", encoding="utf-8")
        schema = ROOT / "schemas/skill.schema.json"
        (self.root / "schemas/skill.schema.json").write_bytes(schema.read_bytes())
        self.item = {"id": "mei-example", "install": "knowledge-governance/mei-example", "files": ["SKILL.md"]}
        self.manifest = self.root / "skills/manifest.json"
        self.write_manifest()
        self.text = "---\nname: mei-example\ndescription: Exercise a synthetic scoped workflow.\n---\n\n# Example\n"
        (self.repo / "SKILL.md").write_text(self.text, encoding="utf-8")

    def write_manifest(self):
        self.manifest.write_text(json.dumps({"schema_version": 1, "skills": [self.item]}), encoding="utf-8")

    def snapshot(self):
        directories = [self.repo, self.local, self.root / "local", self.root / "registry"]
        return {path: path.read_bytes() for directory in directories if directory.exists()
                for path in directory.rglob("*") if path.is_file()}

    def apply(self, direction, skill_ids=None):
        plan = sync_skills(self.root, skill_ids=skill_ids, direction=direction)
        return sync_skills(self.root, skill_ids=skill_ids, direction=direction, apply=True, expected_plan=plan["plan_sha256"])

    def test_plan_install_export_update_and_noop_preserve_other_records(self):
        unrelated = {"id": "unrelated", "path": str(self.installed / "other/SKILL.md"),
                     "status": "active", "description": "Synthetic unrelated entry"}
        registry = self.root / "registry/skills.yaml"
        registry.write_text(yaml.safe_dump({"version": "v2.0.0", "skills": [unrelated]}), encoding="utf-8")
        before = self.snapshot()
        plan = sync_skills(self.root, direction="to-local")
        self.assertEqual(len(plan["changes"]), 1)
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(self.apply("to-local")["applied"])
        self.assertEqual((self.local / "SKILL.md").read_bytes(), (self.repo / "SKILL.md").read_bytes())
        self.assertEqual(yaml.safe_load(registry.read_text(encoding="utf-8"))["skills"][0], unrelated)
        (self.local / "SKILL.md").write_text(self.text + "Local improvement.\n", encoding="utf-8")
        self.apply("to-repo")
        self.assertIn("Local improvement.", (self.repo / "SKILL.md").read_text(encoding="utf-8"))
        (self.repo / "SKILL.md").write_text(self.text + "Repository improvement.\n", encoding="utf-8")
        self.apply("to-local")
        before = self.snapshot()
        self.assertEqual(self.apply("to-local")["changes"], [])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(sync_skills(self.root)["packages"][0]["status"], "in_sync")
        self.assertTrue(list((self.root / "local/setup-backups").glob("*.bak")))

    def test_first_export_and_unbaselined_different_copies(self):
        self.local.mkdir(parents=True)
        (self.local / "SKILL.md").write_text(self.text + "Installed only.\n", encoding="utf-8")
        plan = sync_skills(self.root, direction="to-repo")
        self.assertEqual(plan["status"], "conflict")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "conflicts"):
            sync_skills(self.root, direction="to-repo", apply=True, expected_plan=plan["plan_sha256"])
        self.assertEqual(self.snapshot(), before)
        (self.repo / "SKILL.md").unlink()  # One explicitly named synthetic file.
        self.apply("to-repo")
        self.assertIn("Installed only.", (self.repo / "SKILL.md").read_text(encoding="utf-8"))

    def test_divergence_wrong_direction_and_deleted_target_never_overwrite(self):
        self.apply("to-local")
        (self.local / "SKILL.md").write_text(self.text + "Local change.\n", encoding="utf-8")
        before = self.snapshot()
        self.assertEqual(sync_skills(self.root, direction="to-local")["status"], "conflict")
        self.assertEqual(self.snapshot(), before)
        (self.repo / "SKILL.md").write_text(self.text + "Different repo change.\n", encoding="utf-8")
        for direction in ("to-local", "to-repo"):
            plan = sync_skills(self.root, direction=direction)
            self.assertTrue(plan["conflicts"])
            before = self.snapshot()
            with self.assertRaisesRegex(ValueError, "conflicts"):
                sync_skills(self.root, direction=direction, apply=True, expected_plan=plan["plan_sha256"])
            self.assertEqual(self.snapshot(), before)
        (self.local / "SKILL.md").unlink()  # No deletion propagation or restoration.
        self.assertIn("deletion", sync_skills(self.root, direction="to-local")["conflicts"][0]["reason"])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            sync_skills(self.root, direction="to-repo")

    def test_reviewed_plan_and_locked_source_recheck_reject_drift(self):
        plan = sync_skills(self.root, direction="to-local")
        with self.assertRaisesRegex(ValueError, "missing or stale"):
            sync_skills(self.root, direction="to-local", apply=True)
        (self.repo / "SKILL.md").write_text(self.text + "After review.\n", encoding="utf-8")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "stale"):
            sync_skills(self.root, direction="to-local", apply=True, expected_plan=plan["plan_sha256"])
        self.assertEqual(self.snapshot(), before)
        plan = sync_skills(self.root, direction="to-local")

        def raced_publish(*args, **kwargs):
            (self.repo / "SKILL.md").write_text(self.text + "Concurrent edit.\n", encoding="utf-8")
            return _publish(*args, **kwargs)

        with patch("sync_skills._publish", side_effect=raced_publish):
            with self.assertRaisesRegex(ValueError, "drift"):
                sync_skills(self.root, direction="to-local", apply=True, expected_plan=plan["plan_sha256"])
        self.assertFalse(self.local.exists())
        self.assertFalse((self.root / "local/skill-sync.json").exists())

    def test_nonportable_or_secret_source_is_not_copied_or_echoed(self):
        for payload in ("Z:/private/example", "/home/example/private", "example@example.invalid", "password=synthetic-value"):
            with self.subTest(payload=payload):
                (self.repo / "SKILL.md").write_text(self.text + payload, encoding="utf-8")
                before = self.snapshot()
                with self.assertRaises(ValueError) as caught:
                    sync_skills(self.root, direction="to-local")
                self.assertNotIn(payload, str(caught.exception))
                self.assertEqual(self.snapshot(), before)
        (self.repo / "SKILL.md").write_text(self.text, encoding="utf-8")
        self.apply("to-local")
        (self.local / "SKILL.md").write_text(self.text + "Z:/private/example", encoding="utf-8")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "nonportable"):
            sync_skills(self.root, direction="to-repo")
        self.assertEqual(self.snapshot(), before)

    def test_manifest_is_exact_and_generated_caches_are_not_payload(self):
        (self.repo / "__pycache__").mkdir()
        (self.repo / "__pycache__/generated.pyc").write_bytes(b"generated")
        self.assertEqual(set(inventory(self.repo, self.item)), {"SKILL.md"})
        self.assertEqual(public_skill_paths(self.root), {"skills/mei-example/SKILL.md"})
        (self.repo / "private-note.md").write_text("Not reviewed product source.", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unreviewed payload"):
            sync_skills(self.root, direction="to-local")
        self.item["install"] = "../outside"
        self.write_manifest()
        with self.assertRaises(ValueError):
            manifest(self.root)

    def test_frontmatter_and_payload_syntax_are_checked_before_writes(self):
        (self.repo / "SKILL.md").write_text(self.text.replace("\n---\n\n# Example", "\n\n# Example"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "frontmatter"):
            sync_skills(self.root, direction="to-local")
        (self.repo / "SKILL.md").write_bytes(self.text.replace("\n", "\r\n").encode())
        self.item["files"].append("agents/openai.yaml")
        self.write_manifest()
        (self.repo / "agents").mkdir()
        (self.repo / "agents/openai.yaml").write_text("interface: [broken", encoding="utf-8")
        before = self.snapshot()
        with self.assertRaises(yaml.YAMLError):
            sync_skills(self.root, direction="to-local")
        self.assertEqual(self.snapshot(), before)
        (self.repo / "agents/openai.yaml").write_text("policy:\n  allow_implicit_invocation: true\n", encoding="utf-8")
        self.apply("to-local")
        self.assertEqual((self.local / "SKILL.md").read_bytes(), (self.repo / "SKILL.md").read_bytes())

    def test_reparse_payload_and_configured_escape_are_rejected(self):
        self.config.write_text(self.config.read_text(encoding="utf-8") + '\n[skills]\nmei_example = ' +
                               json.dumps(str(self.root / "outside/SKILL.md")), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "escapes skills_root"):
            sync_skills(self.root, direction="to-local")
        with patch("check_continuity._is_reparse_point", side_effect=lambda path: path == self.repo):
            with self.assertRaisesRegex(ValueError, "symlink|junction"):
                inventory(self.repo, self.item)

    def test_actual_symlink_payload_is_rejected_when_host_supports_it(self):
        target = self.repo / "SKILL.md"
        saved = self.repo / "original.md"
        saved.write_bytes(target.read_bytes())
        target.unlink()  # One named file, then a synthetic link if the host allows it.
        try:
            os.symlink(saved, target)
        except OSError as exc:
            self.skipTest(f"host does not allow synthetic symlink creation: {exc}")
        with self.assertRaisesRegex(ValueError, "symlink|junction"):
            inventory(self.repo, self.item)

    def test_interrupted_publication_does_not_advance_baseline_and_is_retryable(self):
        self.item["files"].append("references/case.md")
        self.write_manifest()
        (self.repo / "references").mkdir()
        (self.repo / "references/case.md").write_text("Synthetic case.\n", encoding="utf-8")
        plan = sync_skills(self.root, direction="to-local")
        from checkpoint_continuity import _replace_record

        def interrupted(path, raw):
            if path.name == "case.md":
                raise OSError("synthetic interruption")
            _replace_record(path, raw)

        with patch("mei._replace_record", side_effect=interrupted):
            with self.assertRaisesRegex(OSError, "interruption"):
                sync_skills(self.root, direction="to-local", apply=True, expected_plan=plan["plan_sha256"])
        self.assertFalse((self.root / "local/skill-sync.json").exists())
        self.apply("to-local")
        self.assertEqual(sync_skills(self.root)["packages"][0]["status"], "in_sync")

    def test_manifest_and_git_allowlist_expose_only_product_files(self):
        from check_public_git import public_path
        allowed = public_skill_paths(ROOT) | {"skills/manifest.json", "scripts/sync_skills.py", "tests/test_sync_skills.py"}
        for name in sorted(allowed):
            self.assertTrue(public_path(name), name)
            ignored = subprocess.run(["git", "check-ignore", "--no-index", "--quiet", name], cwd=ROOT)
            self.assertEqual(ignored.returncode, 1, name)
        for name in ("skills/mei-continuity/private-note.md", "skills/candidates/note.md",
                     "registry/skills.yaml", "local/paths.toml", "local/skill-sync.json",
                     "memory/episodic/private-project/.gitkeep", "skills/private-tool/.gitkeep",
                     "trajectories/private-incident/.gitkeep"):
            self.assertFalse(public_path(name), name)
            ignored = subprocess.run(["git", "check-ignore", "--no-index", "--quiet", name], cwd=ROOT)
            self.assertEqual(ignored.returncode, 0, name)

    def test_public_check_reads_staged_placeholder_not_just_worktree(self):
        import check_public_git

        def git(*args, input=None):
            return subprocess.run(["git", *args], cwd=self.root, input=input,
                                  capture_output=True, check=True).stdout

        def run_check():
            with patch.object(check_public_git, "ROOT", self.root), \
                    redirect_stdout(StringIO()), redirect_stderr(StringIO()) as errors:
                result = check_public_git.main()
            return result, errors.getvalue()

        git("init", "--quiet")
        (self.root / ".gitignore").write_text("/local/\n", encoding="utf-8")
        name = "memory/episodic/.gitkeep"
        path = self.root / name
        path.parent.mkdir(parents=True)
        path.write_bytes(b"synthetic-staged-content\n")
        git("add", "--", name)
        path.write_bytes(b"")
        status, error = run_check()
        self.assertEqual(status, 1, error)
        self.assertIn(name, error)
        self.assertNotIn("synthetic-staged-content", error)

        git("add", "--", name)
        self.assertEqual(run_check(), (0, ""))
        private_name = "memory/episodic/private-project/.gitkeep"
        private = self.root / private_name
        private.parent.mkdir()
        private.touch()
        git("add", "--", private_name)
        status, error = run_check()
        self.assertEqual(status, 1)
        self.assertIn("Paths outside public scaffold", error)
        git("reset", "--", private_name)
        private.unlink()  # Remove this one explicitly named synthetic file only.
        link_blob = git("hash-object", "-w", "--stdin", input=b"synthetic-target").decode().strip()
        git("update-index", "--add", "--cacheinfo", f"120000,{link_blob},README.md")
        status, error = run_check()
        self.assertEqual(status, 1)
        self.assertIn("README.md", error)
        self.assertNotIn("synthetic-target", error)

    def test_repository_validation_rejects_enrolled_copy_drift(self):
        from memory_markdown import initialize_memory
        from rebuild_registry import expected_registry
        from validate_repository import validate_repository
        memory = self.root / "memory/markdown"
        self.config.write_text(self.config.read_text(encoding="utf-8") +
                               'codex_home = ' + json.dumps(str(self.installed.parent / "host")) +
                               '\ninbox = ' + json.dumps(str(self.root / "trajectories/inbox")) +
                               '\nmemory_root = ' + json.dumps(str(memory)) + '\n', encoding="utf-8")
        (self.root / "README.md").write_text("# Mei v2.0.0\n", encoding="utf-8")
        initialize_memory(memory)
        (self.root / "registry/memory.yaml").write_text(yaml.safe_dump(expected_registry(self.root)), encoding="utf-8")
        (self.root / "registry/projects.yaml").write_text(yaml.safe_dump({"version": "v2.0.0", "projects": []}), encoding="utf-8")
        second = dict(self.item, id="mei-second", install="knowledge-governance/mei-second")
        self.manifest.write_text(json.dumps({"schema_version": 1, "skills": [self.item, second]}), encoding="utf-8")
        other = self.root / "skills/mei-second"
        other.mkdir()
        (other / "SKILL.md").write_text(self.text.replace("mei-example", "mei-second"), encoding="utf-8")
        self.apply("to-local", ["mei-example"])
        validate_repository(self.root)
        self.assertFalse((self.installed / second["install"]).exists())
        (self.repo / "SKILL.md").write_text(self.text + "Repository update.\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "copies differ"):
            validate_repository(self.root)
        self.apply("to-local", ["mei-example"])
        validate_repository(self.root)
        (self.local / "SKILL.md").write_text(self.text + "Runtime update.\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "copies differ"):
            validate_repository(self.root)
        self.apply("to-repo", ["mei-example"])
        validate_repository(self.root)


if __name__ == "__main__":
    unittest.main()
