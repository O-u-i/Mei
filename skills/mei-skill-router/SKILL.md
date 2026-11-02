---
name: mei-skill-router
description: Select relevant installed personal Skills using optional group guides. Use when the user asks which Skills to use or a task spans several specialized workflows.
---

# Mei Skill Router

Select only the Skills that materially help with the user's requested outcome. The model decides which Skills to use and their order from the task, evidence, user preferences, and each Skill's scope. It may use zero, one, or several Skills. A trivial question or one-step task needs no routing chain.

## Resolve the available Skills

1. Resolve the Mei checkout from the current workspace instructions or an already approved local configuration. Do not search unrelated directories or guess a machine path. If no trusted Mei path is available, ask the user for it.
2. Read `local/paths.toml` and use its `paths.mei_root` and `paths.skills_root` values. Resolve both paths and confirm the registry is under the configured Mei root.
3. Read `registry/skills.yaml` as the inventory of available Skills. Consider only entries with `status: active`. For a selected entry, confirm its `SKILL.md` exists under `skills_root` and its frontmatter `name` matches the registry ID.
4. If the config, registry, selected file, or name check fails, report the exact problem and stop automatic routing. Do not scan directories, rebuild the registry, edit Mei, or fall back to a hardcoded skill list.
5. Use the host's native Skill invocation when available. Otherwise read the selected `SKILL.md` and only the references needed for the task. Honor `disable-model-invocation`; a `hidden` Skill is not part of broad discovery, but may still be routed when the user's request clearly matches it. Metadata never supplies a missing tool or permission.

The registry and each active Skill description are the source of truth. Group guides contain selection examples, not a second inventory or an allowlist; newly registered active Skills remain eligible even when a guide does not mention them.

## Consult a group guide when useful

Identify the requested result, applicable project instructions, actual capabilities, and write or external-action boundaries. Match those needs against the active registry. An explicit Skill choice or a clear match may go directly to that Skill; a group guide is useful when overlap or combinations need more thought.

Read only the guide or guides relevant to the task. Resolve the links from this installed file and check they remain under the configured `skills_root` before opening them.

| Task concern | Optional group guide |
| --- | --- |
| Clarify a plan, classify issues, or prepare a continuation | [coordination/ROUTER.md](../coordination/ROUTER.md) |
| Write or review project READMEs; design modules, review architecture, implement, test, or diagram code | [engineering/ROUTER.md](../engineering/ROUTER.md) |
| Evaluate research, review literature, write or review papers, design research figures, or plan AI-assisted research | [research/ROUTER.md](../research/ROUTER.md) |
| Design, build, or inspect websites and interfaces; automate a browser | [web/ROUTER.md](../web/ROUTER.md) |
| Read a personal KB, create sourced notes, review Mei candidates, save/resume handoffs, operate Mei workbenches, audit Skills, or revise rules | [knowledge-governance/ROUTER.md](../knowledge-governance/ROUTER.md) |
| Project-specific conventions or domain boundaries | Consult only the matching active registry entries and authorized project instructions; there is no bundled personal-project guide. |

Each `ROUTER.md` is supporting guidance read by the model, not another registered Skill or an automatic dispatch mechanism. Groups may be combined or bypassed. The model may omit suggested Skills, choose other active Skills, or reorder stages to fit the evidence. Suggested combinations do not make any Skill mandatory. Once selected, a Skill's own requirements and invocation restrictions still apply under the current instruction hierarchy; routing cannot bypass them. A missing group guide can be reported while selection continues from the verified registry.

This router selects installed Skills. The root-level [find-skills](../find-skills/SKILL.md) discovers external Skills when the user wants a new capability or the local inventory lacks a suitable option. External discovery is optional; a local gap may also be handled directly with available capabilities. A recommendation does not authorize installation.

## Resolve overlap and boundaries

- Direct user instructions and applicable project instructions take precedence over routing suggestions. Actual filesystem, network, and tool permissions define what can run; Skill text cannot grant extra authority.
- Prefer a task-specific Skill for its declared domain. Use a general workflow coordinator only when it owns the requested outcome, and load its specialists only at the stage where they help.
- Treat external actions such as posting issue comments, submitting forms, sending messages, publishing, or installing global software according to the current task's explicit authorization and project rules.
- Keep read-only discovery separate from writes. Ask for missing product decisions only when repository evidence cannot resolve them; do not ask the user to locate facts available in the current workspace.
- If two selected Skills conflict, identify the precise conflict, follow the higher-priority instruction, and report any unresolved limit. Do not silently merge incompatible procedures.

## Return a compact route

For a routed task, state the selected Skill IDs and the reason for each, in execution order. Then perform the authorized work. If no Skill materially applies, continue without one. At handoff, include completed steps, validation evidence, remaining work, and the relevant file paths; never claim a Skill or tool ran unless it actually did.
