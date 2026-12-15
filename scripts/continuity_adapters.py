"""Host-facing read adapters and a narrow native continuity hook command.

The functions provide stable read-only GUI/TUI entry points while keeping repository
identity, validation, status calculation, and diagnostics in ``load_context``.
The opt-in command handles native lifecycle metadata for one selected writer;
it neither installs hooks nor performs semantic sync.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__:  # Support package imports from the repository root.
    from .check_continuity import ContinuityError, _attachment, _safe_relative_path, load_context, saved_record_integrity
else:  # Support direct imports when ``scripts`` is on ``sys.path``.
    from check_continuity import ContinuityError, _attachment, _safe_relative_path, load_context, saved_record_integrity


SUPPORTED_HOSTS = frozenset(("gui1", "gui2", "gui", "tui"))
READ_EVENTS = frozenset(("SessionStart", "PostCompact"))
WRITE_EVENTS = frozenset(("UserPromptSubmit", "PreCompact"))
STOP_EVENT = "Stop"
HOOK_EVENTS = READ_EVENTS | WRITE_EVENTS | {STOP_EVENT}
HOOK_INPUT_LIMIT = 65_536
_SESSION_SOURCES = frozenset(("startup", "resume", "clear", "compact", "fork"))
_COMPACT_TRIGGERS = frozenset(("auto", "manual"))
_MANUAL_COMPACT_GATE = "Verify a clean selected Mei context before manual compact."


def _known(value: Any, choices: frozenset[str], default=None):
    return value if isinstance(value, str) and value in choices else default


def _session_id(value: Any) -> str | None:
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,100}", value) else None


def _event_receipt(args, envelope, host, *, wire=None, error=None, reason=None, outcome=None, details=None):
    """Five latest metadata receipts per repo/host, no prompts or transcript text.

    These record adapter observations, NOT host authenticity or effective grants.
    No receipt means unknown, not proof that the host never fired an event.
    """
    event = _known(envelope.get("hook_event_name"), HOOK_EVENTS)
    if event is None or args.repo_root is None:
        # Do not guess a repo or event from malformed or oversized input.
        return "not_applicable"
    try:
        if (_local_config(args.mei_root).get("host", {}).get("event_diagnostics") is not True
                and not (args.mei_root / "local/host-setup.json").is_file()):
            return "disabled"
        if __package__:
            from .check_continuity import repo_id_for
            from .checkpoint_continuity import _context_lock, _replace_record
        else:
            from check_continuity import repo_id_for
            from checkpoint_continuity import _context_lock, _replace_record
        repo_id = repo_id_for(args.repo_root)
        directory = _safe_relative_path(args.mei_root, f"local/hook-events/{repo_id}/{host}", "event receipt")
        directory.mkdir(parents=True, exist_ok=True)
        finished = wire is not None or envelope.get("finished") is True
        value = {"event": event, "host": host, "host_source": "configured_home_or_explicit_argument",
                 "repo_id": repo_id, "time": datetime.now(timezone.utc).isoformat(),
                 "stage": "finished" if finished else "started", "native_event_verified": False,
                 "trigger": _known(envelope.get("trigger"), _COMPACT_TRIGGERS, "unspecified"),
                 "session_sha256": hashlib.sha256((_session_id(envelope.get("session_id")) or "").encode()).hexdigest(),
                 "permission_source": "hook_process_environment", "effective_permissions_verified": False}
        if turn := _session_id(envelope.get("turn_id")):
            value["turn_sha256"] = hashlib.sha256(turn.encode()).hexdigest()
        if event == "SessionStart":
            value["source"] = _known(envelope.get("source"), _SESSION_SOURCES, "unspecified")
        if event == STOP_EVENT:
            value["stop_hook_active"] = envelope.get("stop_hook_active") is True
        if wire is not None:
            value.update(allow=wire.get("continue", True), save_requested=wire.get("decision") == "block",
                         outcome=outcome or ("adapter_failure" if error else "adapter_returned"),
                         reason=reason or "adapter_returned")
            if details:
                value.update({key: details[key] for key in ("recorded", "status", "generation", "synced_generation") if key in details})
            if error:
                value["error_type"] = type(error).__name__
        if args.context_id and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,79}", args.context_id):
            value["context_id"] = args.context_id
        failure_stage = _known(envelope.get("failure_stage"), frozenset(("timeout", "response", "launch", "exit")))
        if failure_stage:
            value["failure_stage"] = failure_stage
        exit_code = envelope.get("exit_code")
        if type(exit_code) is int:
            value["exit_code"] = exit_code
        with _context_lock(directory, 0.2):
            path = _safe_relative_path(directory, f"{event}.json", "event receipt")
            _replace_record(path, (json.dumps(value) + "\n").encode())
        return "recorded"
    except (ContinuityError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return "unavailable:" + type(exc).__name__


def _emit(args, envelope, host, wire, *, error=None, reason=None, outcome=None, details=None):
    status = _event_receipt(args, envelope, host, wire=wire, error=error, reason=reason, outcome=outcome, details=details)
    if status not in {"disabled", "recorded", "not_applicable"}:
        # Do not pretend missing write permission produced a durable diagnostic.
        output = wire.get("hookSpecificOutput", {})
        if "additionalContext" in output:
            context = json.loads(output["additionalContext"])
            context["event_diagnostics"] = status
            output["additionalContext"] = json.dumps(context, ensure_ascii=False)
        elif not wire.get("suppressOutput"):
            # Append to an existing action rather than emitting a second UI message.
            if not wire["continue"]:
                key = "stopReason"
            elif wire.get("decision") == "block":
                key = "reason"
            else:
                key = "systemMessage"
            warning = "Mei lifecycle receipt unavailable."
            wire[key] = f"{wire[key]} {warning}" if key in wire else warning
    print(json.dumps(wire, ensure_ascii=False))


def select_context(repo_root: str | Path, *, mei_root: str | Path, remote: str | None = None) -> dict[str, Any]:
    """Pick the one open context for a repository; never create or merge contexts."""
    selection, _, _ = _context_selection(repo_root, mei_root=mei_root, remote=remote)
    return selection


def _context_selection(repo_root: str | Path, *, mei_root: str | Path, remote: str | None = None):
    """Return selection and its validated snapshot for the read-only hook path."""
    if __package__:
        from .check_continuity import _read_yaml, _validate, _assert_no_reparse, _assert_private, MAX_INDEX_LINES, repo_id_for
    else:
        from check_continuity import _read_yaml, _validate, _assert_no_reparse, _assert_private, MAX_INDEX_LINES, repo_id_for
    repo_id = repo_id_for(repo_root, remote)
    attached = _attachment(Path(mei_root), Path(repo_root), repo_id=repo_id if remote is None else None)
    if attached:
        selected = attached["context_id"]
        state = load_context(repo_root, selected, mei_root=mei_root, remote=remote)
        if state["project"]["status"] == "completed":
            return {"status": "context_completed", "repo_id": repo_id, "context_id": selected}, state, attached
        return {"status": "selected", "repo_id": repo_id, "context_id": selected, "selection": "explicit_attachment"}, state, attached
    selected = _local_config(Path(mei_root)).get("continuity", {}).get("selected_contexts", {}).get(repo_id)
    if selected is not None:
        # A local explicit repo/context binding is not a guess from a writable path.
        state = load_context(repo_root, selected, mei_root=mei_root, remote=remote)
        if state["project"]["status"] == "completed":
            return {"status": "context_completed", "repo_id": repo_id, "context_id": selected,
                    "required_action": "select_active_context"}, state, None
        return {"status": "selected", "repo_id": repo_id, "context_id": selected, "selection": "explicit_local_binding"}, state, None
    index_path = Path(mei_root) / "registry" / "continuity.yaml"
    _assert_no_reparse(index_path)
    if not index_path.is_file():
        return {"status": "context_missing", "repo_id": repo_id, "candidates": []}, None, None
    index, raw = _read_yaml(index_path)
    _validate(index, "continuity-index.schema.json", index_path)
    _assert_private(index, index_path)
    if len(raw.splitlines()) > MAX_INDEX_LINES:
        raise ContinuityError("continuity index exceeds its line cap")
    keys = [(item["repo_id"], item["context_id"]) for item in index["entries"]]
    if len(keys) != len(set(keys)):
        raise ContinuityError("duplicate repo/context entry")
    candidates = []
    candidate_state = None
    for entry in index.get("entries", []):
        if entry.get("repo_id") != repo_id or entry.get("status") == "completed":
            continue
        try:
            state = load_context(repo_root, entry["context_id"], mei_root=mei_root, remote=remote)
        except ContinuityError:
            candidates.append(entry["context_id"])  # An unreadable context still needs an explicit choice.
            continue
        if state["project"]["status"] != "completed":
            if not candidates:
                candidate_state = state
            candidates.append(entry["context_id"])
    if not candidates:
        return {"status": "context_missing", "repo_id": repo_id, "candidates": [], "required_action": "create_or_select"}, None, None
    if len(candidates) > 1:
        return {"status": "context_ambiguous", "repo_id": repo_id, "candidates": sorted(candidates), "required_action": "select"}, None, None
    return {"status": "selected", "repo_id": repo_id, "context_id": candidates[0]}, candidate_state, None


def _memory_digest(mei_root: Path) -> dict[str, Any]:
    try:
        if __package__:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
        from memory_markdown import memory_digest, resolve_memory_root

        return memory_digest(resolve_memory_root(mei_root))
    except Exception as exc:  # Explicit host diagnosis reports memory failures as data.
        return {"status": "unavailable", "error": type(exc).__name__}


def _local_config(mei_root: Path) -> dict[str, Any]:
    import tomllib

    try:
        with (Path(mei_root) / "local" / "paths.toml").open("rb") as stream:
            return tomllib.load(stream)
    except (OSError, ValueError):
        return {}


def _host_for_home(mei_root: Path, actual_home: Path) -> str:
    """Label the surface from the configured homes; the label never grants writes."""
    paths = _local_config(mei_root).get("paths", {})
    if not isinstance(paths, dict):
        return "gui"
    for host in ("gui2", "gui1"):
        home = paths.get(f"codex_home_{host}")
        try:
            if isinstance(home, str) and home and Path(home).resolve() == actual_home.resolve():
                return host
        except OSError:
            pass
    tui_home = paths.get("codex_home_tui")
    try:
        if isinstance(tui_home, str) and tui_home and Path(tui_home).resolve() == actual_home.resolve():
            return "tui"
    except OSError:
        pass
    return "gui"


def _injection_enabled(mei_root: Path) -> bool:
    """The existing opt-out also suppresses the on-demand memory locator."""
    host_config = _local_config(mei_root).get("host", {})
    return isinstance(host_config, dict) and host_config.get("memory_injection", True) is not False


def _continuity_check(state, *, event, checkpoint_allowed, source=None, selection_status=None, action=None):
    """Supply a bounded readback route, never saved task text or a recovery receipt."""
    source = _known(source, _SESSION_SOURCES, "unspecified")
    check = {"source_event": event, "source": source,
             "status": "blocked", "handoff_integrity": False,
             "recovery_verified": False, "latest_progress_verified": False,
             "checkpoint_allowed": False, "saved_task_authorized": False,
             "default_action": "read_only_check"}
    if action:
        check.update({key: action[key] for key in ("required_action", "recovery_action") if key in action})
    if state is None and selection_status == "context_missing":
        check.update(status="not_attached", instructions=[
            "No Mei handoff is selected. Continue the current request without requiring Mei enrollment; do not auto-enroll."])
        return check
    if state is None:
        check["instructions"] = ["Do not resume an unverified task. Inspect Mei read-only if relevant; do not guess a context "
                                 "or block independently authorized work."]
        return check
    cp = state["checkpointer"]
    integrity = saved_record_integrity(state)
    readable = integrity and state["status"] in {"clean", "dirty", "needs_reconcile"}
    route = ("Before the next task action, run" if source == "compact" else
             "Only if the current request needs this handoff, run")
    check.update(
        status="pending_agent_readback" if readable else "blocked",
        handoff_integrity=integrity,
        checkpoint_allowed=checkpoint_allowed and state["status"] in {"clean", "dirty"} and integrity,
        expected={key: state[key] for key in ("repo_id", "context_id", "project_sha256", "index_sha256")},
        instructions=[
            f"{route} the installed mei-continuity check read-only for the exact expected pair. Compare repo/context, "
            "project/index hashes and synced_generation; inspect status and current task evidence separately.",
            "Only current user intent authorizes resuming. Do not replay uncertain external actions, automatically reconcile "
            "or take over. Matching bytes do not verify unsaved progress.",
        ],
    )
    check["expected"].update(generation=cp["generation"], synced_generation=cp["synced_generation"],
                             dirty=cp["dirty"], needs_reconcile=state["needs_reconcile"])
    if not readable:
        check["instructions"].append("Do not resume mutations from this blocked handoff.")
    elif check["checkpoint_allowed"]:
        check["instructions"].append("If authorized, save reviewed milestones through mei-continuity and independently read back.")
    return check


def handoff_status(repo_root: Path, state: dict[str, Any], *, mei_root: Path) -> dict[str, Any]:
    """Read-only workflow hints, not authorization or proof of task coverage."""
    attached = _attachment(mei_root, repo_root)
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
    host = _host_for_home(mei_root, home)
    session = os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID")
    return _handoff_hints(state, attached=attached, host=host, session=session)


def _handoff_hints(state, *, attached, host, session):
    selected = bool(attached and attached["context_id"] == state["context_id"])
    writer = attached.get("writer") if selected else None
    identity_known = host in {"gui1", "gui2"} and _session_id(session) is not None
    owns = bool(writer and identity_known and writer == {"host": host, "session_id": session})
    status = state["status"]
    if status in {"needs_reconcile", "conflict", "stale"}:
        action = "explicit_recovery_required"
    elif status in {"completed", "retired"}:
        action = "terminal_context"
    elif not attached:
        action = "explicit_enrollment_required"
    elif not selected:
        action = "select_attached_context"
    elif not identity_known:
        action = "verify_current_identity"
    elif owns:
        action = "save_and_read_back"
    elif status == "clean":
        action = "explicit_clean_takeover" if writer else "explicit_writer_selection"
    else:
        action = "source_writer_save_required"
    result = {
        "role": "writer" if owns else "observer",
        "registered_writer": writer, "current_host": host if host in {"gui1", "gui2"} else None,
        "identity_source": "process_environment_and_configured_home",
        "authorization_verified": False,
        "can_save": owns and status in {"clean", "dirty"},
        "required_action": action, "latest_progress_verified": False,
        "coverage_note": "Clean validates saved records, not coverage of current work. "
                         "Only an agent-reviewed payload, successful save and independent readback verify a handoff; "
                         "Markdown alone is not a checkpoint.",
    }
    if action == "explicit_recovery_required":
        if not attached:
            recovery = "explicit_enrollment_required"
        elif not selected:
            recovery = "select_attached_context"
        elif not identity_known:
            recovery = "verify_current_identity"
        elif not writer:
            recovery = "scoped_maintenance_recovery_required"
        elif state["project"]["status"] == "completed":
            recovery = "completion_lifecycle_review_required"
        elif status == "conflict":
            recovery = "inspect_conflict_and_reread"
        elif status == "stale":
            recovery = "repair_stable_refs_and_reread"
        else:
            recovery = ("current_writer_reviewed_reconcile_requires_explicit_authorization"
                        if owns else "source_writer_recovery_required")
        result["recovery_action"] = recovery
    return result


def read_context(
    repo_root: str | Path,
    context_id: str,
    *,
    host: str,
    mei_root: str | Path | None = None,
    remote: str | None = None,
) -> dict[str, Any]:
    """Read one shared context for a supported host without mutating state."""
    if not isinstance(host, str) or host not in SUPPORTED_HOSTS:
        supported = ", ".join(sorted(SUPPORTED_HOSTS))
        raise ContinuityError(f"host must be one of: {supported}")
    return load_context(
        repo_root,
        context_id,
        mei_root=mei_root,
        remote=remote,
        host=host,
    )


def read_gui_context(
    repo_root: str | Path,
    context_id: str,
    *,
    mei_root: str | Path | None = None,
    remote: str | None = None,
) -> dict[str, Any]:
    """Read one context for a GUI caller."""
    return read_context(
        repo_root,
        context_id,
        host="gui",
        mei_root=mei_root,
        remote=remote,
    )


def read_tui_context(
    repo_root: str | Path,
    context_id: str,
    *,
    mei_root: str | Path | None = None,
    remote: str | None = None,
) -> dict[str, Any]:
    """Read one context for a TUI caller."""
    return read_context(
        repo_root,
        context_id,
        host="tui",
        mei_root=mei_root,
        remote=remote,
    )


def read_gui1_context(repo_root: str | Path, context_id: str, **kwargs: Any) -> dict[str, Any]:
    """Read the GUI1 context without changing historical GUI/TUI labels."""
    return read_context(repo_root, context_id, host="gui1", **kwargs)


def read_gui2_context(repo_root: str | Path, context_id: str, **kwargs: Any) -> dict[str, Any]:
    """Read the GUI2 context from the former TUI home, without writing."""
    return read_context(repo_root, context_id, host="gui2", **kwargs)


__all__ = ["SUPPORTED_HOSTS", "read_context", "read_gui1_context", "read_gui2_context",
           "read_gui_context", "read_tui_context"]


def _hook_state(selection, state):
    if state is None:
        return {key: selection[key] for key in ("status", "repo_id", "context_id") if key in selection}
    cp = state["checkpointer"]
    return {key: state[key] for key in ("status", "repo_id", "context_id", "project_sha256", "index_sha256", "needs_reconcile")} | {
        "generation": cp["generation"], "synced_generation": cp["synced_generation"],
    }


def _selection_reason(selection):
    return "not_attached" if selection["status"] == "context_missing" else selection["status"]


def _startup_wire(context):
    return {"continue": True, "hookSpecificOutput": {
        "hookEventName": "SessionStart", "additionalContext": json.dumps(context, ensure_ascii=False),
    }}


def main(argv: list[str] | None = None) -> int:
    """Native hook command; consume metadata, never open a transcript locator."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, help="Default: the validated hook workspace.")
    parser.add_argument("--context-id", help="Explicit context; otherwise the one open context is selected.")
    parser.add_argument("--mei-root", required=True, type=Path)
    parser.add_argument("--host", default="auto", choices=sorted(SUPPORTED_HOSTS | {"auto"}))
    parser.add_argument("--writer-thread-id", help="Optional: restrict lifecycle writes to one native thread.")
    parser.add_argument("--codex-home", type=Path, help="Optional: restrict lifecycle writes to one CODEX_HOME.")
    parser.add_argument("--diagnose", action="store_true", help="Read-only host/context/memory diagnostics; no hook input or writes.")
    args = parser.parse_args(argv)
    actual_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    home_matches = not args.codex_home or actual_home.resolve() == args.codex_home.resolve()
    host = args.host if args.host != "auto" else _host_for_home(args.mei_root, actual_home)
    if args.diagnose:
        try:
            repository = args.repo_root or Path.cwd()
            selected = {"status": "selected", "context_id": args.context_id} if args.context_id else select_context(repository, mei_root=args.mei_root)
            result = {"status": "ok", "host": host, "codex_home": str(actual_home), "context": selected,
                      "memory": _memory_digest(args.mei_root), "native_permissions_verified": False,
                      "cold_session_verified": False}
            if selected.get("status") == "selected":
                state = read_context(repository, selected["context_id"], host=host, mei_root=args.mei_root)
                result["context"].update({"status": state["status"], "project_sha256": state["project_sha256"],
                                         "generation": state["checkpointer"]["generation"]})
            if selected.get("status") not in {"selected", "clean"} or result["memory"].get("status") != "ok":
                result["status"] = "needs_attention"
        except (ContinuityError, OSError, ValueError, TypeError) as exc:
            result = {"status": "unavailable", "error": type(exc).__name__}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] == "ok" else 1
    event = None
    manual_compact = False
    failure_reason = "invalid_envelope"
    envelope = {}
    try:
        raw = sys.stdin.buffer.read(HOOK_INPUT_LIMIT + 1)
        if len(raw) > HOOK_INPUT_LIMIT:
            failure_reason = "input_over_cap"
            raise ContinuityError("hook envelope exceeds its hard cap")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ContinuityError("hook envelope must be an object")
        envelope = parsed
        event = _known(envelope.get("hook_event_name"), HOOK_EVENTS)
        if event is None:
            failure_reason = "unsupported_event"
            raise ContinuityError("unsupported host event")
        trigger = envelope.get("trigger")
        if event in {"PreCompact", "PostCompact"} and trigger is not None and not isinstance(trigger, str):
            raise ContinuityError("invalid compact trigger")
        manual_compact = event == "PreCompact" and trigger == "manual"

        failure_reason = "invalid_workspace"
        workspace = envelope.get("cwd")
        if not isinstance(workspace, str) or not Path(workspace).is_absolute() or not Path(workspace).is_dir():
            raise ContinuityError("hook workspace must be an existing absolute directory")
        args.repo_root = args.repo_root or Path(workspace)
        if Path(workspace).resolve() != args.repo_root.resolve():
            failure_reason = "workspace_mismatch"
            raise ContinuityError("hook workspace differs from selected repository")

        failure_reason = "context_unavailable"
        if args.context_id:
            selection = {"status": "selected", "context_id": args.context_id}
            attached = _attachment(args.mei_root, args.repo_root)
            state = None
        else:
            selection, state, attached = _context_selection(args.repo_root, mei_root=args.mei_root)
        context_id = selection.get("context_id")
        args.context_id = context_id
        _event_receipt(args, envelope, host)
        session = _session_id(envelope.get("session_id"))
        thread_matches = bool(session and (not args.writer_thread_id or args.writer_thread_id == session))
        actual_host = host if args.host == "auto" else _host_for_home(args.mei_root, actual_home)
        attached_writer = bool(attached and home_matches and thread_matches and host == actual_host
                               and attached["context_id"] == context_id
                               and attached.get("writer") == {"host": host, "session_id": session})
        is_writer = attached_writer or bool(not attached and home_matches and thread_matches and args.writer_thread_id)

        # The resolution path already loaded a validated snapshot; write operations
        # still re-read and re-check ownership inside their own context lock.
        if context_id and state is None and (event in READ_EVENTS
                                            or (event == STOP_EVENT and envelope.get("stop_hook_active") is not True)
                                            or (event == "PreCompact" and not is_writer)):
            state = read_context(args.repo_root, context_id, host=host, mei_root=args.mei_root)

        details = _hook_state(selection, state)
        outcome = None
        # Lifecycle bookkeeping is not an agent-facing report. Keep the routine
        # wire quiet; receipts and explicit inspection hold the machine details.
        wire = {"continue": True}
        if event == "SessionStart":
            action = (_handoff_hints(state, attached=attached, host=actual_host,
                                     session=session if host == actual_host and home_matches and thread_matches else None)
                      if state is not None else None)
            check = _continuity_check(state, event=event, checkpoint_allowed=attached_writer,
                                      source=envelope.get("source"), selection_status=selection["status"], action=action)
            reason = {"pending_agent_readback": "readback_required", "blocked": "readback_blocked",
                      "not_attached": "not_attached"}[check["status"]]
            context = {"continuity_check": check, "host": host, **details,
                       "permission_report": {"value": _session_id(os.environ.get("CODEX_PERMISSION_PROFILE")) or "unreported",
                                             "source": "hook_process_environment", "verified": False,
                                             "effective_permissions": "not_inspected"}}
            if _injection_enabled(args.mei_root):
                context["memory"] = {"status": "on_demand", "entrypoint": "mei-memory"}
            wire = _startup_wire(context)
        elif event == "PostCompact":
            reason = "compact_observed" if state else _selection_reason(selection)
            if reason == "context_ambiguous":
                wire["systemMessage"] = "Multiple Mei contexts match; select one before using saved work."
            elif state and (not saved_record_integrity(state) or state["status"] == "conflict"
                            or any(ref["stale"] for ref in state["stable_refs"])):
                wire["systemMessage"] = "Mei handoff needs a read-only check before resuming saved work."
        elif event == STOP_EVENT:
            if envelope.get("stop_hook_active") is True:
                reason = "stop_already_attempted"
            elif state is None:
                reason = _selection_reason(selection)
            else:
                # Dirty state and writer identity are necessary, never user authorization.
                owns_state = is_writer and state["checkpointer"]["writer_session_id"] == f"{host}-{session}"[:128]
                needs_save = state["status"] == "dirty" and owns_state
                reason = ("current_writer_dirty" if needs_save else
                          "explicit_recovery_required" if state["status"] in {"needs_reconcile", "conflict", "stale"} else
                          "another_writer" if state["status"] == "dirty" else "no_save_required")
                if needs_save:
                    # continue:false ends a turn; decision:block requests one
                    # continuation. Do not ask for another after stop_hook_active.
                    wire["decision"] = "block"
                    wire["reason"] = (
                        "If the current task authorizes a checkpoint, save the current handoff through mei-continuity "
                        f"for repo={state['repo_id']} context={context_id} using a fresh snapshot and reviewed fields; "
                        "read back independently. "
                        "Otherwise stop without saving. Do not retry, enroll, reconcile, or change permissions."
                    )
        elif not context_id or (not is_writer and event == "UserPromptSubmit"):
            reason = _selection_reason(selection) if not context_id else "observer"
            # A witness cannot mark another writer's checkpoint. No context is
            # created by a hook, and ambiguity may require a manual selection.
            details.update(recorded=False)
            if event == "UserPromptSubmit":
                wire["suppressOutput"] = True
            else:
                wire["continue"] = not manual_compact or selection["status"] == "context_missing"
        elif not is_writer:
            reason = "observer"
            allow = not manual_compact or state["status"] in {"clean", "completed", "retired"}
            if not allow:
                reason = "sync_required"
            details.update(recorded=False)
            wire["continue"] = allow
        else:
            failure_reason = "record_failed"
            if __package__:
                # Existing writer modules use direct-script imports.
                sys.path.insert(0, str(Path(__file__).resolve().parent))
            from sync_continuity import handle_lifecycle_event

            lifecycle = "user_prompt_submit" if event == "UserPromptSubmit" else {
                "manual": "precompact_manual", "auto": "precompact_auto",
            }.get(trigger, "precompact_unknown")
            result = handle_lifecycle_event(
                args.repo_root, context_id, lifecycle, mei_root=args.mei_root,
                writer_session_id=f"{host}-{session}"[:128],
            )
            reason = result.get("reason", "adapter_returned")
            allow = not manual_compact or result["allow"]
            details = {key: details[key] for key in ("repo_id", "context_id") if key in details} | {
                key: result[key] for key in ("recorded", "status", "generation", "synced_generation") if key in result
            }
            wire["continue"] = allow
            if reason in {"lock_timeout", "record_failed"}:
                outcome = "adapter_failure"
                if allow:
                    wire["systemMessage"] = "Mei could not record this lifecycle event."
        if not wire["continue"]:
            wire["stopReason"] = _MANUAL_COMPACT_GATE
        if reason == "not_attached":
            outcome = "not_attached"
        elif wire.get("suppressOutput"):
            outcome = "skipped"
        _emit(args, envelope, host, wire, reason=reason, outcome=outcome, details=details)
    except (ContinuityError, OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        # Unknown or rejected input cannot safely identify a manual gate.
        # Keep the prompt/automatic event moving, never echo raw input or errors.
        wire = {"continue": not manual_compact}
        message = f"Mei continuity unavailable: {failure_reason}."
        if manual_compact:
            wire["stopReason"] = f"{_MANUAL_COMPACT_GATE} {message}"
        else:
            wire["systemMessage"] = message
        if event == "SessionStart":
            context = {
                "status": "context_unavailable", "reason": failure_reason,
                "continuity_check": _continuity_check(None, event=event, checkpoint_allowed=False, source=envelope.get("source")),
            }
            if failure_reason == "context_unavailable" and _injection_enabled(args.mei_root):
                context["memory"] = {"status": "on_demand", "entrypoint": "mei-memory"}
            wire.update(_startup_wire(context))
        _emit(args, envelope, host, wire, reason=failure_reason, details={"recorded": False}, error=exc)
    # A valid native response is controlled by JSON; non-zero exit would discard
    # an intentional manual-compact continue:false gate.
    return 0



if __name__ == "__main__":
    raise SystemExit(main())
