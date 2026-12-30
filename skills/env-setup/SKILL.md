---
name: env-setup
description: >
  [TW 元 skill] 项目运行环境体检与一键补齐：依赖、浏览器内核、pytest 配置、conftest
  （失败现场钩子/登录 fixture）、目录骨架、base_url、Web MCP。逐项确认后才安装/落盘。
  用法：/tw:env-setup [subsystem]；/tw:project-scan 接入后、或任何阶段因缺环境元素
  停止时调用。可单独重跑（存量项目补 conftest 也用得上）。
  触发：配置环境 / 环境体检 / 缺依赖 / 缺 conftest / env setup。
---

# /tw:env-setup — 运行环境体检与补齐

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry env-setup --project-root <宿主绝对路径>` 查询使用范围。 关联 --pilot 时同时传 --workflow 和 --feature，记录具名任务和尝试号。 禁止推进阶段、改写任务状态或当前指针。

> 分步可控：先出「体检报告」（有什么/缺什么/怎么补/不补的影响），**每项经用户确认
> 才安装或落盘**；已有文件只增量补，不整体覆盖。
> 框架文件定位：本 plugin 根目录 `tw/`（相对本 SKILL.md `../../tw/`；
> 不确定就 Glob 搜 `**/tw/protocols/gate-protocol.md`）。

## 何时用

- ✅ 刚接入项目/子系统（`/tw:project-scan` 步骤 4 的环境健康快检发现缺口时会引导来这）
- ✅ 新项目（greenfield）：没有依赖、conftest、pytest.ini，想让录制/验证阶段先能跑
- ✅ 存量项目缺个别元素（如 stage5 需要 conftest 失败现场钩子而未配置）
- ✅ 任何阶段命令因环境缺失而停止（如录制阶段 1-0 依赖检查失败）
- ❌ 项目未接入 TW（无 profile）→ 先 `/tw:project-scan`
- ❌ 只想配移动端 MCP → `/tw:setup-mcp`
- ❌ 域包坑点/框架 bug 反馈 → `/tw:feedback`

## 参数

- `[subsystem]`（可选）：多子系统仓库指定补哪个子系统的环境；
  无参数时用仓库级默认 pack（多子系统且无默认 → 展示注册表请用户选）

## 执行步骤

### Step 1 前置：profile 检查
读 `.claude/project_profile.md`：
- 缺失 → 停止，引导："本项目未接入 TW 工作流。请先运行 `/tw:project-scan`。"
- 存在 → 记录 `pack`；多子系统时按参数/注册表定位 `profiles/<sub>.md` 及其 pack
  （环境补齐作用于**子系统级** profile；仓库级只提供 kb/feedback_channel 等共享配置）

### Step 2 域包能力检查（auxiliary 派生，不硬编码域包白名单）
读本 plugin `tw/packs/<pack>/pack.yaml`，检查 `auxiliary` 是否声明 `env-setup` 键：
- 已声明（当前：playwright-python / ios-appium）→ 继续，记下其 `file`（环境引导实现文档，Step 3 用）
- 未声明 → 提示"域包 `<pack>` 未声明 env-setup 能力（pack.yaml auxiliary 无 env-setup 键）。
  请按该技术栈惯例手工准备依赖与运行配置，或走 `/tw:feedback` 向维护者提需求" → **停止**（不跨域包借用）

### Step 3 委托域包实现
读本 plugin `tw/packs/<pack>/<auxiliary.env-setup.file>`（Step 2 取得的实现文档），按其清单逐项执行：
**体检 → 汇总报告 → 逐项用户确认 → 执行补齐（装依赖/生成文件/建目录）→ 复检**。

**传入参数**：
- `profile_path`：仓库级或子系统 profile 路径
- `subsystem`（可选）

### Step 4 回写 profile
补齐过程中确认/新产生的字段回写 profile（先展示 diff 再落盘）：
`run.base_url`、`run.test_command`、`run.device`、`paths.screenshot_dir` 等。
⚠️ 安全红线不变：profile 与生成的代码都**禁写明文密码/密钥**——账号走环境变量
或密文配置文件，profile 只记"配置位置 + 加密方案 + 环境变量名"。

### Step 5 输出补齐报告
```
✅ 环境体检完成
━━━━━━━━━━━━━━━━━━━━━━━━━━
已补齐：<项 + 动作>
已具备（跳过）：<项>
用户拒绝：<项 + 影响（哪些阶段会降级/不可用）>
profile 回写：<字段 diff>
━━━━━━━━━━━━━━━━━━━━━━━━━━
下一步：/tw:new-feature 或 /tw:record-feature
（若是从某阶段的"缺环境停止"进来的：环境就绪后重新调用该阶段命令）
```

## 反模式

- ❌ 不体检直接安装/生成 → ✅ 先出报告，逐项确认再执行
- ❌ 整体覆盖已有 conftest/pytest.ini → ✅ 已存在则跳过或只增量补钩子段
- ❌ 把账号密码明文写进 conftest/profile → ✅ 环境变量/密文配置，只记位置与方案
- ❌ 域包未声明 auxiliary.env-setup 时借别的域包硬补 → ✅ 停止并说明
- ❌ 补完环境顺手开始录用例/写用例 → ✅ 本命令只管环境，开发走各自工作流命令
