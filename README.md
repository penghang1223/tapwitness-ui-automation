# TapWitness（见信）

TapWitness 是一个面向 **UI 自动化测试（UI automation / E2E testing）** 的跨宿主工作流框架：把用例开发从「凭经验写脚本」变成一条可复用、可核验的流水线。8 个阶段逐段推进，每阶段必须通过 Exit Gate 才能进入下一阶段；状态写在磁盘上，跨会话、跨宿主可恢复。技术栈差异由**域包**吸收，项目差异由 **profile** 吸收，宿主差异由 **host-protocol + registry** 吸收。

以 Claude Code 插件形态发布，同时可在 Codex、Cursor、Gemini CLI、GitHub Copilot、Windsurf、Amp、Jules、goose、OpenCode 等 20+ 编码 agent 中运行。命令前缀固定为 `/tw:*`，换技术栈、换宿主都不用换命令。

> 当前版本：**1.32.0**（以 [.claude-plugin/plugin.json](.claude-plugin/plugin.json) 为准）。

## Quickstart

给你的编码 agent 装上 TapWitness：[Claude Code](#claude-code) · [Codex CLI](#codex-cli) · [Cursor](#cursor) · [Gemini CLI](#gemini-cli) · [GitHub Copilot](#github-copilot) · [Windsurf](#windsurf) · [Amp](#amp) · [Jules](#jules) · [goose](#goose) · [OpenCode](#opencode) · [其他 agent](#其他-agent)

所有宿主读同一个入口：[AGENTS.md](AGENTS.md)。完整宿主矩阵与技能目录见 [docs/hosts.md](docs/hosts.md)。

## How it works

1. **接入项目** —— `/tw:project-scan` 扫描技术栈，生成 `.claude/project_profile.md`、状态目录和 `AGENTS.md` / `CLAUDE.md` 的 TW 接入章节。
2. **建立 feature** —— `/tw:new-feature login` 初始化 8 阶段状态机、`.current` 和看板。
3. **逐阶段推进** —— 每个阶段 skill 只做五步：Gate Check → 解析 profile → 加载域包 → 执行阶段指令 → Exit Gate。
4. **门禁推进** —— 产物齐备且校验器 0 ERROR 才允许进入下一阶段；只有 Exit Gate 能写状态文件。
5. **跨会话恢复** —— `state.json` 与 `.current` 是唯一真相源，换会话、换机器、换宿主都能接着跑。
6. **录制驱动** —— 已能手工跑通一条流程时，录一次即可派生整套用例。

框架内容是 Markdown 指令 + YAML/JSON 契约 + Python 校验器，没有构建步骤、没有服务、没有数据库。宿主只负责加载入口和执行 shell，流程语义不依赖某个模型或某个 IDE。

## 快速开始

Claude Code：

```bash
claude plugin marketplace add penghang1223/tapwitness-ui-automation
claude plugin install tw@tw-marketplace
```

新开会话后 `/tw:` 下应可见 32 个命令。第一次接入项目，最小可跑示例：

```text
/tw:project-scan          # 扫描项目，生成 profile 与脚手架
/tw:new-feature login     # 建立 8 阶段工作流
/tw:business-context      # 阶段 1：业务知识与三道门
/tw:workflow-next         # 按 Exit Gate 推进到下一阶段
```

其他 agent 见下方逐宿主安装；完整教程见 [docs/使用教程.md](docs/使用教程.md)。

## Installation

安装方式因宿主而异。同时使用多个宿主时，每个宿主单独安装一次；它们共享同一份 `skills/` 与 `tw/`，不需要复制框架逻辑。

先克隆仓库：

```bash
git clone https://github.com/penghang1223/tapwitness-ui-automation.git
cd tapwitness-ui-automation
```

### Claude Code

```bash
claude plugin marketplace add penghang1223/tapwitness-ui-automation
claude plugin install tw@tw-marketplace
```

本地开发可用目录市场：`claude plugin marketplace add <本仓库路径>`。

### Codex CLI

Codex 读取项目根目录的 `AGENTS.md`，并按自身约定发现技能。发布到 OpenAI 插件市场后可在 `/plugins` 中搜索 TapWitness；当前可直接使用仓库内清单：

```bash
python3 tw/tools/install_host.py --host codex
```

然后在宿主项目里运行 `/tw:project-scan`（或 `gen_host_entry.py`）生成 `AGENTS.md`。

### Cursor

Cursor 读取 `AGENTS.md`，插件清单位于 `.cursor-plugin/plugin.json`。把仓库克隆到本机，在宿主项目根目录生成入口即可：

```bash
python3 tw/tools/gen_host_entry.py <项目根> --targets agents
```

### Gemini CLI

```bash
gemini extensions install https://github.com/penghang1223/tapwitness-ui-automation
```

或在克隆后安装技能链接：

```bash
python3 tw/tools/install_host.py --host gemini
```

Gemini 通过 `gemini-extension.json` 加载 `GEMINI.md`，后者引用 `AGENTS.md`。

### GitHub Copilot

Copilot 读取 `.github/copilot-instructions.md` 与 `AGENTS.md`：

```bash
python3 tw/tools/gen_host_entry.py <项目根> --targets agents,copilot
```

需要技能目录时：`python3 tw/tools/install_host.py --host copilot`。

### Windsurf

Windsurf 读取 `AGENTS.md`；需要独立规则文件时：

```bash
python3 tw/tools/gen_host_entry.py <项目根> --targets agents,windsurf
```

### Amp

Amp 读取 `AGENTS.md`，支持 Agent Skills。克隆仓库后在宿主项目根目录生成 `AGENTS.md`：

```bash
python3 tw/tools/gen_host_entry.py <项目根> --targets agents
```

### Jules

Jules 读取 `AGENTS.md`。同上，生成入口文件即可；没有稳定的技能目录约定，按文件执行：

```bash
python3 tw/tools/gen_host_entry.py <项目根> --targets agents
```

### goose

goose 读取 `AGENTS.md`，支持 Agent Skills：

```bash
python3 tw/tools/install_host.py --host goose
python3 tw/tools/gen_host_entry.py <项目根> --targets agents
```

### OpenCode

OpenCode 读取 `AGENTS.md`，支持 Agent Skills：

```bash
python3 tw/tools/install_host.py --host opencode
python3 tw/tools/gen_host_entry.py <项目根> --targets agents
```

### 其他 agent

查看所有登记了技能目录的宿主：

```bash
python3 tw/tools/install_host.py --list
```

按宿主 id 安装，例如 Qoder、Trae、Qwen、CodeBuddy、Tabnine、OpenHands、Pi、Mistral Vibe、Hermes、OpenClaw、Kiro：

```bash
python3 tw/tools/install_host.py --host qoder,trae,qwen,codebuddy
```

没有斜杠命令的宿主，把 `/tw:<name>` 解析为读取 `<插件根>/skills/<name>/SKILL.md` 并严格按步骤执行。宿主矩阵（支持级别、入口、技能目录、插件清单）见 [docs/hosts.md](docs/hosts.md)。

### 宿主项目接入

无论用哪个宿主，项目接入都只需一次：

```text
/tw:project-scan
```

它会写 `AGENTS.md` 与 `CLAUDE.md` 的 TW 标记区间；已有手写内容保留，重复扫描只替换标记区间。也可以手工执行：

```bash
python3 tw/tools/gen_host_entry.py <项目根>
python3 tw/tools/gen_host_entry.py <项目根> --check
```

## 从零创建测试工程

如果项目里还没有测试工程，先用 `/tw:project-init` 建骨架，再接入工作流。它只接受**不存在或仅含 `.git` 的空目录**；已有文件时停止，不覆盖、不清空。

```text
/tw:project-init
```

命令会确认目标目录和技术栈，然后调用：

```bash
python3 "<插件根>/tw/tools/init_project.py" --target "<目标目录>" --pack playwright-python
```

生成内容：

| 文件 | 内容 |
|---|---|
| `README.md` | 安装依赖、配置 `TW_BASE_URL`、运行冒烟测试的步骤 |
| `requirements.txt` | `playwright` |
| `tests/test_smoke.py` | 打开被测地址并断言主页可见；未配置地址时明确跳过 |
| `pages/__init__.py` | 页面对象包占位 |
| `CLAUDE.md` / `AGENTS.md` | 项目说明与 TW 接入占位 |
| `.gitignore` | `.venv/`、`page_cache/`、`screenshots/`、`storage_state.json`、`.current` |

初始化后按顺序执行：

1. 按生成的 README 创建虚拟环境，安装 Playwright 与 Chromium。
2. 设置 `TW_BASE_URL` 为有权访问的被测地址，运行 `python -m unittest discover -s tests -v`。
3. 在该工程内执行 `/tw:project-scan`，再执行 `/tw:new-feature <功能名>`。

限制：当前只有 Playwright + Python 模板；iOS Appium、Android Appium、Airtest 尚无经过验证的初始化模板。`project-init` 不会安装依赖、不会创建业务应用，也不会把"未配置地址导致跳过"报告为验证通过。

## The Basic Workflow

1. **project-scan** —— 识别技术栈、生成 profile 与状态目录，确认域包。
2. **new-feature** —— 建立 8 阶段 feature，初始化 `state.json`、`.current`、看板。
3. **business-context** —— 阶段 1：业务知识召回。前置确认门 → 召回 → 实质缺口门 → 用例派生 → 用例审核门。
4. **ui-test-data** —— 阶段 2：测试数据构造，验证数据在被测端可见。
5. **ui-test-assertion** —— 阶段 3：断言设计，三维分类、两层覆盖与路由。
6. **ui-test-case** —— 阶段 4：4-0 查重 → 4-pre 分级采集 DOM → 4a-0 冲突对照 → plan 审查 → 编码。
7. **verify** —— 阶段 5：本地验证，失败优先读现场，按断言字段归因，≤7 轮探查修复。
8. **ui-test-e2e** —— 阶段 6：端到端 / 全量回归，flaky quarantine 四步。
9. **report** —— 阶段 7：开发汇报、覆盖率与待确认项。
10. **wiki-feedback** —— 阶段 8：知识反哺，坑点按三层路由写回。

每阶段结束走 **Exit Gate**：①写产出物 ②审查门 ③更新状态 ④坑点三层路由 ⑤刷新看板并跑校验器。状态只由 Gate 写入，其他命令不写状态。

按需要选择推进方式：

```text
/tw:auto login                # 半自动：阶段 1/3/4/5 出口暂停，展示 [Enter]/[edit]/[skip]/[exit]
/tw:auto-full login           # 全自动：无暂停；校验器 ERROR 或 7 轮用尽即停止报告
/tw:continue                  # 按 state.mode 从暂停点恢复，不重跑已完成阶段
/tw:workflow-status           # 只读查看阶段状态、完成度、待确认项与下一个命令
/tw:workflow-bypass 3 "理由"  # 跳过阶段 2（跳过的是目标阶段 -1），写 bypasses 留痕
```

## The Record-driven Workflow

已能手工跑通一条流程时，用录制驱动派生整套用例：

```text
/tw:record-feature login      # 建录制 feature 与 record_state.json
/tw:record-capture            # 阶段 1：录制主流程（1e 人工核对录制结果）
/tw:record-casegen --single   # 阶段 2：拆解录制、派生用例
/tw:record-dev                # 阶段 3：写用例代码（3a plan）
/tw:record-run                # 阶段 4：执行并修复（最多 7 轮）
/tw:record-review             # 阶段 5：独立审核与用例对账
```

```text
/tw:record-auto login         # 半自动：在 1e / 2 / 3a / 5 暂停等你确认
/tw:record-auto login --full  # 全自动：证据 degraded、环境/真实 bug、校验器 ERROR 即停
/tw:record-status             # 查看录制进度
```

两条工作流刻意零耦合：各自独立的协议、状态目录、看板、生成器与校验器。`/tw:record` 是独立录制工具，不进状态机。

## What's Inside

### 命令（32）

#### 8 阶段工作流（22）

| 命令 | 作用 |
|---|---|
| `/tw:new-feature` | 新建 8 阶段 feature，初始化 `state.json`、`.current` 与看板 |
| `/tw:business-context` | 阶段 1：业务知识召回，前置确认门 / 实质缺口门 / 用例审核门 |
| `/tw:ui-test-data` | 阶段 2：测试数据构造，验证数据在被测端可见 |
| `/tw:ui-test-assertion` | 阶段 3：断言设计，三维分类、两层覆盖与路由 |
| `/tw:ui-test-case` | 阶段 4：用例开发，DOM 分级采集、冲突对照、plan 审查与编码 |
| `/tw:verify` | 阶段 5：本地验证，失败归因与 ≤7 轮探查修复 |
| `/tw:ui-test-e2e` | 阶段 6：端到端 / 全量回归，flaky quarantine 四步 |
| `/tw:report` | 阶段 7：开发汇报、覆盖率与待确认项 |
| `/tw:wiki-feedback` | 阶段 8：知识反哺，坑点按三层路由写回 |
| `/tw:workflow-status` | 只读查看 8 阶段进度、完成度与下一个命令 |
| `/tw:workflow-next` | 按 `current_stage` 推进到下一阶段命令 |
| `/tw:workflow-bypass` | 按 `target_stage-1` 跳过一个阶段并写 `bypasses` |
| `/tw:auto` | 半自动推进，阶段 1/3/4/5 出口暂停 |
| `/tw:auto-full` | 全自动推进，无暂停；校验器 ERROR 或轮次用尽即停 |
| `/tw:continue` | 按 `state.mode` 从暂停点恢复，不重跑已完成阶段 |
| `/tw:project-scan` | 接入现有项目：扫描技术栈，生成 profile 与脚手架 |
| `/tw:env-setup` | 检查并补齐运行环境（依赖、conftest、驱动） |
| `/tw:feedback` | 预览并提交域层坑点到框架仓库 Issue |
| `/tw:dump-page` | 抓取 DOM / 截图 / a11y 树到 `page_cache/` |
| `/tw:ui-test-diagnosis` | 失败五分类诊断与归因 |
| `/tw:setup-mcp` | 配置移动端设备 MCP |
| `/tw:ui-test-extend` | 基于已开发完成的用例派生新场景 |

#### 录制驱动工作流（9）

| 命令 | 作用 |
|---|---|
| `/tw:record-feature` | 新建录制 feature 与 `record_state.json` |
| `/tw:record-capture` | 阶段 1：录制主流程（1e 人工核对录制结果） |
| `/tw:record-casegen` | 阶段 2：拆解录制、派生用例 |
| `/tw:record-dev` | 阶段 3：写用例代码（3a plan） |
| `/tw:record-run` | 阶段 4：执行并修复（最多 7 轮） |
| `/tw:record-review` | 阶段 5：独立审核与用例逐条对账 |
| `/tw:record-auto` | 录制工作流半自动 / 全自动推进 |
| `/tw:record-status` | 只读查看录制进度 |
| `/tw:record` | 单次录制代码骨架，不进状态机 |

#### 工程初始化（1）

| 命令 | 作用 |
|---|---|
| `/tw:project-init` | 从空目录创建 Playwright + Python 测试骨架，再交给 `project-scan` |

### 域包

| 域包 | version | 录制 |
|---|---|---|
| playwright-python | 1.10.0 | 支持 |
| ios-appium | 1.3.0 | 未实现 |
| android-appium | 1.3.0 | 未实现 |
| android-airtest | 1.3.0 | 未实现 |

上表中的版本和能力声明表示已注册的指令资产，并不代表已在真实设备上完成端到端验收。Playwright 提供[本地登录示例](examples/demo-web/README.md)；移动端域包仍需使用真实应用与设备验证。运行 `python3 tw/tools/validate_content.py --check-content` 可查看内容缺口。

### 状态与门禁

| | 8 阶段 | 录制驱动 |
|---|---|---|
| 入口 | `/tw:new-feature` | `/tw:record-feature` |
| 阶段 | 8（`current_stage` 1–9） | 5（`current_stage` 1–6） |
| 状态 | `.claude/workflows/<feature>/state.json` | `.claude/record-workflows/<feature>/record_state.json` |
| 协议 | `tw/protocols/` | `tw/workflows/record-driven/protocols/` |
| 生成器 / 校验器 | `tw/tools/` | `tw/workflows/record-driven/tools/` |

状态文件是唯一真相源。`.claude/workflows/` 与 `.claude/record-workflows/` 是冻结路径，所有宿主共用，不因宿主改名。

### 跨宿主适配

`tw/hosts/registry.yaml` 登记 34 个宿主；`gen_host_adapters.py` 生成 `AGENTS.md`、`GEMINI.md`、`.codex-plugin/plugin.json`、`.cursor-plugin/plugin.json`、`gemini-extension.json` 和 `docs/hosts.md`。宿主项目侧由 `gen_host_entry.py` 双写 `AGENTS.md` 与 `CLAUDE.md`；`install_host.py` 负责把技能链接到宿主目录并补 `../tw` 根链接。`validate_hosts.py` 校验注册表、入口、清单和技能宿主中立性。

```bash
python3 tw/tools/gen_host_adapters.py --check
python3 tw/tools/validate_hosts.py --strict
python3 tw/tools/install_host.py --host codex --check
```

### 辅助命令

| 场景 | 命令 |
|---|---|
| 抓取页面证据 | `/tw:dump-page` |
| 失败归因诊断 | `/tw:ui-test-diagnosis` |
| 派生新场景 | `/tw:ui-test-extend` |
| 提交域层坑点 | `/tw:feedback` |
| 运行环境体检 | `/tw:env-setup` |
| 移动端 MCP 配置 | `/tw:setup-mcp` |

## Philosophy

- **证据优先** —— 没依据不生成用例，没真实 DOM 不写定位符，没跑过不说通过。
- **门禁优先** —— 能用校验器表达的规则就写成校验器，而不是写在文档里靠自觉。
- **磁盘状态是唯一真相源** —— 不依赖对话记忆，跨会话、跨宿主可恢复。
- **单一真源 + 薄适配** —— 命令、协议、域包只有一份；宿主差异只存在于注册表和生成器。
- **两条工作流，零耦合** —— 8 阶段与录制驱动各自独立，禁止合并或抽象成统一状态机。

## Updating

- Claude Code：`claude plugin update tw@tw-marketplace`，重开会话生效。
- 其他宿主：`git pull` 后重新运行 `install_host.py`；生成文件用 `gen_host_adapters.py --check` 检查漂移。
- 宿主项目：重新执行 `/tw:project-scan` 或 `gen_host_entry.py`，只替换 TW 标记区间，手写内容保留。

## Contributing

1. Fork 仓库并切到 `dev` 分支（或从 `main` 拉工作分支）。
2. 改生成的分发器 = 改生成器的 `STAGES` / 模板，然后重新生成；`--check` 必须 PASS。
3. 改宿主适配 = 改 `tw/hosts/registry.yaml` 或 `gen_host_adapters.py`，然后重新生成；`validate_hosts.py --strict` 必须 0 ERROR。
4. 提交前跑完整验收：`python3 tests/run_acceptance.py --official`。
5. 提交 PR，说明改动的宿主、协议和验收结果。

开发约定见 [CLAUDE.md](CLAUDE.md)；协议与契约以 `tw/protocols/` 和 `tw/packs/*/pack.yaml` 为准。

## Feedback

在宿主项目执行 `/tw:feedback`，坑点先写入 `.claude/tw_feedback.md`。命令会预览目标仓库和正文，用户确认后经 `gh issue create` 提交。脚本会遮蔽常见敏感格式，自由文本仍须在预览时检查。

- 前置：本机安装并登录 GitHub CLI（`gh auth login`）。
- 未装 `gh` 或未登录时，反馈保留在本地队列，脚本打印预填链接。
- 也可直接手动新建：[反馈表单](https://github.com/penghang1223/tapwitness-ui-automation/issues/new?template=tw-feedback.yml)。

## License

[AGPL-3.0](LICENSE) © 2026 TapWitness Maintainers。修改本框架并通过网络提供服务时，需按 §13 向使用者提供对应源码。
