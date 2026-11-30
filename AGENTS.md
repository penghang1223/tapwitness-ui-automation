# AGENTS.md

本文件面向所有编码 agent。TW 跨宿主入口在标记区间内；标记外内容可手写。

<!-- tw:start -->
## TapWitness（见信）· 跨宿主入口

本仓库是 TapWitness（TW）UI 自动化测试工作流框架。

支持宿主：Claude Code、Codex CLI / Codex App、Cursor、Gemini CLI、GitHub Copilot、Windsurf、Amp、Jules、goose、OpenCode 等 34 个；完整矩阵见 `docs/hosts.md`。

### 命令调用约定

- 有 `/tw:*` 斜杠命令的宿主（Claude Code）：直接执行命令。
- 无斜杠命令的宿主：把 `/tw:<name>` 解析为「读取 `<插件根>/skills/<name>/SKILL.md` 并严格按步骤执行」。
- 插件根解析：`TW_PLUGIN_ROOT` 环境变量 → `skills/<name>/SKILL.md` 的上两级 → 从宿主项目根搜索 `tw/protocols/host-protocol.md`。
- 状态目录固定为 `.claude/workflows/` 与 `.claude/record-workflows/`，不随宿主改变。
- 工具名差异按 `tw/protocols/host-protocol.md §4` 映射；能力缺失时按同节降级。

### 8 阶段工作流

| 命令 | 说明 |
|---|---|
| `/tw:business-context` | 阶段 1 · 业务知识召回 |
| `/tw:ui-test-data` | 阶段 2 · 测试数据构造 |
| `/tw:ui-test-assertion` | 阶段 3 · 断言设计 |
| `/tw:ui-test-case` | 阶段 4 · 用例开发 |
| `/tw:verify` | 阶段 5 · 本地验证 |
| `/tw:ui-test-e2e` | 阶段 6 · 端到端 |
| `/tw:report` | 阶段 7 · 开发汇报 |
| `/tw:wiki-feedback` | 阶段 8 · 知识反哺 |

### 录制驱动工作流

| 命令 | 说明 |
|---|---|
| `/tw:record-capture` | 阶段 1 · 录制 |
| `/tw:record-casegen` | 阶段 2 · 生成用例 |
| `/tw:record-dev` | 阶段 3 · 开发用例 |
| `/tw:record-run` | 阶段 4 · 执行并修复 |
| `/tw:record-review` | 阶段 5 · 代码审核 |

### 其他命令

| 命令 | 说明 |
|---|---|
| `/tw:auto` | 半自动模式推进 8 阶段工作流，阶段 1/3/4/5 出口暂停。 |
| `/tw:auto-full` | 全自动模式推进，无暂停；失败即停不假装成功。 |
| `/tw:continue` | 按 state.mode 从暂停点恢复推进。 |
| `/tw:dump-page` | 抓 DOM/截图/a11y 树落盘到 page_cache。 |
| `/tw:env-setup` | 检查并补齐测试运行环境（依赖/conftest/驱动）。 |
| `/tw:feedback` | 把域层坑点写入项目待提交队列，并预览和提交 Issue。 |
| `/tw:new-feature` | 新建 8 阶段工作流 feature，建目录/state/.current/dashboard。 |
| `/tw:project-init` | 从空目录初始化 UI 自动化测试工程。 |
| `/tw:project-scan` | 现有项目接入入口：扫描技术栈、生成 profile 与脚手架。 |
| `/tw:record` | 单次录制代码骨架，不进状态机。 |
| `/tw:record-auto` | 录制工作流半自动/全自动推进。 |
| `/tw:record-feature` | 新建录制驱动工作流 feature。 |
| `/tw:record-status` | 只读查看录制工作流进度。 |
| `/tw:setup-mcp` | 配置移动端设备 MCP。 |
| `/tw:ui-test-diagnosis` | 失败五分类诊断与归因。 |
| `/tw:ui-test-extend` | 基于已开发完成的用例派生新场景。 |
| `/tw:workflow-bypass` | 按 target_stage-1 语义跳过一个阶段并写 bypasses。 |
| `/tw:workflow-next` | 按状态推进 8 阶段工作流到下一阶段。 |
| `/tw:workflow-status` | 只读查看 8 阶段工作流进度。 |

### 协议入口

跨宿主规则 `tw/protocols/host-protocol.md`；门禁 `tw/protocols/gate-protocol.md`；状态 `tw/protocols/state-protocol.md`；断言与用例方法见 `tw/protocols/`。
<!-- tw:end -->
