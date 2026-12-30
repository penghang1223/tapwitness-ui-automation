---
name: feedback
description: >
  [TW 元 skill] 把本项目积累的域层待提交反馈（.claude/tw_feedback.md）整理成
  标准格式并提交给框架维护者，合入域包后全员共享。也用于手动补报使用中发现的
  插件问题/优化建议。触发：提交反馈 / 反哺插件 / 这个坑应该写进域包 / tw feedback。
---

# /tw:feedback — 域层反馈提交

> 先按插件 `docs/runtime-pilot.md` 用 `tw/runtime_cli.py route --entry feedback --project-root <宿主绝对路径>` 查询使用范围。 关联 --pilot 时同时传 --workflow 和 --feature，记录具名任务和尝试号。 禁止推进阶段、改写任务状态或当前指针。 默认仅预览本地队列。

> 域层坑点（换项目仍复现、换栈不复现）由 Exit Gate 自动累积在
> `.claude/tw_feedback.md`（状态=待提交）。本命令是它们进入域包的唯一正规出口。

## 步骤 0：去重检查（防止重复提交已吸收的反馈）

先运行 `python -I tw/tools/submit_feedback.py --project-root "$PROJECT" --status --feature "$FEATURE"` 查询本地队列和台账。查看整个项目时省略 `--feature "$FEATURE"`。有待核对记录时先按步骤 3 第 4 项处理。

1. Read 本 plugin 的 `tw/protocols/feedback_absorbed.json`（已吸收反馈注册表）
2. Read `.claude/tw_feedback.md`
3. **逐条对比**：用「来源项目 + 来源 feature + 现象摘要」作为唯一键，检查 feedback 中是否有已被注册的条目
4. 已注册的条目 → 自动标记为 `已吸收@vX.Y.Z`（从注册表取版本号），从待提交列表中移除
5. 输出检查报告：
   ```
   📋 Feedback 去重检查
   ━━━━━━━━━━━━━━━━━━━━
   共 N 条反馈：
     - M 条已吸收（自动标记，不提交）
     - K 条待提交
   ```
6. 若全部已吸收 → 提示"无待提交反馈"，结束

## 步骤 1：收集

1. Read `.claude/tw_feedback.md`（不存在/全已提交 → 提示"无待提交反馈"，转步骤 3 手动模式）
2. 询问用户本次要提交哪些条目（默认全部待提交项）

## 步骤 2：整理成提交格式

```markdown
## TW 域包反馈（来源项目：<project_id>，<日期>）
目标域包：<pack_id>

| 日期 | 阶段 | 现象 | 根因 | 对策 | 适用平台 | 来源 feature |
（逐条，从 tw_feedback.md 提取）

补充说明：<用户口述的上下文，可选>
```

## 步骤 3　核对队列及真实结果

使用插件根下的 `tw/tools/submit_feedback.py`，将宿主绝对路径传给 `--project-root`。默认仓库为 `penghang1223/tapwitness-ui-automation`，优先核对仓库根 profile 中的 `feedback_channel.issue_repo`。外部动作先获得用户对具体目标和内容的授权。

1. 手动补报先问清现象、根因、对策和适用范围。域层条目用 `--enqueue 阶段 现象 根因 对策 平台 任务名` 追加到宿主本地，逐个传独立参数。项目专属内容留在项目内。先核对脱敏，删除客户信息、内部标识和业务数据。
2. 运行 `--dry-run`，展示目标、标题、正文和预览校验值。默认第一条，批量时预览和执行均加 `--all`。用户逐条核对脱敏结果后方可提交。项目配置 `auto_submit: false` 时仅预览，条目保留在本地队列。
3. 仅在明确授权、配置允许和预览一致时执行同一脚本 `--yes --approval <预览校验值>`。脚本通过 `gh issue create` 提交。浏览器预填、打开链接或复制文本均保持待提交。
4. 检查 `.claude/tw_feedback_submitted.json`。如有 pending，先按标识查远端，再执行 `--resolve <标识> --issue-url <真实链接>`。只有明确查证未创建时才能用 `--resolve <标识> --confirm-absent`，重新预览。提交成功与框架吸收发版分别核对。
5. 列出已提交的链接、待核对记录、待提交条目及处理依据。人工提交也应保留唯一链接。结果未知时停止重试。
