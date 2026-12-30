---
name: record-status
description: >
  [TW 元命令] 显示当前录制驱动工作流的状态机进度：各阶段状态、耗时、回拨轮次、bypass 记录。只读。
  触发：录制工作流状态 / 录制进度 / record status / 录制到哪一步了。
---

# /tw:record-status — 录制工作流进度（只读）

> 显式 `--pilot <任务名>` 先按插件 `docs/runtime-pilot.md` 执行 `tw/runtime_cli.py route --entry record-status --workflow record-driven --feature <任务名> --project-root <宿主绝对路径>`。按返回动作处理，报错即停，禁止进入下方旧流程或读写其指针。旧入口发现 `_tw` 即停止写入。

> 对应 8 阶段工作流的 `/tw:workflow-status`。两者各读各的状态目录，互不影响。

## 执行

1. 读 `.claude/record-workflows/.current`；不存在 → 提示
   "无活跃录制工作流。请先 `/tw:record-feature <name>`"
2. 读 `.claude/record-workflows/<feature>/record_state.json`
3. 状态机规则不确定时 Read 本 plugin 的 `tw/workflows/record-driven/protocols/state-protocol.md`
   （路径：相对本 SKILL.md `../../tw/`，或 Glob 搜 `**/tw/workflows/record-driven/protocols/state-protocol.md`）
4. **读反馈队列计数**（只读，与 8 阶段共享同一个队列文件）：
   - 读 `.claude/tw_feedback.md`（项目根目录）
   - 统计表格中 `状态=待提交` 的行数（精确匹配，不含"已提交"行）
   - 文件不存在 → 计数 = 0
5. 若 `3_case.rework_round > 0`，读 `<feature>/stage4_run.log` 与 `<feature>/stage5_review.md`
   取最近一轮结论，供输出使用（文件缺失则跳过，不报错）

## 输出格式

```
录制工作流：<feature>
创建时间：<created>
运行模式：<manual | semi-auto | full-auto>
当前阶段：<current_stage>/6            # 6 = 全部完成

阶段进度：
  ✅ 1. 录制          done           耗时 12m
  ✅ 2. 生成用例      done           耗时 8m     [人工确认]
  🔄 3. 开发用例      in_progress    已用时 15m  (回拨重做第 1 轮)
  ⏳ 4. 执行并修复    pending
  ⏳ 5. 代码审核      pending

产出物：
  stage1_record.md ✓   recorded/<name>.py ✓
  stage2_cases.md ✓    stage2_cases.json ✓  (N 条用例：正向 x / 边界 y / 负面 z)
  stage3_plan.md ✓     stage3_files.md —
  stage4_run.log —
  stage5_review.md —

证据充分性：<已标注依据 | ⚠️ 缺业务规则依据，边界/负面用例需人工补充>
  （读 stage2_cases.json 的 evidence.degraded；true 时显示警示）
  注：DB 断言若被跳过，显示 "⚠️ DB 断言已跳过（未核对表结构）" —— 此项不计入用例数

反馈队列：<📭 待提交反馈: 0 | 📬 待提交反馈: N>

bypasses: (无 | 列出 stage/reason/timestamp)
人工介入: (列出 human_intervention=true 的阶段及 note)
```

耗时计算：done = completed_at - started_at；in_progress = now - started_at；pending 不显示；
skipped 显示 "skipped（bypass）"；failed 显示 "failed ❌"。
某阶段被人工确认过（`human_intervention = true`）→ 在行尾标 `[人工确认]`。

`current_stage == 6` → 显示 "✅ 录制工作流已完成" + 全阶段耗时总计
+ 最终结论（读 `stage4_run.log` 末行 PASS/FAILED + `stage5_review.md` 的审核结论）。

**回拨提示**：`current_stage` 从 4 或 5 回落 3 时，在"当前阶段"下方追加一行说明
当前正处于第几轮回拨、上一轮结论是什么（失败用例数 / 阻塞项数），
便于用户判断是否接近上限（阶段 5「需修」与阶段 4 失败**共用** `rework_round`，上限 2 轮，超限应人工介入）。

## 反模式

- ❌ 本命令写入任何文件 → ✅ 严格只读，不刷 dashboard、不改 state
- ❌ 状态文件损坏时猜测进度 → ✅ 报告"record_state.json 无法解析"，引导跑 validator
