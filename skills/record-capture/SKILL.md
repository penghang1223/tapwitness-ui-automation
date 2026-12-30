---
name: record-capture
description: >
  [TW 录制阶段1] 录制（录制驱动工作流）。按项目 profile 加载适用域包
  （workflow.yaml applies_to_packs 声明）的阶段 1 指令，与 8 阶段工作流独立并行。触发：开始录制流程 / 录制一条流程 / 录制工作流第一步。
---

# /tw:record-capture — 录制工作流阶段 1：录制

> 本 skill 是**录制驱动工作流**的薄分发器。工作流定义在本 plugin 的
> `tw/workflows/record-driven/`，与 8 阶段工作流（`tw/protocols/`）完全独立——
> 不共享状态机、不共享状态文件、不触碰其协议。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/workflows/record-driven/workflow.yaml` 定位 plugin 根。

## 与相邻命令的区别（选错会走错工作流）

| 想做的事 | 用哪个 |
|---|---|
| 录制工作流阶段 1：录一条正向主流程并登记进 record_state.json | **本命令** `/tw:record-capture` |
| 只想单独录一段生成代码骨架，不进工作流、不派生用例 | `/tw:record` |

> 本工作流的命令都需要带「录制」语境才会触发；说"写用例""跑用例"这类通用说法
> 默认走 8 阶段工作流。`/tw:record`（无后缀）是**独立的单次录制工具**，
> 不属于本工作流的任何阶段。

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry record-capture --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。仅当 plan 确认阶段 1 且 command 匹配时处理返回动作。出错即停，禁止进入旧流程。旧入口发现 `_tw` 即停止写入。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/workflows/record-driven/protocols/gate-protocol.md` 与
`tw/workflows/record-driven/protocols/state-protocol.md`，执行 Gate Check 节（N=1）：读
`.claude/record-workflows/.current` → `<feature>/record_state.json`，
四分支校验 `current_stage`（含阶段 3 的回拨重跑特殊分支）。不满足 → 报告状态并停止。

> 按 `tw/workflows/record-driven/protocols/gate-protocol.md §3` 核对录制能力与当前实现手册。状态写入延后至 Step 3 完成能力检查。

### Step 2 解析 profile + 加载工作流定义
1. 在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow record-driven --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
2. Read `tw/workflows/record-driven/workflow.yaml`：
   - 取 `stages."1"` 的 `key` / `name` / `pack_path` / `review_gate`
   - 校验 `binding.pack` ∈ `applies_to_packs`；不在则停止，提示该域包不支持录制工作流
   - 取 `artifacts."1"`（Exit Gate 产出物清单）、`state.max_stage`、`rollback`、`failed_allowed`
3. 记录：`pack`、`paths`、`run`、`data_layer`、`kb`、项目坑点表

### Step 3 加载域包阶段指令
Read `tw/packs/<pack>/<pack_path>`（+ `references` 声明的附件）；
先用 `tw/runtime_cli.py knowledge --project-root <宿主绝对路径> --pack <pack> --term <阶段关键词>` 检索域包经验，按返回行号核对原文。无匹配可扩读 `pitfalls.md`。保留项目坑点表和本轮必要证据。

### Step 4 执行阶段指令
按域包 stage1 指令执行。依赖检查（playwright 可用）→ 确定录制目标（只录一条正向主流程）→ `playwright codegen --target python-pytest --viewport-size <profile.run.viewport>` 录制 → 后处理（调域包 tools/record.md：语法检查/引号转义/POM 生成/**自动复用已有登录方法**/补充缺失操作/**storage_state.json gitignore 核查**——登录态含 token 不进 git）→ 登记 stage1_record.md（流程描述 + 操作序列，供阶段 2 拆解）→ **1e 操作序列人工核对**（逐条列序号/目标/值请用户确认无遗漏；single 模式没有阶段 2 拆解兜底，此核对不可跳）。**不执行 record.md 的 --with-assertion 段**——断言设计归阶段 2。

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（`workflow.yaml artifacts."1"` 声明，写入 `.claude/record-workflows/<feature>/`）
→ 阶段内人工核对门（1e 操作序列核对，确认无遗漏后推进；非 review_gate，full-auto 记 review_needed=true 留痕） → 更新 `record_state.json`
→ 坑点三层路由回写 → 刷新 `.claude/record-workflows/dashboard.md` + 运行
`python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`（非 strict）。

完成后提示下一步 `/tw:record-casegen`（状态推进由 Exit Gate Step 3 按协议执行）。
