---
name: workflow-status
description: >
  [TW 元命令] 显示当前 8 阶段工作流状态机进度：各阶段状态、耗时、bypass 记录。只读。
  触发：工作流状态 / 进度怎么样 / workflow status / 现在到哪一步了。
---

# /tw:workflow-status — 工作流进度（只读）

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry workflow-status --workflow 8-stage --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。

## 执行

1. 读 `.claude/workflows/.current`；不存在 → 提示"无活跃工作流。请先 `/tw:new-feature <name>`"
2. 读 `.claude/workflows/<feature>/state.json`
3. 状态机规则不确定时 Read 本 plugin 的 `tw/protocols/state-protocol.md`
   （路径：相对本 SKILL.md `../../tw/`，或 Glob 搜 `**/tw/protocols/state-protocol.md`）
4. **读反馈队列计数**（只读）：
   - 读 `.claude/tw_feedback.md`（项目根目录）
   - 统计表格中 `状态=待提交` 的行数（精确匹配，不含"已提交"行）
   - 文件不存在 → 计数 = 0
   - 记录结果供输出使用

## 输出格式

```
工作流：<feature>
创建时间：<created>
当前阶段：<current_stage>/8

阶段进度：
  ✅ 1. 业务知识      done           耗时 15m
  ✅ 2. 数据准备      done           耗时 30m
  🔄 3. 断言设计      in_progress    已用时 5m
  ⏳ 4. 用例开发      pending
  ⏳ 5. 本地验证      pending
  ⏳ 6. 端到端        pending
  ⏳ 7. 开发汇报      pending
  ⏳ 8. 知识反哺      pending

反馈队列：<📭 待提交反馈: 0 | 📬 待提交反馈: N>
（读 .claude/tw_feedback.md 中"状态=待提交"行数；无文件则显示 0）

bypasses: (无 | 列出 stage/reason/timestamp)
人工介入: (列出 human_intervention=true 的阶段及 note；阶段 7 汇报依赖此汇总)
```

耗时计算：done = completed_at - started_at；in_progress = now - started_at；pending 不显示；
skipped 显示 "skipped（bypass）"；failed 显示 "failed ❌"。

`current_stage == 9` → 显示 "✅ 工作流已完成" + 全阶段耗时总计。
