---
name: record-dev
description: >
  [TW 录制阶段3] 开发用例（录制驱动工作流）。按项目 profile 加载适用域包
  （workflow.yaml applies_to_packs 声明）的阶段 3 指令，与 8 阶段工作流独立并行。触发：开发录制用例 / 录制工作流写用例 / 实现用例清单。
---

# /tw:record-dev — 录制工作流阶段 3：开发用例

> 本 skill 是**录制驱动工作流**的薄分发器。工作流定义在本 plugin 的
> `tw/workflows/record-driven/`，与 8 阶段工作流（`tw/protocols/`）完全独立——
> 不共享状态机、不共享状态文件、不触碰其协议。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/workflows/record-driven/workflow.yaml` 定位 plugin 根。

## 与相邻命令的区别（选错会走错工作流）

| 想做的事 | 用哪个 |
|---|---|
| 录制工作流阶段 3：按阶段 2 的用例清单写 Page Object + 测试代码 | **本命令** `/tw:record-dev` |
| 8 阶段工作流里从业务知识出发展开用例开发 | `/tw:ui-test-case` |

> 本工作流的命令都需要带「录制」语境才会触发；说"写用例""跑用例"这类通用说法
> 默认走 8 阶段工作流。`/tw:record`（无后缀）是**独立的单次录制工具**，
> 不属于本工作流的任何阶段。

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry record-dev --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。仅当 plan 确认阶段 3 且 command 匹配时处理返回动作。出错即停，禁止进入旧流程。旧入口发现 `_tw` 即停止写入。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/workflows/record-driven/protocols/gate-protocol.md` 与
`tw/workflows/record-driven/protocols/state-protocol.md`，执行 Gate Check 节（N=3）：读
`.claude/record-workflows/.current` → `<feature>/record_state.json`，
四分支校验 `current_stage`（含阶段 3 的回拨重跑特殊分支）。不满足 → 报告状态并停止。

> 按 `tw/workflows/record-driven/protocols/gate-protocol.md §3` 核对录制能力与当前实现手册。状态写入延后至 Step 3 完成能力检查。

### Step 2 解析 profile + 加载工作流定义
1. 在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow record-driven --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
2. Read `tw/workflows/record-driven/workflow.yaml`：
   - 取 `stages."3"` 的 `key` / `name` / `pack_path` / `review_gate`
   - 校验 `binding.pack` ∈ `applies_to_packs`；不在则停止，提示该域包不支持录制工作流
   - 取 `artifacts."3"`（Exit Gate 产出物清单）、`state.max_stage`、`rollback`、`failed_allowed`
3. 记录：`pack`、`paths`、`run`、`data_layer`、`kb`、项目坑点表

### Step 3 加载域包阶段指令
Read `tw/packs/<pack>/<pack_path>`（+ `references` 声明的附件）；
先用 `tw/runtime_cli.py knowledge --project-root <宿主绝对路径> --pack <pack> --term <阶段关键词>` 检索域包经验，按返回行号核对原文。无匹配可扩读 `pitfalls.md`。保留项目坑点表和本轮必要证据。

### Step 4 执行阶段指令
按域包 stage3 指令执行。3a 出 stage3_plan.md（文件清单/PO 方法设计**定位符证据为可核验三元组**（①位置文件:行 ②验证了什么 ③易失效项验证动作）/用例→测试方法映射/**steps→方法覆盖表（每条 step 有归属，无归属即缺口）**/**数据准备与清理表（按 stage2_cases.json 的 data_plan，含前置清理）**/项目约定对照）并暂停审查——**禁止不看真实 DOM 猜定位符**，自证式「来源: DOM 片段」不算证据，答不出②③视为假依据打回；3b 审查通过后写 Page Object + 测试代码（录制产物可作 PO 骨架，locator 按 role>text>placeholder>label（须先验证 for→id）>CSS 优先级重写；逐条实现 stage2_cases.json 并把该条 `implemented` 置 true；**按 data_plan 实现数据准备/清理（前置清理+后置清理，保证幂等）**；**写实现面代码前先爬 references/lean_code_ladder.md 的精简阶梯**，豁免清单不可减）；3c 收尾 stage3_files.md 并核对全部 implemented。**编码风格按三档优先级**：域包硬规则与 L0 协议（PO 边界/断言不得假绿）不可被 profile「项目约定」覆盖（存量冲突记「项目现状偏差」，新代码不沿用）；约定缺项或 greenfield → 按域包默认风格基线（该包 references 的 §0）写并标「默认（§0）」；greenfield 的约定回填在阶段 5 Exit Gate。

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（`workflow.yaml artifacts."3"` 声明，写入 `.claude/record-workflows/<feature>/`）
→ 审查门在阶段内部 3a（plan 确认），出口不暂停 → 更新 `record_state.json`
→ 坑点三层路由回写 → 刷新 `.claude/record-workflows/dashboard.md` + 运行
`python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`（非 strict）。

完成后提示下一步 `/tw:record-run`（状态推进由 Exit Gate Step 3 按协议执行）。
