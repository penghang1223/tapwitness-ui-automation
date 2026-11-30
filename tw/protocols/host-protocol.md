# Host Protocol — 跨宿主运行契约

本协议定义 TW 在 Claude Code 之外的编码 agent 中如何被发现、调用和执行。宿主差异只允许出现在本协议、`tw/hosts/registry.yaml` 与生成的入口文件；`skills/` 正文、工作流协议与域包阶段指令不得写宿主分支。

## §1 支持级别

| 级别 | 含义 | 宿主示例 |
|---|---|---|
| `native-plugin` | 有原生插件或扩展市场，可直接安装 | Claude Code、Codex、Cursor、Gemini CLI |
| `skills` | 支持 Agent Skills（`SKILL.md`）格式，可按目录发现技能 | GitHub Copilot、OpenCode、Goose、Amp、Roo Code、Kilo Code、Trae、Qoder、Qwen、CodeBuddy、Tabnine、OpenHands、Pi、Mistral Vibe、Hermes Agent、OpenClaw、Continue、Windsurf、Augment、Junie、Factory、Kiro |
| `agents-md` | 读取 `AGENTS.md`，但没有原生技能发现 | Jules、Aider、Zed、Warp、VS Code |
| `experimental` | 有本地试用证据，尚未形成稳定公开约定 | WorkBuddy |

完整清单以 `tw/hosts/registry.yaml` 为准；可读矩阵由 `docs/hosts.md` 生成。新增宿主按 §6 登记，不得在 skill 里硬编码宿主白名单。

## §2 命令调用与插件根解析

1. 有斜杠命令的宿主（当前为 Claude Code）：直接执行 `/tw:<name>`。
2. 无斜杠命令的宿主：把 `/tw:<name>` 视为“读取 `<插件根>/skills/<name>/SKILL.md` 并严格按步骤执行”。命令语义、门禁和产出物不因宿主改变。
3. 插件根解析优先级：
   - `TW_PLUGIN_ROOT` 环境变量；
   - `skills/<name>/SKILL.md` 的上两级目录；
   - 从宿主项目根搜索 `tw/protocols/host-protocol.md`，其所在 `tw/` 的上两级为插件根。
4. 三种方式都失败 → 停止并报告，不得猜测路径。
5. 命令名、阶段键、产出文件名、状态目录是冻结标识符（架构规格 §3.4），不因宿主改名。

## §3 入口文件

| 文件 | 适用宿主 | 维护方式 |
|---|---|---|
| `AGENTS.md` | 所有 20+ 宿主（canonical 入口） | 仓库根由 `gen_host_adapters.py` 生成；宿主项目由 `gen_host_entry.py` 生成 |
| `CLAUDE.md` | Claude Code | 同上 |
| `GEMINI.md` | Gemini CLI | 生成，引用 `AGENTS.md` |
| `.github/copilot-instructions.md` | GitHub Copilot | 生成，指向 `AGENTS.md` |
| `.codex-plugin/plugin.json` | Codex | 生成 |
| `.cursor-plugin/plugin.json` | Cursor | 生成 |
| `gemini-extension.json` | Gemini CLI | 生成 |

入口文件的 `<!-- tw:start -->` / `<!-- tw:end -->` 标记区间由生成器重建；标记外是宿主项目手写区，生成器不得覆盖。宿主项目接入时，`project-scan` 同时写 `AGENTS.md` 与 `CLAUDE.md`，不再只依赖 Claude 专属文件。

## §4 工具名映射与能力降级

技能正文使用通用能力名：读文件、写文件、编辑文件、运行命令、搜索内容、搜索文件、派生子代理、待办跟踪、向用户提问、浏览网页。宿主按自己的工具名映射：

| 通用能力 | Claude Code | Codex | Copilot CLI | Gemini CLI |
|---|---|---|---|---|
| 读文件 | Read | 原生文件工具 | `view` | `read_file` |
| 写文件 | Write | 原生文件工具 | `create` | `write_file` |
| 编辑文件 | Edit | 原生文件工具 | `edit` | `replace` |
| 运行命令 | Bash | shell | `bash` | `run_shell_command` |
| 搜索内容 | Grep | shell / rg | `grep` | `grep_search` |
| 搜索文件 | Glob | shell / find | `glob` | `glob` |
| 派生子代理 | Task | `spawn_agent` | `task` | `@generalist` |
| 待办跟踪 | TodoWrite | `update_plan` | `sql`（todos 表） | `write_todos` |
| 向用户提问 | AskUserQuestion | 对话中直接提问 | 对话中直接提问 | 对话中直接提问 |
| 浏览网页 | WebFetch / WebSearch | 原生命令 | `web_fetch` | `web_fetch` / `google_web_search` |

能力缺失时按以下方式降级，不得跳过步骤：

- 无待办工具 → 用阶段产出文件或 plan 文件记录进度。
- 无子代理 → 串行执行；录制阶段 5 的“独立审核”改为新会话或独立提示词复读，仍须逐条对账。
- 无结构化提问 UI → 在对话中列出编号选项并等待用户回复；不得替用户选择。
- 无斜杠命令 → 按 §2 读取 `SKILL.md`。

## §5 状态目录

`.claude/workflows/` 与 `.claude/record-workflows/` 是冻结路径，与是否使用 Claude Code 无关。非 Claude 宿主照常读写这两个目录，不得改写为 `.codex/`、`.cursor/`、`.gemini/` 等宿主专属目录；否则同一个项目的状态会分裂成多份真相源。

## §6 新增宿主

1. 在 `tw/hosts/registry.yaml` 登记 `id` / `display_name` / `support` / `invocation` / `entry` / `skills_dir` / `manifest` / `notes`。
2. 若该宿主需要专属清单或入口文件，在 `gen_host_adapters.py` 增加生成项，并让 `--check` 覆盖。
3. 新增 skill 或协议时保持宿主中立；`validate_hosts.py` 会拦截 `skills/` 中的 Claude 专属工具名。
4. 运行 `python3 tw/tools/gen_host_adapters.py && python3 tw/tools/validate_hosts.py --strict`，再跑完整验收套件。
