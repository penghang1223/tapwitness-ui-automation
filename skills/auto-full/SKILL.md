---
name: auto-full
description: >
  [TW 自动运行] 全自动模式执行完整 8 阶段工作流：初始化 feature 后自动推进所有阶段，
  无常规审查暂停，遇到阻塞条件必须停止。适合极简单 feature 或用户对 AI 判断有信心时。
  触发：全自动开发 / auto-full feature / 无暂停跑完。
---

# /tw:auto-full <feature_name> — 全自动模式执行工作流

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry auto-full --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。

## 何时用

- ✅ 极简单 feature（改动小、逻辑清晰、无复杂断言）
- ✅ 用户对 AI 判断有信心，想最快完成
- ✅ 重复性工作（如批量生成相似测试用例）
- ❌ 复杂 feature（多页面交互、复杂业务逻辑）→ 用 `/tw:auto`（保留审查门）
- ❌ 学习期（想理解每个阶段在做什么）→ 用 `/tw:new-feature` 手动模式
- ❌ 恢复已暂停的 workflow → `/tw:continue`

## 参数

- `feature_name`（必填）：snake_case 英文小写
- `module_name`（可选）：业务模块名，传给阶段 1

## 执行模式

**mode = full-auto**：自动推进所有阶段，无常规审查暂停，遇到阻塞条件必须停止。

## 执行步骤

### Step 0-3 初始化
与 `/tw:auto` 完全相同（profile 检查、创建目录、state.json 设 `mode: "full-auto"`、.current、dashboard）。

### Step 4 全自动推进循环

每轮从磁盘读当前阶段，调用对应阶段分发器及 Exit Gate。指针达到 9 才完成。遇到失败、未验证、状态未推进或校验异常时停止，禁止按固定序号继续。

### Step 5 错误处理（阶段 5 失败）

按 `tw/protocols/gate-protocol.md` 的阶段 5 失败路径处理，保留日志并展示诊断入口。产品和环境问题先停止。脚本修复轮次用尽则重开阶段 4。任何失败都不能进入正常 E2E。

### Step 6 完成

所有阶段推进完毕后输出完整报告：

```
✅ 工作流 <feature_name> 已完成（全自动模式）。
━━━━━━━━━━━━━━━━━━━━━━━━━━
执行摘要：
  - 8 阶段全部自动执行
  - 暂停点：0（full-auto 模式）
  - 阶段 5 验证：<pass/fail>
  - 人工介入点：<N> 处（列出 human_intervention=true 的阶段）
━━━━━━━━━━━━━━━━━━━━━━━━━━
产出物目录：.claude/workflows/<feature_name>/
查看进度：/tw:workflow-status
查看详细报告：/tw:report（阶段 7 产出）
```

## 与半自动模式的对比

| 维度 | `/tw:auto`（semi-auto） | `/tw:auto-full`（full-auto） |
|---|---|---|
| 暂停点 | 阶段 1/3/4/5 | 无 |
| 质量门 | 用户审查 | AI 自行判断 |
| 阶段 5 失败 | 停止并诊断 | 停止并诊断 |
| 适用场景 | 日常 feature（推荐） | 极简单 feature |
| 风险 | 低（用户把关） | 中（AI 可能判断错） |

## 反模式

- ❌ 复杂 feature 用 full-auto → ✅ 用 `/tw:auto`（保留审查门）
- ❌ 阶段 5 失败后不检查 log → ✅ 事后必读 stage5_verify.log
- ❌ full-auto 完成后不 review 产出 → ✅ 至少检查 stage7_report.md
- ❌ 已有 workflow 还用 `/tw:auto-full` → ✅ 用 `/tw:continue`

## 风险提示

**full-auto 模式下 AI 可能犯错**：
- 阶段 1 召回来源与范围未经用户确认（按 profile 默认来源直接召回，
  stage1_business.md 顶部会标注「⚠️ 召回范围未经用户确认」，且阶段条目记
  `review_needed=true`）——范围错了后面 7 个阶段全部白做，事后优先核对这一节
- 阶段 1 用例清单未经用户审核（按依据自动派生 full/single，stage1_cases.md 标注
  「⚠️ 用例清单未经用户审核」）——可能过度生成或漏场景，事后优先核对 keep/merge/delete
- 阶段 3 断言设计可能遗漏关键验证点
- 阶段 4 用例可能重复或覆盖不全
- 阶段 5 验证失败会停止，需要核对日志后再恢复

**建议**：full-auto 完成后，至少花 5 分钟 review `stage7_report.md`，确认产出质量。
