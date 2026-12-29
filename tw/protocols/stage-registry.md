# Stage Registry（阶段槽位注册表 v1.0)

> 8 阶段是 UI 自动化测试开发的通用活动模型，槽位跨技术栈恒定。
> 命令名跨项目恒定；每个槽位的具体做法由激活域包的 stages/ 指令提供。

## 1. 槽位定义

| # | 槽位 id | 阶段名 | 命令 | 通用目的 | 默认产出 |
|---|---|---|---|---|---|
| 1 | `1_business` | 业务知识 | `/tw:business-context` | **先与用户确认召回来源与范围（强制前置确认门，第 0 步）**，召回被测模块的业务实体、规则、前置条件、页面流程；**从已确认依据派生用例清单（full/single）并经强制人工审核（第 6 步）** | stage1_business.md + stage1_cases.md + .json |
| 2 | `2_data` | 数据准备 | `/tw:ui-test-data` | 确定/构造测试数据，验证 App/Web 端可见 | stage2_data.md |
| 3 | `3_assertion` | 断言设计 | `/tw:ui-test-assertion` | 每个验证点的断言方式与路由（UI/DB/API），**强制审查门** | stage3_assertions.md + .json |
| 4 | `4_case` | 用例开发 | `/tw:ui-test-case` | Page Object + 测试代码（先 plan 后码），**强制审查门** | stage4_plan.md + stage4_files.md |
| 5 | `5_verify` | 本地验证 | `/tw:verify` | 跑通 + 探查-修复循环（≤7 轮）；失败回拨阶段 4 | stage5_verify.log |
| 6 | `6_e2e` | 端到端 | `/tw:ui-test-e2e` | 完整环境 + 全量回归 + 报告 | stage6_e2e.md |
| 7 | `7_report` | 开发汇报 | `/tw:report` | 汇总：做了什么、测了什么、坑、人工介入点 | stage7_report.md |
| 8 | `8_kb_feedback` | 知识反哺 | `/tw:wiki-feedback` | 踩坑/新知识写回 KB，闭环 | stage8_kb_feedback.md |

辅助命令（非阶段槽位）：

| 命令 | 角色 |
|---|---|
| `/tw:new-feature` | 入口：初始化工作流 |
| `/tw:workflow-status` / `/tw:workflow-next` / `/tw:workflow-bypass` | 元命令：状态/下一步/跳阶段 |
| `/tw:ui-test-diagnosis` | 兜底：失败深度诊断（业务/数据/环境类） |
| `/tw:dump-page` | 辅助：抓取页面 DOM/截图（实现由激活域包提供） |
| `/tw:project-scan` | 元 skill：探索项目 → 匹配域包 → 组装工作流 |
| `/tw:project-init` | 元 skill：从空目录初始化 Playwright + Python 测试工程（已有文件时停止，不覆盖） |

> 阶段 4 的源码证据通道（采信边界、来源标记、版本漂移）见
> `tw/protocols/source-evidence-protocol.md`；未配置 `profile.frontend` 时不启用。

## 2. 产出物消费链（跨栈不变，属 L0）

```
stage1_business.md ──→ 阶段 2（数据范围）/ 阶段 4（业务依据）
stage1_cases.md/.json ──→ 阶段 2（按用例造数）/ 阶段 3（逐用例断言）/ 阶段 4（逐条实现）
stage2_data.md     ──→ 阶段 4 / 阶段 5
stage3_assertions.md/.json ──→ 阶段 4（逐条实现）/ 阶段 5（★强制从磁盘重读，禁用对话记忆）
stage4_plan.md/files.md    ──→ 阶段 5（★强制从磁盘重读）
stage5_verify.log  ──→ 阶段 6
stage7_report.md   ──→ 阶段 8（反哺源）
stage8_kb_feedback.md ──→ KB（闭环回到阶段 1 的知识源）
```

**强制重读规则**：阶段 5 开始前必须从磁盘重读 stage3/stage4 产出——用户可能在阶段 4 之后修改过它们，对话记忆不可信。

## 3. 阶段 → 命令映射（HANDOFF 生成依据）

gen_handoff 工具读本文件 + 激活域包 pack.yaml，生成项目 HANDOFF.md 的映射段。
映射是常量（命令名跨栈恒定）；域包差异只在阶段指令内容与辅助子步骤（如 ios-appium 的 stage5b register-runner）。

## 4. 域包槽位契约（约束 C1）

每个域包 pack.yaml 必须声明全部 8 个槽位：

- `status: implemented` —— 正常分发
- `status: stub` —— 占位；`/tw:workflow-next` 遇到 stub 阶段必须显式告警并停止推进（骨架包场景）

## 5. 工作流外边界（何时不走 8 阶段）

| 场景 | 走什么 |
|---|---|
| 给已有用例加测试点 | 直接 `/tw:ui-test-case`（无需 new-feature） |
| **基于已开发完成的用例派生新场景** | 直接 `/tw:ui-test-extend --case <TCxx> "<新场景>"`（无需 new-feature；只差数据 → 并入 parametrize） |
| 修 bug / 调试失败 | `/tw:ui-test-diagnosis` |
| 纯探索（看页面结构） | `/tw:dump-page` |
| **现场验证某一步操作/定位符**（已手动打开目标页面） | `/tw:live-check`（附着当前会话；不写产出、不生成代码；域包需声明 `auxiliary.live-check`） |
| **存量/新增测试代码规范补扫与分级修复**（随时；不接入强制闸口） | `/tw:ui-test-lint`（先跑域包 `code-boundary`，再跑 L0 style 脚本；A/B/C 分级修复） |
