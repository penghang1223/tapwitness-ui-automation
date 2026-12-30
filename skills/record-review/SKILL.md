---
name: record-review
description: >
  [TW 录制阶段5] 代码审核（录制驱动工作流）。按项目 profile 加载适用域包
  （workflow.yaml applies_to_packs 声明）的阶段 5 指令，与 8 阶段工作流独立并行。触发：录制用例代码审核 / 审核录制代码 / record review。
---

# /tw:record-review — 录制工作流阶段 5：代码审核

> 本 skill 是**录制驱动工作流**的薄分发器。工作流定义在本 plugin 的
> `tw/workflows/record-driven/`，与 8 阶段工作流（`tw/protocols/`）完全独立——
> 不共享状态机、不共享状态文件、不触碰其协议。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/workflows/record-driven/workflow.yaml` 定位 plugin 根。

## 与相邻命令的区别（选错会走错工作流）

| 想做的事 | 用哪个 |
|---|---|
| 录制工作流阶段 5：独立子代理审**跑通后的最终代码**（五类检查，含断言逐条对账）；通过即工作流完成 | **本命令** `/tw:record-review` |
| 8 阶段工作流审的是「写码前的 plan」，不是代码本身 | `/tw:ui-test-case（其内部 4a 审查门）` |

> 本工作流的命令都需要带「录制」语境才会触发；说"写用例""跑用例"这类通用说法
> 默认走 8 阶段工作流。`/tw:record`（无后缀）是**独立的单次录制工具**，
> 不属于本工作流的任何阶段。

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry record-review --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。仅当 plan 确认阶段 5 且 command 匹配时处理返回动作。出错即停，禁止进入旧流程。旧入口发现 `_tw` 即停止写入。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/workflows/record-driven/protocols/gate-protocol.md` 与
`tw/workflows/record-driven/protocols/state-protocol.md`，执行 Gate Check 节（N=5）：读
`.claude/record-workflows/.current` → `<feature>/record_state.json`，
四分支校验 `current_stage`（含阶段 3 的回拨重跑特殊分支）。不满足 → 报告状态并停止。

> 按 `tw/workflows/record-driven/protocols/gate-protocol.md §3` 核对录制能力与当前实现手册。状态写入延后至 Step 3 完成能力检查。

### Step 2 解析 profile + 加载工作流定义
1. 在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow record-driven --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
2. Read `tw/workflows/record-driven/workflow.yaml`：
   - 取 `stages."5"` 的 `key` / `name` / `pack_path` / `review_gate`
   - 校验 `binding.pack` ∈ `applies_to_packs`；不在则停止，提示该域包不支持录制工作流
   - 取 `artifacts."5"`（Exit Gate 产出物清单）、`state.max_stage`、`rollback`、`failed_allowed`
3. 记录：`pack`、`paths`、`run`、`data_layer`、`kb`、项目坑点表

### Step 3 加载域包阶段指令
Read `tw/packs/<pack>/<pack_path>`（+ `references` 声明的附件）；
先用 `tw/runtime_cli.py knowledge --project-root <宿主绝对路径> --pack <pack> --term <阶段关键词>` 检索域包经验，按返回行号核对原文。无匹配可扩读 `pitfalls.md`。保留项目坑点表和本轮必要证据。

### Step 4 执行阶段指令
按域包 stage5 指令执行。**用 Agent 工具拉起独立审核子代理**（不传当前对话历史，写代码的 agent 不审自己的代码），审核对象是**阶段 4 跑通后存活下来的最终代码**（含循环内修复的改动，从 stage4_run.log 定位），按 references/code_review_checklist.md 执行五类检查：① PO 规范 ② **断言覆盖逐条对账**（拿 stage2_cases.json 每条用例的每条断言去代码里找，**steps[] 同样逐条对账**——每条 step 找到对应 PO 方法调用，无归属即步骤缺口；不许笼统评估）**②.5 数据准备/清理逐条对账**（拿 `data_plan` 去代码/fixture 找 setup/cleanup 实现；仅后置清理或无 data_source 判阻塞）③ 域包坑点扫描（pitfalls + element_ui_patterns P1~P14）④ 脆弱定位符识别（动态 ID/动态文本/多处匹配/裸 sleep）⑤ 过度设计扫描（比对 references/lean_code_ladder.md 的阶梯）。问题分级：**阻塞**（导致假绿/假失败）/**建议**；**⑤ 类一律「建议」、永不计入阻塞**，且与 ② 冲突时 ② 优先——触及断言数/用例数/PO 边界的建议不得写进报告（豁免清单，见 checklist ⑤ 硬约束）。汇总 stage5_review.md 后**主 agent 复核**子代理的阻塞项判定，误报标注并剔除。回拨重审时先逐条核对上一轮阻塞项是否已修。**需修** → 回拨阶段 3 走整轮（重开发→重执行→重审，rework_round 与阶段 4 失败共用上限）。

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（`workflow.yaml artifacts."5"` 声明，写入 `.claude/record-workflows/<feature>/`）
→ **强制审查门**：写完审核报告暂停等用户裁决阻塞项 → 更新 `record_state.json`
→ 坑点三层路由回写 → 刷新 `.claude/record-workflows/dashboard.md` + 运行
`python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`（非 strict）。

完成后提示下一步 `（工作流完成）`（状态推进由 Exit Gate Step 3 按协议执行）。
