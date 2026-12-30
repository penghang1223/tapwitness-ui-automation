---
name: record-casegen
description: >
  [TW 录制阶段2] 生成用例（录制驱动工作流）。按项目 profile 加载适用域包
  （workflow.yaml applies_to_packs 声明）的阶段 2 指令，与 8 阶段工作流独立并行。触发：从录制派生用例 / 录制工作流生成用例 / 扩展录制用例 / 只开发录制的这条。
---

# /tw:record-casegen — 录制工作流阶段 2：生成用例

> 本 skill 是**录制驱动工作流**的薄分发器。工作流定义在本 plugin 的
> `tw/workflows/record-driven/`，与 8 阶段工作流（`tw/protocols/`）完全独立——
> 不共享状态机、不共享状态文件、不触碰其协议。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/workflows/record-driven/workflow.yaml` 定位 plugin 根。

## 与相邻命令的区别（选错会走错工作流）

| 想做的事 | 用哪个 |
|---|---|
| 录制工作流阶段 2：生成用例清单——默认 full 派生正向+边界+负面（每条带依据）；`--single` 只输出录制的这一条（仍走阶段 3-5 开发/执行/审核） | **本命令** `/tw:record-casegen` |
| 只想给录制代码生成推断级断言建议，不进工作流（无开发纪律/执行修复/独立审核） | `/tw:record --with-assertion` |

> 本工作流的命令都需要带「录制」语境才会触发；说"写用例""跑用例"这类通用说法
> 默认走 8 阶段工作流。`/tw:record`（无后缀）是**独立的单次录制工具**，
> 不属于本工作流的任何阶段。

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry record-casegen --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。仅当 plan 确认阶段 2 且 command 匹配时处理返回动作。出错即停，禁止进入旧流程。旧入口发现 `_tw` 即停止写入。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/workflows/record-driven/protocols/gate-protocol.md` 与
`tw/workflows/record-driven/protocols/state-protocol.md`，执行 Gate Check 节（N=2）：读
`.claude/record-workflows/.current` → `<feature>/record_state.json`，
四分支校验 `current_stage`（含阶段 3 的回拨重跑特殊分支）。不满足 → 报告状态并停止。

> 按 `tw/workflows/record-driven/protocols/gate-protocol.md §3` 核对录制能力与当前实现手册。状态写入延后至 Step 3 完成能力检查。

### Step 2 解析 profile + 加载工作流定义
1. 在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow record-driven --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
2. Read `tw/workflows/record-driven/workflow.yaml`：
   - 取 `stages."2"` 的 `key` / `name` / `pack_path` / `review_gate`
   - 校验 `binding.pack` ∈ `applies_to_packs`；不在则停止，提示该域包不支持录制工作流
   - 取 `artifacts."2"`（Exit Gate 产出物清单）、`state.max_stage`、`rollback`、`failed_allowed`
3. 记录：`pack`、`paths`、`run`、`data_layer`、`kb`、项目坑点表

### Step 3 加载域包阶段指令
Read `tw/packs/<pack>/<pack_path>`（+ `references` 声明的附件）；
先用 `tw/runtime_cli.py knowledge --project-root <宿主绝对路径> --pack <pack> --term <阶段关键词>` 检索域包经验，按返回行号核对原文。无匹配可扩读 `pitfalls.md`。保留项目坑点表和本轮必要证据。

### Step 4 执行阶段指令
按域包 stage2 指令执行。**先确定派生模式**：`--single` = 只输出录制的这一条用例（跳过拆解与派生，依据收集降为尽力而为，json 写 `expansion_mode: "single"`）；手动进入且未带参数时**必须先问用户**（full 完整用例集 / single 只开发这条），自动模式未传参默认 full。full 模式：2a 拆解（录制操作序列 → 独立场景，五个操作类型：创建/读取/更新/删除/状态流转）；2b **依据收集三路**（KB 业务规则 > 页面 DOM 反推 > 存量用例中英双语查重），三路皆空必须**显式降级**并标注缺口，**禁止凭空编造边界值**；2c 派生正向变体+边界+负面（每条必须填 evidence，不做笛卡尔积）；2d 每条用例挂断言清单（UI/DB/API 三路由，DB 断言前先 DESCRIBE）；2e 数据计划（每条用例 data_source/setup/cleanup/isolation_key；前置清理保证幂等，禁止依赖录制残留数据）；2f 产出 stage2_cases.md + stage2_cases.json（格式以 tw/protocols/case-expansion-protocol.md §4 为准）。两种模式审查门都强制（single 展示轻量：1 条用例+断言清单；single 另需**机械核对**——steps 与 stage1_record.md 操作序列逐条计数比对，数量不符即告警，禁止静默进审查门）。

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（`workflow.yaml artifacts."2"` 声明，写入 `.claude/record-workflows/<feature>/`）
→ **强制审查门**：写完用例清单暂停等用户确认增删 → 更新 `record_state.json`
→ 坑点三层路由回写 → 刷新 `.claude/record-workflows/dashboard.md` + 运行
`python "<plugin>/tw/workflows/record-driven/tools/validate_record_workflow.py" --workflows-dir "<项目>/.claude/record-workflows" --profile "<项目>/.claude/project_profile.md" --feature "<feature_name>"`（非 strict）。

完成后提示下一步 `/tw:record-dev`（状态推进由 Exit Gate Step 3 按协议执行）。
