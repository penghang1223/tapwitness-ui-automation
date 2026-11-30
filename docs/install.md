# 安装与发布 — TapWitness（见信）

## 安装
```bash
claude plugin marketplace add penghang1223/tapwitness-ui-automation
claude plugin install tw@tw-marketplace
```
新开会话后 `/tw:` 应可见 32 个命令。

本地开发可用目录市场：`claude plugin marketplace add <本仓库路径>` 后
`claude plugin install tw@tw-marketplace`。

## 其他宿主

同一份 `skills/` + `tw/` 是所有宿主的真源，不需要复制框架逻辑。先克隆仓库：

```bash
git clone https://github.com/penghang1223/tapwitness-ui-automation.git
cd tapwitness-ui-automation
```

| 宿主 | 安装方式 | 入口 |
|---|---|---|
| Codex CLI / App | 官方插件市场（`/plugins` 搜索 TapWitness）或把 `skills/` 同步到 `~/.codex/skills` | `AGENTS.md` |
| Cursor | 安装 `.cursor-plugin/plugin.json` 或直接读取 `AGENTS.md` | `AGENTS.md` |
| Gemini CLI | `gemini extensions install <仓库路径或 URL>`（读取 `gemini-extension.json`） | `GEMINI.md` → `AGENTS.md` |
| GitHub Copilot | 读取 `.github/copilot-instructions.md` 与 `AGENTS.md`；技能同步到 `~/.copilot/skills` | `AGENTS.md` |
| Windsurf / Amp / Jules / goose / OpenCode / Aider / Zed / Warp | 读取 `AGENTS.md`；支持技能目录的宿主把 `skills/` 同步过去 | `AGENTS.md` |
| Qoder / Trae / Qwen / CodeBuddy / Tabnine / OpenHands / Pi | 把 `skills/` 同步到宿主对应目录，按文件执行 | `AGENTS.md` |

没有斜杠命令时，把 `/tw:<name>` 解析为读取 `<插件根>/skills/<name>/SKILL.md` 并严格按步骤执行。插件根用 `TW_PLUGIN_ROOT` 指定，或由 `skills/<name>/SKILL.md` 上两级推导。状态目录仍是 `.claude/workflows/` 与 `.claude/record-workflows/`，不随宿主改名。

也可用安装器建立技能链接。它会创建 `<skills_dir>/<skill>` 与 `<skills_dir>/../tw` 两组链接，保证技能正文里的“上两级 `tw/`”在宿主目录下可解析：

```bash
python3 tw/tools/install_host.py --list                 # 查看已登记技能目录的宿主
python3 tw/tools/install_host.py --host codex,gemini    # 安装
python3 tw/tools/install_host.py --host codex,gemini --check
python3 tw/tools/install_host.py --host codex --uninstall
```

POSIX 使用符号链接；Windows 需开发者模式，或手工把整个仓库放到可访问位置并设置 `TW_PLUGIN_ROOT`。只复制单个 `skills/<name>/` 而不保留 `tw/` 时，路径引用会失效。

批量同步到多个宿主可用 `skillshare` 一类工具：把本仓库 `skills/` 作为源目录，同步到各宿主的 skills 目录。完整矩阵与逐宿主说明见 [宿主支持矩阵](hosts.md) 和 [host-protocol](../tw/protocols/host-protocol.md)。

宿主项目接入仍只需一次 `/tw:project-scan`。它会同时写 `AGENTS.md` 与 `CLAUDE.md` 的 TW 标记区间，后续任何宿主的新会话都能看到接入信息。Copilot / Windsurf 需要独立规则文件时，追加：

```bash
python3 tw/tools/gen_host_entry.py <项目根> --targets agents,claude,copilot,windsurf
```

这会在宿主项目写 `.github/copilot-instructions.md` 与 `.windsurf/rules/tw.md`，标记外内容保留。

## 发布
1. 改 `.claude-plugin/plugin.json` 的 `version`（唯一发布开关）；
2. git tag 与版本一致（`claude plugin tag`）；
3. 用户侧 `claude plugin update tw@tw-marketplace` + 重开会话生效。

## 可发现性：让别人搜到本框架
前提：项目必须**公开发布**。本仓库已发布在
`https://github.com/penghang1223/tapwitness-ui-automation`（公开）。
搜索引擎与 GitHub 索引需要时间；只有本地文件时，任何人搜任何关键词都搜不到。

发布清单（✅ 已完成 / ⬜ 仍待做）：
- ✅ 公开 GitHub 仓库，仓库名带领域词 `tapwitness-ui-automation`
  （单用 `TW` 或纯造词不会被领域词命中）。
- ✅ 仓库 Description 中英双语，含 `UI 自动化测试 / UI automation / E2E testing`。
- ✅ Topics：`ui-automation`、`e2e-testing`、`test-automation`、`playwright`、
  `appium`、`airtest`、`claude-code`、`claude-code-plugin`、`qa`。
- ✅ `marketplace.json` 含领域词与 `category: testing`；README 首段与
  「适用场景与关键词」段铺中英检索词。
- ✅ 远程安装链路实测通过（隔离 `CLAUDE_CONFIG_DIR` 下执行上面两条安装命令：
  GitHub HTTPS clone → `install tw@tw-marketplace` → `enabled: true, v1.31.0`）。
- ⬜ 提交到 Claude 插件目录站收录。
- ⬜ 至少发一篇中文介绍文章（掘金 / 知乎 / 公众号）链接回仓库——
  长尾词的实际排名载体是文章与内容站，不是仓库页面本身。
- ⬜ `claude plugin tag` 与 version 对齐的 git tag。

现实预期：
- 搜 `UI 自动化` / `ui automation` 这类大词：被 Selenium、Playwright、
  Appium、UiPath 与大量教程占据，新项目基本进不了前列。
- 搜长尾组合词（`Claude Code UI 自动化`、`Playwright 用例工作流`、
  `UI 自动化 门禁 状态机`）：靠上述元数据 + 文章可以命中。
- 搜品牌名 `TapWitness`：合成造词零同名，命中率最高。品牌名决定「认出你」，
  副标题与 description 里的领域词决定「被领域词搜到」。

### 命名评估实测（2026-11-20）
- `"TapWitness"` 精确检索：**零同名项目**，但未被收录前搜索引擎会拆词兜底，
  返回 The Witness 游戏 / Witness HQ / TapVisit 等噪声；需仓库页 + 一篇外链文章压住。
- `witness` 词根在 AI 编码 agent 领域已有语义邻居：`taskwitness`（npm，
  「No evidence = no green check」）、`witness-recorder`（npm）、
  `Witness`（CNCF in-toto）。无同名撞车，但语义区分度低于预期。
- 带 `UI automation / Claude Code` 检索时，结果全为 Chrome MCP 教程、
  Momentic、webapp-testing skill、computer use 文档等内容站，
  印证领域词位置由内容与外链决定，与品牌名无关。

## 项目接手
在宿主项目跑 `/tw:project-scan` 生成 `.claude/project_profile.md` 与脚手架，同时写 `AGENTS.md` 和 `CLAUDE.md` 的 TW 章节；需要项目说明可先 `/init`。profile 禁明文密码。

## 反馈渠道

仓库 Issues 已启用，并配好 `tw-feedback` 标签与
`.github/ISSUE_TEMPLATE/tw-feedback.yml` 结构化表单。
宿主项目里执行 `/tw:feedback` 会先预览坑点，用户确认后通过 `gh issue create` 提交；
使用者需自行安装并登录 GitHub CLI，未登录时反馈保留在本地队列不丢失。
维护者合入域包后更新 `tw/protocols/feedback_absorbed.json` 并涨版本。

## FAQ
- 命令名不变，做法由域包吸收；换栈只需换 pack。
- 状态文件是唯一真相源，跨会话从 `.current` 恢复。
- 两条工作流零耦合，看板与状态目录互不干扰。
- 反馈默认预览，确认后提交；设 `feedback_channel.auto_submit: false` 可保持预览模式。
