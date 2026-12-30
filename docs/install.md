# TW 框架安装与项目接手指南

## 一、安装框架（每台机器一次）

安装后，用工具环境的 Python 运行 `tw/runtime_cli.py entries --project-root <宿主绝对路径>` 核对已安装的命令。创建与恢复按[具名任务入口表](runtime-pilot.md)选择。运行 `route --entry record` 可核对独立录制的适用范围。

### 前置
- Claude Code 已安装（`claude --version` 可用）
- 有本仓库访问权限（GitHub，或本地克隆）

### 安装
```bash
# 方式 A：从 git 仓库（团队推广用，推荐）
claude plugin marketplace add https://github.com/penghang1223/tapwitness-ui-automation.git
claude plugin install tw@tw-marketplace

# 方式 B：从本地路径（开发/试用）
claude plugin marketplace add D:\path\to\tw-workflow
claude plugin install tw@tw-marketplace
```


### 验证
新开 Claude Code 会话，skill 列表应出现 34 个 tw 命令
（8 阶段工作流 25 个，如 `/tw:new-feature`、`/tw:verify`、`/tw:project-init`、`/tw:live-check`、`/tw:ui-test-lint`；
录制驱动工作流 9 个，如 `/tw:record-feature`、`/tw:record-capture`，含独立单次录制 `/tw:record`）。

### 升级
```bash
claude plugin update tw@tw-marketplace    # 版本变化时生效；重启 Claude Code
```
> 开发期本地迭代：版本未变时 update 会跳过，用 uninstall + install 强制刷新。

## 二、发布规范（维护者）

**版本号是唯一发布开关**——不涨版本，队友的 update 拿不到新内容。每次发布：

1. 涨 `.claude-plugin/plugin.json` 的 `version`（语义化：修坑点=patch，加规范/域包=minor，破坏性=major）
2. `git tag v<version>` + push（含 tag）
3. 通知队友 `claude plugin update tw@tw-marketplace` + 重开会话

```bash
git add -A && git commit -m "release: v1.x.x <摘要>"
git tag v1.x.x
git push origin HEAD:refs/heads/release-v1.x.x
git push origin v1.x.x
```

> 项目侧无需任何动作：框架是机器级安装，update 后该机器所有 TW 项目同时生效；
> profile/workflows 数据与框架版本解耦（除非 release notes 声明迁移要求）。

## 三、项目接手（每个项目一次）

```
1. cd 进自动化项目，启动 Claude Code
2. 说"接手这个项目"或运行 /tw:project-scan
3. 按提示确认：技术栈匹配结果、profile 各 TODO 字段（base_url/运行命令/数据层/KB 路径）
4. 新项目/环境不全 → /tw:env-setup 一键补齐（依赖、浏览器内核/模拟器设备、pytest.ini、conftest 钩子、MCP）
5. 完成后项目内生成：
   .claude/project_profile.md          适配配置（约定/坑点表都在这）
   .claude/workflows/                  状态机 + dashboard + HANDOFF
   CLAUDE.md 工作流章节                 跨会话的"说明书"
```

校验脚本和[可选 Web 试点](runtime-pilot.md)需要 PyYAML。建议单独建立工具环境，以下路径均为绝对路径。

```sh
python3 -m venv "$TW_VENV"
"$TW_VENV/bin/python" -m pip install -r "$TW_PLUGIN/tw/runtime/requirements.txt"
"$TW_VENV/bin/python" -I "$TW_PLUGIN/tw/tools/validate_workflow.py" --workflows-dir "$PROJECT/.claude/workflows" --profile "$PROJECT/.claude/project_profile.md"
```

## 四、日常开发

```
/tw:new-feature <snake_case_name>   → 从阶段 1 开始
/tw:workflow-next                   → 跟着走，阶段 1 召回前先确认来源与范围，阶段 3/4 有审查门会停下等你确认
/tw:verify                          → 阶段 5 探查-修复循环（≤7 轮）
```

## 五、常见问题

| 现象 | 处理 |
|---|---|
| 命令提示"未接入 TW" | 跑 `/tw:project-scan` |
| 阶段提示 stub 告警 | 当前域包该阶段是骨架，需人工补写域包阶段指令 |
| validate 报 .current 缺失 | 零任务不要求指针。已有任务时核对宿主路径，再将本线指针指向实际任务 |
| plugin update 显示 already latest | 版本号未变；开发期用 uninstall+install 刷新 |
