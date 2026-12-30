---
name: business-context
description: >
  [TW 阶段1] 业务知识召回通用入口（跨技术栈命令恒定，做法随域包而变）。按项目 profile 自动加载激活域包
  （playwright/ios-appium/android 等）的阶段 1 指令。触发：开发新模块前 / load business knowledge / 这个模块的业务规则是什么。
---

# /tw:business-context — 阶段 1：业务知识召回

> 本 skill 是 TW 框架的薄分发器，不含任何技术栈内容。
> 框架文件定位：本 plugin 根目录下的 `tw/` 子目录（相对本 SKILL.md 为 `../../tw/`）。
> 若路径无法确定，用 Glob 搜索 `**/tw/protocols/gate-protocol.md` 定位 plugin 根。

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry business-context --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。仅当 plan 确认阶段 1 且 command 匹配时处理返回动作。出错即停，禁止进入旧流程。旧入口发现 `_tw` 即停止写入。

## 固定程序（逐步执行，不得跳步）

### Step 1 Gate Check
Read 本 plugin 的 `tw/protocols/gate-protocol.md` 与 `tw/protocols/state-protocol.md`，
执行 Gate Check 节（N=1）：读 `.claude/workflows/.current` → `<feature>/state.json`，
四分支校验 `current_stage`。不满足 → 报告状态并停止。

> 按 `tw/protocols/gate-protocol.md §3.1` 核对域包阶段实现与当前手册。状态写入延后至 Step 3 完成能力检查。

### Step 2 解析 profile（三级，多子系统+混合端支持）
在更新状态前执行 `python -I "<plugin>/tw/runtime_cli.py" resolve --project-root "<项目>" --workflow 8-stage --feature "<feature_name>" --legacy`。使用工具虚拟环境和绝对路径，以 `binding.pack` 选择清单，按 `sources.pack` 相对项目 `.claude/` 读取实际配置。歧义或配置错误时停止，不用根包兜底。
- 约定读取：混合子系统优先读「项目约定（<platform> 端）」小节，无则读平铺约定；
  同时读「项目现状偏差」小节（存量写法违反硬规则，新代码**不沿用**）
- 记录：`pack`、`paths`、`run`、`data_layer`、对应端「项目约定」「项目现状偏差」与
  「项目坑点表」；`kb`/`external_sync` 从仓库级 project_profile.md 读

### Step 3 加载域包
Read 本 plugin 的 `tw/packs/<pack>/pack.yaml`：确认 `stages."1".status == implemented`
（stub → 告警停止）；Read 其 `file` 指向的阶段指令（+ references/substeps 声明的附件）；
先用 `tw/runtime_cli.py knowledge --project-root <宿主绝对路径> --pack <pack> --term <阶段关键词>` 检索域包经验，按返回行号核对原文。无匹配可扩读 `pitfalls.md`。保留项目坑点表和本轮必要证据。

### Step 4 执行阶段指令
按域包 stage1 指令执行，分三段：

1. **召回**：先执行第 0 步「召回来源与范围确认」（强制前置确认门，见 gate-protocol.md Step 2 阶段 1 特例）——列出 profile 实际值（`kb.path` 含 none/失效情形、`paths` 存量代码检索范围、`data_layer` 概要），问用户有无额外材料（PRD/需求文档/接口文档），回显被测模块/页面/功能点范围——manual 暂停等确认，确认前不开始召回；非 manual 记 `review_needed=true` 按默认来源召回（full-auto 产出须标注「召回范围未经用户确认」）。然后从 `profile.kb.path` 召回实体、规则、前置条件、页面流程；KB 路径只从 profile 读，禁止硬编码。
2. **完整性检查**：把依据分为 已确认 / DOM推断 / UNKNOWN / CONFLICT / 资料缺失；影响用例派生的实质缺口必须暂停问用户（第 4 步）。
3. **用例派生 + 审核**：按 `tw/protocols/case-expansion-protocol.md` §0.6 派生正向/边界/负面用例（full/single），只从 confirmed/inferred 派生，无依据不生成；派生后**暂停等用户逐条 keep/merge/delete/edit**（第 6 步强制审核门）。

产出：`stage1_business.md` + `stage1_cases.md` + `stage1_cases.json`。
覆盖：召回来源与范围（已确认）、页面/操作/跳转条件/异常分支、召回完整性清单、用例清单与审核记录。

### Step 5 Exit Gate
按 gate-protocol.md 的 Exit Gate 节执行五步：
写产出物（pack.artifacts."1" 声明）→ 审查门 → 更新 state.json
→ 坑点三层路由回写 → 刷新 dashboard.md + 运行 validate（非 strict）。

完成后提示下一步 `/tw:ui-test-data`（状态推进由 Exit Gate Step 3 按协议执行）。
