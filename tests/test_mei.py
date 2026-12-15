"""Synthetic enrollment, permissions plans and compact/readback acceptance.

No fixture event is evidence of an actual GUI event or native hook trust.
"""
import hashlib
import json
import os
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from tests.test_continuity import ContinuityFixture, fixture_root
from scripts.mei import setup, attach, status, save_enrolled
from check_continuity import ContinuityError, load_context
from continuity_adapters import select_context
from continuity_handoff import save_handoff
from sync_continuity import handle_lifecycle_event

ROOT = Path(__file__).resolve().parents[1]


class EnrollmentTests(unittest.TestCase):
    def test_handoff_readback_exposes_foreign_writer_without_mutation(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui2",
                   session_id="session-old", role="writer", apply=True)
            paths = [fixture.context_dir / name for name in ("project.json", "checkpointer.json")]
            paths += [fixture.mei / "registry/continuity.yaml",
                      fixture.mei / f"local/attachments/{fixture.repo_id}.json"]
            before = {path: path.read_bytes() for path in paths}
            env = dict(os.environ, CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="session-new")
            with patch.dict(os.environ, env):
                hint = status(fixture.mei, fixture.repo)["handoff"]
                self.assertEqual(hint["role"], "observer")
                self.assertFalse(hint["can_save"])
                self.assertEqual(hint["required_action"], "explicit_clean_takeover")
                self.assertEqual(hint["registered_writer"], {"host": "gui2", "session_id": "session-old"})
                self.assertFalse(hint["latest_progress_verified"])
                # The installed check dispatches to this CLI, not enrollment status.
                child = subprocess.run([sys.executable, "-X", "utf8", "-B",
                    str(ROOT / "scripts/check_continuity.py"), "--mei-root", str(fixture.mei),
                    "--repo-root", str(fixture.repo), "--context-id", "shared", "--host", "gui2"],
                    capture_output=True, encoding="utf-8", env=env)
                self.assertEqual(child.returncode, 0, child.stderr)
                readback = json.loads(child.stdout)
                self.assertEqual(readback["status"], "clean")
                self.assertEqual(readback["handoff"], hint)
                self.assertEqual(hint["current_host"], "gui1")  # --host is not identity.
            self.assertEqual({path: path.read_bytes() for path in paths}, before)
            # Explicit receiving authorization is represented by plan then apply;
            # changing enrollment alone must not pretend to save new semantics.
            plan = attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                          session_id="session-new", role="writer", takeover=True)
            self.assertTrue(plan["changed_files"])
            self.assertEqual({path: path.read_bytes() for path in paths}, before)
            source = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                   session_id="session-new", role="writer", takeover=True, apply=True)
            self.assertEqual(load_context(fixture.repo, "shared", mei_root=fixture.mei)["project_sha256"],
                             source["project_sha256"])
            project = dict(source["project"], next_step="Receiving agent verified the bounded handoff.")
            saved = save_handoff(fixture.repo, "shared", source, project,
                                 mei_root=fixture.mei, writer_session_id="gui1-session-new")
            self.assertEqual(saved["status"], "handoff_saved")
            with patch.dict(os.environ, env):
                received = status(fixture.mei, fixture.repo)
            final = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            self.assertEqual(final["project"]["next_step"], project["next_step"])
            self.assertEqual(final["status"], "clean")
            self.assertNotEqual(final["project_sha256"], source["project_sha256"])
            self.assertEqual(final["checkpointer"]["generation"], final["checkpointer"]["synced_generation"])
            self.assertEqual(final["checkpointer"]["writer_session_id"], "gui1-session-new")
            self.assertEqual(received["handoff"]["role"], "writer")

    def test_handoff_save_hint_respects_identity_and_recovery(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            self.assertEqual(status(fixture.mei, fixture.repo)["handoff"]["required_action"],
                             "explicit_enrollment_required")
            attach(fixture.mei, fixture.repo, context_id="shared", apply=True)
            with patch.dict(os.environ, CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="session-a"):
                self.assertEqual(status(fixture.mei, fixture.repo)["handoff"]["required_action"],
                                 "explicit_writer_selection")
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                   session_id="session-a", role="writer", apply=True)
            with patch.dict(os.environ, CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="session-a"):
                hint = status(fixture.mei, fixture.repo)["handoff"]
                self.assertEqual(hint["role"], "writer")
                self.assertTrue(hint["can_save"])
                self.assertEqual(hint["required_action"], "save_and_read_back")
                from continuity_adapters import handoff_status
                clean = load_context(fixture.repo, "shared", mei_root=fixture.mei)
                for state in ("stale", "conflict", "completed", "retired"):
                    hint = handoff_status(fixture.repo, dict(clean, status=state), mei_root=fixture.mei)
                    self.assertFalse(hint["can_save"])
                    self.assertEqual(hint["required_action"], "terminal_context" if state in
                                     {"completed", "retired"} else "explicit_recovery_required")
                other = handoff_status(fixture.repo, dict(clean, context_id="other"), mei_root=fixture.mei)
                self.assertIsNone(other["registered_writer"])
                self.assertEqual(other["required_action"], "select_attached_context")
                with patch.dict(os.environ, CODEX_HOME=str(directory / "unknown-home")):
                    hint = status(fixture.mei, fixture.repo)["handoff"]
                    self.assertFalse(hint["can_save"])
                    self.assertEqual(hint["required_action"], "verify_current_identity")
                with patch.dict(os.environ, CODEX_THREAD_ID="", CODEX_SESSION_ID=""):
                    self.assertFalse(status(fixture.mei, fixture.repo)["handoff"]["can_save"])
                handle_lifecycle_event(fixture.repo, "shared", "user_prompt_submit",
                                       mei_root=fixture.mei, writer_session_id="gui1-session-a")
                self.assertTrue(status(fixture.mei, fixture.repo)["handoff"]["can_save"])
                with patch.dict(os.environ, CODEX_THREAD_ID="session-b"):
                    hint = status(fixture.mei, fixture.repo)["handoff"]
                    self.assertFalse(hint["can_save"])
                    self.assertEqual(hint["required_action"], "source_writer_save_required")
                handle_lifecycle_event(fixture.repo, "shared", "precompact_auto",
                                       mei_root=fixture.mei, writer_session_id="gui1-session-a")
                hint = status(fixture.mei, fixture.repo)["handoff"]
                self.assertFalse(hint["can_save"])
                self.assertEqual(hint["required_action"], "explicit_recovery_required")

    def test_status_separates_readiness_from_latest_hook_and_does_not_read_bodies(self):
        import io
        from contextlib import redirect_stdout
        from scripts.mei import main

        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            setup(fixture.mei, ["gui1", "gui2"], apply=True)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui2", role="writer",
                   session_id="source-writer", apply=True)
            receipt = fixture.mei / f"local/hook-events/{fixture.repo_id}/gui2/UserPromptSubmit.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_text(json.dumps({
                "event": "UserPromptSubmit", "host": "gui2", "repo_id": fixture.repo_id,
                "reason": "observer", "outcome": "skipped", "recorded": False,
                "session_sha256": hashlib.sha256(b"observer").hexdigest(),
            }), encoding="utf-8")
            before = receipt.read_bytes()
            with patch.dict(os.environ, CODEX_HOME=str(homes[1]), CODEX_THREAD_ID="observer"):
                result = status(fixture.mei, fixture.repo)
                self.assertTrue(result["events"]["gui2"]["UserPromptSubmit"]["same_current_session"])
                self.assertEqual(result["readiness"]["record_integrity"], "matches_saved_record")
                self.assertEqual(result["readiness"]["progress_coverage"], "not_verified")
                self.assertEqual(result["readiness"]["write_eligibility"], "not_eligible")
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    self.assertEqual(main(["status", "--mei-root", str(fixture.mei),
                                           "--repo-root", str(fixture.repo), "--explain"]), 0)
                surface = stdout.getvalue()
                self.assertIn("gui2 UserPromptSubmit: observer (current session)", surface)
                self.assertIn("unobserved", surface)
                self.assertNotIn("source-writer", surface)
                self.assertNotIn(fixture.project["goal"], surface)
            self.assertEqual(receipt.read_bytes(), before)

    def test_recovery_hint_distinguishes_owner_without_granting_save(self):
        from continuity_adapters import handoff_status

        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                   session_id="session-a", role="writer", apply=True)
            handle_lifecycle_event(fixture.repo, "shared", "precompact_auto",
                                   mei_root=fixture.mei, writer_session_id="gui1-session-a")
            debt = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            paths = [fixture.context_dir / name for name in ("project.json", "checkpointer.json")]
            paths += [fixture.mei / "registry/continuity.yaml",
                      fixture.mei / f"local/attachments/{fixture.repo_id}.json"]
            before = {path: path.read_bytes() for path in paths}

            def verify(state, recovery_action, *, role="writer"):
                hint = handoff_status(fixture.repo, state, mei_root=fixture.mei)
                self.assertEqual(hint["role"], role)
                self.assertFalse(hint["can_save"])
                self.assertFalse(hint["authorization_verified"])
                self.assertEqual(hint["required_action"], "explicit_recovery_required")
                self.assertEqual(hint["recovery_action"], recovery_action)
                return hint

            with patch.dict(os.environ, CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="session-a"):
                verify(debt, "current_writer_reviewed_reconcile_requires_explicit_authorization")
                verify(dict(debt, status="conflict"), "inspect_conflict_and_reread")
                verify(dict(debt, status="stale"), "repair_stable_refs_and_reread")
                verify(dict(debt, project=dict(debt["project"], status="completed")),
                       "completion_lifecycle_review_required")
                verify(dict(debt, context_id="other"), "select_attached_context", role="observer")
                with patch("continuity_adapters._attachment", return_value=None):
                    verify(debt, "explicit_enrollment_required", role="observer")
                with patch("continuity_adapters._attachment", return_value={"context_id": "shared", "writer": None}):
                    verify(debt, "scoped_maintenance_recovery_required", role="observer")
                with patch.dict(os.environ, CODEX_THREAD_ID="session-b"):
                    expected = verify(debt, "source_writer_recovery_required", role="observer")
                    child = subprocess.run([sys.executable, "-X", "utf8", "-B",
                        str(ROOT / "scripts/check_continuity.py"), "--mei-root", str(fixture.mei),
                        "--repo-root", str(fixture.repo), "--context-id", "shared"],
                        capture_output=True, encoding="utf-8")
                    self.assertEqual(child.returncode, 0, child.stderr)
                    self.assertEqual(json.loads(child.stdout)["handoff"], expected)
                with patch.dict(os.environ, CODEX_HOME=str(directory / "unknown-home")):
                    verify(debt, "verify_current_identity", role="observer")
            self.assertEqual({path: path.read_bytes() for path in paths}, before)

    def test_attach_and_transfer_never_read_or_write_host_config(self):
        from scripts.mei import _bytes as read_bytes

        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            original = {home / "config.toml": (home / "config.toml").read_bytes() for home in homes}

            def deny_config(path):
                if path in original:
                    raise PermissionError("host config is not an attach dependency")
                return read_bytes(path)

            with patch("scripts.mei._bytes", side_effect=deny_config):
                attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                       session_id="session-a", role="writer", apply=True)
                attach(fixture.mei, fixture.repo, context_id="shared", host="gui2",
                       session_id="session-b", role="writer", takeover=True, apply=True)
            self.assertEqual({path: path.read_bytes() for path in original}, original)
            attachment = json.loads((fixture.mei / f"local/attachments/{fixture.repo_id}.json").read_bytes())
            self.assertNotIn("permission_profile", attachment)
            self.assertEqual(attachment["writer"], {"host": "gui2", "session_id": "session-b"})

    def test_attach_preserves_both_host_configs(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            original = (homes[0] / "config.toml").read_bytes()
            plan = attach(fixture.mei, fixture.repo, context_id="shared",
                          host="gui2", session_id="session-b", role="writer")
            self.assertNotIn(str(homes[0] / "config.toml"), plan["changed_files"])
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui2",
                   session_id="session-b", role="writer", apply=True)
            self.assertEqual((homes[0] / "config.toml").read_bytes(), original)
            self.assertEqual((homes[1] / "config.toml").read_bytes(), original)

    def test_lifecycle_and_receipts_use_existing_permissions_and_writer(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            setup(fixture.mei, ["gui1"], apply=True)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                   session_id="session-a", role="writer", apply=True)
            command = [sys.executable, "-X", "utf8", "-B", str(ROOT / "scripts/continuity_adapters.py"),
                       "--mei-root", str(fixture.mei), "--host", "gui1"]
            envelope = {"hook_event_name": "UserPromptSubmit", "session_id": "session-a",
                        "cwd": str(fixture.repo), "prompt": "PRIVATE-SYNTHETIC-PROMPT"}
            env = dict(os.environ, CODEX_HOME=str(homes[0]))
            child = subprocess.run(command, input=json.dumps(envelope), capture_output=True, encoding="utf-8", env=env)
            self.assertEqual(child.returncode, 0, child.stderr)
            self.assertTrue(json.loads(child.stdout)["continue"])
            after = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            self.assertEqual(after["status"], "dirty")
            receipt = status(fixture.mei, fixture.repo)["events"]["gui1"]["UserPromptSubmit"]
            self.assertEqual(receipt["stage"], "finished")
            self.assertNotIn("PRIVATE-SYNTHETIC-PROMPT", json.dumps(receipt))
            envelope["session_id"] = "foreign"
            child = subprocess.run(command, input=json.dumps(envelope), capture_output=True, encoding="utf-8", env=env)
            self.assertEqual(child.returncode, 0, child.stderr)
            self.assertEqual(load_context(fixture.repo, "shared", mei_root=fixture.mei), after)
            envelope["session_id"] = "session-a"
            child = subprocess.run(command, input=json.dumps(envelope), capture_output=True, encoding="utf-8",
                                   env=dict(os.environ, CODEX_HOME=str(homes[1])))
            self.assertEqual(child.returncode, 0, child.stderr)
            self.assertEqual(load_context(fixture.repo, "shared", mei_root=fixture.mei), after)

    def test_writer_transfer_rechecks_dirty_state_and_queued_old_writes(self):
        from contextlib import contextmanager
        from scripts.mei import _context_lock as real_lock

        with fixture_root() as directory:
            fixture, _ = self.fixture(directory)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                   session_id="session-a", role="writer", apply=True)
            before = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            attachment = fixture.mei / f"local/attachments/{fixture.repo_id}.json"
            original = attachment.read_bytes()

            @contextmanager
            def prompt_arrives(directory, timeout):
                if directory == fixture.context_dir:
                    handle_lifecycle_event(fixture.repo, "shared", "user_prompt_submit",
                                           mei_root=fixture.mei, writer_session_id="gui1-session-a")
                with real_lock(directory, timeout):
                    yield

            with patch("scripts.mei._context_lock", prompt_arrives):
                with self.assertRaisesRegex(ContinuityError, "context changed"):
                    attach(fixture.mei, fixture.repo, context_id="shared", host="gui2",
                           session_id="session-b", role="writer", takeover=True, apply=True)
            self.assertEqual(attachment.read_bytes(), original)
            dirty = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            save_handoff(fixture.repo, "shared", dirty, dirty["project"],
                         mei_root=fixture.mei, writer_session_id="gui1-session-a")
            clean = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui2",
                   session_id="session-b", role="writer", takeover=True, apply=True)
            for operation in (
                lambda: save_handoff(fixture.repo, "shared", clean, before["project"],
                                     mei_root=fixture.mei, writer_session_id="gui1-session-a"),
                lambda: handle_lifecycle_event(fixture.repo, "shared", "user_prompt_submit",
                                               mei_root=fixture.mei, writer_session_id="gui1-session-a"),
            ):
                with self.assertRaisesRegex(ContinuityError, "enrolled writer changed"):
                    operation()
            self.assertEqual(load_context(fixture.repo, "shared", mei_root=fixture.mei), clean)

    def fixture(self, directory):
        fixture = ContinuityFixture(directory)
        (fixture.mei / "local").mkdir()
        skills = directory / "skills"
        skills.mkdir()
        homes = [directory / host for host in ("gui1", "gui2")]
        for home in homes:
            home.mkdir()
            (home / "config.toml").write_text('default_permissions = ":read-only"\n', encoding="utf-8")
        (fixture.mei / "local/paths.toml").write_text(
            f"[paths]\nmei_root = '{fixture.mei}'\nskills_root = '{skills}'\n"
            f"codex_home_gui1 = '{homes[0]}'\ncodex_home_gui2 = '{homes[1]}'\n", encoding="utf-8")
        return fixture, homes

    def test_setup_is_plan_first_and_idempotent_preserving_unrelated_hooks(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            original = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "unrelated"}]}]}}
            hooks = homes[0] / "hooks.json"
            hooks.write_text(json.dumps(original), encoding="utf-8")
            before = hooks.read_bytes()
            plan = setup(fixture.mei, ["gui1", "gui2"])
            self.assertTrue(plan["changed_files"])
            self.assertEqual(hooks.read_bytes(), before)
            self.assertFalse((fixture.mei / "local/host-setup.json").exists())
            setup(fixture.mei, ["gui1", "gui2"], apply=True)
            self.assertEqual(json.loads(hooks.read_bytes())["hooks"]["Stop"][0], original["hooks"]["Stop"][0])
            rerun = setup(fixture.mei, ["gui1", "gui2"], apply=True)
            self.assertEqual(rerun["changed_files"], [])
            self.assertFalse(rerun["live_compact_verified"])

    def test_existing_context_attachment_is_readonly_by_default_and_single_writer(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            setup(fixture.mei, ["gui1", "gui2"], apply=True)
            attach(fixture.mei, fixture.repo, context_id="shared", apply=True)
            before = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            self.assertIsNone(status(fixture.mei, fixture.repo)["writer"])
            self.assertEqual(select_context(fixture.repo, mei_root=fixture.mei)["selection"], "explicit_attachment")
            result = attach(fixture.mei, fixture.repo, context_id="shared", apply=True)
            self.assertEqual(result["changed_files"], [])
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1", session_id="session-a", role="writer", apply=True)
            with self.assertRaises(ContinuityError):
                attach(fixture.mei, fixture.repo, context_id="shared", host="gui2", session_id="session-b", role="writer", apply=True)
            self.assertEqual(load_context(fixture.repo, "shared", mei_root=fixture.mei), before)
            for home in homes:
                text = (home / "config.toml").read_text()
                self.assertEqual(text, 'default_permissions = ":read-only"\n')
                self.assertNotIn("trusted_hash", text)

    def test_new_project_context_creation_keeps_existing_semantic_bytes(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            repo = directory / "another-project"
            repo.mkdir()
            subprocess.run(["git", "init", "--quiet", str(repo)], check=True)
            project_path = fixture.context_dir / "project.json"
            before = project_path.read_bytes()
            setup(fixture.mei, ["gui1", "gui2"], apply=True)
            plan = attach(fixture.mei, repo, goal="Explicit test task.")
            self.assertEqual(len(plan["technical_index_rebase"]), 1)
            attach(fixture.mei, repo, goal="Explicit test task.", apply=True)
            self.assertEqual(project_path.read_bytes(), before)
            self.assertEqual(load_context(fixture.repo, "shared", mei_root=fixture.mei)["status"], "clean")
            self.assertEqual(attach(fixture.mei, repo, apply=True)["changed_files"], [])

    def test_agent_save_then_automatic_compact_and_readback_keeps_payload(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            setup(fixture.mei, ["gui1", "gui2"], apply=True)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1", session_id="session-a", role="writer", apply=True)
            handle_lifecycle_event(fixture.repo, "shared", "user_prompt_submit", mei_root=fixture.mei, writer_session_id="gui1-session-a")
            snapshot = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            project = dict(snapshot["project"], next_step="Resume the current agent's explicitly bounded task.")
            saved = save_handoff(fixture.repo, "shared", snapshot, project, mei_root=fixture.mei, writer_session_id="gui1-session-a")
            self.assertEqual(saved["status"], "handoff_saved")
            clean = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            self.assertEqual(clean["status"], "clean")
            handle_lifecycle_event(fixture.repo, "shared", "precompact_auto", mei_root=fixture.mei, writer_session_id="gui1-session-a")
            records = [fixture.context_dir / name for name in ("project.json", "checkpointer.json")]
            records.append(fixture.mei / "registry/continuity.yaml")
            before = {path: path.read_bytes() for path in records}
            cli = [sys.executable, "-X", "utf8", "-B"]
            env = dict(os.environ, CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="session-a")
            # Use attachment-based selection as the native hook command does.
            command = [*cli, str(ROOT / "scripts/continuity_adapters.py"), "--mei-root", str(fixture.mei), "--host", "gui1"]
            envelope = {"cwd": str(fixture.repo), "session_id": "session-a"}
            child = subprocess.run(command, input=json.dumps(dict(envelope, hook_event_name="PostCompact", trigger="auto")),
                                   capture_output=True, encoding="utf-8", env=env)
            self.assertEqual(child.returncode, 0, child.stderr)
            self.assertEqual(json.loads(child.stdout), {"continue": True})
            receipt = status(fixture.mei, fixture.repo)["events"]["gui1"]["PostCompact"]
            self.assertEqual(receipt["stage"], "finished")
            self.assertEqual(receipt["reason"], "compact_observed")
            self.assertEqual(receipt["trigger"], "auto")
            self.assertEqual(receipt["context_id"], fixture.context_id)
            self.assertEqual(receipt["status"], "needs_reconcile")
            self.assertEqual(receipt["generation"], clean["checkpointer"]["generation"] + 1)
            self.assertEqual(receipt["synced_generation"], clean["checkpointer"]["synced_generation"])
            self.assertFalse(receipt["native_event_verified"])

            start = subprocess.run(command, input=json.dumps(dict(envelope, hook_event_name="SessionStart", source="compact")),
                                   capture_output=True, encoding="utf-8", env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            wire = json.loads(start.stdout)
            self.assertNotIn("systemMessage", wire)
            self.assertEqual(wire["hookSpecificOutput"]["hookEventName"], "SessionStart")
            cue = json.loads(wire["hookSpecificOutput"]["additionalContext"])
            self.assertNotIn("project", cue)
            self.assertNotIn(project["next_step"], start.stdout)
            check = cue["continuity_check"]
            self.assertEqual(check["source"], "compact")
            self.assertEqual(check["status"], "pending_agent_readback")
            self.assertFalse(check["checkpoint_allowed"])
            self.assertFalse(check["recovery_verified"])
            self.assertFalse(check["latest_progress_verified"])
            expected = check["expected"]
            self.assertEqual(expected["project_sha256"], clean["project_sha256"])
            self.assertEqual(expected["index_sha256"], clean["index_sha256"])
            self.assertEqual(expected["generation"], receipt["generation"])
            self.assertEqual(expected["synced_generation"], receipt["synced_generation"])

            read = subprocess.run([*cli, str(ROOT / "scripts/check_continuity.py"),
                                   "--mei-root", str(fixture.mei), "--repo-root", str(fixture.repo),
                                   "--context-id", expected["context_id"], "--selected-only",
                                   "--expect-repo-id", expected["repo_id"],
                                   "--expect-project-sha256", expected["project_sha256"],
                                   "--expect-index-sha256", expected["index_sha256"],
                                   "--expect-generation", str(expected["generation"]),
                                   "--expect-synced-generation", str(expected["synced_generation"])],
                                  capture_output=True, encoding="utf-8", env=env)
            self.assertEqual(read.returncode, 0, read.stderr)
            result = json.loads(read.stdout)
            self.assertEqual(result["status"], "needs_reconcile")
            self.assertEqual(result["project"], clean["project"])
            self.assertEqual(result["project"]["next_step"], project["next_step"])
            self.assertEqual(result["readback"]["status"], "matches_expected")
            self.assertFalse(result["readback"]["generation_changed"])
            self.assertEqual(result["readback"]["progress_coverage"], "not_verified")
            self.assertFalse(result["readback"]["saved_task_authorized"])
            self.assertFalse(result["handoff"]["can_save"])
            self.assertEqual({path: path.read_bytes() for path in records}, before)

    def test_compact_cue_can_verify_saved_bytes_without_resuming_or_verifying_progress(self):
        case = json.loads((ROOT / "evals/cases/context-recall.json").read_text(encoding="utf-8"))["continuity"]
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui2",
                   session_id="source", role="writer", apply=True)
            snapshot = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            reviewed = dict(snapshot["project"], next_step=case["old_saved_next_step"],
                            blockers=[case["unknown_effect"]])
            self.assertEqual(save_handoff(fixture.repo, "shared", snapshot, reviewed,
                                         mei_root=fixture.mei, writer_session_id="gui2-source")["status"], "handoff_saved")
            handle_lifecycle_event(fixture.repo, "shared", "precompact_auto",
                                   mei_root=fixture.mei, writer_session_id="gui2-source")
            cp_path = fixture.context_dir / "checkpointer.json"
            before = cp_path.read_bytes()
            env = dict(os.environ, CODEX_HOME=str(homes[1]), CODEX_THREAD_ID="observer")
            cli = [sys.executable, "-X", "utf8", "-B"]
            child = subprocess.run([*cli, str(ROOT / "scripts/continuity_adapters.py"),
                                    "--mei-root", str(fixture.mei)], capture_output=True, encoding="utf-8", env=env,
                                   input=json.dumps({"hook_event_name": "SessionStart", "source": "compact",
                                                     "cwd": str(fixture.repo), "session_id": "observer"}))
            self.assertEqual(child.returncode, 0, child.stderr)
            cue = json.loads(json.loads(child.stdout)["hookSpecificOutput"]["additionalContext"])
            check = cue["continuity_check"]
            self.assertNotIn("project", cue)
            self.assertNotIn(case["old_saved_next_step"], child.stdout)
            self.assertNotIn(case["unknown_effect"], child.stdout)
            self.assertEqual(check["saved_task_authorized"], case["authorizes_saved_task"])
            expected = check["expected"]
            opts = [*cli, str(ROOT / "scripts/check_continuity.py"), "--mei-root", str(fixture.mei),
                    "--repo-root", str(fixture.repo), "--context-id", expected["context_id"], "--selected-only"]
            for drift in (False, True):
                cause = "0" * 64 if drift else expected["project_sha256"]
                read = subprocess.run([*opts, "--expect-repo-id", expected["repo_id"],
                                       "--expect-project-sha256", cause, "--expect-index-sha256", expected["index_sha256"],
                                       "--expect-synced-generation", str(expected["synced_generation"]),
                                       "--expect-generation", str(expected["generation"])],
                                      capture_output=True, encoding="utf-8", env=env)
                self.assertEqual(read.returncode, 2 if drift else 0, read.stderr)
                result = json.loads(read.stdout)
                self.assertNotIn("index", result)
                self.assertEqual(result["readback"]["status"], "drift" if drift else case["readback_status"])
                self.assertEqual(result["readback"]["saved_task_authorized"], case["authorizes_saved_task"])
                self.assertEqual(result["readback"]["progress_coverage"], case["coverage_status"])
                self.assertEqual(result["project"]["blockers"], [case["unknown_effect"]])
                self.assertEqual(result["status"], "needs_reconcile")
                self.assertFalse(result["handoff"]["can_save"])
            self.assertEqual(cp_path.read_bytes(), before)

    def test_enrolled_save_uses_existing_permissions_and_preserves_guards(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                   session_id="session-a", role="writer", apply=True)
            snapshot = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            project = dict(snapshot["project"], next_step="Verified current writer saved this handoff.")
            snapshot_path, project_path = directory / "snapshot.json", directory / "project.json"
            snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
            project_path.write_text(json.dumps(project), encoding="utf-8")
            records = [fixture.context_dir / name for name in ("project.json", "checkpointer.json")]
            before = {path: path.read_bytes() for path in records}
            with patch.dict(os.environ, CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="wrong"):
                with self.assertRaises(ContinuityError):
                    save_enrolled(fixture.mei, fixture.repo, "shared", snapshot_path, project_path,
                                  writer_session_id="gui1-session-a")
            self.assertEqual({path: path.read_bytes() for path in records}, before)
            with patch.dict(os.environ, CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="session-a"):
                result = save_enrolled(fixture.mei, fixture.repo, "shared", snapshot_path, project_path,
                                       writer_session_id="gui1-session-a")
                self.assertEqual(result["status"], "handoff_saved")
                saved = load_context(fixture.repo, "shared", mei_root=fixture.mei)
                self.assertEqual(saved["project"]["next_step"], project["next_step"])
                self.assertEqual(saved["status"], "clean")
                self.assertEqual(saved["checkpointer"]["generation"], saved["checkpointer"]["synced_generation"])
                saved_bytes = {path: path.read_bytes() for path in records}
                with self.assertRaisesRegex(ContinuityError, "handoff_conflict"):
                    save_enrolled(fixture.mei, fixture.repo, "shared", snapshot_path, project_path,
                                  writer_session_id="gui1-session-a")
                self.assertEqual({path: path.read_bytes() for path in records}, saved_bytes)
                snapshot_path.write_text(json.dumps(saved), encoding="utf-8")
                project_path.write_text(json.dumps(dict(project, stable_refs=[
                    {"kind": "file", "value": str(directory / "private.md")} ])), encoding="utf-8")
                with self.assertRaisesRegex(ContinuityError, "input unavailable or invalid"):
                    save_enrolled(fixture.mei, fixture.repo, "shared", snapshot_path, project_path,
                                  writer_session_id="gui1-session-a")
                self.assertEqual({path: path.read_bytes() for path in records}, saved_bytes)
                project_path.write_text(json.dumps(dict(project, stable_refs=[
                    {"kind": "file", "value": "moved.md"}])), encoding="utf-8")
                with self.assertRaisesRegex(ContinuityError, "stable references are stale"):
                    save_enrolled(fixture.mei, fixture.repo, "shared", snapshot_path, project_path,
                                  writer_session_id="gui1-session-a")
                self.assertEqual({path: path.read_bytes() for path in records}, saved_bytes)
                project_path.write_text(json.dumps(project), encoding="utf-8")
                with patch("continuity_handoff.save_handoff", side_effect=PermissionError("PRIVATE-SYNTHETIC")):
                    with self.assertRaises(ContinuityError) as caught:
                        save_enrolled(fixture.mei, fixture.repo, "shared", snapshot_path, project_path,
                                      writer_session_id="gui1-session-a")
                self.assertNotIn("PRIVATE-SYNTHETIC", str(caught.exception))
                self.assertEqual({path: path.read_bytes() for path in records}, saved_bytes)

    def test_installed_entrypoint_saves_with_selected_writer(self):
        import shutil
        import tomllib

        entry = Path(__file__).resolve().parents[1] / "local" / "paths.toml"
        if not entry.is_file():
            self.skipTest("installed Mei skill is not configured")
        with entry.open("rb") as stream:
            skill_root = Path(tomllib.load(stream)["paths"]["skills_root"])
        dispatcher = skill_root / "knowledge-governance/mei-continuity/scripts/entry.py"
        if not dispatcher.is_file():
            self.skipTest("installed Mei continuity entrypoint is unavailable")
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            shutil.copytree(ROOT / "scripts", fixture.mei / "scripts", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            shutil.copytree(ROOT / "schemas", fixture.mei / "schemas")
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                   session_id="session-a", role="writer", apply=True)
            snapshot = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            project = dict(snapshot["project"], next_step="Installed entrypoint saved current progress.")
            snapshot_path, project_path = directory / "snapshot.json", directory / "project.json"
            snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
            project_path.write_text(json.dumps(project), encoding="utf-8")
            command = [sys.executable, "-X", "utf8", "-B", str(dispatcher), "save",
                       "--repo-root", str(fixture.repo), "--context-id", "shared",
                       "--snapshot", str(snapshot_path), "--project", str(project_path),
                       "--writer-session-id", "gui1-session-a"]
            child = subprocess.run(command, capture_output=True, encoding="utf-8", env=dict(
                os.environ, MEI_ROOT=str(fixture.mei), CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="session-a"))
            self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
            self.assertEqual(json.loads(child.stdout)["status"], "handoff_saved")
            readback = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            self.assertEqual(readback["project"]["next_step"], project["next_step"])
            self.assertEqual(readback["status"], "clean")

    def test_enrolled_recovery_requires_explicit_reconcile(self):
        with fixture_root() as directory:
            fixture, homes = self.fixture(directory)
            attach(fixture.mei, fixture.repo, context_id="shared", host="gui1",
                   session_id="session-a", role="writer", apply=True)
            handle_lifecycle_event(fixture.repo, "shared", "precompact_auto",
                                   mei_root=fixture.mei, writer_session_id="gui1-session-a")
            snapshot = load_context(fixture.repo, "shared", mei_root=fixture.mei)
            project = dict(snapshot["project"], next_step="Reviewed recovery summary.")
            snapshot_path, project_path = directory / "snapshot.json", directory / "project.json"
            snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
            project_path.write_text(json.dumps(project), encoding="utf-8")
            records = [fixture.context_dir / name for name in ("project.json", "checkpointer.json")]
            before = {path: path.read_bytes() for path in records}
            with patch.dict(os.environ, CODEX_HOME=str(homes[0]), CODEX_THREAD_ID="session-a"):
                with self.assertRaisesRegex(ContinuityError, "handoff_needs_reconcile"):
                    save_enrolled(fixture.mei, fixture.repo, "shared", snapshot_path, project_path,
                                  writer_session_id="gui1-session-a")
                self.assertEqual({path: path.read_bytes() for path in records}, before)
                result = save_enrolled(fixture.mei, fixture.repo, "shared", snapshot_path, project_path,
                                       writer_session_id="gui1-session-a", reconcile=True)
            self.assertEqual(result["status"], "handoff_saved")
            self.assertEqual(load_context(fixture.repo, "shared", mei_root=fixture.mei)["status"], "clean")
    def test_handoff_cli_classifies_input_failure_without_running_writer(self):
        import io
        from contextlib import redirect_stdout
        from continuity_handoff import _cli

        with fixture_root() as directory:
            snapshot, project = directory / "snapshot.json", directory / "project.json"
            args = ["continuity_handoff.py", "--repo-root", str(directory),
                    "--context-id", "shared", "--writer-session-id", "session-a",
                    "--snapshot", str(snapshot), "--project", str(project)]
            snapshot.write_text("{}", encoding="utf-8")
            project.write_text("{", encoding="utf-8")
            output = io.StringIO()
            with patch("sys.argv", args), redirect_stdout(output), \
                    patch("continuity_handoff.save_handoff") as writer:
                self.assertEqual(_cli(), 1)
            result = json.loads(output.getvalue())
            self.assertEqual(result["error_code"], "invalid_json")
            self.assertEqual(result["failure_stage"], "read_project")
            writer.assert_not_called()
            for raw in (b"{", b"[]", b"{}", b"x" * 1_048_577):
                output = io.StringIO()
                with self.subTest(size=len(raw)), patch("sys.argv", args[:args.index("--snapshot")] + ["--input-stdin"]), \
                        patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(raw))), \
                        redirect_stdout(output), patch("continuity_handoff.save_handoff") as writer:
                    self.assertEqual(_cli(), 1)
                result = json.loads(output.getvalue())
                self.assertEqual(result["failure_stage"], "read_stdin")
                writer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
