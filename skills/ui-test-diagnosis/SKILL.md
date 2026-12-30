---
name: ui-test-diagnosis
description: >
  [TW 兜底] UI 测试失败深度诊断：区分真实 bug / flaky 脚本 / 环境问题 / 数据问题 / 断言设计问题，
  给出处置建议。与 /tw:verify 的边界：verify 的探查循环处理定位符/页面结构类问题（DOM 一看便知），
  本 skill 处理业务逻辑/数据/环境类问题（需跨模块分析）。
  触发：用例挂了原因不明 / 诊断失败 / triage / verify 七轮没过。
---

# /tw:ui-test-diagnosis — 失败深度诊断

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry ui-test-diagnosis --project-root <宿主绝对路径>` 查询使用范围。 关联 --pilot 时同时传 --workflow 和 --feature，记录具名任务和尝试号。 禁止推进阶段、改写任务状态或当前指针。 运行 knowledge --pack <域包> --term <故障关键词>，核对原文行号。修复建议须重新验证。

## 前置

读 `.claude/project_profile.md`（缺失 → 引导 `/tw:project-scan`）。
读激活域包 `pack.yaml` 的 `auxiliary.failure-taxonomy`（若声明）→ Read 对应文件，
获得该栈特化的失败分类细节。

## 诊断五分类（逐类排查，给出判定依据）

| 类别 | 典型信号 | 处置 |
|---|---|---|
| **真实 bug** | 断言失败且页面/DB 实际值确实违反业务规则；手动复现一致 | 报 bug，脚本不改；在 stage 产出记录 |
| **Flaky 脚本** | 时过时不过；等待时序/动画/异步加载竞争；重试后通过 | 修等待策略（禁 time.sleep，用显式等待）；进域包 pitfalls |
| **环境问题** | 服务不可达/证书/依赖版本/设备模拟器状态/登录态失效 | 修环境；与脚本无关的证据（curl/日志）留档 |
| **数据问题** | 前置数据缺失/被污染/过期；换账号或造数后通过 | 走 `/tw:ui-test-data` 修数据层 |
| **断言设计问题** | 断言本身过严/过松/依赖不稳定值；业务理解偏差 | 回阶段 3 修订断言清单（同步改 .md + .json） |

## 执行步骤

1. 收集证据：失败日志、截图、Allure 报告、重跑结果（2-3 次判断 flaky）
2. 按五分类逐一排查，**每个结论必须有证据**（日志行/截图/DB 查询结果）
3. 输出诊断报告：类别 + 证据链 + 处置建议
4. 若判定为定位符/页面结构问题 → 转回 `/tw:verify` 探查循环
5. 坑点按三层路由回写（gate-protocol.md Exit Gate Step 4）

## 反模式

- ❌ 无证据下结论"是 flaky" → ✅ 重跑 2-3 次看复现率
- ❌ 把真实 bug 修成"脚本适配" → ✅ 先确认业务预期（阶段 1/3 产出是对照基准）
- ❌ 同一问题试 5+ 种改法 → ✅ 证据导向，3 次无效升级人工
