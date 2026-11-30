# 宿主支持矩阵

> 由 `python3 tw/tools/gen_host_adapters.py` 生成，请勿手改。
> 支持级别与调用方式见 [host-protocol](../tw/protocols/host-protocol.md)。

| id | 宿主 | 支持级别 | 命令调用 | 入口 | 技能目录 | 插件清单 | 备注 |
|---|---|---|---|---|---|---|---|
| `aider` | Aider | `agents-md` | `file` | `AGENTS.md` | `—` | `—` | 通过 .aider.conf.yml 的 read 字段加载 AGENTS.md |
| `amp` | Amp | `skills` | `skill` | `AGENTS.md` | `—` | `—` | 读取 AGENTS.md，支持 Agent Skills |
| `augment` | Augment Code | `skills` | `skill` | `AGENTS.md` | `~/.augment/skills` | `—` | 读取 AGENTS.md；skills 目录由同步器写入 |
| `claude` | Claude Code | `native-plugin` | `slash` | `CLAUDE.md` | `~/.claude/skills` | `.claude-plugin/plugin.json` | 原生 /tw:* 斜杠命令；plugin marketplace 安装 |
| `codebuddy` | CodeBuddy | `skills` | `skill` | `AGENTS.md` | `~/.codebuddy/skills` | `—` | skills 目录由同步器写入 |
| `codex` | Codex CLI / Codex App | `native-plugin` | `skill` | `AGENTS.md` | `~/.codex/skills` | `.codex-plugin/plugin.json` | OpenAI 插件市场或 skills 目录；读取 AGENTS.md |
| `continue` | Continue | `skills` | `skill` | `AGENTS.md` | `~/.continue/skills` | `—` | 读取 AGENTS.md；skills 目录由同步器写入 |
| `copilot` | GitHub Copilot | `skills` | `skill` | `AGENTS.md` | `~/.copilot/skills` | `—` | 读取 .github/copilot-instructions.md 与 AGENTS.md |
| `cursor` | Cursor | `native-plugin` | `skill` | `AGENTS.md` | `—` | `.cursor-plugin/plugin.json` | 支持 Agent Skills；规则文件与 AGENTS.md 均可承载入口 |
| `devin` | Devin | `agents-md` | `file` | `AGENTS.md` | `~/.config/devin/skills` | `—` | 读取 AGENTS.md；skills 目录由同步器写入 |
| `factory` | Factory Droid | `skills` | `skill` | `AGENTS.md` | `~/.factory/skills` | `—` | 支持插件市场与 Agent Skills |
| `gemini` | Gemini CLI | `native-plugin` | `skill` | `GEMINI.md` | `~/.gemini/skills` | `gemini-extension.json` | gemini extensions install；GEMINI.md 引用 AGENTS.md |
| `goose` | goose | `skills` | `skill` | `AGENTS.md` | `~/.config/goose/skills` | `—` | 读取 AGENTS.md，支持 Agent Skills |
| `hermes` | Hermes Agent | `skills` | `skill` | `AGENTS.md` | `~/.hermes/skills` | `—` | 支持 Agent Skills |
| `jules` | Jules | `agents-md` | `file` | `AGENTS.md` | `—` | `—` | 读取 AGENTS.md；无稳定技能目录约定 |
| `junie` | Junie | `skills` | `skill` | `AGENTS.md` | `~/.junie/skills` | `—` | 读取 AGENTS.md，支持 Agent Skills |
| `kilo` | Kilo Code | `skills` | `skill` | `AGENTS.md` | `~/.kilocode/skills` | `—` | 支持 Agent Skills |
| `kiro` | Kiro | `skills` | `skill` | `AGENTS.md` | `~/.kiro/skills` | `—` | 支持 Agent Skills |
| `mistral-vibe` | Mistral Vibe | `skills` | `skill` | `AGENTS.md` | `~/.vibe/skills` | `—` | 支持 Agent Skills |
| `ona` | Ona | `skills` | `skill` | `AGENTS.md` | `—` | `—` | 读取 AGENTS.md，支持 Agent Skills |
| `openclaw` | OpenClaw | `skills` | `skill` | `AGENTS.md` | `~/.openclaw/skills` | `—` | 支持 Agent Skills |
| `opencode` | OpenCode | `skills` | `skill` | `AGENTS.md` | `~/.config/opencode/skills` | `—` | 读取 AGENTS.md；可用 opencode.json 注册技能路径 |
| `openhands` | OpenHands | `skills` | `skill` | `AGENTS.md` | `~/.openhands/skills` | `—` | 支持 Agent Skills |
| `pi` | Pi | `skills` | `skill` | `AGENTS.md` | `~/.pi/agent/skills` | `—` | 支持 Agent Skills |
| `qoder` | Qoder | `skills` | `skill` | `AGENTS.md` | `~/.qoder/skills` | `—` | skills 目录由同步器写入 |
| `qwen` | Qwen Code | `skills` | `skill` | `AGENTS.md` | `~/.qwen/skills` | `—` | skills 目录由同步器写入 |
| `roo` | Roo Code | `skills` | `skill` | `AGENTS.md` | `~/.roo/skills` | `—` | 支持 Agent Skills |
| `tabnine` | Tabnine | `skills` | `skill` | `AGENTS.md` | `~/.tabnine/agent/skills` | `—` | 支持 Agent Skills |
| `trae` | Trae | `skills` | `skill` | `AGENTS.md` | `~/.trae/skills` | `—` | 支持 Agent Skills |
| `vscode` | VS Code | `agents-md` | `file` | `AGENTS.md` | `—` | `—` | 读取 AGENTS.md，支持 Agent Skills |
| `warp` | Warp | `agents-md` | `file` | `AGENTS.md` | `—` | `—` | 读取 AGENTS.md |
| `windsurf` | Windsurf | `skills` | `skill` | `AGENTS.md` | `~/.codeium/windsurf/skills` | `—` | 读取 AGENTS.md；skills 目录由同步器写入 |
| `workbuddy` | WorkBuddy | `experimental` | `file` | `AGENTS.md` | `—` | `—` | 本地已验证可读 Markdown 指令并执行；公开技能约定待确认 |
| `zed` | Zed | `agents-md` | `file` | `AGENTS.md` | `—` | `—` | 读取 AGENTS.md |
