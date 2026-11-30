---
name: business-context
description: "[TW 阶段1] 业务知识召回。<触发词：业务知识召回 / 需求背景 / PRD / KB / 用例清单 / business context>"
---

# /tw:business-context — 业务知识召回

> 本技能是 TW 框架 L0 的薄分发器，只做五步编排；门禁与做法的真相源是协议与域包指令，本文件不复述条款。
> 本 plugin 根目录下的 tw/ 子目录（相对本 SKILL.md 为 ../../tw/）；路径不确定就搜索 **/tw/protocols/gate-protocol.md。无斜杠命令的宿主按 tw/protocols/host-protocol.md §2 把本命令解析为读取本 SKILL.md 并执行。

## Step 1 · Gate Check
读取宿主项目 .current 指向的 feature，打开 .claude/workflows/<feature>/state.json，按 tw/protocols/gate-protocol.md §2 的四分支校验 current_stage（本命令对应阶段 1，状态键 1_business）；分支 c 的状态写入延后至 Step 3 能力门控通过。入口阶段，无前置阶段；三道门见本阶段域包指令。

## Step 2 · 解析 profile
按 tw/protocols/gate-protocol.md §3 解析两级 profile 与端解析（pack_by_platform）；记录 paths / run / data_layer / kb / external_sync 与项目坑点表。

## Step 3 · 加载域包
按 tw/protocols/gate-protocol.md §3.1 检查并加载 `stages."1"`；门控通过后再执行 Step 1 待写入的分支 c。能力键门控按 auxiliary 判断，不硬编码域包名。同时加载 pack.yaml.kb.recall_protocol 指向的召回协议。

## Step 4 · 执行阶段指令
严格按域包阶段指令执行。按域包指令执行前置确认门 → 召回 → 完整性检查 → 用例派生 → 实质缺口门 → 用例审核门。
证据纪律：用例派生见 tw/protocols/case-expansion-protocol.md，断言设计见 tw/protocols/assertion-protocol.md，页面证据落盘见 tw/protocols/dump-artifact-protocol.md。

## Step 5 · Exit Gate
按 tw/protocols/gate-protocol.md §4 的五步收尾：①写产出物 ②审查门（**强制**：用例清单审核门） ③更新状态（只有 Exit Gate 写状态）④坑点三层路由（无新增也要显式写明）⑤刷新看板并运行 `python3 "<插件根>/tw/tools/validate_workflow.py" --workflows-dir .claude/workflows`。插件根为本 SKILL.md 的上两级；工作流目录相对宿主项目根。
三道门未全部通过不得进入 Exit Gate。

## 命令边界
| 想做的事 | 走哪个 |
|---|---|
| 从零理解业务再开发 | 8 阶段 `/tw:new-feature` |
| 已能手工跑通一条流程，想派生整套用例 | `/tw:record-feature` |
| 给已有用例加测试点 | `/tw:ui-test-case` |
| 基于已开发完成的用例派生新场景 | `/tw:ui-test-extend` |
| 修 bug / 调试失败 | `/tw:ui-test-diagnosis` |
| 只想录一段代码骨架 | `/tw:record`（不进状态机） |
