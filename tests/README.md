# 验收套件说明

`run_acceptance.py` 把架构规格 §12 Phase 0–8 的验收命令、§13 不变式中可静态
验证的条目、反向破坏测试、端到端状态流转模拟、反馈提交链路，以及 Claude Code
官方 CLI 冒烟固化成一条命令。反向测试在临时目录中修改副本。反馈测试使用临时目录和模拟的 `gh`，不创建线上 Issue。

## 代码组织

| 文件 | 内容 |
|---|---|
| `run_acceptance.py` | 命令入口、分组注册和结果汇总 |
| `acceptance/common.py` | 路径、命令执行与状态 fixture |
| `acceptance/contracts.py` | 静态契约与协议条款 |
| `acceptance/workflow.py` | 状态、隔离、反向破坏与流转 |
| `acceptance/state_updates.py` | 两套状态入口、并发及中断故障注入 |
| `acceptance/feedback.py` | 反馈预览、提交和恢复 |
| `acceptance/official.py` | Claude Code 官方 CLI 冒烟 |
| `acceptance/hosts.py` | 跨宿主注册表、入口、清单、技能中立性与反向破坏 |

新增用例时放入对应模块，并在入口文件的相应分组中注册。

## 运行

```bash
python3 tests/run_acceptance.py             # 87 项：静态 + 条款 + fixture + 反向 + 流转 + 反馈
python3 tests/run_acceptance.py --quick     # 27 项：只跑静态契约
python3 tests/run_acceptance.py --official  # 92 项：追加官方 CLI 冒烟（含真实会话执行 slash 命令）
```

退出码：全部 PASS（SKIP 不算失败）→ 0；任一 FAIL → 1。

环境要求：Python 3.8+ 与 PyYAML（域包/工作流 YAML 解析需要）。
`--official` 额外需要本机安装 `claude` CLI；真实会话用例在未登录时返回 SKIP
而非 FAIL。隔离安装使用临时 `CLAUDE_CONFIG_DIR`，**不会**改动用户真实插件配置。

## 覆盖的分组

| 分组 | 数量 | 内容 |
|---|---|---|
| 静态契约 | 27 | manifest、32 个 SKILL.md frontmatter、README 一致性、§15.1 文件清单、两个生成器 `--check`、5 个契约校验器、零耦合、能力键门控、脚本卫生、六段结构、HANDOFF 幂等、34 宿主注册表与入口/清单一致性 |
| §13/§14 条款守护 | 12 | §4.3 四套 mode 失败分支、§4.4 两类暂停门、阶段出口保留跳过记录、阶段入口能力门控、阶段 1 三道门顺序、阶段 4 分级采集与 DOM 冲突对照、阶段 5/6 探查修复与 flaky 四步、证据纪律 7 条引用、`--full` 安全阀 5 行表、**域包正文不写状态文件**、域包只引用章节号、发布版本一致性 |
| 状态机 fixture 与隔离 | 7 | Phase 4/5 官方 fixture、默认/显式/相对路径一致、无目录报错、两套工作流隔离、dashboard 缺失、宿主安装器链接与 `../../tw` 解析 |
| 反向破坏与初始化 | 18 | 自洽漂移、结构化产物及引用、bypass、分发器漂移、清单与能力门控、内容质量报告、宿主清单漂移、AGENTS.md 缺命令、技能出现 Claude 专属工具名，以及新工程生成与覆盖保护 |
| 状态更新与流转 | 14 | 两套阶段进入、完成与失败、录制返工及复审、下一阶段能力、模式/审查、8 阶段跳过、过期摘要、并发与锁、替换前后故障注入与真实进程退出，以及两套状态快照 |
| 反馈提交 Issue | 9 | profile、Issue 表单、预览脱敏、关闭提交、模拟远端失败、超时与恢复、台账损坏及 4 份 stage8 引用 |
| 官方 CLI 冒烟 | 5 | `claude plugin validate`（含 `--profile directory`）、隔离 marketplace add→install→list→details、真实 `-p` 会话列出 32 个命令、**真实会话执行 `/tw:new-feature` 并落盘状态机通过 strict 校验** |

反向破坏组是刻意验证「校验器真的会拦」，而不只是「空跑能过」。端到端组会为
每个 `done` 阶段创建产出文件、同步看板头部，因此走的是 `--strict`（WARNING
也会失败）口径。

## 未覆盖（需人工执行，不要在报告里当成已测）

1. **§12 Phase 9 剩余的交互式会话**：`/tw:new-feature` 已由
   `c_official_session_new_feature` 在隔离宿主项目里真实跑通（创建
   `state.json` / `.current` / `dashboard.md`，并由套件独立复核 `--strict`
   0 ERROR / 0 WARNING）。**仍需人工**的是依赖多轮人机交互与真实被测系统的部分：
   阶段 1 三道门的实际暂停与实质缺口门条件触发、`/tw:auto` 在 1/3/4/5 出口停、
   `/tw:record-auto --full` 的 3 类必停与 `evidence.degraded=true` 安全阀终止推进。
   这些无法用静态脚本断言。
2. **`plugin.json.version` 与 git tag 一致**：项目已初始化 git 并发布到
   `github.com/penghang1223/tapwitness-ui-automation`（v1.31.0 已推送），
   但 `claude plugin tag` 与 `v1.31.0` tag 仍未执行。套件以
   `c_release_version_contract` 做静态代理（semver 合法 / marketplace 名字一致 /
   域包 `min_core_version` 不高于内核版本）；真正打 tag 需人工执行。
3. **域包实战资产真实性**：四个域包的用例开发和验证阶段已补充技术栈指引，
   仍需结合真实项目与设备检验，不能依据结构检查认定功能等价。录制阶段、坑点
   和其他阶段的内容缺口可用 `tw/tools/validate_content.py` 报告，需逐项审阅。
4. **另一台机器的 `marketplace add` + `install`**：远程 GitHub 安装链路已实测
   通过（隔离配置目录下 `claude plugin marketplace add penghang1223/tapwitness-ui-automation`
   走 HTTPS clone → `install tw@tw-marketplace` → `enabled: true, v1.31.0`），
   不再是本地路径市场。但仍在**同一台机器**上验证，未覆盖跨机器/跨网络环境。
5. **反馈提交的真实线上写入**：旧版提交链路曾人工实测一次，创建并关闭 Issue #1。
   当前预览校验、待核对与恢复流程已用模拟 `gh` 验证，尚未针对真实线上写入复测。
   本机 gh 登录态和网络环境也仍需实际验证。
6. **其他宿主的真实会话冒烟**：宿主注册表、`AGENTS.md`、三份清单和技能宿主中立性
   已由静态与反向测试覆盖；但 Codex、Cursor、Gemini CLI、GitHub Copilot、Windsurf、
   Amp、Jules、goose、OpenCode 等宿主的真实新会话仍需人工各跑一次
   `/tw:project-scan` 与 `/tw:new-feature`，确认工具映射、权限模型和状态落盘。
   静态检查只能证明入口与清单一致，不能证明宿主真的按预期加载了技能。

> 此前列为「需人工评审」的 **§13「域包阶段指令不写状态文件」** 已由
> `c_clause_pack_no_state_write` 自动化：扫描 38 份阶段指令，正文不得出现
> `state.json` / `record_state.json` / `dashboard.md` / `.current`（用词边界区分
> `storage_state.json` 这类浏览器认证态文件）。不再需要人工兜底。

## 已知实现口径

- 校验器成功输出含 `PASS：0 ERROR / 0 WARNING` 字样，因此套件用**行首**
  `ERROR` / `WARNING` 正则统计诊断行，不能用子串计数。
- 真实会话输出可能混入 Claude Code 的环境提示（如工作区未信任时忽略
  `settings.local.json` 的两行警告）。`c_official_session_visibility` 只把
  匹配 `^[a-z][a-z0-9-]*$` 的裸命令名计入集合，不修改用户全局信任设置。
- 脚本卫生检查动态发现 `tw/tools/*.py` 与录制侧 `tools/*.py`（当前 16 个），
  新增工具自动纳入；`gen_handoff.py` 只写用户显式指定的项目目录，是唯一不要求
  `Path(__file__)` 推导仓库根的脚本。
- `claude plugin validate --strict` 会把 icon 缺失等提示计入，本套件按
  官方默认 + `--profile directory` 两种口径验收，均要求 rc=0。
- `--official` 的最后一项会在**临时宿主项目**里起真实 Claude Code 会话执行
  `/tw:new-feature`。Claude Code 默认把 `.claude/` 视为敏感路径并拒绝写入，
  故该用例使用 `--permission-mode bypassPermissions`；作用范围仅限该临时目录，
  不触碰用户真实项目与全局插件配置。未登录时返回 SKIP 而非 FAIL。
  两项真实会话都会调用模型 API，`--official` 比默认模式慢约 1–2 分钟。
