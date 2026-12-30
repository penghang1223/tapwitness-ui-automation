---
name: record-run
description: >
  [TW 录制阶段4] 执行并修复（录制驱动工作流）。按项目 profile 加载适用域包
  （workflow.yaml applies_to_packs 声明）的阶段 4 指令，与 8 阶段工作流独立并行。触发：执行录制用例 / 跑录制工作流用例 / record run。
---

# /tw:record-run — 录制工作流阶段 4：执行并修复

> 本 skill 是**录制驱动工作流**的薄分发器。工作流定义在本 plugin 的
> `tw/workflows/record-driven/`，与 8 阶段工作流（`tw/protocols/`）完全独立——
> 不共享状态机、不共享状态文件、不触碰其协议。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/workflows/record-driven/workflow.yaml` 定位 plugin 根。

## 与相邻命令的区别（选错会走错工作流）

| 想做的事 | 用哪个 |
|---|---|
| 录制工作流阶段 4：执行并用探查-修复循环自动修（≤7 轮，超限回拨阶段 3） | **本命令** `/tw:record-run` |
| 8 阶段工作流跑到本地验证阶段 | `/tw:verify` |

> 本工作流的命令都需要带「录制」语境才会触发；说"写用例""跑用例"这类通用说法
> 默认走 8 阶段工作流。`/tw:record`（无后缀）是**独立的单次录制工具**，
> 不属于本工作流的任何阶段。

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry record-run --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。仅当 plan 确认阶段 4 且 command 匹配时处理返回动作。出错即停，禁止进入旧流程。旧入口发现 `_tw` 即停止写入。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/workflows/record-driven/protocols/gate-protocol.md` 与
`tw/workflows/record-driven/protocols/state-protocol.md`，执行 Gate Check 节（N=4）：读
`.claude/record-workflows/.current` → `<feature>/record_state.json`，
四分支校验 `current_stage`（含阶段 3 的回拨重跑特殊分支）。不满足 → 报告状态并停止。

> 按 `tw/workflows/record-driven/protocols/gate-protocol.md §3` 核对录制能力与当前实现手册。状态写入延后至 Step 3 完成能力检查。

### Step 2 解析 profile + 加载工作流定义
1. 在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow record-driven --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
2. Read `tw/workflows/record-driven/workflow.yaml`：
   - 取 `stages."4"` 的 `key` / `name` / `pack_path` / `review_gate`
   - 校验 `binding.pack` ∈ `applies_to_packs`；不在则停止，提示该域包不支持录制工作流
   - 取 `artifacts."4"`（Exit Gate 产出物清单）、`state.max_stage`、`rollback`、`failed_allowed`
3. 记录：`pack`、`paths`、`run`、`data_layer`、`kb`、项目坑点表

### Step 3 加载域包阶段指令
Read `tw/packs/<pack>/<pack_path>`（+ `references` 声明的附件）；
先用 `tw/runtime_cli.py knowledge --project-root <宿主绝对路径> --pack <pack> --term <阶段关键词>` 检索域包经验，按返回行号核对原文。无匹配可扩读 `pitfalls.md`。保留项目坑点表和本轮必要证据。

### Step 4 执行阶段指令
按域包 stage4 指令执行。首跑（命令从 profile.run.test_command 取，加 -v）→ 失败走**探查-修复循环（最多 7 轮）**：每轮固定「抓现场（conftest 自动截图/DOM 优先，MCP 次之，trace 兜底）→ 对照 debug_playbook 五分类归因 → 修 → 重跑」；**禁止不看 trace/截图猜原因、禁止放宽断言迁就实现、禁止盲改跑全量**。环境/真实 bug 类停止修脚本并报告。产出 stage4_run.log（循环内每轮改了哪些文件要写清——阶段 5 审核据此定位存活代码）。**7 轮用尽仍失败** → `4_run.status = failed`、`3_case.rework_round += 1`（与阶段 5「需修」共用上限 >2 停止报警）；manual/semi-auto 回拨阶段 3，full-auto 按 gate-protocol §5.4 停止推进不回拨。

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（`workflow.yaml artifacts."4"` 声明，写入 `.claude/record-workflows/<feature>/`）
→ 无审查门（失败走回拨，见 gate-protocol.md §2 Step 3） → 更新 `record_state.json`
→ 坑点三层路由回写 → 刷新 `.claude/record-workflows/dashboard.md` + 运行
`python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`（非 strict）。

完成后提示下一步 `/tw:record-review`（状态推进由 Exit Gate Step 3 按协议执行）。
