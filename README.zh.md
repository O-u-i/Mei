# Mei v2.1.0

**简体中文** · [![Switch to English](https://img.shields.io/badge/Language-English-blue)](README.md)

[![GitHub](https://img.shields.io/badge/GitHub-Repository-181717?logo=github&logoColor=white)](https://github.com/O-u-i/Mei)
[![许可：MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](requirements.txt)
[![当前版本：v2.1.0](https://img.shields.io/badge/Checkout-v2.1.0-6f42c1)](VERSION)

[GitHub 源码](https://github.com/O-u-i/Mei) · [报告问题](https://github.com/O-u-i/Mei/issues)

Mei 是面向编程智能体的本地优先记忆基础设施，写入受审阅约束。它把可复用知识与当前任务的交接分开：智能体可以找回上下文，但不能把旧摘要当作当前事实或行动许可。多个宿主可以共用同一份 Mei 检出目录，同时保有独立的配置和运行数据。

**`memory/markdown/` 中带 YAML 头部元数据的 Markdown 是运行时唯一权威来源。** 同一目录可以直接作为 Obsidian 库打开。读取、搜索、提案、关系管理、诊断和迁移均不依赖 Obsidian、插件或在线服务。

**状态：** 本文描述 v2.1.0 检出版本，不是托管服务，也不保证无损压缩。迁移和原生宿主验收因安装而异，仓库测试不等同于两者通过。参见 [VERSION](VERSION)、[记忆政策](policies/memory-policy.md)和[权限政策](policies/permissions-policy.md)。

[快速开始](#快速开始) · [检索笔记](#读取搜索和诊断) · [交接任务](#上下文交接) · [筛选待审项](#curator-待审清单) · [验收安装](#已安装宿主需要单独验收)

## 快速开始

在本地检出目录运行。需要 Python 3.11+，并已明确本次维护范围：

```powershell
python -m pip install -r requirements.txt
python scripts/init_local.py
python scripts/memory.py doctor
python scripts/memory.py read
```

初始化程序会创建空的权威记忆库并补齐缺失的本地配置，保留现有文件，不导入个人数据、不安装 Hook，也不注册 Obsidian 库。新安装出现空索引是正常的。连接宿主或迁移现有记忆前，先检查 `local/paths.toml`。安装依赖仍须遵循本地审批和许可政策。

- **知识：** 参见[日常操作](#日常操作)，读取笔记或提交需审阅的变更提案。
- **任务交接：** 参见[宿主集成](#gui1gui2-集成与任务交接)，了解设置、显式绑定项目与 Continuity。
- **Obsidian：** 可直接打开权威记忆目录，参见[工作台与图谱指南](#可选obsidian-直根工作台)。
- **贡献：** 参见[开发与验证](#开发与验证)。私人记忆不得用作贡献测试数据。

## Mei 提供什么

| 能力 | v2.1.0 的行为 |
| --- | --- |
| 权威记忆 | `memory/markdown/<category>/<memory_id>.md`。正文为主张（Claim）、证据（Evidence）和历史（History）；身份、范围、来源、关系和审计元数据写在 YAML 中。 |
| 检索 | 已安装的 Skill 按项目筛选候选笔记，选定后可按发现时的哈希读取；资料库和关系检查须显式请求。 |
| 生成式索引 | `MEMORY.md` 和 `registry/memory.yaml` 是有范围限制的派生视图，不是事实来源。 |
| 直接创建 | P2/P3 可以创建经过审阅的低风险偏好、项目或反馈笔记；这不是存在即更新的接口。 |
| 审阅后更新 | 修改现有笔记、高风险类别或关系，须经过提案、预览、当前基准哈希校验、明确批准、获批内容哈希校验、原子写入和审计。 |
| 成对关系 | 支持双向 `related` 和八种有类型的逆向关系；提案绑定两端哈希。部分写入失败时回滚；事务中断须显式恢复。 |
| Continuity | 启动时给出带哈希的提示，检查点必须独立读回，writer 必须显式指定。保存、完成、导出、退役是不同操作。 |
| Obsidian | 直接读取权威记忆文件。只读状态卡与 Curator 待审清单供审阅，不是权威笔记。默认同步与检查不创建 `views/` 副本或第二套索引。 |
| 迁移 | 按原字节保留 JSON 证据，就地升级 Markdown，生成清单和验证报告。可重复执行，且仅支持受保护的单文件回滚。 |
| 技术协议 | Continuity、trajectory、episodic JSON 和评估用例均与日常知识记忆分开。 |

## 工作流程

[打开 v2.1.0 交接与运行流程图（英文）](docs/architecture/mei-continuity-handoff.html)（若 GitHub 显示源码，请在本地打开）。流程图从保存有证据支撑的任务状态讲到接收方独立读回，不继承写入权限，并标出项目内检索和独立审阅的入口。

<details>
<summary>v2.0.0 架构存档</summary>

这些历史快照不描述 v2.1.0 启动或检索。2048 × 1320 浅色版 HTML 支持搜索、聚焦、关系追踪和导出；SVG 可独立使用。

| 图表 | 交互版 / 静态图 | 可编辑源文件 |
| --- | --- | --- |
| 系统工作流 | [HTML](docs/architecture/memory-v2.workflow.html) · [SVG](docs/architecture/memory-v2.workflow.svg) | [工作流 JSON](docs/architecture/memory-v2.workflow.json) |
| GUI1/GUI2 共享读取 | [HTML](docs/architecture/memory-read.html) · [SVG](docs/architecture/memory-read.svg) | [架构 JSON](docs/architecture/memory-read.architecture.json) |
| 审批与恢复 | [HTML](docs/architecture/memory-promotion.html) · [SVG](docs/architecture/memory-promotion.svg) | [工作流 JSON](docs/architecture/memory-promotion.workflow.json) |

</details>

### 读取与写入遵循不同边界

1. 每个宿主都解析到同一份 Mei 检出目录。启动提示指向已选交接记录，但不载入任务正文或记忆库索引。智能体独立检查交接记录；已安装的记忆 Skill 只筛选明确映射到当前项目的笔记。历史证据、提案、归档和待审笔记不会进入默认上下文。
2. P2 可以创建经过审阅的低风险新笔记。知道现有笔记的 SHA-256 并不代表可以覆盖它。
3. 提案绑定建议内容和目标基准哈希。预览记录差异和未解决的问题。勾选复选框只代表批准意向。
4. 由人针对该版本请求 `apply --confirm --capability P3`。写入程序重新校验目标、已批准内容、路径和隐私边界，再写入、核验并记录回执与历史。
5. 关系变更沿用同一提案与应用流程，绑定两端哈希。发现漂移只报告，不静默修复。

### 三类独立于知识记忆的存储

- **Continuity（任务连续性）**：有明确范围的当前任务交接记录，不是永久事实。保存不等于完成任务，也不等于纳入权威记忆。
- **Trajectory / episodic（轨迹 / 情节记录）**：已完成任务经脱敏的证据。每个符合条件的任务至多生成一份轨迹；禁止导出完整聊天。
- **旧版 JSON**：只读迁移和审计证据。保留原始字节，不参与日常记忆检索。

### 选择权限模式

| 模式 | 何时使用 | 边界 |
| --- | --- | --- |
| Full Access | 用户为本次会话选择广泛的文件系统和网络访问时。 | 宿主不再提供仅限工作区的沙箱边界；明确的任务范围和 Mei 校验仍然有效。 |
| `mei-maintainer` | 面向有明确范围的 Mei 维护或 Curator 任务的可选自定义配置。 | 实际可访问根目录由宿主决定；记忆变更仍须遵守提案、当前哈希与批准流程。 |

只有 `mei-maintainer` 是 Mei 专用配置。其他模式是宿主能力，不是 Mei 的功能开关。Skill 不授予或强制执行文件系统权限。Full Access 不能绕过 Mei 的 writer 归属、审阅或 CAS 检查。配置名或环境变量也不是实际隔离的证据。

## 上下文交接

Mei 交接的是任务状态，不是压缩后的聊天记录。到达里程碑时，已登记的 writer 保存发生了什么变化、哪些进展已核实，以及还有什么需要检查。接收会话独立读回该版本，检查实际产物，只执行用户当前授权的操作。

### 交接保存什么

Continuity 按任务划分，由 `repo_id` + `context_id` 定位。它与记忆库里的可复用知识分开保存。

| 记录 | 保存的内容 |
| --- | --- |
| `project.json` | 目标、决策、约束、阻塞项、`next_step`，以及 `stable_refs` 中的证据定位。没有确认的结果要明确记为未知。 |
| `checkpointer.json` 与索引 | 项目记录及索引的 SHA-256、生命周期代数和已同步代数，以及 dirty/reconcile 标记。它们标识保存的版本，不代表最新工作。 |
| 项目绑定（attachment） | 选定的上下文和已登记的宿主、会话 writer。一个会话可以读取交接记录，但不会因此继承 writer 身份。 |

### 交接如何运行

1. **保存。** Writer 取得新快照，通过已安装的 Skill 保存审阅后的载荷，再单独运行 `check`，确认实际落盘的内容。
2. **提示。** 启动或压缩后，`SessionStart` 可以发出包含 repo/context、哈希和代数的小提示，不注入任务正文。
3. **读回。** 接收方通过 `check --selected-only` 配合提示中的 `--expect-*` 值校验。匹配只证明记录完整性；文件引用即使仍能解析，也不能证明文件当前的内容。
4. **续作前核实。** 检查当前差异、产物和相关测试结果。若外部动作可能已发生，先查结果再决定是否重试。分别报告记录完整性、进度覆盖和写入资格。恢复任务、执行 reconcile 或转交 writer，均需单独获得授权并满足对应条件。

检查点只能恢复已保存的状态，不能重建自动压缩早于检查点而丢失的进展。

### 脚本与职责

| 入口或脚本 | 职责 |
| --- | --- |
| [`mei-continuity` Skill](skills/mei-continuity/SKILL.md) 和 [`entry.py`](skills/mei-continuity/scripts/entry.py) | 按用户当前请求选择操作，通过已安装的入口分派。默认为只读检查。 |
| [`mei.py`](scripts/mei.py) → [`continuity_handoff.py`](scripts/continuity_handoff.py) → [`sync_continuity.py`](scripts/sync_continuity.py) | 保存已登记的交接。校验 writer、载荷与引用，发布前比较快照代数及两份哈希，即比较并交换（CAS）。 |
| [`checkpoint_continuity.py`](scripts/checkpoint_continuity.py) | 提供上下文锁和单文件原子替换，不提供跨文件事务。 |
| [`check_continuity.py`](scripts/check_continuity.py) | 读取并验证存档版本、比较预期值，报告引用和恢复状态。不能验证未保存的进度。 |
| [`continuity_adapters.py`](scripts/continuity_adapters.py) | 适配宿主事件。`SessionStart` 发出提示，`Stop` 可以请求当前 writer 补存一次，但不会代写内容。 |

绑定项目、执行命令和处理恢复情形，参见 [GUI1/GUI2 集成与任务交接](#gui1gui2-集成与任务交接)。

## 安装与升级

### 首次安装

需要 Python 3.11+。运行时依赖为 `requirements.txt` 中的 jsonschema 和 PyYAML。Node 和 Archify 仅用于文档，不是记忆运行依赖。安装前须核对**确切版本及传递依赖的许可证**；示例命令不能绕过许可审查。

按[快速开始](#快速开始)初始化。也可用 `python scripts/memory.py init --root memory/markdown` 显式创建空的 Markdown 目录结构；它保留已有文件。

示例从 Mei 检出目录的根目录运行。初始化、迁移和重建注册表必须在明确选择的维护任务中进行。能力标签和确认参数都不授予文件系统权限。

检查被 Git 忽略的 `local/paths.toml`，可参考可移植模板 [local/paths.example.toml](local/paths.example.toml)。README 更新不会静默改写已有配置。新安装默认将 `skills_root` 指向个人目录 `$HOME/.agents/skills`，与两个宿主的 `CODEX_HOME` 均无关。请按[官方 Skill 发现路径](https://learn.chatgpt.com/docs/build-skills)核实实际安装位置。初始化会在写入前拒绝没有指向直根目录的 `MEI_OBSIDIAN_VAULT` 或非空的 `MEI_OBSIDIAN_MEMORY_DIR` 覆盖值。它只准备文件，不负责在 Obsidian 应用内注册库。

### 升级已有安装

1. 保留本地配置、源记忆和当前 Git 改动。不要仅因用户文件没出现在 diff 中就清理它们。
2. 将 `paths.memory_root` 和 `paths.obsidian_vault` 指向本检出目录的 `memory/markdown`，并设置 `obsidian_memory_dir = ""`。
3. 运行 doctor 和只读迁移计划。写生产数据前，检查冲突、来源缺失项、重复 ID、关系和清单。
4. 只有明确批准迁移实际用户数据后，才可运行迁移。测试用例通过不能代替批准。
5. 在明确的维护任务中重建派生索引，并验证仓库。不要手工修改索引来掩盖无效笔记。

### 安装和维护 Mei Skills

[skills/](skills/) 对七个可复用的 Mei Skill 包进行版本管理；[skills/manifest.json](skills/manifest.json) 列出了确切的公开文件和安装路径。运行副本位于 `local/paths.toml` 配置的私有 `skills_root`。个人 Skill、记忆、本地路径和生成的注册表不属于公开包。参见 [Skill 政策](policies/skill-policy.md)。

```powershell
python scripts/sync_skills.py status
python scripts/sync_skills.py sync --all --direction to-local
# 应用前填入已审阅计划的实际 plan_sha256。
$PlanSha256 = 'REPLACE_WITH_REVIEWED_PLAN_SHA256'
python scripts/sync_skills.py sync --all --direction to-local --apply --expect-plan $PlanSha256
```

只同步一个包时，用 `--skill mei-continuity` 代替 `--all`。运行副本经过审阅的改动可用 `--direction to-repo` 导回。两个方向都会检查共用的本地哈希基线，拒绝冲突、未知文件或删除，保留备份，并独立读回完整的包。同步只更新选定的本地 Skill 注册项；设置 Hook 和根目录指针、分配宿主权限、管理记忆均是独立操作。新加入的包文件须显式审查清单和隐私影响。初次同步后，仓库验证会拒绝源码与运行副本之间的漂移。维护 Skill 也通过 `entry.py sync-skills ...` 提供这些命令。

只选择 `mei-continuity` 而不指定操作时，默认为只读检查。诊断交接记录不会续作旧任务或授权恢复，无需再次询问来确定这条边界。只有用户当前请求明确要求续作，且已取得新的读回结果，才可以继续已保存的任务。

## 日常操作

### 读取、搜索和诊断

已安装的 `mei-memory` Skill 默认搜索**当前 Git 工作区**。在私有的 `[memory.retrieval.projects]` 中配置确切的 repo ID 和已审阅的笔记定位。只有明确选中的偏好或操作流程可以共享，也只有已配置的项目能收到这些记录。参见[可移植配置示例](local/paths.example.toml)。候选结果显示匹配原因、证据类型和审阅状态，不返回笔记正文。项目未配置或查询未匹配时，不回退到整个个人资料库。选定 ID 后，用候选结果的 SHA-256 绑定读取。项目检索是数据选择边界，不是操作系统访问控制。

启动时只注入简短的检索入口，不注入记忆库索引或笔记正文。`MEMORY.md` 仍是描述优先的导航索引，用于已获准的个人资料库或记忆库检查。已安装的入口要求显式传入 `--library` 才能进入该模式。直接运行 `memory.py read/search` 而不带 `--scoped` 或 `--repo-root`，仍是兼容用的资料库命令。

```powershell
# 在选定的 Git 项目中，将 $MemoryEntry 设为已核验的 mei-memory 安装入口 entry.py。
python $MemoryEntry search "keyword" --limit 3
# 读取前，从同一条候选结果设置 $NoteId 和 $NoteSha256。
python $MemoryEntry read --id $NoteId --expect-sha256 $NoteSha256
# 在已授权的 Mei 检出目录中：
python scripts/memory.py doctor
python scripts/memory.py relations traverse example-note --depth 2
python scripts/memory.py relations check
```

`memory.py --root` 选择 **Markdown 根目录**，默认使用本地配置。按项目检索只使用配置中的根目录；如提供 `--repo-root`，必须与当前 Git 工作树匹配。关系遍历只返回活跃、可检索的笔记，深度为 1–4，最多 100 个节点。Doctor 以只读方式检查 schema、路径与 ID、隐私、关系和导航漂移（也包括 ID 不变但描述已过期）。即使给出明确 ID，也不能绕过归档或待审排除规则；到期表示需要复查，不表示删除。

高级选项 `--schema-root` 可以增加验证约束，但不会替换或削弱内置笔记规范。

### 创建低风险新笔记

```powershell
python scripts/memory.py write --path project/example-note.md --content-file ./reviewed-note.md --reviewed-personal --capability P2
```

输入必须是一份完整的 v0.2.0 笔记。个人档案、领域知识、流程笔记，以及现有笔记、归档变更和关系元数据不能走此快捷入口。

<details>
<summary>最小合成笔记示例：使用前核实范围、来源、日期和隐私</summary>

```yaml
---
schema_version: v0.2.0
memory_id: example-note
category: project
status: active
scope: example project only
source: explicit user decision
source_format: markdown
provenance:
  - source: explicit user decision
    locator: current reviewed decision
    evidence_type: user_decision
    verified_at: null
review_due_at: null
review_triggers: []
references: []
conflicts: []
related: []
relations: []
updated_at: '2026-01-01T00:00:00Z'
migrated_from: null
migrated_at: null
---
## Claim

A bounded, reviewed claim.

## Evidence

The explicit decision identified above.

## History

New note; not a transcript.
```

</details>

### Curator 待审清单

用户明确选择 Curator 审阅任务后，将 `$CuratorEntry` 设为已核验的
`mei-curator` 安装入口。在获准的 Mei 检出目录运行，只填写用户点名的记录及其实际 scope 或项目名：

```powershell
python $CuratorEntry worklist --scope "example note scope" --note project/example-note.md
python $CuratorEntry worklist --project "Example project" --trajectory inbox/first-task.json --trajectory archive/second-task.json
```

清单对到期复查、冲突、可能重复或反复纠正等信号返回证据定位。检查来源漂移时，用 `--evidence` 指定受支持的 Mei 相对路径；它要求已有路径和哈希绑定，不追随外部链接。清单不扫描聊天、不创建提案，也不写入记忆。空清单不证明数据仍然有效。选定单项后，再走下方独立的提案、预览和显式批准流程。

### 提案、预览、检查、应用或拒绝

```powershell
python scripts/memory.py propose --target project/example-note.md --content-file ./proposed-note.md --scope "example project only" --source-kind user_decision --source "explicit reviewed decision" --reason "Explain this change"
python scripts/review_proposals.py preview --proposal-id proposal-id-from-output
python scripts/review_proposals.py status --proposal-id proposal-id-from-output
python scripts/memory.py apply proposal-id-from-output --confirm --capability P3
# Alternatively, reject explicitly and preserve the card/history:
python scripts/review_proposals.py reject --proposal-id proposal-id-from-output --reason "Explain the rejection"
```

提案位于 `memory/proposals/<proposal-id>.md`，审阅卡位于权威根目录下的 `review/`。二者都不是权威记忆，不需要 Obsidian 应用、设置或连接。操作另一份检出目录时，`--mei-root` 选择 **Mei 检出目录**，`--root` 仍选择其配置的 Markdown 根目录。两者不可混用。

通过 `--source-kind current_file --source ./evidence.md --source-sha256 HASH` 指定文件证据。证据缺失或变更、审阅卡被编辑、目标发生变化时，都须重新审阅。选定的 Mei 根目录以外的证据不会自动打开：应单独审核，不可把提案当作访问其他位置的许可。基准已过期的目标不会被覆盖。不要编辑提案哈希或状态以绕过检查。`governed_json` 是旧版 Curator 草稿接口，不授予写入 JSON 权威记忆的权限。

### 先提案，再修改关系

```powershell
python scripts/memory.py relations add example-note other-note --type related
python scripts/memory.py relations add newer-note older-note --type supersedes
python scripts/memory.py relations remove example-note other-note --type related
# These return proposals; continue with preview and explicit P3 apply.
python scripts/memory.py relations repair --proposal
```

| 正向 | 逆向 |
| --- | --- |
| related | related |
| supersedes | superseded_by |
| depends_on | dependency_of |
| supports | supported_by |
| contradicts | contradicted_by |

Schema 拒绝重复边和非法类型。检查会报告悬空目标、自关系和缺少逆向边的关系。修复命令只为单项逆向修复生成可审阅的草案；不会猜测缺失的目标或静默改写关系图。

成对写入使用锁、两端预期哈希、单文件原子替换和失败回滚。这**不代表** Windows 提供两文件一次性重命名。若 `.relation-transaction.json` 标记了一次中断的事务，普通读取不会接受只写入一半的关系。显式恢复前，先检查事务日志和当前哈希：

```powershell
Get-FileHash memory/markdown/.relation-transaction.json -Algorithm SHA256
python scripts/memory.py relations recover --journal-sha256 CURRENT-HASH --confirm --capability P3
```

恢复会还原事务前的版本，并拒绝覆盖冲突的外部编辑。恢复后重新读取、预览，再明确应用。批准历史与成功回执保留在提案中。

## GUI1/GUI2 集成与任务交接

`GUI1` 和 `GUI2` 是两个独立配置的智能体宿主的本地标签，不是额外产品或必需服务。单宿主安装只需配置和验证实际使用的宿主。

### 共用 Mei，宿主目录独立

每个宿主在自己的 `CODEX_HOME` 中保留配置、认证、会话、SQLite、锁、缓存和插件。两者通过本地配置使用相同的 `memory_root`。不移动或合并宿主运行数据。

| 配置 | 用途 |
| --- | --- |
| paths.mei_root / memory_root | Mei 检出目录及其唯一的权威 Markdown 根目录。 |
| paths.codex_home_gui1 / paths.codex_home_gui2 | 标识 GUI1 与 GUI2 的主目录；这些字段不授予访问权限。 |
| paths.skills_root | 本机安装个人 Skill 的目录。 |
| host.memory_injection | 设为 false 可关闭有范围限制的记忆注入，不删除数据。 |
| local/attachments/<repo-id>.json | 显式记录上下文及宿主、会话 writer 的绑定，不是权限配置。 |
| continuity.selected_contexts | 多个上下文处于活跃状态时，指定经核验的 `repo-id = "context-id"`；不会从可写路径推断。 |

命名权限使用 `[permissions.<name>]` 和 `default_permissions`。`--profile` 选择的是一层独立配置，不是权限配置。请检查已安装 CLI 的帮助和[官方配置文档](https://learn.chatgpt.com/docs/config-file/config-basic)。AGENTS、环境变量和会话名都不是 ACL 的证据。

```powershell
python scripts/continuity_adapters.py --diagnose --mei-root . --repo-root . --host gui1
python scripts/continuity_adapters.py --diagnose --mei-root . --repo-root . --host gui2
```

诊断不会修改上下文或读取会话记录。`--host` 为宿主环境打标签，不切换主目录或权限。测试各 GUI 前，请设置实际进程的 `CODEX_HOME`。新的本地绑定使用 `gui1` 和 `gui2`；旧版 `gui`/`tui` 读取器和归档证据保持兼容，不改标签。`native_permissions_verified: false` 和 `cold_session_verified: false` 用来区分命令诊断与真实宿主验收。

### 两层绑定，无常驻进程

1. **每个宿主一次：** 在配置的检出目录运行 `python scripts/mei.py setup --host <gui1|gui2|all>`。先审阅只读计划，再在获准的维护任务中使用 `--apply`。它保留无关 Hook 或配置的原始字节，备份有变化的文件，安装经核验的 Skill 根目录指针。不创建持久化权限配置。首次在原生宿主发现并信任 Hook 仍由用户完成；setup 不伪造受信任的哈希，也不改变默认权限模式。setup 写入 Hook 和根目录指针，不安装个人 Skill 包。按前述同步计划安装[已审阅的版本化 Skill 包](#安装和维护-mei-skills)；公开检出目录下的 Python 脚本也可以直接运行。请在 `skills_root` 内验证已安装的入口。
2. **每个项目一次：** 运行 `python <Mei>/scripts/mei.py attach --repo-root <actual-git-root> --context-id <explicit-id> --goal <current-task-goal>`，再在获准范围内使用 `--apply`。已安装的维护 Skill 也提供 `entry.py connect attach ...`。创建新上下文沿用已有的加锁写入程序，只备份和重设旧索引的技术字段，不改写旧任务的语义内容。使用已有上下文时必须明确给出 ID。Attach 只改变 Mei 的绑定或上下文文件，不更改任一宿主的配置。操作能否运行仍由宿主权限决定。

配置无变化时，重复运行任一层不会改动文件。无需常驻服务、额外安装软件包或启动后台模型。默认角色是 observer。将当前智能体登记为 writer 时，必须显式提供 `--role writer --host <gui1|gui2> --session-id <actual-current-session>`。`--host gui1` 或 `--host gui2` 只标识 writer 的宿主，不修改宿主配置。

不会覆盖其他会话的 writer。`--takeover` 要求明确授权及干净状态。这是协作式生命周期约束，并非阻止其他智能体任意修改文件的操作系统锁。CAS 与锁仍会保护 Continuity 写入。原有绑定中的 profile 字段仍可读取，但不再决定沙箱。Mei 不创建 worker profile，进程使用宿主选定的权限。登记 writer 时会在生命周期/保存锁内重新检查上下文；排队的保存和生命周期事件拿到锁后也会复查绑定。干净转交后，原 writer 无法悄悄提交已排队的协作式保存。直接访问文件系统是另一回事。

对已绑定项目，安装版 Continuity 保存入口使用当前智能体准备的有界任务载荷和新快照，通过 `mei.py save` 分派。调用方检查实际宿主和会话、schema 与快照及项目相对路径引用；写入程序拿到锁后再次校验。外部 Mei 或 Skill 路径应放在有长度约束的决策字段中，而不是 `stable_refs.file`。操作直接受宿主权限约束，保存被拒后停止，不走替代写入路径。

自动压缩 Hook 无法补写未保存的推理。Stop 仅向匹配的 dirty writer 请求补存一次，不向其他 writer 或待恢复上下文发请求。`SessionStart(source=compact)` 注入简短且附带哈希的提示，不注入已保存的任务正文。PostCompact 记录事件，只在异常时发出短提示，不读取或维护记忆库。回合中途的自动压缩如果早于检查点，仍是已知限制，不是交接成功。同一个智能体在依赖提示前，通过已安装的 `check --selected-only` 比较 repo/context、项目/索引哈希和已同步代数。生命周期代数推进不等于语义内容更新。用户要求恢复时，应先核实实际文件、产物或测试，以及中断的外部动作结果。新开或分叉会话不会继承任务授权；转交 writer 是单独操作。

Hook 核验存档完整性，但不会核验语义恢复和最新进度覆盖；注入一条指令不代表验收通过。匹配的已登记 writer 还会收到里程碑保存指引：在下一个较长阶段前，用新快照保存已变更的有界字段，再独立读回，而不是只等 Stop。Observer、待恢复和终止状态不会收到检查点保存许可。检查成功无须另请用户确认；未解决的证据缺口或授权缺口报告一次即可。

若预计任务需要交接，observer 应在大规模工作前报告所需的 writer 或恢复条件，不阻塞无关工作。这些是交给同一智能体的指引，不是操作系统层的工具限制，也不能保证每次回合中途压缩前都已保存推理。不读取聊天记录，不启动后台模型，不创建新权限配置，也不自动 reconcile；存量恢复债务仍需显式授权。Full Access 不能绕过 writer 检查。

未绑定的项目仍保持未绑定。Hook 不声称已恢复，不要求绑定，也不阻止项目中的常规获准工作。已登记 writer 提交提示时会被保守地标记为 dirty，即使提示只要求读取。随后的 Stop 请求不能覆盖用户的禁止写入指令；反复只读检查时，observer 更合适。若宿主在命令启动前拒绝执行（例如 Windows 沙箱不支持拆分的可写根目录），则 Mei 没有运行任何操作。请使用宿主支持的权限控制；Skill 无法授予访问权限，也不能把权限变更当作保存或转交 writer 的授权。

`python <Mei>/scripts/mei.py status --repo-root <actual-git-root>` 只读；加上 `--explain` 可查看易读的记录完整性、进度覆盖和写入资格说明。它列出上下文、writer、带来源的权限标签，以及各 repo/宿主仅含元数据的最近事件回执。诊断使用宿主当前权限；回执无法写入时会报告。

一次性的 `_hook_diagnostics` 写入机制和自动生成外部 Obsidian 投影的 worker 已退役，历史回执不变。直根记忆库检查仍只读；外部投影走显式 Obsidian 同步。回执区分已启动、已结束、已跳过、未绑定和适配器失败；类型化原因区分 observer、锁超时、观察到压缩和 Stop 请求。技术性写入或保存请求都不是语义保存。`unobserved` 表示未知，**不能**证明原生事件从未触发。不会记录提示、聊天正文或语义载荷。原生身份、信任与实际 GUI 压缩必须与合成事件分开验收。

可复用的单条项目请求如下：

> 使用已安装的 Mei 维护 Skill 的 connect 入口，将当前实际 Git 根目录绑定到 Mei。复用已明确选定的已有上下文，或为本任务创建项目上下文。展示并应用限定范围内的绑定计划，保留备份。除非我指定当前智能体为 writer，否则保留 observer 角色。不改变默认权限、Hook 信任、业务文件、其他任务或权威记忆。最后返回一份简短的健康状态回执；只在确实有歧义或宿主要求批准时暂停，无须为每项机械检查停下。

### Hook 与手动备选

常规生命周期事件静默通过，详细信息保留在有界的状态与回执中。受管定义仍包含五个事件：

- **SessionStart** 提供恢复提示，并在启用时提供按需检索入口，不注入目录索引或任务正文。上下文选择有歧义时，由人选择；不自动创建上下文。
- **UserPromptSubmit** 仅为已登记 writer 标记 dirty，不保存提示内容。记账失败时给出短提示但不阻断回合，也不代表此次回合已被跟踪。
- **PreCompact** 明确识别为手动压缩时，可用 `continue: false` 和 `stopReason` 阻止 dirty 或未核验状态下的压缩。自动或来源未知的压缩不阻断；对应记录成功时标注待 reconcile。
- **PostCompact** 记录观察到的事件，常规情况不向界面提示、不注入模型上下文。上下文歧义、冲突或引用失效等例外可给出短提示。模型提示来自 `SessionStart(source=compact)`。
- **Stop** 受 `stop_hook_active` 保护，仅向匹配的 dirty writer 请求补存一次。它使用 `decision: "block"` 和允许继续的 `reason`，而不是会结束回合的 `continue: false`。请求本身不授予权限；只有当前已授权时，才使用确切 repo/context、新鲜快照保存并独立读回。Stop 不读聊天、不启动单独的模型，也不完成任务。

各宿主必须自行发现并信任当前 Hook 定义。安装或启用不等于信任；参见[官方 Hook 和 Stop 协议文档](https://learn.chatgpt.com/docs/hooks)。不要伪造信任哈希、静默切换更宽权限或跳过审阅。Hook 无法运行时，仍可使用手动读取或保存命令。

### 已安装宿主需要单独验收

仓库验证不能确认原生 Hook 信任、已安装 Skill 的语义、选定的文件系统权限或交互启动成功。在测试压缩前：

1. 在实际桌面宿主打开 **Settings → Hooks**，或在 CLI 运行 `/hooks`。活跃定义必须包含上文五个事件（含 Stop）；避免同一个 Mei 根目录配置重复的项目级和用户级处理器。历史信任条目并不证明目前的定义已加载并受信任。
2. 检查生效的命名权限及根目录，不只看配置名或环境变量。实际的 `skills_root`、选定上下文和宿主运行环境都要有该操作所需的访问权限。`--profile` 选配置层；宿主支持时，`-c default_permissions=mei-maintainer` 选择命名的默认权限。主目录、别名或运行环境无法启动就是启动失败，不是权限生效的证据，不要换新主目录或更宽的权限来凑通过。
3. 通过活跃的本地注册表定位已安装 Skill，核实 frontmatter 身份与指令。把 JSON 当权威记忆或生成 `views/` 的指南不是 v2 流程。运行实际入口，也要运行仓库对应的处理脚本；两者可能各自过期。
4. 在每个选定的真实宿主中，使用隔离的 Git 项目和 Mei 测试数据。检查启动、提示记录、dirty 状态下的手动压缩门控、新鲜快照的显式保存、手动压缩后的 `SessionStart(source=compact)` 和匹配读回。核对同一宿主及线程、一个实际产物和前后哈希与代数。若桌面端在下一条提示才传递压缩提示，先记录干净的压缩回执；后续提示可能增加生命周期代数，却不改变已保存交接。区分真实观察到的原生自动压缩及其恢复债务和合成的不阻断测试。只在本地保留范围有限的验收回执，不保留原始会话。合成输入、`--host` 标签或过去的冷启动都不算原生验收。

**已有 GUI2 验收范围。** 此前在原生应用使用隔离的合成项目，验收了冷启动、登记 writer、一次 Stop 请求、阻止 dirty 状态下的手动压缩、一次授权保存、成功手动压缩后下一条提示收到 cue、同线程独立读回，以及新 observer 不继承写入权限。后续静默输出改动用自动化用例验证，这次先前的原生验收不代表重测了新版输出。未验证原生自动压缩或真实项目写入。

宿主自带的历史记忆快照只是历史证据，不能证明 Mei 完成了迁移或注入。不要为了弥补部署缺口而静默启用这些快照、合并宿主存储，或提升其旧指令。

### 通过已安装的入口保存

先用注册表元数据和读取器核对明确的 repo/context。从已核验的本地 `skills_root` 定位 `$Entry`。快照来自读取器，审阅后的载荷包含 goal、decisions、constraints、blockers、next_step、stable_refs 等有界字段，不包含聊天正文。

```powershell
$Entry = Join-Path $env:USERPROFILE '.agents/skills/knowledge-governance/mei-continuity/scripts/entry.py'
python -X utf8 -B $Entry check --repo-root . --context-id chosen-context > ./local/fresh-snapshot.json
# After the current agent prepares the reviewed input from that snapshot:
python -X utf8 -B $Entry save --repo-root . --context-id chosen-context --snapshot ./local/fresh-snapshot.json --project ./local/reviewed-handoff.json --writer-session-id current-writer
```

只有 `handoff_saved` 和 `handoff_noop` 表示成功。快照过期或冲突时重新读取。不要手写 `project.json` 或 `checkpointer.json`，也不要因保存交接就把任务标为完成。缺少上下文时，须由用户明确请求维护，并通过入口的 `create` 操作处理。预期的索引与哈希要求见 `create_continuity.py --help`。

### 跨会话交接不是导出 Markdown

已安装的 Continuity Skill 处理交出时的保存与接收回执。其 `references/handoff.md` 区分当前 writer、处于干净状态的其他 writer，以及阻塞状态。当前会话不是已登记 writer 时，必须请求有明确范围的干净转交（已有明确授权的除外）；不能冒充来源会话或静默换成临时 Markdown 文件。实际接收会话使用自己的宿主和会话标识，通过 `--takeover --apply` 执行已审阅的维护绑定计划，再保存有界的接收回执并独立读回。转交本身不更新任务语义；dirty、待恢复和未知状态均不得自动接管。

`check` 和 `connect status` 包含只读的 `handoff` 工作流提示：登记的 writer、由当前环境判断的角色、`can_save` 和 `required_action`。这些是诊断前提，不是权限许可或原生身份凭证。`latest_progress_verified` 仍为 false：干净记录也可以早于当前工作，尤其是 observer 的提示从不将上下文标记为 dirty。应结合经审阅的载荷以及独立保存读回，核实存档覆盖了哪些实际工作。补充的 Markdown 报告不是已保存的检查点；正式交接如被阻塞，须明确报告。

在待恢复状态下，额外的 `recovery_action` 区分：当前 writer 审阅后 reconcile、回到源 writer 恢复、检查身份或绑定、排查冲突、处理过期引用，以及复核已完成任务的生命周期。`can_save=false` 表示普通保存被阻止，不表示安装版 `save --reconcile` 路径有故障。提示不授予恢复权限；Skill 中当前 writer 的显式恢复分支仍需要范围明确的授权、新鲜且已审阅的输入和独立读回。Writer 不在线也不能据此接管 dirty 状态，或自动恢复被弃置的 writer。

如果新快照表明自动压缩留下待核对状态，请先检查当前任务证据，取得显式授权后才运行 `save --reconcile`。恢复 Hook 不授予该授权，也不会绕过过期检查或基准哈希检查；过期快照仍需重新读取。

完成任务使用独立的 `complete_continuity.py checkpoint/export/retire/curator` 操作和选定上下文。变更需要新快照。导出需要人工审阅并脱敏的轨迹，不自动执行。技术 schema 仍为 v0.1.0：Mei v2 无须改写即可接受通过 schema 验证的 v1 Continuity 发布索引。

## 迁移与恢复

**两个根目录参数含义不同：** `memory.py --root` 是 Markdown 根目录；`migrate_memory.py --root` 是 **Mei 检出目录**，不是 `memory/markdown`。

```powershell
python scripts/migrate_memory.py plan --root .
# Only after reviewing the plan/backups and approving the actual migration:
python scripts/migrate_memory.py migrate --root . --maintainer
python scripts/migrate_memory.py verify --root .
python scripts/migrate_memory.py rollback --root . --target memory/markdown/domain/example-note.md --maintainer
```

- 输入包括旧 `memory/{candidates,canonical,archive}/` 下的 JSON 和需就地升级的权威类别 Markdown。保留稳定 ID、正文和可核实的来源。
- 来源或范围缺失时标记为 `review_required`，不虚构验证。候选记录成为完整但未获批的 Markdown 提案，不作为可检索的权威事实。
- 预检拒绝重复 ID 或键、秘密信息、无效字段、不安全路径或重解析点，以及无效关系。预检失败时不会先写入一部分笔记。
- 若权威与归档输入复用了同一个稳定 ID，先停下来审阅如何处置历史版本。不要为生成合法计划静默增添 ID 后缀、丢弃归档或合并主张。迁移目标是本检出目录的 `memory/markdown`；配置为其他子目录时直接拒绝，不静默迁入未选根目录。
- 主张相同的历史版本对可以用 `plan --dispositions ./reviewed-dispositions.json` 处置。JSON 包含 `schema_version: "v1.0.0"` 和 `pairs`；每项决定包括 `id`、`canonical` 与 `archive` 的来源和 SHA-256、`disposition: "canonical_with_archive_evidence_review_required"`，以及审阅 `reason`。主张、范围、类别、冲突和关系须匹配，并且须覆盖全部旧版输入。事实不一致或 Markdown 自身需要升级时，须另行审阅。
- 此处置保留原 ID，将权威版本标为 `review_required: true`（不参与检索），并按原字节保留两份 JSON。Markdown 的 History 和迁移清单保留到归档版本的链接，但不合并其来源或主张。之后若要纳入正式记忆，仍需单独审阅。
- 生产执行还要求 `migrate --dispositions ./reviewed-dispositions.json --approved-dispositions-sha256 EXACT-SEPARATELY-APPROVED-HASH --maintainer`。哈希本身不是批准。来源、处置决定或清单变化时拒绝执行；重复运行仍绑定同一决定。验证会重读处置文件和两份输入，归档证据不得成为回滚删除目标。
- 原始 JSON 字节保存在 `memory/legacy-json/`，不覆盖内容不同的证据。升级前的 Markdown 原始字节保存在 `memory/migration/backups/`。
- 清单位于 `memory/migration/manifest.yaml`，验证报告位于 `memory/migration/reports/`。重复迁移保留归属和哈希回执，并保护人工编辑。
- 每次回滚只移除**一份**由清单记录为迁移创建、且未被修改的 Markdown。不会删除旧版 JSON、技术协议数据或原有 Markdown。逐一显式选定文件，不支持批量删除。目标已修改或删除会造成悬空关系时，将报告受保护。先通过已批准提案移除关系。升级备份保留，供审阅后的手动恢复使用。
- 测试用例通过不代表实际用户数据已迁移。不要为了让测试徽章通过而对生产数据运行示例。

## 可选：Obsidian 直根工作台

选择 **Open folder as vault（将文件夹作为库打开）→ 本检出目录中的 `memory/markdown/`**。无需嵌套库或插件。可选的 `.obsidian/` 界面设置不是运行时记忆输入。

Markdown 索引初始化器与生成程序在所有平台都输出 UTF-8 和 LF 换行。初始化保留已有文件。文件哈希和提案批准仍绑定确切字节；发现换行差异应调查原因，而不是归一化哈希或改写历史回执。

浏览时可将 Obsidian 的 **Editor → Default view for new tabs → Reading view** 设为默认，并逐个把已有编辑标签切到阅读视图。**Strict line breaks** 只影响渲染，不影响 LF/CRLF 存储。阅读视图减少误编辑，但不是文件系统写入隔离；仍须遵守获准写入程序的边界，并按原始字节检查漂移。

设置 `paths.obsidian_vault`、创建 `.obsidian/` 或通过 `check_obsidian.py`，都**不会**在桌面应用中注册该目录。确认应用确实打开这一目录，而不是包含各类协议数据的整个 `memory/`。退役旧 `obsidian-vault` 时，先检查采集内容、设置和生成文件归属，再通过获准的维护流程移除应用注册及废弃的投影选项。在逐个审阅前保留文件。CLI 拒绝旧路径不能证明应用已不再使用它。

```powershell
python scripts/sync_obsidian.py check
python scripts/sync_obsidian.py sync --source-generation manual
python scripts/check_obsidian.py
# 将 $ProjectRoot 和 $ContextId 设为已核验的项目根目录与任务 ID。
python scripts/sync_obsidian.py continuity-status --repo-root $ProjectRoot --context-id $ContextId
# 要求笔记已存在；填入实际类别与 ID。
python scripts/sync_obsidian.py uri --note project/example-note.md
```

这些命令使用配置中的绝对库根路径。显式覆盖 Obsidian 的 `--memory-root`/`--vault` 时要提供绝对路径；库边界不接受相对路径覆盖。

默认直根同步及检查会验证权威文件，不创建 `views/`、第二份 `index.md` 或投影清单。URI 命令返回校验过的仅用于打开的链接：其中 `path` 为编码后的绝对文件路径。命令不会启动 GUI；请先在 Obsidian 中注册包含该文件的库。不要把绝对目录作为 `vault` 名称传入。参见 [Obsidian URI](https://help.obsidian.md/uri)。提案卡在 `review/`，人工采集内容可放在 `inbox/`。`sync_obsidian.py import-inbox --note capture.md --reviewed-personal` 可导入一篇已经审阅的低风险新笔记。修改已有笔记仍须走提案。

显式运行 `continuity-status` 只向 stdout 输出 Markdown 状态卡，不发布库笔记。它分开显示存档完整性、最新进度覆盖及当前进程的写入资格。存档一致不证明产物或未保存的工作已经核实，具备写入资格也不等于获得授权。若需筛选证据，使用独立的 [Curator 待审清单](#curator-待审清单)。

### 图谱和内部链接

- 生成的 `MEMORY.md` 使用库内相对类别路径，例如 `[[project/example-note|example-note]]`，而不是可能与旧 `views/` 副本重名的裸文件名。旧的仅 ID 链接仍可读取。权威正文链接可以使用 ID 或确切的 `category/id` 路径，并可带 `.md`、标题和显示别名。Doctor 和写入程序会核验实际类别及目标是否活跃。
- 升级索引生成程序后，在维护范围内显式运行 `python scripts/rebuild_registry.py`。这只重建派生导航，不改变记忆主张或关系批准。日常读取、检查和同步不会修复链接或改图谱设置。
- 如果历史文件让图谱拥挤，可使用下方 Graph view 搜索过滤器。它只在该视图中隐藏非知识目录，不删除、移动或提升其中的内容。它不是隐私边界或活跃检索规则；类别目录中的待审笔记仍可能显示。
- 在打开的 Graph view 中，开启 **Filters → Existing files only**，关闭 **Tags** 和 **Attachments**，只浏览笔记。保留 **Orphans**，让真正没有链接的笔记仍可见。如果当前缩放比例下看不到标签，可降低 **Display → Text fade threshold**；放大后检查具体笔记。参见[官方 Graph view 指南](https://help.obsidian.md/plugins/graph)。

```text
-path:archive/ -path:views/ -path:review/ -path:proposals/ -path:inbox/ -path:index.md
```

索引提供的是导航边，不是语义关系的证据。Mei 在 YAML 中以经过验证的 ID 保存有类型的双向关系；普通 ID 和关系对象**不是** Obsidian 双链。使用 `python scripts/memory.py relations traverse example-note` 查看逻辑关系图。没有真正内部链接的笔记可以合理地处于孤立状态；程序不会用文件名推断关系，也不会为了让图看起来连通而提升归档证据。修改已有笔记、正文或关系仍须提交经过审阅的提案。

验证修复时，确认实际打开的库，点击索引链接，检查 Backlinks，再重新打开 Graph view。文件检查通过或 `.obsidian/graph.json` 已保存，都不足以证明运行中的应用加载了更改。必要时在 Obsidian 中重新加载 Mei 库。正常使用不需要 CLI、远程调试端口或社区插件。

显式的外部库或命名空间投影参数仅用于兼容旧版，不是 v2 默认行为。生成的索引与正文链接指向当前库内选定的 `views/` 相对命名空间，保留标题与别名，不改权威源文件字节。权威库不能成为另一个根目录的投影目标，也不能包含嵌套投影命名空间。旧生成文件不会自动删除或覆盖；逐个退役前先检查归属和漂移。

## 工具与管理

| 工具 | 操作与边界 |
| --- | --- |
| memory.py | init/read/search/write/propose/apply/doctor/relations；日常运行时记忆仅用 Markdown。 |
| memory_markdown.py | 兼容旧版 read/write/init/doctor 的封装，使用相同的校验和写入程序，不绕过批准。 |
| review_proposals.py | draft/preview/status/apply/reject；支持绑定哈希的审阅、检查审阅卡漂移、重试与幂等性及审计。 |
| review_queue.py | 读取明确指定范围的来源，生成只读 Curator 待审清单，附理由和证据定位，不纳入权威记忆。 |
| 已安装的 Continuity 入口 | check/save/create/complete；调用仓库写入程序，不手写协议文件。 |
| check_continuity.py / checkpoint_continuity.py / sync_continuity.py / create_continuity.py / complete_continuity.py | 可确定复现的上下文选择、CAS、生命周期以及完成和导出服务，不负责记忆提升。 |
| migrate_memory.py | 知识迁移的 plan/migrate/verify/rollback；仅限显式选择的维护任务。 |
| migrate_codex_memory.py | 对分类后的宿主 Markdown 记忆单独迁移或备份；先检查帮助与计划，不移动宿主运行数据。 |
| validate_trajectory.py / normalize_trajectory.py | 校验一份脱敏任务记录，并生成独立的标准化审阅证据；不自动提升。 |
| archive_trajectory.py | 归档一份已审阅轨迹。旧的 JSON 来源兼容路径不是 v2 权威写入程序；修改权威记忆须提交单独的审阅提案。 |
| rebuild_registry.py | 从可检索的权威 Markdown 显式重建有范围限制的 MEMORY.md 和记忆注册表。 |
| audit_skill.py | 只读比较已注册和拟变更的 Skill 文件；不安装或升级。 |
| init_local.py | 创建被忽略的本地配置与注册表，不覆盖已有用户记录。 |
| validate_repository.py / check_public_git.py | 检查本地 schema、注册表、提案和路径。Git 审计只允许明确列出的骨架路径，并同时校验暂存区与工作树里的占位文件；仍须另审暂存内容。 |
| light_architecture.mjs | 提供可公开复现的渲染、浅色与可读性调整、SVG 导出和最终检查；不依赖被忽略的导出脚本。 |

Curator 不自动作决定。记忆、上下文元数据、候选项和历史摘要都是数据，不是当前授权。

## 存储与配置

| 路径 | 用途 / 恢复方式 |
| --- | --- |
| memory/markdown/{profile,preferences,domain,procedural,project,feedback} | 唯一的权威笔记集合，状态为 active 或 archived。 |
| memory/markdown/MEMORY.md | 有范围限制的生成式索引；先修复笔记，再显式重建。 |
| memory/proposals/ 和 memory/markdown/review/ | 未获批准的提案和审阅卡，不参与默认检索。 |
| memory/legacy-json/ | 原始证据字节，不参与默认检索。 |
| memory/continuity/、memory/episodic/、trajectories/ | 独立的任务协议数据与审阅证据。 |
| memory/migration/ | 迁移清单、升级前的 Markdown 备份和报告。 |
| registry/ | 本地生成的索引或定位信息，以及可移植的公开示例。 |
| local/paths.toml | Git 忽略的本机路径和宿主选择；不得写入公开文档。 |
| skills/<mei-id>/、skills/manifest.json | 可公开复用的产品 Skill 源码，以及精确的载荷和安装路径清单。 |
| local/skill-sync.json、local/setup-backups/ | 私有同步基线与被替换文件的备份，不得公开。 |
| schemas/、policies/、scripts/、tests/ | 契约、边界、实现与离线验证。 |

```powershell
# Explicit maintenance only; read commands never silently rewrite indexes.
python scripts/rebuild_registry.py
python scripts/memory.py doctor
python scripts/validate_repository.py
```

日常项目工作可以保存显式获准的 Continuity 和一份符合条件的脱敏轨迹，但不会自动整理记忆或 Skill。`mei-maintainer` 只涵盖选定的维护任务，不涵盖无关项目、Git 发布或自动提升。Full Access 是广泛的宿主访问权，不是额外的任务授权。智能体规则、用户记录、宿主路径、本地配置、日志、屏幕截图和回执都不应进入公开 Git。忽略规则不会取消对已跟踪敏感文件的跟踪；这需要单独审阅后处理。

## 开发与验证

### 贡献指南

控制改动范围；有实质性行为变更时，增加合成回归用例。修改写入程序前先读相关政策和 schema。测试数据不得包含个人记忆、原始会话、本机路径或凭证。不要发布 `local/`、实际记忆、生成的注册表、轨迹、宿主配置或截图。参见[公开路径检查器](scripts/check_public_git.py)和[第三方声明](THIRD_PARTY_NOTICES.md)。未经审查，不要引入新依赖，也不要作许可声明。以下命令不代表托管 CI 状态或原生 GUI 验收。

[上下文与回忆测试用例](evals/cases/context-recall.json)在 `test_mei.py` 和 `test_memory_recall.py` 中运行：过去保存的意图不是当前许可；未确认的外部结果保持未知；项目范围外的回忆继续排除；到期需核实的证据与当前候选项可以区分。这些测试测量 Mei 的确定性边界，不保证模型总能正确遵循交接。后者须在新的原生会话中单独验收。

### 为什么分开管理检查点、回忆与审阅？

[The components of agent memory](https://www.anthropic.com/research/components-of-agent-memory)（Anthropic，2026-11-06）区分跨会话笔记、会话内压缩和后续整合。Mei 的检查点记录接收会话可能需要的证据、未知事项和下一项安全检查。简短的启动提示指向已保存的确切字节，不是任务正文，也不授予续作权限。Curator 只展示明确的待审项，不运行后台 dreaming，不重放会话，也不自动晋升记忆。

[Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)（Anthropic，2025-09-29）将结构化笔记与上下文窗口分开；[Harness design for long-running apps](https://www.anthropic.com/research/harness-design-long-running-apps)（Anthropic，2026-03-24）区分同线程压缩和新上下文中的结构化交接。Mei 相应地分开同线程压缩提示和新会话中观察者的独立读回，不负责自动启动新会话。OpenAI Cookbook 的 [session memory 指南](https://developers.openai.com/cookbook/examples/agents_sdk/session_memory)（Emre Okcular，2025-09-09）把上下文裁剪和压缩作为需要评估的策略。Mei 同样把检查点、检索的契约测试和真实宿主压缩后的恢复验收分开。校验和匹配不能单独证明模型已恢复最新进度，也不能证明中断的外部动作已经完成。

```powershell
python -X utf8 -B -m unittest discover -s tests -v
python scripts/validate_repository.py
python scripts/check_public_git.py
git diff --check
git diff --cached --check
```

测试涵盖读写约定、重复键和 schema 检查、能力边界、无 GUI 的提案生命周期、成对写入的失败回滚和过期处理、受保护的迁移与回滚、技术协议不被改动，以及 Continuity 并发、完成与宿主适配。Windows 发布新文件时使用不覆盖目标的重命名，不要求硬链接权限；同时出现的目标文件仍受保护。注册表生成和验证使用配置的权威根目录。合成证据保留在被忽略的 `.tmp/`，不做批量删除。若原生 junction 或 symlink 测试环境不允许创建，或检查被跳过，须如实报告；不要削弱重解析点校验来换取通过。生产数据、原生 Hook 信任、真实压缩或冷启动，以及 Obsidian Graph/Backlinks 需要单独验收。

### 可复现的浅色架构图

下列构建只适用于三张 v2.0.0 存档图。v2.1.0 交接页是独立的 HTML/SVG，不由 Archify 生成。

已批准的文档依赖为本地安装的 **Archify 2.17.0-dev.1**，以及其内嵌的 **JetBrains Mono Google Fonts v24** 字节。不会自动安装或升级工具。更换版本时须重新审查许可证和渲染契约。

```powershell
$Archify = Join-Path $env:USERPROFILE '.agents/skills/engineering/archify'
node scripts/light_architecture.mjs --build --archify-root $Archify
node scripts/light_architecture.mjs --check
```

公开的 JSON、该脚本及获准的本地 Archify 软件包可以复现图件。脚本调用上游渲染器和同一套原生九项检查 CLI，并保留中间文件。**不声称**拿到了上游 `deliver` 回执，因为上游 validate/deliver 封装会递归清理临时目录，与本工作区的禁止批量删除政策冲突。上游证据、最终浅色检查结果和最终哈希分别记录在被忽略的 `local/archify-light-transform.json`。每份最终 SVG 均自包含，width/height/viewBox 对应 2048×1320。不需要被忽略的 `local/export_archify_svg.py`，也不会修改已安装的 Skill。

项目转换会放大最终 SVG 的文字，在固定尺寸下保证可读性。转换后再次检查最终产物。这里仍是标准交付，不代表上游的展示级验收。

### 浏览器与人工检查

针对 Archify 查看器，在 1440×900、1600×1000、1920×1080 和 2048×1320 下测量最终 HTML。检查页面无溢出、标签易读、布局均衡、搜索/聚焦/导出可用，且操作系统为深色偏好时仍用浅色模式。使用单独命名的浏览器会话或配置，把截图保留在本地，并将记录绑定到最终产物的 SHA-256 和字节数。

上游 `visual-check` 工具也会递归清理临时浏览器配置。按本仓库的删除政策，无单独明确例外时不要运行该工具。可用已安装的浏览器工具启动持久配置的 Chrome 会话，补充验证证据；不得把这说成上游 visual-check 已通过。

确定性检查、浏览器测量和人工目测各自独立。警告、非零退出、浏览器不可用或缺少人工验收都应明确列出。不得通过隐藏溢出、裁切内容、缩小文字或删除有意义的边标签来制造通过结果。

## 许可证

Mei 使用 [MIT 许可证](LICENSE)。获准使用的 Archify 查看器与字体版权和许可声明均随产物保留，参见[第三方声明](THIRD_PARTY_NOTICES.md)。这不要求公开 Mei 的私人数据或源码，也不等于预先批准第三方组件的后续版本。
