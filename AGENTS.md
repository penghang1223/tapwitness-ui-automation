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
- 常规目录为 `.claude/workflows/` 与 `.claude/record-workflows/`。显式 `--pilot` 先按 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route`，具名访问 `.claude/tw-pilot/`。遇到 `_tw` 停止旧写入。
- 工具名差异按 `tw/protocols/host-protocol.md §4` 映射；能力缺失时按同节降级。

### 8 阶段工作流

| 命令 | 说明 |
|---|---|
| `/tw:business-context` | 阶段 1 · 业务知识召回通用入口（跨技术栈命令恒定，做法随域包而变） |
| `/tw:ui-test-data` | 阶段 2 · 数据准备通用入口（跨技术栈命令恒定，做法随域包而变） |
| `/tw:ui-test-assertion` | 阶段 3 · 断言设计通用入口（跨技术栈命令恒定，做法随域包而变） |
| `/tw:ui-test-case` | 阶段 4 · 用例开发通用入口（跨技术栈命令恒定，做法随域包而变） |
| `/tw:verify` | 阶段 5 · 本地验证通用入口（跨技术栈命令恒定，做法随域包而变） |
| `/tw:ui-test-e2e` | 阶段 6 · 端到端集成通用入口（跨技术栈命令恒定，做法随域包而变） |
| `/tw:report` | 阶段 7 · 开发汇报通用入口（跨技术栈命令恒定，做法随域包而变） |
| `/tw:wiki-feedback` | 阶段 8 · 知识反哺通用入口（跨技术栈命令恒定，做法随域包而变） |

### 录制驱动工作流

| 命令 | 说明 |
|---|---|
| `/tw:record-capture` | 阶段 1 · 录制（录制驱动工作流） |
| `/tw:record-casegen` | 阶段 2 · 生成用例（录制驱动工作流） |
| `/tw:record-dev` | 阶段 3 · 开发用例（录制驱动工作流） |
| `/tw:record-run` | 阶段 4 · 执行并修复（录制驱动工作流） |
| `/tw:record-review` | 阶段 5 · 代码审核（录制驱动工作流） |

### 其他命令

| 命令 | 说明 |
|---|---|
| `/tw:auto` | [TW 自动运行] 半自动模式执行完整 8 阶段工作流：初始化 feature 后自动推进所有阶段， 在阶段 1（召回来源与范围补确认）、3（断言设计）、4（用例开发）、5（本地验证）出口暂停等待用户确认， 其他阶段全自动。 |
| `/tw:auto-full` | [TW 自动运行] 全自动模式执行完整 8 阶段工作流：初始化 feature 后自动推进所有阶段， 无常规审查暂停，遇到阻塞条件必须停止。 |
| `/tw:continue` | [TW 自动运行] 从暂停点继续执行工作流：读取当前 workflow 的 mode 和 current_stage， 按原模式（semi-auto 或 full-auto）继续推进到完成。 |
| `/tw:dump-page` | [TW 辅助] 抓取被测应用页面的 DOM 结构与截图，用于开发前分析页面结构、 调试定位符。 |
| `/tw:env-setup` | [TW 元 skill] 项目运行环境体检与一键补齐：依赖、浏览器内核、pytest 配置、conftest （失败现场钩子/登录 fixture）、目录骨架、base_url、Web MCP。 |
| `/tw:feedback` | [TW 元 skill] 把本项目积累的域层待提交反馈（.claude/tw_feedback.md）整理成 标准格式并提交给框架维护者，合入域包后全员共享。 |
| `/tw:live-check` | [TW 辅助] 在**已被人为打开、停在目标页面**的 App/浏览器上，实时验证一步操作或一个 定位符是否可行——附着当前会话、先数命中再操作、操作前后留证据。 |
| `/tw:new-feature` | [TW 入口] 初始化一个新的 8 阶段工作流 feature：建目录、写 state.json、 设置 .current 指针、登记 dashboard，然后引导进入阶段 1。 |
| `/tw:project-init` | 从空目录初始化 UI 自动化测试工程。 |
| `/tw:project-scan` | [TW 元 skill] 探索项目（或多子系统仓库中的某个子系统）→ 识别技术栈 → 计分匹配 已注册域包 → 生成 profile → 组装工作流脚手架。 |
| `/tw:record` | [TW 录制] 启动浏览器录制工具（Playwright codegen），生成测试代码骨架和页面对象。 |
| `/tw:record-auto` | [TW 录制自动运行] 半自动/全自动执行录制驱动工作流：初始化或恢复 feature 后自动推进 5 个阶段， 默认在阶段 1e（操作序列核对）、阶段 2（生成用例）、阶段 3a（plan）、阶段 5（代码审核）出口暂停等待用户确认。 |
| `/tw:record-feature` | [TW 录制入口] 初始化一个录制驱动工作流 feature：建目录、写 record_state.json、 设置 .current 指针、登记 dashboard，然后引导进入阶段 1 录制。 |
| `/tw:record-status` | [TW 元命令] 显示当前录制驱动工作流的状态机进度：各阶段状态、耗时、回拨轮次、bypass 记录。 |
| `/tw:setup-mcp` | [TW MCP 配置] 自动配置 Android/iOS MCP 工具（mobile-mcp / appium-mcp）。 |
| `/tw:ui-test-diagnosis` | [TW 兜底] UI 测试失败深度诊断：区分真实 bug / flaky 脚本 / 环境问题 / 数据问题 / 断言设计问题， 给出处置建议。 |
| `/tw:ui-test-extend` | [TW 辅助] 基于已开发完成的用例派生新场景：复用现有 test 方法 / PO / 断言，只改必要部分； 只差数据 → 并入 parametrize（data_rows），逻辑不同 → 新建用例。 |
| `/tw:ui-test-lint` | [TW 辅助] 扫描并**分级修复**测试代码的框架自有规范问题（PO 边界之外的 PO 结构/等待/ 断言/命名/fixture/allure/parametrize）：先跑域包 code-boundary，再跑 L0 style 脚本； A 类机械安全项自动改并重跑受影响测试，B 类逐条 diff 确认，C 类只报告；结果落 .claude/style_debt.md 追踪收敛。 |
| `/tw:workflow-bypass` | [TW 元命令] 跳过 8 阶段工作流中的一个或多个阶段并留审计记录： 把 current_stage..target_stage-1 置 skipped，reason 记入 bypasses 数组，刷新 dashboard。 |
| `/tw:workflow-next` | [TW 元命令] 根据 current_stage 提示下一步该调用的 /tw:* 命令并驱动执行； 若 profile 配置了 external_sync 会兜底同步外部看板。 |
| `/tw:workflow-status` | [TW 元命令] 显示当前 8 阶段工作流状态机进度：各阶段状态、耗时、bypass 记录。 |

### 协议入口

跨宿主规则 `tw/protocols/host-protocol.md`；门禁 `tw/protocols/gate-protocol.md`；状态 `tw/protocols/state-protocol.md`；断言与用例方法见 `tw/protocols/`。
<!-- tw:end -->
