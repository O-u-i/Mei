# Continuity Cases

Each case is synthetic and keeps raw chat text out of the fixture.

## Expected cases

| Case | Preconditions and input | Invocation and assertions |
|---|---|---|
| Inspect only | Current request diagnoses continuity; saved next step names another project's work | Fresh installed `check` and scoped investigation only; no service launch, saved-task execution, reconcile or takeover. |
| Bare invocation | Skill is selected without a save/resume operation | Default to inspect; no second user prompt is required to establish read-only scope. |
| Explicit resume | Current request continues the saved task | Compare fresh readback and task evidence before authorized work; report checkpoint blockers without impersonation. |
| Normal save | One active context, fresh snapshot, reviewed project fields | `continuity_handoff.py` returns `handoff_saved`; project generation advances and a draft, if requested, is outside `memory/markdown`. |
| Cold start | Same repo has one active context in the validated index | `check_continuity.py` from a new process returns the same context and project hash. |
| Stale snapshot | Another writer advances generation after the snapshot | Save returns `conflict`; project and checkpointer bytes remain unchanged. |
| Permission denial | Actual host denies the selected writer operation | The command stops with a bounded error and writes no fallback path. |
| Stop once | Dirty state and `stop_hook_active` false, then true | First Stop asks the current agent to save; the second returns `continue: true` without a write. |
| Compact | Dirty manual compact or automatic compact | Manual returns `continue: false`; automatic returns `continue: true` and records reconcile debt. |

## Run current verification

Run `python -m unittest tests.test_continuity_handoff tests.test_adapters` from
the configured checkout, then repository validation. Test output and scoped
behavioral checks are evidence for that revision, not proof of native host
reload, lossless compaction or coverage of unsaved reasoning.
