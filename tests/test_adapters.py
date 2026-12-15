"""Behavior tests for the Phase 4 GUI/TUI continuity read adapters."""

from __future__ import annotations

import sys
import hashlib
import io
import json
import os
import subprocess
import unittest
import uuid
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from check_continuity import ContinuityError  # noqa: E402
from tests.test_continuity import ContinuityFixture, fixture_root, write_json  # noqa: E402


class TestHostEvents(unittest.TestCase):
    """The agreed host seam is the native JSON stdin/stdout command contract."""

    def make_fixture(self):
        root = ROOT / ".tmp" / "host-tests" / uuid.uuid4().hex
        root.mkdir(parents=True)
        return ContinuityFixture(root)

    def enable_receipts(self, fixture):
        (fixture.mei / "local").mkdir(exist_ok=True)
        (fixture.mei / "local/paths.toml").write_text("[host]\nevent_diagnostics = true\n", encoding="utf-8")
        return fixture.mei / f"local/hook-events/{fixture.repo_id}/tui"

    def host_event(self, fixture, event, *, selected_home=None, observed_home=None, profile="mei-maintainer", **metadata):
        envelope = dict(
            cwd=str(fixture.repo), session_id="selected-tui", hook_event_name=event,
            transcript_path=str(fixture.root / "must-not-read.jsonl"),
        )
        envelope.update(metadata)
        command = [sys.executable, "-X", "utf8", "-B", str(ROOT / "scripts/continuity_adapters.py"),
             "--repo-root", str(fixture.repo), "--mei-root", str(fixture.mei),
             "--context-id", fixture.context_id, "--host", "tui", "--writer-thread-id", "selected-tui"]
        if selected_home:
            command.extend(["--codex-home", str(selected_home)])
        env = os.environ.copy()
        if profile is None:
            env.pop("CODEX_PERMISSION_PROFILE", None)
        else:
            env["CODEX_PERMISSION_PROFILE"] = profile
        if observed_home:
            env["CODEX_HOME"] = str(observed_home)
        return subprocess.run(
            command, input=json.dumps(envelope), capture_output=True, text=True, encoding="utf-8", timeout=20, env=env,
        )

    def test_native_startup_returns_bounded_readback_route_without_task_or_memory_text(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        child = self.host_event(fixture, "SessionStart", source="startup")
        self.assertEqual(child.returncode, 0, child.stderr)
        wire = json.loads(child.stdout)
        self.assertTrue(wire["continue"])
        self.assertEqual(wire["hookSpecificOutput"]["hookEventName"], "SessionStart")
        recovered = json.loads(wire["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("project", recovered)
        self.assertNotIn("Read one shared continuity context.", child.stdout)
        self.assertNotIn("Run the selected validation checks.", child.stdout)
        self.assertEqual(recovered["context_id"], "shared")
        self.assertEqual(recovered["generation"], 0)
        self.assertEqual(recovered["memory"], {"status": "on_demand", "entrypoint": "mei-memory"})
        check = recovered["continuity_check"]
        self.assertEqual(check["expected"]["project_sha256"], before["project_sha256"])
        self.assertEqual(check["expected"]["index_sha256"], before["index_sha256"])
        self.assertFalse(check["saved_task_authorized"])
        self.assertIn("Only if the current request needs this handoff", " ".join(check["instructions"]))
        self.assertLess(len(wire["hookSpecificOutput"]["additionalContext"].encode()), 3_000)
        self.assertFalse(recovered["permission_report"]["verified"])
        self.assertEqual(recovered["permission_report"]["source"], "hook_process_environment")
        self.assertNotIn("permission_profile", recovered)
        self.assertNotIn("transcript_path", child.stdout)
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_compact_brief_is_bounded_independently_of_saved_task_and_catalog(self):
        fixture = self.make_fixture()
        cp_path = fixture.context_dir / "checkpointer.json"
        cp = json.loads(cp_path.read_bytes())
        marker = "PRIVATE-SYNTHETIC-RETENTION-CONTENT"
        project = dict(fixture.project, decisions=[marker + "中" * 400] * 20)
        raw = write_json(fixture.context_dir / "project.json", project)
        self.assertGreater(len(raw), 20_000)
        cp["project_sha256"] = hashlib.sha256(raw).hexdigest()
        write_json(cp_path, cp)
        memory = fixture.mei / "memory" / "markdown"
        memory.mkdir(parents=True)
        (memory / "MEMORY.md").write_text("# " + marker * 5_000, encoding="utf-8")

        child = self.host_event(fixture, "SessionStart", source="compact")
        self.assertEqual(child.returncode, 0, child.stderr)
        wire = json.loads(child.stdout)
        context = wire["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn(marker, context)
        self.assertLess(len(context.encode()), 3_000)
        self.assertEqual(json.loads(context)["continuity_check"]["status"], "pending_agent_readback")

    def test_native_prompt_marks_only_dirty_and_manual_compact_waits_for_explicit_sync(self):
        from continuity_adapters import read_tui_context
        from sync_continuity import sync_context

        fixture = self.make_fixture()
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        prompt = self.host_event(fixture, "UserPromptSubmit", prompt="Synthetic input must never be retained.")
        self.assertEqual(prompt.returncode, 0, prompt.stderr)
        self.assertEqual(json.loads(prompt.stdout), {"continue": True})
        dirty = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        self.assertEqual(dirty["status"], "dirty")
        self.assertEqual(dirty["project"], before["project"])
        self.assertNotIn("Synthetic input", json.dumps(dirty))
        gate = self.host_event(fixture, "PreCompact", trigger="manual")
        # The native hook protocol consumes a valid JSON control response only
        # when the command exits successfully; continue:false is the gate.
        self.assertEqual(gate.returncode, 0)
        self.assertEqual(json.loads(gate.stdout), {
            "continue": False, "stopReason": "Verify a clean selected Mei context before manual compact.",
        })
        sync_context(fixture.repo, fixture.context_id, dirty, dirty["project"], writer_session_id="selected-tui", mei_root=fixture.mei)
        clean = self.host_event(fixture, "PreCompact", trigger="manual")
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertEqual(json.loads(clean.stdout), {"continue": True})

    def test_explicit_legacy_writer_needs_no_named_permission_profile(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        child = self.host_event(fixture, "UserPromptSubmit", profile=None)
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)["status"], "dirty")

    def test_native_automatic_compact_fails_open_on_workspace_mismatch_without_a_write(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        child = self.host_event(fixture, "PreCompact", trigger="auto", cwd=str(fixture.root))
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertTrue(json.loads(child.stdout)["continue"])
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_native_manual_compact_failure_returns_success_with_continue_false(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        child = self.host_event(fixture, "PreCompact", trigger="manual", cwd=str(fixture.root))
        self.assertEqual(child.returncode, 0, child.stderr)
        wire = json.loads(child.stdout)
        self.assertFalse(wire["continue"])
        self.assertIn("workspace_mismatch", wire["stopReason"])
        self.assertNotIn("systemMessage", wire)
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_native_compact_records_reconcile_without_a_routine_ui_message(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        directory = self.enable_receipts(fixture)
        child = self.host_event(fixture, "PreCompact", trigger="auto")
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertEqual(json.loads(child.stdout), {"continue": True})
        debt = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        self.assertEqual(debt["status"], "needs_reconcile")
        restored = self.host_event(fixture, "PostCompact", trigger="auto")
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(json.loads(restored.stdout), {"continue": True})
        receipt = json.loads((directory / "PostCompact.json").read_bytes())
        self.assertEqual(receipt["status"], "needs_reconcile")
        self.assertEqual(receipt["generation"], debt["checkpointer"]["generation"])
        self.assertEqual(receipt["reason"], "compact_observed")
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), debt)

    def test_post_compact_receipts_do_not_claim_recovery_and_handoff_records_do_not_change(self):
        from continuity_adapters import read_tui_context

        for trigger in ("auto", "manual"):
            with self.subTest(trigger=trigger):
                fixture = self.make_fixture()
                directory = self.enable_receipts(fixture)
                if trigger == "auto":
                    self.host_event(fixture, "PreCompact", trigger=trigger)
                before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
                wire = json.loads(self.host_event(fixture, "PostCompact", trigger=trigger).stdout)
                self.assertEqual(wire, {"continue": True})
                receipt = json.loads((directory / "PostCompact.json").read_bytes())
                self.assertFalse(receipt["save_requested"])
                self.assertFalse(receipt["native_event_verified"])
                self.assertNotIn("recovery_verified", receipt)
                self.assertNotIn("latest_progress_verified", receipt)
                self.assertEqual(receipt["reason"], "compact_observed")
                self.assertEqual(receipt["trigger"], trigger)
                self.assertEqual(receipt["status"], before["status"])
                self.assertEqual(receipt["synced_generation"], before["checkpointer"]["synced_generation"])
                for key in ("project_sha256", "continuity_check", "transcript_path"):
                    self.assertNotIn(key, receipt)
                self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_startup_requests_stage_checkpoints_only_from_the_attached_writer(self):
        fixture = self.make_fixture()
        directory = fixture.mei / "local/attachments"
        directory.mkdir(parents=True)
        write_json(directory / f"{fixture.repo_id}.json", {
            "repo_id": fixture.repo_id, "repo_root": str(fixture.repo.resolve()),
            "context_id": fixture.context_id,
            "writer": {"host": "gui2", "session_id": "selected-tui"},
        })
        # host_event deliberately labels this reader tui, not gui2: no write authority.
        observer = json.loads(self.host_event(fixture, "SessionStart").stdout)
        observer = json.loads(observer["hookSpecificOutput"]["additionalContext"])["continuity_check"]
        self.assertFalse(observer["checkpoint_allowed"])
        self.assertIn("Only current user intent authorizes resuming", " ".join(observer["instructions"]))
        self.assertNotIn("save reviewed milestones", " ".join(observer["instructions"]))
        from continuity_adapters import main
        envelope = {"cwd": str(fixture.repo), "session_id": "selected-tui", "hook_event_name": "SessionStart"}
        stdout = io.StringIO()
        home = fixture.root / "gui2-home"
        with patch("continuity_adapters._host_for_home", return_value="gui2"), \
                patch.dict(os.environ, CODEX_HOME=str(home)), \
                patch("continuity_adapters.sys.stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(envelope).encode()))), redirect_stdout(stdout):
            self.assertEqual(main(["--repo-root", str(fixture.repo), "--mei-root", str(fixture.mei), "--host", "gui2"]), 0)
        writer = json.loads(json.loads(stdout.getvalue())["hookSpecificOutput"]["additionalContext"])["continuity_check"]
        self.assertTrue(writer["checkpoint_allowed"])
        self.assertEqual(writer["required_action"], "save_and_read_back")
        self.assertIn("If authorized, save reviewed milestones", " ".join(writer["instructions"]))

        cp_path = fixture.context_dir / "checkpointer.json"
        cp = json.loads(cp_path.read_bytes())
        raw = write_json(fixture.context_dir / "project.json", dict(
            fixture.project, stable_refs=[{"kind": "file", "value": "private-missing.md"}],
        ))
        cp["project_sha256"] = hashlib.sha256(raw).hexdigest()
        write_json(cp_path, cp)
        envelope["source"] = "compact"
        with patch("continuity_adapters._host_for_home", return_value="gui2"), \
                patch.dict(os.environ, CODEX_HOME=str(home)), \
                patch("continuity_adapters.sys.stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(envelope).encode()))), \
                redirect_stdout(io.StringIO()) as stale_stdout:
            self.assertEqual(main(["--repo-root", str(fixture.repo), "--mei-root", str(fixture.mei), "--host", "gui2"]), 0)
        self.assertNotIn("private-missing.md", stale_stdout.getvalue())
        stale_wire = json.loads(stale_stdout.getvalue())
        stale = json.loads(stale_wire["hookSpecificOutput"]["additionalContext"])["continuity_check"]
        self.assertEqual(stale["status"], "blocked")
        self.assertEqual(stale["recovery_action"], "repair_stable_refs_and_reread")
        self.assertFalse(stale["checkpoint_allowed"])
        self.assertFalse(stale["recovery_verified"])

    def test_post_compact_invalid_or_ambiguous_context_does_not_suggest_resume(self):
        fixture = self.make_fixture()
        with patch("continuity_adapters._context_selection", return_value=({
                "status": "context_ambiguous", "candidates": ["one", "two"]}, None, None)):
            from continuity_adapters import main
            envelope = {"cwd": str(fixture.repo), "session_id": "any", "hook_event_name": "PostCompact"}
            stdout = io.StringIO()
            with patch("continuity_adapters.sys.stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(envelope).encode()))), redirect_stdout(stdout):
                self.assertEqual(main(["--mei-root", str(fixture.mei)]), 0)
        wire = json.loads(stdout.getvalue())
        self.assertEqual(wire, {
            "continue": True, "systemMessage": "Multiple Mei contexts match; select one before using saved work.",
        })

    def test_post_compact_warns_about_unusable_handoffs_without_leaking_details(self):
        from continuity_adapters import read_tui_context

        for issue in ("integrity", "conflict", "stale"):
            with self.subTest(issue=issue):
                fixture = self.make_fixture()
                cp_path = fixture.context_dir / "checkpointer.json"
                if issue == "integrity":
                    write_json(fixture.context_dir / "project.json",
                               dict(fixture.project, next_step="Private changed value."))
                else:
                    cp = json.loads(cp_path.read_bytes())
                    if issue == "conflict":
                        cp.update(dirty=True, needs_reconcile=True, last_conflict={
                            "expected_generation": 0, "observed_generation": 1, "required_action": "reconcile",
                        })
                    else:
                        raw = write_json(fixture.context_dir / "project.json", dict(
                            fixture.project, stable_refs=[{"kind": "file", "value": "private-missing.md"}],
                        ))
                        cp["project_sha256"] = hashlib.sha256(raw).hexdigest()
                    write_json(cp_path, cp)
                before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
                self.assertEqual(before["status"], "needs_reconcile" if issue == "integrity" else issue)
                child = self.host_event(fixture, "PostCompact", trigger="auto")
                self.assertEqual(child.returncode, 0, child.stderr)
                self.assertEqual(json.loads(child.stdout), {
                    "continue": True, "systemMessage": "Mei handoff needs a read-only check before resuming saved work.",
                })
                self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_recovery_check_never_turns_invalid_or_recovery_state_into_checkpoint_permission(self):
        from continuity_adapters import _continuity_check, read_tui_context

        fixture = self.make_fixture()
        baseline = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        for status in ("needs_reconcile", "conflict", "stale", "completed", "retired"):
            with self.subTest(status=status):
                state = dict(baseline, status=status)
                state["checkpointer"] = dict(baseline["checkpointer"], needs_reconcile=status == "needs_reconcile")
                check = _continuity_check(state, event="PostCompact", checkpoint_allowed=True)
                self.assertFalse(check["checkpoint_allowed"])
                self.assertFalse(check["recovery_verified"])
                self.assertEqual(check["status"], "pending_agent_readback" if status == "needs_reconcile" else "blocked")
        tampered = dict(baseline, checkpointer=dict(baseline["checkpointer"], project_sha256="0" * 64))
        check = _continuity_check(tampered, event="PostCompact", checkpoint_allowed=True)
        self.assertFalse(check["handoff_integrity"])
        self.assertFalse(check["checkpoint_allowed"])
        self.assertEqual(check["status"], "blocked")

    def test_mid_turn_auto_compact_injects_pending_check_through_session_start_compact(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        self.host_event(fixture, "UserPromptSubmit")
        self.host_event(fixture, "PreCompact", trigger="auto")
        self.host_event(fixture, "PostCompact", trigger="auto")
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        wire = json.loads(self.host_event(fixture, "SessionStart", source="compact").stdout)
        self.assertNotIn("systemMessage", wire)
        self.assertEqual(wire["hookSpecificOutput"]["hookEventName"], "SessionStart")
        payload = json.loads(wire["hookSpecificOutput"]["additionalContext"])
        check = payload["continuity_check"]
        self.assertEqual(check["source_event"], "SessionStart")
        self.assertEqual(check["source"], "compact")
        self.assertEqual(check["status"], "pending_agent_readback")
        self.assertFalse(check["checkpoint_allowed"])
        self.assertFalse(check["recovery_verified"])
        self.assertTrue(check["expected"]["needs_reconcile"])
        self.assertFalse(check["saved_task_authorized"])
        self.assertEqual(check["default_action"], "read_only_check")
        self.assertEqual(check["expected"]["project_sha256"], before["project_sha256"])
        self.assertGreater(check["expected"]["generation"], check["expected"]["synced_generation"])
        self.assertIn("Before the next task action", " ".join(check["instructions"]))
        self.assertIn("Do not replay uncertain external actions", " ".join(check["instructions"]))
        self.assertNotIn("project", payload)
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_startup_failure_still_supplies_model_visible_recovery_guard(self):
        fixture = self.make_fixture()
        wire = json.loads(self.host_event(fixture, "SessionStart", source="compact", cwd=str(fixture.root)).stdout)
        self.assertTrue(wire["continue"])
        payload = json.loads(wire["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(payload["continuity_check"]["status"], "blocked")
        self.assertEqual(payload["continuity_check"]["source"], "compact")

    def test_stop_requests_one_current_agent_save_and_does_not_loop_or_write(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        self.assertTrue(json.loads(self.host_event(fixture, "UserPromptSubmit").stdout)["continue"])
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        first = self.host_event(fixture, "Stop")
        self.assertEqual(first.returncode, 0, first.stderr)
        first_wire = json.loads(first.stdout)
        # Stop continuation uses decision:block, not continue:false (which ends
        # the turn and suppresses the requested supplemental save).
        self.assertTrue(first_wire["continue"])
        self.assertEqual(first_wire["decision"], "block")
        self.assertIn("If the current task authorizes a checkpoint, save the current handoff", first_wire["reason"])
        self.assertIn(f"repo={fixture.repo_id} context={fixture.context_id}", first_wire["reason"])
        self.assertIn("using a fresh snapshot", first_wire["reason"])
        self.assertIn("read back independently", first_wire["reason"])
        self.assertEqual(set(first_wire), {"continue", "decision", "reason"})
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)
        second = self.host_event(fixture, "Stop", stop_hook_active=True)
        self.assertEqual(json.loads(second.stdout), {"continue": True})

    def test_stop_does_not_request_foreign_or_recovery_saves(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        directory = self.enable_receipts(fixture)
        clean = self.host_event(fixture, "Stop")
        self.assertEqual(json.loads(clean.stdout), {"continue": True})
        stop_path = directory / "Stop.json"
        self.assertEqual(json.loads(stop_path.read_bytes())["reason"], "no_save_required")
        self.host_event(fixture, "UserPromptSubmit")
        foreign = json.loads(self.host_event(fixture, "Stop", session_id="other-session").stdout)
        self.assertEqual(foreign, {"continue": True})
        self.assertEqual(json.loads(stop_path.read_bytes())["reason"], "another_writer")
        self.host_event(fixture, "PreCompact", trigger="auto")
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        recovery = json.loads(self.host_event(fixture, "Stop").stdout)
        self.assertEqual(recovery, {"continue": True})
        self.assertEqual(json.loads(stop_path.read_bytes())["reason"], "explicit_recovery_required")
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_opt_in_receipts_exclude_private_input_and_record_failures(self):
        fixture = self.make_fixture()
        directory = self.enable_receipts(fixture)
        self.host_event(fixture, "PreCompact", trigger="auto", prompt="PRIVATE INPUT")
        path = directory / "PreCompact.json"
        receipt = json.loads(path.read_text())
        self.assertEqual(receipt["stage"], "finished")
        self.assertEqual(receipt["trigger"], "auto")
        self.assertFalse(receipt["native_event_verified"])
        self.assertEqual(receipt["reason"], "reconcile_debt_recorded")
        self.assertTrue(receipt["recorded"])
        self.assertNotIn("PRIVATE INPUT", path.read_text())
        self.assertNotIn("must-not-read", path.read_text())
        self.host_event(fixture, "Stop", stop_hook_active=True)
        stop_path = path.with_name("Stop.json")
        self.assertTrue(json.loads(stop_path.read_text())["stop_hook_active"])
        for source in ("compact", "PRIVATE INPUT"):
            self.host_event(fixture, "SessionStart", source=source, prompt="PRIVATE INPUT")
            receipt = path.with_name("SessionStart.json")
            self.assertEqual(json.loads(receipt.read_text())["source"],
                             "compact" if source == "compact" else "unspecified")
            self.assertNotIn("PRIVATE INPUT", receipt.read_text())
        failure = self.host_event(fixture, "UserPromptSubmit", cwd=str(fixture.root), prompt="PRIVATE INPUT")
        self.assertTrue(json.loads(failure.stdout)["continue"])
        failed = json.loads(path.with_name("UserPromptSubmit.json").read_text())
        self.assertEqual(failed["outcome"], "adapter_failure")
        self.assertEqual(failed["reason"], "workspace_mismatch")
        self.assertFalse(failed["recorded"])
        self.assertNotIn("PRIVATE INPUT", json.dumps(failed))

    def test_readback_witness_cannot_write_the_selected_writers_bookkeeping(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        child = self.host_event(fixture, "UserPromptSubmit", session_id="gui-witness", prompt="Readback only.")
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertTrue(json.loads(child.stdout)["continue"])
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_native_hook_is_inert_in_another_home_even_for_a_matching_thread_id(self):
        from continuity_adapters import read_tui_context

        fixture = self.make_fixture()
        before = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        child = self.host_event(fixture, "UserPromptSubmit", selected_home=fixture.root / "tui-home", observed_home=fixture.root / "gui-home")
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertTrue(json.loads(child.stdout)["suppressOutput"])
        self.assertEqual(read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)



class TestLifecycleDiagnostics(unittest.TestCase):
    def invoke(self, outcome, *, event="PreCompact", trigger="manual", raises=False):
        from continuity_adapters import main

        root = ROOT / ".tmp" / "host-tests" / uuid.uuid4().hex
        root.mkdir(parents=True)
        fixture = ContinuityFixture(root)
        local = fixture.mei / "local"
        local.mkdir()
        home = root / "gui1-home"
        home.mkdir()
        (local / "paths.toml").write_text(f"[paths]\ncodex_home_gui1 = '{home}'\n", encoding="utf-8")
        write_json(local / f"attachments/{fixture.repo_id}.json", {
            "repo_id": fixture.repo_id, "repo_root": str(fixture.repo.resolve()), "context_id": "shared",
            "writer": {"host": "gui1", "session_id": "fixture-session"},
        })
        secret = "PRIVATE-SYNTHETIC-MARKER"
        envelope = {"hook_event_name": event, "trigger": trigger, "cwd": str(fixture.repo),
                    "session_id": "fixture-session", "prompt": secret, "transcript_path": secret}
        stdout = io.StringIO()
        before = {p: p.read_bytes() for p in fixture.context_dir.iterdir() if p.is_file()}
        with patch("sync_continuity.handle_lifecycle_event", **{
                    "side_effect" if raises else "return_value": outcome}) as writer, \
                patch("continuity_adapters.sys.stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(envelope).encode()))), \
                patch.dict(os.environ, CODEX_HOME=str(home)), redirect_stdout(stdout):
            code = main(["--mei-root", str(fixture.mei), "--host", "gui1"])
        self.assertEqual(code, 0)
        self.assertNotIn(secret, stdout.getvalue())
        self.assertEqual({p: p.read_bytes() for p in before}, before)
        return json.loads(stdout.getvalue()), writer, secret

    def test_direct_writer_failure_preserves_event_gates_without_private_details(self):
        for event, trigger, allow in (("PreCompact", "manual", False),
                                      ("PreCompact", "auto", True),
                                      ("UserPromptSubmit", "manual", True)):
            with self.subTest(event=event, trigger=trigger):
                wire, writer, _ = self.invoke(
                    ContinuityError("PRIVATE-SYNTHETIC-MARKER"), event=event, trigger=trigger, raises=True)
                self.assertEqual(wire["continue"], allow)
                key = "systemMessage" if allow else "stopReason"
                self.assertIn("Mei continuity unavailable", wire[key])
                self.assertEqual(set(wire), {"continue", key})
                writer.assert_called_once()

    def test_direct_writer_receives_only_lifecycle_metadata(self):
        wire, writer, secret = self.invoke({"allow": True, "status": "dirty", "generation": 1})
        self.assertTrue(wire["continue"])
        self.assertNotIn(secret, repr(writer.call_args))
        self.assertEqual(writer.call_args.kwargs["writer_session_id"], "gui1-fixture-session")

    def test_prompt_bookkeeping_failure_keeps_prompt_open_even_if_writer_requests_stop(self):
        wire, _, _ = self.invoke({"allow": False, "recorded": False, "reason": "lock_timeout"},
                                 event="UserPromptSubmit")
        self.assertEqual(wire, {"continue": True, "systemMessage": "Mei could not record this lifecycle event."})

    def test_receipt_failure_renders_once_without_changing_protocol_decisions(self):
        from continuity_adapters import _emit, _startup_wire

        with fixture_root() as root:
            fixture = ContinuityFixture(root)
            (fixture.mei / "local").mkdir()
            (fixture.mei / "local/paths.toml").write_text("[host]\nevent_diagnostics = true\n", encoding="utf-8")
            args = SimpleNamespace(repo_root=fixture.repo, mei_root=fixture.mei, context_id=fixture.context_id)
            warning = "Mei lifecycle receipt unavailable."
            cases = (
                ("PostCompact", {"continue": True}, {"continue": True, "systemMessage": warning}),
                ("PreCompact", {"continue": False, "stopReason": "Manual gate."},
                 {"continue": False, "stopReason": f"Manual gate. {warning}"}),
                ("Stop", {"continue": True, "decision": "block", "reason": "Current writer."},
                 {"continue": True, "decision": "block", "reason": f"Current writer. {warning}"}),
                ("UserPromptSubmit", {"continue": True, "suppressOutput": True},
                 {"continue": True, "suppressOutput": True}),
                ("SessionStart", _startup_wire({"status": "clean"}),
                 _startup_wire({"status": "clean", "event_diagnostics": "unavailable:PermissionError"})),
            )
            for event, wire, expected in cases:
                with self.subTest(event=event), redirect_stdout(io.StringIO()) as stdout, \
                        patch("checkpoint_continuity._replace_record", side_effect=PermissionError("PRIVATE-MARKER")):
                    _emit(args, {"hook_event_name": event}, "tui", wire)
                    self.assertEqual(json.loads(stdout.getvalue()), expected)
                    self.assertNotIn("PRIVATE-MARKER", stdout.getvalue())

    def test_invalid_or_oversize_hook_envelope_never_creates_a_manual_gate(self):
        from continuity_adapters import HOOK_INPUT_LIMIT, main
        with fixture_root() as root:
            fixture = ContinuityFixture(root)
            oversized = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "z" * HOOK_INPUT_LIMIT}).encode()
            for raw, reason in ((oversized, "input_over_cap"), (b'["not-an-object"]', "invalid_envelope"),
                                (b'{"hook_event_name":', "invalid_envelope"),
                                (b'{"hook_event_name":[]}', "unsupported_event")):
                with self.subTest(reason=reason), redirect_stdout(io.StringIO()) as stdout, \
                        patch("continuity_adapters.sys.stdin", SimpleNamespace(buffer=io.BytesIO(raw))), \
                        patch("continuity_adapters._context_selection") as select:
                    self.assertEqual(main(["--mei-root", str(fixture.mei), "--host", "tui"]), 0)
                    wire = json.loads(stdout.getvalue())
                    self.assertTrue(wire["continue"])
                    self.assertNotIn("stopReason", wire)
                    self.assertIn(reason, wire["systemMessage"])
                    self.assertLess(len(stdout.getvalue().encode()), 500)
                    select.assert_not_called()
            self.assertFalse((fixture.mei / "local" / "hook-events").exists())


class TestAdapters(unittest.TestCase):
    def test_gui1_gui2_bindings_override_legacy_names_without_writing(self):
        from continuity_adapters import _host_for_home, read_gui1_context, read_gui2_context

        with fixture_root() as temp:
            fixture = ContinuityFixture(temp)
            gui1, gui2 = temp / "gui1-home", temp / "gui2-home"
            config = {"paths": {"codex_home_gui1": str(gui1),
                                 "codex_home_gui2": str(gui2),
                                 "codex_home_tui": str(gui2)}}
            before = {p: p.read_bytes() for p in fixture.context_dir.iterdir() if p.is_file()}
            with patch("continuity_adapters._local_config", return_value=config):
                self.assertEqual(_host_for_home(fixture.mei, gui1), "gui1")
                self.assertEqual(_host_for_home(fixture.mei, gui2), "gui2")
            one = read_gui1_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
            two = read_gui2_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
            self.assertEqual((one["host"], two["host"]), ("gui1", "gui2"))
            self.assertEqual(one["project_sha256"], two["project_sha256"])
            self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_diagnostic_sidecars_are_not_continuity_or_memory_records(self):
        from continuity_adapters import _memory_digest, read_gui_context
        from rebuild_registry import expected_registry

        with fixture_root() as temp:
            fixture = ContinuityFixture(temp)
            memory = fixture.mei / "memory/markdown"
            memory.mkdir(parents=True)
            (memory / "MEMORY.md").write_text("# Synthetic memory index\n", encoding="utf-8")
            before = read_gui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
            digest = _memory_digest(fixture.mei)
            registry = expected_registry(fixture.mei)
            sidecar = fixture.context_dir / "_hook_diagnostics" / ("a" * 32) / "started.json"
            sidecar.parent.mkdir(parents=True)
            sidecar.write_text("Not a valid protocol record or memory note.", encoding="utf-8")
            self.assertEqual(read_gui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)
            self.assertEqual(_memory_digest(fixture.mei), digest)
            self.assertEqual(expected_registry(fixture.mei), registry)

    def test_adapter_module_is_importable_from_the_repository_package(self):
        from scripts.continuity_adapters import SUPPORTED_HOSTS

        self.assertEqual(SUPPORTED_HOSTS, frozenset({"gui1", "gui2", "gui", "tui"}))

    def test_gui_and_tui_adapters_resume_one_context_without_writing(self):
        from continuity_adapters import read_gui_context, read_tui_context

        with fixture_root() as temp:
            fixture = ContinuityFixture(temp)
            state_files = [
                fixture.mei / "registry" / "continuity.yaml",
                fixture.context_dir / "project.json",
                fixture.context_dir / "checkpointer.json",
            ]
            before = {path: path.read_bytes() for path in state_files}

            gui = read_gui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
            tui = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)

            self.assertEqual(gui["host"], "gui")
            self.assertEqual(tui["host"], "tui")
            self.assertEqual(gui["status"], tui["status"])
            self.assertEqual(gui["status"], "clean")
            self.assertEqual(gui["repo_id"], tui["repo_id"])
            self.assertEqual(gui["context_id"], tui["context_id"])
            self.assertEqual(gui["project_sha256"], tui["project_sha256"])
            self.assertEqual(gui["project"]["next_step"], tui["project"]["next_step"])
            self.assertEqual({path: path.read_bytes() for path in state_files}, before)

    def test_both_adapters_expose_loader_statuses_without_repairing_them(self):
        from continuity_adapters import read_gui_context, read_tui_context

        cases = ("dirty", "stale", "needs_reconcile", "conflict")
        for expected in cases:
            with fixture_root() as temp:
                fixture = ContinuityFixture(temp)
                checkpointer_path = fixture.context_dir / "checkpointer.json"
                checkpointer = json.loads(checkpointer_path.read_text(encoding="utf-8"))
                if expected == "dirty":
                    checkpointer["dirty"] = True
                    write_json(checkpointer_path, checkpointer)
                elif expected == "stale":
                    project = dict(fixture.project, stable_refs=[{"kind": "file", "value": "missing.md"}])
                    project_bytes = write_json(fixture.context_dir / "project.json", project)
                    checkpointer["project_sha256"] = hashlib.sha256(project_bytes).hexdigest()
                    write_json(checkpointer_path, checkpointer)
                elif expected == "needs_reconcile":
                    write_json(fixture.context_dir / "project.json", dict(fixture.project, next_step="Changed without sync."))
                else:
                    checkpointer["dirty"] = True
                    checkpointer["needs_reconcile"] = True
                    checkpointer["last_conflict"] = {
                        "expected_generation": 0,
                        "observed_generation": 1,
                        "required_action": "reconcile",
                    }
                    write_json(checkpointer_path, checkpointer)

                gui = read_gui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
                tui = read_tui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)

                self.assertEqual(gui["status"], tui["status"])
                self.assertEqual(gui["status"], expected)
                self.assertEqual(gui["diagnostics"], tui["diagnostics"])

    def test_generic_adapter_rejects_unknown_hosts_before_loading(self):
        from continuity_adapters import read_context

        with fixture_root() as temp:
            fixture = ContinuityFixture(temp)
            with self.assertRaisesRegex(ContinuityError, "host must be one of"):
                read_context(fixture.repo, fixture.context_id, host="other", mei_root=fixture.mei)


class TestSharedHomes(unittest.TestCase):
    """GUI and both TUI homes read one Mei base; only the configured writer records events."""

    def make_fixture(self):
        root = ROOT / ".tmp" / "host-tests" / uuid.uuid4().hex
        root.mkdir(parents=True)
        fixture = ContinuityFixture(root)
        memory = fixture.mei / "memory" / "markdown"
        memory.mkdir(parents=True)
        (memory / "MEMORY.md").write_text("# Mei Memory\n\nShared base memory marker.\n", encoding="utf-8")
        return fixture

    def run_hook(self, fixture, event, *, home, extra=(), **metadata):
        envelope = dict(cwd=str(fixture.repo), session_id="any-thread", hook_event_name=event)
        envelope.update(metadata)
        command = [sys.executable, "-X", "utf8", "-B", str(ROOT / "scripts/continuity_adapters.py"),
                   "--repo-root", str(fixture.repo), "--mei-root", str(fixture.mei), *extra]
        env = dict(os.environ, CODEX_HOME=str(home), CODEX_PERMISSION_PROFILE="mei-maintainer")
        child = subprocess.run(command, input=json.dumps(envelope), capture_output=True, text=True,
                               encoding="utf-8", timeout=20, env=env)
        self.assertEqual(child.returncode, 0, child.stderr)
        return json.loads(child.stdout)

    def test_every_home_gets_the_same_readback_anchor_without_catalog_text(self):
        fixture = self.make_fixture()
        seen = []
        for home in ("gui-home", "tui-gpt-home", "tui-claude-home"):
            wire = self.run_hook(fixture, "SessionStart", home=fixture.root / home, source="startup")
            payload = json.loads(wire["hookSpecificOutput"]["additionalContext"])
            self.assertEqual(payload["context_id"], "shared")
            self.assertEqual(payload["memory"], {"status": "on_demand", "entrypoint": "mei-memory"})
            self.assertNotIn("Shared base memory marker.", json.dumps(wire))
            seen.append((payload["project_sha256"], payload["index_sha256"]))
        self.assertEqual(len(set(seen)), 1)

    def test_missing_context_is_reported_and_never_created(self):
        fixture = self.make_fixture()
        (fixture.mei / "registry" / "continuity.yaml").write_text(
            "schema_version: v0.1.0\nversion: v1.1.0\nentries: []\n", encoding="utf-8")
        wire = self.run_hook(fixture, "SessionStart", home=fixture.root / "gui-home")
        payload = json.loads(wire["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(payload["status"], "context_missing")
        self.assertEqual(payload["continuity_check"]["status"], "not_attached")
        self.assertFalse(payload["continuity_check"]["checkpoint_allowed"])
        self.assertFalse(payload["continuity_check"]["recovery_verified"])
        self.assertIn("without requiring Mei enrollment", " ".join(payload["continuity_check"]["instructions"]))
        self.assertEqual(payload["memory"]["status"], "on_demand")
        self.assertFalse((fixture.mei / "memory" / "continuity" / fixture.repo_id / "new").exists())

    def test_other_home_witness_cannot_write_but_still_gates_manual_compact(self):
        from continuity_adapters import read_gui_context

        fixture = self.make_fixture()
        writer = ["--codex-home", str(fixture.root / "tui-home"), "--writer-thread-id", "any-thread"]
        self.run_hook(fixture, "UserPromptSubmit", home=fixture.root / "tui-home", extra=writer)
        dirty = read_gui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        self.assertEqual(dirty["status"], "dirty")
        gate = self.run_hook(fixture, "PreCompact", home=fixture.root / "gui-home", extra=writer, trigger="manual")
        self.assertFalse(gate["continue"])
        auto = self.run_hook(fixture, "PreCompact", home=fixture.root / "gui-home", extra=writer, trigger="auto")
        self.assertTrue(auto["continue"])
        self.assertEqual(read_gui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), dirty)

    def test_legacy_home_without_thread_selection_cannot_write(self):
        from continuity_adapters import read_gui_context

        fixture = self.make_fixture()
        home = fixture.root / "tui-home"
        before = read_gui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei)
        self.run_hook(fixture, "UserPromptSubmit", home=home, extra=["--codex-home", str(home)])
        self.assertEqual(read_gui_context(fixture.repo, fixture.context_id, mei_root=fixture.mei), before)

    def test_injection_rollback_switch_removes_memory_but_keeps_continuity(self):
        fixture = self.make_fixture()
        (fixture.mei / "local").mkdir()
        (fixture.mei / "local" / "paths.toml").write_text("[host]\nmemory_injection = false\n", encoding="utf-8")
        wire = self.run_hook(fixture, "SessionStart", home=fixture.root / "gui-home")
        payload = json.loads(wire["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("memory", payload)
        self.assertEqual(payload["context_id"], "shared")

    def test_broken_index_fails_open_and_keeps_only_the_on_demand_memory_route(self):
        fixture = self.make_fixture()
        (fixture.mei / "registry/continuity.yaml").write_text("entries: wrong\n", encoding="utf-8")
        wire = self.run_hook(fixture, "SessionStart", home=fixture.root / "gui-home")
        self.assertTrue(wire["continue"])
        payload = json.loads(wire["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(payload["status"], "context_unavailable")
        self.assertEqual(payload["continuity_check"]["status"], "blocked")
        self.assertEqual(payload["memory"]["status"], "on_demand")

    def test_explicit_diagnosis_honors_configured_memory_root(self):
        fixture = self.make_fixture()
        personal = fixture.mei / "memory/markdown/personal"
        personal.mkdir()
        (personal / "MEMORY.md").write_text("# Configured root marker\n", encoding="utf-8")
        (fixture.mei / "local").mkdir()
        (fixture.mei / "local/paths.toml").write_text(f"[paths]\nmemory_root = '{personal}'\n", encoding="utf-8")
        payload = self.run_hook(fixture, "SessionStart", home=fixture.root / "gui-home", extra=["--diagnose"])
        self.assertEqual(payload["memory"]["root"], str(personal.resolve()))
        self.assertIn("Configured root marker", payload["memory"]["text"])

    def test_external_vault_requires_explicit_sync_without_a_projection_worker(self):
        fixture = self.make_fixture()
        (fixture.mei / "local").mkdir()
        (fixture.mei / "local/paths.toml").write_text(
            f"[paths]\nobsidian_vault = '{fixture.root / 'external-vault'}'\n"
            "[host]\nobsidian_projection_profile = 'mei-obsidian-projection'\n", encoding="utf-8")
        wire = self.run_hook(fixture, "PostCompact", home=fixture.root / "gui-home", trigger="auto")
        self.assertEqual(wire, {"continue": True})
        self.assertFalse((fixture.root / "external-vault").exists())

    def test_direct_root_post_compact_needs_no_projection_sandbox_or_note_copy(self):
        fixture = self.make_fixture()
        memory = fixture.mei / "memory/markdown"
        (fixture.mei / "local").mkdir()
        (fixture.mei / "local/paths.toml").write_text(
            f"[paths]\nmemory_root = '{memory}'\nobsidian_vault = '{memory}'\n"
            "obsidian_memory_dir = ''\n[host]\nobsidian_projection_profile = 'mei-obsidian-projection'\n", encoding="utf-8")
        before = {path: path.read_bytes() for path in memory.rglob("*") if path.is_file()}
        wire = self.run_hook(fixture, "PostCompact", home=fixture.root / "gui-home", trigger="auto")
        self.assertEqual(wire, {"continue": True})
        self.assertEqual({path: path.read_bytes() for path in memory.rglob("*") if path.is_file()}, before)
        self.assertFalse((memory / "views").exists())

    def test_hooks_do_not_read_canonical_memory_or_load_selected_snapshot_twice(self):
        from continuity_adapters import load_context, main
        fixture = self.make_fixture()
        for event in ("SessionStart", "PostCompact"):
            envelope = {"hook_event_name": event, "cwd": str(fixture.repo), "session_id": "any-thread"}
            with self.subTest(event=event), redirect_stdout(io.StringIO()), \
                    patch("continuity_adapters.sys.stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(envelope).encode()))), \
                    patch("continuity_adapters.load_context", wraps=load_context) as read, \
                    patch("continuity_adapters._memory_digest", side_effect=AssertionError("unexpected vault read")):
                self.assertEqual(main(["--mei-root", str(fixture.mei)]), 0)
                read.assert_called_once()
