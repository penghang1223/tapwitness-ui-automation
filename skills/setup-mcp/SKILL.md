---
name: setup-mcp
description: >
  [TW MCP 配置] 自动配置 Android/iOS MCP 工具（mobile-mcp / appium-mcp）。
  配置后 AI 可自动 dump 页面元素，无需手动执行 adb 命令。
  触发：配置 MCP / setup mcp / 设置移动端 MCP。
---

# /tw:setup-mcp — 配置移动端 MCP 工具

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry setup-mcp --project-root <宿主绝对路径>` 查询使用范围。 关联 --pilot 时同时传 --workflow 和 --feature，记录具名任务和尝试号。 禁止推进阶段、改写任务状态或当前指针。

## 何时用

- ✅ 首次使用 Android/iOS 域包，需要配置 MCP
- ✅ 想让 AI 自动 dump 页面元素（类似 playwright 的 browser_snapshot）
- ✅ 已有 MCP 配置，想追加其他 MCP 工具
- ❌ 仅 Web 测试 → 用 Playwright MCP（已有）

## 参数

- `type`（可选）：`mobile-mcp` / `appium-mcp` / `both`（默认 `mobile-mcp`）

## 执行步骤

### Step 1 前置：profile 检查
读 `.claude/project_profile.md`：
- 缺失 → 提示"请先 `/tw:project-scan` 接入框架"
- 存在 → 获取 `pack` 字段

### Step 2 域包能力检查（auxiliary 派生，不硬编码域包白名单）
读本 plugin `tw/packs/<pack>/pack.yaml`：
- `auxiliary` 声明了 `setup-mcp` 键 → 继续，记下其 `file`（实现文档，Step 4 用；
  当前声明此键的是三个移动端域包）
- 未声明 → 提示"当前域包 `<pack>` 未声明 setup-mcp 能力，无需移动端 MCP。Web 测试请使用 Playwright MCP。"→ **停止**

### Step 3 检测当前 MCP 配置

检查项目根目录 `.mcp.json`：
- 不存在 → 提示"未检测到 MCP 配置"
- 存在 → 读取并检查是否已配置 mobile-mcp / appium-mcp

### Step 4 委托域包实现

读本 plugin `tw/packs/<pack>/<auxiliary.setup-mcp.file>`（Step 2 取得的实现文档），按其指令执行。

**传入参数**：
- `type`：用户指定的 MCP 类型

### Step 5 输出确认

配置完成后输出：
```
✅ MCP 配置完成
━━━━━━━━━━━━━━━━━━━━━━━━━━
已配置：<type>

配置文件：.mcp.json
配置内容：
  <显示配置内容>

⚠️ 重要：请重启 Claude Code 使配置生效

重启后，AI 在抓取页面元素时（stage4 / dump-page）会自动优先调用 MCP 工具。
```

## 反模式

- ❌ 覆盖已有 MCP 配置 → ✅ 追加配置，保留已有
- ❌ 不提示重启 → ✅ 明确提示需重启 Claude Code
- ❌ 非移动端域包用此命令 → ✅ 提示使用对应的 MCP
